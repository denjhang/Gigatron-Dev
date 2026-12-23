# Width-specialized BLIT for Flight. The old implementation handles
# horizontal overlap on one page, other widths and nonpositive heights.
# Use only BLIT scratch registers. T2, T3 and AC remain unchanged.
strip_widths = (5, 7, 10, 12, 14, 16)
strip_offset, strip_delta = sysArgs+5, sysArgs+6
strip_buf = [vLAC+i for i in range(4)] + [sysArgs+i for i in (2,3,4)]

flight_page('strip')
label('strip_dispatch')
ld([vAC]); anda(0xe0); bne('strip_slow_7'); ld([vAC+1])   # 3..6
ble('strip_slow_9'); ld([vT2+1])                         # 7..8
suba([vT3+1]); beq('strip_slow_12'); ld([vAC])           # 9..11
adda(AC); adda('strip_table'); bra(AC); nop()             # 12..15
label('strip_table')
for w in range(32):
    bra('strip_start' if w in strip_widths else 'strip_slow_18')
    ld(hi('strip%d_enter'%w) if w in strip_widths else 0)
label('strip_start')
st([vCpuSelect]); adda(1,Y); ld(10); st([fsmState])        # 18..21
jmp(Y,'NEXT'); ld(-24//2)
for n in (7,9,12,18):
    label('strip_slow_%d'%n)
    ld('blit#3a'); st([fsmState]); ld(hi('FSM23_ENTER')); st([vCpuSelect]); adda(1,Y)
    if (n+7)%2: nop()
    jmp(Y,'NEXT'); ld(-((n+8)//2))

# Split at most once per six pixels after the initial seven. Each
# read/write pair runs in bounded slices even if an IRQ interrupts it.
for width in strip_widths:
    page = 'strip%d'%width
    flight_page(page)
    label(page)
    assert pc() & 255 == 10
    ld([vT2+1]); suba([vT3+1]); blt(page+'_forward'); ld(1)
    ld(255); st([strip_delta]); ld([vAC+1]); suba(1); bra(page+'_ready'); st([strip_offset])
    label(page+'_forward')
    st([strip_delta]); ld(0); st([strip_offset]); nop(); nop(); nop()
    label(page+'_ready')
    flight_next(13,page,page+'_r0')
    x = 0
    while x < width:
        size = min(6 if x else 7,width-x)
        for read in (True,False):
            label(page+('_r' if read else '_w')+str(x))
            start = pc()
            reg = vT3 if read else vT2
            ld([reg+1]); adda([strip_offset],Y)
            if x: ld([reg]); adda(x,X)
            else: ld([reg],X)
            for j in range(size):
                if read:
                    ld([Y,X]); st([strip_buf[j]])
                    if j+1<size: st([Y,Xpp])
                else:
                    ld([strip_buf[j]]); st([Y,Xpp])
            cost = 3+pc()-start
            if read: flight_next(cost,page,page+'_w'+str(x))
            elif x+size<width: flight_next(cost,page,page+'_r'+str(x+size))
            elif cost<=19:
                # Finish the row in the same slice as its last stores.
                step_cost = cost
            else:
                flight_next(cost,page,page+'_step')
                step_cost = 3
        x += size
    label(page+'_step')
    ld([strip_offset]); adda([strip_delta]); blt(page+'_done'); st([strip_offset])
    suba([vAC+1]); bge(page+'_last'); nop()
    flight_next(step_cost+7,page,page+'_r0')
    label(page+'_last')
    if step_cost>17:
        flight_next(step_cost+7,page,page+'_out')
        label(page+'_out'); flight_exit(3)
    else: flight_exit(step_cost+7)
    label(page+'_done'); flight_exit(step_cost+4)
