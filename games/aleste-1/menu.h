/* Nokia c.u / c.t: three centred menu items, four lines of help.
   Use a mailbox on a page
   separate from the scoreboard so an offline cart never needs a host. */
#define HOME 1
#define SCORES 2
#define OPTIONS 3
#define HELP 4
#define ABOUT 5
#define LOCAL 7
#define ONLINE 8
#define UPLOAD 9
#define PAUSE 10
#define NAME 11
#define SPECIAL 12
#define OK (buttonA|buttonStart)
#define BACK (buttonB|buttonSelect)
#define idleLimit 300
extern volatile __near byte edges;
byte cursor;
static byte menuTime,repeat,held,position,unlocked;
static unsigned idle;
static byte base;
static char *menu[]={"START","HIGH SCORES","SETTINGS","CONTROLS","ABOUT","EXIT",
    "LOCAL SCORES","ONLINE SCORES","UPLOAD SCORE","SOUND ON","SOUND OFF",
    "VIBRATION ON","VIBRATION OFF","END GAME","INFINITE LIVES","INVINCIBLE","START ROUND","EXTRA STAGE","SOUND TEST"};
static char *help[]={"D PAD  MOVE","TWO KEYS  DIAGONAL","A  FIRE","B  AUTO FIRE",
    "START  PAUSE / RESUME","A  OK    B  BACK","GT KEYBOARD","ARROWS  MOVE","DEL  FIRE","INS  AUTO / BACK","PAGEUP  START"};
static char *about[]={"ALESTE / POWER STRIKE","1988  2003  AIKY","2003  SQUARE ENIX","ALL RIGHTS RESERVED",
    "MACROSPACE","NOKIA  1.02","JOYES  MUYEN","GT  MODE 2"};
static const byte options[]={0,7,3,2,0,0,0,0,0,0,4,0,5};
typedef struct {char name[12],score[7];} Entry;
typedef struct {byte magic,mute,noVibe,fresh;Entry best[10],last,upload;byte attenuation;} Records;
#define records (*(Records *)0xed00)
#define remote ((Entry *)0xec10)
#define status (*(volatile byte *)0xec00)
#define buzz (*(volatile byte *)0xec01)
#define dirty (*(volatile byte *)0xec02)
static byte slot;
static void reset_scores(void)
{
    byte i;
    status=dirty=buzz=0;
    if(records.magic==0xa1 && *(unsigned *)0xedf0==0x4c41)return;
    *(unsigned *)0xedf0=0x4c41;
    memset(&records,0,sizeof records);
    for(i=0;i<10;i++){
        Entry *p=records.best+i;
        strcpy(p->name,"ALESTE");strcpy(p->score,"000000");
        p->score[1]=i?'0':'1';p->score[2]='0'+(10-i)%10;
    }
    records.magic=0xa1;
}
static void center(byte row,byte ink,const char *s)
{
    print(81-2*strlen(s),base+row,ink,s);
}
static void silence(void)
{
    channel1.wavA=channel2.wavA=channel3.wavA=channel4.wavA=127;
}
static void banner(const char *s)
{
    SYS_Fill(0x0800,0,0x08a0);
    print(81-2*strlen(s),8,60,s);
}
/* The ROM adds wavA then saturates at 63. Raise only the low half
   of each pulse and the low noise samples. No per-note mixing cost. */
static void volume(void)
{
    byte i,low=records.attenuation<<3;
    for(i=0;i<64;i++){
        byte *wave=(byte *)(0x700+4*i);
        if(wave[0]!=63)wave[0]=low;
        if(i>=32)wave[2]=low;
    }
}
static void row(byte n,byte i)
{
    byte k=0;
    if(page==HOME)k=i==5?18:i==6?5:i;
    else if(page==SCORES)k=i+6;
    else if(page==SPECIAL){
        if(i){
            byte v=i==1?unlimited:i==2?invincible:i==3?first:extra;
            print(41,base+n,63,menu[13+i]);
            print(105,base+n,15,v==0?"0":v==1?"1":"2");return;
        }
    }else if(!i && !records.mute){
        center(n,n==16?63:42,"VOLUME  ");
        print(92,base+n,15,"4\0003\0002\0001"+2*records.attenuation);return;
    }else k=i==0?10:i==1?11+records.noVibe:i==2?3:13;
    center(n,n==16?63:42,menu[k]);
}
static byte limit;
static void panel(void)
{
    byte i,n=options[page];
    char **list;
    SYS_Fill(POS(32,base),0,0x2a60);
    limit=0;
    if(n){
        if(n>2)row(4,cursor?cursor-1:n-1);
        SYS_Fill(POS(35,base+12),48,0x015a);
        SYS_Fill(POS(35,base+25),48,0x015a);
        row(16,cursor);row(28,cursor+1==n?0:cursor+1);
        print(39,base+16,15,">");print(117,base+16,15,"<");
    }else if(page==HELP || page==ABOUT){
        list=page==HELP?help:about;
        limit=page==HELP?7:4;
        for(i=0;i<4;i++)center(1+9*i,63,list[cursor+i]);
    }else if(page==LOCAL || page==ONLINE){
        Entry *e=page==LOCAL?records.best:remote;
        limit=6;
        if(page==ONLINE && !e[0].name[0]){limit=0;center(16,63,"NO SCORES YET");return;}
        for(i=0;i<4;i++){
            byte j=i+cursor,y=base+1+9*i;
            char rankText[3];
            if(!e[j].name[0]){limit=0;break;}
            rankText[0]=j==9?'1':' ';rankText[1]='0'+(j+1)%10;rankText[2]=0;
            print(34,y,15,rankText);print(48,y,63,e[j].name);print(98,y,60,e[j].score);
        }
    }else if(page==UPLOAD){
        center(15,63,status==1?"SCORE SENT":status==2?"NO NEW SCORE":"CONNECTION FAILED");
    }else if(page==EXIT){
        center(9,63,"POWER STRIKE");center(23,60,"PRESS START");
    }else if(page==NAME){
        center(0,15,"NEW HIGH SCORE");
        center(9,63,records.last.score);
        print(59,base+19,63,records.last.name);
        print(59+position*4,base+25,15,"-");
    }
    if(limit){
        if(cursor)print(124,base+1,60,"<");
        if(cursor<limit)print(124,base+28,60,">");
    }
}
static void open_page(byte p,byte index)
{
    page=p;cursor=index;idle=0;
    if(title)SYS_Fill(0x1000,0,0x04a0);
    if(p==PAUSE)banner("PAUSED    START TO RESUME");
    else if(p==NAME)banner("EDIT NAME    A SAVE    B SKIP");
    else if(p==HOME){
        SYS_Fill(0x0800,0,0x08a0);
        refill(POS(24,19),0xbc00+112*88,9,65535u);
    }
    else if(p==LOCAL && records.last.score[0])banner(records.last.score);
    else banner(p==SCORES?menu[1]:p==OPTIONS?menu[2]:p==HELP?menu[3]:p==ABOUT?menu[4]:
                p==LOCAL?menu[6]:p==ONLINE?menu[7]:p==UPLOAD?menu[8]:p==SPECIAL?"SPECIAL":"ALESTE");
    panel();
}
static void sync_keys(void)
{
    menuTime=gameFrame;lastStart=startSerial;lastToggle=toggleSerial;lastFire=fireSerial;
    edges=0;repeat=0;held=pad;
}
static void home(void)
{
    demo=paused=0;title=1;validHud=0;
    background(7,1);
    base=56;
    open_page(HOME,0);
    sync_keys();
}
/* Save the panel in the first 42 rows of invisible columns.
   Choose a contiguous 42-row interval on either side of the seam. */
static void window(byte save)
{
    byte y;
    for(y=base;y<base+42;++y){
        void *front=(void *)POS(32,y),*tail=(void *)POS(160,16+y-base);
        if(save)memcpy(tail,front,96);else memcpy(front,tail,96);
    }
}
static void pause_game(void)
{
    irqMask=0;paused=1;silence();
    used=32;keep=0;erase();ground=0;
    base=phase+36;if(base>=112)base-=112;
    if(base>70)base=base>=91?0:70;
    base+=16;window(1);
    open_page(PAUSE,0);sync_keys();
}
static void resume(void)
{
    window(0);paused=page=validHud=0;hud();sync_keys();lastMusic=gameFrame;
    if(!muted)irqMask=128;
}
static void finish(void)
{
    unsigned v=points;
    byte i=5;
    char *p=records.last.score;
    p[0]=scoreHigh+'0';
    do{p[--i]='0'+v%10;v/=10;}while(i>1);
    p[5]='0';p[6]=0;
    slot=0;
    while(slot<10 && strcmp(p,records.best[slot].score)<=0)++slot;
    ++dirty;
    if(slot<10 && !unlocked){
        position=0;
        strcpy(records.last.name,"AAA        ");
        banner("A NAME   START RETRY   B MENU");
    }
}
static void name_key(byte k)
{
    char *p=records.last.name;
    byte i;
    if(k&BACK){open_page(HOME,0);return;}
    if(k&OK){
        i=11;while(i && p[i-1]==' ')p[--i]=0;
        if(!strcmp(p,"CHRISMASTER"))unlocked=1;
        else {
            if(!i)strcpy(p,"GT");
            for(i=9;i>slot;i--)records.best[i]=records.best[i-1];
            records.best[slot]=records.last;
            if(strcmp(records.last.score,records.upload.score)>0){
                records.upload=records.last;records.fresh=1;
            }
        }
        ++dirty;open_page(LOCAL,slot>6?6:slot);return;
    }
    if(k&buttonLeft)position=position?position-1:10;
    if(k&buttonRight)position=position==10?0:position+1;
    i=p[position];
    if(k&buttonUp)i=i==' '?'A':i=='Z'?' ':i+1;
    if(k&buttonDown)i=i==' '?'Z':i=='A'?' ':i-1;
    p[position]=i;panel();
}
static void begin(byte show)
{
    demo=show;page=0;idle=0;
    restart();sync_keys();
}
static void net(byte action)
{
    byte start=gameFrame;
    if(action==2 && !records.fresh){status=2;open_page(UPLOAD,0);return;}
    banner("CONNECTING");
    status=action+8;
    while(status>=9 && (byte)(gameFrame-start)<120)audio();
    if(status!=1){status=0;open_page(UPLOAD,0);cursor=action;return;}
    if(action==1)open_page(ONLINE,0);
    else {records.fresh=0;++dirty;open_page(UPLOAD,0);}
}
/* Bank 3 normally holds the clean terrain at $bc00. No terrain is needed
   in the player. Reassemble its compressed overlay only on entry. The
   upper 3840 bytes hold the compressed tail between sound tests. */
static void test_archive(byte store)
{
    unsigned p=0xbc00,q=0xf000;
    byte i;
    for(i=0;i<32;i++,p+=128,q+=128){
        bank_copy(0x1000,store?p:q,128,store?192:128);
        bank_copy(store?q:p,0x1000,128,store?128:192);
    }
    for(i=0;i<TEST_ROWS;i++,p+=96){
        q=0xf100+96*i;
        bank_copy(store?q:p,store?p:q,96,192);
    }
}

static char *trackNames[]={"TITLE","STAGE 1","STAGE 2","STAGE 3","BOSS 1","EX STAGE",
    "GAME OVER","BOSS 2","FINAL BOSS","STAGE CLEAR","BONUS TRACK 1","BONUS TRACK 2","BONUS TRACK 3","BONUS TRACK 4"};
static byte musicChoice,sfxChoice,playing,streamed;
static unsigned stream,remaining;
static byte voices,stride;
extern __near byte lanes[48];

static void test_status(byte active)
{
    playing=active;
    center(65,active?15:42,active?"PLAYING":"STOPPED");
}
static void test_stop(void)
{
    songReq=pending=fxState[2]=streamed=remaining=0;
    silence();
    test_status(0);
}
static void test_tick(void)
{
    if(!playing)return;
    if(streamed){
        /* The extra SMS effects include simultaneous tone/noise voices.
           Each set mask bit consumes three bytes from this frame. */
        byte *p=(byte *)0x10a0;
        unsigned ch=0x1fa;
        byte mask=voices;
        bank_copy(0x10a0,stream,stride,192);
        stream+=stride;
        while(mask){
            if(mask&1){
                *(byte *)ch=*p++;
                *(byte *)(ch+2)=*p++;
                *(byte *)(ch+3)=*p++;
            }
            mask>>=1;ch+=256;
        }
        ++ticks;
        if(!--remaining)test_stop();
    }else{
        byte effect=fxState[2] || pending;
        play_tick();
        /* Keep the final live effect frame audible through the next retrace. */
        if(!effect && !fxState[2] && !lanes[1] && !lanes[13] && !lanes[25] && !lanes[37])
            test_stop();
    }
}
static void test_play(void)
{
    test_stop();
    if(!cursor)songReq=musicChoice+1;
    else if(sfxChoice<LIVE_FX){
        songReq=SILENT_TRACK;
        pending=sfxChoice+1;
    }else{
        const unsigned *desc=testFx+4*(sfxChoice-LIVE_FX);
        stream=desc[0];remaining=desc[1];voices=desc[2];stride=desc[3];
        streamed=1;
    }
    test_status(1);lastMusic=gameFrame;
}
static void test_row(byte group,byte index,byte total,const byte *ids)
{
    char line[]="00/00   SMS 00";
    byte n=group?34:14,ink=group==cursor?63:42;
    line[0]+=(index+1)/10;line[1]+=(index+1)%10;
    line[3]+=total/10;line[4]+=total%10;
    line[12]=ids[index*2];line[13]=ids[index*2+1];
    if(group==cursor){
        print(25,base+n,15,">");
        print(132,base+n,15,"<");
    }
    print(35,base+n,ink,group?"SFX  ":"MUSIC");
    print(65,base+n,ink,line);
}
static void test_panel(void)
{
    SYS_Fill(POS(16,base+10),0,0x3580);
    test_row(0,musicChoice,MUSIC_COUNT,musicIds);
    test_row(1,sfxChoice,SFX_COUNT,soundIds);
    center(54,60,cursor?"SOUND EFFECT":trackNames[musicChoice]);
}
/* The last effects extend past the 53-page terrain cache. Park the
   compressed archive in idle actor slots before replacing that range.
   $10a0 is reserved for the streamed voice sample during playback. */
static void test_tail(byte save)
{
    byte i;
    unsigned p=0xf100;
    for(i=0;i<TEST_ROWS;++i,p+=96){
        unsigned q=POS(160,17+i);
        bank_copy(save?q:p,save?p:q,96,192);
    }
}
static void test_open(void)
{
    byte i;
    blank();page=SOUND_TEST;cursor=0;
    test_archive(0);
    scene(0,0);
    test_tail(1);
    for(i=0;i<30;i++)bank_copy(0xf100+128*i,0x4500+128*i,128,192);
    SYS_Fill(0x1000,0,0x70a0);
    base=16;
    banner("ALESTE    SOUND TEST");
    SYS_Fill(POS(24,base+5),56,0x0170);
    SYS_Fill(POS(24,base+47),56,0x0170);
    SYS_Fill(POS(24,base+79),56,0x0170);
    center(85,63,"UP/DOWN  TYPE    < >  TRACK");
    center(97,60,"A PLAY   START STOP   B BACK");
    test_stop();test_panel();publish();
    lastMusic=gameFrame;sync_keys();
}
static void test_key(byte k)
{
    byte *choice=cursor?&sfxChoice:&musicChoice;
    byte count=cursor?SFX_COUNT:MUSIC_COUNT;
    if(k&buttonB){
        test_stop();test_tail(0);home();open_page(HOME,5);return;
    }
    if(k&(buttonSelect|buttonStart)){test_stop();return;}
    if(k&buttonA){test_play();return;}
    test_stop();
    if(k&(buttonUp|buttonDown))cursor^=1;
    else if(k&buttonLeft)*choice=*choice?*choice-1:count-1;
    else if(k&buttonRight)*choice=*choice+1==count?0:*choice+1;
    test_panel();
}

static void choose(byte k)
{
    byte n;
    if(page==SOUND_TEST){test_key(k);return;}
    n=options[page];
    if(page==NAME){name_key(k);return;}
    if(paused && (k&buttonStart)){resume();return;}
    if(k&(buttonDown|buttonUp)){
        if(k&buttonDown){
            if(n)cursor=cursor+1==n?0:cursor+1;
            else if(cursor<limit)++cursor;
        }else if(cursor)--cursor;
        else if(n)cursor=n-1;
        panel();return;
    }
    if(!(k&(OK|BACK|buttonLeft|buttonRight)))return;
    if(page==EXIT){home();return;}
    if((page==OPTIONS || page==PAUSE) && !cursor && (k&(buttonLeft|buttonRight))){
        if(k&buttonLeft){if(records.attenuation<3)++records.attenuation;}
        else if(records.attenuation)--records.attenuation;
        records.mute=0;volume();++dirty;panel();return;
    }
    if(!n || (k&(BACK|buttonLeft))){
        if(page==HOME)return;
        if(page==PAUSE)resume();
        else if(paused)open_page(PAUSE,2);
        else if(page>=LOCAL && page<=UPLOAD)open_page(SCORES,page==UPLOAD && cursor==1?1:page-LOCAL);
        else open_page(HOME,page==SPECIAL?0:page-1);
        return;
    }
    if(page==HOME){
        if(cursor) {
            if(cursor==5){test_open();return;}
            if(cursor==6){silence();open_page(EXIT,0);return;}
            open_page(cursor+1,0);
        }else if(unlocked)open_page(SPECIAL,0);
        else begin(0);
    }else if(page==SCORES){
        if(cursor)net(cursor);else open_page(LOCAL,0);
    }else if(page==SPECIAL){
        if(!cursor)begin(0);
        else{
            if(cursor==1)unlimited^=1;
            if(cursor==2)invincible^=1;
            if(cursor==3)first=first==2?0:first+1;
            if(cursor==4)extra^=1;
            panel();
        }
    }else if(cursor<2){
        if(!cursor){records.mute^=1;silence();}
        else {records.noVibe^=1;if(!records.noVibe)++buzz;}
        ++dirty;panel();
    }else if(cursor==2)open_page(HELP,0);
    else home();
}
/* Secret 7 6 2 5 3 in the Nokia help viewer. No game objects are
   live here, so the 32x32 snake queue fits in the patch workspace. */
#define SNAKE 13
#define snake_at(i) (*(unsigned *)POS(160+2*((i)&31),16+((i)>>5)))
static byte secret,grow;
static unsigned head,tail,food;
static unsigned cell(unsigned p)
{
    return POS(24+3*(p>>5),16+4*(p&31));
}
static void fruit(void)
{
    food=((unsigned)roll()<<2)+(gameFrame&3);
    while(*(byte *)cell(food))food=(food+1)&1023;
    SYS_Fill(cell(food),3,0x0304);
}
static void snake(void)
{
    page=SNAKE;secret=0;
    SYS_Fill(0x1010,0,0x7080);
    head=tail=0;snake_at(0)=272;grow=8;direction=2;
    SYS_Fill(cell(272),63,0x0304);
    fruit();banner("SNAKE   START    B BACK");
    sync_keys();
}
static void crawl(byte k)
{
    unsigned p=snake_at(head);
    byte x=p&31,y=p>>5;
    if((k&BACK)||(!direction && k)){secret=0;home();return;}
    if(!direction)return;
    if(!secret){if(k)secret=1;return;}
    if(k&15 && secret==1){
        if((k&3) && direction>2)direction=k&1?1:2;
        if((k&12) && direction<3)direction=k&4?4:8;
        secret=2;
    }
    if(idle<6)return;
    idle=0;secret=1;
    if(direction<3)x+=direction==1?1:-1;else y+=direction==4?1:-1;
    p=((y&31)<<5)+(x&31);
    if(grow)--grow;
    else {SYS_Fill(cell(snake_at(tail)),0,0x0304);tail=(tail+1)&1023;}
    if(*(byte *)cell(p)==63){
        direction=0;banner("GAME OVER");pending=5;return;
    }
    head=(head+1)&1023;snake_at(head)=p;SYS_Fill(cell(p),63,0x0304);
    if(p==food){
        if(((head+1)&1023)==tail){direction=0;banner("COMPLETE");return;}
        grow+=8;pending=6;fruit();
    }
}
static byte flame,flameTime;
static void menu_tick(void)
{
    byte now=gameFrame,dt=now-menuTime,k=edges;
    if(!dt && !k)return;
    menuTime=now;
    if(k)edges=0;
    if(page==SNAKE){idle+=dt;crawl(k);return;}
    if(k && !paused && (page==HELP || page==ABOUT)){
        static const byte code[]={6,1,8,128,9};
        if((pad|k)==code[secret]){
            if(++secret==5){idle=0;snake();}
            return;
        }
        secret=0;
    }else if(k)secret=0;
    if(pad!=held || k){held=pad;repeat=20;}
    else if(held&15){
        if(repeat>dt)repeat-=dt;
        else {k=held&15;repeat=7;}
    }
    if(k || held)idle=0;
    else if(page==HOME && (idle+=dt)>=idleLimit){begin(1);return;}
    if(k)choose(k);
    else if(page==HOME && (byte)(now-flameTime)>=8){
        static const unsigned frames[]={0xbc00+112*25,0xbc00+112*47,0xbc00+112*25,
            0xbc00+112*63,0xbc00+112*79,0xbc00+112*63};
        flameTime=now;
        refill(POS(24,41),frames[flame],14,65535u);
        if(++flame==6)flame=0;
    }
}
/* Predict incoming fire six logic ticks ahead. Use the same directional
   input and cooldowns as a human, including during recovery. */
static byte steer(void)
{
    byte i=0,target=72,alt=83,key=0;
    int x,y;
    if(boss)target=bossAim;
    else if(item.y){target=item.x;if(!capsule)alt=item.y;}
    else for(i=0;i<FOES;i++){
        Enemy *e=foe+i;
        if(e->age && !e->blast && e->y<70){
            x=e->x+e->dx*3;
            target=x<0?0:x>144?144:x;break;
        }
    }
    if(!item.y && i==FOES){target=(gameFrame&128)?132:12;alt=(gameFrame&64)?90:60;}
    for(i=0;i<BULLETS;i++)if(balls[i].y){
        y=py+6-balls[i].y;x=balls[i].x+drift[i]*4-px-6;
        if(y>=-3 && y<29 && x>-14 && x<14){
            target=px<32?144:px>112?0:x<0?144:0;alt=93;break;
        }
    }
    if(px+2<target)key=buttonRight;
    if(px>target+2)key=buttonLeft;
    if(py+2<alt)key|=buttonDown;
    if(py>alt+2)key|=buttonUp;
    return key|buttonA;
}
