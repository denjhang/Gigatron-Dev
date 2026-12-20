"""Native scatter/gather for a vertical strip of 16x16 metatiles."""
TILES="""
# ABI 1 bit 4. Input R8 list, R9 page-aligned atlas (bit 1 selects
# the right half), R10 output, R11 pixel offset, R12 tile count,
# vAC width 1 or 2. Each entry has four page-pitched 8x8 pointers.
# Both source and destination are in the caller's active bank.
align(0x100)
assert pc()==0xf600
label('SYS_Tiles')
start=pc()
idx,atlas,dst,off,count=0xa0,0xa2,0xa4,0xa6,0xa8
p,q,sx,sy,left,row,side=[sysArgs+i for i in range(7)]
ld([vAC]); suba(1); anda(254); bne('tiles_bad'); ld([count])
beq('tiles_zero'); ld([vAC]); suba(1); adda([off]); ora([off]); anda(248)
bne('tiles_range'); ld([atlas])
anda(2); st([side]); ld([vAC]); suba(1); beq('tiles_w1'); ld('tiles_two')
bra('tiles_init'); nop()
label('tiles_w1'); ld('tiles_one'); nop()
label('tiles_init')
st([row]); ld('tiles_id'); st([fsmState]); ld(hi('tiles_enter')); st([vCpuSelect]); adda(1,Y)
cost=15+pc()-start-2+2
if cost%2: nop(); cost+=1
assert cost<=48
jmp(Y,'NEXT'); ld(-cost//2)
for name,cost in [('tiles_bad',20),('tiles_zero',22),('tiles_range',28)]:
    label(name)
    if cost%2: nop(); cost+=1
    ld(0); st([vAC]); st([vAC+1]); ld(hi('REENTER'),Y); jmp(Y,'REENTER'); ld(-(cost+8)//2)
fillers(until=255)
label('tiles_enter')
bra(pc()+4)
align(0x100,size=0x100)
bra([fsmState])
label('tiles_next')
adda([vTicks]); bge([fsmState],warn=False); st([vTicks])
adda(maxTicks); bgt(pc()&255); suba(1); ld(hi('vBlankStart'),Y)
jmp(Y,[vReturn]); ld([channel])

def tiles_continue(n):
    cost=n+5
    if cost%2: nop(); cost+=1
    assert cost<=2*maxTicks
    bra('tiles_next'); ld(-cost//2)

label('tiles_id')
ld([idx],X); ld([idx+1],Y); ld([Y,X]); st([p]) # 4
ld([idx]); adda(1); bne('tiles_nocarry'); st([idx]) # 8
ld([idx+1]); adda(1); st([idx+1]); bra('tiles_shift'); nop()
label('tiles_nocarry')
for _ in range(5): nop()
label('tiles_shift')
# Multiply the byte ID by eight with a high-byte carry at each shift.
ld([p]); anda(128,X); ld([X]); st([q])
ld('tiles_lookup'); st([fsmState])
tiles_continue(19)

label('tiles_lookup')
start=pc()
for _ in range(2):
    ld([p]); adda(AC); st([p]); anda(128,X)
    ld([q]); adda(AC); adda([X]); st([q])
ld([p]); adda(AC); ora([side]); st([p])
ld([q]); adda([atlas+1]); st([q])
ld('tiles_cell'); st([fsmState])
tiles_continue(pc()-start)

label('tiles_cell')
start=pc()
ld([q],Y); ld([p],X); ld([Y,X]); st([Y,Xpp]); adda([off]); st([sx])
ld([Y,X]); st([sy]); ld([dst+1]); adda(8); st([left]); ld([row]); st([fsmState])
tiles_continue(pc()-start)

for name,w in [('tiles_one',1),('tiles_two',2)]:
    label(name)
    start=pc()
    ld([sx],X); ld([sy],Y); ld([Y,X])
    if w==2:
        st([Y,Xpp]); st([vT2]); ld([Y,X]); st([vT2+1])
    ld([dst],X); ld([dst+1],Y)
    if w==2: ld([vT2]); st([Y,Xpp]); ld([vT2+1])
    st([Y,X])
    if w==1:
        ld([sx],X); ld([sy]); adda(1,Y); ld([Y,X])
        st([vT2]); ld([dst],X); ld([dst+1]); adda(1,Y); ld([vT2]); st([Y,X])
    step=3-w
    ld([dst+1]); adda(step); st([dst+1])
    xora([left]); beq(name+'_end'); ld([sy])
    n=pc()-start
    adda(step); st([sy]); tiles_continue(n+2)
    label(name+'_end')
    ld('tiles_done'); st([fsmState])
    tiles_continue(n+2)

label('tiles_done')
ld([p]); anda(4); bne('tiles_lower'); ld([p])
adda(4); st([p]); ld('tiles_cell'); st([fsmState]); tiles_continue(8)
label('tiles_lower')
ld([count]); suba(1); beq('tiles_exit'); st([count])
ld('tiles_id'); st([fsmState]); tiles_continue(10)
label('tiles_exit')
nop(); ld(1); st([vAC]); ld(hi('ENTER')); st([vCpuSelect]); adda(1,Y); jmp(Y,'NEXTY'); ld(-20//2)
"""
