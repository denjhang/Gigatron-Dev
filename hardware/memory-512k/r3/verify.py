"""Audit the three fitted devices using the shared GAL22V10 fuse reader."""
from pathlib import Path
import csv
import importlib.util
from itertools import product

here=Path(__file__).resolve().parent
spec=importlib.util.spec_from_file_location("gal22",here.parent/"r2"/"verify.py")
gal=importlib.util.module_from_spec(spec)
spec.loader.exec_module(gal)
gal.regs[3]=[17,18,20,21,22]
gal.off[3]=[14,19]
gal.names.pop(5)
gal.root=here

if not __debug__:
    raise SystemExit('Enable assertions')
with (here.parent/'board/pins.csv').open(encoding='utf8') as f:
    pins={r['ref']+'.'+r['pin']:r['net'] for r in csv.DictReader(f)}
assert len(pins)==229
for net,ends in [('BANKEN',{'U3.18','U5.7'}),('N0',{'U5.14','U6.14'}),
                 ('/ZPBANK',{'U3.17','U6.10'})]:
    assert {k for k,v in pins.items() if v==net}==ends
assert [pins['H3.'+str(i)] for i in range(5,13)]==[f'A{k}' for k in range(8,16)]
nets={'CLK':'/STDCTRL','PA_N':'/PORTADDRI','OEP_N':'/OEPORT','OER_N':'/OERAM',
      'WER_N':'/WERAM','SS0_N':'/SS0','SS1_N':'/SS1','AUX_N':'/AUXCTRL',
      'STD_N':'/STDCTRL','DEV0_N':'/AUXDEV0','DEV1_N':'/AUXDEV1',
      'OE_N':'/OE','WE_N':'/WE','SCLK':'NC','B3':'/ZPBANK'}
nets.update({f'RA{i}':f'A{i}RAM' for i in range(15,19)})
unused={'U3.19':'FSEL','U6.15':'N1','U6.16':'N2','U6.21':'N3'}
for ident,net in unused.items():
    assert pins[ident]==net and all(k==ident or k.startswith('U5.') for k,v in pins.items() if v==net)

def check(u,decoded):
    mac,ar,sp=decoded
    assert ar is None and sp is None
    inputs=([1]+gal.ins+[14,15,16,21] if u==6 else gal.ins+([14] if u==3 else []))
    # Vectors include arbitrary states, including unused I/O inputs.
    args=inputs+gal.regs[u]
    size=1<<len(args)
    mask=(1<<size)-1
    v={p:mask//((1<<(1<<i))+1) for i,p in enumerate(args)}
    def inv(a):return a^mask
    def combine(*args):
        r=0
        for a in args:r|=a
        return r
    def term(pairs):
        r=mask
        for p,neg in pairs:
            r&=inv(v[p]) if bool(neg)^(p in gal.regs[u]) else v[p]
        return r
    if u==2:
        oe,we=inv(v[10]),inv(v[11])
        port=inv(combine(*(v[p] for p in (2,5,6,7,8,9))))&v[14]
        want={23:inv(oe&we&(v[6]|v[7])),22:inv(oe&we&inv(v[6]|v[7]|v[8]|v[9])),
              21:v[9],20:inv(v[6]),19:inv(v[7]),18:(v[4]&v[19])|(v[3]&v[20])|(v[13]&inv(v[19]|v[20])),
              17:inv(we&inv(oe)),16:inv(oe&inv(port)),15:inv(oe&port),14:v[9]}
    elif u==3:
        want={23:combine(*(v[p] for p in inputs)),22:v[13],21:v[3],20:v[4],18:inv(v[14]),
              17:inv(v[2]),16:v[2]|v[3]|v[4]|v[14],15:v[2]|v[3]|v[4]|inv(v[14])}
    else:
        want={17+i:v[1]&v[p] for i,p in enumerate([11,13,14,10])}
    for p,(pol,comb,enable,terms) in mac.items():
        if p in gal.off[u]:
            assert enable is None and not terms
            continue
        assert enable==() and bool(comb)==(p not in gal.regs[u])
        if not comb:assert pol==int((u,p) not in [(2,19),(2,20)])
        raw=combine(*(term(t) for t in terms))
        assert (raw if pol or not comb else inv(raw))==want[p],(u,p)
    print(f'U{u}: {size} truth vectors passed')

modules=[]
for u,stem in gal.names.items():
    symbols=' '.join((here/(stem+'.pld')).read_text().splitlines()[3:5]).split()
    assert len(symbols)==24
    for i,label in enumerate(symbols,1):
        key=f'U{u}.{i}'
        board=unused.get(key,'BANKEN' if u==3 else 'N0') if label=='B2' or key in unused else nets.get(label,label)
        assert pins[key]==board,(key,board,pins[key])
    fit=gal.decode(here/(stem+'.jed'))
    check(u,fit)
    modules.append(gal.verilog(u,fit))
(here/'fitted.v').write_text(chr(96)+'timescale 1ns/1ps\n'+'\n\n'.join(modules)+'\n',encoding='ascii')
for b,io in product(range(16),(4,8,12)):
    c=((b&3)<<6)|((~(b>>2)&3)<<4)|io
    assert (c>>6|(((~c)>>4&3)<<2))==b and c&12==io
print('R3: U5 absent, link 7-14, 72 GAL pins and 48 bank/select combinations OK')
