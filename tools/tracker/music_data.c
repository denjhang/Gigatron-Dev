#include <stdint.h>

// This structure represents a single music event:
// adr: Gigatron register address or special command (1 for wait, 2 for loop)
// dat: Data to write to the register, or value for the command
typedef struct {
    uint16_t adr;
    uint8_t dat;
} MusicEvent;

// Example music data array (replace with actual bwv881p.gbas.c content later)
// This is a placeholder for demonstration.
// Format: {address, data}, {address, data}, ...
const MusicEvent bwv881p_music_data[] = {
    // Example: Set channel 0 waveform to Triangle (1) and amplitude to 30
    {0x01FB, 0x01}, // Channel 0, adrWavX = Triangle
    {0x01FA, 0x1E}, // Channel 0, adrWavA = 30

    // Example: Play C4 on channel 0
    // FNUM for C4 (assuming FNUM_TABLE index 36 for C4)
    // FNUM_TABLE[36] = 0x0103 (example value)
    // adrFnumL = 0x0103 & 0x7F = 0x03
    // adrFnumH = 0x0103 >> 7 = 0x02
    {0x01FC, 0x03}, // Channel 0, adrFnumL = 0x03
    {0x01FD, 0x02}, // Channel 0, adrFnumH = 0x02

    {1, 60}, // Wait for 60 frames (example)

    // Example: Turn off channel 0
    {0x01FC, 0x00}, // Channel 0, adrFnumL = 0x00
    {0x01FD, 0x00}, // Channel 0, adrFnumH = 0x00
    {0x01FA, 0x00}, // Channel 0, adrWavA = 0 (mute)

    {1, 30}, // Wait for 30 frames

    // Add more music events here...
    // For now, a simple loop to demonstrate
    {2, 0}, // Loop command (adr=2, dat=0 indicates loop start/end)
    {0, 0}  // End of music data marker
};

const unsigned int bwv881p_music_data_len = sizeof(bwv881p_music_data) / sizeof(MusicEvent);