# map128k: vCPU normally sees bank 2, video fetches bank 1. Never access
# the C stack or the program bank with bank 1 active.
def scope():
    def enter():
        MOVIW('SYS_ExpanderControl_v4_40','sysFn')
        LDWI('ctrlBits_v5');PEEK();STW(R23);ANDI(60);ORI(64);SYS(40)

    def leave():
        MOVIW('SYS_ExpanderControl_v4_40','sysFn');LDW(R23);SYS(40)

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
        LDW(R9);SUBI(72);BRA('.deadline')
        label('.reserve')
        LD(0x0a);XORI(10);BEQ('.dense')
        LDW(R9);SUBI(215);BRA('.deadline')
        label('.dense')
        LDW(R9);SUBI(136)
        label('.deadline')
        STW(R9)
        label('.budget')
        # Sample the scanline first. If VSYNC falls between the two loads,
        # an old (late) line on the new frame only shortens the budget.
        LD('videoY');ST(T0)
        LD('frameCount');SUBW(R22);ST(T1);LDSB(T1);BGT('.stop');BEQ('.current_frame')
        # Before the deadline frame, a full vertical blank yields extra
        # vCPU slots in ABC-. Don't credit a partial blank or mode 2/3.
        ADDI(1);BLT('.draw');LDW(R9);BGE('.draw');ADDI(105);BLT('.prior')
        LD(0x0a);XORW(0x0c);ANDI(255);BEQ('.prior')
        LDW(R9);ADDI(64);BGE('.draw');ADDWI(521);BRA('.test')
        label('.prior')
        LDW(R9);ADDWI(521);BRA('.test')
        label('.current_frame')
        LDW(R9)
        label('.test')
        STW(R10);LD(T0);ANDI(1);BNE('.blank')
        LD(T0);LSLW();ADDI(44);BRA('.compare_time')
        label('.blank')
        LD(0x0a);XORW(0x0c);ANDI(255);BNE('.credit')
        LDI(41);BRA('.compare_time')
        label('.credit')
        # In ABC- one blank line provides over three visible lines of
        # work. videoY advances by two from $b3, including the wrap.
        LD(T0);SUBI(179);ANDI(255);STW(T1);_SHRIU(1);ADDW(T1);SUBI(76)
        label('.compare_time')
        # Grant the shorter slot only for preparation or an update
        # that reuses the header (saved R14 high byte at offset 9).
        SUBW(R10);BLE('.draw');SUBI(50);BGT('.stop')
        LDWI('wt_left');PEEK();BNE('.stop')
        LD(0x0a);XORI(10);BEQ('.stop')
        LDWI('draw_stage');PEEK();BEQ('.draw')
        LDWI('draw_regs');ADDI(9);PEEK();ANDI(2);BEQ('.stop')
        label('.draw')
        LDWI('wt_left');PEEK();BEQ('.piano');XORI(72);BEQ('.piano')
        CALLI('wt_slice');LD(R10);BEQ('.stop');BRA('.more')
        label('.piano')
        CALLI('pt_lane');LDWI('draw_stage');PEEK();BNE('.more')
        INC(R8);LD(R8);XORI(3);BNE('.more');MOVQB(0,R8)
        label('.more')
        DBNE(R22+1,'.budget')
        label('.stop')
        LDW(R8);POP();RET()

    def wt_slice():
        # Eight adjacent samples. The gate is constant within each slice.
        nohop();label('wt_slice')
        LDWI('wt_left');PEEK();SUBI(8);STW(R10);LDWI('wt_left');POKEA(R10)
        LDW(R10);LSLW(2);ADDWI(0x701);STW(R11)
        LDWI('wt_mask');PEEK();BEQ('.on');ANDW(R10);BNE('.on')
        for i in range(8):
            LDI(0);POKE(R11);ADDSV(4,R11)
        RET()
        label('.on')
        LDWI('wt_curve');DEEKA(R12);LDWI('wt_stride');PEEK();STW(R13)
        LDW(R10);MULW(R13);ANDI(63);STW(R14)
        MOVQB(8,R15)
        label('.copy')
        LDW(R14);ADDW(R12);PEEK();POKE(R11);ADDSV(4,R11)
        LDW(R14);ADDW(R13);ANDI(63);STW(R14);DBNE(R15,'.copy')
        RET()

    def pitch():
        # R12 = AY period. R13 subtracts octaves for the envelope divider.
        nohop();label('pt_pitch')
        LDW(R12);BNE('.nz');MOVQW(1,R12)
        label('.nz')
        LD(R12+1);BNE('.wide')
        LD(R12);ST(R12+1);MOVQB(0,R12);BRA('.norm')
        label('.wide')
        LDW(R13);ADDI(96);STW(R13)
        label('.norm')
        # Most AY periods are below 4096. Normalize one nibble at
        # once, then at most three individual shifts remain.
        LD(R12+1);SUBI(16);BGE('.bit')
        LDW(R12);LSLW(4);STW(R12);LDW(R13);SUBI(48);STW(R13)
        label('.bit')
        LDW(R12);BLT('.note');LSLW();STW(R12)
        LDW(R13);SUBI(12);STW(R13);BRA('.bit')
        label('.note')
        LD(R12+1);SUBI(128);ADDWI('ay_note');PEEK();SUBW(R13)
        label('.low')
        BGT('.high');ADDI(12);BRA('.low')
        label('.high')
        SUBI(84);BLE('.ok');ADDI(72);BRA('.high')
        label('.ok')
        ADDI(84);LSLW();LDXW(vAC,'key_xy');RET()

    def paint():
        # R15 xy, T3 ink. Negative ink restores the key face.
        nohop();label('pt_paint')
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
        # Each changed gate uses one 11x5 copy and two 2-pixel writes.
        # Independent of deferred tone/envelope paint, even on a one-tick hit.
        nohop();label('pt_noise')
        # No calls or bank switches on the common unchanged path.
        PUSH()
        LDWI(v('live')+2);PEEK();ADDI(1);STW(R8)
        for i in range(3):
            LDWI(v('live')+6+4*i);PEEK();ANDI(128);BEQ('.off_n'+str(i))
            LDW(R8)
            label('.off_n'+str(i))
            STW(R13);LDWI(v('n_last')+i);PEEK();SUBW(R13);BEQ('.skip_n'+str(i))
            MOVIW(v('n_last')+i,R9)
            LDWI(0x100);PEEK();STW(R10);ADDI(26+i*18);STW(R11)
            CALLI('paint_noise')
            label('.skip_n'+str(i))
        POP();RET()

    def paint_noise():
        nohop();label('paint_noise')
        PEEKV(R9);BEQ('.clear_n');SUBI(1);ADDWI('noise_x');PEEK()
        label('.clear_n');ST(R14)
        LD(R13);POKE(R9);SUBI(1);BGE('.on_n');LDI(32)
        label('.on_n');STW(R15);ADDWI('noise_x');PEEKA(R14+1)
        LD(R15);_SHRIU(1);STW(R16);LSLW(2);ADDW(R16);ADDW(R10);ST(R17+1)
        LD(R15);ANDI(1);BEQ('.left_n');LDI(12)
        label('.left_n');ADDI(232);ST(R17)
        enter()
        MOVW(R17,T3);MOVQB(37,T2);LD(R11);ST(T2+1);LDWI(0x050b);BLIT()
        LD(R11);ADDI(16);ST(R18+1)
        LD(R14);BEQ('.mark_n');ST(R18);LDWI(0x1010);DOKE(R18)
        label('.mark_n')
        LD(R14+1);BEQ('.end_n');ST(R18);LDWI(0x2a2a);DOKE(R18)
        label('.end_n')
        leave()
        RET()

    def number():
        nohop();label('pt_number')
        LD(R20+1);SUBI(6);ST(R13+1);MOVQB(134,R13)
        MOVW(R13,T2);MOVQB(200,T3);LDWI(0x100);PEEK();ADDI(110);ST(T3+1)
        LDWI(0x0514);BLIT()
        LDW(R12);BEQ('.endnum');MOVQB(150,R13)
        label('.digit')
        LDI(10);RDIVU(R12);STW(R12);LD('sysArgs4');LSLW(2);ADDI(160);ST(T3)
        LDWI(0x100);PEEK();ADDI(110);ST(T3+1)
        MOVW(R13,T2);LDWI(0x0504);BLIT()
        LD(R13);SUBI(4);ST(R13);LDW(R12);BNE('.digit')
        label('.endnum')
        RET()

    def lane():
        label('pt_lane');PUSH()
        LDWI('draw_stage');PEEK();_BEQ('.prepare');SUBI(3);_BEQ('.prepare')
        MOVIW('draw_regs',T3);MOVQW(R10,T2);COPYN(24)
        LDWI('draw_stage');PEEK();XORI(2);_BEQ('.digits')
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
        MOVQB(105,R20);MOVQB(0,R21+1)
        LD(R19);ANDI(4);_BEQ('.compare_lane')
        LDWI('live');ADDI(3);PEEK();STW(R11);ADDWI('env_row');PEEKA(R20)
        MOVQW(48,R13);LD(R11);ANDI(11);XORI(10);_BNE('.saw')
        MOVQW(60,R13)
        label('.saw')
        LDWI('live');DEEKA(R12);CALLI('pt_pitch');STW(R18)
        LDWI('scan_level');PEEK();ANDI(8);ST(R21+1)
        label('.compare_lane')
        # A slide can change P without changing the nearest piano key.
        LDW(R8);LSLW();ADDWI('shown_period');STW(R11)
        MOVQW(0,R12);LD(R19);ANDI(4);_BEQ('.number')
        LDWI('live');DEEKA(R12)
        label('.number')
        DEEKV(R11);SUBW(R12);_BEQ('.unchanged_p');INC(R17)
        label('.unchanged_p')
        MOVW(R10,T3);MOVQW(R11,T2);COPYN(10)
        for a,b in [(R11,R16),(R13,R18),(R14,R19),(R15,R20)]:
            LDW(a);SUBW(b);_BNE('.dirty')
        LDXW(R10,10);SUBW(R21);_BNE('.dirty')
        LD(R17);_BEQ('.done')
        # Period-only slide: preserve the displayed keys and queue digits.
        LDWI('live');DEEKA(R15);LDWI(v('draw_regs')+10);DOKEA(R15);_BRA('.queue_digits')
        label('.dirty')
        LD(R14+1);ST(R12);LD(R17);ST(R14+1);MOVQB(0,R17)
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
        MOVQW(0,R15);LD(R19);ANDI(4);_BEQ('.prepared')
        LDWI('live');DEEKA(R15)
        label('.prepared')
        LDWI('draw_stage');PEEK();_BNE('.render')
        MOVQW(R10,T3);MOVIW('draw_regs',T2);COPYN(24)
        LDWI('draw_stage');POKEQ(1);_BRA('.done')
        label('.render')
        LDW(R8);LSLW(2);STW(T0);LSLW();ADDW(T0);ADDWI('lanes');STW(T2)
        MOVQW(R16,T3);COPYN(12)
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
        for x,src,bit in [(33,220,1),(49,224,4)]:
            MOVQB(x,T2);LD(R20+1);SUBI(6);ST(T2+1)
            LDWI(0x100);PEEK();ADDI(110);ST(T3+1)
            LD(R19);ANDI(bit);BEQ('.dim'+str(x));LDI(8)
            label('.dim'+str(x));ADDI(src);ST(T3)
            LDWI(0x0503);BLIT()
        MOVQB(87,T2);LD(R20+1);SUBI(6);ST(T2+1)
        LD(R20);ANDI(127);STW(R11);LDWI(0x100);PEEK();ADDW(R11);ST(T3+1)
        LDSB(R20);BLT('.right_icon');LDI(232);BRA('.icon')
        label('.right_icon');LDI(242)
        label('.icon');ST(T3);LDWI(0x050a);BLIT()
        label('.bar')
        # R12 holds the prior gain in the retired noise-key slot.
        LD(R19+1);SUBW(R12);_BEQ('.painted')
        MOVQB(1,T2);LD(R20+1);ST(T2+1);MOVQW(0x20,T3);LDWI(0x0a03);FILL()
        LD(R19+1);_BEQ('.painted');LSLW(2);STW(R11);LD(R19+1);ADDW(R11);ADDI(31);_SHRIU(5);STW(R11)
        MOVQB(1,T2);LD(R20+1);ADDI(10);SUBW(R11);ST(T2+1);LD(R21);STW(T3)
        LD(R11);ST(T0+1);MOVQB(3,T0);LDW(T0);FILL()
        label('.painted')
        leave()
        LDWI('draw_stage');PEEK();XORI(3);_BEQ('.force')
        LD(R14+1);ANDI(1);_BEQ('.finished')
        label('.queue_digits');LDWI('draw_stage');POKEQ(2);_BRA('.done')
        label('.force')
        MOVQW(0,R15)
        label('.digits')
        LDW(R8);LSLW();ADDWI('shown_period');DOKEA(R15)
        MOVW(R15,R12);enter();CALLI('pt_number');leave()
        label('.finished')
        LDWI('draw_stage');PEEK();XORI(3);_BEQ('.done')
        LDWI('draw_stage');POKEQ(0)
        label('.done')
        tryhop(2);POP();RET()

    code = [('IMPORT', name) for name in ('draw_regs', 'draw_stage', 'shown_period', 'live', 'noise_x', 'n_last', 'ay_note', 'env_row', 'palettes', 'shades_e', 'scan_level',
            'key_xy', 'key_level', 'lanes', 'wt_left', 'wt_mask', 'wt_stride', 'wt_curve')]
    for name, fn in [('paint_noise',paint_noise), ('pt_noise',noise), ('pt_number',number), ('pt_pitch',pitch), ('pt_paint',paint), ('pt_title', title), ('pt_box',box),('pt_column',column),('pt_strip',strip),('pt_spare',spare),('pt_refresh',refresh),('pt_lane',lane),('wt_slice',wt_slice)]:
        code.extend([('EXPORT',name), ('CODE',name,fn), ('PLACE',name,0x0200,0x7fff)])
    module(name='video.s', code=code)

scope()
