"""Small 6502 reference runner for the supplied US PRG's bank routines.

Only the addressing modes used by the reference routines are implemented.
No system calls, disk access or host code execution. Peripheral writes stay
in private RAM. PRG writes select the switchable bank.
Tests can intercept individual services such as controller reads.
"""
class Reference:
    def __init__(self,rom,bank):
        self.m=bytearray(65536)
        self.m[0x8000:0xc000]=rom[16+bank*16384:16+(bank+1)*16384]
        self.m[0xc000:]=rom[16+7*16384:]
        self.bank=bank
        self.banks=[rom[16+i*16384:16+(i+1)*16384] for i in range(8)]
        self.visits=None
        self.hooks={}
        self.writes=[]
        self.calls=[]

    def run(self,pc,a=0,x=0,y=0,carry=0):
        m=self.m
        stack=[]
        n=z=overflow=False
        c=carry
        self.writes.clear()
        self.calls.clear()
        for _ in range(300000):
            if self.visits is not None:
                self.visits[7 if pc>=0xc000 else self.bank][pc&16383]=1
            if pc in self.hooks:
                self.calls.append((pc,a,x,y))
                a,x,y,c=self.hooks[pc](a,x,y,c)
                z=a==0;n=a>=128
                op=0x60
            else:
                op=m[pc];pc+=1
            if op==0x40:return a,x,y,c
            if op==0x60:
                if not stack:return a,x,y,c
                pc=1+stack.pop()+256*stack.pop()
                continue
            if op in (0x20,0x4c,0x6c):
                dest=m[pc]+256*m[pc+1]
                if op==0x20:stack.extend(((pc+1)>>8,(pc+1)&255))
                if op==0x6c:dest=m[dest]+256*m[dest+1]
                pc=dest
                continue
            if op&31==16:
                rel=m[pc];pc+=1
                if (not n,n,not overflow,overflow,not c,c,not z,z)[op>>5]:
                    pc+=rel if rel<128 else rel-256
                continue
            if op in (0xea,0xd8,0x78,0x58):continue
            if op==0x9a:
                if x!=255:raise ValueError('unexpected stack reset')
                stack.clear()
                continue
            if op==0x08:stack.append((n,overflow,z,c));continue
            if op==0x28:n,overflow,z,c=stack.pop();continue
            if op==0x48:stack.append(a);continue
            if op in (0x18,0x38):c=op>>5;continue
            if op==0x68:a=q=stack.pop()
            elif op==0xaa:x=q=a
            elif op==0x8a:a=q=x
            elif op==0xa8:y=q=a
            elif op==0x98:a=q=y
            elif op==0xe8:x=q=(x+1)&255
            elif op==0xca:x=q=(x-1)&255
            elif op==0xc8:y=q=(y+1)&255
            elif op==0x88:y=q=(y-1)&255
            else:
                group=op&3
                mode=op&31
                kind=op>>5
                if op in (0x0a,0x2a,0x4a,0x6a):v=a;adr=None
                else:
                    adr=m[pc];pc+=1
                    if mode in (0x09,0x00,0x02):adr=pc-1
                    elif mode in (0x0c,0x0d,0x0e,0x19,0x1c,0x1d,0x1e):
                        adr+=256*m[pc];pc+=1
                        if mode>=0x19:adr+=y if mode==0x19 or op==0xbe else x
                    elif mode in (0x01,0x11):
                        if mode==1:adr=(adr+x)&255
                        adr=m[adr]+256*m[(adr+1)&255]+(y if mode==17 else 0)
                    elif mode in (0x14,0x15,0x16):adr=(adr+(y if op in (0x96,0xb6) else x))&255
                    elif mode not in (4,5,6):raise ValueError((hex(pc-2),hex(op)))
                    v=m[adr]
                if op in (0x24,0x2c):
                    n=v>=128;overflow=bool(v&64);z=not (a&v);continue
                if kind==4:
                    if adr>=0x8000:
                        if not 0xffd0<=adr<=0xffd7:raise ValueError(('PRG write',hex(adr)))
                        self.bank=(y,a,x)[group]&7
                        m[0x8000:0xc000]=self.banks[self.bank]
                        continue
                    m[adr]=(y,a,x)[group]
                    if 0x4000<=adr<=0x4017:self.writes.append((adr,m[adr]))
                    continue
                if kind==5:
                    q=v
                    if group==0:y=v
                    elif group==1:a=v
                    else:x=v
                elif (kind==6 and group!=2) or op in (0xe0,0xe4,0xec):
                    q=(a if group==1 else x if kind==7 else y)-v
                    c=int(q>=0);q&=255
                elif group==1:
                    if kind==0:a|=v
                    elif kind==1:a&=v
                    elif kind==2:a^=v
                    elif kind in (3,7):
                        total=a+(v if kind==3 else 255-v)+c
                        overflow=bool((a^total)&(a^(v if kind==7 else 255-v))&128)
                        a=total&255;c=total>>8
                    else:raise ValueError(hex(op))
                    q=a
                elif group==2:
                    if kind<=1:q=((v<<1)+(c if kind else 0))&255;c=v>>7
                    elif kind<=3:q=(v>>1)+(c*128 if kind==3 else 0);c=v&1
                    elif kind==6:q=(v-1)&255
                    else:q=(v+1)&255
                    if adr is None:a=q
                    else:m[adr]=q
                else:raise ValueError((hex(pc),hex(op)))
            n=q>=128;z=q==0
        raise ValueError(('reference routine exceeded limit',hex(pc)))

def sound_frames(rom,code,count):
    cpu=Reference(rom,1)
    # Bank 7 play_sound wraps the bank 1 initializer with bank switches.
    cpu.m[0xc16b:0xc16e]=bytes.fromhex('4c9b87')
    cpu.run(0x8712)
    cpu.run(0x879b,code)
    for i in range(count):
        cpu.run(0x80d5)
        yield bytes(cpu.m[0x4000:0x4016]),tuple(cpu.writes)
