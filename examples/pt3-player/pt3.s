# GLCC vCPU7 routines. R8..R23 are caller-saved. Long functions must save
# vLR even without explicit calls: the linker uses CALLI between fragments.
# Voice offsets (see check_layout):
#   0 stream, 2 sample, 4 ornament, 6 skip/distance, 8 enabled/envelope,
#   10 note/volume bank, 12 sp/op, 14 tone offset, 16 gain slide,
#   18 slide, 20 step, 22 limit, 24 env offset, 26 noise offset,
#   28 delay/counter, 30 target, 32 period, 34 buzz/gain; 36 gates/level; stride 38.
def scope():
    small_keys = 'pt_small_keys' in args.opts
    with_stc = 'pt_no_stc' not in args.opts
    fast_sample = not (with_stc or small_keys)
    bass = not small_keys and 'pt_bass' in args.opts
    bass_pair = bass and 'pt_bass_pair' in args.opts
    ac_gates = 'pt_ac' in args.opts
    harmonic = 'pt_harmonics' in args.opts
    harmonic_pair = 'pt_harmonic_pair' in args.opts
    upper_slot = ac_gates or harmonic_pair
    def cell():
        # R8 = voice, R12 = raw stream, R9 = pending effect count. Only
        # 01..05/08/09 reach .fx (validated by pack.py). Preserve the pitch
        # before the note reset for the C portamento handler.
        label('pt_cell');PUSH()
        LDW(R8);ADDI(6);STW(R14);PEEK();_BEQ('.read')
        SUBI(1);POKE(R14);_BRA('.return')
        label('.read')
        # Any command, even a control-only cell, can change the held note.
        LDW(R8);ADDI(30);STW(R15);PEEK();XORI(253);_BNE('.new_cell')
        POKE(R15)
        label('.new_cell')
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
        ADDI(6);DOKEQ(0);ADDI(2);DOKEQ(0);ADDI(2);DOKEQ(0);ADDI(2)
        # 252 denotes no pitch slide or persistent N/E offsets.
        # Effects 01, 02 and 05 replace it before the instrument runs.
        DOKEQ(252 if fast_sample else 0)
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
        def slide():
            LDWI('retrigger');PEEK();_BEQ('.glide_live')
            LDWI('restart_lane')
            if 'pt_scan' in args.opts:
                POKEQ(2)
            else:
                POKEA(R8)
            LDWI('retrigger');POKEQ(0)
            label('.glide_live')
            LDWI('loaded');POKEQ(223);LDWI('last_p');DOKEI(0)
            LDWI('slow_live');POKEQ(0);LDWI('edge');POKEQ(0)
            LDWI('wt_curve');DOKEA(R15);LDWI('gate_load');DOKEA(R15)
            LDWI('wt_mask');POKEQ(0);LDWI('wt_stride');POKEQ(1)
            LDWI('buzz_word');DOKEI(0x0140)
            DEEKV(R16);_BRA('.done')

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
        if harmonic:
            LD(R8+1);_BNE('.stock_period')
            CALLI('pt_harmonic');_BNE('.done')
            label('.stock_period')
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
        # At the minimum saw divider all three square lanes used to
        # replace the shared envelope. Reserve one folded ramp instead.
        LDW(R10);SUBI(1);_BNE('.ordinary_env')
        for off in (34,72,110):
            LDWI(v('voices')+off);PEEK();SUBI(1);_BNE('.ordinary_env')
        # Only share near-unison carriers. Leave a three-note chord
        # alone even when it uses the same extreme divider.
        LDWI(v('voices')+32);DEEKA(R11);LDW(R11);SUBI(29);_BLT('.ordinary_env')
        LDW(R11);_SHRIU(5);STW(R12)
        LDWI(v('voices')+70);DEEK();SUBW(R11);ADDW(R12);_BLT('.test_ac')
        SUBW(R12);SUBW(R12);_BLE('.triple_saw')
        label('.test_ac')
        LDWI(v('voices')+108);DEEK();SUBW(R11);ADDW(R12);_BLT('.ordinary_env')
        SUBW(R12);SUBW(R12);_BGT('.ordinary_env')
        label('.triple_saw')
        LDWI('retrigger');PEEK();_BEQ('.triple_hold')
        LDWI('restart_lane');POKEQ(1);LDWI('retrigger');POKEQ(0)
        label('.triple_hold')
        LDWI('slow_live');POKEQ(0);LDWI('last_p');DOKEQ(0)
        # Zero is unused after divider normalization. The raw register
        # in preview is unchanged. Route the redundant lane to slot 3.
        LDWI('buzz_period');DOKEQ(0)
        MOVIW(0x0340,R11);LDWI('shape');PEEK();XORI(8);_BNE('.triple_up')
        MOVQB(255,R11+1)
        label('.triple_up');LDWI('buzz_word');DOKEA(R11)
        LDWI(v('buzz_keys')+2);DEEK();_BRA('.done')
        label('.ordinary_env')
        # Keep the first envelope user's period in R22 while testing
        # octave pairs. If the ratio fails, no voice scan is needed.
        # Buzz flag 2 selects a pure envelope even when later tones exist.
        LDWI(v('voices')+34);PEEK();_BEQ('.bc');XORI(1);_BNE('.pure')
        LDWI(v('voices')+32);DEEKA(R22)
        LDWI(v('voices')+72);PEEK();_BEQ('.ac');XORI(1);_BNE('.single')
        LDWI(v('voices')+110);PEEK();_BNE('.single')
        MOVIW(0x0201,R8);LDWI(v('voices')+70);DEEKA(R12);_BRA('.ratio')
        label('.only_c')
        LDWI(v('voices')+110);PEEK();_BNE('.c_active')
        # R13 can lead the first envelope gate by a tick. There is
        # no oscillator to tune, but keep the retrigger armed.
        LDWI('slow_live');POKEQ(0);LDWI('buzz_word');DOKEI(0x0348)
        LDI(1);_BRA('.done')
        label('.c_active');XORI(1);_BNE('.pure')
        LDWI(v('voices')+108);DEEKA(R22);MOVQW(3,R8);_BRA('.solo_ratio')
        label('.ac')
        if ac_gates:
            # A near 2*E cannot be the bass in the existing octave pair
            # (which needs at least one whole envelope per bass cycle).
            LDWI('shape');PEEK();XORI(12);_BNE('.ac_stock')
            LDW(R10);SUBI(32);_BLT('.ac_stock')
            LDW(R10);LSLW(3);SUBW(R22);ADDI(24);_BLT('.ac_stock')
            SUBI(48);_BGT('.ac_stock')
            LDWI(v('voices')+110);PEEK();XORI(1);_BNE('.ac_stock')
            LDWI(v('voices')+108);DEEK();SUBW(R22);_BLT('.single')
            label('.ac_stock')
        MOVIW(0x0301,R8);_BRA('.check_c')
        label('.bc')
        LDWI(v('voices')+72);PEEK();_BEQ('.only_c');XORI(1);_BNE('.pure')
        LDWI(v('voices')+70);DEEKA(R22);MOVIW(0x0302,R8)
        label('.check_c')
        LDWI(v('voices')+110);PEEK();_BEQ('.solo_ab');XORI(1);_BNE('.single')
        LDWI(v('voices')+108);DEEKA(R12)
        label('.ratio')
        if 'pt_scan' in args.opts:
            LDWI('shape');PEEK();XORI(14);_BNE('.stock')
            LDWI('high');PEEK();XORI(2);_BNE('.stock')
            LDW(R12);ADDW(R12);ADDW(R22);ADDW(R10);ANDI(255);LSLW()
            LDXW(vAC,'scan_offsets');_BEQ('.stock');ADDWI('scan_tables');STW(R16)
            DEEKV(R16);SUBW(R22);_BNE('.stock')
            LDXW(R16,2);SUBW(R12);_BNE('.stock')
            LDXW(R16,4);SUBW(R10);_BNE('.stock')
            LDWI('pair_lanes');DOKEA(R8)
            LDWI('retrigger');PEEK();_BEQ('.scan_live')
            LDWI('restart_lane');POKEA(R8);LDWI('retrigger');POKEQ(0)
            label('.scan_live')
            # A retrigger resets the oscillator, not the resident bins.
            LDW(R16);ADDI(8);STW(R15)
            LDWI('pair_dirty');PEEK();XORI(32);_BNE('.scan_load')
            LDWI('wt_curve');DEEK();SUBW(R15);_BEQ('.scan_ready')
            label('.scan_load')
            LDWI('pair_signature');DOKEI(0);LDWI('last_p');DOKEI(0)
            LDWI('slow_live');POKEQ(0);LDWI('loaded');POKEQ(0)
            LDWI('wt_stride');POKEQ(1);LDWI('pair_dirty');POKEQ(32)
            LDWI('buzz_word');DOKEI(0x0140)
            LDWI('gate_load');DOKEA(R15)
            LDWI('wt_curve');DOKEA(R15);LDWI('wt_mask');POKEQ(0)
            label('.scan_ready')
            LDXW(R16,6);_BRA('.done')
            label('.stock')
        LDW(R10);SUBI(3);_BLT('.single');SUBI(170);_BGT('.single')
        MOVW(R22,R11)
        LDW(R11);SUBW(R12);_BGE('.order')
        MOVW(R11,R13);MOVW(R12,R11);MOVW(R13,R12)
        LD(R8);ST(R13);LD(R8+1);ST(R8);LD(R13);ST(R8+1)
        label('.order')
        # R8 = bass / treble lane, R11/R12 = long / short divider.
        # A wide T+E duet can use a composite bass and an independent
        # square. Keep all unison and 2:1 candidates on the old path.
        LDW(R12);LSLW();ADDI(4);SUBW(R11);_BLT('.wide')
        label('.octaves')
        # Allow rounding of both AY divisors. A two-octave pair has
        # four upper gates per table. Encode it in bit 4 of the cycle count.
        MOVQW(0,R16)
        LDW(R12);LSLW();SUBW(R11);ADDI(4);_BLT('.four');SUBI(8);_BGT('.single')
        _BRA('.paired')
        label('.four')
        LDW(R12);LSLW(2);SUBW(R11);ADDI(6);_BLT('.single');SUBI(12);_BGT('.single')
        MOVQW(16,R16)
        label('.paired')
        LDWI('high');PEEK();_BEQ('.single')
        LDW(R11);_SHRIU(5);STW(R14)
        # Reuse consecutive pairs only. Check shape, gate ratio, period
        # and the same bass lock window as the full search below.
        LDWI('shape');PEEK();ADDW(R16);ST(R17+1);LD(R10);ST(R17)
        LDWI('pair_signature');DEEK();SUBW(R17);_BNE('.pair_search')
        LDWI('pair_anchor');DEEK();SUBW(R11);STW(R13);ADDW(R14);_BLT('.pair_search')
        LDW(R13);SUBW(R14);_BGT('.pair_search')
        LDWI('pair_lanes');DOKEA(R8)
        LDWI('retrigger');PEEK();_BEQ('.pair_hit')
        LDWI('restart_lane');POKEA(R8);LDWI('retrigger');POKEQ(0)
        label('.pair_hit')
        LDWI('pair_key');DEEK();_BRA('.done')
        label('.pair_search')
        MOVQW(1,R15);MOVW(R10,R9)
        label('.multiple')
        LDW(R9);LSLW(4);SUBW(R11);STW(R13);ADDW(R14);BGE('.near')
        LDW(R15);SUBI(8);_BEQ('.single')
        ADDSV(1,R15);LDW(R9);ADDW(R10);STW(R9);BRA('.multiple')
        label('.near')
        LDW(R13);SUBW(R14);_BGT('.single')
        LDWI('pair_signature');DOKEA(R17)
        LDW(R9);LSLW(4);STW(R13);LDWI('pair_anchor');DOKEA(R13)
        LDW(R15);ADDW(R16);STW(R10)
        ALLOC(-2);CALLI('pt_pair');ALLOC(2);_BRA('.done')
        # The high byte of R8 is zero for a single T+E user.
        # Use the same ratio, table, and restart rules in all three lanes.
        label('.solo_ab');MOVQB(0,R8+1)
        label('.solo_ratio')
        if 'pt_glide' in args.opts:
            # Recheck the live T+E user. A missed cue or a discrepant
            # decoder state must always go through normal synthesis.
            LDWI('glide_active');DEEK();_BEQ('.no_glide');STW(R16)
            LDWI('high');PEEK();XORI(2);_BNE('.no_glide')
            LDWI('env_noise');PEEK();_BNE('.no_glide')
            DEEKV(R16);STW(R15);LD(R15);SUBW(R8);_BNE('.no_glide')
            LDWI('shape');PEEK();STW(R14);LD(R15+1);SUBW(R14);_BNE('.no_glide')
            LDXW(R16,2);STW(R15);LD(R15);SUBW(R10);_BNE('.no_glide')
            LD(R15+1);SUBW(R22);_BNE('.no_glide')
            LDW(R16);ADDI(4);STW(R16);ADDI(2);STW(R15)
            slide()
            label('.no_glide')
        if 'pt_scan' in args.opts:
            LD(R8);XORI(2);_BNE('.no_intro')
            # A static E=3 ramp masks the descending square. Both
            # frequencies and their sidebands share B's own WT slot.
            LDW(R10);XORI(3);_BNE('.intro_check')
            LDWI('shape');PEEK();XORI(12);_BNE('.no_intro')
            LDWI('high');PEEK();XORI(2);_BNE('.no_intro')
            LDW(R22);SUBI(52);_BLT('.no_intro');SUBI(70);_BGE('.no_intro')
            ADDI(70);LSLW();LDXW(vAC,'glide_offsets');_BEQ('.no_intro')
            ADDWI('glide_tables');STW(R16);ADDI(2);STW(R15)
            slide()
            label('.intro_check')
            LDWI('phase_epoch');DEEKA(R15);LDWI('ticks');DEEK();SUBW(R15)
            STW(R15);_BLT('.no_intro');ADDWI(-576);_BGE('.no_intro')
            LDWI('high');PEEK();XORI(2);_BNE('.no_intro')
            LDW(R15);LSLW();ADDW(R15);LSLW();ADDWI('intro_steps');STW(R16)
            LDXW(R16,2);_BEQ('.no_intro')
            LDXW(R16,4);STW(R14);LDWI('intro_origin');DOKEA(R14)
            LDWI('retrigger');POKEQ(0)
            DEEKV(R16);ADDWI('intro_bins');STW(R15)
            LDWI('loaded');PEEK();XORI(222);_BNE('.intro_load')
            LDWI('wt_curve');DEEK();SUBW(R15);_BEQ('.intro_ready')
            label('.intro_load')
            LDWI('loaded');POKEQ(222);LDWI('last_p');DOKEI(0)
            LDWI('slow_live');POKEQ(0);LDWI('edge');POKEQ(0)
            LDWI('wt_curve');DOKEA(R15);LDWI('gate_load');DOKEA(R15)
            LDWI('wt_mask');POKEQ(32);LDWI('wt_stride');POKEQ(1)
            LDWI('buzz_word');DOKEI(0x0140)
            label('.intro_ready')
            LDXW(R16,2);_BRA('.done')
            label('.no_intro')
        if bass:
            # Single T+E only. The cache contains upward saws in a
            # range disjoint from the short-tone harmonic search.
            LDWI('shape');PEEK();XORI(12);_BNE('.no_bass')
            LDW(R10);SUBI(32);_BLT('.no_bass');SUBI(53);_BGT('.no_bass')
            LDWI('high');PEEK();_BEQ('.no_bass')
            LDWI('retrigger');PEEK();_BNE('.bass_lookup')
            LDWI('last_p');DEEK();SUBW(R10);_BNE('.bass_lookup')
            # Preserve the run-time slide anchor, including a slide
            # ending at the exact same period as a cached attack.
            LDWI('last_t');DEEK();SUBW(R22);_BNE('.bass_change')
            LDW(R10);LSLW(4);SUBW(R22);SUBI(24);_BLE('.tone_hit')
            _BRA('.no_bass')
            label('.bass_change')
            ADDI(32);_BLT('.bass_lookup');SUBI(64);_BLE('.no_bass')
            label('.bass_lookup')
            # From 11p up to 16p-25 both 3*T windows and all integer,
            # half and 3:2 locks miss. A 32-count slide was excluded above.
            LDW(R10);LSLW(4);STW(R13);SUBW(R22);SUBI(24);_BLE('.bass_tag')
            LDW(R10);LSLW(2);ADDW(R10);ADDW(R22);SUBW(R13);_BGE('.bass_free')
            _BRA('.no_bass')
            label('.bass_tag')
            LDW(R22);ADDW(R10);_SHRIU(4);ANDI(63);LSLW(3)
            ADDWI('bass_locks');STW(R14);DEEK();SUBW(R22);_BNE('.no_bass')
            LDXW(R14,2);STW(R15);LD(R15);SUBW(R10);_BNE('.no_bass')
            LDWI('retrigger');PEEK();_BEQ('.bass_live')
            LDWI('restart_lane');POKEA(R8);LDWI('retrigger');POKEQ(0)
            LDWI('fraction');DOKEQ(0)
            label('.bass_live')
            LDWI('last_t');DOKEA(R22);LDWI('last_p');DOKEA(R10)
            LDXW(R14,4);STW(R13);LDWI('anchor');DOKEA(R13)
            LDXW(R14,6);STW(R13);LDWI('drift');DOKEA(R13)
            LDWI('slow_live');POKEQ(0)
            LDWI('cached_word');DOKEI(0x0140);LDWI('buzz_word');DOKEI(0x0140)
            LDWI('loaded');PEEK();STW(R13);LD(R15+1);SUBW(R13);_BEQ('.bass_key')
            LDWI('loaded');POKEA(R15+1);LDWI('edge');POKEQ(0)
            LDWI('fraction');DOKEQ(0)
            MOVIW('ay_saw',R13);LDWI('wt_curve');DOKEA(R13);LDWI('gate_load');DOKEA(R13)
            LD(R15+1);XORI(10);_BEQ('.bass_two')
            LDWI('wt_mask');POKEQ(32);_BRA('.bass_stride')
            label('.bass_two');LDWI('wt_mask');POKEQ(16)
            label('.bass_stride')
            LD(R15+1);XORI(2);_BEQ('.bass_one')
            LDWI('wt_stride');POKEQ(3);_BRA('.bass_three')
            label('.bass_one');LDWI('wt_stride');POKEQ(1);_BRA('.bass_single')
            label('.bass_key')
            LD(R15+1);XORI(2);_BEQ('.bass_single')
            label('.bass_three');LDW(R10);LSLW();ADDW(R10);STW(R10)
            label('.bass_single')
            LDW(R10);LSLW();LDXW(vAC,'buzz_keys');STW(R8)
            LDWI('cached_key');DOKEA(R8);LDW(R8);_BRA('.done')
            label('.no_bass')
        LD(R22+1);_BEQ('.single')
        LDWI('shape');PEEK();ANDI(11);XORI(8);_BNE('.single')
        LDW(R10);SUBI(3);_BLT('.single');SUBI(170);_BGT('.single')
        LDWI('high');PEEK();_BEQ('.single')
        MOVW(R22,R11);_BRA('.saw_ratio')
        label('.wide')
        LD(R11+1);_BEQ('.octaves')
        LDW(R12);ADDWI(-384);_BGE('.octaves')
        LDWI('shape');PEEK();ANDI(11);XORI(8);_BNE('.octaves')
        LDWI('high');PEEK();_BEQ('.octaves')
        label('.saw_ratio')
        # 3*T ~= 16*E or 32*E. Bound error to T/32. Neither can
        # satisfy the octave lock (T ~= n*16*E, n >= 1).
        LDW(R11);_SHRIU(5);STW(R14)
        LDW(R11);LSLW();ADDW(R11);STW(R13)
        LDW(R10);LSLW(4);STW(R15);SUBW(R13);ADDW(R14);_BLT('.double')
        SUBW(R14);SUBW(R14);_BGT('.spread')
        LDWI('fast_gate');DEEKA(R16);MOVQW(99,R17);_BRA('.composite')
        label('.double')
        LDW(R15);LSLW();SUBW(R13);ADDW(R14);_BLT('.spread')
        SUBW(R14);SUBW(R14);_BGT('.spread')
        LDW(R10);LSLW();STW(R10)
        LDWI(v('fast_gate')+14);DEEKA(R16);MOVQW(113,R17)
        label('.composite')
        LDWI('loaded');PEEK();SUBW(R17);_BEQ('.duet_ready')
        LDWI('loaded');POKEA(R17);LDWI('wt_mask');POKEQ(0)
        LDWI('edge');POKEQ(0);LDWI('wt_stride');POKEQ(1)
        LDWI('gate_load');DOKEA(R16);LDWI('wt_curve');DOKEA(R16)
        label('.duet_ready')
        LDWI('retrigger');PEEK();_BEQ('.duet_hold')
        LDWI('restart_lane');POKEA(R8);LDWI('retrigger');POKEQ(0)
        label('.duet_hold')
        # Transient tags 3/4 are consumed and restored by pt_output.
        # Never let a cached instrument inherit the routing next tick.
        LD(R8+1);_BEQ('.no_treble')
        MOVQW(38,R14);LD(R8+1);MULW(R14);ADDWI(v('voices')-4);POKEQ(3)
        label('.no_treble')
        LDWI('last_p');DOKEI(0);LDWI('slow_live');POKEQ(0)
        LDWI('shape');PEEK();XORI(8);_BEQ('.descending')
        MOVIW(0x0140,R14);_BRA('.duet_word')
        label('.descending');MOVIW(0xfd40,R14)
        label('.duet_word')
        LDWI('buzz_word');DOKEA(R14)
        LDW(R10);LSLW();LDXW(vAC,'buzz_keys');_BRA('.done')
        label('.spread')
        LD(R8+1);_BEQ('.single')
        # Above 8.5 cycles, keep both squares and put the free ramp
        # on OSC4. Only the first user's short sweep would be lost.
        LDW(R22);SUBW(R12);_BNE('.octaves')
        LDW(R12);SUBI(14);_BLT('.octaves')
        LDW(R12);SUBW(R10);_BEQ('.octaves')
        LDW(R12);LSLW(4);ADDW(R12);STW(R13)
        LDW(R15);LSLW();SUBW(R13);_BLE('.octaves')
        LDWI('noise_gain');PEEK();_BNE('.octaves')
        LDWI('env_noise');PEEK();_BNE('.octaves')
        MOVQW(38,R14);LD(R8+1);MULW(R14);ADDWI(v('voices')-4);POKEQ(4)
        # resolve_buzz treats this tag as a tone-free envelope.
        _BRA('.retune')
        label('.pure')
        MOVQW(0,R22)
        label('.single')
        if bass_pair:
            # Release the upper octave without rebuilding the identical
            # lower triangle. pt_pair left its gate at zero and last_p
            # invalid. The full tagged 3:1 lock supplies the live drift.
            LDWI('loaded');PEEK();XORI(142);_BNE('.other_lock')
            LDWI('shape');PEEK();XORI(14);_BNE('.other_lock')
            LDWI('wt_stride');PEEK();XORI(3);_BNE('.other_lock')
            LDWI('last_p');DEEK();_BNE('.other_lock')
            LDWI('high');PEEK();_BEQ('.other_lock')
            LDWI('retrigger');PEEK();_BNE('.other_lock')
            LDW(R22);ADDW(R10);_SHRIU(4);ANDI(63);LSLW(3)
            ADDWI('bass_locks');STW(R14);DEEK();SUBW(R22);_BNE('.other_lock')
            LDXW(R14,2);SUBW(R10);ADDWI(-1024);_BNE('.other_lock')
            LDWI('loaded');POKEQ(20);MOVQB(20,R15+1)
            LDWI('fraction');DOKEQ(0);_BRA('.bass_live')
            label('.other_lock')
        # For a high square far above a slow triangle, neither the
        # half-cycle lock nor any of the faster-ratio windows can hit.
        # A free triangle follows the current divider directly.
        LDW(R22);SUBI(144);_BGE('.wide_tone')
        LDWI('high');PEEK();_BEQ('.ratio_cache')
        LDW(R10);SUBI(22);_BLT('.ratio_cache')
        LDWI('shape');PEEK();STW(R9);XORI(14);_BEQ('.free_wave')
        LD(R9);XORI(12);_BNE('.ratio_cache')
        # Above 8.5 tone cycles per envelope the fast gate search
        # cannot succeed, except at the exact 16:1 lock.
        LDW(R22);SUBI(29);_BLT('.free_wave')
        LDW(R22);SUBW(R10);_BEQ('.ratio_cache')
        LDW(R22);LSLW(4);ADDW(R22);STW(R11)
        LDW(R10);LSLW(5);SUBW(R11);_BLE('.ratio_cache')
        _BRA('.free_wave')
        label('.wide_tone')
        # Reject out-of-lock bass sweeps without the C ratio loop.
        # Preserve the extended lock across slides around an anchor.
        LDW(R22);ADDWI(-1024);_BLT('.ratio_cache')
        LDWI('shape');PEEK();XORI(12);_BNE('.ratio_cache')
        LDWI('anchor');DEEK();_BNE('.ratio_cache')
        LDWI('high');PEEK();_BEQ('.ratio_cache')
        LDW(R10);LSLW(4);STW(R11)
        # 1:2 and 3:2 are possible below 2:1. For larger ratios,
        # distance to the closest integer must not exceed T/32.
        LSLW();SUBW(R22);_BGT('.ratio_cache')
        LDW(R22);_SHRIU(5);STW(R12)
        LDW(R11);LSLW(3);ADDW(R12);SUBW(R22);_BLT('.bass_free')
        LDW(R11);RDIVU(R22);MOVW('sysArgs4',R13)
        LDW(R13);SUBW(R12);_BLE('.ratio_cache')
        LDW(R11);SUBW(R13);SUBW(R12);_BLE('.ratio_cache')
        label('.bass_free');MOVQW(12,R9)
        label('.free_wave')
        LDWI('retrigger');PEEK();_BEQ('.no_r13')
        LDWI('retrigger');POKEQ(0)
        LDWI(v('voices')+34);PEEK();_BNE('.restart_a')
        LDWI(v('voices')+72);PEEK();_BNE('.restart_b')
        LDWI('restart_lane');POKEQ(3);_BRA('.reset_phase')
        label('.restart_b');LDWI('restart_lane');POKEQ(2);_BRA('.reset_phase')
        label('.restart_a');LDWI('restart_lane');POKEQ(1)
        label('.reset_phase');LDWI('fraction');DOKEQ(0)
        label('.no_r13')
        LD(R9);XORI(14);_BEQ('.free_tri')
        if not small_keys:
            if ac_gates:
                # Retain the C bins through a pure A fill. Do not copy
                # the ramp back to slot 3 just to evict it a tick later.
                LDWI('pair_dirty');PEEK();ANDI(64);_BNE('.wt_ramp')
            LDWI('sid');PEEK();_BNE('.wt_ramp')
            LDWI('sid_shape');PEEK();_BEQ('.raw_ramp')
            label('.wt_ramp')
            LDWI('loaded');PEEK();XORI(34);_BEQ('.free_ready')
            if ac_gates: CALLI('pt_ac_save')
            LDWI('loaded');POKEQ(34);MOVIW('ay_saw',R11);_BRA('.load_free')
        label('.raw_ramp')
        MOVIW(0x0340,R11);_BRA('.free_word')
        label('.free_tri')
        LDWI('loaded');PEEK();XORI(50);_BEQ('.free_ready')
        LDWI('loaded');POKEQ(50);MOVIW('ay_triangle',R11)
        label('.load_free')
        LDWI('edge');POKEQ(0);LDWI('fraction');DOKEQ(0)
        LDWI('wt_mask');POKEQ(0);LDWI('wt_stride');POKEQ(1)
        LDWI('wt_curve');DOKEA(R11);LDWI('gate_load');DOKEA(R11)
        label('.free_ready');MOVIW(0x0140,R11)
        label('.free_word')
        LDWI('buzz_word');DOKEA(R11);LDWI('cached_word');DOKEA(R11)
        LDWI('anchor');DOKEQ(0);LDWI('drift');DOKEQ(0)
        LDWI('last_t');DOKEA(R22);LDWI('last_p');DOKEA(R10)
        LDWI('slow_live');POKEQ(0)
        LDW(R10);LSLW();LDXW(vAC,'buzz_keys');STW(R11)
        LDWI('cached_key');DOKEA(R11);LDW(R11);_BRA('.done')
        label('.ratio_cache')
        LDWI('retrigger');PEEK();_BNE('.retune')
        # Do not hit the invalidated cache when the raw divider is zero.
        LDWI('last_p');DEEK();_BEQ('.retune');STW(R11)
        LDWI('buzz_period');DEEK();SUBW(R11);_BNE('.free_check')
        MOVW(R22,R11);LDWI('last_t');DEEK();SUBW(R11);_BEQ('.tone_hit')
        ADDI(32);_BLT('.retune');SUBI(64);_BGT('.retune')
        LDWI('anchor');DEEK();_BEQ('.free_check');STW(R12)
        LD(R11+1);SUBI(4);_BGE('.has_anchor');_BRA('.retune')
        label('.free_check')
        # Free triangles must also check the 3:2 window on a slide.
        LDWI('shape');PEEK();ANDI(11);XORI(10);_BNE('.retune')
        LDWI('wt_mask');PEEK();_BNE('.retune')
        LDWI('buzz_period');DEEK();STW(R14);SUBI(2);_BEQ('.min_tri')
        LDW(R14);LSLW(4);STW(R13)
        # A sliding square may enter the triple gate from a free triangle.
        LDW(R13);_SHRIU(1);SUBW(R22);SUBI(24);_BGT('.third_check')
        LDW(R22);SUBW(R13);SUBI(24);_BLE('.retune')
        ADDI(48);STW(R15);SUBW(R13);_BGE('.retune')
        LDW(R13);_SHRIU(1);STW(R13);LDW(R15);SUBW(R13)
        _BLT('.free_key');SUBI(48);_BLE('.retune');_BRA('.free_key')
        label('.third_check')
        LDW(R22);ADDWI(-256);_BLT('.near_three')
        LDW(R22);LSLW();ADDW(R22);SUBW(R13);_BLE('.retune')
        label('.near_three')
        LDW(R22);LSLW();ADDW(R22);SUBW(R13);ADDI(88);_BLT('.free_key')
        SUBI(176);_BLE('.retune');_BRA('.free_key')
        label('.min_tri')
        # Below 64 no ratio search runs. Up to 143 the slope is
        # saturated at 255. A detune of >=2 always exceeds 128,
        # even in half-rate mode. Preserve exact locks and their edges.
        LDW(R22);_BEQ('.retune');SUBI(64);_BLT('.free_key')
        SUBI(80);_BGE('.retune')
        LDW(R22);ADDI(1);ANDI(31);SUBI(3);_BLT('.retune')
        label('.free_key')
        LDWI('last_p');DOKEA(R14);LDWI('last_t');DOKEA(R22)
        LDW(R10);LSLW();LDXW(vAC,'buzz_keys');STW(R8)
        LDWI('cached_key');DOKEA(R8);_BRA('.tone_hit')
        label('.has_anchor')
        LDW(R12);SUBW(R11);STW(R13)
        _BGE('.abs_slide');LDI(0);SUBW(R13)
        label('.abs_slide')
        STW(R14);SUBI(96);_BGT('.retune')
        LDW(R11);ADDW(R12);_SHRIU(6);ADDWI('slope');PEEK();MULW(R14);_SHRIU(2);STW(R14)
        LDWI('high');PEEK();_BNE('.full_rate')
        LDW(R14);_SHRIU(1);STW(R14)
        label('.full_rate')
        LDW(R14);ADDWI(-1280);_BGT('.retune')
        LDWI('shape');PEEK();XORI(8);_BEQ('.reverse_slide')
        LDW(R13);_BLE('.slide_ready');_BRA('.neg_slide')
        label('.reverse_slide')
        LDW(R13);_BGE('.slide_ready')
        label('.neg_slide')
        LDI(0);SUBW(R14);STW(R14)
        label('.slide_ready')
        LDWI('drift');DOKEA(R14);LDWI('last_t');DOKEA(R11)
        label('.tone_hit')
        LDWI('loaded');PEEK();XORI(220);_BEQ('.retune')
        LDWI('slow_live');POKEQ(0)
        LDWI('cached_word');DEEKA(R11);LDWI('buzz_word');DOKEA(R11)
        LDWI('drift');DEEK();_BEQ('.cached')
        STW(R8);SUBI(192);_BGE('.split');ADDI(192);ADDI(192);_BLE('.split')
        LDWI('fraction');DEEK();ADDW(R8);STW(R8)
        CALLI('pt_gate');_BRA('.store_phase')
        label('.split')
        CALLI('pt_split')
        label('.store_phase')
        STW(R8);LDWI('fraction');DOKEA(R8)
        label('.cached')
        LDWI('cached_key');DEEK();_BRA('.done')
        label('.retune')
        LDW(R10);LSLW();LDXW(vAC,'buzz_keys');STW(R8)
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

    def sample_noise_gate(tag):
        # Sample OSC bit 14 at instrument boundaries and while waiting.
        # T2 is scratch at both sites. Leave the packet and wave RAM intact.
        LDWI('chop');DEEK();BEQ('.skip_gate'+tag);STW(T2)
        MOVQB(255,T2);PEEKV(T2);ANDI(64);BEQ('.closed'+tag)
        LDWI('chop');PEEK();BRA('.set_gate'+tag)
        label('.closed'+tag);LDI(127)
        label('.set_gate'+tag);ST(T2);LDWI(0x4fa);POKEA(T2)
        label('.skip_gate'+tag)

    def frame():
        # Decode the three voices as one transaction. All four GT
        # oscillators still commit together on the next deadline.
        label('pt_frame');PUSH()
        if 'pt_phrase' in args.opts:
            if 'pt_album_phrase' in args.opts:
                LDWI('phrase_next');DEEK();_BEQ('.native_frame')
            LDWI('phrase_next');DEEKA(T3);MOVQW(R8,T2);COPYN(16)
            LDWI('phrase_tick');PEEK();STW(R16)
            for lane in range(8):
                if lane < 3:
                    sample_noise_gate('phrase'+str(lane))
                LDW(R8+2*lane);ADDW(R16);PEEK()
                if lane < 3:
                    LSLW();LDXW(vAC,'phrase_values'+str(lane));STW(R17)
                    LDWI(v('voices')+38*lane+32);DOKEA(R17)
                else:
                    LSLW(2);ADDWI('phrase_values'+str(lane));DEEKA(R17);ADDI(2);DEEKA(R18)
                    if lane < 6:
                        LDWI(v('voices')+38*(lane-3)+34);DOKEA(R17);ADDI(2);DOKEA(R18)
                    elif lane == 6:
                        LDWI('noise_period');POKEA(R17);LDWI('noise_gain');POKEA(R17+1)
                        LDWI('pure_n');POKEA(R18);LDWI('env_noise');POKEA(R18+1)
                    else:
                        LDWI('env_base');DOKEA(R17);LDWI('shape');POKEA(R18)
                        LD(R18+1);_BEQ('.phrase_hold')
                        LDWI('retrigger');POKEQ(1);LDWI('slow_live');POKEQ(1)
                        if 'pt_album_phrase' in args.opts:
                            # Both validated scores use rising R13=12/14.
                            # Restore the slow counter for alternative modes.
                            LDWI('attack');POKEQ(4);LDWI('slow_level');POKEQ(0)
                            LDWI('slow_phase');DOKEQ(0);LDWI('slow_half');POKEQ(0)
                        label('.phrase_hold')
            if 'pt_album_phrase' in args.opts:
                _BRA('.frame_ready')
                label('.native_frame')
        if 'pt_phrase' not in args.opts or 'pt_album_phrase' in args.opts:
            LDWI('pure_n');POKEQ(0);LDWI('env_noise');POKEQ(0);LDWI('noise_gain');POKEQ(0)
            LDWI('env_add');DOKEI(0)
            for i in range(3):
                MOVIW(v('voices')+38*i,R8);CALLI('pt_instrument')
        tryhop(84);label('.frame_ready')
        for i in range(3):
            LDWI(v('voices')+38*i+34);PEEK();BNE('.buzz')
        LDWI('env_count');PEEK();BNE('.buzz')
        LDWI('slow_live');PEEK();BEQ('.frame_out')
        label('.buzz')
        CALLI('pt_buzz')
        label('.frame_out')
        STW(R8);CALLI('pt_output');POP();RET()

    def instrument():
        # Voice *R8. Read byte pairs from aligned Voice fields, never from
        # arbitrary module addresses: DEEK wraps at $xxff on this ROM.
        label('pt_instrument')
        sample_noise_gate('0')
        # Target 253 tags a disabled voice or an invariant, noise-free
        # one-line loop. The next cell clears this tag before decoding.
        LDXW(R8,30);STW(R23);LD(R23);XORI(253);BNE('.uncached')
        RET()
        label('.uncached')
        PUSH()
        # Load sample, ornament, skip/distance, enabled/envelope, note/volume,
        # sp/op, tone offset and gain slide into R9..R16 in one transfer.
        LDW(R8);ADDI(2);STW(T3);MOVQW(R9,T2);COPYN(16)
        # Effect 05 (target 254): R12 retains this tick's state, even when
        # the countdown changes enabled for the next tick. Muted ticks count
        # too, but do not advance either instrument. A zero delay stays put.
        if with_stc:
            LDWI('stc_cursor');PEEK();STW(R22);_BNE('.enabled')
        LD(R23);XORI(254);_BNE('.enabled')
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
        # Disabled periods only change on the next cell or effect 05.
        LDI(0);STXW(R8,34);STXW(R8,36)
        LD(R23);XORI(254);_BEQ('.disabled')
        LDW(R8);ADDI(30);POKEQ(253)
        label('.disabled');tryhop(2);POP();RET()
        label('.active')
        if fast_sample and 'pt_hits' in args.opts:
            # Only the exact instrument pointers can enter this path.
            # Slide, compound offsets, stubs and delayed gates use Vortex.
            LD(R23);XORI(252);_BNE('.generic')
            LDW(R15);_BNE('.generic')
            LD(R14);SUBI(11);_BGE('.generic')
            for i in range(3):
                LDWI(v('hit_samples')+2*i);DEEK();SUBW(R9);_BEQ('.hit')
            label('.generic')
        # Vortex reads one stub line for past-end offsets, then loops.
        # Keep original cursors in R21 and compute next cursors in R14.
        tryhop(110);MOVW(R14,R21)
        for ptr, cursor, done in [(R9,R14,'.sample'), (R10,R14+1,'.orn')]:
            # Save the old cursor for the sample read, then advance in place.
            # Position 255 is always a stub, even when INC would wrap.
            if ptr == R10:
                LDW(R10);BNE('.read_orn');ST(R14+1);BRA(done)
                label('.read_orn')
            LD(cursor);ADDI(1);STW(R20);ST(cursor)
            LDW(ptr);ADDI(1);PEEK();SUBW(R20);BGT(done)
            BEQ(done+'_loop')
            MOVQB(255,R21+cursor-R14)
            label(done+'_loop')
            LDW(ptr);PEEKA(cursor)
            label(done)
        LD(R21);XORI(255);BNE('.read_sample')
        MOVIW(0x9001,R17);MOVQW(0,R18);BRA('.tone_offset')
        label('.read_sample')
        # Four-byte sample lines use an eight-bit byte offset.
        LD(R21);ANDI(63);LSLW(2);ADDI(2);ADDW(R9);STW(T3);MOVQW(R17,T2);COPYN(4)
        label('.tone_offset')
        if fast_sample:
            # R15 already holds the previous tone offset. A first store
            # from zero cannot overflow. Keep it for the next sample;
            # further accumulation goes through the signed-carry path.
            LD(R23);XORI(252);_BNE('.full_sample')
            LDW(R18);_BEQ('.simple')
            LD(R17+1);ANDI(64);_BEQ('.simple')
            LDW(R15);_BNE('.end_simple')
            LDW(R18);STXW(R8,14);_BRA('.simple')
            label('.end_simple')
            LDW(R8);ADDI(30);POKEQ(0);MOVQB(0,R23)
            label('.full_sample')
        # Track the signed carry separately. The AY period only needs
        # 12 bits, but portamento tests the unwrapped sample offset.
        LDW(R15);_BEQ('.sum_ready')
        ADDW(R18);STW(R11);XORW(R15);_BGE('.no_wrap')
        LDW(R18);XORW(R15);_BLT('.no_wrap')
        LDW(R15);_BLT('.negative_wrap')
        INC(R23+1);_BRA('.no_wrap')
        label('.negative_wrap')
        DEC(R23+1)
        label('.no_wrap')
        MOVW(R11,R18)
        label('.sum_ready')
        LD(R17+1);ANDI(64);_BEQ('.pitch')
        LDW(R18);STXW(R8,14);LDW(R8);ADDI(31);POKEA(R23+1)
        label('.pitch')
        LDWI('periods');DEEKA(R11)
        LDW(R10);_BEQ('.plain')
        if with_stc:
            # From sample index 31 onwards the STC importer has appended
            # loop rows starting at loop-1. Apply that offset to the ornament.
            LD(R22);_BEQ('.normal_orn')
            LD(R21);SUBI(31);_BLT('.normal_orn')
            LD(R21);XORI(255);_BEQ('.plain')
            LDW(R10);ADDI(1);PEEK();XORI(32);_BNE('.normal_orn')
            LDW(R9);SUBI(1);PEEK();ADDW(R21);ANDI(31);ST(R21+1)
            label('.normal_orn')
        LD(R21+1);XORI(255);_BEQ('.plain')
        LD(R21+1);ADDI(2);ADDW(R10);PEEK();_BEQ('.plain')
        XORI(128);SUBI(128);STW(R20);LD(R13);ADDW(R20)
        _BGE('.positive');LDI(0)
        label('.positive')
        SUBI(95);_BLE('.inrange');LDI(0)
        label('.inrange')
        ADDI(95);_BRA('.note_period')
        label('.plain')
        LD(R13)
        label('.note_period')
        LSLW();ADDW(R11);DEEK();ADDW(R18);STW(R11)
        # Both import paths use the same envelope enable and sample bit.
        LD(R12+1);_BEQ('.buzz_flag')
        LD(R17);XORI(1);ANDI(1)
        label('.buzz_flag')
        STW(R19)
        if with_stc:
            # Imported STC has no PT3 portamento or gain slides. Its
            # vibrato is already in R11 and noise lines hold absolute R6.
            LD(R22);_BEQ('.pt_slide')
            MOVIW(4095,R20);LDW(R11);ANDW(R20);STXW(R8,32)
            LD(R17+1);ANDI(15);ADDI(240);ADDWI('volume_table');PEEKA(R16)
            LDSB(R17+1);_BLT('.gate')
            LD(R17);_SHRIU(1);STW(R20);_BRA('.absolute_noise')
            label('.pt_slide')
        LDXW(R8,18);ADDW(R11);MOVIW(4095,R20);ANDW(R20);STXW(R8,32)

        # Advance slide after emitting the current period. Portamento uses
        # the unornamented offset *before* this step to test for overshoot.
        LDXW(R8,28);_BEQ('.volume');STW(R20) # skip idle delay/counter pairs
        LD(R20+1);_BEQ('.volume')
        SUBI(1);ST(R20+1);_BNE('.counter')
        LDXW(R8,18);STW(R21)
        LDXW(R8,20);STW(R22);ADDW(R21);STXW(R8,18)
        LD(R20);ST(R20+1)
        LD(R23);XORI(255);_BEQ('.counter')
        LDW(R22);_BEQ('.counter')
        LDSB(R23+1);_BNE('.wide_offset')
        LDXW(R8,22);SUBW(R21);SUBW(R22);CMPWS(R18)
        _BEQ('.counter');_BLT('.positive_offset')
        LDW(R22);_BGT('.counter');_BRA('.land')
        label('.wide_offset')
        _BGT('.positive_offset')
        LDW(R22);_BGT('.counter');_BRA('.land')
        label('.positive_offset')
        LDW(R22);_BLT('.counter')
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
        LD(R17+1);ANDI(15);ADDW(R16);ADDWI(v('clamp_gain')+15);PEEK()
        label('.gain_index')
        # R13 high holds the volume bank. Discard the adjacent cursor.
        ADDW(R13+1);ANDI(255);ADDWI('volume_table');PEEKA(R16)

        # A zero delta cannot change the accumulated offset even if the
        # sample requests a store. The common zero-envelope path saves
        # enough time to update another lane on some mode-1 ticks.
        LD(R17);ANDI(62);_BNE('.offset_delta')
        LDSB(R17+1);_BGE('.noise_zero')
        LDXW(R8,24);_BNE('.add_offset')
        # No envelope delta, noise, pitch accumulation, gain slide,
        # timer, or changing cursor. STC branches around this block.
        LDXW(R8,12);SUBW(R14);_BNE('.gate')
        LDW(R17);ANDI(128);_BNE('.gate')
        LD(R17+1);ANDI(64);_BNE('.gate')
        LDXW(R8,28);_BNE('.gate')
        LD(R23);XORI(254);_BEQ('.gate')
        LDW(R8);ADDI(30);POKEQ(253);_BRA('.gate')
        label('.add_offset')
        STW(R15);_BRA('.env_add')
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
        label('.absolute_noise')
        LDWI('noise_period');DOKEA(R20)
        LD(R19);_BEQ('.fixed_noise')
        MOVIW('env_noise',R20);PEEKV(R20);ADDI(1);POKE(R20);_BRA('.gate')
        label('.fixed_noise')
        LD(R17+1);ANDI(16);_BEQ('.sum_fixed')
        MOVIW('pure_n',R20);PEEKV(R20);ADDW(R16);POKE(R20)
        label('.sum_fixed')
        MOVIW('noise_gain',R20);PEEKV(R20);ADDW(R16);POKE(R20)
        label('.gate')
        # Mirror T=16, N=128, E=4 and the unmasked AY level. Ordinary
        # tones without noise can use R19 directly as their output word.
        LD(R16);ST(R19+1)
        MOVW(R19,R20);LD(R19);LSLW(2);ST(R20)
        LD(R17+1);XORI(144);ANDI(144);ADDW(R20);STXW(R8,36)
        # Tone-only, with or without envelope: neither volume nor the
        # buzz flag needs changing. Noise with envelope stays full-scale.
        ANDI(144);XORI(16);_BEQ('.emit_gain')
        XORI(128);_BNE('.no_tone')
        LD(R19);_BEQ('.half_noise');_BRA('.emit_gain')
        label('.no_tone')
        LD(R19);LSLW();STW(R19);_BRA('.emit_gain')
        label('.half_noise')
        # Above ~1 kHz the separate GT noise masks the square, especially
        # near the pitch ceiling. Keep 3/4 of its level instead of 1/2.
        LDXW(R8,32);SUBI(112);_BGE('.low_mixed')
        ADDI(56);_BGE('.mid_mixed')
        # At the top of a sweep the GT hold attenuates the fundamental.
        # Keep the carrier and subtract only this lane's excess noise.
        LD(R16);_SHRIU(1);STW(R20)
        LDWI('noise_gain');PEEK();SUBW(R20);STW(R20)
        LDWI('noise_gain');POKEA(R20);_BRA('.snare_plain')
        label('.mid_mixed')
        LD(R16);_SHRIU(2);STW(R20);LD(R16);SUBW(R20);ST(R16);_BRA('.snare_plain')
        label('.low_mixed')
        LD(R16);ADDI(1);_SHRIU(1);ST(R16)
        label('.snare_plain')
        LD(R16);ST(R19+1)
        label('.emit_gain');LDW(R19);STXW(R8,34)
        LDW(R14);STXW(R8,12);tryhop(2);POP();RET()

        if fast_sample:
            # Hot path without N/E accumulation, including T+N, T+E and
            # volume fades. Reuse the normal mixer for non-tone cases.
            tryhop(238);label('.simple')
            if not 'pt_orn_keys' in args.opts:
                LDWI('periods');DEEKA(R11)
            LDW(R10);BEQ('.base_note')
            LD(R21+1);XORI(255);BEQ('.base_note')
            LD(R21+1);ADDI(2);ADDW(R10);PEEK()
            if 'pt_orn_keys' in args.opts:
                XORI(128);STW(R20);LD(R13);ADDW(R20);LSLW();LDXW(vAC,'orn_keys');BRA('.note_ready')
                label('.base_note');LD(R13);LSLW();LDXW(vAC,'asm_periods')
                label('.note_ready')
            else:
                BEQ('.base_note');XORI(128);SUBI(128);STW(R20)
                LD(R13);ADDW(R20);BGE('.above_zero');LDI(0)
                label('.above_zero');SUBI(95);BLE('.in_octaves');LDI(0)
                label('.in_octaves');ADDI(95);BRA('.lookup_note')
                label('.base_note');LD(R13)
                label('.lookup_note');LSLW();ADDW(R11);DEEK()
            ADDW(R18);ADDW(R15)
            MOVIW(4095,R20);ANDW(R20);STXW(R8,32)
            LD(R12+1);BEQ('.sample_gate');LD(R17);XORI(1);ANDI(1)
            label('.sample_gate');STW(R19)
            LDSB(R17);BGE('.sample_volume')
            ANDI(64);BEQ('.sample_fade')
            LDW(R16);SUBI(15);BGE('.sample_volume');ADDI(16);BRA('.sample_store')
            label('.sample_fade')
            LDW(R16);ADDI(15);BLE('.sample_volume');SUBI(16)
            label('.sample_store');STW(R16);STXW(R8,16)
            label('.sample_volume')
            # Envelope gain is supplied later by pt_output, including
            # its noise share. Keep the slide above for the next fixed row.
            LD(R19);BEQ('.fixed_level');MOVQB(63,R16);BRA('.simple_gate')
            label('.fixed_level')
            LDW(R16);BNE('.sample_clamp')
            LD(R17+1);ANDI(15);BRA('.sample_table')
            label('.sample_clamp')
            LD(R17+1);ANDI(15);ADDW(R16);ADDWI(v('clamp_gain')+15);PEEK()
            label('.sample_table');ADDW(R13+1);ANDI(255);ADDWI('volume_table');PEEKA(R16)
            label('.simple_gate');LD(R17);ANDI(62);_BNE('.sample_delta')
            LDSB(R17+1);_BGE('.simple_noise')
            ANDI(16);_BNE('.gate')
            LD(R16);ST(R19+1);LDW(R19);STXW(R8,34)
            LD(R19);LSLW(2);ORI(16);ST(R19);LDW(R19);STXW(R8,36)
            LDW(R14);STXW(R8,12);LDW(R14);SUBW(R21);BNE('.simple_end')
            LDSB(R17);BLT('.simple_end')
            LD(R17+1);ANDI(64);BNE('.simple_end')
            LDW(R8);ADDI(30);POKEQ(253)
            label('.simple_end');POP();RET()
            label('.simple_noise')
            # Tone + noise: mirror the full level, then attenuate only
            # the audio carrier. Pure N still uses the shared mixer.
            tryhop(120);LDWI('noise_base');PEEK();ANDI(31);STW(R20)
            LD(R17+1);ANDI(16);_BNE('.absolute_noise')
            LDWI('noise_period');DOKEA(R20)
            LD(R16);ST(R19+1);LD(R19);BEQ('.fixed_tn')
            MOVIW('env_noise',R20);PEEKV(R20);ADDI(1);POKE(R20)
            LDW(R19);ADDI(147);STXW(R8,36);_BRA('.emit_gain')
            label('.fixed_tn')
            MOVIW('noise_gain',R20);PEEKV(R20);ADDW(R16);POKE(R20)
            LDW(R19);ADDI(144);STXW(R8,36);_BRA('.half_noise')

            # Reuse the signed delta mixer. Invalidate the marker before
            # carrying a nonzero noise or envelope offset to the next line.
            label('.sample_delta')
            LD(R17+1);ANDI(32);BEQ('.sample_transient')
            LDW(R8);ADDI(30);POKEQ(0)
            LD(R17);ANDI(62);_BRA('.offset_delta')
            label('.sample_transient')
            LD(R17);ANDI(62);_SHRIU(1);XORI(16);SUBI(16);STW(R15)
            LDSB(R17+1);_BLT('.env_add');_BRA('.period')

        if fast_sample and 'pt_hits' in args.opts:
            # Four-byte lines have no pitch delta, no envelope and no
            # noise offset. The last line fades and then returns to 3.
            tryhop(180);label('.hit')
            LDW(R10);BEQ('.hit_plain')
            LD(R14+1);ADDI(1);STW(R20)
            LDW(R10);ADDI(1);PEEK();SUBW(R20);_BLT('.generic')
            BEQ('.hit_loop');LD(R20);ST(R14+1);BRA('.hit_orn')
            label('.hit_loop');LDW(R10);PEEKA(R14+1)
            label('.hit_orn')
            LDW(R20);ADDI(1);ADDW(R10);PEEK();XORI(128);SUBI(128);STW(R21)
            LD(R13);ADDW(R21);BGE('.hit_low');LDI(0)
            label('.hit_low');SUBI(95);BLE('.hit_high');LDI(0)
            label('.hit_high');ADDI(95);BRA('.hit_pitch')
            label('.hit_plain');MOVQB(0,R14+1);LD(R13)
            label('.hit_pitch')
            LSLW();STW(R20);LDWI('periods');DEEK();ADDW(R20);DEEK();STXW(R8,32)
            LD(R14);LSLW(2);ADDI(3);ADDW(R9);PEEKA(R17+1)
            INC(R14);LD(R14);XORI(11);BNE('.hit_volume')
            MOVQB(3,R14);LDW(R16);ADDI(15);BLE('.hit_volume')
            SUBI(16);STW(R16);STXW(R8,16)
            label('.hit_volume')
            LD(R17+1);ANDI(15);ADDW(R16);ADDWI(v('clamp_gain')+15);PEEK()
            ADDW(R13+1);ANDI(255);ADDWI('volume_table');PEEKA(R16)
            MOVQW(0,R19);LDSB(R17+1);_BGE('.simple_noise')
            LD(R16);ST(R19+1);LDW(R19);STXW(R8,34);ADDI(16);STXW(R8,36)
            LDW(R14);STXW(R8,12);POP();RET()

    def harmonic_lookup():
        # R8/R9 = raw period and shape. Keep both intact on a miss.
        label('pt_harmonic');PUSH()
        LDWI('classic');PEEK();_BNE('.hk_miss')
        LDWI('high');PEEK();XORI(2);_BNE('.hk_miss')
        for i,reg in enumerate((R11,R12,R13)):
            next_lane = '.hk_tag'+str(i)
            LDWI(v('voices')+34+i*38);PEEK();STW(reg);_BEQ(next_lane)
            XORI(1);_BEQ('.hk_tone'+str(i))
            LD(reg);XORI(2);_BNE('.hk_miss');MOVQW(1,reg);_BRA(next_lane)
            label('.hk_tone'+str(i))
            LDWI(v('voices')+32+i*38);DEEKA(reg)
            LDW(reg);SUBI(2);_BLT('.hk_miss')
            label(next_lane)
        LDW(R11);ADDW(R12);ADDW(R13);ADDW(R8);ANDI(63);LSLW()
        LDXW(vAC,'harm_index');_BEQ('.hk_miss');ADDWI('harm_states');STW(R14)
        LDWI('song_index');PEEK();LSLW(4);ORW(R9);ST(R10+1);LD(R8);ST(R10)
        tryhop(76);label('.hk_probe')
        DEEKV(R14);BEQ('.hk_miss');SUBW(R10);BNE('.hk_next')
        for j,reg in enumerate((R11,R12,R13)):
            LDXW(R14,2+2*j);SUBW(reg);BNE('.hk_next')
        _BRA('.hk_match')
        label('.hk_next');ADDSV(14,R14);BRA('.hk_probe')
        label('.hk_miss');LDI(0);POP();RET()
        label('.hk_match')
        LD(R9);XORI(14);_BNE('.hk_one_ramp')
        LDW(R8);LSLW();STW(R8)
        label('.hk_one_ramp');LDWI('buzz_period');DOKEA(R8)
        LDXW(R14,8);STW(R15)
        LDWI('retrigger');PEEK();_BEQ('.hk_keep')
        LDWI('restart_lane');POKEA(R15);LDWI('retrigger');POKEQ(0)
        label('.hk_keep')
        LDXW(R14,12);STW(R16)
        if harmonic_pair:
            LD(R15+1);_BEQ('.hk_primary')
            LDWI('pair_lanes');DOKEA(R15)
            LD(R16+1);LSLW();LDXW(vAC,'harm_waves');STW(R17)
            LDWI('pair_dirty');PEEK();XORI(128);_BNE('.hk_upper')
            LDWI('harm_resident');DEEK();SUBW(R17);_BEQ('.hk_primary')
            label('.hk_upper')
            LDWI('pair_dirty');POKEQ(128);LDWI('harm_resident');DOKEA(R17)
            LDWI('ac_load');DOKEA(R17)
            label('.hk_primary')
        LD(R16);LSLW();LDXW(vAC,'harm_waves');STW(R17)
        LDWI('loaded');PEEK();XORI(224);_BNE('.hk_fill')
        LDWI('wt_curve');DEEK();SUBW(R17);_BEQ('.hk_key')
        label('.hk_fill')
        LDWI('loaded');POKEQ(224);LDWI('pair_signature');DOKEQ(0)
        LDWI('wt_curve');DOKEA(R17);LDWI('gate_load');DOKEA(R17)
        LDWI('wt_mask');POKEQ(0);LDWI('wt_stride');POKEQ(1);LDWI('edge');POKEQ(0)
        label('.hk_key')
        LDWI('last_p');DOKEQ(0);LDWI('slow_live');POKEQ(0)
        LDWI('buzz_word');DOKEI(0x0140)
        LDXW(R14,10);tryhop(2);POP();RET()

    def output():
        # R8 = shared Buzz key. Resolve only after all three envelope adds.
        label('pt_output');PUSH()
        if ac_gates:
            # A keeps its moving gate. Only borrow slot 3 for C when the
            # first voice plays exactly one rising ramp at the AY rate.
            LDWI(v('voices')+110);PEEK();XORI(1);_BNE('.ac_done')
            LDWI(v('voices')+34);PEEK();_BEQ('.ac_done')
            LDWI(v('voices')+72);PEEK();_BNE('.ac_done')
            LDWI('pair_lanes');DEEK();_BNE('.ac_done')
            LDWI('shape');PEEK();XORI(12);_BNE('.ac_done')
            LDWI('high');PEEK();XORI(2);_BNE('.ac_done')
            LDWI('classic');PEEK();_BNE('.ac_done')
            LDWI('buzz_period');DEEKA(R9);LDW(R9);SUBI(3);_BLT('.ac_done')
            SUBI(170);_BGT('.ac_done')
            LDW(R9);LSLW();LDXW(vAC,'buzz_keys');SUBW(R8);_BNE('.ac_done')
            LDWI(v('voices')+108);DEEKA(R10)
            LDW(R10);SUBI(64);_BLT('.ac_done');LD(R10+1);SUBI(8);_BGE('.ac_done')
            LDWI(v('voices')+34);PEEK();XORI(2);_BEQ('.ac_ratio')
            LDWI('wt_mask');PEEK();XORI(16);_BNE('.ac_done')
            LDWI('wt_stride');PEEK();XORI(1);_BNE('.ac_done')
            LDWI(v('voices')+32);DEEK();SUBW(R10);ADDI(2);_BLT('.ac_ratio')
            SUBI(4);_BLE('.ac_done')
            label('.ac_ratio')
            # n = round(16*E/Tc). Use two envelope cycles for n=3/2.
            LDW(R9);LSLW(4);STW(R11)
            LDW(R10);_SHRIU(1);ADDW(R11);STW(R13)
            LDW(R10);RDIVU(R13);_BEQ('.ac_done');STW(R14);SUBI(8);_BGT('.ac_done')
            LDW(R9);_SHRIU(1);STW(R12)
            LDW(R14);MULW(R10);SUBW(R11);ADDW(R12);_BLT('.ac_half')
            SUBW(R12);SUBW(R12);_BLE('.ac_table')
            label('.ac_half')
            LDW(R10);LSLW();ADDW(R10);SUBW(R11);SUBW(R11);ADDW(R12);_BLT('.ac_done')
            SUBW(R12);SUBW(R12);_BGT('.ac_done');MOVQW(0,R14)
            label('.ac_table')
            LDW(R14);LSLW();LDXW(vAC,'ac_gates');_BEQ('.ac_done');STW(R15)
            LDWI('buzz_word');DEEK();ADDWI(-0x140);_BEQ('.ac_pair')
            ADDWI(-0x200);_BNE('.ac_done')
            # Move a pure A ramp to slot 1, leaving its oscillator intact.
            LDWI('buzz_word');DOKEI(0x140)
            LDWI('loaded');PEEK();XORI(34);_BEQ('.ac_pair')
            CALLI('pt_ac_save')
            LDWI('loaded');POKEQ(34);LDWI('last_p');DOKEQ(0)
            LDWI('edge');POKEQ(0);LDWI('wt_mask');POKEQ(0);LDWI('wt_stride');POKEQ(1)
            MOVIW('ay_saw',R16);LDWI('wt_curve');DOKEA(R16);LDWI('gate_load');DOKEA(R16)
            label('.ac_pair')
            LDWI('pair_lanes');DOKEI(0x0301)
            LDWI('pair_dirty');PEEK();SUBI(64);SUBW(R14);_BEQ('.ac_done')
            LDWI('pair_signature');DOKEQ(0);LDWI('ac_load');DOKEA(R15)
            LDW(R14);ADDI(64);ST(R14);LDWI('pair_dirty');POKEA(R14)
            label('.ac_done')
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
        # Skip the envelope add when no noise lane uses it. Keep the
        # clamped result in R20 through the three voice conversions.
        LDWI('env_noise');PEEK();_BEQ('.no_env_noise');MULW(R14)
        STW(R14);LDWI('noise_gain');PEEK();ADDW(R14);_BRA('.sum_gain')
        label('.no_env_noise')
        LDWI('noise_gain');PEEK()
        # T AND N has a half-amplitude noise component. Use a
        # soft knee just above AY level 13 (39 GT steps).
        # Beyond that knee each extra 8 DAC steps adds one GT step.
        label('.sum_gain')
        # Pure noise is a subset of noise_gain, so a zero sum is final.
        STW(R20);_BEQ('.voices')
        if not small_keys:
            # T+N and E+N without a pure-N contribution. The default
            # gain, knee and both roundings fit one indexed read.
            LDWI('pure_n');PEEK();_BNE('.mix_slow')
            LDWI('mix_gain');PEEK();XORI(5);_BNE('.mix_slow')
            LDW(R20);ADDWI('noise_125');PEEKA(R20);_BRA('.voices')
            label('.mix_slow');LDW(R20)
        SUBI(40);_BLE('.noise_ready')
        _SHRIU(2);ADDI(40);STW(R20)
        label('.noise_ready')
        LDW(R20);ADDI(1);_SHRIU(1);STW(R20)
        # Only the fixed N-only contribution bypasses the tone gate.
        # Leave headroom for shared hits and preserve 49 at full scale.
        LDWI('pure_n');PEEK();_BEQ('.direct')
        _SHRIU(1);STW(R14);SUBI(27);_BLE('.add_pure')
        MOVQW(27,R14)
        label('.add_pure')
        LDW(R14);ADDW(R20);STW(R20);SUBI(63);_BLE('.direct')
        MOVQW(63,R20)
        label('.direct')
        # Apply gain after the AY noise mix, before allocating OSC4.
        LDWI('mix_gain');PEEK();XORI(4);_BEQ('.voices')
        XORI(4);MULW(R20);ADDI(2);_SHRIU(2);STW(R20)
        SUBI(63);_BLE('.voices');MOVQW(63,R20)
        label('.voices')
        if not small_keys:
            # R23 accumulates actual wave requests, including drum squares.
            # R22 is zero when AY owns both wave slots.
            MOVQW(8,R23);MOVQW(0,R22)
            # pair_dirty describes the old table, pair_lanes the new
            # packet. Release the upper slot before choosing any shapes.
            # Kind 4 keeps the old data invalid until a real owner writes.
            LDWI('pair_dirty');PEEK();_BEQ('.shape_request')
            LDWI('pair_lanes');DEEK();_BNE('.keys_ready')
            LDWI('native_mode');PEEK();_BNE('.release_pair')
            LDWI('sid');PEEK();_BEQ('.keys_ready')
            label('.release_pair')
            LDWI('pair_signature');DOKEI(0);LDWI('pair_dirty');POKEQ(0)
            LDWI('slot3_kind');POKEQ(4)
            label('.shape_request')
            LDWI('native_mode');PEEK();_BEQ('.keys_ready');ST(R23+1)
            LDWI('classic');PEEK();_BNE('.dry_output')
            # One-shot envelopes can still require the original AY ramp.
            LDW(R8);_BEQ('.tone_ready')
            LDWI('shape');PEEK();SUBI(8);_BLT('.dry_output')
            label('.tone_ready');LD(R23+1);ST(R22+1);MOVQW(0,R23)
            LDWI('sid_gain');PEEKA(R22)
            LD(R22+1);XORI(1);_BNE('.keys_ready')
            LDWI('slot3_kind');PEEK();XORI(3);_BNE('.keys_ready')
            MOVQB(129,R22+1)
            _BRA('.keys_ready')
            label('.dry_output');MOVQB(0,R23+1)
            label('.keys_ready')
        LDWI('noise_period');PEEKA(R18);LDWI('shape');PEEKA(R18+1)
        LDWI(v('preview')+2);DOKEA(R18);ADDI(2);STW(R18)
        MOVIW('voices',R9);MOVIW('packet',R10);MOVQW(3,R11);MOVQW(0,R12)
        MOVQW(0,R21)
        tryhop(144);label('.channel')
        LDXW(R9,32);STW(R15);DOKE(R18)
        LDXW(R9,34);STW(R13)
        LD(R13);_BNE('.enveloped')
        LDXW(R9,36)
        if not small_keys: ST(R19)
        STXW(R18,2);ADDSV(4,R18)
        label('.square_gain')
        # Compensate the 3.82 kHz clamp for both kinds of square.
        # Use the original period, not the clamped key. Round upward so
        # quiet slides survive. Noise and the AY display level stay intact.
        LDW(R15);SUBI(40);_BLT('.high_square')
        label('.pulse')
        if not small_keys:
            # Ordinary tones go straight into the final packet. P=67
            # gives keyH=54; P=68 gives 53. Preserve hi-hats and T+N.
            LD(R22+1);_BNE('.mixed_pulse')
            label('.pwm_pulse')
        # Gain is 0..63. XOR with the seven-bit mask computes
        # wavA = 127 - gain. Slot 2 is the square carrier.
        LD(R13+1);XORI(127);ADDWI(512);DOKE(R10)
        LD(R13+1);_BEQ('.key')
        label('.divisor')
        LD(R15+1);SUBI(1 if small_keys else 2);_BGE('.long_key')
        LDW(R15);LSLW();LDXW(vAC,'tone_keys')
        label('.key')
        STXW(R10,2);ADDSV(4,R10);ADDSV(38,R9)
        DBNE(R11,'.channel');_BRA('.fourth')
        if not small_keys:
            tryhop(169);label('.mixed_pulse')
            LD(R19);XORI(16);BNE('.normal_pulse')
            LDW(R15);SUBI(68);BLT('.normal_pulse')
            LD(R13+1);BEQ('.normal_pulse')
            LD(R11);LSLW();LDXW(vAC,v('native_keys')-2);BEQ('.normal_pulse');STW(R14)
            LD(R14);XORI(4);BEQ('.pwm_request')
            LD(R22);XORI(6);BNE('.custom_gain')
            # Positive input cannot round to zero at the default gain.
            LDW(R14);ORW(R23);STW(R23)
            LD(R13+1);XORI(127);ADDWI(v('sid_150')-64);PEEKA(R16)
            BRA('.wav_select')
            label('.pwm_request')
            LD(R23);ORI(4);ST(R23);_BRA('.pwm_pulse')
            label('.custom_gain')
            LD(R22);STW(R16);LD(R13+1);MULW(R16);ADDI(2);_SHRIU(2);SUBI(63);BLE('.cap');LDI(0)
            label('.cap');ADDI(63);XORI(127)
            ST(R16);XORI(127);BEQ('.pwm_pulse_zero')
            LDW(R14);ORW(R23);STW(R23)
            label('.wav_select')
            # Logical selectors until pt_direct assigns physical slots.
            LDSB(R22+1);BGE('.logical')
            LDI(3);BRA('.store_slot')
            label('.logical');LD(R14);LSLW();SUBI(1)
            label('.store_slot');ST(R16+1)
            LDW(R16);DOKE(R10);_BRA('.divisor')
            label('.pwm_pulse_zero');LDWI(0x027f);DOKE(R10);_BRA('.divisor')
            label('.normal_pulse')
            LD(R13+1);_BEQ('.pwm_pulse')
            LD(R23);ORI(8);ST(R23)
            _BRA('.pwm_pulse')
        label('.high_square')
        LD(R13+1);_BEQ('.pulse');STW(R14)
        LDW(R15);LSLW();ADDW(R15);ADDI(8);MULW(R14);ADDI(127);_SHRIU(7);ST(R13+1)
        # Above 7.8 kHz, let noise carry the hit. Keep a quarter
        # of the surrogate pulse, without touching pure tone slides.
        LDW(R15);SUBI(15);_BGE('.hat')
        LDXW(R9,36);ANDI(128);_BEQ('.hat')
        LD(R13+1);ADDI(3);_SHRIU(2);ST(R13+1)
        label('.hat')
        # Only the existing high-square compensation band (P < 40).
        LDWI(v('mix_gain')+1);PEEK();XORI(4);_BEQ('.pulse')
        XORI(4);STW(R14);LD(R13+1);MULW(R14);ADDI(2);_SHRIU(2)
        SUBI(63);_BLE('.hat_ok');LDI(0)
        label('.hat_ok');ADDI(63);ST(R13+1);_BRA('.pulse')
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
        ADDI(3);_BNE('.fast_normal')
        LD(R11);SUBI(3);_BEQ('.normal_first')
        MOVQB(9,R13+1);_BRA('.square_gain')
        label('.fast_normal')
        LD(R13);SUBI(1);_BNE('.carrier')
        LDW(R15);SUBI(29);_BLT('.carrier')
        # A negative key carries the minimum saw's square divisor.
        LDW(R8);_BLT('.carrier')
        LDWI('buzz_word');ADDI(1);PEEK();XORI(1);_BNE('.fast_square')
        LDWI('wt_stride');PEEK();SUBI(5);_BGE('.carrier')
        label('.fast_square')
        MOVQB(38,R13+1);_BRA('.pulse')
        label('.carrier')
        LDWI('pair_lanes');DEEK();_BEQ('.ordinary')
        STW(R16);LDI(4);SUBW(R11);XORW(R16);ANDI(255);_BEQ('.pair_lower')
        LDWI('buzz_word');ADDI(1);PEEK();XORI(2);ST(R16+1);MOVQB(64,R16)
        LDW(R16);DOKE(R10)
        if ac_gates:
            LDWI('pair_dirty');PEEK();XORI(64);_BNE('.normal_pair_key')
            LDWI('buzz_period');DEEK();LSLW(2);LDXW(vAC,'buzz_keys');_BRA('.key')
            label('.normal_pair_key')
        LDW(R8);_BRA('.key')
        label('.pair_lower')
        LDWI('buzz_word');DEEK();DOKE(R10);LDW(R8);_BRA('.key')
        label('.ordinary')
        if harmonic:
            # The table already contains the gated envelope. Keep OSC4
            # available for noise instead of splitting the two signals.
            LDWI('loaded');PEEK();XORI(224);_BNE('.standard_wave')
            LDWI('buzz_word');DEEK();ADDWI(-0x140);_BEQ('.normal_first')
            label('.standard_wave')
        LD(R13);SUBI(3);_BGE('.duet_tone')
        LDW(R12);_BNE('.used')
        # A single short square may sweep far above the 3..8 gated
        # table range. Keep that square audible alongside a free ramp.
        LD(R15+1);_BEQ('.short_sweep')
        # When a triangle glides away from 3:1, retain both pitches
        # until 5:1. Only borrow a silent fourth voice for a free WT.
        LDWI('wt_mask');PEEK();_BNE('.normal_first')
        LD(R13);XORI(1);_BNE('.normal_first')
        LDW(R20);_BNE('.normal_first')
        LDWI('classic');PEEK();_BNE('.normal_first')
        LDWI('shape');PEEK();ANDI(11);XORI(10);_BNE('.normal_first')
        LDW(R15);ADDWI(-1024);_BGE('.normal_first')
        LDW(R15);LSLW();ADDW(R15);STW(R16)
        LDWI('buzz_period');DEEK();LSLW(4);SUBW(R16);_BLT('.normal_first')
        SUBW(R15);SUBW(R15);_BGT('.normal_first')
        _BRA('.single_user')
        label('.short_sweep')
        LD(R13);XORI(1);_BNE('.normal_first')
        LD(R15);SUBI(14);_BLT('.normal_first')
        LDWI('classic');PEEK();_BNE('.normal_first')
        # A plain ramp uses slot 3 and a triangle uses slot 1.
        # A negative key already encodes the 3..8 carrier divisor.
        LDW(R8);_BLT('.normal_first')
        LDWI('buzz_word');PEEK();XORI(64);_BNE('.normal_first')
        LDW(R15);LSLW(4);ADDW(R15);STW(R16)
        LDWI('buzz_period');DEEK();LSLW(5);SUBW(R16);_BLE('.normal_first')
        label('.single_user')
        # Another envelope user can carry the ramp. Do not duplicate
        # it on channel four or interfere with the common reset.
        LD(R11);SUBI(1);_BEQ('.solo_sweep')
        LDWI(v('voices')+110);PEEK();_BNE('.normal_first')
        LD(R11);SUBI(2);_BEQ('.solo_sweep')
        LDWI(v('voices')+72);PEEK();_BNE('.normal_first')
        _BRA('.solo_sweep')
        label('.duet_tone')
        LDW(R9);ADDI(34);POKEQ(1)
        LD(R13);XORI(3);_BEQ('.sfx_gain')
        MOVW(R9,R12)
        label('.solo_sweep')
        # R20 holds a noise level (0..63). Only use channel four when
        # silent. The smallest nonzero buzz key (divisor 346) is 84.
        LDW(R20);_BNE('.sfx_gain')
        MOVW(R8,R20)
        LDWI('restart_lane');PEEK();_BEQ('.sfx_gain')
        LDWI('restart_lane');POKEQ(4)
        label('.sfx_gain')
        MOVQB(20,R13+1);LD(R19);ANDI(128);_BEQ('.square_gain')
        MOVQB(10,R13+1);_BRA('.square_gain')
        label('.normal_first')
        MOVW(R9,R12);LDI(4);SUBW(R11);ST(R21+1);_BRA('.emit_shared')
        label('.used')
        # In unison retain the common waveform. For unrelated pitches
        # preserve the second square at averaged gain instead of muting it.
        LD(R13);XORI(1);_BNE('.shared_key')
        LDXW(R12,32);SUBW(R15);ADDI(2);SUBI(5);_BGE('.independent')
        ADDI(5);_BLT('.independent')
        label('.shared_key')
        # Remaining lanes are B (2) or C (1). Align the shared wave
        # after the R13 reset, never during the preceding packet.
        LD(R21);ADDW(R11);ST(R21)
        label('.emit_shared')
        LDWI('buzz_word');DEEK();DOKE(R10);LDW(R8);_BGE('.key')
        ADDWI(-32768);STW(R15);_BRA('.divisor')
        label('.independent')
        MOVQB(24,R13+1);_BRA('.pulse')
        label('.slow')
        # With no audible tone carrier the envelope itself drives the
        # DAC. Period zero is ultrasonic, not a sustained 3.82 kHz hat.
        LD(R13);XORI(1);_BNE('.slow_free')
        LDW(R15);_BNE('.slow_am')
        label('.slow_free')
        LDWI('classic');PEEK();_BNE('.slow_fallback')
        # A noise-only DAC is already mixed into OSC4.
        LD(R19);ANDI(128);_BNE('.slow_quiet')
        LDWI('shape');PEEK();STW(R14);ANDI(9);XORI(8);_BEQ('.slow_period')
        # A falling one-shot (0..3 or 9) must stop at the floor.
        # Do not wrap a stopped counter into another attack.
        LD(R14);XORI(9);_BEQ('.decay_once')
        LD(R14);SUBI(4);_BGE('.slow_quiet')
        label('.decay_once')
        LDWI('slow_sample');PEEK();_BEQ('.slow_quiet')
        MOVQW(8,R14)
        label('.slow_period')
        LDWI('preview');DEEK();STW(R16);SUBI(173);_BLE('.slow_quiet')
        LDW(R12);_BNE('.slow_mirror')
        # Above the WT table limit the phase increment fits in seven
        # bits. Round 29055/p (half this for a two-slope triangle).
        LD(R14);ANDI(2);_BNE('.slow_tri')
        LDW(R16);ADDWI(-346);_BLE('.slow_quiet')
        MOVIW(29055,R17);MOVIW('ay_saw',R15);MOVQW(34,R12)
        LD(R14);XORI(8);_BEQ('.slow_down')
        MOVIW(0x0140,R14);_BRA('.slow_curve')
        label('.slow_down');MOVIW(0xfd40,R14);_BRA('.slow_curve')
        label('.slow_tri')
        MOVIW(14528,R17);MOVIW('ay_triangle',R15);MOVQW(50,R12)
        LD(R14);XORI(10);_BNE('.slow_up')
        MOVIW('ay_down',R15);MOVQW(98,R12)
        label('.slow_up');MOVIW(0x0140,R14)
        # Free-wave cache IDs match tune_buzz: 2 + 32 + direction.
        # In particular 66 is the gated down-triangle, 98 is free.
        label('.slow_curve')
        LDWI('buzz_word');DOKEA(R14)
        LDWI('last_p');DOKEQ(0)
        LDWI('loaded');PEEK();SUBW(R12);_BEQ('.slow_resident')
        LDWI('loaded');POKEA(R12);LDWI('edge');POKEQ(0)
        LDWI('wt_mask');POKEQ(0);LDWI('wt_stride');POKEQ(1)
        LDWI('wt_curve');DOKEA(R15);LDWI('gate_load');DOKEA(R15)
        label('.slow_resident')
        LDW(R16);_SHRIU(1);ADDW(R17);STW(R17)
        LDW(R16);RDIVU(R17);STW(R12)
        LDI(4);SUBW(R11);ST(R21+1)
        LDWI('retrigger');PEEK();_BEQ('.slow_write')
        LDWI('restart_lane');POKEA(R21+1);LDWI('retrigger');POKEQ(0)
        _BRA('.slow_write')
        label('.slow_mirror')
        LD(R21);ADDW(R11);ST(R21)
        label('.slow_write')
        LDWI('buzz_word');DEEK();STW(R14)
        LD(R13);XORI(1);_BNE('.slow_emit')
        # The ultrasonic carrier averages half-on. wavA clips the
        # exponential ramp, so use the same level as the OSC4 ramp.
        MOVQB(90,R14)
        label('.slow_emit');LDW(R14);DOKE(R10);LDW(R12);_BRA('.key')
        label('.slow_quiet')
        MOVQB(0,R13+1);_BRA('.pulse')
        label('.slow_fallback')
        LD(R13);XORI(1);_BNE('.pulse')
        label('.slow_am')
        if 'pt_phase' in args.opts:
            # T+E: AY tone keeps counting through an envelope minimum.
            # A zero gain silences the DAC without freezing the oscillator.
            LDWI('slow_gain');PEEK();XORI(127);ADDWI(512);DOKE(R10)
            _BRA('.divisor')
        else:
            LDWI('slow_gain');PEEKA(R13+1);_BRA('.pulse')
        label('.long_key')
        if small_keys:
            SUBI(1);_BGE('.wide_bucket')
            LDW(R15);_SHRIU(4);ANDI(254);SUBI(16);_BRA('.bucket')
            label('.wide_bucket')
            # Quantize exactly as step_lo. Reduce the numerator modulo
            # 65536 by subtracting the bucket's guaranteed lower bound.
            SUBI(2);_BLT('.fine_key')
            LD(R15);ANDI(252);ORI(2);ST(R15)
            label('.fine_key')
            LDW(R15);_SHRIU(5);ANDI(254)
            label('.bucket');LDXW(vAC,'step_base');STW(R16)
            MULW(R15);STW(R17)
            LDW(R15);_SHRIU(1);ADDWI(6134);SUBW(R17);STW(R17)
            LDW(R15);RDIVU(R17);ADDW(R16);STW(R17)
            LD(R17+1);LSLW();ST(R17+1);LD(R17);ANDI(128);_BEQ('.small_key')
            INC(R17+1);LD(R17);ANDI(127);ST(R17)
            label('.small_key');LDW(R17);_BRA('.key')
        elif 'pt_wide_key' in args.opts:
            # The input at .long_key is the high period byte minus two.
            SUBI(2);_BLT('.packed_exact')
            LDW(R15);_SHRIU(2);LSLW();LDXW(vAC,v('packed_tail')+512);_BRA('.key')
            label('.packed_exact')
            LDW(R15);LSLW();LDXW(vAC,v('packed_tail')-1024);_BRA('.key')
        else:
            # Linear steps above 511 fit in 10 bits. Recover the two high
            # bits from the period, then repack into the GT 7+8 format.
            SUBI(2);_BLT('.exact')
            SUBI(8);_BGE('.deep')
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
            label('.deep')
            # For q=period>>2 in 768..1023 the original quantized key
            # equals 111 + (232332-221*q)/(2*q+1). The numerator fits
            # a word after modular subtraction. Save 256 bytes of LUT.
            LDW(R15);_SHRIU(2);STW(R16)
            LDI(221);MULW(R16);STW(R17);LDWI(35724);SUBW(R17);STW(R17)
            LDW(R16);LSLW();ADDI(1);RDIVU(R17);ADDI(111)
            SUBI(128);_BLT('.low_key');ADDI(128)
            label('.low_key');ADDI(128);_BRA('.key')
        label('.fourth')
        # R12 holds the free-running slow oscillator only on the AM path.
        LDW(R8);_BNE('.have_key');MOVW(R12,R8)
        label('.have_key')
        # Vary the noise read order without touching the table. Bits 0..1
        # of wavX stay zero so the oscillator always reads slot 0.
        LDW(R20);SUBI(64);_BLT('.noise_packet')
        LDWI('buzz_word');DEEK();ADDI(26);DOKE(R10);LDW(R20);_BRA('.silent')
        label('.noise_packet')
        # Only the low six bits of frameCount - epoch reach wavX.
        # First decode can cross VSYNC. Pin the first permutation, then
        # let frameCount advance it normally, including across wrap.
        LDWI('noise_epoch');DEEKA(R14);LD(R14+1);_BEQ('.noise_clock')
        LD('frameCount');SUBI(17);ANDI(255);STW(R14);LDWI('noise_epoch');DOKEA(R14)
        LDI(17);_BRA('.noise_index')
        label('.noise_clock');LD('frameCount');SUBW(R14)
        label('.noise_index');LSLW(2);ST(R14+1)
        LDI(127);SUBW(R20);ST(R14);LDW(R14);DOKE(R10)
        LDW(R20);_BEQ('.silent')
        LDWI('noise_period');DEEK();LSLW();LDXW(vAC,'noise_keys')
        label('.silent')
        STXW(R10,2)
        LDWI('mirror_lanes');DOKEA(R21)
        if not small_keys:
            LD(R22+1);_BEQ('.no_shapes')
            LDWI('native_flags');DOKEA(R23)
            LDWI('extra_kind');DEEK();_BEQ('.no_extra')
            # A gated-off PWM voice needs no table changes. Keep the
            # saw in slot 2 across rests instead of rebuilding slot 3
            # twice. Any square, TRI or borrowed noise takes the allocator.
            SUBI(1);_BNE('.allocate')
            LD(R23);XORI(6);_BEQ('.keep_saw')
            if 'pt_phase' not in args.opts:
                XORI(4);_BNE('.allocate')
                LD(R22+1);ANDI(4);_BEQ('.allocate')
            else:
                _BRA('.allocate')
            label('.keep_saw')
            for i in range(3):
                LD(R23+1);ANDI(1<<i);_BEQ('.steady_saw'+str(i))
                LDWI(v('packet')+1+4*i);POKEQ(2)
                label('.steady_saw'+str(i))
            _BRA('.assigned')
            label('.no_extra')
            # No slot changes for the steady SAW, or PWM alone.
            LDSB(R22+1);_BLT('.assigned')
            label('.check_saw')
            LD(R23);ANDI(3);_BEQ('.assigned');XORI(2);_BNE('.allocate')
            LD(R23);ANDI(4);_BNE('.mixed_saw')
            LDWI('slot3_kind');PEEK();XORI(1);_BEQ('.assigned');_BRA('.allocate')
            label('.mixed_saw')
            # A percussion square borrowed slot 2 on the last tick. If
            # slot 1 still holds the ramp, reuse it until AY needs it.
            # Never infer ownership from a silent envelope alone.
            LDW(R8);_BNE('.allocate')
            LDWI('rom_tri');PEEK();XORI(3);_BNE('.allocate')
            LDWI('gate_load');DEEK();_BNE('.allocate')
            for i in range(3):
                LDWI(v('voices')+34+i*38);PEEK();_BNE('.allocate')
            for i in range(3):
                LD(R23+1);ANDI(1<<i);_BEQ('.steady_ramp'+str(i))
                LDWI(v('packet')+1+4*i);POKEQ(1)
                label('.steady_ramp'+str(i))
            _BRA('.assigned')
            label('.no_shapes')
            LDWI('extra_kind');DEEK();_BNE('.dry_alloc')
            LDWI('native_flags');DEEK();_BEQ('.no_icons')
            label('.dry_alloc');LDWI('native_flags');DOKEQ(0);_BRA('.allocate')
            label('.no_icons');LDW(R8);_BEQ('.assigned')
            LDWI('slot3_kind');PEEK();_BEQ('.assigned')
            LDWI(v('buzz_word')+1);PEEK();ANDI(3);XORI(3);_BNE('.assigned')
            label('.allocate');CALLI('pt_direct')
            label('.assigned')
        # Fill a free slot before waiting for the deadline.
        LDWI('pair_dirty');PEEK();_BEQ('.load')
        LDWI('pair_lanes');DEEK();_BNE('.load')
        LDWI('pair_signature');DOKEI(0)
        LDW(R8);_BEQ('.load')
        LDWI('buzz_word');ADDI(1);PEEK();ANDI(3);XORI(3);_BNE('.load')
        LDWI('pair_dirty');POKEQ(0);MOVIW('ay_saw',R10);MOVIW(0x703,R11)
        CALLI('pt_copywave')
        label('.load')
        if upper_slot:
            # A spare upper slot can be filled ahead of the deadline.
            LDWI('ac_load');DEEKA(R10);LDW(R10);_BEQ('.main_load')
            for lane in range(4):
                LDWI(0x1fb + 256*lane);PEEK();ANDI(3);XORI(3);_BEQ('.main_load')
            LDWI('ac_load');DOKEQ(0);MOVIW(0x703,R11);CALLI('pt_copywave')
            label('.main_load')
        LDWI('gate_load');DEEKA(R10);LDW(R10);_BEQ('.out')
        if not small_keys:
            LDWI('rom_tri');POKEQ(0)
        # A companion triangle on oscillator four may still read slot 1.
        for lane in range(4):
            LDWI(0x1fb + 256*lane);PEEK();ANDI(3);XORI(1);_BEQ('.out')
        CALLI('pt_burst')
        label('.out');tryhop(2);POP();RET()

    def unpack():
        # R8 = PSG payload, R9 = mask, R10 = retained AY registers.
        # No word reads across page ends. The linker drops this routine
        # from tracker-only builds. R13 writes are handled by the caller.
        nohop();label('pt_unpack')
        for i in range(14):
            tag = '.skip_reg'+str(i)
            LD(R9+i//8);ANDI(1<<(i&7));BEQ(tag)
            PEEKV(R8);POKE(R10);INCV(R8)
            label(tag)
            if i < 13: INCV(R10)
        LDW(R8);RET()

    def wait_tick():
        # R8 = deadline frame mod 256, R9 = twice the line within that frame.
        # Default 128K7 raster: blanking $b3,$b5,...,$01 then 0,2,...,$ee.
        nohop()
        label('pt_wait')
        # When the previous packet still reads slot 1, start its
        # replacement slightly before the boundary. Include the
        # frame wrap for deadlines near the top of the display.
        if upper_slot:
            LDWI('ac_load');DEEK();BNE('.early_slot')
        LDWI('gate_load');DEEK();BEQ('.poll')
        if upper_slot:
            label('.early_slot')
        LD(0x0b);XORI(246);BEQ('.a_only')
        LDW(R9);SUBI(168);BRA('.early')
        label('.a_only');LDW(R9);SUBI(112)
        label('.early')
        BGE('.early_ok');DEC(R8);ADDWI(1042)
        label('.early_ok');STW(R9)
        label('.poll')
        LD('frameCount');SUBW(R8);ST(T0);LDSB(T0)
        BLT('.poll');BGT('.due')
        LD('videoY');ST(T0);ANDI(1);BNE('.blank')
        # Once visible, only the transition back to blanking can change
        # frameCount. Keep the final poll short regardless of drawing time.
        label('.visible')
        sample_noise_gate('2')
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

    def fast():
        # C has checked 2.5..8.5 or exactly 16. R8=t, R9=16*p.
        # Accumulate n*t once for the search and the packet divisor.
        nohop();label('pt_fast')
        LDW(R8);LSLW(4);SUBW(R9);BNE('.fg_search')
        MOVW(R9,R11);MOVQW(112,R10);LDWI(v('fast_gate')+12);DEEKA(R12);BRA('.fg_select')
        label('.fg_search')
        LDW(R8);_SHRIU(1);STW(R12);LDW(R9);SUBW(R12);STW(R9)
        LDW(R8);LSLW();ADDW(R8);STW(R11);MOVQW(99,R10)
        label('.fg_next')
        LDW(R11);SUBW(R9);BGE('.fg_found')
        INC(R10);LDW(R11);ADDW(R8);STW(R11);BRA('.fg_next')
        label('.fg_found')
        LD(R10);SUBI(99);LSLW();LDXW(vAC,'fast_gate');STW(R12)
        label('.fg_select')
        LDWI('loaded');PEEK();SUBW(R10);BEQ('.fg_ready')
        LDWI('loaded');POKEA(R10);LDWI('wt_mask');POKEQ(0)
        LDWI('edge');POKEQ(0);LDWI('wt_stride');POKEQ(1)
        LDWI('gate_load');DOKEA(R12);LDWI('wt_curve');DOKEA(R12)
        label('.fg_ready')
        LDWI('retrigger');POKEQ(0);MOVIW(0x0140,R10)
        LDWI('shape');PEEK();XORI(8);BNE('.fg_up');MOVQB(253,R10+1)
        label('.fg_up')
        LDWI('cached_word');DOKEA(R10);LDWI('buzz_word');DOKEA(R10)
        LD(R11+1);ORI(128);ST(R11+1);LDWI('cached_key');DOKEA(R11);LDW(R11);RET()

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
        LD(R10);XORI(3);BNE('.ordinary_gate')
        PUSH();CALLI('pt_third');POP();RET()
        label('.ordinary_gate')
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
        # Strides 1 and 3 are odd. A half turn in either table
        # advances the envelope by exactly half a turn.
        LDW(R13);MULW(R12);ANDI(63);XORI(32);ADDW(R11);PEEK();POKE(R15)
        LDI(0);POKE(R16)
        label('.next_bin')
        LDW(R8);SUBI(64);BGE('.move');ADDI(127);BLT('.move')
        LDWI('edge');POKEA(R9)
        label('.remainder')
        LDW(R8);RET()

    def third():
        # Gate bit = (3*(bin-edge)) & 32. Since 3*43 = 1 mod 64,
        # each phase step moves one opening by 43 and closes its opposite.
        # Reverse travel swaps those roles. Only two samples change per step.
        nohop();label('pt_third')
        MOVQW(43,R12);MOVQW(0,R14);LDW(R8);BGE('.go')
        LDI(0);SUBW(R8);STW(R8)
        MOVQW(21,R12);MOVQW(11,R14)
        LDW(R9);SUBI(11);ANDI(63);STW(R9)
        label('.go')
        LDW(R9);LSLW(2);ADDWI(0x701);STW(R15)
        LDW(R9);ADDW(R11);PEEK();POKE(R15)
        LD(R15);XORI(128);ST(R15);LDI(0);POKE(R15)
        LDW(R9);ADDW(R12);ANDI(63);STW(R9)
        LDW(R8);SUBI(64);STW(R8);SUBI(64);BGE('.go')
        LDW(R9);ADDW(R14);ANDI(63);STW(R9)
        LDWI('edge');POKEA(R9)
        LDW(R14);BEQ('.forward');LDI(0);SUBW(R8);RET()
        label('.forward');LDW(R8);RET()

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

    def duofill():
        label('pt_duofill');PUSH()
        if bass_pair:
            LDWI('loaded');PEEK();XORI(142);_BNE('.ordinary_duo')
            LDWI('pair_dirty');PEEK();XORI(16);_BNE('.ordinary_duo')
            LDWI('wt_stride');PEEK();XORI(3);_BNE('.ordinary_duo')
            MOVIW('bass_pair',R10)
        elif 'pt_scan' in args.opts:
            LDWI('pair_dirty');PEEK();XORI(32);_BNE('.ordinary_duo')
        if bass_pair or 'pt_scan' in args.opts:
            # Batch 16 interleaved A/B or A/C bins via the ROM copy
            # primitive. The even bytes (noise and square) stay untouched.
            MOVW(R10,T3);MOVQB(8,R10)
            tryhop(112);label('.scan_copy')
            MOVQW(R12,T2);COPYN(16);LDW(R11)
            for j in range(16):
                POKEA(R12+j);ADDI(2)
            STW(R11);DBNE(R10,'.scan_copy')
            LDWI('gate_load');DOKEI(0);POP();RET()
            label('.ordinary_duo')
        # For two cycles and an octave pair, quadrants 0/2 and 1/3
        # share samples A/B. Write only slots 1 and 3, in address order.
        if not small_keys:
            tryhop(115)
            LDWI('pair_dirty');PEEK();XORI(16);BNE('.general_pair')
            LDWI('wt_stride');PEEK();XORI(2);BNE('.general_pair')
            MOVQB(16,R12)
            label('.pair_two')
            LDW(R10);PEEKA(R14);ADDI(32);PEEKA(R15)
            LDW(R11)
            # Each pair advances 2 bytes inside a quadrant, then 62 to
            # the next one. At +194 step back to +4 for the next bin.
            for q, (a,b) in enumerate(((None,None),(None,R15),(R14,None),(R15,R15))):
                if a is None: POKEQ(0)
                else: POKEA(a)
                ADDI(2)
                if b is None: POKEQ(0)
                else: POKEA(b)
                if q == 3: SUBI(190)
                else: ADDI(62)
            STW(R11);ADDSV(2,R10);DBNE(R12,'.pair_two')
            LDWI('gate_load');DOKEI(0);POP();RET()
            label('.general_pair')
        # Interleave quadrants, writing 8 samples per iteration.
        # 00, 01, 10, 11 are the open gates for the two octaves.
        for i,ptr in enumerate((R11,R12,R13,R14,R15,R16,R17,R18)):
            if i: MOVIW(0x701+64*(i//2)+2*(i%2),ptr)
        LDWI('wt_stride');PEEK();STW(R21);LSLW(4);STW(R22)
        LSLW();STW(R23);ADDW(R22);STW(R9)
        MOVQW(0,R19);MOVQB(16,R20)
        LDWI('pair_dirty');PEEK();XORI(8);_BNE('.quad')
        # The low gate opens in quadrants 2 and 3. For 4:1 the upper
        # voice opens in the second half of every quadrant.
        tryhop(145);label('.four_gate')
        LDI(0);POKE(R11);POKE(R13)
        LDW(R19);ADDW(R23);ANDI(63);ADDW(R10);PEEK();POKE(R15)
        LDW(R19);ADDW(R9);ANDI(63);ADDW(R10);PEEK();POKE(R17)
        LD(R20);SUBI(8);BLE('.upper_on')
        LDI(0);POKE(R12);POKE(R14);POKE(R16);POKE(R18);BRA('.advance')
        label('.upper_on')
        PEEKV(R15);POKE(R16);PEEKV(R17);POKE(R18)
        LDW(R19);ANDI(63);ADDW(R10);PEEK();POKE(R12)
        LDW(R19);ADDW(R22);ANDI(63);ADDW(R10);PEEK();POKE(R14)
        label('.advance')
        for ptr in (R11,R12,R13,R14,R15,R16,R17,R18): ADDSV(4,ptr)
        LDW(R19);ADDW(R21);STW(R19);DBNE(R20,'.four_gate')
        LDWI('gate_load');DOKEI(0);POP();RET()
        tryhop(100);label('.quad')
        LDI(0);POKE(R11);POKE(R12);POKE(R13);POKE(R16)
        LDW(R19);ADDW(R22);ANDI(63);ADDW(R10);PEEK();POKE(R14)
        LDW(R19);ADDW(R23);ANDI(63);ADDW(R10);PEEK();POKE(R15)
        LDW(R19);ADDW(R9);ANDI(63);ADDW(R10);PEEK();POKE(R17);POKE(R18)
        for ptr in (R11,R12,R13,R14,R15,R16,R17,R18): ADDSV(4,ptr)
        LDW(R19);ADDW(R21);STW(R19);DBNE(R20,'.quad')
        LDWI('gate_load');DOKEI(0);POP();RET()

    def bass4():
        # For stride 4 the upper half repeats after 16 samples. Read each
        # source point once and mirror it, preserving all other wave slots.
        nohop();label('pt_bass4')
        MOVIW(0x741,R13);MOVIW(0x781,R14);MOVIW(0x7c1,R15)
        MOVQB(16,R12)
        label('.repeat')
        LDI(0);POKE(R11);POKE(R13)
        PEEKV(R10);POKE(R14);POKE(R15)
        for ptr in (R10,R11,R13,R14,R15): ADDSV(4,ptr)
        DBNE(R12,'.repeat')
        LDWI('gate_load');DOKEI(0);RET()

    def sweep():
        # Anchor m square gates to the actual WT oscillator. Read OSC high
        # before the burst, so changing m need not restart the carrier.
        tryhop(225);label('pt_sweep');PUSH()
        LDWI('wt_mask');PEEK();STW(R12)
        LDWI('sweep_lane');PEEK();ST(R13+1);MOVQB(255,R13)
        PEEKV(R13);MULW(R12);_SHRIU(2);STW(R14)
        LDWI('sweep_phase');PEEK();STW(R15)
        LDW(R14);SUBW(R15);ANDI(63);STW(R14)
        LDWI('edge');POKEA(R14)
        # The two envelope halves match. Even gate counts duplicate
        # a sample, odd counts send it to just one of the two halves.
        MOVIW(0x781,R13);MOVQB(32,R15)
        LDW(R14);SUBI(1);ADDW(R12);LSLW(10);STW(R14)
        LDW(R12);LSLW(10);STW(R16)
        if not small_keys:
            # At eight gates the mask repeats every eight bins. Read
            # four distinct curve points once and mirror the other half.
            LD(R12);XORI(8);_BEQ('.eight')
        LD(R12);ANDI(1);BNE('.odd')
        for odd in (0,1):
            label('.odd' if odd else '.even')
            LDW(R14);SUBW(R16);STW(R14);BLT('.mute%d'%odd)
            PEEKV(R10);POKE(R11)
            if odd: LDI(0)
            BRA('.second%d'%odd)
            label('.mute%d'%odd);LDI(0);POKE(R11)
            if odd: PEEKV(R10)
            label('.second%d'%odd);POKE(R13)
            ADDSV(2,R10);ADDSV(4,R11);ADDSV(4,R13)
            DBNE(R15,'.odd' if odd else '.even')
            if not odd: BRA('.end_sweep')
        label('.end_sweep')
        LDWI('gate_load');DOKEI(0);POP();RET()

        if not small_keys:
            tryhop(166);label('.eight');MOVQB(8,R15)
            label('.columns');LDW(R14);SUBW(R16);STW(R14);BLT('.eight_off')
            LDW(R10)
            for i in range(4):
                if i: ADDI(16)
                PEEKA(R17+i)
            LDW(R11)
            for i in range(8):
                if i: ADDI(32)
                POKEA(R17+i%4)
            BRA('.next_column')
            label('.eight_off');LDW(R11)
            for i in range(8):
                if i: ADDI(32)
                POKEQ(0)
            # The last write lands at +224. Begin the next column at +4.
            label('.next_column');SUBI(220);STW(R11)
            ADDSV(2,R10);DBNE(R15,'.columns')
            LDWI('gate_load');DOKEI(0);POP();RET()

    def bass_fill():
        # Two groups of sixteen open bins, paired with sixteen zeros.
        # R11 points at the closed quadrant, R9 is the distance to
        # the open one after clearing. Only touch addresses ending in 01.
        nohop();label('pt_bass_fill')
        MOVQB(2,R10)
        label('.bass_block')
        MOVQW(R12,T2);COPYN(16)
        LDW(R11)
        for i in range(16):
            POKEQ(0);ADDI(4)
        ADDW(R9)
        for i in range(16):
            POKEA(R12+i);ADDI(4)
        STW(R11);DBNE(R10,'.bass_second')
        LDWI('gate_load');DOKEI(0);RET()
        label('.bass_second')
        LDW(R9);BEQ('.bass_block')
        MOVIW(0x741,R11);BRA('.bass_block')

    def burst():
        nohop();label('pt_burst')
        MOVIW(0x701,R11)
        if upper_slot:
            LDWI('pair_dirty');PEEK();ANDI(192);BNE('.pair_one')
        LDWI('pair_lanes');DEEK();BEQ('.pair_one')
        PUSH();CALLI('pt_duofill');POP();RET()
        label('.pair_one')
        if ac_gates:
            # ID 1 is the two-gate saw. Only the initial fill uses the
            # packed bins. Subsequent pt_gate moves still read ay_saw.
            LDWI('loaded');PEEK();XORI(1);BNE('.ac_other')
            PUSH();CALLI('pt_ac_fill');POP();RET()
            label('.ac_other')
        # With both accelerators the dispatch and the fills no longer
        # fit in one vCPU page. Keep other builds on the inline path.
        if bass and ac_gates:
            PUSH();CALLI('pt_single_fill');POP();RET()
        else:
            single_fill()

    def single_fill():
        if bass and ac_gates:
            nohop();label('pt_single_fill')
        if bass:
            LDWI('loaded');PEEK();SUBI(2);BEQ('.one_saw')
            SUBI(2);BEQ('.three_saw');SUBI(6);BNE('.stock_fill')
            MOVIW(v('bass_bins')+32,T3);MOVQW(0,R9);BRA('.fill_saw')
            label('.one_saw');MOVIW(v('ay_saw')+32,T3);BRA('.half_gate')
            label('.three_saw');MOVIW('bass_bins',T3)
            label('.half_gate');MOVQW(64,R9)
            label('.fill_saw')
            PUSH();CALLI('pt_bass_fill');POP();RET()
            label('.stock_fill')
        LDWI('wt_mask');PEEK();SUBI(4);_BLT('.packed_gate');SUBI(12);BEQ('.two')
        BGE('.standard_gate')
        PUSH();CALLI('pt_sweep');POP();RET()
        label('.standard_gate')
        LDWI('wt_stride');PEEK();SUBI(4);BNE('.other_stride')
        PUSH();CALLI('pt_bass4');POP();RET()
        label('.other_stride')
        ADDI(2);BNE('.not_octave')
        PUSH();CALLI('pt_bass2');POP();RET()
        label('.not_octave')
        # One gate. Close bins 0..31 and start the two open quadrants
        # at phases 32*stride and 48*stride.
        ADDI(2);STW(R13);LSLW(4);ANDI(63);STW(R17)
        LSLW();ANDI(63);STW(R14)
        MOVIW(0x741,R18);MOVIW(0x781,R15);BRA('.fill_gate')
        label('.two')
        # Two gates. Close quadrants 0 and 2 instead.
        LDWI('wt_stride');PEEK();STW(R13);LSLW(4);ANDI(63);STW(R14)
        LSLW();ANDI(63);STW(R17)
        MOVIW(0x781,R18);MOVIW(0x741,R15)
        label('.fill_gate')
        MOVQB(16,R12);MOVIW(0x7c1,R16)
        label('.bass')
        LDI(0);POKE(R11);POKE(R18)
        LDW(R14);ADDW(R10);PEEK();POKE(R15)
        LDW(R14);ADDW(R17);ANDI(63);ADDW(R10);PEEK();POKE(R16)
        for ptr in (R11,R18,R15,R16): ADDSV(4,ptr)
        LDW(R14);ADDW(R13);ANDI(63);STW(R14);DBNE(R12,'.bass')
        LDWI('gate_load');DOKEI(0);RET()
        label('.packed_gate')
        LDWI('gate_load');DOKEI(0)
        PUSH();CALLI('pt_copywave');POP();RET()

    def copywave():
        # T3 advances across page boundaries. POKEA leaves vAC pointing
        # at the destination. Never write through an adjacent wave slot.
        nohop();label('pt_copywave')
        MOVW(R10,T3);MOVQB(8,R10)
        label('.burst')
        MOVQW(R12,T2);COPYN(8);LDW(R11)
        for i in range(8):
            POKEA(R12+i);ADDI(4)
        STW(R11);DBNE(R10,'.burst');RET()

    def bass2():
        # Closed first half and every second sample of a single cycle.
        nohop();label('pt_bass2')
        MOVW(R10,T3);MOVQB(4,R10);MOVIW(0x781,R11)
        label('.octave')
        MOVQW(R12,T2);COPYN(16);LDW(R11);SUBI(128)
        for i in range(8):
            POKEQ(0);ADDI(4)
        ADDI(96)
        for i in range(8):
            POKEA(R12+2*i);ADDI(4)
        STW(R11);DBNE(R10,'.octave')
        LDWI('gate_load');DOKEI(0);RET()

    def wave_plan():
        # Only on an edit. R8 = PWM owner, R9 = primary icon, R10 = mask.
        # pt_output walks C/B/A indices, so store A at native_keys[2].
        label('tone_select');PUSH()
        LDWI('native_flags');DOKEQ(0)
        LDWI('sid');PEEK();STW(R8);STW(R9);MOVQW(0,R10)
        for i in range(3):
            tag=str(i)
            tryhop(66)
            LD(R8);XORI(i+1);BEQ('.empty'+tag)
            LDWI(v('tone_wave')+i);PEEK();BEQ('.empty'+tag)
            STW(R11);LD(R9);BNE('.primary'+tag)
            MOVQB(i+1,R9)
            label('.primary'+tag)
            # Menu SAW=1, TRI=2. Request bits are TRI=1, SAW=2.
            LDI(3);SUBW(R11);STW(R11);ORW(R10);STW(R10)
            LDW(R11);ADDWI(256<<i)
            label('.empty'+tag)
            STW(R11);LDWI(v('native_keys')+4-2*i);DOKEA(R11)
        tryhop(176)
        LD(R10);BEQ('.save_mode')
        LD(R8);BEQ('.save_mode')
        LDI(3);SUBW(R8);LSLW();ADDWI('native_keys');DOKEQ(4)
        LD(R10);ORI(4);ST(R10)
        label('.save_mode')
        LDWI('native_mode');POKEA(R10)
        LD(R9);BEQ('.shape_ready');ADDWI(v('tone_wave')-1);PEEK()
        label('.shape_ready')
        STW(R11);LDWI('sid_shape');PEEK();SUBW(R11);BEQ('.same_shape')
        # The phase continues, but the open bins contain a different curve.
        LD(R8);BEQ('.clear_icons')
        LDWI(v('sid')+1);PEEK();BEQ('.clear_icons')
        LDWI(v('sid')+1);POKEQ(255);BRA('.clear_icons')
        label('.same_shape')
        LDWI('sid_voice');PEEK();SUBW(R9);BEQ('.save_owner')
        label('.clear_icons')
        LDWI('pwm_cache')
        for i in range(7):
            if i: ADDI(1)
            POKEQ(0)
        label('.save_owner')
        LDWI('sid_shape');POKEA(R11);LDWI('sid_voice');POKEA(R9)
        LDWI(v('sid')+4);POKEQ(0);LDWI('last_p');DOKEQ(0)
        # 254 = an old graph (M: stays), 255 = plain MODE label.
        # Skip unchanged rows in four instructions. Never carry a live
        # register across either renderer or a video-bank switch.
        for i in range(3):
            tag = str(i)
            tryhop(80)
            LDWI(v('tone_cache')+i);PEEK();SUBI(254);BLT('.unchanged'+tag)
            STW(R11);MOVQW(i,R8)
            LDWI('native_seen');PEEK();ANDI(255^(1<<i));ST(R10)
            LDWI('native_seen');POKEA(R10)
            LDWI(v('tone_wave')+i);PEEK();STW(R9);BNE('.redraw'+tag)
            LDWI('sid');PEEK();XORI(i+1);BEQ('.redraw'+tag)
            LD(R11);BNE('.unchanged'+tag)
            CALLI('tone_reset_label');BRA('.unchanged'+tag)
            label('.redraw'+tag)
            MOVQW(0,R10);CALLI('pt_icon')
            label('.unchanged'+tag)
        tryhop(2)
        POP();RET()

    def direct():
        # Request bits 1 TRI, 2 SAW, 4 PWM, 8 unmodified square.
        # Keep the music key in R8. Use the actual requests, not the
        # menu alone: drums and AY gates can release a lane mid-note.
        label('pt_direct');PUSH()
        MOVQW(0,R19)
        LDWI('pair_dirty');PEEK();_BNE('.pair_owned')
        LDW(R8);_BEQ('.choose')
        LDWI(v('buzz_word')+1);PEEK();ANDI(3);XORI(3);_BNE('.choose')
        for j in range(3):
            LDWI(v('voices')+34+38*j);PEEK();_BNE('.use_ramp')
        MOVQW(0,R8);_BRA('.choose')
        label('.use_ramp')
        LDWI('classic');PEEK();_BNE('.restore_extra')
        LDWI('slot3_kind');PEEK();_BEQ('.restore_extra')
        MOVIW('ay_saw',R10);MOVIW(0x703,R11);CALLI('pt_copywave')
        label('.pair_owned')
        LDWI('slot3_kind');POKEQ(0);_BRA('.restore_extra')
        label('.choose')
        LD(R23);ANDI(3);_BEQ('.restore_extra')
        # R16 = physical TRI, R17 = physical SAW. Slot 3 is first
        # choice except for PWM, a static saw, or an intact boot TRI.
        MOVQW(1,R16);MOVQW(3,R17)
        LD(R23);ANDI(4);_BNE('.with_pwm')
        LD(R23);ANDI(2);_BNE('.saw3')
        LDW(R8);_BNE('.third_tri')
        LDWI('rom_tri');PEEK();XORI(1);_BEQ('.restore_extra')
        label('.third_tri');MOVQB(3,R16);LDWI('slot3_kind');PEEK();XORI(3);_BEQ('.remap')
        MOVIW('sid_triangle',R10);MOVIW(0x703,R11);CALLI('pt_copywave')
        LDWI('slot3_kind');POKEQ(3);_BRA('.remap')
        label('.saw3')
        LDWI('slot3_kind');PEEK();XORI(1);_BEQ('.saw_ok')
        MOVIW('ramp',R10);MOVIW(0x703,R11);CALLI('pt_copywave')
        LDWI('slot3_kind');POKEQ(1)
        label('.saw_ok')
        LD(R23);ANDI(1);_BEQ('.restore_extra')
        _BRA('.tri_second')
        label('.with_pwm')
        LD(R23);ANDI(2);_BEQ('.tri_second')
        MOVQB(1,R19);LD(R23);ANDI(1);_BEQ('.saw_second')
        # Three separate replacements leave no unmodified square.
        MOVQB(2,R17);_BRA('.restore_tri')
        label('.saw_second')
        MOVQB(2,R17);_BRA('.second')
        label('.tri_second')
        LDW(R8);_BNE('.extra_tri')
        LD(R23);ANDI(8);_BNE('.restore_tri')
        LDWI('rom_tri');PEEK();_BEQ('.extra_tri')
        label('.restore_tri')
        LDWI('rom_tri');PEEK();XORI(1);_BEQ('.remap')
        LDWI('rom_tri');POKEQ(2)
        LDWI('loaded');POKEQ(0);LDWI('last_p');DOKEI(0);LDWI('pair_signature');DOKEI(0)
        _BRA('.remap')
        label('.extra_tri');MOVQB(2,R16);MOVQB(3,R19)
        label('.second')
        # A simultaneous SFX companion on OSC4 leaves noise idle.
        # Keep square 2 for the high slide and borrow 0 only then.
        LD(R23);ANDI(8);_BNE('.needs_square')
        LDW(R20);_BNE('.remap')
        LDWI(v('extra_kind')+1);PEEK();SUBW(R19);_BNE('.remap')
        _BRA('.use_zero')
        label('.needs_square');LDW(R20);SUBI(64);_BLT('.square_pair')
        label('.use_zero')
        LD(R19);ST(R19+1);MOVQB(0,R19)
        LD(R19+1);XORI(1);_BEQ('.saw_zero')
        MOVQB(0,R16);_BRA('.remap')
        label('.saw_zero');MOVQB(0,R17);_BRA('.remap')
        label('.square_pair')
        # PWM + saw + square without an envelope can use slot 1.
        LD(R19);XORI(1);_BEQ('.saw1')
        MOVQB(0,R19);MOVQB(1,R16);_BRA('.restore_tri')
        label('.saw1');MOVQB(0,R19);MOVQB(1,R17)
        LDWI('rom_tri');PEEK();XORI(3);_BEQ('.remap')
        LDWI('rom_tri');POKEQ(4)
        LDWI('loaded');POKEQ(0);LDWI('last_p');DOKEI(0);LDWI('pair_signature');DOKEI(0)
        label('.remap')
        LDW(R16);SUBI(1);_BNE('.change_slots')
        LDW(R17);XORI(3);_BEQ('.restore_extra')
        label('.change_slots')
        for i in range(3):
            tag=str(i)
            tryhop(44);LD(R23+1);ANDI(1<<i);BEQ('.mapped'+tag)
            LDWI(v('packet')+1+i*4);STW(R9);PEEK();XORI(1);BNE('.map_saw'+tag)
            LD(R16);POKE(R9);BRA('.mapped'+tag)
            label('.map_saw'+tag);LD(R17);POKE(R9)
            label('.mapped'+tag)
        label('.restore_extra')
        # Retain spare tables while their owners are silent. Never let
        # them escape into a real square or noise packet.
        LDWI('extra_kind');DEEK();SUBW(R19);_BEQ('.direct_end')
        for i in range(2):
            tag=str(i)
            if i==0:
                LD(R19);_BNE('.check_square')
                LD(R23);ANDI(8);_BEQ('.same_extra0')
                label('.check_square')
            if i==1:
                LD(R19+1);_BNE('.check_noise')
                LDW(R20);_BEQ('.same_extra1');SUBI(64);_BGE('.same_extra1')
                label('.check_noise')
            LDWI(v('extra_kind')+i);PEEK();XORW(R19+i);ANDI(255);_BEQ('.same_extra'+tag)
            LDWI(v('extra_kind')+i);POKEA(R19+i)
            MOVIW(0x702-i*2,R11)
            LD(R19+i);_BEQ('.reset_extra'+tag);XORI(1);_BEQ('.extra_ramp'+tag)
            MOVIW('sid_triangle',R10);_BRA('.copy_extra'+tag)
            label('.extra_ramp'+tag);MOVIW('ramp',R10);_BRA('.copy_extra'+tag)
            label('.reset_extra'+tag)
            if i==0:
                MOVQB(4,R12)
                tryhop(100);label('.square_fill')
                LDW(R11)
                for j in range(8):
                    POKEQ(0);ADDI(4)
                ADDI(96)
                for j in range(8):
                    POKEQ(63);ADDI(4)
                SUBI(128);STW(R11);DBNE(R12,'.square_fill');_BRA('.same_extra'+tag)
            else: MOVIW('noise_copy',R10)
            label('.copy_extra'+tag);CALLI('pt_copywave')
            label('.same_extra'+tag)
        label('.direct_end');tryhop(2);POP();RET()

    def sid_pwm():
        # Creep's alternating volume gate intersects one half of a pulse.
        # Borrow slot 3 only for WT playback without a ramp or paired bass.
        # R8 must survive until pt_commit copies the four hardware packets.
        label('pt_sid');PUSH()
        LDWI(v('sid')+4);POKEQ(0)
        LDWI('pair_dirty');PEEK();_BNE('.sid_forget')
        LDWI('classic');PEEK();_BNE('.sid_forget')
        # A stale buzz_word is not a slot reservation. With a mixed
        # preset the actual packet already records the admitted PWM lane.
        LDWI('native_mode');PEEK();_BEQ('.sid_solo')
        LDWI('native_flags');PEEK();ANDI(4);_BEQ('.sid_inactive')
        LDWI('sid');PEEK();SUBI(1);LSLW(2);ADDW(R8);STW(R9)
        LDXW(R9,2);STW(R10);_BRA('.sid_key')
        label('.sid_inactive')
        LDWI('sid');PEEK();_BEQ('.sid_default')
        LDWI('slot3_kind');PEEK();XORI(2);_BNE('.sid_forget');_BRA('.sid_done')
        label('.sid_solo')
        LDWI('sid');PEEK();_BEQ('.sid_default')
        SUBI(1);LSLW(2);STW(R10);ADDWI(v('preview')+6);PEEK()
        ANDI(148);XORI(16);_BNE('.sid_done')
        LDW(R10);ADDW(R8);STW(R9)
        LDXW(R9,2);_BEQ('.sid_done');STW(R10)
        LD(R10+1);SUBI(54);_BGE('.sid_done')
        # A one-shot may actually use slot 3. Check only when needed.
        LDWI(v('buzz_word')+1);PEEK();ANDI(3);XORI(3);_BNE('.sid_key')
        for ch in range(4):
            LDWI(v('packet')+1+4*ch);PEEK();ANDI(3);XORI(3);_BEQ('.sid_forget')
        label('.sid_key')
        # Packed key K = 128*hi + lo. Creep shift 3 / detune +13 gives
        # about K*K/2048 phase units per 50 Hz tick in a 16-bit cycle.
        if 'pt_wide_key' in args.opts:
            # Two times (4*keyH + round(keyL/32)) is a word offset.
            # A rapid arpeggio can change the key on every tick.
            LD(R10+1);LSLW(3);STW(R11)
            LD(R10);ADDI(16);_SHRIU(4);ANDI(254);ADDW(R11)
            LDXW(vAC,'sid_delta');STW(R11)
        else:
            tryhop(70);LDWI(v('sid')+6);DEEK();SUBW(R10);BNE('.sid_tune')
            LDWI(v('sid')+8);DEEKA(R11);BRA('.sid_phase')
            label('.sid_tune')
            LDWI(v('sid')+6);DOKEA(R10)
            LD(R10+1);LSLW(2);STW(R11)
            LD(R10);ADDI(16);_SHRIU(5);ADDW(R11);STW(R11);MULW(R11)
            ADDI(1);_SHRIU(1);STW(R11)
            LDWI(v('sid')+8);DOKEA(R11)
        label('.sid_phase')
        MOVIW(v('sid')+2,R14);DEEKV(R14);ADDW(R11);DOKE(R14);STW(R11)
        # Reflect the opening edge using wavX, no second table required.
        # Positive detune lags the carrier. The trailing half opens
        # first, then the leading half grows after the null.
        # The six phase bits select both edge width and reflected wavX.
        LD(R11+1);_SHRIU(2);LSLW();LDXW(vAC,'sid_width');STW(R12)
        LD(R12);STW(R13)
        LDWI('slot3_kind');PEEK();XORI(2);_BNE('.sid_init')
        LDWI(v('sid')+1);PEEK();ADDI(1);ANDI(255);SUBI(2);_BGE('.sid_previous')
        label('.sid_init')
        # First use: only close the suffix. The leading width samples
        # will be opened below. No sample needs to be written twice.
        LDWI('slot3_kind');POKEQ(2)
        LDW(R13);LSLW(2);ADDWI(0x703);STW(R14)
        # 32..64 bins. Eight stores per group keep the pointer in
        # vAC. The suffix reaches exactly $07ff, never slot zero.
        LDI(64);SUBW(R13);STW(R15);_SHRIU(3);ST(R16)
        tryhop(74);label('.sid_fill8');LDW(R14)
        for i in range(8):
            POKEQ(63);ADDI(4)
        STW(R14);DBNE(R16,'.sid_fill8')
        LD(R15);ANDI(7);BEQ('.sid_previous');ST(R15)
        label('.sid_clear')
        LDI(63);POKE(R14);ADDSV(4,R14);DBNE(R15,'.sid_clear')
        LDI(0)
        label('.sid_previous');STW(R14);SUBW(R13);_BEQ('.sid_slot');_BGT('.sid_narrow')
        LDW(R13);SUBW(R14);ST(R15);MOVQB(0,R16)
        LDWI('sid_shape');PEEK();_BEQ('.sid_paint')
        SUBI(1);_BEQ('.sid_ramp')
        # The open half of a pulse spans one full source cycle. Advance
        # two samples on the curve for each newly opened table bin.
        LDW(R14);LSLW();STW(R10);ADDWI('sid_triangle');STW(R11)
        LDW(R10);LSLW();ADDWI(0x703);STW(R14)
        tryhop(20);label('.sid_curve_edge')
        PEEKV(R11);POKE(R14);ADDSV(2,R11);ADDSV(4,R14);DBNE(R15,'.sid_curve_edge')
        _BRA('.sid_slot')
        # A linear ramp needs only a shift and increments, no lookup.
        label('.sid_ramp')
        LDW(R14);LSLW();STW(R10);LSLW();ADDWI(0x703);STW(R14)
        tryhop(20);label('.sid_ramp_edge')
        LD(R10);POKE(R14);ADDSV(2,R10);ADDSV(4,R14);DBNE(R15,'.sid_ramp_edge')
        _BRA('.sid_slot')
        label('.sid_narrow')
        ST(R15);MOVW(R13,R14);MOVQB(63,R16)
        label('.sid_paint')
        LDW(R14);LSLW(2);ADDWI(0x703);STW(R14)
        # Block updates for wider jumps on a square PWM edge.
        tryhop(76);label('.sid_blocks')
        LD(R15);SUBI(8);BLT('.sid_edge')
        ST(R15);LDW(R14)
        for i in range(8):
            POKEA(R16);ADDI(4)
        STW(R14);LD(R15);BNE('.sid_blocks');BRA('.sid_slot')
        label('.sid_edge')
        LD(R16);POKE(R14);ADDSV(4,R14);DBNE(R15,'.sid_edge')
        label('.sid_slot')
        LD(R13);ADDI(1);ST(R13);LDWI(v('sid')+1);POKEA(R13)
        label('.sid_gain')
        # Scale only an admitted fixed tone. Preserve the original packet
        # across pause/resume, including wavA, so gain never compounds.
        MOVW(R9,R17);DEEKV(R9);STW(R18)
        LDWI('sid_gain');PEEK();XORI(6);_BNE('.sid_scale')
        LD(R18);ADDWI(v('sid_150')-64);PEEK();_BRA('.sid_write')
        label('.sid_scale');LDI(127);SUBW(R18);ANDI(255);STW(R19)
        LDWI('sid_gain');PEEK();MULW(R19);ADDI(2);_SHRIU(2)
        SUBI(63);_BLE('.sid_limit');LDI(0)
        label('.sid_limit');ADDI(63);XORI(127)
        label('.sid_write');ST(R12)
        LDW(R12);DOKE(R9);LD(R12);XORI(127);_BEQ('.sid_done')
        LDWI(v('sid')+4);POKEA(R13);_BRA('.sid_done')
        label('.sid_default')
        LDWI('slot3_kind');PEEK();XORI(2);_BNE('.sid_forget')
        MOVIW('ramp',R10);MOVIW(0x703,R11);CALLI('pt_copywave')
        LDWI('slot3_kind');POKEQ(1);_BRA('.sid_forget')
        label('.sid_forget')
        LDWI(v('sid')+1);POKEQ(0)
        label('.sid_done');tryhop(2);POP();RET()

    def restore():
        nohop();label('pt_restore');PUSH()
        LDWI('rom_tri');PEEK();SUBI(1);STW(R9);SUBI(1);BEQ('.tri')
        MOVIW('ramp',R10);BRA('.load_restore')
        label('.tri');MOVIW('sid_triangle',R10)
        label('.load_restore');MOVIW(0x701,R11);CALLI('pt_copywave')
        LDWI('rom_tri');POKEA(R9);POP();RET()

    def ac_save():
        nohop();label('pt_ac_save')
        LDWI('loaded');PEEK();XORI(1);BNE('.discard')
        LDWI('edge');PEEKA(R17);LDWI('ac_edge');POKEA(R17);RET()
        label('.discard');LDWI('ac_edge');POKEQ(0);RET()

    def ac_fill():
        nohop();label('pt_ac_fill');PUSH()
        MOVIW('fast_gate_2',R10);CALLI('pt_copywave')
        LDWI('gate_load');DOKEQ(0)
        LDWI('ac_restore');PEEK();BEQ('.filled')
        # Follow the shorter direction around the double gate. Keep
        # the packet address (commit) or the shared key (early fill).
        ADDI(16);ANDI(31);SUBI(16);LSLW(6);STW(R17)
        LDWI('ac_restore');POKEQ(0);MOVW(R8,R19);MOVW(R17,R8)
        CALLI('pt_gate');MOVW(R19,R8)
        label('.filled');POP();RET()

    def ac_half():
        # For two ramps choose the half-cycle closest to the old C
        # phase. OSC has a seven-bit low byte, not a linear word.
        nohop();label('pt_ac_half')
        LDWI(0x1ff);PEEK();_SHRIU(1);STW(R13)
        LDWI(0x3ff);PEEK();SUBW(R13);ADDI(64);ANDI(128);ORW(R13);ST(R11+1)
        LDWI(0x1ff);PEEK();ANDI(1);LSLW(6);STW(R12)
        LDWI(0x1fe);PEEK();ANDI(127);_SHRIU(1);ORW(R12);ST(R11)
        LDW(R11);RET()

    def commit():
        label('pt_commit')
        if upper_slot:
            PUSH();tryhop(158)
            LDWI('ac_load');DEEKA(R10);LDW(R10);_BEQ('.ac_resident')
            LDWI('ac_load');DOKEQ(0);MOVIW(0x703,R11)
            PUSH();CALLI('pt_copywave');POP()
            label('.ac_resident')
        if not small_keys:
            LDWI('rom_tri');PEEK();BEQ('.tri_ready');ANDI(1);BNE('.tri_ready')
            PUSH();CALLI('pt_restore');POP()
            label('.tri_ready')
        if upper_slot: tryhop(148)
        else: nohop()
        # Only overwrite a live wave at the packet boundary.
        LDWI('gate_load');DEEKA(R10);LDW(R10);BEQ('.ready')
        PUSH();CALLI('pt_burst');POP()
        label('.ready')
        LDWI('restart_lane');PEEK();BEQ('.keep');ST(R9+1);MOVQB(254,R9)
        # Only preserve carrier subcycles on an active composite WT.
        # Falling ramps (wavX=253) share slot 1 with forward ramps.
        LDWI('buzz_word');ADDI(1);PEEK();ANDI(3);XORI(1);BNE('.origin_zero')
        LDWI('wt_stride');PEEK();SUBI(1);BLE('.origin_zero')
        LSLW(4);STW(R10);LDW(R9);ADDI(1);PEEK();_SHRIU(4)
        ADDW(R10);ADDWI('wt_origins');PEEK();ST(R10+1);MOVQB(0,R10)
        LDW(R10);BRA('.restart')
        label('.origin_zero');LDI(0)
        label('.restart');DOKE(R9);LDWI('restart_lane');POKEQ(0)
        label('.keep')
        LDWI('pair_lanes');DEEK();BEQ('.pair_normal')
        STW(R10);LD(R10);ST(R9+1);MOVQB(254,R9);MOVQB(254,R10)
        if ac_gates:
            LDWI('pair_dirty');PEEK();XORI(64);BNE('.same_step')
            PUSH();CALLI('pt_ac_half');POP();BRA('.sync_pair')
            label('.same_step')
        DEEKV(R9)
        if ac_gates:
            label('.sync_pair')
        DOKE(R10);LDWI('pair_lanes');DOKEI(0)
        label('.pair_normal')
        if upper_slot: tryhop(140)
        LDWI('mirror_lanes');DEEKA(R9);LD(R9);BEQ('.no_mirror')
        STW(R10);MOVQB(254,R9);DEEKV(R9);STW(R11)
        LD(R10);ANDI(2);BEQ('.mirror_c')
        LDWI(0x2fe);DOKEA(R11)
        label('.mirror_c')
        LD(R10);ANDI(1);BEQ('.no_mirror')
        LDWI(0x3fe);DOKEA(R11)
        label('.no_mirror')
        if not small_keys:
            # Only the hardware copy gets the PWM slot. A paused player
            # may reuse the original packet on resume.
            MOVQW(0,R17);LDWI('sid');DEEK();BEQ('.no_sid')
            PUSH();CALLI('pt_sid');POP()
            label('.no_sid')
        MOVIW('preview',T3);MOVIW('live',T2);COPYN(16)
        MOVW(R8,T3)
        for ch in range(4):
            MOVIW(0x1fa + ch * 256,T2);COPYN(4)
        if not small_keys:
            LDW(R17);BEQ('.committed');DOKEA(R18)
            label('.committed')
        if upper_slot: POP()
        RET()

    module(name='pt3.s', code=[('IMPORT', name) for name in (
        'sweep_phase','sweep_lane','clamp_gain','mix_gain','loaded','fast_gate','chop','pt_split','anchor','slope','last_p','last_t','cached_word','cached_key','drift','fraction','resolve_buzz','edge', 'wt_mask', 'wt_curve', 'wt_stride', 'live', 'preview', 'periods', 'volume_table', 'env_add', 'noise_base', 'noise_period',
        'samples', 'ornaments', 'shape', 'fx', 'speed', 'env_base', 'env_slide', 'env_count',
        'attack', 'slow_phase', 'sync_interval', 'last_trigger', 'row_tick', 'pt_effects',
        'env_step', 'env_delay', 'high', 'buzz_keys', 'sync_keys', 'wt_origins', 'ticks', 'pt_slow',
        'pair_signature','pair_anchor','pair_key','pt_pair','mirror_lanes','pair_lanes','pair_dirty','gate_load', 'retrigger', 'buzz_word', 'buzz_period', 'classic', 'slow_live', 'slow_half', 'slow_sample', 'ay_saw', 'ay_triangle', 'ay_down', 'slow_gain', 'env_noise', 'restart_lane', 'step_base' if small_keys else 'packed_tail' if 'pt_wide_key' in args.opts else 'step_lo', 'stc_cursor', 'pure_n', 'noise_gain', 'voices', 'packet', 'slow_level', 'tone_keys', 'noise_keys')]
        + ([('IMPORT','hit_samples')] if fast_sample and 'pt_hits' in args.opts else [])
        + ([('IMPORT','sid_delta')] if not small_keys and 'pt_wide_key' in args.opts else [])
        + ([('IMPORT','orn_keys'),('IMPORT','asm_periods')] if fast_sample and 'pt_orn_keys' in args.opts else [])
        + ([('IMPORT', name) for name in ['phrase_next','phrase_tick']+
            ['phrase_values'+str(i) for i in range(8)]] if 'pt_phrase' in args.opts else [])
        + ([('IMPORT','bass_pair')] if bass_pair else [])
        + ([('CODE','pt_single_fill',single_fill)] if bass and ac_gates else [])
        + ([('IMPORT','ac_load')] if upper_slot else [])
        + ([('IMPORT','harm_resident')] if harmonic_pair else [])
        + ([('IMPORT','harm_index'),('IMPORT','harm_states'),('IMPORT','harm_waves'),
            ('IMPORT','song_index'),('CODE','pt_harmonic',harmonic_lookup)] if harmonic else [])
        + ([('IMPORT','ac_gates'),('IMPORT','fast_gate_2'),
            ('IMPORT','ac_edge'),('IMPORT','ac_restore'),('CODE','pt_ac_save',ac_save),
            ('CODE','pt_ac_fill',ac_fill),
            ('CODE','pt_ac_half',ac_half)] if ac_gates else [])
        + ([('IMPORT','bass_locks'),('IMPORT','bass_bins'),('CODE','pt_bass_fill',bass_fill)] if bass else [])
        + ([('IMPORT','glide_active')] if 'pt_glide' in args.opts else [])
        + ([('IMPORT','glide_offsets'),('IMPORT','glide_tables'),('IMPORT','scan_offsets'),('IMPORT','scan_tables'),('IMPORT','intro_bins'),('IMPORT','intro_steps'),('IMPORT','intro_origin'),('IMPORT','phase_epoch')] if 'pt_scan' in args.opts else [])
        + ([] if small_keys else [('IMPORT','sid'), ('IMPORT','sid_gain'), ('IMPORT','sid_shape'), ('CODE','pt_sid',sid_pwm),
            ('IMPORT','native_flags'), ('IMPORT','native_keys'), ('IMPORT','native_mode'),
            ('IMPORT','sid_voice'), ('IMPORT','tone_wave'), ('IMPORT','pwm_cache'),
            ('IMPORT','pt_icon'), ('IMPORT','tone_cache'), ('IMPORT','tone_reset_label'), ('IMPORT','native_seen'),
            ('EXPORT','tone_select'), ('CODE','tone_select',wave_plan),
            ('CODE','pt_restore',restore), ('IMPORT','extra_kind'), ('IMPORT','noise_copy'), ('IMPORT','rom_tri'), ('IMPORT','slot3_kind'), ('IMPORT','ramp'), ('IMPORT','sid_triangle'), ('CODE','pt_direct',direct),
            ('IMPORT','sid_150'), ('IMPORT','sid_width'), ('IMPORT','noise_125')])
        + ([] if 'pt_no_psg' in args.opts else [('EXPORT','pt_unpack'), ('CODE','pt_unpack',unpack)])
        + [('EXPORT','pt_fast'), ('CODE','pt_fast',fast), ('EXPORT','pt_gate'), ('CODE','pt_gate',gate), ('CODE','pt_third',third), ('CODE','pt_run',run), ('EXPORT','scatter'), ('CODE','scatter',scatter), ('EXPORT', 'pt_buzz'), ('CODE', 'pt_buzz', buzz),
           ('EXPORT', 'pt_cell'), ('CODE', 'pt_cell', cell),
           ('EXPORT', 'pt_steps'), ('CODE', 'pt_steps', steps),
           ('EXPORT','pt_frame'), ('CODE','pt_frame',frame), ('EXPORT', 'pt_instrument'), ('CODE', 'pt_instrument', instrument),
           ('EXPORT', 'pt_output'), ('CODE', 'pt_output', output),
           ('EXPORT', 'pt_wait'), ('CODE', 'pt_wait', wait_tick),
           ('CODE','pt_copywave',copywave), ('CODE','pt_bass2',bass2), ('CODE','pt_bass4',bass4), ('CODE','pt_duofill',duofill), ('CODE','pt_sweep',sweep), ('CODE','pt_burst',burst), ('EXPORT', 'pt_commit'), ('CODE', 'pt_commit', commit)])

scope()
