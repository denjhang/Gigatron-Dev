"""A four-voice tracker output operation. All music tables stay in the GT1."""
TONES="""
# ABI 1 bit 3. SYS_Tones(64). R8 = cache:tracks (ZP), R9 points to
# two 16-byte overlay records at pitch offset +10. R10/R11 = aligned
# key tables, R12/R13 = 16-byte pulse/general gain tables. A duty
# transition returns zero for the caller to apply the waveform first.
align(0x100)
assert pc()==0xf400
label('SYS_Tones')
start=pc()
tracks,cache,fx,keys,alt,pulse,gain=0xa0,0xa1,0xa2,0xa4,0xa6,0xa8,0xaa
pitch,level,voice,slot,keylo,keyhi,dac=[sysArgs+i for i in range(7)]
temp=vT2
# Preflight the second pulse.
ld([tracks]); adda(23,X); ld([X]); anda(192); st([temp])
ld([cache]); adda(9,X); ld([X]); xora([temp])
bne('tones_reject1'); ld([fx],X)
reject1=15+pc()-start
ld([fx+1],Y); ld([Y,X]); beq('tones_music'); st([pitch])
ld([fx]); adda(1,X); ld([Y,X]); ora(16); st([level])
for _ in range(5): nop()
bra('tones_duty'); anda(192)
label('tones_music')
ld([tracks]); adda(10,X); ld([X]); st([pitch])
ld([tracks]); adda(11,X); ld([X]); st([level])
ld([tracks]); adda(7,X); ld([X]); anda(192)
label('tones_duty')
st([temp]); ld([cache]); adda(8,X); ld([X]); xora([temp])
bne('tones_reject2'); ld([cache])
# Both paths consume twelve clocks after the slot test.
reject2=15+pc()-start-12
st([slot]); ld(1); st([voice]); st([vAC]); ld(0); st([vAC+1])
ld('tones_save'); st([fsmState]); ld(hi('tones_enter')); st([vCpuSelect]); adda(1,Y)
cycles=15+pc()-start-12+2
if cycles%2: nop(); cycles+=1
assert cycles<=64
jmp(Y,'NEXT'); ld(-cycles//2)
for i,cost in enumerate([reject1,reject2],1):
    label('tones_reject'+str(i))
    if cost%2: nop(); cost+=1
    ld(0); st([vAC]); st([vAC+1])
    ld(hi('REENTER'),Y); jmp(Y,'REENTER'); ld(-(cost+8)//2)
fillers(until=255)
label('tones_enter')
bra(pc()+4)
align(0x100,size=0x100)
bra([fsmState])
label('tones_next')
adda([vTicks]); bge([fsmState],warn=False); st([vTicks])
adda(maxTicks); bgt(pc()&255); suba(1); ld(hi('vBlankStart'),Y)
jmp(Y,[vReturn]); ld([channel])

def tones_finish(cost):
    if cost%2: nop(); cost+=1
    assert cost+2<=2*maxTicks
    bra('tones_next'); ld(-(cost+2)//2)

label('tones_save')
ld([slot],X); ld([pitch]); st([X])
ld([slot]); adda(1,X); ld([level]); st([X])
ld([slot]); adda(2); st([slot])
ld([voice]); suba(1); bne('tones_regular'); ld('tones_normal')
ld([level]); anda(16); beq('tones_altcheck'); ld('tones_normal')
ld('tones_alt'); st([fsmState])
tones_finish(3+20)
label('tones_altcheck')
st([fsmState]); tones_finish(3+19)
label('tones_regular')
st([fsmState]); tones_finish(3+15)

# Reuse the carry calculation of vCPU ADDW. T2 holds the low offset.
for table,tag in [(keys,'tones_normal'),(alt,'tones_alt')]:
    label(tag)
    ld([pitch]); adda(AC); st([temp]); adda([table]); st([temp+1])
    bmi(tag+'_neg'); suba([table])
    bra(tag+'_carry'); ora([table])
    label(tag+'_neg'); anda([table]); nop()
    label(tag+'_carry')
    anda(128,X); ld([X]); adda([table+1]); st([temp])
    ld([pitch]); anda(128,X); ld([X]); adda([temp],Y)
    ld([temp+1],X); ld([Y,X]); st([Y,Xpp]); st([keylo]); ld([Y,X]); st([keyhi])
    ld('tones_volume'); st([fsmState])
    tones_finish(3+25)

label('tones_volume')
ld([voice]); suba(1); bne('tones_other'); ld([keylo])
ora([keyhi]); beq('tones_silent'); ld([level])
bra('tones_nonzero'); nop()
label('tones_silent'); ld(0); st([level])
label('tones_nonzero')
anda(16); bne('tones_fxgain'); ld('tones_pulse')
st([fsmState]); tones_finish(3+13)
label('tones_fxgain')
ld('tones_gain'); st([fsmState]); tones_finish(3+14)
label('tones_other')
ld([voice]); suba(2); beq('tones_second'); ld('tones_pulse')
ld('tones_gain'); st([fsmState]); tones_finish(3+10)
label('tones_second')
st([fsmState]); tones_finish(3+9)

for table,tag in [(pulse,'tones_pulse'),(gain,'tones_gain')]:
    label(tag)
    ld([table+1],Y); ld([level]); anda(15); adda([table],X); ld([Y,X]); st([dac])
    ld([voice],Y); ld([keylo]); st([Y,keyL]); ld([keyhi]); st([Y,keyH])
    ld([dac]); st([Y,wavA])
    ld('tones_step'); st([fsmState]); tones_finish(3+15)

label('tones_step')
ld([voice]); suba(4); beq('tones_exit'); adda(5)
st([voice]); suba(4); beq('tones_noise'); ld([voice])
suba(1); adda(AC); adda(AC); adda(AC); adda(AC); adda([tracks]); adda(10); st([temp])
label('tones_record')
ld([temp],X); ld([X]); st([pitch])
ld([temp]); adda(1,X); ld([X]); st([level])
ld('tones_save'); st([fsmState]); tones_finish(3+25)
label('tones_exit')
nop(); ld(hi('ENTER')); st([vCpuSelect]); adda(1,Y); jmp(Y,'NEXTY'); ld(-14//2)
label('tones_noise')
ld([fx+1],Y); ld([fx]); adda(16,X); ld([Y,X]); beq('tones_kit'); st([pitch])
ld([fx]); adda(17,X); ld([Y,X]); st([level])
ld('tones_save'); st([fsmState]); tones_finish(3+20)
label('tones_kit')
ld([tracks]); adda(58,X); ld([X]); st([pitch])
ld([tracks]); adda(59,X); ld([X]); st([level])
ld('tones_save'); st([fsmState]); tones_finish(3+24)
"""
