# vCPU7 on stock 128K7S8. Both combat buffers and all visible scanlines
# stay below $8000, including when the sprite or audio bank is selected.
def scope():
    def enter(bank):
        MOVIW('SYS_ExpanderControl_v4_40','sysFn');LDWI(bank);SYS(40)

    def leave():
        LDWI(0x7c);SYS(40);RET()

    def silence_wave():
        nohop();label('silence_wave')
        MOVIW(0x700,T2);MOVQB(8,R10)
        label('.loop')
        for _ in range(8):
            LDI(32);POKE(T2);ADDSV(4,T2)
        DBNE(R10,'.loop');RET()

    def sync_wave():
        nohop();label('sync_wave')
        # Enter the polling loop on a visible scan. Joining it partway
        # through $bd lets MOVIW spill onto $bf, one channel too late.
        label('.visible');LD(9);ANDI(1);BNE('.visible')
        label('.wait');LD(9);XORI(0xbd);BNE('.wait')
        # Set the channel and its matching partial sum atomically.
        # The previous channel phase otherwise leaves a 4-line impulse.
        MOVIW(0x6201,2)
        # The interpreter can yield between the comparison and MOVIW.
        # If videoY advanced, the channel must have advanced with it.
        label('.phase');LD(2);XORI(3);BNE('.phase')
        LD(9);XORI(0xc1);BNE('.visible')
        LDWI(0x1fd);POKEQ(4);RET()

    def load():
        nohop();label('load_art')
        enter(0xbc)
        MOVIW(0x0800,T3);MOVIW(0x8000,T2);MOVQB(120,R12)
        label('.load');COPYN(128);COPYN(128);DBNE(R12,'.load')
        leave()

    def load_more():
        nohop();label('load_more')
        enter(0xbc)
        MOVIW(0x0800,T3);MOVIW(0xf800,T2);MOVQB(8,R12)
        label('.extra');COPYN(128);COPYN(128);DBNE(R12,'.extra')
        leave()

    def background():
        nohop();label('background')
        enter(0xbc)
        LDW(R10);BNE('.dst');LDWI(0x0800)
        label('.dst');STW(T2)
        label('.run')
        PEEKV(R8);ST(R11+1);ANDI(63);ST(R11);INCV(R8)
        # Zero-length run escapes to a byte count and true six-bit colour.
        LD(R11);BNE('.base')
        LD(R11+1);BEQ('.literal')
        XORI(128);BEQ('.advance_row')  # $80 keeps the other ceiling intact.
        # $40 repeats one whole 160-pixel row. Skip the sprite cache.
        LDW(T2);ADDHI(255);STW(T3);COPYN(80);COPYN(80);BRA('.advance_row')
        label('.literal')
        PEEKV(R8);ST(R11);INCV(R8);PEEKV(R8);STW(T3);INCV(R8);BRA('.span')
        label('.base');LD(R11+1);ANDI(192);BEQ('.color')
        XORI(64);BEQ('.single');XORI(192);BEQ('.blue')
        LDI(63);BRA('.color')
        label('.single');LD(R11);STW(T3);MOVQB(1,R11);BRA('.span')
        label('.blue');LDI(56)
        label('.color');STW(T3);label('.span');MOVW(T2,R12)
        LD(R11);ADDHI(1);FILL()
        LD(R11);ADDW(R12);STW(T2)
        LD(T2);XORI(160);BNE('.run')
        label('.advance_row');MOVQB(0,T2);INC(T2+1);DBNE(R9,'.run')
        # The SD version stages its table in the unused second fighter
        # buffer. Keep the black table active until the first complete
        # frame is ready. The non-SD path still requests immediate display.
        LDW(R10);BEQ('.direct')
        LD(R10+1);XORI(8);BNE('.staged')
        MOVIW(0x5000,T2);BRA('.table')
        label('.direct');MOVIW(0x100,T2)
        label('.table');MOVQB(120,R12)
        label('.pages');PEEKV(R8);DOKE(T2);INCV(R8);ADDSV(2,T2);DBNE(R12,'.pages')
        label('.staged')
        leave()

    def paint():
        nohop();label('paint')
        # A clear high bit selects the guard running atlas in bank 2.
        MOVIW('SYS_ExpanderControl_v4_40','sysFn')
        LDW(R9);BLT('.normal')
        ADDWI(0x8000);STW(R9);LDWI(0xbc);BRA('.select')
        label('.normal');LDWI(0xfc)
        label('.select');SYS(40)
        DEEKV(R9);STW(R9);BEQ('.done')
        DEEKV(R9);STW(R14);ADDSV(2,R9)
        LD(R14);ADDW(R10);ST(T2+1)
        MOVQB(128,T3+1)
        label('.strip')
        DEEKV(R9);STW(R11);ADDSV(2,R9)
        PEEKV(R9);ST(R12);INCV(R9)
        label('.row')
        PEEKV(R11);ST(R15);INCV(R11)
        LD(R15);ADDHI(130);PEEK();ST(R13);BEQ('.skip')
        LD(R15);ADDHI(129);PEEK();ADDW(R8);ST(T2)
        # Transparent strips also cross the other actor during combat.
        label('.quad')
        PEEKV(R11);BEQ('.gap');ST(T3);ANDI(192);BNE('.masked');COPYN(4)
        label('.next');INCV(R11);DBNE(R13,'.quad')
        label('.skip')
        INC(T2+1);DBNE(R12,'.row');DBNE(R14+1,'.strip')
        label('.done');leave()
        label('.gap');ADDSV(4,T2);BRA('.next')
        label('.masked')
        for i in range(4):
            skip='.through%d'%i
            PEEKV(T3);BEQ(skip);POKE(T2)
            label(skip);INC(T2)
            if i<3:INC(T3)
        BRA('.next')

    def copy_fighter():
        nohop();label('copy_fighter')
        MOVW(R8,T2);MOVW(R9,T3);COPYN(16);RET()

    def short_wave():
        nohop();label('short_wave')
        # Park on quiet slot zero before writing the next pulse. An
        # earlier PCM cue can leave the cursor inside slots 1..32.
        LDWI(0x1ff);POKEQ(0)
        enter(0xbc)
        MOVIW(0x704,R9);MOVQB(4,R10)
        label('.short')
        for _ in range(8):
            PEEKV(R8);POKE(R9);INCV(R8);ADDSV(4,R9)
        DBNE(R10,'.short')
        LDWI(0x7c);SYS(40)
        label('.safe')
        LD(9);ANDI(1);BNE('.begin')
        LD(9);SUBI(180);BGE('.safe')
        label('.begin')
        LDWI(0x1fd);POKEQ(4);RET()

    def samples():
        nohop();label('play_samples')
        enter(0xbc)
        MOVW(R10,R14);MOVIW(0x700,R10);MOVQB(2,R11)
        label('.pcm_wait')
        LDWI(0x1ff);PEEK();XORW(R10);ANDI(128);BEQ('.pcm_wait')
        LD(R9);BEQ('.blank')
        LD(R14);BNE('.voice')
        MOVQB(4,R12)
        label('.sample')
        for _ in range(8):
            PEEKV(R8);POKE(R10);INCV(R8);ADDSV(4,R10)
        DBNE(R12,'.sample')
        MOVQB(7,R10+1);DEC(R9);BRA('.pcm_wait')
        label('.voice')
        MOVQB(8,R12)
        label('.four')
        for j in range(3):
            PEEKV(R8);ST(R15);ANDI(63);POKE(R10);INCV(R8);ADDSV(4,R10)
            LD(R15);ADDHI(128);PEEK()
            if j:ADDW(R13)
            if j<2:LSLW(2);STW(R13)
        POKE(R10);ADDSV(4,R10)
        DBNE(R12,'.four')
        MOVQB(7,R10+1);DEC(R9);BRA('.pcm_wait')
        label('.blank')
        MOVQB(32,R12)
        label('.padding')
        LDI(32);POKE(R10);ADDSV(4,R10);DBNE(R12,'.padding')
        MOVQB(7,R10+1);DBNE(R11,'.pcm_wait')
        leave()

    def video_table():
        nohop();label('video_table')
        MOVIW(0x100,T2);MOVW(R8,T3);COPYN(120);COPYN(120);RET()

    def stamp():
        nohop();label('stamp')
        MOVW(R8,T2);MOVW(R9,T3);LDW(R10);XORI(88);ADDWI(-256);BNE('.rect')
        COPYN(88);RET()
        label('.rect');LDW(R10);BLIT();RET()

    def fill():
        nohop();label('fill')
        MOVW(R8,T2);MOVW(R9,T3);LDW(R10);FILL();RET()

    code=[]
    for name,fn in [('silence_wave',silence_wave),('short_wave',short_wave),('play_samples',samples),('sync_wave',sync_wave),('load_art',load),('load_more',load_more),('background',background),('paint',paint),
                    ('copy_fighter',copy_fighter),('video_table',video_table),('stamp',stamp),('fill',fill)]:
        code.extend([('EXPORT',name),('CODE',name,fn)])
        if fn in (load,load_more,background,paint,samples,short_wave):code.append(('PLACE',name,0x200,0x6ff))
    module(name='display.s',code=code)
scope()
