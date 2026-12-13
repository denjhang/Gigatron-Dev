/* Read prepared 64 KiB Z80 images, never emit audio or run host code from a module. */
#include <stdio.h>
#include <string.h>
#include "z80ex.h"
#ifdef _WIN32
#include <fcntl.h>
#include <io.h>
#endif
static unsigned char mem[65536], reg, speaker;
static unsigned edges, ay, volume, other;
static Z80EX_BYTE rd(Z80EX_CONTEXT*c,Z80EX_WORD a,int m,void*u){ return mem[a]; }
static void wr(Z80EX_CONTEXT*c,Z80EX_WORD a,Z80EX_BYTE v,void*u){ mem[a]=v; }
static Z80EX_BYTE in(Z80EX_CONTEXT*c,Z80EX_WORD p,void*u){ return 255; }
static Z80EX_BYTE irq(Z80EX_CONTEXT*c,void*u){ return 255; }
static void out(Z80EX_CONTEXT*c,Z80EX_WORD p,Z80EX_BYTE v,void*u){
    if (!(p&1)) {
        edges += ((speaker^v)&16)!=0;
        speaker=v;
    } else if ((p&0xc002)==0xc000) reg=v;
    else if ((p&0xc002)==0x8000 && reg<14) {
        ++ay;
        if(reg>=8 && reg<=10) ++volume;
    } else ++other;
}
int main(void){
#ifdef _WIN32
    _setmode(_fileno(stdin),_O_BINARY);
#endif
    unsigned char header[4];
    while(fread(header,1,4,stdin)==4 && fread(mem,1,sizeof mem,stdin)==sizeof mem){
        edges=ay=volume=other=reg=speaker=0;
        Z80EX_CONTEXT*c=z80ex_create(rd,0,wr,0,in,0,out,0,irq,0);
        z80ex_set_reg(c,regSP,header[0]*256+header[1]);
        for(int i=0;i<10;i++)z80ex_set_reg(c,i,header[2]*256+header[3]);
        int cycles=0;
        for(int frame=1;frame<=100;frame++){
            while(cycles<70000*frame) cycles+=z80ex_step(c);
            cycles+=z80ex_int(c);
        }
        z80ex_destroy(c);
        printf("%u %u %u %u\n",edges,ay,volume,other);
        fflush(stdout);
    }
}
