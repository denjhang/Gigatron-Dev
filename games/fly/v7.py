"""Tiny two-pass vCPU7 assembler for the flight loop (one page per routine)."""
from contextlib import contextmanager

image = bytearray(65536)
used = bytearray(65536)
names, refs = {}, []


def put(where, data):
    end = where+len(data)
    assert end<=65536 and not any(used[where:end]), hex(where)
    image[where:end] = data
    used[where:end] = bytes([1])*len(data)


def label(name):
    assert name not in names, name
    names[name] = pc


@contextmanager
def page(at):
    global pc
    pc = at
    yield
    assert pc<=at+248, (hex(at),pc-at)


def emit(*values):
    global pc
    put(pc,bytes(values))
    pc += len(values)


def word(v): return (v&255,v>>8&255)
def LD(i): emit(0x1a,i)
def LDW(i): emit(0x21,i)
def ST(i): emit(0x5e,i)
def STW(i): emit(0x2b,i)
def LDI(i): emit(0x59,i)
def LDWI(i): emit(0x11,*word(i))
def INC(i): emit(0x93,i)
def INCV(i): emit(0x70,i)
def ADDI(i): emit(0xe3,i)
def ADDHI(i): emit(0x33,i)
def ADDW(i): emit(0x99,i)
def ADDV(i): emit(0x66,i)
def SUBI(i): emit(0xe6,i)
def SUBW(i): emit(0xb8,i)
def ANDI(i): emit(0x82,i)
def ORI(i): emit(0x88,i)
def XORI(i): emit(0x8c,i)
def LSLW(): emit(0xe9)
def PEEKV(i): emit(0xdd,i)
def DEEKV(i): emit(0x41,i)
def DOKE(i): emit(0xf3,i)
def POKEA(i): emit(0x39,i)
def MOVQB(v,i): emit(0x48,i,v)
def MOVIW(v,i): emit(0xb1,i,v>>8,v&255)
def MOVW(src,dst): emit(0xbb,dst,src)
def LDXW(i,base): emit(0x6a,i,*word(base))
def ADDSV(v,i): emit(0xc6,i,v&255)
def COPYN(n): emit(0x35,0xcf,n)
def COPY(): emit(0x35,0xcb)
def BLIT(): emit(0x35,0x48)
def SYS(n): emit(0xb4,(14-n//2)&255)
def RET(): emit(0xff)


def branch(cond,name):
    refs.append((pc+2,name,'branch'))
    emit(0x35,cond,0)


def BEQ(n): branch(0x3f,n)
def BNE(n): branch(0x72,n)
def BLT(n): branch(0x50,n)
def BGE(n): branch(0x53,n)
def BLE(n): branch(0x56,n)
def BGT(n): branch(0x4d,n)


def BRA(n):
    refs.append((pc+1,n,'branch'))
    emit(0x90,0)


def CALLI(n):
    refs.append((pc+1,n,'call'))
    emit(0x85,0,0)


def gt1(entry):
    for addr,name,kind in refs:
        dest = names[name]
        if kind=='call':
            image[addr:addr+2] = bytes(word(dest))
        else:
            assert addr>>8==dest>>8,name
            image[addr]=(dest-2)&255
    data = bytearray()
    for hi in range(1,256):
        u=used[hi*256:hi*256+256]
        if not any(u): continue
        a,b=u.index(1),u.rindex(1)+1
        data.extend((hi,a,(b-a)&255))
        data.extend(image[hi*256+a:hi*256+b])
    data.extend((0,entry>>8,entry&255))
    return data
