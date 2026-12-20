# Keep the stack and program bank untouched during expansion access.
def enter(bits=128):
    MOVIW('SYS_ExpanderControl_v4_40','sysFn')
    LDWI('ctrlBits_v5');PEEK();STW(R23);ANDI(60);ORI(bits);SYS(40)

def leave():
    LDW(R23);SYS(40);RET()

def load_rows():
    nohop();label('load_rows');enter()
    if REFERENCE:
        MOVIW(0x0800,T3);MOVIW(0x8828,T2);LDWI(0x2850);BLIT()
    else:
        # Expand only the narrow 80-pixel rows into the picture bank.
        # $0828..$2f4f still holds the demo commands for init_masks.
        MOVIW('SYS_LSRW4_50','sysFn')
        MOVIW(0x0800,R8);MOVIW(0x8828,R9);LDI(40);ST(R11)
        label('.titlerow');MOVW(R8,R12);MOVW(R9,T2);LDI(40);ST(R13)
        label('.titlepair');PEEKV(R12);ST(R14);ANDI(15)
        for j in range(2):
            if j:LD(R14);SYS(50)
            ADDWI(0x7878);PEEK();POKE(T2);INC(T2)
        INC(R12);DBNE(R13,'.titlepair')
        INC(R8+1);INC(R9+1);DBNE(R11,'.titlerow')
        MOVIW('SYS_ExpanderControl_v4_40','sysFn')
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
    nohop();label('fetch_row')
    if not REFERENCE:
        # Keep both COPYN halves of a stage row on the same side of
        # the scan. Mode 2 can execute between the two bright passes.
        LD(R8+1);SUBI(26);LSLW();STW(R11)
        label('.rowwait');LD('videoY');SUBW(R11);ANDI(255);SUBI(38);BLT('.rowwait')
    enter()
    MOVW(R8,T2);MOVW(R9,T3);COPYN(80);COPYN(80)
    leave()

def bank_copy():
    nohop();label('bank_copy');enter()
    MOVW(R8,T2);MOVW(R9,T3);LDW(R10);BLIT()
    leave()

def actor_copy():
    nohop();label('actor_copy');enter(192)
    MOVW(R8,T2);MOVW(R9,T3);LDW(R10);BLIT()
    leave()

def expand_actor():
    # R8 points at the first pixel in the forward cell, R9 at its
    # reflection. Each 64-column slot contains two 30-pixel cells.
    nohop();label('expand_actor');enter(192)
    LD(R8);ANDI(192);ST(T2)
    LD(R8+1);STW(R12);LD(R11+1);ADDW(R12);SUBI(20);ST(T2+1)
    MOVIW(0,T3);LDWI(0x1440);FILL()
    MOVIW('SYS_LSRW4_50','sysFn')
    label('.row');MOVW(R8,T2);MOVW(R9,T3);MOVW(R10,R12)
    LD(R11);ST(R13)
    label('.pair');PEEKV(R12);ST(R14);ANDI(15)
    for j in range(2):
        if j:LD(R14);SYS(50)
        ADDWI(0x2490);PEEK();POKE(T2);POKE(T3);INC(T2);DEC(T3)
    INC(R12);DBNE(R13,'.pair')
    INC(R8+1);INC(R9+1);INC(R10+1);DBNE(R11+1,'.row')
    MOVIW('SYS_ExpanderControl_v4_40','sysFn')
    leave()

def black():
    nohop();label('black')
    if not REFERENCE:
        # Clearing the floating score must avoid the same five rows
        # as the digit copies, including the final blow of a round.
        # The two health rows at y=105..106 also change on impact
        # and during the end-of-round score count.
        LD(R8+1);XORI(81);BEQ('.scorewait')
        XORI(32);BNE('.clear')
        label('.barwait');LD('videoY');SUBI(192);BLT('.clear')
        SUBI(24);BLT('.barwait');BRA('.clear')
        label('.scorewait');LD('videoY');SUBI(130);BLT('.clear')
        SUBI(26);BLT('.scorewait')
        label('.clear')
    MOVW(R8,T2);MOVIW(0,T3);LDW(R9);FILL();RET()

def draw():
    nohop();label('blit')
    MOVW(R8,T2);MOVW(R9,T3);LDW(R10);BLIT();RET()

def walk_copy():
    nohop();label('walk_copy')
    MOVW(R8,T2);MOVW(R9,T3)
    label('.feet');LD('videoY');SUBI(110);BLT('.stride');SUBI(82);BLT('.feet')
    label('.stride');LDW(R10);BLIT();RET()

def fan_copy():
    # The longest throw is 12 x 11 plus two columns of travel.
    # Leave 36 half-rows before the beam and 24 through the last row.
    nohop();label('fan_copy')
    MOVW(R8,T2);MOVW(R9,T3)
    LD(R8+1);LSLW();SUBI(52);STW(R11)
    label('.wait');LD('videoY');SUBW(R11);ANDI(255);SUBI(60);BLT('.wait')
    LDW(R10);BLIT();RET()

def clip_right(inside):
    # Mu can retreat to X=216. The last two blank columns of his
    # 30-column cell would then overwrite the wall at columns 140-141.
    LD(R8);ADDW(R10);ANDI(255);SUBI(140);BLE(inside)
    STW(R11);LD(R10);SUBW(R11);ST(R10)
    label(inside)

def hold_chain():
    nohop();label('hold_chain')
    LD(R8+1);XORI(86);BNE('.strike')
    # The arena map frees $7d and $7e. Snapshot rows 78 and 79 and
    # point their videoTable entries at the copies before erasing.
    # Both pages are identical when switching to the held picture.
    MOVIW(0x7d00,T2);MOVIW(0x5600,T3);LDWI(0x02a0);BLIT()
    LDWI(0x019c);POKEQ(125);LDWI(0x019e);POKEQ(126)
    label('.strike');MOVW(R9,R10);MOVIW(0x7cb8,R9);LDI(0);JEQ('chain_copy')

def show_chain():
    # Switch the pair back together outside the scan of the raised hand.
    nohop();label('show_chain')
    label('.swing');LD('videoY');SUBI(144);ANDI(255);SUBI(16);BLT('.swing')
    LDWI(0x019c);POKEQ(86);LDWI(0x019e);POKEQ(87);RET()

def chain_copy():
    # Two rows of chain links or a five-row digit need a shorter window.
    nohop();label('chain_copy')
    clip_right('.shortspan')
    MOVW(R8,T2);MOVW(R9,T3)
    LD(R8+1);LSLW();SUBI(32);STW(R11)
    label('.links');LD('videoY');SUBW(R11);ANDI(255);SUBI(26);BLT('.links')
    LDW(R10);BLIT();RET()

# Display a complete mapping after the beam has passed the game area.
# Scan line 119 stays black on every screen, including options.
def remap():
    nohop();label('remap')
    MOVW(R8,T3);MOVIW(0x0100,T2)
    label('.mapwait');LD('videoY');ANDI(1);BNE('.mapwait')
    LD('videoY');SUBI(212);BLT('.mapwait');SUBI(24);BGE('.mapwait')
    COPYN(80);COPYN(80);COPYN(80);RET()

def tint():
    nohop();label('tint')
    LD(R10);BNE('.tint')
    label('.walls');PEEKV(R8);ADDW(R9);PEEK();POKE(R8)
    INC(R8);DBNE(R11,'.walls');RET()
    label('.tint');PEEKV(R8);XORI(9);BNE('.skip')
    LD(R10);POKE(R8)
    label('.skip');INC(R8);DBNE(R11,'.tint');RET()

def present():
    # v7 BLIT visits the bottom row first. Allow for the full transfer,
    # not just the first row, before the beam reaches the destination.
    nohop();label('present')
    clip_right('.fullspan')
    MOVW(R8,T2);MOVW(R9,T3)
    LD(R8+1);SUBI(8);LSLW();STW(R11)
    # Odd videoY values start at 195 during vertical blank. They
    # resemble the start of the safe interval below the ring, but the
    # next refresh has already begun. Wide transfers need that full gap.
    # A 59-column transfer at videoY 228 can meet the next scan in
    # Mode 1. Move it into the post-arena window with the wider copies.
    wide=55 if VIDEO_MODE==1 else 61
    LD(R10);SUBI(wide);BLT('.small')
    if VIDEO_MODE==1:
        # Test parity and range on the SAME scan sample. Reading twice
        # can pass the even check just before vblank, then accept 195.
        label('.widewait');LD('videoY');SUBI(192);BLT('.widewait')
        SUBI(26);BGE('.widewait');ANDI(1);BNE('.widewait')
    else:
        label('.widewait');LD('videoY');ANDI(1);BNE('.widewait')
        LD('videoY');SUBI(192);BLT('.widewait');SUBI(26);BGE('.widewait')
    BRA('.publish')
    label('.small');ADDI(wide-40);BLT('.narrow')
    ADDI(13)
    label('.narrow');ADDI(40);LSLW();ADDI(32);STW(R12)
    if VIDEO_MODE==1:
        # A combined jump step can span more than 20 rows.
        LD(R10+1);SUBI(21);BLT('.regular')
        LDW(R12);ADDI(32);STW(R12)
        label('.regular')
    LDW(R11);SUBW(R12);STW(R11)
    LD(R10+1);LSLW();ADDW(R12);STW(R12)
    label('.beam');LD('videoY');SUBW(R11);ANDI(255);SUBW(R12);BLT('.beam')
    label('.publish');LDW(R10);BLIT();RET()

def clear():
    nohop();label('erase')
    MOVW(R8,T2);MOVIW(0,T3);LDWI(0x100e);FILL();RET()

def dispatch(name, masks, base):
    if not REFERENCE:
        nohop();label(name)
        if name=='spark':
            # The flying score has its own five-row beam window.
            LD(R9);XORI(34);JEQ('pose_mask%d'%(base+34))
            # Direct hits and popups can coincide with the scan of Lee's
            # head. Scratch surfaces sit below $5100 and need no wait.
            LD(R8+1);SUBI(81);BLT('.ready')
            label('.avoid');LD('videoY');SUBI(122);BLT('.ready')
            SUBI(72);BLT('.avoid')
            label('.ready')
        LD(R9)
        for i in INLINE:
            if base<=i<base+len(masks) and not (name=='spark' and i==base+34):
                XORI(i-base);JEQ('pose_mask%d'%i);LD(R9)
        if base:ADDI(base)
        ST(R9);LDI(0);JEQ('bank_mask')
        return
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

def bank_mask():
    nohop();label('bank_mask');enter(192)
    LD(R9);LSLW();ADDWI(0xbc00);DEEK();STW(T3)
    unpack(False)

def unpack(local=True):
    # Literal spans for less frequent poses share one copy loop. Read the
    # offset one byte at a time because DEEK wraps at the page boundary.
    if local:nohop();label('unpack')
    suffix='' if local else '_bank'
    label('.span'+suffix);PEEKV(T3);XORI(255);BEQ('.end'+suffix)
    XORI(255);ST(R10);INCV(T3)
    PEEKV(T3);ST(R10+1);INCV(T3)
    LDW(R10);ADDW(R8);STW(T2)
    PEEKV(T3);INCV(T3)
    label('.copy'+suffix);COPY();BNE('.copy'+suffix);BRA('.span'+suffix)
    label('.end'+suffix)
    if local:RET()
    else:leave()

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
    if not REFERENCE and fx==34:
        # The sparse 300 takes 21 banked copy runs. Write its ink from
        # word offsets instead. Align each word to avoid DEEKV wrapping
        # at a page boundary. Rows 73..77 scan at videoY 146..154.
        # Leave 62 videoY units for the loop or wait until after row 77.
        dots=[d+j for d,row in runs for j in range(len(row))]
        assert all(c==47 for _,row in runs for c in row)
        def number():
            nohop();label(name)
            label('.digits');LD('videoY');SUBI(84);BLT('.ink')
            SUBI(76);BLT('.digits')
            label('.ink');MOVIW(data,T3);LDI(len(dots));ST(R10)
            label('.dot');DEEKV(T3);ADDW(R8);POKEQ(47)
            INCV(T3);INCV(T3);DBNE(R10,'.dot');RET()
        def offsets():
            label(data);bytes(*(v for d in dots for v in (d&255,d>>8)))
        return [('CODE',name,number),('DATA',data,offsets,len(dots)*2,2)]
    idx=i-len(MASKS)
    edge=0
    if (0 if not REFERENCE else 2)<=idx<len(ORIGINS):edge=ORIGINS[idx]+26
    if not REFERENCE and 14<=idx<17:edge=(0x4cdc,0x5da0,0x5dbe)[idx-14]+30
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
    compact_mirror=28<=i and fx<0 and i not in (40,41,42,55)
    if not REFERENCE and i in (2,3,25,26,27,40,41,42,55):compact_pose=True
    # These kick cells already have a fast atlas path. Keep their
    # overlapping poses as literal runs instead of unrolled instructions.
    local_cell=not REFERENCE and i in (8,9)
    if local_cell or compact_pose or compact_mirror or (fx>=0 and fx not in (0,2,3,4,15,16) and (REFERENCE or fx not in (24,25))):
        atlas=i<len(ORIGINS) and not local_cell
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
if not REFERENCE:items.extend([('EXPORT','bank_mask'),('CODE','bank_mask',bank_mask),('PLACE','bank_mask',0x200,0x6ff)])
if not REFERENCE:
    for name,fn in [('hold_chain',hold_chain),('show_chain',show_chain),('fan_copy',fan_copy),('chain_copy',chain_copy),('walk_copy',walk_copy),('present',present),('tint',tint),('remap',remap)]:
        items.extend([('EXPORT',name),('CODE',name,fn)])
if REFERENCE:
    items.append(('CODE','atlas_spans',atlas_spans))
    items.append(('CODE','reversed_spans',reversed_spans))
for name,fn in [('load_rows',load_rows),('fetch_row',fetch_row),('bank_copy',bank_copy),('actor_copy',actor_copy),('expand_actor',expand_actor),('black',black),('mirror',mirror)]:
    items.extend([('EXPORT',name),('CODE',name,fn)])
    if name in ('load_rows','fetch_row','bank_copy','actor_copy','expand_actor'): items.append(('PLACE',name,0x200,0x6ff))
items.extend([('EXPORT','spark'),('CODE','spark',spark)])
for i,runs in enumerate(MASKS+MIRRORS+SPARKS):
    if REFERENCE or i in INLINE:items+=generate(i,runs)
module(name='draw.s',code=items)
