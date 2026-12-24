// Validate the native terrain SYS in the running GT1 before compositing.
// Build with the same mapsim include path as fly-world.c.
#define FLY_STOCK_PROBE
#include "fly-world.c"

static const int depths[]={5,8,11,15,20,26,30,33,37,41,46,51,57,63};
static const double scales[]={1.05,1.24,1.49};

// The hardware ray marcher clips against a column silhouette. This
// reference paints from back to front, using no lookup data from the ROM.
static void verify_native(int frame){
    int page=RAM[PAGE],ox=2*RAM[CX]+(RAM[FX]>>7),oy=2*RAM[CY]+(RAM[FY]>>7);
    assert(!memcmp(terrain,RAM+32768,sizeof terrain));
    for(int x=0;x<160;){
        int w=(x>=48&&x<112)?2:3;
        int ray[56];double u=x+w*.5-80;
        int h=RAM[HORIZON]+(int)nearbyint(-(int8_t)RAM[ROLL]*u/124.);
        int angle=(RAM[YAW]+(int)nearbyint(atan2(u,62)*128/acos(-1.)))&255;
        double s=sin(angle*acos(-1.)/128),c=cos(angle*acos(-1.)/128);
        double stretch=hypot(u,62)/62,q=scales[0];
        for(int k=1;k<3;k++)
            if(fabs(stretch-scales[k])<fabs(stretch-q))q=scales[k];
        for(int y=0;y<56;y++){
            int d=h-y;
            ray[y]=d<=-4?36:d<=-2?56:d<=0?57:d<=5?62:d<=17?57:53;
            static const struct { int first; const char *heights; } clouds[]={
                {33,"1123443234555663211"}, {64,"12343211011"},
                {102,"112366555632221"}, {145,"12234443321"},
                {174,"1233221011"}, {200,"1123446656633111"},
                {233,"11223444332211"}, {248,"1221"}
            };
            for(unsigned k=0;k<sizeof clouds/sizeof clouds[0];k++){
                int r=angle-clouds[k].first;
                if(r<0 || r>=(int)strlen(clouds[k].heights))continue;
                static const int ceil[]={0,8,9,10,12,15,13};
                if(d>=7 && d<=ceil[clouds[k].heights[r]-'0'])ray[y]=d==7?62:63;
            }
            if(abs(angle-15)<=4){
                int r=abs(angle-15),low=r==4?11:r==3?9:8;
                if(d>=low && d<=23-low)ray[y]=(d==low || d==23-low)?47:31;
            }
        }
        // Keep the owner of each visible row so we can add the rim
        // and sparse world-space accents after all occlusion is resolved.
        int owners[56],hatch[56];
        for(int y=0;y<56;y++){ owners[y]=-1;hatch[y]=0; }
        for(int i=(int)(sizeof depths/sizeof *depths)-1;i>=0;i--){
            int z=depths[i],a=RAM[ALT];
            if((z==5 && a>=22) || (z==8 && a>=27) || (z==11 && a>=33) || (z==15 && a>=39) ||
               (z==46 && a<22) || (z==37 && a<27) || (z==30 && a<33) || (z==57 && a<39))continue;
            int mx=((ox+(int)nearbyint(2*z*s))&255)>>1;
            int my=((oy-(int)nearbyint(2*z*c))&255)>>1;
            int top=h+(int)nearbyint(24*q*(RAM[ALT]-terrain[256*my+mx])/z);
            for(int y=top<0?0:top;y<56;y++){
                ray[y]=terrain[256*my+mx+128];
                owners[y]=i;
                hatch[y]=!((((page+y-1)^mx)+my)&7);
            }
        }
        // Independently decode the GT1 material id. Columns use a
        // separate distant palette starting at world distance 41.
        static const int paint[][4]={
            {36,36,57,36},{56,57,56,56},{57,57,61,57},{47,47,63,62},
            {20,4,4,20},{4,24,24,20},{24,25,4,41},{9,25,25,25},
            {25,25,9,41},{21,42,42,42},{42,42,21,42},{63,63,58,63}
        };
        for(int a=0;a<56;){
            int end=a+1;
            while(end<56 && owners[a]==owners[end])end++;
            if(owners[a]>=0){
                int m=ray[a]-160;
                assert(m>=0 && m<48 && !(m&3));
                for(int y=a;y<end;y++){
                    int accent=y>=a+2 && ((end-y)&1) && hatch[y];
                    int tone=depths[owners[a]]>=41?3:y==a?1:accent?2:0;
                    ray[y]=paint[m/4][tone];
                }
            }
            a=end;
        }
        for(int y=0;y<56;y++)for(int v=x;v<x+w;v++){
            int got=RAM[256*(page+y)+v];
            if(got!=ray[y]){
                fprintf(stderr,"frame %d yaw %d roll %d altitude %d pixel (%d,%d) got %d expected %d\n",
                        frame,RAM[YAW],(int8_t)RAM[ROLL],RAM[ALT],v,y,got,ray[y]);
                abort();
            }
        }
        x+=w;
    }
}

int main(void){
    CpuState s=boot(0);
    int frames=0,return_pc=0,vsync=0,hsync=0,start=0,longest=0;
    for(int cycles=0;cycles<400000000;cycles++){
        if(s.PC==0x6400){
            assert(!return_pc);
            start=cycles;
            return_pc=position(22)+2;
            // Exercise every heading, both map seams, and the legal
            // extremes of altitude, pitch and bank. Keep frame 0 as flown.
            if(frames){
                RAM[CX]=11*frames&127;
                RAM[CY]=27*frames&127;
                RAM[FX]=frames*193;
                RAM[FY]=frames*27;
                RAM[ALT]=7+(3*frames)%40;
                RAM[YAW]=53*frames;
                RAM[ROLL]=(frames%17)-8;
                RAM[HORIZON]=8+(frames%21);
                if(frames<5){
                    RAM[CX]=frames&1?127:0;
                    RAM[CY]=frames&1?0:127;
                    RAM[ALT]=frames&1?7:46;
                    RAM[ROLL]=frames&1?8:-8;
                    RAM[HORIZON]=frames<3?8:28;
                }
            }
        }
        CpuState q=cpuCycle(s);
        int falling=s.OUT&~q.OUT;
        s=q;
        if(falling&64){
            if(vsync && hsync)assert(cycles-hsync==200);
            hsync=cycles;
        }
        if(falling&128){
            if(vsync)assert(cycles-vsync==104200);
            vsync=cycles;
        }
        if(return_pc && position(22)==return_pc){
            verify_native(frames);
            if(cycles-start>longest)longest=cycles-start;
            return_pc=0;
            if(++frames==256){
                printf("%d headings, %d pixels verified, longest terrain pass %d clocks incl. VGA\n",
                       frames,frames*160*56,longest);
                return 0;
            }
        }
    }
    fprintf(stderr,"Timed out after %d renders at PC %04x\n",frames,s.PC);
    return 1;
}
