# Appended to a private copy of Core/dev.asm.py by flight.py.
# Generated code is split into preemptible Gigatron FSM slices. Each
# slice includes the branch delay slot and the 3-clock NEXT prologue.
align(0x100)
assert pc() <= 0x6400, hex(pc())
while pc() < 0x6400: nop()
label('SYS_Flight')
base, ptr = 0xa0, 0xa2
ld('flight_dispatch'); st([fsmState])
ld(hi('flight_enter')); st([vCpuSelect]); adda(1,Y)
jmp(Y,'NEXT'); ld(-22//2)


def flight_page(name):
    assert pc() & 255 != 0
    fillers(until=255)
    label(name+'_enter')
    bra(pc()+4)
    align(0x100, size=0x100)
    bra([fsmState])
    label(name+'_next')
    adda([vTicks]); bge([fsmState], warn=False); st([vTicks])
    adda(maxTicks); bgt(pc()&255); suba(1); ld(hi('vBlankStart'),Y)
    jmp(Y,[vReturn]); ld([channel])


def flight_jump(ticks, name):
    ld(name); st([fsmState]); ld(hi(name+'_enter')); st([vCpuSelect]); adda(1,Y)
    cost = ticks+7
    if cost%2: nop(); cost+=1
    assert cost <= 2*maxTicks
    jmp(Y,'NEXT'); ld(-cost//2)


def flight_exit(ticks):
    ld(hi('ENTER')); st([vCpuSelect]); adda(1,Y)
    cost = ticks+6
    if cost%2: nop(); cost+=1
    assert cost <= 2*maxTicks
    jmp(Y,'NEXTY'); ld(-cost//2)


def flight_next(ticks, page, state):
    ld(state); st([fsmState])
    cost = ticks+4
    if cost%2: nop(); cost+=1
    assert cost <= 2*maxTicks
    bra(page+'_next'); ld(-cost//2)


flight_page('flight')
label('flight_dispatch')
# R9 points two bytes into a mask. Two cropped masks live at byte 160.
ld([ptr]); suba(162); beq('flight_short'); ld([ptr+1])
suba(131); adda(AC); adda(AC); adda('flight_table'); bra(AC); nop()
label('flight_short')
xora(140); beq('short140'); nop()
flight_jump(10, 'mask157tip')
label('short140')
flight_jump(10, 'mask140tip')
label('flight_table')
for p in range(131,158):
    if p in masks:
        ld(hi('mask%d_enter'%p)); st([vCpuSelect]); bra('flight_go'); adda(1,Y)
    else:
        ld(hi('ENTER')); st([vCpuSelect]); bra('flight_return'); adda(1,Y)
label('flight_go')
ld(10); st([fsmState]); nop(); jmp(Y,'NEXT'); ld(-22//2)
label('flight_return')
ld(0); st([vAC]); st([vAC+1]); nop(); jmp(Y,'NEXTY'); ld(-24//2)

# ABI 2: save every source pixel and paint the opaque ones in the
# same pass. An immediate ST advances X without changing the accumulator.
# T3 is the screen rectangle, T2 is the save slot. The original data
# survives across slices in sysArgs[0:7], not in X, Y or AC.
def fragment_end(page, start, extra=0):
    state='mask_part_%04x'%pc()
    ticks=3+pc()-start-extra
    if pc()%256>196 and ticks<=23:
        flight_jump(ticks,state)
        flight_page(state)
        page=state
    elif pc()%256>218:
        flight_next(ticks,page,state+'_link')
        label(state+'_link')
        flight_jump(3,state)
        flight_page(state)
        page=state
    else:
        flight_next(ticks,page,state)
    label(state)
    return page

for p,(offset,raw) in masks.items():
    assert offset==0
    width,height=raw[:2]
    pixels=[[None]*width for _ in range(height)]
    pos=2
    while raw[pos+2]:
        x,y,n=raw[pos:pos+3]
        pixels[y][x:x+n]=raw[pos+3:pos+3+n]
        pos+=3+n
    for short in range(2 if p in (140,157) else 1):
        name='mask%d'%p+('tip' if short else '')
        flight_page(name)
        label(name)
        assert pc()%256==10
        page=name
        for row in pixels[:7 if short else height]:
            x=0
            while x<width:
                # Leave a small tail to advance both pointers.
                size=min(6 if x else 7,width-x)
                start=pc()
                ld([vT3+1],Y)
                if x: ld([vT3]); adda(x,X)
                else: ld([vT3],X)
                for j,color in enumerate(row[x:x+size]):
                    ld([Y,X]); st([sysArgs+j])
                    if color is None: st([Y,Xpp])
                    else: st(color,[Y,Xpp])
                page=fragment_end(page,start)
                start=pc()
                ld([vT2+1],Y)
                if x: ld([vT2]); adda(x,X)
                else: ld([vT2],X)
                for j in range(size):
                    ld([sysArgs+j]); st([Y,Xpp])
                x+=size
                if x==width:
                    if pc()-start>12:
                        page=fragment_end(page,start)
                        start=pc()
                    tag='inc_%04x'%pc()
                    ld([vT2+1]); adda(1); st([vT2+1])
                    ld([vT3+1]); adda(1); bge(tag); st([vT3+1])
                    suba(112); st([vT3+1])
                    bra(tag+'_end'); nop()
                    label(tag)
                    nop(); nop(); nop(); nop()
                    label(tag+'_end')
                    page=fragment_end(page,start,4)
                else:
                    page=fragment_end(page,start)
        ld(1); st([vAC]); ld(0); st([vAC+1])
        flight_exit(7)

# Find a higher patch intersecting (R12,R11) on a 112-page ring.
# The caller resumes after each recursive removal. saved and extent
# occupy the last two 32-byte blocks preceding ringTable.
align(0x100)
assert pc() <= 0xee00, hex(pc())
while pc()<0xee00: nop()
label('SYS_Cover')
ld('cover_x'); st([fsmState]); ld(hi('cover_enter')); st([vCpuSelect])
adda(1,Y); jmp(Y,'NEXT'); ld(-22//2)
flight_page('cover')
box, size = 0xa8, 0xa6
# All stored rectangles are at most 28 pixels wide. A swept box
# exceeding 32 pixels is split by swap() before entering this routine.
other,tmp=sysArgs,sysArgs+2
label('cover_x')
ld([vAC]); adda(2); st([vAC]); suba(32); beq('cover_end'); ld(235,Y)
ld([vAC]); adda(1,X); ld([Y,X]); beq('cover_empty'); st([other])
ld([vAC],X); ld([Y,X]); suba([box]); blt('cover_negative'); st([tmp])
suba([size]); bge('cover_far'); nop()
flight_next(22,'cover','cover_y')
label('cover_negative')
adda(32); blt('cover_far'); nop()
flight_next(22,'cover','cover_width')
label('cover_far')
bra('cover_next'); ld(-24//2)
label('cover_empty')
bra('cover_next'); ld(-16//2)
label('cover_width')
ld([vAC]); adda(224,X); ld(234,Y); ld([Y,X]); adda([tmp]); ble('cover_left'); nop()
flight_next(10,'cover','cover_y')
label('cover_left')
flight_next(10,'cover','cover_x')
label('cover_end')
ld(0); st([vAC]); flight_exit(11)
label('cover_y')
ld([other]); suba([box+1])
bge('cover_pos'); nop()
adda(112); bra('cover_dy'); st([tmp])
label('cover_pos')
nop(); nop(); st([tmp])
label('cover_dy')
suba([size+1]); blt('cover_found'); ld([vAC])
adda(225,X); ld(234,Y); ld([Y,X]); adda([tmp]); suba(112); bgt('cover_full'); nop()
flight_next(20,'cover','cover_x')
label('cover_found')
flight_exit(13)
label('cover_full')
flight_exit(20)
