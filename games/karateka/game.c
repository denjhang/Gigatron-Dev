/* Native vCPU7 front end. Only the renderer and input depend on the GT. */
#include <gigatron/sys.h>
#include <stdint.h>
#include <gigatron/sound.h>
#include "assets.h"
extern void video_table(unsigned src);
extern void bank_stamp(unsigned dst,unsigned src,unsigned size);
extern void cache_note(unsigned src,unsigned edges,unsigned dst);
extern void short_wave(unsigned src);
extern void play_samples(unsigned src,unsigned count,unsigned packed);
extern void load_more(void);
extern unsigned play_music(unsigned p,unsigned keys);
extern void sync_wave(void);
extern void silence_wave(void);
extern void fill(unsigned dst,unsigned value,unsigned size);
#if CARD
#include "card.h"
#define HOT __near
extern void lock_output(void);
extern volatile __near byte video_ticks;
#define VIDEO_TICK video_ticks
#else
#define VIDEO_TICK frameCount
#define HOT
#endif
volatile HOT byte tune,playing,aborted;
/* Only directions, A, B and Start belong to the game. */
#define GAME_KEYS (buttonLeft|buttonRight|buttonUp|buttonDown|buttonA|buttonB|buttonStart)
#define READ_PAD() ((~serialRaw)&GAME_KEYS)
static HOT byte cached,mechanism,waited,interruptMask;
static void listen(byte n){
#if !CARD
    const unsigned *p=preloads+loadpos[n];
    if(*p){cached=0;mechanism=0;}
    while(*p){cache_note(p[0],p[1],p[2]);p+=3;}
#endif
    waited=1;
    tune=n;
    channel1.keyW=0;
    *(volatile byte*)0x1fe=0;
    *(volatile byte*)0x1ff=0;
    silence_wave();
    soundTimer=255;
    channel1.wavA=64;
    playing=1;
#if CARD
    /* The full effect PCM is also resident in bank 2. Reuse the
       original phase and all sample blocks, without an SD command. */
    if(n>=16&&n<=22){
        sync_wave();
        play_samples(sampleData[n-16],blocks[n-16],0);
    }else pcm_sd(n);
#else
    sync_wave();
    if(n>=16&&n<37)play_samples(sampleData[n-16],blocks[n-16],n>=23);
    else if(play_music(scores[n],interruptMask))aborted=1;
#endif
    channel1.keyW=0;
    playing=0;
    channel1.wavA=64;
    if((~buttonState)&interruptMask)aborted=1;
}
extern void load_art(void);
extern void background(unsigned ptr,unsigned rows,unsigned dst);
extern void paint(int shift,unsigned sprite,unsigned page);
extern void stamp(unsigned dst,unsigned src,unsigned size);
extern void fill(unsigned dst,unsigned value,unsigned size);
extern void copy_fighter(uint8_t *dst,uint8_t *src);
#include "world.h"

volatile HOT byte shown,late,ready,front,unknown,screen;
static HOT byte oldp,oldg,quick,hall,cliff,pan,barsDirty,room,before;
#if CARD
extern HOT byte valid[2],heroL[2],heroH[2],foeL[2],foeH[2],gap[2],look[2];
#else
static byte valid[2],heroL[2],heroH[2],foeL[2],foeH[2],gap[2],look[2];
#endif
static const byte shifts[16]={0,0,0,0,0,0,2,5,8,11,14,16,19,22,25,26};
static HOT unsigned phase;
static HOT byte previous,last,mask;
#if CARD
extern void badge(void);
static void legend(void){
    badge();
    stamp(0x1f04,0x1f20,0x051c);
    fill(0x1f20,0,0x0520);
}
static const byte headRows[]={124,0,124,0,31,0,32,0,33,0,34,0,35,0,124,0,124,0};
static const unsigned lamps[]={0x210c,0x2104,0x2308,0x1f08,0x211f,0x2116};
static const byte switches[]={1,2,4,8,64,128};
static void guide(void){
    byte i;
    for(i=0;i<6;++i)
        fill(lamps[i],(padMove&switches[i])?(i<4?63:i==4?61:31):21,0x0103);
}
static void header(void){
    if(demo)stamp(0x100,(unsigned)headRows,0x0112);
}

#endif

/* Sample videoY once. Two volatile reads can straddle the wrap from
   vertical blank to line zero. $c1..$cf odd leaves time for all 120 rows. */
#define WAIT_BLANK() do{}while((*(volatile HOT byte*)9&0xf1)!=0xc1)
static void hide(void){
    ready=0;
    fill(0x7c00,0,0x01a0);
    WAIT_BLANK();
#if CARD
    bank_stamp(0x100,blackTable,0x01f0);
#else
    video_table((unsigned)blackTable);
#endif
}
static void save_edge(unsigned edge){
        /* Five 50-pixel strips fit side by side. Save the last scanline
           past the visible right edge of the bottom health row. */
        stamp(0xe000,edge,0x0632);
        stamp(0xe032,0x0600+edge,0x0632);
        stamp(0xe064,0xc00+edge,0x0632);
        stamp(0xe096,0x1200+edge,0x0632);
        stamp(0xe0c8,0x1800+edge,0x0632);
        stamp(0x7fa0,0x1e00+edge,0x0132);
}
#if !CARD
#define bank_stamp stamp
#endif
static HOT byte entering;
#if CARD
/* Once tick has returned its combat code is dormant until the next
   action. Park the old skyline there while the new arena is decoded.
   Leave the grille cache at $28a0..$53bb and all display rows intact. */
static void park_sky(void){
    byte i,line;
    stamp(0x08a0,0x9d00,0x1c60);
    stamp(0x24c0,0x9d60,0x1c40);
    stamp(0x9d00,0x0800,0x1ca0);
    if(room==17)stamp(0xe000,0x7700,0x05a0);
    for(i=0;i<240;i+=2){
        line=*(byte*)(0x100+i);
        if(line<36)line+=149;
        else if(line>=119&&line<124)line+=105;
        RX[i]=line;RX[i+1]=0;
    }
    WAIT_BLANK();video_table((unsigned)RX);
    entering=2;
}
#endif
static void picture(byte id){
#if CARD
    /* The final cutaway scan occupies buffer 0. Build the live view
       on buffer 1. For a change of room park a live frame there first. */
    if(ready&&front){
        stamp(0x2400,0x5000,0x2ca0);
        WAIT_BLANK();
        bank_stamp(0x174,(unsigned)buffer0,room==17?0x014e:0x0158);
    }
    if(ready&&(room<=2||room==17))park_sky();
    ready=0;
    background(screens[id],rows[id],0x0800);
    stamp((unsigned)RX,0x5000,0x01f0);
    if(bodies[id])background(bodies[id],44,0x5000);
#else
    hide();
    background(screens[id],rows[id],0);
#endif
    if((id&&id<5)||id>=13){
#if CARD
        if(id<3){
            /* A fast duel only erases the actor rectangle. Clean both
               page margins and all floor rows after a full-screen film. */
            entering|=1;
        }
        else if(bodies[id]){
            stamp(0x9000,0x6f00,0x0da0);
            entering|=1;
        }else
#endif
        {
            stamp(0x9000,0x4300,0x0da0);
#if !CARD
            stamp(0x5000,0x2400,0x2ca0);
#endif
        }
#if CARD
        /* The five rows below the contact shadows are identical in both
           buffers at the torii and the red doors. Keep them in $4b..4f and store the five
           extra roof contours at $77..7b, clear of the demo legend. */
        if((id&254)==16){
            stamp(0x7700,0x1f00,0x05a0);
            fill(0x1f00,0,0x05a0);
        }
#endif
        fill(0x7c00,0,0x01a0);
        fill(0xd200,0,0x03a0);
        oldp=oldg=255;
    }
    cliff=pan=0;
#if CARD
    if(id==15){
        cliff=1;
        /* Keep the cliff edge and extend every static row into its tail.
           Both the sky and the lower ledge scroll using X offsets. */
        /* Below the horizon the sea is a single flat span. */
        /* x=132..159 is clear of the summit. Repeat only that strip. */
        stamp(0x08a0,0x0884,0x1c1c);
        stamp(0x08bc,0x0884,0x1c1c);

    }
#endif
#if CARD
    if(demo&&screen!=3&&screen!=4){fill(0x1f00,0,0x05a0);legend();}
#endif
    room=id;
    if(id>=16&&id<=19){
        unsigned edge=id==17?0:110;
        save_edge(0x5000+edge);
    }
    screen=id==19?3:id>=17?2:id>=15?1:id>=13?4:id;
    valid[0]=valid[1]=0;
    front=0;
    last=VIDEO_TICK;
    phase=0;
#if !CARD
    ready=1;
#endif
}

#if CARD
#include "film.h"
/* Keep the active fighters in $24-$4f. Stage the new sky in the spare
   buffer, rebase it, then reuse that buffer for the next action. */

static void swap_table(unsigned table){
    WAIT_BLANK();
    bank_stamp(0x100,table,0x01f0);
    header();
}
static void actor(byte,byte,byte,int,byte);
static void approach(void){
    room=16;
    if(front){
        stamp(0x2400,0x5000,0x2ca0);
        WAIT_BLANK();
        bank_stamp(0x174,(unsigned)buffer0,0x0158);
        *(volatile byte*)0x175=0-pan;
        front=0;
    }
    /* Store the complete right post and its shadow in scanline tails.
       The guard may still overlap the post. Preserve his ink until the
       fighter buffer is swapped instead of clipping him at the doorway. */
    background(FORT_BODY,44,0x5000);
    save_edge(0x506e);
    stamp(0x50a0,0x506e,0x2c32);
    /* Repaint the arriving guard over the new posts in the tail. */
    actor(style,K(0x70),K(0x71),84,80);
    background(screens[16],28,0x5000);
    swap_table((unsigned)fortTemp);
    stamp(0x246e,0x50a0,0x2c32);
    stamp(0x0800,0x5000,0x17a0);
    stamp(0x7700,0x6700,0x05a0);
    swap_table((unsigned)fortTable);
    background(FORT_BODY,39,0x5000);
    stamp(0x9000,0x6f00,0x08a0);
    stamp(0x9800,0x4b00,0x05a0);
    cliff=pan=valid[0]=valid[1]=cached=0;
    entering=1;
}
#define movie(id,data) (aborted=film(id))
#else
static const byte palette[4]={0,7,56,63};
static void movie(byte id,const unsigned char *p){
    byte j,c,n,cue,start;
    byte *dest;
    picture(id);
    while(*p!=255){
        start=VIDEO_TICK;
        while(*p){
            dest=(byte*)(((unsigned)*p<<8)+p[1]);
            n=p[2];p+=3;
            do{
                c=*p++;
                for(j=0;j<4;j++){*dest++=palette[c&3];c>>=2;}
            }while(--n);
        }
        cue=p[1];n=p[2];p+=3;
        if(cue<40){listen(cue);start=VIDEO_TICK;}
        while((byte)(VIDEO_TICK-start)<n){
            if((~serialRaw)&interruptMask)aborted=1;
            if(aborted)return;
        }
    }
}

#endif
/* The 96 invisible bytes at the right of every VGA row form a cache.
   Build it just once per opponent using the same strip decoder. */
static const byte hot[4]={1,6,30,3};
static const byte xs[8]={66,64,64,64,74,70,68,60};
static const unsigned cache[8]={0x08a0,0x08c0,0x08e0,0x54a0,0x2ea0,0x2ec0,0x2ee0,0x54d0};
static void cache_pose(byte j,byte k){
    unsigned dest=cache[j];
    fill(dest,0,j%4==3?0x2630:0x2620);
    stamp(dest+0x1f00,0x9030,j%4==3?0x0730:0x0720);
    paint((byte)dest-xs[j],0x8300+k*110+2*hot[j&3],dest>>8);
}

#if CARD
/* $bc00..$ffff in bank 2 is free once long PCM streams use the card.
   Keep the other frequently used walking and striking poses there. */
static const byte bankSlots[16]={31,39,38,40,5,32,4,33,31,39,38,40,5,4,21,23};
static const byte bx[16]={66,64,64,64,70,68,66,66,62,70,72,74,70,60,70,62};
static const byte bw[16]={32,28,28,24,24,22,36,20,36,30,28,26,28,42,28,36};
static const unsigned cells[16]={0xbc00,0xbc20,0xbc3c,0xbc58,0xbc70,0xbc88,0xbc9e,0xbcc2,
    0xde00,0xde24,0xde42,0xde5e,0xde78,0xde94,0xdebe,0xdeda};
static HOT byte bankStyle,heroCached;

static void bank_poses(void){
    unsigned page=front?36:80,base=page<<8;
    byte j,kind;
    for(j=heroCached?8:0;j<16;j++){
        kind=j<8?0:style;
        fill(base+60,0,0x1f2e);
        stamp(base+0x1f3c,0x903c,0x072e);
        paint(0,0x8300+kind*110+2*bankSlots[j],page);
        bank_stamp(cells[j],base+1024+bx[j],0x2200+bw[j]);
    }
    heroCached=1;bankStyle=style;
}
#endif
static void build_cache(void){
    byte j;
    for(j=cliff?4:0;j<8;j++)cache_pose(j,j<4?0:style);
    cached=style;mechanism=0;
#if CARD
    if(!cliff&&(!heroCached||bankStyle!=style))bank_poses();
#endif
}

static void actor(byte kind,byte lo,byte hi,int shift,byte page){
    byte slot;
    /* Ground contact stays separate from transparent foot pixels. */
    if(lo!=19){
        int sx=shift+(kind?75:67);
        if(lo==7||lo==8||lo==9)sx+=kind?6:-6;
        if(sx>=0&&sx<=140)fill(((unsigned)page<<8)+0x2600+sx,0,0x0114);
    }
    if(lo>=42){unknown++;return;}
    if(!kind&&hi>=25&&hi<=29&&(lo==6||(lo>=23&&lo<=33))){
        slot=(lo==6?0:5*(lo-22))+hi-25;
        paint(shift,0x8300+10*110+2*slot,page);
        return;
    }
    /* Most combat poses have a direct table slot. */
    if(lo<=21&&hi==lo)slot=lo;
    else if(hi==6&&lo>=23&&lo<=33)slot=lo+7;
    else {
        slot=upper_ids[lo];
        if(lo==22&&hi>=22&&hi<=27)slot=hi;
        else if(heads[slot*2+1]!=hi){
            slot=0;
            while(slot<54&&(heads[slot*2]!=lo||heads[slot*2+1]!=hi))++slot;
            if(slot==54){unknown++;slot=upper_ids[lo];}
        }
    }
    if(kind&&lo>=34){
        paint(shift,0x0300+kind*110+2*slot,page);
        return;
    }
    /* Only the separated fast path may use rectangular cached poses.
       All other silhouettes can cross a post or the other combatant. */
    paint(shift,0x8300+kind*110+2*slot,page);
}

static HOT byte barX;
static void health(byte hp,byte right){
    byte j,x,old=right?oldg:oldp;
    /* Both sides share a total of 28 points. A fixed pitch fits even
       the 23/5 falcon round. Never resize live triangles on a hit. */
    const byte step=5;
    /* A hit removes one contiguous run of marks. Multiple edits,
       regeneration and scene changes can span both halves. */
    if(barsDirty||old>28||old<=hp){barX=0;barsDirty=160;}
    if(right)oldg=hp;else oldp=hp;
    if(old>28)old=0; /* picture() already cleared all three source rows */
    if(old>hp){
        x=right?160-step*old:step*hp+2;
        /* Segment starts are mirrored, including the two-pixel foot. */
        if(!barsDirty){barX=x;barsDirty=step*(old-hp);}
        fill(0xd200+x,0,0x0300+step*(old-hp));
    }
    for(j=old;j<hp;j++){
        x=2+step*j;
        if(right)x=159-x;
        *(byte*)(0xd200+x)=*(byte*)(0xd300+x)=*(byte*)(0xd400+x)=right?56:7;
        if(right)x-=2;
        *(byte*)(0xd301+x)=*(byte*)(0xd401+x)=right?56:7;
        *(byte*)(0xd400+x+(right?0:2))=right?56:7;
    }
}

/* $74c0-$758c. $40 is inflicted by the guard, $41 by the player.
   The art was blitted at HGR (19,124), fighters at columns 22 and 17.
   Convert the original 3 x 3 height table to 4/5 scale offsets. */
static const signed char impactY[]={-8,-2,8,-8,-4,6,-8,-1,10};
static void impact(byte hit,byte attacker,int x,byte page){
    byte aim=K(attacker+10)+1;
    if(!hit||hit>3||aim>2)return;
    byte color=K(attacker+2)^K(0x50);
    if(hit==1&&(K(attacker)==26||K(attacker)==29)){
        x+=attacker==0x60?-6:6;
        color^=1;
    }
    paint(x,0x8300+9*110+(hit==1?80:82)+((color&1)<<2),page+impactY[3*(hit-1)+aim]);
}

#if CARD
/* Predecoded offsets match the lower-RAM cache and the second bank.
   Use rectangular copies only for separated actors. A kick can cross
   the opponent's whole torso even when their feet are far apart. */
typedef struct { byte x,w; unsigned src; } CachedBox;
static const CachedBox boxes[]={
    {66,30,0x0ca0},{65,41,0x58a1},{66,36,0xbc9e},{71,23,0xbc71},
    {64,30,0x0cc0},{64,30,0x0ce0},{67,31,0xbc01},{64,28,0xbc3c},
    {64,28,0xbc20},{64,24,0xbc58},
    {75,25,0x32a1},{60,42,0x58d0},{60,42,0xde94},{70,26,0xde78},
    {70,28,0x32c0},{68,30,0x32e0},{62,33,0xde00},{72,28,0xde42},
    {70,28,0xde24},{74,24,0xde5e},
    {68,22,0xbc88},{70,28,0xdebe},{62,36,0xdeda}
};
static const byte boxId[42]={0,1,0,2,3,4,5,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,6,7,0,0,0,0,0,0,8,9,10};
static const byte gateP[15]={0,0,0,0,0,0,0,5,8,11,14,16,20,22,25};
static const byte gateG[15]={0,0,0,0,0,0,0,5,8,11,13,16,19,22,24};
static void box(unsigned pos,const CachedBox *b){
    unsigned at=pos+b->x;
    if(b->src&0x8000)bank_stamp(at,b->src,0x2200+b->w);
    else stamp(at,b->src,0x2200+b->w);
}
#endif
static void short_start(void){
    tune=quick;
    playing=2;
    short_wave(sampleData[quick-16]);
}
static void short_end(void){
    while(*(volatile byte*)0x1ff<96){}
    channel1.keyW=0;
    playing=0;
}
static void render(void){
    byte page=front?36:80;
    int p=K(0x62),g=K(0x72);
    int d=g-p,shift=0,bird=0;
    unsigned base=(unsigned)page<<8;
    /* The stock ROM latches the output mask at vertical blank. Keep
       the mixer enabled through quiet walks. Re-arming only at the first
       post-walk kick can silence its entire 48-line pulse. */
    soundTimer=255;
    if(room!=16&&!cliff&&(stage!=2||(K(0x90)&&room==2&&p>=12&&p<=18))&&state==DUEL&&d>=0&&d<=14&&!K(0x97)){
        byte hit=K(0x40)|K(0x41);
        if(!hit&&valid[front]&&heroL[front]==K(0x60)&&heroH[front]==K(0x61)&&
            foeL[front]==K(0x70)&&foeH[front]==K(0x71)&&gap[front]==d&&look[front]==style&&!quick)
            goto bars;
        heroL[front]=K(0x60);heroH[front]=K(0x61);
        foeL[front]=K(0x70);foeH[front]=K(0x71);gap[front]=d;look[front]=style;
#if CARD
        if(d>=7&&cached==style&&bankStyle==style&&guardVisible&&!mechanism&&
           (stage!=1||g<42||encounter==6)&&
           (K(0x61)==6||K(0x61)==K(0x60))&&(K(0x71)==6||K(0x71)==K(0x70))){
            byte a=boxId[K(0x60)],b=boxId[K(0x70)];
            if(!a&&K(0x60)==25&&K(0x61)==6)a=21;
            if(K(0x70)==21&&K(0x71)==21)b=12;
            else if(K(0x70)==23&&K(0x71)==23)b=13;
            if(a&&b){
                byte left=stage==2?gateP[d]:shifts[d];
                byte right=stage==2?gateG[d]:left;
                if(valid[front]==2){
                    /* Erase only the maximum footprint of either cached pose.
                       Outside x=39..126 both back pages still have the floor. */
                    fill(base+0x0427,0,stage==2?0x1c58:0x1b58);
                }else if(stage==2)fill(base,0,0x20a0);
                else fill(base+24,0,stage==1&&encounter&&encounter<6?0x1f88:0x1f70);
                if(valid[front]==2){
                    if(stage==2)fill(base+0x2027,6,0x0758);
                    else fill(base+0x1f27,stage==1?42:36,0x0858);
                }else if(stage==2)fill(base+0x2000,6,0x0ca0);
                else fill(base+0x1f18,stage==1?42:36,stage==1&&encounter&&encounter<6?0x0888:0x0870);
                fill(base+0x264b+right,0,0x0114);
                fill(base+0x2643-left,0,0x0114);
                box(base+0x400+right,boxes+9+b);
                if(boxes[a-1].x+boxes[a-1].w>left+right+boxes[9+b].x)
                    actor(0,K(0x60),K(0x61),-left,page);
                else box(base+0x400-left,boxes+a-1);
                if(hit){valid[front]=0;shift=left;goto effects;}
                /* The floor below row 96 is static. */
                if(valid[front]==2)goto bars;
                valid[front]=2;
                goto bars;
            }
        }
#endif
        valid[front]=!hit;
    }else valid[front]=0;
    if(cliff){
        pan=(48-K(0x52))*7+1-K(0x50);
        if(g>=42&&p>11)pan+=(p-11)*7;
        else if(g<42)pan+=38;
        pan=(pan*4)/5;
        if(pan>54)pan=54;
        fill(base,0,0x1fa0);
    }else if(stage==2)fill(base,0,0x1fa0);
    else if(stage==3)fill(base+6,0,0x1f94);
    else if(state==DUEL&&ready)fill(base+24,0,stage==1&&encounter&&encounter<6?0x1f88:0x1f70);
    else if(screen==4&&K(0x44)==6)fill(base+6,0,0x1f78);
    else if(screen>=3)fill(base+6,0,0x1f94);
    else fill(base,0,0x1fa0);
    if(cliff){
        if(pan<52)fill(base,36,0x1f34-pan);
    }else if(room>=16&&room<=19){
        unsigned edge=base+(room==17?0:110);
        stamp(edge,0xe000,0x0632);
        stamp(edge+0x0600,0xe032,0x0632);
        stamp(edge+0x0c00,0xe064,0x0632);
        stamp(edge+0x1200,0xe096,0x0632);
        stamp(edge+0x1800,0xe0c8,0x0632);
        stamp(edge+0x1e00,0x7fa0,0x0132);
    }
    /* Only the central fighting strip has a uniform floor. Never
       flatten the cliff lip, pillars, gate threshold or door. */
    if(ready&&room!=16&&state==DUEL&&!cliff&&stage!=2&&stage!=3)
        fill(base+0x1f18,stage==1?42:36,stage==1&&encounter&&encounter<6?0x0888:0x0870);
    else if(stage==2&&room==2){
        fill(base+0x1f00,0,0x01a0);
        fill(base+0x2000,6,0x0ca0);
    }else if(room==1)fill(base+0x1f00,42,0x0da0);
    else if(cliff){
        stamp(base+0x1f00,0x9000+pan,0x0da0-pan);
        if(pan)fill(base+0x1fa0-pan,42,0x0d00+pan);
    }else stamp(base+0x1f00,0x9000,(room&254)==16?0x08a0:0x0da0);
    if(d>5)shift=d>=15?26:shifts[d];
    if(stage==2){
        /* Project both fighters and the bird through the same window.
           The camera follows the hero while the guard is off screen. */
        int start=p*7-63,off;
        if(d>4&&g<42)start=p*7+(d*7)/2-97;
        if(start<0)start=0;
        if(start>80)start=80;
        shift=(start+80-p*7)*4/5;
        if(shift< -48)shift=-48;
        if(shift>44)shift=44;
        off=(g*7-start-115)*4/5;
        if(g<42&&off>=-75){
            if(room==2&&off>54){
                /* Clip the entering guard in the back buffer. Never let
                   right-edge writes reach the hidden sprite cache. */
                if(off<100){
                    actor(style,K(0x70),K(0x71),off-48,page);
                    stamp(base+112,base+64,0x2730);
                    fill(base+64,0,0x1f30);
                    stamp(base+0x1f40,0x9040,0x0830);
                }
            }else actor(style,K(0x70),K(0x71),off>54?54:off,page);
        }
        if(!K(0x90))bird=((int)K(0x91)*7-start-89)*4/5;
    }
    if(state==GATE||state==DOOR||(stage==2&&state==LOST&&p==33)){
        if(!mechanism&&stage==2){
            fill(0x28a0,0,0x2c1c);
            paint(82,0x8300+9*110+60,40);
            mechanism=1;
        }
        if(state==DOOR){
            shift=100-p*5;
            if(shift>44)shift=44;
            if(shift< -48)shift=-48;
        }
        if(stage==2){
            int h=44-((160-K(0xa7))*4)/5;
            /* Five bars descend in front of the fallen guard. Leave the
               spaces between them transparent, including the open tips. */
            unsigned src=0x28a0+((44-h)<<8);
            stamp(base+116,src+1,((h-7)<<8)+2);
            stamp(base+121,src+6,((h-5)<<8)+2);
            stamp(base+126,src+11,((h-2)<<8)+2);
            stamp(base+131,src+16,(h<<8)+3);
            stamp(base+138,src+23,(h<<8)+2);
        }else paint(60,0x8300+9*110+62,page);
    }else if(stage==3&&room==19&&state==TRAVEL){
        /* Keep the lintel over the kick and the run through the doorway. */
        shift=100-p*5;
        if(shift>44)shift=44;
        if(shift< -48)shift=-48;
        if(before==DOOR)paint(48,0x8300+9*110+82,page);
    }else if(stage==2){/* already drawn */}
    else if(state==HAWK){
        int x=((int)K(0x91)-p)*5-32;
        int y=K(0x93)==108?0:K(0x93)==121?10:17;
        shift=26;
        /* The last guard stays on the floor behind the diving bird. */
        actor(7,19,19,30,page);
        if(!K(0x90)&&x<=48&&x>=-72)
            paint(x,0x8300+9*110+(K(0x95)+(K(0x94)<128?15:0))*2,page+y);
    }else if(screen==4&&K(0x44)==6){
        /* Cell 27 belongs to the joint animation. Keep Mariko reaching
           for the hero until that first complete page is on screen. */
        paint(0,0x8300+9*110+2*(stage==5?32:K(0x39)),page);
        shift=90-p*5;
        if(shift>44)shift=44;
        if(shift< -48)shift=-48;
    }else if(guardVisible){
        if((stage==1||encounter==12)&&g>=42&&(encounter!=6||d>20)){
            shift=13;
        }else{
            /* Widen the gap over the approach. An offscreen guard
               crossing column 42 must not snap the hero to a new anchor. */
            if(d>14&&(stage==1||encounter==12))shift=d>=27?13:40-d;
            if(stage==3&&d>14){
                int offset=(d-5)*3;
                actor(style,K(0x70),K(0x71),offset>42?42:offset,page);
            }else if(stage==1&&d>14){
                int offset=(d-5)*3;
                if(!cliff&&(!encounter||encounter==6)&&offset>34)offset=34;
                if(offset>56)offset=56;
                actor(style,K(0x70),K(0x71),offset,page);
            }else actor(style,K(0x70),K(0x71),shift,page);
        }
    }else{
        if(stage==1&&state==TRAVEL){
            /* Same 200-dot window as viewport.columns. Keep the fallen
               guard in world space until his sprite leaves the window. */
            int start=p*7-63;
            if(d>4&&g<42)start=p*7+(d*7)/2-97;
            if(start<0)start=0;
            if(start>80)start=80;
            if(encounter==6){
                /* The torii and the defeated guard are fixed in the
                   same scene. Only the hero walks on to the doorway. */
                if(before==DOWN){delay=0;hall=shift;}
                actor(style,19,19,hall,page);
                if(K(0x60)!=6&&delay<10)delay++;
                shift=hall-delay*6;
                if(shift< -48)shift=-48;
                goto drawHero;
            }
            if(g<42){
                int x=(g*7-start-115)*4/5;
                if(x>=-78&&x<=42)actor(style,19,19,x,page);
            }
            shift=(start+80-p*7)*4/5;
        }else shift=80-p*5;
        if(shift>44)shift=44;
        if(shift< -48)shift=-48;
    }
drawHero:
    actor(0,K(0x60),K(0x61),-shift,page);
effects:
    /* A cached fighter has an opaque rectangle. Draw the approaching
       hawk after the cache and before the contact flash. */
    if(stage==2&&!K(0x90)&&bird<=48&&bird>=-70){
        int y=K(0x93)==108?-4:K(0x93)==121?1:8;
        paint(bird,0x8300+9*110+(K(0x95)+(K(0x94)<128?15:0))*2,page+y);
    }
    if(K(0x97)){
        int x=stage==2?bird:((int)K(0x91)-p)*5-32;
        int y=((int)K(0x93)-122)*4/5;
        if(K(0x97)==2)x-=17;
        if(x>=-70&&x<=48&&y>=-10&&y<=18)paint(x,0x8300+9*110+82+(((K(0x91)^K(0x50)^(K(0x97)==2))&1)<<2),page+y);
    }else if(guardVisible){
        if(K(0x40))impact(K(0x40),0x70,shift-28,page);
        if(K(0x41))impact(K(0x41),0x60,11-shift,page);
    }
    /* A fallen guard no longer uses standing poses. Prepare one pose per
       frame for the next opponent while the knockdown is still visible. */
    if(state==DOWN&&delay&&delay<=4&&encounter<15&&encounter!=6&&encounter!=11){
        byte next=1+opponents[5*(encounter+1)];
        if(next!=cached){
            cache_pose(3+delay,next);
            if(delay==1)cached=next;
        }
    }
bars:
    if(oldp!=K(0xb6))health(K(0xb6),0);
    if(oldg!=(!encounter&&g>44?0:K(0xb7)))health(!encounter&&g>44?0:K(0xb7),1);
}

#if CARD
/* The cliff is already the live arena. Only the 32 columns containing
   the climber change. SPI transmits and receives at the same page offset.
   All reads go to the hidden combat buffer, never the visible one. */
static void climb(void){
    byte frame,start,row;
    unsigned sector=CLIMB,addr;
    stream_sd(sector++);
    SYS_SpiExchangeBytes(RX,TX,TX+256);
    SYS_ExpanderControl(0x7c);
    stamp(0x7d00,0xd200,0x03a0);
    barsDirty=0;
    WAIT_BLANK();
    video_table((unsigned)RX);
    opening=1;screen=11;ready=1;
    /* The first hold also pays for the copy to the hidden buffer.
       Do not add any preparatory work to the Apple pose duration. */
    start=VIDEO_TICK;
    stamp(0x5000,0x2400,0x2ca0);
    for(frame=0;frame<7;frame++){
        addr=front?0x2428:0x5028;
        stream_sd(sector);
        sector+=3;
        for(row=0;row<44;row++){
            if(row==16||row==32)SYS_SpiExchangeBytes(RX,TX,TX+4);
            SYS_SpiExchangeBytes((byte*)addr,TX+40,TX+72);
            addr+=256;
        }
        SYS_ExpanderControl(0x7c);
        while((byte)(VIDEO_TICK-start)<climbHold[frame]){}
        WAIT_BLANK();
        front^=1;
        bank_stamp(0x174,(unsigned)(front?buffer1:buffer0),0x0158);
        opening++;
        start=VIDEO_TICK;
    }
    /* $B7B8 starts the climb theme. The first $0DC0 call belongs to
       the stance action ($7644), never to the end of the song. */
    listen(2);
    listen(20);
    opening=0;screen=1;phase=0;last=VIDEO_TICK;
}
#endif

/* Each entry is in scanlines. The Apple speaker routines stall gameplay,
   so time spent playing a cue is accounted for separately. */
#if CARD
static unsigned next_hold(void){
    if(state==DUEL){
        if(cliffFrame<=25)return landingPace[cliffFrame-1];
        return duelPace[encounter];
    }
    if(state==DOWN)return fallPace[encounter];
    if(state==TRAVEL)return walkPace[encounter];
    if(state==DOOR)return doorPace[encounter-12];
    if(state==HAWK)return 7750;
    if(state==GATE)return 5219;
    return 6125;
}
#endif
static void present(void){
    byte now;
#if CARD
    static unsigned target;
    if(!target||cliffFrame==1)target=521;
#else
    unsigned target=1250;
#endif
    for(;;){
        now=VIDEO_TICK;
        if(now!=last){
            phase+=(byte)(now-last)*521;
            last=now;
        }
        if(phase>=target)break;
    }
    phase-=target;
    if(phase>=521){late++;phase=0;}
#if CARD
    target=next_hold();
#endif
    /* Start footsteps and strikes at this flip, after the preceding pose
       has finished its Apple II hold. Do not let a long hold advance audio. */
    if(quick){short_start();short_end();}
#if CARD
    /* Stage header and moving posts while the beam is below both.
       The rest of the current scan uses the old combat buffer. */
    if(demo||room==1||room==2){
        if(ready){
            do{now=*(volatile HOT byte*)9;}while((now&1)||now<166||now>181);
        }
        if(demo)guide();
        /* Advance both shared rail rows by the fractional HGR position. */
        if(room==1||room==2){
            int x;
            fill(0x1d00,63,0x01a0);
            fill(0x1e00,56,0x01a0);
            for(x=pan;x<=155;x+=64){
                fill(0x1d00+x,0,0x0204);
                *(byte*)(0x1e04+x)=63;
            }
        }
    }
#endif
    /* Do not change the row addresses while the VGA beam is inside
       the fighter band. Leave a margin for the table copy. */
    if(ready&&!cliff&&barsDirty){
        /* Leave enough scanlines for the HUD copy and the subsequent
           table flip, otherwise the new HP can precede the hit by a scan. */
        do{now=*(volatile HOT byte*)9;}while(!(now&1)&&now>(barsDirty==160?28:64));
        stamp(0x7d00+barX,0xd200+barX,0x0300+barsDirty);
        barsDirty=0;
    }
#if CARD
    if(!ready){
        /* Install the completed fighter band and scene in a single
           vertical blank. No empty arena or one-frame health reset. */

        WAIT_BLANK();
        video_table((unsigned)RX);
        header();
        /* The outgoing movie may still own all three health rows.
           Write them after the table flip, before line 114 is scanned. */
        stamp(0x7d00,0xd200,0x03a0);
        barsDirty=0;
        front=1;ready=1;shown++;
        if(room==1)fill(0x9000,42,0x0da0);
        if(room==2){fill(0x9000,0,0x01a0);fill(0x9100,6,0x0ca0);}
        last=VIDEO_TICK;phase=0;
        return;
    }
#endif
    if(cliff){WAIT_BLANK();header();}
    else if(room==19&&before==DOOR&&state==TRAVEL){
        /* Lines 44..57 share a row. Clear only the eight columns of
           panel in the SAME blank as the impact buffer flip. */
        WAIT_BLANK();
        fill(((unsigned)*(volatile byte*)0x16e<<8)+137,0,0x0108);
    }
    else while(!(*(volatile HOT byte*)9&1)&&*(volatile HOT byte*)9>=94&&*(volatile HOT byte*)9<210){}
    front^=1;
    bank_stamp(0x174,(unsigned)(front?buffer1:buffer0),(room&254)==16?0x014e:0x0158);
    if(cliff){
        *(volatile byte*)(demo?0x113:0x101)=pan;
        *(volatile byte*)0x1cd=pan;   /* lower ledge, rows 102..110 */
        *(volatile byte*)0x1df=0-pan;
        *(volatile byte*)0x175=0-pan;
        /* Move the sky before the very first visible line. The guard's
           marks are at the bottom and may be copied after the pan. */
        if(barsDirty){
            stamp(0x7d00+barX,0xd200+barX,0x0300+barsDirty);
            barsDirty=0;
        }
    }
    shown++;
}

/* Order of sound dispatch follows the source routine at $7628. Blocking
   cues suspend gameplay as they do when the original speaker is active. */
static HOT byte voiced;
static void voice(byte index){
    listen((voiced?30:23)+index);
    voiced=1;
}
static byte hawk_call(void){
    return state==HAWK&&!K(0x90)&&K(0x94)==254&&K(0xa4)<K(0xa5);
}
static void sound_events(void){
    waited=0;
    if(K(0x4e)){
        voice(K(0xba)==40?1:K(0xba)==18?2:K(0xba)<=7?K(0xba)-1:0);
        K(0x4e)=0;
    }else if(K(0x65)==21&&(K(0x5e)||stage==3)&&stage!=4)voice(0);
    if(stage==2)K(0x97)=0;
    if(state==HAWK){
        if(hawk_call())voice(4);
        else if(K(0x97)==1)voice(K(0x5e)?5:0);
        else if(K(0x97)==2)voice(3);
        K(0x97)=0;
    }
    if(K(0x42))listen(16);
    if(K(0x43))listen(K(0x41)==1?18:17);

    if(state==DOWN&&K(0x70)==19&&delay==16)listen(stage==4?14:4);
    if(K(0x45)){
        K(0x45)=0;
        if(quick!=19){
            /* A kick immediately after a blocking cue still fits one
               wave. Start at slot 1 just like a kick during drawing. */
            tune=19;
            channel1.wavA=64;
            playing=2;
            short_wave(sampleData[3]);
            while(*(volatile byte*)0x1ff<96){}
            channel1.keyW=0;
            channel1.wavA=64;
            playing=0;
        }
    }
    if(quick<21&&(K(0x60)==36||K(0x65)==75||K(0x65)==74))listen(22);
    if(stage==4&&K(0x44)==5&&K(0x60)==6&&!hall){listen(11);hall=1;}
    if(state==LOST&&delay==50)listen(37);
    if(state==LOST&&stage==2&&!delay){listen(37);stage=0;}

    if(encounter==7&&K(0x88)){listen(7);movie(10,movie10);picture(stage);cached=0;}
#if !CARD
    if(before==HAWK&&state==DUEL)listen(4);
#endif
    if(waited){last=VIDEO_TICK;phase=0;}
}

int main(void){
    unsigned idle;
    byte pressed,now;
    SYS_SetMode(2);
    interruptMask=GAME_KEYS;
    /* Before load_art, the blank table is still in the GT1 staging area. */
    fill(0x7c00,0,0x01a0);
    video_table(blackTable-0x7800);
    load_art();
    stamp(0x800,0x9000,0x0880);stamp(0x880,0x9080,0x0880);
    load_more();
#if CARD
    init_sd();
#endif
    sound_enable_all_channels();
    channel1.keyW=channel2.keyW=channel3.keyW=channel4.keyW=0;
    channel1.wavX=channel2.wavX=channel3.wavX=channel4.wavX=0;
    silence_wave();
#if CARD
    /* With sample 32 and bias 32 each masked oscillator contributes
       zero. Open the mixer first, then slew to the 224 idle level. */
    channel1.wavA=channel2.wavA=channel3.wavA=channel4.wavA=32;
    lock_output();
    now=VIDEO_TICK;
    while((byte)(VIDEO_TICK-now)<2){}
    for(now=33;now<=95;now++){
        channel2.wavA=channel3.wavA=channel4.wavA=now;
        channel1.wavA=32+(now>>1)-(32>>1);
    }
#endif
    channel1.wavA=64;
    channel2.wavA=channel3.wavA=channel4.wavA=127;
#if AUDITION
    if(AUDITION==43){
        for(now=0;now<40;now++)listen(23+(now%14));
    }else if(AUDITION==41){
        for(now=0;now<40;now++)listen(now);
    }else listen(AUDITION-1);
    tune=255;
    while(tune==255){}
    return 0;
#else
    shown=late=unknown=previous=playing=0;
    for(;;){
        while(READ_PAD()){}
        SYS_SetMode(2);
        previous=0;
        stage=0;
        aborted=0;interruptMask=GAME_KEYS;
#if CARD
        pressed=film(15);
        opening=0;
        if(sdstatus)while(sdstatus){}
#else
        picture(0);
        listen(0);
        idle=0;
        do{
            now=VIDEO_TICK;
            idle+=(byte)(now-last);
            last=now;
            mask=READ_PAD();
            pressed=mask&~previous;
            previous=mask;
            if(mask)idle=0;
            if(aborted)pressed=1;
        }while(!pressed&&idle<300);
#endif
        aborted=0;
        new_game(!pressed);
        interruptMask=demo?GAME_KEYS:buttonStart;
        hall=voiced=0;
#if CARD
        idle=0;
        entering=heroCached=bankStyle=0;
#endif
        while(stage&&stage<=4){
            if(screen!=stage||(stage==1&&encounter==6&&state==TRAVEL&&K(0x62)>=42)){
#if CARD
                if(stage==1&&!encounter){
                    /* Always finish the moonlit castle and its music. */
                    interruptMask=0;
                    demo=0;
                    aborted=film(14);
                    film(23);
                    /* The last prison image is still visible in $51..7b.
                       Prime the fort cache in $24..4f before the cliff
                       replaces it. Never stall the first climbing pose. */
                    front=1;
                    for(now=0;now<7;now++)fill(0x903c+(now<<8),fortFloor[now],0x012e);
                    bank_poses();
                    idle=1;
                }
#else
                if(stage==1){picture(11);listen(2);}
#endif
                if(stage==2)movie(8,movie8);
                if(stage==3)movie(9,movie9);
#if CARD
                if(stage==1&&encounter==6){
                    hall=0;movie(8,movie8);
                    picture(17);
                    cached=heroCached=bankStyle=0;
                }else{
#endif

#if CARD
                picture(stage==1?15:stage);cached=0;
                if(stage!=1)heroCached=bankStyle=0;
                }
#else
                picture(stage);cached=0;
#endif
                last=VIDEO_TICK;
            }
#if CARD
            if(cliff&&K(0x52)<39)approach();
            else
#endif
            if((ready||room>2)&&(!cached||(guardVisible&&state==DUEL&&(cached!=style
#if CARD
                ||(!cliff&&bankStyle!=style)
#endif
                )))){
                build_cache();
#if CARD
                if(bankStyle!=style&&!cliff)bank_poses();
#endif
                health(K(0xb6),0);health(!encounter&&K(0x72)>44?0:K(0xb7),1);
#if CARD
                if(idle){
                    climb();
                    previous=READ_PAD();
                    interruptMask=buttonStart;
                }
#endif
                if(!ready)last=VIDEO_TICK;
            }
            mask=READ_PAD();
            pressed=mask&~previous;
            previous=mask;
            if(aborted||(demo&&pressed)||(pressed&buttonStart))break;
            before=state;
            now=K(0x44);
            tick(mask,pressed);
#if CARD
            if(stage==2&&room==17&&K(0x72)<42){picture(2);cached=0;}
            if(stage==2&&room!=18&&K(0x52)==28){picture(18);cached=0;}
            if(before==HAWK&&stage==4){
                /* Keep the falcon scene up for the victory theme. */
                listen(4);
                picture(4);cached=heroCached=bankStyle=0;
            }
            if(stage==3&&screen==2){movie(9,movie9);picture(3);cached=heroCached=bankStyle=0;}
            if(stage==3&&(state==DOOR?room!=19:room==19&&state!=TRAVEL)){
                picture(state==DOOR?19:3);cached=0;
            }
            /* Original guard-only cuts suspend keyboard polling. */
            if(before==TRAVEL&&state==DUEL&&((encounter>=1&&encounter<=4)||encounter==8||encounter==9)){
                aborted=film(encounter<=4?15+encounter:12+encounter);
                if(aborted)break;
                picture(stage);cached=0;
            }else if(before==TRAVEL&&state==DUEL&&encounter==6){
                picture(16);cached=0;
            }else if(passing&&stage==1){
                aborted=film(22);
                if(aborted)break;
                picture(stage);cached=0;
            }
#endif
            if(!encounter&&state==TRAVEL&&!now&&K(0x44)){
                listen(7);movie(7,movie7);picture(stage);cached=0;
            }
            if(state==PRINCESS&&now!=K(0x44))picture(8+K(0x44));
            quick=0;
            /* An ongoing dive can sound without a new collision flag.
               Preserve $7628 order, even when the hero is kicking. */
            if(!(K(0x42)|K(0x43)|K(0x4e)|K(0x97))&&!hawk_call()){
                if(K(0x45))quick=19;
                else if(K(0x60)==36||K(0x65)==75||K(0x65)==74)quick=22;
            }
            render();
#if CARD
            if(room==1||room==2)pan=((K(0x52)*7+K(0x50))*4/5+24)&63;
#endif
            present();
            /* The ending must not blank a frame submitted behind the beam. */
            if(stage==5){
                now=VIDEO_TICK;
                while((byte)(VIDEO_TICK-now)<2){}
            }
#if CARD
            if(entering){
                if(entering&2){
                    stamp(0x9d00,0x08a0,0x1c60);
                    stamp(0x9d60,0x24c0,0x1c40);
                }
                stamp(0x2400,0x5000,(room&254)==16?0x27a0:0x2ca0);
                entering=0;
            }
#endif
#if CARD
            /* Start the attract timer on the first submitted battle page.
               Keep the action cursor parked so the opening input is never
               offset by inactivity. VIDEO_TICK wraps at 256. */
            if(idle){
                now=VIDEO_TICK;
                while(!READ_PAD()){
                    byte current=VIDEO_TICK;
                    idle+=(byte)(current-now);now=current;
                    if(idle>=301){
                        demo=1;interruptMask=GAME_KEYS;legend();
                        break;
                    }
                }
                if(idle<301){demo=0;interruptMask=buttonStart;}
                idle=0;last=VIDEO_TICK;phase=0;
            }
#endif
            sound_events();
        }
        if(stage==5){
            movie(5,movie5);
#if CARD
            if(!aborted)aborted=film(6);
#else
            if(!aborted){picture(6);listen(15);}
#endif
        }
    }
#endif
}
