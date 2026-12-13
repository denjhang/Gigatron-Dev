/* Offline ZXAYEMUL port probe for the two single-song fixtures only.
   Run the embedded player under z80ex. There is no audio backend. */
#include <stdio.h>
#include <string.h>
#include "z80ex.h"

typedef unsigned char B;
typedef unsigned short W;
static B mem[65536], data[65536], reg;
static int cycles;
static B rd(Z80EX_CONTEXT*c,W a,int m,void*u){ return mem[a]; }
static void wr(Z80EX_CONTEXT*c,W a,B v,void*u){ mem[a]=v; }
static B in(Z80EX_CONTEXT*c,W p,void*u){ return 255; }
static B irq(Z80EX_CONTEXT*c,void*u){ return 255; }
static void out(Z80EX_CONTEXT*c,W p,B v,void*u){
    if (!(p&1)) printf("%d 254 %d\n",cycles,v);
    if ((p&0xc002)==0xc000) reg=v;
    if ((p&0xc002)==0x8000) printf("%d %d %d\n",cycles,reg,v);
}
static W word(int i){ return data[i]*256 + data[i+1]; }

int main(int argc, char **argv){
    if (argc!=2) return 1;
    FILE *input=fopen(argv[1],"rb");
    if (!input) return 1;
    int size=fread(data,1,sizeof data,input);
    fclose(input);
    if (size<60 || memcmp(data,"ZXAYEMUL",8) || data[16] ||
        word(18)!=2 || word(22)!=2 || word(34)!=4 || word(36)!=8) return 2;
    for (int i=44; ; i+=6) {
        if (i+6>size) return 3;
        int addr=word(i), len=word(i+2), src=i+4+(short)word(i+4);
        if (!addr) break;
        if (src<0 || src+len>size || addr+len>65536) return 4;
        memcpy(mem+addr,data+src,len);
    }
    /* DI, CALL init, IM1, EI, HALT, CALL play, JR EI */
    B start[]={0xf3,0xcd,data[41],data[40],0xed,0x56,0xfb,0x76,
               0xcd,data[43],data[42],0x18,0xf9};
    memcpy(mem,start,sizeof start);
    mem[0x38]=0xfb; mem[0x39]=0xc9;
    Z80EX_CONTEXT*c=z80ex_create(rd,0,wr,0,in,0,out,0,irq,0);
    z80ex_set_reg(c,regSP,word(38));
    for(int i=0;i<10;i++) z80ex_set_reg(c,i,word(32));
    for(int f=1;f<=500;f++){
        while(cycles<70000*f) cycles+=z80ex_step(c);
        cycles+=z80ex_int(c);
    }
    z80ex_destroy(c);
    return 0;
}
