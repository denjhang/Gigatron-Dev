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
        LD(R10);ADDI(16);ST(T2);MOVQB(16,T2+1);MOVQW(0,T3);LD('scrolled');ADDHI(88);FILL()
        # The beam has already passed the top of the field. Publish the
        # offset and stream both borders behind it, before the next scan.
        label('.beam')
        start,end=((152,176),(168,208),(188,226))[VIDEO_MODE-1]
        LD('videoY');SUBI(start);BLT('.beam');SUBI(end-start);BGE('.beam')
        LD('camera');ST(R15);LDWI(0x111);POKEA(R15)
        PUSH();CALLI('stream');POP();RET()

    def stream():
        nohop();label('stream');enter()
        MOVQB(7,R12)
        LD(R10);XORI(128);ST(T2);MOVQB(16,T2+1);MOVQW(0,T3)
        LD('scrolled');ADDHI(64);FILL()
        label('.column')
        PEEKV(R8);INCV(R8);LSLW(3);ADDW(R9);STW(R14)
        DEEKV(R14);ADDW(R11);STW(T3);MOVW(R10,T2);LD('scrolled');ADDHI(8);BLIT()
        LDXW(R14,4);ADDW(R11);STW(T3);LDW(R10);ADDHI(8);STW(T2)
        LD('scrolled');ADDHI(8);BLIT()
        LDW(R10);ADDHI(16);STW(R10)
        LD(R12);XORI(5);BNE('.bottom')
        LDWI('mateDest');DEEK();BEQ('.one')
        STW(T2);LDW(R13);ADDHI(32);STW(T3);LDWI('mateSize');DEEK();BLIT()
        LDWI('mateDest');DOKEQ(0)
        label('.one');MOVW(R16,T2);MOVW(R13,T3);LDW(R17);BLIT()
        BRA('.continue')
        label('.bottom');LD(R12);XORI(3);BNE('.continue')
        # Retire the bottom of the outgoing column only once the beam
        # has passed it. Clearing all rows together cuts off the water.
        LD(R10);XORI(128);ST(T2);MOVQB(80,T2+1);MOVQW(0,T3)
        LD('scrolled');ADDHI(48);FILL()
        label('.continue');DBNE(R12,'.column');restore();RET()

    def bullets():
        # DEEK/DOKE wrap at X=255, exactly like the video ring. Track
        # the physical addresses across scrolls, restoring in reverse.
        tryhop(132);label('bullet_put');PUSH()
        LD('camera');ST(R18)
        MOVIW(0x2f2f,R10)
        for i in range(6):
            tryhop(69)
            if i==5:MOVIW(0x0707,R10)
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
        for i in reversed(range(6)):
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
        for i in reversed(range(6)):
            tryhop(56)
            p=v('shotAddr')+2*i
            skip='.miss'+str(i)
            LD(p);SUBW(R17);ANDI(255);SUBW(R9);BGE(skip)
            LDW(p);BEQ(skip);STW(R14);MOVQW(0,p)
            LDWI(v('shotSave')+4*i);DEEK();DOKE(R14);INC(R14+1)
            LDWI(v('shotSave')+4*i+2);DEEK();DOKE(R14)
            label(skip)
        POP();RET()

    def advance():
        tryhop(96);label('advance');PUSH()
        # R8 camera delta, R9 box or gate left edge, R10 capsule.
        # Position = y*256+x, velocity = dy*256+dx. Viewport bounds
        # leave room on both sides, so signed dx never carries into y.
        MOVQB(15,R14);LD('room');XORI(12);BNE('.box');MOVQB(32,R14)
        label('.box');MOVQB(0,R14+1);MOVQW(0,R12);MOVIW('candidates',R13)
        MOVQW(0,R15);LDWI('weapon');PEEK();XORI(2);BNE('.plain')
        LD('ticks');ANDI(4);BEQ('.up');MOVQB(255,R15+1);BRA('.plain')
        label('.up');MOVQB(1,R15+1)
        label('.plain')
        LD('enemyX');SUBI(4);STW(R16)
        LDW(R11);SUBI(6);STW(R19)
        LD('heroX');SUBI(4);STW(R11)
        LDW(R10);SUBI(6);STW(R10)
        LDW(R15);SUBW(R8);STW(R15)
        for i in range(6):
            tryhop(135)
            p=v('shots')+2*i
            step='.nextshot'+str(i)
            hit='.hit'+str(i)
            discard='.discard'+str(i)
            LDW(p);BEQ(step);ADDW(v('velocity')+2*i)
            if i<4:ADDW(R15)
            else:SUBW(R8)
            STW(p)
            LD(p);SUBI(16);ANDI(255);SUBI(127);BGE(discard)
            LD(p+1);SUBI(8);ANDI(255);SUBI(111);BGE(discard)
            if i==5:
                LD(p);SUBW(R11);ANDI(255);SUBI(9);BGE(step)
            else:
                LD(p);SUBW(R16);ANDI(255);SUBI(9);BLT(hit)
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
        MOVIW(0xc8d0,R17);LD(R9+1);XORI(16);BEQ('.backup')
        MOVIW(0xdfd0,R17)
        label('.backup');enter();MOVW(R9,T2);MOVW(R17,T3);LDW(R10);BLIT()
        LD(R10);STW(R15);ADDW(R9);STW(T2)
        LDW(R8);ADDW(R15);ST(T3);LD(R8+1);ST(T3+1)
        LD('scrolled');ST(R15);LD(R10+1);ST(R15+1);LDW(R15);BLIT()
        LDW(R9);ADDW(R19);STW(R8);STW(T3);MOVW(R17,T2);LDW(R10);BLIT()
        restore();MOVW(R11,R9);CALLI('paint')
        MOVW(R12,R8);MOVW(R13,R9);LDW(R14);ADDW(R19);STW(R10)
        LD(R13+1);XORI(16);BNE('.mate')
        CALLI('edge');POP();RET()
        label('.mate');LDWI('mateDest');DOKEA(R8);LDWI('mateSize');DOKEA(R10);POP();RET()

    def rebuild():
        # Clip the patch against each 8x8 cell once. R8..R12 are the
        # world X, field Y, width, remaining height and scratch address.
        nohop();label('rebuild');enter()
        label('.strip')
        LD(R9);ANDI(7);ST(R17+1);STW(R18)
        LDI(8);SUBW(R18);ST(R16+1);SUBW(R11);BLE('.height')
        LD(R11);ST(R16+1)
        label('.height')
        LD(R9);LSLW(4);STW(R19);LD(R19+1);ADDWI(0xc200);STW(R19)
        MOVIW(0xc500,R20);LD(R9);ANDI(8);BEQ('.upper');ADDSV(4,R20)
        label('.upper');MOVW(R8,R13);MOVW(R10,R14);MOVW(R12,R15)
        label('.cell')
        LD(R13);ANDI(7);ST(R17);STW(R18)
        LDI(8);SUBW(R18);ST(R16);SUBW(R14);BLE('.width')
        LD(R14);ST(R16)
        label('.width')
        LDW(R13);LSLW(4);STW(R18);LD(R18+1);STW(R18)
        LSLW(3);SUBW(R18);ADDW(R19);PEEK();LSLW(3);ADDW(R20);STW(R18)
        LD(R13);ANDI(8);BEQ('.even');ADDSV(2,R18)
        label('.even');DEEKV(R18);ADDW(R17);STW(T3);MOVW(R15,T2);LDW(R16);BLIT()
        LD(R16);STW(R18);ADDW(R13);STW(R13)
        LDW(R15);ADDW(R18);STW(R15);LDW(R14);SUBW(R18);STW(R14);BGT('.cell')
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
        label('mateDest');space(2);label('mateSize');space(2)

    def positions():
        label('shots');space(12)
    def addresses():
        label('shotAddr');space(12)
    def speeds():
        label('velocity');space(12)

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
        ('BSS','shots',positions,12,2),('PLACE','shots',0,255),('EXPORT','shots'),
        ('BSS','velocity',speeds,12,2),('PLACE','velocity',0,255),('EXPORT','velocity'),
        ('BSS','shotAddr',addresses,12,2),('PLACE','shotAddr',0,255),('EXPORT','shotAddr'),
        ('BSS','mateDest',mate,4,2),('EXPORT','mateDest'),('EXPORT','mateSize'),
        ('IMPORT','shotSave'),
        ('IMPORT','candidates'),('IMPORT','weapon'),
        ('EXPORT','clip_shots'),('CODE','clip_shots',clip),
        ('EXPORT','advance'),('CODE','advance',advance),
        ('IMPORT','rooms'),('IMPORT','shapes'),('IMPORT','paint'),
        ('EXPORT','rebuild'),('CODE','rebuild',rebuild),
        ('EXPORT','present'),('CODE','present',present),
        ('EXPORT','slide'),('CODE','slide',slide),
        ('CODE','stream',stream),
        ('EXPORT','edge'),('CODE','edge',edge),
        ('EXPORT','bullet_put'),('EXPORT','bullet_restore'),('CODE','bullet_put',bullets),
        ('EXPORT','compose'),('CODE','compose',patch)]+[('PLACE',k,0x200,0x6ff) for k in ('stream','slide','compose','rebuild','mateDest')])
scope()
