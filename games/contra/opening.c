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
extern volatile __near byte gameFrame,fireSerial,jumpSerial,pad;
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
static unsigned introDelay;
static byte confirmed,simulated;
static byte previous, frame, clock0, busy, invuln, stroll, roll, left, jumpLeft, inAir;
static int speed;
static unsigned bodyY;
byte logicFrame,waterTimer;
static byte edgeFall,fallTo;
extern __near unsigned camera;
static unsigned scratch;
#define WORLD 1664
/* The right 48 bytes on each atlas page hold saved sprite backgrounds. */
static const unsigned under[]={0xd8e0,0xba00,0xc8f0,0xc8e0,0xdfd0,0xc8d0,0xd8f0,0xe8f0,0xe8e0,0xba10};
static int oldX[10];
static byte oldY[10],oldW[10],oldH[10];
#define SHOTS 6
#define MATE 4
#define FOE 5
extern unsigned shots[SHOTS],velocity[SHOTS];
byte candidates[SHOTS],fired,dying;
extern int advance(unsigned,unsigned,unsigned,unsigned);
static void hurt(void);
extern unsigned shotAddr[SHOTS];
unsigned shotSave[SHOTS*2];
extern unsigned mateDest,mateSize;
extern void write_tile(unsigned,unsigned);
extern byte bridge,broken,gateHP,tunnelStep;
static byte oldPose[10],seenFire,seenJump,pending,deathFrame,deathHold,water;
static byte recoil, flash, patrol;
static unsigned finish;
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

/* $c000 bank, konami_input_check. One wrong edge locks the
   sequence until the title restarts. Select and Start are masked. */
static byte codeIndex;
static void read_code(byte edge)
{
    static const byte seq[]={8,8,4,4,2,1,2,1,64,128};
    edge&=0xcf;
    if(edge && codeIndex<10)codeIndex=edge==seq[codeIndex]?codeIndex+1:255;
}

static void title(void)
{
    int n,y;
    codeIndex=0;previous=pad;partner=0;
    blank();
    rect_fill(0x08a0,0,0x7860);
    for(y=1;y<120;y++)videoTable[y*2]=8;
    show_art();lastMusic=gameFrame;
    videoTable[1]=128;
    for(y=1;y<120;y++)videoTable[y*2]=8+y;
    frame=gameFrame;audio();
    for(n=0;n<255;n++){
        while(frame==gameFrame){}
        frame=gameFrame;audio();
        read_code(pad&~previous);previous=pad;
        if((pad&buttonStart)||((pad&buttonA)&&codeIndex!=10))break;
        if(!(n&1))videoTable[1]++;
    }
    videoTable[1]=0;
    select_line();
    introDelay=328;confirmed=0;songReq=SONG_TITLE;
    show(TITLE);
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

static void hud(void)
{
    int i;
    rect_fill(0x0800,0,0x08a0);
    for(i=1;i<lives&&i<=3;i++){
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

static const unsigned floorBit[]={0,1,2,4,8,16,32,64,128,256,512,1024,2048,4096,8192};
static unsigned surfaces(byte col)
{
    unsigned mask=levels[col];
    if((col>=48&&col<56)||(col>=66&&col<74)){
        if(land[col]==104)mask&=0xffbf;
    }
    if(col>=200&&tunnelStep)mask|=2048;
    return mask;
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
    for(i=0;i<10;i++){
        if(i!=k && oldW[i] && oldX[i]<r && oldX[i]+oldW[i]>l &&
           oldY[i]<b && oldY[i]+oldH[i]>t)break;
    }
    clip_shots(16+l,r-l);
    pos=scratch+makew(y-t,x-l);
    if(i==10 && !dirtyActors && oldW[k] && l>=camera && r<=camera+128){
        compose(scratch,AT((byte)(16+l),t),WH(r-l,b-t),
                scratch+makew(oldY[k]-t,oldX[k]-l),pos,under[k],WH(oldW[k],oldH[k]),WH(w,h));
    }else{
        if(i!=10)dirtyActors=1;
        rebuild(l,t-8,r-l,b-t,scratch);
        rect_copy(under[k],pos,WH(w,h));
    }
    oldPose[k]=id;
    paint(pos,pics[id]);
    if(k!=5 && i!=10 && !(k==4 && scrolled))protect(l,t,r,b);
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
    if(drop[0].x && drop[0].y>=12 && drop[0].y<=116)
        actor(drop[0].fly?109:drops[drop[0].type],drop[0].x,drop[0].y+4,1);
    else if(oldW[1])clear_slot(1);
    if(drop[1].x && drop[1].y>=12 && drop[1].y<=116)
        actor(drop[1].fly?109:drops[drop[1].type],drop[1].x,drop[1].y+4,9);
    else if(oldW[9])clear_slot(9);
    if(enemyHP){
        if(enemyKind==5 || !oldW[3] || dirtyActors || oldY[3]+oldH[3]!=enemyY)
            actor(enemyKind==5?104+((patrol>>3)&1):enemyKind==6?106:131,enemyX,enemyY,3);
    }
    else if(flash){
        actor(flash>=9?121:flash>=6?122:flash>=3?123:108,enemyX,enemyY,3);
    }else if(oldW[3])clear_slot(3);
    audio();
    if(partner && (scrolled||dirtyActors||mateX!=63||!oldW[4]||oldPose[4]!=matePose||
       oldY[4]+oldH[4]!=mateY||oldX[4]+(oldW[4]>>1)!=camera+47)){
        if(scrolled)scratch+=0x2000;
        if(scrolled&&!dirtyActors&&mateX==63&&oldW[4]&&oldPose[4]==matePose&&
           oldY[4]+oldH[4]==mateY&&oldX[4]+(oldW[4]>>1)==camera+47-scrolled&&
           (!clouds||oldY[4]>=80)&&!blast&&!drop[1].x&&(!drop[0].x||drop[0].x>81||drop[0].x<45)&&
           ((!enemyHP&&!flash)||enemyX>76||enemyX<40)){
            slide(AT((byte)(16+oldX[4]),oldY[4]),scratch,WH(oldW[4],oldH[4]),pics[matePose]);
            oldX[4]+=scrolled;
        }else actor(matePose,mateX,mateY,4);
        if(scrolled)scratch-=0x2000;
    }
    if(!scrolled && heroX==80 && halfX && !dirtyActors && !left &&
       oldW[5] && oldPose[5]==heroPose && oldY[5]+oldH[5]==heroY &&
       oldX[5]+(oldW[5]>>1)==camera+64){
        /* Same displayed pixel and pose. */
    }else if(scrolled && !dirtyActors && oldW[5] && oldPose[5]==heroPose &&
       oldY[5]+oldH[5]==heroY && (!clouds || oldY[5]>=80) && !blast &&
       !drop[1].x&&(!drop[0].x||drop[0].x>99||drop[0].x<61) && ((!enemyHP&&!flash)||enemyX>94||enemyX<56) &&
       (!partner||mateX<=63)){
        slide(AT((byte)(16+oldX[5]),oldY[5]),scratch,WH(oldW[5],oldH[5]),pics[heroPose]);
        oldX[5]+=scrolled;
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
    if(partner && mateX>25 && mateX!=63)mateX--;
    scrolled++;
    if(cloudX>24)cloudX--;
    if(enemyX>26)enemyX--;else enemyHP=0;
    if(!(camera&127)){room++;if(room==12)spawn();}
}

static void begin(void)
{
    int x,y;
    scrolled=room=kills=ticks=mateShots=0;lives=codeIndex==10?30:3;
    blank();reset_stage();
    for(x=0;x<10;x++)oldW[x]=0;
    for(x=16;x<144;x+=8)for(y=8;y<120;y+=8)
        rect_copy(AT(x,y),quadrant(x-16,y-8),0x0808);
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
    draw();
    lastMusic=gameFrame;songReq=SONG_JUNGLE;
    show(FIELD);simulated=frame;
}

static void result(byte won)
{
    blank();
    centre(32,won?GOLD:RED,won?"STAGE 1 CLEAR":"GAME OVER");
    centre(50,WHITE,won?"JUNGLE":"TRY AGAIN");
    centre(86,AQUA,"START  /  TITLE");
    if(!won)songReq=SONG_OVER;
    show(won?END:OVER);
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
    if(!lake[col]){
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
    byte taps=fireSerial-seenFire;
    if(taps){
        seenFire+=taps;
        pending+=taps;if(pending>4)pending=4;
    }
    /* Straight running across a supported cell is the common case.
       A broken bridge changes land[] before the following tick. */
    if(keys==65 && heroX==80 && room<12 && !water && !inAir && !edgeFall &&
       !(press&buttonA) && heroY!=104 && land[(camera+64)>>3]==heroY){
        panNES=1;left=0;halfX^=1;
        if(!halfX)scroll();
        heroPose=runPose[stroll];
        if(++stroll==48)stroll=0;
        return;
    }
    /* $d56b tests the ledge at the pre-movement X coordinate. */
    col=(camera+heroX-16)>>3;
    if(edgeFall && (bodyY>>8)>=192 && (bodyY>>8)<208 && lake[col])dir=0;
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
                if(levels[col]>>(heroY>>3)){edgeFall=1;fallTo=heroY*2+8;}
            }else{
                speed=-1040;inAir=1;roll=stroll=0;jumpLeft=left;
            }
        }
        if(!inAir&&!edgeFall){
            if((land[col]!=heroY||heroY==104) && !(surfaces(col)&floorBit[heroY>>3])){
                edgeFall=1;fallTo=heroY*2+8;
            }else if(heroY==104&&lake[col]){
                water=0x91|(left<<1);waterTimer=16;
                bodyY+=4096;heroY=106;swim(keys,col);return;
            }
        }
    }
    if(inAir||edgeFall){
        byte y=bodyY>>8;
        if(y>=232){invuln=barrier=0;hurt();return;}
        if(edgeFall?y>=fallTo:(speed>=1024||(speed>=256&&(y&15)<8))){
            probe=(y>>4)+1;
            if(probe<=14 && (surfaces(col)&floorBit[probe]))land_on(probe*8);
        }
        if(inAir||edgeFall){
            speed+=35;
            if(speed<0 && bodyY<(unsigned)-speed){bodyY=0;speed=0;}
            else bodyY+=speed;
            heroY=(bodyY>>9)+6;
            if(heroY<20)heroY=20;
            if(heroY>119)heroY=119;
            if(inAir){
                heroPose=spinseq[roll/5]+(jumpLeft?26:0);
                if(++roll==20)roll=0;
            }else heroPose=left?31:5;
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
        heroPose=stand[(keys&buttonDown)?2:(keys&buttonUp)?1:0];
    }
    if(left)heroPose+=26;
}

static void fire(byte keys)
{
    int i,x,y,vx,vy=0;
    byte dir=keys&3;
    if(heroPose==132||(water&128))return;
    if(recoil)recoil--;
    if(!pending && (!(keys&buttonB)||recoil))return;
    for(i=0;i<MATE;i++)if(!shots[i])break;
    if(i==MATE)return;
    if(pending)pending--;
    /* Bank 6 bullet_initial_pos_00/01. Apply the signed muzzle
       offsets to the original sprite anchor before halving. */
    x=heroX;y=bodyY>>8;
    vx=left?-3:3;
    if((keys&buttonUp)||((keys&buttonDown)&&(dir||inAir))){
        vy=(keys&buttonUp)?-2:2;
        if(!dir){
            vx=0;
            if(!inAir)x+=left?-3:2;
            y+=inAir?(vy<0?-16:16):-27;
        }else{
            vx=left?-2:2;
            x+=inAir?(left?-8:7):(left?-7:6);
            y+=inAir?(vy<0?-15:15):(vy<0?-16:6);
        }
    }else{
        x+=left?-8:8;
        if(!inAir)y+=(keys&buttonDown)?9:-5;
    }
    y>>=1;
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
    aim=(mateX==63 && room<12)?land[(camera+47)>>3]:ground(mateX);
    if(mateY<aim)mateY++;
    else if(mateY>aim)mateY--;
    aiLeft=enemyHP?(mateX>enemyX):left;
    aiStep+=2;if(aiStep==48)aiStep=0;
    matePose=52+(aiLeft?26:0)+(moved?runPose[aiStep]:15);
    if(aiTimer)aiTimer--;
    if(enemyHP && !shots[MATE] && !aiTimer){
        aim=(int)enemyY-mateY;
        if(aim>=-10 && aim<=3){
            shots[MATE]=makew(mateY-12,mateX+(aiLeft?-8:6));velocity[MATE]=aiLeft?-3:3;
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
    count=advance(delta,room==12?80:boxFrame==2?boxWorld[opened]+9-camera:0,drop[0].x,drop[1].x);
    for(n=0;n<count;n++){
        i=candidates[n];
        x=(byte)shots[i];y=shots[i]>>8;
        if(i==FOE){
            if(y+heights[heroPose]>=heroY && y<=heroY){hurt();shots[i]=0;}
        }else if((room==12||drop[0].x||drop[1].x||boxFrame==2)&&hit_object(x,y)){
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
    if(!finish&&(press&buttonStart)){
        rect_fill(0x0800,0,0x08a0);centre(1,GOLD,"PAUSE");
        muted=1;show(PAUSE);return;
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
    /* One pass covers two NTSC ticks. Only batch a second pass on
       aligned columns so the strip never straddles a tile boundary. */
    if((byte)(frame-simulated)>8)simulated=frame-8;
    do{
        byte before=scrolled;
        press&=~buttonA;
        if(seenJump!=jumpSerial){seenJump=jumpSerial;press|=buttonA;}
        hero(keys,press);events();logicFrame++;
        if(!dying){hero(keys,0);events();logicFrame++;}
        simulated+=2;
        if(room==12)fortress();
        if(partner)assist();
        fight(scrolled-before);
        if(!dying&&!finish)fire(keys);
        press=0;
        if(dying||finish||room==12||before||scrolled!=1||!(camera&1))break;
        if((byte)(frame-simulated)<2)break;
    }while(1);
    if(scrolled==2)clip_shots(camera+14,2);
    draw();ticks++;
}

int main(void)
{
    byte keys,press;
    SYS_SetMode(VIDEO_MODE);
    load_art();
    sound_enable_all_channels();
    /* Keep the ROM shuffle with binary noise gates. The triangle uses two cells per step. */
    for(keys=0;keys<64;keys++){
        byte *p=(byte *)(0x700+4*keys);
        p[0]=p[0]<32?0:63;
        p[2]=p[3]=0;
        p[1]=((keys<32?31-keys:keys-32)>>1)*2;
    }
    channel1.wavX=2;channel2.wavX=3;channel3.wavX=1;channel4.wavX=0;
    audio_start();
    title();
    for(;;){
        if(state==FIELD&&!dying&&!finish){while((byte)(gameFrame-simulated)<2){}}
        else while(frame==gameFrame){}
        frame=gameFrame;audio();
        keys=pad;
        press=keys&~previous;
        previous=keys;
        clock0++;
        if(state==TITLE){
            read_code(press);
            if(introDelay)introDelay--;
            if(confirmed){
                if(confirmed>1)confirmed--;
                if(!introDelay && confirmed==1)card();
            }else if(press&(buttonUp|buttonDown|buttonSelect)){
                partner^=1;
                select_line();
            }else if(press&OK)confirmed=66;
        }else if(state==CARD){
            if(clock0>=193)begin();
        }else if(state==FIELD)step(keys,press);
        else if(state==PAUSE){
            if(press&buttonStart){seenFire=fireSerial;seenJump=jumpSerial;muted=0;hud();show(FIELD);simulated=frame;}
        }else if(press&OK)title();
    }
}
