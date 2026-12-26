/* Campaign and controller. The vCPU and the headless tests share this file. */
#include "motion.h"
#define STANCE (buttonA|buttonB)
#ifndef HOT
#define HOT
#endif
volatile HOT uint8_t stage,demo,style,guardVisible,encounter,state;
#if RESIDENT
/* The prologue scroll table has expired by new_game(). The ending
   scroll uses these bytes again after the last combat tick. */
#define zp ((uint8_t*)0xd000)
#else
static uint8_t zp[256];
#endif
#define K(i) zp[i]
/* The 16-byte working copy is private to the active fighter. Keeping it
   on the vCPU zero page allows direct byte operations in both turns. */
#if CARD
extern HOT uint8_t working[16];
#define WORK(i) working[(i)-0x20]
#else
#define WORK(i) K(i)
#endif
#include "combat.h"
#include "reaction.h"
static HOT uint8_t parity,delay,elapsed,passing;
static unsigned cliffFrame,padRun;
static uint8_t padCount,approaching;
#ifdef HOST
/* Raw Apple keyboard captures exercise the source latch, not the GT pad. */
static uint8_t appleKeyboard;
#define LATCH_RUN (demo||appleKeyboard)
#else
#define LATCH_RUN demo
#endif
volatile uint8_t padMove;

enum { DUEL, DOWN, TRAVEL, GATE, DOOR, HAWK, PRINCESS, LOST };

/* $3e, $b0, $d7..$d9 from each new opponent. $b1 is 28 minus $b0. */
static const uint8_t opponents[]={
    0,14,224,224,255, 1,13,232,224,224, 2,12,48,255,192, 3,11,255,48,160,
    4,10,248,232,128, 5,9,255,232,80, 5,9,255,232,80,
    1,12,240,240,192, 2,11,32,255,160, 3,10,248,255,128, 4,9,255,32,96, 5,8,255,255,64,
    3,10,224,224,224, 4,9,240,240,160, 5,8,255,240,112, 6,7,255,255,64,
    6,23,255,255,64, 7,8,255,255,255
};
static const uint8_t heights[]={108,121,130,108};

static void reset_man(uint8_t player,uint8_t pos){
    uint8_t off=player?0x60:0x70,i;
    for(i=0;i<16;i++)K(off+i)=0;
    K(off)=K(off+1)=7;
    K(off+2)=pos;
    K(off+12)=player?1:255;
    K(off+15)=255;
}

static void start_encounter(uint8_t n){
    const uint8_t *p=opponents+5*n;

    if(n==17)K(0x48)=51;
    encounter=n;
    stage=K(0xd0)=n<7?1:n<12?2:n<17?3:4;
    style=1+(K(0x3e)=p[0]);
    K(0xd7)=p[2];K(0xd8)=p[3];K(0xd9)=p[4];
    K(0xb0)=p[1];K(0xb1)=28-p[1];
    if(n!=16)K(0xb6)=K(0xb0);
    K(0xb7)=K(0xb1);
    K(0x5b)=K(0x5c)=0;
    K(0xb8)=K(0xb9)=30;
    K(0x30)=n==0?0:n<7||(n>7&&n<12)?1:2;
    K(0x44)=n==17?4:n==0||(n>=7&&n<=12)?0:n<7?1:n-11;
    K(0x4b)=K(0x4c)=K(0x4e)=K(0x84)=K(0x5a)=0;
    K(0x52)=stage==1?48:224;
    K(0x4d)=n==17?1:n==16?5:0;
    K(0x5d)=K(0x5e)=1;
    K(0x46)=K(0x47)=0;
    state=DUEL;guardVisible=1;
    elapsed=parity=delay=passing=0;
#ifdef HOST
    /* The pose test starts directly at the bird. On the cartridge it
       enters through the final door, retaining the live guard state. */
    if(n==16){
        K(0x90)=K(0x98)=1;K(0x92)=16;
        K(0xa5)=2;K(0xb9)=255;K(0xb8)=2;
        state=HAWK;guardVisible=0;
        return;
    }
#endif
    reset_man(1,n==0?11:10);
    reset_man(0,n==0?48:n<12?35:33);
    K(0x50)=n==0;
    if(!n){K(0x5b)=K(0x5c)=1;K(0x89)=7;K(0x48)=70;K(0x6a)=K(0x6b)=K(0x7b)=255;K(0x51)=254;K(0x53)=0;}
    if(n==7){
        /* $B700..$B7CD. One hidden B7D6 before the first page flip. */
        cliffFrame=CLIFF_INPUTS;
        K(0x48)=88;K(0x51)=17;K(0x52)=K(0x53)=K(0x35)=K(0x82)=0;
        K(0xa7)=116;K(0xa8)=K(0xa9)=K(0xaa)=K(0x97)=0;
        K(0x90)=5;K(0x91)=48;K(0x92)=16;K(0x94)=80;K(0x96)=1;
        K(0xa4)=K(0xa5)=2;K(0x89)=K(0x98)=7;K(0x8b)=15;
        K(0x64)=1;K(0x6a)=K(0x6b)=255;
        K(0x5b)=21;K(0x5c)=22;
        K(0x72)=49;
        select_actor(0x70);WORK(0x29)=1;command(1);advance();
        copy_fighter(&K(0x70),&WORK(0x20));
    }
    if(n==12){
        /* $B7AB/$B7C0: x=$41, one hidden update before flip 7. */
        K(0x48)=40;K(0x51)=17;K(0x52)=K(0x53)=K(0x82)=0;
        K(0x64)=1;K(0x6a)=255;K(0x72)=65;
        K(0x90)=5;K(0x91)=80;
        K(0x5b)=23;K(0x5c)=2;
    }
    if(n==17){
        K(0x50)=0;K(0x60)=K(0x61)=6;K(0x6f)=0;K(0x62)=21;
        K(0x70)=K(0x71)=5;K(0x7f)=0;K(0x72)=32;
        K(0x75)=K(0x76)=8;K(0x77)=K(0x78)=1;
    }
}

static void new_game(uint8_t autoPlay){
    uint8_t j;
    for(j=0;j<255;j++)K(j)=0;
#if CARD
    for(j=0;j<16;j++)working[j]=0;
#endif
    demo=autoPlay;cliffFrame=padRun=padCount=padMove=approaching=0;
    start_encounter(0);
}

/* Gate mechanism at $B8F3, $BA5A in the second combat overlay. */
static void gate(void){
    uint8_t x=K(0x62),y=K(0xa7),v=K(0xa8);
    if(K(0xaa)){
        if(!--K(0xaa))K(0xa8)=255;
    }else if(!K(0xa9)&&!v&&!(x>=30&&x<34)&&!(x>=29&&!K(0x5e)&&(K(0x65)==2||K(0x60)==22))){
        return;
    }else{
        if(!v&&!K(0xa9))K(0xa9)=3;
        if(K(0xa9)||v<128){
            v+=2*K(0xa9);K(0xa9)++;
        }
        y+=v;
        if(y<116){y=116;v=0;}
        if(y>=160){v=K(0xa9)=0;y=160;K(0xaa)=20;K(0x43)=1;}
        K(0xa8)=v;K(0xa7)=y;
    }
    if(x>=31&&x<34&&K(0xa9)&&y>=130){
        /* $B97B..$B9AA pushes the hero down two animation cells.
           The last one or two pips drain while the gate stays closed. */
        K(0x5d)=0;
        select_actor(0x60);
        command(0xc6);advance();advance();WORK(0x22)=33;
        copy_fighter(&K(0x60),&WORK(0x20));
        K(0xb6)=K(0xb6)<3?1:2;K(0x5b)=0;K(0xb8)=4;
    }else if(x>=30&&x<33&&(!K(0xa8)||K(0xa8)==255)&&y>=124)K(0x40)=136;
}

/* Falcon dive, retreat, collision and animation from $A806 and $A9D7. */
static void hawk(void){
    uint8_t x=K(0x62),pose=K(0x60),frame;
    if(!K(0x98)&&state==HAWK){if(!parity)start_encounter(17);return;}
    if(K(0x90)){
        K(0x91)=39+(K(0x50)&1);
        K(0x93)=heights[K(0x48)&3];K(0x94)=254;
        K(0x90)=K(0x95)=K(0x96)=0;
        K(0xa4)=K(0xa5);
        if(K(0x92)>9)K(0x92)--;
    }else if(!K(0x5e)&&state==HAWK){
        if(K(0x95)<12){K(0x95)=12;K(0x91)--;}
        else if(K(0x95)<14)K(0x95)++;
        else if(K(0x98)){K(0x98)=0;K(0x90)=30;}
        return;
    }else if(K(0x96)){
        K(0x94)=stage==2?2:4;K(0x91)+=4;K(0x96)=0;
    }else{
        K(0x91)+=K(0x94);
        if(K(0x94)==254&&x+5>=K(0x91)){
            if(x+2<K(0x91)&&(pose==22||(pose>=2&&pose<5))&&
               heights[(uint8_t)(K(0x6a)+1)]==K(0x93)){
                K(0x97)=K(0x96)=K(0x43)=1;
                K(0x5c)=0;
                if(state==HAWK&&!--K(0xb7))K(0x5e)=0;
            }else if(x+1>=K(0x91)){
                K(0x40)=K(0x97)=2;
                K(0x91)+=2;
                if(!--K(0xa4))K(0x96)=1;
            }
        }
        if(stage==2){
            if(K(0x97)|| (K(0xa4)<K(0xa5)&&K(0x94)==254)){
                K(0x4e)=1;K(0xba)=K(0x97)==1?6:5;
            }
            if(K(0x91)>=44){
                K(0x90)=(K(0x48)&31)+K(0x92)+1+(K(0x97)==1?50:0);
                K(0x89)=25;
            }
        }else if(K(0x91)>=44)K(0x90)=1;
    }
    if(K(0x90))return;
    frame=K(0x95)+1;
    if(K(0x94)==254&&K(0x91)<=x+7)frame=frame<4?3:frame>=6?4:frame;
    else if(frame>=3)frame=0;
    K(0x95)=frame;
}

#ifdef HOST
static uint8_t tactic[18]={2,2,2,2,2,2,2,1,1,15,1,11,11,15,1,15,2,0};
static uint8_t controller_move(void){
    uint8_t x=K(0x62),d=K(0x72)-x;
    switch(state){
    case DUEL:
#ifdef HOST
        if(!encounter&&K(0x6f)&&d>18)return buttonRight;
#endif
        if(K(0x6f))return STANCE;
#ifdef HOST
        if(d>(stage==1||stage==4?11:10)+(int)(tactic[encounter]%5)-2)return buttonRight;
        return (tactic[encounter]<15?buttonA:buttonB)|
            ((tactic[encounter]/5)%3==1?buttonUp:(tactic[encounter]/5)%3==2?buttonDown:0);
#else
        /* The Akuma duel follows the complete recording
           through the falcon's defeat. Only this duel needs a policy. */
        if(d>combat_range[17])return buttonRight;
        return attack_keys[17];
#endif
    case HAWK:
        if(K(0x6f))return STANCE;
#ifndef HOST
        return 0;
#else
        if(K(0x94)==254&&K(0x91)>x+5&&K(0x91)<=x+11)
            return buttonB|(K(0x93)==108?buttonUp:K(0x93)==130?buttonDown:0);
        return 0;
    case GATE:
        if(K(0x6f))return buttonRight;
        if(K(0xa8)==255&&K(0xa7)<=135)return STANCE;
        if(K(0xa7)>116||K(0xa9)||K(0xaa))return 0;
        return x<27||(x<29&&K(0x60)==6)?buttonRight:buttonA;
    case DOOR:
        if(K(0x6f))return STANCE;
        return x<27||(x<29&&K(0x60)==6)?buttonRight:buttonA;
    case TRAVEL:
#endif
    case PRINCESS:
        return K(0x6f)?buttonRight:STANCE;
    }
    return 0;
}

static uint8_t controller(void){
    uint8_t move;
    /* Apple II keyboard latch per interactive flip. Live play never
       consults this stream. Repeated flips with no input are significant. */
    if(stage<=3&&cliffFrame<PALACE_INPUTS){
        if(!cliffFrame)return 0;
        if(!padCount){
#ifdef HOST
            move=cliffKeys[padRun++];
#else
            bank_stamp(0x7ca0,cliffKeys+padRun++,0x0101);
            move=*(uint8_t*)0x7ca0;
#endif
            padCount=1+(move>>3);
            padMove=cliffButtons[move&7];
        }
        padCount--;
        return padMove;
    }
    move=controller_move();
    if(move==STANCE&&!K(0x6f)&&K(0x60)!=6)return 0;
    return move;
}

#else
/* RLE of physical switches. No actor or enemy state is injected. */
static uint8_t controller(void){
#if RESIDENT
    if(padCount==128){padCount=0;return padMove=0;}
#endif
    if(!padCount){
        uint8_t move;
        if(padRun>=LESSON_RUNS)return padMove=0;
        bank_stamp(0x7ca0,cliffKeys+padRun++,0x0101);
        move=*(uint8_t*)0x7ca0;
#if RESIDENT
        padCount=(move&128)+1+((move>>4)&7);
#else
        padCount=1+(move>>4);
#endif
        padMove=cliffButtons[move&15];
    }
    padCount--;
    return padMove;
}
#endif

static void player_input(uint8_t mask,uint8_t pressed){
    uint8_t cmd=0;
    select_actor(0x60);
    /* A running stride only branches to the stop at pose 35. Reserve
       the remaining stride and the stance animation before contact.
       The attract recording already supplies its own stance changes. */
    /* Keep short, deliberate steps available after releasing Right. */
    if(!(mask&buttonRight))approaching=0;
    if(state==DUEL){
        if(WORK(0x2f)){
            if(!LATCH_RUN&&((mask&buttonRight)||WORK(0x29)==1)&&
               (K(0x33)<=18||encounter==11||(stage==2&&K(0x90)<=5))){
                approaching=1;
                K(0x46)=255;
            }
        }else if((stage==2&&K(0x33)<7)||
                 (K(0x33)<=8&&(mask&STANCE)&&(stage==2||!LATCH_RUN))||
                 (approaching&&(K(0x33)<=9||(encounter==11&&K(0x62)>=25))))
            mask&=~buttonRight;
    }
    if(mask&buttonRight)WORK(0x29)=1;
    else if(mask&buttonLeft)WORK(0x29)=255;
    else if(!LATCH_RUN||!WORK(0x2f))WORK(0x29)=0;
    if(((mask&STANCE)==STANCE&&((pressed&STANCE)||(stage==3&&(state==TRAVEL||state==HAWK))))||
       (WORK(0x2f)&&K(0x46)==255)){
        WORK(0x29)=0;
        if(WORK(0x2f))K(0x46)=255;
        cmd=0x9b;
    }
    else if((mask&STANCE)==STANCE)cmd=0;
    else if(!WORK(0x2f)&&!WORK(0x29)&&(state==DUEL||state==GATE||state==HAWK)){
        /* $6EAF checks an outstanding punch before reading another key.
           Preserve its height until $6540 actually starts the attack. */
        if(K(0x47)==255)cmd=0xd7;
        else if(mask&buttonB){
            WORK(0x2a)=(mask&buttonUp)?255:(mask&buttonDown)?1:0;
            K(0x47)=255;cmd=0xd7;
        }else if(K(0x46)==255)cmd=0xc5;
        else if(mask&buttonA){
            WORK(0x2a)=(mask&buttonUp)?255:(mask&buttonDown)?1:0;
            K(0x46)=255;cmd=0xc5;
        }
    }else if(mask&(buttonA|buttonB)){
        WORK(0x2a)=(mask&buttonUp)?255:(mask&buttonDown)?1:0;
        cmd=WORK(0x2f)?(mask&buttonA?0x9b:0xc2):mask&buttonA?0xc5:0xd7;
    }
    if(stage<=3&&state==DOWN){
        if(K(0x70)!=19||K(0x88)){WORK(0x29)=0;command(0xd1);}
        else if(WORK(0x21)==28||WORK(0x21)==29){WORK(0x21)=6;K(0x46)=K(0x47)=0;}
    }else if(state==GATE&&K(0x62)>=34){WORK(0x29)=1;command(0);}
    else if(K(0x5d))command(cmd);
    advance();
    if(stage==2&&!K(0x5d)&&K(0xa7)>=130)advance();
    copy_fighter(&K(0x60),&WORK(0x20));
    if(K(0x62)<3+(K(0x50)&1)||K(0x62)>200)K(0x62)=3+(K(0x50)&1);
}

/* First cliff camera ($B289..$B3DE). One HGR column is seven dots.
   Pan accelerates while running. Both fighters move with the camera. */
static void cliff_scroll(void){
    int v=(int8_t)K(0x53),a=K(0x50),p=K(0x62);
    uint8_t end=stage==1?27:stage==2?28:224;
    if(p==15||(p>15&&K(0x52)==end&&!a)||(p<15&&K(0x52)==(stage==1?11:0)&&!a)){K(0x53)=0;return;}
    if(p>15){
        int limit=K(0x6f)?(K(0x65)>=66&&K(0x65)<74?-10:-6):-4;
        if(v!=limit)v=v<limit?v+2:(v<0?limit-2:v-2);
    }else if(v<4)v+=2;
    if(stage==2&&!K(0x52)&&v>=0)v=a=0;
    a+=v;
    while(a<0){
        a+=7;K(0x62)--;K(0x72)--;K(0x52)--;
        if(--K(0x51)==247)K(0x51)=stage==3?49:39;
        if(K(0x52)==end-1){K(0x52)++;K(0x51)++;K(0x62)++;K(0x72)++;a=0;if(stage==1)v=0;break;}
        if(stage!=1)--K(0x91);
    }
    if(a>=7){a-=7;K(0x62)++;K(0x72)++;K(0x52)++;if(++K(0x51)==40)K(0x51)=stage==3?238:248;if(stage!=1)++K(0x91);}
    if(stage==2){if(!K(0x52)&&v>=0)a=0;}
    else if(stage==1&&!K(0x44)&&K(0x52)>=48){K(0x52)=48;a=1;v=0;}
    if(stage==1&&K(0x52)==11&&v>=0)a=v=0;
    K(0x50)=a;K(0x53)=v;
}

/* $B832..$B84F and $B40C. The guard cut restores the player's
   camera and animation cursors. Only the guard is reinitialised. */
static void next_cliff_guard(void){
    const uint8_t *p=opponents+5*(++encounter);
    style=1+(K(0x3e)=p[0]);
    K(0xd7)=p[2];K(0xd8)=p[3];K(0xd9)=p[4];
    K(0xb7)=K(0xb1);
    if(stage==1)K(0x5b)=0;
    else{
        K(0x30)=1;
        K(0x90)=(K(0x48)&31)+K(0x92)+(K(0x52)>=85);
    }
    K(0x82)=K(0x46)=K(0x47)=0;
    K(0x85)=14;K(0x89)=25;
    K(0x5e)=K(0x4b)=guardVisible=1;
    K(0x70)=K(0x71)=7;
    K(0x72)=K(0x52)+(stage==2?(!K(0x52)||K(0x52)>=85?-25:19):(K(0x4c)?20:-24));
    if(stage==2)K(0x4b)=0;
    K(0x75)=K(0x76)=K(0x77)=K(0x78)=K(0x79)=K(0x7a)=K(0x7b)=K(0x7d)=0;
    K(0x7c)=K(0x7f)=255;
    state=DUEL;
    if(!K(0x4c)&&(encounter==1||encounter==4))parity^=1;
}

/* $B4BB. In the tracking shot the guard runs ten HGR dots each
   flip. Restore the saved camera but retain the distance covered. */
static void pursue(void){
    uint8_t a=K(0x50),odd=K(0x72)&1,n=K(0x85),saved=K(0x72);
    passing=1;
    if(n>=7)K(0x85)=n-2;
    select_actor(0x70);
    WORK(0x22)=24+odd;
    do{
        command(0);advance();
        a+=10;
        while(a>=7){a-=7;WORK(0x22)++;saved--;}
        parity^=1;
        if(n)n--;
    }while(n||((a^K(0x50))&1)||((WORK(0x22)^odd)&1));
    copy_fighter(&K(0x70),&WORK(0x20));
    K(0x72)=(saved&254)+odd;
    K(0x46)=K(0x47)=0;
    K(0x89)=25;K(0x8b)=15;
}

static void tick(uint8_t mask,uint8_t pressed){
    if(!encounter&&!elapsed){elapsed=1;cliffFrame=1;return;}
    if(encounter==6&&state==TRAVEL&&K(0x62)>=42)start_encounter(7);
    else if(state==GATE&&K(0x62)>=42)start_encounter(12);
    parity^=1;if(++elapsed==0)elapsed=1;

#ifdef HOST
    if(demo)mask=pressed=controller();
#else
    if(demo){
        uint8_t old=padMove;
        mask=controller();
        pressed=mask&~old;
    }
#endif
    if(stage<=3)cliffFrame++;
    if(stage==2||stage==3)K(0x48)=5*K(0x48)+13;
    if(stage==2){
        if(K(0x82)&&K(0x52)!=28){
            if(!K(0x35)){K(0x35)=1;K(0x61)=6;K(0x46)=K(0x47)=0;parity^=1;}
            else if(K(0x82)==20)next_cliff_guard();
            else K(0x82)++;
        }
        /* $B86C. The hawk and the guard advance on the same tick. */
        if(encounter>7&&K(0x52)!=28&&!K(0x82)&&K(0x90)){
            uint8_t gap=K(0x72)-K(0x62);
            if(!--K(0x90)){
                if(gap<20)K(0x90)++;
                else{
                    K(0x91)=41+(K(0x50)&1);
                    K(0x93)=heights[K(0x48)&3];K(0x94)=254;
                    K(0x95)=K(0x96)=0;K(0xa4)=K(0xa5);
                    if(K(0x92)>9)--K(0x92);
                }
            }else if(K(0x90)==K(0x92)){
                if(gap<40)++K(0x90);
                else{K(0xba)=7;K(0x4e)=1;}
            }
        }
    }
    passing=0;
    if(stage==1&&state==TRAVEL&&K(0x44)){
        if(K(0x82)==20&&encounter<6)next_cliff_guard();
        else K(0x82)++;
    }
    if(stage==1&&encounter&&state==DUEL&&!K(0x89))pursue();
    if(encounter==6&&state==TRAVEL&&K(0x62)>=36)K(0x82)=100;
    if(stage<=3&&state==DOWN&&K(0x70)==19&&K(0x60)==6&&!K(0x82)){
        K(0x88)=K(0x82)=1;K(0xb8)=2;
        if(encounter==15){K(0xb0)=23;K(0xb1)=5;K(0xb9)=255;}else if(stage==3||K(0xb0)>=(stage==1?10:9)){K(0xb0)--;K(0xb1)++;}
        if(K(0xb6)>K(0xb0)){K(0xb6)=K(0xb0);if(stage==1)K(0x5c)=0;}
    }else K(0x88)=0;
    player_input(mask,pressed);
    K(0x40)=K(0x41)=K(0x42)=K(0x43)=0;
    if(state==LOST){
        if(stage==2&&K(0x62)==33){
            gate();regenerate();
            if(!K(0x5b)&&K(0xb6)){--K(0xb6);K(0xb8)+=10;}
            if(K(0xa7)==116)delay=0;
        }else if(!--delay)stage=0;
        return;
    }
    if(stage==2&&K(0x65)==21&&K(0x5e)&&!K(0x4e)){K(0x4e)=1;K(0xba)=30;}
    if(stage==2&&K(0x52)==28){
        if(K(0x60)==41)--K(0x62);
        gate();
        if(K(0x60)==41)++K(0x62);
    }
    if((stage==2||(stage==1&&encounter))&&!K(0x4c)&&!K(0x4b)&&(uint8_t)(K(0x72)-K(0x62))>=60&&
       (uint8_t)(48-K(0x52)+K(0x72))>=80){
        if(K(0x69)==1||!--K(0x8b)){
            if(K(0x69)!=1)K(0x89)=1;
            K(0x8b)=15;
        }
        K(0x89)--;
    }
    if(stage==3&&K(0x44)==1&&!K(0xed)&&K(0x62)>=7){K(0xed)=1;K(0x72)-=2;K(0x42)=1;}
    if((guardVisible||stage==2||(stage==3&&state!=HAWK)||(stage==1&&state==TRAVEL&&(encounter||!K(0x44))))&&((stage<=2?!parity:parity)||K(0x75)>=14||!K(0x77))){
        select_actor(0x70);
        if(stage==2)K(0x4b)=K(0x4c)=0;
        if(stage==2&&K(0xa7)>=120&&WORK(0x22)>=22)WORK(0x29)=0;
#if RESIDENT
        else if(K(0x5e)||stage<=3)guard_command(guardSet[stage-1],limits,K(0x60));
#else
        else if(K(0x5e)||stage<=3)guard_command(ai+29*(stage-1),limits,K(0x60));
#endif
        advance();
        copy_fighter(&K(0x70),&WORK(0x20));
    }
    if(state==DUEL){
        distance_to(K(0x70));
        K(0xa3)=0;
        K(0x41)=strike(K(0x6b),reach);
        if(stage<=2?!parity:parity){
            distance_to(K(0x60));
            K(0xa3)=1;
            K(0x40)=strike(K(0x7b),reach);
        }
        if(stage==3)K(0x5a)=K(0x72)>=32;
        if(stage==2&&!K(0x90))hawk();
        reaction();
        if(stage==3&&!K(0x5e)&&K(0x72)>=30&&K(0x72)<40)K(0x72)=30;
        if(encounter<=12)cliff_scroll();
        if(!K(0x5e)){state=DOWN;delay=22;}
    }else if(state==DOWN){
        if(stage==2)cliff_scroll();
        if(stage<=3&&K(0x82)&&!K(0x88)){state=encounter==11?GATE:stage==3&&K(0x44)?DOOR:TRAVEL;guardVisible=0;if(stage==1&&encounter)++K(0x82);}
        else if(!--delay){
            guardVisible=0;
            if(stage==3){state=DOOR;K(0x84)=5;
                if(encounter==12)K(0x62)=5;}
            else if(stage==4){state=PRINCESS;K(0x4d)=2;K(0x39)=36;K(0x9a)=0;}
            else state=TRAVEL;
        }
    }else if(state==TRAVEL){
        if(stage==1){
            cliff_scroll();
            if(!K(0x44)&&K(0x62)>=42){
                K(0x44)=K(0x30)=1;K(0x52)=11;K(0x50)=K(0x53)=0;
                K(0x62)-=26;K(0x72)-=26;K(0x51)-=2;
                regenerate();
                player_input(mask,pressed);++K(0x82);
                parity^=1;
            }
        }else if(stage==2)cliff_scroll();
        else if(K(0x62)>=33){
            K(0x62)-=30;K(0x72)-=30;K(0x91)-=30;K(0x84)=5;
            if(++K(0x44)==1)state=DOOR;
            else{
                const uint8_t *p=opponents+5*(++encounter);
                style=1+(K(0x3e)=p[0]);
                K(0xd7)=p[2];K(0xd8)=p[3];K(0xd9)=p[4];
                reset_man(0,31);K(0x5e)=guardVisible=1;K(0xb7)=K(0xb1);K(0x82)=0;state=DUEL;
            }
        }
    }else if(state==GATE){
        if(K(0x40))reaction();
    }else if(state==DOOR){
        if(strike(K(0x6b),reach)==255){
            if(encounter==15){
                encounter=16;state=HAWK;
                K(0x4d)=5;K(0x5e)=K(0x90)=K(0x98)=1;K(0xb7)=K(0xb1);
                K(0x92)=16;K(0xa5)=2;
            }
            else state=TRAVEL;
        }else if(K(0x62)>=31){K(0x40)=136;reaction();}
    }else if(state==HAWK){
        hawk();
        if(K(0x40))reaction();
    }else if(state==PRINCESS){
        /* $B368 advances the room. $BB05 tests the princess pose from
           the preceding frame, before selecting her next pose. */
        if(K(0x44)<6){
            if(K(0x62)>=34){K(0x62)-=30;++K(0x44);}
        }else if(K(0x62)>=19&&K(0x39)!=32){
            K(0x39)=33;K(0x9a)=254;
            K(0x40)=255;reaction();K(0xba)=18;K(0x4e)=1;
        }else if(K(0x62)>=22){
            K(0x9a)=2;K(0x39)=27;stage=5;
        }else K(0x39)=K(0x6f)?32:36;
    }
    if(stage==1&&encounter){side(0x60);side(0x70);}
    regenerate();
    if(!K(0x5d)){
        if(stage==2)K(0x96)=1; /* $BA7E */
        state=LOST;delay=60;
    }
}
