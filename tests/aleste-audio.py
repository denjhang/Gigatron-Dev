"""Compare SMS port writes, decompiled voices and actual vCPU oscillator settings."""
from pathlib import Path
import json,sys,subprocess
root=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(root/'games/aleste-1'))
from sms import cartridge,Driver
from score import tracks
from music import SONGS,FX,ALL_SONGS,ALL_FX,gtkey,noise,volume

rom=cartridge()
if '--live' in sys.argv:
    # Follow actual PSG port writes for shot $0D up to the oscillator limit.
    rows=Driver(rom).frames(0x0d,25)
    sweep=[]
    for row in rows:
        p,g=row[1]
        if not g or not gtkey(p):break
        sweep.append((gtkey(p),volume(g)))
    assert len(sweep)==5
    cmd=['node',str(root/'tests/aleste-audio.mjs'),sys.argv[1] if not sys.argv[1].startswith('--') else '','{}','--live']
    trace=json.loads(subprocess.check_output(cmd))
    spans=[(a,b-a,(k,g)) for (a,k,g),(b,*_) in zip(trace,trace[1:]) if b-a>2]
    complete=0
    widths=[]
    for i,(t,_,note) in enumerate(spans):
        if note!=sweep[0] or t>470*521:continue
        for j,(_,width,value) in enumerate(spans[i:i+len(sweep)]):
            if value!=sweep[j]:
                # A hit/explosion can legitimately steal the channel.
                assert value not in sweep,('skipped pitch',t,j,value)
                break
            widths.append(width)
            if j==len(sweep)-1:complete+=1
    print('SMS $0D:',complete,'complete shots,',len(widths),'steps,',min(widths),'..',max(widths),'scanlines per step')
    assert complete>=5 and max(abs(n-521) for n in widths)<=10
    raise SystemExit
menu='--menu' in sys.argv
if menu:
    from music import ALIASES
    from score import word
    bank=rom[0x14000:]
    playable={n for n in range(47) if list(tracks(rom,n))}
    assert set(ALL_SONGS+ALL_FX)==playable-set(ALIASES)
    assert len(set(ALL_SONGS+ALL_FX))==len(ALL_SONGS+ALL_FX)
    for alias,n in ALIASES.items():
        assert word(bank,0x8cf8+alias*2)==word(bank,0x8cf8+n*2)
    SONGS,FX=ALL_SONGS,ALL_FX
cases={f'{i+1}/0': 160 for i in range(len(SONGS))}
if menu:
    cases.update({f'0/{i+1}':len(list(Driver(rom).frames(n,1024))) for i,n in enumerate(FX)})
else:
    cases.update({f'2/{i+1}': 1+sum(1 for _ in iter(v.tick,None)) for i,n in enumerate(FX) for slot,v in tracks(rom,n)})
if '--long' in sys.argv:
    limits=[1950,3700,3050,3200,850,3140,1490,5000,2020,630]
    if menu:
        # The player stops requesting ticks after a finite fanfare.
        for i in (6,9):
            limits[i]=len(list(Driver(rom).frames(SONGS[i],limits[i])))
        limits+=[3200,5600,4900,4900]
    for i,t in enumerate(limits):
        cases[f'{i+1}/0']=t
if '--quick' in sys.argv:cases={k:min(36,v) for k,v in cases.items()}
def reference(n,t):
    return list(Driver(rom).frames(n,t))

data=json.loads(subprocess.check_output(['node',str(root/'tests/aleste-audio.mjs'),sys.argv[1] if len(sys.argv)>1 and not sys.argv[1].startswith('--') else '',json.dumps(cases),*sys.argv[1:]]))
assert set(data['noise'])=={0,63}
failures=0
for name,rows in data['out'].items():
    i,j=map(int,name.split('/'))
    n=FX[j-1] if j else SONGS[i-1]
    ref=reference(n,len(rows))
    voices=[v for _,v in tracks(rom,n)]
    reads=set()
    latch=0
    for frame,(raw,gt) in enumerate(zip(ref,rows)):
        translated=[(0,0)]*4
        for v in voices:
            step=v.tick()
            if not step:continue
            new,ch,p,g,b,k=step
            if k&1:translated[ch]=(p,g)
            if getattr(v,'request',0):
                voices.append(next(tracks(rom,v.request))[1]);v.request=0
            # $855c changes the shared PSG noise latch only on note
            # starts. $87ad updates its gain on every mix (two voices in $0c).
            if k&2:
                if new:latch=b
                translated[3]=(latch,g)
        try:
            for c,((p,g),(key,amp,x)) in enumerate(zip(raw,gt)):
                assert (p,g)==translated[c] or not g and not translated[c][1],('translate',c,(p,g),translated[c])
                if c==3:
                    reads.add(x)
                    expected=noise(p,raw[2][0])
                else:
                    assert x==2
                    expected=gtkey(p)
                if not menu:
                    if n==46 and c!=3:continue
                    if j and c not in ([voices[0].s[6],3] if n in (16,18,46) else [voices[0].s[6]]):continue
                    if j and frame==len(ref)-1:continue
                assert amp==(volume(g) if expected else 127),('gain',c,amp,g,volume(g),p)
                if amp!=127:assert key==expected,('key',c,key,expected,p)
        except AssertionError as err:
            print(f'FAIL ${n:02x} {frame}',err,flush=True)
            failures+=1
            break
    else:
        print(f'OK ${n:02x} {len(ref)} ticks, {len(reads)} noise permutations',flush=True)
assert not failures
