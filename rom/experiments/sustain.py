"""One tick of four 16-byte tracker records, with score decoding left to vCPU."""
SUSTAIN = """
# ABI 1 bit 5. R8 = zero-page base, R9 = pulse envelopes, R10 = kit.
# The result is a bit per expired active lane. Advance in reverse order
# so the vCPU can decode in ascending order before it processes effects.
align(0x100)
assert pc()==0xf800
label('SYS_Sustain')
base,env,kit=0xa0,0xa2,0xa4
rec,tmp,pos,threshold,mask,key=[sysArgs+i for i in range(6)]
start=pc()
ld(0); st([vAC]); st([vAC+1])
ld([base]); adda(48); st([rec])
suba(16); st([threshold]); ld('sus_lane'); st([fsmState])
ld(hi('sus_enter')); st([vCpuSelect]); adda(1,Y)
cost=15+pc()-start+2
assert cost==30
jmp(Y,'NEXT'); ld(-cost//2)

# A kit byte packs a four-bit frequency index and a four-bit gain.
# The frequency table sits inside the setup page, before the FSM.
fillers(until=32)
for i in range(16):
    ld(96+(i>>1)+(i&1)*8); bra('sus_key'); nop()
    for j in range(5): nop()
label('sus_key')
st([key]); ld(hi('sus_noise'),Y); jmp(Y,'sus_noise'); nop()
def sus_read(d):
    ld([rec]); adda(d,X); ld([X])


def sus_back(n,state='sus_step'):
    ld(state); st([fsmState]); ld(hi('sus_next'),Y)
    c=n+11
    if c%2: nop(); c+=1
    assert c<=2*maxTicks
    jmp(Y,'sus_next'); ld(-c//2)
# Unsigned decay comparison: remaining+1 < gate. Normalize signs
# before subtracting and use the high bit if signs differ.
label('sus_sustain_slow')
sus_read(13); beq('sus_keep'); st([tmp])
sus_read(2); adda(1); beq('sus_max'); st([pos])
xora([tmp]); blt('sus_diff'); ld([pos])
suba([tmp]); bge('sus_stay'); nop()
sus_back(17,'sus_dec')
label('sus_diff'); blt('sus_stay2'); nop()
sus_back(16,'sus_dec')
label('sus_stay2'); sus_back(16)
label('sus_stay'); sus_back(17)
label('sus_max'); sus_back(11)
label('sus_keep'); sus_back(5)
label('sus_dec_slow')
sus_read(11); suba(1); ble('sus_one'); nop()
st([X]); sus_back(7)
label('sus_one'); sus_back(6)

label('sus_drum_slow')
sus_read(9); adda(1); st([X])
ld([rec]); adda(10,X); ld(0,Y); ld([key]); st([Y,Xpp])
ld([tmp]); anda(15); st([X])
sus_back(13)
assert pc()<=0xf8ff,hex(pc())
fillers(until=255)
label('sus_enter')
bra(pc()+4)
align(0x100,size=0x100)
bra([fsmState])
label('sus_next')
adda([vTicks]); bge([fsmState],warn=False); st([vTicks])
adda(maxTicks); bgt(pc()&255); suba(1); ld(hi('vBlankStart'),Y)
jmp(Y,[vReturn]); ld([channel])

def sus_end(n,state='sus_step'):
    ld(state); st([fsmState])
    c=n+7
    if c%2: nop(); c+=1
    assert c<=2*maxTicks, (state,c)
    bra('sus_next'); ld(-c//2)
label('sus_lane')
ld([vAC]); adda(AC); st([vAC])
ld([rec],X); ld([X]); st([tmp])
ld([rec]); adda(1,X); ld([X]); ora([tmp])
beq('sus_idle'); ld([rec])
adda(2,X); ld([X]); suba(1); beq('sus_row'); st([X])
ld([rec]); suba([threshold]); blt('sus_pulse'); nop()
beq('sus_bass'); ld('sus_kit')
st([fsmState]); nop(); bra('sus_next'); ld(-30//2)
label('sus_bass'); ld('sus_gate'); st([fsmState]); bra('sus_next'); ld(-30//2)
label('sus_pulse'); sus_end(21,'sus_shape')
label('sus_row'); ld([vAC]); ora(1); st([vAC]); sus_end(20)
label('sus_idle'); sus_end(12)

label('sus_step')
ld([rec]); xora([base]); beq('sus_exit'); ld([rec])
suba(16); st([rec]); sus_end(6,'sus_lane')
label('sus_exit'); nop()
ld(hi('ENTER')); st([vCpuSelect]); adda(1,Y); jmp(Y,'NEXTY'); ld(-14//2)

label('sus_gate')
sus_read(12); blt('sus_hold'); suba(4)
ble('sus_quiet'); nop()
st([X]); sus_end(8)
label('sus_quiet'); ld([rec]); adda(11,X); ld(0); st([X]); sus_end(11)
label('sus_hold'); sus_end(5)

label('sus_shape')
sus_read(10); beq('sus_rest'); nop()
sus_read(8); blt('sus_fade'); nop()
sus_end(10,'sus_env')
label('sus_rest'); sus_end(5)
label('sus_fade')
sus_read(12); beq('sus_late'); suba(1)
st([X]); sus_end(16,'sus_dec')
label('sus_late'); sus_end(15,'sus_sustain')

for ptr,name in [(env,'sus_env'),(kit,'sus_kit')]:
    label(name)
    sus_read(9); adda([ptr]); st([pos])
    bmi(name+'_neg'); suba([ptr])
    bra(name+'_carry'); ora([ptr])
    label(name+'_neg'); anda([ptr]); nop()
    label(name+'_carry')
    anda(128,X); ld([X]); adda([ptr+1],Y)
    ld([pos],X); ld([Y,X]); st([tmp])
    if ptr==env:
        xora(255); beq('sus_stop'); nop()
        sus_end(18,'sus_apply')
        label('sus_stop'); sus_end(18,'sus_sustain')
    else:
        beq('sus_off'); nop()
        sus_end(17,'sus_lookup')
        label('sus_off')
        ld([rec]); adda(10,X); ld(0,Y); ld(0); st([Y,Xpp]); st([X])
        sus_end(23)

label('sus_apply')
sus_read(9); adda(1); st([X])
ld([rec]); adda(11,X); ld([tmp]); st([X])
sus_end(9)
label('sus_lookup')
ld([tmp]); anda(112); adda(32); st([pos])
ld([tmp]); blt('sus_high'); ld([pos])
bra('sus_jump'); nop()
label('sus_high'); adda(8); nop()
label('sus_jump')
st([pos]); ld(hi('sus_key'),Y); jmp(Y,[pos]); nop()
label('sus_noise')
# 13 lookup + 3 slot + 4 return. Set the state before yielding.
sus_end(20,'sus_drum')
for name in ['sus_sustain','sus_dec','sus_drum']:
    label(name)
    ld(hi(name+'_slow'),Y); jmp(Y,name+'_slow'); nop()
assert pc()<=0xfa00, hex(pc())
"""
