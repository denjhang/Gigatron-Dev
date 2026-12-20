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
volatile unsigned replayStep;
static byte now, pad, pressed, held;
static unsigned loc[8], old[8];
unsigned small[4];
static byte redraw,single;
static byte pose[8], dirty[8];
static const unsigned saves[] = {0x08a0,0x08ac,0x08b8,0x08c4,0x08d0,0x08dc,0x08e8,0x08f4};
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
    solid(AT(32,115),GREEN,0x0560);
    label(AT(80-2*strlen(s),115),s,0);
}

static void reset_layers(void) {
    memset(old,0,sizeof(old));
    memset(small,0,sizeof(small));
    memset(dirty,1,sizeof(dirty));redraw=3;single=255;
}
extern void move_ball(unsigned addr);
extern void lift_ball(void);
extern void slide_shadow(unsigned addr);
extern void lift_shadow(void);
extern void remove_lower(void);
extern void remove_small(void);
extern void overlay(unsigned id, unsigned addr);
extern int ball_over_player(unsigned ball,unsigned addr);
extern int near_player(unsigned a,unsigned b);
/* A lower layer that changes can invalidate a higher layer's saved
   background. Propagate in painter order, restore in reverse order. */
extern void swap_actor(unsigned dest,unsigned src,unsigned backup,unsigned id);
static void draw_players(void) {
    int i,j,lo=redraw&1?0:4,hi=redraw&2?8:4;
    if (!redraw) return;
    redraw=0;
    if (single<8) {
        unsigned here=loc[single],there=old[single];
        i=single;
        for (j=i+1;j<hi;j++)
            if (near_player(here,loc[j]) || near_player(there,loc[j])) break;
        if (j==hi) {
            if (small[3]>=AT(0,34) &&
                (ball_over_player(small[3],here) || ball_over_player(small[3],there))) lift_ball();
            swap_actor(here,there,saves[i],pose[i]);
            old[i]=here;
            dirty[i]=0;
            return;
        }
    }
    for (i=lo;i<hi;i++) if (dirty[i]) {
        for (j=i+1;j<(i<4?4:8);j++) if (!dirty[j] &&
            (near_player(loc[i],loc[j]) || near_player(old[i],loc[j]))) dirty[j]=1;
    }
    if (small[3]>=AT(0,34)) {
        for (i=lo;i<hi;i++) if (dirty[i] &&
            (ball_over_player(small[3],old[i]) || ball_over_player(small[3],loc[i]))) {
            lift_ball();break;
        }
    }
    for (i=hi-1;i>=lo;i--) if (dirty[i] && old[i])
        blit(old[i],saves[i],0x0f0a);
    for (i=lo;i<hi;i++) if (dirty[i]) {
        unsigned a=loc[i];
        blit(saves[i],a,0x0f0a);
        paint(a,pose[i]);
        old[i]=a;
        dirty[i]=0;
    }
}
static void set_player(byte i, unsigned addr, byte id) {
    if (loc[i]!=addr || pose[i]!=id) {
        loc[i]=addr;
        pose[i]=id;
        single=redraw?255:i;
        dirty[i]=1;redraw|=i>=4?2:1;
    }
}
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
static void hide(void) {
    byte i;
    for (i=0;i<120;i++) videoTable[i+i]=127;
}
static void show(void) {
    byte i;
    for (i=0;i<120;i++) videoTable[i+i]=i+8;
}
static void restore_court(void) {
    play(silence);
    hide();
    court_copy(0x0800,0x8800);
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
    show();
    scene=TITLE;
}
extern void bank_blit(unsigned dst,unsigned src,unsigned size);
extern void get_patch(unsigned dst,unsigned src);
static void prepare(void) {
    const byte *p=plans;
    unsigned dest,addr;

    while ((dest=p[0]+256*p[1])) {
        addr=p[2]+256*p[3];
        p+=4;
        if (seen&(START|A|B)) return;
        get_patch(0x17aa,addr+0x8000);
        while (*p) {
            paint(p[0]+256*p[1],p[2]);
            p+=3;
        }
        ++p;
        bank_blit(dest,0x17aa,0x0f0a);
    }

}
static void attract(void) {
    const byte *p=replay;
    unsigned k;
    byte m,x,y,s,late;
    restore_court();
    label(AT(8,104),"YOU   00",31);
    label(AT(122,104),"CPU   00",61);
    message("DEMO   PRESS START");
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
            show();
            now=ticks-1;
            scene=DEMO;
            play(demoFX);
        }
        replayStep=k;
        stamp++;
    }
    wait_tick();
    wait_tick();
}
/* Court coordinates are the player's feet. Flight uses MSX vertical
   units. Horizontal interpolation ends at the receiver's contact height. */
static const byte homeX[]={67,43,24,41,93,117,136,119};
static const byte homeY[]={73,62,74,87,73,62,74,87};
byte px[8],py[8],server,receiver,side,points[2],sets[2],touches;
byte bx,by,bz,tx,ty,age,flight,phase,clock30;
static byte hitter,action,actionTime,winner,setWon,seed,buffer,shot,react;
static int fx,fy,dx,dy;
static byte rise,down;
static const byte walk[]={8,8,8,8,10,10,10,10};

static byte rnd(void) {
    seed=seed*109+89;
    return seed;
}
static void board(void) {
    char text[6];
    byte i,x;
    for (i=0;i<2;i++) {
        x=i?119:5;
        solid(AT(x,100),0,0x0f24);
        label(AT(x+3,101),i?"CPU":"YOU",i?61:31);
        text[0]='0'+points[i]/10%10;
        text[1]='0'+points[i]%10;
        text[2]=0;
        label(AT(x+23,101),text,63);
        label(AT(x+3,108),"SET",42);
        text[0]='0'+sets[i];text[1]=0;
        label(AT(x+27,108),text,63);
        if (server==i) solid(AT(x+17,102),11,0x0303);
    }
}
static void player(byte i, byte id, byte lift) {
    set_player(i,AT(px[i]-5,py[i]-14-lift),id);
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
    overlay(3,AT(bx-2,by-18));
    board();
    message(server?"CPU SERVE":"A OR B TO SERVE");
    scene=SERVE;
    now=ticks;
}
static void score(byte team) {
    byte i;
    scene=POINT;
    play(pointFX);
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
    for (i=4*team;i<4*team+4;i++) player(i,team?14:12,0);
    draw_players();
    clock30=0;
    now=ticks;
}
static byte closest(byte skip) {
    int best=300,d;
    byte i,chosen=0;
    for (i=side*4;i<side*4+4;i++) if (i!=skip) {
        d=abs(px[i]-tx)+abs(py[i]-ty);
        if (d<best) {best=d;chosen=i;}
    }
    return chosen;
}
static void launch(byte keys, byte serving) {
    byte cpu=side, pass=!serving && touches<2 && (keys&A) && !(keys&B);
    byte spike=!serving && !pass && touches && (keys&B);
    byte r=rnd();
    hitter=receiver;
    actionTime=6;
    action=serving?(cpu?7:4):spike?(cpu?26:22):pass?(cpu?24:20):(cpu?2:1);
    player(hitter,action,spike?9:0);
    if (pass) {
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
    /* Same phase transition as 5ED1. The upward step that borrows
       includes -1, then the downward counter starts at one again. */
    bz=spike?42:24;
    rise=spike?4:pass?9:10;
    flight=spike?12:pass?18:20;
    age=down=0;phase=1;
    fx=(int)bx<<6;fy=(int)by<<6;
    dx=((tx-bx)*64)/flight;
    dy=((ty-by)*64)/flight;
    react=spike?6+(r&3):3;
    buffer=0;
    play(spike?smashFX:serving?serveFX:digFX);

}
static byte toward(byte a,byte b,byte speed) {
    if (a<b) return b-a<=speed?b:a+speed;
    return a-b<=speed?b:a-speed;
}
static void move_receiver(void) {
    byte i=receiver,x=px[i],y=py[i];
    if (side) {
        if (age<react) return;
        x=toward(x,tx,2);
        y=toward(y,ty,1);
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
    move_receiver();
    age++;fx+=dx;fy+=dy;
    bx=(fx+32)>>6;by=(fy+32)>>6;
    if (phase==1) {
        z=bz+rise-age;
        if (age>rise) phase=2;
    } else z=bz-++down;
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
        if (!side) {if (buffer) key=shot;}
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
        mark=AT(px[receiver]-2,py[receiver]-18);
        target=AT(tx-2,ty-1);
    }
    check_layers(mark,target,AT(bx-2,by-1));
    if (redraw || mark!=small[1] || target!=small[0]) {
        remove_lower();
        if (redraw) draw_players();
        if (!side) {
            overlay(0,target);
            overlay(1,mark);
        }
    }
    slide_shadow(AT(bx-2,by-1));
    move_ball(AT(bx-2,by-2-elevation[bz]));
}
static void match(void) {
    byte previous,i;
restart:
    restore_court();
    server=points[0]=points[1]=sets[0]=sets[1]=0;
    seed=ticks|1;
    service();
    show();
    seen=0;
    now=ticks;
    for (;;) {
        wait_tick();
        if (pressed&START) {
            if (scene==OVER) goto restart;
            if (scene==PAUSE) {
                scene=previous;
                message(scene==SERVE?"SERVE":"");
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
            if (server?clock30>=32:(pad&(A|B))) {
                message("");
                launch(pad,1);
                draw_players();
                scene=RALLY;
                now=ticks;
            }
        } else if (scene==RALLY) rally();
        else if (scene==POINT) {
            if (clock30==12) play(cheerFX);
            if (!(clock30&7)) {
                for (i=winner*4;i<winner*4+4;i++)
                    player(i,12+winner*2+((clock30>>3)&1),0);
                draw_players();
            }
            if (clock30>=60) {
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
    /* Mirror audio assets in the demo bank before enabling the IRQ. */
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
    title();
    SYS_SetMode(1);
    install();
    held=pad=now=stamp=0;
    prepare();
    now=ticks;
    for (i=0;i<95;i++) {
        wait_tick();
        if (pad&(START|A|B)) break;
    }
    while (!(pad&(START|A|B))) attract();
    match();
    return 0;
}
