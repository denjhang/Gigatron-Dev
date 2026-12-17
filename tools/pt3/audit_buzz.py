"""Audit local ZXArt PT3 AY envelope traffic against the converter gate bank."""
import collections
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import numpy as np

root = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(root/'scripts'))
sys.path.insert(0, str(Path(__file__).parent))
import pt3_complete
import buzz_bank

def main(src):
    cache = root/'build/ay-lab'
    out = root/'build/ay-audit'
    out.mkdir(exist_ok=True)
    sources = collections.defaultdict(list)
    counts = collections.Counter()
    missing = []
    for f in sorted(src.rglob('*.pt3')):
        counts['files'] += 1
        data = f.read_bytes()
        try:
            parts = pt3_complete.channels(data,'')
        except ValueError:
            parts = [('',data)]
        counts['dual'] += len(parts)==2
        for label,b in parts:
            k = hashlib.sha256(b).hexdigest()[:20]
            if not sources[k]:
                if not (cache/(k+'.regs')).exists() or (cache/(k+'.pt3')).read_bytes()!=b:
                    missing.append(k)
                    (out/(k+'.pt3')).write_bytes(b)
            sources[k].append([f.relative_to(src).as_posix(),label.strip()])
    print(counts, len(sources),len(missing),flush=True)
    env = os.environ.copy()
    env['PATH'] = env.get('MINGW_BIN','D:/msys64/mingw64/bin')+os.pathsep+env['PATH']
    for k in missing:
        subprocess.run([cache/'ref.exe'],cwd=out,env=env,input=(k+'\n').encode(),timeout=90,stdout=subprocess.DEVNULL)
    lut = np.frombuffer(b''.join(buzz_bank.ratio_bank()),'u1').reshape(-1,4096)
    shapes = np.zeros((16,4),dtype='int64')
    combinations = np.zeros((16,512),dtype=bool)
    with (out/'audit.jsonl').open('w',encoding='utf8') as report:
        for k,paths in sources.items():
            d = out if k in missing else cache
            try:
                n,done,length,kind=(d/(k+'.result')).read_text().split()
                n=int(n)
                r=np.fromfile(d/(k+'.regs'),'u1').reshape(-1,15)[:n].astype('int32')
                if not 0<n<=len(r) or int(done)!=n or kind!='PT3':
                    raise ValueError('incomplete')
            except (OSError,ValueError) as e:
                counts['failed']+=1
                print(json.dumps([k,paths,str(e)]),file=report)
                continue
            counts['ok']+=1
            counts['ticks']+=n
            e=(r[:,8:11]&16)>0
            tone=(r[:,7,None] & [1,2,4])==0
            noise=(r[:,7,None] & [8,16,32])==0
            mask=(tone+noise*2+e*4) @ [1,8,64]
            p=r[:,11]+256*r[:,12]
            t=(r[:,0:6:2]+256*r[:,1:6:2])&4095
            shape=r[:,13]&15
            num=e.sum(1)
            np.add.at(shapes,(shape,num),1)
            combinations[shape,mask]=True
            counts['r13']+=int(r[:,14].sum())
            counts['env']+=int((num>0).sum())
            counts['shared']+=int((num>1).sum())
            idx=e&tone&(((shape&11)==8)&(p<=346))[:,None]
            used=np.bitwise_or.reduce(lut[np.broadcast_to(p[:,None],t.shape)[idx],t[idx]],initial=0)
            counts['tables_'+str(int(used).bit_count())]+=1
            print(json.dumps([k,paths,n,int(used)]),file=report)
    stats=dict(counts,shapes=shapes.tolist(),states=int(combinations.sum()))
    (out/'summary.json').write_text(json.dumps(stats,indent=2))
    print(stats)

if __name__=='__main__':
    main(Path(sys.argv[1]))
