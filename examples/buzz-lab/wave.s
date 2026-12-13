def scope():
    def full():
        nohop();label('wave_full')
        MOVIW(0x701,R9);MOVQB(64,R10)
        label('.copy')
        PEEKV(R8);POKE(R9);INCV(R8);ADDSV(4,R9);DBNE(R10,'.copy')
        RET()

    def patch():
        nohop();label('wave_patch')
        MOVIW(0x700,R9)
        for i in range(4):
            PEEKV(R8);ST(R9);INCV(R8);PEEKV(R8);POKE(R9)
            if i < 3: INCV(R8)
        RET()

    module(name='wave.s', code=[('EXPORT','wave_full'),('CODE','wave_full',full),
                                ('EXPORT','wave_patch'),('CODE','wave_patch',patch)])
scope()
