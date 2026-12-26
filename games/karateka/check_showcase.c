/* Independent pad-only replay of the native rules. Replace each retreat
   with neutral input in isolation to test whether it prevents a real hit. */
#define main harness_main
#include "host.c"
#undef main

static unsigned char lesson[8192];

static int replay(int length, int start, int stop, FILE *audit){
    unsigned char previous=0;
    int i;
    new_game(0);
    for(i=0;i<length;i++){
        unsigned char key=(i>=start && i<stop)?0:lesson[i];
        /* Expand the source keyboard's sustained run into a physical hold.
           Leave the counterfactual neutral retreat completely untouched. */
        if(!key && !(i>=start && i<stop) && K(0x6f) && K(0x69)==1)key=buttonRight;
        tick(key,key&~previous);
        previous=key;
        if(audit){
            unsigned char record[]={stage,encounter,state,K(0x60),K(0x61),K(0x62),
                K(0x70),K(0x71),K(0x72),K(0x40),K(0x41),K(0x6b),K(0x7b),
                K(0xb6),K(0xb7),K(0x97),K(0xc5)};
            assert(fwrite(record,1,sizeof record,audit)==sizeof record);
        }
        if((K(0x40)&&K(0x40)!=4)||state==LOST)return i+1;
        K(0x4e)=K(0x45)=K(0x97)=0;
    }
    return 0;
}

int main(void){
    FILE *f=fopen("resident-pad.bin","rb");
    assert(f);
    int length=(int)fread(lesson,1,sizeof lesson,f);
    assert(length>0 && length<sizeof lesson);
    fclose(f);
    f=fopen("ram-test/controller.bin","wb");assert(f);
    assert(!replay(length,0,0,f) && stage==5);
    fclose(f);
    f=fopen("ram-test/evades.csv","w");assert(f);
    fprintf(f,"left_start,left_end,neutral_hit\n");
    int escapes=0;
    for(int i=0;i<length;i++){
        if(lesson[i]!=buttonLeft)continue;
        int j=i+1;
        while(j<length&&lesson[j]==buttonLeft)j++;
        /* Keep subsequent attacks identical. Stop after the current
           response, so a later change of RNG is not called a dodge. */
        int hit=replay(j+4<length?j+4:length,i,j,NULL);
        if(hit){
            fprintf(f,"%d,%d,%d\n",i+1,j,hit);
            escapes++;
        }
        i=j-1;
    }
    fclose(f);
    printf("%d retreats prevented damage in the next four ticks or earlier\n",escapes);
    assert(escapes>0);
    return 0;
}
