#include <gigatron/sys.h>
#include <gigatron/sound.h>
typedef struct { const byte *base; unsigned phase,step; const byte *loop; } Voice;
#include "song.h"
#define REG(a) (*(volatile byte *)(a))
volatile byte ready, loops;
Voice voices[3];
byte active[3], shown[3];
static const byte ink[]={7,15,13};
static const byte top[]={27,54,81};
extern void refill(unsigned dst, Voice *v);

extern void rect(unsigned dst, unsigned ink, unsigned size);
#define BOX(x,y,w,h,c) rect(makew(videoTable[0]+(y),(x)),c,makew(h,w))
static void text(int y, int ink, const byte *glyphs, int width)
{
    int i, j;
    for (i=0;i<width;i++)
        for (j=0;j<5;j++)
            if (glyphs[i] & (128>>j)) BOX((160-width)/2+i,y+j,1,1,ink);
}

extern void change(unsigned y, unsigned old, unsigned next, unsigned color);

int main(void)
{
    unsigned i, dst=0x700, row=0, pos=0;
    int left=0;
    unsigned lane=0;
    const byte *event=patterns;
    SYS_SetMode(3);
#ifdef DST_BLACK
    BOX(0,0,160,120,0);
#else
    BOX(0,0,160,120,16);
    text(5,63,title,sizeof(title));
    text(14,60,artist,sizeof(artist));
    text(110,63,info,sizeof(info));
    for(i=0;i<3;i++){
        unsigned j,y=top[i];
        BOX(4,y,5,20,ink[i]);
        BOX(12,y-1,141,22,0);
        for(j=0;j<28;j++) BOX(13+5*j,y,4,20,63);
        for(j=1;j<=48;j++)
            if(sharp[j]) BOX(keyX[j],y,3,12,0);
    }
#endif
    for(i=0;i<3;i++) voices[i]=notes[0];
#if DST_MODE == 2 && !defined(DST_LINEAR)
    SYS_SetMode(DST_MODE);
#endif
    sound_enable_all_channels();
    for(i=1;i<=4;i++){
#ifdef DST_LINEAR
        REG(i*256+250)=i==4?127:0;
#else
        REG(i*256+250)=i==4?127:64;
#endif
        REG(i*256+251)=i-1;
        REG(i*256+252)=REG(i*256+253)=0;
        REG(i*256+254)=REG(i*256+255)=0;
    }
    for(i=0;i<256;i++) REG(0x700+i)=45;
    REG(0x1fb)=REG(0x1fe)=REG(0x1ff)=0;
#ifndef DST_LINEAR
    REG(0x1fa)=64;
#endif
    for(;;){
        if(left<=0){
            if(!row){
                if(pos==sizeof(order)){pos=0;loops++;}
                event=patterns+192*order[pos++];
            }
            for(i=0;i<3;i++){
                byte id=*event++;
                if(id){voices[i]=notes[id];active[i]=pitch[id];}
            }
            lane=0;
            row=(row+1)&63;
            left+=ROW_TICKS;
        }
        left-=BLOCK_TICKS;
        soundTimer=255;
        if(!ready){
            ready=1;
#ifdef DST_LINEAR
            REG(0x1fc)=REG(0x2fc)=REG(0x3fc)=64;
#elif defined(DST_BLACK)
            REG(0x1fc)=REG(0x2fc)=REG(0x3fc)=32;
#endif
            REG(0x1fd)=REG(0x2fd)=REG(0x3fd)=DST_MODE;
#if DST_MODE == 1
            SYS_SetMode(1);
#endif
        }
        refill(dst,voices);
#ifndef DST_BLACK
        /* Reserve the last block for sequencing. Give the first three
           blocks one lane each, then check sample ends only with slack. */
        if(left>BLOCK_TICKS && (left>ROW_TICKS-BLOCK_TICKS*4-1 || ((REG(0x1ff)^dst)&128))){
            unsigned old=shown[lane], next=active[lane];
#ifdef DST_LINEAR
            if(voices[lane].base==raw) next=0;
#else
            if(lane!=2 && voices[lane].base<raw+272) next=0;
#endif
            if(old!=next){
                change(videoTable[0]+top[lane],old,next,ink[lane]);
                shown[lane]=next;
            }
            if(++lane==3) lane=0;
        }
#endif
        dst^=128;
    }
}
