#include <string.h>
#include <gigatron/libc.h>
#include <gigatron/sys.h>
#include "panorama.h"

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

int main(void)
{
    byte sky = 0, hills = 0, town = 0, pier = 0;
    byte tick = 0, paused = 0, last = 0, keys, phase = 0;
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
    SYS_SetMode(1);
    for (;;) {
        keys = ~buttonState;
        if (keys & ~last & buttonStart) paused ^= 1;
        last = keys;
        if (keys & buttonLeft) direction = -1;
        if (keys & buttonRight) direction = 1;
        if (paused) {
            _wait(1);
            continue;
        }
        if (!(tick & 1)) {
            if ((keys & buttonUp) && tilt > 0) tilt--;
            if ((keys & buttonDown) && tilt < 2 * MARGIN) tilt++;
            pier += direction;
        }
        if (!(tick & 3)) town += direction;
        if (!(tick & 7)) hills += direction;
        if (!(tick & 15)) sky += direction;

        /* The ROM accumulates dX, so each band cancels the preceding one. */
        table[2 * tilt + 1] = sky;
        DX(22) = hills - sky;
        DX(59) = town - hills;
        if (!(tick & 3)) {
            phase = (tick >> 2) & 15;
            memcpy(water, ripple[phase], 48);
            DX(82) = hills + wave[phase] - town;
        }
        DX(106) = pier - hills - wave[(phase + 2) & 15];
        _wait(1);
        memcpy(videoTable, table + 2 * tilt, ROWS * 2);
        table[2 * tilt + 1] = 0;
        tick++;
    }
}
