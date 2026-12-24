"""Height-field renderer for the stock 128K7s8 ROM (vCPU7).

Each of the 40 rays covers four display pixels. It traverses the same
128x128 torus as the native renderer. The four blocks below cover 28
depths, doubling the step after each block.
All tables fit in horizontal blank space beyond the 160 visible bytes.
"""
import math

from v7 import *

# Camera arguments. The only scratch outside $36-$4f/$79-$7f is the
# normal COPYN, BLIT and FILL workspace (vT2/vT3, vLAC and sysArgs).
DEST, CX, CY, ALT, HEADING, ROLL, HORIZON, FX, FY = range(0x70, 0x79)
DX, DY, DDX, DDY = range(0x36, 0x3e, 2)
X, CELL, Y, BIAS = 0x3e, 0x3f, 0x41, 0x43
PROJ, CLIP, PHASE, SIZE, SX, SY = range(0x44, 0x50, 2)
PITCH, SLOPE, XF, YF, TOP = 0x79, 0x7b, 0x7d, 0x7e, 0x7f
T2, T3, COUNT = 0x88, 0x8a, 0x8b
ANGLES, ROLLS, HAZE = 0x40, 0x7fa0, 0x7fc8
FOG = PHASE+1
DEPTHS = (*range(3, 16), *range(17, 28, 2), *range(31, 48, 4), *range(55, 80, 8))
FIRST = 0x60
END = FIRST + len(DEPTHS)
SKY_ROW = ANGLES + 36
SKY_X = 240
SAMPLE = 0x704


def tables():
    # d = forward + ((column centre - 80) / 76) * camera right.
    # Step in 8.8 cells, carrying eight extra fractional bits as the ray
    # direction changes from column to column. This avoids visible bending
    # of the image edges as the angle passes either side of a cardinal.
    for h in range(256):
        a = h * math.tau / 256
        s, c = math.sin(a), math.cos(a)
        values = (round(256 * (s - c * 78/76)), round(256 * (-c - s * 78/76)),
                  round(65536 * c * 4/76), round(65536 * s * 4/76))
        put((ANGLES + h//8)*256 + 160 + 8*(h % 8),
            bytes(b for v in values for b in word(v)))

    for roll in range(-8, 9):
        put(ROLLS + 2*(roll + 8), word(round(-512 * roll / 39)))

    # Remaining block counts 5,4,3 select fog for z=17,31,55.
    put(HAZE+3, bytes((48,16,0)))

    # Heights 0..31 and altitudes 7..46 map to indices 162..232.
    # A sample stores 56 - screen_y + horizon. Subtracting the previous
    # silhouette gives a positive span exactly when the sample is visible.
    for i, z in enumerate(DEPTHS):
        put((FIRST+i)*256 + 160, bytes(
            min(96, max(0, 56 + round(32 * (index - 208) / z)))
            for index in range(160, 233)))
    # One BLIT per ray handles everything beyond the far clip. The
    # unpainted interval is within [-36, +19) relative to the horizon,
    # since even sea level at 79 cells projects at most 19 rows below it.
    for y in range(-36, 19):
        colour = 52 if y < -18 else 53 if y < -12 else 57 if y < -6 else 62 if y < 0 else 57
        put((SKY_ROW+y)*256 + SKY_X, bytes([colour])*4)


def fill():
    emit(0x35, 0x4a)     # FILL_v7 with vAC = height:width


def jump(address):
    LDI(0)
    emit(0x3f, *word(address - 2))    # page-crossing JEQ


def assemble():
    tables()
    with page(0x600):
        label('render')
        # One eight-byte record per heading, eight records per page.
        LD(HEADING)
        for _ in range(5):
            LSLW()
        LD(0x19); ADDI(ANGLES); ST(T3+1)
        LD(HEADING); ANDI(7); LSLW(); LSLW(); LSLW(); ADDI(160); ST(T3)
        MOVIW(DX, T2); COPYN(8)
        MOVQB(0, T2); MOVQB(4, SIZE)
        MOVIW(0x8080, XF)
        LD(ROLL); ADDI(8); ANDI(31); LSLW(); STW(X)
        LDXW(X, ROLLS); STW(SLOPE)
        LD(HORIZON); ADDW(ROLL); ST(PITCH+1); MOVQB(128, PITCH)
        LDI(208); SUBW(ALT); ST(BIAS)  # use the low byte of the difference

        label('stockColumn')
        # PITCH is the 8.8 horizon of the current ray. CLIP holds the
        # silhouette, while TOP is its limit at screen row zero.
        LD(PITCH+1); STW(CLIP); ADDI(56); ST(TOP)
        for p, integer, frac, d, step in [(X,CX,FX,DX,SX), (Y,CY,FY,DY,SY)]:
            LD(integer); ST(p+1); LD(frac); ST(p)
            LDW(d); STW(step); LSLW(); ADDV(p)
        # Subsequent blocks have 6, 5 and 4 samples. MOVIW also clears FOG.
        MOVQB(FIRST, PROJ+1); MOVQB(13, COUNT); MOVIW(6, PHASE)
        jump(SAMPLE)

        label('stockNext')
        LD(T2); ADDI(4); ST(T2); XORI(160); BEQ('stockDone')
        LDW(SLOPE); ADDV(PITCH)
        for f, delta, d in [(XF,DDX,DX), (YF,DDY,DY)]:
            LD(f); ADDW(delta); ST(f)
            emit(0x6e, 0x19)     # LDSB vACH, including the fractional carry
            ADDV(d)
        BRA('stockColumn')
        label('stockDone')
        RET()

    with page(SAMPLE):
        label('stockSample')
        LDW(SX); ADDV(X); LDW(SY); ADDV(Y)
        # CELL aliases X's integer byte. Changing bit 7 never affects
        # subsequent steps modulo 128. The colour plane is at x+128.
        LD(X+1); ANDI(127); ST(CELL)
        LD(Y+1); ORI(128); ST(CELL+1)
        PEEKV(CELL); ADDW(BIAS); ST(PROJ)
        PEEKV(PROJ); SUBW(CLIP); BLE('stockSkip')
        ST(SIZE+1); ADDV(CLIP)
        LD(CELL); ORI(128); ST(CELL); PEEKV(CELL); emit(0xfa, FOG); ST(T3)  # ORW

        LD(TOP); SUBW(CLIP); BLE('stockLast')
        ADDW(DEST); ST(T2+1)
        LDW(SIZE); fill()

        label('stockSkip')
        INC(PROJ+1)
        emit(0x7a, COUNT, (names['stockSample']-2)&255)  # DBNE
        LD(PROJ+1); XORI(END); BEQ('stockSky')
        # Double both deltas at z=15, z=27 and z=47.
        for d in (SX,SY):
            LDW(d); LSLW(); STW(d)
        LD(PHASE); ST(COUNT); SUBI(1); ST(PHASE)
        ADDI(HAZE&255); ADDHI(HAZE>>8); emit(0xad); ST(FOG)
        BRA('stockSample')

        label('stockSky')
        LD(TOP); SUBW(CLIP); ST(SIZE+1)
        LDI(SKY_ROW); SUBW(PITCH+1); ST(T3+1)
        MOVQB(SKY_X, T3)
        LD(DEST); ST(T2+1)
        LDW(SIZE); BLIT()
        jump(names['stockNext'])

        label('stockLast')
        # Add the negative overshoot to the last span's height.
        ADDW(SIZE+1); ST(SIZE+1)
        LD(DEST); ST(T2+1)
        LDW(SIZE); fill()
        jump(names['stockNext'])
