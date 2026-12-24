// GT flight integration replay. Uses the project's GLCC mapsim CPU directly.
#define main mapsim_main
#include "gtsim.c"
#undef main
#include <assert.h>
#include <stdint.h>

enum { DRAWS=81,LATE=82,READY=83,KEYS=84,LEAN=85,PITCH=86,BOOST=87,
       X=88,Y=90,SHIP=96,PAGE=112,CX=113,CY=114,ALT=115,YAW=116,
       ROLL=117,HORIZON=118,FX=119,FY=120 };
static unsigned char out[480][160],prev[480][160],expected[480][160],terrain[32768];
static int verified,changes,turns,wraps,low=99,high,headings[256],banked[17];

static void load(const char *name){
    FILE *f=fopen(name,"rb");assert(f);
    for(int hi;(hi=getc(f))>0;){
        int lo=getc(f),n=getc(f);if(!n)n=256;
        assert(n+lo<=256 && fread(RAM+hi*256+lo,1,n,f)==n);
    }
    assert(getc(f)==2 && getc(f)==0); fclose(f);
    memcpy(terrain,RAM+32768,sizeof terrain);
    RAM[0x21]|=3;
    RAM[22]=RAM[26]=254;RAM[23]=RAM[27]=2;
}

static int position(int loc){return RAM[loc]+256*RAM[loc+1];}
static int visible,blocked,hits,blast;
static void track(void){
    enum {EX=54, EY=56, EH=62, AGE=63, DEPTH=72, TARGET=78, VISIBLE=106, LOCK=107, HITS=111};
    int age=RAM[AGE],h=RAM[YAW],p=RAM[PAGE],alt=RAM[ALT];
    int dx=(int8_t)((position(EX)-position(X)+64)>>7);
    int dy=(int8_t)((position(EY)-position(Y)+64)>>7);
    int s=(int)nearbyint(127*sin(h*acos(-1)/128));
    int c=(int)nearbyint(127*cos(h*acos(-1)/128));
    int z=(dx*s-dy*c+128)>>8;
    int x=(dx*c+dy*s+128)>>8;
    assert(RAM[105]==RAM[HORIZON]+6-RAM[PITCH]);
    int see=0,u=0,v=0;
    if(age<63 && z>=8 && z<48 && x>=-z && x<z){
        u=80+(int)nearbyint(62.*x/z);
        int q=(int)nearbyint(6144./z);
        v=RAM[HORIZON]+((q*(alt-RAM[EH])+2*(80-u)*(int8_t)RAM[ROLL]+128)>>8);
        see=u>=16 && u<144 && v>=6 && v<50;
        if(see)for(int i=1;i<=15;i++){
            int a=((position(X)+8*dx*i)>>8)&127;
            int b=((position(Y)+8*dy*i)>>8)&127;
            if(terrain[256*b+a]>=alt+((8+(int)(RAM[EH]-alt)*i)>>4)){
                blocked++;see=0;break;
            }
        }
    }
    if(see!=RAM[VISIBLE]){
        fprintf(stderr,"visibility mismatch age=%d z=%d actual=%d x=%d y=%d flags=%d/%d\n",
                age,z,position(DEPTH),u,v,see,RAM[VISIBLE]);abort();
    }
    if(see){
        visible++;
        assert(u==RAM[TARGET] && v+p==RAM[TARGET+1]);
        assert(position(DEPTH)==z);
        int lock=abs(u-80)<=7 && abs(v-RAM[105])<=3 && age<=56;
        assert(lock==RAM[LOCK]);
        if(age==56){
            assert(lock && (RAM[KEYS]&128));
            hits++;
        }
        if(age>=56)blast++;
    }else assert(!RAM[LOCK]);
    assert((hits&255)==RAM[HITS]);
}

static void reference(int n){
    int h=RAM[YAW],r=(signed char)RAM[ROLL],a=RAM[ALT];
    assert(!memcmp(terrain,RAM+32768,sizeof terrain));
    assert(RAM[PAGE]==(n%2?72:16) && (RAM[KEYS]&0x30)==0);
    assert(r==RAM[LEAN]-8 && r>=-8 && r<=8 && RAM[HORIZON]==16+RAM[PITCH]-(a<15?2:(a>27?8:(a-11)/2)));
    assert(RAM[CX]==RAM[X+1] && RAM[CY]==RAM[Y+1] && RAM[FX]==RAM[X] && RAM[FY]==RAM[Y]);
    assert(a>=7 && a<=46 && a>=terrain[RAM[CX]+256*RAM[CY]]+5);
    static int px=64*256+128,py=118*256+128,yaw=0;
    int speed=RAM[BOOST]?2:1;
    int dx=speed*(int)nearbyint(144*sin(h*acos(-1)/128));
    int dy=speed*(int)nearbyint(-144*cos(h*acos(-1)/128));
    px+=dx;py+=dy;
    if((px|py)&~32767)wraps++;
    px&=32767;py&=32767;
    yaw=(yaw+(int)nearbyint(r*.375))&255;
    assert(position(X)==px && position(Y)==py && h==yaw);
    if(a<low)low=a;
    if(a>high)high=a;
    headings[h]=banked[8+r]=1;
    if(r)turns++;
    for(int y=0;y<120;y++){
        int page=RAM[256+y*2];
        assert(!RAM[257+y*2] && page==(y<8?8+y:RAM[PAGE]+(y-8)/2));
        for(int x=0;x<160;x++){
            int c=RAM[256*page+x];
            if(c>63){fprintf(stderr,"unpainted at (%d,%d) pg=%d c=%d\n",x,y,page,c);abort();}
            expected[4*y][x]=expected[4*y+2][x]=c;
        }
    }
}
static int stress;
static unsigned input(int n){
    // These low passes over the water used to overrun the third scan.
    if(stress==2)return 192 | (n%74<37?4:8);
    if(stress==3)return 192 | (n%78<39?4:8);
    if(stress==4)return 192 | (n%80<40?4:8) | (n<=4?1:0);
    if(stress==5)return 196;
    if(stress==6)return 192;
    if(stress==7)return 196 | (n%300<13?1:0);
    if(stress==8)return 192 | (n%180<65?4:0);
    if(stress==9)return 192 | (n%80<40?4:8);
    if(stress){
        // Hold both triggers. Alternate long hard turns with straight
        // flight and sweep repeatedly between the two altitude limits.
        int t = n%480;
        return 192 | (t<140?1:t<230?0:t<370?2:0) | (n%100<50?8:4);
    }
    // Thread the strait, bank around a peak, crest it and dive back to sea.
    if(n<15)return 0;
    if(n<20)return 128;
    if(n<27)return 4;
    if(n<46)return 0;
    if(n<56)return 64;
    if(n<65)return 8;
    if(n<105)return 2 | (n>83?8:0) | (n>75?64:0);
    if(n<126)return 0;
    if(n<146)return 4|1;
    if(n<164)return 4|64;
    if(n<207)return 1|64|(n>180?128:0);
    if(n<232)return 128;
    if(n<268)return 2|8;
    if(n<300)return 64|4;
    return ((n%222<94)?1:((n%222<203)?2:0)) | (n%102<48?8:4) |
        (n%150<86?64:0) | (n%31<15?128:0) | 48;
}

static CpuState boot(int stock){
    FILE *f=fopen(stock?"build/emulator/resources/gigatron.rom":"build/rom-lab/fly3d.rom","rb");assert(f);
    assert(fread(ROM,1,sizeof ROM,f)==sizeof ROM);fclose(f);
    CpuState s={0};
    bank=32768;CTRL=0x7c;memset(RAM,0xa5,sizeof RAM);
    int boot=0,exec=ROM[0xad][1]*256+ROM[0xae][1];
    for(int j=0;j<6250000 && boot<2;j++){
        int pc=s.PC;s=cpuCycle(s);
        if(pc==0xaf || s.PC==exec)boot++;
    }
    assert(boot==2);
    load(stock?"build/fly-stock.gt1":"build/fly-world.gt1");
    s.PC=0x300;s.AC=247;
    return s;
}

#ifndef FLY_STOCK_PROBE
int main(int argc,char **argv){
    int limit=argc>1?atoi(argv[1]):200;
    int stock=argc>2?atoi(argv[2]):0;
    int record=argc>3?atoi(argv[3]):300;
    stress=argc>4?atoi(argv[4]):0;
    assert(stress>=0 && stress<=9);
    CpuState s=boot(stock);
    int col=0,row=0,draws=0,scans=0,last=0,miss=0,total=0,slow=0,refresh[256]={0};
    int64_t lastsync=-1;
    FILE *movie=record?fopen(stock?"build/fly-stock.rgb":"build/fly-world.rgb","wb"):NULL;
    assert(!record || movie);
    char trial[64];
    snprintf(trial,sizeof trial,"build/stress-%d.csv",stress);
    FILE *log=fopen(stress>1?trial:stress?"build/stress.csv":stock?"build/stock.csv":"build/world.csv","w");
    assert(log);
    fprintf(log,"n,scans,x,y,alt,yaw,roll,pitch,keys,ground,late\n");
    for(int64_t j=0;j<((int64_t)limit*(stock?70:20)+100)*104200;j++){
        CpuState q=cpuCycle(s);
        int falling=s.OUT&~q.OUT;s=q;
        if(falling&128){
            if(lastsync>=0 && j-lastsync!=104200){
                fprintf(stderr,"bad VSYNC %lld cycles at draw %d, PC=%04x vPC=%04x\n",
                        (long long)(j-lastsync),draws,s.PC,position(22));return 3;
            }
            lastsync=j;row=-1;
            if(draws){
                if(memcmp(out,expected,sizeof out)){
                    for(int y=0;y<480;y++)for(int x=0;x<160;x++)if(out[y][x]!=expected[y][x]){
                        fprintf(stderr,"VGA mismatch draw %d +%d (%d,%d) got %d expected %d\n",
                            draws,scans-last,x,y,out[y][x],expected[y][x]);return 2;
                    }
                }
                verified++;
                if(draws<=record){
                    unsigned char line[160*3];
                    for(int y=0;y<480;y+=4){
                        for(int x=0;x<160;x++)
                            for(int i=0;i<3;i++)line[x*3+i]=((out[y][x]>>(2*i))&3)*85;
                        assert(fwrite(line,1,sizeof line,movie)==sizeof line);
                    }
                }
                if(memcmp(out+32,prev+32,sizeof out[0]*448))changes++;
                memcpy(prev,out,sizeof out);
                if(draws==limit && scans-last==2)break;
            }
            scans++;
        }
        if(falling&64){col=0;row++;}
        if(row>=35&&row<515&&col>=36&&col<196)out[row-35][col-36]=s.OUT&63;
        col++;
        if(RAM[READY]!=1||RAM[DRAWS]==(draws&255))continue;
        assert(RAM[DRAWS]==((draws+1)&255));
        int interval=scans-last;
        if(draws){
            if(interval!=3)miss++;
            assert(interval>=3 && interval<256);
            if(interval>slow)slow=interval;
            total+=interval;
            refresh[interval]++;
        }
        fprintf(log,"%d,%d,%.3f,%.3f,%d,%d,%d,%d,%d,%d,%d\n",
            draws+1,interval,position(X)/256.,position(Y)/256.,RAM[ALT],RAM[YAW],
            (signed char)RAM[ROLL],RAM[HORIZON]-22,RAM[KEYS],RAM[32768+256*RAM[CY]+RAM[CX]],RAM[LATE]);
        if(draws<3)fflush(log);
        if(!stock)track();
        reference(draws);last=scans;draws++;IN=255^input(draws);
    }
    if(movie)fclose(movie);
    fclose(log);
    int h=0,r=0;
    for(int i=0;i<256;i++){h+=headings[i];if(i<17)r+=banked[i];}
    if(!stock)printf("targets visible %d blocked %d hits %d blast %d\n",visible,blocked,hits,blast);
    printf("VGA %d, draws %d changes %d late %d, bank %x, PC %04x vPC %04x\n",
           verified,draws,changes,miss,bank,s.PC,position(22));
    printf("alt %d..%d, headings %d bank angles %d, turning %d wraps %d, FPS %.4f\n",
           low,high,h,r,turns,wraps,total?6250000.*(draws-1)/(104200.*total):0.);
    for(int i=3;i<=slow;i++)if(refresh[i])printf("%d scans: %d\n",i,refresh[i]);
    return draws==limit && verified==total+3 && (stock || (!miss && changes==limit)) ? 0:1;
}
#endif
