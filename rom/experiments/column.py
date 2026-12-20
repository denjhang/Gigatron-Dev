"""Build a private experimental 128k7s8 image. Never replace the stock ROM."""
import argparse
from hashlib import sha256
from pathlib import Path
import runpy
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[2]
base = runpy.run_path(str(ROOT / 'rom/rebuild.py'))
OUT = ROOT / 'build/rom-lab'

# Insert after the last application. The same scan scheduler and
# maxTicks apply to every state. Branch delay slots count as cycles.
NATIVE = """
align(0x100)
assert pc() == 0xe900
fillers(until=255)
label('column_enter')
bra(pc()+4)
align(0x100,size=0x100)
bra([fsmState])
label('column_next')
adda([vTicks])
bge([fsmState],warn=False)
st([vTicks])
adda(maxTicks)
bgt(pc()&255)
suba(1)
ld(hi('vBlankStart'),Y)
jmp(Y,[vReturn])
ld([channel])

# The caller has consumed 17 clocks, including the FILL delay slot.
label('column_dispatch')
ld([vAC]); suba(1); anda(254); bne('column_stock'); ld('column_setup')
st([fsmState]); ld(hi('column_enter')); st([vCpuSelect])
adda(1,Y); jmp(Y,'NEXT'); ld(-28//2)
label('column_stock')
ld('blit#3a'); st([fsmState]); ld(hi('FSM23_ENTER')); st([vCpuSelect])
adda(1,Y); nop(); jmp(Y,'NEXT'); ld(-30//2)

# Keep Y separate so the original vT2 and vT3 survive as on stock.
sy,dy,step,rows,temp = [sysArgs+i for i in range(2,7)]
label('column_setup')
ld([vAC+1]); st([rows])                         # 3..4
ld([vT2+1]); suba([vT3+1]); bgt('column_down'); ld(1)
st([step]); nop(); bra('column_origin'); ld(0)  # 9..12
label('column_down')
ld(255); st([step]); ld([vAC+1]); suba(1)      # 9..12
label('column_origin')
st([temp]); adda([vT3+1]); st([sy])             # 13..15
ld([temp]); adda([vT2+1]); st([dy])             # 16..18
ld([vAC]); suba(1); beq('column_one'); ld('row_one')
ld('row_two'); st([fsmState]); nop(); bra('column_next'); ld(-28//2)
label('column_one')
st([fsmState]); nop(); nop(); bra('column_next'); ld(-28//2)

for w,tag in ((1,'row_one'),(2,'row_two')):
    label(tag)
    start = pc()
    ld([vT3],X); ld([sy],Y); ld([Y,X])
    if w==2:
        st([Y,Xpp]); st([vLAC]); ld([Y,X]); st([vLAC+1])
    ld([vT2],X); ld([dy],Y)
    if w==2:
        ld([vLAC]); st([Y,Xpp]); ld([vLAC+1])
    st([Y,X])
    ld([rows]); suba(1); beq(tag+'_done'); st([rows])
    used=3+pc()-start
    ld([sy]); adda([step]); st([sy])
    ld([dy]); adda([step]); st([dy])
    if (pc()-start+3)%2: nop()
    cycles=pc()-start+3+2
    assert cycles<=2*maxTicks
    bra('column_next'); ld(-cycles//2)
    label(tag+'_done')
    # NEXTY consumes one more cycle than NEXT.
    if (used+6)%2: nop(); used+=1
    ld(hi('ENTER')); st([vCpuSelect]); adda(1,Y); jmp(Y,'NEXTY'); ld(-(used+6)//2)
    assert used+6<=2*maxTicks
"""

WIDE = """
# The first page has room for the class and overlap checks.
label('wide_check')
ld([vAC]); suba(12); anda(252); bne('wide_miss'); nop() # 3..7
ld([vT2+1]); suba([vT3+1]); blt('wide_negative'); suba([vAC+1]) # 8..11
blt('wide_overlap'); nop()                              # 12..13
label('wide_ok')
ld([vAC+1]); st([sysArgs+6])                            # 14..15
ld('wide_setup'); st([fsmState]); ld(hi('wide_enter')); st([vCpuSelect])
adda(1,Y); nop(); jmp(Y,'NEXT'); ld(-24//2)
label('wide_negative')
bra('wide_ok'); nop()
for n,cycles in [('wide_overlap',22),('wide_miss',16)]:
    label(n)
    ld('blit#3a'); st([fsmState]); ld(hi('FSM23_ENTER')); st([vCpuSelect])
    adda(1,Y); nop(); jmp(Y,'NEXT'); ld(-cycles//2)

fillers(until=255)
label('wide_enter')
bra(pc()+4)
align(0x100,size=0x100)
bra([fsmState])
label('wide_next')
adda([vTicks]); bge([fsmState],warn=False); st([vTicks])
adda(maxTicks); bgt(pc()&255); suba(1); ld(hi('vBlankStart'),Y)
jmp(Y,[vReturn]); ld([channel])

# Four equally spaced targets. At width 12 use three four-byte
# groups. Otherwise first handle exactly 1..3 trailing pixels.
def choose_row():
    ld([vAC]); suba(12)
    for i in range(5): adda(AC)
    adda('quad0'); st([fsmState])

label('wide_setup')
for reg,save in [(vT3,sysArgs+2),(vT2,sysArgs+4)]:
    ld([reg]); adda(4); st([save]); adda(4); st([save+1])
choose_row()
bra('wide_next'); ld(-24//2)

def group(labelname,width,sx,dx,extra,nextname):
    label(labelname)
    start=pc()
    for x,y,read in [(sx,vT3+1,True),(dx,vT2+1,False)]:
        if extra: ld([x]); adda(12,X)
        else: ld([x],X)
        ld([y],Y)
        for i in range(width):
            if read:
                ld([Y,X])
                if i+1<width: st([Y,Xpp])
                st([vLAC+i])
            else:
                ld([vLAC+i]); st([Y,Xpp])
    ld(nextname); st([fsmState])
    if (pc()-start+3)%2: nop()
    cycles=pc()-start+5
    assert cycles<=2*maxTicks
    bra('wide_next'); ld(-cycles//2)

origin=pc()
group('quad0',4,vT3,vT2,False,'quad1')
for w in range(1,4):
    fillers(until=(origin&255)+32*w)
    assert pc()==origin+32*w
    group('suffix'+str(w),w,vT3,vT2,True,'quad0')
group('quad1',4,sysArgs+2,sysArgs+4,False,'quad2')
group('quad2',4,sysArgs+3,sysArgs+5,False,'wide_step')
label('wide_step')
ld([sysArgs+6]); suba(1); beq('wide_exit'); st([sysArgs+6])  # 3..6
for p in [vT2+1,vT3+1]:
    ld([p]); adda(1); st([p])
choose_row()
bra('wide_next'); ld(-24//2)
label('wide_exit')
for p in [vT2+1,vT3+1]:
    ld([p]); suba([vAC+1]); adda(1); st([p])
nop(); ld(hi('ENTER')); st([vCpuSelect]); adda(1,Y); jmp(Y,'NEXTY'); ld(-22//2)
assert pc()<=0xec00
"""

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--source',type=Path,default=ROOT/'.local/rom/source')
    parser.add_argument('--wide',action='store_true')
    args=parser.parse_args()
    variant='wide' if args.wide else 'column'
    native=NATIVE
    if args.wide:
        native=native.replace("ld('blit#3a')", "ld('wide_check')").replace("hi('FSM23_ENTER')","hi('column_enter')")+WIDE
    OUT.mkdir(parents=True,exist_ok=True)
    name='128k7s8'
    display,bits,expected=base['IMAGES'][name]
    with tempfile.TemporaryDirectory(dir=OUT) as temp:
        work=Path(temp)
        base['stage'](args.source,work)
        src=work/'Core/dev.asm.py'
        original=src.read_text('utf8')
        command=[sys.executable,'-I','-B','-X','utf8','-c',base['DRIVER'],
                 f'-DROMNAME="{name}.rom"', f'-DDISPLAYNAME="{display}"',
                 '-DWITH_128K_BOARD=1',f'-DWITH_AUDIO_BITS={bits}',*base['APPS']]
        def assemble():
            result=subprocess.run(command,cwd=work,stdout=subprocess.PIPE)
            if result.returncode:
                sys.stdout.buffer.write(result.stdout[-1500:])
                raise SystemExit('Assembly failed')
            return (work/(name+'.rom')).read_bytes()
        stock=assemble()
        assert sha256(stock).hexdigest()==expected
        marker='\nend()\n'
        assert original.count(marker)==1
        text=original.replace("'blit#17'","'column_dispatch'",2)
        src.write_text(text.replace(marker,'\n' + native + marker),encoding='utf8')
        rom=assemble()
        assert rom[:0x1748*2]==stock[:0x1748*2]
        assert rom[0x174a*2:0xe900*2]==stock[0x174a*2:0xe900*2]
        # Preserve the ROM filler pattern outside our two managed ranges.
        end=0xec00 if args.wide else 0xeb00
        rom=rom[:0xe900*2]+stock[0xe900*2:0xe9ff*2]+rom[0xe9ff*2:end*2]+stock[end*2:]
        assert len(rom)==len(stock)==131072
        target=OUT/(variant+'.rom')
        target.write_bytes(rom)
        (OUT/(variant+'.lst')).write_bytes((work/(name+'.lst')).read_bytes())
        print(target.name,sha256(rom).hexdigest())

if __name__=='__main__':main()
