"""Full-resolution pose index, crop audit and GT six-bit contact sheets."""
import json,zlib,sys
from pathlib import Path
import hashlib
import numpy as np
d=Path(__file__).resolve().parents[2]/'build/karateka'
a=np.fromfile(d/'native-poses.bin',dtype='u1').reshape(-1,120,160)
meta=json.loads((d/'native-poses.json').read_bytes())['meta']
sys.path.insert(0,str(Path(__file__).resolve().parent))
from sprite_art import clean_pose
original=a.copy()
for i,key in enumerate(meta):
    a[i]=np.frombuffer(clean_pose(original[i].tobytes(),key),'u1').reshape(120,160)
    if key[0]==9 and key[1] in (32,33,36):assert not (a[i,89:96]==56).any()
    if key[0]==8:assert (a[i]==7).sum()>(a[i]==56).sum()
print('retouched',sum(np.any(a!=original,axis=(1,2))))
assert len(a)==len(meta) and len(set(map(tuple,meta)))==len(meta)
def raster(path,field):
    def number(n):return n.to_bytes(4,'big')
    def chunk(t,b):return number(len(b))+t+b+number(zlib.crc32(t+b))
    h,w=field.shape
    ihdr=number(w)+number(h)+bytes([8,2,0,0,0])
    rgb=np.stack([(field>>shift&3)*85 for shift in (0,2,4)],axis=2)
    raw=b''.join(b'\0'+row.tobytes() for row in rgb)
    path.write_bytes(bytes.fromhex('89504e470d0a1a0a')+chunk(b'IHDR',ihdr)+chunk(b'IDAT',zlib.compress(raw))+chunk(b'IEND',b''))
report=[]
for i,((kind,lo,hi),f) in enumerate(zip(meta,a)):
    y,x=np.nonzero(f)
    clipped=int(((y<58)|(y>=102)).sum())
    assert len(x)>clipped
    assert not clipped,(kind,lo,hi)
    report.append(dict(index=i,kind=kind,lower=lo,upper=hi,sourceBox=list(map(int,[x.min(),y.min(),x.max(),y.max()])),
                       area=len(x),retouched=int((original[i]!=f).sum()),outsideStrip=clipped,sha256=hashlib.sha256(f).hexdigest()))
for j in range(0,len(a),120):
    items=a[j:j+120]
    grid=np.zeros((72*((len(items)+9)//10),800),dtype='u1')
    for idx,f in enumerate(items):
        y,x=np.nonzero(f)
        l=max(0,(int(x.max())+int(x.min()))//2-38)
        t=max(0,min(52,(int(y.max())+int(y.min()))//2-34))
        cell=f[t:t+68,l:l+76]
        assert np.count_nonzero(cell)==len(x)
        u,v=72*(idx//10),80*(idx%10)
        grid[u:u+68,v:v+cell.shape[1]]=cell
        grid[u+69,v:v+76]=21
    raster(d/f'pose-sheet-{j}.png',grid)
(d/'atlas-audit.json').write_text(json.dumps(report,indent=2))
print('verified',len(a),'nonempty source cells,',len(set(r['sha256']for r in report)),'distinct')
print('outside strip',[(r['kind'],r['lower'],r['outsideStrip']) for r in report if r['outsideStrip']])
