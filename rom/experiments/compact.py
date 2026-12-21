"""Extra BLIT paths. Keep Place and the stock ABI unchanged."""

def dispatch(text):
    first=text.index("for n,cycles in [('wide_overlap'")
    last=text.index("for span in ((12,8)",first)
    return text[:first]+DISPATCH+text[last:]


DISPATCH = """
def original_blit(n):
    ld('blit#3a'); st([fsmState]); ld(hi('FSM23_ENTER')); st([vCpuSelect])
    adda(1,Y); nop(); jmp(Y,'NEXT'); ld(-(n+9)//2)

# Equal row starts are safe when the two rectangles are half a page
# apart. The existing 8..15 loops require no changes.
label('wide_overlap')                                    # 13
ld([vT2+1]); xora([vT3+1]); bne('wide_stock17'); ld([vT2])
xora([vT3]); xora(128); bne('wide_stock21'); nop()
ld('wide_mirror'); st([fsmState]); bra('column_next'); ld(-26//2)
label('wide_stock17')
for _ in range(4):nop()
label('wide_stock21'); original_blit(21)
label('wide_mirror')
for _ in range(9):nop()
bra('wide_ok'); nop()

label('wide_miss')                                       # 7
ld([vAC]); suba(3); anda(248); beq('compact_small'); ld([vAC])
xora(16); bne('compact_stock'); nop()
label('compact_accept')                                 # 15
ld('compact_check'); st([fsmState]); bra('column_next'); ld(-20//2)
label('compact_small'); nop(); bra('compact_accept'); nop()
label('compact_stock'); original_blit(15)

# Test the same signed page delta as stock. An overlapping transfer
# towards higher rows still needs the original reverse traversal.
label('compact_check')
ld([vT2+1]); suba([vT3+1]); blt('compact_early'); suba([vAC+1])
bge('compact_safe8'); nop()
ld([vT2+1]); xora([vT3+1]); bne('compact_reject'); ld([vT2])
xora([vT3]); xora(128); bne('compact_reject16'); nop()
label('compact_safe16')
ld('compact_setup'); st([fsmState]); ld(hi('compact_enter')); st([vCpuSelect])
adda(1,Y); nop(); nop(); jmp(Y,'NEXT'); ld(-26//2)
label('compact_early'); nop(); nop()
label('compact_safe8')
for _ in range(6):nop()
bra('compact_safe16'); nop()
label('compact_reject')
for _ in range(4):nop()
label('compact_reject16'); nop(); original_blit(17)
assert pc()<=0xeaff,hex(pc())
"""

COMPACT = """
assert pc()==0xee00
label('compact_restore')
for p in (vT2+1,vT3+1):ld([p]); suba([vAC+1]); adda(1); st([p])
ld(hi('ENTER')); st([vCpuSelect]); adda(1,Y); jmp(Y,'NEXTY'); ld(-24//2)
fillers(until=255)
label('compact_enter')
bra(pc()+4)
align(0x100,size=0x100)
bra([fsmState])
label('compact_next')
adda([vTicks]); bge([fsmState],warn=False); st([vTicks])
adda(maxTicks); bgt(pc()&255); suba(1); ld(hi('vBlankStart'),Y)
jmp(Y,[vReturn]); ld([channel])

label('compact_setup')
ld([vAC+1]); st([sysArgs+6])
for reg,save in [(vT3,sysArgs),(vT2,sysArgs+3)]:
    ld([reg])
    for i in range(3):adda(4); st([save+i])
label('compact_select')
ld([vAC]); anda(7); adda(AC); adda('compact_table'); bra(AC); nop()
label('compact_table')
for n in (16,0,0,3,4,5,6,7):
    bra('compact_start'); ld('compact_'+str(n or 4))
label('compact_start')
st([fsmState]); bra('compact_next'); ld(-30//2)

# Partial groups first. Three and four have no trailing group. Sixteen
# uses four full groups. Every state is interruptible at a scan boundary.
for n in (3,4,5,6,7,8,12,16):
    label('compact_'+str(n))
    start=pc()
    group=(n-1)//4
    width=n-4*group
    ld([sysArgs+group-1 if group else vT3],X); ld([vT3+1],Y)
    for i in range(width):
        ld([Y,X])
        if i+1<width:st([Y,Xpp])
        st([vLAC+i])
    ld([sysArgs+group+2 if group else vT2],X); ld([vT2+1],Y)
    for i in range(width):ld([vLAC+i]); st([Y,Xpp])
    ld('compact_'+str(group*4) if group else 'compact_step'); st([fsmState])
    if (pc()-start+5)%2:nop()
    cost=pc()-start+5
    assert cost<=2*maxTicks
    bra('compact_next'); ld(-cost//2)

label('compact_step')
ld([sysArgs+6]); suba(1); beq('compact_end'); st([sysArgs+6])
for p in (vT2+1,vT3+1):ld([p]); adda(1); st([p])
for _ in range(4):nop()
bra('compact_select'); nop()
label('compact_end')
ld(hi('compact_restore'),Y); jmp(Y,'compact_restore'); nop()
assert pc()<=0xf000,hex(pc())
"""
