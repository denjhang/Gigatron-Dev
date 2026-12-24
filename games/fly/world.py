"""Fly on GT. vCPU7 and native ROM flight dynamics and raster composition over a height field."""
import math
import art
import jet
import archipelago
import v7
from v7 import *

FRAME, PAD, T2, T3 = 14, 15, 0x88, 0x8a
LAST, DRAWS, LATE, READY, KEYS, LEAN, PITCH, BOOST = range(0x50, 0x58)
X, Y, VX, VY, SHIP, POINT, TMP, IDX = range(0x58, 0x68, 2)
SIGHT, OFFSET, SRC, GAUGE = range(0x68, 0x70, 2)
PAGE, CX, CY, ALT, YAW, ROLL, HORIZON, FX, FY = range(0x70, 0x79)
WIDE, TALL = 160, 56
FRONT, BACK = 16, 72
FLY_SYS = 0x6400
GUTTER = 160
JET = 36
SINE = 14
CONTROL = 22
COMPASS = 23
ALT_BAR, BOOST_BAR = 28, 29
# The stock span decoder and the accelerated targeting code have
# mutually exclusive use of $6a..6b.
AGE, VISIBLE, LOCK, HITS = 0x3f, 0x6a, 0x6b, 0x6f
START_X, START_Y, START_ALT = 64, 118, 18
VEL = 144


def tail(pg):
    return pg*256 + GUTTER


def span_pages(pixels, first, count):
    # Zero-sized runs link to the next 96-byte strip. A null link ends a sprite.
    raw = art.spans(pixels)
    i = 0
    for page_no in range(first, first+count):
        data = bytearray()
        while raw[i+2] and len(data)+raw[i+2]+6 <= 96:
            size = 3 + raw[i+2]
            data.extend(raw[i:i+size])
            i += size
        data.extend((*word(tail(page_no+1) if raw[i+2] else 0), 0))
        put(tail(page_no), data)
        if not raw[i+2]:
            return
    raise ValueError('Sprite exceeds its reserved strips')


def fighters(vox):
    for k,(pixels,offsets) in enumerate(jet.poses(vox)):
        span_pages(pixels, JET+4*k, 4)
        for j,(dx,dy) in enumerate(offsets):
            put(tail(CONTROL)+52+4*k+2*j,word(dx+dy*256))


def panel():
    p = [bytearray([16]*160) for _ in range(8)]
    art.label(p, 3, 1, 'FLY', 63)
    art.label(p, 23, 1, 'ALT', 57)
    art.label(p, 112, 1, 'SPD', 57)
    for line in p[1:6]:
        for x in (18, 61, 106):
            line[x] = 37
    for x in (37, 126):
        p[2][x:x+21] = p[4][x:x+21] = bytes([32])*21
    p[0][81:84] = p[6][81:84] = bytes([31,63,31])
    for y,row in enumerate(p):
        put((8+y)*256,row)
    # A 360 degree compass on a 64-pixel circular tape, repeated for reads.
    tape = [bytearray([16]*64) for _ in range(5)]
    for x in range(4,64,8):
        tape[2][x] = 42
        if x % 16 == 12:
            tape[1][x] = tape[3][x] = 37
    for x, glyph in enumerate(((17,25,21,19,17), (15,8,14,8,15),
                               (15,8,15,1,15), (17,17,21,21,10))):
        for j, mask in enumerate(glyph):
            for k in range(5):
                if mask & (16>>k):
                    tape[j][6+16*x+k] = 31 if not x else 63
    for j,row in enumerate(tape):
        put(tail(COMPASS+j), row+row[:32])
    for pg, color in ((ALT_BAR,61), (BOOST_BAR,31)):
        put(tail(pg), bytes([color]*21+[37]*21))


def assets(vox):
    heights, colors = archipelago.world()
    assert len(heights)==len(colors)==128**2 and max(heights)<=31 and max(colors)<64
    for y in range(128):
        put((128+y)*256, heights[128*y:128*(y+1)]+colors[128*y:128*(y+1)])
    # Hide both render buffers until the very first complete frame.
    put(0x100,bytes(b for y in range(120) for b in (8+min(y,7),0)))
    for side, pg in enumerate((FRONT,BACK)):
        rows = bytes(b for y in range(112) for b in (pg+y//2,0))
        for j in range(3):
            put(tail(8+3*side+j),rows[80*j:80*(j+1)])
    for i in range(256):
        put(tail(SINE+i//32)+2*(i%32),word(round(VEL*math.sin(i*math.pi/128))))
    for i in range(17):
        turn = round((i-8)*.375)
        bank = 3+round((i-8)*.375)
        put(tail(CONTROL)+3*i,[turn&255,JET+4*bank,GUTTER+52+bank*4])
    # At high altitude the tracking camera looks down across the ridges.
    put(tail(32), bytes(min(8,max(2,(a-11)//2)) for a in range(47)))
    put(tail(33),bytes([31,16]*8+[16]*16))
    fighters(vox)
    panel()


def jump(address):
    LDI(0); emit(0x3f, *word(address-2))


def stamp(origin,dx,dy,color):
    LDWI(dy*256+dx); ADDW(origin); STW(T2); LDWI(color); DOKE(T2)


def code(accelerated):
    with page(0x200):
        label('start')
        MOVIW(0x0b00,0x22); LDI(2); SYS(80)
        if accelerated:
            MOVIW(0x400,T3); MOVIW(0xa0,T2); COPYN(96)
        MOVIW(START_X*256+128,X); MOVIW(START_Y*256+128,Y)
        for r,n in [(PAGE,FRONT),(YAW,0),(ALT,START_ALT),(LEAN,8),(PITCH,6),
                    (READY,0),(LAST,0),(DRAWS,0),(LATE,0)]:
            MOVQB(n,r)
        MOVQB(0,GAUGE)
        if accelerated:
            MOVQB(0,HITS); MOVQB(0,AGE)
        label('loop')
        if accelerated:
            MOVIW(0x6430,0x22); SYS(28)
        else:
            CALLI('control')
            LD(YAW); CALLI('vector'); STW(VX)
            LD(YAW); ADDI(192); CALLI('vector'); STW(VY)
            CALLI('advance')
        label('afterMove')
        if accelerated:
            MOVIW(FLY_SYS,0x22); SYS(28)
            MOVIW(0x6460,0x22); SYS(28)
            LD(VISIBLE); BEQ('noFoe')
            MOVIW(0x6410,0x22); SYS(28)
            label('noFoe')
        else:
            CALLI('render')
        CALLI('compose')
        if accelerated:
            MOVIW(0x6470,0x22); SYS(28)
            MOVW(SHIP,T2); MOVIW(0x6410,0x22); SYS(28)
            MOVIW(0x6450,0x22); SYS(28)
        else:
            CALLI('sprite')
            CALLI('exhaust')
            CALLI('guns')
        # Publish only completed buffers. Allow a full refresh to sync if
        # the raycaster exceeded the three-scan budget.
        LD(READY); BNE('timed')
        INC(READY); BRA('resync')
        label('timed')
        LD(FRAME); SUBW(LAST); ANDI(255); SUBI(3); BLT('wait')
        INC(LATE)
        label('resync')
        LD(FRAME); SUBI(2); ST(LAST)
        label('wait')
        LD(FRAME); SUBW(LAST); ANDI(255); SUBI(3); BLT('wait')
        LD(FRAME); ST(LAST)
        if accelerated:
            MOVIW(0x6440,0x22); SYS(28)
        else:
            CALLI('hud')
            MOVIW(0x110,T2)
            LD(PAGE); XORI(FRONT); BNE('swapB')
            MOVQB(8,T3+1); BRA('commit')
            label('swapB'); MOVQB(11,T3+1)
            label('commit')
            for i,size in enumerate((80,80,64)):
                MOVQB(GUTTER,T3); COPYN(size)
                if i<2: INC(T3+1)
        INC(DRAWS)
        LD(PAGE); XORI(FRONT^BACK); ST(PAGE)
        BRA('loop')

    # The stock target keeps the vCPU versions of motion and rendering.
    if not accelerated:
        with page(0x300):
            label('control')
            LD(PAD); XORI(255); ANDI(0xcf); ST(KEYS)
            for name,reg,plus,minus,mid in [('bank',LEAN,1,2,8), ('pitch',PITCH,8,4,6)]:
                LD(KEYS); ANDI(plus+minus); BEQ(name+'centre')
                XORI(plus); BEQ(name+'plus')
                XORI(plus+minus); BEQ(name+'minus')
                label(name+'centre')
                LD(reg); SUBI(mid); BEQ(name+'done'); BGT(name+'minus')
                label(name+'plus')
                LD(reg); SUBI(2*mid); BGE(name+'done'); INC(reg); BRA(name+'done')
                label(name+'minus')
                LD(reg); BEQ(name+'done'); SUBI(1); ST(reg)
                label(name+'done')
            LD(LEAN); SUBI(8); ST(ROLL)
            LD(LEAN); STW(TMP); LSLW(); ADDW(TMP); ADDI(GUTTER); ADDHI(CONTROL); STW(POINT)
            PEEKV(POINT); ADDW(YAW); ST(YAW)
            LD(KEYS); ANDI(64); ST(BOOST)
            LD(KEYS); ANDI(12); BEQ('holdAlt')
            XORI(8); BEQ('climb')
            XORI(12); BNE('holdAlt')
            LD(ALT); SUBI(7); BLE('holdAlt')
            LD(ALT); SUBI(1); ST(ALT); BRA('holdAlt')
            label('climb')
            LD(ALT); SUBI(46); BGE('holdAlt'); INC(ALT)
            label('holdAlt'); RET()

            label('vector')
            # Sinusoid is stored as eight 32-word chunks in unused scanline RAM.
            ST(IDX); ANDI(31); LSLW(); ADDI(GUTTER); ST(TMP)
            LD(IDX); LSLW(); LSLW(); LSLW()
            LD(0x19); ADDI(SINE); ST(TMP+1)
            DEEKV(TMP); RET()

        with page(0x400):
            label('advance')
            LD(BOOST); BEQ('cruise')
            for v in (VX,VY):
                LDW(v); LSLW(); STW(v)
            label('cruise')
            for a,d,b,f in ((X,VX,CX,FX),(Y,VY,CY,FY)):
                LDW(a); ADDW(d); STW(a); ST(f)
                LD(a+1); ANDI(127); ST(a+1); ST(b)
            # The player flies ahead of the chase camera. Force a climb if
            # either point would go below the local clearance envelope.
            LD(CX); ST(TMP); LD(CY); ORI(128); ST(TMP+1)
            PEEKV(TMP); ADDI(5); STW(IDX)
            LD(ALT); SUBW(IDX); BGE('eyeClear')
            LD(IDX); ST(ALT)
            label('eyeClear')
            LDW(VX); LSLW(); LSLW(); ADDW(X); LD(0x19); ANDI(127); ST(TMP)
            LDW(VY); LSLW(); LSLW(); ADDW(Y); LD(0x19); ORI(128); ST(TMP+1)
            PEEKV(TMP); ADDI(6); STW(IDX)
            LD(ALT); SUBW(IDX); BGE('jetClear')
            LD(IDX); ST(ALT)
            label('jetClear')
            LD(ALT); ADDI(GUTTER); ADDHI(32); emit(0xad); STW(TMP)
            LD(PITCH); ADDI(16); SUBW(TMP); ST(HORIZON)
            RET()
    with page(0x48a):
        label('compose')
        LD(LEAN); ADDI(72); ST(SHIP)
        LD(PITCH); STW(TMP); LD(PAGE); ADDI(40); SUBW(TMP); ST(SHIP+1)
        LD(BOOST); BEQ('shipSet')
        LD(SHIP+1); SUBI(2); ST(SHIP+1)
        label('shipSet')
        if not accelerated:
            MOVQB(80,SIGHT); LD(PAGE); ADDI(22); ST(SIGHT+1)
        LD(LEAN); STW(TMP); LSLW(); ADDW(TMP); ADDI(GUTTER+1); ADDHI(CONTROL); STW(POINT)
        MOVQB(GUTTER,T3); PEEKV(POINT); ST(T3+1)
        INC(POINT); PEEKV(POINT); ST(SRC); MOVQB(CONTROL,SRC+1)
        RET()

        if not accelerated:
            label('sprite')
            DEEKV(T3); STW(OFFSET); ADDW(SHIP); STW(T2); ADDSV(2,T3)
            PEEKV(T3); BEQ('link'); INCV(T3)
            label('copy'); COPY(); BNE('copy'); BRA('sprite')
            label('link'); LDW(OFFSET); BEQ('complete')
            STW(T3); BRA('sprite')
            label('complete'); RET()

    if accelerated:
        return
    with page(0x500):
        label('exhaust')
        MOVQB(2,IDX)
        label('flame')
        DEEKV(SRC); ADDW(SHIP); STW(T2)
        LDWI(0x1f3f); DOKE(T2); INC(T2+1)
        LDWI(0x0b1f); DOKE(T2)
        LD(BOOST); BEQ('nextJet')
        INC(T2+1); LDWI(0x071f); DOKE(T2)
        INC(T2+1); LDWI(0x030b); DOKE(T2)
        LD(DRAWS); ANDI(1); BEQ('nextJet')
        INC(T2+1); LDWI(0x0307); DOKE(T2)
        label('nextJet'); ADDSV(2,SRC)
        emit(0x7a,IDX,(names['flame']-2)&255); RET()

        label('guns')
        LDWI(0x3f3f); STW(TMP)
        for x,y in [(-6,0),(4,0),(-1,-3),(-1,3)]:
            LDWI(y*256+x); ADDW(SIGHT); STW(T2); LDW(TMP); DOKE(T2)
        LD(KEYS); ANDI(128); BEQ('cease')
        LD(DRAWS); ANDI(1); BEQ('far')
        for x in (-10,8): stamp(SIGHT,x,8,0x1f3f)
        BRA('cease')
        label('far')
        for x in (-5,3): stamp(SIGHT,x,4,0x0b1f)
        label('cease'); RET()

    with page(tail(30)):
        label('hud')
        LD(YAW); LSLW(); LSLW(); LSLW(); LSLW(); LSLW(); LSLW()
        LD(0x19); ADDI(56); ANDI(63); ADDI(GUTTER); ST(IDX)
        SUBW(GAUGE); ANDI(255); emit(0x3f,*word(tail(31)-2))
        LD(IDX); ST(GAUGE)
        jump(tail(34))
    with page(tail(34)):
        label('compass')
        for j in range(5):
            LD(GAUGE); ST(T3); MOVQB(COMPASS+j,T3+1)
            MOVIW(0x942+j*256,T2); COPYN(32)
        jump(tail(31))
    with page(tail(31)):
        label('gauges')
        LD(ALT)
        for _ in range(7): LSLW()
        LD(0x19); STW(TMP)
        LDWI(tail(ALT_BAR)+24); SUBW(TMP); STW(T3)
        MOVIW(0x0b25,T2); COPYN(21)
        LD(BOOST); BEQ('dry')
        MOVIW(tail(BOOST_BAR),T3); BRA('speed')
        label('dry'); MOVIW(tail(BOOST_BAR)+11,T3)
        label('speed'); MOVIW(0x0b7e,T2); COPYN(21)
        RET()


def assemble(vox,accelerated):
    assets(vox)
    if accelerated:
        # Sky profiles use unused bytes at the ends of display pages.
        # The sun sits at a fixed compass bearing beyond the relief.
        for pg,lo,hi in ((64,0,0),(65,7,8),(66,7,9),(67,7,10),
                         (68,7,12),(69,7,15),(70,7,13),
                         (35,11,12),(127,9,14),(7,8,15)):
            shade = []
            for d in range(38,-58,-1):
                c = 36 if d<=-4 else 56 if d<=-2 else 57 if d<=0 else 62 if d<=5 else 57 if d<=17 else 53
                if lo and lo<=d<=hi:
                    if pg in (35,127,7):
                        c = 47 if d in (lo,hi) else 31
                    else:
                        c = 62 if d==lo else 63
                shade.append(c)
            put(tail(pg),shade)
        import intercept
        intercept.data()
        # Indexed material strips occupy $a0..$ff. The second set gives
        # distant ridges a cooler, lower-contrast palette.
        styles = [
            (36,36,57,36,36), (56,57,56,56,56), (57,57,61,57,57),
            (47,47,63,47,62), (20,4,4,20,20), (4,24,24,4,20),
            (24,25,4,24,41), (9,25,25,9,25), (25,25,9,25,41),
            (21,42,42,21,42), (42,42,21,42,42), (63,63,58,63,63),
        ]
        put(0x400,bytes(c for t in styles for c in t[:4])+
                  bytes(t[4] for t in styles for _ in range(4)))
        indices = {t[0]:k for k,t in enumerate(styles)}
        indices.update({61:2,58:10})
        for y in range(128):
            for x in range(128):
                i = 0x8080+256*y+x
                v7.image[i] = 160+4*indices[v7.image[i]]
        # Quarter squares for the view rotation in the ROM.
        put(0x300,bytes((i*i//4)&255 for i in range(256)))
        put(0x500,bytes(i*i//1024 for i in range(256)))
        put(0x600,bytes(i//2 for i in range(256)))
    else:
        import stock
        stock.assemble()
    code(accelerated)
    fragments=[]
    def region(start,end,name,kind='DATA'):
        fragments.append(dict(module='flight',name=name,start=start,end=end,kind=kind))
    region(256,496,'videoTable')
    for pg in range(2,128):
        if pg>=8:
            assert pg<16 or not any(v7.used[pg*256:pg*256+160]), hex(pg)
            region(pg*256,pg*256+160,'panel' if pg<16 else 'terrain buffer','DATA' if pg<16 else 'BSS')
        start = pg*256 + (160 if pg>=8 else 0)
        end = (pg+1)*256
        occupied = v7.used[start:end]
        if any(occupied):
            code_at = [k for k,v in v7.names.items() if v==start]
            region(start,start+occupied.rindex(1)+1,code_at[0] if code_at else 'tables','CODE' if code_at else 'DATA')
    region(0x8000,0x10000,'height and material' if accelerated else 'height and albedo')
    return gt1(0x200),{k:v for k,v in globals().items() if k.isupper() and type(v)==int},fragments
