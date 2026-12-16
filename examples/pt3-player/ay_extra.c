/* One FF-delimited PSG frame per tick. The original AY writes are packed
   by ay_extra.py; mixing and the manual Buzz octave stay in pt3.s. */
#include <gigatron/sys.h>
#include <string.h>
#include "voice.h"
#include "extra.h"

extern const byte volume_table[];
extern byte loops, shape, attack, slow_level, sync_interval, env_count, noise_gain;
extern unsigned slow_phase;
extern int env_base, env_slide, env_add, noise_period;
extern unsigned pt_buzz(void);
extern byte pure_n, retrigger, env_noise, slow_half, slow_live;
extern void pt_output(unsigned buzz);

/* Even a reference offset can straddle $xxff, where DEEK wraps. */
#define LE(p) makew((p)[1], (p)[0])
static const byte *cursor, *resume;
static unsigned remaining;
static byte copied, regs[14];
extern const byte *pt_unpack(const byte *src, unsigned mask, byte *dst);

static void restart(void)
{
    remaining = LE(extra_data);
    cursor = extra_data + 258;  /* count and 128 common register masks */
    copied = 0;
    memset(regs, 0, sizeof(regs));
    shape = attack = slow_level = sync_interval = env_count = 0;
    slow_phase = env_slide = env_add = 0;
}

void extra_begin(void)
{
    loops = 0;
    restart();
}

static void read_frame(void)
{
    const byte *p = cursor;
    unsigned code = *p++, mask;
    if (code >= 192) {
        /* Only literal frames can be referenced, so no return stack. */
        copied = code - 191;
        resume = p + 2;
        p = extra_data + LE(p);
        code = *p++;
    }
    if (code < 128) {
        const byte *lookup = extra_data + 2 + 2 * code;
        mask = LE(lookup);
    } else {
        mask = makew(code & 63, *p);
        p++;
    }
    /* Register writes are strictly increasing. R13 is an event, not just
       a value: even consecutive identical shapes restart the envelope. */
    if (mask) p = pt_unpack(p, mask, regs);
    if (mask & 0x2000) {
        retrigger = slow_live = 1;
        shape = regs[13];
        attack = shape & 4;
        slow_level = attack ? 0 : 31;
        slow_phase = slow_half = 0;
    }
    cursor = copied && !--copied ? resume : p;
}

void extra_tick(void)
{
    Voice *v;
    unsigned mixer, gain;
    byte *period = regs, *volume = regs + 8;
    if (!remaining) {
        loops++;  /* last packet was committed by the caller */
        restart();
    }
    remaining--;
    read_frame();
    pure_n = env_noise = noise_gain = 0;
    noise_period = regs[6] & 31;
    env_base = LE(regs + 11);
    mixer = regs[7];
    for (v = voices; v < voices + 3; v++) {
        v->period = makew(period[1] & 15, period[0]);
        period += 2;
        /* Same gate flags as pt_instrument: 1 = envelope with tone,
           2 = envelope without tone. Sum all gates of the shared noise. */
        if (*volume & 16) {
            v->buzz = (mixer & 1) + 1;
            gain = 38;
        } else {
            v->buzz = 0;
            gain = volume_table[240 + (*volume & 15)];
        }
        v->level = gain;
        v->gates = (((~mixer & 9) << 4) | (v->buzz ? 4 : 0));
        if (!(mixer & 8)) {
            if (v->buzz) env_noise++;
            else {
                if (mixer & 1) pure_n += gain;
                if (!(mixer & 1) && v->period < 56) {
                    noise_gain += (gain + 1) >> 1;
                } else {
                    noise_gain += gain;
                    if (!(mixer & 1))
                        gain = v->period < 112 ? gain - (gain >> 2) : (gain + 1) >> 1;
                }
            }
        }
        v->gain = mixer & 1 ? 0 : gain;
        mixer >>= 1;
        volume++;
    }
    gain = (voices[0].buzz || voices[1].buzz || voices[2].buzz || slow_live) ? pt_buzz() : 0;
    pt_output(gain);
}
