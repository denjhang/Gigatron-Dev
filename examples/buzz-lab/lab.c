#include <gigatron/sys.h>
#include <gigatron/sound.h>
#include "tables.h"
typedef unsigned char u8;
extern void wave_full(const u8 *);
extern void wave_patch(const u8 *);
volatile u8 section, measuring;
#define REG(addr) (*(volatile u8 *)(addr))

static void next_frame(void)
{
    u8 f = frameCount;
    while (f == frameCount) {}
}

int main(void)
{
    unsigned i;
    u8 s, phase, a, x, level;
    sound_enable_all_channels();
    SYS_SetMode(1);
    for (i = 1; i <= 4; i++) {
        REG(i*256+250) = 127;
        REG(i*256+252) = REG(i*256+253) = 0;
    }
    for (;;) for (s = 1; s <= 6; s++) {
        section = 0;
        REG(0x1fa) = 127;
        if (s >= 5) wave_full(waves);
        for (i = 0; i < 30; i++) next_frame();
        REG(0x1fe) = REG(0x1ff) = 0;
        REG(0x1fc) = 56; REG(0x1fd) = 2; /* step 312 */
        phase = 0;
        section = s;
        for (i = 0; i < 360; i++) {
            soundTimer = 255;
            level = sweep[i % 300];
            a = 72; x = 3;
            if (s == 2) a = 64 + level;
            if (s == 3) x = 3 + ((level >> 1) << 2);
            if (s == 4) {
                a = 64 + (level >> 1);
                x = 3 + ((level >> 2) << 2);
            }
            if (s >= 5) {
                a = 64; x = 1;
                if ((i * 32 / 300 & 31) != phase) {
                    phase = (phase + 1) & 31;
                    measuring = s;
                    if (s == 5) wave_full(waves + phase * 64);
                    else wave_patch(patches + phase * 8);
                    measuring = 0;
                }
            }
            REG(0x1fb) = x;
            REG(0x1fa) = a;
            next_frame();
        }
    }
}
