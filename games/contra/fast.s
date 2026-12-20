# R8 screen rectangle, R9 hidden scratch, R10 height:width.
def scope():
    def enter():
        MOVIW('SYS_ExpanderControl_v4_40','sysFn')
        LDWI('ctrlBits_v5');PEEK();STW(R23);ANDI(60);ORI(128);SYS(40)

    def restore():
        LDW(R23);SYS(40)

    # Keep five rows of clearance between the outgoing strip and
    # the beam. The lower strip is retired separately near vblank.
    early=VIDEO_MODE==2 or (OPTIMIZED and VIDEO_MODE==1)
    top=52 if early else 64
    lower=2*top+8 if early else 144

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
        base=0xc500+(19*8 if COLUMNS else 0)
        MOVIW(base+2,R9);BRA('.dest')
        label('.left');MOVIW(base,R9)
        label('.dest');LD(R10);ADDI(16);ST(R10);MOVQB(16,R10+1)
        if TILES:
            LD(11);XORI(251);BEQ('.beam')
        elif WINDOW:
            # The viewport hides the entire ring outside the playfield.
            # Clear incoming columns once, including the black sky. Every
            # page is still hidden at the previous camera position.
            LD(11);XORI(251);BNE('.legacy')
            MOVW(R10,T2);MOVQW(0,T3);LDWI(0x7001);BRA('.erase')
            label('.legacy')
        # The hidden composition area moves with the circular buffer.
        LD(R10);ADDI(16);ST(T2);MOVQB(16,T2+1);MOVQW(0,T3)
        # Normally only the first 32 scratch rows have been touched.
        # A companion or capsule can dirty the rest of the current
        # 32-column block, up to 63 columns ahead. Retire those rows until the block has passed.
        LDWI('wideScratch');PEEK();BEQ('.twoSlots' if OPTIMIZED else '.short')
        SUBW(R19);BGT('.tail');LDI(0)
        label('.tail');ST(R14);LDWI('wideScratch');POKEA(R14)
        LDWI(0x6001 if OPTIMIZED else 0x5801);BRA('.erase')
        if OPTIMIZED:
            # Two 32-row slots for the runners. Deep pickup / water
            # scratch keeps all three protected until the ring advances.
            label('.twoSlots');LD('partner');BEQ('.short')
            LDWI(0x4001);BRA('.erase')
        label('.short');LDWI(0x2001)
        label('.erase');STW(R14);LD('scrolled');ST(R21)
        label('.eraseNext');MOVQB(16,T2+1);LDW(R14);FILL()
        INC(T2);DBNE(R21,'.eraseNext')
        # The beam has already passed the top of the field. Publish the
        # offset and stream both borders behind it, before the next scan.
        label('.beam')
        start,end=((152,176),(2*top+26,236),(188,226))[VIDEO_MODE-1]
        if OPTIMIZED and VIDEO_MODE==1:
            # Close the window 26 videoY units earlier to leave time for
            # both runners before the incoming fourth tile is scanned.
            start,end=130,150
        LD('videoY');SUBI(start);BLT('.beam');SUBI(end-start);BGE('.beam')
        if COLUMNS and VIDEO_MODE==2:
            # A late commit with two actors can miss the lower clear.
            # Reserve 24 videoY units only when the mate is queued.
            ADDI(24);BLT('.beamReady');LDWI('mateDest');DEEK();BNE('.beam')
            label('.beamReady')
        LD('camera');ST(R15);LDWI(0x111);POKEA(R15)
        # High capsules must be visible before the beam reaches the
        # first rows of the next scan. Lower patches follow inside stream.
        LDWI('pickupDest');DEEK();BEQ('.edges');STW(T2)
        LD(T2+1);SUBI(70);BGE('.edges')
        LDW(R13);ADDHI(64);STW(T3);LDWI('pickupSize');DEEK();BLIT()
        LDWI('pickupDest');DOKEQ(0)
        label('.edges')
        if TILES:
            LD(11);XORI(251);BEQ('.stream')
            clear_top()
            label('.stream')
        PUSH();CALLI('stream');POP();RET()

    def clear_top():
        LD(R10);XORI(128);ST(T2)
        if not WINDOW:MOVQB(16,T2+1)
        MOVQW(0,T3)
        # The first strip must end behind the beam at the earliest
        # allowed commit. Mode 2 starts at row 65, with rows 8..59 safe.
        # ROMv7 FILL runs a four-row vertical loop only at width one.
        LD('scrolled');ST(R21)
        label('.clearTop');MOVQB(16,T2+1);LDWI(top*256+1);FILL()
        INC(T2);DBNE(R21,'.clearTop')

    def stream():
        nohop();label('stream');enter()
        MOVQB(7,R12)
        if TILES:
            # The native strip also supplies the sky. Restore sysFn for
            # the bank switch before returning through the shared tail.
            LD(11);XORI(251);BNE('.column')
            LD('scrolled');MOVIW(0xf600,'sysFn');SYS(48)
            MOVIW('SYS_ExpanderControl_v4_40','sysFn')
            MOVQB(1,R12);BRA('.publish')
        else:
            if WINDOW:
                LD(11);XORI(251);BEQ('.column')
            clear_top()
        label('.column')
        PEEKV(R8);INCV(R8)
        # The incoming black margin already contains the sky colour.
        if COLUMNS:
            # R9 points to the sky entry. Negative offsets select a
            # vertically contiguous half-tile, positive ones use two cells.
            SUBI(19);BEQ('.sky')
            if VIDEO_MODE==2 and not WINDOW:BLT('.tall')
        else:
            XORI(19);BEQ('.sky');XORI(19)
        LSLW(3);ADDW(R9);STW(R14)
        DEEKV(R14);ADDW(R11);STW(T3);MOVW(R10,T2)
        if COLUMNS and (VIDEO_MODE!=2 or WINDOW):
            # The extra lower-clear branch leaves less room in this
            # page. Share the upper source and destination setup.
            LDW(R14);SUBW(R9);BLT('.tall')
        LD('scrolled');ADDHI(8);BLIT()
        LDXW(R14,4);ADDW(R11);STW(T3);LDW(R10);ADDHI(8);STW(T2)
        LD('scrolled');ADDHI(8);BLIT()
        if COLUMNS:
            BRA('.sky')
            label('.tall')
            if VIDEO_MODE==2 and not WINDOW:
                LSLW(3);ADDW(R9);DEEK();ADDW(R11);STW(T3);MOVW(R10,T2)
            LD('scrolled');ADDHI(16);BLIT()
        label('.sky');LDW(R10);ADDHI(16);STW(R10)
        LD(R12);XORI(5);BNE('.continue' if early else '.bottom')
        if TILES:label('.publish')
        LDWI('pickupDest');DEEK();BEQ('.publishMate')
        STW(T2);LDW(R13);ADDHI(64);STW(T3);LDWI('pickupSize');DEEK();BLIT()
        LDWI('pickupDest');DOKEQ(0)
        label('.publishMate');LDWI('mateDest');DEEK();BEQ('.one')
        STW(T2);LDW(R13);ADDHI(32);STW(T3);LDWI('mateSize');DEEK();BLIT()
        LDWI('mateDest');DOKEQ(0)
        label('.one');MOVW(R16,T2);MOVW(R13,T3);LDW(R17);BLIT()
        # With a second player, streaming another strip before the
        # lower clear can miss its deadline on a two-column advance.
        if not early:
            BRA('.continue')
            # Mode 1 has less time for vCPU work between scanlines.
            # Retire the lower strip after four tile rows instead of five.
            label('.bottom');LD(R12);XORI(4 if COLUMNS and VIDEO_MODE==1 else 3);BNE('.continue')
        # Retire the bottom of the outgoing column only once the beam
        # has passed it. Clearing all rows together cuts off the water.
        # Skipping sky can bring us here while the bottom is scanning.
        # Odd videoY values denote vertical blank.
        if WINDOW:
            LD(11);XORI(251);BEQ('.continue')
        label('.water');LD('videoY');ANDI(1);BNE('.retire')
        LD('videoY');SUBI(lower);BLT('.retire');SUBI(238-lower);BLT('.water')
        label('.retire');LD(R10);XORI(128);ST(T2)
        if not WINDOW:MOVQB(16+top,T2+1)
        MOVQW(0,T3)
        LD('scrolled');ST(R21)
        label('.clearFoot');MOVQB(16+top,T2+1);LDWI((112-top)*256+1);FILL()
        INC(T2);DBNE(R21,'.clearFoot')
        label('.continue');DBNE(R12,'.column');restore()
        LDI(0);JEQ('badge_faces')

    # Keep the two player underlays in the invisible right end of the
    # eight stationary HUD rows. BLIT wraps at the video ring seam.
    def store_round():
        nohop();label('store_round')
        LD(R15);BNE('.special');MOVIW(0x0202,T3);BRA('.placed')
        label('.special');LSLW();LSLW();ADDWI('boltDims');STW(T2)
        DEEKV(T2);STW(T3);LDXW(T2,2);ADDW(R14);STW(R14)
        for j,(lo,hi) in enumerate(((16,144),(16,128))):
            a=R14+j
            LD(a);SUBI(lo);BGE('.low%d'%j);MOVQB(lo,a);BRA('.ok%d'%j)
            label('.low%d'%j);SUBI(hi-8-lo);BLE('.ok%d'%j)
            LD(T3+j);STW(T2);LDI(hi);SUBW(T2);ST(T2)
            LD(a);SUBW(T2);BLE('.ok%d'%j);LD(T2);ST(a)
            label('.ok%d'%j)
        label('.placed');LD(R14);ADDW(R18);ST(R14)
        LDW(R17);DOKEA(R14)
        LD(R17);SUBI(v('shotAddr'));ADDWI(0x08b0);DOKEA(T3)
        MOVW(T3,R17)
        MOVW(R16,T2);MOVW(R14,T3);LDW(R17);BLIT()
        LD(R15);BNE('.mask')
        LDW(R10);DOKE(R14);INC(R14+1);LDW(R10);DOKE(R14);RET()
        # Sprite $1f is shared by M and the first spread frame.
        label('.mask')
        for i in (1,3,4,8,7,2,5,6,9):
            LD(R15);XORI(i);JEQ('round%d'%(1 if i==3 else i))
        RET()

    def dims():
        label('boltDims')
        for w,h,_ in [(2,2,[])]+list(BOLTS.values()):
            words(w+h*256,(-((w-1)//2)-256*((h-1)//2))&65535)

    def pixels(i):
        # Adjust only the low address byte in X. An eight-pixel
        # horizontal laser can straddle column 255 of the display.
        def body():
            nohop();label('round%d'%i)
            x=y=0
            for dx,dy,row in BOLTS[i][2]:
                for _ in range(dy-y):INC(R14+1)
                y=dy
                for j in range(0,len(row),2):
                    change=dx+j-x
                    if change==1:INC(R14)
                    elif change==2:INC(R14);INC(R14)
                    elif change:LD(R14);ADDI(change&255);ST(R14)
                    x=dx+j
                    if j+1<len(row):LDWI(row[j]+256*row[j+1]);DOKE(R14)
                    else:LDI(row[j]);POKE(R14)
            RET()
        return body

    def clean(i):
        if i<2:
            MOVW(R14,T2);MOVIW(0x08a0+i*8,T3)
            LDWI(0x08b0+i*2);DEEK();BLIT()
        else:
            LDWI(v('shotSave')+4*i);DEEK();DOKE(R14);INC(R14+1)
            LDWI(v('shotSave')+4*i+2);DEEK();DOKE(R14)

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
            ADDHI(8);STW(R14)
            if i<2:
                LDWI(v('bolt')+i);PEEK();STW(R15);XORI(3);BNE('.put'+str(i))
                LDWI(v('born')+i);PEEK();STW(R16)
                LD('logicFrame');SUBW(R16);ANDI(255);SUBI(16);BLT('.put'+str(i))
                INC(R15);SUBI(16);BLT('.put'+str(i));INC(R15)
                label('.put'+str(i))
                MOVIW(0x08a0+i*8,R16);MOVIW(v('shotAddr')+2*i,R17)
                CALLI('store_round');label(skip)
                continue
            LD(R14);ADDW(R18);ST(R14)
            LDW(R14);STW(v('shotAddr')+2*i)
            DEEKV(R14);STW(R15);LDW(R10);DOKE(R14)
            INC(R14+1);DEEKV(R14);STW(R16);LDW(R10);DOKE(R14)
            LDWI(v('shotSave')+4*i);DOKEA(R15);ADDI(2);DOKEA(R16)
            label(skip)
        POP();LDI(0);JEQ('badge_faces')
        tryhop(66);label('bullet_restore');PUSH()
        restore_shots()

    def faces():
        # Give the six by five face priority over projectiles. Saved
        # underlays still contain the badge. Do not touch a clipped
        # margin, an unopened capsule, or a hidden scratch column.
        nohop();label('badge_faces')
        LDWI(v('oldW')+1);PEEK();BEQ('.secondFace')
        MOVQW(1,R12);BRA('.activeFace')
        label('.secondFace');MOVQW(6,R12)
        label('.face')
        LDW(R12);ADDWI('oldW');PEEK();BEQ('.nextFace')
        label('.activeFace')
        LDW(R12);ADDWI('oldPose');PEEK();SUBI(124);BLT('.nextFace')
        LSLW();LDXW(vAC,'badgeAddr');ADDWI(0x0203);STW(T3)
        LDW(R12);LSLW();LDXW(vAC,'oldX');ADDI(19);ST(T2)
        SUBW('camera');SUBI(16);BLT('.nextFace');SUBI(123);BGE('.nextFace')
        LDW(R12);ADDWI('oldY');PEEK();ADDI(10);ST(T2+1)
        LDWI(0x0506);BLIT()
        label('.nextFace')
        LD(R12);XORI(6);BEQ('.doneFaces')
        MOVQW(6,R12);BRA('.face')
        label('.doneFaces');RET()

    def restore_shots():
        # Keep the last volley visible if the beam is about to scan it.
        p=v('shotAddr')
        LDW(p);ORW(p+2);ORW(p+4);ORW(p+6);BNE('.visible')
        POP();RET()
        label('.visible');LD('heroY');LSLW();SUBI(53);STW(R12)
        label('.waitshot');LD('videoY');SUBW(R12);ANDI(255);SUBI(39);BLT('.waitshot')
        if TILES:
            # The clipper compares an unsigned byte against a word.
            # A full 256-column span covers every live slot in the
            # same back-to-front order, including a wrapped projectile.
            MOVQW(1,R8);MOVQW(255,R9);POP();LDI(0);JEQ('clip_shots')
            return
        for i in reversed(range(4)):
            tryhop(49)
            skip='.clean'+str(i)
            LDW(v('shotAddr')+2*i);BEQ(skip);STW(R14)
            MOVQW(0,v('shotAddr')+2*i)
            clean(i)
            label(skip)
        POP();RET()

    def clip():
        # Restore just the slugs crossing a pending patch. Positions
        # are physical, and comparisons must wrap at the page seam.
        # Linker page hops may use vLR even on an empty slot walk.
        tryhop(64);label('clip_shots');PUSH()
        LD(R8);SUBI(1);STW(R17);INCV(R9)
        for i in reversed(range(4)):
            tryhop(68)
            if i==1:
                LDW(R17);SUBI(6);STW(R17);LDW(R9);ADDI(6);STW(R9)
            p=v('shotAddr')+2*i
            skip='.miss'+str(i)
            LDW(p);BEQ(skip)
            LD(p);SUBW(R17);ANDI(255);SUBW(R9);BGE(skip)
            MOVW(p,R14);MOVQW(0,p)
            clean(i)
            label(skip)
        POP();RET()

    def arc():
        # Original vertical acceleration is 35/256 NES pixels per tick.
        # Compare integer Y before and after to detect upward wrap.
        nohop();label('arc')
        LDWI('speed');DEEK();ADDI(35);STW(R8)
        LDWI('bodyY');DEEK();STW(R9);ADDW(R8);STW(R10)
        LDW(R8);BGE('.arc_store')
        LD(R9+1);STW(R9);LD(R10+1);SUBW(R9);BLE('.arc_store')
        MOVQW(0,R8);MOVQW(0,R10)
        label('.arc_store')
        LDWI('speed');DOKEA(R8);LDWI('bodyY');DOKEA(R10)
        LD(R10+1);LSLW(7);STW(R9)
        LD(R9+1);ADDI(6);ST('heroY');SUBI(20);BGE('.arc_upper')
        MOVQB(20,'heroY');BRA('.arc_pose')
        label('.arc_upper');SUBI(99);BLE('.arc_pose');MOVQB(119,'heroY')
        label('.arc_pose');LDWI('inAir');PEEK();BEQ('.arc_end')
        LDWI('roll');PEEK();STW(R9);ADDWI('spinseq');PEEK();ST('heroPose')
        LDWI('jumpLeft');PEEK();BEQ('.arc_right')
        LD('heroPose');ADDI(26);ST('heroPose')
        label('.arc_right');INC(R9);LD(R9);SUBI(20);BNE('.arc_save');MOVQB(0,R9)
        label('.arc_save');LDWI('roll');POKEA(R9)
        label('.arc_end');RET()

    def glide():
        # Copy only px, py, vx, vy, x and y. Anchor and the fly flag
        # remain in memory. Fractional X and Y pass through on a hit.
        nohop();label('glide')
        MOVW(R8,T3);MOVQW(R10,T2);COPYN(10)
        LDW(R8);ADDI(12);PEEK();STW(R15)
        LD(R11+1);STW(R16);LDW(R15);SUBW(R16);LSLW();ADDW(R13);STW(R13)
        ADDW(R11);STW(R11)
        LD(R11+1);LSLW(7);STW(R16);LD(R16+1);ST(R14+1)
        LDW(R10);ADDWI(384);STW(R10)
        LD(R10+1);SUBW(R9);ST(R10+1);ANDI(255);LSLW(7);STW(R16)
        LD(R16+1);ADDI(16);ST(R14);SUBI(140);BLT('.flying')
        MOVQB(0,R14)
        label('.flying');MOVW(R8,T2);MOVQW(R10,T3);COPYN(10);RET()

    def fall():
        # Project both 8.8 accumulators in one register pass. COPYN
        # preserves the final byte used for the render pass.
        nohop();label('fall')
        MOVW(R8,T3);MOVQW(R10,T2);COPYN(16)
        # R10 px, R11 py, R12 vx, R13 vy, R14 x:y,
        # R15 type:fly, R16 anchor:above, R17 rest:late.
        LDW(R10);ADDW(R12);STW(R10)
        LD(R10+1);SUBW(R9);ST(R10+1)
        ANDI(255);LSLW(7);STW(R18)
        LD(R18+1);ADDI(16);ST(R14);SUBI(20);BLT('.gone');SUBI(120);BGE('.gone')
        LD(R11+1);STW(R19);LDW(R11);ADDW(R13);STW(R11)
        LDW(R13);BLT('.rise')
        LD(R11+1);SUBW(R19);BGE('.project')
        LD(R16+1);BEQ('.gone');MOVQB(0,R16+1);BRA('.project')
        label('.rise');LD(R11+1);SUBW(R19);BLE('.project')
        MOVQB(1,R16+1)
        label('.project');LDI(0);ST(R14+1);STW(R20)
        LD(R16+1);BNE('.bounce')
        LD(R11+1);LSLW(7);STW(R18);LD(R18+1);ST(R14+1)
        LDW(R13);BLT('.bounce')
        LD(R11+1);SUBI(32);BLT('.bounce');SUBI(192);BGE('.bounce')
        MOVQB(1,R20)
        label('.bounce');LDW(R12);BLT('.west')
        LD(R14);SUBI(132);BLT('.gravity');BRA('.turn')
        label('.west');LD(R14);SUBI(28);BGE('.gravity')
        label('.turn');LDI(0);SUBW(R12);STW(R12)
        label('.gravity');LDW(R13);ADDI(16);STW(R13);BRA('.out')
        label('.gone');MOVQB(0,R14);MOVQW(0,R20)
        label('.out');MOVW(R8,T2);MOVQW(R10,T3);COPYN(16)
        # Negative means no terrain probe or pickup can be needed.
        LD(R20);JNE('item_floor')
        label('item_near')
        LD(R16+1);BNE('.away');LD(R14);BEQ('.away')
        LD(R17);BNE('.probe')
        LD('heroX');STW(R19);LD(R14);SUBW(R19);ADDI(10);ANDI(255);SUBI(21);BGE('.away')
        label('.probe');LD(R20);RET()
        label('.away');LDWI(65535);RET()

    def item_floor():
        # Reject empty terrain before returning to C. The dynamic bridge
        # mask only removes bits. Solid candidates still run surfaces(),
        # as do the separate eight-pixel columns at the fortress.
        nohop();label('item_floor')
        LD(R14);ADDW('camera');SUBI(16);LSLW(4);STW(R18)
        LD(R18+1);SUBI(100);BGE('.dynamic')
        LD(R18+1);LSLW();LDXW(vAC,'levels');STW(R18)
        LD(R11+1);ADDI(8);LSLW(4);STW(R19)
        LD(R19+1);LSLW();LDXW(vAC,'floorBit');ANDW(R18);BNE('.dynamic')
        MOVQB(0,R20);LDI(0);JEQ('item_near')
        label('.dynamic');LDI(1);RET()

    def isolated():
        # R8..R11 hold the half-open patch, R12 the slot being updated.
        # Most slots are empty. Test their widths before calculating
        # any addresses in the other three arrays.
        nohop();label('isolated')
        # Solo runner with no other visible slots except the bridge.
        # Reject vertically separated smoke before the full slot walk.
        LD(R12);XORI(5);BNE('.walk')
        LDWI('oldW');DEEK();BNE('.walk')
        LDWI(v('oldW')+3);DEEK();BNE('.walk')
        LDWI(v('oldW')+6);PEEK();BNE('.walk')
        LDWI(v('oldW')+2);PEEK();BEQ('.alone')
        LDW(R11);SUBI(48);BLE('.alone')
        LDW(R9);SUBI(72);BGE('.alone')
        LDWI(v('oldX')+4);DEEK();STW(R15);SUBW(R10);BGE('.alone')
        LDW(R15);ADDI(32);SUBW(R8);BLE('.alone')
        LDI(0);RET()
        label('.walk');MOVQW(7,R13)
        label('.slot');DEC(R13)
        LDW(R13);ADDWI('oldW');PEEK();BEQ('.next');STW(R14)
        LDW(R13);XORW(R12);BEQ('.next')
        LDW(R13);LSLW();LDXW(vAC,'oldX');STW(R15);SUBW(R10);BGE('.next')
        LDW(R15);ADDW(R14);SUBW(R8);BLE('.next')
        LDW(R13);ADDWI('oldY');PEEK();STW(R15);SUBW(R11);BGE('.next')
        LDW(R13);ADDWI('oldH');PEEK();ADDW(R15);SUBW(R9);BLE('.next')
        LDI(0);RET()
        label('.next');LD(R13);BNE('.slot');label('.alone');LDI(1);RET()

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
        LD('logicFrame');ANDI(8);BEQ('.up');MOVQB(255,R15+1);BRA('.plain')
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
            # step() clips all four saved patches at the left margin
            # before the framebuffer scroll, even for discarded shots.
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
        if VIDEO_MODE in (1,2) or OPTIMIZED:
            # In slow scenes a whole scan can elapse after clipping
            # the previous muzzle pixels. Publish a lone round as soon
            # as it clears both the old and the new runner patches.
            p=v('shots');a=v('shotAddr')
            LDWI('bolt');DEEK();BNE('.ready')
            LDW(a);ORW(a+2);ORW(a+6);BNE('.ready')
            # A saved companion round can stay behind the new one.
            LDW(a+4);BEQ('.clear')
            LD(a+4);SUBW('camera');ANDI(255);SUBI(88);BGE('.ready')
            label('.clear')
            LDW(p+6);BNE('.ready')
            LDWI('pickupDest');DEEK();BNE('.ready')
            if VIDEO_MODE==1 and not OPTIMIZED:
                LDWI('mateDest');DEEK();BNE('.ready')
            elif OPTIMIZED and VIDEO_MODE!=2:
                # A queued companion patch on the left cannot touch
                # the forward round. Check its right edge in world X.
                LDWI('mateDest');DEEK();BEQ('.leftclear');STW(R15)
                LDWI('mateSize');PEEK();STW(R16)
                LD(R15);SUBW('camera');ANDI(255);ADDW(R16);SUBI(90);BGE('.ready')
                label('.leftclear')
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

    def publish_plume():
        # A complete 32x24 patch is already in scratch. R8 is the world
        # origin, R9 scratch, R10 age and R11 old XOR new pose.
        nohop();label('publish_plume')
        LDW(R8);SUBW('camera');BLT('.fullPlume');SUBI(97);BGE('.fullPlume')
        LD(R10);SUBI(60);BGE('.fullPlume')
        LDWI('oldW');DEEK();BNE('.fullPlume')
        for slot in (3,6):
            LDWI(v('oldW')+slot);PEEK();BNE('.fullPlume')
        # Never trim through either actor. The caller then protects P1
        # and rewrites P2's old footprint in the original draw order.
        for slot in (5,4):
            clear='.clearPlume%d'%slot
            LDWI(v('oldW')+slot);PEEK();BEQ(clear);STW(R12)
            LDWI(v('oldY')+slot);PEEK();STW(R13);SUBI(72);BGE(clear)
            LDWI(v('oldH')+slot);PEEK();ADDW(R13);SUBI(48);BLE(clear)
            LDWI(v('oldX')+2*slot);DEEK();SUBW(R8);STW(R13);SUBI(32);BGE(clear)
            LDW(R13);ADDW(R12);BGT('.fullPlume')
            label(clear)
        LDW(R10);ADDWI('plumeIndex');PEEK();ADDWI('plumeBounds');STW(R12)
        PEEK();XORW(R11);BNE('.fullPlume')
        # Three aligned words: delta, top:left, height:width.
        # Only destination X wraps. Never carry across the video seam.
        LDXW(R12,2);STW(R13);ADDW(R9);STW(T3)
        LD(R13);ADDW(R8);ADDI(16);ST(T2)
        LD(R13+1);ADDI(56);ST(T2+1)
        LDXW(R12,4);BLIT();LDI(1);RET()
        label('.fullPlume');LDI(0);RET()

    def cached_deck():
        # Resolve the live center tile. An intact span or a retired
        # neighbor still uses the ordinary tile atlas.
        nohop();label('bridge_base');enter()
        LDWI('bridgeCache');DOKEA(R8)
        LDW(R8);LSLW(4);STW(R13);LD(R13+1);STW(R13)
        LSLW(3);SUBW(R13);ADDWI(0xc20a);PEEK()
        SUBI(20);BEQ('.firstDeck');SUBI(2);BEQ('.midDeck');SUBI(1);BNE('.live')
        LDI(16);BRA('.deckKey')
        label('.midDeck');LDI(8);BRA('.deckKey')
        label('.firstDeck');LDI(0)
        label('.deckKey');STW(R14);LSLW(3);ADDWI(0xf830);STW(R16)
        LD(R10);ADDW(R16);STW(R16)
        MOVQB(8,R11+1);LDW(R9);ADDW(R10);STW(R15)
        LD(R10+1);BNE('.deckBody')
        LD(R10);ADDW(R14);ADDHI(0xf8);STW(T3)
        MOVW(R15,T2);LDW(R11);BLIT()
        LDW(R15);ADDHI(8);STW(R15)
        label('.deckBody');MOVW(R16,T3);MOVW(R15,T2);LDW(R11);BLIT()
        LDW(R16);ADDI(32);STW(T3);LDW(R15);ADDHI(8);STW(T2);LDW(R11);BLIT()
        restore();RET()
        label('.live');MOVW(R9,R12);MOVQW(40,R9);MOVQW(32,R10);MOVQW(24,R11)
        LDI(0);JEQ('rebuild_mapped')

    def bridge_base():
        # 32x24 at y=48, starting eight pixels before a 16px deck.
        # Fetch four aligned strips with no division or clipping loop.
        nohop();label('bridge_base');enter()
        # Cache three 32x8 bands in the unused top eight art pages.
        # A deck write or a new burst origin invalidates the snapshot.
        MOVW(R9,R15);LDWI('bridgeCache');DEEK();XORW(R8);BNE('.miss')
        # R10 = top:left, R11 = width. The scratch rows are linear
        # while adjacent 8-row cache bands are 32 bytes apart.
        LDW(R9);ADDW(R10);STW(R15)
        LD(R10);ADDHI(0xf8);STW(R16);MOVQB(3,R17);MOVQB(8,R11+1)
        LD(R10+1);BEQ('.fetch')
        ADDSV(32,R16);DEC(R17)
        label('.fetch');MOVW(R15,T2);MOVW(R16,T3);LDW(R11);BLIT()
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
        if DECKS:label('rebuild_mapped')
        if BATCH:
            # R13 remains live. Park source and size in common memory
            # while the tile loop borrows R14 and R15.
            LDWI('saveArea');DOKEA(R14);ADDI(2);DOKEA(R15)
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
        LDW(R11);SUBW(R18);STW(R11);BGT('.strip')
        if BATCH:
            LDW(R13);BEQ('.noSave');STW(T2)
            LDWI('saveArea');DEEK();STW(T3);LDWI(v('saveArea')+2);DEEK();BLIT()
            label('.noSave')
        restore();RET()

    def move_badge():
        # R8 slot, R9/R10 screen centre, R11 sprite id. Fast path for
        # an unchanged, fully visible mask. Both old and new X values
        # are clipped against the incoming viewport before any write.
        tryhop(190);label('move_badge');PUSH()
        MOVW(R8,R12);MOVW(R11,R16)
        LDW(R12);ADDWI('oldPose');PEEK();XORW(R16);BNE('.missItem')
        LDW(R12);ADDWI('oldW');PEEK();BEQ('.missItem')
        LDW(R9);SUBI(22);STW(R18);SUBI(117);BGE('.missItem')
        LDW(R18);BLT('.missItem');ADDW('camera');STW(R18)
        LDW(R10);SUBI(4);STW(R19);MOVIW(0x080c,R20)
        LD(R16);XORI(109);BNE('.badge')
        LD(R18);ADDI(16);ANDI(255);SUBI(245);BGE('.missItem')
        INC(R19);DEC(R20+1)
        label('.badge')
        LDW(R12);LSLW();ADDWI('oldX');STW(R21);DEEK();STW(R8)
        SUBW('camera');SUBI(117);BGE('.missItem')
        LDW(R8);SUBW('camera');BLT('.missItem')
        LDW(R12);ADDWI('oldY');STW(R22);PEEK();STW(R9)
        LD(R8);ADDI(16);ST(R11);LD(R9);ADDI(8);ST(R11+1)
        MOVW(R11,R17)
        LDW(R8);SUBW(R18);JNE('.bounds')
        LDW(R9);SUBW(R19);JNE('.bounds')
        LDI(1);POP();RET()
        label('.missItem');LDI(0);POP();RET()
        tryhop(142);label('.bounds')
        # Union of both footprints, including a direction reversal.
        for a,b,out in ((R8,R18,R10),(R9,R19,R11)):
            suffix=str(a)
            LDW(a);SUBW(b);BLT('.smaller'+suffix)
            MOVW(a,out);MOVW(b,a);BRA('.max'+suffix)
            label('.smaller'+suffix);MOVW(b,out)
            label('.max'+suffix)
        ADDSV(12,R10);LD(R20+1);ADDW(R11);STW(R11)
        CALLI('isolated');BEQ('.itemSkip')
        LDW(R10);SUBW(R8);STW(R9);ADDSV(16,R8)
        MOVW(R17,R15);CALLI('clip_shots')
        LDW(R21);DOKEA(R18);LDW(R22);POKEA(R19)
        LD(R18);ADDI(16);ST(R13);LD(R19);ADDI(8);ST(R13+1)
        MOVW(R15,R8);LDW(R12);LSLW();LDXW(vAC,'under');STW(R9)
        MOVW(R20,R10);LDI(0);JEQ('.copyItem')
        label('.itemSkip');LDI(0);POP();RET()
        tryhop(89);label('.copyItem')
        LD(R8+1);LSLW();SUBI(41);STW(R12)
        label('.wait');LD('videoY');SUBW(R12);ANDI(255);SUBI(65);BLT('.wait')
        if BATCH:
            # Zero union size selects just the two underlay transfers.
            MOVW(R8,R11);MOVW(R13,R12);MOVW(R9,R13)
            MOVW(R10,R14);MOVW(R10,R15);MOVQW(0,R10)
            CALLI('compose');MOVW(R12,R8)
        else:
            CALLI('rect_copy');MOVW(R9,R8);MOVW(R13,R9);CALLI('rect_copy')
            MOVW(R13,R8)
        LD(R16);XORI(109);BEQ('.fly')
        LD(R16);SUBI(124);LSLW();LDXW(vAC,'badgeAddr');STW(R9)
        CALLI('stamp_badge');BRA('.itemDone')
        label('.fly');LDWI(v('pics')+218);DEEK();STW(R9);CALLI('paint')
        label('.itemDone');LDI(1);POP();RET()

    def stamp_badge():
        # Copy the four opaque bands of BADGE_FRAME. Only the low byte
        # may wrap when the destination crosses the video ring seam.
        nohop();label('stamp_badge')
        left=0
        for y,inset,h in ((1,0,4),(5,2,1),(6,3,2),(0,4,1)):
            for _ in range(inset-left):INC(R8)
            left=inset
            LDW(R8)
            if y:ADDHI(y)
            STW(T2);LDW(R9);ADDWI(256*y+inset);STW(T3)
            LDWI(256*h+12-2*inset);BLIT()
        RET()

    def vram_copy():
        # Both ends are in unbanked video RAM. Leave the expander alone.
        nohop();label('vram_copy')
        MOVW(R8,T2);MOVW(R9,T3);LDW(R10);BLIT();RET()

    def present():
        # A non-scrolling pose change can cross the beam as well. Do
        # not split the player's head and legs between different poses.
        nohop();label('present')
        MOVW(R8,T2);MOVW(R9,T3)
        LD(R8+1);LSLW();SUBI(28);STW(R11)
        LD(R10+1);LSLW();ADDI(14);STW(R12)
        label('.safe');LD('videoY');SUBW(R11);ANDI(255);SUBW(R12);BLT('.safe')
        LDW(R10);BLIT();LDI(0);JEQ('badge_faces')

    def exposed():
        # Read video RAM before switching banks. For one exposed side,
        # R16 is the thickness and R17 selects the leading/trailing edge.
        nohop();label('compose')
        MOVW(R8,T2);MOVW(R9,T3)
        LDW(R10);SUBW(R14);JEQ('compose_tail');STW(R16)
        LDW(R11);SUBW(R8);STW(R17)
        LD(R16+1);BNE('.verticalStrip')
        LDW(R17);BEQ('.rightStrip');XORW(R16);BNE('.wholePatch');BRA('.columnStrip')
        label('.rightStrip')
        # Wrap the physical X byte at the seam without advancing Y.
        LD(R14);ADDW(R9);ST(T3);LD(R14);ADDW(R8);ST(T2)
        label('.columnStrip');LD(R10+1);ST(R16+1);BRA('.stripCopy')
        label('.verticalStrip')
        LD(R16);BNE('.wholePatch')
        LDW(R17);BEQ('.bottomStrip');XORW(R16);BNE('.wholePatch');BRA('.rowStrip')
        label('.bottomStrip')
        LD(R14+1);ADDW(T3+1);ST(T3+1)
        LD(R14+1);ADDW(T2+1);ST(T2+1)
        label('.rowStrip');LD(R10);ST(R16)
        label('.stripCopy');LDW(R16);BRA('.copyPatch')
        label('.wholePatch');LDW(R10)
        label('.copyPatch');BLIT();LDI(0);JEQ('compose_tail')

    def probe_blit():
        # A table lookup is safe even on pre-extension vCPU7 ROMs.
        # Never call an unknown SYS to discover whether it exists.
        nohop();label('probe_blit')
        for i,b in enumerate(b'GTR\x01'):
            LDWI(0x09f0+i);LUP(0);XORI(b);BNE('.plainRom')
        mask=125 if RUNS else 61 if SUSTAIN else 29 if TILES else 13 if TONES else 5 if WINDOW else 1
        LDWI(0x09f4);LUP(0);ANDI(mask);RET()
        label('.plainRom');LDI(0);RET()

    def portable_patch():
        nohop();label('compose')
        LDWI('romPath');PEEK()
        if WINDOW:ANDI(1)
        BEQ('.portableFull')
        MOVIW(0xf000,'sysFn');SYS(54);BEQ('.covered')
        BRA('.copy')
        label('.portableFull');MOVW(R8,T2);MOVW(R9,T3);LDW(R10)
        label('.copy');BLIT()
        label('.covered');LDI(0);JEQ('compose_tail')

    tail='compose_tail' if STRIPS or PORTABLE else 'compose'
    def patch():
        nohop();label(tail);enter()
        # R8 scratch, R9 screen, R10 union size. R11,R12 old/new
        # positions within scratch. R13 backup. R14,R15 old/new sizes.
        if BATCH:
            LDW(R10);BEQ('.savedPair');MOVW(R8,T2);MOVW(R9,T3);LDW(R10);BLIT()
            label('.savedPair')
        elif not (STRIPS or PORTABLE):
            MOVW(R8,T2);MOVW(R9,T3);LDW(R10);BLIT()
        MOVW(R11,T2);MOVW(R13,T3);LDW(R14);BLIT()
        MOVW(R13,T2);MOVW(R12,T3);LDW(R15);BLIT();restore();RET()

    def mate():
        # These descriptors are read while the art bank is mapped.
        label('bridgeCache');space(2);label('mateDest');space(2);label('mateSize');space(2)
        label('pickupDest');space(2);label('pickupSize');space(2)
        if BATCH:label('saveArea');space(4)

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
    for key in ('logicFrame','dirtyActors','camera','heroX','heroY','heroPose','scrolled','halfX','partner',
                'room','ticks','enemyX','enemyY','enemyHP','mateX','mateY','matePose','footing','lastMusic'):
        hot.extend(hotvar(key))

    for i in (1,2,4,5,6,7,8,9):
        hot.append(('CODE','round%d'%i,pixels(i)))
    if STRIPS:hot.append(('CODE','compose',exposed))
    if PORTABLE:
        hot.extend([('IMPORT','romPath'),('EXPORT','probe_blit'),
                    ('CODE','probe_blit',probe_blit),('CODE','compose',portable_patch)])
    if OPTIMIZED:
        hot.extend([('IMPORT','plumeIndex'),('IMPORT','plumeBounds'),
                    ('EXPORT','publish_plume'),('CODE','publish_plume',publish_plume)])
    module(name='fast.s',code=hot+[
        ('CODE','store_round',store_round),('DATA','boltDims',dims,40,2),
        ('BSS','shots',positions,8,2),('PLACE','shots',0,255),('EXPORT','shots'),
        ('BSS','velocity',speeds,8,2),('PLACE','velocity',0,255),('EXPORT','velocity'),
        ('BSS','shotAddr',addresses,8,2),('PLACE','shotAddr',0,255),('EXPORT','shotAddr'),
        ('BSS','mateDest',mate,14 if BATCH else 10,2),('EXPORT','bridgeCache'),('EXPORT','mateDest'),('EXPORT','mateSize'),
        ('IMPORT','under'),('IMPORT','rect_copy'),('IMPORT','wideScratch'),('IMPORT','shotSave'),('EXPORT','pickupDest'),('EXPORT','pickupSize'),
        ('IMPORT','candidates'),('IMPORT','weapon'),
        ('EXPORT','clip_shots'),('CODE','clip_shots',clip),
        ('IMPORT','oldX'),('IMPORT','oldY'),('IMPORT','oldW'),('IMPORT','oldH'),
        ('IMPORT','speed'),('IMPORT','bodyY'),('IMPORT','roll'),('IMPORT','jumpLeft'),
        ('IMPORT','inAir'),('IMPORT','spinseq'),('EXPORT','arc'),('CODE','arc',arc),
        ('EXPORT','glide'),('CODE','glide',glide),
        ('EXPORT','fall'),('CODE','fall',fall),
        ('IMPORT','levels'),('IMPORT','floorBit'),
        ('EXPORT','item_floor'),('EXPORT','item_near'),('CODE','item_floor',item_floor),
        ('EXPORT','isolated'),('CODE','isolated',isolated),
        ('EXPORT','advance'),('CODE','advance',advance),
        ('IMPORT','bolt'),('IMPORT','born'),('IMPORT','paint'),
        ('EXPORT','rebuild'),('CODE','rebuild',rebuild),
        ('EXPORT','stamp_badge'),('CODE','stamp_badge',stamp_badge),
        ('EXPORT','badge_faces'),('CODE','badge_faces',faces),
        ('IMPORT','pics'),('IMPORT','oldPose'),('IMPORT','badgeAddr'),
        ('EXPORT','move_badge'),('CODE','move_badge',move_badge),
        ('EXPORT','vram_copy'),('CODE','vram_copy',vram_copy),
        ('EXPORT','present'),('CODE','present',present),
        ('EXPORT','slide'),('CODE','slide',slide),('CODE','slide_bg',slide_bg),
        ('CODE','stream',stream),
        ('EXPORT','bridge_base'),('CODE','bridge_base',cached_deck if DECKS else bridge_base),
        ('EXPORT','edge'),('CODE','edge',edge),
        ('EXPORT','bullet_put'),('EXPORT','bullet_restore'),('CODE','bullet_put',bullets),
        ('EXPORT','compose'),('CODE',tail,patch)]+[('PLACE',k,0x200,0x6ff) for k in ('stream','slide_bg','rebuild','mateDest',tail,'bridge_base')])
scope()
