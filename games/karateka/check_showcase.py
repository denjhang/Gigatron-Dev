"""Audit real GT pad commits against the host build of the combat rules."""
import csv
import json
import os
import shutil
import subprocess
import tempfile
from collections import Counter
from pathlib import Path

import numpy as np
from disk import HERE, OUT
from demonstration import playback

ROOT=OUT/'ram-test'

def replay():
    from native import tables
    cc=Path(os.environ.get('CC',shutil.which('cc') or 'gcc'))
    if 'CC' not in os.environ and Path('D:/msys64/ucrt64/bin/gcc.exe').exists():
        cc=Path('D:/msys64/ucrt64/bin/gcc.exe')
    env=os.environ.copy()
    env['PATH']=str(cc.parent)+os.pathsep+env['PATH']
    with tempfile.TemporaryDirectory(dir=OUT) as tmp:
        work=Path(tmp)
        (work/'assets.h').write_text(tables())
        exe=work/'showcase.exe'
        subprocess.run([cc,'-std=c11','-O2','-I',work,HERE/'check_showcase.c','-o',exe],
                       cwd=OUT,env=env,check=True)
        subprocess.run([exe],cwd=OUT,env=env,check=True)

def audit():
    route=playback()
    rows=json.loads((ROOT/'actions.json').read_bytes())
    assert route==(OUT/'resident-pad.bin').read_bytes()==bytes(r['pad'] for r in rows)
    assert rows[-1]['stage']==5
    replay()
    fields='hurt hit strike incoming hp enemy bird doors'.split()
    ref=np.fromfile(ROOT/'controller.bin','u1').reshape(-1,17)
    gt=[[r['stage'],r['enc'],r['state'],*r['actors'],*[r[k] for k in fields]] for r in rows]
    np.testing.assert_array_equal(gt,ref)
    moves=['high kick','middle kick','low kick','high punch','middle punch','low punch']
    attacks=[]
    for i,r in enumerate(rows):
        assert r['hurt'] in (0,4),r['actions']
        if i and r['hp']<rows[i-1]['hp']:
            # The stage changes the available number of health marks.
            assert r['enc']!=rows[i-1]['enc'] or rows[i-1]['state']==1,r['actions']
        code=r['strike']
        if code>=9:continue
        # start_encounter(17) initializes the record, including the
        # attack byte. A standing fighter is not extending a leg.
        if r['enc']==17 and rows[i-1]['enc']==16:
            assert r['actors'][:2]==[6,6] and not r['hit']
            continue
        outcome=('opponent' if r['hit'] in (1,2,3) else 'falcon' if r['bird']==1
                 else 'door' if r['doors']>rows[i-1]['doors'] else 'miss')
        attacks.append((i+1,r['enc'],moves[code if code<6 else code-3],outcome))
    counts=Counter(x[-1] for x in attacks)
    by_move=Counter(m for _,_,m,k in attacks if k=='opponent')
    assert set(by_move)==set(moves) and counts['door']==4 and counts['falcon']>=5
    assert counts['miss']<=1 and all(e==16 for _,e,_,k in attacks if k=='miss')
    # Guard regeneration every thirty ticks must not turn the last
    # health mark into a repeated attack / wait / heal loop.
    finishes=[]
    for guard in range(7,12):
        fight=[q for q in rows if q['enc']==guard and q['state']==0]
        assert all(b['enemy']<=a['enemy'] for a,b in zip(fight,fight[1:]))
        remaining=sum(q['enemy']==1 for q in fight)
        assert 0<remaining<30,(guard,remaining)
        finishes.append(remaining)
    print('Indoor actions on last health mark',finishes)
    with (ROOT/'strikes.csv').open('w',newline='') as out:
        w=csv.writer(out)
        w.writerow(['action','encounter','move','result'])
        w.writerows(attacks)
    print('No damage,',dict(counts),dict(by_move))

if __name__=='__main__':
    audit()
