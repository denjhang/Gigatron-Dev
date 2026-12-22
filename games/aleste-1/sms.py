"""Run the PSG path of the local Power Strike cartridge offline.
Only the Z80 instructions and flags used by bank 7 are implemented.
"""
from hashlib import sha256
from io import BytesIO
from zipfile import ZipFile
from pathlib import Path


def cartridge():
    with ZipFile(Path(__file__).resolve().parents[1]/'Power-Strike_SEGA-Master-System_EN.zip') as outer:
        with ZipFile(BytesIO(outer.read('Power Strike (1988)(Compile - Sega).zip'))) as inner:
            rom = inner.read('Power Strike (1988)(Compile - Sega).bin')
    if sha256(rom).hexdigest() != '247fd3d9d16bbf293086567d55ad4d2dd4dff5fb839a3a2c85f59ad1124e73b1':
        raise ValueError('Unknown SMS driver revision')
    return rom


class Driver:
    def __init__(self,rom):
        self.mem=bytearray(65536)
        self.mem[:0xc000]=rom[:0x8000]+rom[0x1c000:]
        self.reg=[0]*18
        self.call(0x8010)

    def call(self,pc,a=0):
        m,r=self.mem,self.reg
        r[7]=a
        alt=self.reg[8:16]
        stack=[0]
        ports=[]
        # B C D E H L F A, IX stored at 16:18. F holds S,Z,C.
        def word(i):
            return r[i]*256+r[i+1]
        def put(i,v):
            r[i]=v>>8&255
            r[i+1]=v&255
        def flag(v):
            return (v&128) | (0 if v&255 else 64) | int(v<0 or v>255)
        def cond(i):
            assert i in (0,1,2,3,6,7)
            return bool(r[6] & (64,1,0,128)[i//2])==bool(i&1)
        for _ in range(20000):
            if not pc:
                r[8:16]=alt
                return ports
            here=pc
            op=m[pc]
            pc+=1
            ix=op==0xdd
            if ix:
                op=m[pc]
                pc+=1
            x,y,z=op>>6,op>>3&7,op&7
            p=y&6
            pair=16 if ix and p==4 else p
            h=16 if ix else 4
            addr=word(h)
            if ix and (op==203 or 0x34<=op<=0x36 or (x in (1,2) and (z==6 or (x==1 and y==6)))):
                addr+=(m[pc]^128)-128
                pc+=1
            nn=m[pc]+256*m[pc+1]
            if op in (0xf3,0xfb,0):
                continue
            if op==0x08:
                alt[6:],r[6:8]=r[6:8],alt[6:]
            elif op==0xd9:
                alt[:6],r[:6]=r[:6],alt[:6]
            elif op==0xeb:
                r[2:4],r[4:6]=r[4:6],r[2:4]
            elif op==0xd3:
                if m[pc]==0x7f: ports.append(r[7])
                pc+=1
            elif op==0x2f: r[7]^=255
            elif op in (0x07,0x0f,0x17,0x1f):
                v=r[7]
                carry=r[6]&1 if op&16 else (v&1 if op&8 else v>>7)
                r[6]=(r[6]&192)|(v&1 if op&8 else v>>7)
                r[7]=(v>>1|carry<<7) if op&8 else (v*2+carry)&255
            elif op==0xcb:
                cb=m[pc]
                pc+=1
                k=cb&7
                bit=cb>>3&7
                v=m[addr] if k==6 else r[k]
                if cb<64:
                    c=r[6]&1
                    if bit in (0,2,4):
                        carry=v>>7
                        v=(v*2+(carry if bit==0 else c if bit==2 else 0))&255
                    else:
                        assert bit in (1,3,7)
                        carry=v&1
                        v=(v>>1)|((carry if bit==1 else c if bit==3 else 0)<<7)
                    r[6]=flag(v)|carry
                elif cb<128:
                    r[6]=flag(v & (1<<bit)) | (r[6]&1)
                    continue
                elif cb<192: v &= ~(1<<bit)
                else: v |= 1<<bit
                if k==6: m[addr]=v
                else: r[k]=v
            elif op==0xed:
                sub=m[pc]
                pc+=1
                if sub==0xb0:
                    n=word(0)
                    src,dst=word(4),word(2)
                    assert 0<n<256 and dst>=0xc000
                    m[dst:dst+n]=m[src:src+n]
                    put(0,0);put(4,src+n);put(2,dst+n)
                elif sub==0x42:
                    v=word(4)-word(0)-(r[6]&1)
                    put(4,v)
                    r[6]=(r[4]&128)|(64 if not word(4) else 0)|int(v<0)
                else: raise ValueError(hex(here),hex(sub))
            elif op==0x10 or op==0x18 or op&0xe7==0x20:
                if op==0x10: r[0]=(r[0]-1)&255
                jump=(r[0]!=0) if op==0x10 else (op==0x18 or cond(y-4))
                pc+=1+(((nn&255)^128)-128 if jump else 0)
            elif op==0xe9: pc=word(h)
            elif op in (0xc3,0xcd) or op&0xc7 in (0xc2,0xc4):
                pc+=2
                if op in (0xc3,0xcd) or cond(y):
                    if op&4: stack.append(pc)
                    pc=nn
            elif op==0xc9 or op&0xc7==0xc0:
                if op==0xc9 or cond(y): pc=stack.pop()
            elif op&0xcf==0xc5: stack.append(word(pair))
            elif op&0xcf==0xc1: put(pair,stack.pop())
            elif op in (0x32,0x3a,0x22,0x2a):
                pc+=2
                if op==0x32: m[nn]=r[7]
                if op==0x3a: r[7]=m[nn]
                if op==0x22: m[nn:nn+2]=bytes([r[h+1],r[h]])
                if op==0x2a: put(h,m[nn]+256*m[nn+1])
            elif op in (2,10,18,26):
                if op&8: r[7]=m[word(p)]
                else: m[word(p)]=r[7]
            elif x==0 and z==1:
                if y&1:
                    v=word(h)+word(pair)
                    put(h,v)
                    r[6]=(r[6]&192)|(v>>16)
                else:
                    put(pair,nn);pc+=2
            elif x==0 and z==3:
                put(pair,word(pair)+(-1 if y&1 else 1))
            elif x==1 or (x==0 and z in (4,5,6)):
                if x==1: v=m[addr] if z==6 else r[z]
                elif z==6: v=m[pc];pc+=1
                else:
                    v=((m[addr] if y==6 else r[y])+(1 if z==4 else -1))&255
                    r[6]=flag(v)|(r[6]&1)
                if y==6: m[addr]=v
                else: r[y]=v
            elif x==2 or (x==3 and z==6):
                if x==3: v=m[pc];pc+=1
                else: v=m[addr] if z==6 else r[z]
                a=r[7]
                if y==0: a+=v
                elif y==1: a+=v+(r[6]&1)
                elif y in (2,7): a-=v
                elif y==3: a-=v+(r[6]&1)
                elif y==4: a&=v
                elif y==5: a^=v
                else: a|=v
                r[6]=flag(a)
                if y!=7: r[7]=a&255
            else: raise ValueError(hex(here),hex(op))
        raise ValueError('driver did not return',hex(pc))

    def frames(self,n,limit=7200):
        self.call(0x8016,n)
        noise=0
        for _ in range(limit):
            io=self.call(0x8019)
            if len(io)==11: noise=io[9]&7
            assert len(io) in (10,11)
            tones=[((io[j]&15)+16*io[j+1],15-(io[j+2]&15)) for j in (0,3,6)]
            yield (*tones,(noise,15-(io[-1]&15)))
            if not any(self.mem[0xc132:0xc262:38]): break
