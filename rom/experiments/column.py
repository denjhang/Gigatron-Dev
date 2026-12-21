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
app_end=pc()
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
ld([vAC]); suba(8 if mid else 12); anda(248 if mid else 252); bne('wide_miss'); nop() # 3..7
ld([vT2+1]); suba([vT3+1]); blt('wide_negative'); suba([vAC+1]) # 8..11
blt('wide_overlap'); nop()                              # 12..13
label('wide_ok')
ld([vAC+1]); st([sysArgs+6])                            # 14..15
ld('wide_setup'); st([fsmState])
if mid:
    # Both four-byte loops have the same setup offset in their pages.
    ld([vAC]); anda(4); bne('use_wide'); ld(hi('wide_enter'))
    ld(hi('mid_enter')); bra('use_mid'); nop()
    label('use_wide'); nop(); nop(); nop()
    label('use_mid')
else:
    ld(hi('wide_enter'))
st([vCpuSelect]); adda(1,Y); nop(); jmp(Y,'NEXT'); ld(-30//2 if mid else -24//2)
label('wide_negative')
bra('wide_ok'); nop()
for n,cycles in [('wide_overlap',22),('wide_miss',16)]:
    label(n)
    ld('blit#3a'); st([fsmState]); ld(hi('FSM23_ENTER')); st([vCpuSelect])
    adda(1,Y); nop(); jmp(Y,'NEXT'); ld(-cycles//2)

for span in ((12,8) if mid else (12,)):
    def tag(name):
        if span==12: return name
        return 'mid_'+name.removeprefix('wide_')
    fillers(until=255)
    label(tag('wide_enter'))
    bra(pc()+4)
    align(0x100,size=0x100)
    bra([fsmState])
    label(tag('wide_next'))
    adda([vTicks]); bge([fsmState],warn=False); st([vTicks])
    adda(maxTicks); bgt(pc()&255); suba(1); ld(hi('vBlankStart'),Y)
    jmp(Y,[vReturn]); ld([channel])

    # Four equally spaced targets. At width 12 use three four-byte
    # groups. Otherwise first handle exactly 1..3 trailing pixels.
    def choose_row():
        ld([vAC]); suba(span)
        for i in range(5): adda(AC)
        adda(tag('quad0')); st([fsmState])

    label(tag('wide_setup'))
    assert (pc()&255)==10
    for reg,save in [(vT3,sysArgs+2),(vT2,sysArgs+4)]:
        ld([reg]); adda(4); st([save]); adda(4); st([save+1])
    choose_row()
    bra(tag('wide_next')); ld(-24//2)

    def group(labelname,width,sx,dx,extra,nextname):
        label(labelname)
        start=pc()
        for x,y,read in [(sx,vT3+1,True),(dx,vT2+1,False)]:
            if extra: ld([x]); adda(span,X)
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
        bra(tag('wide_next')); ld(-cycles//2)

    origin=pc()
    group(tag('quad0'),4,vT3,vT2,False,tag('quad1'))
    for w in range(1,4):
        fillers(until=(origin&255)+32*w)
        assert pc()==origin+32*w
        group(tag('suffix')+str(w),w,vT3,vT2,True,tag('quad0'))
    group(tag('quad1'),4,sysArgs+2,sysArgs+4,False,tag('quad2') if span==12 else tag('wide_step'))
    if span==12: group(tag('quad2'),4,sysArgs+3,sysArgs+5,False,tag('wide_step'))
    label(tag('wide_step'))
    ld([sysArgs+6]); suba(1); beq(tag('wide_exit')); st([sysArgs+6])  # 3..6
    for p in [vT2+1,vT3+1]:
        ld([p]); adda(1); st([p])
    choose_row()
    bra(tag('wide_next')); ld(-24//2)
    label(tag('wide_exit'))
    for p in [vT2+1,vT3+1]:
        ld([p]); suba([vAC+1]); adda(1); st([p])
    nop(); ld(hi('ENTER')); st([vCpuSelect]); adda(1,Y); jmp(Y,'NEXTY'); ld(-22//2)
    assert (pc()&255)<255
assert pc()<=app_end+(0x400 if mid else 0x300)
"""

def add_blit(original,variant):
    marker='\nend()\n'
    assert original.count(marker)==1
    native=NATIVE
    if variant in ('wide','mid'):
        native=native.replace("ld('blit#3a')", "ld('wide_check')").replace("hi('FSM23_ENTER')","hi('column_enter')")
        native+=f"mid={variant=='mid'}\n"+WIDE
    text=original.replace("'blit#17'","'column_dispatch'",2)
    return text.replace(marker,'\n'+native+marker)

def overlay(stock,rom,origin,variant):
    # Preserve every application and the filler outside the native pages.
    assert len(rom)==len(stock)==131072
    assert rom[:0x1748*2]==stock[:0x1748*2]
    assert rom[0x174a*2:origin*2]==stock[0x174a*2:origin*2]
    end=origin+{'mid':0x400,'wide':0x300,'column':0x200}[variant]
    return rom[:origin*2]+stock[origin*2:(origin+255)*2]+rom[(origin+255)*2:end*2]+stock[end*2:]

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--source',type=Path,default=ROOT/'.local/rom/source')
    variants=parser.add_mutually_exclusive_group()
    variants.add_argument('--wide',action='store_true')
    variants.add_argument('--mid',action='store_true',help='Also unroll widths 8 through 11')
    variants.add_argument('--rim',action='store_true',help='Enable mid plus the optional SYS_Rim ABI')
    variants.add_argument('--scroll',action='store_true',help='Enable SYS_Rim and SYS_MapRows')
    variants.add_argument('--rows3',action='store_true',help='Use three-row MapRows slices in the scroll image')
    variants.add_argument('--window',action='store_true',help='Add the opt-in centered Mode 2 viewport')
    variants.add_argument('--tones',action='store_true',help='Add the four-voice tracker register operation')
    variants.add_argument('--tiles',action='store_true',help='Add native 16x16 tile strip streaming')
    variants.add_argument('--sustain',action='store_true',help='Add tracker envelope and decay processing')
    variants.add_argument('--runs',action='store_true',help='Add transparent sprite span writes')
    variants.add_argument('--unpack',action='store_true',help='Add the linear LZ block decoder')
    variants.add_argument('--pairs',action='store_true',help='Unpack with paired SYS_Runs transfers')
    variants.add_argument('--place',action='store_true',help='Pairs with native sprite placement')
    variants.add_argument('--compact',action='store_true',help='Place with extra BLIT widths and half-page copies')
    args=parser.parse_args()
    if args.compact:args.place=True
    if args.place:args.pairs=True
    if args.pairs:args.unpack=True
    if args.unpack:args.runs=True
    if args.runs: args.sustain=True
    if args.sustain: args.tiles=True
    if args.tiles: args.tones=True
    if args.tones: args.window=True
    if args.window: args.rows3=True
    if args.rows3: args.scroll=True
    if args.scroll: args.rim=True
    if args.rim: args.mid=True
    variant='mid' if args.mid else 'wide' if args.wide else 'column'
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
        text=add_blit(original,variant)
        if args.place:
            code=runpy.run_path(str(Path(__file__).with_name('place.py')))['PLACE']
            if args.compact:
                mod=runpy.run_path(str(Path(__file__).with_name('compact.py')))
                text=mod['dispatch'](text)
                code+=mod['COMPACT']
            text=text.replace('\nend()\n',code+'\nend()\n')
        if args.rim:
            text=runpy.run_path(str(Path(__file__).with_name('rim.py')))['extend'](text,args.scroll,args.rows3)
        if args.window:
            text=runpy.run_path(str(Path(__file__).with_name('window.py')))['extend'](text)
        if args.tones:
            tones=runpy.run_path(str(Path(__file__).with_name('tones.py')))['TONES']
            text=text.replace(r'GTR\x01\x07',r'GTR\x01\x0f').replace('\nend()\n',tones+'\nend()\n')
        if args.tiles:
            tiles=runpy.run_path(str(Path(__file__).with_name('tiles.py')))['TILES']
            text=text.replace(r'GTR\x01\x0f',r'GTR\x01\x1f').replace('\nend()\n',tiles+'\nend()\n')
        if args.sustain:
            sustain=runpy.run_path(str(Path(__file__).with_name('sustain.py')))['SUSTAIN']
            text=text.replace(r'GTR\x01\x1f',r'GTR\x01\x3f').replace('\nend()\n',sustain+'\nend()\n')
        if args.runs:
            runs=runpy.run_path(str(Path(__file__).with_name('runs.py')))['PAIRS' if args.pairs else 'RUNS']
            text=text.replace(r'GTR\x01\x3f',r'GTR\x01\x7f').replace('\nend()\n',runs+'\nend()\n')
        if args.unpack:
            code=runpy.run_path(str(Path(__file__).with_name('unpack.py')))['UNPACK']
            text=text.replace(r'GTR\x01\x7f',r'GTR\x01\xff').replace('\nend()\n',code+'\nend()\n')
        if args.place:
            text=text.replace(r'GTR\x01\xff',r'GTR\x01\xff\xa6\x01')
        src.write_text(text,encoding='utf8')
        assembled=assemble()
        if args.rim:
            # Constrain additional differences to the marker and the SYS page.
            stamped=bytearray(stock)
            assert stamped[0x09f0*2:0x09f5*2]==bytes([2,0])*5
            stamped[0x09f0*2:0x09f5*2]=assembled[0x09f0*2:0x09f5*2]
            if args.place:
                assert stamped[0x09f5*2:0x09f7*2]==bytes([2,0])*2
                stamped[0x09f5*2:0x09f7*2]=assembled[0x09f5*2:0x09f7*2]
                stamped[0xed00*2:0xee00*2]=assembled[0xed00*2:0xee00*2]
                if args.compact:
                    stamped[0xee00*2:0xf000*2]=assembled[0xee00*2:0xf000*2]
            limit=0xf300 if args.scroll else 0xf100
            if args.window:
                assert stamped[0x2fb*2:0x2fe*2]==bytes([2,0])*3
                stamped[0x1ce*2:0x1e3*2]=assembled[0x1ce*2:0x1e3*2]
                stamped[0x2fb*2:0x2fe*2]=assembled[0x2fb*2:0x2fe*2]
                limit=0xf600 if args.tones else 0xf400
                if args.tiles: limit=0xf800
                if args.sustain: limit=0xfa00
                if args.runs: limit=0xfc00
                if args.unpack: limit=0xfe00
            stamped[0xf000*2:limit*2]=assembled[0xf000*2:limit*2]
            stock=bytes(stamped)
        rom=overlay(stock,assembled,0xe900,variant)
        if args.rim: variant='rim'
        if args.scroll: variant='scroll'
        if args.rows3: variant='rows3'
        if args.window: variant='window'
        if args.tones: variant='tones'
        if args.tiles: variant='tiles'
        if args.sustain: variant='sustain'
        if args.runs: variant='runs'
        if args.unpack:variant='unpack'
        if args.pairs:variant='pairs'
        if args.place:variant='place'
        if args.compact:variant='compact'
        target=OUT/(variant+'.rom')
        target.write_bytes(rom)
        (OUT/(variant+'.lst')).write_bytes((work/(name+'.lst')).read_bytes())
        print(target.name,sha256(rom).hexdigest())

if __name__=='__main__':main()
