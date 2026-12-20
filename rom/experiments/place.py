"""Map a bottom-centred sprite to a rotating, page-pitched viewport."""
PLACE = """
# ABI 1, second capability byte bit 0. R9=x,bottom, R11=left,top,
# R12=columns,rows, R15=width,height. vAC.lo is the vertical phase.
# Inputs are clipped anchor positions, dimensions in 1..128, width
# at most 63, and phase < rows. The destination row in vAC wraps once.
align(0x100)
while pc()<0xed00:nop()
assert pc()==0xed00
label('SYS_Place')
x,y,left,top,cols,rows,w,h=0xa2,0xa3,0xa6,0xa7,0xa8,0xa9,0xae,0xaf
tmp=sysArgs
ld([w]); anda(63); adda(AC); ora(128); bra(AC); nop()
# Two instructions in the local half-width table, then back here.
label('place_anchor')
st([tmp]); ld([x]); suba([tmp])
blt('place_left'); nop(); bra('place_right'); nop()
label('place_left'); ld(0); nop()
label('place_right')
st([tmp]); adda([w]); suba([cols])
bgt('place_clip'); nop(); bra('place_x'); ld([tmp])
label('place_clip'); ld([cols]); suba([w])
label('place_x')
adda([left]); st([tmp])
ld([y]); suba([h])
blt('place_top'); nop(); bra('place_ring'); nop()
label('place_top'); ld(0); nop()
label('place_ring')
adda([vAC]); suba([rows])
bge('place_wrap'); nop(); bra('place_y'); adda([rows])
label('place_wrap'); nop(); nop()
label('place_y')
adda([top]); st([vAC+1]); ld([tmp]); st([vAC])
# 8 + 7 + 7 + 2 + 6 + 6 + 4 = 40 clocks, plus SYS and return.
ld(hi('REENTER'),Y); jmp(Y,'REENTER'); ld(-60//2)
fillers(until=128)
for i in range(64):
    bra('place_anchor'); ld(i//2)
assert pc()==0xee00
"""
