# 60 Hz wave updates. Use private zero-page state only, including when
# interrupted in a sprite COPY or BLIT.
def scope():
    def workspace():
        label('ticks');space(1)
        label('effect');space(1)
        label('audioZ');space(20)
        label('irqTmp');space(1)
        if not REFERENCE:
            label('musicIRQ');space(1)
            label('fxTmp');space(2)
            label('padSeen');space(1)

    def start():
        nohop();label('audio_start')
        z=v('audioZ')
        for k in range(0,20,2): MOVIW(0,z+k)
        MOVIW('song13',z);MOVIW('song14',z+6)
        MOVQB(255,z+5);MOVQB(255,z+11)
        MOVQB(1,z+2);MOVQB(1,z+8)
        MOVQB(0,'ticks');MOVQB(0,'effect')
        LDWI(0x4fb);POKEQ(17*4)
        LDWI('vIRQ_v5');DOKEI('audio_irq')
        LDI(255);ST('frameCount');RET()

    def irq():
        nohop();label('audio_irq')
        LDI(255);ST('frameCount');ST('soundTimer');INC('ticks')
        if not REFERENCE:
            LD('ticks');ANDI(63 if VIDEO_MODE==1 else 31);ADDWI('pads');POKEA('buttonState')
            # Latch even a one-frame button press during a BLIT or stage card.
            LD('serialRaw');XORI(255);ORW('padSeen');ST('padSeen')
        LDWI(0x4fb);PEEK();ADDI(4);ST('irqTmp');LDWI(0x4fb);POKEA('irqTmp')
        if not REFERENCE:
            # No CALL or compiler temporaries on the interrupt path.
            # v7's standard IRQ frame saves vPC, vAC and vCpuSelect only.
            # A duty change can interrupt a BLIT using sysArgs7 as its FSM.
            LD('musicIRQ');BEQ('.resume')
            LD(0x2b);ST('irqTmp');LDI(0);JEQ('pulse0')
            label('.resume')
        LDWI(0x400);LUP(0)

    def start_effect(skip):
        # Keep pulse playback live, but never advance either effect
        # stream while the foreground is installing a new pair.
        if not REFERENCE:
            LD('musicIRQ');BEQ(skip);MOVQB(2,'musicIRQ');label(skip)

    def play():
        nohop();label('play_tick')
        z=v('audioZ')
        if not REFERENCE:
            LD('effect');BNE('.request')
            LD('musicIRQ');BEQ('.play');RET()
            label('.request');start_effect('.install')
        LD('effect');BEQ('.play');SUBI(1);BEQ('.swing')
        SUBI(1);BEQ('.strike')
        SUBI(1);BEQ('.bonus')
        SUBI(1);BEQ('.perfect')
        SUBI(2);BEQ('.hurt')
        MOVIW('fx1',z+12);BRA('.done')
        label('.hurt');MOVIW('fx4',z+12);MOVIW('fx5',z+14);BRA('.done')
        label('.perfect');MOVIW('fx10',z+12)
        if REFERENCE:
            BRA('.done')
        else:
            # PERFECT also plays with music stopped on the bonus card.
            # Advancing pulse0 here would unmute a note with no decay.
            MOVQB(0,'effect');LDI(0);JEQ('effects')
        label('.bonus');MOVIW('fx9',z+12);BRA('.done')
        label('.strike');MOVIW('fx2',z+12);MOVIW('fx3',z+14);BRA('.done')
        # Keep the NES wind-up for reference replays. On the playable
        # build start the audible swing on the button edge.
        label('.swing');MOVIW(v('fx1')+(3 if REFERENCE else 21),z+12)
        label('.done');MOVQB(0,'effect')
        label('.play')
        if not REFERENCE:
            LD('musicIRQ');JNE('effects')
        LDWI('demo');PEEK();JEQ('pulse0')
        LDI(0);JEQ('effects')

    def pulse(i):
        def body():
            nohop();label('pulse'+str(i))
            p=v('audioZ')+6*i
            reg=0x1fa+256*i
            LD(p+2);SUBI(1);ST(p+2);BNE('.sustain'+str(i))
            PEEKV(p);BNE('.note'+str(i))
            MOVIW('song'+str(13+i),p);PEEKV(p)
            label('.note'+str(i));ST(p+2);INCV(p)
            PEEKV(p);ST(p+3);INCV(p)
            # DEEK wraps within a page at xxFF. Streams need not be aligned.
            PEEKV(p);ST(v('audioZ')+16);INCV(p)
            PEEKV(p);ST(v('audioZ')+17);INCV(p)
            LDWI(reg+2);DOKEA(v('audioZ')+16)
            MOVQB(4,p+4)
            LD(p+3);ANDI(192);XORW(p+5);ANDI(255);BEQ('.gain'+str(i))
            LD(p+3);ANDI(192);ST(p+5);BEQ('.narrow'+str(i))
            LDI(63);BRA('.fill'+str(i))
            label('.narrow'+str(i));LDI(0)
            label('.fill'+str(i));ST(v('audioZ')+18)
            MOVQB(3,v('audioZ')+19);MOVIW(0x742+i,v('audioZ')+16)
            label('.batch'+str(i));LDW(v('audioZ')+16)
            for _ in range(8):
                POKEA(v('audioZ')+18);ADDI(4)
            STW(v('audioZ')+16);DBNE(v('audioZ')+19,'.batch'+str(i));BRA('.gain'+str(i))
            label('.sustain'+str(i))
            if not REFERENCE:LD(p+3);ANDI(64);BNE('.next'+str(i))
            LD(p+4);BEQ('.tail'+str(i));SUBI(1);ST(p+4);BRA('.decay'+str(i))
            label('.tail'+str(i));LD(p+2);SUBI(5);BGE('.next'+str(i))
            label('.decay'+str(i));LD(p+3);ANDI(15);BEQ('.next'+str(i));LD(p+3);SUBI(1);ST(p+3)
            label('.gain'+str(i));LD(p+3);ANDI(15);ADDWI('pulseGain');PEEK();ST(v('audioZ')+16)
            LDWI(reg);POKEA(v('audioZ')+16)
            label('.next'+str(i))
            if not REFERENCE and i:
                LD('musicIRQ');JEQ('effects')
                # Once per refresh, independent of the sprite decoder.
                LD('musicIRQ');XORI(1);BNE('.finish')
                LDW(v('audioZ')+12);ORW(v('audioZ')+14);JNE('effects')
                label('.finish');LD('irqTmp');ST(0x2b);LDWI(0x400);LUP(0)
            else:
                LDI(0);JEQ('pulse1' if not i else 'effects')
        return body

    def hurt():
        nohop();label('hurt_sound')
        z=v('audioZ')
        start_effect('.hurtStart')
        MOVIW('fx4',z+12);MOVIW('fx5',z+14)
        MOVQB(0,'effect');LDI(0);JEQ('effects')

    def win():
        nohop();label('win_music')
        z=v('audioZ')
        MOVIW('song15',z);MOVIW('song16',z+6)
        MOVQB(1,z+2);MOVQB(1,z+8)
        MOVQB(5,'effect');RET()

    def fall():
        nohop();label('fall_sound')
        z=v('audioZ')
        start_effect('.footStart')
        LD(R8);BNE('.feet')
        MOVIW('fx11',z+12);MOVIW('fx12',z+14);BRA('.fall')
        label('.feet');MOVIW('fx7',z+12)
        label('.fall');LDI(0);JEQ('effects')

    def gong():
        nohop();label('gong_sound')
        z=v('audioZ')
        # The next IRQ clocks all three voices together.
        MOVQB(0,'musicIRQ')
        MOVIW('song20',z);MOVIW('song21',z+6)
        MOVQB(1,z+2);MOVQB(1,z+8)
        MOVIW(0,z+12);MOVIW('fx22',z+14)
        MOVQB(1,'musicIRQ');RET()

    def effects():
        nohop();label('effects')
        z=v('audioZ')
        tmp=v('fxTmp') if not REFERENCE else z+16
        for i in range(2):
            p=z+12+i*2
            reg=0x3fa+i*256
            end='.end'+str(i)
            nextfx='.fxnext'+str(i)
            LDW(p);BEQ(nextfx)
            PEEKV(p);ST(tmp);INCV(p)
            PEEKV(p);ST(tmp+1);INCV(p)
            LDWI(reg+2);DOKEA(tmp)
            PEEKV(p);ST(tmp);XORI(255);BEQ(end)
            INCV(p);BRA('.fxgain'+str(i))
            label(end);MOVIW(0,p);MOVQB(127,tmp)
            label('.fxgain'+str(i));LDWI(reg);POKEA(tmp)
            label(nextfx)
        if not REFERENCE:
            LD('musicIRQ');BEQ('.return')
            XORI(1);BNE('.unlock')
            LD('irqTmp');ST(0x2b);LDWI(0x400);LUP(0)
            label('.unlock');MOVQB(1,'musicIRQ')
            label('.return')
        RET()

    code=[('IMPORT','demo'),('BSS','ticks',workspace,27 if not REFERENCE else 23,2),('PLACE','ticks',0,255),
          ('EXPORT','ticks'),('EXPORT','effect'),('EXPORT','audio_start'),('EXPORT','play_tick'),('EXPORT','hurt_sound')]
    if not REFERENCE:
        code.extend([('EXPORT','musicIRQ'),('EXPORT','padSeen')])
        code.extend([('EXPORT','gong_sound'),('CODE','gong_sound',gong),
                     ('IMPORT','song20'),('IMPORT','song21'),('IMPORT','fx22')])
        capacity=64 if VIDEO_MODE==1 else 32
        def pads():
            label('pads');space(capacity)
        code.extend([('EXPORT','pads'),('BSS','pads',pads,capacity,1),('PLACE','pads',0x200,0x6ff)])
    code.extend([('EXPORT','effects'),('EXPORT','fall_sound'),('CODE','fall_sound',fall)])
    code.extend([('EXPORT','win_music'),('CODE','win_music',win)])
    for name in ['song13','song14','song15','song16','pulseGain','fx1','fx2','fx3','fx4','fx5','fx7','fx9','fx10','fx11','fx12']:
        code.append(('IMPORT',name))
    for name,fn in [('audio_start',start),('play_tick',play),('audio_irq',irq),('pulse0',pulse(0)),('pulse1',pulse(1)),('effects',effects),('hurt_sound',hurt)]:
        code.append(('CODE',name,fn))
    code.append(('PLACE','audio_irq',0x200,0x6ff))
    if not REFERENCE:
        # init_masks mirrors this range into bank 3 at startup.
        for sym in ('pulse0','pulse1','effects'):
            code.append(('PLACE',sym,0xc800,0xdfff))
    module(name='audio.s',code=code)
scope()
