"""Select large and busy PT3 cases from local AY captures and replay 500 ticks."""
from pathlib import Path
import sys,json,subprocess,concurrent.futures
sys.path.insert(0,'scripts')
import catalog as c
b=Path('build/ay-lab')
out=c.build.BUILD=Path('build/stress-'+sys.argv[1]).resolve()
out.mkdir(exist_ok=True)

parts=json.loads((b/'parts.json').read_bytes())
scores=[]
for line in (b/'compare.jsonl').read_text().splitlines():
 k,n,_,_,status=json.loads(line)
 if n<500 or status!='ok':continue
 d=(b/(k+'.regs')).read_bytes()[:7500]
 x=int.from_bytes(d,'little')^int.from_bytes(d[15:],'little')
 for j in [4,2,1]:x|=x>>j
 count=(x&int.from_bytes((bytes([1])*13+bytes(2))*499,'little')).bit_count()+sum(d[14::15])
 env=sum(sum(bool(v&16) for v in d[i+8:i+11])>=2 for i in range(0,7500,15))
 noise=sum(d[i+6]!=d[i-9] for i in range(15,7500,15))
 scores.append([(b/(k+'.pt3')).stat().st_size,count,env,noise,k,parts[k][0][0]])
sel=[]
for idx in (0,1,2,3,1,0):
 for r in sorted(scores,key=lambda x:-x[idx]):
  if all(r[-1].split('/')[0]!=s[-1].split('/')[0] for s in sel):
   sel.append(r);break
print(*sel,sep='\n')
(out/'cases.json').write_text(json.dumps(sel,indent=2))
rows=sel
def run(pair):
 i,r=pair
 name='heavy'+str(i)
 src=b/(r[4]+'.pt3')
 named=out/Path(r[5]).name
 named.write_bytes(src.read_bytes())
 c.compile_volume(name,[named])
 with (out/(name+'.log')).open('w') as log:
  subprocess.run(['node','tests/pt3-replay.mjs','--gt1',out/(name+'.gt1'),'--frames','600','--visual','--summary','--live',out/(name+'.bin')],stdout=log,check=True)
with concurrent.futures.ThreadPoolExecutor(3) as pool:list(pool.map(run,enumerate(rows)))
for i,r in enumerate(rows):
 record=json.loads((out/f'heavy{i}.log').read_text().splitlines()[-1])
 visual=record['visual']
 print(r[-1],record['late'],visual['stageCalls'],visual['paintLagMs'],visual['noiseShortMiss'])
