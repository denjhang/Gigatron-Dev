"""Replay every campaign overlay in the offline C translation."""
import json
from pathlib import Path
import subprocess
import sys

sys.path.insert(0,str(Path(__file__).resolve().parent))
from disk import OUT
from analyze import compiler,parse


def exercise(exe,n):
    folder=OUT/f'play-{n}'
    meta=json.loads((folder/'run.json').read_text())
    start,end=meta['start'],meta['end']
    duration=end['cycles']-start['cycles']
    mem=(folder/'entry.ram').read_bytes()
    image=(OUT/f'{n}.ram').read_bytes()
    assert mem==image[:len(mem)],n
    (folder/f'{n}.ram').write_bytes(mem+bytes(65536-len(mem)))
    args=[start[k] for k in ('pc','a','x','y','s','sp')]+[meta['key'],32*meta['page']]
    keys=' '.join(map(str,args))+'\n'+''.join(f'{t} {k|128}\n' for t,k in meta['keys'])
    p=subprocess.run([exe,str(n),str(duration),'campaign'],cwd=folder,input=keys.encode(),capture_output=True)
    if p.stderr:print(p.stderr.decode()[:450])
    p.check_returncode()
    log=(folder/'trace.txt').read_bytes()
    t,pc,frames,edges,draws=parse(log,'end')[0]
    print(n,'cycles',int(t)-duration,'pc',pc,hex(end['pc']),'frames',frames,'edges',edges,'motions',parse(log,'motion_checks')[0][0])
    checked=list(map(int,parse(log,'combat_checks')[0]))
    counts=[sum(e[2]==pc for e in meta['events']) for pc in (0x6540,0x6b00,0x7366,0x7207)]
    assert checked==counts,(checked,counts)
    print('commands / AI / contact / reaction',checked)
    expected=meta['times']
    times=[[int(row[1]),int(row[2])//32] for row in parse(log,'frame')]
    if times!=expected:
        print('flip error',next(((j,a,b) for j,(a,b) in enumerate(zip(times,expected)) if a!=b),None))
    ok=times==expected and not p.stderr and int(t)==duration and int(pc,16)==end['pc']
    for actual,ref in [('video.bin','pages.hgr'),('sound.bin','edges.bin'),('last.ram','exit.ram')]:
        b=(folder/ref).read_bytes()
        a=(folder/actual).read_bytes()
        if actual=='last.ram':a=a[:len(b)]
        if a!=b:
            indices=[i for i,(u,v) in enumerate(zip(a,b)) if u!=v]
            print('mismatch',actual,len(a),len(b),len(indices),[(hex(i),a[i],b[i]) for i in indices[:8]])
            ok=False
    return ok


if __name__=='__main__':
    exe=compiler('--plain' not in sys.argv)
    results=[exercise(exe,n) for n in range(6) if not any(s.isnumeric() for s in sys.argv) or str(n) in sys.argv]
    if not all(results):sys.exit(1)
