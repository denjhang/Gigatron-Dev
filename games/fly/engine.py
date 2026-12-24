"""Mode 2 flight program. All logic below emits vCPU7 assembly, including HUD."""
from v7 import *
from art import BEACONS

FRAME, PAD = 14,15
T2,T3 = 0x88,0x8a
X,Y,DIR,ALT,KEYS,TURN = 0x40,0x42,0x44,0x45,0x46,0x47
CX,TOP,BUF,INDEX,ORIGIN,POS = 0x48,0x49,0x4a,0x4c,0x4e,0x50
LAST,DRAWS,LATE,SPEED,READY,FLAGS = 0x52,0x53,0x54,0x55,0x56,0x57
WIN = 0x64
SOURCE,DEST,LEFT,HEIGHT,TMP,HEAD = 0x58,0x5a,0x5c,0x62,0x5e,0x60
NEXT,ROWS,LUT = 0xd400,0xd500,0xd700
STRIP,COUNT,CENTRE = 0x90,34,40
ANCHOR = 15*256+80
BODY,SHADOW,DX,DY = LUT,LUT+32,LUT+64,LUT+96
PLUME,MAPS = LUT+128,LUT+160
SHORT,LONG = 0xf800,0xf820


def build_code():
    with page(0x200):
        label('start')
        MOVIW(0xb00,0x22); LDI(2); SYS(80)
        MOVIW(100<<8,X); MOVIW(75<<8,Y)
        for r,v in [(DIR,0),(ALT,4),(TURN,0),(DRAWS,0),(LATE,0),(FLAGS,0),(LAST,0),(HEAD,0),(WIN,0)]:
            MOVQB(v,r)
        MOVIW(STRIP<<8,BUF)
        label('loop')
        CALLI('move')
        CALLI('background')
        CALLI('sprites')
        CALLI('prepare')
        CALLI('gates'); CALLI('panel')
        LD(FRAME); SUBW(LAST); ANDI(255); ST(READY)
        LD(HEAD); BNE('timed'); INC(HEAD); BRA('resync')
        label('timed')
        LD(READY); SUBI(3); BLT('wait')
        INC(LATE)
        label('resync')
        LD(FRAME); ST(LAST)
        label('newframe')
        LD(FRAME); SUBW(LAST); ANDI(255); BEQ('newframe')
        BRA('show')
        label('wait')
        LD(FRAME); SUBW(LAST); ANDI(255); SUBI(3); BLT('wait')
        label('show')
        LD(FRAME); ST(LAST)
        MOVIW(NEXT,T3); MOVIW(0x110,T2); COPYN(112); COPYN(112)
        INC(DRAWS)
        LD(BUF+1); XORI(STRIP^(STRIP+COUNT)); ST(BUF+1)
        BRA('loop')

        # Foreground map entries cancel the global scroll and restore it below.
        label('prepare')
        LD(TOP); LSLW(); ADDHI(ROWS>>8); STW(T3)
        MOVIW(NEXT,T2); COPYN(112); COPYN(112)
        MOVIW(NEXT+2*CENTRE,T2); MOVIW(MAPS,T3)
        LD(BUF+1); XORI(STRIP); BEQ('near')
        MOVIW(MAPS+2*COUNT,T3)
        label('near')
        COPYN(2*COUNT)
        LDWI(NEXT+1); POKEA(CX)
        LDWI(NEXT+2*(CENTRE+COUNT)+1); POKEA(CX)
        LD(CX); STW(TMP); LDI(0); SUBW(TMP); ST(TMP)
        LDWI(NEXT+2*CENTRE+1); POKEA(TMP)
        RET()

    with page(0x300):
        label('move')
        LD(PAD); XORI(255); ANDI(0xcf); ST(KEYS)
        # Only the six pad bits are used. Rearm the course after CLEAR.
        ANDI(0xc0); XORI(0xc0); BNE('steer')
        LD(WIN); BEQ('steer'); MOVQB(0,FLAGS)
        LD(KEYS); ANDI(15); ST(KEYS)
        label('steer')
        LD(KEYS); ANDI(3); BEQ('straight'); XORI(3); BEQ('straight')
        LD(TURN); BEQ('change')
        SUBI(1); ST(TURN); BRA('climb')
        label('change')
        MOVQB(1,TURN)
        LD(KEYS); ANDI(1); BEQ('left')
        LD(DIR); ADDI(1); BRA('rotate')
        label('left')
        LD(DIR); SUBI(1)
        label('rotate')
        ANDI(15); ST(DIR); BRA('climb')
        label('straight')
        MOVQB(0,TURN)
        label('climb')
        LD(KEYS); ANDI(8); BEQ('lower')
        LD(ALT); SUBI(5); BGE('power'); INC(ALT); BRA('power')
        label('lower')
        LD(KEYS); ANDI(4); BEQ('power')
        LD(ALT); SUBI(1); BLE('power'); ST(ALT)
        label('power')
        LD(DIR); LSLW(); STW(INDEX)
        MOVQB(2,SPEED)
        LD(KEYS); ANDI(128); BEQ('slow'); MOVQB(4,SPEED); BRA('velocity')
        label('slow')
        LD(KEYS); ANDI(64); BEQ('velocity'); MOVQB(1,SPEED)
        label('velocity')
        for reg,base in [(X,DX),(Y,DY)]:
            LDXW(INDEX,base); STW(TMP)
            LD(SPEED); SUBI(2); BLT('step'+str(reg)); BEQ('twice'+str(reg))
            LDW(TMP); LSLW(); STW(TMP)
            label('twice'+str(reg))
            LDW(TMP); LSLW(); STW(TMP)
            label('step'+str(reg))
            LDW(TMP); ADDV(reg)
        LD(Y+1); ANDI(127); ST(Y+1)
        LD(X+1); SUBI(80); ST(CX)
        LD(Y+1); SUBI(55); ANDI(127); ST(TOP)
        RET()

    with page(0x400):
        # BLIT wraps x in a 256-byte row. Split only at the world y seam.
        label('background')
        MOVW(BUF,T2); LD(CX); ST(T3)
        LD(TOP); ADDI(CENTRE); ANDI(127); ADDI(8); ST(T3+1)
        SUBI(136-COUNT); BGT('split')
        LDWI(COUNT*256+160); BLIT(); RET()
        label('split')
        STW(LEFT); LDWI(COUNT); SUBW(LEFT); STW(HEIGHT)
        LD(LEFT); ST(LEFT+1); MOVQB(160,LEFT)
        LD(HEIGHT); ST(TMP+1); MOVQB(160,TMP); LDW(TMP); BLIT()
        MOVW(BUF,T2); LD(T2+1); ADDW(HEIGHT); ST(T2+1)
        MOVQB(8,T3+1); LD(CX); ST(T3)
        LDW(LEFT); BLIT(); RET()

        label('sprites')
        LDWI(ANCHOR); ADDW(BUF); STW(ORIGIN)
        LD(ALT); ST(TMP); ST(TMP+1); LDW(TMP); ADDW(ORIGIN); STW(POS)
        LDXW(INDEX,SHADOW); STW(SOURCE)
        label('shadow')
        DEEKV(SOURCE); ADDW(POS); STW(T2); ADDSV(2,SOURCE)
        PEEKV(SOURCE); BEQ('plane'); INCV(SOURCE)
        MOVIW(0x88a0,T3)
        label('ink')
        COPY(); BNE('ink'); BRA('shadow')
        label('plane')
        LDXW(INDEX,BODY); STW(T3)
        label('span')
        DEEKV(T3); ADDW(ORIGIN); STW(T2); ADDSV(2,T3)
        PEEKV(T3); BEQ('boost'); INCV(T3)
        label('paint')
        COPY(); BNE('paint'); BRA('span')
        label('boost')
        LD(SPEED); XORI(4); BEQ('afterburner')
        LD(DRAWS); ANDI(1); BEQ('done')
        LDXW(INDEX,SHORT); BRA('hot')
        label('afterburner')
        LD(DRAWS); ANDI(1); BEQ('normal')
        LDXW(INDEX,LONG); BRA('hot')
        label('normal'); LDXW(INDEX,PLUME)
        label('hot'); STW(T3)
        label('flame')
        DEEKV(T3); ADDW(ORIGIN); STW(T2); ADDSV(2,T3)
        PEEKV(T3); BEQ('done'); INCV(T3)
        label('burn')
        COPY(); BNE('burn'); BRA('flame')
        label('done')
        RET()

    with page(0x500):
        label('gates')
        # Toroidal hit test. Equal-sized 15x15 contact boxes.
        for k,(x,y) in enumerate(BEACONS):
            LD(X+1); SUBI(x-7); ANDI(255); SUBI(15); BGE('skip'+str(k))
            LD(Y+1); SUBI(y-7); ANDI(127); SUBI(15); BGE('skip'+str(k))
            LD(FLAGS); ORI(1<<k); ST(FLAGS)
            label('skip'+str(k))
        LD(FLAGS); XORI(15); BNE('ongoing')
        LDI(1); BRA('result')
        label('ongoing'); LDI(0)
        label('result')
        STW(TMP); LD(WIN); SUBW(TMP); BEQ('same')
        LD(TMP); ST(WIN); ADDI(0xf6); ST(T3+1); MOVQB(0,T3)
        for line in range(5):
            MOVIW(0x8916+256*line,T2); COPYN(20)
        label('same'); RET()

    with page(0x600):
        label('panel')
        for k in range(4):
            LD(FLAGS); ANDI(1<<k); BEQ('dim'+str(k))
            LDWI(0x1d1d); BRA('led'+str(k))
            label('dim'+str(k))
            LDWI(0x2525)
            label('led'+str(k))
            MOVIW(0x8a00+50+10*k,DEST); DOKE(DEST)
            INC(DEST+1); DOKE(DEST); INC(DEST+1); DOKE(DEST)
        for base,r in [(104,ALT),(137,SPEED)]:
            LD(r); LSLW(); LSLW(); STW(TMP)
            MOVIW(0x8b00+base,T2); MOVIW(0x89b4 if r==ALT else 0x89dc,T3)
            LD(T3); SUBW(TMP); ST(T3)
            COPYN(20)
        RET()
