# GT1 stages the title and transparent runs in low RAM. These routines
# execute below $0800 and do not touch the banked C stack during a switch.
def scope():
    def enter():
        MOVIW('SYS_ExpanderControl_v4_40','sysFn')
        LDWI('ctrlBits_v5');PEEK();STW(R23);ANDI(60);ORI(128);SYS(40)

    def leave():
        LDW(R23);SYS(40);RET()

    def load():
        nohop();label('load_art');enter()
        MOVIW(0x0800,T3);MOVIW(0x8000,T2);MOVQB(120,R12)
        label('.load');COPYN(128);COPYN(128);DBNE(R12,'.load')
        leave()

    def show():
        nohop();label('show_art');enter()
        MOVIW(0x8000,T3);MOVIW(0x0810,T2);MOVQB(120,R12)
        label('.show')
        PEEKV(T3);INCV(T3);STW(R13);ANDI(127);ADDI(1);STW(R14)
        LD(R13);ANDI(128);BEQ('.literal')
        MOVW(T2,R16);MOVW(T3,R15);PEEKV(T3);STW(T3)
        LDW(R14);ADDHI(1);FILL()
        LDW(R16);ADDW(R14);STW(T2);MOVW(R15,T3);INCV(T3);BRA('.end')
        label('.literal');LDW(R14)
        label('.copy');COPY();BNE('.copy')
        label('.end');LD(T2);XORI(144);BNE('.show')
        ADDSV(64,T2);ADDSV(64,T2);DBNE(R12,'.show')
        leave()

    def tile():
        nohop();label('write_tile');enter()
        LDW(R8);ADDWI(0xc200);POKEA(R9)
        leave()

    def paint():
        nohop();label('paint');enter()
        MOVW(R9,T3)
        label('.run')
        DEEKV(T3);ADDW(R8);STW(T2);ADDSV(2,T3)
        PEEKV(T3);BEQ('.done');INCV(T3)
        label('.more');COPY();BNE('.more')
        BRA('.run')
        label('.done');leave()

    exports=[]
    for name,fn in [('load_art',load),('show_art',show),('paint',paint),('write_tile',tile)]:
        exports.extend([('EXPORT',name),('CODE',name,fn),('PLACE',name,0x0200,0x6ff)])
    module(name='mask.s',code=exports)
scope()
