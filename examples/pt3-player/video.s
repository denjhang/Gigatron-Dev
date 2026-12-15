# map128k: vCPU normally sees bank 2, video fetches bank 1. Never access
# the C stack or the program bank with bank 1 active.
def scope():
    def enter():
        MOVIW('SYS_ExpanderControl_v4_40','sysFn')
        LDWI('ctrlBits_v5');PEEK();STW(R23);ANDI(60);ORI(64);SYS(40)

    def leave():
        MOVIW('SYS_ExpanderControl_v4_40','sysFn');LDW(R23);SYS(40)

    def window():
        # Derive the 32 display pages from the ring origin on scroll
        # instead of reserving 112 bytes for four overlapping copies.
        nohop();label('pt_window')
        LDWI(0x100);PEEK();ADDI(88);STW(R9)
        LDW(R8);LSLW(3);STW(R8);ADDW(R9);STW(R10)
        LDWI(0x1b0);PEEK();SUBW(R10);BEQ('.same_window')
        MOVIW(0x1b0,R10);MOVQB(32,R11)
        label('.window_row')
        LD(R8);ANDI(31);ADDW(R9);DOKE(R10)
        INC(R8);INC(R10);INC(R10);DBNE(R11,'.window_row')
        label('.same_window');RET()

    def box():
        nohop();label('pt_box')
        enter()
        MOVW(R8,T2);LD(R9);STW(T3);LDW(R10);FILL()
        leave();RET()

    def strip():
        nohop();label('pt_strip')
        enter()
        MOVW(R8,T2);MOVW(R9,T3);LDW(R10);BLIT()
        leave();RET()

    def column():
        nohop();label('pt_column')
        enter()
        MOVIW('SYS_VDrawBits_134','sysFn');MOVW(R8,'sysArgs0')
        LD(R9);ST('sysArgs2');MOVW(R10,'sysArgs4');SYS(134)
        leave();RET()

    def text4():
        # Four uppercase menu glyphs. Stage 16 pixels in common zero page
        # before switching banks. COPYN advances T2 across all four glyphs.
        nohop();label('pt_text4')
        MOVQW(R14,T2);MOVQB(4,R11)
        label('.menu_glyph')
        PEEKV(R10);SUBI(32);LSLW(2);ADDWI('small_font');STW(T3)
        COPYN(4);ADDSV(1,R10);DBNE(R11,'.menu_glyph')
        enter()
        MOVIW('SYS_VDrawBits_134','sysFn');MOVQW(R14,R10)
        label('.menu_column')
        PEEKV(R10);ST('sysArgs2');MOVW(R9,'sysArgs0')
        MOVW(R8,'sysArgs4');SYS(134)
        INCV(R8);INCV(R10);LD(R10);SUBI(R22);BNE('.menu_column')
        leave();RET()

    def title():
        # Draw a complete strip without retaining a second 288-byte title.
        nohop();label('pt_title')
        MOVW(R9,T3);MOVQW(R16,T2);COPYN(12)
        enter()
        MOVIW('SYS_VDrawBits_134','sysFn')
        MOVQW(R16,R9)
        label('.compare')
        PEEKV(R9);ST('sysArgs2')
        MOVIW(0x3f10,'sysArgs0');MOVW(R8,'sysArgs4');SYS(134)
        INCV(R8);INCV(R9);LD(R9);SUBI(R22);BNE('.compare')
        leave();RET()

    def spare():
        # Keep the list's original budget for a 36x5 strip or table swap.
        nohop();label('pt_spare')
        LD('frameCount');SUBW(R8);ST(T0);LDSB(T0);BGT('.no')
        BEQ('.same');ADDI(1);BLT('.yes');LDWI(521);ADDV(R9)
        label('.same')
        LD('videoY');ST(T0);ANDI(1);BNE('.blanking')
        LD(T0);LSLW();ADDI(44);BRA('.check')
        label('.blanking')
        LDI(41)
        label('.check')
        ADDI(184);SUBW(R9);BGT('.no')
        label('.yes')
        LDI(1);RET()
        label('.no')
        LDI(0);RET()

    def refresh():
        # R22 = deadline frame / lanes left. R9 is the latest safe start
        # line, relative to that frame. pt_lane preserves R8/R9/R22.
        nohop();label('pt_refresh');PUSH()
        MOVW(R8,R22);MOVQB(3,R22+1);MOVW(R10,R8)
        LDWI('wt_left');PEEK();BEQ('.reserve');XORI(72);BEQ('.reserve')
        # Allow up to eight audio slices. wt_slice caps any remaining
        # graphics work to two stages, each checked against the deadline.
        MOVQB(8,R22+1);LDW(R9);SUBI(88);BRA('.deadline')
        label('.reserve')
        LD(0x0a);XORI(10);BEQ('.dense')
        LD(0x0b);XORI(246);BNE('.normal')
        # In A--- allow a pending continuation plus three new stages.
        # Each stage still checks the audio deadline independently.
        LDWI('draw_stage');PEEK();BEQ('.three');INC(R22+1)
        label('.three')
        LDW(R9);SUBI(84);BRA('.deadline')
        label('.normal')
        LDW(R9);SUBI(110);BRA('.deadline')
        label('.dense')
        LDW(R9);SUBI(136)
        label('.deadline')
        STW(R9)
        label('.budget')
        # Sample the scanline first. If VSYNC falls between the two loads,
        # an old (late) line on the new frame only shortens the budget.
        LD('videoY');ST(T0)
        LD('frameCount');SUBW(R22);ST(T1);LDSB(T1);BGT('.stop');BEQ('.current_frame')
        ADDI(1);BLT('.draw')
        LDW(R9);ADDWI(521);BRA('.test')
        label('.current_frame')
        LDW(R9)
        label('.test')
        STW(R10);LD(T0);ANDI(1);BNE('.blank')
        LD(T0);LSLW();ADDI(44);BRA('.compare_time')
        label('.blank')
        LD(0x0a);XORI(10);BEQ('.credit')
        # In blanking videoY advances by two per line. Count the remaining
        # work conservatively, without charging a full blank up front.
        LD(T0);SUBI(179);ANDI(255);SUBI(37);BRA('.compare_time')
        label('.credit')
        # In ABC- one blank line provides over three visible lines of
        # work. videoY advances by two from $b3, including the wrap.
        LD(T0);SUBI(179);ANDI(255);STW(T1);_SHRIU(1);ADDW(T1);SUBI(76)
        label('.compare_time')
        # Grant the shorter slot only for preparation or an update
        # that reuses the header (saved R14 high byte at offset 9).
        SUBW(R10);BLE('.draw');SUBI(28);BGT('.stop')
        # 72 waits for pt_commit before any samples can be copied.
        # Grant the same short piano slot as an idle table in that state.
        LDWI('wt_left');PEEK();BEQ('.idle');XORI(72);BNE('.stop')
        label('.idle')
        LD(0x0a);XORI(10);BEQ('.stop')
        LDWI('draw_stage');PEEK();BEQ('.draw');SUBI(1);BNE('.stop')
        LDWI(v('draw_regs')+9);PEEK();ANDI(2);BEQ('.stop')
        label('.draw')
        LDWI('wt_left');PEEK();BEQ('.piano');XORI(72);BEQ('.piano')
        CALLI('wt_slice');BRA('.more')
        label('.piano')
        CALLI('pt_lane');LDWI('draw_stage');PEEK();BNE('.more')
        INC(R8);LD(R8);XORI(3);BNE('.more');MOVQB(0,R8)
        label('.more')
        DBNE(R22+1,'.budget')
        label('.stop')
        LDW(R8);POP();RET()

    def wt_slice():
        # A closed 16-bin quadrant costs less than eight strided reads.
        # Merge aligned closed halves only. R15 counts zero-fill passes.
        label('wt_slice')
        LDWI('wt_left');PEEK();SUBI(8);STW(R10)
        MOVQB(0,R15)
        LDWI('wt_mask');PEEK();BEQ('.size');ANDW(R10);BNE('.size')
        INC(R15);LD(R10);ANDI(8);BEQ('.size')
        INC(R15);LDW(R10);SUBI(8);STW(R10)
        label('.size')
        LDWI('wt_left');POKEA(R10)
        LDW(R10);BNE('.index')
        # DBNE consumes one count on return. Leave room for prepare + render.
        MOVQB(3,R22+1);LDW(R9);SUBI(22);STW(R9)
        LD(0x0a);XORI(10);BNE('.resume')
        LDW(R9);SUBI(26);STW(R9)
        label('.resume')
        LDW(R10)
        label('.index')
        LSLW(2);ADDWI(0x701);STW(R11)
        LD(R15);_BEQ('.on')
        LSLW();ST(R15)
        tryhop(44);label('.zeros')
        for i in range(4):
            LDI(0);POKE(R11);ADDSV(4,R11)
        DBNE(R15,'.zeros');RET()
        tryhop(100);label('.on')
        LDWI('wt_curve');DEEKA(R12);LDWI('wt_stride');PEEK();STW(R13)
        # At stride 1 or 2 an aligned eight-point slice cannot
        # wrap. Resolve the start once, then advance a direct pointer.
        LD(R13);XORI(1);_BNE('.twice')
        LDW(R10);ADDW(R12);STW(R12)
        for i in range(8):
            PEEKV(R12);POKE(R11)
            if i < 7: ADDSV(1,R12);ADDSV(4,R11)
        RET()
        tryhop(100);label('.twice')
        LD(R13);XORI(2);_BNE('.strided')
        LDW(R10);LSLW();ANDI(63);ADDW(R12);STW(R12)
        MOVQB(2,R15)
        label('.double_step')
        for i in range(4):
            PEEKV(R12);POKE(R11);ADDSV(2,R12);ADDSV(4,R11)
        DBNE(R15,'.double_step');RET()
        tryhop(60);label('.strided')
        LDW(R10);MULW(R13);ANDI(63);STW(R14)
        MOVQB(4,R15)
        label('.copy')
        for i in range(2):
            LDW(R14);ADDW(R12);PEEK();POKE(R11);ADDSV(4,R11)
            LDW(R14);ADDW(R13);ANDI(63);STW(R14)
        DBNE(R15,'.copy')
        RET()

    def pitch():
        # R12 = AY period. R13 subtracts octaves for the envelope divider.
        nohop();label('pt_pitch')
        LD(R12+1);BNE('.wide')
        LD(R12);BRA('.lookup_note')
        label('.wide')
        ADDSV(96,R13)
        label('.norm')
        # Normalize by 4, 2, 1 bits. Each shift halves the period
        # range and subtracts one octave per bit from the divider.
        LD(R12+1);SUBI(16);BGE('.bit')
        LDW(R12);LSLW(4);STW(R12);ADDSV(-48,R13)
        label('.bit')
        LD(R12+1);SUBI(64);BGE('.one_bit')
        LDW(R12);LSLW();LSLW();STW(R12);ADDSV(-24,R13)
        label('.one_bit')
        LDW(R12);BLT('.note');LSLW();STW(R12)
        ADDSV(-12,R13)
        label('.note')
        LD(R12+1)
        label('.lookup_note');ADDWI('ay_note');PEEK();SUBW(R13)
        label('.low')
        BGT('.high');ADDI(12);BRA('.low')
        label('.high')
        SUBI(84);BLE('.ok');ADDI(72);BRA('.high')
        label('.ok')
        ADDI(84);LSLW();LDXW(vAC,'key_xy');RET()

    def paint():
        # R15 xy, T3 ink. Negative ink restores the key face.
        nohop();label('pt_paint')
        # R17 protects the current noise key against deferred T/E writes.
        LDW(R15);SUBW(R17);BEQ('.end')
        LD(R15);ST(T2);LD(R20+1);ST(T2+1)
        LD(R15+1);XORI(64);BEQ('.black')
        LDW(T3);BGE('.white');MOVQW(63,T3)
        label('.white')
        LD(R15+1);BNE('.full')
        INC(T2);LDWI(0x0601);FILL()
        LD(R15);ST(T2);LD(R20+1);ADDI(6);ST(T2+1)
        LDWI(0x0402);FILL();RET()
        label('.full')
        LDWI(0x0a02);FILL();RET()
        label('.black')
        INC(T2+1);LDW(T3);BGE('.caps');MOVQW(0,T3)
        label('.caps')
        LDWI(0x0402);FILL()
        label('.end')
        RET()

    def noise():
        # The key and Nxx glyph share one video-bank visit.
        # Independent of deferred tone/envelope paint, even on a one-tick hit.
        label('pt_noise')
        # No calls or bank switches on the common unchanged path.
        PUSH()
        LDWI(v('live')+2);PEEK();ADDI(1);STW(R8)
        LDWI('n_seen');PEEK();ADDI(1);SUBW(R8);_BEQ('.n_ready')
        CALLI('dim_noise')
        label('.n_ready')
        MOVQW(0,R12)
        for i in range(3):
            tag=str(i)
            tryhop(112)
            LDWI(v('live')+6+4*i);PEEK();STW(R13);ANDI(4);BEQ('.no_e'+tag)
            LD(R12);ORI(1<<i);ST(R12)
            label('.no_e'+tag)
            LD(R13);ANDI(128);BEQ('.off_n'+tag)
            # Keep E bits in R12 low. High = 0 none, 1..3 sole low T+N,
            # 4 shared or too fast to sample. Never chop another voice's noise.
            LD(R12+1);BNE('.shared'+tag)
            LD(R13);ANDI(16);BEQ('.shared'+tag)
            LDWI(v('live')+5+4*i);PEEK();SUBI(4);BLT('.shared'+tag)
            MOVQB(i+1,R12+1);BRA('.have_n'+tag)
            label('.shared'+tag);MOVQB(4,R12+1)
            label('.have_n'+tag)
            LDW(R8)
            label('.off_n'+tag)
            STW(R13)
            LDWI(v('n_last')+i);PEEK();SUBW(R13);BEQ('.skip_n'+tag)
            MOVIW(v('n_last')+i,R9)
            LDWI(0x100);PEEK();STW(R10);ADDI(26+i*18);STW(R11)
            MOVIW(v('lanes')+12*i,R18);CALLI('paint_noise');CALLI('paint_n_pixels')
            label('.skip_n'+tag)
        LD(R12+1);ANDI(3);ST(T2+1);BEQ('.quiet_gate')
        # A zero-level T+N lane may leave oscillator four free for
        # the high sweep's companion envelope. Never chop that ramp.
        LDWI(0x4fb);PEEK();ANDI(3);BEQ('.chop_noise')
        MOVQB(0,T2+1);LDI(0);BRA('.quiet_gate')
        label('.chop_noise')
        LDWI(0x4fa);PEEK()
        label('.quiet_gate');ST(T2);LDWI('chop');DOKEA(T2);MOVQB(0,R12+1)
        LDWI('e_next');POKEA(R12)
        LDWI('live');DEEKA(R15);LDWI('raw_seen');DEEK();SUBW(R15);_BNE('.raw_change')
        LDWI('e_seen');PEEK();SUBW(R12)
        label('.raw_change');STW(R15);LDWI('panel_dirty');DOKEA(R15)
        tryhop(2);POP();RET()

    def dim_noise():
        # Patch the shared gray Nxx strip once per R6 change.
        nohop();label('dim_noise')
        LDW(R8);SUBI(1);STW(R12);LDWI('n_seen');POKEA(R12)
        LDWI(0x100);PEEK();STW(R10)
        # R6 has only 32 possible pairs of decimal glyph addresses.
        LDW(R12);LSLW();LDXW(vAC,'noise_digits');STW(R16)
        # New or released gates are handled by paint_noise. Batch all
        # unchanged gray rows with the tile update in one bank visit.
        for i in range(3):
            LDWI(v('n_last')+i);PEEK();STW(R17+2*i)
            LDWI(v('live')+6+4*i);PEEK();ANDI(128);ADDW(R17+2*i);ST(R17+2*i)
        enter()
        for digit in range(2):
            LD(R10);ADDI(110);ST(T3+1);LD(R16+digit);ST(T3)
            MOVQB(236+4*digit,T2);LD(R10);ADDI(80);ST(T2+1);LDWI(0x0503);BLIT()
        for i in range(3):
            LD(R17+2*i);BNE('.dim_done'+str(i))
            LD(R10);ADDI(80);ST(T3+1);MOVQB(236,T3)
            LD(R10);ADDI(26+18*i);ST(T2+1);MOVQB(41,T2)
            LDWI(0x0507);BLIT()
            label('.dim_done'+str(i))
        leave();RET()

    def paint_noise():
        nohop();label('paint_noise')
        # Restore the actual cached lane color on release, E above T.
        PEEKV(R9);BEQ('.no_old_n')
        SUBI(1);LSLW();LDXW(vAC,'noise_xy');STW(R14)
        LDXW(R18,4);SUBW(R14);BNE('.old_t')
        LDW(R18);ADDI(2);PEEK();BRA('.old_ink')
        label('.old_t')
        DEEKV(R18);SUBW(R14);BNE('.base_ink')
        LDW(R18);ADDI(3);PEEK();BRA('.old_ink')
        label('.base_ink');LDWI(65535)
        label('.old_ink');STW(R19);BRA('.new_n')
        label('.no_old_n');STW(R14)
        label('.new_n')
        LD(R13);POKE(R9);SUBI(1);BGE('.on_n');LDI(32)
        label('.on_n');STW(R15);LSLW();LDXW(vAC,'noise_xy');STW(R21)
        LD(R15);_SHRIU(1);STW(R16);LSLW(2);ADDW(R16);ADDW(R10);ST(R17+1)
        LD(R15);ANDI(1);BEQ('.left_n');LDI(12)
        label('.left_n');ADDI(232);ST(R17)
        RET()

    def paint_n_pixels():
        nohop();label('paint_n_pixels');PUSH()
        enter()
        MOVW(R17,T3);MOVQB(37,T2);LD(R11);ST(T2+1);LDWI(0x050b);BLIT()
        LD(R11);ADDI(6);ST(R20+1);MOVQW(0,R17)
        LDW(R14);BEQ('.mark_n')
        MOVW(R14,R15);MOVW(R19,T3);CALLI('pt_paint')
        label('.mark_n')
        LDW(R21);BEQ('.end_n');STW(R15)
        LD(R15+1);XORI(64);BEQ('.dark_n')
        LDI(21);BRA('.gray_n')
        label('.dark_n');LDI(42)
        label('.gray_n');STW(T3);CALLI('pt_paint')
        label('.end_n')
        leave()
        POP();RET()

    def panel():
        # Share old and new decimal digits across rows. R16 = changed E bits.
        label('pt_panel');PUSH()
        LDWI('live');DEEKA(R15);LDWI('raw_seen');DEEKA(R12)
        LDWI('e_next');PEEK();STW(R11);LDWI('e_seen');PEEK();XORW(R11);STW(R16)
        LDWI('raw_seen');DOKEA(R15);LDWI('e_seen');POKEA(R11)
        LDW(R12);SUBW(R15);_BNE('.all_rows')
        MOVW(R16,R19);MOVQW(0,R12);_BRA('.row_mask')
        label('.all_rows');MOVQW(7,R19)
        label('.row_mask')
        LDWI(0x100);PEEK();STW(R18)
        for i in range(3):
            LD(R11);ANDI(1<<i);BEQ('.gray'+str(i));LDI(40)
            label('.gray'+str(i));STW(R8+2*i)
        enter()
        LDW(R16);_BEQ('.numbers')
        for i in range(3):
            LD(R16);ANDI(1<<i);_BEQ('.keep_e'+str(i))
            LD(R18);ADDI(110);ST(T3+1)
            LD(R8+2*i);BEQ('.unlit'+str(i));LDI(8)
            label('.unlit'+str(i));ADDI(244);ST(T3)
            LD(R18);ADDI(26+18*i);ST(T2+1);MOVQB(49,T2);LDWI(0x0503);BLIT()
            label('.keep_e'+str(i))
        label('.numbers')
        MOVQB(150,R13)
        label('.digit')
        LDW(R15);_BNE('.significant')
        LDW(R12);_BEQ('.endnum')
        MOVQW(0,R8);MOVQW(0,R9);MOVQW(0,R10)
        label('.significant')
        # For x <= 255, floor(x/10) == (205*x) >> 11 exactly.
        # The product fits in one word. Keep RDIVU for wider periods.
        LD(R15+1);_BNE('.divide')
        LD(R15);SUBI(10);_BLT('.units')
        SUBI(90);_BGE('.wide_byte')
        LDW(R15);LSLW();LDXW(vAC,'decimal_pair');STW(R17)
        LD(R17+1);STW(R15);MOVQB(0,R17+1);_BRA('.draw_digit')
        label('.wide_byte')
        MOVW(R15,R20);LDI(205);MULW(R15);STW(R21)
        LD(R21+1);_SHRIU(3);STW(R15)
        LSLW(2);ADDW(R15);LSLW();STW(R21)
        LDW(R20);SUBW(R21);_BRA('.glyph')
        label('.units')
        LDW(R15);STW(R17);MOVQW(0,R15);LDW(R17);_BRA('.glyph')
        label('.divide')
        LDI(10);RDIVU(R15);STW(R15);LD('sysArgs4')
        label('.glyph')
        LSLW(2);ADDI(200);STW(R17)
        label('.draw_digit')
        for i in range(3):
            LD(R19);ANDI(1<<i);_BEQ('.same_digit'+str(i))
            LD(R18);ADDI(110);ST(T3+1)
            LDW(R17);SUBW(R8+2*i);ST(T3)
            LD(R18);ADDI(26+18*i);ST(T2+1);LD(R13);ST(T2)
            LDWI(0x0503);BLIT()
            label('.same_digit'+str(i))
        LDW(R12);_BEQ('.next_digit')
        LD(R12+1);_BNE('.old_div')
        LD(R12);SUBI(10);_BGE('.old_mul')
        MOVQW(0,R12);_BRA('.next_digit')
        label('.old_mul')
        LD(R12);SUBI(100);_BGE('.old_wide')
        LD(R12);LSLW();LDXW(vAC,'decimal_pair');STW(R21);LD(R21+1);STW(R12);_BRA('.next_digit')
        label('.old_wide')
        LDI(205);MULW(R12);STW(R21)
        LD(R21+1);_SHRIU(3);STW(R12);_BRA('.next_digit')
        label('.old_div')
        LDI(10);RDIVU(R12);STW(R12)
        label('.next_digit')
        LD(R13);SUBI(4);ST(R13)
        LDW(R16);_BNE('.digit')
        LDW(R12);SUBW(R15);_BNE('.digit')
        label('.endnum')
        leave();tryhop(2);POP();RET()

    def scope_wave():
        # Extra, separately budgeted stage for an active E. R8/R9/R22
        # belong to the scheduler. The decoder is one packet ahead, so
        # sample committed A/B/C hardware, never packet or wt_curve.
        label('pt_scope');PUSH()
        LDW(R8);LSLW(2);ADDI(6);ADDWI('live');PEEK();ANDI(4);_BEQ('.wave_exit')
        LD(R8);ADDI(1);ST(R11+1);MOVQB(250,R11)
        DEEKV(R11);STW(R10);LD(R10+1);ANDI(1);_BEQ('.plain_shape')
        # wavX includes both the slot and the phase XOR. The upper
        # octave of a pair uses slot 3. wavA=64 is unity in both slots.
        MOVQB(7,R11+1);LD(R10);SUBI(64);STW(R13)
        # Sample the eight display landmarks through the hardware address XOR.
        MOVIW('wave_bins',R12);MOVQW(R15,R14)
        tryhop(40);label('.read_wave')
        PEEKV(R12);XORW(R10+1);ST(R11);PEEKV(R11);ADDW(R13)
        ADDWI('wave_height');PEEK();POKE(R14)
        INCV(R12);INC(R14);LD(R14);SUBI(R19);BNE('.read_wave')
        _BRA('.samples')
        label('.plain_shape')
        # Slow envelopes modulate a square. Show R13 rather than the
        # carrier, which has no separate envelope table in this mode.
        LDWI(v('live')+3);PEEK();ADDWI('env_offset');PEEK()
        ADDWI('env_icons');STW(T3);MOVQW(R15,T2);COPYN(8)
        label('.samples')
        LDW(R8);LSLW(3)
        ADDWI('wave_cache');STW(R11)
        for j in range(4):
            LDXW(R11,2*j);SUBW(R15+2*j);_BNE('.wave_draw')
        _BRA('.wave_exit')
        label('.wave_draw')
        # Split sampling and painting so neither can occupy two raster
        # slots. The keyboard snapshot is dead after stage 1.
        MOVIW('draw_regs',T2);MOVQW(R15,T3);COPYN(8)
        # Same guard as main() when the plot follows in this tick.
        LDW(R9);SUBI(72);STW(R9)
        LDWI('draw_stage');POKEQ(4);tryhop(2);POP();RET()
        label('.wave_exit')
        LDWI('draw_stage');POKEQ(0);tryhop(2);POP();RET()

    def scope_pixels():
        label('pt_scope_pixels');PUSH()
        LDW(R8);LSLW(3);ADDWI('wave_cache');STW(T2)
        MOVIW('draw_regs',T3);COPYN(8)
        MOVIW('draw_regs',T3);MOVQW(R15,T2);COPYN(8)
        LDWI(0x100);PEEK();STW(R13);ADDI(115);ST(R12+1)
        LD(R8);LSLW(4);ADDW(R8);ADDW(R8);ADDI(26);ADDW(R13);ST(R14+1)
        MOVQB(87,R14);MOVQW(R15,R11);LD(R15);STW(R13)
        enter()
        # One 2x5 BLIT per pair of heights. Zero page staging lets us read wave
        # data above $8000 before selecting the display bank.
        tryhop(60);label('.wave_column')
        LD(R13);LSLW(2);ADDW(R13);STW(R20)
        PEEKV(R11);ST(R13);ADDW(R20);LSLW();ADDI(200);ST(R12)
        MOVW(R12,T3);MOVW(R14,T2);LDWI(0x0502);BLIT()
        INC(R14);INC(R14);INC(R11);LD(R11);SUBI(R19);BNE('.wave_column')
        leave()
        # Release the extra plot guard before timing the next lane.
        # In a forced single-stage call R9 is caller-saved.
        LDW(R9);ADDI(72);STW(R9)
        LDWI('draw_stage');POKEQ(0);tryhop(2);POP();RET()

    def lane():
        label('pt_lane');PUSH()
        LDWI('draw_stage');PEEK();_BEQ('.prepare');SUBI(3);_BEQ('.prepare')
        _BGT('.plot_wave');ADDI(1);_BNE('.resume_lane')
        CALLI('pt_scope');POP();RET()
        label('.plot_wave');CALLI('pt_scope_pixels');POP();RET()
        label('.resume_lane')
        MOVIW('draw_regs',T3);MOVQW(R10,T2);COPYN(24)
        _BRA('.render')
        label('.prepare')
        # Keep R8/R9/R22 for the raster scheduler. Snapshot at commit.
        LDW(R8);LSLW(2);STW(R10);ADDWI('live');ADDI(4);STW(R11)
        LDXW(R11,2);STW(R19);ANDI(16);_BEQ('.no_t')
        LD(R19);ORI(1);ST(R19)
        label('.no_t')
        LD(R19);ANDI(5);ST(R19)
        LDW(R10);LSLW();ADDW(R10);ADDWI('lanes');STW(R10)
        LDXW(R10,8);STW(R20);LDXW(R10,10);STW(R21)
        MOVQW(0,R16);MOVQW(0,R17);MOVQW(0,R18)
        LD(R19);ANDI(1);_BEQ('.noise')
        DEEKV(R11);STW(R12);MOVQW(0,R13);CALLI('pt_pitch');STW(R16)
        label('.noise')
        MOVQB(0,R21+1)
        LDWI(v('live')+3);PEEK();STW(R11);ADDWI('env_row');PEEKA(R20)
        LD(R19);ANDI(4);_BEQ('.compare_lane')
        MOVQW(48,R13);LD(R11);ANDI(11);XORI(10);_BNE('.saw')
        MOVQW(60,R13)
        label('.saw')
        LDWI('live');DEEKA(R12);CALLI('pt_pitch');STW(R18)
        LDWI('scan_level');PEEK();ANDI(8);ST(R21+1)
        label('.compare_lane')
        MOVW(R10,T3);MOVQW(R11,T2);COPYN(10)
        for a,b in [(R11,R16),(R13,R18),(R14,R19),(R15,R20)]:
            LDW(a);SUBW(b);_BNE('.dirty')
        LDXW(R10,10);SUBW(R21);_BNE('.dirty')
        _BRA('.scope_check')
        label('.dirty')
        LD(R14+1);STW(R12);MOVQB(0,R14+1)
        # Bit 1: reuse matching T/E glyphs and waveform.
        LD(R14);XORW(R19);ANDI(255);_BNE('.update_header')
        LDW(R15);SUBW(R20);_BNE('.update_header')
        LD(R14+1);ORI(2);ST(R14+1)
        label('.update_header')
        # Cache three independent shades before mapping the video bank.
        LD(R19+1);ADDI(3);_SHRIU(2);ADDWI('key_level');PEEKA(R10)
        for key,slot,dst in [(R16,None,R10+1),(R18,'shades_e',R15)]:
            LD(key);_BEQ('.tint'+str(key))
            LD(key+1);ANDI(64);_SHRIU(4);ADDW(R10);ANDI(7);STW(T0)
            if slot == 'shades_e':
                LD(T0);ANDI(3);SUBI(3);_BNE('.shade')
                LD(R21+1);_BEQ('.shade');DEC(T0)
                label('.shade')
            if slot: LDW(T0);ADDWI(slot)
            else: LDW(R8);LSLW();LDXW(vAC,'palettes');ADDW(T0)
            PEEKA(dst)
            label('.tint'+str(key))
        LD(R15);ST(R10)
        LDWI('draw_stage');PEEK();_BNE('.render')
        MOVQW(R10,T3);MOVIW('draw_regs',T2);COPYN(24)
        LDWI('draw_stage');POKEQ(1);_BRA('.done')
        label('.render')
        LDW(R8);LSLW(2);STW(T0);LSLW();ADDW(T0);ADDWI('lanes');STW(T2)
        MOVW(R10,R17);MOVQW(R16,T3);COPYN(12)
        # Read the live gate at render time, not when preparation started.
        LDW(R8);ADDWI('n_last');PEEK();_BEQ('.no_overlay')
        SUBI(1);LSLW();LDXW(vAC,'noise_xy')
        label('.no_overlay');STW(R17)
        LD(R19);ANDI(4);_BNE('.keep_wave')
        LDW(R8);LSLW(3);ADDWI('wave_cache');POKEQ(255)
        label('.keep_wave')
        enter()
        # A retained key will be fully overwritten, including shade changes.
        for old,new in [(R11,R16),(R13,R18)]:
            LDW(old);_BEQ('.clear'+str(old))
            SUBW(new);_BEQ('.clear'+str(old))
            MOVW(old,R15);LDWI(65535);STW(T3);CALLI('pt_paint')
            label('.clear'+str(old))
        for key,ink in [(R16,R10+1),(R18,R10)]:
            LD(key);_BEQ('.key'+str(key))
            MOVW(key,R15);LD(ink);STW(T3);CALLI('pt_paint')
            label('.key'+str(key))
        LD(R14+1);ANDI(2);_BNE('.bar')
        # Never overwrite the independently scheduled Nxx strip.
        for x,src,bit in [(33,240,1)]:
            MOVQB(x,T2);LD(R20+1);SUBI(6);ST(T2+1)
            LDWI(0x100);PEEK();ADDI(110);ST(T3+1)
            LD(R19);ANDI(bit);BEQ('.dim'+str(x));LDI(8)
            label('.dim'+str(x));ADDI(src);ST(T3)
            LDWI(0x0503);BLIT()
        LD(R19);ANDI(4);_BNE('.bar')
        # Shared leading slope and shape-specific tail. Keep x=103
        # clear before PERIOD and restrict both copies to five rows.
        LDSB(R20);BLT('.right_icon');LDI(232);BRA('.icon')
        label('.right_icon');LDI(240)
        label('.icon');ST(R11)
        LDWI(0x100);PEEK();STW(R13);ADDI(85);ST(R11+1)
        MOVQB(87,T2);LD(R20+1);SUBI(6);ST(T2+1)
        MOVW(R11,T3);LDWI(0x0508);BLIT()
        MOVQB(95,T2);LD(R20+1);SUBI(6);ST(T2+1)
        LD(R20);ANDI(127);ADDW(R13);ST(R11+1)
        MOVW(R11,T3);LDWI(0x0508);BLIT()
        label('.bar')
        # R12 holds the prior gain. The lane cache now stores E/T ink at +2.
        LD(R19+1);SUBW(R12);_BEQ('.painted')
        # Update only the changed rows of the ten-pixel meter.
        LD(R12);ADDWI('meter_height');PEEK();STW(R12)
        LD(R19+1);ADDWI('meter_height');PEEK();STW(R11)
        LDW(R11);SUBW(R12);_BEQ('.painted');_BLT('.shrink')
        ST(T0+1);LD(R21);STW(T3);_BRA('.meter')
        label('.shrink')
        LDW(R12);SUBW(R11);ST(T0+1);MOVW(R12,R11);MOVQW(0x20,T3)
        label('.meter')
        MOVQB(1,T2);LD(R20+1);ADDI(10);SUBW(R11);ST(T2+1)
        MOVQB(3,T0);LDW(T0);FILL()
        label('.painted')
        leave()
        label('.finished')
        label('.scope_check')
        LDWI('draw_stage');PEEK();XORI(3);_BEQ('.done')
        LD(R19);ANDI(4);_BEQ('.no_scope')
        LDWI('draw_stage');POKEQ(2);_BRA('.done')
        label('.no_scope')
        LDWI('draw_stage');POKEQ(0)
        label('.done')
        tryhop(2);POP();RET()

    code = [('IMPORT', name) for name in ('wave_bins','wave_height','wave_cache','env_icons','env_offset','small_font', 'draw_regs', 'draw_stage', 'raw_seen', 'e_seen', 'n_seen', 'e_next', 'panel_dirty', 'live', 'noise_digits', 'noise_xy', 'n_last', 'ay_note', 'env_row', 'palettes', 'shades_e', 'scan_level',
            'meter_height', 'decimal_pair', 'chop', 'key_xy', 'key_level', 'lanes', 'wt_left', 'wt_mask', 'wt_stride', 'wt_curve')]
    for name, fn in [('pt_panel',panel),('paint_n_pixels',paint_n_pixels),('paint_noise',paint_noise), ('pt_noise',noise), ('dim_noise',dim_noise), ('pt_pitch',pitch), ('pt_paint',paint), ('pt_title', title),('pt_window',window), ('pt_text4',text4), ('pt_box',box),('pt_column',column),('pt_strip',strip),('pt_spare',spare),('pt_refresh',refresh),('pt_lane',lane),('pt_scope',scope_wave),('pt_scope_pixels',scope_pixels),('wt_slice',wt_slice)]:
        code.extend([('EXPORT',name), ('CODE',name,fn), ('PLACE',name,0x0200,0x7fff)])
    module(name='video.s', code=code)

scope()
