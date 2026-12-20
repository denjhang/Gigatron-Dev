#include <gigatron/sys.h>
#include <gigatron/sound.h>
#include <string.h>
#include <stdlib.h>
#include "assets.h"

extern void blit(unsigned dst, unsigned src, unsigned size);
extern void solid(unsigned dst, unsigned color, unsigned size);
extern void paint(unsigned dst, unsigned id);
extern void court_copy(unsigned dst, unsigned src);
extern void play(const byte *fx);
extern void install(void);
extern volatile __near byte ticks, seen;

#define GREEN 24
#define AT(x,y) ((((unsigned)(y)+8)<<8)+(x))
#define START 16
#define A 128
#define B 64
#define SELECT 32
#define TITLE 1
#define DEMO 2
#define SERVE 3
#define RALLY 4
#define POINT 5
#define OVER 6
#define PAUSE 7

volatile byte scene, stamp, lag;
byte exhibition;
#ifdef REFERENCE_REPLAY
volatile unsigned replayStep;
#endif
static byte now, pad, pressed, held;
unsigned loc[8], old[8];
unsigned small[4];
byte redraw,pose[8];
static const byte silence[] = {255};

/* 3x5 strokes for small legends and scores. */
static const unsigned font[] = {
    0x7b6f,0x2492,0x73e7,0x73cf,0x5bc9,0x79cf,0x79ef,0x7249,0x7bef,0x7bcf,
    0x2bed,0x6bae,0x7927,0x6b6e,0x79e7,0x79e4,0x796f,0x5bed,0x7497,
    0x124e,0x5bad,0x4927,0x5fed,0x5ffd,0x7b6f,0x7be4,0x7bfb,0x6bad,
    0x79cf,0x7492,0x5b6f,0x5b6a,0x5bfd,0x5aad,0x5a92,0x72a7
};
static void label(unsigned p, const char *s, byte color) {
    byte i, j, c;
    unsigned bits, addr;
    while ((c=*s++)) {
        if (c!=' ') {
            bits=font[c<'A'?c-'0':c-'A'+10];
            addr=p;
            for (j=0;j<5;j++) {
                for (i=0;i<3;i++) {
                    if (bits&0x4000) *(byte*)(addr+i)=color;
                    bits<<=1;
                }
                addr+=256;
            }
        }
        p+=4;
    }
}
static void message(const char *s) {
    solid(AT(32,115),0,0x0560);
    label(AT(80-2*strlen(s),115),s,63);
}

static void reset_layers(void) {
    memset(old,0,sizeof(old));
    memset(small,0,sizeof(small));
    redraw=255;
}
extern void move_ball(unsigned addr);
extern void lift_ball(void);
extern void slide_shadow(unsigned addr);
extern void lift_shadow(void);
extern void remove_lower(void);
extern void remove_small(void);
extern void overlay(unsigned id, unsigned addr);
extern int near_player(unsigned a,unsigned b);
extern void draw_players(void);
extern void player(unsigned i, unsigned id, unsigned lift);
static void wait_tick(void) {
    byte elapsed;
    while ((elapsed=(byte)(ticks-now))<2) {}
    lag=elapsed-2;
    now+=2;
    if (lag>12) now=ticks;
    pad=seen;
    seen=0;
    pad|=(byte)~buttonState;
    pressed=pad&~held;
    held=pad;
}
/* The loader hides the initial upload. Once the title is ready, keep
   every scanline mapped to its own row, including during scene changes.
   Row 119 is live message text and must never be used as a blank row. */
static void show_title(void) {
    byte i;
    for (i=0;i<120;i++) videoTable[i+i]=i+8;
}
static void restore_court(void) {
    play(silence);
    court_copy(0x0800,0x8800);
    solid(AT(41,114),0,0x014e);
    solid(AT(0,115),0,0x05a0);
    reset_layers();
}
static void title(void) {
    static const byte x[]={65,55,35,45,85,100,120,100};
    static const byte y[]={65,50,60,75,60,50,60,75};
    byte i;
    blit(0x0800,0x08a0,0x1950);
    blit(0x0850,0x3aa0,0x1950);
    blit(0x6700,0x21a0,0x1950);
    blit(0x6750,0x53a0,0x1950);
    for (i=0;i<8;i++) paint(AT(x[i],y[i]),8+(i>=4?2:0)+(i&1));
    show_title();
    scene=TITLE;
}
extern void bank_blit(unsigned dst,unsigned src,unsigned size);
extern void get_patch(unsigned dst,unsigned src);
/* Count idle refreshes from the visible title. Only the comparison build
   prepares the recorded MSX frames while the title is up. */
static void title_wait(void) {
    unsigned idle;
    byte lastInput=0;
#ifdef REFERENCE_REPLAY
    const byte *p=plans;
    unsigned dest,addr;

    while ((dest=p[0]+256*p[1])) {
        addr=p[2]+256*p[3];
        p+=4;
        pad=seen;
        seen=0;
        pad|=(byte)~buttonState;
        if (pad&(START|A|B)) {held=pad;return;}
        if (pad) lastInput=ticks;
        get_patch(0x17aa,addr+0x8000);
        while (*p) {
            paint(p[0]+256*p[1],p[2]);
            p+=3;
        }
        ++p;
        bank_blit(dest,0x17aa,0x0f0a);
    }
#endif
    now=ticks;
    idle=(byte)(now-lastInput);
    while (idle<300) {
        wait_tick();
        if (pad&(START|A|B)) return;
        idle=pad?0:idle+2;
    }
}
#ifdef REFERENCE_REPLAY
static void attract(void) {
    const byte *p=replay;
    unsigned k;
    byte m,x,y,s,late;
    restore_court();
    label(AT(8,104),"PAN   00",31);
    label(AT(122,104),"CHN   00",61);
    message("MSX REPLAY   PRESS START");
    for (k=0;k<425;k++) {
        if (k) {
            wait_tick();
            if (pad&(START|A|B)) return;
        }
        m=*p++;
        late=m&224;
        m&=31;
        lift_shadow();
        while (m--) {
            bank_blit(p[0]+256*p[1],p[2]+256*p[3],0x0f0a);
            p+=4;
        }
        if (late) {
            lift_ball();
            do {
                bank_blit(p[0]+256*p[1],p[2]+256*p[3],0x0f0a);
                p+=4;
                late-=32;
            } while (late);
        }
        x=*p++;y=*p++;s=*p++;
        if (s!=255) {
            if (s&128) lift_ball();
            overlay(2,AT(x,s&127));
        }
        move_ball(y==255?0:AT(x,y));
        if (!k) {
            /* Finish the HUD before arming the first replay sound. Publish
               midway through scanout so it starts on the next vertical IRQ
               regardless of how long the legends took to draw. */
            while ((byte)(*(volatile byte *)&videoY-112)>=8) {}
            now=ticks-1;
            stamp=0;
            scene=DEMO;
            play(demoFX);
        }
        replayStep=k;
        stamp++;
    }
    wait_tick();
    if (!(pad&(START|A|B))) wait_tick();
}
#endif
/* Court coordinates are the player's feet. Flight uses MSX vertical
   units. Horizontal interpolation ends at the receiver's contact height. */
static const byte homeX[]={67,43,24,41,93,117,136,119};
static const byte homeY[]={73,62,74,87,73,62,74,87};
byte px[8],py[8],server,receiver,side,points[2],sets[2],touches;
byte bx,by,bz,tx,ty,age,flight,phase,clock30;
static byte hitter,action,actionTime,winner,setWon,seed,buffer,shot,react;
static unsigned fx,fy;
static int dx,dy;
static byte rise,down,dropBoost,impact;
static const byte walk[]={8,8,8,8,10,10,10,10};

/* Aim points, in court coordinates. A same-side target is a pass.
   A zero after the final attack lets the ball drop. The match engine
   still runs the footwork, contact checks, net and scoring. */
static const byte crosscourt[]={
    130,86, 109,63, 91,76, 23,87, 48,86, 69,68, 139,65,
    99,80, 32,62, 68,82, 123,88, 113,62, 94,64, 56,86,
    46,61, 68,74, 143,87, 0
};
static const byte quick[]={
    99,64, 38,88, 64,72, 93,83, 118,62, 98,71, 19,64, 0
};
static const byte counter[]={
    35,63, 51,84, 66,69, 132,86, 97,66, 59,88,
    25,74, 67,82, 137,64, 115,86, 92,76, 17,87, 0
};
static const byte *cue;
static byte next_shot(void) {
    if (!*cue) return 0;
    return ((*cue>80)==side)?A:B;
}

/* The exhibition uses planned targets, not recorded controller input.
   Show the left team's movement and the equivalent shot on the pad.
   Keep the shot visible for five updates on either side of contact. */
static byte demoKeys, demoHold, shownKeys;
extern void show_pad(unsigned keys);
static void guide(byte keys) {
    if (keys!=shownKeys) {
        show_pad(keys);
        shownKeys=keys;
    }
}
static byte aim(byte x,byte y) {
    return (x>=129?1:x<114?2:0) | (y<=68?8:y>=81?4:0);
}

static byte rnd(void) {
    seed=seed*109+89;
    return seed;
}
/* The same panel stays on screen for every rally, including the wrap
   from the third exhibition rally back to the first. */
static void panel(void) {
    solid(AT(5,100),0,0x0f24);
    solid(AT(119,100),0,0x0f24);
    label(AT(8,101),"YOU",31);
    label(AT(122,101),"CPU",61);
    label(AT(19,108),"A",31);
    label(AT(29,108),"B",61);
    label(AT(122,108),"SET",42);
    shownKeys=255;
    guide(0);
}
static void board(void) {
    char text[6];
    byte i,x;
    for (i=0;i<2;i++) {
        x=i?119:5;
        solid(AT(x+17,101),0,0x050e);
        text[0]='0'+points[i]/10%10;
        text[1]='0'+points[i]%10;
        text[2]=0;
        label(AT(x+23,101),text,63);
        text[0]='0'+sets[i];text[1]=0;
        solid(AT(138+9*i,108),0,0x0503);
        label(AT(138+9*i,108),text,i?61:31);
        if (server==i) solid(AT(x+17,102),11,0x0303);
    }
}
static void lineup(void) {
    byte i;
    for (i=0;i<8;i++) {
        px[i]=homeX[i];py[i]=homeY[i];
        player(i,walk[i]+(i&1),0);
    }
}
static void service(void) {
    remove_small();
    lineup();
    receiver=server?6:2;
    px[receiver]=server?148:12;
    player(receiver,server?6:5,0);
    bx=server?144:16;by=74;bz=25;
    clock30=actionTime=buffer=touches=age=0;
    setWon=0;
    side=server;
    draw_players();
    if (!server) overlay(1,AT(px[receiver]-2,py[receiver]-21));
    overlay(3,AT(bx-2,by-18));
    board();
    if (exhibition) {
        cue=exhibition==1?crosscourt:exhibition==2?quick:counter;
        demoHold=demoKeys=0;
        message("DEMO A PASS THEN B SPIKE");
    } else message(server?"CPU SERVE":"A OR B TO SERVE");
    scene=SERVE;
    now=ticks;
}
/* Keep the live sprite backups intact for the next service. Assemble both
   phases once in hidden columns, including all overlapping teammates in
   painter order. The 10x15 crop at 25aa has a 9x14 margin on each side. */
#define CHEER_A 0x17c0
#define CHEER_B 0x26c0
extern void cheer_frame(const unsigned *positions, unsigned src);
static void cheer_tiles(unsigned dst, byte id) {
    byte first=winner*4,i,j;
    for (i=first;i<first+4;i++) {
        unsigned pos=old[i];
        get_patch(0x25aa,pos+0x8000);
        for (j=first;j<first+4;j++)
            if (i==j || near_player(pos,old[j]))
                paint(0x25aa+old[j]-pos,id);
        blit(dst,0x25aa,0x0f0a);
        dst+=10;
    }
}
static void score(byte team) {
    byte i,start;
    scene=POINT;
    guide(0);
    play(pointFX);
    start=ticks;
    remove_small();
    winner=team;
    if (server==team) {
        ++points[team];
        if (points[team]>=15 && points[team]>=points[1-team]+2) {
            ++sets[team];
            setWon=1;
        }
        message(setWon?"SET WON":"POINT");
    } else {
        server=team;
        message("SIDE OUT");
    }
    board();
    for (i=4*team;i<4*team+4;i++) pose[i]=team?14:12;
    /* Bank 2 contains the clean court instead of the IRQ's audio pages.
       Finish the point effect before temporarily mapping it. */
    while ((byte)(ticks-start)<sizeof(pointFX)) {}
    cheer_tiles(CHEER_A,12+team*2);
    cheer_frame(old+team*4,CHEER_A);
    clock30=0;
    now=ticks;
}
extern unsigned closest(unsigned skip);
static void launch(byte keys, byte serving) {
    byte cpu=side, pass=!serving && touches<2 && (keys&A) && !(keys&B);
    byte spike=!serving && !pass && touches && (keys&B);
    byte r=rnd(),span,force;
    hitter=receiver;
    actionTime=6;
    action=serving?(cpu?7:4):spike?(cpu?26:22):pass?(cpu?24:20):(cpu?2:1);
    player(hitter,action,spike?9:0);
    if (exhibition) {
        tx=*cue++;ty=*cue++;
        demoHold=cpu?0:pass?A:(keys|aim(tx,ty));
        demoKeys=demoHold;
        if (pass) ++touches;
        else {side^=1;touches=0;}
        receiver=closest(hitter);
    } else if (pass) {
        ++touches;
        receiver=cpu?4:0;
        if (receiver==hitter) receiver+=1;
        tx=homeX[receiver];ty=homeY[receiver];
    } else {
        side^=1;
        touches=0;
        if (cpu) {
            tx=22+(r&31);
            ty=63+(rnd()&23);
        } else {
            tx=(keys&1)?137:(keys&2)?97:114+(r&15);
            ty=(keys&8)?64:(keys&4)?86:74;
        }
        receiver=closest(255);
    }
    /* More distance in the same time takes a stronger hit. Keep the
       receiving window and height by spending the extra height over
       the final three steps. Read the incoming fall before resetting it. */
    span=abs(tx-bx)+abs(ty-by);
    if (serving) force=span<98?0:span<117?1:2;
    else if (pass) force=span<20?0:span<35?1:2;
    else force=span<50?0:span<74?1:2;
    impact=(serving?0:pass?4:spike?12:8)+force;
    if (!serving && down>=(spike?9:10)) ++impact;
    dropBoost=spike?3+force:pass?force>>1:force;
    bz=(spike?42:24)+3*dropBoost;
    rise=spike?4:pass?9:10;
    flight=spike?12:pass?18:20;
    age=down=0;phase=1;
    fx=(int)bx<<6;fy=(int)by<<6;
    dx=((tx-bx)*64)/flight;
    dy=((ty-by)*64)/flight;
    react=exhibition?(*cue?2:9):spike?6+(r&3):3;
    buffer=0;
#ifdef REFERENCE_REPLAY
    play(spike?smashFX:serving?serveFX:digFX);
#else
    play(hitFX[impact]);
#endif

}
static byte toward(byte a,byte b,byte speed) {
    if (a<b) return b-a<=speed?b:a+speed;
    return a-b<=speed?b:a-speed;
}
static void move_receiver(void) {
    byte i=receiver,x=px[i],y=py[i];
    if (exhibition) {
        demoKeys=age<5?demoHold:0;
        if (!side && age>=react) {
            demoKeys|=(x<tx?1:x>tx?2:0)|(y<ty?4:y>ty?8:0);
            if (age+5>=flight) {
                byte key=next_shot();
                if (key==B && !(demoKeys&15)) key|=aim(cue[0],cue[1]);
                demoKeys|=key;
            }
        }
    }
    if (side || exhibition) {
        if (age<react) return;
        x=toward(x,tx,2);
        y=toward(y,ty,exhibition?2:1);
        if (exhibition && touches && age+3>=flight && next_shot()==B) {
            px[i]=x;py[i]=y;
            player(i,side?27:22,age+3==flight?3:7);
            return;
        }
    } else {
        if ((pad&1) && x<71) x+=2;
        if ((pad&2) && x>11) x-=2;
        if ((pad&4) && y<88) y++;
        if ((pad&8) && y>61) y--;
        if (pad&(A|B)) {buffer=5;shot=pad;}
        else if (buffer) buffer--;
    }
    if (px[i]!=x || py[i]!=y) {
        px[i]=x;py[i]=y;
        player(i,walk[i]+((age&4)?1:0),0);
    }
}
/* The front player challenges the spike while the back row covers it.
   Stagger the jump poses between the attacker's animation steps. */
static void challenge(void) {
    byte i=side?4:0;
    if (i==receiver || age>7 || !(age&1)) return;
    if (age==7) player(i,walk[i],0);
    else player(i,side?27:22,age==3?14:7);
}
static void step_ball(void) {
    int z;
    byte key;
    if (actionTime) {
        if (!--actionTime) player(hitter,walk[hitter],0);
        else if (actionTime==3) {
            byte next=action==22?23:action==26?27:action^1;
            player(hitter,next,(action==22 || action==26)?5:0);
        }
    }
    if (exhibition && flight==12) challenge();
    move_receiver();
    age++;fx+=dx;fy+=dy;
    bx=(fx+32)>>6;by=(fy+32)>>6;
    if (phase==1) {
        z=bz+rise-age;
        if (age>rise) phase=2;
    } else {
        if (age+2==flight) down+=dropBoost;
        z=bz-++down;
    }
    if (z<0 || bx<4 || bx>155 || by<57 || by>92) {
        score(side^1);
        return;
    }
    bz=z;
    if (abs(bx-80)<4 && bz<23 && !touches) {
        score(hitter<4?1:0);
        return;
    }
    if (age>=flight && bz>=5 && abs(px[receiver]-bx)<=9 && abs(py[receiver]-by)<=6) {
        key=0;
        if (exhibition) key=next_shot();
        else if (!side) {if (buffer) key=shot;}
        else if (touches) key=B;
        else key=(rnd()&3)?A:B;
        if (key) launch(key,0);
    }
}
extern void check_layers(unsigned a,unsigned b,unsigned c);
static void rally(void) {
    unsigned mark=0,target=0;
    step_ball();
    if (scene!=RALLY) return;
    if (!side) {
        /* Stay above the sprite even as the attacker jumps for a set. */
        mark=loc[receiver]-0x400+3;
        target=AT(tx-2,ty-1);
    }
    check_layers(mark,target,AT(bx-2,by-1));
    if (redraw || mark!=small[1] || target!=small[0]) {
        remove_lower();
        if (redraw) draw_players();
        if (mark) {
            overlay(0,target);
            overlay(1,mark);
        }
    }
    /* Use the spare time on easy frames before publishing the ball.
       Keep the same two-refresh clock on contact and overlap frames. */
    if (small[3]) while ((byte)(ticks-now)<2) {}
    slide_shadow(AT(bx-2,by-1));
    move_ball(AT(bx-2,by-2-elevation[bz]));
    if (exhibition) guide(demoKeys);
}
static void match(void) {
    byte previous;
    restore_court();
    panel();
restart:
    play(silence);
    guide(0);
    server=points[0]=points[1]=sets[0]=sets[1]=0;
    seed=ticks|1;
    service();
    if (!exhibition) seen=0;
    now=ticks;
    for (;;) {
        wait_tick();
        if (exhibition && (pad&(START|A|B))) {
            /* service() already restores every player and overlay. Keep
               the same court and controls when the player takes over. */
            exhibition=0;
            goto restart;
        }
        if (!exhibition) guide(pad&(15|A|B));
        if (pressed&START) {
            if (scene==OVER) goto restart;
            if (scene==PAUSE) {
                scene=previous;
                message(scene==SERVE?"SERVE":"A PASS THEN B SPIKE");
            } else if (scene==SERVE || scene==RALLY) {
                previous=scene;
                scene=PAUSE;
                message("PAUSE");
            }
            now=ticks;
        }
        if (scene==PAUSE || scene==OVER) continue;
        ++clock30;
        if (scene==SERVE) {
            if (exhibition && !server && clock30==7) guide(A|aim(cue[0],cue[1]));
            if (exhibition?clock30>=12:server?clock30>=32:(pad&(A|B))) {
                if (!exhibition) message("A PASS THEN B SPIKE");
                if (!server) remove_lower();
                launch(exhibition?A:pad,1);
                draw_players();
                if (server) {
                    overlay(0,AT(tx-2,ty-1));
                    overlay(1,loc[receiver]-0x400+3);
                }
                scene=RALLY;
                now=ticks-1;
            }
        } else if (scene==RALLY) rally();
        else if (scene==POINT) {
            if (clock30==1) cheer_tiles(CHEER_B,13+winner*2);
            if (clock30==12) play(cheerFX);
            if (!(clock30&7))
                cheer_frame(old+winner*4,(clock30&8)?CHEER_B:CHEER_A);
            if (clock30>=60) {
                if (exhibition==3) {
                    exhibition=1;
                    server=points[0]=points[1]=0;
                } else if (exhibition) ++exhibition;
                if (sets[winner]==3) {
                    scene=OVER;
                    message(winner?"CPU WINS   START":"YOU WIN   START");
                } else {
                    if (setWon) points[0]=points[1]=0;
                    service();
                }
            }
        }
        stamp++;
    }
}
int main(void) {
    byte i;
    SYS_SetMode(3);
    court_copy(0x8800,0x0800);
    sound_enable_all_channels();
    *((byte*)0x7fc)=3;
    channel1.wavX=channel2.wavX=channel3.wavX=channel4.wavX=0;
    channel1.wavA=channel2.wavA=channel3.wavA=channel4.wavA=0;
    channel1.keyW=channel2.keyW=channel3.keyW=channel4.keyW=0;
    for (i=1;i<=4;i++) *(unsigned*)(((unsigned)i<<8)+254)=0xfc00u;
#ifdef REFERENCE_REPLAY
    /* Mirror audio assets in the replay bank before enabling the IRQ. */
    for (i=0;i<28;i++) {
        blit(0x70a0,0x8800+256*i,0x0140);
        blit(0x71a0,0x8840+256*i,0x0140);
        blit(0x72a0,0x8880+256*i,0x0140);
        blit(0x73a0,0x88c0+256*i,0x0140);
        bank_blit(0x8800+256*i,0x70a0,0x0140);
        bank_blit(0x8840+256*i,0x71a0,0x0140);
        bank_blit(0x8880+256*i,0x72a0,0x0140);
        bank_blit(0x88c0+256*i,0x73a0,0x0140);
    }
#endif
    title();
    SYS_SetMode(1);
    install();
    held=pad=now=stamp=0;
    title_wait();
#ifdef REFERENCE_REPLAY
    if (!(pad&(START|A|B))) attract();
    exhibition=0;
#else
    exhibition=(pad&(START|A|B))?0:1;
#endif
    match();
    return 0;
}
