"""Replay native PT3 corner cases in the ROM and compare audible tone periods."""
from pathlib import Path
import json, struct, sys, subprocess
sys.path.insert(0,'scripts')
import catalog as c
from pt3_complete import normalize
base = Path('build/ay-lab').resolve()
out = base/'native-cases'
out.mkdir(exist_ok=True)
c.CACHE.mkdir(exist_ok=True)
c.build.BUILD = out
cases = {'ee8f39f647a4484999ca':400, 'b410f9b89ef956bb340d':400,
         '575aab1f5c3f631bab5e':14200, 'd401790dbc721be2415c':8139,
         '43ffcd5dff6a05bbb070':3640, '2b20b3fb00352cd96bfa':3250}
for k, n in cases.items():
    source = base/(k+'.pt3')
    if k.startswith(('43ff','2b20')):
        data = normalize(source.read_bytes())
        source = out/(k+'.pt3')
        source.write_bytes(data)
    c.compile_volume(k,[source])
    trace = out/(k+'.bin')
    with (out/(k+'.log')).open('w') as log:
        subprocess.run(['node','tests/pt3-replay.mjs','--gt1',out/(k+'.gt1'),
                        '--frames',str(int(1.2*n)+10),'--live',trace,'--summary'],
                       check=True,stdout=log)
    registers = (base/(k+'.regs')).read_bytes()
    data = trace.read_bytes()
    errors = []
    for j in range(min(len(data)//16,n)):
        row = struct.unpack_from('<HHHBBBBBHBB',registers,j*15)
        for ch in range(3):
            level = row[5+ch]
            if not level:
                continue
            gate = data[j*16+6+4*ch]
            assert bool(gate & 4) == bool(level & 16), (k,j,ch,'E')
            assert bool(gate & 16) != bool(row[4] & (1<<ch)), (k,j,ch,'T')
            assert bool(gate & 128) != bool(row[4] & (8<<ch)), (k,j,ch,'N')
            if gate & 4:
                assert struct.unpack_from('<H',data,j*16)[0] == row[8], (k,j,ch,'period')
                assert data[j*16+3] == row[9], (k,j,ch,'shape')
            if gate & 128:
                assert data[j*16+2] == row[3], (k,j,ch,'noise')
            if gate & 16:
                tone = struct.unpack_from('<H',data,j*16+4+4*ch)[0]
                if tone != (row[ch]&4095):
                    errors.append((j,ch,row[ch],tone))
    print(k,len(data)//16,n,len(errors),errors[:3],flush=True)
    assert len(data) >= 16*n and not errors
