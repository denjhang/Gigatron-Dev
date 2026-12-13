# GLCC vCPU7 routines. R8..R23 are caller-saved. Long functions must save
# vLR even without explicit calls: the linker uses CALLI between fragments.
# Voice offsets (see check_layout):
#   0 stream, 2 sample, 4 ornament, 6 skip/distance, 8 enabled/envelope,
#   10 note/volume bank, 12 sp/op, 14 tone offset, 16 gain slide,
#   18 slide, 20 step, 22 limit, 24 env offset, 26 noise offset,
#   28 delay/counter, 30 target, 32 period, 34 buzz/gain; 36 gates/level; stride 38.
def scope():
    def cell():
        # R8 = voice, R12 = raw stream, R9 = pending effect count. Only
        # 01..05/08/09 reach .fx (validated by pack.py). Preserve the pitch
        # before the note reset for the C portamento handler.
        label('pt_cell');PUSH()
        LDW(R8);ADDI(6);STW(R14);PEEK();_BEQ('.read')
        SUBI(1);POKE(R14);_BRA('.return')
        label('.read')
        DEEKV(R8);STW(R12);MOVQW(0,R9)
        label('.next')
        PEEKV(R12);INCV(R12);STW(R13)
        # Dispatch by subtracting successive PT3 opcode boundaries. Keep
        # the raw byte in R13 and reuse the difference as the table index.
        SUBI(80);_BLT('.low');SUBI(96);_BLT('.note')  # $50..af
        SUBI(16);_BEQ('.rest');_BLT('.control')       # $b0..bf, $c0
        SUBI(16);_BEQ('.end');_BLT('.set_volume')     # $c1..cf, $d0
        SUBI(32);_BLT('.set_sample')                  # $d1..ef, $f0..ff
        LSLW();LDXW(vAC,'ornaments');STXW(R8,4)
        label('.disable')
        LDW(R8);ADDI(9);POKEQ(0)
        LDW(R8);ADDI(13);POKEQ(0)
        label('.both')
        PEEKV(R12);INCV(R12);LDXW(vAC,'samples');STXW(R8,2);_BRA('.next')
        label('.set_sample')
        ADDI(32);LSLW();LDXW(vAC,'samples');STXW(R8,2);_BRA('.next')
        label('.set_volume')
        LD(R13);LSLW(4);ST(R14);LDW(R8);ADDI(11);POKEA(R14);_BRA('.next')
        label('.control')
        ADDI(16);_BEQ('.off');SUBI(1);_BNE('.envelope')
        LDW(R12);PEEKA(R14);INCV(R12)
        LDW(R8);ADDI(7);POKEA(R14);_BRA('.next')
        label('.off')
        LDW(R8);ADDI(9);POKEQ(0);LDW(R8);ADDI(13);POKEQ(0);_BRA('.next')
        label('.low')
        ADDI(16);_BLT('.lower')
        LSLW();LDXW(vAC,'ornaments');STXW(R8,4)
        LDW(R8);ADDI(13);POKEQ(0);_BRA('.next')
        label('.lower')
        ADDI(32);_BLT('.lower16')
        ST(R14);LDWI('noise_base');POKEA(R14);_BRA('.next')
        label('.lower16')
        ADDI(16);_BEQ('.disable');_BGT('.envelope')
        LD(R13);XORI(2);_BNE('.fx')
        LDW(R8);ADDI(10);PEEK();STW(R10);LDXW(R8,18);STW(R11)
        label('.fx')
        LDWI('fx');ADDW(R9);POKEA(R13);INCV(R9);_BRA('.next')

        label('.envelope')
        STW(R14);LDWI('shape');POKEA(R14);LDWI('retrigger');POKEQ(1);LDWI('slow_live');POKEQ(1)
        LDW(R8);ADDI(9);POKEQ(1);LDW(R8);ADDI(13);POKEQ(0)
        LDW(R12);PEEKA(R15+1);ADDI(1);PEEKA(R15);ADDSV(2,R12)
        LDWI('env_base');DOKEA(R15);LDWI('env_slide');DOKEQ(0)
        LDWI('env_count');POKEQ(0);LDWI('slow_phase');DOKEQ(0);LDWI('slow_half');POKEQ(0)
        LD(R14);ANDI(4);ST(R15);LDWI('attack');POKEA(R15)
        LD(R15);_BEQ('.decay');LDWI('slow_level');POKEQ(0);_BRA('.sync')
        label('.decay')
        LDWI('slow_level');POKEQ(31)
        label('.sync')
        # One-shots repeated every one or two ticks use the retrigger pitch.
        LDWI('row_tick');DEEKA(R15);LDWI('sync_interval');POKEQ(0)
        LD(R14);SUBI(8);_BGE('.trigger')
        LDWI('last_trigger');DEEKA(R16);LDW(R15);SUBW(R16);STW(R16)
        CMPIS(2);_BGT('.trigger');LDW(R16);_BLE('.trigger')
        LDWI('sync_interval');POKEA(R16)
        label('.trigger')
        LDWI('last_trigger');DOKEA(R15);LD(R13);SUBI(32);_BLT('.both');_BRA('.next')

        label('.note')
        ADDI(96);ST(R14);LDW(R8);ADDI(10);POKEA(R14)
        LDW(R8);ADDI(8);POKEQ(1);_BRA('.reset')
        label('.rest')
        LDW(R8);ADDI(8);POKEQ(0)
        label('.reset')
        LDW(R8);ADDI(12);DOKEQ(0);ADDI(2);DOKEQ(0);ADDI(2);DOKEQ(0);ADDI(2);DOKEQ(0)
        # Reset both pitch slide and the mutually exclusive 05 gate tag.
        ADDI(6);DOKEQ(0);ADDI(2);DOKEQ(0);ADDI(2);DOKEQ(0);ADDI(2);POKEQ(0)
        label('.end')
        LDW(R8);ADDI(7);PEEK();SUBI(1);ST(R14);LDW(R8);ADDI(6);POKEA(R14)
        LDW(R12);DOKE(R8);LDW(R9);_BEQ('.return')
        SUBI(1);_BNE('.effects');LDWI('fx');PEEK();XORI(9);_BNE('.effects')
        LDW(R12);PEEKA(R14);INCV(R12);LDW(R12);DOKE(R8)
        LDWI('speed');POKEA(R14);_BRA('.return')
        label('.effects')
        ALLOC(-8);CALLI('pt_effects');ALLOC(8)
        label('.return')
        tryhop(2);POP();RET()

    def buzz():
        # Use the current period before advancing effect 08. Keep the original
        # period in R8 for tick-rate envelopes, including triangles.
        label('pt_buzz');PUSH()
        LDWI('env_base');DEEKA(R9);LDWI('env_slide');DEEKA(R10)
        LDWI('env_add');DEEK();ADDW(R9);ADDW(R10);STW(R8)
        # Expose raw R11/R12. Only the oscillator treats zero as one.
        LDWI('preview');DOKEA(R8);LDW(R8);_BNE('.nonzero');MOVQW(1,R8)
        label('.nonzero')
        MOVIW('env_count',R11);PEEKV(R11);_BEQ('.shape')
        SUBI(1);POKE(R11);_BNE('.shape')
        LDWI('env_step');DEEK();ADDW(R10);STW(R10);LDWI('env_slide');DOKEA(R10)
        LDWI('env_delay');PEEK();POKE(R11)
        label('.shape')
        LDWI('shape');PEEK();STW(R9);SUBI(8);_BLT('.oneshot')
        LD(R9);ANDI(1);_BEQ('.periodic')
        LDWI('classic');PEEK();XORI(1);_BNE('.slow_env')
        label('.periodic')
        LD(R9);ANDI(11);XORI(10);_BNE('.saw')
        LDW(R8);_BLT('.slow_env');LSLW();_BRA('.scale')
        label('.saw')
        LDW(R8)
        label('.scale')
        STW(R10);_BLT('.slow_env');SUBI(173);_BGT('.transition')
        LDWI('buzz_period');DOKEA(R10)
        LDWI('high');PEEK();_BNE('.index');LDW(R10);LSLW();STW(R10)
        label('.index')
        # A WT hit returns the already packed key, without another table
        # division or a round trip through C. The lane is the first user
        # of the shared envelope, even if its tone gate is disabled.
        LDWI('classic');PEEK();_BNE('.retune')
        LDWI('retrigger');PEEK();_BNE('.retune')
        LDWI('last_p');DEEK();_BEQ('.retune');STW(R11)
        LDWI('buzz_period');DEEK();SUBW(R11);_BNE('.retune')
        for i in range(3):
            MOVIW(v('voices')+38*i,R11);LDXW(R11,34);ANDI(255);_BNE('.voice')
        _BRA('.retune')
        label('.voice')
        XORI(1);_BNE('.pure');LDXW(R11,32);_BRA('.check_tone')
        label('.pure')
        LDI(0)
        label('.check_tone')
        STW(R11);LDWI('last_t');DEEK();SUBW(R11);_BNE('.retune')
        LDWI('slow_live');POKEQ(0);LDWI('wt_left');PEEK();_BNE('.pending')
        LDWI('cached_word');DEEKA(R11);LDWI('buzz_word');DOKEA(R11)
        LDWI('drift');DEEK();_BEQ('.cached')
        STW(R8);SUBI(192);BGE('.split');ADDI(192);ADDI(192);BLE('.split')
        LDWI('fraction');DEEK();ADDW(R8);STW(R8)
        CALLI('pt_gate');BRA('.store_phase')
        label('.split')
        CALLI('pt_split')
        label('.store_phase')
        STW(R8);LDWI('fraction');DOKEA(R8)
        label('.cached')
        LDWI('cached_key');DEEK();_BRA('.done')
        label('.pending')
        LDW(R10);_SHRIU(4);LSLW();LDXW(vAC,'buzz_keys');STW(R9)
        LD(R10);ANDI(15);LSLW();ADDW(R9);DEEK();STW(R8)
        LDWI('shape');PEEK();XORI(8);_BNE('.normal_ramp')
        LDWI('buzz_word');DOKEI(0xff40);LDW(R8);_BRA('.done')
        label('.normal_ramp')
        LDWI('buzz_word');DOKEI(0x0340);LDW(R8);_BRA('.done')
        label('.retune')
        LDW(R10);_SHRIU(4);LSLW();LDXW(vAC,'buzz_keys');STW(R9)
        LD(R10);ANDI(15);LSLW();ADDW(R9);DEEK();STW(R8)
        ALLOC(-2);CALLI('resolve_buzz');ALLOC(2);_BRA('.done')
        label('.transition')
        LDWI('classic');PEEK();XORI(1);_BEQ('.legacy')
        LDWI('high');PEEK();XORI(2);_BNE('.slow_env')
        LDW(R10);ADDWI(-346);_BGT('.slow_env')
        LDWI('buzz_period');DOKEA(R10);_BRA('.index')
        label('.legacy')
        LDW(R10);ADDWI(-288);_BGT('.slow_env');LDWI('slow_level');POKEQ(24)
        label('.silent_env')
        LDI(0);_BRA('.done')
        label('.oneshot')
        LDWI('sync_interval');PEEK();_BEQ('.slow_env');STW(R9)
        LDWI('last_trigger');DEEKA(R10);LDWI('ticks');DEEK();SUBW(R10)
        _BLT('.slow_env');SUBI(5);_BGT('.slow_env')
        LD(R9);SUBI(1);LSLW();STW(R9);LDWI('high');PEEK();ANDI(1);ADDW(R9)
        LSLW();LDXW(vAC,'sync_keys');STW(R8)
        LDWI('slow_live');POKEQ(0);LDWI('buzz_word');DOKEI(0x0348);LDW(R8);_BRA('.done')
        label('.slow_env')
        ALLOC(-2);CALLI('pt_slow');ALLOC(2)
        label('.done')
        tryhop(2);POP();RET()

    def steps():
        # RDIVU returns both quotient and remainder. Fold the 17th bit before
        # dividing when the unsigned phase addition wraps.
        nohop();label('pt_steps')
        LDWI('slow_phase');DEEKA(R9)
        LDWI('classic');PEEK();XORI(1);BEQ('.whole')
        LDWI('slow_half');PEEK();STW(R10);XORI(1);ST(R11)
        LDWI('slow_half');POKEA(R11);LDW(R10)
        label('.whole')
        ADDW(R9);ADDWI(4433);STW(R10)
        MOVQW(0,R11);CMPWU(R9);BGE('.divide')
        LDW(R10);SUBW(R8);STW(R10);MOVQW(1,R11)
        label('.divide')
        LDW(R8);RDIVU(R10);ADDW(R11);STW(R9)
        LDWI('slow_phase');DOKEA('sysArgs4');LDW(R9);RET()

    def instrument():
        # Voice *R8. Read byte pairs from aligned Voice fields, never from
        # arbitrary module addresses: DEEK wraps at $xxff on this ROM.
        label('pt_instrument')
        PUSH()
        # Load sample, ornament, skip/distance, enabled/envelope, note/volume,
        # sp/op, tone offset and gain slide into R9..R16 in one transfer.
        LDW(R8);ADDI(2);STW(T3);MOVQW(R9,T2);COPYN(16)
        # Effect 05 (target 254): R12 retains this tick's state, even when
        # the countdown changes enabled for the next tick. Muted ticks count
        # too, but do not advance either instrument. A zero delay stays put.
        LDW(R8);ADDI(30);PEEK();XORI(254);_BNE('.enabled')
        LDXW(R8,22);_BEQ('.enabled');SUBI(1);_BNE('.gate_count')
        LD(R12);XORI(1);ST(R20);LDW(R8);ADDI(8);POKEA(R20)
        LDXW(R8,20);STW(R21);LD(R20);_BEQ('.gate_off')
        LD(R21);_BRA('.gate_count')
        label('.gate_off')
        LD(R21+1)
        label('.gate_count')
        STXW(R8,22)
        label('.enabled')
        LD(R12);_BNE('.active')
        LDI(0);STXW(R8,34);LDI(0);STXW(R8,36);tryhop(2);POP();RET()
        label('.active')
        # COPYN carries through $xxff, including either half of the offset.
        LD(R14);LSLW(2);ADDI(2);ADDW(R9);STW(T3);MOVQW(R17,T2);COPYN(4)
        LDW(R15);ADDW(R18);STW(R18)
        LD(R17+1);ANDI(64);_BEQ('.pitch')
        LDW(R18);STXW(R8,14)
        label('.pitch')
        LD(R14+1);ADDI(2);ADDW(R10);PEEK();_BEQ('.plain')
        XORI(128);SUBI(128);STW(R20);LD(R13);ADDW(R20)
        _BGE('.positive');LDI(0)
        label('.positive')
        SUBI(95);_BLE('.inrange');LDI(0)
        label('.inrange')
        ADDI(95);_BRA('.note_period')
        label('.plain')
        LD(R13)
        label('.note_period')
        LSLW();STW(R11);LDWI('periods');DEEK();ADDW(R11);DEEK();ADDW(R18);STW(R11)
        LDXW(R8,18);ADDW(R11);MOVIW(4095,R20);ANDW(R20);STXW(R8,32)

        # Advance slide after emitting the current period. Portamento uses
        # the unornamented offset *before* this step to test for overshoot.
        LDXW(R8,28);STW(R20)                 # delay, counter
        LD(R20+1);_BEQ('.volume')
        SUBI(1);ST(R20+1);_BNE('.counter')
        LDXW(R8,18);STW(R21)
        LDXW(R8,20);STW(R22);ADDW(R21);STXW(R8,18)
        LD(R20);ST(R20+1)
        LDW(R8);ADDI(30);PEEK();ST(R23);XORI(255);_BEQ('.counter')
        LDXW(R8,22);SUBW(R21);SUBW(R18);STW(R21)
        LDW(R22);_BEQ('.counter');_BLT('.down')
        LDW(R21);CMPWS(R22);_BGE('.counter');_BRA('.land')
        label('.down')
        LDW(R21);CMPWS(R22);_BLE('.counter')
        label('.land')
        LDW(R8);ADDI(10);POKEA(R23)
        LDI(0);STXW(R8,18);MOVQB(0,R20+1)
        label('.counter')
        LDW(R20);STXW(R8,28)

        label('.volume')
        LDSB(R17);_BLT('.gain_slide')
        LDW(R16);_BNE('.level')
        LD(R17+1);ANDI(15);_BRA('.gain_index')
        label('.gain_slide')
        LD(R17);ANDI(64);_BEQ('.fade')
        LDW(R16);SUBI(15);_BGE('.level');ADDI(16);_BRA('.slide')
        label('.fade')
        LDW(R16);ADDI(15);_BLE('.level');SUBI(16)
        label('.slide')
        STW(R16);STXW(R8,16)
        label('.level')
        LD(R17+1);ANDI(15);ADDW(R16);_BGE('.floor');LDI(0)
        label('.floor')
        SUBI(15);_BLE('.ceiling');LDI(0)
        label('.ceiling')
        ADDI(15)
        label('.gain_index')
        STW(R16);LD(R13+1);ADDW(R16);ADDWI('volume_table');PEEKA(R16)
        LD(R12+1);STW(R19)
        LD(R17);XORI(1);ANDW(R19);ST(R19)          # buzz = envelope && !(a & 1)

        # A zero delta cannot change the accumulated offset even if the
        # sample requests a store. The common zero-envelope path saves
        # enough time to update another lane on some mode-1 ticks.
        LD(R17);ANDI(62);_BNE('.offset_delta')
        LDSB(R17+1);_BGE('.noise_zero')
        LDXW(R8,24);_BEQ('.gate');STW(R15);_BRA('.env_add')
        label('.noise_zero')
        LDXW(R8,26);STW(R15);_BRA('.period')
        label('.offset_delta')
        _SHRIU(1);XORI(16);SUBI(16)
        STW(R15);LDSB(R17+1);_BGE('.noise')
        LDXW(R8,24);ADDW(R15);STW(R15)
        LD(R17+1);ANDI(32);_BEQ('.env')
        LDW(R15);STXW(R8,24)
        label('.env')
        LDW(R15);_BEQ('.gate')
        label('.env_add')
        MOVIW('env_add',R20);DEEKV(R20);ADDW(R15);DOKE(R20);_BRA('.gate')
        label('.noise')
        LDXW(R8,26);ADDW(R15);STW(R15)
        LD(R17+1);ANDI(32);_BEQ('.period')
        LDW(R15);STXW(R8,26)
        label('.period')
        LDWI('noise_base');PEEK();ADDW(R15);ANDI(31);STW(R20)
        LDWI('noise_period');DOKEA(R20)
        LD(R19);_BEQ('.fixed_noise')
        MOVIW('env_noise',R20);PEEKV(R20);ADDI(1);POKE(R20);_BRA('.gate')
        label('.fixed_noise')
        MOVIW('noise_gain',R20);PEEKV(R20);ADDW(R16);POKE(R20)
        label('.gate')
        # Mirror mixer bits before masking tone amplitude (T=16, N=128, E=4).
        # Retain native PT3 T/N bit positions in the packet. The
        # keyboard can normalize T on demand, outside the mixer.
        LD(R17+1);XORI(144);ANDI(144);STW(R20)
        LD(R19);LSLW(2);ADDW(R20);ST(R20);LD(R16);ST(R20+1)
        LDW(R20);STXW(R8,36)
        # Buzz flags: 1 with tone gate open, 2 closed, 0 ordinary pulse.
        LD(R17+1);ANDI(16);_BEQ('.tone')
        MOVQB(0,R16);LD(R19);LSLW();ST(R19)
        label('.tone')
        LD(R16);ST(R19+1);LDW(R19);STXW(R8,34)
        for ptr, cursor, done in [(R9,R14,'.sample'), (R10,R14+1,'.orn')]:
            INC(cursor);LD(cursor);STW(R20)
            LDW(ptr);ADDI(1);PEEK();SUBW(R20);_BGT(done)
            LDW(ptr);PEEKA(cursor)
            label(done)
        LDW(R14);STXW(R8,12);tryhop(2);POP();RET()

    def output():
        # R8 = shared Buzz key. Resolve only after all three envelope adds.
        label('pt_output');PUSH()
        LDW(R8);_BNE('.fast_gain')
        # Don't read the DAC table if no lane is using the envelope.
        LDWI('slow_live');PEEK();_BNE('.slow_mix')
        LDWI('classic');PEEK();XORI(1);_BEQ('.slow_mix');LDI(0);_BRA('.no_env_noise')
        label('.slow_mix')
        LDWI('slow_level');PEEK();LSLW();STW(R14)
        LDWI('classic');PEEK();XORI(1);_BEQ('.store_gain')
        LDWI('slow_sample');PEEK();LSLW();ADDWI('ay_saw');PEEKA(R14)
        label('.store_gain')
        LDWI('slow_gain');POKEA(R14)
        LDWI('classic');PEEK();XORI(1);_BNE('.env_noise')
        label('.fast_gain')
        MOVQW(38,R14)
        label('.env_noise')
        # The same noise source reaches each enabled DAC. Sum levels
        # before compressing the top of the range into one GT oscillator.
        LDWI('env_noise');PEEK();_BEQ('.no_env_noise');MULW(R14)
        label('.no_env_noise');STW(R14)
        LDWI('noise_gain');PEEK();ADDW(R14);STW(R14);SUBI(32);_BLE('.noise_ready')
        _SHRIU(2);ADDI(32);STW(R14);SUBI(63);_BLE('.noise_ready')
        MOVQW(63,R14)
        label('.noise_ready')
        MOVW(R14,R20)
        label('.voices')
        LDWI('noise_period');PEEKA(R18);LDWI('shape');PEEKA(R18+1)
        LDWI(v('preview')+2);DOKEA(R18);ADDI(2);STW(R18)
        MOVIW('voices',R9);MOVIW('packet',R10);MOVQW(3,R11);MOVQW(0,R12)
        label('.channel')
        LDXW(R9,32);STW(R15);DOKE(R18)
        LDXW(R9,34);STW(R13)
        LD(R13);_BNE('.enveloped')
        LDXW(R9,36);STXW(R18,2);ADDSV(4,R18);_BRA('.pulse')
        label('.enveloped')
        LDXW(R9,36);STW(R19)
        MOVQB(63,R19+1);LDW(R8);_BNE('.snapshot')
        LDWI('slow_gain');PEEKA(R19+1)
        label('.snapshot')
        LDW(R19);STXW(R18,2);ADDSV(4,R18)
        LDW(R8);_BEQ('.slow')
        # Very fast envelopes act as a gain on the changing square.
        # Keep the tone when it is inside the GT passband.
        LDWI('buzz_period');DEEK();SUBI(3);_BGE('.carrier')
        LD(R13);SUBI(1);_BNE('.carrier')
        LDW(R15);SUBI(29);_BLT('.carrier')
        MOVQB(38,R13+1);_BRA('.pulse')
        label('.carrier')
        LDW(R12);_BNE('.used')
        MOVQW(1,R12);LDWI('buzz_word');DEEK();DOKE(R10);LDW(R8);_BGE('.key')
        ADDWI(-32768);STW(R15);_BRA('.divisor')
        label('.used')
        LDWI(0x037f);DOKE(R10);LDI(0);_BRA('.key')
        label('.slow')
        LD(R13);SUBI(1);_BNE('.pulse')
        LDWI('slow_gain');PEEKA(R13+1)
        label('.pulse')
        LD(R13+1);STW(R14);LDWI(0x027f);SUBW(R14);DOKE(R10)
        LDW(R14);_BEQ('.key')
        label('.divisor')
        LD(R15+1);SUBI(2);_BLT('.lookup')
        # Linear steps above 511 fit in 10 bits. Recover the two high
        # bits from the period, then repack into the GT 7+8 format.
        SUBI(2);_BLT('.exact')
        LDW(R15);_SHRIU(2);ADDWI(768);STW(R16)
        LDW(R15);ADDWI(-1820);_BLT('.one')
        LDI(0);_BRA('.base')
        label('.one')
        LDI(2);_BRA('.base')
        label('.exact')
        MOVW(R15,R16);LDW(R15);ADDWI(-606);_BLT('.three')
        ADDWI(-303);_BGE('.one')
        LDI(4);_BRA('.base')
        label('.three')
        LDI(6)
        label('.base')
        ST(R17+1);LDW(R16);ADDWI(-512);ADDWI('step_lo');PEEK()
        ST(R17);ANDI(128);_BEQ('.packed')
        INC(R17+1);LD(R17);ANDI(127);ST(R17)
        label('.packed')
        LDW(R17);_BRA('.key')
        label('.lookup')
        LDW(R15);_SHRIU(4);LSLW();LDXW(vAC,'tone_keys');STW(R16)
        LD(R15);ANDI(15);LSLW();ADDW(R16);DEEK()
        label('.key')
        STXW(R10,2);ADDSV(4,R10);ADDSV(38,R9)
        DEC(R11);LD(R11);_BNE('.channel')
        LDI(127);SUBW(R20);DOKE(R10)
        LDW(R20);_BEQ('.silent')
        LDWI('noise_period');DEEK();LSLW();LDXW(vAC,'noise_keys')
        label('.silent')
        STXW(R10,2)
        # Fill a free slot before waiting for the deadline.
        LDWI('gate_load');DEEKA(R10);LDW(R10);_BEQ('.out')
        for lane in range(3):
            LDWI(0x1fb + 256*lane);PEEK();ANDI(3);XORI(1);_BEQ('.out')
        CALLI('pt_burst')
        label('.out');tryhop(2);POP();RET()

    def wait_tick():
        # R8 = deadline frame mod 256, R9 = twice the line within that frame.
        # Default 128K7 raster: blanking $b3,$b5,...,$01 then 0,2,...,$ee.
        nohop()
        label('pt_wait')
        label('.poll')
        LD('frameCount');SUBW(R8);ST(T0);LDSB(T0)
        BLT('.poll');BGT('.due')
        LD('videoY');ST(T0);ANDI(1);BNE('.blank')
        # Once visible, only the transition back to blanking can change
        # frameCount. Keep the final poll short regardless of drawing time.
        label('.visible')
        LD(T0);LSLW(2);ADDI(80);SUBW(R9);BGE('.due')
        LD('videoY');ST(T0);ANDI(1);BEQ('.visible');BRA('.poll')
        label('.blank')
        # During blanking COPYN runs much faster than in ABC-. Compensate
        # only for mode 1 (B visible, D blank) on the stock 128k7s8 raster.
        LD(T0);SUBI(179);ANDI(255);STW(T1)
        LD(0x0a);XORW(0x0c);ANDI(255);BEQ('.normal')
        LDW(T1);SUBI(28);BRA('.test')
        label('.normal')
        LDW(T1)
        label('.test')
        SUBW(R9);BLT('.poll')
        label('.due')
        RET()

    def gate():
        # R8 = signed displacement in 1/64 bins. Advance the silent
        # window by changing only the outgoing and incoming samples.
        nohop();label('pt_gate')
        LDW(R8);SUBI(64);BGE('.setup')
        ADDI(127);BGE('.remainder')
        label('.setup')
        LDWI('edge');PEEK();STW(R9)
        LDWI('wt_mask');PEEK();STW(R10)
        LDWI('wt_curve');DEEKA(R11);LDWI('wt_stride');PEEK();STW(R12)
        # A 50% gate opens consecutive bins. Keep the sample index
        # and table pointer in registers; XOR bit 7 for the opposite edge.
        LD(R10);XORI(32);BNE('.move')
        LDW(R8);SUBI(128);BLT('.move')
        PUSH();CALLI('pt_run');POP();RET()
        label('.move')
        LDW(R8);BLT('.backward')
        SUBI(64);STW(R8)
        MOVW(R9,R13);LDW(R9);ADDW(R10);ANDI(63);STW(R14)
        LDW(R9);ADDI(1);ANDI(63);STW(R9);BRA('.write')
        label('.backward')
        ADDI(64);STW(R8)
        LDW(R9);SUBI(1);ANDI(63);STW(R9);STW(R14)
        ADDW(R10);ANDI(63);STW(R13)
        label('.write')
        # R13 opens, R14 closes. Slot 1 has four-byte spacing.
        LDW(R13);LSLW(2);ADDWI(0x701);STW(R15)
        LDW(R14);LSLW(2);ADDWI(0x701);STW(R16)
        # Unit-stride waves need no multiply or wrap.
        LD(R12);XORI(1);BEQ('.unit')
        LDW(R13);MULW(R12);ANDI(63);BRA('.sample_at')
        label('.unit');LDW(R13)
        label('.sample_at');ADDW(R11);PEEK();POKE(R15)
        LDI(0);POKE(R16)
        LD(R10);XORI(16);BNE('.next_bin')
        # Two square cycles per table: mirror both edges half a turn away.
        LD(R15);XORI(128);ST(R15);LD(R16);XORI(128);ST(R16)
        LD(R13);XORI(32);ADDW(R11);PEEK();POKE(R15)
        LDI(0);POKE(R16)
        label('.next_bin')
        LDW(R8);SUBI(64);BGE('.move');ADDI(127);BLT('.move')
        LDWI('edge');POKEA(R9)
        label('.remainder')
        LDW(R8);RET()

    def run():
        nohop();label('pt_run')
        LDW(R9);LSLW(2);ADDWI(0x701);STW(R15)
        LDW(R9);MULW(R12);STW(R13)
        label('.run')
        LDW(R13);ANDI(63);ADDW(R11);PEEK();POKE(R15)
        LD(R15);XORI(128);ST(R15);LDI(0);POKE(R15)
        LD(R15);XORI(128);ADDI(4);ST(R15)
        LDW(R13);ADDW(R12);STW(R13)
        LDW(R8);SUBI(64);STW(R8);SUBI(64);BGE('.run')
        LD(R15);_SHRIU(2);STW(R9);LDWI('edge');POKEA(R9);LDW(R8);RET()

    def scatter():
        nohop();label('scatter')
        MOVQW(0,R12)
        label('.fill')
        LDW(R12);ADDW(R8);PEEK();POKE(R10);ADDSV(4,R10)
        LDW(R12);ADDW(R9);ANDI(63);STW(R12);DBNE(R11,'.fill')
        RET()

    def burst():
        nohop();label('pt_burst')
        MOVIW(0x701,R11);MOVQB(8,R12)
        label('.burst')
        for i in range(8):
            PEEKV(R10);POKE(R11);ADDSV(1,R10);ADDSV(4,R11)
        DBNE(R12,'.burst')
        LDWI('gate_load');DOKEI(0);RET()

    def commit():
        nohop();label('pt_commit')
        # Only overwrite a live wave at the packet boundary.
        LDWI('gate_load');DEEKA(R10);LDW(R10);BEQ('.ready')
        PUSH();CALLI('pt_burst');POP()
        label('.ready')
        LDWI('restart_lane');PEEK();BEQ('.keep');ST(R9+1);MOVQB(254,R9)
        # Only preserve carrier subcycles on an active composite WT.
        LDWI('buzz_word');ADDI(1);PEEK();XORI(1);BNE('.origin_zero')
        LDWI('wt_stride');PEEK();SUBI(1);BLE('.origin_zero')
        LSLW(4);STW(R10);LDW(R9);ADDI(1);PEEK();_SHRIU(4)
        ADDW(R10);ADDWI('wt_origins');PEEK();ST(R10+1);MOVQB(0,R10)
        LDW(R10);BRA('.restart')
        label('.origin_zero');LDI(0)
        label('.restart');DOKE(R9);LDWI('restart_lane');POKEQ(0)
        label('.keep')
        LDWI('wt_left');PEEK();XORI(72);BNE('.publish')
        LDWI('wt_left');POKEQ(64)
        label('.publish')
        MOVIW('preview',T3);MOVIW('live',T2);COPYN(16)
        MOVW(R8,T3)
        for ch in range(4):
            MOVIW(0x1fa + ch * 256,T2);COPYN(4)
        RET()

    module(name='pt3.s', code=[('IMPORT', name) for name in (
        'pt_split','last_p','last_t','cached_word','cached_key','drift','fraction','resolve_buzz','edge', 'wt_mask', 'wt_curve', 'wt_stride', 'live', 'preview', 'periods', 'volume_table', 'env_add', 'noise_base', 'noise_period',
        'samples', 'ornaments', 'shape', 'fx', 'speed', 'env_base', 'env_slide', 'env_count',
        'attack', 'slow_phase', 'sync_interval', 'last_trigger', 'row_tick', 'pt_effects',
        'env_step', 'env_delay', 'high', 'buzz_keys', 'sync_keys', 'wt_origins', 'ticks', 'pt_slow',
        'gate_load', 'retrigger', 'buzz_word', 'buzz_period', 'classic', 'slow_live', 'slow_half', 'slow_sample', 'ay_saw', 'slow_gain', 'env_noise', 'restart_lane', 'wt_left', 'step_lo', 'noise_gain', 'voices', 'packet', 'slow_level', 'tone_keys', 'noise_keys')]
        + [('EXPORT','pt_gate'), ('CODE','pt_gate',gate), ('CODE','pt_run',run), ('EXPORT','scatter'), ('CODE','scatter',scatter), ('EXPORT', 'pt_buzz'), ('CODE', 'pt_buzz', buzz),
           ('EXPORT', 'pt_cell'), ('CODE', 'pt_cell', cell),
           ('EXPORT', 'pt_steps'), ('CODE', 'pt_steps', steps),
           ('EXPORT', 'pt_instrument'), ('CODE', 'pt_instrument', instrument),
           ('EXPORT', 'pt_output'), ('CODE', 'pt_output', output),
           ('EXPORT', 'pt_wait'), ('CODE', 'pt_wait', wait_tick),
           ('CODE','pt_burst',burst), ('EXPORT', 'pt_commit'), ('CODE', 'pt_commit', commit)])

scope()
