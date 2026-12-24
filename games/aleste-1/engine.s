# Portable paths adapted from Contra Plus P9 (6163c15), campaign.s and score.s.
# Bank 2 holds art and effects. Bank 3 holds the score and a clean scroll strip.
def scope():
    def workspace():
        label('soundZp');label('keep');space(1);label('shift');space(1)
        label('fxState');space(4)
        label('irqzp');space(2)
        for key in ('gameFrame','pad','startSerial','fireSerial','used','romPath','shadow','toggleSerial','pending','songReq','ticks','edges'):
            label(key);space(1)

        label('irqMask');space(1)
        label('irqBank');space(1)
        label('irqKey');space(2)
        label('irqGain');space(1)
        label('extraArms');space(1)

    def install():
        nohop();label('audio_start')
        MOVQB(0,'irqMask');LDWI('vIRQ_v5');DOKEI('music_irq')
        LDI(255);ST('frameCount');ST('soundTimer');RET()

    def irq():
        # Do not clobber a suspended COPY, BLIT or SYS_Runs.
        nohop();label('music_irq')
        z=v('irqzp')
        LDI(255);ST('frameCount');ST('soundTimer');INC('gameFrame')
        # Odd stride visits all 64 masks and preserves the waveform selector.
        LDWI(0x4fb);PEEK();ADDI(31*4);ST(z);LDWI(0x4fb);POKEA(z)
        LD('buttonState');XORI(255);STW(z)
        LD('pad');XORW(z);ANDW(z);ST(z+1);ANDI(16);BEQ('.fire')
        INC('startSerial')
        label('.fire');LD(z+1);ANDI(128);BEQ('.toggle')
        INC('fireSerial')
        label('.toggle');LD(z+1);ANDI(64);BEQ('.pad');INC('toggleSerial')
        label('.pad');LD(z+1);ORW('edges');ST('edges');LD(z);ST('pad')
        LD('irqMask');JNE('fx_mix')
        label('irqExit');LDWI(0x400);LUP(0)

    def switch(bank):
        MOVIW('SYS_ExpanderControl_v4_40','sysFn')
        LDWI('ctrlBits_v5');PEEK();ANDI(60);ORI(bank*64);SYS(40)

    def stage():
        nohop();label('stage')
        switch(2)
        MOVIW(0x1000,T3);MOVIW(0x8000,T2);MOVQB(68,R12)
        label('.seed');COPYN(128);COPYN(128);DBNE(R12,'.seed')
        MOVQB(8,R12)
        label('.seedTail');COPYN(128);MOVQB(0,T3);INC(T3+1);DBNE(R12,'.seedTail')
        switch(1);RET()

        label('unpacked');LD(R9);XORI(7);JNE('cacheSheet')
        switch(1);PUSH();CALLI('prepare_flames');POP();LDI(0);JEQ('cacheSheet')

    def bank_copy():
        # Called from bank 1 with a common-RAM source or destination.
        nohop();label('bank_copy')
        MOVIW('SYS_ExpanderControl_v4_40','sysFn')
        LDWI('ctrlBits_v5');PEEK();ANDI(60);ORW(R11);SYS(40)
        MOVW(R8,T2);MOVW(R9,T3);LDW(R10)
        label('.copyBank');COPY();BNE('.copyBank')
        switch(1);RET()

    def scene():
        nohop();label('scene')
        LDW(R8);BNE('.art')
        switch(3);MOVIW(0xbc00,R8);BRA('.decode')
        label('.art');switch(2)
        label('.decode')
        MOVW(R8,T3);MOVIW(0x1000,T2)
        # P9 SYS_Unpack adds four clocks to the exit refresh on this
        # Compact revision. Use the portable decoder during transitions.
        label('.token');PEEKV(T3);JEQ('unpacked');INCV(T3);STW(R14)
        SUBI(64);BLT('.lit');SUBI(64);BGE('.near')
        ADDI(68);STW(R14)
        PEEKV(T3);ST(R15);INCV(T3);PEEKV(T3);ST(R15+1);INCV(T3)
        LDI(0);JEQ('copyMatch')
        label('.near');LD(R14);ANDI(7);ST(R15+1)
        PEEKV(T3);ST(R15);INCV(T3);INCV(R15)
        LD(R14);LSLW(5);STW(R14);LD(R14+1);SUBI(13);STW(R14)
        LDI(0);JEQ('copyMatch')
        label('.lit');LDW(R14)
        label('.raw');COPY();BNE('.raw');BRA('.token')

    def more():
        nohop();label('copyMatch');MOVW(T3,R16);LDW(T2);SUBW(R15);STW(T3);LDW(R14)
        label('.ref');COPY();BNE('.ref')
        MOVW(R16,T3);LDI(0);JEQ('.token')
        label('cacheSheet');switch(3)
        MOVIW(0x1000,T3);MOVIW(0xbc00,T2);MOVQB(53,R12)
        label('.cache');COPYN(128);COPYN(128);DBNE(R12,'.cache')
        switch(1);RET()

    def flames():
        # Expand the title palette once before publishing the menu.
        # The decoded clean sheet in bank 3 is 112 bytes per row.
        nohop();label('prepare_flames')
        MOVIW(0x1000+12*112,R8);MOVIW(0x1000+34*112,R9)
        MOVIW(0x1000+48*112,R10)
        label('.heat')
        PEEKV(R8);STW(R11);BEQ('.staticColor');SUBI(32);BGE('.staticColor')
        for i in range(3):
            LDW(R11);ADDWI('heat'+str(i));PEEK();ST(R12)
            LDW(R9)
            if i:ADDHI(i*7)
            POKEA(R12)
        BRA('.advanceHeat')
        label('.staticColor');LDW(R9);POKEA(R11);ADDHI(7);POKEA(R11);ADDHI(7);POKEA(R11)
        label('.advanceHeat');INCV(R8);INCV(R9);LDW(R9);SUBW(R10)
        BNE('.heat');RET()

    def wings():
        # T3 is just past the 112-pixel centre. Continue the phone tile
        # across both gutters using the stage's vertical seam offset.
        nohop();label('wings')
        MOVW(T3,R14)
        LDW(T3);SUBI(112);SUBW(R15);STW(T3);ADDWI(0x4400);BGE('.right')
        LDW(T3);ADDWI(119*112);STW(T3)
        label('.right');COPYN(24)
        MOVQB(0,T2)
        LDW(R14);SUBI(24);ADDW(R15);STW(T3);ADDWI(0x0ff0);BLT('.left')
        LDW(T3);ADDWI(-119*112);STW(T3)
        label('.left');COPYN(24);MOVW(R14,T3);RET()

    def refill():
        nohop();label('refill');PUSH();MOVW(R11,R15)
        switch(3)
        MOVW(R8,T2);MOVW(R9,T3)
        label('.in');COPYN(112)
        LDW(R15);BLT('.narrow');CALLI('wings')
        label('.narrow');MOVQB(24,T2);LDW(T2);ADDHI(255);STW(T2)
        LDW(T3);SUBI(224);STW(T3);ADDWI(0x4400);BGE('.more')
        MOVIW(0xefa0,T3)
        label('.more');DBNE(R10,'.in')
        switch(1);POP();RET()

    # As in P9, keep the four live records in zero page. Most ticks
    # need only advance one gate and one gain cursor.
    def lane():
        nohop();label('new_note')
        label('.read');DEEKV(R16);STW(R8);BEQ('.mute')
        DEEKV(R8);BNE('.note')
        ADDSV(2,R8);DEEKV(R8);DOKE(R16);BRA('.read')
        label('.mute');MOVQB(127,R14);RET()
        label('.note');STW(T3);LDW(R16);ADDI(4);STW(T2);COPYN(8)
        ADDSV(2,R8);LDW(R8);DOKE(R16)
        LDW(R16);ADDI(6);PEEK();ANDI(1);BEQ('.loaded')
        MOVQB(13,'pending');LDW(R16);ADDI(6);POKEQ(0)
        label('.loaded');LDI(1);RET()

    def pair(start):
        def play():
            nohop();label('pair'+str(start))
            for i in (start,start+1):
                tags=['.'+s+str(i) for s in ('advance','read','play','gain','positive','key','next')]
                advance,read,play,gain,positive,key,nxt=tags
                b=v('lanes')+12*i
                addr=(i+1)*256+250
                LDW(b+4);BEQ(read)
                LD(b+2);BEQ(advance)
                STW(R14);LD(b+3);ADDW(R14);ST(b+3);SUBI(255);BLE(play)
                label(advance);LDW(b+4);SUBI(1);STW(b+4);BNE(play)
                label(read);MOVQW(b,R16)
                MOVW('vLR',R19);CALLI('new_note');MOVW(R19,'vLR')
                LDW(b);BEQ(key)
                # GT keys fit in 15 bits. Only vibrato uses a bank pointer.
                label(play);PEEKV(b+8);ST(R14);ANDI(128);BNE(gain)
                INCV(b+8);BRA('.pitch'+str(i))
                label(gain);LD(R14);ANDI(127);ST(R14)
                label('.pitch'+str(i));LDW(b+10);BGE(key)
                LDSB(b+7);BGE(positive);LDI(0)
                label(positive);LSLW();ADDW(b+10);DEEK();STW(R15);BNE('.vib'+str(i))
                MOVQB(127,R14)
                label('.vib'+str(i));INC(b+7);LD(b+7);XORI(8);BNE('.vkey'+str(i))
                MOVQB(0,b+7)
                label('.vkey'+str(i));LDW(R15)
                label(key);STW(R15)
                if i:
                    LD('irqMask');ANDI(1<<i);BNE(nxt)
                LDWI(addr);POKEA(R14);ADDI(2);DOKEA(R15)
                label(nxt)
            RET()
        return play

    def music():
        nohop();label('play_tick');PUSH()
        switch(3)
        LD('songReq');BEQ('.current')
        SUBI(1);LSLW(4);ADDHI(128);STW(T3)
        MOVQW('lanes',T2);MOVQB(4,R18)
        label('.reset');COPYN(4);MOVQW(0,R14);LDW(T2);DOKEA(R14)
        ADDSV(8,T2);DBNE(R18,'.reset')
        # The first gameplay shot can already be running by the time
        # the stage music starts. Only synchronous requests reset it here.
        MOVQB(0,'songReq');LD('irqMask');BNE('.current');MOVQB(0,v('fxState')+2)
        label('.current')
        CALLI('pair0');CALLI('pair2')
        switch(1)
        LD('irqMask');BNE('.finished')
        CALLI('fx_mix')
        label('.finished');INC('ticks');POP();RET()

    def mix():
        # The game feeds one SMS FX row per retrace. In Sound Test the
        # sequencer calls the same mixer synchronously. An IRQ may land in
        # COPY, BLIT or a Flight slice: touch neither sysArgs nor vLR/T2/T3.
        nohop();label('fx_mix')
        f=v('fxState')
        LD('pending');ORW(f+2);ANDI(255);BNE('.fx')
        LD('irqMask');BEQ('.syncExit');MOVQB(128,'irqMask');LDI(0);JEQ('irqExit')
        label('.fx')
        LDW('sysFn');STW('irqzp')
        LDWI('ctrlBits_v5');PEEK();ST('irqBank')
        LDWI('SYS_ExpanderControl_v4_40');STW('sysFn')
        LD('irqBank');ANDI(60);ORI(128);SYS(40)
        LD('pending');BEQ('.continue')
        SUBI(1);LSLW(2);ADDHI(128);STW(f)
        ADDI(2);DEEK();STW(f+2);DEEKV(f);STW(f)
        MOVQB(0,'pending')
        label('.continue')
        LD('irqMask');BEQ('.sync');LD(f+3);ST('irqMask')
        label('.sync')
        DEEKV(f);STW('irqKey');LDW(f);ADDI(2);STW(f);PEEKV(f);ST('irqGain');INCV(f)
        LD(f+3);ANDI(2);BEQ('.third');LDWI(0x2fa);BRA('.write')
        label('.third');LDWI(0x3fa)
        label('.write');POKEA('irqGain');ADDI(2);DOKEA('irqKey')
        PEEKV(f);ST('irqGain');INCV(f);XORI(255);BEQ('.endFx')
        DEEKV(f);STW('irqKey');LDW(f);ADDI(2);STW(f)
        LDWI(0x4fa);POKEA('irqGain');ADDI(2);DOKEA('irqKey')
        label('.endFx');DEC(f+2)
        LD('irqBank');SYS(40);LDW('irqzp');STW('sysFn')
        LD('irqMask');JNE('irqExit')
        label('.syncExit');RET()

    def features():
        nohop();label('features')
        for i,b in enumerate(b'GTR\x01'):
            LDWI(0x09f0+i)
            # Keep the same instruction width and sprite addresses in both
            # builds. A zero signature always selects the portable renderer.
            if STANDARD_ONLY:LDI(0)
            else:LUP(0)
            XORI(b);BNE('.stock')
        # Legacy Compact advertises $ff. The lower capability bits alone
        # cannot identify a ROM with the matching compiled sprite masks.
        LDWI(0x09f4);LUP(0);XORI(255);BEQ('.compact')
        XORI(249);BNE('.stock')
        for i,b in enumerate([70,2]+FLIGHT_TAG):
            LDWI(0x09f5+i);LUP(0)
            if i==1: ANDI(254)
            XORI(b);BNE('.stock')
        MOVQB(6,'romPath')
        # Patch only the CALLI operand at startup. ABI 2 keeps its own blitter.
        LDWI(0x09f6);LUP(0);XORI(3);BNE('.noMove');LDWI(v('.swapCall')+1);DOKEI('fastSwap')
        label('.noMove');RET()
        label('.compact');MOVQB(255,'romPath');RET()
        label('.stock');MOVQB(0,'romPath')
        # Patch the full-shot JEQ once. Its operand is the vPC before
        # the fetch, with the two-byte increment confined to the low byte.
        target=v('stock_round')
        LDWI(v('.roundJump')+1);DOKEI((target&0xff00)|((target-2)&255));RET()

    def rotate():
        nohop();label('map_rows')
        LD('romPath');ANDI(2);BEQ('.loop')
        MOVIW(0x7008,T2);LD(R8);LSLW(8);ADDI(16);STW(T3)
        MOVIW(0xf100,'sysFn');SYS(64);BNE('.end')
        label('.loop')
        MOVIW(0x110,T2);LD(R8);LSLW();STW(R10)
        ADDWI('ringTable');STW(T3);LDI(224);SUBW(R10)
        label('.suffix');COPY();BNE('.suffix')
        MOVIW('ringTable',T3);LDW(R10);BEQ('.end')
        label('.prefix');COPY();BNE('.prefix')
        label('.end');RET()

    def erase():
        nohop();label('erase');PUSH()
        label('.previous');LD('used');XORW('keep');ANDI(255);BEQ('.erased')
        LD('used')
        SUBI(2);ST('used');STW(R16)
        LDXW(R16,'saved');BEQ('.previous');STW(T2);LDI(0);STXW(R16,'saved')
        LD(T2+1);SUBI(58);BGT('.seam')
        LDXW(R16,'patches');STW(T3)
        LDXW(R16,'extent');BLIT();BRA('.previous')
        label('.seam');MOVW(T2,R14);LDXW(R16,'extent');STW(R15)
        CALLI('restore_patch');BRA('.previous')
        label('.erased');POP();RET()

    # One slot per actor. Remove other old patches only when either
    # rectangle intersects them. Higher slots were painted last.
    def ready():
        nohop();label('ready');PUSH()
        MOVQW(0,R16);MOVIW(0x0e0e,R11)
        LD(R8);ST(R12)
        LD('shift');ADDW(R9);SUBI(112);BGE('.nearby');ADDI(112)
        label('.nearby');ADDI(16);ST(R12+1)
        LDWI('saved');DEEK();STW(R14);SUBW(R12);STW(R15)
        ADDWI(0x0804);STW(R17);LDWI(0xf0f8);ANDW(R17);BNE('.bothPoses')
        LDSB(R15);BGE('.dx');INC(R15+1);LD(R14);ST(R12)
        LDI(0);SUBW(R15);ANDI(255)
        label('.dx');ADDI(14);ST(R11)
        LDSB(R15+1);BGE('.dy');LD(R14+1);ST(R12+1);LDI(0);SUBW(R15+1);ANDI(255)
        label('.dy');ADDI(14);ST(R11+1);CALLI('uncover');POP();RET()
        label('.bothPoses');CALLI('uncover')
        LDWI('saved');DEEK();STW(R12);BEQ('.armed')
        CALLI('uncover')
        label('.armed');POP();RET()

    def swap():
        # Only ABI 3 redirects the CALLI in stamp, once at boot.
        nohop();label('fastSwap')
        LD(R16);ADDI(2);ST('used');PUSH()
        LDXW(R16,'patches');STW(T3);LD('shift');ST(R10)
        MOVIW(0xfa00,'sysFn');SYS(36);BEQ('.classic');BLT('.sweep')
        SUBI(1);JEQ('.hold');SUBI(1);JEQ('.safe')
        POP();MOVW(T3,T2);MOVW(R8,T3);ADDSV(2,R9)
        LDI(0);JEQ('.nativePaint')
        label('swap');LD(R16);ADDI(2);ST('used');PUSH()
        label('.classic')
        # Find patches covering the new position. The old position is
        # handled by retire, including transitive overlaps.
        LD(R16);BNE('.ordinary')
        LDWI('saved');DEEK();BEQ('.clean');STW(R12);MOVIW(0x0e0e,R11)
        LDI(0);JEQ('.blitOld')
        label('.ordinary')
        MOVW(R8,R12);DEEKV(R9);STW(R11)
        LDXW(R16,'saved');BEQ('.first')
        STW(R14);SUBW(R8);STW(R15)
        # A projectile in the same column sweeps a single vertical
        # interval. Handle width/height changes on the general path.
        LD(R15);BNE('.general')
        LD(R15+1);SUBI(16);BGE('.general')
        LDXW(R16,'extent');XORW(R11);BNE('.twice')
        LD(R11+1);ADDW(R15+1);ST(R11+1);BRA('.sweep')
        label('.general');LDW(R15)
        # Small translations of an unchanged box need one layer scan.
        ADDWI(0x100c);STW(R17);LDWI(0xe0e0);ANDW(R17);BNE('.twice')
        LDXW(R16,'extent');XORW(R11);BNE('.twice')
        LDSB(R15);BGE('.width');INC(R15+1);LD(R14);ST(R12)
        LDI(0);SUBW(R15);ANDI(255)
        label('.width');ADDW(R11);ST(R11)
        LDSB(R15+1);BGE('.height');LD(R14+1);ST(R12+1);LDI(0);SUBW(R15+1);ANDI(255)
        label('.height');ADDW(R11+1);ST(R11+1)
        LD(R11);SUBI(32);BGT('.wideMove')
        label('.sweep');CALLI('uncover')
        LDXW(R16,'saved');STW(R12);LDXW(R16,'extent');STW(R11)
        LDI(0);JEQ('.blitOld')
        label('.wideMove');MOVW(R8,R12);DEEKV(R9);STW(R11)
        label('.twice');CALLI('uncover');LDI(0);JEQ('.retireOld')
        label('.first');CALLI('uncover')
        label('.clean');POP();RET()

    def retire():
        nohop();label('retire');PUSH();label('.retireOld')
        LDXW(R16,'saved');STW(R12);LDXW(R16,'extent');STW(R11);CALLI('uncover')
        label('.blitOld')
        LD(R16);BEQ('.safe')
        LD('shift');STW(R18);LD(R12+1);SUBW(R18);SUBI(16)
        BGE('.logical');ADDI(112)
        label('.logical');LSLW();ADDI(16);STW(R17)

        # If pilot preparation lands in vertical blank, the outgoing
        # table will be scanned once more before we can switch it. Keep
        # intersecting actors alive for that scan.
        LD('used');BNE('.replaceNow')
        # Near the bottom let the outgoing scan reach Y=210 before
        # uncovering. Flight can still start its row switch at Y=232.
        # Stock defers this case until after the row switch.
        LD(R17);SUBI(176);BLT('.belowCap');LDI(210-184)
        label('.belowCap');ADDI(184);STW(R17)
        label('.lastLook');LD('videoY');ANDI(1);BNE('.lastLook')
        LD('videoY');SUBW(R17);BLT('.lastLook');BRA('.safe')
        label('.replaceNow');LD(R16);SUBI(20);BLT('.spriteWait')
        SUBI(6);BGE('.downWait')
        # A shot removed by a lower layer cannot be repainted until
        # the painter reaches its slot. Give it an extra scan margin.
        MOVIW(106+256*134,R18);LD('used');SUBW(R16);BLE('.hold')
        MOVIW(37+256*65,R18);LD('romPath');XORI(6);BEQ('.hold')
        MOVIW(54+256*84,R18);BRA('.hold')
        label('.downWait')
        # A pellet uncovered by another sprite waits for its own pass.
        MOVIW(76+256*88,R18);LD('used');SUBW(R16);BLE('.hold')
        MOVIW(26+256*40,R18);BRA('.hold')
        label('.spriteWait');LD(R16);SUBI(4);BLT('.guard')
        SUBI(8);BGE('.guard')
        LD('used');SUBW(R16);JLE('wait_upper')
        LD(R11+1);SUBI(16);BGT('.largeWait')
        LD(R12+1);SUBI(111);BGT('.seamWait')
        LDI(0);JEQ('small_ship')
        # Flight ABI 2 and 3 draw across the wrap in one pass.
        # Legacy Compact uses the portable window.
        label('.seamWait');MOVIW(72+256*106,R18);LD('romPath');XORI(6);BEQ('.hold')
        MOVIW(105+256*139,R18);BRA('.hold')
        label('.largeWait');MOVIW(80+256*136,R18);LD('romPath');XORI(6);BEQ('.hold')
        MOVIW(110+256*166,R18);BRA('.hold')
        label('.guard');MOVIW(64+256*96,R18)
        label('.hold');CALLI('watch_beam')
        label('.safe')
        MOVW(R12,T2);LDI(0);STXW(R16,'saved')
        LD(T2+1);ADDW(R11+1);ANDI(255);SUBI(128);BGT('.restoreSeam')
        LDXW(R16,'patches');STW(T3)
        LDW(R11);BLIT();POP();RET()
        label('.restoreSeam');MOVW(T2,R14);MOVW(R11,R15)
        CALLI('restore_patch');POP();RET()

    def wait_upper():
        # An enemy removed by another enemy must wait for both draws.
        nohop();label('wait_upper')
        MOVIW(162+256*218,R18);LDI(0);JEQ('.hold')
        label('small_ship');LD('shadow');BEQ('.stock_ship')
        MOVIW(52+256*86,R18);LDI(0);JEQ('.hold')
        # Short, non-wrapping ships only. Hold through the last row
        # plus a two-line margin, retaining the wider seam guard above.
        label('.stock_ship')
        MOVIW(80+256*114,R18);LDI(0);JEQ('.hold')

    def watch_beam():
        # R18 describes the exclusion window measured from the old
        # rectangle. Use its long waits for a PSG tick, before erasing.
        nohop();label('watch_beam')
        LD(R18+1);STW(R19)
        LD('videoY');SUBW(R17);ADDW(R18);ANDI(255);SUBW(R19)
        BGE('.outside');ADDI(45);BGE('.spin')
        LDWI('lastMusic');PEEK();XORW('gameFrame');ANDI(255);BEQ('.spin')
        LDWI(0xed01);PEEK();BNE('.spin')
        PUSH()
        for reg in [R8,R16,R17,R18,R19]:
            MOVW(reg,'vLR');PUSH()
        LDWI('lastMusic');PEEK();ADDI(1);ST(R14);LDWI('lastMusic');POKEA(R14)
        CALLI('play_tick')
        for reg in [R19,R18,R17,R16,R8]:
            POP();MOVW('vLR',reg)
        POP()
        label('.spin');LD('videoY');SUBW(R17);ADDW(R18);ANDI(255);SUBW(R19);BLT('.spin')
        label('.outside');RET()

    def absent():
        nohop();label('absent')
        LD('used');STW(R16);ADDI(2);ST('used')
        LDXW(R16,'saved');BEQ('.gone')
        PUSH();STW(R12);LDXW(R16,'extent');STW(R11);CALLI('uncover')
        LDI(0);JEQ('.safe')
        label('.gone');RET()

    def uncover():
        # A 70-row laser can reach either end of the ring. Use X only for those masks.
        nohop();label('uncover');PUSH()
        LD('romPath');XORI(6);BNE('.scanLayers')
        label('.nextCover');MOVIW(0xee00,'sysFn');LD(R16);SYS(36);BEQ('.uncovered')
        # SYS_Cover already checked both axes, including a ring seam.
        STW(R13);CALLI('.touch');BRA('.nextCover')
        label('.uncovered');POP();RET()
        label('.scanLayers')
        LDW(R12);ADDWI(0xdfe0);STW(R18)
        MOVIW(0x00c0,R19)
        LD(R16);SUBI(20);BGE('.bulletCheck')
        ADDI(8);BLT('.midBox')
        LD(R11+1);SUBI(32);BGE('.wideCheck')
        LD('extraArms');BNE('.wideCheck')
        BRA('.bulletCheck')
        # The bit test wraps at 128 pages. Our ring wraps after 112.
        # A moving shot can sweep over 16 rows. Above page 95
        # its far end may touch a projectile at the beginning of the ring.
        label('.midBox');LDWI('weapon');PEEK();XORI(1);BNE('.wideCheck')
        LD(R12+1);SUBI(44);BLT('.wideCheck')
        LD(R11+1);SUBI(32);BGE('.wideCheck')
        label('.bulletCheck');LD(R12+1);SUBI(96);BGE('.wideCheck')
        MOVQB(64,R19+1)
        label('.wideCheck')
        LDXW(R16,'startAt');STW('vLR');RET()

    def cascade():
        label('cascade')
        for j in range(1,16):
            tryhop(36)
            label('.above'+str(j))
            # Skip absent layers, specialized for the optional arm slots.
            if j==7:
                LD('extraArms');JEQ('.above10')
            skip='.nextLayer'+str(j)
            LDWI(v('saved')+j*2);DEEK();BEQ(skip);SUBW(R18);ANDW(R19);BNE(skip)
            MOVQW(j*2,R13);CALLI('overlap')
            label(skip)
        label('.above16');POP();RET()

    def entries():
        label('startAt')
        for i in range(1,17):words(v('.above'+str(i)))

    def overlap():
        nohop();label('overlap')
        LDXW(R13,'saved');SUBW(R12);STW(R14)
        LDXW(R13,'extent');STW(R15)
        LDSB(R14);BLT('.negativeX')
        SUBW(R11);ANDI(128);BEQ('.miss');BRA('.checkY')
        label('.negativeX');ADDW(R15);LDSB(vAC);BLE('.miss');INC(R14+1)
        label('.checkY');LDSB(R14+1);BGE('.positiveY');ADDI(112)
        label('.positiveY');STW(R17);LD(R11+1);SUBW(R17);BGT('.touch')
        LD(R15+1);ADDW(R17);SUBI(112);BLE('.miss')
        label('.touch')
        # During a bottom-of-screen probe, defer any destructive work
        # until the outgoing scan has finished.
        LD('used');ANDI(64);BEQ('.take')
        # Return through the saved caller of uncover, skipping the
        # rest of the layer scan as soon as a single overlap is found.
        MOVQB(66,'used');POP();RET()
        label('.take');PUSH()
        # Bit 1 requests a pellet repair, bit 2 an enemy repair.
        LD(R13);SUBI(26);BLT('.lostShip')
        LDWI('redraw');PEEK();ORI(2);BRA('.request')
        label('.lostShip');ADDI(18);ANDI(252);BNE('.noPellet')
        LDWI('redraw');PEEK();ORI(4)
        label('.request');ST(R14);LDWI('redraw');POKEA(R14)
        label('.noPellet')
        MOVW(R11,'vLR');PUSH()
        MOVW(R12,'vLR');PUSH();MOVW(R16,'vLR');PUSH();MOVW(R13,R16)
        CALLI('retire')
        POP();MOVW('vLR',R16);POP();MOVW('vLR',R12);POP();MOVW('vLR',R11)
        LDW(R12);ADDWI(0xdfe0);STW(R18);MOVIW(0x00c0,R19)
        POP();label('.miss');RET()

    def patch(restore):
        nohop();label('restore_patch' if restore else 'save_patch')
        tag='.restoreOne' if restore else '.saveOne'
        LDXW(R16,'patches');STW(R17)
        LD(R14+1);SUBI(58);BLE(tag)
        LD(R14+1);STW(R18);LD(R15+1);ADDW(R18);SUBI(128);BLE(tag)
        ST(R19);LDI(128);SUBW(R18);ST(R15+1)
        for i in range(2):
            if i:label(tag)
            if restore:MOVW(R14,T2);MOVW(R17,T3)
            else:MOVW(R17,T2);MOVW(R14,T3)
            LDW(R15);BLIT()

            if not i:
                LD(R17+1);STW(R18);LD(R15+1);ADDW(R18);ST(R17+1)
                MOVQB(16,R14+1);LD(R19);ST(R15+1)
        RET()

    def advance_camera():
        # Same fixed-point step as the simulation. Saturate at three
        # incoming rows and preserve the 0..59 remainder in scrollFrac.
        nohop();label('advance_camera')
        LDWI('speed');PEEK();LSLW();STW(R11)
        LDWI('scrollFrac');PEEK();STW(R12)
        MOVQW(0,R8);LDXW(R11,'scrollStep');ADDW(R12)
        for i in range(3):
            SUBI(60);BLT('.fraction');INC(R8)
        SUBI(60);BLT('.fraction');LDWI(65535)
        label('.fraction');ADDI(60);ST(R11);LDWI('scrollFrac');POKEA(R11)
        LD(R8);BEQ('.still')
        LD('shift');SUBW(R8);BGE('.p');ADDI(112)
        label('.p');ST('shift');LDWI('phase');POKEA('shift')
        LDWI('top');PEEK();SUBW(R8);BGE('.t');ADDI(119)
        label('.t');ST(R11);LDWI('top');POKEA(R11)
        label('.still');LD(R8);RET()

    def row_source():
        nohop();label('row_source')
        MOVQB(24,R11);LD('shift');ADDI(16);ST(R11+1)
        LDWI('top');PEEK();LSLW(4);STW(R12);LSLW(3);SUBW(R12);ADDHI(188);STW(R12);RET()

    def scroll():
        nohop();label('scroll')
        # Publish behind the beam, then refill during blanking in scan order.
        PUSH()
        MOVW(R9,R15);MOVW(R8,R13);CALLI('row_source')
        # Turn the table over behind the beam. Even the native mapper
        # needs more time than the last two rows to reach the bottom.
        LD('romPath');ANDI(2);BNE('.native')
        label('.stockWait');LD('videoY');ST(R14);ANDI(1);BNE('.stockWait');LD(R14);SUBI(216);BLT('.stockWait')
        SUBI(5);BGE('.stockWait');BRA('.roll')
        label('.native');LD('videoY');ST(R14);ANDI(1);BNE('.native');LD(R14);SUBI(232);BLT('.native')
        SUBI(4);BGE('.native')
        label('.roll');LD('shift');STW(R8);CALLI('map_rows')
        switch(3)
        MOVW(R11,T2);MOVW(R12,T3);MOVW(R13,R10)
        label('.tail');LD('videoY');ANDI(1);BEQ('.tail')
        label('.incoming');COPYN(112);CALLI('wings')
        LD(T2+1);SUBI(127);BLT('.noWrap');MOVQB(15,T2+1)
        label('.noWrap');MOVQB(24,T2);INC(T2+1)
        LDW(T3);ADDWI(0x0ff0);BNE('.noMapWrap');MOVIW(0xbc00,T3)
        label('.noMapWrap');DBNE(R10,'.incoming')
        switch(1)
        POP();RET()

    def lift():
        # ready() already removed every higher overlapping layer.
        nohop();label('lift');LDWI('saved');DEEK();BEQ('.idleLift')
        STW(R12);MOVIW(0x0e0e,R11);MOVQW(0,R16);PUSH();LDI(0);JEQ('.blitOld')
        label('.idleLift');RET()

    def behind():
        nohop();label('behind')
        # videoY advances by two per logical row. Keep the pilot write
        # behind its last pixel and leave the row mapper time to finish.
        LDWI('py');PEEK();LSLW();ADDI(32);STW(R18)
        # lift() can start the restore immediately, without a pose/swap.
        # Include the old tail when the player moved three rows upward.
        # The full repaint and lift-only paths have different deadlines.
        LD('romPath');XORI(6);BNE('.oldWindow')
        LD(R18);ADDI(20);STW(R18);MOVQW(162,R19);BRA('.pass')
        label('.oldWindow')
        LD(R18);MOVQW(105,R19);SUBI(100);BLT('.pass');LD(R18);ADDI(18);STW(R18);MOVQW(162,R19)
        label('.pass');LD('videoY');ST(R14);ANDI(1);BNE('.pass')
        LD(R14);SUBW(R18);BLT('.pass');LD(R14);SUBW(R19);BGE('.pass');RET()

    def pose():
        # Arguments: mask, left, top. All objects fit the playfield.
        nohop();label('pose')
        MOVW(R8,R11);LD(R9);STW(R8)
        LD('shift');ADDW(R10);SUBI(112);BGE('.wrapped');ADDI(112)
        label('.wrapped');ADDI(16);ST(R8+1);MOVW(R11,R9)
        LDI(0);JEQ('stamp')

    # Last two resident masks before the paired projectile are the two
    # leaning poses of the pilot. They need the same page wrap as idle.
    wrap_pages=(131,FORWARD-2,FORWARD-1,DIAGONAL,SHOT,FORWARD)
    def leaf(page,record):
        offset,raw=record
        # P9 prepare_runs, specialized for the supplied sprites.
        def draw():
            label('leaf'+str(page));PUSH()  # GLCC inter-page hops use vLR
            pos=2
            # DOKEI and POKEQ preserve vAC. Reuse the previous store
            # address until COPYN or the short-shot exit clobbers it.
            cursor=None
            while raw[pos+2]:
                x,y,n=raw[pos:pos+3]
                tryhop(30)
                if page in (SHOT,FORWARD) and y==7:
                    tag='.fullShot'+str(page)+'_'+str(pos)
                    LD(R9);SUBI(160);BLT(tag);POP();RET();label(tag)
                    cursor=None
                at=x+256*y
                if cursor is None:
                    if at:LDWI(at);ADDW(R8)
                    else:LDW(R8)
                else:
                    delta=at-cursor
                    if not delta%256:ADDHI(delta//256)
                    elif 0<delta<256:ADDI(delta)
                    else:ADDWI(delta)
                if page in wrap_pages and y and (cursor is None or cursor//256!=y):
                    tag='.wrap'+str(page)+'_'+str(pos)
                    BGE(tag);ADDHI(144);label(tag)
                # Literal stores avoid setting up a span copy for the
                # short fixed runs. Numbered badges change in RAM.
                literal=n<=3 or (n<=6 and page not in (149,153))
                if literal and n>=4:
                    for j in range(0,n,2):
                        if j:ADDI(2)
                        if j+1<n:DOKEI(raw[pos+3+j]+256*raw[pos+4+j])
                        else:POKEQ(raw[pos+3+j])
                elif n<=3:
                    if n==1:POKEQ(raw[pos+3])
                    else:
                        DOKEI(raw[pos+3]+256*raw[pos+4])
                        if n==3:ADDI(2);POKEQ(raw[pos+5])
                else:
                    STW(T2);MOVIW((page<<8)+offset+pos+3,T3);COPYN(n)
                cursor=at+((n-1)&~1) if literal else None
                pos+=3+n
            POP();RET()
        return draw

    def stamp():
        # R8 = physical origin, R9 = width, height, then spans.
        nohop();label('stamp')
        LD('used');STW(R16);BEQ('.force');SUBI(26);BLT('.moving')
        LDXW(R16,'saved');XORW(R8);BEQ('.same');BRA('.force')
        label('.moving');ADDI(14);BGE('.force')
        LDXW(R16,'lastShape');XORW(R9);BNE('.record')
        LDXW(R16,'saved');XORW(R8);BNE('.record')
        label('.same');LD(R16);ADDI(2);ST('used');RET()
        label('.record');LDW(R9);STXW(R16,'lastShape')
        label('.force');PUSH();label('.swapCall');CALLI('swap')
        LDW(R8);STXW(R16,'saved')
        DEEKV(R9);STW(R15);STXW(R16,'extent');ADDSV(2,R9)
        LDXW(R16,'patches');STW(T2);MOVW(R8,T3)
        LD('romPath');XORI(6);BNE('.save')
        label('.nativePaint');LD(R9+1);XORI(130);BEQ('.save')
        MOVIW(0x6400,'sysFn');SYS(36);BNE('.painted')
        label('.save')
        LD(R8+1);ADDW(R15+1);ANDI(255);SUBI(128);BGT('.seamSave')
        LDW(R15);BLIT()
        BRA('.normal')
        label('.seamSave');MOVW(R8,R14);CALLI('save_patch');BRA('.portable')
        label('.normal')
        LD(R9+1);XORI(130);BEQ('.bank')
        LD('romPath');ANDI(64);BEQ('.leaf')
        LD(R9+1);XORI(SHOT);BEQ('.leaf')
        MOVIW(0xfa00,'sysFn');SYS(36);BRA('.painted')
        label('.leaf')
        LDI(0);JEQ('dispatch')
        label('.bank');CALLI('bankRuns');BRA('.painted')
        label('.portable');LDI(0);JEQ('wrappedDispatch')
        label('.slowRuns');LD(R9+1);XORI(130);BEQ('.bank');MOVW(R9,T3)
        label('.row');DEEKV(T3);ADDW(R8);STW(T2);ADDSV(2,T3)
        LDSB(T2+1);BGE('.ready');SUBI(112);ST(T2+1)
        label('.ready');PEEKV(T3);BEQ('.painted');INCV(T3)
        label('.span');COPY();BNE('.span');BRA('.row')
        label('.painted');POP()
        RET()

    def bankRuns():
        # The caller and its stack live in bank 1. Return there before RET.
        nohop();label('bankRuns');DEEKV(R9);STW(T3)
        switch(2)
        label('.spanRow');DEEKV(T3);ADDW(R8);STW(T2);ADDSV(2,T3)
        LDSB(T2+1);BGE('.go');SUBI(112);ST(T2+1)
        label('.go');PEEKV(T3);BEQ('.done');INCV(T3)
        label('.paint');COPY();BNE('.paint');BRA('.spanRow')
        label('.done');switch(1);RET()

    def steer_ship():
        # Keep quarter-pixel positions in words. Only update the axes
        # selected by the latched pad, preserving opposite-key cancellation.
        nohop();label('steer_ship')
        for key in ['grace','fxHold']:
            LDWI(key);PEEK();BEQ('.skip'+key);SUBI(1);ST(R11)
            LDWI(key);POKEA(R11);label('.skip'+key)
        # 11 or 12 quarter pixels. Advance the 2/5 fraction once.
        LDWI('shotFraction');PEEK();SUBI(2);BLT('.longStep')
        MOVQW(11,R9);BRA('.restStep')
        label('.longStep');MOVQW(12,R9)
        label('.restStep');ADDI(4);SUBI(5);BGE('.mod5');ADDI(5)
        label('.mod5');ST(R11);LDWI('shotFraction');POKEA(R11)
        LD(R8);ANDI(3);ST(R11);LDWI('turn');POKEA(R11)
        for i,(pos,pix,limit) in enumerate([('shipX','px',576),('shipY','py',372)]):
            posi,clip,save,end=['.'+k+pix for k in ('pos','clip','save','end')]
            LD(R8);ANDI(3<<(i*2));BEQ(end);SUBI(1<<(i*2));BEQ(posi)
            SUBI(1<<(i*2));BNE(end)
            LDWI(pos);DEEK();SUBW(R9);BGE(save);LDI(0);BRA(save)
            label(posi);LDWI(pos);DEEK();ADDW(R9);ADDWI(-limit);BLE(clip);LDI(0)
            label(clip);ADDWI(limit)
            label(save);STW(R11);LDWI(pos);DOKEA(R11)
            LDW(R11);ADDI(2);LSLW(6);STW(R11);LDWI(pix);POKEA(R11+1)
            label(end)
        LDI(0);JEQ('fly_shots')

    def fly_shots():
        nohop();label('fly_shots')
        # Move first, launch second. Return the same 9/10-pixel
        # displacement for the linked shot and the weapon simulation.
        LDWI('gunPhase');PEEK();ADDI(1);ST(R11);SUBI(10);BEQ('.longRound')
        MOVQW(9,R8);BRA('.storeGun')
        label('.longRound');MOVQW(10,R8);MOVQB(0,R11)
        label('.storeGun');LDWI('gunPhase');POKEA(R11)
        for j in range(3):
            tag='.flying'+str(j)
            addr=v('fire')+2*j+1
            LDWI(addr);PEEK();BEQ('.rest'+str(j));SUBW(R8);BGE(tag);LDI(0)
            label(tag);ST(R11);LDWI(addr);POKEA(R11)
            label('.rest'+str(j))
        LD(R8);RET()

    def step_balls():
        # Do not carry a wrapped X into Y. Keep the C damage routines
        # and test weapon contact before pilot contact, in slot order.
        nohop();label('step_balls');PUSH()
        for j in range(3):
            addr=v('balls')+j*2
            skip='.noBall'+str(j)
            LDWI(addr);DEEK();STW(R8);LD(R8+1);BEQ(skip)
            LDWI(v('drift')+j);PEEK();ADDW(R8);ST(R8)
            LD(R8+1);ADDI(4);ST(R8+1)
            LDWI(addr);DOKEA(R8);CALLI('ball_hit')
            BEQ(skip);LDWI(addr+1);POKEQ(0);label(skip)
        POP();RET()

    def ball_hit():
        nohop();label('ball_hit')
        LD(R8);SUBI(155);BGT('.ballGone')
        LD(R8+1);SUBI(103);BGT('.ballGone')
        LD(R8+1);SUBI(6);ANDI(255);STW(R9)
        LD(R8);SUBI(6);ANDI(255);STW(R8)
        LDWI('px');PEEK();SUBW(R8);ADDI(2);ANDI(255);SUBI(5);BGE('.justArm')
        LDWI('py');PEEK();SUBW(R9);ADDI(2);ANDI(255);SUBI(5);BGE('.justArm')
        PUSH();MOVQW(3,R10);CALLI('arm_hit');BNE('.stopped')
        CALLI('hurt')
        label('.stopped');POP()
        label('.ballGone');LDI(1);RET()
        label('.justArm');MOVQW(3,R10);LDI(0);JEQ('arm_hit')

    def pilot():
        nohop();label('pilot')
        LDWI('lives');PEEK();JEQ('absent')
        LDWI('px');PEEK();ADDI(1);STW(R8)
        LDWI('py');PEEK();ADDI(1);ST(R8+1)
        LDWI('grace');PEEK();SUBI(20);BLE('.turn')
        ANDI(1);BNE('.turn');MOVIW('player_1',R9);BRA('.drawShip')
        label('.turn');LDWI('turn');PEEK();SUBI(1);BEQ('.rightShip')
        SUBI(1);BEQ('.leftShip');MOVIW('player_0',R9);BRA('.drawShip')
        label('.rightShip');MOVIW('player_right',R9);BRA('.drawShip')
        label('.leftShip');MOVIW('player_left',R9)
        label('.drawShip');LDI(0);JEQ('object')

    def arm_contact():
        # Enemy rounds test just the secondary pool. Other targets enter
        # after the primary scan with its damage (zero or one) in R15.
        nohop();label('arm_hit');MOVQW(0,R15)
        label('.checkArm');MOVIW('orb',R11);LDWI('slots');PEEK();STW(R12)
        label('.testArm');DEEKV(R11);STW(R13);LD(R13+1);BEQ('.nextArm')
        for axis,origin,delta in [('rx',R8,0),('ry',R9,1)]:
            LDWI(axis);PEEK();ADDW(R10);STW(R14)
            LD(R13+delta);SUBW(origin);ADDW(R14);SUBI(1);BLT('.nextArm')
            SUBW(R14);SUBW(R14);ADDI(1);BGE('.nextArm')
        MOVW(R11,R8);MOVW(R15,R9);LDI(0);JEQ('resolve_arm')
        label('.nextArm');ADDSV(5,R11);DBNE(R12,'.testArm')
        LDW(R15);RET()

    def hit_shot():
        # Preserve the target in R8/R9 across both tests. Only consume
        # the first main shot, then allow one secondary hit on the same tick.
        nohop();label('hit')
        LD(R8);SUBI(3);STW(R12);LD(R9);SUBI(12);STW(R13)
        MOVQW(8,R10);MOVQW(0,R15)
        for j in range(3):
            skip='.miss'+str(j)
            LDWI(v('fire')+2*j);DEEK();STW(R11)
            LD(R11+1);BEQ(skip);SUBW(R13);ANDI(255);SUBI(27);BGE(skip)
            LD(R11);SUBW(R12);ANDI(255);SUBI(18);BGE(skip)
            LDWI(v('fire')+2*j+1);POKEQ(0);MOVQW(1,R15);BRA('.secondaryHit')
            label(skip)
        label('.secondaryHit');LDI(0);JEQ('.checkArm')

    def move_foe():
        # e = {x,y,kind,age,blast,hp,delay,dx}. Keep the two front
        # words live while stepping. X and Y always wrap independently.
        nohop();label('move_foe')
        DEEKV(R8);STW(R9);LDW(R8);ADDI(2);DEEK();STW(R10)
        LDW(R8);ADDI(7);STW(R12)
        LD(R10);SUBI(1);BEQ('.dive')
        INC(R10+1);LD(R10);SUBI(2);BEQ('.diagonal')
        SUBI(2);JEQ('foe_step')
        LD(R10);SUBI(6);BEQ('.turret');SUBI(4);BEQ('.turret')
        LD(R10);SUBI(3);BEQ('.hover');SUBI(2);BEQ('.hover')
        SUBI(4);BEQ('.hover')
        LD(R10);XORI(7);BEQ('.oneDown')
        INC(R9+1)
        label('.oneDown');INC(R9+1);LDI(0);JEQ('.clipFoe')
        label('.turret');INC(R9+1);INC(R9+1);LDI(0);JEQ('.clipTall')
        label('.hover');LD(R10+1);SUBI(17);BGE('.rise')
        LD(R9+1);ADDI(3);ST(R9+1);BRA('.trackX')
        label('.rise');SUBI(9);BLE('.trackX');LD(R9+1);SUBI(2);ST(R9+1)
        label('.trackX');LD(R10);XORI(5);JNE('.clipFoe')
        LD(R9);STW(R11);LDWI('px');PEEK();SUBW(R11);BLE('.trackLeft')
        INC(R9);LDI(0);JEQ('.clipFoe')
        label('.trackLeft');DEC(R9);LDI(0);JEQ('.clipFoe')
        # Fixed-point dive speed, five fractional bits in age.
        label('.dive');LD(R10+1);ANDI(31);STW(R11);PEEKV(R12);ADDW(R11);STW(R11)
        ANDI(31);ORI(32);ST(R10+1)
        LDW(R11);LSLW(3);STW(R11);LD(R11+1);ADDW(R9+1);ST(R9+1)
        LDI(0);JEQ('.clipFoe')
        # Diagonal formation advances 1 + 11/80 per step.
        label('.diagonal');MOVQW(1,R13);LD(R10+1);ADDI(10);ST(R10+1)
        SUBI(80);BLE('.diagonalX');ST(R10+1);INC(R13)
        label('.diagonalX');LD(R9+1);ADDW(R13);ST(R9+1)
        PEEKV(R12);ANDI(128);BNE('.diagLeft')
        LD(R9);ADDW(R13);ST(R9);LDI(0);JEQ('.clipTall')
        label('.diagLeft');LD(R9);SUBW(R13);ST(R9);LDI(0);JEQ('.clipTall')

    def foe_step():
        # Horizontal scout: seven-step stride and reflected edges.
        nohop();label('foe_step')
        LD(R10+1);XORI(8);BNE('.stride');MOVQB(1,R10+1)
        label('.stride');LD(R10+1);SUBI(1);BEQ('.drop');SUBI(3);BNE('.goAcross')
        label('.drop');INC(R9+1)
        label('.goAcross');LD(R10+1);ADDWI(v('.strides')-1);PEEK();STW(R13)
        PEEKV(R12);BEQ('.goLeft');ANDI(128);BNE('.goLeft')
        LD(R9);ADDW(R13);ST(R9);SUBI(144);BLT('.clipFoe')
        MOVQB(144,R9);LDW(R12);POKEQ(255);BRA('.clipFoe')
        label('.goLeft');LD(R9);SUBW(R13);BLE('.bounce')
        ST(R9);BRA('.clipFoe')
        label('.bounce');MOVQB(0,R9);LDW(R12);POKEQ(1)
        label('.clipFoe');LD(R9+1);SUBI(90);BRA('.clipY')
        label('.clipTall');LD(R9+1);SUBI(85)
        label('.clipY');BGT('.goneFoe');LD(R9);SUBI(144);BLE('.writeFoe')
        label('.goneFoe');MOVQB(0,R10+1)
        label('.writeFoe');LDW(R8);DOKEA(R9);ADDI(2);DOKEA(R10)
        LD(R10+1);BEQ('.noFoe');LD(R10)
        label('.noFoe');RET()
        label('.strides');bytes(2,2,1,2,2,1,2)

    def rivals():
        nohop();label('rivals');PUSH()
        for i in range(4):
            LDWI(v('foe')+8*i+3);PEEK();BEQ('.absent'+str(i))
            MOVIW(v('foe')+8*i,R11);CALLI('rival')
            BRA('.nextFoe'+str(i))
            label('.absent'+str(i))
            LDWI(v('saved')+4+2*i);DEEK();BNE('.dropFoe'+str(i))
            MOVQB(6+2*i,'used');BRA('.nextFoe'+str(i))
            label('.dropFoe'+str(i));CALLI('absent')
            label('.nextFoe'+str(i))
            if i<3:
                LDWI('redraw');PEEK();XORI(1);BEQ('.held'+str(i))
                CALLI('repairIf');MOVQB(6+2*i,'used');label('.held'+str(i))
        LDI(0);JEQ('badgeCheck')
    def badgeCheck():
        nohop();label('badgeCheck')
        # Keep the ground capsule in its permanent slot while ships pass.
        # Refresh just the opaque spans after an enemy draw. This does not
        # take another background save or expose a hole in the landscape.
        LDWI('ground');PEEK();BEQ('.clear')
        LDWI(v('saved')+2);DEEK();BEQ('.clear');STW(R8)
        # A stationary capsule already rides the row table. Only an
        # enemy in its column can have painted over its digit.
        LDW(R8);SUBI(32);STW(R14);MOVIW(0xc0,R15)
        for i in range(4):
            LDWI(v('saved')+4+2*i);DEEK();BEQ('.far'+str(i))
            SUBW(R14);ANDW(R15);BEQ('.badge')
            label('.far'+str(i))
        BRA('.clear')
        label('.badge');MOVIW(v('shot1a')+2,R9)
        LD(R8+1);SUBI(114);BGT('.wrapBadge')
        LDI(0);JEQ('.normal')
        label('.wrapBadge');LDI(0);JEQ('.portable')
        label('.clear');POP();RET()

    def rival():
        nohop();label('rival')
        DEEKV(R11);STW(R8)
        LDW(R11);ADDI(4);PEEK();BEQ('.alive')
        # Keep the pilot legible during contact, even on a partial scan.
        SUBI(1);ANDI(6);STW(R12)
        LD(R8);STW(R13);LDWI('px');PEEK();SUBW(R13);ADDI(10);ANDI(255);SUBI(21);BGE('.explode')
        LD(R8+1);STW(R13);LDWI('py');PEEK();SUBW(R13);ADDI(10);ANDI(255);SUBI(21);BLT('.hidden')
        label('.explode');LDXW(R12,'blast');STW(R9);BRA('.at')
        label('.hidden');LDI(0);JEQ('absent')
        label('.alive');LDW(R11);ADDI(2);PEEK();LSLW();STW(R12)
        LDXW(R12,'ships');STW(R9)
        LDXW(R12,'.offsets');ADDW(R8);STW(R8)
        label('.at');LDI(0);JEQ('object')
        label('.offsets')
        for n in (0,0x0101,0xfb02,0,0x0101,0,0xfafa,0,0,0,0xfdfa):words(n)

    def obj():
        nohop();label('object')
        LD(R8+1);STW(R11);LD('shift');ADDW(R11);SUBI(112);BGE('.obj');ADDI(112)
        label('.obj');ADDI(16);ST(R8+1);LDI(0);JEQ('stamp')

    def repairIf():
        nohop();label('repairIf');PUSH()
        LDWI('redraw');PEEK();ANDI(4);BEQ('.checkBalls')
        for j in (2,3):
            skip='.heldFoe'+str(j)
            LD('used');SUBI(4+2*j);BGE(skip)
            LDWI(v('foe')+8*j+3);PEEK();BEQ(skip)
            LDWI(v('saved')+4+2*j);DEEK();BNE(skip)
            MOVQB(4+2*j,'used');MOVIW(v('foe')+8*j,R11);CALLI('rival')
            label(skip)
        label('.checkBalls');LDWI('redraw');PEEK();ANDI(2);BEQ('.repaired')
        CALLI('mend')
        label('.repaired');LDWI('redraw');POKEQ(1);POP();RET()

    def mend():
        # The pilot may have removed an incoming pellet while preparing
        # to roll. Put it back before any slow ship/weapon draws.
        nohop();label('mend');PUSH()
        for j in range(3):
            tag='.doneBall'+str(j)
            LDWI(v('balls')+j*2);DEEK();STW(R8)
            LD(R8+1);BEQ(tag)
            LDWI(v('saved')+26+2*j);DEEK();BNE(tag)
            MOVQB(26+2*j,'used');CALLI('pellet')
            label(tag)
        POP();RET()

    def bolts():
        label('bolts')
        PUSH()
        # Packed (x,y) pairs go straight from the pools to the ring.
        for n in range(6):
            tryhop(76);tag='.dot'+str(n)
            if n<3:LDWI('paired');PEEK();XORI(n+1);BEQ(tag)
            LDWI(v('fire' if n<3 else 'balls')+2*(n%3));DEEK();STW(R8)
            LD(R8+1);BEQ(tag)
            if n<3:CALLI('bullet')
            else:CALLI('pellet')
            BRA('.nextBolt'+str(n));label(tag)
            # Empty enemy projectiles need no retirement or layer scan.
            if n>=3:
                LDWI(v('saved')+20+2*n);DEEK();BNE('.drop'+str(n))
                MOVQB(22+2*n,'used');BRA('.nextBolt'+str(n))
                label('.drop'+str(n))
            CALLI('absent')
            label('.nextBolt'+str(n))
        POP();RET()

    def linked_arm():
        # Paired launch: keep the original hit boxes, draw one mask.
        nohop();label('linked_arm')
        LDWI('orb');DEEK();ADDWI(0x103);STW(R8)
        LDWI('py');PEEK();STW(R11);LD(R8+1);STW(R12);LD(R11);SUBW(R12);SUBI(19);BGE('.fullPair')
        ADDI(9);BGE('.tailPair')
        LD(R8+1);SUBI(4);BLT('.tailPair');ST(R8+1);BRA('.cropPair')
        label('.tailPair');LD(R11);XORI(93);BNE('.cropPair')
        INC(R8+1);INC(R8+1)
        label('.cropPair');MOVIW('muzzle',R9);LDI(0);JEQ('object')
        label('.fullPair');MOVIW('forward',R9);LDI(0);JEQ('object')

    def stock_round():
        # As with P9's dedicated pellet painter, specialize the common
        # size. Only full-size shots moving up the same column qualify.
        # oldY - newY in [0,15] and oldY <= 114 keep both boxes in range.
        assert RUNS[SHOT][1][:2]==[5,14]
        # Crop changes, slot reuse and seam crossings use the general path.
        nohop();label('stock_round')
        LD(R8+1);STW(R11);LD('shift');ADDW(R11);SUBI(112);BGE('.shotY');ADDI(112)
        label('.shotY');ADDI(16);ST(R8+1)
        LD('used');STW(R16);LDXW(R16,'saved');STW(R12)
        SUBW(R8);STW(R15);ANDI(255);JNE('stamp')
        LD(R15+1);SUBI(16);JGE('stamp')
        LD(R12+1);SUBI(114);JGT('stamp')
        MOVIW(0x0e05,R11);LDXW(R16,'extent');XORW(R11);JNE('stamp')
        PUSH();LD(R16);ADDI(2);ST('used')
        # Same column, including any pellets layered on top.
        LD(R15+1);ADDI(14);ST(R11+1);MOVW(R8,R12);CALLI('uncover')
        LDXW(R16,'saved');STW(R12)
        LD('shift');STW(R18);LD(R12+1);SUBW(R18);SUBI(16)
        BGE('.shotLine');ADDI(112)
        label('.shotLine');LSLW();ADDI(16);STW(R17)
        # Shorter lead for this path, same 30-unit trailing guard.
        MOVIW(40+256*70,R18);CALLI('watch_beam')
        MOVW(R12,T2);LDXW(R16,'patches');STW(T3)
        LDWI(0x0e05);BLIT()
        # BLIT preserves T3. Save the new background in that same slot.
        MOVW(T3,T2);MOVW(R8,T3);LDWI(0x0e05);BLIT()
        LDW(R8);STXW(R16,'saved')
        ADDSV(2,R9);POP();LDI(0);JEQ('leaf'+str(SHOT))

    def pellet(friendly):
        name='bullet' if friendly else 'pellet'
        nohop();label(name)
        if friendly:
            LDWI('power');PEEK();SUBI(4);BLT('.single')
            SUBI(4);BGE('.triple')
            MOVIW('twin',R9);BRA('.wide')
            label('.triple');MOVIW('triple',R9)
            label('.wide');LD(R8);SUBI(6);ST(R8)
            LDI(0);JEQ('object')
            label('.single');LD(R8);SUBI(1);ST(R8)
            LD(R8+1);STW(R11);LDWI('py');PEEK();SUBW(R11);SUBI(19);BGE('.fullRound')
            ADDI(9);BLT('.launch')
            LDWI('py');PEEK();XORI(93);BNE('.crop');INC(R8+1);INC(R8+1);BRA('.crop')
            label('.launch')
            LD(R8+1);SUBI(4);BLT('.crop');ST(R8+1)
            label('.crop');MOVIW('tip',R9);LDI(0);JEQ('object')
            label('.fullRound')
        MOVIW('shot01_m' if friendly else 'tekidan0',R9)
        LDI(0)
        if friendly:label('.roundJump')
        JEQ('object')

    # Use the portable run painter for the last explosion cel.
    # Its Flight mask remains available through the cartridge tag.
    portable={137}
    def table():
        label('leafTable')
        for page in range(130,FORWARD+1):
            words(v('leaf'+str(page)) if page not in portable and page in RUNS else 0)

    def dispatch():
        # Only the pilot, the two shot pages and the tall scout have
        # wrap-aware leaves. Share one dispatch table on both paths.
        assert set(wrap_pages)=={131,140,141,155,156,157}
        nohop();label('wrappedDispatch')
        LD(R9+1);SUBI(155);BGE('dispatch')
        ADDI(24);BEQ('dispatch');SUBI(9);ANDI(254);JNE('.slowRuns')
        label('dispatch')
        LD(R9+1);SUBI(130);LSLW();STW(R14);LDXW(R14,'leafTable')
        JEQ('.slowRuns')
        STW(R14);CALL(R14);POP();RET()

    code=[('BSS','soundZp',workspace,26,2),('PLACE','soundZp',0,255),('EXPORT','irqMask'),('EXPORT','edges'),('EXPORT','soundZp'),('EXPORT','shadow'),('EXPORT','extraArms'),('EXPORT','toggleSerial')]
    for name in ('keep','shift','gameFrame','pad','startSerial','fireSerial','romPath','used','pending','songReq','ticks','fxState'):
        code.append(('EXPORT',name))
    code.append(('DATA','startAt',entries,32,2))

    code.append(('DATA','leafTable',table,2*(FORWARD-129),2))
    for page,raw in RUNS.items():
        if page in portable:continue
        code.append(('CODE','leaf'+str(page),leaf(page,raw)))
    for name in ('heat0','heat1','heat2','lastMusic','turn','grace','shotFraction','gunPhase','fxHold','lives','player_left','player_right','player_0','player_1','tip','forward','muzzle','paired','ground','shot1a','patches','fire','balls','drift','resolve_arm','hurt','ships','blast','foe','redraw','px','py','shipX','shipY','orb','slots','rx','ry','arm1_0','weapon','power','shot01_m','tekidan0','twin','triple','saved','lastShape','extent','ringTable','phase','top','scrollFrac','scrollStep','speed'):
        code.append(('IMPORT',name))
    for name,fn in [('prepare_flames',flames),('fly_shots',fly_shots),('linked_arm',linked_arm),('steer_ship',steer_ship),('step_balls',step_balls),('ball_hit',ball_hit),('pilot',pilot),('absent',absent),('ready',ready),('swap',swap),('retire',retire),('wait_upper',wait_upper),('watch_beam',watch_beam),('uncover',uncover),('overlap',overlap),('cascade',cascade),('arm_hit',arm_contact),('hit',hit_shot),('move_foe',move_foe),('foe_step',foe_step),('rivals',rivals),('badgeCheck',badgeCheck),('rival',rival),('object',obj),('behind',behind),('lift',lift),('bolts',bolts),('repairIf',repairIf),('mend',mend),('stock_round',stock_round),('bullet',lambda:pellet(True)),('pellet',lambda:pellet(False)),('dispatch',dispatch),('features',features),('audio_start',install),('music_irq',irq),
                    ('row_source',row_source),('advance_camera',advance_camera),('map_rows',rotate),('erase',erase),('stamp',stamp),('pose',pose),
                    ('save_patch',lambda:patch(False)),('restore_patch',lambda:patch(True))]:
        code.extend([('EXPORT',name),('CODE',name,fn)])
    for name,fn in [('bankRuns',bankRuns),('wings',wings),('bank_copy',bank_copy),('scroll',scroll),('stage',stage),('scene',scene),('copyMatch',more),('refill',refill),('play_tick',music),('fx_mix',mix),('new_note',lane),('pair0',pair(0)),('pair2',pair(2))]:
        code.extend([('EXPORT',name),('CODE',name,fn),('PLACE',name,0x8a0 if name in ['wings','bankRuns','stage','refill','new_note','copyMatch','bank_copy'] else 0x200,0xfff)])
    def lanes():
        label('lanes');space(48)
    code.extend([('EXPORT','lanes'),('BSS','lanes',lanes,48,2),('PLACE','lanes',0,127)])
    code.append(('PLACE','music_irq',0x200,0xfff))
    module(name='engine.s',code=code)
scope()
