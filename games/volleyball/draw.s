# Only the low-RAM routine runs with the expansion bank selected.
def court_copy():
    nohop();label('court_copy')
    MOVIW('SYS_ExpanderControl_v4_40','sysFn')
    LDWI('ctrlBits_v5');PEEK();STW(R23);ANDI(60);ORI(128);SYS(40)
    MOVW(R8,T2);MOVW(R9,T3);LDWI(0x78a0);BLIT()
    LDW(R23);SYS(40);RET()

# Only audio data is needed by the IRQ while bank 3 is mapped.
def bank_blit():
    nohop();label('bank_blit')
    MOVIW('SYS_ExpanderControl_v4_40','sysFn')
    LDWI('ctrlBits_v5');PEEK();STW(R23);ANDI(60);ORI(192);SYS(40)
    MOVW(R8,T2);MOVW(R9,T3);LDW(R10);BLIT()
    LDW(R23);SYS(40);RET()

def get_patch():
    nohop();label('get_patch')
    MOVIW('SYS_ExpanderControl_v4_40','sysFn')
    LDWI('ctrlBits_v5');PEEK();STW(R23);ANDI(60);ORI(128);SYS(40)
    MOVW(R8,T2);MOVW(R9,T3);LDWI(0x0f0a);BLIT()
    LDW(R23);SYS(40);RET()

def blit():
    nohop();label('blit')
    MOVW(R8,T2);MOVW(R9,T3);LDW(R10);BLIT();RET()

def fill():
    nohop();label('solid')
    MOVW(R8,T2);MOVW(R9,T3);LDW(R10);FILL();RET()

def paint():
    nohop();label('paint')
    for i in (16,17,18,19):
        LD(R9);XORI(i);JEQ('mask%d'%i)
    LD(R9)
    for i in range(len(SHAPES)-1):
        JEQ('mask%d'%i);SUBI(1)
    LDI(0);JEQ('mask%d'%(len(SHAPES)-1))

# Transparent runs consume no memory bus cycles at draw time. R8 is the
# upper-left address and each following raster line starts one page later.
def sprite(index, rows):
    name = 'mask%d'%index
    spans = []
    data = []
    for j, row in enumerate(rows):
        x = 0
        while x < len(row):
            if row[x] == 24:
                x += 1
                continue
            left = x
            while x < len(row) and row[x] != 24:
                x += 1
            pixels = row[left:x]
            spans.append((256*j+left,pixels))
            if len(pixels)>2:
                data.extend(pixels)

    def code():
        nohop();label(name)
        if data: MOVIW(name+'_data',T3)
        for off, pixels in spans:
            LDWI(off);ADDW(R8)
            if len(pixels)==1: POKEQ(pixels[0])
            elif len(pixels)==2: DOKEI(pixels[0]+256*pixels[1])
            else: STW(T2);COPYN(len(pixels))
        RET()

    def literal():
        label(name+'_data');bytes(*data)
    yield ('CODE',name,code)
    if data: yield ('DATA',name+'_data',literal,len(data),1)

# Four short foreground layers. Use the same saved rectangles in play
# and the WebMSX replay. No polling between the save and the paint.
def remove_small():
    nohop();label('remove_small')
    LDWI(v('small')+6);DEEK();BEQ('.layers')
    STW(T2);MOVIW(0x20b8,T3);LDWI(0x505);BLIT()
    LDWI(v('small')+6);DOKEI(0)
    label('.layers');label('remove_lower')
    for i in (2,1,0):
        done='.done%d'%i
        LDWI(v('small')+i*2);DEEK();BEQ(done)
        STW(T2);MOVIW(0x20a0+i*8,T3);LDWI(0x505 if i==3 else 0x305);BLIT()
        LDWI(v('small')+i*2);DOKEI(0)
        label(done)
    RET()

def lift_ball():
    nohop();label('lift_ball')
    LDWI(v('small')+6);DEEK();BEQ('.none');STW(T2)
    # The beam advances two counts per row, wrapping through odd values
    # at vertical blank. Let it clear both the old and new ball area.
    LD(T2+1);LSLW();SUBI(115);STW(R11)
    label('.wait');LD('videoY');SUBW(R11);ANDI(255);SUBI(124);BLT('.wait')
    MOVIW(0x20b8,T3);LDWI(0x505);BLIT()
    LDWI(v('small')+6);DOKEI(0)
    label('.none');RET()

def swap_actor():
    nohop();label('swap_actor')
    MOVW(R9,T2);MOVW(R10,T3);LDWI(0x0f0a);BLIT()
    LDW(R8);XORW(R9);BEQ('.paint')
    MOVW(R10,T2);MOVW(R8,T3);LDWI(0x0f0a);BLIT()
    label('.paint');MOVW(R11,R9)
    for i in (8,9,10,11):
        LD(R9);XORI(i);JEQ('mask%d'%i)
    LDI(0);JEQ('paint')

def near_player():
    nohop();label('near_player')
    LDW(R8);SUBW(R9);ADDWI(0x0e09);STW(R10)
    LD(R10+1);SUBI(29);BGE('.far')
    LD(R10);SUBI(19);BLT('.close')
    label('.far');LDI(0);RET()
    label('.close');LDI(1);RET()

def ball_over_player():
    nohop();label('ball_over_player')
    LDW(R9);SUBW(R8);ADDWI(0x0e09);STW(R10)
    LD(R10+1);SUBI(19);BGE('.away')
    LD(R10);SUBI(14);BLT('.touch')
    label('.away');LDI(0);RET()
    label('.touch');LDI(1);RET()

def check_layers():
    nohop();label('check_layers')
    LDWI(v('small')+6);DEEK();STW(R12)
    ADDWI(-0x2a00);BLT('.clear')
    for i in range(6):
        skip='.skip%d'%i
        if i<3: LDWI(v('small')+2*i);DEEK()
        else: LDW(R8+2*(i-3))
        SUBW(R12);ADDWI(0x204);STW(R11)
        LD(R11+1);SUBI(7);BGE(skip)
        LD(R11);SUBI(9);JLT('lift_ball')
        label(skip)
    label('.clear');RET()

def move_ball():
    nohop();label('move_ball')
    LDWI(v('small')+6);DEEK();BEQ('.new');STW(T2)
    XORW(R8);BEQ('.same')
    LD(T2+1);LSLW();SUBI(70);STW(R11)
    label('.moving');LD('videoY');SUBW(R11);ANDI(255);SUBI(79);BLT('.moving')
    MOVIW(0x20b8,T3);LDWI(0x505);BLIT()
    label('.new');LDWI(v('small')+6);DOKEA(R8)
    LDW(R8);BEQ('.same')
    MOVW(R8,T3);MOVIW(0x20b8,T2);LDWI(0x505);BLIT()
    LDI(0);JEQ('mask16')
    label('.same');RET()

def slide_shadow():
    nohop();label('slide_shadow')
    LDWI(v('small')+4);DEEK();BEQ('.newshade');STW(T2)
    XORW(R8);BEQ('.still')
    LD(T2+1);LSLW();SUBI(54);STW(R11)
    label('.shadeWait');LD('videoY');SUBW(R11);ANDI(255);SUBI(53);BLT('.shadeWait')
    MOVIW(0x20b0,T3);LDWI(0x305);BLIT()
    label('.newshade')
    LDWI(v('small')+4);DOKEA(R8)
    MOVW(R8,T3);MOVIW(0x20b0,T2);LDWI(0x305);BLIT()
    LDI(0);JEQ('mask17')
    label('.still');RET()

def lift_shadow():
    nohop();label('lift_shadow')
    LDWI(v('small')+4);DEEK();BEQ('.noshadow');STW(T2)
    MOVIW(0x20b0,T3);LDWI(0x305);BLIT()
    LDWI(v('small')+4);DOKEI(0)
    label('.noshadow');RET()

def overlay():
    nohop();label('overlay')
    LD(R8);LSLW();ADDWI('small');DOKEA(R9)
    MOVW(R9,T3);LD(R8);LSLW(3);ADDWI(0x20a0);STW(T2)
    LD(R8);STW(R10);SUBI(3);BEQ('.ball')
    LDWI(0x0305);BLIT();MOVW(R9,R8)
    LD(R10);BEQ('.target');SUBI(1);BEQ('.arrow')
    LDI(0);JEQ('mask17')
    label('.arrow');LDI(0);JEQ('mask18')
    label('.target');LDI(0);JEQ('mask19')
    label('.ball');LDWI(0x0505);BLIT();MOVW(R9,R8);LDI(0);JEQ('mask16')

items=[('IMPORT','small'),('EXPORT','remove_small'),('EXPORT','remove_lower'),('CODE','remove_small',remove_small),('EXPORT','overlay'),('CODE','overlay',overlay)]
for name, fn in [('swap_actor',swap_actor),('slide_shadow',slide_shadow),('ball_over_player',ball_over_player),('near_player',near_player),('check_layers',check_layers),('move_ball',move_ball),('lift_ball',lift_ball),('lift_shadow',lift_shadow),('court_copy',court_copy),('blit',blit),('solid',fill),('paint',paint)]:
    items.extend([('EXPORT',name),('CODE',name,fn)])
for i, shape in enumerate(SHAPES):
    items.extend(sprite(i,shape))
items.extend([('EXPORT','get_patch'),('CODE','get_patch',get_patch),('PLACE','get_patch',0x200,0x6ff)])
items.extend([('EXPORT','bank_blit'),('CODE','bank_blit',bank_blit),('PLACE','bank_blit',0x200,0x6ff)])
items.append(('PLACE','court_copy',0x200,0x6ff))
module(name='draw.s',code=items)
