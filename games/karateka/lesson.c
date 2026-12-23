/* Offline sparring partner. All decisions are button masks. A trial can
   restore its own planning snapshot; the game gets only a sequence of keys. */
#define main harness_main
#include "host.c"
#undef main
typedef struct {
    uint8_t z[256],level,round,mode,visible,look,odd,wait,age,pass,held;
    unsigned frame;
} Snapshot;
static uint8_t last;
static Snapshot save_pos(void){
    Snapshot s={{0},stage,encounter,state,guardVisible,style,parity,delay,elapsed,passing,last,cliffFrame};
    memcpy(s.z,zp,256);
    return s;
}
static void restore(const Snapshot *s){
    memcpy(zp,s->z,256);
    stage=s->level;encounter=s->round;state=s->mode;guardVisible=s->visible;
    style=s->look;parity=s->odd;delay=s->wait;elapsed=s->age;
    passing=s->pass;last=s->held;cliffFrame=s->frame;
}
static unsigned rng=70211;
static unsigned sample_key(unsigned n){rng=rng*1664525u+1013904223u;return (rng>>8)%n;}
static uint8_t play(uint8_t m,FILE *out){
    tick(m,m&~last);last=m;
    int harm=K(0x40)&&K(0x40)!=4;
    if(out){
        fputc(m,out);
        fputc(stage,out);fputc(encounter,out);fputc(state,out);
        fwrite(zp,1,256,out);
    }
    K(0x4e)=K(0x45)=K(0x97)=0;
    return harm;
}
static const uint8_t attacks[]={136,128,132,72,64,68};
static uint8_t travel(void){
    if(state==DOWN)return 0;
    if(state==GATE||state==DOOR||state==PRINCESS){
        if(state==GATE&&K(0xa8)==255&&K(0xa7)>129)return 0;
        return controller_move();
    }
    if(state==TRAVEL&&encounter==5&&K(0x52)==27)return K(0x62)>25?2:0;
    if(state==TRAVEL)return K(0x6f)?1:(K(0x60)==6&&last!=STANCE?STANCE:0);
    if(state==HAWK&&!K(0x5e))return 0;
    if(K(0x6f))return last==STANCE?0:STANCE;
    return 1;
}
static int attempt(FILE *out){
    static Snapshot history[7001];int retries=0;
    FILE *ref=fopen("native-inputs.bin","rb");
    assert(ref);
    int n=0,retreats=0,damage=0,round=-1,hits=0,prev=-1;
    new_game(0);last=0;
    /* Stop the run with Left before closing to fighting range. The
       standing B command bows. Guard AI decides whether to return it. */
    for(;n<16;n++)play(fgetc(ref),out);
    play(buttonLeft,out);n++;
    for(int t=0;t<19;t++,n++)play(t<5?buttonB:0,out);
    fclose(ref);
    int checkpoint=n;
    while(stage&&stage<5&&state!=LOST&&n<7000){
        history[n]=save_pos();
        int d=(uint8_t)(K(0x72)-K(0x62));
        if(round!=encounter){
            round=encounter;checkpoint=n;
            printf("round %d at %d HP %d/%d\n",round,n,K(0xb6),K(0xb7));fflush(stdout);
        }
        if((state!=DUEL&&state!=HAWK)||(state==HAWK&&!K(0x5e))||
           (state==DUEL&&(K(0x6f)||d>17)&&(stage!=2||K(0x90)||K(0x91)>K(0x62)+16))){
            damage+=play(travel(),out);
            n++;continue;
        }
        Snapshot root=save_pos();
        int best=-1000000,length=0;
        uint8_t path[96],win[96];
        for(int i=0;i<480;i++){
            restore(&root);
            int cost=0,hold=0,m=0,reverse=0,used=-1,evade=0;
            for(int t=0;t<60;t++){
                int gap=(uint8_t)(K(0x72)-K(0x62));
                if(!hold){
                    int r=sample_key(100);
                    if(K(0x6f))m=last==STANCE?0:STANCE;
                    else if(state!=HAWK&&r<(gap>11?61:gap>9?23:8))m=1;
                    else if(state!=HAWK&&r>86)m=2;
                    else if(r>76)m=0;
                    else {used=sample_key(6);m=attacks[used];}
                    hold=m==STANCE?1:m==2?2+sample_key(5):m==1?2+sample_key(6):3+sample_key(10);
                }
                hold--;
                if(m!=last)cost+=4;
                if(m==2){reverse++;if((K(0x70)>=1&&K(0x70)<=4)||K(0x70)==22)evade++;}
                path[t]=m;
                if(play(m,NULL)||state==LOST)break;
                if(state==DOWN&&encounter==11&&K(0x52)!=28)break;
                if((stage==2&&d>17&&(K(0x96)==1||K(0x90)>1))||K(0xb7)<root.z[0xb7]||state==DOWN||(!K(0x5e)&&state==HAWK)){
                    int value=(int)sample_key(12)-(int)t*3-cost+(prev!=used?12:0)+(used==(hits%6)?14:0)
                        +(reverse>=2&&retreats*6<=hits?19:0)+(evade?14:0);
                    if(stage==2 && encounter>=8&&K(0x52)<200)value-=K(0x52)*12;
                    if(value>best){best=value;length=t+1;memcpy(win,path,length);}
                    break;
                }
            }
        }
        restore(&root);
        if(!length){
            if(retries++<200 && n>checkpoint){
                int old=n;
                do{n--;}while(n>checkpoint&&(!history[n].frame||old-n<10));
                restore(&history[n]);memset(history+n+1,0,(old-n)*sizeof(Snapshot));
                fseek(out,n*260,SEEK_SET);
                continue;
            }
            fprintf(stderr,"No safe hit at %d (round %d, mode %d, gap %d, x%d, hp%d/%d)\n",n,round,state,d,K(0x62),K(0xb6),K(0xb7));
            return 0;
        }
        int back=0;
        for(int t=0;t<length;t++){
            damage+=play(win[t],out);
            if(win[t]==2)back++;
            for(int u=0;u<6;u++)if(win[t]==attacks[u])prev=u;
        }
        hits++;n+=length;retreats+=back>0;
    }
    printf("end %d steps %d HP %d/%d, damage %d planned segments %d with retreats %d mode %d x%d\n",stage,n,K(0xb6),K(0xb7),damage,hits,retreats,state,K(0x62));
    return stage==5&&!damage;
}
int main(int argc,char **argv){
    if(argc>1)rng=atoi(argv[1]);
    FILE *out=fopen("lesson.bin","wb");
    assert(out);
    int ok=attempt(out);
    fclose(out);
    return !ok;
}
