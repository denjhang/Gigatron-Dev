/* Headless native rules harness. Does not link the original CPU runtime. */
#include <stdio.h>
#include <assert.h>
#include <stdint.h>
#include <stdlib.h>
#include <string.h>
#define HOST 1
#define buttonA 128
#define buttonB 64
#define buttonStart 16
#define buttonUp 8
#define buttonDown 4
#define buttonLeft 2
#define buttonRight 1
#define copy_fighter(dst,src) memcpy(dst,src,16)
#include "assets.h"
#include "world.h"

static void controller_checks(void){
    static const uint8_t buttons[]={buttonA|buttonUp,buttonA,buttonA|buttonDown,
                                     buttonB|buttonUp,buttonB,buttonB|buttonDown};
    unsigned i;
    for(i=0;i<6;i++){
        uint8_t key=buttons[i];
        new_game(0);tick(0,0);
        tick(STANCE,STANCE);
        tick(STANCE,0);tick(STANCE,0);tick(STANCE,0);
        assert(K(0x60)==6&&!K(0x6f));
        tick(0,0);
        tick(key,key);tick(key,0);tick(key,0);
        assert(K(0x6b)==i && K(0x60)==(i<3?2+i:22));
        tick(key,0);tick(key,0);
        assert(K(0x6b)==(i<3?i:i+3));
    }
    new_game(0);tick(0,0);tick(buttonB,buttonB);tick(0,0);
    assert(K(0x6f)&&K(0x60)==12);
    new_game(0);tick(0,0);tick(buttonRight,buttonRight);tick(0,0);
    assert(K(0x62)>11&&K(0x6f));
    for(i=0;i<3;i++){
        uint8_t key=i==2?STANCE:i?buttonRight:buttonLeft;
        new_game(0);tick(0,0);
        tick(STANCE,STANCE);tick(STANCE,0);tick(STANCE,0);tick(0,0);
        assert(!K(0x6f)&&K(0x62)==12);
        tick(key,key);tick(key,0);tick(key,0);tick(key,0);
        if(i==2)assert(K(0x6f)&&K(0x60)==7);
        else assert(!K(0x6f)&&(i?K(0x62)>12:K(0x62)<12));
    }
    puts("Controller: six strikes, alternate punches, stance edges, bow, run and both steps OK");
}

static void branch_checks(void){
    unsigned count;
    new_game(0);
    for(count=0;count<19;count++)tick(buttonRight,0);
    for(count=0;count<1500&&stage;count++)tick(0,0);
    assert(!stage&&state==LOST);
    new_game(0);
    start_encounter(11);
    state=GATE;guardVisible=K(0x5e)=0;
    K(0x52)=28;K(0x62)=32;K(0xa7)=116;K(0x96)=0;
    for(count=0;count<15&&state==GATE;count++)tick(0,0);
    assert(state==LOST&&K(0x96)==1);
    assert(K(0x60)==15&&K(0x62)==33&&K(0xb6)==2&&K(0xa7)==136);
    for(count=0;count<17;count++){
        tick(0,0);
        assert(K(0xb6)==(count<2?2:count<16?1:0));
        assert(K(0xa7)==160&&K(0x60)==(count?19:17));
    }
    for(;count<65;count++){assert(delay);tick(0,0);}
    assert(!delay&&K(0xa7)==116);
    new_game(0);
    start_encounter(17);
    state=PRINCESS;guardVisible=K(0x5e)=0;
    K(0x44)=6;K(0x39)=36;K(0x62)=19;
    tick(0,0);
    assert(state==LOST&&K(0x4e)&&K(0xba)==18);
    new_game(0);
    start_encounter(17);
    state=PRINCESS;guardVisible=K(0x5e)=0;
    K(0x44)=6;K(0x39)=32;reset_man(1,22);
    tick(0,0);
    assert(stage==5);
    puts("unprotected approach, gate crush, princess rejection and reunion OK");
}

static void manual_checks(unsigned ticks){
    uint8_t last=0,mask,record[259];
    unsigned i;
    FILE *f=fopen("native-route.bin","rb");
    FILE *inputs=fopen("native-inputs.bin","wb");
    assert(f&&inputs);
    new_game(0);
    for(i=0;i<ticks;i++){
        assert(fread(record,1,259,f)==259);
        mask=controller();
        fputc(mask,inputs);
        tick(mask,mask&~last);
        last=mask;
        if(stage!=record[0]||encounter!=record[1]||state!=record[2]||memcmp(zp,record+3,256)){
            fprintf(stderr,"manual mismatch at %u stage %u encounter %u mask %u\n",i,stage,encounter,mask);
            exit(1);
        }
        K(0x4e)=K(0x45)=K(0x97)=0;
    }
    fclose(f);fclose(inputs);
    assert(stage==5);
    puts("manual input edge replay OK");
}

/* Try combinations that a winning demo rarely uses, such as a
   follow-through while walking. Record every reachable graphics key. */
static int pose_checks(void){
    static uint8_t seen[9][42][38];
    uint32_t seed=1;
    unsigned k,i,ticks=0,count=0;
    FILE *file=fopen("native-poses-tested.bin","wb");
    assert(file);
    for(k=0;k<2000;k++){
        uint8_t last=0;
        new_game(0);
        start_encounter(k%18);
        for(i=0;i<2000&&stage&&stage<5;i++){
            uint8_t mask;
            seed=1664525u*seed+1013904223u;
            mask=seed%3==0?controller():(seed>>24)&207;
            tick(mask,mask&~last);
            ticks++;last=mask;
            for(unsigned a=0;a<=(unsigned)guardVisible;a++){
                uint8_t kind=a?style:0,l=K(0x60+16*a),h=K(0x61+16*a);
                assert(kind<9&&l<42&&h<38);
                if(seen[kind][l][h])continue;
                seen[kind][l][h]=1;
                fputc(kind,file);fputc(l,file);fputc(h,file);count++;
            }
            K(0x4e)=K(0x45)=K(0x97)=0;
        }
    }
    fclose(file);
    printf("%u ticks, %u different fighter combinations\n",ticks,count);
    return 0;
}

int main(int argc,char **argv){
    unsigned n,i;
    if(argc==2&&!strcmp(argv[1],"--manual")){
        FILE *in=fopen("manual-pad.bin","rb"),*out=fopen("manual-vcpu-model.bin","wb");
        int m,last=0;
        assert(in&&out);
        new_game(0);
        while((m=fgetc(in))!=EOF){
            tick(m,m&~last);last=m;
            fwrite(zp,1,256,out);
            K(0x4e)=K(0x45)=K(0x97)=0;
        }
        fclose(in);fclose(out);return 0;
    }
    if(argc==2&&!strcmp(argv[1],"--tactics")){
        for(unsigned k=1;k<18;k++){
            if(k==16)continue;
            unsigned best=0,choice=2;
            for(unsigned m=0;m<30;m++){
                tactic[k]=m;
                new_game(1);
                unsigned start=0;
                for(n=0;n<15000&&stage&&stage<5&&encounter<=k&&state!=LOST;n++){
                    if(encounter==k&&!start)start=n;
                    if(encounter==k&&state==DOWN){
                        unsigned merit=10000+K(0xb6)*20-(n-start);
                        if(merit>best){best=merit;choice=m;}
                        break;
                    }
                    tick(0,0);
                    K(0x4e)=K(0x45)=K(0x97)=0;
                }
            }
            tactic[k]=choice;
            printf("%d=%u (%u) ",k,choice,best);
        }
        puts("");
        return 0;
    }
    if(argc==2&&!strcmp(argv[1],"--poses"))return pose_checks();
    FILE *file=fopen(argc==1?"native-route.bin":"native-debug.bin","wb");
    assert(file);
    uint8_t prev=255,mode=255,hp=255;
    new_game(1);
    for(n=0;n<30000&&stage&&stage<5;n++){
        if(argc>1&&n==0)start_encounter(atoi(argv[1]));
        tick(0,0);
        fputc(stage,file);fputc(encounter,file);fputc(state,file);
        fwrite(zp,1,256,file);
        K(0x4e)=K(0x45)=K(0x97)=0;
        if(encounter!=prev||state!=mode||(!K(0x5d)&&hp!=0)||n%500==499||(argc>2&&n>=atoi(argv[2])&&n<atoi(argv[2])+50)){
            printf("%5u %2u.%u st%u hp%u/%u @%u-%u poses %u,%u/%u,%u hit %u %u gate %u hawk %u %u\n",
                   n,encounter,stage,state,K(0xb6),K(0xb7),K(0x62),K(0x72),K(0x60),K(0x61),
                   K(0x70),K(0x71),K(0x40),K(0x41),K(0xa7),K(0x91),K(0x93));
            prev=encounter;mode=state;hp=K(0xb6);
        }
        for(i=0x60;i<=0x70;i+=16){
            int j;
            for(j=0;j<54;j++)if(heads[j*2]==K(i)&&heads[j*2+1]==K(i+1))break;
            if(j==54&&!(i==0x60&&K(i+1)>=25&&K(i+1)<=29&&(K(i)==6||(K(i)>=23&&K(i)<=33))))fprintf(stderr,"missing %u + %u at %u\n",K(i),K(i+1),n);
        }
        if(n%5000==4999&&encounter==0)break;
    }
    fclose(file);
    printf("finished stage %u at %u\n",stage,n);
    if(stage!=5)return 1;
    if(argc==1){controller_checks();branch_checks();manual_checks(n);}
    return 0;
}
