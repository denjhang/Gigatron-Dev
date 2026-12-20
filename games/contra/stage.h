/* Bank 0 room objects. Positions are in world pixels until projection. */
byte bridge,section,phase,delay,broken,blast;
byte gateHP,cannon[2],tunnelStep,bossTimer,enemyKind;
unsigned points;
static unsigned nextWave;
static byte wave,cloudX,cloudY,boxWait,boxClosing,boxPrimed,barrier,panNES;
struct Item {unsigned px,py; int vx,vy; byte x,y,type,fly,anchor,above,rest,late;};
static struct Item drop[2];
static byte opened,boxFrame,foeDelay;
static byte gunNo,gunSite,gunWait,gunCel,gunAttr,gunTile;
static unsigned bridgeWorld;
static byte clouds,started,bridgeCel;
static unsigned origin[4];

/* Each explosion has its own world anchor and 4-frame sprite sequence.
   The original holds each cel for ten display frames. */
extern unsigned bridgeCache;
extern void bridge_base(unsigned,unsigned,unsigned,unsigned);
extern void paint_smoke(unsigned,unsigned);
#if OPTIMIZED
extern int publish_plume(unsigned,unsigned,unsigned,unsigned);
#endif
static void draw_clouds(void)
{
    static byte previousPose;
    byte age=logicFrame-started;
    byte mask=age<sizeof(plume)?plume[age]:0;
    int x=origin[0]-8;
    byte skip,left,width,delta=previousPose^mask;
    /* All four bursts fit a single tile-aligned 32x24 patch. Restore
       the terrain once instead of erasing each overlapping sprite. */
    /* An update can cross the end of one burst and the start of
       the next. Retire the old patch before switching world anchors. */
    if(oldW[2] && oldX[2]!=x){
        int old=oldX[2];
        clip_shots(old+16,32);
        bridge_base(old,scratch,0,32);
        protect(old,48,old+32,72);
        commit(old,48,32,24);
        dirtyActors=3;
    }
    /* Each two-bit field covers one 16x16 envelope. On a cache
       miss or a terrain edit the entire deck must be published. */
    if(dirtyActors||!oldW[2])delta=255;
    if(!delta)return;
    skip=(delta&12)?0:8;
    left=(delta&3)?0:(delta&204)?8:16;
    width=((delta&48)?32:(delta&204)?24:16)-left;
    previousPose=mask;
    if(age>=40)clouds=age<44?14:age<48?12:age<54?8:0;
    clip_shots(16+x+left,width);
    bridge_base(x,scratch,makew(skip,left),width);
    /* The opposite outside burst cannot touch a one-sided patch. */
    if(left==16)mask&=252;
    else if(width==16 && !left)mask&=207;
    paint_smoke(scratch,mask);
#if OPTIMIZED
    /* Publish only the changing silhouette when the old patch is clean.
       Keep the full protection and clipping path for all other cases. */
    if(delta!=255 && publish_plume(x,scratch,age,delta))goto published;
#endif
    scratch+=makew(skip,left);
    protect(x+left,48+skip,x+left+width,72);
    commit(x+left,48+skip,width,24-skip);
    scratch-=makew(skip,left);
#if OPTIMIZED
published:
#endif
    oldX[2]=x;oldY[2]=48;oldW[2]=clouds?32:0;oldH[2]=24;
    /* The pickup can remain on the bank for several seconds. A burst
       on a different section must not invalidate its saved pixels. */
    if((oldW[0]||oldW[1]||oldW[3]||oldW[6]) &&
       !isolated(x+left,48+skip,x+left+width,72,2))dirtyActors=3;
}

static void reset_stage(void)
{
    int i;
    for(i=0;i<sizeof(original);i++){
        write_tile(sites[i],original[i]);
    }
    for(i=0;i<4;i++)land[24+i]=land[33+i]=56;
    nextWave=at_scroll[0];
    bridgeCache=0;
    bridgeCel=clouds=bridge=section=phase=delay=broken=blast=0;
    gunNo=gunWait=wave=weapon=rapid=opened=boxFrame=boxClosing=boxPrimed=barrier=0;
    boxWait=32;drop[0].x=drop[1].x=0;
    gateHP=tunnelStep=bossTimer=0;
    cannon[0]=cannon[1]=16;
    enemyKind=5;points=0;
}

static void change(int site,byte code)
{
    int n=sites[site],x=(n/7)*16,y=8+n%7*16,i;
    int w=x-camera;
    if(site<8)bridgeCache=0;
    clip_shots(16+x,16);
    write_tile(n,changes[code]);
    if(w>=128||w<=-16)return;
    for(i=0;i<ACTORS;i++)if(i!=5 && i!=2 && oldW[i] && oldX[i]<x+16 && oldX[i]+oldW[i]>x &&
       oldY[i]<y+16 && oldY[i]+oldH[i]>y)clear_slot(i);
    scratch=AT((byte)(camera+191)&224,8);
    TERRAIN(x,y-8,16,16,scratch);
    protect(x,y,x+16,y+16);
    commit(x,y,16,16);
    dirtyActors=3;
}

static void explosion(byte x,byte y)
{
    blast=6;cloudX=x;cloudY=y;
    if(!dying)fxReq=FX_BLAST;
}

/* $8c5c, $8c73, $8cf0. A zero tile is a no-op. The eighth
   lookup is the adjacent $1d byte in the original bank. */
static void bridge_tick(void)
{
    int dist;
    byte update;
    if(!delay&&!phase&&!section){
        bridgeWorld=bridges[bridge];
        dist=2*(bridgeWorld+24-camera-heroX)-halfX;
        if(dist>=24||dist<=-24)return;
        delay=1;return;
    }
    /* Bank 7 $e74b / $e7b0 run between $8c73 and $8cf0.
       Skip only the PPU writes, never their four ten-tick holds. */
    if(phase==4){
        if(bridgeCel==0){bridgeCel=1;delay=1;return;}
        if(bridgeCel<6){
            if(--delay)return;
            if(++bridgeCel<6){
                delay=10;
                if(bridgeCel==2){
                    origin[3]=bridgeWorld+section*16+8;
                    clouds|=8;
                }
            }
            return;
        }
        phase=bridgeCel=0;
        if(++section==4){bridge++;section=0;return;}
        delay=1;return;
    }
    if(delay&&--delay)return;
    if(phase<2){
        update=bridge_tiles[section*2+phase];
        if(update){
            byte pos=bridge*4+section+phase-1;
            land[(pos<4?24:29)+pos]=104;
            broken|=1<<pos;
            /* The second write lies entirely inside the new burst.
               draw_clouds will publish terrain and smoke together. */
            if(phase){
                bridgeCache=0;
                write_tile(sites[pos],changes[update]);
                dirtyActors=3;
            }else change(pos,update);
        }
    }
    phase++;
    delay=phase==4?0:4;
    if(phase<4){
        byte i=phase-1;
        origin[i]=bridgeWorld+section*16+i*8;
        if(!i)started=logicFrame;
        clouds|=1<<i;
        fxReq=FX_BLAST;
    }
}

/* Positions remain in the NES 8.8 domain until projected. Screen 9
   starts two independent capsules at the same horizontal offset. */
static void item(byte x,byte y,byte kind,byte fly)
{
    struct Item *p=drop[0].x?drop+1:drop;
    if(p->x)return; /* Never replace a live reward with a new wave. */
    p->type=kind;p->fly=fly;p->rest=fly?0:2;p->above=0;
    p->anchor=y;
    p->px=makew(x,0);
    p->py=makew(y+(fly?32:0),0);
    p->vx=fly?384:128;
    p->vy=fly?0:-768;
    p->x=16+(x>>1);p->y=(y>>1)+(fly?16:0);
}

static void kill_enemy(void)
{
    if(enemyKind==4||enemyKind==7){
        /* Bank 0 $848f and red_turret_routine_05. The low attribute
           bit selects the forest backing for a red turret. */
        gunWait=0;
        change(gunSite,enemyKind==7&&gunAttr?23:22);
    }
    enemyHP=0;kills++;flash=12;
}

static void collect(byte type)
{
    if(!type)rapid=1;
    else if(type<=4){
        if(type!=weapon)rapid=0;
        weapon=type;
    }else if(type==5)barrier=128;
    else{
        if(enemyHP)kill_enemy();
        shots[FOE]=0;
    }
    if(type<=4)weapon_hud();
    fxReq=FX_POWER;points+=10;
}

/* $830b / $835d and $ec93, then $8007 / $8068 / $8100. */
extern int fall(struct Item *,unsigned);
static void move_item(struct Item *p)
{
    byte y;
    /* The routine switch and the pickup initializer each consume a tick.
       Neither applies velocity or compensates for scrolling. */
    if(p->rest>1){if(--p->rest==1)p->rest=0;return;}
    if(p->rest && (bridge>=2 || p->y<48 || p->y>=64 || camera+p->x<400)){
        if(panNES)p->px-=256;
        p->x=16+(p->px>>9);
        if(p->x<20){p->x=0;return;}
        goto pickup;
    }
    /* fall() speculatively applies gravity and wall reflection. A
       landing cancels both. Preserve the original fractional Y. */
    int check=fall(p,panNES);
    if(check<0)return;
    if(check){
        y=p->py>>8;
        if(surfaces((camera+p->x-16)>>3)&floorBit[(y+8)>>4]){
            if(!p->rest){
                y=(y&240)+10;p->py=makew(y,(byte)p->py);
                p->y=y>>1;
            }
            p->vx=p->vy=0;p->rest=1;
            goto pickup;
        }
    }
    p->rest=0;
pickup:
    /* Bank 7 check_players_collision, collision code 2. Use the
       unscaled sprite anchors and the four posture-specific boxes. */
    /* Reject separated vertical bands before testing gun priority
       or indexing a posture box. All four boxes fit +/-22 NES pixels. */
    if((byte)(p->x-heroX+14)>28)return;
    y=p->py>>8;
    if((byte)((bodyY>>8)-y+22)>44 || heroPose==132 || dying)return;
    /* Rank replacements only in the demo. R and utility items stack. */
    if(demo && p->type && p->type<=4){
        static const byte rank[]={0,1,2,4,3}; /* stock, M, F, S, L */
        if(rank[p->type]<rank[weapon])return;
    }
    {
        static const byte bounds[][4]={{8,13,26,26},{15,11,18,22},
                                      {20,19,16,38},{22,11,43,22}};
        const byte *b=bounds[water?0:inAir?1:heroPose==stand[2]||
                             heroPose==stand[2]+26?2:3];
        if((byte)((bodyY>>8)-y+b[0])<b[2] &&
           (byte)(2*(heroX-16)+(heroX<80?halfX:0)-(p->px>>8)+b[1])<b[3]){
            collect(p->type);p->x=0;
        }
    }
}

static byte hit_capsule(struct Item *p,byte x,byte y)
{
    if(!p->x||!p->fly||x+6<p->x||x>p->x+6||y+5<p->y||y>p->y+5)return 0;
    p->fly=0;p->rest=3;p->vx=128;p->vy=-768;
    /* $830b hands both fractional position accumulators to $8007. */
    explosion(p->x,p->y);fxReq=FX_KILL;
    return 1;
}

static void box_tick(void)
{
    int x=boxWorld[opened]-camera+16;
    if(x<28){opened++;boxFrame=boxClosing=boxPrimed=0;boxWait=32;return;}
    if(!boxFrame&&!boxClosing){
        if(!boxPrimed){boxPrimed=1;boxWait=8;return;}
    }
    if(boxClosing)boxFrame--;else boxFrame++;
    change(18+opened,boxFrame);
    if(boxFrame==1)boxWait=8;
    else{boxWait=72;boxClosing^=1;}
}

/* Bank 0 types $04/$07 animate the map itself. Keep the muzzle fixed
   to the world tile even while a camera strip is being committed. */
static void gun_tick(void)
{
    static const byte rise[]={22,20,24,17,23,21,24,17};
    byte cel;
    int dy=(int)enemyY-heroY,dx=(int)enemyX-heroX;
    if(gunCel<4){
        cel=enemyKind==7?rise[gunAttr+gunCel]:3+gunCel;
        gunCel++;
        if(enemyKind==4 && gunCel==3)gunCel=4;
    }else if(dx<=0)return;
    else if(enemyKind==7)cel=dy>dx?19:dy>dx/3?18:17;
    else if(dy>0)cel=dy>dx*3?8:dy>dx?7:dy>dx/3?6:5;
    else cel=-dy>dx?15:-dy>dx/3?16:5;
    gunWait=enemyKind==7?(gunCel<4?4:16):8;
    if(gunTile!=changes[cel]){gunTile=changes[cel];change(gunSite,cel);}
}

/* X advances by 1.5 NES pixels, minus one pixel when panning. */
extern void glide(struct Item *,unsigned);
static void events(void)
{
    byte k,p;
    if(blast)blast--;
    /* Most blast ticks only decrement the delay. Preserve the last
       tick so bridge_tick can change the deck before the next probe. */
    if(room>=2 && bridge<2){
        if(delay>1)delay--;
        else if(delay||phase||section||camera+heroX>=bridges[bridge]+12)bridge_tick();
    }
    /* No new weapons, boxes or emplacements between the decks.
       An unclaimed capsule coming in from the left still needs ticks. */
    if(room==12 || (room>=2 && room<4 && !drop[0].x && !drop[1].x))return;
    if(gunWait && !--gunWait)gun_tick();
    if(opened<3 && camera+120>boxWorld[opened] &&
       (camera+12>boxWorld[opened] || !--boxWait))box_tick();
    if(drop[0].x){
        if(drop[0].fly)glide(drop,panNES);
        else move_item(drop);
    }
    if(drop[1].x){
        if(drop[1].fly)glide(drop+1,panNES);
        else move_item(drop+1);
    }
    if(nextWave<camera || (nextWave==camera && halfX)){
        /* A trooper can arrive only eight columns behind a turret.
           Wait for its shared slot, but always leave the next event
           (especially a flying capsule) on its original camera tick. */
        k=kinds[wave];
        if(k==6 && (enemyKind==4||enemyKind==7) && (enemyHP||flash)
           && camera<=nextWave+24 && camera+1<at_scroll[wave+1])return;
        p=params[wave++];nextWave=at_scroll[wave];
        if(k==3)item(16,p&240,p&7,1);
        else if(k==4||k==7){
            gunTile=255;gunSite=21+gunNo;
            enemyX=gunWorld[gunNo++]+16-camera;enemyY=(p&240)/2+8;
            enemyKind=k;enemyHP=8;flash=gunCel=0;gunAttr=(p&1)*4;
            gunWait=k==4?8:4;foeDelay=28;
        }else if(!enemyHP&&!flash){
            enemyKind=k;enemyX=133;
            enemyY=(p&240)/2+8;
            enemyHP=1;
            patrol=0;foeDelay=28;
        }
    }
}

static byte hit_object(byte x,byte y)
{
    int d;
    if((drop[0].fly && hit_capsule(drop,x,y)) ||
       (drop[1].fly && hit_capsule(drop+1,x,y)))return 1;
    if(opened<3&&boxFrame==2){
        d=boxWorld[opened]-camera+16-x;
        if(d>=-7&&d<=7&&y+8>=boxY[opened]&&y<=boxY[opened]+8){
            change(18+opened,22);
            item(2*(boxWorld[opened]-camera)-halfX,2*boxY[opened],boxType[opened],0);
            explosion(boxWorld[opened]-camera+16,boxY[opened]);fxReq=FX_KILL;
            opened++;boxFrame=boxClosing=boxPrimed=0;boxWait=32;return 1;
        }
    }
    if(room!=12||!gateHP)return 0;
    if(y>=55&&y<72&&x>=80&&x<112){
        byte i=x>=96;
        if(cannon[i]){
            if(!--cannon[i]){change(8+i,i?43:40);points+=100;}
            explosion(x,y);return 1;
        }
    }
    if(x>=89&&x<104&&y>=81&&y<95){
        gateHP--;
        explosion(x,y);
        if(!gateHP){finish=1;points+=500;enemyHP=0;shots[FOE]=0;}
        return 1;
    }
    return 0;
}

static void fortress(void)
{
    if(gateHP){
        if(--bossTimer)return;
        bossTimer=52;
        if(cannon[0]||cannon[1]){
            shots[FOE]=makew(62,cannon[0]?88:104);
            velocity[FOE]=heroY>72?255:-1;
        }
    }
}

/* Elapsed NMIs from destruction of enemy $11. The first 45 ticks
   include the shared boss explosion and $8bdf initializer. */
static byte exit_tick(unsigned t,byte keys)
{
    static byte px,extra;
    if(blast)blast--;
    if(t==1){
        byte i;
        px=2*(heroX-16)+halfX;extra=0;
        for(i=0;i<SHOTS;i++)shots[i]=0;
        drop[0].x=drop[1].x=flash=0;
        left=0;heroPose=stand[0];
    }
    if(t>=3 && t<=42){
        cloudX=96;cloudY=88;
        blast=t<=12?6:t<=22?4:t<=32?2:6;
    }
    if(t>=53 && t<=109 && !((t-53)&7)){
        change(10+tunnelStep,tunnel[tunnelStep]);
        explosion(88+(tunnelStep/2)*16,80+(tunnelStep&1)*16);
        tunnelStep++;
    }
    if(t>=62 && t<164 && (keys&buttonRight) && px<144)px++;
    if(t==164)extra=144-px;
    if(t>=198 && px<145)px++;
    if(t<200+extra)heroX=16+(px>>1);
    if(t==164)songReq=SONG_CLEAR;
    if(t>=198)t-=extra;
    if(t==200){speed=-1040;bodyY=makew(196,(byte)bodyY);roll=0;}
    if(t>=200 && t<=304){
        heroX=88+((t-199)>>1);
        if(heroX>140)heroX=140;
        if(t<=252){
            speed+=35;bodyY+=speed;
            heroY=(bodyY>>9)+6;
            heroPose=spinseq[roll];
            if(++roll==20)roll=0;
        }else{
            heroY=96;bodyY=180u<<8;heroPose=walkseq[((t-253)>>3)%6];
        }
    }
    if(t==305)heroPose=stand[0];
    return t==464;
}
