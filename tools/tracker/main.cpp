#include <stdio.h>
#include <stdlib.h> // For malloc, free, strtoul
#include <string.h> // For strcmp, strstr, strncpy, strtok
#include <stdint.h> // For uint8_t, uint16_t, int16_t
#include <stdbool.h> // For 'true'
#include <windows.h> // For Windows API functions
#include "gigatron_emu.h" // 首先包含，确保 GigatronState 完整定义
#include "winmm.h"
#include "fnum_table.h" // Include the frequency table

// ImGui includes
#include "imgui.h"
#include "imgui_impl_sdl2.h"
#include "imgui_impl_opengl3.h"
#include "imgui_freetype.h" // Add this include
#include "imgui_internal.h" // For ImFloor

// OpenGL loader (GLEW) must be included before SDL_opengl.h
#include <GL/glew.h>
#include <SDL.h>
#include <SDL_opengl.h>

// #include "music_data.h" // Include the music data header - REMOVE THIS

#define SAMPLE_RATE 44100
#define BUFFER_SAMPLES 1024 // Number of stereo samples per update
#define BUFFER_SIZE (BUFFER_SAMPLES * 2 * sizeof(int16_t)) // Stereo 16-bit samples
#define GIGATRON_FRAME_RATE_INT 5998 // Approximate Gigatron frame rate * 100

// Global variables for music playback state, mimicking sound.s _midi.q and _midi.p
static unsigned int g_current_segment_idx = 0; // Index into segment_start_indices
static unsigned int g_current_byte_offset_in_segment = 0; // Offset within current segment
static int g_wait_frames_counter = 0; // Counter for D(x) command
static bool g_log_enabled = false; // Control all debug logging
static FILE* g_log_file = NULL; // Global file pointer for logging

// SDL and OpenGL variables
static SDL_GLContext gl_context;
static SDL_Window* window = NULL;

// Dynamic byte array structure
typedef struct {
    uint8_t* data;
    size_t size;
    size_t capacity;
} DynamicByteArray;

// Initialize dynamic byte array
void init_dynamic_byte_array(DynamicByteArray* arr) {
    arr->data = NULL;
    arr->size = 0;
    arr->capacity = 0;
}

// Add a byte to the dynamic array
void add_byte_to_array(DynamicByteArray* arr, uint8_t byte) {
    if (arr->size >= arr->capacity) {
        size_t new_capacity = (arr->capacity == 0) ? 16 : arr->capacity * 2;
        uint8_t* new_data = (uint8_t*)realloc(arr->data, new_capacity * sizeof(uint8_t));
        if (new_data == NULL) {
            fprintf(stderr, "Error: Memory reallocation failed for dynamic byte array.\n");
            exit(1); // Or handle error appropriately
        }
        arr->data = new_data;
        arr->capacity = new_capacity;
    }
    arr->data[arr->size++] = byte;
}

// Free dynamic byte array memory
void free_dynamic_byte_array(DynamicByteArray* arr) {
    free(arr->data);
    arr->data = NULL;
    arr->size = 0;
    arr->capacity = 0;
}

// Dynamic size_t array structure (for segment start indices)
typedef struct {
    size_t* data;
    size_t size;
    size_t capacity;
} DynamicSizeTArray;

// Initialize dynamic size_t array
void init_dynamic_size_t_array(DynamicSizeTArray* arr) {
    arr->data = NULL;
    arr->size = 0;
    arr->capacity = 0;
}

// Add a size_t value to the dynamic array
void add_size_t_to_array(DynamicSizeTArray* arr, size_t value) {
    if (arr->size >= arr->capacity) {
        size_t new_capacity = (arr->capacity == 0) ? 16 : arr->capacity * 2;
        size_t* new_data = (size_t*)realloc(arr->data, new_capacity * sizeof(size_t));
        if (new_data == NULL) {
            fprintf(stderr, "Error: Memory reallocation failed for dynamic size_t array.\n");
            exit(1); // Or handle error appropriately
        }
        arr->data = new_data;
        arr->capacity = new_capacity;
    }
    arr->data[arr->size++] = value;
}

// Free dynamic size_t array memory
void free_dynamic_size_t_array(DynamicSizeTArray* arr) {
    free(arr->data);
    arr->data = NULL;
    arr->size = 0;
    arr->capacity = 0;
}

// Structure to hold parsed music data with segment information
typedef struct {
    DynamicByteArray all_music_bytes;
    DynamicSizeTArray segment_start_indices; // Stores indices into all_music_bytes
    unsigned int actual_segment_count; // Stores the actual number of segments parsed
    unsigned long total_delay_frames; // Total frames from D(x) commands
} ParsedMusicData;

// Initialize ParsedMusicData
void init_parsed_music_data(ParsedMusicData* data) {
    init_dynamic_byte_array(&data->all_music_bytes);
    init_dynamic_size_t_array(&data->segment_start_indices); // Use new init function
    data->actual_segment_count = 0;
    data->total_delay_frames = 0;
}

// Free ParsedMusicData memory
void free_parsed_music_data(ParsedMusicData* data) {
    free_dynamic_byte_array(&data->all_music_bytes);
    free_dynamic_size_t_array(&data->segment_start_indices); // Use new free function
}


// Function to read file content into a dynamically allocated string
char* read_file_content(const char* filename) {
    FILE* file = fopen(filename, "rb");
    if (file == NULL) {
        fprintf(stderr, "Error: Could not open file %s\n", filename);
        return NULL;
    }

    fseek(file, 0, SEEK_END);
    long length = ftell(file);
    fseek(file, 0, SEEK_SET);

    char* content = (char*)malloc(length + 1);
    if (content == NULL) {
        fprintf(stderr, "Error: Memory allocation failed for file content.\n");
        fclose(file);
        return NULL;
    }

    fread(content, 1, length, file);
    content[length] = '\0';
    fclose(file);
    return content;
}

// Function to parse the content of a .gbas.c file and extract music bytes and segment info
ParsedMusicData parse_gbas_c_file(const char* file_content, unsigned int max_segments) {
    ParsedMusicData result;
    init_parsed_music_data(&result);

    const char* current_pos = file_content;
    const char* start_marker = "nohop static const byte ";
    const char* array_start_marker = "[] = {";
    const char* array_end_marker = "};";

    // First pass: Collect all segment data and their start indices
    while ((current_pos = strstr(current_pos, start_marker)) != NULL) {
        // Check if max_segments is reached BEFORE adding the current segment
        if (max_segments > 0 && result.actual_segment_count >= max_segments) {
            if (g_log_enabled) {
                fprintf(g_log_file, "DEBUG: Reached max_segments (%u). Stopping parsing.\n", max_segments);
            }
            break; // Stop parsing if max_segments is reached
        }
        add_size_t_to_array(&result.segment_start_indices, result.all_music_bytes.size); // Record start of new segment
        result.actual_segment_count++; // Increment actual segment count

        current_pos += strlen(start_marker); // Move past "nohop static const byte "

        const char* name_end = strstr(current_pos, array_start_marker);
        if (name_end == NULL) {
            fprintf(stderr, "Error: Malformed .gbas.c file (missing '[] = {').\n");
            free_parsed_music_data(&result);
            exit(1);
        }
        const char* data_start = name_end + strlen(array_start_marker);
        const char* data_end = strstr(data_start, array_end_marker);
        if (data_end == NULL) {
            fprintf(stderr, "Error: Malformed .gbas.c file (missing '};').\n");
            free_parsed_music_data(&result);
            exit(1);
        }

        // Extract the content between "{" and "}"
        char* segment_content_copy = (char*)malloc(data_end - data_start + 1);
        if (segment_content_copy == NULL) {
            fprintf(stderr, "Error: Memory allocation failed for segment content copy.\n");
            free_parsed_music_data(&result);
            exit(1);
        }
        strncpy(segment_content_copy, data_start, data_end - data_start);
        segment_content_copy[data_end - data_start] = '\0';

        // Trim leading whitespace
        size_t first_char = strspn(segment_content_copy, " \t\n\r");
        char* trimmed_start = segment_content_copy + first_char;

        // Trim trailing whitespace
        size_t last_char = strlen(trimmed_start);
        while (last_char > 0 && strchr(" \t\n\r", trimmed_start[last_char - 1]) != NULL) {
            last_char--;
        }
        trimmed_start[last_char] = '\0';

        // Debugging: Print the extracted segment content
        if (g_log_enabled) {
            fprintf(g_log_file, "DEBUG: Extracted segment content for segment %zu: '%s'\n", result.segment_start_indices.size, trimmed_start);
        }

        // Parse commands from trimmed_start
        char* current_command_ptr = trimmed_start;
        while (*current_command_ptr != '\0') {
            // Skip leading whitespace and commas
            current_command_ptr += strspn(current_command_ptr, ", \t\n\r");
            if (*current_command_ptr == '\0') break; // End of string

            // Check for the '0' byte indicating end of segment
            if (current_command_ptr[0] == '0' && (current_command_ptr[1] == '\0' || current_command_ptr[1] == ',' || isspace(current_command_ptr[1]))) {
                if (g_log_enabled) {
                    add_byte_to_array(&result.all_music_bytes, 0x00);
                    fprintf(g_log_file, "DEBUG: Added segment terminator byte: 0x00\n");
                }
                current_command_ptr++; // Move past '0'
                continue;
            }

            char command_type = current_command_ptr[0];
            char* open_paren = strchr(current_command_ptr, '(');
            char* close_paren = strchr(current_command_ptr, ')');

            if (open_paren == NULL || close_paren == NULL || open_paren > close_paren) {
                fprintf(stderr, "Error: Malformed command format: '%s'. Skipping.\n", current_command_ptr);
                // Attempt to move past the malformed part to continue parsing
                if (close_paren != NULL) {
                    current_command_ptr = close_paren + 1;
                } else {
                    // If no closing parenthesis, assume the rest of the string is malformed
                    current_command_ptr += strlen(current_command_ptr);
                }
                continue;
            }

            // Extract arguments string
            size_t args_len = close_paren - (open_paren + 1);
            char* args_str = (char*)malloc(args_len + 1);
            if (args_str == NULL) {
                fprintf(stderr, "Error: Memory allocation failed for arguments string.\n");
                free_parsed_music_data(&result);
                exit(1);
            }
            strncpy(args_str, open_paren + 1, args_len);
            args_str[args_len] = '\0';
 
            if (g_log_enabled) {
                fprintf(g_log_file, "DEBUG: Command type: '%c', Arguments: '%s'\n", command_type, args_str);
            }

            // Use a copy of args_str for strtok as strtok modifies the string
            char* args_str_copy = strdup(args_str);
            if (args_str_copy == NULL) {
                fprintf(stderr, "Error: Memory allocation failed for args_str_copy.\n");
                free(args_str);
                free_parsed_music_data(&result);
                exit(1);
            }

            if (command_type == 'D') {
                unsigned long delay_val = strtoul(args_str_copy, NULL, 0);
                add_byte_to_array(&result.all_music_bytes, (uint8_t)delay_val);
                if (g_log_enabled) {
                    result.total_delay_frames += delay_val; // Accumulate total delay frames
                    fprintf(g_log_file, "DEBUG: Added D(%lu) byte: 0x%02X, total_delay_frames: %lu\n", delay_val, (uint8_t)delay_val, result.total_delay_frames);
                }
            } else if (command_type == 'X') {
                unsigned long channel_val = strtoul(args_str_copy, NULL, 0);
                add_byte_to_array(&result.all_music_bytes, (uint8_t)(127 + channel_val));
                if (g_log_enabled) {
                    fprintf(g_log_file, "DEBUG: Added X(%lu) byte: 0x%02X\n", channel_val, (uint8_t)(127 + channel_val));
                }
            } else if (command_type == 'N') {
                char* arg_token = strtok(args_str_copy, ",");
                unsigned long channel_val = strtoul(arg_token, NULL, 0);
                arg_token = strtok(NULL, ",");
                unsigned long note_val = strtoul(arg_token, NULL, 0);
                add_byte_to_array(&result.all_music_bytes, (uint8_t)(143 + channel_val));
                add_byte_to_array(&result.all_music_bytes, (uint8_t)note_val);
                if (g_log_enabled) {
                    fprintf(g_log_file, "DEBUG: Added N(%lu,%lu) bytes: 0x%02X, 0x%02X\n", channel_val, note_val, (uint8_t)(143 + channel_val), (uint8_t)note_val);
                }
            } else if (command_type == 'M') {
                char* arg_token = strtok(args_str_copy, ",");
                unsigned long channel_val = strtoul(arg_token, NULL, 0);
                arg_token = strtok(NULL, ",");
                unsigned long note_val = strtoul(arg_token, NULL, 0);
                arg_token = strtok(NULL, ",");
                unsigned long wavA_val = strtoul(arg_token, NULL, 0);
                add_byte_to_array(&result.all_music_bytes, (uint8_t)(159 + channel_val));
                add_byte_to_array(&result.all_music_bytes, (uint8_t)note_val);
                add_byte_to_array(&result.all_music_bytes, (uint8_t)wavA_val);
                if (g_log_enabled) {
                    fprintf(g_log_file, "DEBUG: Added M(%lu,%lu,%lu) bytes: 0x%02X, 0x%02X, 0x%02X\n", channel_val, note_val, wavA_val, (uint8_t)(159 + channel_val), (uint8_t)note_val, (uint8_t)wavA_val);
                }
            } else if (command_type == 'W') {
                char* arg_token = strtok(args_str_copy, ",");
                unsigned long channel_val = strtoul(arg_token, NULL, 0);
                arg_token = strtok(NULL, ",");
                unsigned long note_val = strtoul(arg_token, NULL, 0);
                arg_token = strtok(NULL, ",");
                unsigned long wavA_val = strtoul(arg_token, NULL, 0);
                arg_token = strtok(NULL, ",");
                unsigned long wavX_val = strtoul(arg_token, NULL, 0);
                add_byte_to_array(&result.all_music_bytes, (uint8_t)(175 + channel_val));
                add_byte_to_array(&result.all_music_bytes, (uint8_t)note_val);
                add_byte_to_array(&result.all_music_bytes, (uint8_t)wavA_val);
                add_byte_to_array(&result.all_music_bytes, (uint8_t)wavX_val);
                if (g_log_enabled) {
                    fprintf(g_log_file, "DEBUG: Added W(%lu,%lu,%lu,%lu) bytes: 0x%02X, 0x%02X, 0x%02X, 0x%02X\n", channel_val, note_val, wavA_val, wavX_val, (uint8_t)(175 + channel_val), (uint8_t)note_val, (uint8_t)wavA_val, (uint8_t)wavX_val);
                }
            } else {
                if (g_log_enabled) {
                    fprintf(g_log_file, "Warning: Unknown command type '%c'. Skipping.\n", command_type);
                }
            }

            free(args_str);
            free(args_str_copy);
            current_command_ptr = close_paren + 1; // Move past the current command
        }

        free(segment_content_copy);
        current_pos = data_end + strlen(array_end_marker); // Continue search after this array
    }

    // The final 0 in Variation4[] is handled in the main loop, not by adding an extra 0 here.
    // Each segment in Variation4.gbas.c ends with a 0, which is parsed as a D(0) command.
    
    if (g_log_enabled) {
        fprintf(g_log_file, "DEBUG: Parsed %u segments (requested max: %u).\n", result.actual_segment_count, max_segments);
    }

    return result;
}

// Function to get the next byte from the parsed music data, handling segments
uint8_t get_next_music_byte_segmented(const ParsedMusicData* music_data) {
    // Get the start index of the current segment in all_music_bytes
    size_t segment_start_in_all_bytes = music_data->segment_start_indices.data[g_current_segment_idx];
    
    // Calculate the absolute index of the current byte
    size_t absolute_byte_idx = segment_start_in_all_bytes + g_current_byte_offset_in_segment;

    if (absolute_byte_idx >= music_data->all_music_bytes.size) {
        // This should ideally not happen if segment_start_indices and all_music_bytes are consistent
        return 0; // Indicate end of data
    }

    uint8_t byte = music_data->all_music_bytes.data[absolute_byte_idx];
    g_current_byte_offset_in_segment++; // Move to next byte in current segment
    return byte;
}

// Function to handle music events, mimicking midi_tick and midi_note from sound.s
void handle_music_event_segmented(GigatronState* gt_state, const ParsedMusicData* music_data) {
    if (g_log_enabled) {
        fprintf(g_log_file, "DEBUG: Entering handle_music_event_segmented. Current segment: %u, offset: %u\n", g_current_segment_idx, g_current_byte_offset_in_segment);
    }
    // If we are currently waiting due to a previous D(x) command, decrement the counter and return.
    // This function should only be called once per frame when waiting.
    if (g_wait_frames_counter > 0) {
        g_wait_frames_counter--;
        if (g_log_enabled) {
            fprintf(g_log_file, "DEBUG: Waiting... g_wait_frames_counter = %d\n", g_wait_frames_counter);
        }
        return;
    }

    // Process commands immediately until a D(x) command is encountered or end of music
    // This loop ensures non-D commands are executed without delay between them.
    while (true) {
        // Check if we've reached the end of all music segments
        if (g_current_segment_idx >= music_data->segment_start_indices.size) {
            if (g_log_enabled) {
                fprintf(g_log_file, "DEBUG: End of all music.\n");
            }
            break; // No more music to process
        }

        uint8_t cmd = get_next_music_byte_segmented(music_data);
        if (g_log_enabled) {
            fprintf(g_log_file, "DEBUG: Processing command 0x%02X (decimal %u) at segment_idx %u, byte_offset %u\n", cmd, cmd, g_current_segment_idx, g_current_byte_offset_in_segment - 1);
        }

        if (cmd == 0) { // A 0 byte indicates end of current segment in the .gbas format
            if (g_log_enabled) {
                fprintf(g_log_file, "DEBUG: End of current segment %u (cmd 0x00).\n", g_current_segment_idx);
            }
            // Move to next segment if available
            if (g_current_segment_idx + 1 < music_data->segment_start_indices.size) {
                g_current_segment_idx++;
                g_current_byte_offset_in_segment = 0; // Reset offset for new segment
                if (g_log_enabled) {
                    fprintf(g_log_file, "DEBUG: Moving to next segment %u.\n", g_current_segment_idx);
                }
                continue; // Process commands from the new segment immediately
            } else {
                // No more segments, end of all music
                if (g_log_enabled) {
                    fprintf(g_log_file, "DEBUG: End of all music.\n");
                }
                g_current_segment_idx = music_data->segment_start_indices.size; // Mark as finished
                break; // Exit the while loop, no more music
            }
        }

        uint8_t channel;
        uint8_t note;
        uint8_t wavA;
        uint8_t wavX;
        uint16_t fnum;

        if (cmd < 0x80) { // D(x) - Delay command (0-127)
            g_wait_frames_counter = cmd;
            if (g_log_enabled) {
                fprintf(g_log_file, "DEBUG: D(x) command: Delay for %d frames.\n", cmd);
            }
            break; // Exit the while loop, wait for next frame
        } else if (cmd >= 0x80 && cmd < 0x90) { // X(c) - Channel off (128-143)
            channel = (cmd - 127) - 1; // X(c) is 127+c, so c = cmd - 127. Channel is 0-3. Apply -1 offset.
            // Set frequency to 0 to stop the note
            gigatron_emu_write_register(gt_state, ((uint16_t)(channel + 1) << 8) | adrFnumL, 0);
            gigatron_emu_write_register(gt_state, ((uint16_t)(channel + 1) << 8) | adrFnumH, 0);
            if (g_log_enabled) {
                fprintf(g_log_file, "DEBUG: X(c) command: Channel %u OFF. Wrote 0 to 0x%04X and 0x%04X.\n", channel, ((uint16_t)(channel + 1) << 8) | adrFnumL, ((uint16_t)(channel + 1) << 8) | adrFnumH);
            }
        } else if (cmd >= 0x90 && cmd < 0xA0) { // N(c,n) - Note on (144-159)
            channel = (cmd - 143) - 1; // N(c,n) is 143+c, so c = cmd - 143. Channel is 0-3. Apply -1 offset.
            note = get_next_music_byte_segmented(music_data);
            fnum = FNUM_TABLE[note] / 8; // Divide by 8 to lower pitch by three octaves (correcting for one octave too high)
            gigatron_emu_write_register(gt_state, ((uint16_t)(channel + 1) << 8) | adrFnumL, fnum & 0x7F);
            gigatron_emu_write_register(gt_state, ((uint16_t)(channel + 1) << 8) | adrFnumH, (fnum >> 7) & 0x7F);
            gt_state->channelMask |= (1 << channel); // Enable the bit for this channel
            gigatron_emu_write_register(gt_state, 0x21, gt_state->channelMask); // Write updated channelMask
            if (g_log_enabled) {
                fprintf(g_log_file, "DEBUG: N(c,n) command: Channel %u, Note %u (fnum %u). Wrote 0x%02X to 0x%04X, 0x%02X to 0x%04X. Updated channelMask to 0x%02X.\n", channel, note, fnum, fnum & 0x7F, ((uint16_t)(channel + 1) << 8) | adrFnumL, (fnum >> 7) & 0x7F, ((uint16_t)(channel + 1) << 8) | adrFnumH, gt_state->channelMask);
            }
        } else if (cmd >= 0xA0 && cmd < 0xB0) { // M(c,n,v) - Note on with wavA (160-175)
            channel = (cmd - 159) - 1; // M(c,n,v) is 159+c, so c = cmd - 159. Channel is 0-3. Apply -1 offset.
            note = get_next_music_byte_segmented(music_data);
            wavA = get_next_music_byte_segmented(music_data);
            fnum = FNUM_TABLE[note] / 8; // Divide by 8 to lower pitch by three octaves (correcting for one octave too high)
            gigatron_emu_write_register(gt_state, ((uint16_t)(channel + 1) << 8) | adrFnumL, fnum & 0x7F);
            gigatron_emu_write_register(gt_state, ((uint16_t)(channel + 1) << 8) | adrFnumH, (fnum >> 7) & 0x7F);
            gigatron_emu_write_register(gt_state, ((uint16_t)(channel + 1) << 8) | adrWavA, wavA);
            gt_state->channelMask |= (1 << channel); // Enable the bit for this channel
            gigatron_emu_write_register(gt_state, 0x21, gt_state->channelMask); // Write updated channelMask
            if (g_log_enabled) {
                fprintf(g_log_file, "DEBUG: M(c,n,v) command: Channel %u, Note %u (fnum %u), wavA 0x%02X. Wrote 0x%02X to 0x%04X, 0x%02X to 0x%04X, 0x%02X to 0x%04X. Updated channelMask to 0x%02X.\n", channel, note, fnum, wavA, fnum & 0x7F, ((uint16_t)(channel + 1) << 8) | adrFnumL, (fnum >> 7) & 0x7F, ((uint16_t)(channel + 1) << 8) | adrFnumH, wavA, ((uint16_t)(channel + 1) << 8) | adrWavA, gt_state->channelMask);
            }
        } else if (cmd >= 0xB0) { // W(c,n,v,w) - Note on with wavA and wavX (176 and above)
            channel = (cmd - 175) - 1; // W(c,n,v,w) is 175+c, so c = cmd - 175. Channel is 0-3. Apply -1 offset.
            note = get_next_music_byte_segmented(music_data);
            wavA = get_next_music_byte_segmented(music_data);
            wavX = get_next_music_byte_segmented(music_data);
            
            // Apply 127 - v transformation for wavA (volume)
            //uint8_t transformed_wavA = 127 - wavA;
            uint8_t transformed_wavA = wavA;

            fnum = FNUM_TABLE[note] / 8; // Divide by 8 to lower pitch by three octaves (correcting for one octave too high)
            gigatron_emu_write_register(gt_state, ((uint16_t)(channel + 1) << 8) | adrFnumL, fnum & 0x7F);
            gigatron_emu_write_register(gt_state, ((uint16_t)(channel + 1) << 8) | adrFnumH, (fnum >> 7) & 0x7F);
            gigatron_emu_write_register(gt_state, ((uint16_t)(channel + 1) << 8) | adrWavA, transformed_wavA); // Use transformed_wavA
            gigatron_emu_write_register(gt_state, ((uint16_t)(channel + 1) << 8) | adrWavX, wavX);
            gt_state->channelMask |= (1 << channel); // Enable the bit for this channel
            gigatron_emu_write_register(gt_state, 0x21, gt_state->channelMask); // Write updated channelMask
            if (g_log_enabled) {
                fprintf(g_log_file, "DEBUG: W(c,n,v,w) command: Channel %u, Note %u (fnum %u), wavA 0x%02X (original), wavA_transformed 0x%02X, wavX 0x%02X. Registers: Channel %u, wavA=0x%02X (0x%04X), wavX=0x%02X (0x%04X), keyL=0x%02X (0x%04X), keyH=0x%02X (0x%04X). Updated channelMask to 0x%02X.\n",
                       channel, note, fnum, wavA, transformed_wavA, wavX,
                       channel, transformed_wavA, ((uint16_t)(channel + 1) << 8) | adrWavA,
                       wavX, ((uint16_t)(channel + 1) << 8) | adrWavX,
                       fnum & 0x7F, ((uint16_t)(channel + 1) << 8) | adrFnumL,
                       (fnum >> 7) & 0x7F, ((uint16_t)(channel + 1) << 8) | adrFnumH, gt_state->channelMask);
            }
        } else {
            if (g_log_enabled) {
                fprintf(g_log_file, "DEBUG: Unknown command 0x%02X.\n", cmd);
            }
        }
    }
}

void BuildFonts(float dpi_scale)           // dpi_scale = 系统返回的 125%/150%/200%…
{
    ImGuiIO& io = ImGui::GetIO();
    io.Fonts->Clear();

    ImFontConfig cfg;
    cfg.SizePixels = 16.0f * dpi_scale;    // 基础字号随 DPI 线性放大
    cfg.OversampleH = 4;                   // 水平 4× oversample，让笔画更细滑
    cfg.OversampleV = 2;
    cfg.PixelSnapH  = false;               // 允许子像素偏移，更平滑
    cfg.FontLoaderFlags = ImGuiFreeTypeBuilderFlags_LightHinting |
                          ImGuiFreeTypeBuilderFlags_LoadColor;  // 彩色 emoji

    // 尝试加载 Roboto-Medium.ttf，如果不存在则尝试 Cousine-Regular.ttf
    // 确保字体文件路径正确，这里假设它们在 imgui-master-20251217/misc/fonts/ 目录下
    // 尝试加载 Windows 系统字体，例如 "C:\\Windows\\Fonts\\segoeui.ttf" 或 "C:\\Windows\\Fonts\\msyh.ttc" (微软雅黑)
    // 如果系统字体加载失败，则尝试项目内的字体
    // 最后如果都失败，则回退到默认字体
    const char* system_font_path = "C:\\Windows\\Fonts\\msyh.ttc"; // 微软雅黑
    if (!io.Fonts->AddFontFromFileTTF(system_font_path, cfg.SizePixels, &cfg, io.Fonts->GetGlyphRangesChineseSimplifiedCommon()))
    {
        fprintf(stderr, "WARNING: Could not load system font '%s'. Trying project fonts.\n", system_font_path);
        if (!io.Fonts->AddFontFromFileTTF("imgui-master-20251217/misc/fonts/Roboto-Medium.ttf", cfg.SizePixels, &cfg, io.Fonts->GetGlyphRangesChineseSimplifiedCommon()))
        {
            if (!io.Fonts->AddFontFromFileTTF("imgui-master-20251217/misc/fonts/Cousine-Regular.ttf", cfg.SizePixels, &cfg, io.Fonts->GetGlyphRangesChineseSimplifiedCommon()))
            {
                io.Fonts->AddFontDefault();
                fprintf(stderr, "WARNING: Could not load any specified fonts. Using default ImGui font.\n");
            }
        }
    }
    
    io.Fonts->Build();                     // 真正生成位图
}

// Helper function for pixel alignment
inline float PixelAlign(float x) { return ImFloor(x + 0.5f); }

int main(int argc, char* argv[]) {
    // Disable DPI scaling for the process
    SetProcessDPIAware();

    GigatronState gt_state;
    int display_w, display_h; // 声明移到 main 函数开头
    int16_t audio_buffer[BUFFER_SAMPLES * 2]; // Stereo samples
    const char* music_file_path = NULL;
    const char* log_file_path = "emulator_log.txt"; // Default log file
    unsigned int target_segment_count = 0; // Default to 0, meaning play all segments
    bool verbose_logging = false; // Flag for verbose debug logging
    double playback_speed = 1.0; // Default playback speed
    ParsedMusicData parsed_music_data;
    init_parsed_music_data(&parsed_music_data);

    unsigned long current_gigatron_frame_count = 0; // Keep this for logging/tracking total frames processed

    // Parse command line arguments
    for (int i = 1; i < argc; i++) {
        if (strcmp(argv[i], "-c") == 0) {
            if (i + 1 < argc) {
                music_file_path = argv[++i];
            } else {
                fprintf(stderr, "Error: -c option requires a filename.\n");
                return 1;
            }
        } else if (strcmp(argv[i], "-t") == 0) {
            if (i + 1 < argc) {
                target_segment_count = (unsigned int)strtoul(argv[++i], NULL, 10);
                if (target_segment_count == 0) {
                    fprintf(stderr, "Error: Target segment count must be a positive integer.\n");
                    return 1;
                }
            } else {
                fprintf(stderr, "Error: -t option requires a number of segments.\n");
                return 1;
            }
        } else if (strcmp(argv[i], "-l") == 0) {
            if (i + 1 < argc) {
                log_file_path = argv[++i];
            } else {
                fprintf(stderr, "Error: -l option requires a log file path.\n");
                return 1;
            }
        } else if (strcmp(argv[i], "-v") == 0) {
            verbose_logging = true;
        } else if (strcmp(argv[i], "-speed") == 0) {
            if (i + 1 < argc) {
                playback_speed = strtod(argv[++i], NULL);
                if (playback_speed <= 0) {
                    fprintf(stderr, "Error: Playback speed must be a positive number.\n");
                    return 1;
                }
            } else {
                fprintf(stderr, "Error: -speed option requires a numeric value.\n");
                return 1;
            }
        } else if (strcmp(argv[i], "-bit") == 0) {
            if (i + 1 < argc) {
                int bit_depth = atoi(argv[++i]);
                if (bit_depth == 8) {
                    gt_state.audio_bit_depth = 8;
                } else if (bit_depth == 4) {
                    gt_state.audio_bit_depth = 4; // Explicitly set 4-bit if specified
                } else {
                    fprintf(stderr, "Error: -bit option only supports 4 or 8.\n");
                    return 1;
                }
            } else {
                fprintf(stderr, "Error: -bit option requires a bit depth (4 or 8).\n");
                return 1;
            }
        } else if (strcmp(argv[i], "-dc") == 0) {
            gt_state.dc_offset_removal_enabled = true;
        }
    }
    
    g_log_enabled = verbose_logging; // Set global logging flag based on argument

    // Open log file AFTER parsing command line arguments
    g_log_file = fopen(log_file_path, "w");
    if (g_log_file == NULL) {
        fprintf(stderr, "Error: Could not open log file %s\n", log_file_path);
        return 1;
    }

    fprintf(g_log_file, "Initializing Gigatron Sound Emulator...\n");

    // Initialize Gigatron emulator
    gigatron_emu_init(&gt_state);

    // Setup SDL
    if (SDL_Init(SDL_INIT_VIDEO | SDL_INIT_TIMER | SDL_INIT_GAMECONTROLLER) != 0)
    {
        printf("Error: %s\n", SDL_GetError());
        return -1;
    }

    // GL 3.0 + GLSL 130
    const char* glsl_version = "#version 130";
    SDL_GL_SetAttribute(SDL_GL_CONTEXT_FLAGS, 0);
    SDL_GL_SetAttribute(SDL_GL_CONTEXT_PROFILE_MASK, SDL_GL_CONTEXT_PROFILE_CORE);
    SDL_GL_SetAttribute(SDL_GL_CONTEXT_MAJOR_VERSION, 3);
    SDL_GL_SetAttribute(SDL_GL_CONTEXT_MINOR_VERSION, 0);

    // Create window with graphics context
    SDL_GL_SetAttribute(SDL_GL_DOUBLEBUFFER, 1);
    SDL_GL_SetAttribute(SDL_GL_DEPTH_SIZE, 24);
    SDL_GL_SetAttribute(SDL_GL_STENCIL_SIZE, 8);
    SDL_WindowFlags window_flags = (SDL_WindowFlags)(SDL_WINDOW_OPENGL | SDL_WINDOW_RESIZABLE | SDL_WINDOW_ALLOW_HIGHDPI);
    window = SDL_CreateWindow("Gigatron Emulator", SDL_WINDOWPOS_CENTERED, SDL_WINDOWPOS_CENTERED, 1280, 800, window_flags);
    if (window == NULL)
    {
        printf("Error: %s\n", SDL_GetError());
        return -1;
    }
    gl_context = SDL_GL_CreateContext(window);
    SDL_GL_MakeCurrent(window, gl_context);
    SDL_GL_SetSwapInterval(1); // Enable vsync

    // Get DPI scale
    float dpi_scale = 1.0f;
    float ddpi, hdpi, vdpi;
    if (SDL_GetDisplayDPI(0, &ddpi, &hdpi, &vdpi) == 0) {
        int window_w, window_h;
        SDL_GetWindowSize(window, &window_w, &window_h);
        int drawable_w, drawable_h;
        SDL_GL_GetDrawableSize(window, &drawable_w, &drawable_h);
        if (window_w > 0) {
            dpi_scale = (float)drawable_w / (float)window_w;
        }
        fprintf(g_log_file, "DEBUG: Detected DPI scale: %.2f (window: %dx%d, drawable: %dx%d)\n", dpi_scale, window_w, window_h, drawable_w, drawable_h);
    } else {
        fprintf(g_log_file, "WARNING: Could not get display DPI. Using default scale 1.0.\n");
    }

    // Initialize OpenGL loader (GLEW)
    if (glewInit() != GLEW_OK)
    {
        fprintf(stderr, "Failed to initialize OpenGL loader!\n");
        return 1;
    }

    // Setup Dear ImGui context
    IMGUI_CHECKVERSION();
    ImGui::CreateContext();
    ImGuiIO& io = ImGui::GetIO(); (void)io;
    io.ConfigFlags |= ImGuiConfigFlags_NavEnableKeyboard;     // Enable Keyboard Controls
    io.ConfigFlags |= ImGuiConfigFlags_NavEnableGamepad;      // Enable Gamepad Controls

    // Setup Dear ImGui style
    ImGui::StyleColorsDark();
    //ImGui::StyleColorsLight();

    // Enable software anti-aliased lines and fills
    ImGui::GetStyle().AntiAliasedLines = true;
    ImGui::GetStyle().AntiAliasedFill = true;

    // Setup Platform/Renderer backends
    ImGui_ImplSDL2_InitForOpenGL(window, gl_context);
    ImGui_ImplOpenGL3_Init(glsl_version);

    // Build fonts with DPI scale (moved after renderer backend initialization)
    BuildFonts(dpi_scale);

    // Load Fonts
    // - If no fonts are loaded, dear imgui will use the default font. You can also load multiple fonts and use ImGui::PushFont()/PopFont() to select them.
    // - AddFontFromFileTTF() will return the ImFont* object. Fill all parameters to select the size and subset.
    // - Use e.g. 'misc/fonts/Cousine-Regular.ttf' for a typical sans-serif font.
    // - If you want to use Japanese, Chinese, Korean or Thai characters, you may need to install the corresponding fonts.
    // - CJK fonts (simplified Chinese, traditional Chinese, Japanese and Korean) are not included in Dear ImGui itself and you can load them from your system driver or from the misc/fonts/ folder.
    // - Read 'docs/FONTS.md' for more instructions and details.
    // - Remember that in C/C++ if you want to include a backslash character in a string literal you need to write a double backslash "\\".
    //io.Fonts->AddFontDefault();
    //io.Fonts->AddFontFromFileTTF("../../misc/fonts/Cousine-Regular.ttf", 15.0f);
    //io.Fonts->AddFontFromFileTTF("../../misc/fonts/DroidSans.ttf", 16.0f);
    //io.Fonts->AddFontFromFileTTF("../../misc/fonts/ProggyTiny.ttf", 10.0f);
    //ImFont* font = io.Fonts->AddFontFromFileTTF("c:\\Windows\\Fonts\\ArialUni.ttf", 18.0f, NULL, io.Fonts->GetGlyphRangesJapanese());
    //IM_ASSERT(font != NULL);

    // Our state
    bool show_demo_window = true;
    bool show_another_window = false;
    ImVec4 clear_color = ImVec4(0.45f, 0.55f, 0.60f, 1.00f);

    // Initialize WinMM audio output
    if (!audio_output_winmm.init(SAMPLE_RATE)) {
        fprintf(stderr, "Failed to initialize WinMM audio output.\n");
        ImGui_ImplOpenGL3_Shutdown();
        ImGui_ImplSDL2_Shutdown();
        ImGui::DestroyContext();
        SDL_GL_DeleteContext(gl_context);
        SDL_DestroyWindow(window);
        SDL_Quit();
        return 1;
    }

    fprintf(g_log_file, "Gigatron Sound Emulator running.\n");

    // Music data handling
    if (music_file_path) {
        fprintf(g_log_file, "Loading music from file: %s\n", music_file_path);
        char* file_content = read_file_content(music_file_path);
        if (!file_content) {
            audio_output_winmm.close();
            return 1;
        }
        
        parsed_music_data = parse_gbas_c_file(file_content, target_segment_count); // Pass target_segment_count
        free(file_content); // Free the file content after parsing

 
        // Initialize high-resolution timer
        LARGE_INTEGER frequency;
        QueryPerformanceFrequency(&frequency);
        LARGE_INTEGER last_perf_counter;
        QueryPerformanceCounter(&last_perf_counter);

        // Calculate target time per buffer based on desired playback speed
        // Each buffer contains BUFFER_SAMPLES, so time per buffer = BUFFER_SAMPLES / SAMPLE_RATE
        // With playback_speed, actual time per buffer = (BUFFER_SAMPLES / SAMPLE_RATE) / playback_speed
        double target_seconds_per_buffer = (double)BUFFER_SAMPLES / SAMPLE_RATE / playback_speed;
        LONGLONG target_ticks_per_buffer = (LONGLONG)(target_seconds_per_buffer * frequency.QuadPart);

        // Playback loop for parsed music data
        RATIO_CNTR music_event_rc;
        // Apply playback speed to the Gigatron frame rate
        RC_SET_RATIO(&music_event_rc, (unsigned int)(GIGATRON_FRAME_RATE_INT * playback_speed), SAMPLE_RATE * 100);
        RC_RESET(&music_event_rc);

        g_current_segment_idx = 0; // Reset segment index for playback
        g_current_byte_offset_in_segment = 0; // Reset byte offset for playback
        g_wait_frames_counter = 0; // Reset wait counter
  
        // Loop until all segments are processed OR target segment count is reached
        while ((g_current_segment_idx < parsed_music_data.actual_segment_count || g_wait_frames_counter > 0) &&
               (target_segment_count == 0 || g_current_segment_idx < target_segment_count)) {
  
            // Generate audio samples
            gigatron_emu_update(&gt_state, audio_buffer, BUFFER_SAMPLES);
            audio_output_winmm.play((char*)audio_buffer, BUFFER_SIZE);
            
            // Poll and handle events (inputs, window resize, etc.)
            // You can read the io.WantCaptureMouse, io.WantCaptureKeyboard flags to tell if dear imgui wants to use your inputs.
            // - When io.WantCaptureMouse is true, do not dispatch mouse input data to your main application, or clear/overwrite your copy of the mouse data.
            // - When io.WantCaptureKeyboard is true, do not dispatch keyboard input data to your main application, or clear/overwrite your copy of the keyboard data.
            // Generally you may always pass all inputs to dear imgui, and hide them from your application based on those two flags.
            SDL_Event event;
            while (SDL_PollEvent(&event))
            {
                ImGui_ImplSDL2_ProcessEvent(&event);
                if (event.type == SDL_QUIT)
                    goto end_loop; // Exit point for the main loop
                if (event.type == SDL_WINDOWEVENT && event.window.event == SDL_WINDOWEVENT_CLOSE && event.window.windowID == SDL_GetWindowID(window))
                    goto end_loop;
            }

            // Start the Dear ImGui frame
            ImGui_ImplOpenGL3_NewFrame();
            ImGui_ImplSDL2_NewFrame();
            ImGui::NewFrame();

            // 1. 在平台层把视口设为「物理像素」尺寸
            SDL_GL_GetDrawableSize(window, &display_w, &display_h);
            glViewport(0, 0, display_w, display_h);

            // 2. 投影矩阵用 wx, wy 而不是窗口逻辑大小
            io.DisplaySize = ImVec2((float)display_w, (float)display_h);

            // 3. 如果系统 DPI 缩放不是 100%，把 io.DisplayFramebufferScale 设成 (1,1)，ImGui 就不会再做二次缩放，从而避免模糊。
            if (dpi_scale != 1.0f) {
                io.DisplayFramebufferScale = ImVec2(1.0f, 1.0f);
            } else {
                io.DisplayFramebufferScale = ImVec2(dpi_scale, dpi_scale); // 恢复默认行为
            }

            // 1. Show the big demo window (Most of the sample code is in ImGui::ShowDemoWindow()! You can browse its code to learn more about Dear ImGui!).
            if (show_demo_window)
                ImGui::ShowDemoWindow(&show_demo_window);

            // 2. Show a simple window that we create ourselves. We use a Begin/End pair to create a window.
            {
                static float f = 0.0f;
                static int counter = 0;

                ImGui::Begin("Hello, world!");                          // Create a window called "Hello, world!" and append into it.

                ImGui::Text("This is some useful text.");               // Display some text (you can use a format strings too)
                ImGui::Checkbox("Demo Window", &show_demo_window);      // Edit bools storing our window open/close state
                ImGui::Checkbox("Another Window", &show_another_window);

                ImGui::SliderFloat("float", &f, 0.0f, 1.0f);            // Edit 1 float using a slider from 0.0f to 1.0f
                ImGui::ColorEdit3("clear color", (float*)&clear_color); // Edit 3 floats representing a color

                if (ImGui::Button("Button"))                            // Buttons return true when clicked (most widgets return true when edited/activated)
                    counter++;
                ImGui::SameLine();
                ImGui::Text("counter = %d", counter);

                ImGui::Text("Application average %.3f ms/frame (%.1f FPS)", 1000.0f / io.Framerate, io.Framerate);
                ImGui::End();
            }

            // 3. Show another simple window.
            if (show_another_window)
            {
                ImGui::Begin("Another Window", &show_another_window);   // Pass a pointer to our bool variable (the first argument) to enable the p_open popup feature.
                ImGui::Text("Hello from another window!");
                if (ImGui::Button("Close Me"))
                    show_another_window = false;
                ImGui::End();
            }

            // Rendering
            ImGui::Render();
            const float clear_color_with_alpha[4] = { clear_color.x * clear_color.w, clear_color.y * clear_color.w, clear_color.z * clear_color.w, clear_color.w };
            
            // int display_w, display_h; // 声明已移到 main 函数开头
            SDL_GL_GetDrawableSize(window, &display_w, &display_h);
            glViewport(0, 0, display_w, display_h); // Use physical pixel dimensions
            glClearColor(clear_color_with_alpha[0], clear_color_with_alpha[1], clear_color_with_alpha[2], clear_color_with_alpha[3]);
            glClear(GL_COLOR_BUFFER_BIT);
            ImGui_ImplOpenGL3_RenderDrawData(ImGui::GetDrawData());

            // Update ImGui DisplaySize and DisplayFramebufferScale
            io.DisplaySize = ImVec2((float)display_w, (float)display_h); // Use physical pixel dimensions
            io.DisplayFramebufferScale = ImVec2(1.0f, 1.0f); // Prevent ImGui from scaling again

            SDL_GL_SwapWindow(window);

            RC_STEPS(&music_event_rc, BUFFER_SAMPLES); // Advance music event counter by BUFFER_SAMPLES

            // Process music events if a Gigatron frame has passed
            while (RC_GET_VAL(&music_event_rc) >= 1) {
                // Only process music events if there are still segments to process
                if (g_current_segment_idx < parsed_music_data.actual_segment_count || g_wait_frames_counter > 0) {
                    handle_music_event_segmented(&gt_state, &parsed_music_data);
                }
                RC_VAL_SUB(&music_event_rc, 1); // Decrement for one Gigatron frame processed
                current_gigatron_frame_count++; // Increment frame count for each Gigatron frame processed
            }

            // Pacing the main loop using high-resolution timer
            LARGE_INTEGER current_perf_counter;
            QueryPerformanceCounter(&current_perf_counter);
            LONGLONG elapsed_ticks = current_perf_counter.QuadPart - last_perf_counter.QuadPart;

            LONGLONG remaining_ticks = target_ticks_per_buffer - elapsed_ticks;

            if (remaining_ticks > 0) {
                // Convert remaining ticks to milliseconds for Sleep
                // Note: Sleep is not high-precision, but it's better than busy-waiting for long durations.
                // For very small remaining_ticks, busy-waiting might be more accurate.
                LONGLONG remaining_ms = remaining_ticks * 1000 / frequency.QuadPart;
                if (remaining_ms > 0) {
                    Sleep((DWORD)remaining_ms);
                } else {
                    // Busy-wait for very small remaining times
                    while (current_perf_counter.QuadPart - last_perf_counter.QuadPart < target_ticks_per_buffer) {
                        QueryPerformanceCounter(&current_perf_counter);
                    }
                }
            }
            last_perf_counter.QuadPart += target_ticks_per_buffer; // Advance target time
        }


    } else {
        fprintf(g_log_file, "No music file specified. Exiting.\n");
        // Original music playback logic (commented out for now)
    }

end_loop:
    fprintf(g_log_file, "Music finished. Stopping emulator.\n");
    
    // Cleanup
    free_parsed_music_data(&parsed_music_data); // Free parsed music data
    audio_output_winmm.close();
    ImGui_ImplOpenGL3_Shutdown();
    ImGui_ImplSDL2_Shutdown();
    ImGui::DestroyContext();
    SDL_GL_DeleteContext(gl_context);
    SDL_DestroyWindow(window);
    SDL_Quit();
    fprintf(g_log_file, "Gigatron Sound Emulator stopped.\n");

    // Close log file
    if (g_log_file != NULL) {
        fclose(g_log_file);
    }

    return 0;
}