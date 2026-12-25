"""Compare resident commits to the existing Apple II page and zero-page dumps."""
import csv
import json
from itertools import groupby
import numpy as np
from disk import HERE, OUT
from cutaway import poses
from demonstration import travel, playback
from check_cadence import original,flip_times,APPLE_HZ

ROOT = OUT/'ram-test'
CUTS = json.loads((HERE/'entrances.json').read_bytes())

def states(scene):
    return np.fromfile(OUT/f'play-{scene}/actors.bin','u1').reshape(-1,256).astype(int)

def runs():
    records=json.loads((ROOT/'actions.json').read_bytes())
    data=[]
    report=[]
    scans=json.loads((ROOT/'trace.json').read_bytes())
    mapping={}
    lesson=travel()
    for s,base in [(2,0),(3,1955),(4,3186),(5,4298)]:
        pages=[p for p,_,_ in original(s)] if s!=5 else range(1061,1097)
        for k,p in enumerate(pages):
            if base+k+1 in lesson:mapping[s,p]=records[lesson[base+k+1]-1]
    for sc,s,lo,hi in CUTS:
        for row in scans:
            if row['sc']==sc and row['ready'] and 1<=row['op']<=hi-lo+1:
                mapping.setdefault((s,lo+row['op']-1),row)
    audio={}
    for s in range(2,6):
        events=json.loads((OUT/f'play-{s}/run.json').read_bytes())['events']
        audio[s]={e[1]:e[2] for e in events if e[2] in (0xc4f,0xc52)}
    def segment(stage,name,group):
        # Each pose is an action, not a whole footfall. Report strides
        # separately. Keep both endpoints in original map coordinates.
        for actor,offset in [('hero',96),('guard',112)]:
            if name!='live' and actor=='hero':continue
            def key(item):
                return 34<=item[1][offset]<=40
            for run,rows in groupby(group,key):
                if not run:continue
                part=list(rows)
                a=np.array([row for j,row in part])
                x=a[:,offset+2]
                camera=a[:,82]*7+a[:,80]
                delta=np.diff(x*7-camera)
                # The HGR scroll counter wraps every 256 seven-dot columns.
                delta=(delta+896)%1792-896
                p,q=part[0][0],part[-1][0]
                active=[mapping[stage,page] for page,_ in part]
                foot=[i for i,row in part if row[offset]==36]
                if actor=='hero' or name!='live':
                    fx=[i for i,_ in part if audio[stage].get(i)==(0xc52 if actor=='hero' else 0xc4f)]
                    assert fx==foot,(stage,name,p,fx,foot)
                if name=='live':
                    actor_start=0 if actor=='hero' else 3
                    np.testing.assert_array_equal(a[:,offset:offset+2],[v['actors'][actor_start:actor_start+2] for v in active])
                    if actor=='hero':
                        # Moving back before a door changes the starting
                        # column, but each stride must travel as far.
                        coords=np.array([v['actors'][2] for v in active])
                        movement=np.diff(coords*7-[v['cam'] for v in active])
                        assert not ((movement-delta)%(210 if stage>=4 else 1792)).any(),(stage,p,movement,delta)
                t=flip_times(stage)
                apple=(t[q-1]-t[p-1])*1000/APPLE_HZ
                gt=(active[-1]['j']-active[0]['j'])*104200*1000/6250000
                if name!='live':
                    assert 0<=gt-apple<=16.672,(stage,name,gt,apple)
                report.append([stage,name,actor,p,q,len(part),len(foot),x[0],x[-1],
                    camera[0],camera[-1],delta.sum(),round(apple,3),round(gt,3),
                    round(gt-apple,3),' '.join(map(str,foot))])
    for s,start,clips in [(2,9,[(180,214)]),(3,3,[(149,183)]),(4,7,[])]:
        raw=states(s)
        skip=clips+[(lo,hi) for _,scene,lo,hi in CUTS if scene==s]
        pages=[(p,raw[p-1]) for p in range(start,len(raw)+1) if not any(lo<=p<=hi for lo,hi in skip)]
        data.extend(row for p,row in pages)
        for _,block in groupby(enumerate(pages),lambda item:(item[1][0]-item[0],item[1][1][68])):
            segment(s,'live',[v for k,v in block])
    a=np.array(data)
    assert len(a)==4163 and len(records)==len(playback())
    cols=[96,97,98,112,113,114]
    np.testing.assert_array_equal(a[:21,cols],[r['actors'] for r in records[:21]])
    np.testing.assert_array_equal(a[:21,82]*7+a[:21,80],[r['cam'] for r in records[:21]])
    for sc,s,lo,hi in CUTS:
        raw=states(s)
        segment(s,sc,[(p,raw[p-1]) for p in range(lo,hi+1)])
    winner=states(5)
    for room,block in groupby(range(1061,1097),lambda p:winner[p-1,68]):
        segment(5,'live',[(p,winner[p-1]) for p in block])
    tail=winner[1060:1096]
    np.testing.assert_array_equal(tail[:,96:99],[r['actors'][:3] for r in records[-37:-1]])
    with (ROOT/'runs.csv').open('w',newline='') as out:
        w=csv.writer(out)
        w.writerow('stage,shot,character,page_from,page_to,poses,footfalls,x_first,x_last,camera_first,camera_last,net_hgr_dots,apple_ms,gt_ms,diff_ms,contact_pages'.split(','))
        w.writerows(sorted(report,key=lambda row:(row[0],row[3])))
    assert records[-1]['runStep']==604
    # The first nonrunning pose follows 16 running poses.
    print('Until first stop',round((flip_times(2)[25]-flip_times(2)[9])/1023,2),
          'vs',round((records[17]['j']-records[1]['j'])*16.672,2),'ms')
    print('Verified all run poses and footfalls, including',len(tail),'final running poses')
    print('Guard cutaway lengths',[hi-lo+1 for _,_,lo,hi in CUTS])

def check_guard(sc,op,image):
    _,scene,lo,hi=next(row for row in CUTS if row[0]==sc)
    assert 1<=op<=hi-lo+1
    a=states(scene)[lo+op-2]
    frame=poses()[a[62]+1,a[112],a[113]]
    y,x=np.nonzero(frame[58:96])
    y+=58
    dx=min(157-x.max(),max(2-x.min(),(a[114]-22)*4))
    if sc in (20,21):
        dx=min(dx,148-max(94,x.max()))
        # Neither the actor nor its shadow can cut across the right jamb.
        left=149+2*(op-1)
        if left<160:
            jamb=[36]*3+[63]*5+[42]*3
            assert (image[58:102,left:]==jamb[:160-left]).all()
    assert np.array_equal(image[y,x+dx],frame[y,x]),(sc,op,dx)

if __name__=='__main__':
    runs()
