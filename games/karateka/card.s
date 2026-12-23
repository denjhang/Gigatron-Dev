def scope():
    def lock_output():
        nohop();label('lock_output')
        LDWI('vIRQ_v5');DOKEI('pad_irq')
        LDI(255);ST('frameCount');ST('soundTimer');RET()

    def pad_irq():
        # Keep the DAC at its quiet midpoint even during long holds.
        # The handler must be accessible in all banks.
        nohop();label('pad_irq')
        # vIRQ runs on counter wrap. Arm the next wrap on every refresh.
        LDI(255);ST('frameCount');ST('soundTimer');INC('video_ticks')
        LDWI(0x400);LUP(0)

    def stream_pcm():
        nohop();label('stream_pcm')
        MOVIW('SYS_SpiExchangeBytes_v4_134','sysFn')
        MOVQB(16,R11);MOVIW(0x700,R10)
        MOVQB(0xd1,'sysArgs3')
        label('.wait')
        LDWI(0x1ff);PEEK();XORW(R10);ANDI(128);BEQ('.wait')
        MOVIW(0xd000,'sysArgs0');MOVQB(32,'sysArgs2');SYS(134)
        MOVIW(0xd100,R9);MOVQB(4,R12)
        label('.copy')
        for i in range(8):
            PEEKV(R9);POKE(R10);INC(R9);ADDSV(4,R10)
        DBNE(R12,'.copy')
        MOVQB(7,R10+1);MOVQB(255,0x2c)
        LDW(R8);SUBI(1);STW(R8);BEQ('.done')
        DBNE(R11,'.wait')
        MOVQB(16,R11)
        MOVIW(0xd000,'sysArgs0');MOVQB(4,'sysArgs2');SYS(134)
        BRA('.wait')
        label('.done')
        MOVQB(2,R11)
        label('.drain');LDWI(0x1ff);PEEK();XORW(R10);ANDI(128);BEQ('.drain')
        MOVQB(32,R12)
        label('.pad');LDI(32);POKE(R10);ADDSV(4,R10);DBNE(R12,'.pad')
        MOVQB(7,R10+1);DBNE(R11,'.drain')
        RET()
    def badge():
        nohop();label('badge')
        MOVIW('SYS_ExpanderControl_v4_40','sysFn');LDWI(0xfc);SYS(40)
        MOVIW(0xfec0,T3)
        for j in range(5):
            MOVIW(0x1f20+256*j,T2);COPYN(64)
        LDWI(0x7c);SYS(40);RET()

    def bank_stamp():
        nohop();label('bank_stamp')
        MOVIW('SYS_ExpanderControl_v4_40','sysFn');LDWI(0xbc);SYS(40)
        MOVW(R8,T2);MOVW(R9,T3);LDW(R10);BLIT()
        LDWI(0x7c);SYS(40);RET()

    def decode_rows():
        nohop();label('decode_rows')
        MOVIW(0xd100,R8);MOVQB(6,R9)
        PEEKV(R8);XORI(255);BNE('.line')
        MOVIW(0xd102,T3);LDWI(0xd101);PEEK();ST(T2+1);MOVQB(0,T2)
        COPYN(80);COPYN(80);RET()
        label('.line')
        PEEKV(R8);BEQ('.end');ST(T2+1);INC(R8)
        MOVQB(0,T2);MOVQB(0xd3,T3+1);MOVQB(5,R10)
        label('.quads')
        for _ in range(8):
            PEEKV(R8);ST(T3);MOVQB(0xd3,T3+1);INC(R8);COPYN(4)
        DBNE(R10,'.quads')
        DBNE(R9,'.line')
        label('.end');RET()
    def clock_data():
        label('video_ticks');space(1)
    def working():
        label('working');space(16)
    cache_names=('valid','heroL','heroH','foeL','foeH','gap','look')
    def cache_state():
        for key in cache_names:
            label(key);space(2)
    cache=[('EXPORT',key) for key in cache_names]
    cache.extend([('BSS','valid',cache_state,14,1),('PLACE','valid',0,127)])
    module(name='card.s',code=cache+[('EXPORT','working'),('BSS','working',working,16,2),('PLACE','working',0,127),('EXPORT','badge'),('CODE','badge',badge),('PLACE','badge',0x200,0x6ff),('EXPORT','video_ticks'),('BSS','video_ticks',clock_data,1,1),('PLACE','video_ticks',0,255),('EXPORT','lock_output'),('CODE','lock_output',lock_output),('EXPORT','pad_irq'),('CODE','pad_irq',pad_irq),('PLACE','pad_irq',0x200,0x6ff),('EXPORT','bank_stamp'),('CODE','bank_stamp',bank_stamp),('PLACE','bank_stamp',0x200,0x6ff),('EXPORT','decode_rows'),('CODE','decode_rows',decode_rows),('EXPORT','stream_pcm'),('CODE','stream_pcm',stream_pcm)])
scope()
