/* 128K7: the ROM consumes one wavetable bin per four scanlines. */
#include <gigatron/sys.h>
#include <gigatron/sound.h>

#include "pcm.h"
#define REG(a) (*(volatile byte *)(a))
volatile byte ready, loops;
extern void refill(const byte *src, unsigned size);
extern void rect(unsigned dst, unsigned ink, unsigned size);
#define BOX(x,y,w,h,c) rect(makew(videoTable[0]+(y),(x)),c,makew(h,w))
static void text(int y, int ink, const byte *glyphs, int width)
{
    int i, j;
    for (i=0;i<width;i++)
        for (j=0;j<5;j++)
            if (glyphs[i] & (128>>j)) BOX((160-width)/2+i,y+j,1,1,ink);
}

static void show(void)
{
    int i;
    BOX(0,0,160,120,16);
    BOX(8,9,144,1,ACCENT);
    text(17,63,title,sizeof(title));
    text(28,ACCENT,artist,sizeof(artist));
    for (i=0;i<144;i++) {
        int h=peaks[i];
        BOX(i+8,62-h,1,h*2+1,i%4 ? ACCENT : 57);
    }
    text(95,63,info,sizeof(info));
    BOX(8,107,144,1,ACCENT);
}

int main(void)
{
    unsigned i;
    SYS_SetMode(2);
    show();
    sound_enable_all_channels();
    for (i=1; i<=4; ++i) {
        REG(i*256+250)=127;
        REG(i*256+252)=REG(i*256+253)=0;
    }
    for (i=0; i<64; i++) REG(0x700+i*4)=32;
    REG(0x1fb)=0;
    REG(0x1fe)=REG(0x1ff)=0;
    REG(0x1fa)=64;
    soundTimer=255;
    loops=0;
    REG(0x1fd)=4;
    ready=1;
    for (;;) {
        refill(first,sizeof(first));
        refill(second,sizeof(second));
        loops++;
    }
}
