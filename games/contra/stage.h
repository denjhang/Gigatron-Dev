/* Bank 0 room objects. Positions are in world pixels until projection. */
byte bridge,section,phase,delay,broken,blast,weapon,rapid;
byte gateHP,cannon[2],tunnelStep,bossTimer,enemyKind;
unsigned points;
static byte wave,cloudX,cloudY,dropX,dropY,dropType,dropFly,dropTimer;
static byte opened,boxFrame,foeDelay;
static unsigned bridgeWorld;
static byte deckDirty,clouds,started[3];
static unsigned origin[3];

/* Each explosion has its own world anchor and 4-frame sprite sequence.
   The original holds each cel for ten display frames. */
static void draw_clouds(void)
{
    static const byte slot[]={2,6,7};
    static const byte smoke[]={108,120,107,108};
    int i;
    for(i=0;i<3;i++)if(clouds&(1<<i)){
        int age=(byte)(gameFrame-started[i]);
        if(age>=40){
            clear_slot(slot[i]);clouds^=1<<i;
            dirtyActors=1;
        }else{
            int id=smoke[age<10?0:age<20?1:age<30?2:3];
            int foot=(i==1?56:64)+(heights[id]>>1);
            if(dirtyActors||!oldW[slot[i]]||oldPose[slot[i]]!=id)
                actor(id,origin[i]+16-camera,foot,slot[i]);
        }
    }
}

static void reset_stage(void)
{
    int i;
    for(i=0;i<sizeof(original);i++)rooms[sites[i]]=original[i];
    for(i=0;i<8;i++){land[48+i]=decks[i];land[66+i]=decks[8+i];}
    deckDirty=clouds=bridge=section=phase=delay=broken=blast=0;
    wave=weapon=rapid=opened=boxFrame=dropFly=dropX=0;
    gateHP=tunnelStep=bossTimer=0;
    cannon[0]=cannon[1]=16;
    enemyKind=5;points=0;
}

static void change(int site,byte code)
{
    int n=sites[site],x=(n/7)*16,y=8+n%7*16,i;
    int w=x-camera;
    clip_shots(16+x,16);
    rooms[n]=changes[code];
    if(w>=128||w<=-16)return;
    for(i=0;i<8;i++)if(i!=5 && oldW[i] && oldX[i]<x+16 && oldX[i]+oldW[i]>x &&
       oldY[i]<y+16 && oldY[i]+oldH[i]>y)clear_slot(i);
    scratch=AT((byte)(camera+191)&224,8);
    i=rooms[n]*4;
    rect_copy(scratch,shapes[i],0x0808);
    rect_copy(scratch+8,shapes[i+1],0x0808);
    rect_copy(scratch+0x800,shapes[i+2],0x0808);
    rect_copy(scratch+0x808,shapes[i+3],0x0808);
    protect(x,y,x+16,y+16);
    commit(x,y,16,16);
    dirtyActors=1;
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
    if(bridge>=2)return;
    if(!delay&&phase!=4){
        bridgeWorld=bridges[bridge];
        dist=bridgeWorld+24-camera-heroX;
        if(dist>=12||dist<=-12)return;
        delay=1;return;
    }
    if(delay&&--delay)return;
    if(phase==4){
        phase=0;
        if(++section==4){bridge++;section=0;return;}
        delay=1;return;
    }
    if(phase<2){
        update=bridge_tiles[section*2+phase];
        if(update){
            byte pos=bridge*4+section+phase-1;
            int col=(pos<4?48:58)+pos*2;
            land[col]=land[col+1]=104;deckDirty=1;
            broken|=1<<pos;
            change(pos,update);
        }
    }
    phase++;
    delay=phase==4?0:4;
    if(phase<4){
        byte i=phase-1;
        origin[i]=bridgeWorld+section*16+i*8;
        started[i]=gameFrame;
        clouds|=1<<i;
        fxReq=FX_BLAST;
    }
}

static void item(byte x,byte y,byte kind,byte fly)
{
    dropX=x;dropY=y;dropType=kind;dropFly=fly;dropTimer=0;
}

static void events(void)
{
    byte k,p;
    int x;
    if(blast)blast--;
    if(room>=2 && bridge<2)bridge_tick();
    if(room==12)return;
    if(at_scroll[wave]<=camera){
        k=kinds[wave];p=params[wave++];
        if(k==3)item(134,(p&240)>>1,p&7,1);
        else if(!enemyHP&&!flash){
            enemyKind=k;enemyX=133;
            enemyY=(p&240)/2+8;
            enemyHP=k==4||k==7?8:1;
            patrol=0;foeDelay=28;
        }
    }
    if(opened<3){
        x=boxWorld[opened]-camera+16;
        if(x>=28&&x<=132){
            if(boxFrame<2 && !(ticks&7))change(18+opened,++boxFrame);
        }else if(x<28){opened++;boxFrame=0;}
    }
    if(!dropX)return;
    if(dropFly){
        if(dropX<=25){dropFly=dropX=0;return;}
        if(!(ticks&1))dropX--;
        dropY+=((ticks&31)<16)?1:-1;
    }else{
        if(dropTimer<10)dropY--;
        else if(dropY<ground(dropX)-4)dropY++;
        if(++dropTimer==240){dropX=0;return;}
        if(dropX+8>=heroX&&heroX+8>=dropX&&dropY+18>=heroY&&dropY<=heroY+4){
            if(!dropType)rapid=1;
            else if(dropType==4)invuln=200;
            else weapon=dropType;
            dropX=0;fxReq=FX_POWER;points+=10;
        }
    }
}

static byte hit_object(byte x,byte y)
{
    int d;
    if(dropX&&dropFly&&x+6>=dropX&&x<=dropX+6&&y+5>=dropY&&y<=dropY+5){
        dropFly=0;explosion(dropX,dropY);points+=10;return 1;
    }
    if(opened<3&&boxFrame==2){
        d=boxWorld[opened]-camera+16-x;
        if(d>=-7&&d<=7&&y+8>=boxY[opened]&&y<=boxY[opened]+8){
            change(18+opened,22);
            item(x,boxY[opened],boxType[opened],0);
            explosion(x,y);opened++;boxFrame=0;return 1;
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
    if(x>=80&&x<103&&y>=73&&y<=98){
        gateHP--;
        explosion(x,y);
        if(!gateHP){bossTimer=8;points+=500;enemyHP=0;shots[FOE]=0;}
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
    }else if(tunnelStep<8){
        if(--bossTimer)return;
        bossTimer=8;
        change(10+tunnelStep,tunnel[tunnelStep]);
        explosion(88+(tunnelStep/2)*16,80+(tunnelStep&1)*16);
        if(++tunnelStep==8){songReq=SONG_CLEAR;finish=1;}
    }
}
