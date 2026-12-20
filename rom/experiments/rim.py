"""Opt-in vCPU7 helper for the exposed edge of an isolated sprite patch."""

# The first four bytes identify ABI 1. Bit 0 enables SYS_Rim at $F000.
# The marker occupies unused padding in an existing LUP page. Probing a
# non-table extension page on an older ROM would execute unknown code.
STAMP = """
assert 0x0900 <= pc() <= 0x09f0
fillers(until=0xf0)
for value in b'GTR\\x01\\x01': ld(value)
"""

RIM = """
# Native word $F000. Read-only R8,R9,R10,R11,R14 follow compose's ABI.
# vAC returns height:width. Zero means that no screen read is needed.
assert pc() <= 0xf000
align(0x100)
while pc()<0xf000: nop()
assert pc()==0xf000
label('SYS_Rim')
for src,dst in [(0xa0,vT2),(0xa2,vT3),(0xa4,vAC)]:
    ld([src]); st([dst]); ld([src+1]); st([dst+1])  # 15..26
tmp=sysArgs+4
ld([0xa4]); suba([0xac]); beq('rim_rows'); st([tmp]) # 27..30
ld([0xa5]); suba([0xad]); bne('rim_full'); nop()    # 31..34
ld([0xa6]); suba([0xa0]); beq('rim_right'); suba([tmp])
bne('rim_both'); nop()                               # 39..40
ld([tmp]); st([vAC]); bra('rim_pad45'); nop()        # 41..44
label('rim_rows')
ld([0xa5]); suba([0xad]); beq('rim_none'); st([tmp]) # 31..34
ld([0xa7]); suba([0xa1]); beq('rim_bottom'); suba([tmp])
bne('rim_both'); nop()                               # 39..40
ld([tmp]); st([vAC+1]); bra('rim_pad45'); nop()      # 41..44
for side,i in [('rim_right',0),('rim_bottom',1)]:
    label(side)
    for dest in (vT2+i,vT3+i):
        ld([dest]); adda([0xac+i]); st([dest])       # 39..44
    ld([tmp]); st([vAC+i]); bra('rim_return'); nop() # 45..48
label('rim_none')
ld(0); st([vAC]); st([vAC+1]); nop(); bra('rim_both'); nop() # 35..40
label('rim_full')
for _ in range(6): nop()                             # 35..40
label('rim_both')
for _ in range(4): nop()                             # 41..44
label('rim_pad45')
for _ in range(4): nop()                             # 45..48
label('rim_return')
ld(hi('REENTER'),Y); jmp(Y,'REENTER'); ld(-54//2)   # 49..51 + REENTER
assert pc()<=0xf100
"""

def extend(source,scroll=False,rows3=False):
    from pathlib import Path
    import runpy
    anchor="trampoline()\n\n#-----------------------------------------------------------------------\n#\n#  $0a00 ROM page 10"
    assert source.count(anchor)==1
    stamp=STAMP
    extra=RIM
    if scroll:
        stamp=stamp.replace(r'\x01\x01',r'\x01\x03')
        extra+=runpy.run_path(str(Path(__file__).with_name('rows.py')))['rows'](rows3)
    return source.replace(anchor,stamp+anchor).replace('\nend()\n',extra+'\nend()\n')
