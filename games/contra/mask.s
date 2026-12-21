# GT1 stages the title and transparent runs in low RAM. These routines
# execute below $0800 and do not touch the banked C stack during a switch.
def scope():
    def enter():
        MOVIW('SYS_ExpanderControl_v4_40','sysFn')
        LDWI('ctrlBits_v5');PEEK();STW(R23);ANDI(60);ORI(128);SYS(40)

    def leave():
        LDW(R23);SYS(40);RET()

    def load():
        nohop();label('load_art');enter()
        MOVIW(0x0800,T3);MOVIW(0x8000,T2);MOVQB(120,R12)
        label('.load');COPYN(128);COPYN(128);DBNE(R12,'.load')
        if DECKS:
            # The packed pointers select 30 existing 8x8 atlas cells.
            # Expand them before the first title frame while banked.
            MOVIW(0xc4e0,R12);MOVIW(0xf800,R13);MOVQB(30,R14)
            label('.cacheDeck');PEEKV(R12);STW(R15);ANDI(248);ST(T3)
            LD(R15);ANDI(7);LSLW(3);ADDI(0xc8);ST(T3+1);MOVW(R13,T2)
            LDWI(0x0808);BLIT();INC(R12);ADDSV(8,R13);DBNE(R14,'.cacheDeck')
        leave()

    def show():
        nohop();label('show_art');enter()
        if TITLE_LZ:
            LD(R8+1);XORI(128);JEQ(0x809a)
        MOVW(R8,T3);MOVW(R9,T2);MOVQB(120,R12)
        label('.show')
        PEEKV(T3);INCV(T3);STW(R13);ANDI(127);ADDI(1);STW(R14)
        LD(R13);ANDI(128);BEQ('.literal')
        MOVW(T2,R16);MOVW(T3,R15);PEEKV(T3);STW(T3)
        LDW(R14);ADDHI(1);FILL()
        LDW(R16);ADDW(R14);STW(T2);MOVW(R15,T3);INCV(T3);BRA('.end')
        label('.literal');LDW(R14)
        label('.copy');COPY();BNE('.copy')
        label('.end');LD(T2);XORW(R10);BNE('.show')
        LDW(T2);ADDW(R11);STW(T2);DBNE(R12,'.show')
        leave()

    def tile():
        nohop();label('write_tile');enter()
        LDW(R8);ADDWI(0xc200);POKEA(R9)
        leave()

    def paint():
        # The normal bank contains unrolled vCPU7 blitters for the most
        # common poses. COPYN advances T3 across page boundaries. R8 always
        # points into a non-wrapping composition patch on this path.
        nohop();label('paint')
        for address in HOT:
            if address!='torso':LDWI(address);XORW(R9);JEQ('mask%d'%address)
        if BANKED:
            PUSH();LDI(0);JEQ('masked')
        else:
            PUSH();CALLI('masked');POP();RET()

    def compile_mask(address,runs):
        name='mask%s'%address
        data=name+'_pixels'
        pixels=[c for _,row in runs if len(row)>2 for c in row]
        def body():
            nohop();label(name);MOVIW(data,T3)
            for offset,row in runs:
                LDWI(offset);ADDW(R8)
                if len(row)==1:POKEQ(row[0])
                elif len(row)==2:DOKEI(row[0]+256*row[1])
                else:STW(T2);COPYN(len(row))
            if address in STRIDE:
                if STRIDE[address]:
                    LDW(R8);ADDWI(STRIDE[address]);STW(R8)
                LDI(0);JEQ('masktorso')
            else:RET()
        def literals():
            label(data);bytes(*pixels)
        return [('CODE',name,body),('DATA',data,literals,len(pixels),1)]

    def masked():
        nohop();label('masked')
        if RUNS:
            # romPath is in the program bank. Save it before mapping art.
            LDWI('romPath');PEEK();ST(R22)
        enter()
        if BANKED:
            # An ordinary run starts with X < 32. All banked leaf
            # routines start with MOVIW ($b1). The stack stays unmapped.
            PEEKV(R9);XORI(0xb1);BNE('.raw');CALL(R9);BRA('.done')
            label('.raw')
        if RUNS:
            LD(R22);ANDI(64);BEQ('.portable')
            MOVIW(0xfa00,'sysFn');SYS(36)
            MOVIW('SYS_ExpanderControl_v4_40','sysFn');BRA('.done')
            label('.portable')
        MOVW(R9,T3)
        label('.run')
        DEEKV(T3);ADDW(R8);STW(T2);ADDSV(2,T3)
        PEEKV(T3);BEQ('.done');INCV(T3)
        label('.more');COPY();BNE('.more')
        BRA('.run')
        label('.done')
        if BANKED:
            LDW(R23);SYS(40);POP();RET()
        else:leave()

    def smoke():
        # R8 scratch, R9 four packed poses. The compiled masks only
        # touch T2/T3, so all four anchors can share the same base.
        nohop();label('paint_smoke');PUSH();MOVW(R8,R10);MOVIW('cloudOffset',R11)
        label('.next');LD(R9);ANDI(3);BEQ('.skip');STW(R12)
        LSLW();ADDW(R11);DEEK();ADDW(R10);STW(R8)
        LD(R12);XORI(1);BNE('.large')
        if BURSTS[0] in HOT:
            CALLI('mask%d'%BURSTS[0])
        else:
            MOVW(R9,R19);MOVIW(BURSTS[0],R9);CALLI('paint');MOVW(R19,R9)
        BRA('.skip')
        label('.large');XORI(3);BNE('.last')
        if BURSTS[1] in HOT:CALLI('mask%d'%BURSTS[1])
        else:
            MOVW(R9,R19);MOVIW(BURSTS[1],R9);CALLI('paint');MOVW(R19,R9)
        BRA('.skip')
        label('.last')
        if BURSTS[2] in HOT:CALLI('mask%d'%BURSTS[2])
        else:
            MOVW(R9,R19);MOVIW(BURSTS[2],R9);CALLI('paint');MOVW(R19,R9)
        label('.skip');ADDSV(8,R11);LD(R9);LSLW(6);STW(R12);LD(R12+1);ST(R9);BNE('.next')
        POP();RET()

    exports=[('IMPORT','cloudOffset'),('EXPORT','paint_smoke'),('CODE','paint_smoke',smoke),
             ('EXPORT','paint'),('CODE','paint',paint)]
    for address,runs in HOT.items():
        exports.extend(compile_mask(address,runs))
    if RUNS:exports.append(('IMPORT','romPath'))
    for name,fn in [('load_art',load),('show_art',show),('masked',masked),('write_tile',tile)]:
        exports.extend([('EXPORT',name),('CODE',name,fn),('PLACE',name,0x0200,0x6ff)])
    module(name='mask.s',code=exports)
scope()
