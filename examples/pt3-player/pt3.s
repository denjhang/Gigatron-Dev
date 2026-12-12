# GLCC vCPU7. Leaf routines; R8..R11 are C arguments.
def scope():
    def pitch():
        # pt_pitch(sample step, ornament step, note, &tone accumulator)
        # Ornament is a signed semitone. Sample offsets are signed periods.
        nohop()
        label('pt_pitch')
        LDW(R9);PEEK();XORI(128);SUBI(128);ADDW(R10)
        _BGE('.nonnegative');LDI(0)
        label('.nonnegative')
        SUBI(95);_BLE('.inrange');LDI(0)
        label('.inrange')
        ADDI(95);LSLW();ADDWI('periods');DEEK();STW(T0)
        # Unaligned PT3 words may cross $xxFF. Read each byte separately.
        LDW(R8);ADDI(2);PEEK();ST(T1)
        LDW(R8);ADDI(3);PEEK();ST(T1+1)
        LDW(R11);DEEK();ADDW(T1);STW(T1)
        LDW(R8);ADDI(1);PEEK();ANDI(0x40);BEQ('.done')
        LDW(T1);DOKE(R11)
        label('.done')
        # Publish the true period offset (excluding ornament) for portamento.
        LDW(R11);ADDI(2);STW(R11);LDW(T1);DOKE(R11)
        ADDW(T0);RET()

    def wait_tick():
        # R8 = deadline frame mod 256, R9 = twice the line within that frame.
        # Default 128K7 raster: blanking $b3,$b5,...,$01 then 0,2,...,$ee.
        nohop()
        label('pt_wait')
        label('.poll')
        LD('frameCount');SUBW(R8);ST(T0);LDSB(T0)
        BLT('.poll');BGT('.due')
        LD('videoY');ST(T0);ANDI(1);BNE('.blank')
        LD(T0);LSLW(2);ADDI(80);BRA('.test')
        label('.blank')
        LD(T0);SUBI(179);ANDI(255)
        label('.test')
        SUBW(R9);BLT('.poll')
        label('.due')
        RET()

    def commit():
        # Copy the four prepared register pairs without touching oscillator phase.
        nohop()
        label('pt_commit')
        for ch in range(4):
            LDWI(0x1fa + ch * 256);STW(T0)
            LDXW(R8, 4 * ch);DOKE(T0)
            LDI(0xfc);ST(T0)
            LDXW(R8, 4 * ch + 2);DOKE(T0)
        RET()

    module(name='pt3.s', code=[('IMPORT', 'periods'),
           ('EXPORT', 'pt_pitch'), ('CODE', 'pt_pitch', pitch),
           ('EXPORT', 'pt_wait'), ('CODE', 'pt_wait', wait_tick),
           ('EXPORT', 'pt_commit'), ('CODE', 'pt_commit', commit)])

scope()
