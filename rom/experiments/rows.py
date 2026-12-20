"""Generic scanline-page rotation for ordinary, pitch-256 video RAM."""
ENTRY = """
# ABI 1 bit 1. vT2 = count:startRow. vT3 = phase:basePage.
# The caller schedules the change. Only even videoTable entries change.
align(0x100)
assert pc()==0xf100
label('SYS_MapRows')
start=pc()
bad=[]
def reject(branch):
    name='invalidRows'+str(len(bad))
    branch(name)
    bad.append((name,15+pc()-start+1))
index,page,left,limit=[sysArgs+i for i in range(2,6)]
ld([vT2]); ora([vT2+1]); ora([vT3]); ora([vT3+1]); reject(blt)
ld([vT3+1]); suba([vT2+1]); reject(bge)    # phase < count, so count > 0
ld([vT2]); adda([vT2+1]); reject(blt)
suba(121); reject(bge)
ld([vT3]); suba(8); reject(blt)
ld([vT3]); adda([vT2+1]); st([limit]); suba(129); reject(bge)
ld([vT2]); adda(AC); st([index])
ld([vT3]); adda([vT3+1]); st([page])
"""
SETUP = """
ld([vT2+1]); st([left])
"""
SETUP3 = """
# After validation, reuse the limit slot for the length after the seam.
ld([vT3+1]); st([limit])
ld([vT2+1]); suba([limit]); st([left])
"""
DISPATCH = """
ld(0); st([vAC+1]); ld(1); st([vAC])
ld('rows_write'); st([fsmState])
ld(hi('rows_enter')); st([vCpuSelect]); adda(1,Y)
cycles=15+pc()-start+2
if cycles%2: nop(); cycles+=1
assert cycles<=64
jmp(Y,'NEXT'); ld(-cycles//2)
for name,clock in bad:
    label(name)
    if clock%2: nop(); clock+=1
    ld(0); st([vAC]); st([vAC+1])
    ld(hi('REENTER'),Y); jmp(Y,'REENTER'); ld(-(clock+8)//2)
fillers(until=255)
label('rows_enter')
bra(pc()+4)
align(0x100,size=0x100)
bra([fsmState])
label('rows_next')
adda([vTicks]); bge([fsmState],warn=False); st([vTicks])
adda(maxTicks); bgt(pc()&255); suba(1); ld(hi('vBlankStart'),Y)
jmp(Y,[vReturn]); ld([channel])
label('rows_write')
"""
SINGLE = """
ld(1,Y); ld([index],X); ld([page]); st([Y,X]) # 3..6
ld([left]); suba(1); beq('rows_exit'); st([left]) # 7..10
ld([index]); adda(2); st([index]) # 11..13
ld([page]); adda(1); st([page]); suba([limit]); bne('rows_keep'); nop() # 14..19
ld([vT3]); st([page]); bra('rows_next'); ld(-24//2)
label('rows_keep')
bra('rows_next'); ld(-22//2)
label('rows_exit')
nop(); ld(hi('ENTER')); st([vCpuSelect]); adda(1,Y); jmp(Y,'NEXTY'); ld(-18//2)
"""

TRIPLE = """
# Split at the seam once. Each full slice stays inside one ascending run.
# Only write even bytes. Recreate X from the index to preserve dX.
ld([left]); suba(3); blt('rows_tail'); st([left]) # 3..6
ld(1,Y); ld([index],X); ld([page]); st([Y,X])     # 7..10
ld([index]); adda(2,X); ld([page]); adda(1); st([Y,X]) # 11..15
ld([index]); adda(4,X); ld([page]); adda(2); st([Y,X]) # 16..20
adda(1); st([page]); ld([index]); adda(6); st([index]) # 21..25
bra('rows_next'); ld(-28//2)

label('rows_tail')
adda(3); beq('rows_wrap'); suba(1)                # 7..9
beq('rows_single'); ld(1,Y)                       # 10..11
ld([index],X); ld([page]); st([Y,X])              # 12..14
ld([index]); adda(2,X); ld([page]); adda(1); st([Y,X]) # 15..19
ld([index]); adda(4); st([index])                 # 20..22
ld(0); st([left]); nop(); bra('rows_next'); ld(-28//2)
label('rows_single')
ld([index],X); ld([page]); st([Y,X])              # 12..14
ld([index]); adda(2); st([index])                 # 15..17
ld(0); st([left]); bra('rows_next'); ld(-22//2)

label('rows_wrap')
ld([limit]); beq('rows_exit'); st([left])         # 10..12
ld(0); st([limit]); ld([vT3]); st([page])         # 13..16
nop(); bra('rows_next'); ld(-20//2)
label('rows_exit')
nop(); ld(hi('ENTER')); st([vCpuSelect]); adda(1,Y); jmp(Y,'NEXTY'); ld(-20//2)
"""

def rows(triple):
    return ENTRY + (SETUP3 if triple else SETUP) + DISPATCH + (TRIPLE if triple else SINGLE)
