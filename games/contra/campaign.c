/* All animation, collisions, sound and bank switching run on the vCPU. */
#include <gigatron/sys.h>
#include <gigatron/libc.h>
#include <gigatron/sound.h>
#include <string.h>
#include "campaign.h"

unsigned resume[4];
volatile byte songReq,fxReq;
extern volatile __near byte gameFrame,pad,jumpSerial,fireSerial,muted;
extern void audio_start(void),play_tick(void),first_stage(void),overlay_boot(void);
extern void silence(void);
extern void stage_art(unsigned),rect_fill(unsigned,unsigned,unsigned);
extern void transfer(unsigned,unsigned,unsigned);
#if BONUS
extern void terrain_band(unsigned,unsigned,unsigned,unsigned,unsigned);
#else
extern void terrain_band(unsigned,unsigned,unsigned,unsigned);
#endif
extern void draw_pose(unsigned,unsigned,unsigned),map_rows(unsigned,unsigned);
extern int features(void);

#define POS(x,y) makew((y),(x))
#define GRAY 42
#define RED 7
#define GOLD 47
#define WHITE 63
#define FIRE buttonB
#define JUMP buttonA
#define UP buttonUp
#define DOWN buttonDown
#define LEFT buttonLeft
#define RIGHT buttonRight
#define START buttonStart
#define TOP 112
#define BASE 2
#define FALLS 3
#define COUNT 16
#define SECOND 4
#define SNOW 5
#if EXTENDED
#if BONUS
extern __near byte indoor;
extern int replay(unsigned);
#define INDOOR indoor
#else
#define INDOOR (stage!=FALLS)
#endif
byte bossRoom;
#define BOSS (room==bossRoom)
#define BEFORE_BOSS (!BOSS)
#else
#define INDOOR (stage==BASE)
#define BOSS (room==5)
#define BEFORE_BOSS (room<5)
#endif

#if BONUS
extern __near byte stage,room,demo,partner,weapon,phase,romPath,frame,ticks,hit,done;
extern __near unsigned cam;
extern __near int px,py,vy;
extern __near byte face,grounded,delay;
byte lives,rapid,rowsPath,dying,paused,ready,walk,invuln,action,companion;
unsigned points;
#else
byte stage,room,demo,partner,lives,weapon,rapid,phase,rowsPath,romPath;
byte frame,ticks,hit,dying,paused,done,ready;
unsigned points,cam;
int px,py,vy;
byte grounded,face,walk,delay,invuln,action,companion;
#endif
extern __near byte lastMusic;
extern void audio(void);
#define music audio
#if BONUS
extern const unsigned *pics;
extern void measure_poses(void);
#else
const unsigned *pics,*sizes,*leaves;
#endif
extern unsigned ringTable[112];
static byte jseq,fseq,previous,panning;
extern unsigned saved[COUNT],extent[COUNT],priorXY[COUNT],priorID[COUNT];
extern unsigned changes[COUNT*8+2];
extern __near byte used,retained,shadow,origin;
extern __near unsigned dirtyEnd;
extern void flush(unsigned),erase(void),pose(unsigned,int,int);
static void publish(void)
{
    if(retained!=used)erase();
    if(shadow&&dirtyEnd!=(unsigned)changes){
        *(unsigned *)dirtyEnd=0;
        flush((unsigned)changes);dirtyEnd=(unsigned)changes;
    }
    if(panning){map_rows(phase,rowsPath);panning=0;}
}

static void text(int x,int y,byte ink,const char *s)
{
    unsigned dst=POS(x,y+8);
    while(*s){
        const byte *p=font+3*(*s++-32);
        SYS_VDrawBits(POS(0,ink),*p++,(char *)dst++);
        SYS_VDrawBits(POS(0,ink),*p++,(char *)dst++);
        SYS_VDrawBits(POS(0,ink),*p,(char *)dst++);
        dst++;
    }
}

static void wait_frames(byte n)
{
    byte start=gameFrame;
    while((byte)(gameFrame-start)<n){
        music();
        if(pad&START)break;
#if BONUS
        if(demo&&(pad&JUMP))break;
#endif
    }
}

static void black(void)
{
    rect_fill(0x800,0,0x78a0);
    videoTable[1]=videoTable[17]=0;
    if(shadow&&*(volatile __near byte *)11==251){
        frame=gameFrame;
        while(frame==gameFrame){}
        *(volatile __near byte *)11=10;
    }
    phase=0;map_rows(0,rowsPath);
    used=retained=panning=0;dirtyEnd=(unsigned)changes;
}

/* Drawing, clipping, saved rectangles and the 112-row wrap live in
   campaign.s. Reset the cursor once per simulation step. */

#define HUD_TEXT text
#include "hud.h"

static void backdrop(byte n)
{
    int i;
    unsigned row=INDOOR?14*n:cam>>3;
#if BONUS
    byte inset=0,count=16,bottom=128;
    unsigned at,span;
    if(stage==SNOW)row=14*n;
    if(INDOOR&&n<6&&(room||n)){
        /* Restore all moving layers before reusing the static border.
           The packer checks it against every non-boss screen. */
        used=0;
        if(retained)erase();
        inset=16;count=12;bottom=112;
        /* The third corridor frame changes only its central 10x8 tiles.
           A return to a playable room leaves the last strip intact. */
        if(n==3){count=10;bottom=96;}
        else if(n!=1&&n!=2)bottom=104;
    }else
#endif
    {
        phase=0;map_rows(0,rowsPath);used=retained=0;dirtyEnd=(unsigned)changes;
    }
    /* Enable the 128-dot window before drawing the first band. Otherwise
       the full-width scan exposes the first 32 dots of the shadow copy. */
    if(shadow){videoTable[17]=240;*(volatile __near byte *)11=251;}
#if BONUS
    at=0x8000+32*row;
    i=16+inset;
    if(count==10){at+=70;inset=24;}
    else if(inset)at+=68;
    span=POS(count<<3,8);
    for(;i<bottom;i+=8,at+=32){
        terrain_band(POS(origin+inset,i),at,0,0x808,count);
        if(shadow)transfer(POS(inset,i),POS(128+inset,i),span);
#else
    for(i=0;i<14;i++){
        terrain_band(POS(origin,16+8*i),0x8000+32*(row+i),0,0x808);
        if(shadow)transfer(POS(0,16+8*i),POS(128,16+8*i),0x880);
#endif
        music();
    }
#if BONUS
    if(inset)return; /* A room change never touches the HUD. */
#endif
    hud();
}

static void prepare(byte level)
{
    int i;
    byte card;
    ready=done=0;stage=level;silence();black();
#if BONUS
    indoor=!(level&1);
#endif
    /* Decompression uses $0800..$5fff. Keep the card above that buffer
       and map its rows to the centre until the bank is ready. */
    for(i=0;i<120;i++)videoTable[i*2]=125;
#if BONUS
    if(level==SNOW){
        text(70,88,GOLD,"BONUS");
        text(60,101,WHITE,"SNOW FIELD");
    }else{
#endif
#if EXTENDED
    text(64,88,WHITE,stage==SECOND?"STAGE  4":INDOOR?"STAGE  2":"STAGE  3");
    text(60,101,GOLD,stage==SECOND?"  BASE 2":INDOOR?"  BASE 1":" WATERFALL");
#else
    text(64,88,WHITE,level==BASE?"STAGE  2":"STAGE  3");
    text(60,101,GOLD,level==BASE?"  BASE 1":" WATERFALL");
#endif
#if BONUS
    }
    /* Envelope arrays are linear. BLIT would wrap at a page boundary. */
    memcpy(envdata+1,level==SNOW?snowEnv:normalEnv,sizeof(snowEnv));
#endif
    for(i=0;i<21;i++)videoTable[(50+i)*2]=96+i;
    card=gameFrame;
#if EXTENDED
    stage_art(0x8010+6*(level-2));
#if BONUS
    pics=INDOOR?basePics:fallsPics;
    measure_poses();
#endif
#else
    stage_art(level==BASE?0x8002:0x8004);
#endif
    while((byte)(gameFrame-card)<120&&!(pad&START)){}
    for(i=0;i<21;i++)videoTable[(50+i)*2]=125;
    rect_fill(0x800,0,0x78a0);
    for(i=0;i<120;i++)videoTable[i*2]=8+i;
#if EXTENDED
#if !BONUS
    pics=INDOOR?basePics:fallsPics;sizes=INDOOR?baseSize:fallsSize;
#endif
    bossRoom=stage==SECOND?8:5;
#else
    pics=level==BASE?basePics:fallsPics;sizes=level==BASE?baseSize:fallsSize;
    leaves=level==BASE?baseLeaves:fallsLeaves;
#endif
    lastMusic=gameFrame;
#if EXTENDED
    songReq=INDOOR?SONG_BASE:SONG_FALLS;
    room=ticks=done=paused=dying=delay=action=walk=hit=0;
    cam=INDOOR?0:1040;
    px=INDOOR?64:32;py=INDOOR?105:1120;
#else
    songReq=level==BASE?SONG_BASE:SONG_FALLS;
    room=ticks=done=paused=dying=delay=action=walk=hit=0;
    cam=level==BASE?0:1040;
    px=level==BASE?64:32;py=level==BASE?105:1120;
#endif
    grounded=1;vy=0;invuln=50;
#if BONUS
    if(level==SNOW){songReq=SONG_SNOW;cam=0;}
#endif
    if(level==FALLS)backdrop(0);
    frame=gameFrame;jseq=jumpSerial;fseq=fireSerial;previous=pad;
    ready=1;
}

/* A shot stores its own travel direction and weapon. Both players and
   enemy fire share the same world-space collision path in the climb. */
typedef struct { int x,y; signed char dx,dy; byte ttl,kind; } Round;
extern Round shots[2],rounds[3];
static int bx,by;
static byte burst,wait,stun,core,retreat,eye,walkTime,soldier,roller;
static byte hps[7],wave,dragon,orb[2],protect,exitTime;
static byte elapsed,panHalf,roomClock;
static byte takeoff;
#define ROLLER_ROOM (room==(stage==BASE?3:5))
static int target,respawnX,respawnY;
static int absd(int x){return x<0?-x:x;}
static int dir(int x){return x<0?-1:x>0;}
static void boom(int x,int y)
{
    bx=x;by=y;burst=6;fxReq=FX_BLAST;
}
static void fire_at(int x,int y)
{
    byte i;
    for(i=0;i<3;i++)if(!rounds[i].ttl){
        Round *s=rounds+i;
        s->x=x;s->y=y;s->ttl=55;
        s->kind=!INDOOR?(cam?0x1e:0x79):!BOSS||!eye||y!=32?0x1e:stage==BASE?0x64:0x6d;
        s->dx=dir(px-x);s->dy=INDOOR?2:dir(py-7-y)*2;
        if(!s->dy)s->dx*=2;
        return;
    }
}
static void lose(void)
{
    if(invuln||dying||protect)return;
    fxReq=FX_DEATH;dying=25;
    weapon=rapid=0;
    lives--;hud();
}
static void reset_rounds(void)
{
    byte i;
    for(i=0;i<3;i++)rounds[i].ttl=0;
    shots[0].ttl=shots[1].ttl=delay=burst=stun=0;
}

static void shoot(byte keys)
{
    int d=face?-1:1;
    byte i;
    if(delay||!(keys&FIRE))return;
    /* Do not refill the two halves of a spread independently. */
    if(INDOOR&&weapon==3&&(shots[0].ttl||shots[1].ttl))return;
    for(i=0;i<2;i++)if(!shots[i].ttl){
        Round *s=shots+i;
        s->x=px;s->y=py-11;s->ttl=28;s->kind=weapon;
        if(INDOOR){
            s->dx=0;s->dy=-4;
        }else if(keys&UP){
            s->dy=-5;s->dx=(keys&(LEFT|RIGHT))?d*4:0;
            s->y=py-17;
        }else{
            s->dx=d*5;s->dy=keys&DOWN?3:0;
            s->x+=d*6;
        }
        if(weapon==3&&!i&&!shots[1].ttl){
            shots[1]=*s;
            if(s->dy){s->dx--;shots[1].dx++;}else{s->dy--;shots[1].dy++;}
        }
        delay=weapon==1?3:rapid?4:6;
        if(!INDOOR||!(ticks&8))
            fxReq=weapon==3?FX_SPREAD:weapon==1?FX_MACHINE:FX_SHOT;
        return;
    }
}

/* Keep the two friendly slots shared. P1 always gets the first chance
   to fire. The escort covers an adjacent column when a slot is free. */
static void escort(void)
{
    int x=px>62?px-14:px+14;
    if(!(ticks&7)&&!shots[1].ttl&&!(INDOOR&&(!core||(weapon==3&&shots[0].ttl)))){
        Round *s=shots+1;
        s->x=x;s->y=py-11;s->kind=0;s->ttl=28;
        s->dx=0;s->dy=-4;
        if(stage==FALLS&&cam){
            s->dx=face?-5:5;s->dy=0;
        }else if(!cam&&stage==FALLS)s->dx=dir(64-x);
#if BONUS
        else if(stage==SNOW){
            if(room==2)s->dx=dir(64-x);
            else{s->dx=5;s->dy=0;}
        }
#endif
        companion++;
    }
    pose(150+((ticks>>2)&1),x,py-cam);
}

static const byte *wall,*hitX,*hitY;
static byte liveTargets,wallCount,wallValid;
#if EXTENDED
static byte objectives,aimMask,aimX;
#endif
static void room_start(void)
{
    byte i;
#if EXTENDED
    byte index=room+(stage==SECOND?6:0);
    int j;
    /* Spare page between the last 24-row underlay and the C stack. */
    byte *mask=(byte *)0xfc00;
    wall=rooms+28*index;
    hitX=mask;hitY=mask+128;
    objectives=aimMask=0;
    rect_fill(0xfc00,0,0x01f0);
#else
    wall=rooms+28*room;
    hitX=wallMask+240*room;hitY=hitX+128;
#endif
    liveTargets=wallValid=0;
    for(i=0;i<7;i++){
        hps[i]=wall[4*i+3];
#if EXTENDED
        if(hps[i]){
            const byte *p=wall+4*i;
            byte bit=1<<i;
            int radius=BOSS?9:6;
            if(p[2]==20||p[2]==16||p[2]==28)objectives|=bit;
            if(!BOSS||!(objectives&bit))liveTargets|=bit;
            for(j=p[0]-radius;j<=p[0]+radius;j++)mask[j]|=bit;
            for(j=p[1]-5;j<=p[1]+5;j++)mask[128+j]|=bit;
        }
#else
        if(hps[i]&&(!BOSS||i))liveTargets|=1<<i;
#endif
    }
    core=1;eye=retreat=walkTime=roller=soldier=roomClock=0;
#if EXTENDED
    reset_rounds();backdrop(backgrounds[index]);
#else
    reset_rounds();backdrop(BOSS?6:room<3?0:room+1);
#endif
    if(BOSS)songReq=SONG_EYE;
    px=64;py=105;vy=0;grounded=1;wait=25;
}
void base_hit(Round *s)
{
    byte mask,n;
    const byte *p;
    if(soldier&&BEFORE_BOSS&&(unsigned)(s->y-60)<11&&(unsigned)(s->x-soldier+4)<9){
        boom(soldier,65);fxReq=FX_KILL;soldier=0;s->ttl=0;points+=5;return;
    }
    mask=hitX[s->x]&hitY[s->y]&liveTargets;
#if EXTENDED
    if(!BOSS&&roomClock<(wall[3]==23?32:240))mask&=~objectives;
#endif
    if(mask){
        n=0;
        while(!(mask&1)){n++;mask>>=1;}
        p=wall+4*n;
        s->ttl=0;
        if(--hps[n]){
            hit=2;fxReq=p[3]==23&&hps[n]>=8?FX_PLATE:FX_METAL;
            return;
        }
        liveTargets&=~(1<<n);wallValid=0;
        boom(p[0],p[1]);points+=20;
#if EXTENDED
        objectives&=~(1<<n);
        if(!objectives){core=eye=0;retreat=16;}
        else if(BOSS&&!eye&&!(liveTargets&(stage==SECOND?56:116))){
            eye=1;liveTargets|=objectives;
        }
#else
        if(!n){core=eye=0;retreat=16;}
        else if(BOSS&&!(hps[2]|hps[4]|hps[5]|hps[6])){eye=1;liveTargets|=1;}
#endif
        return;
    }
}

static byte base_ai(void)
{
    int t=wall[0];
    byte i;
    if(!core)return UP;
#if EXTENDED
    byte threats=liveTargets&~objectives;
    if(!threats)threats=objectives;
    if(threats!=aimMask){
        aimMask=threats;
        for(i=0;i<7;i++)if(threats&(1<<i)){aimX=wall[i*4];break;}
    }
    t=aimX;
#else
    if(BOSS&&!eye)for(i=1;i<7;i++)if(hps[i]){t=wall[i*4];break;}
#endif
    if(ROLLER_ROOM&&roller>(BONUS?94:76))return DOWN|(px<56||px>72?0:px<=64?LEFT:RIGHT);
    return DOWN|(px<t?RIGHT:px>t?LEFT:FIRE);
}

static void base_step(byte keys,byte jump)
{
    byte i,hero;
    const byte *p=wall;
    /* core 2 is the initial approach. Core 0 advances a cleared room. */
    if(core!=1){
        /* A cleared room still needs a full pose list. Keep the normal
           landing and wall layers until the walk or lift actually starts. */
        if(!core&&!walkTime&&(retreat||BOSS||!(keys&UP))){
            if(retreat)retreat--;
            else if(BOSS)done=1;
            keys=jump=0;
            goto player;
        }
        if(!(walkTime%8))backdrop(1+walkTime/8);
        if(++walkTime>=24){
            /* Bank 7 sets INDOOR_PLAYER_JUMP_FLAG on the final scroll. */
            if(!core)room++;
            room_start();grounded=0;takeoff=frame=gameFrame;
            pose(8,px,py);return;
        }
        if(partner)pose(151,78,106-walkTime);
        pose(87+((walkTime>>1)&1),64,106-walkTime);
        return;
    }
    /* Bank 0 decrements $40 on odd frames for the first runner.
       Both bases use core_opening_delay[3] for the ordinary cores. */
    if(!BOSS&&roomClock<240){
        roomClock+=elapsed;
        if(roomClock>=240)wallValid=0;
    }
player:
    if(stun){stun--;keys=0;}
    if((keys&UP)&&!(keys&FIRE)&&BEFORE_BOSS&&!stun){stun=8;fxReq=FX_KILL;}
    if(keys&LEFT&&px>15)px-=2;
    if(keys&RIGHT&&px<113)px+=2;
    if(jump&&grounded){takeoff=frame;grounded=0;}
    if(!grounded){
        byte age=frame-takeoff;
        if(age>=(BOSS?60:49)){py=105;grounded=1;fxReq=FX_LAND;}
        else py=105-indoorY[age+(BOSS?49:0)];
    }
    shoot(keys);
    action=keys&DOWN;
    if(!wait&&core){
        for(i=1;i<7;i++)if(hps[i]&&(wall[4*i+2]==19||wall[4*i+2]==8)){
            fire_at(wall[4*i],wall[4*i+1]);
        }
#if EXTENDED
        if(stage==SECOND&&eye){
            for(i=0;i<2;i++)if(hps[i])fire_at(wall[i*4],32);
        }else
#endif
        if(eye)fire_at(64,32);
        wait=BOSS?22:36;
    }
    wait--;
    /* The first layers persist until damage, a flash or a death.
       Grounded runners are below both the eye and the soldiers. */
    if(wallValid&&(!hit||BOSS))used=wallCount;
    else{
        for(i=0;i<7;i++,p+=4){
            if(!p[2])continue;
            if(!BOSS){
                byte id=!hps[i]?131:p[2]==19?137:p[3]==16?138:roomClock<240?132:135;
                if(p[3]==23&&hps[i])id=hps[i]>18?129:hps[i]>13?130:hps[i]>8?135:132;
                else if(hit&&hps[i]&&!i)id=130;
                pose(id,p[0],p[1]+4);
            }else if(!hps[i]&&(p[2]==8||p[2]==10))pose(99,p[0],p[1]+8);
        }
        wallCount=used;wallValid=BOSS||!hit;
    }
    hero=stun?85:!grounded?indoorSpin[(byte)(frame-takeoff)]:keys&DOWN?84:keys&3?81+((ticks>>2)%3):80;
    if(grounded&&!ROLLER_ROOM&&!partner){pose(hero,px,py);hero=0;}
#if EXTENDED
    if(stage==SECOND&&eye){
        for(i=0;i<2;i++)if(hps[i])
            pose(geminiFrames[((ticks>>2)+3*i)%6],wall[i*4],wall[i*4+1]+8);
    }else
#endif
    if(eye)pose(0x5d+((ticks>>2)&3),64,42);
    if(core&&BEFORE_BOSS){
        if(!soldier){if(roomClock>=128&&(roomClock<132||!(ticks&31)))soldier=10;}
        else if(++soldier>=118)soldier=0;
        if(soldier){
            /* Bank 0 checks $68..$97 every $10 ticks. */
            if((unsigned)(soldier-52)<24&&!(soldier&7))fire_at(soldier,65);
            pose(0x93+((gameFrame>>2)%3),soldier,72);
        }
        if(ROLLER_ROOM){
            if(!roller&&!(ticks&31))roller=BONUS?1:60;
            if(roller){
                if(roller>(BONUS?116:96)&&grounded&&absd(px-64)<9)lose();
#if BONUS
                /* $72..$bb at half a NES pixel/tick. The four depths
                   change at $7c, $8c, $9c. Use the local GT baseline. */
                pose(roller<=20?153:roller<=52?154:roller<=84?155:156,64,65+((roller-1)>>2));
                if((roller+=elapsed)>148)roller=0;
#else
                pose(0x4a,64,roller);
                if((roller+=2)>108)roller=0;
#endif
            }
        }
        rect_fill(POS(shadow?19:35,94),ticks&1?61:63,0x15a);
    }
    if(partner)escort();
    if(hero)pose(hero,px,py);
}

typedef struct {int x,y;byte kind,hp,attr,age;} Enemy;
#define FOES 10
extern Enemy foe[FOES];
static byte power;
byte foeCount;
static int ix,iy;
extern int floor_at(int,int);
static void events(void)
{
    int i;
    while(waveY[wave]<=1152-cam){
        const byte *p=waveInfo+3*wave;
        int y=1152-waveY[wave++];
        if(p[1]==20||p[1]==21)continue;
        for(i=0;i<FOES;i++)if(!foe[i].hp){
            Enemy *e=foe+i;
            if(i==foeCount)foeCount++;
            e->kind=p[1];e->attr=p[2];e->x=p[0];e->y=y;e->age=0;
            if(p[1]==3){e->x+=16;e->y=cam+112;}
            e->hp=p[1]==4||p[1]==7?5:p[1]==18?2:1;
            break;
        }
    }
}
static int hand_x(int i)
{
    int t=(ticks>>1)&63;
    if(t>=32)t=63-t;
    return i?90+t:38-t;
}
#if BONUS
/* fall_target supplies the first ordinary hit. Summit targets still
   take priority, even if a projectile overlaps an enemy behind them. */
void waterfall_hit(Round *s,Enemy *e)
#else
void waterfall_hit(Round *s)
#endif
{
    int i;
    if(cam==0){
        if(dragon&&s->y<49&&absd(s->x-64)<14){
            s->ttl=0;hit=2;
            if(!--dragon){boom(64,35);points+=500;done=1;}
            return;
        }
        for(i=0;i<2;i++)if(orb[i]&&absd(s->x-hand_x(i))<7&&absd(s->y-68)<7){
            s->ttl=0;
            if(!--orb[i])boom(hand_x(i),68);
            return;
        }
    }
#if BONUS
    if(e){
#else
    for(i=0;i<foeCount;i++){
        Enemy *e=foe+i;
        if(!e->hp||e->kind==16||e->kind==17)continue;
        if((unsigned)(e->x-s->x+7)>=15||(unsigned)(e->y+1-s->y)>=15)continue;
#endif
        s->ttl=0;
        if(!--e->hp){
            boom(e->x,e->y-4);points+=10;
#if BONUS
            /* Destroy the falling object, not the cave that owns it. */
            if(e->kind==19){e->kind=18;e->hp=2;}
#endif
            if(e->kind==5||e->kind==6||e->kind==12)fxReq=FX_KILL;
            if((e->kind==2||e->kind==3)&&e->attr<6){power=e->attr+1;ix=e->x;iy=e->y;}
        }else fxReq=FX_METAL;
        return;
    }
}
static void enemy_step(void)
{
    int i;
    while(foeCount&&!foe[foeCount-1].hp)foeCount--;
    for(i=0;i<foeCount;i++){
        Enemy *e=foe+i;
        int id=0x43;
        if(!e->hp)continue;
#if BONUS
        /* Cull by the cave mouth, not by the previous falling rock.
           The next release can still be visible after a miss. */
        if(e->kind>=18)e->y=1152-rockY[e->attr];
#endif
        if((e->y>cam+112&&e->kind!=3)||e->x<0||e->x>=128){e->hp=0;continue;}
        e->age++;
        switch(e->kind){
        case 2:id=(e->age&32)?98:96;break;
        case 3:
            id=0x4d;
            e->x+=capsuleDX[e->age-1];e->y-=1+(e->age&1);
            if(e->age==36)e->age=0;
            if(e->y<=cam){e->hp=0;continue;}
            break;
        case 4:
            id=py-e->y>32?110:px<e->x?101:107;
            break;
        case 5:id=0x27+((ticks>>2)&1);if(!(ticks&1))e->x+=dir(px-e->x);break;
        case 6:if(py>e->y+10)id=0x41;break;
        case 7:id=py<e->y-12?115:113;break;
        case 12:id=(e->age&32)?0x4c:0x4b;break;
        case 16:id=0x48;
            e->x+=(e->age&32)?-1:1;
            if(vy>=0&&absd(px-e->x)<10&&py>=e->y-8&&py<e->y){
                py=e->y-8;grounded=1;vy=0;
            }
            break;
#if BONUS
        case 17:id=gameFrame&8?59:0x49;e->x+=(e->age&32)?-1:1;break;
        case 18:case 19:
            e->age+=elapsed-1;
            if(e->age>=224){e->age-=224;e->kind=18;e->hp=2;}
            if(e->age<8)continue;
            if(e->age<72){
                pose(74,e->x+((gameFrame>>2)&1),e->y-cam);
                continue;
            }
            if(e->age-elapsed<72)e->kind=19;
            if(e->kind==18)continue;
            e->y=1152-rockY[e->attr+(e->age>>2)-17];
            if(e->y>=1152||e->y>cam+112){e->kind=18;continue;}
            id=(gameFrame>>2)&3;
            id=id?55+id:74;
            break;
#else
        case 17:id=0x49;e->x+=(e->age&32)?-1:1;break;
        case 18:id=0x4a;e->y+=2;break;
#endif
        }
        if(e->kind>=4&&e->kind<=12&&!(e->age&63))fire_at(e->x,e->y-6);
        if((e->kind==17||e->kind>=18||e->kind==5)&&
           absd(px-e->x)<7&&absd(py-e->y)<9)lose();
        if(e->y>cam&&e->y<=cam+112)pose(id,e->x,e->y-cam);
    }
    if(power){
        if(iy>cam+112||ix<0||ix>=128)power=0;
        else{
            if((iy&7)||!floor_at(ix,iy))iy++;
            if(absd(px-ix)<9&&absd(py-iy)<14){
                if(power==1)rapid=1;
                else if(power==6)protect=160;
                else if(weapon!=power-1){weapon=power-1;rapid=0;}
                power=0;fxReq=FX_POWER;
            }else{
                static const byte ids[]={0,51,52,49,47,48,50};
                pose(ids[power],ix,iy-cam);
            }
        }
    }
}

static void climb(int top)
{
    erase();
    panning=1;
    /* A downward-rotating page table reveals only the new strip. Split
       at both an eight-row atlas boundary and the video ring seam. */
    while(cam>top){
        int n=((cam-1)&7)+1;
        if(n>cam-top)n=cam-top;
        if(!phase)phase=112;
        if(n>phase)n=phase;
        phase-=n;cam-=n;
#if BONUS
        terrain_band(POS(origin,16+phase),0x8000+((cam&~7u)<<2),(cam&7)<<8,POS(8,n),16);
#else
        terrain_band(POS(origin,16+phase),0x8000+((cam>>3)<<5),(cam&7)<<8,POS(8,n));
#endif
        if(shadow)transfer(POS(0,16+phase),POS(128,16+phase),POS(128,n));
    }
}

static byte climb_ai(void)
{
    const byte *p=route;
    if(!cam){
        int i;
        for(i=0;i<3;i++)if(rounds[i].ttl&&rounds[i].y>66&&rounds[i].y<94&&absd(rounds[i].x-px)<9)
            return px<64?LEFT:RIGHT;
        return FIRE|UP|(px<62?RIGHT:px>66?LEFT:0);
    }
    if(grounded){
        if(py<=96)return FIRE|UP;
#if BONUS
        /* Turn back once more for the second overlapping rifleman. */
        if(py==1120&&(ticks<=10||ticks+partner==14))return FIRE|(ticks<=5?RIGHT:LEFT);
#else
        if(py==1120&&ticks<=10)return FIRE|(ticks<=5?RIGHT:LEFT);
#endif
        {byte row=(unsigned)py>>3;while(*p>row)p+=4;}
        if(px!=p[1])return FIRE|(px<p[1]?RIGHT:LEFT);
#if BONUS
        /* With both shooters using the same slots, allow the escort's
           last horizontal shot to clear before aiming up the first cliff. */
        if(wait++<(p[3]&127)+(p==route?2*partner:0))return p[3]&128?FIRE:FIRE|UP;
#else
        if(wait++<(p[3]&127))return p[3]&128?FIRE:FIRE|UP;
#endif
        wait=0;
        action=p[2];target=action&126;
    }
    return FIRE|((action&(px==target?1:128))?UP:0)|
           (grounded?JUMP:0)|(px<target?RIGHT:px>target?LEFT:0);
}
static void waterfall_step(byte keys,byte jump)
{
    int i,old;
    byte remaining=2;
    if(grounded&&jump){vy=-43;grounded=0;}
    if(grounded){
        if(keys&LEFT&&px>6){px-=2;face=1;}
        if(keys&RIGHT&&px<122){px+=2;face=0;}
    }
    if(grounded&&!floor_at(px,py)){grounded=0;vy=0;}
    while(!grounded&&remaining--){
        old=py;
        if(!demo||px!=target){
            if(keys&LEFT&&px>6){px--;face=1;}
            if(keys&RIGHT&&px<122){px++;face=0;}
        }
        py+=jumpY[vy+43];
        if(vy<64)vy++;
        if(vy>=0&&py>=old){
            int edge=(old+7)&~7;
            if(edge<=py&&floor_at(px,edge)){
                py=edge;vy=0;grounded=1;
                respawnX=px;respawnY=py;
            }
        }
    }
    if(py>cam+112)lose();
    if(cam&&py<=96){
        panHalf+=elapsed;
        i=panHalf>>1;panHalf&=1;
        if(i)climb(cam>i?cam-i:0);
    }else if(cam&&py<cam+40)climb(py-40);
    events();enemy_step();shoot(keys);
    if(!cam){
        for(i=0;i<2;i++)if(orb[i]){
            int x=hand_x(i);
            pose(0x7a,(x+(i?89:39))/2,55);
            pose(0x7b,x,72);
            if(!((ticks+i*32)&63))fire_at(x,68);
        }
        if(!(ticks&31))fire_at(64,42);
        if(hit)pose(0x37,64,46);
    }
    if(partner)escort();
    i=!grounded?8+((ticks>>1)&1):keys&UP?keys&3?16+((ticks>>2)%3):22:
      (keys&FIRE)?13+((ticks>>2)%3):keys&3?2+((ticks>>2)%5):2;
    if(face&&i!=8&&i!=9&&i!=22)i+=128;
    pose(i,px,py-cam);
}

#if BONUS
/* A short Snow Field encounter set. The tanks and carrier are nametable
   graphics on the US cartridge. Keep the terrain resident between hits. */
static byte armor,enemyX,drone,droneWait;
static void snow_room(void)
{
    reset_rounds();
    armor=room==2?40:room?36:24;
    enemyX=room==2?64:room?88:104;
    px=room==2?64:20;py=80;vy=face=retreat=wave=0;
    invuln=28;grounded=1;wait=18;droneWait=0;
    backdrop(room);
}

void snow_hit(Round *s)
{
    if(!armor)return;
    /* The lower pellet of a spread must stop at the ice. */
    if(s->y>=80){s->ttl=0;return;}
    if(room==2){
        if(!droneWait&&(unsigned)(s->y-45)<7&&absd(s->x-drone)<6){
            droneWait=40;points+=10;s->ttl=0;boom(drone,47);return;
        }
        if(absd(s->x-64)>15||s->y>46)return;
    }else if(s->x<enemyX-23||s->y<48||s->y>79)return;
    s->ttl=0;
    hit=2;
    --armor;
    if(!armor){
        points+=room==2?500:200;
        reset_rounds();
        retreat=28;
        boom(enemyX,room==2?32:63);
    }
}

static void snow_step(byte keys,byte jump)
{
    byte id;
    int x;
    if(retreat){
        /* Walk through the opening after the last explosion. Keep
           both actors in the normal save/restore path until offscreen. */
        if(retreat==1&&px<(partner?150:136)){
            px++;
            if(partner)pose(150+((ticks>>2)%3),px-14,80);
            if(px<136)pose(2+((ticks>>2)%5),px,80);
            return;
        }
        if(!--retreat){
            if(room==2)done=1;
            else{room++;snow_room();}
            return;
        }
        if(!(retreat&7)){
            /* Retire saved backgrounds before destroying each 16px column.
               The carrier has two columns. Its last burst is centered. */
            if(room!=2||retreat!=8){
                unsigned dst;
                x=enemyX+(room==2?32:24)-2*retreat;
                erase();
                dst=POS(origin+x,room==2?32:64);
                rect_fill(dst,0,0x2010);
                if(shadow)rect_fill(dst-128,0,0x2010);
                x+=8;
            }else x=64;
            boom(x,(room==2?26:56)+(retreat>>1));
        }
        if(py<80)py=py<75?py+5:80;
        if(partner)pose(150,px>62?px-14:px+14,py);
        pose(2,px,py);
        return;
    }
    if(keys&LEFT&&px>7){px-=2;face=1;}
    if(keys&RIGHT&&px<(room==2?76:enemyX-30)){px+=2;face=0;}
    if(jump&&grounded){vy=-7;grounded=0;}
    if(!grounded){
        py+=vy++;
        if(py>=80){py=80;grounded=1;}
    }
    if(!wait||(room==1&&wait==19)){
        Round *s=rounds+wave;
        if(++wave==3)wave=0;
        s->x=enemyX-(room==2?0:24);
        s->y=room==2?45:54;
        s->dx=room==2?dir(px-64):room?-3:-4;
        s->dy=room==2?2:1;
        /* Frame zero is the first displacement. Expire above the ice. */
        s->ttl=room==2?16:24;
        if(!wait)wait=room==1?27:room?24:34;
    }
    wait--;
    if(room==2){
        x=ticks&63;
        if(x>31)x=63-x;
        drone=34+x*2;
        if(!droneWait||!--droneWait)pose(0x7c+((ticks>>2)%3),drone,50);
    }
    shoot(keys);
    if(partner)escort();
    id=!grounded?8+((ticks>>1)&1):keys&UP?22:keys&FIRE?13+((ticks>>2)%3):keys&3?2+((ticks>>2)%5):2;
    if(face&&grounded&&id!=22)id+=128;
    pose(id,px,py);
    if(hit)pose(0x35,enemyX-(room==2?0:21),room==2?48:71);
}
#endif

extern int move_round(Round *,unsigned,unsigned);
extern void friendly(void);
static void bullets(void)
{
    Round *s;
    int y;
#if BONUS
    friendly();
#else
    for(s=shots;s<shots+2;s++){
        if(!s->ttl)continue;
        y=move_round(s,cam,1);
        if(y<0)continue;
        if(INDOOR){
            /* Keep the fan within the width of a distant wall core. */
            if(s->kind==3&&s->ttl==23)s->dx=0;
            base_hit(s);
        }
        else waterfall_hit(s);
        if(s->ttl){
            byte id=s->kind==2?0x22:s->kind==3?0x20:0x1f;
            if(s->kind==4)id=!s->dx?0x23:!s->dy?0x24:(s->dx<0)==(s->dy<0)?0x26:0x25;
            pose(id,s->x,y+1);
        }
    }
#endif
    for(s=rounds;s<rounds+3;s++){
        if(!s->ttl)continue;
        y=move_round(s,cam,0);
        if(y<0)continue;
        /* Let the last hostile rounds finish moving after the objective
           falls. The player has no control during the clear animation. */
        if((unsigned)(px-s->x+3)<7&&(unsigned)(py-4-s->y)<9&&!(INDOOR&&(action||!core))){
            lose();s->ttl=0;
        }else{
            byte id=INDOOR?s->kind:0x79;
#if BONUS
            if(!INDOOR)id=stage==FALLS&&s->kind==121?(((gameFrame>>2)&3)?40+((gameFrame>>2)&3):121):30;
#endif
            if(id==0x64)id=(BONUS&&s->y<36?89:100)+((gameFrame>>2)&3);
            if(id==0x6d)id+=(gameFrame>>2)%6;
            pose(id,s->x,y+2);
        }
    }
    if(burst){
        pose(burst>=5?0x37:burst>=3?0x36:0x35,bx,by-cam+6);burst--;
    }
}
static void start(byte level)
{
    byte i;
    prepare(level);reset_rounds();
#if BONUS
    if(level==SNOW){protect=0;snow_room();}
    else
#endif
    if(INDOOR){room_start();core=2;}
    else{
        wave=power=protect=face=wait=foeCount=0;
        for(i=0;i<FOES;i++)foe[i].hp=0;
        respawnX=px;respawnY=py;
        dragon=32;orb[0]=orb[1]=8;
    }
    panHalf=exitTime=0;frame=gameFrame;
}
#if BONUS
static void finish_card(void)
{
    if(replay(0)){
        text(46,82,GRAY,"START / TITLE");
        if(demo)wait_frames(180);
        else while(!(pad&START))music();
        replay(1);
    }
}
#endif
#if EXTENDED
/* Bank 3 $bec4 / $bf13. Retire the combat layers before the first
   exit pose, then continue through the same save/restore compositor. */
static void leave_stage(void)
{
    used=0;
    if(INDOOR){
        if(px>6)px-=2;
        else py--;
        if(partner)pose(px>6?151:146,128-px,py);
        pose(px>6?81+((exitTime>>2)%3):145,px,py);
    }else if(stage==FALLS){
        if(absd(px-64)>3)px+=px<64?2:-2;
        else{
            if(!walk){walk=1;vy=-8;}
            py+=vy++;
            if(vy>0&&py>=86){py=86;vy=0;return;}
        }
        if(partner)pose(150,px+12,py);
        pose(walk?8+(exitTime&1):2,px,py);
    }
}
#endif
static byte endingClock;
extern __near volatile unsigned tracks[];
static void run(void)
{
    byte keys=pad,newpress=keys&~previous,jump;
    previous=keys;
    if(newpress&START){paused^=1;muted=paused;}
    if(paused)return;
#if BONUS
    jump=jumpSerial!=jseq;jseq=jumpSerial;
    if(demo&&jump){
        replay(1);demo=0;start(BASE);return;
    }
#else
    if(demo&&(newpress&JUMP)){demo=0;start(BASE);return;}
#endif
    if(done){
        if(!exitTime){
#if BONUS
            if(stage==SNOW)memcpy(envdata+1,normalEnv,sizeof(normalEnv));
#endif
            fxReq=0;songReq=SONG_CLEAR;
            endingClock=gameFrame;exitTime=1;
        }
        /* Bank 3 starts with $20 ticks, then waits $a0 after the exit
           ($e0 on Waterfall). Keep servicing the IRQ-driven score. */
        if(exitTime==1&&(byte)(gameFrame-endingClock)<32)return;
        if(exitTime<74){
#if EXTENDED
            leave_stage();
            if(INDOOR&&py>0&&exitTime==73)return;
#endif
            if(++exitTime==74)endingClock=gameFrame;
            return;
        }
        if((byte)(gameFrame-endingClock)<(stage==FALLS?224:160)||
           tracks[0]||tracks[8]||tracks[16]||tracks[24])return;
        exitTime=75;
#if BONUS
        if(stage<SNOW){start(stage+1);return;}
        black();text(54,42,GOLD,"BONUS CLEAR");text(52,60,WHITE,"SNOW FIELD");
#elif EXTENDED
        if(stage<SECOND){start(stage+1);return;}
        black();text(54,42,GOLD,"STAGE 4 CLEAR");text(52,60,WHITE,"BASE 2 CLEAR");
#else
        if(INDOOR){start(FALLS);return;}
        black();text(54,42,GOLD,"STAGE 3 CLEAR");text(46,60,WHITE,"WATERFALL  CLEAR");
#endif
#if BONUS
        finish_card();
        text(46,82,GRAY,"START / BASE 1");
#else
        text(46,82,GRAY,"START / PLAY AGAIN");
#endif
        while(!(pad&START))music();
        demo=weapon=rapid=0;lives=3;points=0;start(BASE);return;
    }
    used=0;
    ticks++;
    if(dying){
        wallValid=0;
        if(!--dying){
            if(!lives){
#if BONUS
                if(stage==SNOW)memcpy(envdata+1,normalEnv,sizeof(normalEnv));
#endif
                black();text(62,50,RED,"GAME OVER");songReq=SONG_OVER;
#if BONUS
                finish_card();
#endif
                wait_frames(160);lives=3;weapon=rapid=0;start(stage);return;
            }
#if BONUS
            if(stage==SNOW){px=room==2?64:20;py=80;}
            else
#endif
            if(stage==FALLS){px=respawnX;py=respawnY;}
            else{px=64;py=105;}
            grounded=1;invuln=90;vy=0;
        }else pose(INDOOR?86:12,px,py-cam);
        return;
    }
    if(delay)delay--;
    if(invuln)invuln--;
    if(protect)protect--;
    if(hit)hit--;
#if !BONUS
    jump=jumpSerial!=jseq;jseq=jumpSerial;
#endif
    if(fireSerial!=fseq){keys|=FIRE;fseq=fireSerial;}
#if BONUS
    if(stage==SNOW){
        if(demo){
            byte i;
            keys=FIRE;jump=0;
            if(room==2){
                keys|=UP;
                if(wait>=10&&px>54)keys|=LEFT;
                if(wait<10&&px<64)keys|=RIGHT;
            }else for(i=0;i<3;i++)if(rounds[i].ttl&&(unsigned)(rounds[i].x-px-12)<4)jump=1;
        }
        snow_step(keys,jump);bullets();return;
    }
#endif
    if(demo){
        keys=INDOOR?base_ai():climb_ai();
        jump=keys&JUMP;
    }
    if(INDOOR)base_step(keys,jump);else waterfall_step(keys,jump);
    bullets();
}

int main(void)
{
    int i;
    volatile byte *handoff=(volatile byte *)0x7cf0;
    if(handoff[0]==254)first_stage();
    if(handoff[0]==255)overlay_boot();
    demo=handoff[0];partner=handoff[1];weapon=handoff[2];rapid=handoff[3];
    lives=handoff[4];points=POS(handoff[6],handoff[7]);
    SYS_SetMode(2);
    for(i=0;i<112;i++)ringTable[i]=16+i;
    romPath=i=features();rowsPath=i&2;shadow=i&4;origin=shadow?128:16;
    sound_enable_all_channels();
    for(i=0;i<64;i++){
        byte *p=(byte *)(0x700+4*i);
        p[0]=p[0]<32?0:63; /* The mixer initializes the other three tables. */
    }
    channel1.wavX=2;channel2.wavX=3;channel3.wavX=1;channel4.wavX=0;
    audio_start();lastMusic=gameFrame;
    start(BASE);
    for(;;){
        music();
        if((byte)(gameFrame-frame)<2)continue;
        elapsed=gameFrame-frame;
        if(elapsed>4)elapsed=4;
        frame=gameFrame;
        run();
        publish();
    }
}
