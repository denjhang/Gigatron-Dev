# GLCC vCPU7. Both routines are leaves; R8..R11 are C arguments.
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

    def emit_voice():
        # pt_voice(channel, packed key, loudness, wave). Do not touch phase.
        nohop()
        label('pt_voice')
        LD(R8);ST(T0+1);LDI(0xfa);ST(T0)
        LDI(127);SUBW(R10);ST(T1);LD(R11);ST(T1+1)
        LDW(T1);DOKE(T0);LDI(0xfc);ST(T0);LDW(R9);DOKE(T0);RET()

    module(name='pt3.s', code=[('IMPORT', 'periods'),
           ('EXPORT', 'pt_pitch'), ('CODE', 'pt_pitch', pitch),
           ('EXPORT', 'pt_voice'), ('CODE', 'pt_voice', emit_voice)])

scope()
