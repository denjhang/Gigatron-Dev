# Common RAM loader and page-ring renderer for Base 1 and Waterfall.
def scope():
    program_start=0x800+(sum(count for _,count in SEED_PAGES)*256 if EXTENDED else 0)
    def first():
        org(0x7e00);label('first_stage')
        # The two compressed streams start in different address windows.
        # Decode the staged art into bank 2 before reclaiming low memory.
        switch(2)
        MOVIW(0x800,T3);MOVIW(0x8000,T2);CALLI('unpack')
        switch(1)
        MOVIW(0x8000,T3);MOVIW(0x800,T2)
        MOVQB(111,R12)
        label('.stage');COPYN(128);COPYN(128);DBNE(R12,'.stage')
        MOVIW(0x800,T3);MOVIW(0x8000,T2);CALLI('unpack')
        MOVIW(0x7800,T3);MOVIW(0x200,T2);MOVQB(5,R12)
        label('.firstLow');COPYN(128);COPYN(128);DBNE(R12,'.firstLow')
        LDI(0);JEQ(0x200)

    def title_expand():
        # Relocated to $809a in bank 2. Both loops stay on the same page.
        org(0x7e9a);label('title_expand')
        MOVW('vLR',R22);MOVIW(0x8100,T3);MOVIW(0x810,T2)
        CALLI(0x8000);MOVW(R22,'vLR')
        MOVIW(0x34b0,T3);MOVIW(0x7f10,T2);MOVQB(119,R12)
        label('.expand');COPYN(96)
        LDW(T3);SUBI(192);STW(T3)
        LDW(T2);SUBI(96);ADDHI(255);STW(T2);DBNE(R12,'.expand')
        # Return through the original low-RAM tail of show_art before
        # switching banks. The next instruction would otherwise vanish.
        MOVIW('SYS_ExpanderControl_v4_40','sysFn')
        LDI(0);JEQ(SHOW_LEAVE)

    def switch(bank):
        MOVIW('SYS_ExpanderControl_v4_40','sysFn')
        LDWI('ctrlBits_v5');PEEK();ANDI(60);ORI(bank*64);SYS(40)

    def boot():
        org(0x8100);label('overlay_boot')
        if RECYCLE:
            LDI(0);JEQ('.entry')
            label('decode_map')
            LDWI(0x800);PEEK();ADDI(128);ST(R13)
            LDWI(0x803);DEEK();STW(T3);MOVIW(0x803,T2)
            label('.index')
            PEEKV(T3);INCV(T3);SUBI(254);BEQ('.nullTile')
            BLT('.small');PEEKV(T3);INCV(T3)
            label('.small');ADDI(254);LSLW(3);STW(R14)
            LD(R14+1);LSLW(3);STW(R15);LD(R13);ADDW(R15);ST(R14+1)
            BRA('.pointer')
            label('.nullTile');MOVQW(0,R14)
            label('.pointer');LDW(T2);POKEA(R14);INCV(T2)
            LDW(T2);POKEA(R14+1);INCV(T2)
            LD(T2);SUBI(3);BNE('.index')
            LD(T2+1);ADDI(120);XORW(R13);ANDI(255);BNE('.index');RET()
            label('.entry')
        # The old IRQ is about to be overwritten. Keep the DAC enabled
        # and mute all four voices at their normal resting level.
        quiet_loader()
        MOVIW(0x7f00,T2);MOVQW(0,T3);LDWI(0x01a0);FILL()
        MOVIW(0x100,R12);MOVQB(120,R13)
        label('.dark');LDI(127);POKE(R12);ADDSV(2,R12);DBNE(R13,'.dark')
        MOVIW(0x8200,T3);MOVIW(0x500,T2);COPYN(128);COPYN(128)
        if EXTENDED:
            MOVIW(0x8040,T3);MOVIW(0x7d00,T2);COPYN(128);COPYN(64)
            MOVIW(0x8030,T3);COPYN(16)
        if EXTENDED:CALLI('seed')
        MOVIW(0x8300,T3)
        if not RECYCLE:MOVIW(program_start,T2)
        CALLI('unpack')
        # Restore the two verbatim pages from bank 3.
        MOVIW(0x8100,T3)
        for offset in (0x600,0x300):
            MOVIW(program_start+offset,T2);COPYN(128);COPYN(128)
        MOVIW(program_start,T3);MOVIW(0x200,T2);MOVQB(5,R12)
        label('.low');COPYN(128);COPYN(128);DBNE(R12,'.low')
        LDWI(0x8006);PEEK();STW(R12)
        LDI(0);JEQ('install')

    def quiet_loader():
        LDWI('vIRQ_v5');DOKEQ(0)
        LDI(255);ST('soundTimer')
        MOVIW(0x1fa,T2);MOVQW(127,T3);LDWI(0x0401);FILL()

    def unpack():
        org(0x500);label('unpack')
        for i,b in enumerate(b'GTR\x01'):
            LDWI(0x09f0+i);LUP(0);XORI(b);BNE('.token')
        LDWI(0x09f4);LUP(0);ANDI(128);BEQ('.token')
        MOVIW(0xfc00,'sysFn');SYS(36);RET()
        # $01..3f literal, $40..7f far copy, $80..ff near copy.
        # The encoder never needs forward overlap, even for solid rows.
        label('.token');PEEKV(T3);BEQ('.done');INCV(T3);STW(R14)
        SUBI(64);BLT('.lit');SUBI(64);BGE('.near')
        ADDI(68);STW(R14)
        PEEKV(T3);ST(R15);INCV(T3);PEEKV(T3);ST(R15+1);INCV(T3)
        BRA('.copy')
        label('.near');LD(R14);ANDI(7);ST(R15+1)
        PEEKV(T3);ST(R15);INCV(T3);INCV(R15)
        LD(R14);LSLW(5);STW(R14);LD(R14+1);SUBI(13);STW(R14)
        label('.copy');MOVW(T3,R16);LDW(T2);SUBW(R15);STW(T3);LDW(R14)
        label('.ref');COPY();BNE('.ref')
        MOVW(R16,T3);BRA('.token')
        label('.lit');LDW(R14)
        label('.raw');COPY();BNE('.raw');BRA('.token')
        label('.done');RET()

    def seed():
        # Borrow the original program as a read-only LZ dictionary before
        # installing the overlay. The packer excludes mutable globals.
        org(0x59a);label('seed');switch(1);MOVIW(0x800,T2)
        for start,count in SEED_PAGES:
            MOVIW(start,T3);MOVQB(count,R12)
            tag='.seed'+str(start)
            label(tag);COPYN(128);COPYN(128);DBNE(R12,tag)
        switch(2);MOVW('vLR',R22);MOVIW(0x8000+TITLE_END,T3);CALLI('unpack');CALLI('gather');MOVW(R22,'vLR')
        switch(3);RET()

    def gather():
        # The partner underlay extends through $efdc. Leave its entire
        # scratch area alone and take only the last 16 bytes until $f0.
        org(0x7d90);label('gather')
        MOVW(T2,R18);MOVIW(0xe8f0,T3);MOVIW(0xba00,T2);MOVQB(8,R12)
        label('.short');COPYN(16);LDW(T3);ADDI(240);STW(T3);DBNE(R12,'.short')
        MOVIW(0xf0d0,T3);MOVQB(8,R12)
        label('.gather');COPYN(48);LDW(T3);ADDI(208);STW(T3);DBNE(R12,'.gather')
        MOVW(R18,T2);MOVIW(0xb2b0 if RECYCLE else 0xb790,T3);LDI(0);JEQ('unpack')

    def install():
        nohop();label('install')
        switch(1)
        MOVIW(program_start+0x500,T3);MOVIW(0x8000,T2)
        label('.program');COPYN(128);COPYN(128);DBNE(R12,'.program')
        LDI(0);JEQ(0x7d00 if RECYCLE else 0x200)

    def recycle():
        # Both the Jungle atlas and the compressed continuation are dead
        # after install. Borrow the former, then reuse the latter's space.
        org(0x7d00);label('recycle')
        switch(2)
        MOVIW(0x8000,T3);MOVIW(0x800,T2);MOVQB(41,R12)
        label('.borrow');COPYN(128);COPYN(128);DBNE(R12,'.borrow')
        switch(3)
        LDWI(0x8008);DEEK();STW(T3);CALLI('unpack')
        MOVIW(0x3100,T3);MOVIW(0x8300,T2)
        # Rebuild ordinary literal streams once. Both the ROM and portable
        # decoders can subsequently reload each stage in any order.
        for i,pages in enumerate(SPRITE_PAGES):
            n,tail=divmod(pages*256,63)
            assert 0<n<256
            MOVQB(n,R12)
            tag='.emit'+str(i)
            label(tag);LDI(63);POKE(T2);INCV(T2);COPYN(63);DBNE(R12,tag)
            if tail:LDI(tail);POKE(T2);INCV(T2);COPYN(tail)
            LDI(0);POKE(T2);INCV(T2)
        switch(1)
        LDI(0);JEQ(0x200)

    def load():
        nohop();label('stage_art');PUSH()
        switch(3)
        DEEKV(R8);STW(T3);MOVIW(0x800,T2);CALLI('unpack')
        if EXTENDED:
            for offset in (2,4):
                LDXW(R8,offset);STW(T3);CALLI('unpack')
            if RECYCLE:CALLI('decode_map')
        switch(2)
        # Header: map page count, first sprite page, sprite page count.
        MOVIW(0x803,T3);MOVIW(0x8000,T2);LDWI(0x800);PEEK();ST(R12)
        label('.art');COPYN(128);COPYN(128);DBNE(R12,'.art')
        MOVW(T2,R10);LDWI(0x801);PEEK();ST(T2+1);ST(R11)
        LDWI(0x802);PEEK();ST(R12)
        label('.poses');COPYN(128);COPYN(128);DBNE(R12,'.poses')
        if RECYCLE:CALLI('prepare_runs')
        # One four-color palette followed by four 2bpp scanlines.
        # T3 reads the common buffer. T2 writes to the live bank 2 atlas.
        MOVW(R10,T2)
        label('.tile');MOVW(T3,R8);ADDSV(4,T3);MOVQB(4,R12)
        label('.pixels');PEEKV(T3);STW(R13);INCV(T3)
        for x in range(4):
            LDW(R13);LSLW(2);STW(R13);LD(R13+1);ANDI(3)
            ADDW(R8);PEEK();POKE(T2);INC(T2)
        LD(T2);SUBI(4);ST(T2);INC(T2+1);DBNE(R12,'.pixels')
        LD(T2);ADDI(4);ST(T2);LD(T2);BEQ('.strip')
        LD(T2+1);SUBI(4);ST(T2+1);BRA('.tile')
        label('.strip');LD(T2+1);XORW(R11);ANDI(255);BNE('.tile')
        switch(1);POP();RET()

    def replay():
        # The loader advertises 1 at bank 3 + 44. Only a positive probe
        # allows the application to request a fresh boot of the same GT1.
        nohop();label('replay')
        switch(3)
        LDWI(0x802c);PEEK();XORI(1);BNE('.absent')
        LD(R8);BEQ('.present')
        quiet_loader()
        LDWI(0x802c);POKEQ(2)
        label('.hold');BRA('.hold')
        label('.present');LDI(1);BRA('.return')
        label('.absent');LDI(0)
        label('.return');ST(R8);switch(1);LD(R8);RET()

    def prepare_runs():
        # Bank 2 stays mapped. T2 follows the last sprite page and T3
        # points at the packed atlas. Preserve the latter for the caller.
        nohop();label('prepare_runs')
        LD('romPath');ANDI(64);BNE('.native')
        MOVW(T3,R18);LDW(T2);SUBI(111);STW(R13)
        MOVIW(0xff00,T2);MOVQW(0,T3);LDWI(0x01a0);FILL()
        MOVQB(254,R14)
        label('.nextPose');PEEKV(R13);BEQ('.complete')
        ADDHI(255);POKEA(R14);INCV(R13);DEEKV(R13);STW(R15);ADDSV(2,R13)
        MOVQB(0,T2);LD(R14);ST(T2+1);MOVQB(19,R16)
        label('.emit');LDW(R15);ADDI(2);PEEK();BEQ('.finish');STW(R17)
        MOVIW('.template',T3);COPYN(13)
        DEEKV(R15);STW(R19);LDW(T2);SUBI(12);DOKEA(R19)
        LDW(T2);SUBI(1);POKEA(R17)
        LDW(R15);ADDI(3);ADDW(R17);STW(R15);DBNE(R16,'.emit')
        label('.finish');LDI(255);POKE(T2);DEC(R14);BRA('.nextPose')
        label('.complete');MOVW(R18,T3)
        label('.native');RET()
        # 19 x 13 bytes plus RET fit in one page. Patch dx,dy and count.
        label('.template');LDWI(0);ADDW(R8);STW(T2);ADDSV(3,T3);COPYN(1)

    def rows():
        # dst, map address, pixel offset within cell, size, cell count
        nohop();label('terrain_band');switch(2)
        if not RECYCLE:MOVQB(16,R12)
        label('.cell')
        DEEKV(R9);ADDW(R10);STW(T3);MOVW(R8,T2);LDW(R11);BLIT()
        ADDSV(2,R9);ADDSV(8,R8);DBNE(R12,'.cell')
        switch(1);RET()

    # The cursor and limit are byte offsets into the word arrays. Match
    # the ordered prefix before doing any address arithmetic. A camera
    # change always drains the stack before recycling a terrain row.
    def actors():
        label('sprite_state')
        for key in ['used','retained','shadow','origin']:
            label(key);space(1)
        label('dirtyEnd');space(2)
        label('lastMusic');space(1)

    def effects():
        # SYS_Tones reads both sound-effect records on a single page.
        label('fxTracks');space(32)

    def pose():
        nohop();label('pose')
        LDW(R9);BLT('.skip');SUBI(136 if RECYCLE else 128);BGE('.skip')
        LDW(R10);BLE('.skip');SUBI(112);BGT('.skip')
        LD('used');STW(R16);SUBI(32);BGE('.skip')
        LD(R10);ST(R9+1)
        LD('retained');XORW(R16);BEQ('.append')
        LDXW(R16,'priorID');XORW(R8);BNE('.replace')
        LDXW(R16,'priorXY');XORW(R9);BNE('.replace')
        LD(R16);ADDI(2);ST('used')
        label('.skip');RET()
        label('.replace');PUSH();CALLI('erase');POP()
        label('.append')
        LDW(R8)
        if RECYCLE:ST(R21)
        LSLW();STW(R11)
        if RECYCLE:ADDW('pics')
        else:LDWI('pics');DEEK();ADDW(R11)
        DEEK();BEQ('.skip')
        ADDI(2);STW(R18)
        LDW(R8);STXW(R16,'priorID');LDW(R9);STXW(R16,'priorXY')
        if RECYCLE:LDXW(R11,0xfd00)
        else:LDWI('sizes');DEEK();ADDW(R11);DEEK()
        STW(R15);STXW(R16,'extent')
        if RECYCLE:
            # The native placer still owns an in-bounds save rectangle.
            # Only an exiting Snow runner needs a shifted mask within it.
            MOVW(R9,R22);LD(R9);SUBI(128);BLT('.normal');MOVQB(127,R9)
            label('.normal')
            label('place_entry')
            portable=pc()
        LD(R15);STW(R12);ADDWI('.half');PEEK();STW(R13)
        LD(R9);SUBW(R13);BGE('.positive');LDI(0)
        label('.positive');STW(R14);ADDW(R12);SUBI(128);BLE('.fits')
        LDI(128);SUBW(R12);ST(R14)
        label('.fits');LD('origin');ADDW(R14);ST(R14)
        LD(R15+1);STW(R12);LD(R10);SUBW(R12);BGE('.inside');LDI(0)
        label('.inside');STW(R12)
        if RECYCLE:
            # Only the vertical stage rotates the ring. A phase of zero
            # leaves every clipped top in the first 112 physical rows.
            LD('phase');BEQ('.direct');ADDW(R12)
            SUBI(112);BGE('.wrapFoot');ADDI(112);BRA('.wrapFoot')
            label('.direct');LD(R12)
        else:
            LDWI('phase');PEEK();ADDW(R12)
            SUBI(112);BGE('.wrapFoot');ADDI(112)
        label('.wrapFoot');ADDI(16);ST(R14+1)
        if RECYCLE:
            assert pc()-portable>=23
            label('place_done')
        LDW(R14);STW(R8);STXW(R16,'saved')
        MOVW(R15,R10);MOVW(R18,R9)
        LD(R16);ADDI(2);ST('used');ST('retained')
        if not EXTENDED:LDWI('leaves');DEEK();ADDW(R11);DEEK();STW(R20)
        LDI(0);JEQ('save_and_draw')
        label('.half');bytes(*[n//2 for n in range(17)])

    def paint():
        nohop();label('save_and_draw')
        PUSH();CALLI('save_patch')
        if RECYCLE:
            LD(R21);SUBI(31);JEQ('pellet31');SUBI(1);JEQ('pellet32')
            # Elevator poses $91/$92 are 18 lines tall. Keep their saved
            # rectangle at row zero but offset the visible runs upwards.
            LD('indoor');BEQ('.snowEdge')
            LD(R21);SUBI(145);BLT('.snowEdge');SUBI(2);BGE('.snowEdge')
            LD(R22+1);SUBI(18);BGE('.normalWidth');ST(R22+1)
            MOVQB(0,R22);LD(R10);STW(R12);LDI(0);JEQ('draw_pose')
            label('.snowEdge')
            LD(R22+1);XORI(80);BNE('.normalWidth')
            LD(R10);ADDWI('.ceil');PEEK();STW(R12)
            LD(R22);ADDW(R12);SUBI(128);BLE('.normalWidth')
            STW(R22)
            LD(R10);STW(R12);SUBW(R22);STW(R12);JGT('draw_pose')
            POP();RET()
            label('.normalWidth');MOVQW(0,R22)
        LDI(0);JEQ('draw_pose')
        if RECYCLE:
            label('.ceil');bytes(*[(n+1)//2 for n in range(17)])

    def pellet(index,raw):
        def draw():
            # Save/restore and dirty tracking have already happened. The
            # generic path handles the two possible split rows at the seam.
            nohop();label('pellet'+str(index))
            MOVQW(0,R22);LD(R8+1);SUBI(125);JGT('draw_pose')
            POP()
            i=0
            while raw[i+2]:
                x,y,n=raw[i:i+3]
                row=raw[i+3:i+3+n]
                assert x+n<=3 and y<3
                LDWI(x+256*y);ADDW(R8)
                if n==1:POKEQ(row[0])
                else:
                    DOKEI(row[0]+256*row[1])
                    if n==3:LDWI(x+256*y+2);ADDW(R8);POKEQ(row[2])
                i+=n+3
            RET()
        return draw

    def erase():
        nohop();label('erase');PUSH()
        LD('used');STW(R20 if RECYCLE else R16)
        label('.previous');LD('retained');XORW(R20 if RECYCLE else R16);BEQ('.erased')
        LD('retained');SUBI(2);ST('retained');STW(R16)
        LDXW(R16,'saved');STW(R14)
        LDXW(R16,'extent');STW(R15)
        CALLI('restore_patch')
        if not RECYCLE:LD('used');STW(R16)
        BRA('.previous')
        label('.erased')
        if RECYCLE:MOVW(R20,R16)
        POP();RET()

    def patch(restore):
        # R14 physical address, R15 width/height, R16 slot offset.
        # Save and restore in bank 1. Only transparent runs need bank 2.
        nohop();label('restore_patch' if restore else 'save_patch')
        LD(R16);LSLW(3);ADDHI(226 if RECYCLE else 225);STW(R17)
        tag='.restore' if restore else '.save'
        if RECYCLE:
            # The Plus builder caps height at 23. Earlier pages cannot wrap.
            LD(R14+1);SUBI(104);BLE(tag+'One')
        LD(R14+1);STW(R18);LD(R15+1);ADDW(R18);SUBI(128);BLE(tag+'One')
        ST(R19);LDI(128);SUBW(R18);ST(R15+1)
        for i in range(2):
            if i:label(tag+'One')
            if restore:MOVW(R14,T2);MOVW(R17,T3)
            else:MOVW(R17,T2);MOVW(R14,T3)
            LDW(R15);BLIT()
            LD('shadow');BEQ(tag+str(i))
            LDW('dirtyEnd');DOKEA(R14);ADDI(2);DOKEA(R15);ADDI(2);STW('dirtyEnd')
            label(tag+str(i))
            if not i:
                LD(R15+1);ADDI(226 if RECYCLE else 225);ST(R17+1);MOVQB(16,R14+1)
                LD(R19);ST(R15+1)
        RET()

    def sprite():
        # Unbanked vCPU7 destination with a 112-page wrap, X already clipped.
        nohop();label('draw_pose')
        if not RECYCLE:LDWI('romPath');PEEK();ST(R22)
        switch(2)
        if RECYCLE:
            # R12 is the visible width, R22 the rightward displacement.
            # Advance past the complete source span even on partial copies.
            LDW(R22);BEQ('.whole')
            MOVW(R9,T3);LDW(R8);ADDW(R22);STW(R8)
            label('.edge');DEEKV(T3);ADDW(R8);STW(T2)
            PEEKV(T3);STW(R13);ADDSV(2,T3)
            PEEKV(T3);BEQ('.painted');STW(R14);INCV(T3)
            LDW(T3);ADDW(R14);STW(R15)
            LDSB(T2+1);SUBI(16);BLT('.next')
            LDW(R12);SUBW(R13);BLE('.next');SUBW(R14);BGE('.fullEdge')
            ADDW(R14);BRA('.edgeCopy')
            label('.fullEdge');LDW(R14)
            label('.edgeCopy');COPY();BNE('.edgeCopy')
            label('.next');MOVW(R15,T3);BRA('.edge')
            label('.whole')
        LD(R10+1);STW(R12);LD(R8+1);ADDW(R12);SUBI(128);BGT('.seam')
        LD('romPath' if RECYCLE else R22);ANDI(64);BEQ('.portable')
        MOVIW(0xfa00,'sysFn');SYS(36);BRA('.painted')
        label('.portable')
        if not EXTENDED:
            LDW(R20);BEQ('.plainSpan')
            CALL(R20);BRA('.painted')
        label('.plainSpan');MOVW(R9,T3)
        if RECYCLE:
            LD(R21);ADDHI(255);PEEK();BEQ('.spanRow')
            ST(R20+1);MOVQB(0,R20);CALL(R20)
            # T3 now points to the first remaining span or the terminator.
        label('.spanRow');DEEKV(T3);ADDW(R8);STW(T2);ADDSV(2,T3)
        PEEKV(T3);BEQ('.painted');INCV(T3)
        label('.copySpan');COPY();BNE('.copySpan');BRA('.spanRow')
        label('.seam');MOVW(R9,T3)
        label('.row')
        # The clipped X plus span offset cannot carry into Y. Physical
        # pages 128..151 wrap to 16..39 at the video seam.
        DEEKV(T3);ADDW(R8);STW(T2);ADDSV(2,T3)
        LDSB(T2+1);BGE('.readyRow');SUBI(112);ST(T2+1)
        label('.readyRow')
        PEEKV(T3);BEQ('.painted');INCV(T3)
        label('.span');COPY();BNE('.span');BRA('.row')
        label('.painted');switch(1);POP();RET()

    def probe():
        nohop();label('features')
        for i,b in enumerate(b'GTR\x01'):
            LDWI(0x09f0+i);LUP(0);XORI(b);BNE('.stock')
        LDWI(0x09f4);LUP(0)
        if RECYCLE:
            # The native template assumes the centered shadow viewport.
            # Install it once in writable RAM, never branch on a ROM
            # feature in the per-sprite portable path.
            XORI(255);BNE('.older')
            # A legacy LUP into a NOP slot can return the index itself.
            # Require the extension tag before interpreting its flag byte.
            LDWI(0x09f5);LUP(0);XORI(0xa6);BNE('.full')
            LDWI(0x09f6);LUP(0);ANDI(1);BEQ('.full')
            MOVIW('place_native',T3);MOVIW('place_entry',T2);COPYN(23)
            label('.full');LDI(255);RET()
            label('.older');XORI(255)
        RET()
        label('.stock');LDI(0);RET()
        if RECYCLE:
            label('place_native')
            native=pc()
            MOVIW(0xed00,'sysFn');MOVIW(0x1080,R11);MOVIW(0x7080,R12)
            LD('phase');SYS(60);STW(R14);LDI(0);JEQ('place_done')
            assert pc()-native==23

    def rotate():
        nohop();label('map_rows')
        LD(R9);BEQ('.loop')
        MOVIW(0x7008,T2);LD(R8);LSLW(8);ADDI(16);STW(T3)
        MOVIW(0xf100,'sysFn');SYS(64);BNE('.end')
        label('.loop')
        # Portable path owns the offsets as well as the pages. The
        # Copy the suffix and prefix of one ring, splitting on page seams.
        MOVIW(0x110,T2);LD(R8);LSLW();STW(R10)
        ADDWI('ringTable');STW(T3);LDI(224);SUBW(R10)
        label('.suffix');COPY();BNE('.suffix')
        MOVIW('ringTable',T3);LDW(R10);BEQ('.end')
        label('.prefix');COPY();BNE('.prefix')
        label('.end');RET()

    def floor_at():
        # Positive coordinates divided by eight in the high byte.
        nohop();label('floor_at')
        LDW(R9);BLT('.noFloor');ADDWI(65536-1152);BGE('.noFloor')
        LD(R8);LSLW(5);STW(R10);LD(R10+1);LSLW();LDXW(vAC,'.floorBit');STW(R11)
        LDW(R9);LSLW(5);STW(R10);LD(R10+1);LSLW();LDXW(vAC,'floors');ANDW(R11);RET()
        label('.noFloor');LDI(0);RET()
        if pc()&1:bytes(0)
        label('.floorBit')
        for n in range(16):bytes((1<<n)&255,(1<<n)>>8)

    def move_round():
        # R8 -> x,y,dx,dy,ttl,kind. Preserve the last live tick when
        # ttl becomes zero. Return a signed screen Y, or -1 if clipped.
        nohop();label('move_round')
        LDXW(R8,4);STW(R11)
        LDSB(R11);STW(R12);DEEKV(R8);ADDW(R12);DOKE(R8)
        SUBW(R10);BLT('.clipped');ADDW(R10);ADDW(R10);SUBI(128);BGE('.clipped')
        LDSB(R11+1);STW(R12);LDXW(R8,2);ADDW(R12);STXW(R8,2)
        LDXW(R8,2);SUBW(R9);STW(R13);SUBW(R10);BLT('.clipped')
        SUBI(111);BGE('.clipped')
        if RECYCLE:
            # The low byte is a positive TTL, so the subtraction cannot
            # borrow from the adjacent weapon byte.
            LDXW(R8,6);SUBI(1);STXW(R8,6)
        else:
            LDW(R8);ADDI(6);PEEK();SUBI(1);ST(R12)
            LDW(R8);ADDI(6);POKEA(R12)
        LDW(R13);RET()
        label('.clipped');LDW(R8);ADDI(6);POKEQ(0);LDWI(65535);RET()

    def measure_poses():
        # Map bank-2 pose pointers into the unbanked LZ work buffer.
        # Width and height can cross a page. Copy both bytes together.
        nohop();label('measure_poses')
        LDWI(0x800);PEEK();ST(R12)
        LDWI(0x801);PEEK();STW(R13);LD(R12);SUBW(R13);ADDI(8);ST(R12+1)
        MOVQB(3,R12);MOVW('pics',R8);MOVIW(0xfd00,T2);MOVQB(160,R9)
        label('.measure');DEEKV(R8);BEQ('.unused')
        ADDW(R12);STW(T3);COPYN(2);BRA('.nextSize')
        label('.unused');ADDSV(2,T2)
        label('.nextSize');ADDSV(2,R8);DBNE(R9,'.measure');RET()

    def fall_target():
        # R8 is the shot. Test eight-byte enemy records in slot order.
        # Both deltas fit signed words, including clipped world Y.
        nohop();label('fall_target')
        LDWI('foeCount');PEEK();BEQ('.miss');STW(R10)
        DEEKV(R8);SUBI(7);STW(R11);LDXW(R8,2);SUBI(1);STW(R12)
        MOVIW('foe',R9)
        label('.scan')
        DEEKV(R9);SUBW(R11);BLT('.nextFoe');SUBI(15);BGE('.nextFoe')
        LDXW(R9,2);SUBW(R12);BLT('.nextFoe');SUBI(15);BGE('.nextFoe')
        LDXW(R9,4);STW(R13);LD(R13+1);BEQ('.nextFoe')
        LD(R13);SUBI(16);BLT('.hit');SUBI(3);BGE('.hit')
        label('.nextFoe');ADDSV(8,R9);DBNE(R10,'.scan')
        label('.miss');LDW('cam');BNE('.missReturn');MOVQW(0,R9)
        label('.hit');LDI(0);JEQ('waterfall_hit')
        label('.missReturn');RET()

    def friendly():
        # Both friendly slots use the same eight-byte Round layout.
        # Keep only the pointer across the C collision handlers.
        nohop();label('friendly');PUSH()
        MOVIW('shots',R8);CALLI('.friend');POP()
        MOVIW(v('shots')+8,R8)
        label('.friend');LDXW(R8,6);ANDI(255);BEQ('.idleShot')
        PUSH();MOVW(R8,'flying');MOVW('cam',R9);MOVQW(1,R10)
        CALLI('move_round');BLT('.endShot')
        LD('indoor');BEQ('.outdoorShot')
        LDWI(3*256+23);STW(R12);LDXW(R8,6);XORW(R12);BNE('.wallTest')
        LDW(R8);ADDI(4);POKEQ(0)
        label('.wallTest');LDXW(R8,2);SUBI(71);BGE('.showShot')
        CALLI('base_hit');BRA('.showShot')
        label('.outdoorShot');LD('stage');SUBI(5);BEQ('.iceShot')
        CALLI('fall_target');BRA('.showShot')
        label('.iceShot');CALLI('snow_hit')
        label('.showShot');MOVW('flying',R11);LDXW(R11,6);STW(R12)
        ANDI(255);BEQ('.endShot')
        DEEKV(R11);STW(R9);LDXW(R11,2);SUBW('cam');ADDI(1);STW(R10)
        LD(R12+1);SUBI(4);BEQ('.laser')
        LD(R12+1);ADDWI('.roundIDs');PEEK();BRA('.emitShot')
        label('.laser');LDXW(R11,4);STW(R13)
        LD(R13);BEQ('.beamUp');LD(R13+1);BEQ('.beamAcross')
        LD(R13);XORW(R13+1);ANDI(128);BEQ('.beamBack')
        LDI(37);BRA('.emitShot')
        label('.beamBack');LDI(38);BRA('.emitShot')
        label('.beamUp');LDI(35);BRA('.emitShot')
        label('.beamAcross');LDI(36)
        label('.emitShot');STW(R8);POP();LDI(0);JEQ('pose')
        label('.endShot');POP()
        label('.idleShot');RET()
        label('.roundIDs');bytes(31,31,34,32)

    def transfer():
        nohop();label('transfer')
        MOVW(R8,T2);MOVW(R9,T3);LDW(R10);BLIT();RET()

    def flush():
        nohop();label('flush')
        label('.rect');DEEKV(R8);BEQ('.empty');STW(T3)
        SUBI(128);STW(T2);ADDSV(2,R8);DEEKV(R8);BLIT()
        ADDSV(2,R8);BRA('.rect')
        label('.empty');RET()

    code=[]
    for name,table in GAINS.items():
        def gain(name=name,table=table):
            label(name);bytes(*table)
        code.extend([("EXPORT",name),("DATA",name,gain,16,16)])
    def scratch(name,address,size):
        def reserve():
            label(name);space(size)
        return [('BSS',name,reserve,size,2),('PLACE',name,address,address+size-1),('EXPORT',name)]
    for i,key in enumerate(['saved','extent','priorXY','priorID']):
        code.extend(scratch(key,0xf900+32*i,32))
    code.extend(scratch('changes',0xf980,260))
    # The last dirty rectangle ends at $fa84. The level starts with
    # reset_rounds and clears enemy hp before any slots are examined.
    code.extend(scratch('foe',0xfa84,80))
    code.extend(scratch('rounds',0xfad4,24))
    code.extend(scratch('shots',0xfaec,16))
    code.extend(scratch('ringTable',0xfb00,224))
    code.extend([('IMPORT','floors'),('EXPORT','floor_at'),('CODE','floor_at',floor_at)])
    if RECYCLE:
        code.extend([('IMPORT','base_hit'),('IMPORT','waterfall_hit'),('IMPORT','snow_hit'),
                     ('IMPORT','foeCount'),('EXPORT','fall_target'),('CODE','fall_target',fall_target),
                     ('EXPORT','friendly'),('CODE','friendly',friendly),
                     ('EXPORT','measure_poses'),('CODE','measure_poses',measure_poses)])
        for symbol in ['place_entry','place_done','place_native']:
            code.append(('EXPORT',symbol))
        code.extend([('EXPORT','replay'),('CODE','replay',replay),('PLACE','replay',0x200,0x6ff)])
        code.extend([('EXPORT','prepare_runs'),('CODE','prepare_runs',prepare_runs),('PLACE','prepare_runs',0x200,0x6ff)])
        for index,raw in SHOTS.items():
            sym='pellet'+str(index)
            code.extend([('EXPORT',sym),('CODE',sym,pellet(index,raw))])
        def hot(name):
            size=2 if name in ('cam','px','py','vy','pics','flying') else 1
            def loc():
                label(name);space(size)
            return [('BSS',name,loc,size,size),('PLACE',name,0,255),('EXPORT',name)]
        for key in ('cam','px','py','vy','pics','stage','room','demo','partner','weapon','phase','romPath',
                    'frame','ticks','hit','done','indoor','face','grounded','delay','flying'):
            code.extend(hot(key))
    else:code.extend(('IMPORT',key) for key in ('romPath','phase','pics','sizes','leaves'))
    if EXTENDED:code.extend([('EXPORT','seed'),('CODE','seed',seed),('EXPORT','gather'),('CODE','gather',gather)])
    code.extend([('EXPORT','title_expand'),('CODE','title_expand',title_expand)])
    if RECYCLE:code.extend([('EXPORT','recycle'),('CODE','recycle',recycle)])
    code.extend([('BSS','sprite_state',actors,7,2),('PLACE','sprite_state',0,255),('EXPORT','lastMusic')])
    code.extend([('EXPORT','fxTracks'),('BSS','fxTracks',effects,32,32),('PLACE','fxTracks',0xfbe0,0xfbff)])
    for key in ['used','retained','shadow','origin','dirtyEnd']:code.append(('EXPORT',key))
    for key,fn in [('pose',pose),('save_and_draw',paint),('erase',erase),('move_round',move_round),('save_patch',lambda:patch(False)),('restore_patch',lambda:patch(True))]:
        code.extend([('EXPORT',key),('CODE',key,fn)])
    for key,fn in [('first_stage',first),('stage_art',load),('overlay_boot',boot),('unpack',unpack),('install',install),
                   ('terrain_band',rows),('draw_pose',sprite),('features',probe),('map_rows',rotate),('transfer',transfer),('flush',flush)]:
        code.extend([('EXPORT',key),('CODE',key,fn)])
        if fn in [load,install,rows,sprite]:code.append(('PLACE',key,0x200,0x6ff))
    module(name='campaign.s',code=code)
scope()
