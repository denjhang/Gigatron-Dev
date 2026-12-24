// Pixel oracle for the stock ROM. Build with the same GLCC mapsim include
// path as fly-world.c, then run at the worktree root after building fly-stock.
#define FLY_STOCK_PROBE
#include "fly-world.c"

static void verify_terrain(int frame){
    static const int depths[]={3,4,5,6,7,8,9,10,11,12,13,14,15,17,19,21,23,25,27,
                               31,35,39,43,47,55,63,71,79};
    static const int sky[]={57,62,57,53,52};
    const int pg=RAM[PAGE],ox=256*RAM[CX]+RAM[FX],oy=256*RAM[CY]+RAM[FY];
    const int alt=RAM[ALT],roll=(int8_t)RAM[ROLL];
    const double angle=acos(-1.)*RAM[YAW]/128,s=sin(angle),c=cos(angle);
    const int dx0=nearbyint(256*(s-c*78/76)),dy0=nearbyint(256*(-c-s*78/76));
    const int ddx=nearbyint(65536*c*4/76),ddy=nearbyint(65536*s*4/76);
    assert(!memcmp(terrain,RAM+32768,sizeof terrain));

    // Project all samples directly from world coordinates, then paint
    // far to near. The GT1 uses incremental steps and near-to-far clipping.
    for(int u=0;u<40;u++){
        int dx=dx0+((128+u*ddx)>>8),dy=dy0+((128+u*ddy)>>8);
        int horizon=RAM[HORIZON]+roll+((128+u*(int)nearbyint(-512.*roll/39))>>8);
        int ray[56];
        for(int row=0;row<56;row++){
            int above=horizon-row;
            ray[row]=sky[above<=0?0:above<=6?1:above<=12?2:above<=18?3:4];
        }
        for(int i=(int)(sizeof depths/sizeof *depths)-1;i>=0;i--){
            int z=depths[i],x=((ox+dx*z)>>8)&127,y=((oy+dy*z)>>8)&127;
            int cell=256*y+x;
            int top=horizon+(int)nearbyint(32.*(alt-terrain[cell])/z);
            for(int row=top<0?0:top;row<56;row++) ray[row]=terrain[cell+128] | (z>=55?48:z>=31?16:0);
        }
        for(int row=0;row<56;row++)for(int x=u*4;x<u*4+4;x++){
            int got=RAM[(pg+row)*256+x];
            if(got!=ray[row]){
                fprintf(stderr,"frame %d yaw %d roll %d altitude %d pixel (%d,%d) got %d expected %d\n",
                        frame,RAM[YAW],roll,alt,x,row,got,ray[row]);
                abort();
            }
        }
    }
}

int main(void){
    CpuState s=boot(1);
    int frames=0,return_pc=0;
    for(int cycles=0;cycles<1500000000;cycles++){
        s=cpuCycle(s);
        int vpc=position(22);
        if(vpc==0x600 && !return_pc){
            // At the CALLI render boundary, vary pose without moving the
            // plane or modifying the GT1, ROM, or terrain. Keep frame 0.
            return_pc=position(26);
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
        }else if(return_pc && vpc==return_pc){
            verify_terrain(frames);
            return_pc=0;
            if(++frames==256){
                printf("%d headings, %d pixels verified\n",frames,frames*160*56);
                return 0;
            }
        }
    }
    fprintf(stderr,"Timed out after %d renders\n",frames);
    return 1;
}
