def scope():
    # DST_MODE is supplied by build_dst.py. Fold the 8.8 phase into
    # the source pointer before the high byte can overflow.
    chunks = {1:4, 2:2, 3:1}[DST_MODE]
    def refill():
        nohop();label('refill')
        for offset,r in [(0,R12),(2,R13),(4,R14),(6,R21),(8,R15),(16,R18)]:
            LDXW(R9,offset);STW(r)
        label('.wait')
        LDWI(0x1ff);PEEK();XORW(R8);ANDI(128);BEQ('.wait')
        PUSH()
        for i in range(chunks):
            CALLI('mixChunk')
            if chunks>1:
                LD(R13+1);ADDV(R12);MOVQB(0,R13+1)
        POP()
        if chunks==1:
            LD(R13+1);ADDW(R12)
        else:
            LDW(R12)
        STXW(R9,0)
        LD(R13);STXW(R9,2)
        PEEKV(R15);BNE('.active')
        MOVIW(0x9000,R15)
        label('.active')
        LDW(R15);STXW(R9,8)
        LDW(R18);STXW(R9,16)
        RET()
    def mixChunk():
        nohop();label('mixChunk');MOVQW(8//chunks,R10)
        label('.slot')
        # A advances in 8.8 fixed point. B and C read pre-transposed bytes.
        for i in range(4):
            ok='.ok'+str(i)
            LD(R13+1);ADDW(R12);PEEK();BNE(ok)
            MOVW(R21,R12);MOVQW(0,R13);PEEKV(R12)
            label(ok)
            POKE(R8);INC(R8)
            LDW(R14);ADDV(R13)
            LDXW(R15,i);POKE(R8);INC(R8)
            LDXW(R18,i);POKE(R8);INC(R8);INC(R8)
        ADDSV(4,R15);ADDSV(4,R18);DBNE(R10,'.slot')
        RET()
    if LINEAR:
        # One-shot samples on all three lanes. Keep all DDA state in
        # registers. Bit 6 tags a silent tail checked after each block.
        lanes = [(R12,R13,R14),(R15,R16,R17),(R18,R19,R20)]
        def refill():
            nohop();label('refill')
            for i,lane in enumerate(lanes):
                for j,r in enumerate(lane):
                    LDXW(R9,8*i+2*j);STW(r)
            label('.wait')
            LDWI(0x1ff);PEEK();XORW(R8);ANDI(128);BEQ('.wait')
            PUSH();CALLI('mixChunk');POP()
            for i,(base,phase,step) in enumerate(lanes):
                ok='.live'+str(i)
                LD(phase+1);ADDW(base);STXW(R9,8*i);PEEK();ANDI(64);BEQ(ok)
                LDWI(0x8400);STXW(R9,8*i);LDI(0);STXW(R9,8*i+4)
                label(ok)
                LD(phase);STXW(R9,8*i+2)
            RET()
        def mixChunk():
            nohop();label('mixChunk');MOVQW(32,R10)
            label('.slot')
            for i,(base,phase,step) in enumerate(lanes):
                LD(phase+1);ADDW(base);PEEK()
                POKE(R8);INC(R8);LDW(step);ADDV(phase)
            INC(R8);DBNE(R10,'.slot')
            RET()
    def change():
        # Restore and paint in the same video bank visit. The white stem
        # occupies only the two columns never covered by adjacent sharps.
        nohop();label('change')
        MOVIW('SYS_ExpanderControl_v4_40','sysFn')
        LDWI('ctrlBits_v5');PEEK();STW(R23);ANDI(60);ORI(64);SYS(40)
        for i,r in enumerate((R9,R10)):
            end='.end'+str(i)
            white='.white'+str(i)
            LD(r);BEQ(end);ADDWI('keyX');PEEK();ST(T2)
            LD(R8);ST(T2+1)
            LD(r);ADDWI('sharp');PEEK();BEQ(white)
            if i: LD(R11)
            else: LDI(0)
            STW(T3);INC(T2+1);LDWI(0x0a02);FILL();BRA(end)
            label(white)
            if i: LD(R11)
            else: LDI(63)
            STW(T3);INC(T2);LDWI(0x0c02);FILL()
            LD(r);ADDWI('keyX');PEEK();ST(T2)
            LD(R8);ADDI(12);ST(T2+1);LDWI(0x0804);FILL()
            label(end)
        MOVIW('SYS_ExpanderControl_v4_40','sysFn');LDW(R23);SYS(40);RET()
    def rect():
        nohop();label('rect')
        MOVIW('SYS_ExpanderControl_v4_40','sysFn')
        LDWI('ctrlBits_v5');PEEK();STW(R23);ANDI(60);ORI(64);SYS(40)
        MOVW(R8,T2);LD(R9);STW(T3);LDW(R10);FILL()
        MOVIW('SYS_ExpanderControl_v4_40','sysFn');LDW(R23);SYS(40);RET()
    data=[]
    for addr,buf in PCM:
        key='dst_pcm_%04x'%addr
        data.extend([('DATA',key,lambda buf=buf: bytes(buf),len(buf),1),('ORG',key,addr)])
    module(name='mix.s',code=data+[('IMPORT','keyX'),('IMPORT','sharp'),('EXPORT','change'),('CODE','change',change),('PLACE','change',0x200,0x7fff),('EXPORT','rect'),('CODE','rect',rect),('PLACE','rect',0x200,0x7fff),('EXPORT','refill'),('CODE','refill',refill),('CODE','mixChunk',mixChunk)])
scope()
