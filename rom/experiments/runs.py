"""Transparent pitch-256 span lists in the caller's active RAM bank."""
HEADER = """
# ABI 1 bit 6. R8 is the non-wrapping patch origin. R9 points to
# [dx,dy,length,pixels...] records ending in a zero length. As with
# DEEK on the portable path the offset word must fit within one page.
align(0x100)
assert pc()==0xfa00
label('SYS_Runs')
base,ptr=0xa0,0xa2
src,sy,dst,dy,left,first,second=[sysArgs+i for i in range(7)]
start=pc()
ld([ptr]); st([src]); ld([ptr+1]); st([sy])
ld('runs_header'); st([fsmState])
ld(hi('runs_enter')); st([vCpuSelect]); adda(1,Y)
cost=15+pc()-start+2
assert cost==26
jmp(Y,'NEXT'); ld(-cost//2)
fillers(until=255)
label('runs_enter')
bra(pc()+4)
align(0x100,size=0x100)
bra([fsmState])
label('runs_next')
adda([vTicks]); bge([fsmState],warn=False); st([vTicks])
adda(maxTicks); bgt(pc()&255); suba(1); ld(hi('vBlankStart'),Y)
jmp(Y,[vReturn]); ld([channel])

def runs_end(n,state=None):
    if state:
        ld(state); st([fsmState]); n+=2
    c=n+5
    if c%2: nop(); c+=1
    assert c<=2*maxTicks
    bra('runs_next'); ld(-c//2)

label('runs_header')
ld([src],X); ld([sy],Y); ld([Y,X]); st([Y,Xpp]); adda([base]); st([dst])
ld([Y,X]); adda([base+1]); st([dy])
ld([src]); adda(2); beq('runs_wrap'); st([src],X)
ld([Y,X]); beq('runs_exit'); st([left])
ld([src]); adda(1); beq('runs_carry'); st([src])
"""
RUNS = HEADER + """
runs_end(20,'runs_copy')
label('runs_carry')
ld([sy]); adda(1); st([sy]); runs_end(23,'runs_copy')
label('runs_wrap')
ld([sy]); adda(1); st([sy]); runs_end(16,'runs_length')
label('runs_length')
ld([sy],Y); ld([Y,0]); beq('runs_end_list'); st([left])
ld(1); st([src]); runs_end(6,'runs_copy')
label('runs_exit')
nop(); ld(hi('ENTER')); st([vCpuSelect]); adda(1,Y); jmp(Y,'NEXTY'); ld(-26//2)
label('runs_end_list')
nop(); ld(hi('ENTER')); st([vCpuSelect]); adda(1,Y); jmp(Y,'NEXTY'); ld(-14//2)

label('runs_copy')
ld([src],X); ld([sy],Y); ld([Y,X]); st([first])
ld([src]); adda(1); beq('runs_last_byte'); st([src],X)
ld([left]); suba(1); beq('runs_single'); st([left])
ld([Y,X]); st([second]); ld([dst],X); ld([dy],Y)
ld([first]); st([Y,Xpp]); ld([second]); st([Y,X])
runs_end(20,'runs_advance')
label('runs_single')
ld([dst],X); ld([dy],Y); ld([first]); st([Y,X]); runs_end(16,'runs_header')
label('runs_last_byte')
ld([dst],X); ld([dy],Y); ld([first]); st([Y,X])
ld([sy]); adda(1); st([sy])
ld([dst]); adda(1); st([dst])
ld([left]); suba(1); beq('runs_new'); st([left])
runs_end(22)
label('runs_new'); runs_end(22,'runs_header')

label('runs_advance')
ld([src]); adda(1); bne('runs_inline'); st([src])
ld([sy]); adda(1); st([sy])
bra('runs_move'); nop()
label('runs_inline')
for _ in range(5): nop()
label('runs_move')
ld([dst]); adda(2); st([dst])
ld([left]); suba(1); beq('runs_done'); st([left])
runs_end(16,'runs_copy')
label('runs_done'); runs_end(16,'runs_header')
"""

PAIRS = HEADER + """
# Choose a one-byte prologue for odd runs. In the common case this
# decision fits in the last five instructions of the header slice.
def runs_choose(n):
    # runs_pair has bit 1 set. Toggle it to enter the odd prologue.
    ld([left]); anda(1); adda(AC); xora('runs_pair'); st([fsmState])
    runs_end(n+5)
runs_choose(20)
label('runs_carry')
ld([sy]); adda(1); st([sy]); runs_end(23,'runs_select')
label('runs_wrap')
ld([sy]); adda(1); st([sy]); runs_end(16,'runs_length')
label('runs_length')
ld([sy],Y); ld([Y,0]); beq('runs_end_list'); st([left])
ld(1); st([src])
runs_choose(6)
label('runs_select')
runs_choose(0)
label('runs_exit')
nop(); ld(hi('ENTER')); st([vCpuSelect]); adda(1,Y); jmp(Y,'NEXTY'); ld(-26//2)
label('runs_end_list')
nop(); ld(hi('ENTER')); st([vCpuSelect]); adda(1,Y); jmp(Y,'NEXTY'); ld(-14//2)

# Two bytes, including both pointer updates, in 30 native clocks.
while pc()&3:nop()
label('runs_odd')
bra('runs_odd_entry'); ld([src],X)
label('runs_pair')
ld([src]); adda(2); ld([src],X); st([src]); anda(254); beq('runs_at_edge'); ld([sy],Y)
ld([Y,X]); st([Y,Xpp]); st([first]); ld([Y,X]); st([second])
ld([dst],X); ld([dy],Y); ld([first]); st([Y,Xpp]); ld([second]); st([Y,X])
ld([left]); suba(2); beq('runs_complete'); st([left])
ld([dst]); adda(2); st([dst]); runs_end(25)
label('runs_complete'); runs_end(22,'runs_header')
label('runs_at_edge'); ld([src]); suba(2); st([src]); runs_end(10,'runs_edge')

# A pair touching the last source byte uses two carry-aware singles.
for tag,following in [('runs_edge','runs_odd'),('runs_odd_entry','runs_pair')]:
    label(tag)
    extra=int(tag=='runs_odd_entry')
    if not extra: ld([src],X)
    ld([sy],Y); ld([Y,X]); st([first])
    ld([dst],X); ld([dy],Y); ld([first]); st([Y,X])
    ld([src]); adda(1); bne(tag+'_same'); st([src])
    ld([sy]); adda(1); st([sy])
    ld([left]); suba(1); beq(tag+'_carry_end'); st([left])
    ld([dst]); adda(1); st([dst]); runs_end(22+extra,following)
    label(tag+'_carry_end'); runs_end(19+extra,'runs_header')
    label(tag+'_same')
    ld([left]); suba(1); beq(tag+'_end'); st([left])
    ld([dst]); adda(1); st([dst]); runs_end(19+extra,following)
    label(tag+'_end'); runs_end(16+extra,'runs_header')
assert pc()<=0xfc00
"""
