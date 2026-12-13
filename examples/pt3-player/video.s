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

    def spare():
        # Return true only if at least 184 lines remain before the deadline.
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

    def lane():
        # One lane per opportunity, using committed wavA/key, never the next
        # decoded note. The high byte of a stored key coordinate is its color.
        label('pt_lane');PUSH()
        LD(R8);ADDI(1);ST(R9+1);MOVQB(250,R9)
        PEEKV(R9);STW(R11);LDI(127);SUBW(R11);STW(R11)
        LDXW(R9,2);STW(R12);_BNE('.audible')
        MOVQW(0,R11)
        label('.audible')
        LD(R12+1);STW(R13)
        LD(R12);STW(R14);LDW(R13);LSLW(7);ADDW(R14);STW(R14)
        LD(R13);SUBI(4);_BGE('.larger')
        LDW(R14);ADDWI('pitch_lo');_BRA('.position')
        label('.larger')
        SUBI(28);_BGE('.top')
        LDW(R14);_SHRIU(3);ADDWI('pitch_mid');_BRA('.position')
        label('.top')
        LDW(R14);_SHRIU(6);ADDWI('pitch_hi')
        label('.position')
        PEEK();LSLW();LDXW(vAC,'key_xy');STW(R15)
        LDWI('last_gain');ADDW(R8);STW(R17);PEEK();STW(R20);LDW(R11);POKE(R17)
        LDW(R8);LSLW();LDXW(vAC,'palettes');STW(R10);ADDW(R11);PEEKA(R16)
        LDW(R10);ADDW(R20);PEEKA(R21)
        LDWI('lane_colors');ADDW(R8);PEEKA(R22)
        LDWI('key_state');STW(R17);LDW(R8);LSLW();ADDW(R17);STW(R17);DEEKA(R18)
        LDW(R15);DOKE(R17);SUBW(R18);_BNE('.changed')
        # Same key: don't flash its base color or even switch banks on a hold.
        LDW(R11);SUBW(R20);_BEQ('.done')
        MOVQW(0,R18);LD(R16);XORW(R21);ANDI(255);_BNE('.changed')
        MOVQW(0,R15)
        label('.changed')
        LDWI('lane_pages');ADDW(R8);PEEKA(R19+1)
        MOVQB(0,R19)
        enter()
        for key, clear, end in [(R18,True,'.paint'), (R15,False,'.meter')]:
            LD(key);_BEQ(end);ST(T2)
            LD(key+1);_BNE(end+'Black')
            LD(R19+1);ADDI(6);ST(T2+1)
            if clear: MOVQW(0x3f,T3)
            else: LD(R16);STW(T3)
            LDWI(0x0402);FILL();_BRA(end)
            label(end+'Black')
            LD(R19+1);ST(T2+1)
            if clear: MOVQW(0,T3)
            else: LD(R16);STW(T3)
            LDWI(0x0602);FILL()
            label(end)
        # Paint only [min(old,new), max(old,new)), in a fixed lane color.
        LDW(R11);SUBW(R20);_BEQ('.painted');_BLT('.shrink')
        STW(R13);LD(R22);STW(T3);LDW(R20);_BRA('.bar')
        label('.shrink')
        LDW(R20);SUBW(R11);STW(R13);MOVQW(0x20,T3);LDW(R11)
        label('.bar')
        ADDI(43);ST(T2);LD(R19+1);SUBI(5);ST(T2+1)
        LD(R13);ADDHI(3);FILL()
        label('.painted')
        leave()
        label('.done')
        tryhop(2);POP();RET()

    code = [('IMPORT', name) for name in ('pitch_lo', 'pitch_mid', 'pitch_hi',
            'key_xy', 'key_state', 'palettes', 'lane_pages', 'last_gain', 'lane_colors')]
    for name, fn in [('pt_box',box),('pt_column',column),('pt_strip',strip),('pt_spare',spare),('pt_lane',lane)]:
        code.extend([('EXPORT',name), ('CODE',name,fn), ('PLACE',name,0x0200,0x7fff)])
    module(name='video.s', code=code)

scope()
