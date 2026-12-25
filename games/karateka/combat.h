/* Shared structured translation. State indices correspond to the original
   zero page. Host verification substitutes a copy of it at each entry. */
#ifndef KARATEKA_COMBAT_H
#define KARATEKA_COMBAT_H
#include <stdint.h>

/* $6540..$6756. $20..$2F is the working fighter, selected by the caller. */
static void command(uint8_t cmd)
{
    uint8_t lo=WORK(0x20),hi=WORK(0x21),move=WORK(0x29),legs=WORK(0x25);
    uint8_t start=0;
    if(!WORK(0x2f)){
        if(cmd==0xd1){
            if(WORK(0x2a)&128){
                if(hi==6||hi==29)WORK(0x21)=28;
            }else if(hi==6||hi==28)WORK(0x21)=29;
        }else if(cmd==0xd7){
            if(WORK(0x24)>=5){WORK(0x24)=0;goto walk;}
            if(lo==22){
                WORK(0x24)=1;
                if(WORK(0x26)==57||WORK(0x26)==13){
                    WORK(0x26)=WORK(0x26)==57?11:55;
                    WORK(0x25)=11;
                    goto punched;
                }
            }
            if(hi!=6&&hi!=28&&hi!=29)goto walk;
            if(lo==6){WORK(0x24)=0;start=10;goto punch;}
            WORK(0x24)=WORK(0x28)=1;
            WORK(0x26)=56;
            if(WORK(0x22)==K(0x62))K(0x47)=128;
        }else if(cmd==0xc5){
            if(lo==6)start=7;
            else if(lo==1&&WORK(0x24)<3){
                WORK(0x24)++;
                WORK(0x25)=WORK(0x26)=1;
                goto kicked;
            }else if(lo==27&&!(WORK(0x27)&128))start=255;
            else goto walk;
            WORK(0x25)=WORK(0x26)=start;
            WORK(0x27)=WORK(0x28)=1;
            WORK(0x24)=0;
kicked:
            if(WORK(0x22)==K(0x62))K(0x46)=128;
            return;
        }
    }
    if(cmd==0xc6){
        if(lo>=14&&lo<20)return;
        if((WORK(0x22)==K(0x62))!=((WORK(0x22)^K(0x50))&1))WORK(0x22)-=WORK(0x2c);
        start=32;
        goto punch;
    }
    if(cmd==0x9b){
        if(WORK(0x2f)){
            if(lo!=7||hi!=7)goto walk;
            WORK(0x27)=WORK(0x28)=1;
            WORK(0x25)=WORK(0x26)=17;
        }else{
            if(lo!=6)goto walk;
            WORK(0x27)=WORK(0x28)=255;
            WORK(0x25)=WORK(0x26)=21;
        }
        WORK(0x2f)^=255;
        if(WORK(0x22)==K(0x62))K(0x46)=128;
    }else if(WORK(0x2f)&&cmd==0xc2&&lo==7&&hi==7){
        start=22;
        goto punch;
    }
walk:
    if(WORK(0x2f)){
        if(lo==7){
            if(move&&!(move&128)){
                WORK(0x27)=WORK(0x28)=1;WORK(0x25)=63;WORK(0x26)=42;
            }
        }else if(lo==35){
            if(move!=1){WORK(0x25)=73;WORK(0x26)=52;}
        }else if(WORK(0x25)==73){WORK(0x25)=65;WORK(0x26)=44;}
    }else if(move){
        if(lo==6){
            WORK(0x27)=move;WORK(0x25)=move&128?61:55;
        }else if(lo>=23 && legs<63){
            if(legs==57)WORK(0x25)=44;
            else if(legs==59)WORK(0x25)=51;
            else WORK(0x27)=move;
        }
    }
    return;
punch:
    WORK(0x25)=WORK(0x26)=start;
    WORK(0x27)=WORK(0x28)=1;
punched:
    if(WORK(0x22)==K(0x62))K(0x47)=128;
}

/* $6C95. The generator also advances on noncombat frames in the caller. */
static uint8_t roll(void){
    uint8_t seed=K(0x48);
    seed+=(uint8_t)(seed<<4)+161;
    K(0x48)=seed;
    return seed;
}

static void choose_height(void){
    uint8_t v=roll();
    if(K(0x4d)==1)WORK(0x2a)=v>=128?255:0;
    else WORK(0x2a)=v<85?255:v<170?0:1;
}

/* $6B00..$6CA3. ai points at the current overlay's $BFE1.
 */
static void guard_command(const uint8_t *ai,const uint8_t *limit,uint8_t initial_x){
    uint8_t d=K(0x33),x=WORK(0x22),cmd=0,r;
    if(K(0x60)==19){
        if(K(0x4d))goto idle;
        WORK(0x29)=0;command(WORK(0x2f)?WORK(0x2f):0x9b);return;
    }
    if(WORK(0x2f)){
        if(K(0x30)){
            if((uint8_t)(x-(K(0x62)>=18?6:0))>=45 ||
               (K(0x4b)!=K(0x4c)&&(K(0x52)>=128||K(0x52)<49))){
                if(K(0xd0)>=3)return;
                WORK(0x29)=1;command(1);return;
            }
            WORK(0x29)=0;command(0x9b);return;
        }
        if(x>=40)return;
        if(d<13||!K(0x6f))command(0x9b);
        else if(K(0x65)==26)command(0xc2);
        return;
    }
    if(!K(0x5d))goto idle;
    if(K(0x6f)){
        if(d>=8)goto approach;
        d=initial_x; /* X from $6B00 is not changed on this route. */
        goto kick;
    }
    if(d>=12)goto approach;
    if(d<7)d=7;
    r=roll();
    if(r>=ai[d])goto recover;
    if(K(0x4d)&&x>=32&&x<39){
        if(r>=ai[d+10]){
            WORK(0x2a)=0;command(0xc5);return;
        }
    }else{
        if(r>=ai[d+5])goto kick;
        if(r>=ai[d+10]){
            if(roll()>=K(0xd8))goto recover;
            choose_height();
            d=K(0x4d); /* $6C74 also changes the next recovery lookup. */
            if(WORK(0x26)==13&&K(0x4d))WORK(0x2a)=0;
            if(WORK(0x20)!=22&&(WORK(0x20)!=6||WORK(0x21)!=6))goto recover;
            WORK(0x29)=0;command(0xd7);return;
        }
    }
    if(roll()>=K(0xd9)||WORK(0x20)!=6)goto recover;
    goto approach;
kick:
    if(roll()>=K(0xd7))goto recover;
    choose_height();
    command(0xc5);return;
recover:
    if(WORK(0x25)==3){
        cmd=roll()<ai[17+d];
        WORK(0x29)=cmd;
        goto restrict_position;
    }
idle:
    WORK(0x2a)=WORK(0x29)=0;
    command(0);return;
approach:
    cmd=WORK(0x29)=WORK(0x2a)=1;
restrict_position:
    if(!K(0x44)&&limit[K(0xd0)]>=x)WORK(0x29)=0;
    command(cmd);
}

/* $7366..$747F. The effective reach depends on the pose of the target.
   Values 1..4 are consumed by the original hit and recovery routines. */
static uint8_t strike(uint8_t attack,const uint8_t *range){
    uint8_t reach,d=K(0x33),type;
    if(!K(0x5e)){
        if(K(0xd0)<3 || K(0x62)<29 || K(0x62)>=32 || !K(0x84) || attack>=6)return 0;
        K(0x43)=1;
        if(attack>=3)return 0;
        K(0x4e)=1;K(0xba)=30;K(0x84)=0;K(0x83)=2;K(0xc5)++;
        return 255;
    }
    type=range[26+K(0x32)];
    if(attack>=6&&attack!=255){
        uint8_t step=K(0x60)<23?0:K(0x60)-23;
#if RESIDENT
        return (uint8_t)(fists[type]+fists[10+step])==d;
#else
        return (uint8_t)(range[0x146+type]+range[0x150+step])==d;
#endif
    }
    K(0x80)=type;
    reach=range[K(0x32)];
    if(reach>d){
        if(K(0xa3))return 4;
        if(d<5&&K(0x60)!=7){
            K(0x62)-=2;
            if(K(0x6f))return 4;
            reach=0;
        }
    }
    if(attack==255)return 0;
    if(reach!=d){
        reach+=2;
        if(reach<d)return 0;
#if RESIDENT
        if(reach==d)return contacts[type+(attack==1?10:attack<3?0:40)];
#else
        if(reach==d)return range[type+(attack==1?62:attack<3?52:92)];
#endif
    }
    if(attack<3)return 3;
#if RESIDENT
    return contacts[type+(attack==5?30:20)];
#else
    return range[type+(attack==5?82:72)];
#endif
}
#endif
