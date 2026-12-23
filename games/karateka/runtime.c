/* Runtime for the lifted Karateka code. No Apple firmware required. */
#include <stdint.h>
#include "motion.h"
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
typedef uint8_t u8;
typedef uint16_t u16;
static u8 m[65536], a, x, y, s, n, z, v, c, irq, decimal, key;
static u16 pc, origin;
static int continuous;
static unsigned t, scene, page, flips, edges, draws, deadline;
static FILE *scenery;
static unsigned captured=65535;
static FILE *sound, *logfile, *video;
static u8 seen[65536];

static void fail(void) {
    fprintf(stderr,"unexpected instruction at %04x (%02x), pc=%04x t=%u s=%02x\n",
            origin,m[origin],pc,t,s);
    exit(2);
}
static u8 nz(u8 q) { n=q>>7; z=!q; return q; }
static void cmp(u8 q,u8 r) { c=q>=r; nz(q-r); }
static void bit(u8 q) { z=!(q&a); n=q>>7; v=(q>>6)&1; }
static void adc(u8 q) {
    unsigned r=a+q+c;
    if(decimal) fail();
    v=((a^r)&(q^r)&128)!=0; c=r>255; a=nz(r);
}
static u8 sh_ASL(u8 q) { c=q>>7; return nz(q<<1); }
static u8 sh_LSR(u8 q) { c=q&1; return nz(q>>1); }
static u8 sh_ROL(u8 q) { u8 carry=c; c=q>>7; return nz((q<<1)|carry); }
static u8 sh_ROR(u8 q) { u8 carry=c; c=q&1; return nz((q>>1)|(carry<<7)); }
static u8 sh_INC(u8 q) { return nz(q+1); }
static u8 sh_DEC(u8 q) { return nz(q-1); }
static u8 status(void) { return 48|c|(z<<1)|(irq<<2)|(decimal<<3)|(v<<6)|(n<<7); }
static void flags(u8 q) { n=q>>7; v=q>>6&1; decimal=q>>3&1; irq=q>>2&1; z=q>>1&1; c=q&1; }
static void push(u8 q) { m[256+s--]=q; }
static u8 pop(void) { return m[256+(++s)]; }
static void push16(u16 q) { push(q>>8); push(q); }
static u16 pop16(void) { u8 lo=pop(); return lo+256*pop(); }
static u16 word(u16 p) { return m[p]+256*m[(u16)(p+1)]; }
static u16 indirect(u16 p) { return m[p]+256*m[(p&0xff00)|(u8)(p+1)]; }
static u16 zpword(u8 p) { return indirect(p); }
static u16 offset(u16 p,u8 i) { return p+i; }
static u16 indexed(u16 p,u8 i) { t+=((p&255)+i)>255; return p+i; }
static void branch(u16 dest) { t+=1+((dest^pc)>255); pc=dest; }

static void picture(void) {
    fprintf(logfile,"frame %u %u %u %u %u %u %u %u %u %u %u %u %u\n",
            flips++,t,page,edges,m[0x60],m[0x61],m[0x62],m[0x70],m[0x71],m[0x72],
            m[0xb6],m[0xb7],m[0x4d]);
    fwrite(m+page*256,1,8192,video);
}
static u8 io(u16 p) {
    switch(p) {
    case 0xc000: return key;
    case 0xc010: if(continuous) return key&=127; key=0; break;
    case 0xc030: fwrite(&t,4,1,sound); edges++; break;
    case 0xc054: case 0xc055: page=p==0xc054?32:64; picture(); break;
    case 0xc019: return (t%17030)<12480?128:0;
    case 0xc050: case 0xc052: case 0xc057:
    case 0xc061: case 0xc062: case 0xc063: case 0xc064: case 0xc065: case 0xc070: break;
    default: fail();
    }
    return 0;
}
static u8 rd(u16 p) { return (p&0xff00)==0xc000?io(p):m[p]; }
static void wr(u16 p,u8 q) { if ((p&0xff00)==0xc000) io(p); else m[p]=q; }

static void step(void) {
    u16 addr;
    u8 b;
    switch(m[pc]) {
#include "ops.inc"
    default: fail();
    }
}
#ifdef LIFTED
#include "lifted.inc"
#endif
/* Check the structured motion routine against every complete original call.
 * Tail jumps back to $6400 are internal iterations, not new calls. */
_Static_assert(sizeof(Fighter)==16, "actor layout");
static Fighter predicted;
static unsigned motion_checks;
static u8 checking, predicted_attacks;
static void check_motion(void) {
    if(pc==0x6400 && !checking) {
        checking=1;
        memcpy(&predicted,m+0x20,sizeof predicted);
        predicted_attacks=m[0x45];
        advance_fighter(&predicted,m[0x33],&predicted_attacks,m+0x6300,m+0x6360,m+0x63be);
    }
    if(checking && m[pc]==0x60) {
        if(memcmp(&predicted,m+0x20,sizeof predicted) || predicted_attacks!=m[0x45]) {
            fprintf(stderr,"motion mismatch in scene %u at %04x, t=%u\n",scene,pc,t);
            exit(3);
        }
        motion_checks++;
        checking=0;
    }
}
/* Run the port's command decoder, guard AI and contact test against
   the original subroutine with the same state. Check at the outer RTS,
   including tail calls into the command decoder. */
static u8 expected_zp[5][256], *work;
#define K(offset) work[offset]
#define WORK(i) K(i)
#include "combat.h"
#define body_map (m+0x70c6)
#define animation (m+0x6300)
#define copy_fighter(dst,src) memcpy(dst,src,16)
#include "reaction.h"
#undef K
static u8 active_test[5], call_sp[5], contact;
static unsigned checks[5];
static void check_combat(void) {
    int id=pc==0x6540?0:pc==0x6b00?1:pc==0x7366?2:pc==0x7207?3:pc==0x0be3?4:-1;
    if(id>=0) {
        if(active_test[id])fail();
        active_test[id]=1;
        call_sp[id]=s;
        work=expected_zp[id];
        memcpy(work,m,256);
        if(id==0)command(a);
        else if(id==1)guard_command(m+0xbfe1,m+0x6c6c,x);
        else if(id==2)contact=strike(y,m+0x7300);
        else if(id==3)reaction();
        else regenerate();
    }
    if(m[pc]!=0x60)return;
    for(id=0;id<5;id++)if(active_test[id]&&call_sp[id]==s) {
        for(int j=0;j<256;j++)if(m[j]!=expected_zp[id][j]){
            fprintf(stderr,"scene %u call %d #%u $%02x: %u vs %u at %04x\n",
                scene,id,checks[id],j,expected_zp[id][j],m[j],pc);
            fail();
        }
        if(id==2&&a!=contact)fail();
        active_test[id]=0;
        checks[id]++;
    }
}

static void execute(void) {
    origin=pc;
    if(continuous && pc==0x6811 && captured!=flips && (m[7]==32||m[7]==64)){
        captured=flips;
        fprintf(logfile,"backdrop %u %u %u %u\n",flips,m[0x62],m[0x72],m[0x44]);
        fwrite(m+256*m[7],1,8192,scenery);
    }
    if((pc>=0x6540 && pc<0x7480)||(pc>=0xbe3 && pc<0xc21))check_combat();
    if(pc>=0x6400 && pc<0x653c) check_motion();
    if(!seen[pc]) {
        seen[pc]=1;
        fprintf(logfile,"pc %04x %02x\n",pc,m[pc]);
    }
    if(pc==0xfca8) {
        /* Apple monitor WAIT, A in, A=0 on return. */
        unsigned delay=a?a:256;
        m[256+s]=1; /* final PHA in WAIT */
        t+=(14+27*delay+5*delay*delay)/2; c=1; v=0; a=nz(0); pc=pop16()+1; return;
    }
    if(pc==0x1903 || pc==0x1906 || pc==0x1909 || pc==0x190c) {
        fprintf(logfile,"draw %u %04x %04x %u %u %u %u %u %u %u\n",
                flips,pc,word(3),m[5],m[6],m[0x10],m[15],m[0x20],m[0x21],m[0x3e]);
        draws++;
    }
    if(pc==0xd22) fprintf(logfile,"event %u %04x\n",t,word(0xf7)+m[0xf6]);
    if(pc==0xd00) fprintf(logfile,"song %u %04x\n",t,word(0xf7));
#ifdef LIFTED
    if(lifted()) return;
    if(seen[pc]!=2) { fprintf(stderr,"patched %04x %02x\n",pc,m[pc]); seen[pc]=2; }
#endif
    step();
}

static void run(void) {
    while(t<deadline && pc!=0x0300 && pc!=0xc600 && pc!=0xffff) execute();
}
static void call(u16 fn) { push16(0xfffe); pc=fn; run(); if(pc!=0xffff) fail(); }

int main(int argc,char **argv) {
    if(argc<4 || (argc<5 && (!strcmp(argv[3],"effect") || !strcmp(argv[3],"music")))) return 1;
    scene=atoi(argv[1]); deadline=atoi(argv[2]);
    if(scene>5) return 1;
    char name[40];
    snprintf(name,sizeof name,"%u.ram",scene);
    FILE *ram=fopen(name,"rb");
    if(!ram || fread(m,1,65536,ram)!=65536) return 1;

    fclose(ram);
    sound=fopen("sound.bin","wb"); video=fopen("video.bin","wb"); logfile=fopen("trace.txt","w");
    if(!sound || !video || !logfile) return 1;
    s=255; page=(scene<2)?64:32;
    if(strcmp(argv[3],"campaign"))m[0xc4]=1;
    if(!strcmp(argv[3],"campaign")) {
        unsigned acc,rx,ry,flags_in,sp,k,p,when,button;
        continuous=1;scenery=fopen("scenery.hgr","wb");
        if(scanf("%u%u%u%u%u%u%u%u",&p,&acc,&rx,&ry,&flags_in,&sp,&k,&page)!=8)return 1;
        pc=p;a=acc;x=rx;y=ry;flags(flags_in);s=sp;key=k;
        while(scanf("%u%u",&when,&button)==2) {
            unsigned end=deadline;deadline=when;run();deadline=end;key=button;
        }
        run();
    } else if(!strcmp(argv[3],"music")) {
        m[0x86]=m[0x4f]=1;
        unsigned p=strtoul(argv[4],NULL,16);
        m[0xf7]=p; m[0xf8]=p>>8;
        call(0xd00);
    } else if(!strcmp(argv[3],"effect")) {
        m[0xba]=30;
        call(strtoul(argv[4],NULL,16));
    } else if(!strcmp(argv[3],"pose")) {
        m[7]=32; m[0x50]=0; page=32;
        int id,upper,face,head;
        while(scanf("%d%d%d%d",&id,&upper,&face,&head)==4) {
            memset(m+8192,128,8192);
            m[0x20]=id; m[0x21]=upper; m[0x22]=face?22:17;
            m[0x2c]=face?255:1; m[0x3e]=head; m[0x4d]=0;
            call(0x6811);
            picture();
        }
    } else {
        const u16 entry[]={0xb77c,0x250,0x2b4,0xb700,0xb700,0x1bf9};
        pc=entry[scene];
        if(scene==5) { s=0xe4; a=128; x=0xd5; y=1; flags(pop()); pc=pop16(); }
        picture();
        unsigned when,button;
        while(scanf("%u%x",&when,&button)==2) {
            unsigned end=deadline; deadline=when; run(); deadline=end; key=button|128;
        }
        run();
    }
    fprintf(logfile,"combat_checks %u %u %u %u\n",checks[0],checks[1],checks[2],checks[3]);
    fprintf(logfile,"motion_checks %u\n",motion_checks);
    fprintf(logfile,"end %u %04x %u %u %u\n",t,pc,flips,edges,draws);
    printf("%u %u cycles pc=%04x %u frames %u speaker edges %u draws\n",scene,t,pc,flips,edges,draws);
    FILE *last=fopen("last.ram","wb"); fwrite(m,1,65536,last); fclose(last);
    return 0;
}
