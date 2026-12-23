/* Visible rows stay unchanged throughout a sector read. At vblank the
   video table changes to the next complete set of rows in one copy. */
#define HEAD ((byte*)0xd200)
extern void decode_rows(void);
volatile unsigned opening;
static byte opening_page(void){
    byte pressed=0;
    byte k=HEAD[242],j;
    for(j=0;j<k;j++){
        if(j&1)SYS_SpiExchangeBytes(RX,TX,TX+4);
        SYS_SpiExchangeBytes(RX,TX,TX+256);
        decode_rows();
        pressed|=READ_PAD();
    }
    SYS_ExpanderControl(0x7c);
    return pressed;
}
/* All 142 distinct text rows stay in RAM. The 469 row addresses in
   D100..D4FF replace the decoder workspace only while the story runs. */
volatile unsigned scrollY;
static void read_pair(unsigned dst){
    SYS_SpiExchangeBytes((byte*)dst,TX,TX+256);
    SYS_SpiExchangeBytes((byte*)(dst+256),TX,TX+256);
}
static byte story(unsigned sector,byte skip){
    byte start,pad,delay;
    unsigned phase,pos,page;
    stream_sd(sector);
    read_pair(0xd100);
    SYS_SpiExchangeBytes((byte*)0xd400,TX,TX+4);
    read_pair(0xd300);
    SYS_ExpanderControl(0x7c);
    /* 220 original flips become 349 single-pixel positions. */
    phase=skip?65:218;
    pos=skip?101:0;
    page=skip?73:9;
    delay=skip?150:6;
    for(;;){
        WAIT_BLANK();
        video_table(0xd100+(pos<<1));
        scrollY=pos;opening=page;
        start=VIDEO_TICK;
        do{
            pad=READ_PAD();
            if(pad & ~(buttonUp|buttonDown))return 1;
            if(pad && VIDEO_TICK!=start)break;
        }while((byte)(VIDEO_TICK-start)<delay);
        delay=6;
        if(pad&buttonUp){
            if(pos){
                pos--;
                if(phase<219){phase+=348;page--;}
                phase-=219;
            }
        }else{
            if(pos==348)break;
            pos++;
            phase+=219;
            if(phase>=348){phase-=348;page++;}
            if(phase<117)delay=7;
            if(pos==348)delay+=2;
        }
    }
    return 0;
}
/* The packet after the scroll is independently decodable. Resume
   it after the full moon castle without discarding Akuma's sequence. */
static unsigned nextOpening;
static byte film(byte index){
    unsigned sector=FILM,hold=0;
    byte j,key=0,jumped=0;
    static byte start;
    /* While the chamber is still on screen, stage the decoder in the
       inactive fighter buffer. The first embrace packet uses high RAM. */
    unsigned scratch=front&&index!=6?0x2400:0x5000;
    /* Gameplay remains scanned until the high-RAM packet is complete.
       The decoder scratch, like the next combat pose, is off screen. */
    if(index==14||(index==15&&screen!=6))hide();
    stamp(0x08a0,0x9d00,0x3360);
    stamp(0x3ba0,0x9d60,0x3340);
    /* The final eight overlay pages use the remaining scanline tails. */
    stamp(0x6ea0,0xd500,0x0860);
    stamp(0x76a0,0xd560,0x0840);
    /* Bank 2 and the decoder workspace cannot be mapped at once. */
    bank_stamp(scratch,pixelLUT,0x0180);
    stamp(0xd300,scratch,0x0180);
    bank_stamp(scratch,pixelLUT+128,0x0180);
    stamp(0xd380,scratch,0x0180);
    bank_stamp(scratch,pixelLUT+256,0x0103);
    stamp(0xd400,scratch,0x0103);
    stream_sd(FILM);
    SYS_SpiExchangeBytes(HEAD,TX,TX+256);
    SYS_ExpanderControl(0x7c);
    sector=((unsigned*)HEAD)[index];
    opening=index==15?5:0;
    if(index==23){
        index=15;
        sector=nextOpening;
        opening=228;
    }
    scrollY=0;
    screen=index;
    if(index==8||index==9)listen(20);
    start=VIDEO_TICK;
    for(;;){
        stream_sd(sector);
        if(sdstatus)break;
        SYS_SpiExchangeBytes(HEAD,TX,TX+256);
        j=opening_page();
        if(index==15 && opening==6 && (j&~(buttonUp|buttonDown)))key=1;
        sector+=HEAD[243];
        if(!key&&hold>=256){
            while((byte)(VIDEO_TICK-start)<200){if((~serialRaw)&interruptMask){key=1;break;}}
            hold-=200;start+=200;
        }
        while(!key&&(byte)(VIDEO_TICK-start)<hold){
            if((~serialRaw)&interruptMask){key=1;break;}
        }
        if(index==15&&opening==6){
            /* The first story packet doubles as a full paragraph preview. */
            jumped=key;
            if(jumped){
                WAIT_BLANK();video_table((unsigned)HEAD);
                opening=73;scrollY=101;
                while(READ_PAD()&~(buttonUp|buttonDown)){}
            }else{
                hide();opening=7;ready=1;
            }
            key=0;hold=0;start=VIDEO_TICK;
            continue;
        }
        if(index==15&&(opening==7||opening==73)){
            if(!jumped&&!key){
                while((byte)(VIDEO_TICK-start)<98 && !READ_PAD()){}
                opening=8;start=VIDEO_TICK;
                while((byte)(VIDEO_TICK-start)<8 && !READ_PAD()){}
            }
            if(!jumped && (key || READ_PAD())){
                jumped=1;key=0;
                while(READ_PAD()&~(buttonUp|buttonDown)){}
            }
            if(!key)key=story(sector,jumped);
            sector+=2;
            /* Restore the quad decoder after its workspace held the scroll. */
            stream_sd(sector++);
            read_pair(0xd300);
            SYS_ExpanderControl(0x7c);
            nextOpening=sector;
            key|=jumped;
            break;
        }
        if(key)break;
        WAIT_BLANK();
        video_table((unsigned)HEAD);
        start=VIDEO_TICK;
        ready=1;
        opening++;
        hold=*(unsigned*)(HEAD+240);
        if(index==15&&opening==6)hold=300;
        for(j=244;HEAD[j]!=255;j++){
            listen(HEAD[j]);
            if(aborted){key=1;break;}
            /* The 8-bit raster counter wraps during the two long songs. */
            if(sizes[HEAD[j]]>=1042&&hold>=256)hold-=256;
            if(hold>(byte)(VIDEO_TICK-start))hold-=(byte)(VIDEO_TICK-start);
            else hold=1;
            start=VIDEO_TICK;
        }
        /* 345 starts the prerecorded fight. A player takes over at
           the live climb instead. 344's full duration is mandatory. */
        if(index==15 && opening==344)HEAD[251]=1;
        if(HEAD[251])while((byte)(VIDEO_TICK-start)<hold&&!key){if((~serialRaw)&interruptMask)key=1;}
        if(key||HEAD[251])break;
    }
    if(key||sdstatus||(index==15&&opening!=344))hide();
    stamp(0x9d00,0x08a0,0x3360);
    stamp(0x9d60,0x3ba0,0x3340);
    stamp(0xd500,0x6ea0,0x0860);
    stamp(0xd560,0x76a0,0x0840);
    ready=0;opening=0;screen=index;
    return key;
}
