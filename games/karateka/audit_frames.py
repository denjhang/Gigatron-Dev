"""Join original flips, GT game submissions and physical scans, preserving gaps."""
import csv,json,sys,zlib,hashlib
from collections import defaultdict,Counter
from pathlib import Path
import numpy as np

D=Path(__file__).resolve().parents[2]/'build/karateka/web/pair'
def read(name):return json.loads((D/(name+'.json')).read_bytes())
def data(name):
    f=D/(name+'.bin')
    (D/(name+'.z')).write_bytes(zlib.compress(f.read_bytes(),2))
    return np.memmap(f,dtype='u1',mode='r').reshape(-1,120,160)
sources=['opening']+['play-'+str(k) for k in range(1,6)]
refs=[read(i) for i in sources]
original=[data(i) for i in sources]
for i in sources:
    (D/(i+'.hgr.z')).write_bytes(zlib.compress((D/(i+'.hgr')).read_bytes(),2))

# Pair by the ordinal since the same encounter started, never by similarity.
# A stage transition may already have incremented encounter on the last tick.
starts={2:[9,234,541,793,1224,1494,1831],3:[3,204,452,733,1007],
        4:[7,343,531,710,886],5:[1]}
offset={2:0,3:7,4:12,5:17}
cuts={0:(0,6,6),11:(2,8,8),7:(2,180,194),8:(3,1,2),12:(3,148,148),
      10:(3,149,163),9:(4,1,6),5:(5,1097,1117),6:(5,1118,1118)}
def cues(label,rows,record,movie):
    # Keep the order of multiple triggers, including short effects that
    # start in render() just before the associated commit. A transition
    # clang at the two room changes precedes the first page. Scene 1
    # has a single still, no actual HGR flip on the disk.
    d=D.parent.parent
    audio=json.loads((d/'gt-audio.json').read_bytes())
    by_page={(r['scene'],r['id']):r for r in rows if r['id']}
    by_commit={r['n']:r for r in rows if r['n']}
    for r in rows:
        r.update(appleCues=[],gtCues=[])
    boundaries=[]
    for scene,name in enumerate(sources):
        run=json.loads((d/name/'run.json').read_bytes())
        for event in run['events']:
            if not scene:page,_,pc,p,v,_=event
            else:
                page,pc=event[1:3]
                p=event[13] if pc==0xd00 else event[14]
                v=event[15]
            if pc==0xd00:t=audio['refs']['music-%d-%04x'%(0 if scene==1 else scene,p)]
            elif pc==0xdc0:t=23+7*v+[30,40,18,4,5,6,7].index(p)
            elif 0xc40<=pc<=0xc52:t=16+(pc-0xc40)//3
            else:continue
            if page==0:
                boundaries.append([scene,t])
                continue
            by_page[scene,page]['appleCues'].append(t)
    before=[]
    previous=None
    for e in record['audio']:
        screen=e['screen']
        if screen in (1,2,3,4):
            # An attack wave can play from render() before a flip or
            # from sound_events() immediately after the impact PCM.
            # Older pin traces lack the quick latch. On those captures
            # the second case starts within 5 ms of the preceding cue.
            tail=(e['short'] and e['id']==19 and previous is not None and
                  not previous['short'] and previous['n']==e['n'] and
                  0<=e['t']-previous['end']<31250)
            lead=e.get('beforeCommit', e['short'] and not tail)
            target=by_commit[e['n']+int(lead)]
        elif screen==12:
            assert e['id']==7
            target=by_page[3,148]
        elif screen in movie:
            scene,lo,hi=movie[screen]
            page=record['scans'][e['v']]['opening']+lo-1
            if screen==14 or (page<lo and screen in (8,9)):
                before.append([scene,e['id']])
                continue
            target=by_page[scene,page]
        else:
            raise AssertionError(e)
        target['gtCues'].append(e['id'])
        previous=e
    for r in rows:
        r['sound']=bool(r['appleCues'] or r['gtCues'])
        r['soundDiff']=r['appleCues']!=r['gtCues']
    assert sum(len(r['gtCues']) for r in rows)+len(before)==len(record['audio'])
    print(label,'audio before first flip',boundaries,'different pages',
          Counter(r['scene'] for r in rows if r['soundDiff']))
    return boundaries,before

def audit(label):
    if label=='mixed':
        refs=[[],[],read('mixed-ref')];original=[None,None,data('mixed-ref')]
        (D/'mixed-ref.hgr.z').write_bytes(zlib.compress((D/'mixed-ref.hgr').read_bytes(),2))
    else:
        refs,original=standard
    record=read(label)
    scans=record['scans']
    commits=record['commits']
    assert (D/(label+'.bin')).stat().st_size==19200*record['images']
    raw=data(label)
    if 'sd'==label:print('recorded GT1',record['hash'])
    clips=defaultdict(list)
    # scan.mjs timestamps each scan at row 515. GT updates only rows
    # 58..101 via the fighter table. Bind to the first beam pass over
    # row 58 following each commit, irrespective of image or ready flag.
    # Keep the stricter start-to-end refresh indicator separately.
    band_start=(480-58*4)*200
    by_n={}
    complete={s['n'] for s in scans if s['n'] and s['display']==s['n']
              and s['screen']==commits[s['n']-1]['screen']
              and s['image']==commits[s['n']-1]['image'] and not s['different']}
    for c in commits:
        v=c['v']
        if scans[v]['t']-band_start<c['t']:v+=1
        if v<len(scans):by_n[c['n']]=scans[v]
    suspect=[]
    for s in scans:
        i=s['v']
        if i<record['first'] or not s['ready']:continue
        screen=s['screen']
        if screen in cuts:
            if screen==0 and s['n']:continue
            if s['image']==s['snap']==s['end']:
                if not clips[screen] or s['image']!=clips[screen][-1]['image']:clips[screen].append(s)
        if s['image'] not in (s['snap'],s['end']) or s['different']:
            suspect.append(i)
    slots={}
    extras=defaultdict(list)
    for screen,(scene,first,last) in cuts.items():
        for k,s in enumerate(clips[screen]):
            if k+first<=last:slots[scene,k+first]=(None,s)
            else:extras[scene,last].append((None,s))
    if label in ('mixed','sd','quick','film','run','serial','final','pad','input','verified','idle-demo'):
        # The SD player exposes the actual page number, including repeats.
        # Use the first scanout even if the following one looks better.
        movie={**cuts,15:(0,1,511),14:(1,1,1),11:(2,1,8),7:(2,180,214),10:(3,149,183)}
        movie.update({k:(scene,start,last) for k,scene,start,last in
                      json.loads(Path(__file__).with_name('entrances.json').read_bytes())})
        slots={k:v for k,v in slots.items() if v[1]['screen']==12}
        extras.clear()
        for s in scans:
            if not s.get('opening') or not s['ready'] or s['screen'] not in movie:continue
            if s['screen']==15 and s['n']:continue  # The title after the ending belongs to the next run.
            scene,first,last=movie[s['screen']]
            if label=='mixed' and scene!=2:continue
            pos=first-1+s['opening']
            if pos<=last:slots.setdefault((scene,pos),(None,s))
    counts=Counter()
    for c in commits:
        scene=c['screen']+1
        if scene not in starts:continue
        j=min(len(starts[scene])-1,c['encounter']-offset[scene])
        assert j>=0
        start=starts[scene][j]
        end=starts[scene][j+1]-1 if j+1<len(starts[scene]) else (1096 if scene==5 else len(refs[scene]))
        pos=start+counts[scene,j]
        while (scene,pos) in slots or (pos<=end and refs[scene][pos-1]['view']=='fit'):pos+=1
        counts[scene,j]=pos-start+1
        s=by_n.get(c['n'],scans[c['v']])
        if pos<=end:slots[scene,pos]=(c,s)
        else:extras[scene,end].append((c,s))
    rows=[]
    pads={'mixed':'manual-pad.bin','input':'native-inputs.bin','pad':'native-inputs.bin'}
    pad=(D.parent.parent/pads[label]).read_bytes() if label in pads else None
    if pad:assert len(pad)==len(commits)
    def append(scene,a,c=None,s=None):
        v=s['v'] if s else None
        n=c['n'] if c else None
        diff=box=zone=pose=None
        if a and s:
            mask=original[scene][a['id']-1]!=raw[s['image']]
            diff=int(mask.sum())
            if diff:
                y,x=np.where(mask)
                box=list(map(int,(x.min(),y.min(),x.max(),y.max())))
            if c:
                zone=int(mask[58:102].sum())
                pose=sum(u!=w for u,w in zip(a['state'][:10],c['state'][:10]))
        flag='noGT' if not s else 'extra' if not a else 'diff' if diff else 'equal'
        rows.append(dict(scene=scene,id=a['id'] if a else None,n=n,v=v,flag=flag,diff=diff,
                         appleCycle=a['t'] if a else None,gtTick=s['t'] if s else None,
                         buttons=pad[n-1] if n and pad else None,
                         elapsedGT=c['t']-commits[n-2]['t'] if n and n>1 else None,
                         elapsedApple=a['t']-refs[scene][a['id']-2]['t'] if a and a['id']>1 else None,
                         gtImage=s['image'] if s else None,audio=s['play'] if s else None,
                         appleState=a['state'] if a else None,gtState=c['state'] if c else None,
                         box=box,band=zone,pose=pose,unsettled=bool(c and n not in complete),
                         scanDiff=bool(c and s['image']!=c['image'])))
    for scene,frames in enumerate(refs):
        for a in frames:
            key=scene,a['id']
            append(scene,a,*slots.get(key,()))
            for c,s in extras[key]:append(scene,None,c,s)
    assert sorted(r['n'] for r in rows if r['n'])==list(range(1,len(commits)+1))
    assert len([r for r in rows if r['id']])==sum(map(len,refs))
    boundaries,gtlead=cues(label,rows,record,movie) if label in ('verified','input','final','pad','idle-demo') else ([],[])
    stats=dict(Counter(r['flag'] for r in rows))
    stats.update(suspect=len(suspect),scanDiff=sum(r['scanDiff'] for r in rows),
                 noStable=sum(r['unsettled'] for r in rows))
    if label=='mixed':
        assert len(commits)==len(refs[2])-8==55
        assert not any(s['demo'] for s in scans if s['n'])
        assert all(r['pose']==0 and r['id']==r['n']+8 for r in rows if r['n'])
        assert not any(r['unsettled'] or r['scanDiff'] for r in rows)
        assert not record['stats']['dacErrors']
        assert all(s['lit'] in (0,5) and not s['different'] for s in scans if s['ready'] and s['v']>=record['first'])
        for kind,items in [('scans',scans),('audio',record['audio'])]:
            with (D/(label+'-'+kind+'.csv')).open('w',newline='') as f:
                w=csv.DictWriter(f,fieldnames=items[0].keys())
                w.writeheader()
                w.writerows(items)
    print(label,stats, {k:len(v) for k,v in clips.items()})
    stem=label+'-audit'
    (D/(stem+'.json')).write_text(json.dumps(dict(rows=rows,suspect=suspect,stats=stats,hash=record['hash'],sdHash=record.get('sdHash'),beforeFirstFlip=boundaries,gtBeforeFirstFlip=gtlead),
                                            separators=(',',':')))
    with (D/(stem+'.csv')).open('w',newline='') as f:
        w=csv.DictWriter(f,fieldnames=rows[0].keys())
        w.writeheader()
        w.writerows(rows)
standard=refs,original
for label in sys.argv[1:] or ['verified','input']:audit(label)
