#ifndef MUSIC_DATA_H
#define MUSIC_DATA_H

#include <stdint.h>

// This structure represents a single music event:
// adr: Gigatron register address or special command (1 for wait, 2 for loop)
// dat: Data to write to the register, or value for the command
typedef struct {
    uint16_t adr;
    uint8_t dat;
} MusicEvent;

// Declare the music data array and its length
extern const MusicEvent bwv881p_music_data[];
extern const unsigned int bwv881p_music_data_len;

#endif // MUSIC_DATA_H