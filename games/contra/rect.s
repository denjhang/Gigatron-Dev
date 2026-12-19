# The atlas and saved patches live in the art bank.
def scope():
    def enter():
        MOVIW('SYS_ExpanderControl_v4_40','sysFn')
        LDWI('ctrlBits_v5');PEEK();STW(R23);ANDI(60);ORI(128);SYS(40)

    def restore():
        LDW(R23);SYS(40)

    def copy():
        nohop();label('rect_copy');enter()
        MOVW(R8,T2);MOVW(R9,T3);LDW(R10);BLIT();restore();RET()
    def fill():
        nohop();label('rect_fill')
        MOVW(R8,T2);MOVW(R9,T3);LDW(R10);FILL();RET()
    module(name='rect.s', code=[
        ('EXPORT','rect_copy'), ('CODE','rect_copy',copy), ('PLACE','rect_copy',0x200,0x6ff),
        ('EXPORT','rect_fill'), ('CODE','rect_fill',fill)])
scope()
