# Switch away from bank 1 only from common RAM. The code copied to
# $7c00 is straight line with a single absolute branch into bank 3.
def scope():
    def handoff():
        nohop();label('next_bank')
        MOVQW(R8,T3);MOVIW(0x7cf0,T2);COPYN(8)
        MOVIW('SYS_ExpanderControl_v4_40','sysFn')
        LDWI('ctrlBits_v5');PEEK();STW(R23);ANDI(60);ORI(192);STW(R22)
        MOVIW('.common',T3);MOVIW(0x7c00,T2);COPYN(40)
        LDI(0);JEQ(0x7c00)
        label('.common')
        LDW(R22);SYS(40)
        LDWI(0x8000);DEEK();ADDWI(0xccb9);JEQ(0x8100)
        LDW(R23);SYS(40);RET()
    module(name='handoff.s',code=[('EXPORT','next_bank'),('CODE','next_bank',handoff)])
scope()
