"""Compare pin captures, Apple II flips and both unmodified GT runs."""
from collections import Counter
from pathlib import Path
from hashlib import sha256
import csv,json,sys
import numpy as np

BASE=Path(__file__).resolve().parents[2]/'build'
D=BASE/'karateka/web/pair'
def read(name):return json.loads((D/name).read_bytes())
def rows(name):return np.memmap(D/(name+'.bin'),mode='r',dtype='u1').reshape(-1,19200)
def hashfile(path):return sha256(path.read_bytes()).hexdigest()
def csvout(name,records):
    with (D/name).open('w',newline='') as stream:
        w=csv.DictWriter(stream,fieldnames=list(records[0]))
        w.writeheader()
        w.writerows(records)
def rate(ticks,count):return round(count*6250000/ticks,4)

source=['opening']+['play-'+str(k)for k in range(1,6)]
ref=[rows(k)for k in source]
photos={15:(0,1,511),14:(1,1,1),11:(2,1,8),7:(2,180,214),
        8:(3,1,2),10:(3,149,183),9:(4,1,6),5:(5,1097,1117),6:(5,1118,1118)}
entrances=json.loads(Path(__file__).with_name('entrances.json').read_bytes())
photos.update({k:(scene,start,last)for k,scene,start,last in entrances})
audio=json.loads((BASE/'karateka/gt-audio.json').read_bytes())
songs=[]
for n in range(1,6):
    events=json.loads((BASE/f'karateka/play-{n}/run.json').read_bytes())['events']
    for e in events:
        if e[2]==0xd00:songs.append(audio['refs']['music-%d-%04x'%(0 if n==1 else n,e[13])])
assert songs.pop()==15
# Keep all 511 Apple flips in the audit. Pages 345..511 are the disk's
# attract loop. The GT hands off directly from page 344 to the live cliff.
prologue=[(entry[0],t) for entry in json.loads((BASE/'karateka/film.json').read_bytes())
          if 229<=entry[0]<=344 for t in entry[-1]]
assert prologue==[(236,6),(320,16),(321,7),(329,1),(342,5)]
def read_trace(scene):
    return json.loads((BASE/f'karateka/play-{scene}/run.json').read_bytes())['events']

sys.path.insert(0,str(Path(__file__).resolve().parent))
from lettering import story_frame
from check_film import MANUAL_STORY,check as check_film

def cue_differences(label,pages):
    # Keep both original lists, even for deliberate differences. A skipped
    # attract-loop page is distinct from a mistimed cue on a paired action.
    diffs=[]
    for r in pages['rows']:
        assert r['soundDiff']==(r['appleCues']!=r['gtCues'])
        if not r['soundDiff']:continue
        key=r['scene'],r['id']
        if key==(0,233):why='theme shared with tower'
        elif r['scene']==0 and 345<=r['id']<=511:why='replaced attract loop'
        elif r['flag']=='noGT':why='unpaired Apple page'
        elif r['flag']=='extra':why='unpaired GT action'
        else:why='different triggers'
        diffs.append(dict(scene=r['scene'],page=r['id'],commit=r['n'],scan=r['v'],
                          apple=r['appleCues'],gt=r['gtCues'],reason=why))
    csvout(label+'-cue-differences.csv',diffs)
    return Counter(d['reason'] for d in diffs)

def compare_tempo(timings,physical,sub,manual):
    # Use consecutive Apple flips and GT commits for the same two poses.
    # Exclude gaps, scene changes and the demo's deliberate five-second wait.
    # Long PCM and held poses inside a matched interval remain in both clocks.
    by_n={r['n']:r for r in physical}
    for gap in timings:
        n=gap['commit']
        a,b=by_n[n],by_n[n+1]
        gap.update(appleScene=a['scene'],applePage=a['id'],appleNextPage=b['id'],
                   appleCycles=None,appleMs=None,gtMinusAppleMs=None)
        if n==1 and not manual:continue
        if a['scene']!=b['scene'] or a['pose']!=0 or b['pose']!=0:continue
        if b['id']!=a['id']+1:continue
        cycles=b['appleCycle']-a['appleCycle']
        assert cycles>0 and cycles==b['elapsedApple']
        gap.update(appleCycles=cycles,appleMs=round(cycles/1023,3),
                   gtMinusAppleMs=round(gap['ticks']/6250-cycles/1023,3))
    def summary(group):
        count=len(group)
        apple=sum(t['appleCycles'] for t in group)/1023000
        gt=sum(t['ticks'] for t in group)/6250000
        return dict(intervals=count,appleSeconds=round(apple,4),gtSeconds=round(gt,4),
                    appleUpdatesPerSecond=round(count/apple,4),gtUpdatesPerSecond=round(count/gt,4),
                    gtToAppleDuration=round(gt/apple,4),
                    slowerGTIntervals=sum(t['ticks']*1023000>t['appleCycles']*6250000 for t in group))
    paired=[t for t in timings if t['appleCycles'] is not None]
    duel=[t for t in paired if sub[t['commit']-1]['action']==sub[t['commit']]['action']==0
          and sub[t['commit']-1]['encounter']==sub[t['commit']]['encounter']]
    return dict(paired=summary(paired),duel=summary(duel),unpaired=len(timings)-len(paired),
                byScene={k:summary([g for g in paired if g['appleScene']==k])
                         for k in sorted({g['appleScene'] for g in paired})})

def check(label,manual):
    a=read(label+'.json')
    pages=read(label+'-audit.json')
    pixels=rows(label)
    shots=a['scans'];sub=a['commits'];sounds=a['audio']
    assert pages['hash']==a['hash'] and pages['sdHash']==a['sdHash']
    assert a['hash']==hashfile(BASE/'karateka-sd.gt1')
    assert a['sdHash']==hashfile(BASE/'karateka.vhd')
    assert len(pixels)==a['images']
    first_kiai=check_film(label,a,pixels.reshape(-1,120,160))
    rom=hashfile(BASE/'emulator/resources/gigatron.rom')
    assert rom=='3b3be025f31b1e9158d61b37ef7393e4fcd536f43ce89e707823c307e43c1e59'
    assert all(s['lit'] in (0,5)for s in shots if s['ready'] and s['v']>=a['first'])
    route=np.fromfile(BASE/'karateka/native-route.bin',dtype='u1').reshape(-1,259)
    assert len(route)==len(sub)
    for n,c in enumerate(sub):
        fields=[96,97,98,111,112,113,114,127,182,183,62,68,77,144,145,167]
        expect=route[n,:3].tolist()+route[n,3:][fields].tolist()
        assert [c['stage'],c['encounter'],c['action']]+c['state']==expect,(n,c,expect)
    assert sub[-1]['stage']==5 and shots[-1]['screen']==15
    assert set(c['encounter']for c in sub)==set(range(18))
    assert not any(c['unknown']for c in sub)
    # Every life mark has the same five-row footprint, even at 23/5.
    meters={}
    for c in sub:
        hero,guard=c['state'][8:10]
        if c['encounter']==0 and c['state'][6]>44:guard=0
        key=hero,guard
        if key not in meters:
            assert hero+guard<=28
            meter=np.zeros((5,160),dtype='u1')
            for side,(count,ink) in enumerate(((hero,7),(guard,56))):
                half=meter[:,::-1] if side else meter
                for x in range(2,5*count+2,5):
                    for y,width in enumerate((1,2,3,2,1)):half[y,x:x+width]=ink
            meters[key]=meter
        observed=pixels[c['image']].reshape(120,160)[114:119]
        assert np.array_equal(observed,meters[key]),(label,c['n'],key,'health triangle')
    # Both routes open on the human-controlled first battle page.
    assert not shots[sub[0]['v']]['demo']
    assert all(shots[c['v']]['demo']==int(not manual) for c in sub[1:])
    # Page 329 has a shout, an impact and a kick. The kick must still
    # play after the other two cues. Check all door contacts in order.
    door=[e for e in sounds if e['n']==3509 and e['screen']==3 and e['id']==19 and e['short']]
    assert len(door)==1 and door[0]['target']==door[0]['lines']==48 and not door[0]['bad'],door
    bad=[e for e in sounds if e['bad'] or e['target']!=e['lines']]
    assert not bad,bad[:5]
    assert [(shots[e['v']]['opening'],e['id']) for e in sounds if e['screen']==15]==prologue
    assert [e['id'] for e in sounds if e['screen']==14]==[0,20]
    assert [e['id'] for e in sounds if e['screen']==11]==[2,20]
    actual=[e['id']for e in sounds if e['screen']!=15 and (e['id']<16 or e['id']>=37)]
    assert actual==songs,(actual,songs)
    for k,scene,start,last in entrances:
        events=json.loads((BASE/f'karateka/play-{scene}/run.json').read_bytes())['events']
        expected=[16+(e[2]-0xc40)//3 for e in events if start<=e[1]<=last and 0xc40<=e[2]<=0xc52]
        assert [e['id'] for e in sounds if e['screen']==k]==expected,(k,expected)
    # The original raster remains the baseline in the audit. Check the
    # SD decoder separately against the redrawn six-bit movie masters.
    targets={k:np.memmap(BASE/f'karateka/film-art-{k}.bin',mode='r',dtype='u1').reshape(-1,19200) for k in photos}
    for k,(scene,start,end) in photos.items():
        assert len(targets[k])==end-start+1
    seen=Counter();wrong=[];difflines=[];first_scan={};last_scan={}
    actors=[]
    for s in shots:
        k=s['screen']
        if not s['ready'] or s['v']<a['first']:continue
        if s['different']:difflines.append(s['v'])
        if k not in photos or not s['opening'] or (k==15 and s['n']):continue
        scene,start,last=photos[k]
        idx=start+s['opening']-1
        assert idx<=last
        seen[scene,idx]+=1
        first_scan.setdefault((scene,idx),s['v']);last_scan[scene,idx]=s['v']
        expected=targets[k][idx-start]
        if k==15 and 9<=idx<=228:
            expected=np.frombuffer(story_frame(s['scroll']),dtype='u1')
        if s['different'] or not np.array_equal(pixels[s['image']],expected):
            wrong.append((scene,idx,s['v']))
    missing=[(scene,i)for scene,start,last in photos.values() if scene
             for i in range(start,last+1)if (scene,i)not in seen]
    assert not missing and not wrong,(missing[:5],wrong[:5])
    story={6,73} if label in MANUAL_STORY else set(range(6,229))
    assert {i for scene,i in seen if scene==0}==story|set(range(229,345))
    assert seen[1,1]>=215 and seen[0,6] and seen[0,73]
    assert label in MANUAL_STORY or seen[0,6]==300
    # Retain the dwell of every movie page, including identical repeats.
    # Single snapshots and end-of-scene records have no next flip.
    durations=[]
    for screen,(scene,lo,hi) in photos.items():
        frames=read(source[scene]+'.json')
        for page in range(lo,hi+1):
            key=scene,page
            if not seen.get(key):continue
            ticks=frames[page]['t']-frames[page-1]['t'] if page<len(frames) else None
            durations.append(dict(scene=scene,page=page,screen=screen,fromVGA=first_scan[key],
                                  toVGA=last_scan[key],refreshes=seen[key],
                                  gtMs=round(seen[key]*104200/6250,3),
                                  appleMs=round(ticks/1023,3) if ticks else None))
    csvout(label+'-movies.csv',durations)
    by_id={(r['scene'],r['id']):r for r in pages['rows'] if r['id']}
    assert len(by_id)==sum(map(len,ref))
    # Stage 1 is driven by the recorded keyboard latch. Check all 2,079
    # flips, all original cue triggers and every user-controller bit.
    ids={}
    for i in range(1,len(ref[2])+1):
        r=by_id[2,i]
        if any(scene==2 and lo<=i<=hi for scene,lo,hi in photos.values()):
            assert r['n'] is None and r['gtImage'] is not None,(i,r)
        else:
            assert r['pose']==0 and r['n']==len(actors)+1,(i,r)
            actors.append(i)
            ids[r['n']]=i
    assert len(actors)==1955
    def cliff(i):
        return pixels[by_id[2,i]['gtImage']].reshape(120,160)
    # A repeated snowcap used to enter the sky from the right at #11.
    # The first roof appears at #23. The fallen guard at #1830 must
    # remain on the left until the cut to the last cliff encounter.
    for i in range(9,23):
        assert not (cliff(i)[30:46,128:]==63).any(),i
    assert (cliff(1830)[86:96,16:68]==63).sum()>120
    assert (cliff(365)[89:94,54:75]==0).sum()<25
    # The disk ran the tower and opening as independent loops. Both call
    # theme 0. The combined sequence keeps the tower call and page 233.
    assert [i for i in range(1,345) if by_id[0,i]['soundDiff']]==[233]
    assert by_id[0,233]['appleCues']==[0] and by_id[0,233]['gtCues']==[]
    assert [(i,t) for i in range(229,345) for t in by_id[0,i]['appleCues']]==[(233,0),*prologue]
    assert [(i,t) for i in range(229,345) for t in by_id[0,i]['gtCues']]==prologue
    assert all(by_id[0,i]['flag']=='noGT' and not by_id[0,i]['gtCues'] for i in range(345,512))
    assert all(not by_id[2,i]['soundDiff'] for i in range(1,len(ref[2])+1))
    assert by_id[2,8]['appleCues']==by_id[2,8]['gtCues']==[2,20]
    assert by_id[2,31]['appleCues']==by_id[2,31]['gtCues']==[23]
    assert by_id[2,31]['n']==first_kiai['n']==23
    assert shots[first_kiai['v']]['demo']==int(not manual)
    differences=cue_differences(label,pages)
    # A guard outside the usual duel strip once left a second body
    # at the right edge. Check the clear area up to the fort transition.
    edge=[i for i in actors if 255<=i<1830 and
          by_id[2,i]['appleState'][6]-by_id[2,i]['appleState'][2]<=14]
    assert len(edge)==1293
    for i in edge:
        assert not pixels[by_id[2,i]['gtImage']].reshape(120,160)[58:89,136:].any(),i
    latch=(BASE/'karateka/play-2/pad.bin').read_bytes()
    assert bytes(latch[i-1] for i in actors)==(BASE/'karateka/native-inputs.bin').read_bytes()[:len(actors)]
    expected=[]
    for e in read_trace(2):
        pc=e[2]
        if pc==0x0d00:cue=audio['refs']['music-2-%04x'%e[13]]
        elif pc==0x0dc0:cue=23+7*e[15]+[30,40,18,4,5,6,7].index(e[14])
        elif 0x0c40<=pc<=0x0c52:cue=16+(pc-0x0c40)//3
        else:continue
        expected.append((e[1],cue))
    # Cross-check the timing classification with the combat flags.
    # On a contact action the first kick follows the impact; a second
    # kick at the same commit number belongs to the incoming action.
    post={i for i,z in enumerate(route[:,3:],1)
          if z[0x45] and (z[0x42] or z[0x43] or z[0x4e] or z[0x97]
                            or (route[i-1,2]==5 and not z[0x90] and z[0x94]==254 and z[0xa4]<z[0xa5]))}
    heard=[]
    for effect in sounds:
        k=effect['screen']
        n=effect['n']
        lead=effect['short']
        if 1<=k<=4 and effect['id']==19 and n in post:
            post.remove(n)
            lead=False
        if 'beforeCommit' in effect and 1<=k<=4:
            assert effect['beforeCommit']==lead,effect
        if k==1:
            page=ids[n+int(lead)]
        elif k in photos and photos[k][0]==2:
            page=photos[k][1]-1+shots[effect['v']]['opening']
        else:continue
        heard.append((page,effect['id']))
    assert not post,sorted(post)[:5]
    assert len(expected)==len(heard)==683
    assert expected[:8]==[(8,2),(8,20),(14,22),(18,22),(22,22),(26,22),(27,22),(31,23)]
    for side,signals in [('appleCues',expected),('gtCues',heard)]:
        assert [(i,t) for i in range(1,len(ref[2])+1) for t in by_id[2,i][side]]==signals
    assert heard==expected,[(i,a,b) for i,(a,b) in enumerate(zip(heard,expected))if a!=b][:8]
    csvout(label+'-cliff-audio.csv',[dict(page=i,apple=t,gt=v)
                                       for (i,t),(_,v) in zip(expected,heard)])
    # The gate overlay has two title pages, a cut to the villain and
    # two guard introductions. Every other flip is an interactive update.
    assert pages['beforeFirstFlip']==pages['gtBeforeFirstFlip']==[[1,0],[1,20],[3,20],[4,20]]
    gate=[]
    gate_pad=(BASE/'karateka/play-3/pad.bin').read_bytes()
    for i in range(1,len(ref[3])+1):
        r=by_id[3,i]
        if any(scene==3 and lo<=i<=hi for scene,lo,hi in photos.values()):
            assert r['n'] is None and r['gtImage'] is not None,(i,r)
        else:
            assert r['pose']==0 and r['n']==len(actors)+len(gate)+1,(i,r)
            assert r['appleState'][13:]==r['gtState'][13:],(i,r)
            gate.append(i)
    assert len(gate)==1231
    # Catch the missing gate entrance, premature full guard, missing
    # diving hawk and absent lowered portcullis on the raster itself.
    def gate_pixels(i):
        return pixels[by_id[3,i]['gtImage']].reshape(120,160)
    assert (gate_pixels(3)[58:89,:36]==7).sum()>700
    assert not gate_pixels(9)[58:89,112:138].any()
    assert (gate_pixels(9)[58:89,142:]==63).sum()>80
    assert (gate_pixels(255)[73:89,80:96]==56).sum()>60
    assert (gate_pixels(1233)[78:89,115:143]==63).sum()>90
    assert bytes(gate_pad[i-1] for i in gate)==(BASE/'karateka/native-inputs.bin').read_bytes()[len(actors):len(actors)+len(gate)]
    gaudio=[]
    for i in range(1,len(ref[3])+1):
        r=by_id[3,i]
        assert r['gtCues']==r['appleCues'],(i,r['gtCues'],r['appleCues'])
        gaudio.extend(dict(page=i,apple=t,gt=v) for t,v in zip(r['appleCues'],r['gtCues']))
    assert len(gaudio)==398
    palace_keys=(BASE/'karateka/play-4/pad.bin').read_bytes()[6:]
    assert len(palace_keys)==977
    assert palace_keys==(BASE/'karateka/native-inputs.bin').read_bytes()[3186:4163]
    paudio=[]
    for i in range(1,984):
        r=by_id[4,i]
        if i>=7:
            assert r['n']==3180+i and r['pose']==0,(label,i,r)
        assert r['gtCues']==r['appleCues'],(label,i,r['gtCues'],r['appleCues'])
        paudio.extend(dict(page=i,apple=t,gt=v) for t,v in zip(r['appleCues'],r['gtCues']))
    assert len(paudio)==385
    csvout(label+'-palace-audio.csv',paudio)
    assert by_id[4,514]['gtCues']==[30]
    assert by_id[4,914]['gtCues']==[34,19]
    assert by_id[4,983]['gtCues']==[4] and sub[4163]['screen']==4
    def palace(i):
        return pixels[by_id[4,i]['gtImage']].reshape(120,160)
    assert not palace(7)[58:89,90:135].any(),(label,'early palace guard')
    assert (palace(83)[58:90,90:148]==63).sum()>50
    assert (palace(983)[87:96,109:144]!=36).any() and (palace(983)[87:96,109:144]==63).any()
    # No blank, missing princess, or new stage geometry when the live
    # actor buffer yields to the joint animation. Include not-ready scans.
    closing=shots[sub[-2]['v']+1:last_scan[5,1117]+1]
    assert closing and all(s['lit']==5 and not s['different'] for s in closing)
    prior=pixels[sub[-2]['image']].reshape(120,160)
    for k in {s['image'] for s in closing}:
        f=pixels[k].reshape(120,160)
        assert (f[62:86,106:125]==63).sum()>=25,(label,k,'Mariko missing')
        assert np.array_equal(f[:58],prior[:58]) and np.array_equal(f[102:112],prior[102:112])
        assert np.array_equal(f[58:102,:64],prior[58:102,:64]),(label,k,'moving pillar')
        assert np.array_equal(f[58:102,144:],prior[58:102,144:]),(label,k,'moving stairs')
    csvout(label+'-gate-audio.csv',gaudio)
    for k,scene,start,last in entrances:
        assert all(np.array_equal(pixels[by_id[scene,i]['gtImage']],targets[k][i-start]) for i in range(start,last+1))
    late=sum((y['late']-x['late'])%256 for x,y in zip(sub,sub[1:]))
    segments=Counter()
    for s in shots:
        if s['ready'] and s['image']not in (s['snap'],s['end']):segments[s['screen']]+=1
    # End-to-end includes the entire game interval. Never count a held
    # scanout as a new movement. AI turns and repeated poses remain visible.
    span=sub[-1]['t']-sub[0]['t']
    rate_all=rate(span,len(sub)-1)
    # A held pose, a partially scanned image or a black transition cannot
    # earn an extra action. Count a changed complete display once per commit.
    visible={r['n']:r['gtImage'] for r in pages['rows'] if r['n'] and not r['unsettled']
             and not r['scanDiff'] and not shots[r['v']]['different'] and shots[r['v']]['lit']==5}
    physical=[r for r in pages['rows'] if r['n']]
    assert len(set(r['v'] for r in physical))==len(sub)
    for r in physical:
        c=sub[r['n']-1]
        s=shots[r['v']]
        assert 0<=s['t']-49600-c['t']<104200
        assert s['lit']==5 and not s['different'] and s['image']==c['image'],r
    order=[visible[n] for n in sorted(visible)]
    changed=sum(a!=b for a,b in zip(order,order[1:]))
    intervals=[y['t']-x['t'] for x,y in zip(sub,sub[1:])]
    p95=round(float(np.percentile(intervals,95))/6250,3)
    # Measure the actual interval of the playing flag. Short effects run
    # concurrently with drawing and must never be deducted as stalls.
    timings=[]
    cursor=0
    for c,next_c in zip(sub,sub[1:]):
        start,end=c['t'],next_c['t']
        while cursor<len(sounds) and sounds[cursor]['end']<=start:cursor+=1
        j=cursor
        overlap=blocking=0
        events=[]
        while j<len(sounds) and sounds[j]['t']<end:
            e=sounds[j];j+=1
            ticks=min(e['end'],end)-max(e['t'],start)
            events.append(str(e['id']))
            if e['id'] in (19,21,22) and e['screen'] in (1,2,3,4):overlap+=ticks
            else:blocking+=ticks
        timings.append(dict(commit=c['n'],stage=c['stage'],encounter=c['encounter'],
                            nextCommit=next_c['n'],ticks=end-start,ms=round((end-start)/6250,3),
                            audio=' '.join(events),blockingTicks=blocking,otherAudioTicks=overlap))
    assert sum(e['ticks'] for e in timings)==span
    tempo=compare_tempo(timings,physical,sub,manual)
    csvout(label+'-timings.csv',timings)
    duel=[(y['t']-x['t']) for x,y in zip(sub,sub[1:])if x['encounter']==y['encounter'] and x['action']==y['action']==0]
    scenes=[]
    for k in range(len(ref)):
        recordings=[r for r in pages['rows'] if r['scene']==k]
        paired=[r for r in recordings if r['pose'] is not None]
        wrong_pose=[r['id'] for r in paired if r['pose']]
        scenes.append(dict(scene=k,sourcePages=len(ref[k]),pairedActions=len(paired),
                          stateDiff=len(wrong_pose),firstStateDiff=wrong_pose[0] if wrong_pose else None,
                          missingGT=sum(r['flag']=='noGT' for r in recordings),
                          extraGT=sum(r['flag']=='extra' for r in recordings),
                          equalPixels=sum(r['flag']=='equal' for r in recordings),
                          bandPixelsDifferent=sum(r['band'] for r in paired),
                          appleTriggers=sum(len(r['appleCues']) for r in recordings),
                          gtTriggers=sum(len(r['gtCues']) for r in recordings),
                          triggerDiff=sum(r['soundDiff'] for r in recordings)))
    csvout(label+'-scenes.csv',scenes)
    report={'gt1':a['hash'],'sd':a['sdHash'],'rom':rom,'manual':manual,
            'commits':len(sub),'refreshes':len(shots),'first':sub[0]['v'],'last':sub[-1]['v'],
            'gateActions':len(gate),'gateCues':len(gaudio),'palaceActions':len(palace_keys),'palaceCues':len(paudio),'physicalScans':len(physical),'lifeMeterPatterns':len(meters),'edgeChecks':len(edge),'cliffActions':len(actors),
            'cliffCues':len(heard),'cliffMatchedOriginalCues':len(expected),
            'firstKiai':dict(apple=[2,31,23],commit=first_kiai['n'],scan=first_kiai['v']),
            'sharedTowerTheme':dict(apple=[0,233,0],gtBeforeFirstFlip=[1,0]),
            'retiredAttractPages':[345,511],'cueDifferences':differences,
            'firstDivergence':next(([r['scene'],r['id']]for r in pages['rows']if r['pose']),None),
            'openingPages':sum(1 for k in seen if k[0]==0),'openingScans':sum(v for k,v in seen.items()if k[0]==0),
            'otherMoviePages':sum(1 for k in seen if k[0]),'movieErrors':len(wrong),
            'audioTriggers':len(sounds),'dacLines':a['stats']['lines'],'dacErrors':a['stats']['dacErrors'],
            'campaignMusic':actual,'mixedByScreen':segments,'differentLines':len(difflines),
            'spanSeconds':round(span/6250000,4),
            'appleTiming':tempo,
            'longAudioSeconds':round(sum(t['blockingTicks'] for t in timings)/6250000,4),
            'completeActionScans':len(order),'changedActions':changed,'changedActionFPS':rate(span,changed),
            'p95ActionMs':p95,'eventsLate':late,'fullFPS':rate_all,'duelFPS':rate(sum(duel),len(duel)),
            'audit':pages['stats']}
    print(label,json.dumps(report))
    (D/(label+'-report.json')).write_text(json.dumps(report,indent=2))
    csvout(label+'-audio.csv',sounds)
    csvout(label+'-scans.csv',shots)
    return sub,report

if __name__=='__main__':
    names=sys.argv[1:]or ['verified','input']
    demo,summary=check(names[0],names[0] in ('input','pad'))
    for name in names[1:]:
        pad,serial=check(name,name in ('input','pad'))
        assert len(demo)==len(pad)
        for a,b in zip(demo,pad):
            for k in ('screen','stage','encounter','action','state'):
                assert a[k]==b[k],(a['n'],k,a[k],b[k])
        print('All',len(pad),'actions match between',names[0],'and',name)
