"""Rank ten-second PT3 excerpts by activity, requiring a sustained melodic lane."""
import json,struct,math,itertools,collections
from pathlib import Path
b=Path('build/ay-lab')
parts=json.loads((b/'parts.json').read_bytes())
notes=[round(12*math.log2(max(1,i))) for i in range(4096)]
mask=int.from_bytes((bytes([1])*13+bytes(2))*499,'little')
def music(d):
 rows=list(struct.iter_unpack('<HHHBBBBBHBB',d))
 for i in range(3):
  line=[notes[r[i]&4095] if r[i]>=29 and r[5+i]>=6 and not r[4]&(1<<i) else None for r in rows]
  held=[(x,len(list(g))) for x,g in itertools.groupby(line) if x]
  seq=[x for x,n in held if n>=4]
  if sum(n for x,n in held if n>=4)>=215 and len(set(seq))>=6 and len(seq)>=15 and max(collections.Counter(zip(seq,seq[1:],seq[2:])).values())>=2 and sum(sum(bool(a) for a in r[5:8])>=2 for r in rows)>=350:
   return i
def rank(d):
 x=int.from_bytes(d,'little')^int.from_bytes(d[15:],'little')
 for j in (4,2,1):x|=x>>j
 return (x&mask).bit_count()+sum(d[14::15])
best=[]
for line in (b/'compare.jsonl').read_text().splitlines():
 k,n,_,_,status=json.loads(line)
 if status!='ok' or n<1500:continue
 data=(b/(k+'.regs')).read_bytes()
 for j in range(0,n-499,500):
  d=data[15*j:15*(j+500)]
  score=rank(d)
  if score<1950:continue
  lane=music(d)
  if lane is not None:best.append([score,j,k,lane,parts[k][0][0]])
best.sort(reverse=True)
Path('build/musical.json').write_text(json.dumps(best))
for group in [best,[r for r in best if r[1]==0]]:
 seen=set()
 for r in group:
  a=r[-1].split('/')[0]
  if a not in seen:print(r[0],r[1]//50,r[-1][:72]);seen.add(a)
  if len(seen)==10:break
