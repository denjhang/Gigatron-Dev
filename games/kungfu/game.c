#include <gigatron/sys.h>
#include <gigatron/libc.h>
#include <string.h>
#include <stdlib.h>
/* GLCC registers its pragma handler after the first C token. */
#include "memory.h"
#include "screens.h"
#include <gigatron/sound.h>
#if REFERENCE
#define IRQ_DATA
#else
#define IRQ_DATA __attribute__((place(0xc800,0xdfff)))
#endif
#include "music.h"
extern volatile __near byte ticks,effect;
extern volatile byte pads[];
extern volatile __near byte musicIRQ;
extern void audio_start(void);
extern void play_tick(void);
extern void hurt_sound(void);
extern void fall_sound(unsigned feet);
extern void win_music(void);
extern void bank_copy(unsigned dst,unsigned src,unsigned size);
extern void effects(void);
static byte played,enabled,out;
byte demo,demoPC;
#if !REFERENCE
static byte autoPlay,roundNo,airPopup;
/* Sample the completed wait, not the IRQ counter. This lets the VGA
   test distinguish a held impact from a missed simulation deadline. */
volatile byte fightTick,hitStop;
byte bonus,technique;
extern void tint(unsigned dst,const byte *palette,unsigned roof,unsigned count);
extern volatile __near byte padSeen;
#define cancelled (autoPlay && padSeen)
#else
#define autoPlay 0
#define cancelled 0
#endif
static byte hard,startStage,noDemo,stageNumber;
static void audio(void) {
#if !REFERENCE
    if (musicIRQ) {
        played=ticks;
        if (effect) play_tick();
        return;
    }
#endif
    while (played!=ticks) {
        played++;
        if (out && effect==6) hurt_sound();
        else if (out) effects();
        else play_tick();
    }
}
static void init_sound(void) {
    byte i;
    sound_enable_all_channels();
    for (i=0;i<64;i++) {
        byte *p=(byte*)(0x700+4*i);
        byte v=(i<32?31-i:i-32)>>1;
        p[0]=p[0]<32?0:63;
        p[1]=(v<<2)+(v>>2);
        p[2]=p[3]=(i>=8 && i<16)?63:0;
    }
    channel1.wavX=2;channel2.wavX=3;channel3.wavX=1;channel4.wavX=0;
    channel1.wavA=channel2.wavA=channel3.wavA=channel4.wavA=127;
}

extern void load_rows(void);
extern void fetch_row(unsigned dst, unsigned src);
extern void black(unsigned dst, unsigned size);
extern void mirror(unsigned dst, unsigned id);
extern void spark(unsigned dst, unsigned id);
static byte entryX;
#if !REFERENCE
extern void remap(const byte *table);
#endif
static void show(const byte *screen) {
    unsigned y;
    entryX=64;
#if !REFERENCE
    remap(blankMap);
#endif
    for (y=0;y<120;y++) {
        unsigned page=8+y;
#if !REFERENCE
        if (screen==arena) {
            if (y<56) page=arenaPages[y];
            if (y==116) page=8;
        }
#endif
        fetch_row(page<<8, (136+screen[y])<<8);
#if !REFERENCE
        if (screen==arena && (roundNo&3)) {
            static const byte roof[]={9,39,11,39};
            const byte *pal=wallTints+64*((roundNo&3)-1);
            if (y<32) tint((page<<8)+16,pal,roof[roundNo&3],128);
            else if (y<52 || y>=96) tint((page<<8)+16,pal,0,128);
            else {
                tint((page<<8)+16,pal,0,4);
                tint((page<<8)+140,pal,0,4);
            }
        }
#endif
#if REFERENCE
        videoTable[2*y]=page;
#endif
        if (enabled && played!=ticks) {
            audio();
            /* The NES polls movement during the last four ticks of the
               stage change, while GT is still copying the lower rows. */
            if (screen==arena && played>=122 && played<=125) {
                if (!(buttonState&buttonLeft)) entryX--;
                if (!(buttonState&buttonRight)) entryX++;
            }
        }
    }
}

extern void blit(unsigned dst,const byte *src,unsigned size);
#if !REFERENCE
extern void present(unsigned dst,const byte *src,unsigned size);
extern void walk_copy(unsigned dst,const byte *src,unsigned size);
extern void fan_copy(unsigned dst,const byte *src,unsigned size);
extern void hold_chain(unsigned dst,unsigned size);
extern void show_chain(void);
extern void chain_copy(unsigned dst,const byte *src,unsigned size);
#else
#define present blit
#define walk_copy blit
#define chain_copy blit
#endif

extern void erase(unsigned dst);
extern void paint(unsigned dst,unsigned id);
static byte anim[]={0,1,4,2,3,8,6,4,5};

static void kick_at(unsigned base,byte x,byte left) {
    spark(base+(x>>1)-(left?17:0),((x&1)?10:21)+!left);
}
#define high_kick(x,left) kick_at(0x5610,x,left)

#define PATCH 0x2400
static void player(byte id, byte x, byte enemy, const byte *other) {
    const byte *src=poses[id];
    unsigned dst=0x5708+(x>>1);
#if REFERENCE
    byte split=(enemy>>1)-(x>>1)-4;

    if ((id&254)==8 && anim[4]==7) {
        if (split>=26) black(dst,0x111a);
        else {
            black(dst,0x1100+split);
            if (other) present(dst+split,other+768,0x111a-split);
        }
        high_kick(x,0);
        return;
    }
    if (split>=26) {
        present(dst,src,0x111a);
        return;
    }
    present(dst,src,0x1100+split);
    if (other) present(dst+split,other+768,0x111a-split);
    if (id<6 && split>=15) return;
    paint(dst,id);
#else
    /* The caller composites every overlapping attack. For a distant
       parry, replace the complete standing pose and raised foot in one
       transfer, including the row above the regular atlas cell. */
    if ((id&254)==8 && anim[4]==7) {
        black(PATCH,0x121a);
        kick_at(PATCH+8,x&1,0);
        present(dst-256,(const byte*)PATCH,0x121a);
    } else present(dst,src,0x111a);
#endif
}

/* ROM $E15A interval test */
static byte connects(const byte *attack, const byte *body, int distance) {
    byte zone=attack[2];
    int left=(signed char)attack[0], offset;
    if (attack[0]==128) return 0;
    body+=(zone-1)*2;
    do {
        offset=distance+(signed char)body[0]-left;
        if (body[0]!=128 && offset<attack[1] && offset+body[1]>=0) return 1;
        body+=2;
    } while (zone++==3);
    return 0;
}

static void bar(byte damage,byte right) {
    byte x;
    if (!damage) return;
    x=right?124-damage*4:32+damage*4;
    black(0x7100+x,0x0204);
    if (damage==5) {
        x=right?88:56;
        memset(&screenMemory[105][x],3,16);
        memset(&screenMemory[106][x],3,16);
    }
}

/* Decimal hundreds. Each atlas digit occupies five rows at x=250. */
static byte kicking;
#if !REFERENCE
static byte reverse;
#endif
static byte score[4],best[4],points,marker,pendingMarker,life,popup;

static void glyph(unsigned dst,byte code) {
    chain_copy(dst,(const byte*)(0x08fa+((unsigned)(code*5)<<8)),0x0504);
}

static void floating(void) {
#if !REFERENCE
    if (airPopup && popup==3) { spark(0x50ff+marker,34);return; }
#endif
#if VIDEO_MODE==1 && !REFERENCE
    chain_copy(0x50ff+marker,(const byte*)(0x71b6+12*(popup-1)),0x050c);
#else
    glyph(0x50ff+marker,9+popup);
    glyph(0x5103+marker,13);
    glyph(0x5107+marker,13);
#endif
}

static void add_score(byte carry) {
    byte i=4;
    do {
        --i;
        carry+=score[i];
        score[i]=carry%10;
        carry/=10;
    } while (carry && i);
    if (!autoPlay && memcmp(score,best,4)>0) {
        for (i=0;i<4;i++) if (best[i]!=score[i]) {
            best[i]=score[i];
            glyph(0x1f40+i*4,best[i]);
        }
    }
}

static void award(void) {
#if REFERENCE
    if (!demo) add_score(points);
#endif
    popup=points;
    marker=pendingMarker;
#if !REFERENCE
    airPopup=kicking;
    /* A 300 follows the extended foot, with its nearest edge just
       beyond the toes. Keep the whole cell inside the arena. */
    if (airPopup && popup==3) {
        if (reverse) marker=marker<30?21:marker-9;
        else marker=marker>120?129:marker+9;
    }
#endif
    /* Mode 1 can begin the first write below the current scan line. */
    life=!REFERENCE?30:29;
    floating();
#if !REFERENCE
    if (!demo) add_score(points);
#endif
}

/* Fifteen unused rows under the first atlas column. */
#define UNDER 0x71a0
static unsigned saved;
static byte jump,airY,kickAge;
#if REFERENCE
static byte reverse;
#endif
static unsigned flash;
static byte flashId;
static signed char dx;
#if !REFERENCE
/* Arena row aliases release $2400..$37ff. Compose the union offscreen,
   keeping the last complete pose visible even across a slow mask decode. */
/* Air motion needs at most 24 columns. A second surface starting in
   column 32 holds the 120-pixel ground strip for crossing poses. */
#define FLOOR (PATCH+12)
static byte mixed;
static void airborne(byte x) {
    unsigned dst=((unsigned)(8+((airY-27)>>1))<<8)+8+(x>>1);
    unsigned a,b,top,size,cut,area,ground;
    /* All sixteen jump masks fit a 20 by 14 box starting at
       (1,1). Keep the original art anchor for the mask decoder. */
    if (reverse) dst=dst-6+(x&1);
    dst+=257;
    a=saved?saved:dst;
    top=(a<dst?a:dst)&0xff00;
    top+=(byte)a<(byte)dst?(byte)a:(byte)dst;
    a-=top;
    b=dst-top;
    size=0x0e14+a+b;
    blit(PATCH,(const byte*)top,size);
    if (saved) blit(PATCH+a,(const byte*)UNDER,0x0e14);
    /* The blank band above the ring belongs to the transient score.
       Never save a digit as part of the jumper's background. */
    if (life && top<0x5400) {
        unsigned start=(top<0x5100?0x5100:top&0xff00);
        black(PATCH+start-(top&0xff00),0x5414-start+(byte)(a+b));
    }
    if (mixed) {
        cut=top<0x5400?0x5400-(top&0xff00):0;
        area=size-cut;
        /* The last, transparent line can reach the brickwork. */
        if (top+size>=0x6900) area-=256;
        ground=FLOOR+(top+cut-0x5400);
        blit(PATCH+cut,(const byte*)ground,area);
    }
    blit(UNDER,(const byte*)(PATCH+b),0x0e14);
    saved=dst;
    if (reverse) mirror(PATCH-257+b,18+4*kicking+2*((airY+1)&1)+(x&1));
    else paint(PATCH-257+b,14+4*kicking+2*((airY+1)&1)+(x&1));
    if (mixed) {
        blit(ground,(const byte*)(PATCH+cut),area);
        /* When Lee crosses the top of the floor strip, publish both
           halves together. A second pass for the rest of the opponent
           must never be needed to complete Lee's legs. */
        if (cut) present(top,(const byte*)PATCH,size);
    } else present(top,(const byte*)PATCH,size);
}
#else
static void airborne(byte x) {
    unsigned dst=((unsigned)(8+((airY-27)>>1))<<8)+8+(x>>1);
    if (reverse) dst=dst-6+(x&1);
    blit(UNDER,(const byte*)dst,0x0f16);
    saved=dst;
    if (reverse) mirror(dst,18+4*kicking+2*((airY+1)&1)+(x&1));
    else paint(dst,14+4*kicking+2*((airY+1)&1)+(x&1));
}
#endif

byte enemy,timer,state,age,retreat,facing,lives,damage,loss,level,leeX;
byte ball,zone;
static byte direction,flame,windup,delay,sequence,parry,usedHigh;
static byte pendingTao;
static unsigned underBall,drawBall;
static byte drawFlame;
static byte links,returning,swing,lineWidth;
static unsigned lineAddr;

/* $EE95 increments the link count at 30 Hz, holds at nine links,
   then retracts. Collision uses $AB, eight pixels short of the tip. */
static void extend_chain(void) {
    if (returning) links--;
    else if (links==9) returning=1;
    else links++;
    ball=enemy+(facing?24+8*links:-24-8*links);
    if (ball<=24 || ball>=232) returning=1;
    zone=links?windup:0;
}

/* CHR background updates follow the RAM state by two frames. Save the
   two scanlines under each stretch of links before compositing it. */
static void chain_picture(byte prior) {
    byte w,right,x,skip=0;
    unsigned y=0x4e00+((unsigned)state<<10);
    if (links && age==9 && lineWidth) {
        /* The chain hand appears one tick before the background links.
           The guard's spinning links have not changed yet. */
        chain_copy(y+(enemy>>1)+(facing?28:4),(const byte*)0x76b9,0x0204);
        chain_copy(lineAddr,(const byte*)(facing?0x76b8:0x78e0-lineWidth),0x0200+lineWidth);
        return;
    }
    if (links && age>=10) {
        byte len=links,edge=(leeX>>1)+22;
        right=facing;
        if (!returning) len--;
        w=4*len+3;
        x=right?28+(enemy>>1):8+(enemy>>1)-w;
        if (!right && !jump && x<edge && x+w>edge) {
            skip=edge-x;
            x+=skip;
            w-=skip;
        }
    } else {
        static const byte widths[]={3,7,11,15,15,11,7,3};
        y=0x5600;
        right=swing&8;
        w=widths[swing&7];
#if REFERENCE
        x=20+(prior>>1)-(facing?4:0);
        if (swing==11 && state>=2) x+=facing?-8:8;
#else
        /* WebNES puts the guard chain behind the raised hand on
           either side. Its inner edge is 12 GT columns off centre. */
        x=(prior>>1)+((state>=2 && (swing&7)==3) ? (facing?4:28) : (facing?16:20));
#endif
        if (!right) x-=w;
#if !REFERENCE
        /* These two spinning rows are background tiles on the PPU.
           Trim the passive swing at a jumper's silhouette. Do not
           change the length, tip or timing of an extended strike. */
        if (saved>=0x4900 && saved<0x5700 && !links) {
            byte l=(byte)saved+1,r=l+18;
            if (x+w>l && x<r) {
                if (right) {
                    /* The fist below needs two saved columns. */
                    if (x+1>=l) return;
                    w=l-x;
                } else {
                    if (x+w<=r) return;
                    skip=r-x;
                    w-=skip;x=r;
                }
            }
        }
#endif
    }
    if (x<20 || x+w>140) return;
    lineAddr=y+x;
    lineWidth=w;
    blit(0x7cb8,(const byte*)lineAddr,0x0200+w);
    chain_copy(lineAddr,(const byte*)(right?0x78e0-w:0x76b8+skip),0x0200+w);
    if (right && state<2 && !facing) {
        /* Chen's raised fist is in front of the rotating chain. */
        screenMemory[78][x+1]=0;
        screenMemory[79][x]=screenMemory[79][x+1]=27;
    }
}

/* $D998 toggles the pattern from bit 1 of the old X coordinate before
   moving the projectile two NES pixels. One projectile at a time in mode 1. */
static void projectile(void) {
    if (zone) {
        /* The PPU displays the previous frame's OAM while collision
           detection uses this frame's position in CPU RAM. */
        if (ball<=248) {
            drawBall=0x5010+((unsigned)zone*6<<8)+(ball>>1);
            drawFlame=flame;
        }
        flame^=(ball>>1)&1;
        ball+=direction?2:-2;
        /* $DA63 removes the sprite on wrap, including the extra tick at $FE. */
        if (direction?ball<4:ball>=250 && ball<254) zone=0;
    }
#if !REFERENCE
    if (drawBall) return;
#endif
    if (underBall) {
        chain_copy(underBall,(const byte*)0x58fa,0x0504);
        underBall=0;
    }
}

#if !REFERENCE
static void move_ball(byte stable) {
    /* While the underlying poses are unchanged, join both footprints
       offscreen. The old sprite stays visible until the single BLIT. */
    if (stable) {
        blit(0x5dfa,(const byte*)(drawBall-direction),0x0505);
        blit(0x5dfb-direction,(const byte*)0x58fa,0x0504);
        blit(0x58fa,(const byte*)(0x5dfa+direction),0x0504);
        spark(0x5dfa+direction,(level==4?24:15)+drawFlame);
        chain_copy(drawBall-direction,(const byte*)0x5dfa,0x0505);
        underBall=drawBall;
        drawBall=0;
        return;
    }
    chain_copy(underBall,(const byte*)0x58fa,0x0504);
    underBall=0;
}
#endif

static void fire(void) {
    zone=windup;
    if (zone==1) usedHigh=1;
    windup=flame=0;
    direction=facing;
    ball=enemy+(facing?(zone==3?14:10):(zone==1?-10:-24));
    if (level==4) {
        byte offset=zone==2?8:16;
        ball=enemy+(facing?offset:-offset);
    }
}

static void render_ball(void) {
    underBall=drawBall;
    drawBall=0;
    blit(0x58fa,(const byte*)underBall,0x0504);
#if !REFERENCE
    /* Compose the first flying frame offscreen as well as later ones. */
    blit(0x5dfa,(const byte*)0x58fa,0x0504);
    spark(0x5dfa,(level==4?24:15)+drawFlame);
    chain_copy(underBall,(const byte*)0x5dfa,0x0504);
#else
    spark(underBall,(level==4?24:15)+drawFlame);
#endif
}

static byte fire_hit(byte x,byte pose) {
    const byte *box;
    byte n=zone;
    if (jump) {
        if (airY>=191 || airY<(zone==1?160:zone==2?170:184)) return 0;
        /* $E00A skips X=$F8, but the high slot starts at X=0. The
           extra INCrement at $E03A then skips the middle slot. */
        if (zone==2 && !usedHigh) return 0;
        n++;
    }
    box=leeBody+8*anim[pose]+2*(n-1);
    do {
        if (box[0]!=128) {
            int d=(signed char)box[0];
            if (reverse) d=-d-box[1];
            d+=x-ball;
            if (d<11 && d+box[1]>=0) return 1;
        }
        box+=2;
    } while (!jump && n++==3);
    return 0;
}

/* $E6B8 delays the first throw, then picks middle, upper and lower
   fireballs on the first, fourth and sixth decisions of the pattern. */
static byte tao_throw(void) {
    if (delay) { delay--; return 0; }
    if (zone) return 0;
    if (++sequence==10) sequence=0;
    windup=sequence==1 || sequence==9?2:sequence==4?1:sequence==6?3:0;
    return windup;
}
#if !REFERENCE
static const unsigned slot[]={0x8000,0x9400,0xa800,0x8040,0x9440,0xa840,0x8080,0x9480,0xa880};
#else
static const unsigned slot[]={0x8000,0x9400,0xa800,0xbc00,0x8040,0x9440,0xa840,0xbc40,0x8080};
#endif
extern void actor_copy(unsigned dst,unsigned src,unsigned size);
extern void expand_actor(unsigned dst,unsigned back,unsigned src,unsigned size);
static void back_at(unsigned dst,byte state) {
    if (level>1) actor_copy(dst,slot[state]+32,0x141e);
    else mirror(dst,state<3?14+state:26+state-3);
}
#define backwards(state,enemy) back_at(0x53fe + ((enemy)>>1),state)

#if !REFERENCE
/* A turn can put both silhouettes in the same columns. Paint the two
   masks together, then expose only the affected span of the stage. */
static byte shake;
#define FLASH_BACK 0x50fa
#if !REFERENCE && VIDEO_MODE==1
#define restore_flash fan_copy
#else
#define restore_flash blit
#endif
#define FLASH_AREA (flash>=0x6400?0x0405:0x0505)
static void compose(byte pose,byte x,byte wx,byte prior) {
    int l=(prior>>1)-6,r=(prior>>1)+38;
    int px=x>>1;
    unsigned size,base=PATCH;
    if (pose<7 || mixed) {
        if (l>px-4) l=px-4;
        if (r<px+35) r=px+35;
    }
    if (mixed) base=FLOOR;
    if (l<20) l=20;
    if (r>140) r=140;
    size=0x1400+r-l;
    /* Chen's chain can consume the first shake slot (44). Build
       through slot 42 so both alternate patches exist even then. */
    /* Use the unshifted distance for both slots. A one-column
       recoil can otherwise switch between widths 64 and 65 and
       overwrite the cached partner. 22 columns + 38 + 4 fit. */
    if (shake>=23 && abs((int)prior-leeX)<=44) {
        base=PATCH+8-l+((shake&1)?80:0);
        if (shake<42) {
            /* Only Lee moves. Both cached poses already include the
               stationary weapon and the part of the spark under him. */
            if (l<px-3) l=px-3;
            if (r>px+34) r=px+34;
            size=0x1400+r-l;
            goto publish;
        }
    }
    black(base+l,size);
    /* The full flying pose extends four GT columns past the normal
       cell. Keep Mu's body and the strike box on the same anchor. */
    if (level==5 && state==8) wx+=facing?8:-8;
    if (facing) back_at(base-2+(wx>>1),state);
    else blit(base+4+(wx>>1),state==1?advance:state==2?guard:state>=3?staff:wang,0x141e);
    if (mixed) airborne(x);
    else if (pose<7) {
        if (pose==4 && anim[4]==7) kick_at(base+0x210,x,reverse);
        else if (reverse) mirror(base+0x2fe + ((x+1)>>1),2*pose+(x&1));
        else paint(base+0x308+px,2*pose+(x&1));
    }
    if (shake==1) blit(FLASH_BACK,(const byte*)(base+flash-0x5400),FLASH_AREA);
    if (shake) spark(base+flash-0x5400,flashId);
publish:
#if VIDEO_MODE==1
    /* The last two score rows overlap the top of the floor strip.
       Include them in the same transfer as the moving opponent. */
    if (life && !jump && !shake)
        blit(base+marker-1,(const byte*)(0x74b6+12*(popup-1)),0x020c);
    /* Two distant fighters can span almost the whole floor. The
       beam can overtake a 98-column copy before it reaches the hand.
       Each actor and its old footprint fit in the outer 44 columns. */
    if ((byte)size>88) {
        present(0x5400+l,(const byte*)(base+l),0x142c);
        l=r-44;
        size=0x142c;
    }
#endif
    present(0x5400+l,(const byte*)(base+l),size);
}
#endif

#if REFERENCE
#define restore_flash blit
#define FLASH_BACK 0x50fa
#endif

static void impact(const byte *strike,byte origin,byte left,byte scored) {
    int offset=(signed char)strike[0];
    byte x=origin-4+(left?-offset-strike[1]:offset);
    byte y=impactY[strike[2]-1];
    flash=0x0810+((unsigned)(y>>1)<<8)+(x>>1);
    flashId=(scored<<2)+((y&1)<<1)+(x&1);
}

/* $DECE tests Lee's active limb before testing his body. $DF4F
   starts the hit timer at 38. The enemy keeps all its health. */
static byte break_ball(byte x,byte pose) {
    const byte *limb=leeStrike+3*anim[pose];
    byte height=limb[2],hand;
    int d;
    if (limb[0]==128) return 0;
    if (jump) {
        if (airY<164 || airY>=190) return 0;
        height=airY<170?1:airY<182?2:3;
    }
    if (height!=zone) return 0;
    hand=x+(reverse?-limb[0]-limb[1]:limb[0]);
    d=(int)ball-hand;
    if (d>=limb[1] || d<(level==3?-8:-11)) return 0;
    pendingMarker=12+(hand>>1);
    flash=0x080e + ((unsigned)(impactY[height-1]>>1)<<8)+(hand>>1);
    flashId=4+2*(impactY[height-1]&1)+(hand&1);
    if (pose==3 && !reverse && !(hand&1)) flashId=17;
    channel3.wavA=127;
    effect=2;
#if !REFERENCE
    play_tick();
#endif
    parry=26;
    if (level==3) returning=1;
    zone=0;
    return 1;
}

#if !REFERENCE
/* The jumper can still be crossing the digits as they expire. Rebuild
   the twelve columns before exposing them, including any overlapping
   pixels of Lee. A visible FILL followed by a redraw loses half a body. */
static void clear_digits(byte x) {
    unsigned start=0x50ff+marker;
    if (jump && saved>=0x4300 && saved<0x5600) {
        unsigned base=PATCH-(saved<0x5100?saved&0xff00:0x5100);
        byte id=4*kicking+2*((airY+1)&1)+(x&1);
        black(base+start,0x050c);
        if (reverse) mirror(base+saved-257,18+id);
        else paint(base+saved-257,14+id);
        chain_copy(start,(const byte*)(base+start),0x050c);
    } else black(start,0x050c);
}
#endif

/* Recoil changes only OAM placement. Preserve both hit boxes and the
   original positions for the next simulation tick. */
static void recoil(byte pose,byte x,byte shift,const byte *other) {
    byte wx=enemy+shift;
#if !REFERENCE
    compose(pose,x,wx,enemy);
#else
    if (facing) {
        black(0x53fe + (enemy>>1),0x1428);
        backwards(state,wx);
        if (pose==4 && anim[4]==7) high_kick(x,1);
        else mirror(0x56fe + ((x+1)>>1),2*pose+(x&1));
    } else {
        if (points) {
            if (!shift) black(0x5422+(enemy>>1),0x1404);
            blit(0x5404+(wx>>1),other,0x141e);
            /* The overlap already contains this tick's enemy pixels. */
            other=0;
        }
        player(2*pose+(x&1),x,wx,other);
    }
#endif
}
#if !REFERENCE
/* The rest of the floor is unchanged. A full-width BLIT needs more
   than a refresh, so present only the two occupied rectangles. */
static void end_pose(byte x,byte both) {
    byte l=(x>>1)-3, w=39;
    if (l<20) l=20;
    if (l>101) l=101;
    if (both) {
        byte e=(enemy>>1)-4;
        if (e<20) e=20;
        if (e>101) e=101;
        if (abs((int)e-l)<=28) {
            w+=abs((int)e-l);
            if (e<l) l=e;
        } else present(0x5400+e,(const byte*)(PATCH+e),0x1427);
    }
    present(0x5400+l,(const byte*)(PATCH+l),0x1400+w);
}
#endif
/* $D5AA. After the last hit the two leg poses alternate six times,
   synchronized to bit 3 of the NES frame counter. */
static void fallen(byte x,byte t,const byte *other) {
    byte n=45,feet=0,count=0,now;
    for (;;) {
        while (ticks==t) {}
        t++;
        audio();
        if (cancelled) return;
        n++;
        if (n<56) continue;
        now=n>=88 && !((t+27)&8);
        if (n!=56 && now==feet) continue;
        if (n==56 || now) fall_sound(now);
        else count++;
        feet=now;
#if !REFERENCE
        /* Build both leg positions on the same clean floor. After the
           initial fall the staff and torso stay onscreen between flips. */
        if (n==56) {
            unsigned pos=PATCH+0xc06+(x>>1);
            black(PATCH+20,0x1478);
            if (facing) back_at(PATCH-2+(enemy>>1),state);
            else blit(PATCH+4+(enemy>>1),other,0x141e);
            blit(UNDER,(const byte*)pos,0x0814);
            spark(UNDER,9);
            spark(pos,8);
            end_pose(x,1);
        } else present(0x6006+(x>>1),(const byte*)(feet?UNDER:PATCH+0xc06+(x>>1)),0x0814);
#else
        black(0x5414,0x1478);
        if (facing) backwards(state,enemy);
        else blit(0x5404+(enemy>>1),other,0x141e);
        spark(0x6006+(x>>1),8+feet);
#endif
        if (count==6) {
            while (ticks==t) {}
            return;
        }
    }
}

/* Bank 2 stores WebNES poses as palette pairs. Bank 3 caches a complete
   stage in both directions, including its knockdown and special attacks. */
#if !REFERENCE
extern void bank_mask(unsigned dst,unsigned id);
static void init_masks(void) {
    byte i;
    unsigned src=0xc800;
    for (i=0;i<sizeof uploads/sizeof uploads[0];i++)
        actor_copy(uploads[i][0],uploads[i][1],uploads[i][2]);
    actor_copy(0x80c0,0x0828,0x2828);
    black(0x08a0,0x7860);
    for (i=0;i<14;i++) paint((unsigned)poses[i],i);
    bank_mask((unsigned)wang,AUX_MASK);
    bank_mask((unsigned)advance,AUX_MASK+1);
    bank_mask((unsigned)guard,AUX_MASK+2);
    bank_mask(0x08fa,AUX_MASK+3);
    bank_mask(0x76b8,AUX_MASK+4);
#if VIDEO_MODE==1
    /* $71b6..$75d9 fits between UNDER and the staff clear at $60da.
       The chain begins immediately below the score cells. */
    bank_mask(0x71b6,AUX_MASK+5);
#endif
    /* Masks are live even in the first fight, so the IRQ must run
       in both mappings before the first button press. */
    do {
        blit(0x2400,(const byte*)src,0x0c80);
        actor_copy(src,0x2400,0x0c80);
        src+=128;
        if (!(byte)src) src+=0x0b00;
    } while (src!=0xe000);
}
#endif
static void set_actor(byte actor) {
    static byte current=1;
    static const byte *cells[]={wang,advance,guard};
    byte i;
    if (current==actor) return;
    if (current==1 || actor==1) {
        for (i=0;i<3;i++) {
            unsigned home=(unsigned)cells[i],backup=0xb0a0+0x1400*i;
            if (actor==1) bank_copy(home,backup,0x141e);
            else bank_copy(backup,home,0x141e);
        }
    }
    current=actor;
    if (actor>1) {
        const byte *s=actorSpec+36*(actor-2);
        /* The stage card is blank here. Hide the scratch pages during
           unpacking, then let show(arena) map them back. */
        for (i=28;i<48;i++) videoTable[2*i]=8;
        if (actor&1) {
            unsigned src=actor==3?0xb0c0:0xd4c0;
            bank_copy(0x2400,src,0x1228);
            bank_copy(0x2428,src+0x1200,0x1228);
            if (actor==5) bank_copy(0x2450,0x9cf0,0x0c0d);
        } else bank_copy(0x2400,actor==2?0x88b0:0x9cb0,0x1250);
#if !REFERENCE
        audio();
        musicIRQ=1;
#endif
        memcpy((byte*)0x2490,actorPalette,sizeof actorPalette);
        for (i=0;i<9;i++,s+=4) {
            unsigned dest=slot[i]+((unsigned)s[1]<<8);
            if (s[3]) expand_actor(dest+s[0],dest+61-s[0],0x2400+s[2],
                                   ((20-s[1])<<8)+s[3]);
            if (i<3) actor_copy((unsigned)cells[i],slot[i],0x141e);
            audio();
        }
        black(0x2400,0x14a0);
#if !REFERENCE
        audio();
        musicIRQ=0;
#endif
    }
}

static void show_score(void) {
    byte i;
    for (i=0;i<4;i++) glyph(0x1f1c+i*4,score[i]);
}

static void celebration(byte x,byte pose,byte left) {
#if !REFERENCE
#define DANCE PATCH
#else
#define DANCE 0x5400
#endif
    black(DANCE+20,0x1478);
    if (level==1) spark(DANCE+0x805+(enemy>>1),23);
    else actor_copy(DANCE+4+(enemy>>1),slot[7],0x141e);
#if !REFERENCE
    if (pose==255) {end_pose(x,0);return;}
#endif
    if (pose==7) kick_at(DANCE+0x210,x,left);
    else if (left) mirror(DANCE+0x2fe + ((x+1)>>1),2*pose+(x&1));
    else paint(DANCE+0x308+(x>>1),2*pose+(x&1));
#if !REFERENCE
    end_pose(x,out);
#endif
#undef DANCE
}

static void advance_clock(byte *t,byte count) {
    do {
        while (ticks==*t) {}
        ++*t;
        audio();
        if (cancelled) return;
    } while (--count);
}

#if !REFERENCE
static void gong_exit(byte,byte);
#endif
/* $D450 through $D525. The first frame here is 41 ticks after the hit. */
static void won(byte x,byte t) {
    static const byte poses[]={3,7,6,6,7,3};
    byte i;
    advance_clock(&t,1);
    fall_sound(0);
#if !REFERENCE
    /* A flying finisher can freeze before the normal landing restores
       the window and gong above the ground strip. */
    if (saved) {
        present(saved,(const byte*)UNDER,0x0e14);
        saved=jump=0;
    }
#endif
    celebration(x,0,reverse);
    advance_clock(&t,26);
    if (cancelled) return;
    black(0x50ff+marker,0x050c);
    life=0;
    celebration(x,0,reverse);
    advance_clock(&t,5);
    out=0;
    win_music();
#if !REFERENCE
    musicIRQ=1;
#endif
    for (i=0;i<6;i++) {
        if (cancelled) return;
        effect=5;
        advance_clock(&t,2);
        celebration(x,poses[i],i&1);
        advance_clock(&t,15);
        celebration(x,i==2?2:0,i&1);
        advance_clock(&t,13);
    }
    spark(0x5a0d + ((x+1)>>1),12);
    if (!damage) {
        add_score(50);
        show_score();
        effect=4;
    }
    advance_clock(&t,50);
    while (damage<9) {
        if (cancelled) return;
        bar(++damage,0);
        add_score(8);
        effect=3;
        advance_clock(&t,1);
        show_score();
        advance_clock(&t,10);
    }
    advance_clock(&t,100);
#if !REFERENCE
    if (level==5 && !cancelled) gong_exit(x,t);
    musicIRQ=0;
#endif
}

#if !REFERENCE
/* A controller recording, one sequence per opponent. Directions carry
   a duration. Attacks consume one command, then the normal input lock
   or jump finishes before the next command. No position or health edits. */
#define VERTICAL buttonUp
/* Bank 3 has 64 spare columns after each pair of reflected actors.
   Load the current input sequence into the unused end of a scratch
   row. A zero-duration wait ends a shorter sequence. */
#define PAD_SCRIPT ((byte*)0x24c0)
static const byte *routine;
static byte held,moveKey,demoBeat,parries;
static byte auto_keys(void) {
    if (jump) {
        if (moveKey==VERTICAL) return buttonB|buttonA;
        if ((moveKey&buttonA) && jump<31) return 0;
        return buttonB;
    }
    if (!held) {
        moveKey=*routine++;
        if (moveKey>=buttonUp) return moveKey;
        held=*routine++;
        if (!held) {routine-=2;return 0;}
    }
    held--;
    return moveKey;
}
#else
/* $D6BE advances only when Lee can take a new command. $30 keeps
   walking toward the live opponent until reaching the close range. */
static byte demo_keys(void) {
    byte op=demoScript[demoPC];
    if (op==255) return 255;
    if (op==48) {
        if (abs((int)enemy-leeX)>wangRanges[1])
            return enemy>leeX?buttonRight:buttonLeft;
        op=0;
    }
    demoPC++;
    return (op&15)|((op&48)<<2);
}
#endif

static void label(unsigned,byte,const char *);
#if !REFERENCE
static byte outcome,fan[3],fanX[3],thrown,hits,interval,glint;
static unsigned fanFlash,previousFan[3];
static byte lastX,lastPose,lastFacing,lastFlash;
static void fans_tick(void) {
    byte i,v;
    if (thrown<10 && !interval) {
        v=throws[(roundNo&31)+thrown];
        i=v&3;
        if (fan[i]) {
            i=2;
            while (fan[i]) { if (!i) goto move; --i; }
        }
        fan[i]=v;
        fanX[i]=248;
        interval=(v&60)*2;
        if (!interval) interval=255;
        thrown++;
    }
    if (thrown<10 && interval) interval--;
move:
    for (i=0;i<3;i++) if ((v=fan[i])) {
        byte n=1+(v>>7);
        do {
            fanX[i]+=v&64?1:-1;
            if (fanX[i]==248) { fan[i]=0;break; }
        } while (--n);
    }
}
/* The shuriken, dagger and fan use the upper, middle and lower slots.
   The priority order matters when two cross Lee on the same tick. */
static byte fan_keys(byte x) {
    byte i,best=255,cmd=0;
    for (i=0;i<3;i++) if (fan[i]) {
        byte right=!(fan[i]&64);
        int d=right?(int)fanX[i]-x:(int)x-fanX[i];
        if (d>0 && d<best && d<=(fan[i]&128?41:36)) {
            best=d;
            cmd=right?buttonRight:buttonLeft;
            cmd|=i==1?buttonA:i==2?buttonDown|buttonB:buttonB;
        }
    }
    /* Separate overlapping throws by walking between counters. The
       incoming order reverses in the middle of the stage cycle. */
    if (!cmd && roundNo<7 && x>88) return buttonLeft;
    if (!cmd && roundNo>=7 && roundNo<11 && x<140) return buttonRight;
    return cmd;
}
static void fan_step(byte x,byte pose) {
    byte i,at,bit=0;
    const byte *limb=leeStrike+3*anim[pose];
    outcome=0;
    if (glint) glint--;
    if (limb[0]!=128) {
        i=limb[2]-1;
        if (jump) i=airY<170?0:airY<182?1:2;
        if (fan[i] && (!jump || (airY>=164 && airY<190))) {
            int gap;
            at=reverse?x-limb[0]-limb[1]:x+limb[0];
            gap=(int)fanX[i]-at;
            if (gap<limb[1] && gap>=-11) {
                fan[i]=0;
                hits++;
                effect=2;play_tick();
                add_score(2);
                show_score();
                glint=8;
                fanFlash=0x000e +((unsigned)(impactY[i]>>1)<<8)+(at>>1);
            }
        }
    }
    for (i=0;i<3;i++) if (fan[i]) {
        bit=1;
        /* The most distant body edge is 22 NES pixels from Lee.
           Even with the 11-pixel weapon, no contact lies outside
           [-32,32]. Only inspect body zones for a nearby throw. */
        if ((byte)(fanX[i]-x+32)>64) continue;
        zone=i+1;ball=fanX[i];usedHigh=1;
        if (fire_hit(x,pose)) {
            zone=0;
            outcome=2;return;
        }
    }
    zone=0;
    if (!bit && thrown==10 && !glint) outcome=1;
}
/* Chen's advance and guard cells are free until set_actor loads Lang
   or restores Wang. Fit all eight rotations in their 60 x 20 pixels.
   The middle projectile uses rows 2..12, the other two use 1..7. */
static const unsigned rotations[]={0x5da0,0x5dac,0x5db8,0x5dc4,
                                   0x6aa0,0x6aa7,0x6aae,0x6ab5};
static void prepare_fans(void) {
    byte i;
    black((unsigned)advance,0x1430);
    for (i=0;i<8;i++)
        spark(rotations[i]-(i<4?512:256),26+i);
}
static void fan_draw(byte pose,byte x) {
    static const unsigned base[]={0x110,0x60c,0xd10};
    static const unsigned shape[]={0x707,0xb0c,0x707};
    static unsigned at[3];
    byte i,u;
    /* The left-facing hit flash starts at -3, the longest kick
       ends at +32. Include one column of travel on either side. */
    byte left=x<48?20:x>212?102:(x>>1)-4;
    byte repaint=pose>=7 || ((glint==0)!=(lastFlash==0)) || x!=lastX ||
                 pose!=lastPose || reverse!=lastFacing;
    if (!lastX) black(FLOOR+20,0x1478);
    lastFlash=glint;lastX=x;lastPose=pose;lastFacing=reverse;
    for (i=0;i<3;i++) {
        unsigned old=previousFan[i];
        if (old) {
            black(FLOOR+old,shape[i]);
            if ((byte)(old+11-left)<49) repaint=1;
        }
        at[i]=0;
        if (!fan[i]) continue;
        u=fanX[i]>>1;
        if (u<(i==1?8:4) || u>(i==1?116:112)) continue;
        at[i]=base[i]+u;
        if ((byte)(at[i]+11-left)<49) repaint=1;
    }
    if (repaint) black(FLOOR+left,0x1426);
    for (i=0;i<3;i++) if (at[i]) {
        byte id=((fanX[i]>>2)&3)+(i==1?0:4);
        blit(FLOOR+at[i],(const byte*)rotations[id],shape[i]);
    }
    if (repaint) {
        if (pose>=7) {
            mixed=1;airborne(x);mixed=0;
        } else {
            if (saved) { present(saved,(const byte*)UNDER,0x0e14);saved=0; }
            if (pose==4 && anim[4]==7) kick_at(FLOOR+0x210,x,reverse);
            else if (reverse) mirror(FLOOR+0x2fe +((x+1)>>1),2*pose+(x&1));
            else paint(FLOOR+0x308+(x>>1),2*pose+(x&1));
        }
        if (glint) spark(FLOOR+fanFlash-0x4c00,4);
        present(0x5400+left,(const byte*)(FLOOR+left),0x1426);
    }
    /* Keep the character and close objects in one transfer. Update
       distant weapons with their two pixels of travel on either side. */
    for (i=0;i<3;i++) {
        unsigned a=at[i],b=previousFan[i];
        if (b || a) {
            unsigned p=a && (!b || a<b)?a:b;
            unsigned size=shape[i];
            if (a && b) size+=a+b-2*p;
            if ((byte)p<left || (byte)p+(byte)size>left+38)
                fan_copy(0x5400+p,(const byte*)(FLOOR+p),size);
            previousFan[i]=a;
        }
    }
}
/* Keep the combat loop's page boundaries and input timing stable. */
static void __attribute__((place(0xa839,0xbfff))) fan_result(byte x,byte t,byte hurt) {
    byte i;
    t=ticks;
    musicIRQ=0;out=1;
    channel1.wavA=channel2.wavA=127;
    if (saved) {present(saved,(const byte*)UNDER,0x0e14);saved=0;}
    if (hurt) hurt_sound();
    for (i=0;i<(hurt?13:1);i++) {
        black(PATCH+20,0x1478);
        if (hurt) spark(PATCH+0xc06+(x>>1),8+(i&1));
        else paint(PATCH+0x308+(x>>1),x&1);
#if VIDEO_MODE==1
        /* A full 120-column copy cannot fit between two scans. */
        if (!i) {
            present(0x5414,(const byte*)(PATCH+20),0x143c);
            present(0x5450,(const byte*)(PATCH+80),0x143c);
        } else end_pose(x,0);
#else
        present(0x5414,(const byte*)(PATCH+20),0x1478);
#endif
        if (hurt && !(i&1)) fall_sound(i!=0);
        advance_clock(&t,i?8:hurt?19:1);
        if (cancelled) return;
    }
    black(PATCH,0x0a60);
    label(PATCH+12,63,"NUMBER OF HITS");
    glyph(PATCH+72,hits/10);glyph(PATCH+76,hits%10);
    present(0x7020,(const byte*)PATCH,0x0a60);
    advance_clock(&t,62);
    if (hits==10 && !cancelled) {
        spark(0x5a0d+((x+1)>>1),12);
        black(PATCH,0x0a60);
        label(PATCH+24,63,"PERFECT 5000");
        present(0x7020,(const byte*)PATCH,0x0a60);
        add_score(50);show_score();effect=4;play_tick();
    }
    advance_clock(&t,hits==10?92:62);
}
#endif

static void fight(void) {
    const byte *other=wang;
    byte x=entryX, phase=0,t;
    byte keys, next, oldpose=0, pose, pressed, last=0;
    byte attack=0, lock=0, crouched=0;
    byte prior,turn=0,choice=6,loaded=255,stun=0;
    byte dirty,freeze=0,cool=0,chain=0;
    byte flight=0;
#if !REFERENCE
    byte speed=roundNo+(hard?2:0);
    byte restart=22-2*(speed>=20?1:tempo[speed]);
    byte chance=wangChance[hard?4:roundNo<5?roundNo:5];
#else
    /* Preserve the per-decision table read in the timed NES replay. */
#define chance wangChance[hard?4:0]
#endif
    const byte *timing=level>=4?lateTiming+3*(level-4):wangTiming;
    const byte *ranges=level==5?actorRanges5:level==4?actorRanges4:level==3?chenRanges:level==2?taoRanges:wangRanges;
    const byte *body=level==5?actorBody5:level==4?actorBody4:level==3?chenBody:level==2?taoBody:wangBody;
    const byte *strike=level==5?actorStrike5:level==4?actorStrike4:level==3?chenStrike:level==2?taoStrike:wangStrike;
    damage=loss=0;
    drawBall=underBall=zone=windup=sequence=parry=usedHigh=0;
    pendingTao=0;
    delay=6;
#if REFERENCE
    leeX=x;
#endif
    enemy=152;timer=state=age=retreat=facing=0;
    if (level==4) { enemy=160;timer=20; }
    if (level==5) timer=2;
    if (level==3) {
        enemy=160;timer=23;chain=1;
        links=returning=lineWidth=0;swing=1;
    }
    jump=saved=reverse=0;
#if !REFERENCE
    if (autoPlay) {
        actor_copy((unsigned)PAD_SCRIPT,0x7fc0+((unsigned)(groups[roundNo]+level)<<8),0x0128);
        routine=PAD_SCRIPT;
        held=demoBeat=0;
    }
    technique=parries=0;
    if (bonus) {
        x=128;enemy=255;
        lastX=0;
        previousFan[0]=previousFan[1]=previousFan[2]=0;
        fan[0]=fan[1]=fan[2]=thrown=hits=interval=glint=0;
        black(0x7020,0x0a60);
        label(0x7038,63,"BONUS  STAGE");
    }
    audio(); musicIRQ=1;
    /* Both initial poses have an empty border. The stage has already
       cleared it, so copy only the occupied columns on the opening tick. */
    if (!bonus) present(0x5408+(enemy>>1),wang+4,0x1414);
    walk_copy(0x5809+(x>>1),poses[x&1]+257,0x100e);
    remap(arenaMap);
    /* Publish the initial position when both opening copies are done. */
    leeX=x;
#else
    blit(0x5404+(enemy>>1),wang,0x141e);
    blit(0x5708+(x>>1),poses[x&1],0x111a);
#endif
    t=ticks;
#if VIDEO_MODE == 2 && !REFERENCE
    /* Expose both opening poses for a full 30 Hz picture. */
    while (ticks==t) {}
    t++;
#endif
#if REFERENCE
    /* The first chain update follows one idle OAM tick. */
    if (level==3) { while (ticks==t) {} t++; }
#endif
    for (;;) {
        while (ticks==t) {}
#if REFERENCE
        /* Limit attract playback to one command per refresh even when a
           mirrored draw used the remainder of the previous tick. */
        if (demo) t=ticks;
        else
#endif
        t++;
#if !REFERENCE && VIDEO_MODE==1
        /* The IRQ clocks both lanes and any running effect. */
        if (musicIRQ && !effect) played=ticks;
        else audio();
#else
        audio();
#endif
#if !REFERENCE
        fightTick=t;hitStop=freeze;
        /* A close fight can queue more than sixteen samples. */
        keys=~pads[t&(VIDEO_MODE==1?63:31)];
        if (cancelled) return;
#else
        keys=~buttonState;
        if (demo && (keys&(buttonA|buttonStart))) return;
#endif
        pressed=keys&~last;
        last=keys;
        if (cool) cool--;
        if ((zone ? !cool : underBall!=0) && (level==2 || level==4)) projectile();
        if (parry) {
            if (--parry==25) {
                blit(FLASH_BACK,(const byte*)flash,0x0505);
                spark(flash,flashId);
            } else if (parry==24) {
                restore_flash(flash,(const byte*)FLASH_BACK,0x0505);
                points=1;
                award();
                points=0;
                show_score();
            }
        }
#if !REFERENCE && VIDEO_MODE==1
        /* The guarded scan of the hit reaches OUT one refresh later.
           Keep the grounded spark visible until the next picture. */
        if (points && cool==(jump?24:23)) {
#else
        if (points && cool==24) {
#endif
#if !REFERENCE
            /* Retire the spark before drawing the popup. The score and
               high-score writes can otherwise straddle the next scan. */
            if (!jump && freeze==(VIDEO_MODE==1?4:5)) restore_flash(flash,(const byte*)FLASH_BACK,FLASH_AREA);
#endif
            award();
        }
#if !REFERENCE && VIDEO_MODE==1
        if (points && cool==(jump?23:22)) {
#else
        if (points && cool==23) {
#endif
#if REFERENCE
            byte digit;
            for (digit=0;digit<4;digit++) glyph(0x1f1c+digit*4,score[digit]);
#else
            show_score();
#endif
            points=0;
        }
        /* Retire a previous grounded score before Lee's head reaches
           its rows. During an air hit the pose can then stay frozen
           without a later popup erase cutting through his face. */
        if (life && (!--life || (!REFERENCE && jump==6))) {
            life=0;
#if !REFERENCE
            clear_digits(x);
            if (saved && jump) {
                mixed=1;
                compose(7+kicking,x,enemy,enemy);
                mixed=0;
            } else if (facing) {
                /* Redrawing only the opponent after erasing the score
                   used to hide the standing kick for one refresh. */
                compose(oldpose,x,enemy,enemy);
            } else chain_copy(0x5404+(enemy>>1),other,0x021e);
#else
            black(0x50ff+marker,0x050c);
            if (level==1 && facing) backwards(state,enemy);
            else if (!facing) blit(0x5404+(enemy>>1),other,0x021e);
#endif
        }
        if (freeze) {
            freeze--;
            if (level==3 && returning && freeze==44 && !points) {
                bar(damage,0);
                spark(flash,(flashId==19 && oldpose==0 && !reverse && !facing && ball==x)?20:flashId);
                continue;
            }
            if (level==3 && returning && links && freeze<=12 && freeze && !(freeze&1)) {
                if (lineWidth) chain_copy(lineAddr,(const byte*)0x7cb8,0x0200+lineWidth);
                extend_chain();
                if (links) chain_picture(enemy);
                else {
                    lineWidth=0;
#if !REFERENCE
                    /* Freeze can finish the return before the normal
                       windup tick. Do not decrement zero on resume. */
                    returning=2;
#endif
                }
            }
            if (loss==9) {
#if !REFERENCE
                musicIRQ=0;
#endif
                out=1;
                channel1.wavA=channel2.wavA=127;
                if (freeze==3) {
                    won(x,t);
                    return;
                }
            }
            if (freeze==39 && points && !demo) bar(loss,1);
            if (points && freeze==43) spark(flash,flashId);
            if (points && !jump && (freeze==42 || freeze==41 || freeze==40 || freeze==38)) {
#if !REFERENCE
                shake=2;
#endif
                recoil(oldpose,x,(freeze==42 || freeze==40)?8:0,other);
#if !REFERENCE
                shake=0;
#else
                spark(flash,flashId);
#endif
            } else if (!REFERENCE && !points && freeze>=23 && ((freeze&1)
#if VIDEO_MODE==1
                /* Retain both initial recoil poses. If behind, wait six
                   ticks between later shifts while still polling input. */
                || (freeze<42 && (byte)(ticks-t)>=6 && freeze!=36 && freeze!=30 && freeze!=24)
#endif
                )) {
                /* Hold each recoil pose for at least two ticks. */
                continue;
            } else if (!points && jump && freeze>=23) {
                if (REFERENCE && saved) blit(saved,(const byte*)UNDER,0x0f16);
                airborne(x+((freeze&(!REFERENCE?2:1))?0:2));
                spark(flash,flashId);
            } else if (!points && freeze>=23) {
#if !REFERENCE
                /* Both poses must populate the cache before reuse. */
                shake=22+(freeze>>1);
#endif
                recoil(oldpose,x+((freeze&(!REFERENCE?2:1))?0:2),0,other);
#if !REFERENCE
                shake=0;
#else
                spark(flash,flashId);
#endif
            }
            if (!jump && freeze==(points?11:19)) {
                lock=0;
                if (!out || loss==9) oldpose=0;
#if !REFERENCE
                shake=1;
                recoil(oldpose,x,0,other);
                shake=0;
#else
                recoil(oldpose,x,0,other);
                blit(FLASH_BACK,(const byte*)flash,0x0505);
                spark(flash,flashId);
#endif
            }
#if !REFERENCE
            if (freeze==5 && !points && !jump) restore_flash(flash,(const byte*)FLASH_BACK,FLASH_AREA);
#else
            if (freeze==(points?4:6) && !jump) blit(flash,(const byte*)FLASH_BACK,0x0505);
#endif
            if (freeze) continue;
            if (out) {
                fallen(x,t,other);
                return;
            }
        }
#if REFERENCE
        if (level==3 && lineWidth && !(links && age==8)) {
            chain_copy(lineAddr,(const byte*)0x7cb8,0x0200+lineWidth);
            lineWidth=0;
        }
#endif
#if !REFERENCE
        if (bonus) {
            fans_tick();
            if (autoPlay) keys=pressed=lock?0:fan_keys(x);
            if (!jump && !lock && (keys&3)) reverse=(keys&buttonLeft)!=0;
        } else if (autoPlay) {
            demoBeat++;
            keys=pressed=lock?0:auto_keys();
        }
#else
        if (demo) {
            keys=pressed=0;
            if (!jump && !lock && !turn) {
                keys=pressed=demo_keys();
#if REFERENCE
                t=ticks;
#endif
                if (keys==255) return;
            }
        }
#endif
        next=x;
        if (!lock && !jump && (pressed&buttonUp)) {
            jump=1;
            airY=191;
            dx=(keys&buttonRight)?4:(keys&buttonLeft)?-4:0;
            kicking=kickAge=phase=0;
        }
        if (!jump && !lock && (pressed&(buttonA|buttonB))) {
            crouched=keys&buttonDown;
            attack=(keys&buttonA)?3:4;
            if (crouched) attack+=2;
            /* $D366 and $D36F select the high kick on either direction. */
            if (attack==4) anim[4]=keys&(buttonLeft|buttonRight)?7:3;
            channel3.wavA=127;
            effect=1;
#if !REFERENCE
            play_tick();
#endif
            lock=21;
        }
        pose=0;
        if (jump) {
            if (!(jump&1) && jump<=50) {
                airY+=jumpDelta[(jump>>1)-1];
#if !REFERENCE
                /* A projectile can reverse the ascent between steps. */
                if (airY>191) airY=191;
#endif
                next=x+dx;
                if (next<30 || next>=230) { next=x; dx=-dx; }
                if (!kickAge && (keys&buttonB) && jump<40) kickAge=1;
                if (kickAge==1) {
                    effect=1;
#if !REFERENCE
                    play_tick();
#endif
                }
#if !REFERENCE
                if (kickAge && (keys&buttonA)) kickAge=2;
#endif
                kicking=kickAge && kickAge<=7;
                if (kickAge) kickAge++;
                if (jump==50) kicking=0;
            }
            pose=jump==1?oldpose:7+kicking;
            if (++jump>52) {
                jump=0; pose=0;
            }
        } else if (lock) {
            if (lock<=20 && lock>=6) pose=attack;
            else if (crouched) pose=2;
            lock--;
            phase=0;
        } else if (keys&buttonDown) {
            pose=2;
            phase=0;
        } else {
            if ((keys&buttonRight) && x<222 && (x>=enemy || x+24<enemy)) next++;
            if ((keys&buttonLeft) && x>34 && (x<enemy || x>enemy+24)) next--;
            phase=next!=x ? (phase+1)&7 : 0;
            pose=phase>>2;
        }
        prior=enemy;
#if !REFERENCE
        if (bonus) {
            fan_step(next,pose);
            if (outcome) { fan_result(next,t,outcome==2);return; }
            if ((t&1) && (VIDEO_MODE==2 || (byte)(ticks-t)<3 ||
                    ((t&2) && ((t&4) || (byte)(ticks-t)<7 || glint))))
                fan_draw(pose,next);
            goto rendered;
        }
#endif
        dirty=0;
        if (parry>=16) {
            /* Only the enemy's motion pauses during a projectile hit. */
        } else if (stun) {
            if (!--stun) {
                state=0;
                timer=retreat?22:18;
                dirty=1;
                if (retreat) {
                    if (next>=enemy && enemy>=50) enemy-=8;
                    else if (next<enemy && enemy<=208) enemy+=8;
                    retreat=2;
                }
            }
        } else if (retreat==5 && !freeze) {
            /* $E7C2 backs Tao out of range in steps on alternate ticks. */
            if (!(++timer&1)) {
                if (abs((int)enemy-next)>ranges[4] ||
                    (next<enemy?enemy>=216:enemy<=40)) {
                    retreat=0;
                    timer=22;
                } else {
                    enemy+=next<enemy?8:-8;
                    state=((enemy-8*facing)&8)?0:1;
                    dirty=1;
                }
            }
        } else if (retreat && !freeze) {
            /* At close range Wang waits until a jumper is down, then
               backs off in eight-pixel steps. */
            if (!jump || jump==52) {
                if (retreat==4 && !jump) {retreat=1;}
                else {
                if (retreat==1 || retreat==4) {
                    if (next>=enemy && enemy>=50) enemy-=8;
                    else if (next<enemy && enemy<=208) enemy+=8;
                    dirty=1;
                    state=((enemy-8*facing)&8)?0:1;
                    retreat=2;
                } else if (retreat++==3) {
                    retreat=0;
                    timer=22;
                }
                }
            }
        } else if (!freeze && (state<2 || (level==3 && returning==3))) {
#if !REFERENCE
            /* A repeatable idle counter keeps a pad recording in sync
               across video modes. Live play uses the GT entropy byte. */
            byte beat=t,roll=entropy[0];
            if (autoPlay) {
                beat=demoBeat;
                roll=beat^(beat<<3);
            }
#else
#define beat t
#define roll entropy[0]
#endif
            timer++;
            if (timer==(level==4?20:18) && state==1) {
                state=0;
                dirty=1;
            }
            /* $E511 forces another step after four attacks. At close
               range $E533 can start a strike before the delay expires. */
            if (timer==24 || (!(timer&1) && (!jump || level==2) && !turn &&
                (chain==4 || (roll>=chance &&
                abs((int)enemy-next)<=ranges[1]) ||
                (level==2 && abs((int)enemy-next)<=ranges[0])))) {
                byte distance=abs((int)enemy-next);
#if !REFERENCE
                timer=restart;
#else
                timer=0;
#endif
                dirty=1;
                if (level==3) returning=0;
                if (distance<=ranges[0]) {
                    retreat=(level==2 || level>=4)?5:4;dirty=0;
                } else if (level>=2 && chain!=4 &&
                        ((distance>ranges[4] && distance<=ranges[5]) ||
                         (distance>ranges[2] && distance<=ranges[3] && !((beat+35)&2)))) {
                    chain++;
                    if (level>=4) {
                        if (delay || zone) {
                            if (delay) delay--;
                            if (chain<4) { timer=22; dirty=0; }
                            else {chain=0;goto step;}
                        } else if (level==4) {
                            /* $E68D, $E696, $E6A5. One active OAM slot. */
                            sequence=(sequence+1)%10;
                            windup=sequence<7?sequence&3:0;
#if !REFERENCE
                            if ((roundNo&1) && windup>1) windup=5-windup;
#endif
                            if (!windup) goto step;
                            choice=windup==1?8:windup+2;
                            state=2;age=0;
                        } else {
                            /* Mu's $EE duration comes from $E60E..$E614. */
                            flight=roll&1?31:roll&2?18:28;
                            choice=8;state=2;age=0;
                        }
                    } else if (level==3) {
                        if (delay) {delay--;timer=22;dirty=0;}
                        else if (!((beat+16)&48)) {chain=0;goto step;}
                        else {
                            if (++sequence>=3) sequence=0;
                            choice=sequence+3;
                            windup=sequence+1;
                            state=2;
                            age=0;
                        }
                    } else if (tao_throw()) {
                        choice=windup+2;
                        state=2;
                        age=0;
                    } else {
                        timer=22;
                        dirty=0;
                    }
                } else if (distance<=ranges[2] && chain<4) {
                    chain++;
                    if (level==5) choice=actorMoves5[anim[pose]];
                    else if (level==4) choice=actorMoves4[anim[pose]];
                    else if (level==3) choice=chenMoves[anim[pose]];
                    else if (level==2) choice=taoMoves[anim[pose]];
                    else {
                        choice=wangMoves[anim[pose]];
                        choice=choice==5?2:choice+2;
                    }
                    if (choice) {
                        state=2;
                        age=0;
                    } else {
                        timer=2;
                        goto step;
                    }
                } else {
                    if (level==2 && chain<4 && distance>ranges[3]) chain++;
                    else chain=0;
step:
                    if (next<enemy) enemy-=8; else enemy+=8;
                    state=((enemy-8*facing)&8)?0:1;
                }
            }
#if REFERENCE
#undef beat
#undef roll
#endif
        } else if (level==5 && state==8) {
            /* $F02A moves four NES pixels per tick, bounded by $38/$C8. */
            enemy+=facing?4:-4;
            dirty=1;
            if (!--flight || enemy<56 || enemy>=200) {
                state=0;timer=22;turn=4;flight=0;
            }
        } else if (level==3 && windup) {
            if (++age>=8 && !(age&1)) {
                if (age==8) {state=choice;dirty=1;}
                if (returning==2) {
                    returning=3;
                    windup=0;
                    if (chain==4) chain=0;
                    timer=22;
                } else {
                    extend_chain();
                    if (!links) returning=2;
                }
            }
        } else if (!freeze) {
            age++;
            if (age==2*(timing[0]-1-timing[1])) {
                state=choice;
                if (windup) fire();
                dirty=1;
            }
            if (age==2*(timing[0]-1-timing[2])) {
                state=0;
                dirty=1;
                timer=abs((int)enemy-next)<=ranges[0]?22:18;
            }
        }
        /* As in $D757, stay facing the same way until landing recovery. */
        if (!jump && oldpose>=7) turn=4;
        if (turn) {
            turn--;
            if (turn==2 && facing!=(next>enemy)) {
                facing=next>enemy;
                enemy+=facing?8:-8;
                if (REFERENCE && !facing) black(0x5414,0x1478);
                dirty=1;
            }
            if (!turn && reverse!=facing) {
                reverse=facing;
                dirty=1;
            }
        }
        /* Stop the swing before a simultaneous staff redraw can straddle
           the next video frame. The impact sequence begins on the next tick. */
        if (lock || pose==8) {
            if (!cool && ((!jump && pose>=3 && lock>=10 && lock<=15) ||
                          (pose==8 && airY>=163 && airY<171)) &&
                connects(leeStrike+3*anim[pose],body+8*state,abs((int)enemy-next))) {
                channel3.wavA=127;
                effect=2;
#if !REFERENCE
                play_tick();
#endif
                stun=6;retreat=1;
                windup=links=0;
                if (level==3) zone=returning=0;
                if (!demo) loss++;
                points=rewards[anim[pose]];
                impact(leeStrike+3*anim[pose],next,next>enemy,1);
                {
                    const byte *part=leeStrike+3*anim[pose];
                    int hand=next>enemy?next-part[0]-part[1]:next+part[0];
                    pendingMarker=12+(hand>>1);
                }
                freeze=44;
                cool=64;
#if REFERENCE
                /* Preserve the timing of the NES comparison recording.
                   Release builds composite both fighters below. Drawing
                   Wang first can expose the gap in Lee's low kick. */
                if (dirty && level==1 && state>=3 && state==loaded && !facing &&
                        !jump && oldpose==pose && !(pose==4 && anim[4]==7)) {
                    other=staff;
                    present(0x5804+(enemy>>1),staff+1024,0x101d);
                    paint(0x5708+(x>>1),2*pose+(x&1));
                    continue;
                }
#endif
            }
        }
        /* Resolve contact before sprite copies so sound and HUD are on time. */
        if (zone && !cool && break_ball(next,pose)) {
#if !REFERENCE
            parries++;
#endif
            cool=26;
        }
        if (!cool && (zone || (!jump && state>=3))) {
            byte shot=zone && (level!=3 || (age&1)) && fire_hit(next,pose);
            if (shot || (!jump && state>=3 && age>(level>=4?9:14) && age<=22 &&
                       connects(strike+3*state,leeBody+8*anim[pose],-abs((int)enemy-next)))) {
                if (!demo) damage++;
#if !REFERENCE
                hurt_sound();
                if (!shot || level!=3) bar(damage,0);
                if (shot && level==3) returning=1;
#else
                if (!demo && (!shot || level!=3)) bar(damage,0);
                if (shot) {
                    if (level==3) returning=1;
                    channel3.wavA=channel4.wavA=127;
                    effect=6;
                } else hurt_sound();
#endif
                stun=shot?(level==3?0:5):26-age;retreat=0;
                if (level==5 && state==8) { stun=6; flight=0; }
                if (damage==9) {
#if !REFERENCE
                    musicIRQ=0;
#endif
                    out=1;
                    channel1.wavA=channel2.wavA=127;
                }
                if (shot) {
                    if (jump && jump<26) jump=52-jump;
                    flash=0x0810+((unsigned)(impactY[zone-1]>>1)<<8)+(ball>>1);
                    flashId=level==3?18+(impactY[zone-1]&1):2*(impactY[zone-1]&1);
                    zone=0;
                } else impact(strike+3*state,enemy,facing,0);
                freeze=45;
                cool=64;
            }
        }
        /* Decode a pending strike during guard, leaving the hit tick
           free for the health bar, spark and both effect channels. */
        if (!facing && ((state==2 && age==6 && choice>=3) || (dirty && state>=3))) {
            byte target=state==2?choice:state;
            if (target!=loaded) {
                black((unsigned)staff-2,0x1420);
                if (level>1) actor_copy((unsigned)staff,slot[target],0x141e);
                else paint((unsigned)staff-2,22+target-3);
                loaded=target;
            }
        }
        /* Tao's animation changes every other tick. Present the update
           with the fireball from the same OAM transfer. Turns and recoil
           already have their own redraw paths. */
        if (level>=2 && !(level==5 && (state==8 || turn))) {
            if (pendingTao) {
                dirty=1;
                pendingTao=0;
            } else if (dirty && !turn && !facing && !freeze) {
                pendingTao=1;
                dirty=0;
            }
        }
#if !REFERENCE
#if VIDEO_MODE==1
        if (level==1 && pendingTao) {
            pendingTao=0;
            dirty=1;
        }
        /* Publish the first rising pose and the completed landing.
           Chen's two held link rows otherwise have to be copied for
           each intermediate turn, even when the feet stay grounded.
           Keep every input, collision and hit-stop tick. */
        if (level==3 && !freeze && (jump>=51 || (jump<=4 && (turn || jump)))) {
            if (!jump) oldpose=pose;
            goto defer;
        }
        /* On later rounds a walking opponent can advance every two
           ticks. When facing left the compositor redraws both bodies.
           Merge at most one moving step into the next pair of poses. */
        if (!freeze && (byte)(ticks-t)>=2 &&
            (((level>=2 || !dirty) && enemy==prior) ||
             (facing && (level==1 || level==5) && state<2 && !turn &&
              (byte)(ticks-t)>=5 && (jump ? (jump&3)!=1 : (t&3)))) &&
            (!underBall || drawBall) && (!turn || turn==1) &&
            !(links && (age==8 || age==9)) &&
            ((pose>=7 && oldpose>=7 &&
              (!(jump&1) || (jump<49 && pose==oldpose &&
                /* Four jump steps fit the 20-row patch only near
                   the apex. The old 9..41 window wrote row 21 to
                   $3800, visible four times at the left of the arena. */
                ((jump&2) || (jump>=21 && jump<=33 && (jump&4) && (byte)(ticks-t)>=3))))) ||
             (!jump && oldpose<7 && (pose==oldpose || (pose<2 && oldpose<2)) &&
                ((t&3) || ((t&4) && (byte)(ticks-t)>=4))))) {
defer:
            drawBall=0;
            if (dirty || (!jump && (next!=x || pose!=oldpose))) pendingTao=1;
            if (state<2 && (t&1)) swing++;
            leeX=x=next;
            continue;
        }
#endif
        if (level==3 && lineWidth && !(links && age==9)) {
            /* On a held pose Chen's guard chain is stationary. Leave
               both rows and their saved background untouched. The arm
               stays raised through the windup until the first link. */
            if (!dirty && !freeze && (!windup || state==2) && !links &&
                (state<2 ? t&1 : age>=3)) {
                /* Both flight cells lie above the chain at the apex.
                   Other held poses require no foreground update. */
                if (jump>=21 && jump<=35 && !life) {
                    if (jump&1) airborne(next);
                    oldpose=pose;
                    technique=kicking?5:0;
                    leeX=x=next;
                } else if ((jump&1) || next!=x || pose!=oldpose) goto restore_chain;
                if (state<2) swing++;
                continue;
            }
restore_chain:
            hold_chain(lineAddr,0x0200+lineWidth);
            lineWidth=0;
        }
        /* Retire the previous fireball or shuriken even if neither
           fighter moves. Saving a new background first would capture
           the overlapping pixels of the old projectile. */
#if VIDEO_MODE==1
        /* A projectile advances one GT column per tick. Coalesce a
           pair only over a stationary background. On the next copy
           the two footprints no longer differ by one column. */
        if (underBall && drawBall && (t&1) && !dirty && !freeze &&
            !jump && oldpose==pose && next==x && ticks!=t) {
            drawBall=0;
            continue;
        }
#endif
        if (underBall && drawBall)
            move_ball((VIDEO_MODE==2 || underBall+1==drawBall || underBall==drawBall+1) && !dirty && pose<7 && pose==oldpose && next==x && !freeze);
        /* Two 60 Hz walking steps occupy one GT column. Present that
           column once at 30 Hz, unless another sprite changes. */
        if (!dirty && !freeze && pose<2 && pose==oldpose &&
            !facing && (x>>1)==(next>>1)) goto rendered;
        /* A walking Lee only overlaps the extended kick with his hands.
           Reuse the fast foreground spans below on the guard transition. */
        if (level==1 && state==6 && !facing && pose<2 && oldpose<2 &&
                (dirty || x!=next || pose!=oldpose) &&
                enemy-next>=24 && enemy-next<=39) {
            other=staff;
            if (dirty) present(0x5804+(enemy>>1),staff+1024,0x101d);
            goto foreground;
        }
#if VIDEO_MODE==1
        /* Mu advances four NES pixels per tick. Combine intermediate
           positions before the near-jump path can publish two full
           composites. Always show contact, takeoff and landing. */
        if (level==5 && state==8 && !freeze && ticks!=t &&
            (!jump ? ((t&1) || ((t&2) && (byte)(ticks-t)>=6)) :
             (saved && jump<49 && (!(jump&1) || ((jump&2) && (byte)(ticks-t)>=6)))))
            goto rendered;
#endif
        if (pose>=7 && (oldpose<7 || (dirty && airY>=152 && abs((int)enemy-x)<60))) {
            mixed=1;
            compose(pose,next,enemy,prior);
            mixed=0;
            if (life) floating();
            goto rendered;
        }
        if ((saved && !jump) || (level==5 && state==8 && dirty && !jump)) {
            saved=0;
            compose(pose,next,enemy,prior);
            if (life) floating();
            goto rendered;
        }
#else
        if (saved && ((dirty && airY>=152 && abs((int)enemy-x)<54) || !jump || (jump&1))) {
            blit(saved,(const byte*)UNDER,0x0f16);
            saved=0;
        }
        if (pose>=7 && oldpose<7) {
            erase(0x5809+(x>>1));
            if (enemy-x<42) dirty=1;
        }
#endif
        if ((facing || (!jump && next+9>=enemy)) && (dirty || (pose<7 && (oldpose!=pose || x!=next)))) {
#if !REFERENCE
            /* The mirrored cell rounds the anchor up. Keep the other
               half-step in the simulation without decoding the same pair
               of masks twice or waiting for a second wide transfer. */
            if (facing && !underBall && !dirty && !freeze && pose<2 && oldpose<2 && x!=next) {
                if (((x+1)>>1)==((next+1)>>1)) {
                    leeX=x=next;
                    goto weapons;
                }
                if (next>=enemy+46) {
                    black(PATCH+0x10a,0x100e);
                    mirror(PATCH,2*pose+(next&1));
                    walk_copy(0x5808+((next+1)>>1),(const byte*)(PATCH+0x10a),0x100e);
                    goto rendered;
                }
            }
            compose(pose,next,enemy,prior);
#else
            if (oldpose<7 && (oldpose!=pose || x!=next || turn))
                black(reverse ? 0x56fe + ((x+1)>>1):0x5708+(x>>1),0x111a);
            if (dirty) black(0x53fe + (prior>>1),0x1424);
            if (facing) backwards(state,enemy);
            else blit(0x5404+(enemy>>1),state==1?advance:state==2?guard:state>=3?staff:wang,0x141e);
            if (pose<7) {
                if (pose==4 && anim[4]==7) high_kick(next,reverse);
                else if (reverse) mirror(0x56fe + ((next+1)>>1),2*pose+(next&1));
                else paint(0x5708+(next>>1),2*pose+(next&1));
            }
#endif
            if (life) floating();
        }
#if !REFERENCE
        /* The two bottom rows of a score can still overlap an enemy
           after the fighters separate. Keep those rows in the same
           composite until the score expires, even between walk poses. */
        else if (pose<7 && enemy-next<(VIDEO_MODE==1 && !life && pose<2 && oldpose<2?40:60) &&
                (dirty || ((oldpose!=pose || x!=next) &&
                    (pose>=2 || oldpose>=2 || enemy-next<(state<3?28:40))))) {
            other=state==0?wang:state==1?advance:state==2?guard:staff;
            compose(pose,next,enemy,prior);
            if (life) floating();
            oldpose=pose;
            x=next;
            dirty=0;
        }
#endif
        else if (dirty) {
            other=state==0?wang:state==1?advance:state==2?guard:staff;
            present(0x5404+(enemy>>1),other,0x141e);
            if (life) floating();
        }
        if (pose>=7) {
            if (!saved || (!REFERENCE && (jump&1))) {
                airborne(next);
#if !REFERENCE
                if (life) floating();
#endif
            }
            oldpose=pose;
        } else if (facing || next+9>=enemy) {
            oldpose=pose;
        } else if (next!=x || pose!=oldpose || (dirty && enemy-next<=60)) {
#if !REFERENCE
foreground:
#endif
            if (oldpose<2 && pose<2 && level==1 && state==6 &&
                    enemy-next>=24 && enemy-next<=(!REFERENCE?39:29)) {
                /* The kick is already on screen. Lee's walking poses fit
                   in 12 columns plus two short hand spans above the leg.
                   Avoid restoring the whole enemy on the impact tick. */
                const byte *src=poses[pose*2+(next&1)];
                unsigned dst=0x5708+(next>>1);
                walk_copy(dst+257,src+257,0x100c);
#if REFERENCE
                blit(dst+0x60d,src+0x60d,0x0102);
                blit(dst+0x70d,src+0x70d,0x0101);
#else
                blit(dst+0x60d,src+0x60d,0x0103);
                blit(dst+0x70d,src+0x70d,0x0102);
#endif
            } else if (oldpose<2 && pose<2 && (enemy-next>=40 ||
                    (state<3 && enemy-next>=28))) {
#if REFERENCE
                walk_copy(0x5809+(next>>1),poses[pose*2+(next&1)]+257,0x100e);
#else
                /* A held odd-X hand reaches column 14. Backing up a
                   column must also clear its previous tip at 15. */
                walk_copy(0x580a+(next>>1),poses[pose*2+(next&1)]+258,0x100e);
#endif
            } else player(pose*2+(next&1),next,enemy,other);
            oldpose=pose;
        }
#if !REFERENCE
rendered:
        technique=pose>=3 && pose!=7?anim[pose]:0;
        if (bonus) { oldpose=pose;leeX=x=next;continue; }
        oldpose=pose;
#endif
        leeX=x=next;
        if (freeze==45 && !(level==3 && returning)) spark(flash,flashId);
        /* The serial latch has the next edge before buttonState. */
        if (!cool && !jump && !lock && (~serialRaw & ~keys & (buttonA|buttonB)))
            channel3.wavA=127;
#if !REFERENCE
weapons:
#endif
        if (drawBall) render_ball();
        if (level==3) {
            if (state==2 && age>=2) swing=facing?3:11;
#if !REFERENCE
            /* WebNES removes the overhead links during a close strike
               or hit stop. A ranged strike has its own link count. */
            if (links || (state<3 && !stun)) chain_picture(prior);
            show_chain();
#else
            chain_picture(prior);
#endif
            if (state<2 && (t&1)==(!REFERENCE)) swing++;
        }
    }
}

static void label(unsigned dst,byte color,const char *text) {
    while (*text) {
        byte c=*text++,w=c=='&'?5:3;
        const byte *p=w==5?amp:menuFont+3*(c-32);
        do { SYS_VDrawBits((unsigned)color<<8,*p++,(char*)dst++); } while (--w);
        ++dst;
    }
}

#if !REFERENCE
static void option_value(unsigned dst,const char *text) {
    /* The top four rows of UNDER hold the menu pointer. */
    black(UNDER+0x500,0x0814);
    label(UNDER+0x500,60,text);
    present(dst,(const byte*)(UNDER+0x500),0x0814);
}
#endif
static void options(void) {
    static const char *sounds[]={"SWING","HIT","HURT"};
    byte row=0,last=255,fx=0,song=0;
    unsigned pos;
    audio_start();
    played=0;
    out=1;
#if !REFERENCE
    remap(blankMap);
#endif
    black(0x0800,0x78a0);
    label(0x1442,15,"OPTIONS");
    label(0x2422,63,"SOUND FX");
    label(0x3222,63,"MUSIC");
    label(0x4022,63,"DEMO MODE");
    label(0x4e22,63,"STAGE");
    label(0x5c22,63,"BACK");
    label(0x701e,63,"A PLAY OR SET    B BACK");
    for (;;) {
        byte key,pad;
        pos=0x2416+((unsigned)(14*row)<<8);
        blit(pos,(const byte*)UNDER,0x0407);
#if !REFERENCE
        if (last==255 || row==0) option_value(0x245c,sounds[fx]);
        if (last==255 || row==1) option_value(0x325c,song?"WIN":"FIGHT");
        if (last==255 || row==2) option_value(0x405c,noDemo?"OFF":"ON");
#else
        black(0x245c,0x2f18);
        label(0x245c,60,sounds[fx]);
        label(0x325c,60,song?"WIN":"FIGHT");
        label(0x405c,60,noDemo?"OFF":"ON");
#endif
        glyph(0x4e5c,(startStage+1)%10);
        glyph(0x4e58,((startStage+1)%100)/10);
#if !REFERENCE
        if (last==255) remap(plainMap);
#endif
        do {
            audio();
            pad=~buttonState;
            key=pad&~last;
            last=pad;
        } while (!key);
        if ((key&buttonB) || (row==4 && (key&(buttonA|buttonStart)))) return;
        black(pos,0x0407);
        if (key&buttonUp) row=row?row-1:4;
        else if (key&(buttonDown|buttonSelect)) row=row==4?0:row+1;
        else if (row==2) noDemo^=1;
#if REFERENCE
        else if (row==3) startStage=(startStage+(key&buttonLeft?99:1))%100;
#else
        else if (row==3) startStage=(startStage+(key&buttonLeft?99:key&buttonA?5:1))%100;
#endif
        else if (key&(buttonLeft|buttonRight)) {
            if (row==0) fx=(fx+(key&buttonLeft?2:1))%3;
            if (row==1) song^=1;
        } else if (row==0) {
            effect=fx==2?6:fx+1;
            demo=1;play_tick();demo=0;
        } else if (row==1) {
            audio_start();played=0;out=0;
            if (song) win_music();
        }
    }
}

static byte idle_title(void) {
    static byte irqActive;
    /* Discard the partial scan at power-on before counting 300 full ticks. */
    unsigned idle=irqActive||REFERENCE?0:65535u;
    /* The game IRQ owns frameCount after the first start. Until then
       keep the boot-time ROM clock and its normal input timing. */
    volatile byte *clock=irqActive?&ticks:&frameCount;
    byte selection=0,last=~buttonState;
    unsigned hand=0x503e;
    irqActive=1;
    for (;;) {
        byte now=*clock;
        byte pad,key;
        while (*clock==now && buttonState==255) {}
        pad=~buttonState;
        key=pad&~last;last=pad;
        if (pad) idle=0;
        else if (!noDemo && ++idle==300) return 1;
        if (key&(buttonDown|buttonSelect|buttonUp)) {
            unsigned next;
            selection=(selection+(key&buttonUp?2:1))%3;
            next=0x503e + ((unsigned)selection*2560);
            blit(next,(const byte*)hand,0x0407);
            black(hand,0x0407);
            hand=next;
        }
        if (key&(buttonStart|buttonA)) {
            if (selection==2) {
                blit(UNDER,(const byte*)hand,0x0407);
                options();
                return 2;
            }
            hard=selection;
            return 0;
        }
    }
}

#if !REFERENCE
extern void gong_sound(void);

/* $D525 and $D1FE. Only the last opponent in each set triggers this
   exit. Keep Mu on the floor until the next stage card. */
static void gong_exit(byte x,byte t) {
    byte i;
    while (x!=64 && !cancelled) {
        byte left=x>64;
        byte step=abs((int)x-64)<2?1:2;
        x+=left?-step:step;
        celebration(x,(x>>3)&1,left);
        advance_clock(&t,step);
    }
    if (cancelled) return;
    celebration(64,255,0);
    airY=191;
    reverse=0;
    for (i=0;i<25;i++) {
        if (cancelled) return;
        x+=4;
        airY+=jumpDelta[i];
        kicking=i>=10 && i<16;
        if (i==13) gong_sound();
        airborne(x);
        advance_clock(&t,2);
    }
    present(saved,(const byte*)UNDER,0x0e14);
    saved=0;
    celebration(x,0,0);
    spark(0x5a0d+(x>>1),12);
    /* The original sprite alternates between adjacent X coordinates
       every two ticks. Move the isolated disc, never the windows. */
    blit(PATCH,(const byte*)0x4046,0x1013);
    for (i=0;i<66 && !cancelled;i++) {
        present(0x4046,(const byte*)(PATCH+!(i&1)),0x1012);
        advance_clock(&t,2);
    }
}
#endif

int main(void) {
    byte t;
    memset(best,0,4);
    enabled=0;
#if !REFERENCE
    musicIRQ=0;
#endif
    SYS_SetMode(!REFERENCE?3:2);
    load_rows();
#if !REFERENCE
    init_masks();
#endif
    init_sound();
title_loop:
#if !REFERENCE
    musicIRQ=0;
    autoPlay=0;
#endif
    enabled=demo=0;
    channel1.wavA=channel2.wavA=channel3.wavA=channel4.wavA=127;
    memset(score,0,4);
    out=points=life=0;
    level=1;
    lives=2;
    show(title);
    label(0x7625,63,"DENJHANG & CODEX 2026");
#if !REFERENCE
    SYS_SetMode(VIDEO_MODE);
    remap(plainMap);
#endif
    t=idle_title();
    if (t==2) goto title_loop;
#if !REFERENCE
    padSeen=0;
    autoPlay=t;
    if (autoPlay) hard=0;
#else
    if (t) {
        hard=0;
        demo=1;
        demoPC=0;
        show(arena);
        glyph(0x1980,0);
        black(0x2064,0x0408);
        black(0x7023,0x0a5a);
        for (t=0;t<5;t++) memcpy(&screenMemory[104+t][72],demoLabel+16*t,16);
        played=0;
        audio_start();
        fight();
        goto title_loop;
    }
#endif
    played=1;enabled=1;
    audio_start();
    while (!ticks) {}
#if !REFERENCE
    /* Cache the selected 28x5 label below the last row of the chain
       atlas and to the right of its saved background. Fetching five rows
       from the expansion bank crossed the scan halfway through LEVEL. */
    blit(0x7ae0,(const byte*)(hard?0x5a48:0x5048),0x051c);
#endif
    while (ticks<81) {
        audio();
        if (cancelled) goto title_loop;
        if ((played&7)==3 && played<=75) {
            t=played;
            if (!(t&8)) black(hard?0x5a48:0x5048,0x051c);
#if REFERENCE
            else {
                byte row;
                for (row=hard?82:72;row<(hard?87:77);row++) fetch_row((8+row)<<8,(136+title[row])<<8);
            }
#else
            else present(hard?0x5a48:0x5048,(const byte*)0x7ae0,0x051c);
#endif
            while (ticks==t) {}
        }
    }
    audio();
    /* The NES screen change at F112 holds both pulse envelopes for one frame. */
    while (ticks==81) {}
    played++;
    show(intro);
    stageNumber=autoPlay?1:(startStage+1)%100;
#if !REFERENCE
    bonus=0;roundNo=autoPlay?0:startStage/5;
#endif
    if (!autoPlay && startStage) {
        level=startStage%5+1;
        set_actor(level);
        glyph(0x385c,stageNumber%10);
        glyph(0x3858,stageNumber/10);
    }
#if !REFERENCE
    /* The IRQ may have fired while computing the decimal stage number.
       Commit that envelope before waiting for the bottom of the screen. */
    audio();
    remap(plainMap);
#endif
    /* A selected opponent loads its extra poses during the stage card. */
    while (ticks<(REFERENCE?196:VIDEO_MODE==2?191:(startStage?184:179))) {
        audio();
        if (cancelled) goto title_loop;
    }
    show(arena);
    for (;;) {
        if (level>=2) {
            glyph(0x1980,level);
            for (t=0;t<5;t++) memcpy(&screenMemory[109+t][104],(level==5?actorName5:level==4?actorName4:level==3?chenName:taoName)+16*t,16);
        }
        if (!stageNumber || stageNumber>5) {
            glyph(0x1980,stageNumber%10);
            glyph(0x197c,stageNumber/10);
        }
        fight();
#if !REFERENCE
        if (cancelled) goto end_game;
        if (!bonus && level==3 && loss==9) bonus=1;
        else if (bonus || loss==9) {
            bonus=0;
            if (level==5) {
                if (autoPlay && !stageNumber) roundNo=0;
                else roundNo++;
            }
#else
        if (loss==9) {
#endif
            if (++stageNumber==100) stageNumber=0;
            level=level==5?1:level+1;
        } else if (!lives && !autoPlay) {
end_game:
#if !REFERENCE
            musicIRQ=0;
#endif
            enabled=0;
            if (level>=2) set_actor(1);
            goto title_loop;
        }
#if !REFERENCE
        else if (!lives) lives=2;
#endif
        else lives--;
        points=life=out=played=0;
        audio_start();
        show(intro);
#if !REFERENCE
        if (bonus) {
            black(0x3840,0x0520);
            label(0x3838,63,"BONUS  STAGE");
            prepare_fans();
        } else
#endif
        {
            glyph(0x385c,stageNumber%10);
            glyph(0x3858,stageNumber/10);
            set_actor(level);
        }
#if !REFERENCE
        remap(plainMap);
        while (bonus && ticks<176) {
            audio();
            if (cancelled) goto end_game;
        }
#endif
        while (ticks<(VIDEO_MODE==1?102:level==3?114:115)) {
            audio();
            if (cancelled) goto end_game;
        }
        show(arena);
        if (lives<2) black(lives?0x2068:0x2064,lives?0x0404:0x0408);
        for (t=0;t<4;t++) {
            if (score[t]) glyph(0x1f1c+4*t,score[t]);
            if (best[t]) glyph(0x1f40+4*t,best[t]);
        }
    }
}
