# 64K overlay, video and source pages are directly addressable.
def scope():
    def copy():
        nohop();label('rect_copy')
        MOVW(R8,T2);MOVW(R9,T3);LDW(R10);BLIT();RET()
    def fill():
        nohop();label('rect_fill')
        MOVW(R8,T2);MOVW(R9,T3);LDW(R10);FILL();RET()
    module(name='rect.s', code=[
        ('EXPORT','rect_copy'), ('CODE','rect_copy',copy),
        ('EXPORT','rect_fill'), ('CODE','rect_fill',fill)])
scope()
