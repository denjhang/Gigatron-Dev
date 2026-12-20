# A wavetable page holds four consecutive 1/60 s PCM blocks. Save the
# vCPU COPY engine (including FSM state) across nested foreground BLITs.
def state():
    label('ticks');space(1)
    label('seen');space(1)
    label('stream');space(2)
    label('pageNo');space(1)
    label('selectWave');space(2)
    label('waveId');space(1)
    label('saved');space(10)

def play():
    nohop();label('play')
    MOVW(R8,'stream');RET()

def install():
    nohop();label('install')
    MOVIW(0,'ticks');MOVIW(0,'stream')
    MOVQB(255,'pageNo');MOVIW(0,'selectWave')
    LDWI('vIRQ_v5');DOKEI('sound_irq')
    LDI(255);ST('frameCount');RET()

def irq():
    nohop();label('sound_irq')
    LDI(255);ST('frameCount');ST('soundTimer');INC('ticks')
    LD('serialRaw');XORI(255);ORW('seen');ST('seen')
    LDW('stream');BNE('.active');LDWI(0x400);LUP(0)
    label('.active')
    z=v('saved')
    LDW(0x2a);STW(z)
    PEEKV('stream');XORI(255);JEQ('fx_stop')
    XORI(255);ST('waveId');INCV('stream')
    LD('waveId');JEQ('fx_quiet')
    SUBI(1);ANDI(3);ST(v('selectWave')+1)
    MOVW(T2,z+2);MOVW(T3,z+4);MOVW(0x28,z+6);MOVW(0x26,z+8)
    MOVIW(0,T2)
    LD('waveId');SUBI(1);ANDI(252);XORW('pageNo');ANDI(255);BEQ('.use')
    LD('waveId');SUBI(1);ANDI(252);ST('pageNo');LSLW(6)
    ADDWI('waves');STW(T3);MOVIW(0x700,T2)
    # Keep the last six samples of the current waveform intact until
    # the oscillators have left them, including the parked silence bin.
    COPYN(80);COPYN(80);COPYN(72)
    # Reloads take most of vertical blank. Hold adjacent waves until
    # the same blanking line so that all four oscillators restart in phase.
    label('.use');LD('videoY');SUBI(171);BGE('.use')
    LD('videoY');SUBI(4);BLT('.use')
    label('.osc')
    for a in (0x100,0x200,0x300,0x400):
        LDWI(a+252);DOKEI(0x017b)
        LDWI(a+250);DOKEA('selectWave')
        LDWI(a+254);DOKEI(0)
    LD(T2+1);BEQ('.restore');COPYN(24)
    label('.restore')
    MOVW(z+2,T2);MOVW(z+4,T3);MOVW(z+6,0x28);MOVW(z+8,0x26)
    LDW(z);STW(0x2a);LDWI(0x400);LUP(0)

def stop():
    nohop();label('fx_stop');MOVIW(0,'stream')
    label('fx_quiet')
    LD('pageNo');XORI(255);BEQ('.resume')
    label('.endwait');LD('videoY');SUBI(171);BGE('.endwait')
    LD('videoY');SUBI(4);BLT('.endwait')
    MOVQB(255,'pageNo');MOVQB(0,'waveId')
    LDWI(0x7fc);POKEQ(3)
    for a in (0x100,0x200,0x300,0x400):
        LDWI(a+250);DOKEI(0)
        LDWI(a+252);DOKEI(0)
        LDWI(a+254);DOKEI(0xfc00)
    label('.resume');LDW('saved');STW(0x2a)
    label('.idle');LDWI(0x400);LUP(0)

items=[('IMPORT','waves'),('BSS','ticks',state,18,2),('PLACE','ticks',0,255),
       ('EXPORT','ticks'),('EXPORT','seen'),('EXPORT','waveId'),
       ('EXPORT','play'),('CODE','play',play),('EXPORT','install'),('CODE','install',install),
       ('CODE','fx_stop',stop),('PLACE','fx_stop',0x200,0x6ff),('CODE','sound_irq',irq),('PLACE','sound_irq',0x200,0x6ff)]
module(name='audio.s',code=items)
