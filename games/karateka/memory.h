/* All input to the decoders is already in the two asset banks. */
volatile unsigned opening,scrollY;
static void init_voice(void){
    byte i=0,bits,j;
    byte *p=(byte*)0x800;
    bank_stamp(0x1200,VOICE,0x0180);bank_stamp(0x1280,VOICE+128,0x0180);
    do{
        bits=((byte*)0x1200)[i++];
        for(j=0;j<8;j++){
            *p++=(bits&128)?55:9;
            bits<<=1;
        }
    }while(i);
    *(byte*)0xfff=32;
    load_more();
}
static void sing(unsigned song){
    byte *cmd=(byte*)0x7ca0;
    byte ticks,at,slot,old=0;
    unsigned phase;
    at=VIDEO_TICK;
    for(;;){
        bank_stamp((unsigned)cmd,song,0x0105);
        ticks=cmd[0];
        if(!ticks)break;
        song+=5;
        phase=cmd[3]<<3;
        channel1.keyW=*(unsigned*)(cmd+1);
        do{
            slot=phase>>3;
            if(slot>64)slot=128-slot;
            if(!cmd[1]&&!cmd[2]){
                silence_wave();
                old=0;
            }else{
                if(!old){
                    byte j=0;
                    do{*(byte*)(0x700+j)=7;j+=4;}while(j);
                }
                while(old<slot){*(byte*)(0x700+4*old)=57;old++;}
                while(old>slot){old--;*(byte*)(0x700+4*old)=7;}
            }
            phase=(phase+cmd[4])&1023;
            while(at==VIDEO_TICK){}
            at++;
        }while(--ticks);
    }
    channel1.keyW=0;
    silence_wave();
}

static void page(byte p){
    byte j;
    for(j=0;j<240;j+=2){
        RX[j]=p++;
        RX[j+1]=0;
    }
    WAIT_BLANK();video_table((unsigned)RX);
    stamp(0x7c00,0x08a0,0x0150);stamp(0x7c50,0x09a0,0x0150);
}
static byte waiting(unsigned ticks){
    byte stamp=VIDEO_TICK;
    while(ticks){
        if(READ_PAD()&interruptMask)return 1;
        if(stamp!=VIDEO_TICK){stamp++;ticks--;}
    }
    return 0;
}

/* Draw a line once from seven-bit glyph rows. Scroll via the video table. */
extern void draw_char(const unsigned char *,byte,unsigned,byte);
extern void patch_rows(byte *,byte,unsigned,unsigned);
static void lettering(unsigned words,byte end){
    const unsigned char *p=(unsigned char*)0x7000;
    const unsigned char *glyphs=(unsigned char*)0x7200;
    byte col,y=end?6:0,row,i,mask;
    const unsigned char *g;
    byte *dst;
    unsigned n;
    fill(0x0800,0,0x78a0);
    fill(0x9000,0,0x0da0);fill(0xe000,0,0x06a0);
    fill(0xd000,0,0x01a0);fill(0xd400,0,0x01a0);
    stamp(0x08a0,0x9d00,0x0560);stamp(0x0da0,0x9d60,0x0540);
    fill(0x9d00,0,0x05a0);
    for(n=0;n<469;n++)((unsigned*)0xd0a0)[n]=124;
    for(n=0;n<512;n+=128){
        bank_stamp(0x7000+n,words+n,0x0180);
        bank_stamp(0x7200+n,GLYPHS+n,0x0180);
    }
    n=0;
    while((col=*p++)){
        if(col==254){y+=end?3:7;continue;}
        for(i=0;i<7;i++,n++){
            /* Store 140 lines in VGA pages and the idle template pages. */
            unsigned ptr=n>=104&&n<108?n+53:n<116?8+n:n<119?125+n-116:n<132?144+n-119:n<138?224+n-132:n==138?208:161;
            ((unsigned*)0xd0a0)[(end?0:119)+y+i]=ptr;
        }
        while(*p!=255){
            g=glyphs+8*(*p++);
            draw_char(g,col,0xd0a0+2*((end?0:119)+y),end&&y>80?31:63);
            col+=*g+1;
        }
        p++;y+=11;
    }
}
static byte tale(void){
    byte button,start,delay;
    unsigned pos,phase;
    hide();screen=15;opening=5;
    expand(sets[0],0x800);
    WAIT_BLANK();video_table(0x800);
    opening=6;ready=1;
    button=waiting(300);
    hide();
    lettering(STORY,0);
    while(READ_PAD()&~(buttonUp|buttonDown)){}
    pos=button?101:0;phase=button?65:218;
    opening=button?73:9;
    delay=button?150:6;
    for(;;){
        WAIT_BLANK();video_table(0xd0a0+(pos<<1));scrollY=pos;ready=1;
        start=VIDEO_TICK;
        do{
            button=READ_PAD();
            if(button&~(buttonUp|buttonDown))return 1;
            if(button&&VIDEO_TICK!=start)break;
        }while((byte)(VIDEO_TICK-start)<delay);
        delay=6;
        if(button&buttonUp){
            if(pos){
                pos--;if(phase<219){phase+=348;opening--;}
                phase-=219;
            }
        }else{
            if(pos==348)return 0;
            pos++;phase+=219;
            if(phase>=348){phase-=348;opening++;}
            if(phase<117)delay=7;
        }
    }
}

static byte *patch(byte *p){
    byte x=*p++,y,w,h;
    if(x==255)return p;
    y=*p++;w=*p++;h=*p++;
    while((*(volatile HOT byte*)9&1)||*(volatile HOT byte*)9<210){}
    for(;;){
        byte width=w&127;
        patch_rows(p,x,256+y+y,((unsigned)h<<8)+width);
        p+=(unsigned)width*h;
        if(!(w&128))return p;
        x=*p++;y=*p++;w=*p++;h=*p++;
    }
}
static byte play_strip(byte id,unsigned addr,unsigned first){
    byte *script=(byte*)addr,*p;
    byte i,n,t,which;
    unsigned ticks;
    if(id!=1)expand(moves[id],addr);
    n=*script++;
    p=script+2*n;
    for(i=0;i<n;i++){
        if(i)p=patch(p);
        opening=first+i;
        t=VIDEO_TICK;
        ticks=*script++;
        which=*script++;
        ticks+=((unsigned)(which&192))<<2;
        which&=63;
        /* Page 319 is the last use of this script. Decode the entire
           dark cell in the released space during the final lit hold. */
        if(opening==319)expand(sets[1],0x4200);
        if(which<40){
            listen(which);
            if(ticks>=256)ticks-=256;
        }
        if(ticks>(byte)(VIDEO_TICK-t)&&waiting(ticks-(byte)(VIDEO_TICK-t)))return 1;
    }
    return 0;
}
static void climb(void){
    stamp(0x7d00,0xd200,0x03a0);barsDirty=0;
    WAIT_BLANK();video_table((unsigned)RX);
    screen=11;ready=1;
    (void)play_strip(11,0x5000,1);
    stamp(0x5000,0x2400,0x2ca0);
    listen(2);listen(20);
    opening=0;screen=1;phase=0;last=VIDEO_TICK;
}

/* The gate windows are consecutive physical rows. Before moving the
   posts restore the snow hidden underneath them from the row tails. */
static void window_posts(byte room,byte x){
    unsigned base=room==2?0x0800:0x0e00;
    unsigned h=room==2?0x1000:0x0b00;
    /* $50a5 and up hold the sliding doorway. Stay beyond the
       teeth scratch area at $28a0..$53bb in the other buffer. */
    unsigned slot=room==2?0x08a0:0x24c0,save=slot;
    byte limit=room==2?156:99,j;
    if(postX==x)return;
    for(j=postX;j<=limit;j+=64){
        stamp(base+j,save,h+4);save+=4;
    }
    postX=x;
    save=slot;
    for(j=x;j<=limit;j+=64){
        stamp(save,base+j,h+4);save+=4;
        fill(base+j,0,h+3);fill(base+j+3,63,h+1);
    }
}
static void rail(byte id,byte x){
    unsigned a,b;
    byte width=id==22?160:110;
    if(id==22){
        a=0x1d00;b=0x1e00;
    }else if(id<20){
        a=0x7800;b=0x7a00;
        if(reverseGate){a+=50;b+=50;}
    }else{
        window_posts(18,x);return;
    }
    fill(a,63,0x0100+width);fill(b,56,0x0100+width);
    while(x+5<=width){
        fill(a+x,0,0x0104);fill(b+x,0,0x0104);
        *(byte*)(b+x+4)=63;x+=64;
    }
}
/* Each background row has 96 unused columns. Keep a strip of
   unobstructed sky / floor followed by the actual torii there. */
static void track_strip(unsigned base,byte height){
    unsigned h=(unsigned)height<<8;
    stamp(base+160,base,h+40);
    stamp(base+200,base+110,h+50);
}
static byte runner(byte id){
    byte *seq=(byte*)0x7ca0;
    byte kind,count,frame=0,page,start;
    int shift;
    byte at;
    picture(id==22?1:id<20?16:18);
    if(id<20){
        track_strip(0x0800,23);
        track_strip(0x7700,5);
        track_strip(0x5000,39);
        /* These five shared shadow rows are scanned from $9800. */
        stamp(0x4b00,0x9800,0x05a0);
    }else if(id!=22){
        /* Room 18 has 23 unique static rows including the lower
           threshold. The right 57 columns and 34 columns of plain
           wall, window and floor fit in their invisible row tails. */
        stamp(0x08a5,0x0800,0x1722);
        stamp(0x08c7,0x0867,0x1739);
        stamp(0x50a5,0x5000,0x2c22);
        stamp(0x50c7,0x5067,0x2c39);
    }
    bank_stamp((unsigned)seq,sets[id],0x0148);
    kind=seq[0];count=seq[2];
    health(seq[1],1);
    screen=id;seq+=3;
    at=VIDEO_TICK;
    do{
        page=frame&1?36:80;
        if(id==22){
            fill((unsigned)page<<8,0,0x1fa0);
            fill(((unsigned)page<<8)+0x1f00,42,0x0da0);
        }else if(id<20){
            fill((unsigned)page<<8,0,0x1f6e);
            fill(((unsigned)page<<8)+0x1f00,42,0x086e);
            stamp(((unsigned)page<<8)+110,0x50c8-frame*2,0x2732);
        }else{
            unsigned base=(unsigned)page<<8;
            fill(base,0,0x2067);
            fill(base+0x2000,6,0x0c67);
            stamp(base+103,0x50c7-frame*2,0x2c39);
        }
        shift=(int8_t)seq[1];
        fill(((unsigned)page<<8)+0x264b+shift,0,0x0114);
        paint(shift,0x8300+kind*110+2*seq[0],page);
        if(frame){
            byte delay=seq[-1],spent=VIDEO_TICK-at;
            if(delay>spent&&waiting(delay-spent))return 1;
        }
        /* The first rail belongs to the hidden scene. Building it
           inside blank steals the start of the following scan. */
        if(!frame)rail(id,16);
        if(frame&&id!=22){
            /* Chase the beam after the sky and before the next flip.
               Freeze Fuji and scroll roof, posts and shadows together. */
            byte scan;
            do{scan=*(volatile HOT byte*)9;}while((scan&1)||scan<120||scan>148);
            if(id<20){
                stamp(0x086e,0x08c8-frame*2,0x1732);
                stamp(0x776e,0x77c8-frame*2,0x0532);
            }else{
                stamp(0x0867,0x08c7-frame*2,0x1339);
                /* Rows 102..110 follow the fighters. Wait until the
                   beam has passed them. Leave blank for the window
                   posts, which must finish before row 30. */
                do{scan=*(volatile HOT byte*)9;}while(!(scan&1)&&scan<222);
                stamp(0x1b67,0x1bc7-frame*2,0x0439);
            }
        }
        WAIT_BLANK();
        /* Charge a late footfall against the next hold. Indoor guard
           shots reserve one refresh in each step for the shared rows. */
        if(frame&&(id==20||id==21))at+=seq[-1]+1;
        else at=VIDEO_TICK;
        if(frame&&id<20)stamp(0x986e,0x4b6e -frame*2,0x0532);
        if(frame)rail(id,(16+frame*2)&63);
        if(!frame){
            video_table((unsigned)RX);
            stamp(0x7d00,0xd200,0x03a0);
            entering=0;
        }
        front=page==80;
        bank_stamp(0x174,page==36?buffer0:buffer1,id<20?0x014e:0x0158);
        opening=frame+1;ready=1;start=VIDEO_TICK;
        if((frame&3)==(id==22))listen(21);
        if(frame+1==count&&seq[2]>(byte)(VIDEO_TICK-start)&&waiting(seq[2]-(byte)(VIDEO_TICK-start)))return 1;
        seq+=3;
    }while(++frame<count);
    return 0;
}
static byte film(byte id){
    byte result=0;
    if(id==15){
        result=tale();hide();
        stamp(0x9d00,0x08a0,0x0560);stamp(0x9d60,0x0da0,0x0540);
        return result;
    }
    opening=scrollY=0;
    if(id>=16&&id<=22){
        result=runner(id);
        opening=0;
        return result;
    }
    hide();
    screen=id;
    if(id==14){
        expand(sets[14],0x800);page(8);
        opening=1;ready=1;listen(0);listen(20);
    }else if(id==6){
        lettering(ENDING,1);WAIT_BLANK();video_table(0xd0a0);
        opening=1;ready=1;listen(15);
        hide();stamp(0x9d00,0x08a0,0x0560);stamp(0x9d60,0x0da0,0x0540);
    }else{
        if(id==8||id==9)listen(20);
        if(id==23)screen=15;
        expand(sets[id],0x800);
        WAIT_BLANK();video_table(0x800);ready=1;
        result=play_strip(id,0x4200,id==23?233:1);
        if(id==23){
            hide();
            expand(sets[15],0x800);WAIT_BLANK();video_table(0x800);
            ready=1;(void)play_strip(15,0x4200,287);
            WAIT_BLANK();video_table(0x4200);
            (void)play_strip(1,moves[1],320);
        }
    }
    ready=0;opening=0;screen=id;
    return result;
}
