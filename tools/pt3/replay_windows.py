"""Replay longest NQ and other ZXArt windows for each shared-envelope class."""
from pathlib import Path
import sys, json, subprocess, struct
sys.path.insert(0,'scripts')
import catalog as c
base = Path('build/ay-lab').resolve()
out = base/sys.argv[1]
out.mkdir(exist_ok=True)
c.CACHE.mkdir(exist_ok=True)
c.build.BUILD = out
parts = json.loads((base/'parts.json').read_bytes())
best = {}
for line in (base/'features.jsonl').read_text().splitlines():
    k, _, spans = json.loads(line)
    for name, (length, j) in spans.items():
        group = ('nq' if parts[k][0][0].startswith('nq/') else 'rest')+'_'+name
        best[group] = max(best.get(group, (0,)), (length,k,j))
psg = bytearray(b'PSG\x1a'+bytes(12))
windows = {}
ticks = 0
for group, (length,k,j) in sorted(best.items()):
    raw = (base/(k+'.regs')).read_bytes()
    start = max(0,j-6)
    end = j+min(length,24)
    windows[group] = (ticks+j-start,end-j,k,j,parts[k][0])
    for t in range(start,end):
        r = raw[15*t:15*t+15]
        psg.append(255)
        for i in range(14):
            if t == start or (r[14] if i == 13 else r[i] != prev[i]):
                psg.extend([i,r[i]])
        ticks += 1
        prev = r
psg.append(253)
path = out/'windows.psg'
path.write_bytes(psg)
(out/'windows.json').write_text(json.dumps(windows,indent=2))
c.compile_volume('windows',[path])
subprocess.run(['node','tests/pt3-replay.mjs','--gt1',out/'windows.gt1','--frames',str(int(1.2*ticks)+5),'--trace',out/'trace.json','--summary'],check=True)
trace = json.loads((out/'trace.json').read_bytes())
for name,(idx,n,k,j,track) in windows.items():
    hits = 0
    for row in trace[idx:idx+n]:
        gates = sorted((x&3,lo,hi) for a,x,lo,hi in row[:3] if a == 64)
        hits += any((3,lo,hi) in gates for x,lo,hi in gates if x == 1)
    print(name,hits,n,track[0],j/50)
