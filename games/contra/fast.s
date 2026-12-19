# R8 screen rectangle, R9 hidden scratch, R10 height:width.
def scope():
    def enter():
        MOVIW('SYS_ExpanderControl_v4_40','sysFn')
        LDWI('ctrlBits_v5');PEEK();STW(R23);ANDI(60);ORI(128);SYS(40)

    def restore():
        LDW(R23);SYS(40)

    def edge():
        nohop();label('edge')
        MOVW(R8,R16);MOVW(R9,R13);MOVW(R10,R17)
        # One more world column enters on the right. Resolve the
        # 16-pixel tile and its 8-pixel quadrant without C division.
        LD('scrolled');STW(R19);LDW('camera');ADDI(128);SUBW(R19);STW(R10)
        ANDI(7);STW(R11)
        LDW(R10);LSLW(4);STW(R8)
        LD(R8+1);STW(R8);LSLW(3);SUBW(R8);ADDWI(0xc200);STW(R8)
        LD(R10);ANDI(8);BEQ('.left')
        MOVIW(0xc502,R9);BRA('.dest')
        label('.left');MOVIW(0xc500,R9)
        label('.dest');LD(R10);ADDI(16);ST(R10);MOVQB(16,R10+1)
        # The hidden composition area moves with the circular buffer.
        LD(R10);ADDI(16);ST(T2);MOVQB(16,T2+1);MOVQW(0,T3)
        # Normally only the first 32 scratch rows have been touched.
        # A companion or capsule can dirty the rest of the current
        # 32-column block, up to 63 columns ahead. Retire those rows until the block has passed.
        LDWI('wideScratch');PEEK();BEQ('.short')
        SUBW(R19);BGT('.tail');LDI(0)
        label('.tail');ST(R14);LDWI('wideScratch');POKEA(R14)
        LDWI(0x5801);BRA('.erase')
        label('.short');LDWI(0x2001)
        label('.erase');STW(R14);FILL()
        LD('scrolled');XORI(2);BNE('.beam')
        INC(T2);MOVQB(16,T2+1);LDW(R14);FILL()
        # The beam has already passed the top of the field. Publish the
        # offset and stream both borders behind it, before the next scan.
        label('.beam')
        start,end=((152,176),(162,236),(188,226))[VIDEO_MODE-1]
        LD('videoY');SUBI(start);BLT('.beam');SUBI(end-start);BGE('.beam')
        LD('camera');ST(R15);LDWI(0x111);POKEA(R15)
        # High capsules must be visible before the beam reaches the
        # first rows of the next scan. Lower patches follow inside stream.
        LDWI('pickupDest');DEEK();BEQ('.edges');STW(T2)
        LD(T2+1);SUBI(70);BGE('.edges')
        LDW(R13);ADDHI(64);STW(T3);LDWI('pickupSize');DEEK();BLIT()
        LDWI('pickupDest');DOKEQ(0)
        label('.edges');PUSH();CALLI('stream');POP();RET()

    def stream():
        nohop();label('stream');enter()
        MOVQB(7,R12)
        LD(R10);XORI(128);ST(T2);MOVQB(16,T2+1);MOVQW(0,T3)
        # In Mode 2 the commit cannot begin before row 81. Clear
        # through row 75 now, before a second actor delays the tail.
        top=68 if VIDEO_MODE==2 else 64
        # ROMv7 FILL runs a four-row vertical loop only at width one.
        # Two such passes are cheaper than one width-two rectangle.
        LDWI(top*256+1);FILL()
        LD('scrolled');XORI(2);BNE('.column')
        INC(T2);MOVQB(16,T2+1);LDWI(top*256+1);FILL()
        label('.column')
        PEEKV(R8);INCV(R8)
        # The incoming black margin already contains the sky colour.
        XORI(19);BEQ('.sky');XORI(19);LSLW(3);ADDW(R9);STW(R14)
        DEEKV(R14);ADDW(R11);STW(T3);MOVW(R10,T2);LD('scrolled');ADDHI(8);BLIT()
        LDXW(R14,4);ADDW(R11);STW(T3);LDW(R10);ADDHI(8);STW(T2)
        LD('scrolled');ADDHI(8);BLIT()
        label('.sky');LDW(R10);ADDHI(16);STW(R10)
        LD(R12);XORI(5);BNE('.bottom')
        LDWI('pickupDest');DEEK();BEQ('.publishMate')
        STW(T2);LDW(R13);ADDHI(64);STW(T3);LDWI('pickupSize');DEEK();BLIT()
        LDWI('pickupDest');DOKEQ(0)
        label('.publishMate');LDWI('mateDest');DEEK();BEQ('.one')
        STW(T2);LDW(R13);ADDHI(32);STW(T3);LDWI('mateSize');DEEK();BLIT()
        LDWI('mateDest');DOKEQ(0)
        label('.one');MOVW(R16,T2);MOVW(R13,T3);LDW(R17);BLIT()
        BRA('.continue')
        label('.bottom');LD(R12);XORI(4 if VIDEO_MODE==2 else 3);BNE('.continue')
        # Retire the bottom of the outgoing column only once the beam
        # has passed it. Clearing all rows together cuts off the water.
        # Skipping sky can bring us here while the bottom is scanning.
        # Odd videoY values denote vertical blank.
        label('.water');LD('videoY');ANDI(1);BNE('.retire')
        LD('videoY');SUBI(144);BLT('.retire');SUBI(94);BLT('.water')
        label('.retire');LD(R10);XORI(128);ST(T2);MOVQB(16+top,T2+1);MOVQW(0,T3)
        LDWI((112-top)*256+1);FILL()
        LD('scrolled');XORI(2);BNE('.continue')
        INC(T2);MOVQB(16+top,T2+1);LDWI((112-top)*256+1);FILL()
        label('.continue');DBNE(R12,'.column');restore();RET()

    def bullets():
        # DEEK/DOKE wrap at X=255, exactly like the video ring. Track
        # the physical addresses across scrolls, restoring in reverse.
        tryhop(132);label('bullet_put');PUSH()
        LD('camera');ST(R18)
        MOVIW(0x2f2f,R10)
        for i in range(4):
            tryhop(69)
            if i==3:MOVIW(0x0707,R10)
            skip='.skip'+str(i)
            LDW(v('shots')+2*i);BEQ(skip)
            ADDHI(8);STW(R14);LD(R14);ADDW(R18);ST(R14)
            LDW(R14);STW(v('shotAddr')+2*i)
            DEEKV(R14);STW(R15);LDW(R10);DOKE(R14)
            INC(R14+1);DEEKV(R14);STW(R16);LDW(R10);DOKE(R14)
            LDWI(v('shotSave')+4*i);DOKEA(R15);ADDI(2);DOKEA(R16)
            label(skip)
        POP();RET()
        tryhop(66);label('bullet_restore');PUSH()
        # Keep the last volley visible if the beam is about to scan it.
        LD('heroY');LSLW();SUBI(53);STW(R12)
        label('.waitshot');LD('videoY');SUBW(R12);ANDI(255);SUBI(39);BLT('.waitshot')
        for i in reversed(range(4)):
            tryhop(49)
            skip='.clean'+str(i)
            LDW(v('shotAddr')+2*i);BEQ(skip);STW(R14)
            MOVQW(0,v('shotAddr')+2*i)
            LDWI(v('shotSave')+4*i);DEEK();DOKE(R14);INC(R14+1)
            LDWI(v('shotSave')+4*i+2);DEEK();DOKE(R14)
            label(skip)
        POP();RET()

    def clip():
        # Restore just the slugs crossing a pending patch. Positions
        # are physical, and comparisons must wrap at the page seam.
        tryhop(64);label('clip_shots');PUSH()
        LD(R8);SUBI(1);STW(R17);INCV(R9)
        for i in reversed(range(4)):
            tryhop(56)
            p=v('shotAddr')+2*i
            skip='.miss'+str(i)
            LD(p);SUBW(R17);ANDI(255);SUBW(R9);BGE(skip)
            LDW(p);BEQ(skip);STW(R14);MOVQW(0,p)
            LDWI(v('shotSave')+4*i);DEEK();DOKE(R14);INC(R14+1)
            LDWI(v('shotSave')+4*i+2);DEEK();DOKE(R14)
            label(skip)
        POP();RET()

    def isolated():
        # R8..R11 hold the half-open patch, R12 the slot being updated.
        # Most slots are empty. Test their widths before calculating
        # any addresses in the other three arrays.
        nohop();label('isolated')
        MOVQW(7,R13)
        label('.slot');DEC(R13)
        LDW(R13);ADDWI('oldW');PEEK();BEQ('.next');STW(R14)
        LDW(R13);XORW(R12);BEQ('.next')
        LDW(R13);LSLW();LDXW(vAC,'oldX');STW(R15);SUBW(R10);BGE('.next')
        LDW(R15);ADDW(R14);SUBW(R8);BLE('.next')
        LDW(R13);ADDWI('oldY');PEEK();STW(R15);SUBW(R11);BGE('.next')
        LDW(R13);ADDWI('oldH');PEEK();ADDW(R15);SUBW(R9);BLE('.next')
        LDI(0);RET()
        label('.next');LD(R13);BNE('.slot');LDI(1);RET()

    def advance():
        tryhop(96);label('advance');PUSH()
        # R8 camera delta, R9 box or gate left edge, R10 capsule.
        # Position = y*256+x, velocity = dy*256+dx. Viewport bounds
        # leave room on both sides, so signed dx never carries into y.
        MOVQB(15,R14);LD('room');XORI(12);BNE('.box');MOVQB(32,R14)
        label('.box');MOVQB(0,R14+1);MOVIW('candidates',R13)
        # Skip all three object windows when firing over empty terrain.
        LDW(R9);ORW(R10);ORW(R11);STW(R12)
        MOVQW(0,R15);LDWI('weapon');PEEK();XORI(2);BNE('.plain')
        LDWI('logicFrame');PEEK();ANDI(8);BEQ('.up');MOVQB(255,R15+1);BRA('.plain')
        label('.up');MOVQB(1,R15+1)
        label('.plain')
        LD('enemyX');SUBI(4);STW(R16)
        LDW(R11);SUBI(6);STW(R19)
        LD('heroX');SUBI(4);STW(R11)
        LDW(R10);SUBI(6);STW(R10)
        LDW(R15);SUBW(R8);STW(R15)
        for i in range(4):
            tryhop(135)
            p=v('shots')+2*i
            step='.nextshot'+str(i)
            hit='.hit'+str(i)
            discard='.discard'+str(i)
            LDW(p);BEQ(step);ADDW(v('velocity')+2*i)
            if i<2:ADDW(R15)
            else:SUBW(R8)
            STW(p)
            LD(p);SUBI(16);ANDI(255);SUBI(127);BGE(discard)
            LD(p+1);SUBI(8);ANDI(255);SUBI(111);BGE(discard)
            if i==3:
                LD(p);SUBW(R11);ANDI(255);SUBI(9);BGE(step)
            else:
                LD(p);SUBW(R16);ANDI(255);SUBI(9);BLT(hit)
                LDW(R12);BEQ(step)
                LD(p);SUBW(R9);ANDI(255);SUBW(R14);BLT(hit)
                LD(p);SUBW(R10);ANDI(255);SUBI(13);BLT(hit)
                LD(p);SUBW(R19);ANDI(255);SUBI(13);BGE(step)
            label(hit);LDI(i);POKE(R13);INCV(R13);BRA(step)
            label(discard);MOVQW(0,p)
            # If a shot exits on the left during a pan, its old
            # underlay must not put two pixels back in the black bar.
            saved=v('shotAddr')+2*i
            LD(R8);BEQ(step);LDW(saved);BEQ(step);STW(R18)
            LD(R18);SUBW('camera');ANDI(255);XORI(15);BNE(step)
            LDWI(v('shotSave')+4*i);POKEQ(0)
            LDWI(v('shotSave')+4*i+2);POKEQ(0)
            label(step)
        LDW(R13);ADDWI(65536-v('candidates'));POP();RET()

    def slide():
        # Reuse the old terrain for one or two pixels. Only the new
        # strip needs a screen read. The player stays live until edge.
        nohop();label('slide');PUSH()
        MOVW(R8,R12);MOVW(R9,R13);MOVW(R10,R18)
        LD('scrolled');STW(R19);LD(R10);ADDW(R19);STW(R9);CALLI('clip_shots')
        MOVW(R12,R8);MOVW(R13,R9);MOVW(R18,R14)
        MOVIW(v('under')+10,R20);LD(R9+1);XORI(16);BEQ('.backup')
        MOVIW(v('under')+8,R20)
        label('.backup');DEEKV(R20);STW(R17)
        LD(R17);ADDW(R19);SUBI(225);BLT('.room')
        # Reset the window at the end of a strip. The caller's stack
        # and the live pointers are still in the program bank here.
        MOVW(R17,R9);MOVW(R17,R8);MOVQB(208,R8);MOVW(R8,R17)
        CALLI('rect_copy');MOVW(R12,R8);MOVW(R13,R9)
        label('.room');LDW(R17);ADDW(R19);DOKE(R20)
        CALLI('slide_bg')
        MOVW(R11,R9);CALLI('paint')
        MOVW(R12,R8);MOVW(R13,R9);LDW(R14);ADDW(R19);STW(R10)
        LD(R13+1);XORI(16);BNE('.mate')
        if VIDEO_MODE in (1,2):
            # In slow scenes a whole scan can elapse after clipping
            # the previous muzzle pixels. Publish a lone round as soon
            # as it clears both the old and the new runner patches.
            p=v('shots');a=v('shotAddr')
            if VIDEO_MODE==2:
                LD('partner');BEQ('.ready')
            LDW(a);ORW(a+2);ORW(a+6);BNE('.ready')
            # A saved companion round can stay behind the new one.
            LDW(a+4);BEQ('.clear')
            LD(a+4);SUBW('camera');ANDI(255);SUBI(88);BGE('.ready')
            label('.clear')
            LDW(p+6);BNE('.ready')
            LDWI('pickupDest');DEEK();BNE('.ready')
            if VIDEO_MODE==1:
                LDWI('mateDest');DEEK();BNE('.ready')
            LD(p);BEQ('.second')
            LDW(p+2);BNE('.ready');LD(p);BRA('.range')
            label('.second');LD(p+2)
            label('.range');SUBI(89);BLT('.ready');SUBI(52);BGE('.ready')
            # Defer P2 until the companion patch is committed.
            MOVW(p+4,R21);MOVQW(0,p+4)
            MOVW(R10,R20);CALLI('bullet_put');MOVW(R20,R10)
            MOVW(R21,p+4)
            label('.ready')
        CALLI('edge');POP();RET()
        label('.mate');LDWI('mateDest');DOKEA(R8);LDWI('mateSize');DOKEA(R10);POP();RET()

    def slide_bg():
        # Append just the newly exposed columns. The old and new
        # backgrounds share storage until the next window reset.
        nohop();label('slide_bg');enter()
        LD(R10);STW(R15);ADDW(R17);STW(T2)
        LDW(R8);ADDW(R15);ST(T3);LD(R8+1);ST(T3+1)
        LD('scrolled');ST(R15);LD(R10+1);ST(R15+1);LDW(R15);BLIT()
        MOVW(R17,T3);MOVW(R9,T2);LDW(R10);ADDW(R19);BLIT()
        LDW(R9);ADDW(R19);STW(R8)
        restore();RET()

    def bridge_base():
        # 32x24 at y=48, starting eight pixels before a 16px deck.
        # Fetch four aligned strips with no division or clipping loop.
        nohop();label('bridge_base');enter()
        # Cache three 32x8 bands in the unused top eight art pages.
        # A deck write or a new burst origin invalidates the snapshot.
        MOVW(R9,R15);LDWI('bridgeCache');DEEK();XORW(R8);BNE('.miss')
        MOVIW(0xf800,R16);MOVQB(3,R17)
        label('.fetch');MOVW(R15,T2);MOVW(R16,T3);LDWI(0x0820);BLIT()
        LDW(R15);ADDHI(8);STW(R15);ADDSV(32,R16);DBNE(R17,'.fetch')
        restore();RET()
        label('.miss');LDWI('bridgeCache');DOKEA(R8)
        LDW(R8);LSLW(4);STW(R8);LD(R8+1);STW(R8)
        LSLW(3);SUBW(R8);ADDWI(0xc202);STW(R8)
        MOVIW(0xc502,R10);MOVQB(4,R11)
        label('.deck')
        PEEKV(R8);LSLW(3);ADDW(R10);LDXW(vAC,4);STW(T3)
        MOVW(R9,T2);LDWI(0x0808);BLIT()
        LDW(R8);ADDI(1);PEEK();LSLW(3);ADDW(R10);STW(R12)
        DEEKV(R12);STW(T3);LDW(R9);ADDHI(8);STW(T2);LDWI(0x0808);BLIT()
        LDXW(R12,4);STW(T3);LDW(R9);ADDHI(16);STW(T2);LDWI(0x0808);BLIT()
        ADDSV(8,R9);LD(R10);XORI(2);ST(R10);BNE('.deckNext')
        ADDSV(7,R8)
        label('.deckNext');DBNE(R11,'.deck')
        MOVIW(0xf800,R16);MOVQB(3,R17)
        label('.save');MOVW(R15,T3);MOVW(R16,T2);LDWI(0x0820);BLIT()
        LDW(R15);ADDHI(8);STW(R15);ADDSV(32,R16);DBNE(R17,'.save')
        restore();RET()

    def rebuild():
        # Clip the patch against each 8x8 cell once. R8..R12 are the
        # world X, field Y, width, remaining height and scratch address.
        nohop();label('rebuild');enter()
        # Convert world X to a map address just once per patch. The
        # second half of each 16px tile advances the map by seven rows.
        LDW(R8);LSLW(4);STW(R18);LD(R18+1);STW(R18)
        LSLW(3);SUBW(R18);ADDWI(0xc200);STW(R21)
        MOVIW(0xc500,R22);LD(R8);ANDI(8);BEQ('.strip');ADDSV(2,R22)
        label('.strip')
        LD(R9);ANDI(7);ST(R17+1);STW(R18)
        LDI(8);SUBW(R18);ST(R16+1);SUBW(R11);BLE('.height')
        LD(R11);ST(R16+1)
        label('.height')
        LD(R9);LSLW(4);STW(R19);LD(R19+1);ADDW(R21);STW(R19)
        MOVW(R22,R20);LD(R9);ANDI(8);BEQ('.upper');ADDSV(4,R20)
        label('.upper');MOVW(R10,R14);MOVW(R12,R15)
        LD(R8);ANDI(7)
        label('.cell');ST(R17);STW(R18)
        LDI(8);SUBW(R18);ST(R16);SUBW(R14);BLE('.width')
        LD(R14);ST(R16)
        label('.width')
        PEEKV(R19);LSLW(3);ADDW(R20);DEEK();ADDW(R17);STW(T3)
        MOVW(R15,T2);LDW(R16);BLIT()
        LD(R16);STW(R18);LDW(R14);SUBW(R18);BLE('.rowDone');STW(R14)
        LDW(R15);ADDW(R18);STW(R15)
        LD(R20);XORI(2);ST(R20);ANDI(2);BNE('.right')
        ADDSV(7,R19)
        label('.right');LDI(0);BRA('.cell')
        label('.rowDone')
        LD(R16+1);STW(R18);ADDW(R9);STW(R9)
        LD(R12+1);ADDW(R18);ST(R12+1)
        LDW(R11);SUBW(R18);STW(R11);BGT('.strip');restore();RET()

    def present():
        # A non-scrolling pose change can cross the beam as well. Do
        # not split the player's head and legs between different poses.
        nohop();label('present')
        MOVW(R8,T2);MOVW(R9,T3)
        LD(R8+1);LSLW();SUBI(28);STW(R11)
        LD(R10+1);LSLW();ADDI(14);STW(R12)
        label('.safe');LD('videoY');SUBW(R11);ANDI(255);SUBW(R12);BLT('.safe')
        LDW(R10);BLIT();RET()

    def patch():
        nohop();label('compose');enter()
        # R8 scratch, R9 screen, R10 union size. R11,R12 old/new
        # positions within scratch. R13 backup. R14,R15 old/new sizes.
        MOVW(R8,T2);MOVW(R9,T3);LDW(R10);BLIT()
        MOVW(R11,T2);MOVW(R13,T3);LDW(R14);BLIT()
        MOVW(R13,T2);MOVW(R12,T3);LDW(R15);BLIT();restore();RET()

    def mate():
        # These descriptors are read while the art bank is mapped.
        label('bridgeCache');space(2);label('mateDest');space(2);label('mateSize');space(2)
        label('pickupDest');space(2);label('pickupSize');space(2)

    def positions():
        label('shots');space(8)
    def addresses():
        label('shotAddr');space(8)
    def speeds():
        label('velocity');space(8)

    def hotvar(name):
        size=2 if name=='camera' else 1
        def loc():
            label(name);space(size)
        return [('BSS',name,loc,size,size),('PLACE',name,0,255),('EXPORT',name)]
    hot=[]
    for key in ('camera','heroX','heroY','heroPose','scrolled','halfX','partner',
                'room','ticks','enemyX','enemyY','enemyHP','mateX','mateY','matePose','footing','lastMusic'):
        hot.extend(hotvar(key))

    module(name='fast.s',code=hot+[
        ('BSS','shots',positions,8,2),('PLACE','shots',0,255),('EXPORT','shots'),
        ('BSS','velocity',speeds,8,2),('PLACE','velocity',0,255),('EXPORT','velocity'),
        ('BSS','shotAddr',addresses,8,2),('PLACE','shotAddr',0,255),('EXPORT','shotAddr'),
        ('BSS','mateDest',mate,10,2),('EXPORT','bridgeCache'),('EXPORT','mateDest'),('EXPORT','mateSize'),
        ('IMPORT','under'),('IMPORT','rect_copy'),('IMPORT','wideScratch'),('IMPORT','shotSave'),('EXPORT','pickupDest'),('EXPORT','pickupSize'),
        ('IMPORT','logicFrame'),('IMPORT','candidates'),('IMPORT','weapon'),
        ('EXPORT','clip_shots'),('CODE','clip_shots',clip),
        ('IMPORT','oldX'),('IMPORT','oldY'),('IMPORT','oldW'),('IMPORT','oldH'),
        ('EXPORT','isolated'),('CODE','isolated',isolated),
        ('EXPORT','advance'),('CODE','advance',advance),
        ('IMPORT','rooms'),('IMPORT','shapes'),('IMPORT','paint'),
        ('EXPORT','rebuild'),('CODE','rebuild',rebuild),
        ('EXPORT','present'),('CODE','present',present),
        ('EXPORT','slide'),('CODE','slide',slide),('CODE','slide_bg',slide_bg),
        ('CODE','stream',stream),
        ('EXPORT','bridge_base'),('CODE','bridge_base',bridge_base),
        ('EXPORT','edge'),('CODE','edge',edge),
        ('EXPORT','bullet_put'),('EXPORT','bullet_restore'),('CODE','bullet_put',bullets),
        ('EXPORT','compose'),('CODE','compose',patch)]+[('PLACE',k,0x200,0x6ff) for k in ('stream','slide_bg','rebuild','mateDest','compose','bridge_base')])
scope()
