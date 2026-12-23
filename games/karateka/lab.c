/* Stock 128K7S8 dual-fighter compositor and music audition.
   This is a rendering load test. It does not implement the campaign AI. */
#include <gigatron/sys.h>
#include <gigatron/sound.h>
#include "lab.h"

extern void sync_wave(void);
extern void stamp(unsigned dst,unsigned src,unsigned size);
extern void present(unsigned table);
extern void number(unsigned src);
extern unsigned refill(unsigned stream,unsigned dest);
volatile byte shown, missed, track, soundTick, front, ready;
static byte request,previous,sceneTick,attack,height,freeze,slice,gap;
static unsigned cursor,remaining,dst2,src2,width;

static void selectSong(byte n)
{
    byte index;
    track=n;
    cursor=starts[n-FIRST];
    remaining=blocks[n-FIRST];
    gap=0;
    number(0x77a0+(n<10 ? 0 : n<20 ? 4 : n<30 ? 8 : 12));
    index=n<10 ? n : n<20 ? n-10 : n<30 ? n-20 : n-30;
    number(0x77a0+4*index+0x8000);
}

static void controls(void)
{
    byte buttons=~buttonState;
    byte pressed=buttons & ~previous;
    previous=buttons;
    if(pressed & buttonRight) request=1+(track==LAST ? FIRST : track+1);
    if(pressed & buttonLeft) request=1+(track==FIRST ? LAST : track-1);
    if(pressed & buttonStart) request=track+1;
    if((buttons & (buttonA|buttonB))==(buttonA|buttonB) && (pressed & (buttonA|buttonB))) {
        freeze=!freeze;
        request=track+1;
    }
    if(request) {gap=1;remaining=4;cursor=GAP;}
}

static void prepare(void)
{
    unsigned base=front ? 0x4600 : 0x9000;
    byte a=0,b=0;
    byte x=sceneTick<20 ? sceneTick : 40-sceneTick;
    byte p=18,g=76;
    if(!sceneTick) {
        byte keys=~buttonState;
        attack=(attack+1)&3;
        if(keys & buttonA) attack=0;
        if(keys & buttonB) attack=2;
        if(++height==3) height=0;
        if(keys & buttonUp) height=0;
        if(keys & buttonDown) height=2;
    }
    if(x>=6) {
        byte pose=x<11 ? 1 : x<15 ? 2 : 3+height;
        if(attack>=2) pose=x<12 ? 1 : 6+height;
        if(attack&1) b=pose;
        else a=pose;
    }
    if(attack&1) {
        dst2=base+g-x;src2=tile[9+b];
    } else {
        dst2=base+p+x;src2=tile[a];
    }
    /* Start and finish on guard. Every update includes the old ink
       from this page, two movements ago, plus the leading edge. */
    if(x<9) {
        byte shift=attack&1 ? 9 : 4;
        dst2+=shift;
        src2+=shift;
        width=34;
    } else width=48;
    if(++sceneTick==40)sceneTick=0;
    slice=0;
}

int main(void)
{
    byte last,now;
    unsigned phase=0,half=0x700;
    SYS_SetMode(3);
    sound_enable_all_channels();
    channel1.wavA=channel2.wavA=channel3.wavA=channel4.wavA=127;
    channel1.keyW=0;
    channel1.wavX=0;
    shown=missed=soundTick=front=sceneTick=previous=freeze=request=0;
    soundTimer=255;
    selectSong(FIRST);
    attack=3;
    height=2;
    stamp(0x4612,tile[0],0x2230);
    stamp(0x464c,tile[9],0x2230);
    stamp(0x9012,tile[0],0x2230);
    stamp(0x904c,tile[9],0x2230);
    prepare();
    stamp(dst2,src2,0x2200+width);
    slice=6;
    for(now=0;now<64;++now)soundTable[now*4]=32;
    *(volatile byte*)0x1fe=0;
    *(volatile byte*)0x1ff=0;
    channel1.wavA=64;
    ready=1;
    sync_wave();
    last=frameCount;
    for(;;) {
        if(gap && !remaining && !freeze && slice==6 && videoY>=160 && videoY<185 && !(videoY&1)) {
            ready=0;
            channel1.keyH=0;
            *(volatile byte*)0x1ff=0;
            selectSong(request ? request-1 : track==LAST ? FIRST : track+1);
            request=0;
            half=0x700;
            ready=1;
            sync_wave();
            continue;
        }
        if(remaining) {
            cursor=refill(cursor,half);
            half^=128;
            if(!--remaining) {
                if(!gap) {cursor=GAP;remaining=64;gap=1;}
            }
        }
        now=frameCount;
        if(now!=last) {
            if((byte)(now-last)!=1)missed++;
            last=now;
            if(previous || buttonState!=255) controls();
            soundTimer=255;
            soundTick++;
            phase+=521;
            if(phase>=1250) {
                phase-=1250;
                if(slice!=6)missed++;
                front^=1;
                present(front ? 0xf700 : 0xf600);
                shown++;
                prepare();
                continue;
            }
        }
        if(slice<6) {
            stamp(dst2,src2,width+(slice<5?0x600:0x400));
            dst2+=0x600;src2+=0x600;
            slice++;
        }
    }
}
