# Never use the C stack or code above $8000 while bank 2 is selected.
def enter():
    MOVIW('SYS_ExpanderControl_v4_40','sysFn')
    LDWI('ctrlBits_v5');PEEK();STW(R23);ANDI(60);ORI(128);SYS(40)

def leave():
    LDW(R23);SYS(40);RET()

def load_rows():
    nohop();label('load_rows');enter()
    MOVIW(0x0800,T3);MOVIW(0x8828,T2);LDWI(0x2850);BLIT()
    MOVIW(0x0850,T3);MOVIW(0x88b0,T2);LDWI(0x2850);BLIT()
    MOVIW(0x3000,T3);MOVIW(0xb010,T2);LDWI(0x4880);BLIT()
    MOVIW(0x3080,T3);MOVIW(0xb0c0,T2);LDWI(0x481e);BLIT()
    MOVIW(0x7800,R8);MOVIW(0xb0de,R9)
    label('.tail');MOVW(R8,T3);MOVW(R9,T2);LDWI(0x060a);BLIT()
    LD(R9+1);ADDI(6);ST(R9+1)
    LD(R8);ADDI(10);ST(R8);XORI(120);BNE('.tail')
    for x in (0,120):
        MOVIW(0,T3);MOVIW(0x8800+x,T2);LDWI(0x2828);FILL()
    for x in (0,144):
        MOVIW(0,T3);MOVIW(0xb000+x,T2);LDWI(0x4810);FILL()
    leave()

def fetch_row():
    nohop();label('fetch_row');enter()
    MOVW(R8,T2);MOVW(R9,T3);COPYN(80);COPYN(80)
    leave()

def bank_copy():
    nohop();label('bank_copy');enter()
    MOVW(R8,T2);MOVW(R9,T3);LDW(R10);BLIT()
    leave()

def black():
    nohop();label('black')
    MOVW(R8,T2);MOVIW(0,T3);LDW(R9);FILL();RET()

def draw():
    nohop();label('blit')
    MOVW(R8,T2);MOVW(R9,T3);LDW(R10);BLIT();RET()

def clear():
    nohop();label('erase')
    MOVW(R8,T2);MOVIW(0,T3);LDWI(0x100e);FILL();RET()

def dispatch(name, masks, base):
    # A linker-generated page hop overwrites vLR. Keep the tail dispatch
    # entirely in one page so the mask's RET goes back to the C caller.
    nohop();label(name);LD(R9)
    # The kick and its impact have to fit alongside a full recoil copy.
    # Check those IDs before the poses with more timing slack.
    order=list(range(len(masks)))
    if name=='paint':order[4],order[9]=order[9],order[4]
    if name=='spark':order[1],order[4]=order[4],order[1]
    previous=0
    for i in order:
        if i!=previous: XORI(i^previous)
        JEQ('pose_mask%d'%(i+base))
        previous=i
    RET()

def paint():
    dispatch('paint', MASKS, 0)

def mirror():
    dispatch('mirror', MIRRORS, len(MASKS))

def spark():
    dispatch('spark', SPARKS, len(MASKS)+len(MIRRORS))

def unpack():
    # Literal spans for less frequent poses share one copy loop. Read the
    # offset one byte at a time because DEEK wraps at the page boundary.
    nohop();label('unpack')
    label('.span');PEEKV(T3);XORI(255);BEQ('.end')
    XORI(255);ST(R10);INCV(T3)
    PEEKV(T3);ST(R10+1);INCV(T3)
    LDW(R10);ADDW(R8);STW(T2)
    PEEKV(T3);INCV(T3)
    label('.copy');COPY();BNE('.copy');BRA('.span')
    label('.end');RET()

def atlas_spans():
    # The active atlas is already resident. Reuse its pixels rather than
    # carrying a second literal copy in each overlapping pose.
    nohop();label('atlas_spans')
    label('.atspan');PEEKV(R23);XORI(255);BEQ('.done')
    XORI(255);ST(R10);INCV(R23)
    PEEKV(R23);ST(R10+1);INCV(R23)
    LDW(R10);ADDW(R8);STW(T2)
    LDW(R10);ADDW(R9);STW(T3)
    PEEKV(R23);INCV(R23)
    label('.atcopy');COPY();BNE('.atcopy');BRA('.atspan')
    label('.done');RET()

def reversed_spans():
    # Reverse a resident cell. R9 holds the exclusive right edge minus
    # one page, so adding the complemented column gives width-1-x.
    nohop();label('reversed_spans')
    label('.s');PEEKV(R23);XORI(255);BEQ('.rev_end')
    XORI(255);ST(R10);INCV(R23)
    PEEKV(R23);ST(R10+1);INCV(R23)
    LDW(R10);ADDW(R8);STW(T2)
    LD(R10);XORI(255);ST(R10)
    LDW(R10);ADDW(R9);STW(T3)
    PEEKV(R23);ST(R10);INCV(R23)
    label('.pixel');PEEKV(T3);POKE(T2);DEC(T3);INC(T2);DBNE(R10,'.pixel')
    BRA('.s');label('.rev_end');RET()

def generate(i, runs):
    name='pose_mask%d'%i
    data=name+'_data'
    if not runs:
        def empty():
            label(name);RET()
        return [('CODE',name,empty)]
    # The two animated fireballs can coincide with a full opponent
    # redraw. Emit their four spans inline to finish in the same tick.
    fx=i-len(MASKS)-len(MIRRORS)
    idx=i-len(MASKS)
    edge=0
    if 0<=idx<len(ORIGINS):edge=ORIGINS[idx]+26
    for start in (14,30,37):
        if 0<=idx-start<3:
            edge=(0x4cdc,0x5da0,0x5dbe)[idx-start]+(30 if start==14 else 24)
    if edge:
        encoded=[v for d,row in runs for v in [d&255,d>>8,len(row)]]+[255]
        def compact():
            nohop();label(name)
            MOVIW(edge-256,R9);MOVIW(data,R23);LDI(0);JEQ('reversed_spans')
        def record():
            label(data);bytes(*encoded)
        return [('CODE',name,compact),('DATA',data,record,len(encoded),1)]
    # Keep stack space above the final mask. Use shared span code for
    # odd-X jump variants and retain inline code for common hit phases.
    compact_pose=i in (4,5,6,7,10,11,12,13,15,17,19,21,22,23,24)
    compact_mirror=28<=i<70 and i not in (40,41,42,55)
    if VIDEO_MODE==1 and i in (2,3,25,26,27,40,41,42,55):compact_pose=True
    if compact_pose or compact_mirror or (fx>=0 and fx not in (0,2,3,4,15,16)):
        atlas=i<len(ORIGINS)
        encoded=[v for d,row in runs for v in [d&255,d>>8,len(row),*(() if atlas else row)]]+[255]
        def compact():
            nohop();label(name)
            if atlas:
                MOVIW(ORIGINS[i],R9);MOVIW(data,R23);LDI(0);JEQ('atlas_spans')
            else:
                MOVIW(data,T3);LDI(0);JEQ('unpack')
        def record():
            label(data);bytes(*encoded)
        return [('CODE',name,compact),('DATA',data,record,len(encoded),1)]
    pixels=[v for _,row in runs if len(row)>2 for v in row]
    def code():
        nohop();label(name);MOVIW(data,T3)
        for offset,row in runs:
            LDWI(offset);ADDW(R8)
            if len(row)==1: POKEQ(row[0])
            elif len(row)==2: DOKEI(row[0]+256*row[1])
            else: STW(T2);COPYN(len(row))
        RET()
    def literal():
        label(data);bytes(*pixels)
    return [('CODE',name,code),('DATA',data,literal,len(pixels),1)]

items=[('EXPORT','erase'),('CODE','erase',clear),('EXPORT','blit'),('CODE','blit',draw),('EXPORT','paint'),('CODE','paint',paint)]
items.append(('CODE','unpack',unpack))
items.append(('CODE','atlas_spans',atlas_spans))
items.append(('CODE','reversed_spans',reversed_spans))
for name,fn in [('load_rows',load_rows),('fetch_row',fetch_row),('bank_copy',bank_copy),('black',black),('mirror',mirror)]:
    items.extend([('EXPORT',name),('CODE',name,fn)])
    if name in ('load_rows','fetch_row','bank_copy'): items.append(('PLACE',name,0x200,0x6ff))
items.extend([('EXPORT','spark'),('CODE','spark',spark)])
for i,runs in enumerate(MASKS+MIRRORS+SPARKS):
    items+=generate(i,runs)
module(name='draw.s',code=items)
