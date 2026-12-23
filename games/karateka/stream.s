# Write 32 individual PCM samples to the inactive half of soundTable.
# Decode from bank 3 while the instruction stream stays in low memory.
def scope():
    def refill():
        nohop();label('refill')
        MOVIW('SYS_ExpanderControl_v4_40','sysFn')
        LDWI(0xfc);SYS(40)
        label('.wait')
        LDWI(0x1ff);PEEK();XORW(R9);ANDI(128);BEQ('.wait')
        label('.token')
        PEEKV(R8);INCV(R8);SUBI(64);BGE('.run')
        ADDI(64);POKE(R9);ADDSV(4,R9)
        label('.test')
        LD(R9);ANDI(127);BNE('.token')
        LDWI(0x7c);SYS(40)
        LDW(R8);RET()
        label('.run')
        ST(R10);ANDI(3);BEQ('.set');XORI(1);BEQ('.high')
        LDI(32);BRA('.set')
        label('.high');LDI(63)
        label('.set');ST(R11)
        # Each run is indexed by a four-byte suffix displacement. One
        # page, two instructions per sample, no inner loop or ROM patch.
        LD(R10);ANDI(252);ADDWI(v('.unroll')-2);STW(R10)
        LDW(R9);MOVW(R10,0x16)
        label('.unroll')
        for _ in range(32):
            POKEA(R11);ADDI(4)
        STW(R9)
        BRA('.test')
    module(name='stream.s',code=[
        ('EXPORT','refill'),('CODE','refill',refill),('PLACE','refill',0x200,0x6ff)])
scope()
