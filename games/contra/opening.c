/* Contra US, GT opening and simplified Jungle field test.
   One controller. P2 never reads or modifies the hardware input. */
#include <gigatron/sys.h>
#include <gigatron/libc.h>
#include "opening.h"
#include <gigatron/sound.h>
extern void audio_start(void);
extern void play_tick(void);
byte waveCache[2]={255,255};
unsigned toneCache[4]={65535,65535,65535,65535};
unsigned resume[4];
unsigned fxTracks[16];
extern volatile __near byte gameFrame,fireSerial,pad;
volatile byte songReq,fxReq,muted;
extern void edge(unsigned,unsigned,unsigned);
extern void slide(unsigned,unsigned,unsigned,unsigned);
extern void bullet_put(void);
extern void bullet_restore(void);
extern void clip_shots(unsigned,unsigned);
extern void compose(unsigned,unsigned,unsigned,unsigned,unsigned,unsigned,unsigned,unsigned);

extern void rect_copy(unsigned dst, unsigned src, unsigned wh);
extern void rect_fill(unsigned dst, unsigned ink, unsigned wh);
extern void present(unsigned,unsigned,unsigned);
extern void paint(unsigned dst, unsigned src);
extern void load_art(void);
extern void show_art(void);

#define AT(x,y) makew((y)+8,(x))
#define WH(w,h) makew((h),(w))
#define WHITE 63
#define GOLD 47
#define AQUA 60
#define RED 7
#define OK (buttonStart | buttonA)
#define TITLE 1
#define CARD 3
#define FIELD 4
#define PAUSE 5
#define OVER 6
#define END 7

byte state, lives, kills, mateShots;
extern __near byte partner,room,ticks,heroX,heroY,heroPose,mateX,mateY,matePose;
extern __near byte enemyX,enemyY,enemyHP,scrolled,halfX,footing;
static byte previous, frame, clock0, busy, invuln, stroll, roll, left, jumpLeft, inAir;
static int speed, rise;
extern __near unsigned camera;
static unsigned scratch;
#define WORLD 1664
/* The right 48 bytes on each atlas page hold saved sprite backgrounds. */
static const unsigned under[]={0xe0e0,0xd8e0,0xc8f0,0xc8e0,0xdfd0,0xc8d0,0xd8f0,0xe8f0};
static int oldX[8];
static byte oldY[8],oldW[8],oldH[8];
#define SHOTS 6
#define MATE 4
#define FOE 5
extern unsigned shots[SHOTS],velocity[SHOTS];
byte candidates[SHOTS],fired,dying;
extern int advance(unsigned,unsigned,unsigned);
static byte jumpY;
extern unsigned shotAddr[SHOTS];
unsigned shotSave[SHOTS*2];
unsigned mateDest,mateSize;
extern byte bridge,broken,gateHP,tunnelStep;
static byte oldPose[8],seenFire,pending,deathFrame,water;
static byte recoil, flash, patrol, finish;
static byte aiLeft, aiStep, aiTimer;

extern __near byte lastMusic;
static void audio(void)
{
    while(lastMusic!=gameFrame){
        lastMusic++;
        play_tick();
    }
}

static void label_at(int x, int y, byte col, const char *s)
{
    unsigned dst=AT(x,y);
    const byte *p;
    while (*s) {
        p=font+(*s++ - 32)*3;
        SYS_VDrawBits(makew(col,0),*p++,(char *)dst++);
        SYS_VDrawBits(makew(col,0),*p++,(char *)dst++);
        SYS_VDrawBits(makew(col,0),*p,(char *)dst++);
        dst++;
    }
}

static void centre(int y, byte col, const char *s)
{
    int n=0;
    while (s[n]) n++;
    label_at(80-2*n,y,col,s);
}

static void blank(void)
{
    busy=1;
    videoTable[1]=videoTable[17]=0;
    camera=0;
    rect_fill(0x0800,0,0x78a0);
}

static void show(byte scene)
{
    clock0=0;
    previous=pad;
    frame=gameFrame;audio();
    state=scene;
    busy=0;
}

static void select_line(void)
{
    rect_fill(AT(34,77),0,WH(9,14));
    paint(AT(34,partner?85:77),pics[112]);
}

static void title(void)
{
    int n,y;
    blank();
    rect_fill(0x08a0,0,0x7860);
    for(y=1;y<120;y++)videoTable[y*2]=8;
    show_art();lastMusic=gameFrame;
    songReq=SONG_TITLE;
    videoTable[1]=144;
    for(y=1;y<120;y++)videoTable[y*2]=8+y;
    frame=gameFrame;audio();
    for(n=0;n<224;n++){
        while(frame==gameFrame){}
        frame=gameFrame;audio();
        if((pad)&OK)break;
        if(n&1)videoTable[1]++;
    }
    videoTable[1]=0;
    select_line();
    show(TITLE);
}

static void card(void)
{
    blank();
    label_at(24,16,WHITE,"1P   000000");
    if(partner)label_at(88,16,WHITE,"2P   000000");
    label_at(24,24,WHITE,"REST 02");
    if(partner)label_at(88,24,WHITE,"REST 02");
    label_at(56,36,WHITE,"HI   020000");
    label_at(64,64,WHITE,"STAGE  1");
    label_at(64,72,WHITE,"JUNGLE");
    show(CARD);
}

static void hud(void)
{
    int i;
    rect_fill(0x0800,0,0x08a0);
    for(i=1;i<lives;i++){
        paint(AT(18+i*6,0),pics[113]);
        if(partner)paint(AT(82+i*6,0),pics[114]);
    }
}

static byte ground(int x)
{
    int col=(camera+x-16)>>3;
    if(col>=200&&tunnelStep)return 96;
    return land[col];
}

/* World coordinates share a 256-byte ring with the display. Only the
   framebuffer wraps. The tile atlas and composition patch never wrap. */
static unsigned quadrant(int x,int y)
{
    int tile=rooms[(x>>4)*7+(y>>4)];
    return shapes[tile*4+((y&8)>>2)+((x&8)>>3)];
}

extern void rebuild(int,int,int,int,unsigned);

static byte dirtyActors;
/* A terrain or effects patch can reach the player well before the new
   pose is ready. Retain the overlapping rectangle until P1 commits. */
static void protect(int l,int t,int r,int b)
{
    int x=oldX[5],y=oldY[5],end=x+oldW[5],bottom=y+oldH[5];
    if(!oldW[5]||x>=r||end<=l||y>=b||bottom<=t)return;
    if(x<l)x=l;
    if(y<t)y=t;
    if(end>r)end=r;
    if(bottom>b)bottom=b;
    rect_copy(scratch+makew(y-t,x-l),AT((byte)(16+x),y),WH(end-x,bottom-y));
    dirtyActors=1;
}

static void commit(int x,int y,int w,int h)
{
    int skip=(int)camera-x;
    if(skip<0)skip=0;
    if(x+w>camera+128)w=camera+128-x;
    if(w>skip)rect_copy(AT((byte)(16+x+skip),y),scratch+skip,WH(w-skip,h));
}

static void clear_slot(int k)
{
    if(!oldW[k])return;
    clip_shots(16+oldX[k],oldW[k]);
    rect_copy(scratch,under[k],WH(oldW[k],oldH[k]));
    if(k!=5)protect(oldX[k],oldY[k],oldX[k]+oldW[k],oldY[k]+oldH[k]);
    commit(oldX[k],oldY[k],oldW[k],oldH[k]);
    oldW[k]=0;
}

/* Paint over a fresh patch of terrain, then publish old and new bounds
   together. P1 remains on screen throughout the expensive masked draw. */
static void actor(int id,int x,int foot,int k)
{
    int w=widths[id],h=heights[id],y=foot-h;
    int l,t,r,b,i;
    unsigned pos,retire=0,retireSize;
    x+=camera-16-(w>>1);
    l=x;t=y;r=x+w;b=foot;
    if(oldW[k]){
        if(oldX[k]==x && oldY[k]==y && oldPose[k]==id && !dirtyActors && !(k==5&&scrolled))return;
        if(oldX[k]<l)l=oldX[k];
        if(oldY[k]<t)t=oldY[k];
        if(oldX[k]+oldW[k]>r)r=oldX[k]+oldW[k];
        if(oldY[k]+oldH[k]>b)b=oldY[k]+oldH[k];
        if(r-l>32 || b-t>32){
            if(k==5 && (oldY[k]>=foot || oldY[k]+oldH[k]<=y)){
                /* Emerging from deep water can move more than 32 rows.
                   Keep the swimming pose visible until the landing. */
                clip_shots(16+oldX[k],oldW[k]);
                retire=AT((byte)(16+oldX[k]),oldY[k]);
                retireSize=WH(oldW[k],oldH[k]);
                rect_copy(scratch+0x4000,under[k],retireSize);
                oldW[k]=0;
            }else clear_slot(k);
            l=x;t=y;r=x+w;b=foot;
        }
    }
    /* Isolated actors can reuse the framebuffer plus the previous
       underlay. Rebuild from tiles when crossing another actor. */
    for(i=0;i<8;i++){
        if(i!=k && oldW[i] && oldX[i]<r && oldX[i]+oldW[i]>l &&
           oldY[i]<b && oldY[i]+oldH[i]>t)break;
    }
    clip_shots(16+l,r-l);
    pos=scratch+makew(y-t,x-l);
    if(i==8 && !dirtyActors && oldW[k] && l>=camera && r<=camera+128){
        compose(scratch,AT((byte)(16+l),t),WH(r-l,b-t),
                scratch+makew(oldY[k]-t,oldX[k]-l),pos,under[k],WH(oldW[k],oldH[k]),WH(w,h));
    }else{
        if(i!=8)dirtyActors=1;
        rebuild(l,t-8,r-l,b-t,scratch);
        rect_copy(under[k],pos,WH(w,h));
    }
    oldPose[k]=id;
    paint(pos,pics[id]);
    if(k!=5 && i!=8 && !(k==4 && scrolled))protect(l,t,r,b);
    if(k==5 && scrolled){
        /* Commit P1 in the same scan interval as the ring offset. */
        edge(AT((byte)(16+l),t),scratch,WH(r-l,b-t));
        scrolled=0;
    }else if(k==4 && scrolled && l>=camera && r<=camera+128){
        mateDest=AT((byte)(16+l),t);mateSize=WH(r-l,b-t);
    }else if(k==5 && l>=camera && r<=camera+128){
        present(AT((byte)(16+l),t),scratch,WH(r-l,b-t));
    }else commit(l,t,r-l,b-t);
    if(retire)rect_copy(retire,scratch+0x4000,retireSize);
    oldX[k]=x;oldY[k]=y;oldW[k]=w;oldH[k]=h;
}

#include "stage.h"

static void draw(void)
{
    scratch=AT((byte)(camera+191)&224,8);
    static const byte drops[]={128,129,126,124,125,127};
    if(clouds)draw_clouds();
    if(blast)actor(blast>4?108:blast>2?120:107,cloudX,cloudY+6,0);
    else if(oldW[0])clear_slot(0);
    if(dropX)actor(dropFly?109:drops[dropType],dropX,dropY+4,1);
    else if(oldW[1])clear_slot(1);
    if(enemyHP){
        if(enemyKind==5 || !oldW[3] || dirtyActors || oldY[3]+oldH[3]!=enemyY)
            actor(enemyKind==5?104+((patrol>>3)&1):enemyKind==6?106:131,enemyX,enemyY,3);
    }
    else if(flash){
        actor(flash>=9?121:flash>=6?122:flash>=3?123:108,enemyX,enemyY,3);
    }else if(oldW[3])clear_slot(3);
    audio();
    if(partner && (scrolled||dirtyActors||mateX!=58||!oldW[4]||oldPose[4]!=matePose||
       oldY[4]+oldH[4]!=mateY||oldX[4]+(oldW[4]>>1)!=camera+42)){
        if(scrolled)scratch+=0x2000;
        if(scrolled&&!dirtyActors&&mateX==58&&oldW[4]&&oldPose[4]==matePose&&
           oldY[4]+oldH[4]==mateY&&oldX[4]+(oldW[4]>>1)==camera+41&&
           (!clouds||oldY[4]>=80)&&!blast&&(!dropX||dropX>76||dropX<40)&&
           ((!enemyHP&&!flash)||enemyX>76||enemyX<40)){
            slide(AT((byte)(16+oldX[4]),oldY[4]),scratch,WH(oldW[4],oldH[4]),pics[matePose]);
            oldX[4]++;
        }else actor(matePose,mateX,mateY,4);
        if(scrolled)scratch-=0x2000;
    }
    if(!scrolled && heroX==75 && halfX && !dirtyActors && !left &&
       oldW[5] && oldPose[5]==heroPose && oldY[5]+oldH[5]==heroY &&
       oldX[5]+(oldW[5]>>1)==camera+59){
        /* Same displayed pixel and pose. */
    }else if(scrolled && !dirtyActors && oldW[5] && oldPose[5]==heroPose &&
       oldY[5]+oldH[5]==heroY && (!clouds || oldY[5]>=80) && !blast &&
       (!dropX||dropX>94||dropX<56) && ((!enemyHP&&!flash)||enemyX>94||enemyX<56) &&
       (!partner||mateX<=58)){
        slide(AT((byte)(16+oldX[5]),oldY[5]),scratch,WH(oldW[5],oldH[5]),pics[heroPose]);
        oldX[5]++;
        scrolled=0;
    }else actor(heroPose,heroX,heroY,5);
    dirtyActors=0;
    bullet_restore();bullet_put();
    audio();
}

static void spawn(void)
{
    enemyX=117;enemyY=ground(enemyX);enemyKind=5;
    enemyHP=1;foeDelay=64;
    if(room==12){
        gateHP=32;bossTimer=32;enemyX=102;enemyY=48;enemyKind=6;
    }
    flash=patrol=0;
}

static void scroll(void)
{
    camera++;
    if(partner && mateX>25)mateX--;
    scrolled=1;
    if(cloudX>24)cloudX--;
    if(dropX>24)dropX--;else dropX=0;
    if(enemyX>26)enemyX--;else enemyHP=0;
    if(!(camera&127)){room++;if(room==12)spawn();}
}

static void begin(void)
{
    int x,y;
    scrolled=room=kills=ticks=mateShots=0;lives=3;
    blank();reset_stage();
    for(x=0;x<8;x++)oldW[x]=0;
    for(x=16;x<144;x+=8)for(y=8;y<120;y+=8)
        rect_copy(AT(x,y),quadrant(x-16,y-8),0x0808);
    halfX=0;
    heroX=partner?49:37;heroY=footing=ground(heroX);heroPose=15;
    mateX=heroX-14;mateY=heroY;matePose=52+15;
    spawn();
    rise=speed=0;
    for(x=0;x<SHOTS;x++){shots[x]=0;shotAddr[x]=0;}
    seenFire=fireSerial;pending=fired=dying=water=dirtyActors=0;
    left=aiLeft=aiTimer=aiStep=finish=0;
    roll=stroll=inAir=recoil=invuln=0;
    hud();
    draw();
    lastMusic=gameFrame;songReq=SONG_JUNGLE;
    show(FIELD);
}

static void result(byte won)
{
    blank();
    centre(32,won?GOLD:RED,won?"STAGE 1 CLEAR":"GAME OVER");
    centre(50,WHITE,won?"JUNGLE":"TRY AGAIN");
    centre(86,AQUA,"START  /  TITLE");
    songReq=won?SONG_CLEAR:SONG_OVER;
    show(won?END:OVER);
}

static void hero(byte keys,byte press)
{
    byte dir=keys&3;
    byte group;
    byte taps=fireSerial-seenFire;
    if(taps){
        seenFire+=taps;
        pending+=taps;if(pending>4)pending=4;
    }
    /* On the scrolling plateau the player is fixed at screen X=75.
       A half step cannot change the floor, except on a breaking bridge. */
    if(keys==(buttonRight|buttonB) && heroX==75 && !inAir && !left &&
       room!=12 && heroY==footing){
        halfX^=1;
        if(!halfX){
            scroll();
            if(!((byte)(camera+59)&7)){
                footing=land[(camera+59)>>3];
                water=footing==104&&room<9;
            }
        }
        if(deckDirty){
            footing=land[(camera+59)>>3];
            water=footing==104;deckDirty=0;
        }
        heroPose=runPose[stroll];
        if(++stroll==48)stroll=0;
        if(heroY+2<footing)heroY+=3;
        else heroY=footing;
        if(water && heroY==104)heroPose=134;
        return;
    }
    if(dir==3)dir=0;
    if(dir){
        left=dir==buttonLeft;
        if(left){
            if(heroX>25||halfX){
                halfX^=1;
                if(halfX)heroX--;
            }
        }else if((!gateHP||heroX<78)&&heroX<135){
            halfX^=1;
            if(!halfX){
                if(heroX==75&&camera<WORLD-128)scroll();
                else heroX++;
            }
        }
    }
    if(room==12)footing=ground(heroX);
    else footing=land[(camera+heroX-16)>>3];
    water=footing==104&&room<9;
    if(!inAir && (press&buttonA)) {
        jumpY=heroY;speed=-1040;inAir=1;roll=stroll=0;jumpLeft=left;
    }
    if(inAir) {
        speed+=35;rise-=speed;
        if(rise<=0) {rise=0;inAir=0;}
    }
    if(inAir){
        heroPose=spinseq[roll/5]+(jumpLeft?26:0);
        if(++roll==20)roll=0;
        heroY=jumpY-(rise>>9)-4;
        if(heroY<19 || heroY>120)heroY=19;
    } else {
        if(heroY+2<footing)heroY+=3;
        else heroY=footing;
        if(dir){
            group=(keys&buttonUp)?2:(keys&buttonDown)?3:((keys&buttonB)||pending||recoil)?1:0;
            heroPose=walkseq[group*6+(stroll>>3)];
            if(++stroll==48)stroll=0;
        }else{
            stroll=0;
            heroPose=stand[(keys&buttonDown)?2:(keys&buttonUp)?1:0];
        }
        if(left)heroPose+=26;
        if(water&&heroY==104){
            heroPose=(keys&buttonDown)?132:133+(left?4:0)+
                ((keys&buttonUp)?(dir?3:2):((keys&buttonB)||pending)?1:0);
        }
    }
}

static void fire(byte keys)
{
    int i,x,y,vx,vy=0;
    byte dir=keys&3;
    if(heroPose==132)return;
    if(recoil)recoil--;
    if(!pending && (!(keys&buttonB)||recoil))return;
    for(i=0;i<MATE;i++)if(!shots[i])break;
    if(i==MATE)return;
    if(pending)pending--;
    x=heroX;y=heroY;
    vx=left?-3:3;
    if(inAir)y-=5;
    if((keys&buttonUp)||((keys&buttonDown)&&(dir||inAir))){
        vy=(keys&buttonUp)?-2:2;
        if(!dir){
            vx=0;x+=inAir?-1:left?-3:1;
            y+=inAir?(vy<0?-7:6):-24;
        }else{
            vx=left?-2:2;
            x+=left?-7:5;
            y+=inAir?(vy<0?-6:5):(vy<0?-18:-9);
        }
    }else{
        byte reach=inAir?6:widths[heroPose]-(widths[heroPose]>>1);
        x+=left?-reach-2:reach;
        y-=inAir?1:(keys&buttonDown)?5:heights[heroPose]-5;
    }
    if(water&&!inAir)y=heroY-((keys&buttonUp)?12:5);
    if(x<16||x>142||y<8||y>118)return;
    shots[i]=makew(y,x);velocity[i]=makew(vy,0)+vx;
    fired++;recoil=weapon==1?3:6;
    if(!fxReq)fxReq=weapon==1?FX_MACHINE:weapon==3?FX_SPREAD:FX_SHOT;
    if(rapid||weapon==5){velocity[i]+=(vx>0?1:vx<0?-1:0)+(vy>0?256:vy<0?-256:0);}
    if(weapon==3&&vx){
        int j;
        for(j=1;j<=2&&i+j<MATE;j++)if(!shots[i+j]){
            shots[i+j]=shots[i];velocity[i+j]=makew(vy+j*2-3,0)+vx;
        }
    }
}

static void assist(void)
{
    int goal=heroX-17;
    byte moved=1;
    int aim;
    if(goal<25)goal=25;

    if(mateX<goal)mateX++;
    else if(mateX>goal)mateX--;
    else moved=(pad&3)!=0;
    aim=(mateX==58 && room<12)?land[(camera+42)>>3]:ground(mateX);
    if(mateY<aim)mateY++;
    else if(mateY>aim)mateY--;
    aiLeft=enemyHP?(mateX>enemyX):left;
    if(++aiStep==48)aiStep=0;
    matePose=52+(aiLeft?26:0)+(moved?runPose[aiStep]:15);
    if(aiTimer)aiTimer--;
    if(enemyHP && !shots[MATE] && !aiTimer){
        aim=(int)enemyY-mateY;
        if(aim>=-10 && aim<=10){
            shots[MATE]=makew(mateY-12,mateX+(aiLeft?-8:6));velocity[MATE]=aiLeft?-3:3;
            aiTimer=32;mateShots++;
        }
    }
}

static void hurt(void)
{
    if(invuln||dying)return;
    lives--;dying=1;deathFrame=gameFrame;heroPose=115;
    inAir=0;rise=0;speed=0;
    pending=0;fxReq=FX_DEATH;
    hud();
}

static void fight(void)
{
    int i,count,n;
    byte x,y;
    if(invuln)invuln--;
    if(flash)flash--;
    patrol++;
    if(enemyHP){
        if(enemyKind==5 && !(patrol&1)){
            if(enemyX>27)enemyX--;
            else enemyHP=0;
            enemyY=ground(enemyX);
        }
        if(foeDelay)foeDelay--;
        if(enemyKind!=5&&enemyX>heroX+12&&!shots[FOE]&&!foeDelay){
            foeDelay=64;
            shots[FOE]=makew(enemyY-8,enemyX);
            velocity[FOE]=(heroY>enemyY+12?256:heroY+12<enemyY?-256:0)-1;
        }
        if(heroX+5>=enemyX && heroX<=enemyX+5 && heroY+8>=enemyY && heroY<=enemyY+8)hurt();
    }
    count=advance(scrolled,room==12?80:boxFrame==2?boxWorld[opened]+9-camera:0,dropFly?dropX:0);
    for(n=0;n<count;n++){
        i=candidates[n];
        x=(byte)shots[i];y=shots[i]>>8;
        if(i==FOE){
            if(y+heights[heroPose]>=heroY && y<=heroY){hurt();shots[i]=0;}
        }else if((room==12||dropFly||boxFrame==2)&&hit_object(x,y)){
            shots[i]=0;
        }else if(enemyHP && x+4>=enemyX && x<=enemyX+4 &&
                 y+15>=enemyY && y<=enemyY){
            shots[i]=0;
            if(!--enemyHP){kills++;points+=10;flash=12;fxReq=FX_KILL;}
        }
    }
}

static void step(byte keys,byte press)
{
    if(press&buttonStart){
        rect_fill(0x0800,0,0x08a0);centre(1,GOLD,"PAUSE");
        muted=1;show(PAUSE);return;
    }
    if(dying){
        int time=(byte)(gameFrame-deathFrame);
        seenFire=fireSerial;
        if(time<50){
            heroPose=time<24?115+time/6:119;
            heroY=ground(heroX)-(time<12?time:time<24?24-time:0);
            draw();ticks++;return;
        }
        if(!lives){result(0);return;}
        dying=0;invuln=100;
        heroY=ground(heroX);
        heroPose=15;
    }
    if(finish){
        if(heroX<132)heroX++;
        heroY=96;heroPose=walkseq[(finish>>2)%6];
        if(++finish==95){result(1);return;}
        draw();ticks++;return;
    }
    scrolled=0;
    hero(keys,press);
    events();
    if(room==12)fortress();
    if(partner)assist();
    fight();
    if(!dying)fire(keys);
    draw();
    ticks++;
}

int main(void)
{
    byte keys,press;
    SYS_SetMode(VIDEO_MODE);
    load_art();
    sound_enable_all_channels();
    /* Slot zero retains ROM noise. The triangle uses two cells per step. */
    for(keys=0;keys<64;keys++){
        byte *p=(byte *)(0x700+4*keys);
        p[2]=p[3]=0;
        p[1]=((keys<32?31-keys:keys-32)>>1)*2;
    }
    channel1.wavX=2;channel2.wavX=3;channel3.wavX=1;channel4.wavX=0;
    audio_start();
    title();
    for(;;){
        while(frame==gameFrame){}
        frame=gameFrame;audio();
        keys=pad;
        press=keys&~previous;
        previous=keys;
        clock0++;
        if(state==TITLE){
            if(press&(buttonUp|buttonDown)){
                partner^=1;
                select_line();
            }else if(press&OK)card();
        }else if(state==CARD){
            if((press&OK)||clock0>=105)begin();
        }else if(state==FIELD)step(keys,press);
        else if(state==PAUSE){
            if(press&buttonStart){seenFire=fireSerial;muted=0;hud();show(FIELD);}
        }else if(press&OK)title();
    }
}
