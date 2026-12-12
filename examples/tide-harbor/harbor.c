#include <string.h>
#include <gigatron/libc.h>
#include <gigatron/sound.h>
#include "panorama.h"

extern const byte *evening_tide[];

#define MARGIN 10
#define ROWS 120
#define DX(y) table[2 * (MARGIN + (y)) + 1]

/* A movable 120-row window. Pad it with copies of the sky and pier pages. */
static byte table[2 * (ROWS + 2 * MARGIN)];
static const signed char wave[16] = { 0, 1, 2, 2, 3, 2, 1, 0, 0, -1, -2, -2, -3, -2, -1, 0 };

static void unpack(void)
{
    const byte *src = image;
    byte *dst = &screenMemory[0][0];
    int y, x, n;
    for (y = 0; y < ROWS; y++) {
        for (x = 0; x < 256; x += n) {
            byte packet = *src++;
            n = packet & 127;
            if (packet & 128) {
                SYS_SetMemory(n, *src++, dst);
            } else {
                memcpy(dst, src, n);
                src += n;
            }
            dst += n;
        }
    }
    for (y = -MARGIN; y < ROWS + MARGIN; y++) {
        table[2 * (y + MARGIN)] = 8 + (y < 0 ? 0 : y >= ROWS ? ROWS - 1 : y);
    }
}

/* Only touch the coloured core and rays. Coordinates are in the panorama,
   not the viewport, so both the stars and the lamps follow their layers. */
static void beacon(int x, int phase)
{
    static const byte glow[] = { 27,27,43,47,63,63,47,43 };
    static const byte ray[]  = { 38,43,43,27,47,47,27,43 };
    byte c = glow[phase];
    SYS_SetMemory(12, ray[phase], &screenMemory[64][x - 16]);
    SYS_SetMemory(4, c, &screenMemory[63][x - 2]);
    SYS_SetMemory(4, c, &screenMemory[64][x - 2]);
}

static void star(int x, int y, int phase)
{
    static const byte shine[] = { 37,41,43,47,63,47,43,41 };
    byte c = shine[phase & 7];
    screenMemory[y][x - 1] = screenMemory[y][x + 1] = c;
    screenMemory[y - 1][x] = screenMemory[y + 1][x] = c;
}

static void sync_frame(int music)
{
    _wait(1);
    /* The last segment accepts the next loop even with the view paused.
       midi_play(0) retains the next event time; park its clock while off
       to avoid catching up a long mute in a burst on restart. */
    if (music) midi_chain(evening_tide);
    else frameCount = 0;
}

int main(void)
{
    byte sky = 0, hills = 0, town = 0, pier = 0;
    byte tick = 0, paused = 0, last = 0, keys, phase = 0, music = 1;
    int direction = 1, tilt = MARGIN, i;
    byte *water = &DX(82);
    static byte ripple[16][48];
    SYS_SetMode(3);
    unpack();
    /* Precompute dX for each pair of water rows. Between pairs the ROM
       keeps its previous X, so the other three bytes are page, zero, page. */
    for (i = 0; i < 16; i++) {
        int j;
        for (j = 0; j < 12; j++) {
            byte *p = ripple[i] + 4 * j;
            p[0] = wave[(i + j * 6) & 15] - wave[(i + j * 6 + 10) & 15];
            p[1] = 8 + 83 + j * 2;
            p[2] = 0;
            p[3] = 8 + 84 + j * 2;
        }
    }
    sound_enable_all_channels();
    sound_reset(1);
    sound_sine_waveform(2);
    /* Start the score's clock after loading, not at the first unpacked row. */
    frameCount = 0;
    midi_play(evening_tide);
    SYS_SetMode(1);
    for (;;) {
        keys = ~buttonState;
        if (keys & ~last & buttonStart) paused ^= 1;
        if (keys & ~last & buttonA) {
            music ^= 1;
            frameCount = music ? 255 : 0;
            midi_play(music ? evening_tide : 0);
        }
        last = keys;
        if (keys & buttonLeft) direction = -1;
        if (keys & buttonRight) direction = 1;
        if (paused) {
            sync_frame(music);
            continue;
        }
        if (!(tick & 1)) {
            if ((keys & buttonUp) && tilt > 0) tilt--;
            if ((keys & buttonDown) && tilt < 2 * MARGIN) tilt++;
            town += direction;
        }
        pier += direction;
        if (!(tick & 3)) hills += direction;
        if (!(tick & 7)) sky += direction;
        if ((tick & 15) == 1) beacon(114, (tick >> 4) & 7);
        if ((tick & 15) == 9) beacon(242, ((tick >> 4) + 4) & 7);
        if ((tick & 7) == 3) {
            star(19, 8, tick >> 3);
            star(177, 5, (tick >> 3) + 2);
        }
        if ((tick & 7) == 7) {
            star(105, 15, (tick >> 3) + 4);
            star(220, 12, (tick >> 3) + 6);
        }

        /* The ROM accumulates dX, so each band cancels the preceding one. */
        table[2 * tilt + 1] = sky;
        DX(22) = hills - sky;
        DX(59) = town - hills;
        if (!(tick & 3)) {
            phase = (tick >> 2) & 15;
            memcpy(water, ripple[phase], 48);
        }
        DX(82) = hills + wave[phase] - town;
        DX(106) = pier - hills - wave[(phase + 2) & 15];
        sync_frame(music);
        memcpy(videoTable, table + 2 * tilt, ROWS * 2);
        table[2 * tilt + 1] = 0;
        tick++;
    }
}
