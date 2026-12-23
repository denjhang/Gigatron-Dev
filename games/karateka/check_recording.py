"""Validate the archived reference against the one browser take, without booting."""
import csv
from collections import Counter
import gzip
import hashlib
import json
from pathlib import Path

BASE=Path(__file__).resolve().parents[2]/'build/karateka'
PAIR=BASE/'web/pair'
VISIBLE=[(y%8)*1024+(y//8%8)*128+(y//64)*40 for y in range(192)]
STATE=('60','61','62','6f','70','71','72','7f','b6','b7')


def check(archive=BASE, output=None):
    video=archive/'apple-export/browser'
    cold=list(csv.DictReader((video/'frames.csv').open()))
    assert len(cold)==8929
    rows=[]
    last_chunk=None
    for scene,count in [(0,511),(2,2079),(3,1300),(4,983),(5,376)]:
        name='opening' if not scene else f'play-{scene}'
        archived=(PAIR/(name+'.hgr')).read_bytes()
        states=json.loads((PAIR/(name+'.json')).read_bytes())
        active=[f for f in cold if int(f['scene'])==scene and int(f['loop'])==int(scene!=0)
                and not int(f['loading'])]
        assert len(active)==count
        stats=Counter()
        for i,f in enumerate(active):
            assert int(f['page'])==i+1
            seq=int(f['chunk'])
            if seq!=last_chunk:
                data=gzip.decompress((archive/'apple-browser'/f'{seq:05d}.gz').read_bytes())
                last_chunk=seq
            pos=int(f['offset'])
            mem=data[pos:pos+49152]
            rgba=data[pos+49152:pos+49152+560*192*4]
            assert hashlib.sha256(rgba).hexdigest()==f['rgba_sha256']
            frame=int(f['hgr'])*8192
            page=mem[frame:frame+8192]
            target=archived[i*8192:(i+1)*8192]
            assert len(page)==len(target)==8192
            visible=page==target or all(page[i:i+40]==target[i:i+40] for i in VISIBLE)
            current=[int(f['zp_'+key]) for key in STATE]
            assert current==[mem[int(key,16)] for key in STATE]
            ref=states[i].get('state')
            matches=ref[:10]==current if ref else None
            stats['visible']+=visible
            stats['ram']+=page==target
            stats['actors']+=matches is True
            rows.append(dict(scene=scene,page=i+1,seconds=f['seconds'],chunk=seq,
                         cold_frame=f['index'],hgr_match=page==target,visible_match=visible,
                         actor_match=matches,rgba_sha256=f['rgba_sha256']))
        if scene!=5:
            assert stats['visible']==stats['ram']==count,(scene,stats)
            if scene:
                assert stats['actors']==count,(scene,stats)
        print(scene,count,dict(stats))
    with (output or video/'comparison.csv').open('w',newline='') as file:
        w=csv.DictWriter(file,list(rows[0]))
        w.writeheader()
        w.writerows(rows)


if __name__=='__main__':
    check()
