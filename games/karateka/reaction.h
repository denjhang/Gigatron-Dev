/* Shared with the replay verifier. $7006-$72c9 and $0bc1-$0c20. */
static void distance_to(uint8_t body){
    K(0x32)=body_map[body];
    K(0x33)=K(0x4b)!=K(0x4c)&&(K(0x52)<49||K(0x52)>=128)?255:K(0x72)-K(0x62);
}

static void select_actor(uint8_t offset){
    copy_fighter(&WORK(0x20),&K(offset));
    distance_to(K(offset^16));
}

static void advance(void){
#if RESIDENT
    advance_fighter((Fighter*)&WORK(0x20),K(0x33),&K(0x45),animation,travelMotion,armMotion);
#else
    advance_fighter((Fighter*)&WORK(0x20),K(0x33),&K(0x45),animation,animation+96,animation+190);
#endif
}
static void recoil(uint8_t hit){
    uint8_t lo=WORK(0x20),next=93;
    if(hit==1)return;
    if(hit==255 || (lo>=7&&lo<=8) || (lo>=11&&lo<=13) || lo>=34){
        if(hit!=255&&K(0x62)!=WORK(0x22))return;
        K(0xb6)=K(0x5d)=0;
        if(hit==4){K(0x42)=1;K(0x40)--;K(0x7a)=0;}
        command(0xc6);
        return;
    }
    if((lo>=2&&lo<=4)||(lo>=14&&lo<=22)){
        WORK(0x25)--;WORK(0x26)--;WORK(0x24)=10;
        return;
    }
    if(lo==33||lo==23||lo==24){
        WORK(0x25)=79;WORK(0x27)=1;
        if(lo==33)WORK(0x22)-=2*WORK(0x2c);
        return;
    }
    if(lo<=1 || lo==5 || lo==9 || lo==10){
        WORK(0x26)=57;WORK(0x28)=1;
        if(lo<=1)next=88+lo;
        else WORK(0x2f)=0;
    }else if(lo>=25&&lo<=30){
        if(lo==26||lo>=29)WORK(0x22)-=WORK(0x2c);
        if(lo==30)WORK(0x22)-=WORK(0x2c);
        next=lo<=26?87:lo<=28?88:89;
    }
    WORK(0x25)=next;WORK(0x27)=255;
}

static void side(uint8_t actor){
    uint8_t d=48-K(0x52)+K(actor+2);
    if(d<5||d>=251)K(actor==0x60?0x4c:0x4b)=d<128;
}

static void reaction(void){
    uint8_t i,actor,hit;
    if(K(0x40)<128&&K(0x70)==19&&K(0x4d)!=5)return;
    for(i=0;i<2;++i){
        hit=K(0x40+i);
        if(!hit)continue;
        actor=i?0x70:0x60;
        K(0x42+i)=0;
        select_actor(actor);
        if(hit!=4){
            if(K(0xb6+i)){
                K(0x5b+i)=0;
                if(!--K(0xb6+i))K(0x5d+i)=0;
            }
            K(0x42+i)=1;
            if(!K(0x5d+i)){
                if(i||K(0x4d)==1){K(0xba)=i?30:40;K(0x4e)=1;}
                command(0xc6);
                if(!i&&hit==136&&K(0x4d)!=1)WORK(0x22)=29;
                goto move;
            }
        }
        if(i&&K(0x5a))return;
        if(!i&&hit==136&&WORK(0x2f)){
            WORK(0x22)=30;WORK(0x27)=WORK(0x28)=1;
            WORK(0x25)=76;WORK(0x26)=52;
        }else recoil(hit);
move:
        advance();
        side(actor);
        copy_fighter(&K(actor),&WORK(0x20));
    }
}

static void regenerate(void){
    uint8_t i;
    for(i=0;i<2;i++){
        if(++K(0x5b+i)<K(0xb8+i))continue;
        if(K(0x5d+i)){
            if(K(0xb6+i)!=K(0xb0+i))K(0xb6+i)++;
            else if(!i)K(0xb8)=30;
        }
        K(0x5b+i)=0;
    }
}
