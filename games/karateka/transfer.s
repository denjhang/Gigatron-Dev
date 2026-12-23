# Both drawing operations use only the stock v7 rectangle instruction.
def scope():
    def sync_wave():
        # On entry the oscillator is stopped. Enter scanline five of
        # vblank with a known channel rotation, with only silence queued.
        nohop();label('sync_wave')
        label('.wait');LD(9);XORI(0xbd);BNE('.wait')
        MOVQB(1,2)
        LDWI(0x1fd);POKEQ(4);RET()
    def stamp():
        nohop();label('stamp')
        MOVW(R8,T2);MOVW(R9,T3);LDW(R10);BLIT();RET()
    def number():
        nohop();label('number')
        LDW(R8);BLT('.ones');MOVIW(0x7a4c,T2);BRA('.out')
        label('.ones');MOVIW(0x7a50,T2)
        label('.out');LDW(R8);STW(T3);LD(T3+1);ANDI(127);ST(T3+1);LDWI(0x0504);BLIT();RET()
    def present():
        nohop();label('present')
        MOVIW(0x017c,T2);MOVW(R8,T3);LDWI(0x0144);BLIT();RET()
    module(name='transfer.s',code=[
        ('EXPORT','sync_wave'),('CODE','sync_wave',sync_wave),
        ('EXPORT','number'),('CODE','number',number),
        ('EXPORT','stamp'),('CODE','stamp',stamp),
        ('EXPORT','present'),('CODE','present',present)])
scope()
