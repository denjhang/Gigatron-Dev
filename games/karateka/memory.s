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

    def badge():
        nohop();label('badge')
        MOVIW('SYS_ExpanderControl_v4_40','sysFn');LDWI(0xfc);SYS(40)
        MOVIW(0xfec0,T3)
        for j in range(5):
            MOVIW(0x1f20+256*j,T2);COPYN(64)
        LDWI(0x7c);SYS(40);RET()

    def bank_stamp():
        nohop();label('bank_stamp')
        MOVIW('SYS_ExpanderControl_v4_40','sysFn')
        # Bank 2 is limited to 120 pages. Timing at $f900 is in bank 3.
        LD(R9+1);ANDI(0xf8);XORI(0xf8);BNE('.standard')
        LDWI(0xfc);BRA('.selected')
        label('.standard');LDWI(0xbc)
        label('.selected');SYS(40)
        # COPY advances both high bytes across a 256-byte boundary.
        MOVW(R8,T2);MOVW(R9,T3);LD(R10);COPY()
        LDWI(0x7c);SYS(40);RET()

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
    module(name='memory.s',code=cache+[('EXPORT','working'),('BSS','working',working,16,2),('PLACE','working',0,127),('EXPORT','badge'),('CODE','badge',badge),('PLACE','badge',0x200,0x6ff),('EXPORT','video_ticks'),('BSS','video_ticks',clock_data,1,1),('PLACE','video_ticks',0,255),('EXPORT','lock_output'),('CODE','lock_output',lock_output),('EXPORT','pad_irq'),('CODE','pad_irq',pad_irq),('PLACE','pad_irq',0x200,0x6ff),('EXPORT','bank_stamp'),('CODE','bank_stamp',bank_stamp),('PLACE','bank_stamp',0x200,0x6ff)])
scope()

def storage():
    def expand():
        nohop();label('expand')
        MOVIW('SYS_ExpanderControl_v4_40','sysFn');LDWI(0xbc);SYS(40)
        MOVW(R9,T2)
        label('.run')
        PEEKV(R8);BEQ('.done');STW(R10);INCV(R8)
        LD(R10);SUBI(64);BLT('.literal')
        LD(R10);ANDI(128);BNE('.long')
        LD(R10);SUBI(61);ST(R10)
        PEEKV(R8);STW(R11);INCV(R8)
        LDW(T2);SUBW(R11);ADDWI(-1);STW(T3)
        BRA('.copy')
        label('.long')
        LD(R10);XORI(255);BNE('.regular')
        PEEKV(R8);ST(R10);INCV(R8);BRA('.offset')
        label('.regular')
        LD(R10);SUBI(125);ST(R10)
        label('.offset')
        PEEKV(R8);ST(T3);INCV(R8)
        PEEKV(R8);ST(T3+1);INCV(R8)
        LDW(T3);ADDW(R9);STW(T3)
        label('.copy')
        LD(R10);COPY()
        BRA('.run')
        label('.literal')
        MOVW(R8,T3);LD(R10);COPY();MOVW(T3,R8);BRA('.run')
        label('.done');LDWI(0x7c);SYS(40);RET()
    module(name='unpack',code=[('EXPORT','expand'),('CODE','expand',expand),('PLACE','expand',0x200,0x6ff)])
storage()


def rendering():
    def patch_rows():
        nohop();label('patch_rows')
        MOVW(R8,T3)
        label('.pixelrow')
        LD(R9);ST(T2)
        PEEKV(R10);ST(T2+1);ADDSV(2,R10)
        LD(R11);COPY()
        DBNE(R11+1,'.pixelrow')
        RET()
    def draw_char():
        nohop();label('draw_char')
        MOVQB(7,R12);INCV(R8)
        label('.row')
        LD(R9);ST(T2);PEEKV(R10);ST(T2+1);ADDSV(2,R10)
        PEEKV(R8);ST(R13);INCV(R8)
        for i in range(5):
            LD(R13);ANDI(128>>i);BEQ('.skip'+str(i));LD(R11);POKE(T2)
            label('.skip'+str(i))
            if i<4:INC(T2)
        DBNE(R12,'.row');RET()
    module(name='rendering',code=[('EXPORT','patch_rows'),('CODE','patch_rows',patch_rows),
        ('EXPORT','draw_char'),('CODE','draw_char',draw_char)])
rendering()
