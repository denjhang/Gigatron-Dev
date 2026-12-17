# map128k: vCPU normally sees bank 2, video fetches bank 1. Never access
# the C stack or the program bank with bank 1 active.
def scope():
    def enter():
        MOVIW('SYS_ExpanderControl_v4_40','sysFn')
        LDWI('ctrlBits_v5');PEEK();STW(R23);ANDI(60);ORI(64);SYS(40)

    def leave():
        MOVIW('SYS_ExpanderControl_v4_40','sysFn');LDW(R23);SYS(40)

    def direct_icons():
        # Native waveform graphs are static between note on/off edges.
        nohop();label('pt_direct_icons')
        LDWI(v('native_flags')+1);PEEK();STW(R21)
        LDWI('native_seen');PEEK();XORW(R21);STW(R22);_BEQ('.direct_return')
        PUSH();LDWI('native_seen');POKEA(R21)
        for lane in range(3):
            tryhop(50)
            LD(R22);ANDI(1<<lane);BEQ('.no_graph'+str(lane))
            LDWI('sid');PEEK();XORI(lane+1);BEQ('.no_graph'+str(lane))
            LDWI(v('tone_wave')+lane);PEEK();BEQ('.no_graph'+str(lane));STW(R9)
            MOVQW(lane,R8);MOVQB(6,R10);MOVQB(21,R11)
            LD(R21);ANDI(1<<lane);BEQ('.dir_gray'+str(lane))
            MOVQB(5,R10);LDWI(v('lane_colors')+lane);PEEKA(R11)
            label('.dir_gray'+str(lane));LDWI(v('tone_cache')+lane);POKEA(R10)
            CALLI('pt_recolor')
            label('.no_graph'+str(lane))
        POP();label('.direct_return');RET()

    def recolor():
        # Static step 5 and the idle reference have identical geometry.
        # Reuse five page pointers instead of erasing a 12x5 rectangle.
        nohop();label('pt_recolor')
        LDWI(0x100);PEEK();ADDI(26);STW(R12)
        LDW(R8);LSLW(3);ADDW(R8);LSLW();ADDW(R12)
        for i in range(5):
            if i: ADDI(1)
            ST(R12+1+2*i)
        enter()
        LD(R9);XORI(1);BNE('.recolor_tri')
        LD(R11);ST(R11+1);LDW(R11)
        for i in range(5):
            MOVQB(30-2*i,R12+2*i);DOKE(R12+2*i)
        for i in range(1,5):
            MOVQB(31,R12+2*i);LD(R11);POKE(R12+2*i)
        BRA('.recolor_done')
        label('.recolor_tri')
        for i in range(5):
            for x in (26-i,27+i):
                MOVQB(x,R12+2*i);LD(R11);POKE(R12+2*i)
        label('.recolor_done')
        leave();RET()

    def pwm():
        # One 9x5 period after M:. Only repaint the last 12 pixels.
        # Zero is an audible null. Six is the gray inactive reference.
        nohop();label('pt_pwm')
        LDWI(v('sid')+4);PEEK();ADDWI('pwm_step');PEEK();STW(R10)
        LDWI('sid_voice');PEEK();SUBI(1);STW(R8);ADDWI('tone_cache');STW(R11)
        PEEK();ST(R12);SUBW(R10);BEQ('.pwm_skip')
        LDWI('pwm_page');PEEK();BEQ('.uncached_icon');ST(R14+1)
        LDW(R10);ADDWI('pwm_cache');STW(R15);PEEK();BEQ('.store_icon')
        LD(R10);POKE(R11)
        # Contiguous 10x5 images for zero through full and the idle icon.
        LDW(R10);LSLW(2);ADDW(R10);LSLW();ADDI(160);ST(R14)
        LDWI(0x100);PEEK();ADDI(26);STW(R12)
        LDW(R8);LSLW(3);ADDW(R8);LSLW();ADDW(R12);ST(R12+1);MOVQB(22,R12)
        enter()
        MOVW(R12,T2);MOVW(R14,T3);LDWI(0x050a);BLIT()
        leave();RET()
        label('.store_icon')
        # Save the cache entry after the regular renderer finishes. No
        # program-bank accesses during the video-bank transfer.
        LDI(1);POKE(R15)
        LDW(R10);LSLW(2);ADDW(R10);LSLW();ADDI(160);ST(R14)
        LDWI(0x100);PEEK();ADDI(26);STW(R15)
        LDW(R8);LSLW(3);ADDW(R8);LSLW();ADDW(R15);ST(R15+1);MOVQB(22,R15)
        PUSH();ALLOC(-4);LDW(R14);DOKE(vSP);LDW(R15);STXW(vSP,2)
        LDWI('sid_shape');PEEK();STW(R9);CALLI('pt_changed_icon')
        DEEKV(vSP);STW(R8);LDXW(vSP,2);STW(R9);ALLOC(4)
        MOVIW(0x050a,R10);CALLI('pt_strip');POP();RET()
        label('.uncached_icon')
        LDWI('sid_shape');PEEK();STW(R9)
        PUSH();CALLI('pt_changed_icon');POP()
        label('.pwm_skip');RET()

    def icon():
        nohop();label('pt_icon')
        LDW(R10);ADDWI('pwm_step');PEEK();STW(R10)
        LDW(R8);ADDWI('tone_cache');STW(R11);PEEK();ST(R12);SUBW(R10);BEQ('.pwm_done')
        label('pt_changed_icon');LD(R10);POKE(R11);MOVW(R9,R13);LD(R12);ST(R9)
        LDW(R8);ADDWI('lane_colors');PEEKA(R11)
        LD(R10);SUBI(6);BNE('.pwm_color')
        MOVQB(21,R11);MOVQB(5,R10)
        label('.pwm_color')
        LDWI(0x100);PEEK();ADDI(26);STW(R12)
        LDW(R8);LSLW(3);ADDW(R8);LSLW();ADDW(R12);ST(R12+1)
        MOVQB(21,R12);MOVQB(0,R11+1)
        LDW(R13);BEQ('.pulse_icon')
        STW(R8);PUSH();CALLI('pt_wave_icon');POP();RET()
        label('.pulse_icon')
        enter()
        # On the first paint keep M and move the colon over O.
        LD(R9);XORI(255);BNE('.pwm_body')
        MOVW(R12,T2);MOVW(R12,T3);MOVQB(29,T3);MOVQB(17,T2)
        LDWI(0x0504);BLIT()
        label('.pwm_body')
        MOVW(R12,T2);MOVQW(16,T3);LDWI(0x050c);FILL()
        LD(R10);BEQ('.pwm_flat')
        MOVQB(23,T2);LD(R12+1);ST(T2+1);MOVW(R11,T3)
        LD(R10);ADDWI(0x0101);FILL()
        for start in (23,0):
            if start: MOVQB(start,T2)
            else: LD(R10);ADDI(23);ST(T2)
            LD(R12+1);ST(T2+1);MOVW(R11,T3);LDWI(0x0501);FILL()
        label('.pwm_flat')
        LD(R12+1);ADDI(4);ST(R13+1)
        MOVQB(22,R13);MOVW(R13,T2);MOVW(R11,T3);LDWI(0x0102);FILL()
        LD(R10);ADDI(23);ST(T2);LD(R13+1);ST(T2+1);MOVW(R11,T3)
        LDWI(0x0108);SUBW(R10);FILL()
        leave()
        label('.pwm_done');RET()

    def wave_icon():
        # Stage ten y coordinates before selecting video RAM. A changing
        # duty moves the crest, without stretching into the T lamp.
        nohop();label('pt_wave_icon')
        LDW(R8);SUBI(1);STW(R13);LSLW();ADDW(R13);LSLW();ADDW(R10)
        STW(R13);LSLW(2);ADDW(R13);LSLW();ADDWI('sid_icons');STW(T3)
        MOVQW(R14,T2);COPYN(10)
        enter()
        LD(R9);XORI(255);BNE('.wave_body')
        MOVW(R12,T2);MOVW(R12,T3);MOVQB(29,T3);MOVQB(17,T2)
        LDWI(0x0504);BLIT()
        label('.wave_body')
        MOVW(R12,T2);MOVQW(16,T3);LDWI(0x050c);FILL()
        MOVQB(22,R13);MOVQW(R14,R19);MOVQB(10,R20)
        label('.point')
        PEEKV(R19);ADDW(R12+1);ST(R13+1)
        LD(R11);POKE(R13);INC(R13);INC(R19);DBNE(R20,'.point')
        LD(R8);XORI(1);BNE('.end_shape')
        LD(R10);BEQ('.end_shape')
        MOVW(R12,T2);MOVQB(31,T2);MOVW(R11,T3);LDWI(0x0501);FILL()
        label('.end_shape')
        leave();RET()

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
        tryhop(121);label('pt_refresh');PUSH()
        MOVW(R8,R22);MOVQB(3,R22+1);MOVW(R10,R8)
        LD(0x0a);XORI(10);BEQ('.dense')
        LD(0x0b);XORI(246);BNE('.normal')
        # The counter now limits completed lanes. A render or plot can
        # continue after a new deadline check without spending another lane.
        # Leave 80/94 lines in modes 3/2. Late key work may use 24
        # of those lines. Starting a full wave needs 46 extra lines.
        LDW(R9);SUBI(80);BRA('.deadline')
        label('.normal')
        LDW(R9);SUBI(94);BRA('.deadline')
        label('.dense')
        LDW(R9);SUBI(136)
        label('.deadline')
        STW(R9)
        label('.budget')
        # Sample the scanline first. If VSYNC falls between the two loads,
        # an old (late) line on the new frame only shortens the budget.
        LD('videoY');ST(T0)
        LD('frameCount');SUBW(R22);ST(T1);LDSB(T1);_BGT('.stop');BEQ('.current_frame')
        ADDI(1);_BLT('.early')
        LDW(R9);ADDWI(521);BRA('.test')
        label('.current_frame')
        LDW(R9)
        label('.test')
        STW(R10);LD(T0);ANDI(1);BNE('.blank')
        LD(T0);LSLW();ADDI(44);_BRA('.compare_time')
        label('.blank')
        LD(0x0a);XORI(10);BEQ('.credit')
        # In blanking videoY advances by two per line. Count the remaining
        # work conservatively, without charging a full blank up front.
        LD(T0);SUBI(179);ANDI(255);SUBI(37);_BRA('.compare_time')
        label('.credit')
        # In ABC- one blank line provides over three visible lines of
        # work. videoY advances by two from $b3, including the wrap.
        LD(T0);SUBI(179);ANDI(255);STW(T1);_SHRIU(1);ADDW(T1);SUBI(76)
        tryhop(100);label('.compare_time')
        # Keep a pending wave across the tick boundary. Cancel it after
        # two frames without budget so A/B/C keys cannot starve.
        SUBW(R10);STW(T1);ADDI(46);_BLE('.draw')
        LDWI('draw_stage');PEEK();ST(T0);XORI(4);_BEQ('.age')
        LDW(T1);_BLE('.draw');SUBI(24);_BGT('.age')
        LD(0x0a);XORI(10);_BEQ('.age')
        LD(T0);_BEQ('.draw');SUBI(1);_BNE('.age')
        LDWI(v('draw_regs')+9);PEEK();ANDI(2);_BNE('.draw')
        tryhop(98);label('.age')
        LDWI('last_paint');PEEK();STW(T1)
        LD('frameCount');SUBW(T1);ANDI(255);SUBI(2);_BLT('.stop');STW(T1)
        LD(T0);SUBI(2);BLT('.late')
        LDWI('draw_stage');POKEQ(0);BRA('.rotate')
        label('.late')
        LD(0x0a);XORI(10);_BEQ('.stop')
        LDW(T1);SUBI(2);_BLT('.stop')
        # If the previous turn is six frames old, avoid waiting a
        # second time for the matching paint after preparing these keys.
        SUBI(2);_BLT('.draw')
        label('.early');MOVIW(65536-521,T1)
        label('.draw')
        LDWI('last_paint');POKEA('frameCount')
        CALLI('pt_lane');LDWI('draw_stage');PEEK();_BNE('.budget')
        label('.rotate')
        INC(R8);LD(R8);XORI(3);BNE('.more');MOVQB(0,R8)
        label('.more')
        DEC(R22+1);LD(R22+1);_BNE('.budget')
        label('.stop')
        LDW(R8);POP();RET()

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
        # Noise owns the overlay, so only melody paints need the guard.
        label('paint_face')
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
        # No clock reads for unchanged R6. Leave both n_seen and
        # n_last at the displayed pitch when a sweep outruns the raster.
        LDWI(v('live')+2);PEEKA(R11)
        LDWI('n_seen');PEEK();STW(R10);SUBW(R11);ANDI(255);_BEQ('.reuse_n')
        LD('frameCount');SUBW(R8);ST(T0);LDSB(T0);_BLT('.on_time')
        BEQ('.scan');SUBI(1);BGT('.behind');LDW(R9);ADDWI(-521);STW(R9)
        label('.scan')
        LD('videoY');ST(T0);ANDI(1);BNE('.vblank')
        LD(T0);LSLW();ADDI(40);BRA('.elapsed')
        label('.vblank');LD(T0);SUBI(179);ANDI(255);_SHRIU(1)
        label('.elapsed');SUBW(R9);SUBI(91);_BLT('.on_time')
        label('.behind')
        # Only coalesce during an existing burst. A fresh hit gets
        # its new pitch. The live mixer always supplies all gate edges.
        # Bound deferral even under sustained overload.
        LDWI('ticks');PEEK();ANDI(7);_BEQ('.on_time')
        LDWI('n_last');DEEK();_BNE('.reuse_n')
        LDWI(v('n_last')+2);PEEK();_BNE('.reuse_n')
        label('.on_time')
        LD(R11);ADDI(1);STW(R8);CALLI('dim_noise');_BRA('.n_ready')
        label('.reuse_n');LDW(R10);ADDI(1);STW(R8)
        label('.n_ready')
        LDWI(0x100);PEEKA(R10)
        MOVQW(0,R12)
        for i in range(3):
            tag=str(i)
            tryhop(112)
            # Both gated-off sources share a zero comparison. Keep the
            # original T bit available only when N actually needs it.
            LDWI(v('live')+6+4*i);PEEK();ST(R13);ANDI(132);BEQ('.off_n'+tag)
            ANDI(4);BEQ('.have_noise'+tag)
            LD(R12);ORI(1<<i);ST(R12)
            LD(R13);ANDI(128);BEQ('.off_n'+tag)
            label('.have_noise'+tag)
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
            # Recover the old index from the comparison. R10 is the
            # shared page for all three strips, preserved by paint_noise.
            ADDW(R13);STW(R14);LDWI(v('n_last')+i);POKEA(R13)
            LD(R10);ADDI(26+i*18);ST(R11)
            MOVIW(v('lanes')+12*i,R18);CALLI('paint_noise')
            label('.skip_n'+tag)
        LD(R12+1);ANDI(3);BEQ('.no_gate');ST(T2+1)
        # A zero-level T+N lane may leave oscillator four free for
        # the high sweep's companion envelope. Never chop that ramp.
        LDWI(0x4fb);PEEK();ANDI(3);BEQ('.chop_noise')
        MOVQB(0,T2+1);LDI(0);BRA('.quiet_gate')
        label('.chop_noise')
        LDWI(0x4fa);PEEK()
        label('.quiet_gate');ST(T2);LDWI('chop');DOKEA(T2);BRA('.gate_done')
        label('.no_gate');LDWI('chop');DOKEI(0)
        label('.gate_done');MOVQB(0,R12+1)
        # Latch the E lamp and its waveform together on the packet
        # edge. Decimal conversion can wait for the normal panel budget.
        LDWI('e_next');PEEK();XORW(R12);_BEQ('.same_lamps');STW(R16)
        LDWI('e_next');POKEA(R12)
        # A pending sample may predate a new gate. Re-read the committed
        # slot before plotting when any gate changed across the deadline.
        LDWI('draw_stage');PEEK();XORI(4);_BNE('.still_valid')
        LDWI('draw_stage');POKEQ(2)
        label('.still_valid')
        LDWI(0x100);PEEK();STW(R18)
        LDWI(v('live')+3);PEEK();ADDWI('env_row');PEEKA(R15)
        for i in range(3):
            LD(R16);ANDI(1<<i);_BEQ('.keep_lamp'+str(i))
            LDWI(v('wave_cache')+8*i);POKEQ(255)
            LD(R18);ADDI(26+18*i);STW(R20)
            MOVW(R15,R17);LD(R12);ANDI(1<<i);STW(R14);_BNE('.lamp_on'+str(i))
            # The dim reference belongs to the last keyboard snapshot.
            LDWI(v('lanes')+12*i+8);PEEKA(R17)
            label('.lamp_on'+str(i))
            LDWI(0x1fb+256*i);PEEKA(R19)
            CALLI('pt_badge')
            label('.keep_lamp'+str(i))
        label('.same_lamps')
        LDWI('live');DEEKA(R15);LDWI('raw_seen');DEEK();SUBW(R15);_BNE('.raw_change')
        LDWI('e_seen');PEEK();SUBW(R12)
        label('.raw_change');STW(R15);LDWI('panel_dirty');DOKEA(R15)
        if 'pt_small_keys' not in args.opts:
            LDWI('native_mode');PEEK();_BEQ('.pwm_only')
            CALLI('pt_direct_icons')
            label('.pwm_only')
            LDWI('sid');PEEK();_BEQ('.no_pwm')
            CALLI('pt_pwm')
            label('.no_pwm')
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
        LD(R14);BEQ('.new_n')
        SUBI(1);LSLW();LDXW(vAC,'noise_xy');STW(R15)
        LDXW(R18,4);SUBW(R15);BNE('.old_t')
        LDW(R18);ADDI(2);PEEK();BRA('.old_ink')
        label('.old_t')
        DEEKV(R18);SUBW(R15);BNE('.base_ink')
        LDW(R18);ADDI(3);PEEK();BRA('.old_ink')
        label('.base_ink');LDWI(65535)
        label('.old_ink');STW(R19)
        label('.new_n')
        LD(R13);SUBI(1);BGE('.on_n')
        MOVQW(0,R21);MOVQB(232,R17);LD(R10);ADDI(80);ST(R17+1);BRA('.n_pixels')
        label('.on_n');LSLW();STW(R13);LDXW(vAC,'noise_xy');STW(R21)
        # Each pair of periods occupies one five-row strip. Precompute
        # both horizontal offset and relative page in the same word.
        LDW(R13);LDXW(vAC,'noise_tiles');STW(R17)
        LD(R17+1);ADDW(R10);ST(R17+1)
        label('.n_pixels');PUSH()
        enter()
        MOVW(R17,T3);MOVQB(37,T2);LD(R11);ST(T2+1);LDWI(0x050b);BLIT()
        LD(R11);ADDI(6);ST(R20+1)
        LDW(R14);BEQ('.mark_n')
        MOVW(R19,T3);CALLI('paint_face')
        label('.mark_n')
        LDW(R21);BEQ('.end_n');STW(R15)
        LD(R15+1);XORI(64);BEQ('.dark_n')
        LDI(21);BRA('.gray_n')
        label('.dark_n');LDI(42)
        label('.gray_n');STW(T3);CALLI('paint_face')
        label('.end_n')
        leave()
        POP();RET()

    def badge():
        # E and its 16x5 reference wave are one video-bank transaction.
        # R14 is the lamp bit, R17 the shared icon, R20 the VGA page.
        tryhop(192);label('pt_badge');PUSH()
        enter()
        LD(R18);ADDI(110);ST(T3+1);LD(R14);BEQ('.lamp_off');LDI(8)
        label('.lamp_off');ADDI(244);ST(T3);LD(R20);ST(T2+1)
        MOVQB(49,T2);LDWI(0x0503);BLIT()
        LD(R17);ANDI(127);ADDW(R18);ST(R21+1)
        LD(R14);BNE('.lit_wave')
        LDSB(R17);BLT('.rise_gray');LDI(232);BRA('.gray_src')
        label('.rise_gray');LDI(240)
        label('.gray_src');ST(T3);ST(R21)
        LD(R18);ADDI(85);ST(T3+1);_BRA('.halves')
        label('.lit_wave')
        MOVQB(248,T3);MOVQB(248,R21)
        # Short gates may close before the full scope pass. Use the
        # committed positive saw's actual open quarters for the two
        # half-glyphs, even when there is only time for the E lamp.
        LD(R19);XORI(1);BNE('.reference')
        LD(R17);XORI(128+105);BNE('.reference')
        LDWI(0x745);PEEK();BEQ('.closed_head')  # bin 17
        LDI(105);BRA('.head')
        label('.closed_head');LDI(90)
        label('.head');STW(R19);ADDW(R18);ST(T3+1)
        LDWI(0x7d5);PEEK();BNE('.open_tail')   # bin 53
        LDWI(0x791);PEEK();BNE('.fall_tail')   # bin 36
        LDI(90);BRA('.tail')
        label('.fall_tail');LDI(100);BRA('.tail')
        label('.open_tail');LDI(105)
        label('.tail');STW(R17);ADDW(R18);ST(R21+1)
        LD(R19);XORI(105);_BNE('.halves')
        LD(R17);ORI(128);ST(R17);_BRA('.halves')
        label('.reference')
        LDSB(R17);BLT('.rise_lit');LDI(100);BRA('.lit_src')
        label('.rise_lit');LDI(105)
        label('.lit_src');ADDW(R18);ST(T3+1)
        tryhop(98);label('.halves')
        MOVQB(87,T2);LD(R20);ST(T2+1);LDWI(0x0508);BLIT()
        MOVW(R21,T3);MOVQB(95,T2);LD(R20);ST(T2+1);LDWI(0x0508);BLIT()
        LD(R14);BEQ('.badge_end')
        # Rising heads end high. Tail starts high for rows 95 and 100.
        LD(R17);ANDI(127);SUBI(95);BLT('.low_start');SUBI(5);BGT('.low_start')
        LDSB(R17);BLT('.badge_end');BRA('.connect')
        label('.low_start');LDSB(R17);BGE('.badge_end')
        label('.connect')
        MOVQB(95,T2);LD(R20);ST(T2+1);MOVQW(51,T3);LDWI(0x0501);FILL()
        label('.badge_end');leave();POP();RET()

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
        LD(R8);ADDI(1);ST(R11+1);MOVQB(250,R11)
        DEEKV(R11);STW(R10);LD(R10+1);ANDI(1);_BEQ('.plain_shape')
        # wavX includes both the slot and the phase XOR. The upper
        # octave of a pair uses slot 3. wavA=64 is unity in both slots.
        MOVQB(7,R11+1);LD(R10);ADDWI(v('wave_height')-64);STW(R13)
        # R13 already includes the height table base and the wavA bias.
        # Sample the eight display landmarks through the hardware address XOR.
        for j,n in enumerate((0,10,17,27,36,46,53,63)):
            tryhop(24)
            LD(R10+1);XORI(4*n);ST(R11);PEEKV(R11);ADDW(R13)
            PEEKA(R15+j)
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
        LDWI('draw_stage');POKEQ(4);tryhop(2);POP();RET()
        label('.wave_exit')
        LDWI('draw_stage');POKEQ(0);tryhop(2);POP();RET()

    def scope_pixels():
        label('pt_scope_pixels');PUSH()
        LDW(R8);LSLW(3);ADDWI('wave_cache');STW(T2)
        MOVIW('draw_regs',T3);COPYN(8)
        MOVIW('draw_regs',T3);MOVQW(R15,T2);COPYN(8)
        LDWI(0x100);PEEK();STW(R13);ADDI(115);ST(R12+1)
        LD(R8);LSLW(3);ADDW(R8);LSLW();ADDI(26);ADDW(R13);ST(R14+1)
        # BLIT clobbers T2/T3. R15..R18 keep all eight heights in zero page.
        enter()
        for j in range(8):
            tryhop(36)
            a=R15+max(0,j-1)
            LD(a);LSLW(2);ADDW(a);ADDW(R15+j);LSLW();ADDI(200);ST(T3)
            LD(R12+1);ST(T3+1);LD(R14+1);ST(T2+1);MOVQB(87+2*j,T2)
            LDWI(0x0502);BLIT()
        leave()
        LDWI('draw_stage');POKEQ(0);tryhop(2);POP();RET()

    def lane():
        label('pt_lane');PUSH()
        LDWI('draw_stage');PEEK();_BEQ('.prepare');SUBI(3);_BEQ('.prepare')
        _BGT('.check_lamp');ADDI(1);_BNE('.resume_lane')
        label('.check_lamp')
        # A deferred snapshot must never light a released envelope.
        LDW(R8);LSLW(2);ADDWI(v('live')+6);PEEK();ANDI(4);_BEQ('.no_scope')
        LDWI('draw_stage');PEEK();XORI(4);_BEQ('.plot_wave')
        CALLI('pt_scope');POP();RET()
        label('.plot_wave');CALLI('pt_scope_pixels');POP();RET()
        label('.resume_lane')
        MOVIW('draw_regs',T3);MOVQW(R10,T2);COPYN(24)
        _BRA('.render')
        label('.prepare')
        MOVW(T1,R17)
        # Keep R8/R9/R22 for the raster scheduler. Snapshot at commit.
        LDW(R8);LSLW(2);STW(R10);ADDWI(v('live')+4);STW(R11)
        LDXW(R11,2);STW(R19);ANDI(16);_BEQ('.no_t')
        LD(R19);ORI(1);ST(R19)
        label('.no_t')
        LD(R19);ANDI(5);ST(R19)
        LDW(R10);LSLW();ADDW(R10);ADDWI('lanes');STW(R10)
        LDXW(R10,8);STW(R20);LDXW(R10,10);STW(R21)
        MOVQW(0,R16);MOVQW(0,R18)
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
        # Reuse a static T lamp and an unchanged shared R13 icon.
        LD(R14);XORW(R19);ANDI(1);_BNE('.update_header')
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
        # ABC- already reserves a lane turn in the player. Paint its
        # fresh keys now instead of spilling and rereading 24 bytes.
        LD(0x0a);XORI(10);_BEQ('.render')
        LDWI('draw_stage');PEEK();_BNE('.render')
        # R17 saves the signed scanline difference before COPYN.
        # Finish fresh keys now if there is enough time for both stages.
        LDW(R17);ADDI(46);_BLE('.render')
        MOVQW(R10,T3);MOVIW('draw_regs',T2);COPYN(24)
        LDWI('draw_stage');POKEQ(1);_BRA('.done')
        label('.render')
        LDW(R8);LSLW();ADDW(R8);LSLW(2);ADDWI('lanes');STW(T2)
        MOVW(R10,R17);MOVQW(R16,T3);COPYN(12)
        # Read the live gate at render time, not when preparation started.
        LDW(R8);ADDWI('n_last');PEEK();_BEQ('.no_overlay')
        SUBI(1);LSLW();LDXW(vAC,'noise_xy')
        label('.no_overlay');STW(R17)
        # Only update a dim icon. Never overwrite an E edge with the
        # older flags saved during keyboard preparation.
        LDW(R8);LSLW(2);ADDWI(v('live')+6);PEEK();ANDI(4);ADDW(R14+1);ST(R14+1)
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
        LD(R14+1);ANDI(4);_BNE('.bar')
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

    code = [('IMPORT', name) for name in ('ticks','last_paint','wave_height','wave_cache','env_icons','env_offset','small_font', 'draw_regs', 'draw_stage', 'raw_seen', 'e_seen', 'n_seen', 'e_next', 'panel_dirty', 'live', 'noise_digits', 'noise_tiles', 'noise_xy', 'n_last', 'ay_note', 'env_row', 'palettes', 'shades_e', 'scan_level',
            'meter_height', 'decimal_pair', 'chop', 'key_xy', 'key_level', 'lanes')]
    if 'pt_small_keys' not in args.opts:
        code.extend([('IMPORT','pwm_cache'), ('IMPORT','pwm_page'), ('IMPORT','native_mode'), ('IMPORT','native_flags'), ('IMPORT','native_seen'), ('IMPORT','tone_wave'), ('CODE','pt_direct_icons',direct_icons),
                     ('CODE','pt_recolor',recolor), ('PLACE','pt_recolor',0x0200,0x7fff),
                     ('IMPORT','sid_shape'), ('IMPORT','sid_voice'), ('IMPORT','tone_cache'), ('EXPORT','pt_icon'), ('IMPORT','sid_icons'),
                     ('CODE','pt_wave_icon',wave_icon), ('PLACE','pt_wave_icon',0x0200,0x7fff),
                     ('IMPORT','pwm_step'), ('IMPORT','sid'), ('IMPORT','lane_colors'), ('EXPORT','pt_pwm'),
                     ('CODE','pt_icon',icon), ('PLACE','pt_icon',0x0200,0x7fff), ('CODE','pt_pwm',pwm), ('PLACE','pt_pwm',0x0200,0x7fff)])
    for name, fn in [('pt_badge',badge),('pt_panel',panel),('paint_noise',paint_noise), ('pt_noise',noise), ('dim_noise',dim_noise), ('pt_pitch',pitch), ('pt_paint',paint), ('pt_title', title),('pt_window',window), ('pt_text4',text4), ('pt_box',box),('pt_column',column),('pt_strip',strip),('pt_spare',spare),('pt_refresh',refresh),('pt_lane',lane),('pt_scope',scope_wave),('pt_scope_pixels',scope_pixels)]:
        code.extend([('EXPORT',name), ('CODE',name,fn), ('PLACE',name,0x0200,0x7fff)])
    module(name='video.s', code=code)

scope()
