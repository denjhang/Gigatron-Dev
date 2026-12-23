/* Structured recovery of $6400..$653B. All fields wrap modulo 256.
 * The two animation streams share one actor but have separate cursors.
 * No 6502 registers, video memory or simulated CPU cycles are needed. */
#ifndef KARATEKA_MOTION_H
#define KARATEKA_MOTION_H
#include <stdint.h>

typedef struct {
    uint8_t lower, upper, x, reserved[2], legs, arms, leg_step, arm_step;
    uint8_t move, height, strike, facing, other[2], stance;
} Fighter;

static void advance_fighter(Fighter *f, uint8_t distance, uint8_t *attacks,
                            const uint8_t *legs, const uint8_t *travel, const uint8_t *arms) {
    uint8_t level=(f->height&128) ? 0 : (f->height==1 ? 2 : 1);
    f->strike=255;
    while(f->leg_step) {
        f->legs+=f->leg_step;
        /* Reverse playback undoes the displacement of the previous frame. */
        uint8_t dx=(f->leg_step&128) ? -travel[(uint8_t)(f->legs+1)] : travel[f->legs];
        f->x+=(f->facing&128) ? -dx : dx;
        uint8_t id=legs[f->legs];
        switch(id) {
        case 0x80:
            ++*attacks;
            f->lower=f->upper=2+level;
            f->arms++;
            f->strike=level;
            return;
        case 0x81:
            f->arms=0x39;
            f->arm_step=1;
            if(f->move&128) {
                f->legs=f->arms=5;
                f->leg_step=1;
            } else if(f->move && distance>=8) {
                f->legs=0x39;
                f->leg_step=1;
            } else {
                f->legs=0x3a;
                f->leg_step=255;
                f->x+=2*f->facing;
            }
            continue;
        case 0x82:
            f->arms=0x39;
            f->legs=0x30;
            f->leg_step=255;
            continue;
        case 0x83:
            f->legs=f->arms=0;
            continue;
        case 0xff: f->leg_step=0; break;
        default: if(id<128) f->lower=id;
        }
        break;
    }
    if(f->arm_step) {
        f->arms+=f->arm_step;
        uint8_t id=arms[f->arms];
        if(id==0x84 || id==0x86) {
            ++*attacks;
            f->strike=(id==0x84 ? 3 : 6)+level;
            f->upper=19+f->strike;
        } else if(id==255) f->arm_step=0;
        else if(id<128) f->upper=id;
    }
}
#endif
