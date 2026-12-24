// Fly replay harness. The CPU is GLCC's unmodified mapsim/gtsim.c.
// Compile with -I pointing to the directory containing that file.
#define main mapsim_main
#include "gtsim.c"
#undef main
#include <assert.h>
enum {X=64,Y=65,Z=66,ROLL=67,KEYS=68,PAGE=69,SHIP=72,FOE=74,
      FRAME=81,LATE=82,READY=83,PHASE=84,HITS=85,BURST=86,WAVE=87};
static unsigned char out[480][160],prev[480][160];
static unsigned char expected[480][160];
static int verified, hits, scales, banks, types;
static void reference(void){
    static const int height[]={10,13,9,12};
    int z=RAM[Z],wave=RAM[WAVE],q=(int)nearbyint(1280.0/z);
    int x=(int)nearbyint(16*sin((z/4*4-48)/61.0+wave*acos(-1)/2));
    int pan=(int)nearbyint((RAM[X]-16)/2.0);
    int h=height[wave]+4-RAM[Y];
    assert(z>=40 && z<=212 && RAM[92]==q && (RAM[KEYS]&0x30)==0);
    assert(RAM[FOE]==100+nearbyint((x-pan)*q/16.0));
    assert(RAM[FOE+1]-RAM[PAGE]==7+nearbyint(h*q/16.0));
    scales|=1<<(RAM[109]/2);banks|=1<<RAM[ROLL];types|=1<<wave;
    if(RAM[BURST]==7)hits++;
    int offset=0;
    for(int y=0;y<120;y++){
        int page=RAM[256+y*2];
        offset=(offset+RAM[257+y*2])&255;
        assert(offset<=32 && page>=8 && page<240);
        for(int x0=0;x0<160;x0++){
            int c=RAM[256*page+offset+x0];
            assert(c<64);
            expected[4*y][x0]=expected[4*y+2][x0]=c;
        }
    }
}
static void load(void){
    FILE *f=fopen("build/fly-3d.gt1","rb");assert(f);
    for(int hi;(hi=getc(f))>0;){
        int lo=getc(f),n=getc(f);if(!n)n=256;
        assert(fread(RAM+hi*256+lo,1,n,f)==n);
    }
    assert(getc(f)==2 && getc(f)==0); fclose(f);
    RAM[0x21]|=3;
    RAM[22]=RAM[26]=254;RAM[23]=RAM[27]=2;
}
static unsigned input(int n){
    if(n<37)return n>=23?128:0;
    if(n<48)return 1;
    if(n<66)return 9;
    if(n<109)return 0xc6;
    return (n%80<40?1:2) | (n%32<16?8:4) | (n%180<95?64:0) | (n%27<21?128:0);
}
int main(int argc,char **argv){
    int limit=argc>1?atoi(argv[1]):150;
    FILE *f=fopen("build/emulator/resources/gigatron.rom","rb");assert(f);
    assert(fread(ROM,1,sizeof ROM,f)==sizeof ROM);fclose(f);
    CpuState s={0};
    bank=32768;CTRL=0x7c;
    memset(RAM,0xa5,sizeof RAM);
    int boot=0,exec=ROM[0xad][1]*256+ROM[0xae][1];
    for(int j=0;j<6250000 && boot<2;j++){
        int pc=s.PC;s=cpuCycle(s);
        if(pc==0xaf || s.PC==exec)boot++;
    }
    assert(boot==2);
    load();s.PC=0x300;s.AC=247;
    int col=0,row=0,draws=0,scans=0,last=0,lastsync=-1,miss=0,changes=0,huds=0,bg=0;
    FILE *movie=fopen("build/fly-3d.rgb","wb");assert(movie);
    FILE *log=fopen("build/chase.csv","w"); assert(log);
    for(int j=0;j<(limit*6+60)*104200;j++){
        CpuState q=cpuCycle(s);
        int falling=s.OUT&~q.OUT;s=q;
        if(falling&128){
            if(lastsync>=0)assert(j-lastsync==104200);
            lastsync=j;row=-1;
            if(draws){
                if(memcmp(out,expected,sizeof out)){
                    for(int y=0;y<480;y++)for(int x=0;x<160;x++)if(out[y][x]!=expected[y][x]){
                        fprintf(stderr,"VGA mismatch at draw %d +%d (%d,%d) got %d expected %d\n",
                            draws,scans-last,x,y,out[y][x],expected[y][x]);return 2;
                    }
                }
                verified++;
                if(scans==last && draws<=240){
                    for(int y=0;y<480;y+=4)for(int x=0;x<160;x++){
                        int c=out[y][x];
                        for(int i=0;i<6;i+=2)fputc(((c>>i)&3)*85,movie);
                    }
                }
                if(memcmp(out,prev,sizeof out))changes++;
                if(memcmp(out,prev,sizeof out[0]*32))huds++;
                if(memcmp(out+32,prev+32,sizeof out[0]*448))bg++;
                memcpy(prev,out,sizeof out);
                if(draws==1||draws==13||draws==29||draws==34||draws==42||draws==64||draws==105||draws==182){
                    char path[64];sprintf(path,"build/scene-%d.raw",draws);
                    FILE *img=fopen(path,"wb");fwrite(out,1,sizeof out,img);fclose(img);
                }
                if(draws==limit && scans-last==2)break;
            }
            scans++;
        }
        if(falling&64){col=0;row++;}
        if(row>=35&&row<515&&col>=36&&col<196)out[row-35][col-36]=s.OUT&63;
        col++;
        if(RAM[READY]!=1||RAM[FRAME]==(draws&255))continue;
        if(RAM[FRAME]!=((draws+1)&255)){fprintf(stderr,"count %d %d\n",draws,RAM[FRAME]);break;}
        if(draws&&scans-last!=3)miss++;
        fprintf(log,"%d,%d,%d,%d,%d,%d,%d,%d,%d,%d,%d,%d,%d,%d,%d,%d,%d,%d\n",
            draws+1,scans-last,RAM[LATE],RAM[X],RAM[Y],RAM[Z],RAM[ROLL],RAM[SHIP],RAM[SHIP+1]-RAM[PAGE],
            RAM[FOE],RAM[FOE+1]-RAM[PAGE],RAM[PHASE],RAM[HITS],RAM[BURST],RAM[WAVE],RAM[KEYS],RAM[92],RAM[109]);
        reference();last=scans;draws++;IN=255^input(draws);
    }
    fclose(movie);fclose(log);
    printf("HUD %d playfield %d, VGA %d, hits %d sizes %x rolls %x waves %x\n",huds,bg,verified,hits,scales,banks,types);
    printf("draws %d changes %d late %d scans %d PC %04x vPC %02x%02x bank %x\n",draws,changes,miss,scans,s.PC,RAM[23],RAM[22],bank);
    return draws==limit&&miss==0&&verified==3*limit&&changes==draws&&bg==draws&&hits&&banks==31&&scales==31?0:1;
}
