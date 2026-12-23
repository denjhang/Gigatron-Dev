/* Nokia 128px campaign, SMS PSG. The stock and Compact ROMs share one cartridge. */
#include <gigatron/libc.h>
#include <gigatron/sound.h>
#include <string.h>
#include "assets.h"

#define POS(x,y) makew((y),(x))
#define SHOTS 3
#define FOES 4
#define BULLETS 3
extern volatile __near byte gameFrame, pad, startSerial, fireSerial, toggleSerial;
extern void features(void), audio_start(void), erase(void), map_rows(unsigned);
extern void pose(const byte *,unsigned,unsigned);
extern __near byte shadow, romPath, used, keep, shift;
extern void scroll(unsigned,unsigned,unsigned,unsigned);
static byte roll(void);
static byte fxHold;
unsigned saved[16] __attribute__((org(0xeb00)));
unsigned extent[16] __attribute__((org(0xeae0)));
/* The host clears this page on load. Scores occupy $ec10..$eccd. */
unsigned lastShape[6] __attribute__((org(0xecd0)));
unsigned ringTable[112] __attribute__((org(0xeb20)));

byte phase, top, draws, px, py, lives, power, paused, cleared, hits;
byte lastMusic, level, boss;
extern __near byte songReq,ticks,fxState[4];
extern volatile __near byte pending,irqMask;
extern void stage(void), scene(unsigned,unsigned), refill(unsigned,unsigned,unsigned,unsigned), play_tick(void);
byte grace,turn;
static byte cooldown, sequence, spawn, autoFire, lastStart, lastFire, lastToggle;
static unsigned points;
static byte scrollFrac;
static int shipX,shipY;
/* An overlapping pilot patch may displace a pellet before scrolling. */
byte paired,redraw;
static byte gunPhase;
static byte rng, shotFraction, drawSeed, slots;
static signed char drift[BULLETS];
typedef struct { byte x,y; } Dot;
typedef struct { byte x,y,kind,age,blast,hp,delay; signed char dx; } Enemy;
Dot fire[SHOTS], balls[BULLETS], item;
extern void mend(void),bolts(void);
Enemy foe[FOES];
const byte *ships[] = {0,zako1,zako2,zako3,zako4,zako5_0,zako6,zako7,zako8,zako9_0,hodai_base};
static const byte *arms[]={arm1_0,arm2c,arm8b,arm1_0,arm1_0,arm6a,arm7,arm8a};
static const byte wpSound[]={1,7,8,9,10,11,7,8};
byte weapon,rank,number,pieces,armor[9],title,speed;
static byte roundBase,burst,direction,charge,rx,ry,drip;
typedef struct {byte x,y,age; signed char dx,dy;} Arm;
Arm orb[4];
static const byte *shape;
static unsigned bonus,energy,distance;
static byte scoreHigh;
byte capsule;
byte ground;
static const byte *digits[]={num_1,num_2,num_3,num_4,num_5,num_6,num_7,num_8};
const byte *blast[] = {bom0,bom1,bom2};

byte demo,page;
static byte bossAim;
static byte unlimited,invincible,first,extra;
#define muted (*(volatile byte *)0xed01)
#define SOUND_TEST 14
#define EXIT 6
static void test_tick(void);
static void audio(void)
{
    while(lastMusic!=gameFrame){
        ++lastMusic;
        if(page==SOUND_TEST)test_tick();
        else if(!paused && !muted && page!=EXIT)play_tick();
    }
}

static void publish(void){map_rows(phase);}

static void blank(void)
{
    byte i;
    irqMask=0;fxState[2]=0;
    /* The transition repeats the bottom HUD scanline over the field.
       Erase its glyph pixels before pointing even one row at it. */
    SYS_Fill(0x0f00,0,0x01a0);
    for(i=8;i<120;i++)videoTable[i*2]=15;
    channel1.wavA=channel2.wavA=channel3.wavA=channel4.wavA=127;
}

extern void bank_copy(unsigned,unsigned,unsigned,unsigned);
/* The bank 3 sheet retains the bare Nokia hull. A live weapon sits
   above it until impact, then the same rectangle reveals the socket. */
static void part(byte j,byte live)
{
    const byte *p=targets+18*(boss-1)+j*2;
    byte core=j==0 || (boss==2 && j<3);
    byte w=core?28:14,x=p[0]-w/2,y=p[1]-w/2,n=w;
    unsigned src=live?(core?0xed00:0xf010):0xbc00+y*112+x-24;
    do{
        bank_copy(POS(x,y+16),src,w,192);
        ++y;src+=live?w:112;
    }while(--n);
}

static unsigned seam;
static void background(byte n,byte song)
{
    blank();
    phase=top=used=keep=shift=ground=0;
    memset(saved,0,sizeof saved);
    scene(scenes[n],n);

    SYS_Fill(0x1000,0,0x70a0);
    /* Match the road across the join without stretching its width. */
    seam=n==0?30*112:n==1?15*112:n<4?0:65535u;
    refill(POS(24,127),0xec90,112,seam);
    if(n==7)SYS_Fill(POS(24,48),0,0x3970);
    if(n>=4 && n<7){
        byte j;
        for(j=0;j<pieces;j++)part(j,1);
    }
    publish();
    pending=0;songReq=song;lastMusic=gameFrame;
    if(n!=7 && !muted)irqMask=128;
}

static void print(byte x,byte y,byte color,const char *s)
{
    while(*s) {
        const byte *p=font+3*(*s++-32);
        SYS_VDrawBits(POS(0,color),*p++,(char *)POS(x,y)); ++x;
        SYS_VDrawBits(POS(0,color),*p++,(char *)POS(x,y)); ++x;
        SYS_VDrawBits(POS(0,color),*p,(char *)POS(x,y)); x+=2;
    }
}

#define text(x,c,s) print(x,8,c,s)
static byte validHud,lastLives,lastPower,lastW,lastAuto,shown[5];
static void digit(byte x,byte d)
{
    const byte *p=font+48+d*3;
    SYS_VDrawBits(0x3f00,p[0],(char *)POS(x,8));
    SYS_VDrawBits(0x3f00,p[1],(char *)POS(x+1,8));
    SYS_VDrawBits(0x3f00,p[2],(char *)POS(x+2,8));
}

static void hud(void)
{
    byte i;
    char str[7];
    unsigned v=points;
    byte w=weapon;
    if(title || !lives || cleared || paused)validHud=0;
    if(!validHud)SYS_Fill(0x0800,0,0x08a0);
    if(!lives){text(29,7,"GAME OVER   START TO RETRY");return;}
    if(cleared){text(28,15,demo?(level==3?"ALL CLEAR":"AREA CLEAR"):"AREA CLEAR   START NEXT");return;}
    if(paused){text(58,63,"PAUSED");return;}
    if(!validHud){
        /* Six blocks with ten blank columns between adjacent readouts. */
        text(7,60,demo?"AI":"1P");text(36,63,"0");text(49,15,"LIFE");
        text(80,60,"PWR");text(107,60,"W");text(139,60,boss?"BOSS":level==3?"EX":"ST");
        if(!boss && level<3)digit(150,level+1);
    }
    str[0]=scoreHigh;
    for(i=5;i>1;){str[--i]=v%10;v/=10;}
    for(i=0;i<5;i++)if(!validHud || str[i]!=shown[i])digit(16+4*i,shown[i]=str[i]);
    if(!validHud || lastLives!=lives)digit(67,lastLives=lives);
    if(!validHud || lastPower!=power)digit(94,lastPower=power);
    if(!validHud || lastW!=w)digit(113,lastW=w);
    if(!validHud || lastAuto!=autoFire)text(126,15,autoFire?"A":"M");
    validHud=1;lastAuto=autoFire;
}

static void reset_objects(void)
{
    memset(foe,0,sizeof foe);memset(fire,0,sizeof fire);memset(balls,0,sizeof balls);
    memset(orb,0,sizeof orb);
    gunPhase=paired=turn=validHud=distance=capsule=item.y=burst=charge=0;slots=1;
    px=72;py=93;shipX=288;shipY=372;
    fxHold=cooldown=sequence=paused=cleared=scrollFrac=shotFraction=0;
    grace=20;spawn=30;speed=level==3?6:3;
    lastStart=startSerial;lastFire=fireSerial;lastToggle=toggleSerial;
}

static void start(void)
{
    reset_objects();
    boss=0;roundBase=(level==3?roll()%3:level)<<6;
    background(level,level==3?6:level+2);
    hud();
}

static void restart(void)
{
    hits=scoreHigh=points=title=0;
    level=demo?0:extra?3:first;
    lives=3;power=0;rank=weapon=autoFire=1;
    energy=800;bonus=10000;rng=41;drawSeed=gameFrame;
    start();
}

/* All deltas fit a signed word. Avoid a call and four signed branches. */
#define near_axis(d,r) ((unsigned)((d)+(r)-1)<2*(r)-1)
#define close_to(x,y,r) (near_axis(x,r) && near_axis(y,r))

static void award(unsigned amount)
{
    points+=amount;
    if(points>=10000){
        points-=10000;
        scoreHigh=(scoreHigh+1)%10;
    }
    if(bonus<=amount){
        if(lives<9)++lives;
        bonus+=30000;
    }
    bonus-=amount;
    hud();
}

static void hurt(void)
{
    if(grace || !lives || (!demo && invincible))return;
    if(!demo && !*(byte *)0xed02)++*(volatile byte *)0xec01;
    grace=45;pending=5;fxHold=18;
    if(demo || !unlimited)--lives;
    power=0;rank=weapon=1;energy=800;memset(orb,0,sizeof orb);
    /* Attract mode continues in place after losing the last life.
       Damage, weapon loss and the recovery timer still apply. */
    if(!lives){if(demo)lives=3;else songReq=7;}
    hud();
}

static byte roll(void)
{
    rng=rng*73+41;
    return rng;
}

static void shoot(byte x,byte y,signed char dx)
{
    byte i;
    for(i=0;i<BULLETS;i++)if(!balls[i].y){
        balls[i].x=x;balls[i].y=y;drift[i]=dx;
        return;
    }
}

static void attack(byte x,byte y,byte spread)
{
    shoot(x,y,spread?0:px>x+6?2:x>px+18?-2:0);
    if(spread){shoot(x,y,-2);shoot(x,y,2);}
}

/* The numbered capsule and the released pickup have the same digit.
   Their centre spans are writable GT RAM and use the portable blitter. */
static void label_item(void)
{
    byte i;
    const byte *p=digits[number-1];
    for(i=0;i<7;++i,p+=7){
        memcpy((byte *)pow_1+pow_1Rows[i],p,7);
        memcpy((byte *)shot1a+shot1aRows[i],p,7);
    }
}

/* At 20 Hz the phone advances 0.65 times the 16.16 source velocity.
   y=0 marks a free projectile. Paid rounds are debited on retirement. */
static void remove_arm(Arm *a)
{
    a->y=0;
    if((weapon!=1 || rank!=1) && !--energy){
        weapon=rank=1;energy=800;
        memset(orb,0,sizeof orb);memset(fire,0,sizeof fire);hud();
    }
}

static byte arm_hit(byte x,byte y,byte radius)
{
    byte i;
    Arm *a=orb;
    for(i=0;i<slots;++i,++a)if(a->y){
        if(!near_axis(a->x-x,radius+rx))continue;
        if(!near_axis(a->y-y,radius+ry))continue;
        if(weapon==1 || weapon==5 || weapon==6)remove_arm(a);
        return 1;
    }
    return 0;
}

static void home_in(Arm *a)
{
    byte i;
    int x,y,best=32767,d;
    for(i=0;i<FOES;++i)if(foe[i].age && !foe[i].blast){
        x=foe[i].x-a->x;y=foe[i].y-a->y;d=x*x+y*y;
        if(d>=best)continue;
        best=d;
        if(x<0)x=-x;if(y<0)y=-y;
        a->dx=x*2<y?0:x>2*y?5:4;
        a->dy=y*2<x?0:y>2*x?5:4;
        if(foe[i].x<a->x)a->dx=-a->dx;
        if(foe[i].y<a->y)a->dy=-a->dy;
    }
    if(best==32767 && boss)a->dy=-5;
}

static void secondary(byte step)
{
    static const signed char wave[]={0,7,13,18,24,26,28,28,25,23,18,12,5,-2,-8,-15,-20,-24,-27,-28,-27,-25,-22,-17,-10,-4};
    static const signed char vertical[]={28,27,25,21,16,10,3,-4,-10,-17,-22,-25,-27,-28,-27,-24,-20,-15,-8,-2,5,12,18,23,26,28};
    byte i;
    Arm *a=orb;
    for(i=0;i<slots;++i,++a)if(a->y){
        int x=a->x,y=a->y;
        byte age=a->age++;
        switch(weapon){
        case 1:
            x+=a->dx;y+=a->dy;
            if(step==10){
                if(a->dx)x+=a->dx>0?1:-1;
                if(a->dy)y+=a->dy>0?1:-1;
            }
            break;
        case 2:
            if(charge){if(age>=8){remove_arm(a);continue;}x=px;y=py-14;}
            else y-=7;
            break;
        case 3:y-=step;break;
        case 4:
            if(age>=26){remove_arm(a);continue;}
            x=px+wave[age];y=py+vertical[age];break;
        case 5:
            x+=a->dx;y+=a->dy;home_in(a);break;
        case 6:x+=a->dx;y-=step;break;
        case 7:
            if(age>=2){remove_arm(a);continue;}
            x=px;y=py-28*(i+1);break;
        default:
            x=(byte)a->dx+wave[age*2];
            if(age==12)a->age=0;
            y-=5;
        }
        if(weapon==4){
            if(x<0)x=0;if(x>144)x=144;
            if(y<1)y=1;if(y>93)y=93;
        }
        if((unsigned)x>144 || y<1 || y>93)remove_arm(a);
        else{a->x=x;a->y=y;}
    }
}

static void new_arm(byte keys)
{
    byte i,n=1,total=1;
    Arm *a=orb;
    int x=px,y=py;
    signed char dx=keys&buttonLeft?-1:keys&buttonRight?1:0;
    switch(weapon){
    case 1:if(rank>=3)n=2;break;
    case 3:if(rank>=2)n=2;break;
    case 4:case 6:total=4;break;
    case 7:n=rank>3?3:rank;break;
    }
    while(a->y){if(!--total)return;++a;}
    if(n>1 && (orb[1].y || orb[2].y))return;
    slots=weapon==4 || weapon==6?4:n;
    shape=arms[weapon-1];
    rx=ry=rank==1?6:8;
    switch(weapon){
    case 1:case 4:if(rank>1)shape=arm1_1;break;
    case 2:
        if(++charge==5)charge=0;
        if(charge){shape=charge&1?arm1_0:arm1_1;rx=ry=8;}
        else{shape=rank==1?arm2c:arm2d;rx=7;ry=rank==1?14:21;y-=rank==1?28:42;}
        break;
    case 3:rx=3;ry=28;y-=n==1?28:10;break;
    case 5:rx=ry=14;break;
    case 6:
        if(rank>1)shape=arm6b;
        rx=rank==1?7:15;ry=rank==1?7:8;break;
    case 7:rx=ry=16;break;
    case 8:
        if(rank>1)shape=rank==2?arm8b:arm8c;
        rx=rank<3?3:11;ry=rank==1?14:rank==2?28:35;
        y-=ry+14;
    }
    if(y<=0)return;
    for(i=0;i<n;++i,++a){
        a->age=0;a->x=x;a->y=y;a->dx=a->dy=0;
        if(weapon==1){
            a->dx=dx*9;
            a->dy=keys&buttonUp?-9:keys&buttonDown?9:dx?0:-9;
            if(n==2){if(dx)a->y+=i?12:-12;else a->x+=i?12:-12;}
        }else if(weapon==3 && n==2)a->x+=i?6:-6;
        else if(weapon==6)a->dx=dx*5;
        else if(weapon==8)a->dx=x;
    }
    if(weapon>1 && !fxHold)pending=wpSound[weapon-1];
}

static void launch(byte keys,byte step)
{
    byte i;
    if(lastToggle!=toggleSerial){lastToggle=toggleSerial;autoFire^=1;hud();}
    if(cooldown)--cooldown;
    if(!cooldown && (autoFire || fireSerial!=lastFire)){
        for(i=0;i<SHOTS;i++)if(!fire[i].y){
            fire[i].x=px+6;fire[i].y=py>step?py+1-step:1;
            cooldown=autoFire?4:0;
            if(!pending && !fxHold)pending=power>=8?3:power>=4?2:1;
            if(weapon==1 && rank==1 && power<4 && slots==1 && !(keys&7)){
                if(!orb[0].y && py>step){
                    paired=i+1;slots=1;rx=ry=6;shape=arm1_0;
                    orb[0].x=px;orb[0].y=py;
                    orb[0].dx=orb[0].age=0;orb[0].dy=-9;
                }
            }else new_arm(keys);
            break;
        }
    }
    lastFire=fireSerial;
}

extern int hit_shot(unsigned,unsigned);
static byte hit(byte x,byte y)
{
    byte damage=hit_shot(x,y);
    return damage+arm_hit(x,y,8);
}

static void encounter(byte which)
{
    byte j;
    reset_objects();
    boss=which;
    pieces=11-2*boss;
    for(j=0;j<pieces;j++)armor[j]=(j==0 || (boss==2 && j<3))?30:8;
    background(boss+3,level==3 || boss==3?9:boss==2?8:5);
    hud();
}

static byte blastSlot;
static void detonate(byte x,byte y)
{
    Enemy *e=foe+(blastSlot++&3);
    e->x=x;e->y=y;e->age=e->blast=1;
    pending=4;fxHold=5;
}

static void fight(void)
{
    byte j,damage,remaining=0;
    const byte *p=targets+(boss-1)*18;
    for(j=0;j<FOES;j++)if(foe[j].age && ++foe[j].blast>5)foe[j].age=0;
    for(j=0;j<pieces;j++,p+=2)if(armor[j]){
        byte x=p[0]-8,y=p[1]-8;
        /* Track a surviving part for the next demo input. */
        bossAim=x;
        damage=hit(x,y);
        if(damage){
            if(damage>=armor[j]){
                armor[j]=0;
                used=32;keep=0;erase();
                part(j,0);
                detonate(x,y);
                award(300);continue;
            }
            armor[j]-=damage;pending=12;
        }
        ++remaining;
        if(close_to(px-x,py-y,10))hurt();
    }
    if(!remaining){
        /* The body keeps exploding after its last gun is gone. */
        if(++burst<=14){
            if(burst<=9 && !(burst&1)){
                p=targets+18*(boss-1)+2*(roll()%pieces);
                detonate(p[0]-8,p[1]-8);
            }
            return;
        }
        cleared=1;award(1000);songReq=10;return;
    }
    if(!--spawn){
        do{j=roll()%pieces;}while(!armor[j]);
        p=targets+18*(boss-1)+j*2;
        attack(p[0]-2,p[1]+6,j==0);spawn=9;
    }
}

/* Nokia c.c(f): actor types 11..20. The last entry is the gun, not its base. */
static const byte strength[]={0,1,1,2,2,2,100,4,1,4,5};
static const unsigned reward[]={0,100,50,200,200,200,500,200,100,100,300};
/* The phone uses p(v)=v*65/100. Keep the fractional part after 7/8 scaling.
   Type 11 captures the scroll velocity at launch, even across a speed event. */
static const byte dive[]={27,46,64,82,100,118,137,155,173,191,209,228,246};
static const byte reload[]={12,13,15,16,18,19,21,23};
static void wave(Enemy *e)
{
    byte k;
    if(burst){--burst;k=2;}
    else {
        k=waves[roundBase+sequence];
        if(k>=12 && k<=14)return;
        ++sequence;
        if(k==17){if(speed<12)++speed;return;}
        if(k==18){if(speed>2)--speed;return;}
        if(sequence==33 || sequence==34)if(speed<6)++speed;
        if(k==2)burst=2;
    }
    e->kind=k;e->age=1;e->y=e->blast=0;e->dx=0;
    e->x=roll()%145;
    e->delay=reload[roll()>>5];e->hp=strength[k];
    if(k==1){e->dx=dive[speed];e->age=48;}
    if(k==6 || k==10){
        e->x=6+e->x%133;e->y=6;
    }else if(k==2){
        if(burst==2)direction=roll()&1;
        /* At the first fully visible row the three ships have travelled
           27, 36 and 45 pixels diagonally. Their start timers differ by
           q(8)=12 ticks plus the 10 source pixels of vertical separation. */
        e->x=37-9*burst;
        if(direction)e->x=150-e->x;
        e->dx=direction?-1:1;e->y=5;e->delay=8;e->age=41;
    }else if(k==4){
        e->x=roll()&1?144:0;e->dx=e->x?-1:1;e->y=31;
        e->delay=20+(roll()&3);
    }
    spawn=burst?20:k==2?1:30-level+roll()%12;
}

static void enemies(void)
{
    byte i,k,damage,active=0;
    Enemy *e;
    if(spawn)--spawn;
    for(i=0,e=foe;i<FOES;i++,e++){
        if(!e->age){
            if(spawn || (sequence>=63 && !burst))continue;
            wave(e);
            if(!e->age)continue;
        }
        ++active;
        if(e->blast){if(++e->blast>5)e->age=0;continue;}
        k=e->kind;
        if(k!=1)++e->age;
        switch(k){
        case 1:{
            unsigned delta=(byte)e->dx+(e->age&31);
            e->y+=delta>>5;
            e->age=32|(delta&31);
            break;
        }
        case 2:{
            /* 2 * .65 * 7/8 = 1 + 11/80. One unit was added above. */
            byte step=1;
            e->age+=10;
            if(e->age>80){e->age-=80;++step;}
            e->y+=step;
            e->x+=e->dx<0?-step:step;
            break;
        }
        case 3:case 5:case 9:
            if(e->age<17)e->y+=3;
            else if(e->age>26)e->y-=2;
            if(k==5)e->x+=px>e->x?1:-1;
            break;
        case 4:
            /* 3 horizontally and 1/2 vertically before p() and scaling. */
            {
                static const byte stride[]={2,2,1,2,2,1,2};
                byte step;
                if(e->age==8)e->age=1;
                step=stride[e->age-1];
                if(e->dx>0){
                    e->x+=step;
                    if(e->x>=144){e->x=144;e->dx=-1;}
                }else if(e->x<=step){e->x=0;e->dx=1;}
                else e->x-=step;
                if(e->age==1 || e->age==4)++e->y;
            }
            break;
        case 6:case 10: e->y+=2;break;
        case 7:++e->y;break;
        default:e->y+=2;break;
        }
        if(e->x>144 || e->y>((k==2 || k==6 || k==10)?85:90)){e->age=0;continue;}
        if(!--e->delay){
            if(k!=8 && e->y<=85)attack(e->x+6,e->y+15,k==7);
            e->delay=k==2?16:k==4?27+(roll()&3):reload[roll()>>5];
        }
        damage=hit(e->x,e->y);
        if(damage){
            if(e->hp>damage)e->hp-=damage;
            else{
                pending=4;fxHold=5;e->blast=1;++hits;
                if(!item.y && (k==4 || k==8)){
                    item.x=e->x;item.y=e->y;
                    number=k==8?1+(roll()&7):0;capsule=0;drip=0;
                    if(number)label_item();
                }
                award(reward[k]+(level==3?0:20*level));
            }
        }
        if(!e->blast && close_to(px-e->x,py-e->y,7)){e->blast=1;hurt();}
    }
    if(!active && !burst && sequence==63 && lives)encounter(level==3?1+roll()%3:level+1);
}

extern void fly_shots(unsigned);
static void update(byte keys)
{
    byte i,j;
    if(grace)--grace;
    if(fxHold)--fxHold;
    /* Nokia p(5 << 16) = 3.25 source pixels -> 2.84375 GT pixels per 50 ms. */
    i=shotFraction<2?12:11;
    /* Coordinates are the upper left of a 16px save box, centre +8. */
    turn=keys&3;
    if(turn){
        if(keys&buttonLeft)shipX-=i;
        if(keys&buttonRight)shipX+=i;
        if(shipX<0)shipX=0;
        if(shipX>576)shipX=576;
        px=(shipX+2)>>2;
    }
    if(keys&12){
        if(keys&buttonUp)shipY-=i;
        if(keys&buttonDown)shipY+=i;
        if(shipY<0)shipY=0;
        if(shipY>372)shipY=372;
        py=(shipY+2)>>2;
    }
    shotFraction+=2;if(shotFraction>=5)shotFraction-=5;
    /* p(16) * 7/8 = 9.1 pixels at 20 Hz. */
    i=9;if(++gunPhase==10){gunPhase=0;i=10;}
    fly_shots(i);
    launch(keys,i);
    if(paired){
        /* A paired shot can split on impact. Preserve its remaining half
           until the next collision, including on the last visible row. */
        if(orb[0].y>i)orb[0].y-=i;
        else{orb[0].y=0;paired=0;}
    }else secondary(i);
    for(j=0;j<BULLETS;j++)if(balls[j].y){
        Dot *b=balls+j;
        b->y+=4;b->x+=drift[j];
        if(b->x>155 || b->y>103 ||
           arm_hit(b->x-6,b->y-6,3))b->y=0;
        else if(close_to(b->x-px-6,b->y-py-6,3)){b->y=0;hurt();}
    }
    if(item.y){
        if(capsule){
            if(hit(item.x,item.y)){capsule=0;pending=4;drip=1;}
        }else{
            if(drip){
                if(shotFraction!=2 && shotFraction!=4)--item.y;
            }else item.y+=2;
            if(close_to(item.x-px,item.y-py,11)){
                if(!number){if(power<9)++power;award(1000);}
                else{
                    if(weapon==number)++rank;else rank=1;
                    if(saved[7] || saved[8]){used=32;keep=12;erase();}
                    weapon=number;
                    if(number!=2)charge=0;
                    memset(orb,0,sizeof orb);memset(fire,0,sizeof fire);
                    energy=800;hud();
                }
                item.y=0;grace=61;pending=6;
            }else if(item.y>93)item.y=0;
        }
    }
    if(boss)fight();else enemies();
}

extern void behind(void),rivals(void),lift(void);
extern void absent(void),ready(unsigned,unsigned);
extern void pilot(void);
/* Oversized weapons keep the same centre as their collision box. */
static void draw_arm(Arm *a)
{
    int w=shape[0],h=shape[1],x=a->x+8-(w>>1),y=a->y+8-(h>>1);
    /* Leave room for one lateral pilot step before the next stamp.
       The initial visual offset never changes the projectile's hit box. */
    if(shape==arm1_0 && a->dx && a->age<=1)x+=a->dx<0?-6:6;
    if(x<0)x=0;else if(x+w>160)x=160-w;
    if(y<0)y=0;else if(y+h>107)y=107-h;
    pose(shape,x,y);
}
static byte deadline,submitted;
#define BEAM_Y (*(volatile __near byte *)9)
static const unsigned scrollStep[]={0,34,68,102,137,171,205,239,273,307,341,375,410};
static void render(void)
{
    byte j;
    /* Upper poses have to be ready ahead of the next scan. Lower poses
       can be replaced just after the new rows arrive. */
    byte early=py<53;
    used=0;
    if(!boss){
        byte n=0;
        /* Apply one Nokia displacement per simulation step to the camera too. */
        unsigned fraction=scrollFrac+scrollStep[speed];
        if(fraction>=180){n=3;scrollFrac=fraction>=240?59:fraction-180;}
        else if(fraction>=120){n=2;scrollFrac=fraction-120;}
        else if(fraction>=60){n=1;scrollFrac=fraction-60;}
        else scrollFrac=fraction;

        while((signed char)(gameFrame-deadline)<-1)audio();
        if(n){
            if(capsule){
                item.y+=n;
                if(item.y>93){capsule=item.y=0;redraw=1;}
            }
            distance+=n;
            if(distance>=238){
                distance-=238;
                if(!item.y){
                    redraw=1;item.y=3;item.x=roll()%145;
                    number=1+(((roll()>>3)^drawSeed)&7);capsule=1;label_item();
                }
            }
            phase=phase<n?phase+112-n:phase-n;
            top=top<n?top+119-n:top-n;
            shift=phase;
            ready(px+1,py+1);
            if(early){
                behind();
                /* At mid-screen the split save and paint can miss the row
                   switch. Restore now and save the new pose after scrolling. */
                if(py<34)pilot();
                else{lift();early=0;}
            }
            /* Spend spare visible time on the current PSG tick. */
            else if(lastMusic!=gameFrame && !muted && (BEAM_Y<153 || (BEAM_Y&1))){
                ++lastMusic;play_tick();
            }
            scroll(POS(24,16+phase),0xbc00+112*top,n,seam);
        }else{
            ready(px+1,py+1);
            if(early){behind();pilot();}
            while((signed char)(gameFrame-deadline)<0)audio();
        }
    }else {
        while((signed char)(gameFrame-deadline)<-1)audio();
        ready(px+1,py+1);
        if(early)behind();
        else while((signed char)(gameFrame-deadline)<0)audio();
    }
    if(boss && early){
        pilot();
        while((signed char)(gameFrame-deadline)<0)audio();
    }
    submitted=gameFrame;
    if(!early){
        pilot();
    }
    if(redraw==2){mend();redraw=1;}
    if(capsule && ground && saved[1])used=4;
    else if(item.y)pose(capsule?shot1a:number?pow_1:pow_c,item.x+(capsule?1:4),item.y+1);
    else absent();
    ground=capsule;
    rivals();
    if(redraw==2){mend();used=12;}
    if(paired && (!orb[0].y || !fire[paired-1].y || power>=4))paired=0;
    if(paired){
        byte y=orb[0].y+1;
        const byte *p=py-orb[0].y<=19?muzzle:forward;
        if(p==muzzle && y>=4 && py-y<10)y-=4;
        else if(p==muzzle && py==93)y+=2;
        pose(p,orb[0].x+3,y);
    }else for(j=0;j<slots;++j){
        if(orb[j].y){
            if(j==1)patches[7]=weapon==3?0x10f4:0x48a0;
            draw_arm(orb+j);
        }
        else if(saved[6+j])absent();
        else used+=2;
    }
    if(slots==1 && !(saved[7]|saved[8]|saved[9]))used=20;
    else while(used<20)absent();
    bolts();
    ++draws;
}

#include "menu.h"

int main(void)
{
    byte i,frame,elapsed,late;
    signed char credit;
    SYS_SetMode(2);
    sound_enable_all_channels();
    for(i=0;i<64;i++){
        byte *wave=(byte *)(0x700+4*i);
        wave[0]=wave[0]>=32?63:0;wave[2]=i<32?63:0;
        wave[1]=i<32?2*i:126-2*i;
    }
    channel1.wavX=2;channel2.wavX=2;channel3.wavX=2;channel4.wavX=0;
    channel1.wavA=channel2.wavA=channel3.wavA=channel4.wavA=127;
    for(i=0;i<112;i++)ringTable[i]=16+i;
    features();shadow=romPath&4;
    blank();stage();
    for(i=0;i<80;++i){
        bank_copy(0x1000,0xd780+128*i,128,192);
        bank_copy(0xc800+128*i,0x1000,128,128);
    }
    test_archive(1);
    audio_start();
    reset_scores();volume();home();
    credit=late=0;frame=gameFrame;
    for(;;){
        audio();
        if(page){
            menu_tick();
            if(page)continue;
            credit=late=0;frame=gameFrame;
        }
        /* Hold each clear screen for the jingle, then use the same
           stage entry as START. Only EX returns to the title. */
        if(demo){
            if(edges || pad){home();continue;}
            if(!cleared)menuTime=gameFrame;
            else if((byte)(gameFrame-menuTime)<120)continue;
            else if(level==3){home();continue;}
        }
        if(demo?cleared:lastStart!=startSerial){
            lastStart=startSerial;
            if(!lives){
                if(slot<10 && !unlocked)name_key(buttonA);
                begin(0);
            }
            else if(cleared){if(level<3)++level;start();}
            else {pause_game();continue;}
            credit=late=0;frame=gameFrame;
        }
        if(!lives || cleared){
            if(lastToggle!=toggleSerial)home();
            else if(!lives && lastFire!=fireSerial){
                home();
                if(slot<10 && !unlocked)open_page(NAME,0);
            }
            continue;
        }
        /* Charge missed retraces against the next stock 12:5 period.
           Every submitted frame includes a full game update. */
        elapsed=2;
        if(!shadow){
            credit+=2-5*late;
            if(credit<-40)credit=-40;
            if(credit>=5){credit-=5;++elapsed;}
        }
        deadline=frame+elapsed;
        redraw=1;
        update(demo?steer():pad);
        render();
        if(!lives && !demo)finish();
        late=submitted-deadline;
        if(late>2)late=0;
        frame=submitted;
    }
}
