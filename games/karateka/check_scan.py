"""Pair actual browser scanout with committed 160x120 GT frames."""
import hashlib
import json
import sys
from collections import defaultdict
from pathlib import Path

import numpy as np
from PIL import Image
from check_browser_video import session_directory
from disk import OUT

ROOT=OUT/'ram-test'
BLACK=hashlib.sha256(bytes(19200)).hexdigest()

def index(folder):
    cache=ROOT/('scan-'+folder.name+'.jsonl')
    rows=[json.loads(line) for line in cache.read_bytes().splitlines()] if cache.exists() else []
    events=[json.loads(line) for line in (folder/'frames.jsonl').read_bytes().splitlines()]
    with cache.open('a') as output:
        for event in events[len(rows):]:
            assert len(rows)==event['seq']
            with Image.open(folder/event['file']) as im:
                assert im.size==(640,480) and im.mode=='RGBA'
                rgba=im.tobytes()
            assert hashlib.sha256(rgba).hexdigest()==event['rgbaSha256']
            a=np.frombuffer(rgba,'u1').reshape(480,640,4)
            rgb=a[::4,::4,:3]//85
            raw=rgb[:,:,0]+4*rgb[:,:,1]+16*rgb[:,:,2]
            h=hashlib.sha256(raw.tobytes()).hexdigest()
            if h==BLACK:
                assert not a[:,:,:3].any()
            good=np.array_equal(a[::4],a[2::4])
            rec=[event['seq'],event['clock'],h,good]
            rows.append(rec)
            print(json.dumps(rec),file=output)
    return rows

def check(folder,complete=False):
    if '--cached' in sys.argv:
        rows=list(map(json.loads,(ROOT/('scan-'+folder.name+'.jsonl')).read_bytes().splitlines()))
    else:rows=index(folder)
    assert all(i==row[0] for i,row in enumerate(rows))
    live=json.loads((ROOT/'actions.json').read_bytes())
    log=json.loads((ROOT/'trace.json').read_bytes())
    openings=[r for i,r in enumerate(log) if r['ready'] and not log[i-1]['ready']]
    found=defaultdict(list)
    for seq,t,h,good in rows:
        found[h].append(seq)
    blacks=found[BLACK]
    print('Scans',len(rows),'clock',rows[-1][1],'black',len(blacks),'split lines',
          [i for i,t,h,g in rows if not g][:24])
    # Browser frame zero precedes the boot ROM. Use the first committed
    # title page as an anchor for the independently clocked GT1 test.
    anchor=blacks[1]+1
    def eta(j):return (j-openings[0]['j'])*104200/6250000+rows[anchor][1]
    hits={}
    missing=[]
    for r in live:
        i=r['actions']
        target=eta(r['j'])
        if not complete and target>rows[-1][1]-0.5:break
        matches=[s for s in found[r['hash']] if abs(rows[s][1]-target)<0.25 or (s+1<len(rows) and rows[s][1]<=target<=rows[s+1][1])]
        if matches:hits[i]=min(matches,key=lambda s:abs(rows[s][1]-target))
        else:missing.append(i)
    used=set(hits.values())
    extras=[s for a,b in zip(live,live[1:]) if a['actions'] in hits and b['actions'] in hits
            and b['j']-a['j']<30 and a['room']==b['room']
            for s in range(hits[a['actions']]+1,hits[b['actions']]) if s not in used]
    print('Exact live matches',len(hits),'missing',len(missing),missing[:25],
          'extra scans between consecutive actions',len(extras),extras[:25])
    # Room 15 -> 16 on the first duel only changes the backing store.
    # Both adjacent action images must be on consecutive canvas updates.
    coast=[r for r in openings if r['sc']==1 and r['room']==16 and r['enc']==0 and r['state']==0]
    if complete:
        assert len(coast)==1 and coast[0]['actions']==15
        assert hits[15]==hits[14]+1, 'unexpected scan during the coast handoff'
        assert rows[hits[15]][1]-rows[hits[14]][1]<0.36, 'double hold at the torii'
    transitions=[]
    for r in openings:
        if r in coast:continue
        t=eta(r['j'])
        if not complete and t>rows[-1][1]:break
        b=min(blacks,key=lambda i:abs(rows[i+1][1]-t) if i+1<len(rows) else 1e6)
        diff=round(rows[b+1][1]-t,3)
        transitions.append([r['actions'],r['sc'],b,diff])
    print('Black-to-picture transitions',len(transitions),'outliers',[q for q in transitions if abs(q[-1])>.075][:12])
    (ROOT/'scan-report.json').write_text(json.dumps(dict(session=folder.name,matched=hits,
        missing=missing,extra=extras,transitions=transitions),indent=1))
    if complete:
        assert not any(not g for i,t,h,g in rows if anchor<=i<=transitions[-1][2])
        assert len(set(t[2] for t in transitions))==len(openings)-len(coast)
        assert all(abs(t[-1])<.075 for t in transitions)
        assert not missing
        # A HUD change may precede the fighter swap. The playfield must
        # never contain a partial pose between consecutive live frames.
        for i in extras:
            with Image.open(folder/f'frame{i-1:06d}.png') as prev, Image.open(folder/f'frame{i:06d}.png') as cur:
                assert np.array_equal(np.asarray(prev)[9*4:112*4],np.asarray(cur)[9*4:112*4]),i
    return hits

if __name__=='__main__':
    check(session_directory(sys.argv[1]),'--complete' in sys.argv)
