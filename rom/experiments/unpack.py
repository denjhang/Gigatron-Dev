"""Streaming LZ token decoder for independent, trusted RAM blocks."""
UNPACK="""
# ABI 1 bit 7. vT3 stream, vT2 destination. Both addresses are linear.
# No bank switches. vT3 ends on the zero token, as in the vCPU decoder.
align(0x100)
assert pc()==0xfc00
label('SYS_Unpack')
s,d=vT3,vT2
n,lo,high,back,retlo,rethi,byte=[sysArgs+i for i in range(7)]
ld('lz_token'); st([fsmState])
ld(hi('lz_enter')); st([vCpuSelect]); adda(1,Y)
jmp(Y,'NEXT'); ld(-22//2)
fillers(until=32)
for i in range(16):
    ld(3+i); st([n]); ld(hi('lz_next'),Y)
    nop();jmp(Y,'lz_next'); ld(-22//2)
    for _ in range(2):nop()
label('lz_short_head')
ld([s+1],Y); ld([Y,X]); adda(1); bne('lz_short_ok'); st([lo])
ld([high]); adda(1); st([high]); bra('lz_short_advance'); nop()
label('lz_short_ok')
for _ in range(5):nop()
label('lz_short_advance')
ld([s]); adda(1); bne('lz_short_inpage'); st([s])
ld([s+1]); adda(1); st([s+1]); bra('lz_short_next'); nop()
label('lz_short_inpage')
for _ in range(5):nop()
label('lz_short_next')
ld('lz_delta'); st([fsmState]); ld(hi('lz_next'),Y)
jmp(Y,'lz_next'); ld(-30//2)
fillers(until=255)
label('lz_enter')
bra(pc()+4)
align(0x100,size=0x100)
bra([fsmState])
label('lz_next')
adda([vTicks]); bge([fsmState],warn=False); st([vTicks])
adda(maxTicks); bgt(pc()&255); suba(1); ld(hi('vBlankStart'),Y)
jmp(Y,[vReturn]); ld([channel])

def lz_end(clocks,state=None):
    if state:
        ld(state); st([fsmState]); clocks+=2
    c=clocks+5
    if c%2:nop(); c+=1
    assert c<=2*maxTicks,c
    bra('lz_next'); ld(-c//2)

def lz_inc(p,name):
    # Fixed nine clocks including the delay slot and page carry.
    ld([p]); adda(1); bne(name); st([p])
    ld([p+1]); adda(1); st([p+1])
    bra(name+'Done'); nop()
    label(name)
    for _ in range(5):nop()
    label(name+'Done')

label('lz_token')
ld([s],X); ld([s+1],Y); ld([Y,X]); beq('lz_done'); st([n])
lz_inc(s,'lz_inc_tok')
ld([n]); blt('lz_near'); anda(64); bne('lz_far'); st([back])
lz_end(19,'lz_copy')
label('lz_done')
ld(hi('ENTER')); st([vCpuSelect]); adda(1,Y)
jmp(Y,'NEXTY'); ld(-10//2)

label('lz_far')
ld([n]); suba(60); st([n])
lz_end(22,'lz_long_lo')
label('lz_near')
# 17 clocks to here. The length table uses a separate slice.
lz_end(17,'lz_len')
label('lz_len')
ld('lz_short'); st([fsmState]); ld([n]); anda(7); st([high])
ld(1); st([back]); ld([n]); anda(120); adda(32)
ld(hi('SYS_Unpack'),Y); jmp(Y,AC); nop()

label('lz_short')
ld(hi('lz_short_head'),Y);jmp(Y,'lz_short_head');ld([s],X)

for key,addr,state in [('lo',lo,'lz_long_hi'),('hi',high,'lz_delta')]:
    label('lz_long_'+key)
    ld([s],X); ld([s+1],Y); ld([Y,X]); st([addr])
    lz_inc(s,'lz_inc_'+key)
    lz_end(13,state)

label('lz_delta')
ld([s]); st([retlo]); ld([s+1]); st([rethi])
ld([d]); blt('lz_hi'); suba([lo])
st([s]); bra('lz_borrow'); ora([lo])
label('lz_hi')
st([s]); nop(); anda([lo])
label('lz_borrow')
anda(128,X); ld([d+1]); suba([X]); suba([high]); st([s+1])
lz_end(15,'lz_copy')

label('lz_copy')
ld([s],X); ld([s+1],Y); ld([Y,X]); st([byte])
ld([d],X); ld([d+1],Y); ld([byte]); st([Y,X])
ld([s]); adda(1); beq('lz_src_wrap'); st([s])
ld([d]); adda(1); beq('lz_dst_wrap'); st([d])
ld([n]); suba(1); beq('lz_finished'); st([n])
lz_end(20)
label('lz_finished'); lz_end(20,'lz_resume')
label('lz_src_wrap')
ld([s+1]); adda(1); st([s+1])
lz_end(15,'lz_inc_dst')
label('lz_dst_wrap')
ld([d+1]); adda(1); st([d+1])
lz_end(19,'lz_dec')
label('lz_inc_dst')
lz_inc(d,'lz_inc_output')
lz_end(9,'lz_dec')
label('lz_dec')
ld([n]); suba(1); beq('lz_finished2'); st([n])
lz_end(4,'lz_copy')
label('lz_finished2'); lz_end(4,'lz_resume')
label('lz_resume')
ld([back]); beq('lz_literal'); ld([retlo])
st([s]); ld([rethi]); st([s+1]); lz_end(6,'lz_token')
label('lz_literal'); lz_end(3,'lz_token')
assert pc()<=0xfe00,hex(pc())
"""
