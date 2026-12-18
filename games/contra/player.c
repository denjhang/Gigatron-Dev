/* Outdoor player poses from the supplied US disassembly, banks 2 and 7.
   The flat backdrop isolates the sprite. No level geometry is assumed. */
#include <gigatron/sys.h>
#include <gigatron/libc.h>
#include "poses.h"

extern void rect_copy(unsigned dst, unsigned src, unsigned wh);
extern void rect_fill(unsigned dst, unsigned ink, unsigned wh);

#define PAPER 0x10
#define FLOOR 108
byte cx, feet, pose, face, ticks, ready;
static byte walk, spin, air, previous, jump_left;
static int velocity, elevation;
static unsigned last_dst, last_size;

static void update(byte keys)
{
    byte moving = keys & (buttonRight | buttonLeft);
    if (moving == (buttonRight | buttonLeft)) moving = 0;
    if (moving) {
        face = moving == buttonLeft;
        if (face && cx > 18) cx--;
        if (!face && cx < (SCALE == 2 ? 238 : 142)) cx++;
    }
    if (!air && (keys & buttonA) && !(previous & buttonA)) {
        air = 1;
        jump_left = face;
        velocity = -1040; /* $fbf0 as signed 8.8 */
        spin = 0;
        walk = 0;
    }
    previous = keys;
    if (air) {
        velocity += 0x23;
        elevation -= velocity;
        if (elevation <= 0) {
            elevation = 0;
            air = 0;
        } else {
            pose = curl[spin / 5];
            if (++spin == 20) spin = 0;
            return;
        }
    }
    if (!moving) {
        walk = 0;
        pose = small_pose[(keys & buttonDown) ? 2 : (keys & buttonUp) ? 1 : 0];
    } else {
        byte seq = (keys & buttonUp) ? 2 : (keys & buttonDown) ? 3 :
                   (keys & buttonB) ? 1 : 0;
        pose = running[seq][walk >> 3];
        if (++walk == 48) walk = 0;
    }
}

static void draw(void)
{
    byte index = pose + ((air ? jump_left : face) ? 26 : 0);
    byte w = widths[index], h = heights[index];
    int x = (SCALE == 2 ? 16 + (cx >> 1) : cx) - (w >> 1);
    unsigned dst, size;
    feet = FLOOR - ((elevation >> 8) / SCALE);
    /* The extracted PNGs have tight bounds. Anchor the tucked poses at
       the player's centre and keep grounded feet on the same row. */
    dst = makew(8 + feet - (air ? 17 / SCALE + (h >> 1) : h), x);
    size = makew(h, w);
    if (last_size) rect_fill(last_dst, PAPER, last_size);
    rect_copy(dst, addresses[index], size);
    last_dst = dst;
    last_size = size;
}

int main(void)
{
    byte frame;
    SYS_SetMode(2);
    cx = SCALE == 2 ? 128 : 80;
    rect_fill(0x0800, PAPER, 0x78a0);
    if (SCALE == 2) {
        rect_fill(0x0800, 0, 0x7810);
        rect_fill(0x0890, 0, 0x7810);
    }
    frame = frameCount;
    for (;;) {
        byte keys;
        while (frame == frameCount) {}
        frame = frameCount;
        keys = ~buttonState;
        update(keys);
        draw();
        ticks++;
        ready = 1;
    }
}
