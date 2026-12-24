"""GAL22V10 JEDEC reader, truth-table checks and event model generator. Python 3.10+."""
from pathlib import Path
import csv,re,sys,hashlib
if not __debug__:raise SystemExit('Do not use -O')
root=Path(__file__).resolve().parent
names={2:'U2_CTRL',3:'U3_BANK',5:'U5_EXT',6:'U6_FAST'}
cols=[1,23,2,22,3,21,4,20,5,19,6,18,7,17,8,16,9,15,10,14,11,13]
ios=list(range(23,13,-1))
starts=[1,10,21,34,49,66,83,98,111,122,131]
ins=list(range(2,12))+[13]
regs={2:[14,19,20,21],3:[17,20,21,22],5:[14,15,16,17],6:[]}
off={2:[],3:[14],5:[22,23],6:[14,15,16,21,22,23]}
def decode(path):
 b=path.read_bytes();assert b[0]==2 and b.count(b'\3')==1
 s,tail=b[1:].split(b'\3');tx=sum(b[:len(s)+2])&65535
 assert int(tail.strip(),16)==tx
 t=s.decode('ascii');assert '*QF5892' in t and '*F0' in t and '*G0' in t
 v=[0]*5892;used=set()
 for pos,st in re.findall(r'\*L(\d+)\s+([01\s]+)',t):
  i=int(pos)
  for ch in ''.join(st.split()):
   assert i not in used and i<5892;used.add(i);v[i]=int(ch);i+=1
 ck=sum(bit<<(i%8) for i,bit in enumerate(v))&65535
 assert ck==int(re.search(r'\*C([\da-fA-F]{4})',t)[1],16)
 print(f'{path.name} QF5892 G0 fuse={ck:04X} file={tx:04X} SHA256={hashlib.sha256(b).hexdigest()}')
 rows=[]
 for r in range(132):
  c=v[44*r:44*(r+1)]
  if any(c[k:k+2]==[0,0] for k in range(0,44,2)):rows.append(None)
  else:rows.append(tuple((cols[k//2],k%2) for k,x in enumerate(c) if x==0))
 out={}
 for j,p in enumerate(ios):
  a,b=starts[j:j+2];pol,comb=v[5808+2*j:5810+2*j]
  out[p]=(pol,comb,rows[a],tuple(sorted(q for q in rows[a+1:b] if q is not None)))
 return out,rows[0],rows[131]

def exhaustive(u,d):
 mac,ar,sp=d
 assert sp is None
 ext=([1]+ins+[14,15,16,21] if u==6 else ins+([14] if u==3 else []))
 args=ext+regs[u];count=1<<len(args);all1=(1<<count)-1
 # Each bit is one vector. Inputs plus present state (internal Q before output polarity).
 x={p:all1//((1<<(1<<i))+1) for i,p in enumerate(args)}
 def z(a):return all1^a
 def product(ts):
  if ts is None:return 0
  y=all1
  for p,neg in ts:
   assert p in args,(u,p)
   y&=z(x[p]) if bool(neg)^(p in regs[u]) else x[p]
  return y
 def OR(*vals):
  y=0
  for a in vals:y|=a
  return y
 def bits(*ps):return OR(*(x[p] for p in ps))
 if u==2:
  oe,we=z(x[10]),z(x[11]);port=z(bits(2,5,6,7,8,9))&x[14]
  expected={23:z(oe&we&bits(6,7)),22:z(oe&we&z(bits(6,7,8,9))),21:x[9]^z(x[5]),
   20:z(x[6]),19:z(x[7]),18:(x[4]&x[19])|(x[3]&x[20])|(x[13]&z(bits(19,20))),
   17:z(we&z(oe)),16:z(oe&z(port)),15:z(oe&port),14:x[9]}
 elif u==3:
  zp=x[17]&z(bits(5,6,7,8,9,10,11))&x[4]
  expected={23:bits(*ext),22:x[13],21:x[3],20:x[4],19:x[2]&x[3]&x[4]&x[14],
   18:x[13]^zp,17:z(x[2]),16:bits(2,3,4,14),15:bits(2,3,4)|z(x[14])}
 elif u==6:
  match=x[2]&z(bits(3,4,5,6,7,8,9))
  active=x[1]^(match&z(x[10]))
  expected={17+i:active&((x[11] if i==0 else x[13] if i==1 else 0)|(z(bits(11,13))&x[p])) for i,p in enumerate([14,15,16,21])}
 else:
  expected={p:(x[6]&x[p-12])|(z(x[6])&x[p]) for p in regs[5]}
  for i in range(4):expected[18+i]=x[7]&((z(bits(8,9))&x[14+i])|(x[8+i] if i<2 else 0))
 assert product(ar)==(z(x[13])&x[10]&x[11] if u==5 else 0)
 assert set(expected)==set(ios)-set(off[u])
 for p,(pol,comb,oe,ts) in mac.items():
  if p in off[u]:
   assert oe is None and not ts
   if u==3 or (u==6 and p not in [22,23]):assert comb==1
   continue
  assert oe==() and bool(comb)==(p not in regs[u])
  raw=OR(*(product(t) for t in ts))
  if not comb:assert pol==int((u,p) not in [(2,19),(2,20),(3,17)])
  actual=raw if pol or not comb else z(raw)
  assert actual==expected[p],(u,p,'truth table mismatch')
 print(f'U{u} {count} input/state vectors PASS. PT data used/capacity: '+', '.join(f'{p}:{len(mac[p][3])}/{starts[i+1]-starts[i]-1}' for i,p in enumerate(ios)))
 return count

def pincheck(u):
 pinlist={int(r[1]):r[5] for r in list(csv.reader((root.parent/'board'/'pins.csv').open(encoding='utf-8-sig')))[1:] if r[0]==f'U{u}'}
 symbols=' '.join((root/(names[u]+'.pld')).read_text().splitlines()[3:5]).split()
 assert len(symbols)==len(pinlist)==24
 alias={'CLK':'/AUXCTRL' if u==5 else '/STDCTRL','PA_N':'/PORTADDRI','OEP_N':'/OEPORT','OER_N':'/OERAM','WER_N':'/WERAM','SS0_N':'/SS0','SS1_N':'/SS1','AUX_N':'/AUXCTRL','STD_N':'/STDCTRL','DEV0_N':'/AUXDEV0','DEV1_N':'/AUXDEV1','OE_N':'/OE','WE_N':'/WE','ZP_N':'/ZPBANK','SCLK':'NC'}
 alias.update({'N'+str(i):'N'+str(i) for i in range(4)})
 alias.update({'RA'+str(i):('NC' if u==5 else 'A'+str(i)+'RAM') for i in range(15,19)})
 for i,k in enumerate(symbols,1):assert pinlist[i]==alias.get(k,k),(u,i,k,pinlist[i])
 return pinlist

def verilog(u,d):
 mac,ar,sp=d
 def term(t):
  if t is None:return "1'b0"
  return ' & '.join(('~' if bool(n)^(p in regs[u]) else '')+(f'fb{p}' if p in regs[u] else f'p{p}') for p,n in t) or "1'b1"
 inp=[1]+ins+([14] if u==3 else [14,15,16,21] if u==6 else [])
 s=[f'module U{u} #(parameter real PD=15, CO=8, CF=2.5, AP=20) (',
    '  input wire '+','.join('p'+str(p) for p in inp)+',',
    '  output wire '+','.join('p'+str(p) for p in ios if p not in off[u])+');',
    'wire clr = '+term(ar)+';']
 for p in regs[u]:s.append(f"reg fb{p}=0, ext{p}=0;")
 for p,(pol,comb,oe,ts) in mac.items():
  if p in off[u]:continue
  expr=' | '.join('('+term(t)+')' for t in ts)
  s.append(f'wire d{p} = {expr};')
  q=f'd{p}' if comb else f'ext{p}'
  if not comb:
   s.extend([f'always @(posedge p1 or posedge clr) if(clr) begin fb{p} <= #(AP) 0; ext{p} <= #(AP) 0; end',
       f'  else begin fb{p} <= #(CF) d{p}; ext{p} <= #(CO) d{p}; end'])
  s.append('assign '+('#(PD) ' if comb else '')+f'p{p} = '+('' if pol else '~')+q+';')
 s.append('endmodule')
 return '\n'.join(s)

if __name__=='__main__':
 mods=['// Generated from JEDEC by verify.py. Do not edit.\n'+chr(96)+'timescale 1ns/1ps']
 total=0
 for u,name in names.items():
  pincheck(u);d=decode(root/(name+'.jed'))
  total+=exhaustive(u,d);mods.append(verilog(u,d))
  if len(sys.argv)>1 and u in (2,3):
   ref=decode(Path(sys.argv[1])/('GAL%d_v7.jed'%(u-1)))
   diff=[p for p in ios if ref[0][p]!=d[0][p]]
   print('  versus Retro v7, changed OLMCs:',diff)
   assert ref[1:]==d[1:] and diff==([] if u==2 else [19,18])
 print(total,'vectors PASS, all 96 GAL pins match R2 wiring')
 (root/'fitted.v').write_text('\n\n'.join(mods)+'\n',encoding='ascii')
