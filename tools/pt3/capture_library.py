"""Inventory local ZXArt PT3 sources and capture both chips separately."""
from pathlib import Path
import subprocess,sys,os,hashlib,json,collections,concurrent.futures
sys.path.insert(0,'scripts')
import pt3_complete
root=Path(sys.argv[1]).resolve()
out=Path('build/ay-lab').resolve()
os.environ['PATH']=os.environ['MINGW_BIN']+';'+os.environ['PATH']
files=sorted(root.rglob('*.pt3'),key=lambda p:(p.relative_to(root).parts[0]!='nq',str(p)))
rows=[]
for f in files:
 b=f.read_bytes()
 rows.append((f.relative_to(root).as_posix(),hashlib.sha256(b).hexdigest(),len(b)))
(out/'files.json').write_text(json.dumps(rows))
print(len(files),len({r[0].split('/')[0] for r in rows}),len({r[1] for r in rows}),sum(r[2] for r in rows))
os.chdir(out)
parts={}
for path,h,size in rows:
 b=(root/path).read_bytes()
 try:split=pt3_complete.channels(b,'')
 except (ValueError,IndexError):split=[('',b)]
 for label,data in split:
  k=hashlib.sha256(data).hexdigest()[:20]
  if k not in parts:
   Path(k+'.pt3').write_bytes(data);parts[k]=[]
  parts[k].append([path,label.strip()])
Path('parts.json').write_text(json.dumps(parts))
print(len(rows),len(parts),flush=True)
def ok(k):
 f=Path(k+'.result')
 if not f.exists():return False
 fields=f.read_text().split()
 return (len(fields)==4 and fields[-1]=='PT3' and int(fields[0])>0
         and Path(k+'.regs').is_file() and Path(k+'.regs').stat().st_size>=15*int(fields[0]))
def batch(keys):
 if not keys:return
 try:
  p=subprocess.run(['./ref.exe'],input=('\n'.join(keys)+'\n').encode(),stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,timeout=100)
  if p.returncode==0 and all(map(ok,keys)):return
 except subprocess.TimeoutExpired:pass
 if len(keys)==1:
  Path(keys[0]+'.result').write_text('error');return
 bad=[k for k in keys if not ok(k)]
 for j in range(0,len(bad),max(1,len(keys)//2)):batch(bad[j:j+max(1,len(keys)//2)])
keys=[k for k in parts if not ok(k)]
with concurrent.futures.ThreadPoolExecutor(4) as p:
 for i,_ in enumerate(p.map(batch,[keys[i:i+50] for i in range(0,len(keys),50)])):
  if i%10==0:print('batches done',i+1,flush=True)
print(collections.Counter(Path(k+'.result').read_text(errors='replace').split()[-1] if ok(k) else '?' for k in parts))


if not all(map(ok,parts)):raise SystemExit("Incomplete register captures")
