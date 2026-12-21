/* Contra US, GT opening and simplified Jungle field test.
   One controller. P2 never reads or modifies the hardware input. */
#include <gigatron/sys.h>
#include <gigatron/libc.h>
#include "opening.h"
#include <gigatron/sound.h>
extern void audio_start(void);
extern void play_tick(void);
extern volatile __near byte muted;
unsigned resume[4];
unsigned fxTracks[16];
extern volatile __near byte gameFrame,fireSerial,jumpSerial,okSerial,pad;
volatile byte songReq,fxReq;
extern void edge(unsigned,unsigned,unsigned);
extern void slide(unsigned,unsigned,unsigned,unsigned);
extern void bullet_put(void);
extern void bullet_restore(void);
extern void clip_shots(unsigned,unsigned);
extern void compose(unsigned,unsigned,unsigned,unsigned,unsigned,unsigned,unsigned,unsigned);

extern void stamp_badge(unsigned,unsigned);
extern int move_badge(unsigned,unsigned,unsigned,unsigned);
extern void vram_copy(unsigned,unsigned,unsigned);
extern void rect_copy(unsigned dst, unsigned src, unsigned wh);
extern void rect_fill(unsigned dst, unsigned ink, unsigned wh);
extern void present(unsigned,unsigned,unsigned);
extern void paint(unsigned dst, unsigned src);
extern void load_art(void);
extern void show_art(unsigned,unsigned,unsigned,unsigned);

#define AT(x,y) makew((y)+8,(x))
#define WH(w,h) makew((h),(w))
#define WHITE 63
#define GOLD 47
#define AQUA 60
#define RED 7
#define OK (buttonStart | buttonA)
#define TITLE 1
#define OPTIONS 2
#define IDLE_FRAMES 300u  /* Five seconds after the title blast at 59.98 Hz. */
#define CARD 3
#define FIELD 4
#define PAUSE 5
#define OVER 6
#define END 7

byte state, lives, kills, mateShots;
extern __near byte partner,room,ticks,heroX,heroY,heroPose,mateX,mateY,matePose;
extern __near byte enemyX,enemyY,enemyHP,scrolled,halfX,footing;
static unsigned idle;
static byte idleLast,menu,option,soundChoice,musicChoice,demoEnabled,demo,demoA,goal,hold;
#if TILE_STREAM
static byte cueKeys;
#endif
static byte titleOK,simulated,titleBlast;
static byte previous, frame, clock0, busy, invuln, stroll, left;
byte roll,jumpLeft,inAir;
int speed;
unsigned bodyY;
extern void arc(void);
extern __near byte logicFrame,dirtyActors;
byte waterTimer;
static byte edgeFall,fallTo;
extern __near unsigned camera;
static unsigned scratch;
byte wideScratch;
#if PORTABLE
extern int probe_blit(void);
byte romPath;
#endif
#define WORLD 1664
/* The right 48 bytes on each atlas page hold saved sprite backgrounds. */
/* Each runner gets 32 columns. A window offset of 0..16 leaves
   enough space even if the next pose grows to the full 16 pixels.
   The cloud group (slot 2) reconstructs directly from bridge tiles. */
unsigned under[]={0xd8f0,0xba00,0,0xc8f0,0xdfd0,0xc8d0,0xba0c};
#define ACTORS 7
extern int isolated(int,int,int,int,int);
int oldX[ACTORS];
byte oldY[ACTORS],oldW[ACTORS],oldH[ACTORS];
#define SHOTS 4
#define MATE 2
#define FOE 3
extern __near unsigned shots[SHOTS],velocity[SHOTS];
byte candidates[SHOTS],fired,dying;
extern int advance(unsigned,unsigned,unsigned,unsigned);
static void hurt(void);
extern __near unsigned shotAddr[SHOTS];
unsigned shotSave[SHOTS*2];
byte bolt[2],born[2];
extern unsigned mateDest,mateSize;
extern unsigned pickupDest,pickupSize;
extern void write_tile(unsigned,unsigned);
extern byte bridge,broken,gateHP,tunnelStep;
byte oldPose[ACTORS];
static byte seenFire,seenJump,pending,deathFrame,deathHold,water;
static byte recoil, flash, patrol;
static unsigned finish;
static byte aiLeft, aiStep, aiTimer;

extern __near byte lastMusic;
#if CAMPAIGN
extern void audio(void);
#else
static void audio(void)
{
    while(lastMusic!=gameFrame){
        lastMusic++;
        play_tick();
    }
}
#endif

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
#if VIEWPORT
    /* Hide the scratch columns until the full-width image is black.
       Only then may the next scan latch the zero camera offset. */
    rect_fill(0x0800,0,0x78a0);
    videoTable[1]=videoTable[17]=0;
    camera=0;
    if(*(volatile __near byte *)11==251){
        /* A nonzero frameX can survive the reset until the next IRQ. */
        frame=gameFrame;
        while(frame==gameFrame){}
        *(volatile __near byte *)11=10;
    }
#else
    videoTable[1]=videoTable[17]=0;
    camera=0;
    rect_fill(0x0800,0,0x78a0);
#endif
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
    rect_fill(AT(34,72),0,WH(9,21));
    paint(AT(34,72+8*menu),pics[112]);
}

/* $c000 bank, konami_input_check. One wrong edge locks the
   sequence until the title restarts. Select and Start are masked. */
static byte codeIndex;
static void read_code(byte edge)
{
    static const byte seq[]={8,8,4,4,2,1,2,1,64,128};
    edge&=0xcf;
    if(edge && codeIndex<10)codeIndex=edge==seq[codeIndex]?codeIndex+1:255;
}

static void option_value(byte row)
{
    static const char *songs[]={"TITLE","JUNGLE","CLEAR","GAME OVER"};
    static const char *sounds[]={"SHOT","KILL","DEATH","PAUSE","BLAST","INTRO","LAND","POWER","MACHINE","SPREAD"};
    byte y=32+row*16;
    /* Compose the value offscreen. One BLIT also removes any suffix
       left by the previous, longer label. */
    rect_fill(AT(176,y),0,WH(36,5));
    if(row==0)label_at(176,y,AQUA,sounds[soundChoice]);
    else if(row==1)label_at(176,y,AQUA,songs[musicChoice]);
    else label_at(176,y,AQUA,demoEnabled?"ON":"OFF");
    rect_copy(AT(91,y),AT(176,y),WH(36,5));
}

static void options_draw(void)
{
    label_at(34,32,WHITE,"SOUND FX");
    label_at(34,48,WHITE,"MUSIC");
    label_at(34,64,WHITE,"DEMO MODE");
    label_at(34,80,WHITE,"BACK");
    option_value(0);option_value(1);option_value(2);
    paint(AT(21,32+16*option),pics[112]);
}

static void options(void)
{
    songReq=SONG_STOP;fxReq=0;
    blank();option=0;
    centre(12,GOLD,"OPTIONS");
    options_draw();
    centre(98,WHITE,"LEFT RIGHT   CHANGE");
    centre(107,WHITE,"A   PLAY OR SET    B   BACK");
    show(OPTIONS);
}

static void title(byte instant)
{
    int n,y;
    byte tail=0;
    /* Remember short A/Start taps even while the menu is redrawn. */
    titleOK=okSerial;
    codeIndex=demo=menu=partner=0;previous=pad;
    songReq=SONG_STOP;fxReq=muted=0;audio();
    blank();
    rect_fill(0x08a0,0,0x7860);
    for(y=0;y<120;y++)videoTable[y*2]=127;
    videoTable[1]=instant?0:112;
    show_art(0x8000,0x0810,112,160);
#if CAMPAIGN
    rect_fill(0x0870,0,0x2e90);
    rect_fill(0x0900,0,0x2d10);
#endif
    if(instant){show_art(TITLE_TAIL,0x0870,144,224);tail=1;}
    lastMusic=gameFrame;
    for(y=0;y<120;y++)videoTable[y*2]=8+y;
    frame=gameFrame;audio();
    /* Start with 160 black columns. At offset 144 the remaining
       title columns 112..143 have just moved off the left edge. */
    for(n=0;!instant && n<255;n++){
        while(frame==gameFrame){}
        frame=gameFrame;audio();
        read_code(pad&~previous);previous=pad;
        if(okSerial!=titleOK){
            titleOK=okSerial;
            if((pad&buttonStart)||codeIndex!=10)break;
        }
        if(n<33||(n&1))videoTable[1]++;
        if(n==31){show_art(TITLE_TAIL,0x0870,144,224);tail=1;}
    }
    if(!tail){
        videoTable[1]=144;
        show_art(TITLE_TAIL,0x0870,144,224);
    }
    videoTable[1]=0;
    select_line();
    songReq=SONG_TITLE;
    show(TITLE);idle=titleBlast=0;idleLast=frame;
}

static void adjust(byte press)
{
    byte old=option,back=press&buttonLeft;
    if((press&buttonB)||(option==3&&(press&OK))){title(1);return;}
    if(press&buttonUp)option=(option+3)&3;
    else if(press&(buttonDown|buttonSelect))option=(option+1)&3;
    else if(press&(buttonLeft|buttonRight|OK)){
        if(option==2)demoEnabled^=1;
        else if(press&OK){
            songReq=option?musicChoice+1:SONG_STOP;
            fxReq=option?0:soundChoice+1;
            return;
        }else if(option==1)musicChoice=(musicChoice+(back?3:1))&3;
        else if(!option)soundChoice=(soundChoice+(back?9:1))%10;
    }else return;
    if(old!=option){
        paint(AT(21,32+16*option),pics[112]);
        rect_fill(AT(21,32+16*old),0,WH(8,5));
    }else if(option<3)option_value(option);
}

static void card(void)
{
    blank();
    label_at(24,16,WHITE,"1P   000000");
    if(partner)label_at(88,16,WHITE,"2P   000000");
    label_at(24,24,WHITE,codeIndex==10?"REST 29":"REST 02");
    if(partner)label_at(88,24,WHITE,codeIndex==10?"REST 29":"REST 02");
    label_at(56,36,WHITE,"HI   020000");
    label_at(64,64,WHITE,"STAGE  1");
    label_at(64,72,WHITE,"JUNGLE");
    show(CARD);
}

byte weapon,rapid;
static const byte drops[]={128,129,126,124,125,127};
/* Six decoded 12x8 icons fit beside the two saved shots on the
   non-scrolling HUD rows, outside the visible 160 columns. */
const unsigned badgeAddr[]={0x08b8,0x08c4,0x08d0,0x08dc,0x08e8,0x08f4};
#define BADGE(id) badgeAddr[(id)-124]
#define HUD_TEXT label_at
#include "hud.h"

#define FLOOR_Y(col) ((col)==201 ? GATE_LEDGE : land[(col)>>1])
static byte ground(int x)
{
    int col=(camera+x-16)>>3;
    if(col>=200&&tunnelStep)return 96;
    return FLOOR_Y(col);
}

const unsigned floorBit[]={0,1,2,4,8,16,32,64,128,256,512,1024,2048,4096,8192};
/* The last eight columns include individual fortress collision masks. */
#define LAYERS(col) levels[(col)>=200?(col)-100:(col)>>1]
static unsigned surfaces(byte col)
{
    unsigned mask=LAYERS(col);
    if((col>=48&&col<56)||(col>=66&&col<74)){
        if(land[col>>1]==104)mask&=0xffbf;
    }
    if(col>=200&&tunnelStep)mask|=2048;
    return mask;
}

/* World coordinates share a 256-byte ring with the display. Only the
   framebuffer wraps. The tile atlas and composition patch never wrap. */
#if BATCH
extern void rebuild(int,int,int,int,unsigned,unsigned,unsigned,unsigned);
#define TERRAIN(x,y,w,h,d) rebuild(x,y,w,h,d,0,0,0)
#else
extern void rebuild(int,int,int,int,unsigned);
#define TERRAIN rebuild
#endif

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
    vram_copy(scratch+makew(y-t,x-l),AT((byte)(16+x),y),WH(end-x,bottom-y));
    dirtyActors=3;
}

static void commit(int x,int y,int w,int h)
{
    int skip=(int)camera-x;
    if(skip<0)skip=0;
    if(x+w>camera+128)w=camera+128-x;
    if(w>skip)vram_copy(AT((byte)(16+x+skip),y),scratch+skip,WH(w-skip,h));
}

static void clear_slot(int k)
{
    if(!oldW[k])return;
    clip_shots(16+oldX[k],oldW[k]);
    rect_copy(scratch,under[k],WH(oldW[k],oldH[k]));
    if(k!=5)protect(oldX[k],oldY[k],oldX[k]+oldW[k],oldY[k]+oldH[k]);
    commit(oldX[k],oldY[k],oldW[k],oldH[k]);
    oldW[k]=0;
    if(oldW[1]||oldW[6])dirtyActors|=1;
}

/* Paint over a fresh patch of terrain, then publish old and new bounds
   together. P1 remains on screen throughout the expensive masked draw. */
static void actor(int id,int x,int foot,int k)
{
    int w=widths[id],h=heights[id],y=foot-h;
    int l,t,r,b,alone;
    unsigned pos,retire=0,retireSize,dest,size,visible;
    int ox=oldX[k],oy=oldY[k],ow=oldW[k],oh=oldH[k];
    x+=camera-16-(w>>1);
    l=x;t=y;r=x+w;b=foot;
    if(ow){
        if(ox==x && oy==y && oldPose[k]==id && !dirtyActors && !(k==5&&scrolled))return;
        if(ox<l)l=ox;
        if(oy<t)t=oy;
        if(ox+ow>r)r=ox+ow;
        if(oy+oh>b)b=oy+oh;
        if(r-l>32 || b-t>32){
            if(k==5 && (oy>=foot || oy+oh<=y)){
                /* Emerging from deep water can move more than 32 rows.
                   Keep the swimming pose visible until the landing. */
                clip_shots(16+ox,ow);
                retire=AT((byte)(16+ox),oy);
                retireSize=WH(ow,oh);
                wideScratch=66;
                rect_copy(scratch+0x4000,under[k],retireSize);
                oldW[k]=0;
            }else clear_slot(k);
            ow=0;l=x;t=y;r=x+w;b=foot;
        }
    }
    /* Isolated actors can reuse the framebuffer plus the previous
       underlay. Rebuild from tiles when crossing another actor. */
    alone=isolated(l,t,r,b,k);
    clip_shots(16+l,r-l);
    dest=AT((byte)(16+l),t);
    size=WH(r-l,b-t);
    visible=l>=camera && r<=camera+128;
    pos=scratch+makew(y-t,x-l);
#if OPTIMIZED
    /* A slot collision elsewhere sets bit 0. Overlap with this patch is
       already excluded by isolated(). Bit 1 also protects tile changes. */
    if(alone && !(dirtyActors&2) && ow && visible){
#else
    if(alone && !dirtyActors && ow && visible){
#endif
        compose(scratch,dest,size,
                scratch+makew(oy-t,ox-l),pos,under[k],WH(ow,oh),WH(w,h));
    }else{
        if(!alone)dirtyActors|=1;
#if BATCH
        rebuild(l,t-8,r-l,b-t,scratch,under[k],pos,WH(w,h));
#else
        rebuild(l,t-8,r-l,b-t,scratch);
        rect_copy(under[k],pos,WH(w,h));
#endif
    }
    oldPose[k]=id;
    /* The runner's rectangle includes empty pixels around the gun.
       Keep his pose in the old bounds, then put the badge on top. */
    if(id>=124 && id<=129){
        if(!alone)protect(l,t,r,b);
        stamp_badge(pos,BADGE(id));
    }else{
        paint(pos,pics[id]);
        if(k!=5 && !alone && !(k==4 && scrolled))protect(l,t,r,b);
    }
    if(k==5 && scrolled){
        /* Commit P1 in the same scan interval as the ring offset. */
        edge(dest,scratch,size);
        scrolled=0;
    }else if(k==1 && scrolled && alone && !water && visible &&
             b-t<=24 && (!partner || l>camera+60||r<camera+32)){
        pickupDest=dest;pickupSize=size;
    }else if((k==4||(k==6&&!partner&&alone)) && scrolled && visible){
        mateDest=dest;mateSize=size;
    }else if(k==5 && visible){
        present(dest,scratch,size);
    }else if(visible)vram_copy(dest,scratch,size);
    else commit(l,t,r-l,b-t);
    if(retire)rect_copy(retire,scratch+0x4000,retireSize);
    oldX[k]=x;oldY[k]=y;oldW[k]=w;oldH[k]=h;
}

#include "stage.h"

/* Slot 1 has its own scratch rows, slot 6 borrows P2's rows in solo.
   Resting icons are drawn last so the runners cannot erase them. */
static void draw_item(struct Item *p,int slot,unsigned offset)
{
    /* High arcs can cross the stationary HUD. Keep the entire face on
       the first playfield row without touching 8.8 motion or catches. */
    byte y=p->y;
    if(y<12&&!p->fly)y=12;
    /* A box can launch just below a platform. Ease the last few rows
       of the snap without delaying either the floor or pickup test. */
    if(p->rest==1 && oldW[slot] && oldY[slot]>y)y+=3;
    p->late=0;
    if(!p->x || y<12 || y>116){
        if(oldW[slot])clear_slot(slot);
    }else if(!p->fly && (p->rest==1 ||
             ((byte)(p->x-heroX+16)<=32 && (byte)(heroY+6-p->y)<=36))){
        p->late=y+4;
        /* Refresh a stationary pose before saving its overlap. Otherwise
           the previous badge can remain inside the player's rectangle. */
        if(!p->rest && !scrolled && oldW[slot] &&
           (unsigned)(oldX[slot]+11-oldX[5])<oldW[5]+11 &&
           (byte)(oldY[slot]+7-oldY[5])<oldH[5]+7)dirtyActors=3;
    }else{
        byte id=p->fly?109:drops[p->type];
        /* Both footprints are in world space. For a released reward the
           old rectangle is still valid when the camera moves. */
        if(!dirtyActors && (!scrolled||!p->fly) && move_badge(slot,p->x,y,id))return;
        wideScratch=66;
        scratch+=offset;
        actor(id,p->x,y+4,slot);
        scratch-=offset;
    }
}

/* A badge far above or below P1 cannot touch his sliding underlay.
   Include both poses and up to four rows of vertical travel. */
#define CLEAR_RUNNER(p) (!(p).x || (byte)((p).x-61)>38 || (byte)(heroY+9-(p).y)>37)
static void draw(void)
{
    scratch=AT((byte)(camera+191)&224,8);
#if !OPTIMIZED
    if(partner)wideScratch=66;
#endif
    if(clouds)draw_clouds();
    if(blast)actor(blast>4?108:blast>2?120:107,cloudX,cloudY+6,0);
    else if(oldW[0])clear_slot(0);
    if(drop[0].x || oldW[1])draw_item(drop,1,0x4000);
    if(drop[1].x || oldW[6])draw_item(drop+1,6,0x2000);
    if(enemyHP && (enemyKind==5||enemyKind==6)){
        if(enemyKind==5 || !oldW[3] || dirtyActors || oldY[3]+oldH[3]!=enemyY)
            actor(enemyKind==5?104+((patrol>>3)&1):106,enemyX,enemyY,3);
    }
    else if(flash){
        actor(flash>=9?121:flash>=6?122:flash>=3?123:108,enemyX,enemyY,3);
#if VIDEO_MODE == 3
        /* At the Mode 3 beam phase the next scan can cross the entire
           volley between a flash patch and edge(). Refill a fully
           clipped volley early only when all saves are free and both
           shots are inside the old and new viewports. */
        if(scrolled && !partner && shots[0] && shots[1] && !shots[FOE] &&
           !(shotAddr[0]|shotAddr[1]|shotAddr[MATE]|shotAddr[FOE]) &&
           (byte)shots[0]<=140 && (byte)shots[1]<=140)bullet_put();
#endif
    }else if(oldW[3])clear_slot(3);
    audio();
    if(partner&&mateX>=152){
        if(oldW[4])clear_slot(4);
    }else if(partner && (scrolled||dirtyActors||mateX!=63||!oldW[4]||oldPose[4]!=matePose||
       oldY[4]+oldH[4]!=mateY||oldX[4]+(oldW[4]>>1)!=camera+47)){
        if(scrolled)scratch+=0x2000;
        if(scrolled&&!dirtyActors&&mateX==63&&oldW[4]&&oldW[4]==widths[matePose]&&oldH[4]==heights[matePose]&&
           oldY[4]+oldH[4]==mateY&&oldX[4]+(oldW[4]>>1)==camera+47-scrolled&&
           (!clouds||oldY[4]>=80)&&!blast&&!drop[1].x&&(!drop[0].x||drop[0].x>81||drop[0].x<45)&&
           ((!enemyHP&&!flash)||enemyX>76||enemyX<40)){
            slide(AT((byte)(16+oldX[4]),oldY[4]),scratch,WH(oldW[4],oldH[4]),pics[matePose]);
            oldX[4]+=scrolled;oldPose[4]=matePose;
        }else actor(matePose,mateX,mateY<25?25:mateY,4);
        if(scrolled)scratch-=0x2000;
    }
    /* Bit 0 also covers overlapping drops. Only bit 1 invalidates
       the runner: protect() sets it when his actual pixels overlap.
       A scrolling partner publishes later, so keep both bits there. */
    /* commit clips the remaining columns until the trailing edge clears. */
    if(heroX>=152){
        if(oldW[5])clear_slot(5);
    }else if(!scrolled && !(dirtyActors&2) &&
       oldW[5] && oldPose[5]==heroPose && oldY[5]+oldH[5]==heroY &&
       oldX[5]+(oldW[5]>>1)==camera+heroX-16){
        /* Same displayed pixel and pose. */
    /* A second update can reverse P1 after the first has moved the
       camera. Slide only while P1 still occupies the scroll anchor. */
    }else if(scrolled && heroX==80 && !(dirtyActors&(partner?3:2)) && oldW[5] && oldW[5]==widths[heroPose] && oldH[5]==heights[heroPose] &&
       oldY[5]+oldH[5]==heroY && (!clouds || oldY[5]>=72 || heroY<=48 || oldX[5]>=oldX[2]+32) && !blast &&
       CLEAR_RUNNER(drop[1]) && CLEAR_RUNNER(drop[0]) && ((!enemyHP&&!flash)||enemyX>94||enemyX<56) &&
       (!partner||mateX<=63)){
        slide(AT((byte)(16+oldX[5]),oldY[5]),scratch,WH(oldW[5],oldH[5]),pics[heroPose]);
        oldX[5]+=scrolled;oldPose[5]=heroPose;
        scrolled=0;
    }else actor(heroPose,heroX,heroY,5);
    /* Resting rewards and near catches follow the runner's commit.
       Distant moving items still publish with the scroll offset. */
    if(drop[0].x && drop[0].late)
        actor(drops[drop[0].type],drop[0].x,drop[0].late,1);
    if(drop[1].x && drop[1].late)
        actor(drops[drop[1].type],drop[1].x,drop[1].late,6);
    dirtyActors=0;
    bullet_restore();bullet_put();
    audio();
}

static void spawn(void)
{
    enemyX=117;enemyY=ground(enemyX);enemyKind=5;
    enemyHP=1;foeDelay=64;
    if(room==12){
        gunWait=0;gateHP=32;bossTimer=32;enemyX=102;enemyY=48;enemyKind=6;
    }
    flash=patrol=0;
}

static void scroll(void)
{
    camera++;
    if(partner && mateX>25 && mateX!=63)mateX--;
    scrolled++;
    if(cloudX>24)cloudX--;
    if(enemyX>26)enemyX--;else enemyHP=gunWait=0;
    if(!(camera&127)){room++;if(room==12)spawn();}
}

static void begin(void)
{
    int x;
    goal=hold=0;
    wideScratch=mateDest=pickupDest=0;
    scrolled=room=kills=ticks=mateShots=0;lives=codeIndex==10?30:3;
    blank();reset_stage();
    rect_fill(0x08b8,0,0x0848);
    for(x=124;x<=129;x++)paint(BADGE(x),pics[x]);
    for(x=0;x<ACTORS;x++)oldW[x]=0;
    TERRAIN(0,0,128,112,AT(16,8));
    halfX=0;
    heroX=40;heroY=22;footing=ground(heroX);heroPose=spinseq[0];
    mateX=heroX-14;mateY=heroY;matePose=52+15;
    spawn();
    bodyY=32u<<8;speed=0;
    logicFrame=waterTimer=edgeFall=0;
    for(x=0;x<SHOTS;x++){shots[x]=0;shotAddr[x]=0;}
    seenFire=fireSerial;seenJump=jumpSerial;pending=fired=dying=water=dirtyActors=0;
    left=aiLeft=aiTimer=aiStep=finish=0;
    roll=stroll=recoil=0;inAir=1;invuln=128;
    hud();
#if VIEWPORT
    if((romPath&WINDOW_MASK)==WINDOW_MASK){
        SYS_SetMode(2);
        *(volatile __near byte *)11=251;
    }
#endif
    draw();
    lastMusic=gameFrame;songReq=SONG_JUNGLE;
    show(FIELD);simulated=frame;
}

static void result(byte won)
{
    blank();
#if CAMPAIGN
    /* The continuation owns the next stage card. */
    if(won){show(END);return;}
    centre(32,RED,"GAME OVER");
    centre(86,AQUA,"START  /  TITLE");
    songReq=SONG_OVER;
    show(OVER);
#else
    centre(32,won?GOLD:RED,won?"STAGE 1 CLEAR":"GAME OVER");
    centre(50,WHITE,won?"JUNGLE":"TRY AGAIN");
    centre(86,AQUA,"START  /  TITLE");
    if(!won)songReq=SONG_OVER;
    show(won?END:OVER);
#endif
}

/* Bank 7 $d97a/$d9cb/$d9ec. bodyY is the unscaled 8.8 sprite
   coordinate. At rest its integer part is floor*2-12. The probe is
   sixteen NES pixels below the sprite, including during a descent. */
static void land_on(byte floor)
{
    heroY=footing=floor;
    bodyY=makew(floor*2-12,(byte)bodyY);
    if(inAir||edgeFall)fxReq=FX_LAND;
    speed=0;inAir=edgeFall=roll=0;
}

/* Bank 2 $b17a and $b253. A swim transition stops horizontal motion.
   Only the cell at the waterline can end the swim. */
static void swim(byte keys,byte col)
{
    byte side=left?4:0;
    if(water&128){
        if(waterTimer){
            if(water&8)heroPose=waterTimer<5?(left?31:5):143+left;
            else heroPose=waterTimer>=12?(left?31:5):141+left;
            waterTimer--;return;
        }
        if(water&8){
            water=0;land_on(104);heroPose=left?31:5;return;
        }
        water=(water|4)&127;
    }
    if(!lake[col>>1]){
        water=(water&~2)|0x88|(left<<1);
        waterTimer=12;heroPose=143+left;return;
    }
    heroPose=(keys&buttonDown)?132:133+side+
        (((keys&buttonB)||pending||recoil)?((keys&buttonUp)?((keys&3)?3:2):1):0);
}

static void hero(byte keys,byte press)
{
    byte dir=keys&3;
    byte group,col,probe;
    /* A forward somersault cannot probe the landing surface until
       downward velocity reaches one pixel per NTSC tick. */
    if(inAir && heroX==80 && dir==1 && room<12 && bodyY<232u*256 && !water){
        col=(camera+64)>>3;
        panNES=1;left=0;halfX^=1;
        if(!halfX)scroll();
        if(speed<256)goto airborne;
        goto landing;
    }
    /* $d56b tests the ledge at the pre-movement X coordinate. */
    col=(camera+heroX-16)>>3;
    if(edgeFall && (bodyY>>8)>=192 && (bodyY>>8)<208 && lake[col>>1])dir=0;
    if((water&128)||(water&&(keys&buttonDown)))dir=0;
    if(dir==3)dir=0;
    panNES=dir==1&&heroX==80&&camera<WORLD-128;
    if(dir){
        left=dir==buttonLeft;
        if(left){
            if(heroX>29||halfX){
                halfX^=1;
                if(halfX)heroX--;
            }
        }else if((room!=12||heroX<84)&&heroX<131){
            halfX^=1;
            if(!halfX){
                if(heroX==80&&camera<WORLD-128)scroll();
                else heroX++;
            }
        }
    }
    if(water){swim(keys,col);return;}
    if(!inAir&&!edgeFall){
        if(press&buttonA){
            if((keys&7)==buttonDown){
                if(LAYERS(col)>>(heroY>>3)){edgeFall=1;fallTo=heroY*2+8;}
            }else{
                speed=-1040;inAir=1;roll=stroll=0;jumpLeft=left;
            }
        }
        if(!inAir&&!edgeFall){
            if((FLOOR_Y(col)!=heroY||heroY==104) && !(surfaces(col)&floorBit[heroY>>3])){
                edgeFall=1;fallTo=heroY*2+8;
            }else if(heroY==104&&lake[col>>1]){
                water=0x91|(left<<1);waterTimer=16;
                bodyY+=4096;heroY=106;swim(keys,col);return;
            }
        }
    }
landing:
    if(inAir||edgeFall){
        byte y=bodyY>>8;
        if(y>=232){invuln=barrier=0;hurt();return;}
        if(edgeFall?y>=fallTo:(speed>=1024||(speed>=256&&(y&15)<8))){
            probe=(y>>4)+1;
            if(probe<=14 && (surfaces(col)&floorBit[probe]))land_on(probe*8);
        }
        if(inAir||edgeFall){
airborne:
            arc();
            if(!inAir)heroPose=left?31:5;
            return;
        }
    }
    if(dir){
        if((keys&12)==0&&((keys&buttonB)||pending||recoil))heroPose=runPose[stroll];
        else{
            group=(keys&buttonUp)?2:(keys&buttonDown)?3:0;
            heroPose=walkseq[group*6+(stroll>>3)];
        }
        if(++stroll==48)stroll=0;
    }else{
        stroll=0;
        /* The idle cel holds the rifle up. Keep the level barrel
           through short taps, queued shots and the recoil interval. */
        heroPose=(keys&buttonDown)?stand[2]:(keys&buttonUp)?stand[1]:
                 ((keys&buttonB)||pending||recoil)?stand[0]:4;
    }
    if(left)heroPose+=26;
}

/* The 2x2 shot starts immediately outside the cropped barrel. The
   high byte moves vertically from the foot anchor. Signed dx works
   across both facings because valid player centres never wrap. */
#define TIP(dx,h) ((dx)-256*(h))
static const int muzzle[]={
    /* $0d..$17 facing right, then the same poses mirrored. */
    TIP(7,12),TIP(7,11),TIP(6,12),TIP(5,19),TIP(5,18),TIP(4,19),
    TIP(6,9),TIP(6,8),TIP(5,9),TIP(1,25),TIP(8,5),
    TIP(-8,12),TIP(-8,11),TIP(-8,12),TIP(-7,19),TIP(-7,18),TIP(-6,19),
    TIP(-7,9),TIP(-7,8),TIP(-7,9),TIP(-3,25),TIP(-10,5)
};
#undef TIP

static void fire(byte keys)
{
    int i,vx,vy=0;
    unsigned pos;
    byte dir=keys&3;
    if(heroPose==132||(water&128))return;
    if(recoil)recoil--;
    if(!pending && (!(keys&buttonB)||recoil))return;
    i=shots[0]!=0;
    if(i && (weapon==3||shots[1]))return;
    if(pending)pending--;
    pos=makew(heroY,heroX);
    vx=left?-3:3;
    if((keys&buttonUp)||((keys&buttonDown)&&(dir||inAir))){
        vy=(keys&buttonUp)?-2:2;
        vx=!dir?0:left?-2:2;
    }
    if(!inAir && !edgeFall && !water){
        byte idx=heroPose-(left?39:13);
        if(idx>=11)idx=2;
        pos+=muzzle[idx+(left?11:0)];
    }else if(water){
        pos+=vx?(vy?(left?-7:5):(left?-8:7)):(left?-4:2);
        pos-=vy?(vx?2560:4096):768;
    }else{
        /* Bank 6 bullet_initial_pos_01 uses the jumping centre. */
        int y=(bodyY>>8)+(vy?(vy<0?(vx?-15:-16):(vx?15:16)):0);
        pos=makew(y>>1,heroX);
        if(vx)pos+=left?-8:vy?7:8;
    }
    if((byte)pos<16||(byte)pos>142||(pos>>8)<8||(pos>>8)>118)return;
    shots[i]=pos;velocity[i]=makew(vy,0)+vx;
    /* Keep the shape of a round in flight across weapon changes. */
    bolt[i]=weapon==4?(!vx?6:!vy?7:((vx<0)==(vy<0)?9:8)):weapon;
    born[i]=logicFrame;
    fired++;recoil=weapon==1?3:6;
    if(!fxReq)fxReq=weapon==1?FX_MACHINE:weapon==3?FX_SPREAD:FX_SHOT;
    if(weapon==3||rapid){
        int boost=(vx>0?1:vx<0?-1:0)+(vy>0?256:vy<0?-256:0);
        velocity[i]+=boost;
        if(rapid&&weapon==3)velocity[i]+=boost;
    }
    if(weapon==3){
        /* One trigger owns both slots. The leading pellet determines
           range. Alternate the wing about the actual aiming axis. */
        int offset=vx?256:1;
        bolt[1]=3;born[1]=logicFrame;
        shots[1]=pos;
        velocity[1]=velocity[0]+((fired&1)?offset:-offset);
    }
}

static void assist(byte before)
{
    int goal=heroX-17;
    byte moved=1;
    int aim;
    if(goal<25)goal=25;

    if(mateX<goal)mateX++;
    else if(mateX>goal)mateX--;
    else moved=scrolled!=before || (pad&3);
    aim=(mateX==63 && room<12)?land[(camera+47)>>4]:ground(mateX);
    if(mateY<aim)mateY++;
    else if(mateY>aim)mateY--;
    aiLeft=enemyHP?(mateX>enemyX):left;
    aiStep+=2;if(aiStep==48)aiStep=0;
    matePose=52+(aiLeft?26:0)+(moved?runPose[aiStep]:15);
    if(aiTimer)aiTimer--;
    /* In the exhibition P2 covers infantry. P1 times the turret and
       fortress shots so that the next wave has a free enemy slot. */
    if(enemyHP && !shots[MATE] && !aiTimer &&
       (!demo || ((enemyKind==5 || enemyKind==6) && room<12))){
        aim=(int)enemyY-mateY;
        if(aim>=-10 && aim<=3){
            shots[MATE]=makew(mateY,mateX)+muzzle[matePose-(aiLeft?80:65)];
            velocity[MATE]=aiLeft?-3:3;
            aiTimer=32;mateShots++;
        }
    }
}

static void hurt(void)
{
    if(invuln||barrier||dying)return;
    rapid=weapon=0;
    lives--;dying=1;deathFrame=gameFrame;deathHold=0;heroPose=115;
    inAir=edgeFall=water=0;speed=-640;
    pending=0;fxReq=FX_DEATH;
    hud();
}

static void fight(byte delta)
{
    int i,count,n;
    byte x,y;
    if(invuln)invuln=invuln>1?invuln-2:0;
    if(barrier&&!(logicFrame&7))barrier--;
    if(flash)flash--;
    patrol++;
    if(enemyHP){
        if(enemyKind==5){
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
    if(!(shots[0]|shots[1]|shots[2]|shots[3]))return;
    count=advance(delta,room==12?80:boxFrame==2?boxWorld[opened]+9-camera:0,drop[0].fly?drop[0].x:0,drop[1].fly?drop[1].x:0);
    for(n=0;n<count;n++){
        i=candidates[n];
        x=(byte)shots[i];y=shots[i]>>8;
        if(i==FOE){
            if(y+heights[heroPose]>=heroY+(heroPose==14||heroPose==40) && y<=heroY){hurt();shots[i]=0;}
        }else if((room==12||drop[0].x||drop[1].x||boxFrame==2)&&hit_object(x,y)){
            shots[i]=0;
        }else if(enemyHP && x+4>=enemyX && x<=enemyX+4 &&
                 y+15>=enemyY && y<=enemyY){
            shots[i]=0;
            if(!--enemyHP){kill_enemy();points+=10;fxReq=FX_KILL;}
#ifdef FX_METAL
            else fxReq=FX_METAL;
#endif
        }
    }
}

/* Each pair is a duration in two-tick units and a controller mask.
   Right/left/down/up are bits 0..3, fire is bit 6 and jump is bit 7.
   A held jump requests the next jump on landing. The controller feeds
   normal hero, fire and fight, even during a double update. */
static const byte routine[][2]={
    /* Catch M, then turn back for rapid fire. */
    {75,65},{12,0},{6,69},{24,0},{24,65},{32,69},
    {26,65},{27,66},{28,65},{28,193},{34,65},{22,69},
    {103,65},
    /* Two bridges. Strafe the low gun, then vault its return shot. */
    {28,193},{3,65},{28,193},{85,65},{28,193},
    {3,65},{28,197},{20,69},{2,2},{2,69},{2,2},
    {2,69},{2,2},{2,69},{2,2},{2,69},{2,2},
    {2,69},{2,2},{2,69},{15,192},{35,65},
    /* Catch spread. Pause shooting to aim down at the F box. */
    {13,66},
    /* Release the trigger while changing from M to S. */
    {49,65},{3,1},{18,65},{26,193},{25,65},{7,1},{30,69},{24,65},{10,0},
    {1,132},{10,65},{56,64},{88,65},{1,193},{36,65},
    {8,193},{46,65},{20,64},
    /* Leap the gap and fire straight up under the high emplacement. */
    {25,193},{21,65},{23,201},
    {5,65},{16,0},{6,73},{22,201},{25,72},{6,69},
    /* Keep spread. Fire left at L, then straight up at R. */
    {33,65},{28,193},{8,65},{20,193},{37,65},{5,66},
    {7,0},{1,64},{13,72},{45,64},{6,65},{28,193},{7,64},
    /* Climb out with chained jumps. Dodge the shot at the last instant. */
    {3,65},{26,193},{14,65},{24,193},{42,65},{1,194},
    {13,65},{32,64},{16,65},
    /* Jump above the gun and fire down through the platform. */
    {28,193},{14,65},{15,69},
    {1,0},{22,197},{22,69},{1,128},{30,68},
    {1,128},{30,68},{38,65},
    {1,197},{27,68},{1,132},{13,1},{35,64},
    /* Clear the ledge, strafe both wall cannons, then hold on the core. */
    {60,73},
    {32,2},{32,73},{26,2},{26,73},{26,2},{26,73},
    {26,2},{11,73},{16,2},{30,73},{16,2},{240,73},
};

static void step(byte keys,byte press)
{
    if(!finish&&(press&buttonStart)){
        rect_fill(0x0800,0,0x08a0);centre(1,GOLD,"PAUSE");
        muted=1;fxReq=FX_PAUSE;show(PAUSE);return;
    }
    if(dying){
        int time=(byte)(gameFrame-deathFrame);
        seenFire=fireSerial;seenJump=jumpSerial;
        /* $d593. Recoil at one NES pixel/tick, then hold for $40. */
        scrolled=0;
        while(time-->0 && deathHold<64){
            byte y=bodyY>>8;
            deathFrame++;
            if(deathHold){deathHold++;continue;}
            if(speed>=512){
                byte row=y>>4;
                if(y>=232 || (row && row<=14 &&
                   (surfaces((camera+heroX-16)>>3)&floorBit[row]))){
                    deathHold=1;heroPose=119;
                    if(y<232)heroY=row*8;
                    continue;
                }
            }
            if(left?heroX<131:heroX>29){
                halfX^=1;
                if(left?!halfX:halfX)heroX+=left?1:-1;
            }
            speed+=35;
            if(speed<0 && bodyY<(unsigned)-speed)bodyY=0;
            else bodyY+=speed;
            heroY=(bodyY>>9)+6;
            if(heroY>119)heroY=119;
            if(heroY<20)heroY=20;
            heroPose=115+((speed+640)/210%4);
        }
        if(deathHold<64){draw();ticks++;return;}
        if(!lives){result(0);return;}
        /* $d4c3 tries $30 first, then scans at $10 intervals. */
        dying=0;invuln=128;
        heroX=40;halfX=0;water=edgeFall=0;heroY=22;bodyY=8192;inAir=1;
        if(!(surfaces((camera+24)>>3)&0x1ff0)){
            for(heroX=24;heroX<128;heroX+=8)
                if(surfaces((camera+heroX-16)>>3)&0x1ff0)break;
            if(heroX>=128)heroX=40;
        }
        speed=roll=0;heroPose=spinseq[0];
        simulated=frame-2;
    }
    if(finish){
        byte delta=(byte)(frame-simulated);
        scrolled=0;
        while(delta--){
            simulated++;
            if(exit_tick(finish++,keys)){result(1);return;}
            logicFrame++;
        }
        draw();ticks++;return;
    }
    scrolled=0;
    /* Keep simulation debt across slow draws. A dropped item still
       receives one original gravity/collision update per NTSC tick. */
    if((byte)(frame-simulated)>4)simulated=frame-4;
    do{
        byte before=scrolled,volley=fired;
        press&=~buttonA;
        if(demo){
            if(!hold){
                if(goal<sizeof(routine)/sizeof(routine[0]))goal++;
                hold=routine[goal-1][0];
#if TILE_STREAM
                cueKeys=routine[goal-1][1];
#endif
            }
#if TILE_STREAM
            keys=cueKeys;
#else
            keys=routine[goal-1][1];
#endif
            hold--;
            press=keys&buttonA;
        }else{
            /* Latch a tap and its aim together, before both half-steps.
               The IRQ may have sampled a new direction since main(). */
            byte taps=fireSerial-seenFire;
            if(taps){
                seenFire+=taps;
                keys=pad;
                pending+=taps;if(pending>4)pending=4;
            }
            if(seenJump!=jumpSerial){seenJump=jumpSerial;press|=buttonA;}
        }
        /* The two half-steps probe the same floor until camera++.
           A live bridge can remove it in events() between the probes. */
        if(room==12 && heroY==104 && !halfX && !press && !inAir && !edgeFall &&
           (keys==73 || keys==2)){
            /* The fort floor is flat through the movement limit. No items
               or waves run here, so resolve the two half-steps together. */
            panNES=0;
            left=keys==2;
            if(left){if(heroX>29)heroX--;}
            else if(heroX<84)heroX++;
            if(++stroll==48)stroll=0;
            heroPose=left?26+(recoil||pending?runPose[stroll]:walkseq[stroll>>3]):
                          walkseq[12+(stroll>>3)];
            if(++stroll==48)stroll=0;
            blast=blast>1?blast-2:0;
            logicFrame+=2;
        }else if(inAir && (keys&3)==1 && heroX==80 && !halfX && room<12 &&
                 speed<221 && bodyY<230u*256 && !water && !dying){
            /* Both vertical steps precede the first legal landing
               probe. Still deliver both half-pixels to the stage. */
            panNES=1;left=0;halfX=1;
            arc();events();logicFrame++;
            halfX=0;scroll();
            arc();events();logicFrame++;
        }else if(keys==65 && !press && heroX==80 && !halfX && room<12 && !water &&
           !inAir && !edgeFall && !dying &&
           heroY!=104 && (room<2 || bridge>=2 || (!phase&&!section&&!delay) || delay>=2) &&
           land[(camera+64)>>4]==heroY){
            panNES=1;left=0;halfX=1;
            heroPose=runPose[stroll];
            if(++stroll==48)stroll=0;
            events();logicFrame++;
            halfX=0;scroll();
            heroPose=runPose[stroll];
            if(++stroll==48)stroll=0;
            events();logicFrame++;
        }else{
            hero(keys,press);events();logicFrame++;
            if(!dying){
                /* A stationary pose stands until the next edge or bridge
                   event. Water and landings still require both probes. */
                if((keys&3)||inAir||edgeFall||water||press||bridge<2||heroY==104)hero(keys,0);
                events();logicFrame++;
            }
        }
        simulated+=2;
        if(room==12)fortress();
        fight(scrolled-before);
        if(partner)assist(before);
        if(!dying&&!finish)fire(keys);
        press=0;
        if((byte)(frame-simulated)<2||dying||finish)break;
        /* Use the same paired physics budget with and without a drop.
           Never spend a long backlog accelerating after a pickup. */
        if((drop[0].x&&(unsigned)(drop[0].vy+512)>928)||
           (drop[1].x&&(unsigned)(drop[1].vy+512)>928))break;
        if(room==12||before||scrolled!=1||!(camera&1))break;
        if(volley!=fired&&!inAir)break;
    }while(1);
#if TILE_STREAM
    /* A centered scan never clears the outgoing margin. Patches still
       clip every overlapping shot and bullet_restore retires the rest. */
    if(scrolled && *(volatile __near byte *)11!=251)
#else
    if(scrolled)
#endif
        clip_shots(camera+16-scrolled,scrolled);
    draw();ticks++;
}

int main(void)
{
    byte keys,press;
    SYS_SetMode(VIDEO_MODE);
#if PORTABLE
    romPath=probe_blit();
#endif
#if !CAMPAIGN
    load_art();
#endif
#if OPTIMIZED
    /* Move staged code and literals before the first actor owns its underlay. */
    for(keys=0;keys<4;keys++)
        rect_copy(0xf860+40*keys,0xc8d0+(keys<<11),WH(40,8));
#endif
    sound_enable_all_channels();
    /* Campaign mixing initializes both pulses and bass on the first tick. */
    for(keys=0;keys<64;keys++){
        byte *p=(byte *)(0x700+4*keys);
        p[0]=p[0]<32?0:63;
#if !CAMPAIGN
        p[2]=p[3]=0;
        /* Keep the 16 DAC steps and use the full GT amplitude. */
        byte level=(keys<32?31-keys:keys-32)>>1;
        p[1]=(level<<2)+(level>>2);
#endif
    }
    channel1.wavX=2;channel2.wavX=3;channel3.wavX=1;channel4.wavX=0;
    audio_start();
    title(0);
    for(;;){
        if(state==FIELD&&!dying&&!finish){while((byte)(gameFrame-simulated)<2){}}
        else while(frame==gameFrame){}
        frame=gameFrame;audio();
        keys=pad;
        press=keys&~previous;
        previous=keys;
        clock0++;
        if(demo && (demoA!=jumpSerial || (press&buttonA))){
            title(1);continue;
        }
        if(state==TITLE){
            /* Slot 5 plays the title's $25 explosion. Arm the idle
               clock on its falling edge, including after a menu return. */
            if(fxTracks[8])titleBlast=1;
            else if(titleBlast==1)titleBlast=2;
            else if(titleBlast==2 && !keys)idle+=(byte)(frame-idleLast);
            if(keys)idle=0;
            idleLast=frame;
            read_code(press);
            if(okSerial!=titleOK){
                titleOK=okSerial;
                if(menu==2)options();
                else{
                    demo=demoEnabled;demoA=jumpSerial;
                    card();
                }
            }else if(idle>=IDLE_FRAMES){
                demo=1;demoA=jumpSerial;partner=codeIndex=0;
#if CAMPAIGN
                card();
#else
                begin();
#endif
            }else if(press&(buttonUp|buttonDown|buttonSelect)){
                if(press&buttonUp)menu=menu?menu-1:2;
                else menu=menu==2?0:menu+1;
                partner=menu==1;
                select_line();
            }
        }else if(state==OPTIONS)adjust(press);
        else if(state==CARD){
#if CAMPAIGN
            if(clock0>=120||(press&OK))begin();
#else
            if(clock0>=193||(press&OK))begin();
#endif
        }else if(state==FIELD){
            if(demo)step(buttonRight,0);
            else step(keys,press);
        }
        else if(state==PAUSE){
            if(press&buttonStart){seenFire=fireSerial;seenJump=jumpSerial;muted=0;hud();show(FIELD);simulated=frame;}
        }
#if CAMPAIGN
        else if(state==END){
            extern void next_bank(unsigned,unsigned,unsigned,unsigned);
            next_bank(makew(partner,demo),makew(rapid,weapon),lives,points);
            title(1);
        }
#endif
        else if(demo){if(clock0>=180)title(1);}
        else if(press&OK)title(1);
    }
}
