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
        # Copy both 12-column masks out of the program bank before switching.
        # Update the cache in the same batch; C may cancel between batches.
        nohop();label('pt_title')
        MOVW(R10,T3);MOVQW(R16,T2);COPYN(12)
        MOVW(R9,T3);MOVQW(R10,T2);COPYN(12)
        MOVQW(R16,T3);MOVW(R9,T2);COPYN(12)
        enter()
        MOVIW('SYS_VDrawBits_134','sysFn')
        MOVQW(R10,R22);MOVQW(R16,R9)
        label('.compare')
        PEEKV(R22);STW(T0);PEEKV(R9);ST('sysArgs2');SUBW(T0);BEQ('.unchanged')
        MOVIW(0x3f10,'sysArgs0');MOVW(R8,'sysArgs4');SYS(134)
        label('.unchanged')
        INCV(R8);INCV(R22);INCV(R9);LD(R9);SUBI(R22);BNE('.compare')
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
        LD(0x0a);XORI(10);BEQ('.dense')
        LDW(R9);SUBI(84);BRA('.deadline')
        label('.dense')
        LDW(R9);SUBI(146)
        label('.deadline')
        STW(R9)
        label('.budget')
        LD('frameCount');SUBW(R22);ST(T0);LDSB(T0);BGT('.stop');BEQ('.current_frame')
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
        STW(R10);LD('videoY');ST(T0);ANDI(1);BNE('.blank')
        LD(T0);LSLW();ADDI(44);BRA('.compare_time')
        label('.blank')
        LD(0x0a);XORW(0x0c);ANDI(255);BNE('.credit')
        LDI(41);BRA('.compare_time')
        label('.credit')
        # In ABC- one blank line provides over three visible lines of
        # work. videoY advances by two from $b3, including the wrap.
        LD(T0);SUBI(179);ANDI(255);STW(T1);_SHRIU(1);ADDW(T1);SUBI(76)
        label('.compare_time')
        SUBW(R10);BGT('.stop')
        label('.draw')
        LDWI('wt_left');PEEK();BEQ('.piano');XORI(72);BEQ('.piano')
        CALLI('wt_slice');BRA('.more')
        label('.piano')
        CALLI('pt_lane');INC(R8);LD(R8);XORI(3);BNE('.more');MOVQB(0,R8)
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

    def lane():
        # R8 = lane; keep R9/R22 free for the deadline loop. Read the
        # oscillator that was committed, not the next decoded packet.
        label('pt_lane');PUSH()
        LD(R8);ADDI(1);ST(R13+1);MOVQB(250,R13)
        PEEKV(R13);STW(R11);LDI(127);SUBW(R11);STW(R11)
        LDXW(R13,2);STW(R12);_BNE('.audible')
        MOVQW(0,R11)
        label('.audible')
        # R17..21 = previous step, xy, gain/shade, color/page, palette.
        LDW(R8);LSLW(2);ADDW(R8);LSLW();ADDWI('lanes');STW(R10);STW(T3)
        MOVQW(R17,T2);COPYN(10)
        LDW(R12);SUBW(R17);_BNE('.pitch')
        LD(R19);SUBW(R11);_BEQ('.done')
        MOVW(R18,R15);_BRA('.gain')
        label('.pitch')
        LDWI(0);STW(R15);LDW(R12);_BEQ('.gain')
        # The GT low byte only has 7 bits. Encoded key + low byte is
        # exactly 2*step, so one shift both unpacks and selects the bucket.
        LD(R12+1);SUBI(4);_BGE('.larger')
        LD(R12);ADDW(R12);_SHRIU(1);ADDWI('pitch_lo');_BRA('.position')
        label('.larger')
        SUBI(28);_BGE('.top')
        LD(R12);ADDW(R12);_SHRIU(4);ADDWI('pitch_mid');_BRA('.position')
        label('.top')
        LD(R12);ADDW(R12);_SHRIU(7);ADDWI('pitch_mid');PEEK();ADDI(36)
        STW(R15);SUBI(84);_BLE('.unfold');ADDI(72);_BRA('.xy')
        label('.unfold')
        LDW(R15);_BRA('.xy')
        label('.position')
        PEEK();label('.xy');LSLW();LDXW(vAC,'key_xy');STW(R15)
        label('.gain')
        LD(R11);ST(R16);LD(R15+1);ANDI(64);ADDW(R11);ADDW(R21);PEEKA(R16+1)
        LDW(R10);DOKEA(R12);ADDI(2);DOKEA(R15);ADDI(2);DOKEA(R16)
        LDW(R15);SUBW(R18);_BNE('.changed')
        LD(R19);SUBW(R11);_BEQ('.done')
        MOVQW(0,R18);LD(R16+1);XORW(R19+1);ANDI(255);_BNE('.changed')
        MOVQW(0,R15)
        label('.changed')
        LD(R19);STW(R14)
        enter()
        for key, clear, end in [(R18,True,'.paint'), (R15,False,'.meter')]:
            LD(key);_BEQ(end);ST(T2)
            LD(R20+1);ST(T2+1)
            if not clear: LD(R16+1);STW(T3)
            LD(key+1);XORI(64);_BEQ(end+'Black')
            if clear: MOVQW(0x3f,T3)
            LD(key+1);_BNE(end+'Full')
            # The preceding black key owns the top left column.
            INC(T2);LDWI(0x0601);FILL()
            LD(key);ST(T2);LD(R20+1);ADDI(6);ST(T2+1)
            LDWI(0x0402);FILL();_BRA(end)
            label(end+'Full')
            LDWI(0x0a02);FILL();_BRA(end)
            label(end+'Black')
            # Two columns leave no room for side borders. Keep both end caps.
            INC(T2+1)
            if clear: MOVQW(0,T3)
            LDWI(0x0402);FILL()
            label(end)
        # Paint only [min(old,new), max(old,new)), in a fixed lane color.
        LDW(R11);SUBW(R14);_BEQ('.painted');_BLT('.shrink')
        STW(R13);LD(R20);STW(T3);LDW(R14);_BRA('.bar')
        label('.shrink')
        LDW(R14);SUBW(R11);STW(R13);MOVQW(0x20,T3);LDW(R11)
        label('.bar')
        ADDI(43);ST(T2);LD(R20+1);SUBI(5);ST(T2+1)
        LD(R13);ADDHI(3);FILL()
        label('.painted')
        leave()
        label('.done')
        tryhop(2);POP();RET()

    code = [('IMPORT', name) for name in ('pitch_lo', 'pitch_mid',
            'key_xy', 'lanes', 'wt_left', 'wt_mask', 'wt_stride', 'wt_curve')]
    for name, fn in [('pt_title', title), ('pt_box',box),('pt_column',column),('pt_strip',strip),('pt_spare',spare),('pt_refresh',refresh),('pt_lane',lane),('wt_slice',wt_slice)]:
        code.extend([('EXPORT',name), ('CODE',name,fn), ('PLACE',name,0x0200,0x7fff)])
    module(name='video.s', code=code)

scope()
