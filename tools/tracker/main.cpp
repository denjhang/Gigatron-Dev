#include <stdio.h>
#include <stdlib.h> // For malloc, free, strtoul
#include <string.h> // For strcmp, strstr, strncpy, strtok
#include <stdint.h> // For uint8_t, uint16_t, int16_t
#include <stdbool.h> // For 'true'
#include <windows.h> // For Windows API functions
#include "winmm.h"
#include "gigatron_emu.h" // 首先包含，确保 GigatronState 完整定义
#include "fnum_table.h" // Include the frequency table
#include <string> // For std::string
#include <vector> // For std::vector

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

// Forward declaration for the GUI mode function
int run_gui_mode(GigatronState* gt_state, audio_output_t* audio_output, ParsedMusicData* parsed_music_data);

// Helper function to list .c files in a directory (with better filtering)
std::vector<std::string> get_music_files_in_directory(const std::string& path) {
    std::vector<std::string> files;
    WIN32_FIND_DATAA findFileData;
    HANDLE hFind = INVALID_HANDLE_VALUE;
    std::string searchPath = path + "\\*.c";

    hFind = FindFirstFileA(searchPath.c_str(), &findFileData);

    if (hFind == INVALID_HANDLE_VALUE) {
        // Directory might not exist or no files found
        return files;
    }

    do {
        if (!(findFileData.dwFileAttributes & FILE_ATTRIBUTE_DIRECTORY)) {
            std::string filename = findFileData.cFileName;
            // Filter for .c files, especially .gbas.c files
            if (filename.length() > 2 && filename.substr(filename.length() - 2) == ".c") {
                files.push_back(filename);
            }
        }
    } while (FindNextFileA(hFind, &findFileData) != 0);

    FindClose(hFind);
    return files;
}

// Helper function to check if a file is a valid music file
bool is_valid_music_file(const std::string& filename) {
    // Check for .c extension
    if (filename.length() < 2 || filename.substr(filename.length() - 2) != ".c") {
        return false;
    }
    
    // Try to read the file and check if it contains music data markers
    std::string fullPath = filename;
    FILE* file = fopen(fullPath.c_str(), "r");
    if (!file) {
        return false;
    }
    
    char buffer[1024];
    bool foundMusicMarker = false;
    while (fgets(buffer, sizeof(buffer), file)) {
        std::string line(buffer);
        if (line.find("nohop static const byte") != std::string::npos) {
            foundMusicMarker = true;
            break;
        }
    }
    
    fclose(file);
    return foundMusicMarker;
}

// ImGui includes
#include "imgui.h"
#include "imgui_impl_sdl2.h"
#include "imgui_impl_opengl3.h"
#include "imgui_freetype.h" // Add this include
#include "imgui_internal.h" // For ImFloor
#include <algorithm> // For std::sort
// #include <filesystem> // For std::filesystem (C++17) - if available, otherwise use Windows API

// OpenGL loader (GLEW) must be included before SDL_opengl.h
#include "GL/glew.h"
#include "SDL.h"
#include "SDL_opengl.h"

// #include "music_data.h" // Include the music data header - REMOVE THIS

#define SAMPLE_RATE 44100
#define BUFFER_SAMPLES 1024 // Number of stereo samples per update
#define BUFFER_SIZE (BUFFER_SAMPLES * 2 * sizeof(int16_t)) // Stereo 16-bit samples
#define GIGATRON_FRAME_RATE_INT 5998 // Approximate Gigatron frame rate * 100

// ── 绝对帧事件时间轴 ────────────────────────────────────────────
typedef struct {
    unsigned long frame; // 触发的绝对 Gigatron 帧号
    uint16_t      reg;   // 寄存器地址
    uint8_t       val;   // 写入值
} FrameEvent;

typedef struct {
    FrameEvent* events;
    size_t      size;
    size_t      capacity;
    size_t      play_pos; // 下一个待触发事件的索引
} EventTimeline;

static void init_event_timeline(EventTimeline* tl) {
    tl->events   = NULL;
    tl->size     = 0;
    tl->capacity = 0;
    tl->play_pos = 0;
}

static void free_event_timeline(EventTimeline* tl) {
    free(tl->events);
    tl->events   = NULL;
    tl->size     = 0;
    tl->capacity = 0;
    tl->play_pos = 0;
}

static void tl_add(EventTimeline* tl, unsigned long frame, uint16_t reg, uint8_t val) {
    if (tl->size >= tl->capacity) {
        size_t nc = (tl->capacity == 0) ? 4096 : tl->capacity * 2;
        FrameEvent* nd = (FrameEvent*)realloc(tl->events, nc * sizeof(FrameEvent));
        if (!nd) { fprintf(stderr, "OOM: EventTimeline\n"); exit(1); }
        tl->events   = nd;
        tl->capacity = nc;
    }
    tl->events[tl->size++] = (FrameEvent){frame, reg, val};
}

static EventTimeline g_timeline;
// ─────────────────────────────────────────────────────────────────

// 旧段式播放器状态（handle_music_event_segmented 仍在使用）
static unsigned int g_current_segment_idx = 0;
static unsigned int g_current_byte_offset_in_segment = 0;
static int g_wait_frames_counter = 0;

static bool g_log_enabled = false; // Control all debug logging
static FILE* g_log_file = NULL; // Global file pointer for logging

// Global audio buffer (used by both GUI and command-line modes)
static int16_t audio_buffer[BUFFER_SAMPLES * 2]; // Stereo samples

// Global variable for tracking Gigatron frames (used by both GUI and command-line modes)
static unsigned long current_gigatron_frame_count = 0;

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
            if (current_command_ptr[0] == '0' && (current_command_ptr[1] == '\0' || current_command_ptr[1] == ',' || isspace((unsigned char)current_command_ptr[1]))) {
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

// 从已解析的 ParsedMusicData 构建绝对帧事件时间轴
// 调用方须先 free_event_timeline(&g_timeline) 再调用本函数
static void build_event_timeline(const ParsedMusicData* music_data, EventTimeline* tl, uint8_t* out_channel_mask) {
    init_event_timeline(tl);
    uint8_t channelMask = 0;
    unsigned long abs_frame = 0;

    // 用局部游标遍历，不破坏原始解析数据
    unsigned int seg_idx    = 0;
    unsigned int byte_off   = 0;

    auto next_byte = [&]() -> uint8_t {
        if (seg_idx >= music_data->actual_segment_count) return 0;
        size_t abs_idx = music_data->segment_start_indices.data[seg_idx] + byte_off;
        if (abs_idx >= music_data->all_music_bytes.size) return 0;
        uint8_t b = music_data->all_music_bytes.data[abs_idx];
        byte_off++;
        return b;
    };

    while (seg_idx < music_data->actual_segment_count) {
        uint8_t cmd = next_byte();

        if (cmd == 0) {
            // 段结束，移动到下一段
            seg_idx++;
            byte_off = 0;
            continue;
        }

        if (cmd < 0x80) {
            // D(x): 等待 x 帧
            abs_frame += cmd;
        } else if (cmd >= 0x80 && cmd < 0x90) {
            // X(c): 关闭通道
            uint8_t ch = (cmd - 127) - 1;
            uint16_t base = (uint16_t)(ch + 1) << 8;
            tl_add(tl, abs_frame, base | adrFnumL, 0);
            tl_add(tl, abs_frame, base | adrFnumH, 0);
        } else if (cmd >= 0x90 && cmd < 0xA0) {
            // N(c,n): 音符开
            uint8_t ch   = (cmd - 143) - 1;
            uint8_t note = next_byte();
            uint16_t fnum = FNUM_TABLE[note] / 8;
            uint16_t base = (uint16_t)(ch + 1) << 8;
            tl_add(tl, abs_frame, base | adrFnumL, fnum & 0x7F);
            tl_add(tl, abs_frame, base | adrFnumH, (fnum >> 7) & 0x7F);
            channelMask |= (1 << ch);
            tl_add(tl, abs_frame, 0x21, channelMask);
        } else if (cmd >= 0xA0 && cmd < 0xB0) {
            // M(c,n,v): 音符开 + wavA
            uint8_t ch   = (cmd - 159) - 1;
            uint8_t note = next_byte();
            uint8_t wavA = next_byte();
            uint16_t fnum = FNUM_TABLE[note] / 8;
            uint16_t base = (uint16_t)(ch + 1) << 8;
            tl_add(tl, abs_frame, base | adrFnumL, fnum & 0x7F);
            tl_add(tl, abs_frame, base | adrFnumH, (fnum >> 7) & 0x7F);
            tl_add(tl, abs_frame, base | adrWavA,  wavA);
            channelMask |= (1 << ch);
            tl_add(tl, abs_frame, 0x21, channelMask);
        } else if (cmd >= 0xB0) {
            // W(c,n,v,w): 音符开 + wavA + wavX
            uint8_t ch   = (cmd - 175) - 1;
            uint8_t note = next_byte();
            uint8_t wavA = next_byte();
            uint8_t wavX = next_byte();
            uint16_t fnum = FNUM_TABLE[note] / 8;
            uint16_t base = (uint16_t)(ch + 1) << 8;
            tl_add(tl, abs_frame, base | adrFnumL, fnum & 0x7F);
            tl_add(tl, abs_frame, base | adrFnumH, (fnum >> 7) & 0x7F);
            tl_add(tl, abs_frame, base | adrWavA,  wavA);
            tl_add(tl, abs_frame, base | adrWavX,  wavX);
            channelMask |= (1 << ch);
            tl_add(tl, abs_frame, 0x21, channelMask);
        }
    }

    if (out_channel_mask) *out_channel_mask = channelMask;
}

// 将时间轴推进到 current_frame，触发所有到期事件
static void advance_timeline(GigatronState* gt_state, EventTimeline* tl, unsigned long current_frame) {
    while (tl->play_pos < tl->size && tl->events[tl->play_pos].frame <= current_frame) {
        const FrameEvent* e = &tl->events[tl->play_pos];
        gigatron_emu_write_register(gt_state, e->reg, e->val);
        tl->play_pos++;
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

// Function to load and play music
void load_and_play_music(const char* file_path, GigatronState* gt_state, audio_output_t* audio_output, ParsedMusicData* music_data_ptr, unsigned int target_segment_count) {
    (void)audio_output; // Suppress unused parameter warning
    fprintf(g_log_file, "Loading music from file: %s\n", file_path);
    char* file_content = read_file_content(file_path);
    if (!file_content) {
        fprintf(stderr, "Error: Could not read music file %s\n", file_path);
        return;
    }

    // Free previous music data if any
    free_parsed_music_data(music_data_ptr);
    init_parsed_music_data(music_data_ptr); // Re-initialize

    *music_data_ptr = parse_gbas_c_file(file_content, target_segment_count);
    free(file_content);

    // Reset playback state
    g_current_segment_idx = 0;
    g_current_byte_offset_in_segment = 0;
    g_wait_frames_counter = 0;

    // Re-initialize Gigatron emulator state for fresh playback
    gigatron_emu_init(gt_state);
}


// GUI mode function
// Global variable for parsed music data (used by both GUI and command-line modes)
static ParsedMusicData parsed_music_data;

// Forward declaration for the GUI mode function
int run_gui_mode(GigatronState* gt_state, audio_output_t* audio_output, ParsedMusicData* parsed_music_data);

// GUI mode function
int run_gui_mode(GigatronState* gt_state, audio_output_t* audio_output, ParsedMusicData* parsed_music_data) {
    // Local SDL and OpenGL variables for GUI mode
    SDL_GLContext gl_context;
    SDL_Window* window = NULL;
    int display_w, display_h;

    // Setup SDL
    if (SDL_Init(SDL_INIT_VIDEO | SDL_INIT_TIMER | SDL_INIT_GAMECONTROLLER) != 0)
    {
        fprintf(stderr, "Error: %s\n", SDL_GetError());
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
    window = SDL_CreateWindow("Gigatron Emulator GUI", SDL_WINDOWPOS_CENTERED, SDL_WINDOWPOS_CENTERED, 1280, 800, window_flags);
    if (window == NULL)
    {
        fprintf(stderr, "Error: %s\n", SDL_GetError());
        SDL_Quit();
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
        SDL_GL_DeleteContext(gl_context);
        SDL_DestroyWindow(window);
        SDL_Quit();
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

    // Enable software anti-aliased lines and fills
    ImGui::GetStyle().AntiAliasedLines = true;
    ImGui::GetStyle().AntiAliasedFill = true;

    // Setup Platform/Renderer backends
    ImGui_ImplSDL2_InitForOpenGL(window, gl_context);
    ImGui_ImplOpenGL3_Init(glsl_version);

    // Build fonts with DPI scale
    BuildFonts(dpi_scale);

    // Initialize WinMM audio output
    if (!audio_output->init(SAMPLE_RATE)) {
        fprintf(stderr, "Failed to initialize WinMM audio output.\n");
        ImGui_ImplOpenGL3_Shutdown();
        ImGui_ImplSDL2_Shutdown();
        ImGui::DestroyContext();
        SDL_GL_DeleteContext(gl_context);
        SDL_DestroyWindow(window);
        SDL_Quit();
        return 1;
    }

    fprintf(g_log_file, "Gigatron Sound Emulator GUI running.\n");

    // GUI state variables
    std::string current_dir = "music_data_c"; // Start in music_data_c directory
    std::vector<std::string> files_in_dir;
    int selected_file_idx = -1;
    char selected_file_path[512] = "";
    bool music_playing = false;
    unsigned int target_segment_count = 0; // Default to 0, meaning play all segments
    float playback_speed = 1.0f; // Default playback speed
    RATIO_CNTR music_event_rc; // Declare here, outside the main loop
    bool rc_ratio_needs_update = true; // Flag to indicate if ratio needs update

    // High-resolution timer state for audio pacing (persistent across frames)
    LARGE_INTEGER perf_frequency;
    QueryPerformanceFrequency(&perf_frequency);
    LARGE_INTEGER last_perf_counter;
    QueryPerformanceCounter(&last_perf_counter);
    double samples_due = 0.0; // Accumulated fractional samples owed to the audio output

    // Initial file scan
    files_in_dir = get_music_files_in_directory(current_dir);
    std::sort(files_in_dir.begin(), files_in_dir.end()); // Sort alphabetically

    // Main loop
    bool done = false;
    while (!done) {
        SDL_Event event;
        while (SDL_PollEvent(&event)) {
            ImGui_ImplSDL2_ProcessEvent(&event);
            if (event.type == SDL_QUIT)
                done = true;
            if (event.type == SDL_WINDOWEVENT && event.window.event == SDL_WINDOWEVENT_CLOSE && event.window.windowID == SDL_GetWindowID(window))
                done = true;
        }

        // Start the Dear ImGui frame
        ImGui_ImplOpenGL3_NewFrame();
        ImGui_ImplSDL2_NewFrame();
        ImGui::NewFrame();

        // Set viewport and display size for ImGui
        SDL_GL_GetDrawableSize(window, &display_w, &display_h);
        glViewport(0, 0, display_w, display_h);
        io.DisplaySize = ImVec2((float)display_w, (float)display_h);
        if (dpi_scale != 1.0f) {
            io.DisplayFramebufferScale = ImVec2(1.0f, 1.0f);
        } else {
            io.DisplayFramebufferScale = ImVec2(dpi_scale, dpi_scale);
        }

        // File Browser Window
        ImGui::Begin("Gigatron Music Player");
        ImGui::Text("Current Directory: %s", current_dir.c_str());

        if (ImGui::Button("Refresh")) {
            files_in_dir = get_music_files_in_directory(current_dir);
            std::sort(files_in_dir.begin(), files_in_dir.end());
            selected_file_idx = -1; // Deselect file on refresh
            music_playing = false; // Stop music on refresh
            audio_output->close();
            audio_output->init(SAMPLE_RATE); // Re-initialize audio output
        }
        ImGui::SameLine();
        if (ImGui::Button("Up Directory")) {
            size_t last_slash_pos = current_dir.find_last_of("/\\");
            if (last_slash_pos != std::string::npos && last_slash_pos > 0) { // Ensure not root and not empty
                current_dir = current_dir.substr(0, last_slash_pos);
                files_in_dir = get_music_files_in_directory(current_dir);
                std::sort(files_in_dir.begin(), files_in_dir.end());
                selected_file_idx = -1;
                music_playing = false;
                audio_output->close();
                audio_output->init(SAMPLE_RATE); // Re-initialize audio output
            }
        }
        ImGui::SameLine();
        if (ImGui::Button("Go to music_data_c")) {
            current_dir = "music_data_c";
            files_in_dir = get_music_files_in_directory(current_dir);
            std::sort(files_in_dir.begin(), files_in_dir.end());
            selected_file_idx = -1;
            music_playing = false;
            audio_output->close();
            audio_output->init(SAMPLE_RATE); // Re-initialize audio output
        }

        ImGui::Separator();
        ImGui::Text("Available Music Files (.c):");
        
        ImGui::BeginChild("File List", ImVec2(0, -ImGui::GetFrameHeightWithSpacing() * 6), true);
        for (size_t i = 0; i < files_in_dir.size(); ++i) {
            // Highlight .gbas.c files
            bool isGbasFile = files_in_dir[i].find(".gbas.c") != std::string::npos;
            if (isGbasFile) {
                ImGui::PushStyleColor(ImGuiCol_Text, ImVec4(0.0f, 0.8f, 0.0f, 1.0f)); // Green color for .gbas.c files
            }
            
            if (ImGui::Selectable(files_in_dir[i].c_str(), selected_file_idx == (int)i)) {
                selected_file_idx = i;
                snprintf(selected_file_path, sizeof(selected_file_path), "%s/%s", current_dir.c_str(), files_in_dir[i].c_str());
            }
            
            if (isGbasFile) {
                ImGui::PopStyleColor();
            }
        }
        ImGui::EndChild();

        ImGui::Separator();
        ImGui::Text("Selected File: %s", selected_file_path);
        
        // Playback controls
        if (ImGui::SliderFloat("Playback Speed", (float*)&playback_speed, 0.1f, 4.0f, "%.1f")) {
            rc_ratio_needs_update = true; // Mark for update if slider value changes
        }
        ImGui::InputScalar("Target Segments (0 for all)", ImGuiDataType_U32, &target_segment_count);
        
        if (ImGui::Button("Play Selected") && selected_file_idx != -1) {
            audio_output->close(); // Stop any current playback
            audio_output->init(SAMPLE_RATE); // Re-initialize audio output
            free_event_timeline(&g_timeline);
            free_parsed_music_data(parsed_music_data);
            init_parsed_music_data(parsed_music_data);
            load_and_play_music(selected_file_path, gt_state, audio_output, parsed_music_data, target_segment_count);
            build_event_timeline(parsed_music_data, &g_timeline, NULL);
            current_gigatron_frame_count = 0;
            music_playing = true;
            RC_RESET(&music_event_rc); // Reset counter value when new music starts
            rc_ratio_needs_update = true; // Ensure ratio is set when music starts
        }
        ImGui::SameLine();
        if (ImGui::Button("Stop Playback")) {
            audio_output->close();
            music_playing = false;
            free_parsed_music_data(parsed_music_data); // Clear music data
            init_parsed_music_data(parsed_music_data);
            free_event_timeline(&g_timeline);
        }
        
        // Status display
        ImGui::Separator();
        if (music_playing) {
            ImGui::TextColored(ImVec4(0.0f, 1.0f, 0.0f, 1.0f), "Status: Playing");
            ImGui::Text("Current Segment: %u / %u", g_current_segment_idx, parsed_music_data->actual_segment_count);
        } else {
            ImGui::TextColored(ImVec4(0.8f, 0.8f, 0.8f, 1.0f), "Status: Stopped");
        }
        
        ImGui::End();

        // Gigatron Registers Window
        ImGui::Begin("Gigatron Registers");
        ImGui::Text("Channel Registers:");
        ImGui::Separator();

        for (int i = 0; i < 4; ++i) {
            ImGui::PushID(i); // Unique ID for each channel's widgets
            ImGui::Text("Channel %d:", i);
            ImGui::Text("  OSC: %u", gt_state->ch[i].osc);
            ImGui::Text("  KEY: %u", gt_state->ch[i].key);
            ImGui::Text("  WAVX: %u", gt_state->ch[i].wavX);
            ImGui::Text("  WAVA: %u", gt_state->ch[i].wavA);
            ImGui::Separator();
            ImGui::PopID();
        }
        ImGui::End();

        // Music playback loop (if music is playing)
        if (music_playing) {
            // Only update RC_SET_RATIO if playback_speed has changed or music just started
            if (rc_ratio_needs_update) {
                RC_SET_RATIO(&music_event_rc, (unsigned int)(GIGATRON_FRAME_RATE_INT * playback_speed), SAMPLE_RATE * 100);
                rc_ratio_needs_update = false;
            }

            // Calculate elapsed time since last frame and accumulate samples owed
            LARGE_INTEGER current_perf_counter;
            QueryPerformanceCounter(&current_perf_counter);
            double elapsed_seconds = (double)(current_perf_counter.QuadPart - last_perf_counter.QuadPart) / (double)perf_frequency.QuadPart;
            last_perf_counter = current_perf_counter;
            samples_due += elapsed_seconds * SAMPLE_RATE;

            // Push as many complete buffers as the elapsed time demands
            while (samples_due >= BUFFER_SAMPLES) {
                gigatron_emu_update(gt_state, audio_buffer, BUFFER_SAMPLES);
                audio_output->play((char*)audio_buffer, BUFFER_SIZE);
                samples_due -= BUFFER_SAMPLES;

                RC_STEPS(&music_event_rc, BUFFER_SAMPLES);

                while (RC_GET_VAL(&music_event_rc) >= 1) {
                    RC_VAL_SUB(&music_event_rc, 1);
                    current_gigatron_frame_count++;
                    advance_timeline(gt_state, &g_timeline, current_gigatron_frame_count);
                    // 检查是否播完
                    if (g_timeline.play_pos >= g_timeline.size) {
                        music_playing = false;
                        samples_due = 0.0;
                        audio_output->close();
                        free_parsed_music_data(parsed_music_data);
                        init_parsed_music_data(parsed_music_data);
                        free_event_timeline(&g_timeline);
                        goto music_done;
                    }
                }
            }
            music_done:;
        } else {
            // Keep timer in sync while not playing so first frame after play doesn't over-push
            QueryPerformanceCounter(&last_perf_counter);
            samples_due = 0.0;
        }


        // Rendering
        ImGui::Render();
        const float clear_color_with_alpha[4] = { 0.45f, 0.55f, 0.60f, 1.00f }; // Default clear color
        glClearColor(clear_color_with_alpha[0], clear_color_with_alpha[1], clear_color_with_alpha[2], clear_color_with_alpha[3]);
        glClear(GL_COLOR_BUFFER_BIT);
        ImGui_ImplOpenGL3_RenderDrawData(ImGui::GetDrawData());
        SDL_GL_SwapWindow(window);
    }

    fprintf(g_log_file, "Gigatron Sound Emulator GUI stopped.\n");

    // Cleanup
    audio_output->close();
    ImGui_ImplOpenGL3_Shutdown();
    ImGui_ImplSDL2_Shutdown();
    ImGui::DestroyContext();
    SDL_GL_DeleteContext(gl_context);
    SDL_DestroyWindow(window);
    SDL_Quit();

    return 0;
}


int main(int argc, char* argv[]) {
    // Disable DPI scaling for the process
    SetProcessDPIAware();

    GigatronState gt_state;
    const char* music_file_path = NULL;
    const char* log_file_path = "emulator_log.txt"; // Default log file
    unsigned int target_segment_count = 0; // Default to 0, meaning play all segments
    bool verbose_logging = false; // Flag for verbose debug logging
    double playback_speed = 1.0; // Default playback speed

    init_parsed_music_data(&parsed_music_data); // Initialize global parsed_music_data

    // Parse command line arguments
    if (argc > 1) { // If there are command line arguments, parse them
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
    } else { // No command line arguments, run in GUI mode
        g_log_enabled = true; // Enable logging for GUI mode by default
        // Open log file BEFORE calling run_gui_mode
        g_log_file = fopen(log_file_path, "w");
        if (g_log_file == NULL) {
            fprintf(stderr, "Error: Could not open log file %s\n", log_file_path);
            return 1;
        }
        fprintf(g_log_file, "Starting Gigatron Emulator in GUI mode (no arguments).\n");
        fprintf(stdout, "Starting Gigatron Emulator in GUI mode...\n");
        fprintf(stdout, "Use the file browser to select .c music files for playback.\n");
        int result = run_gui_mode(&gt_state, const_cast<audio_output_t*>(&audio_output_winmm), &parsed_music_data);
        
        // Close log file after GUI mode exits
        if (g_log_file != NULL) {
            fclose(g_log_file);
            g_log_file = NULL;
        }
        return result;
    }
    
    g_log_enabled = verbose_logging; // Set global logging flag based on argument (only if not in GUI mode)

    // Open log file AFTER parsing command line arguments
    g_log_file = fopen(log_file_path, "w");
    if (g_log_file == NULL) {
        fprintf(stderr, "Error: Could not open log file %s\n", log_file_path);
        return 1;
    }

    fprintf(g_log_file, "Initializing Gigatron Sound Emulator...\n");

    // Initialize Gigatron emulator
    gigatron_emu_init(&gt_state);

    // Initialize WinMM audio output
    if (!audio_output_winmm.init(SAMPLE_RATE)) {
        fprintf(stderr, "Failed to initialize WinMM audio output.\n");
        return 1;
    }

    fprintf(g_log_file, "Gigatron Sound Emulator running.\n");

    // Music data handling
    if (music_file_path) {
        load_and_play_music(music_file_path, &gt_state, const_cast<audio_output_t*>(&audio_output_winmm), &parsed_music_data, target_segment_count);
        build_event_timeline(&parsed_music_data, &g_timeline, NULL);
        current_gigatron_frame_count = 0;

        // Initialize high-resolution timer
        LARGE_INTEGER frequency;
        QueryPerformanceFrequency(&frequency);
        LARGE_INTEGER last_perf_counter;
        QueryPerformanceCounter(&last_perf_counter);

        // Calculate target time per buffer based on desired playback speed
        double target_seconds_per_buffer = (double)BUFFER_SAMPLES / SAMPLE_RATE / playback_speed;
        LONGLONG target_ticks_per_buffer = (LONGLONG)(target_seconds_per_buffer * frequency.QuadPart);

        // Playback loop for parsed music data
        RATIO_CNTR music_event_rc;
        RC_SET_RATIO(&music_event_rc, (unsigned int)(GIGATRON_FRAME_RATE_INT * playback_speed), SAMPLE_RATE * 100);
        RC_RESET(&music_event_rc);

        // Loop until all timeline events are processed
        while (g_timeline.play_pos < g_timeline.size) {

            // Generate audio samples
            gigatron_emu_update(&gt_state, audio_buffer, BUFFER_SAMPLES);
            audio_output_winmm.play((char*)audio_buffer, BUFFER_SIZE);

            RC_STEPS(&music_event_rc, BUFFER_SAMPLES);

            while (RC_GET_VAL(&music_event_rc) >= 1) {
                RC_VAL_SUB(&music_event_rc, 1);
                current_gigatron_frame_count++;
                advance_timeline(&gt_state, &g_timeline, current_gigatron_frame_count);
            }

            // Pacing the main loop using high-resolution timer
            LARGE_INTEGER current_perf_counter;
            QueryPerformanceCounter(&current_perf_counter);
            LONGLONG elapsed_ticks = current_perf_counter.QuadPart - last_perf_counter.QuadPart;

            LONGLONG remaining_ticks = target_ticks_per_buffer - elapsed_ticks;

            if (remaining_ticks > 0) {
                LONGLONG remaining_ms = remaining_ticks * 1000 / frequency.QuadPart;
                if (remaining_ms > 0) {
                    Sleep((DWORD)remaining_ms);
                } else {
                    while (current_perf_counter.QuadPart - last_perf_counter.QuadPart < target_ticks_per_buffer) {
                        QueryPerformanceCounter(&current_perf_counter);
                    }
                }
            }
            last_perf_counter.QuadPart += target_ticks_per_buffer; // Advance target time
        }
    } else {
        fprintf(g_log_file, "No music file specified via command line. GUI mode handles this.\n");
    }

    fprintf(g_log_file, "Music finished. Stopping emulator.\n");
    
    // Cleanup
    free_event_timeline(&g_timeline);
    free_parsed_music_data(&parsed_music_data); // Free parsed music data
    audio_output_winmm.close();
    fprintf(g_log_file, "Gigatron Sound Emulator stopped.\n");

    // Close log file
    if (g_log_file != NULL) {
        fclose(g_log_file);
    }

    return 0;
}