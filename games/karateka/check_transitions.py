"""Native pin regression. Run scan.mjs 4700 --card --mixed with each
of --edges and --chord-probe. The latter also taps A+B during combat.
Use --trial --edges-only to inspect a single trial capture without writing files.
"""
import argparse
import hashlib
import json
import wave
from pathlib import Path

import numpy as np

build=Path(__file__).resolve().parents[2]/'build'
folder=build/'karateka/web/pair'
def check_seams(log,stem):
    p=np.fromfile(folder/(stem+'.outx'),'u1')
    idle=int(np.flatnonzero(p==224)[0])
    ramp=np.diff(p[:idle+1].astype(int))
    assert min(ramp)>=0 and max(ramp)<=5,(stem,min(ramp),max(ramp))
    transitions=[c for c in log["audio"] if c["id"]==20]
    expected=[14,11] if stem in ("edges","chord-test") else [14,11,8,9]
    assert [c["screen"] for c in transitions]==expected,(stem,transitions)
    gaps=0
    for cue in log['audio']:
        i=cue['firstPin']
        j=i+cue['lines']
        assert j>i>=idle and cue['lines']==cue['target'] and cue['bad']==0
        if cue['id']==20:assert j-i==204 and np.all(p[i:j]==224),(stem,cue,'scene pulse')
        assert p[i]==p[j-1]==224,(stem,cue,p[i],p[j-1])
        assert not np.any(p[idle:i]!=224),(stem,cue,'sound outside cue',idle)
        gaps+=i-idle
        idle=j
    assert not np.any(p[idle:]!=224)
    print(stem,len(log['audio']),'cues',gaps+len(p)-idle,'quiet lines',len(p),'total lines')
    return p

def check_climb(log, images, stem):
    # Use the uncompressed art, independently of both the SD rectangles and
    # the actual VGA scanout. The HUD also has a fixed, independent template.
    art=np.fromfile(build/'karateka/film-art-11.bin','u1').reshape(8,120,160)
    hud=np.zeros((5,160),dtype='u1')
    for x in range(2,72,5):
        for y,width in enumerate((1,2,3,2,1)):
            hud[y,x:x+width]=7
    scans=log['scans']
    start=next(i for i,s in enumerate(scans) if s['screen']==11)
    stop=next(i for i,s in enumerate(scans) if s['display']==2)
    first=log['commits'][0]
    assert first['n']==1 and first['screen']==1
    ordered=[]
    handoff=False
    # Never filter on ready, lit or screen here. Even a single blank refresh
    # between the last pose and the first playable frame must fail the test.
    for i in range(start,stop):
        s=scans[i]
        assert s['v']==i and s['t']-scans[i-1]['t']==104200,(stem,i,'missing refresh')
        assert s['ready']==1 and s['lit']==5 and not s['different'],(stem,i,'Mode 2 scan',s)
        assert s['snap']==s['image']==s['end'],(stem,i,'unstable frame',s)
        if s['screen']==11:
            assert not handoff and s['n']==0
            page=s['opening']
            assert 1<=page<=8,(stem,i,'invalid climb page',page)
            if page!=len(ordered):
                assert page==len(ordered)+1,(stem,i,'climb order',page)
                ordered.append(s['image'])
        else:
            handoff=True
            assert s['screen']==1 and len(ordered)==8,(stem,i,'handoff',s)
            assert s['display']==s['n']==int(i>=first['v']),(stem,i,'commit timing',s)
            page=8
        img=images[s['image']]
        assert np.array_equal(img[114:119],hud),(stem,i,'14 health triangles')
        assert np.array_equal(img,art[page-1]),(stem,i,page,'wrong pixels',np.count_nonzero(img!=art[page-1]))
    assert len(set(ordered))==8 and handoff and start<first['v']<stop
    assert np.array_equal(images[ordered[-1]],images[first['image']]),(stem,'climb to commit 1')
    # A cache warm-up must not extend the first climb pose. Quantise the
    # archived HGR flip times and allow one VGA refresh per SD update.
    times=json.loads((build/'karateka/play-2/run.json').read_bytes())['times'][:8]
    expected=[round((t[0]-times[0][0])*6250000/(1023000*104200)) for t in times]
    actual=[next(s['v'] for s in scans[start:stop] if s['screen']==11 and s['opening']==n)
            for n in range(1,9)]
    for n,(a,b) in enumerate(zip(np.diff(actual),np.diff(expected)),1):
        assert b<=a<=b+1,(stem,'climb hold',n,a,b)
    print(stem,stop-start,'Mode 2 scans, 8 full frames, 14 triangles, handoff to n=1 exact')
    return ordered

def check_first_kiai(log,stem,pins=None):
    # Apple play-2 flips 1..8 are the climb. The first shout is the
    # stance change on flip 31, after five footsteps, not part of the climb.
    audio=log['audio']
    assert [(e['n'],e['id']) for e in audio if e['screen']==11]==[(0,2),(0,20)],stem
    commits=log['commits']
    lesson=stem in ('lesson','verified','idle-demo') and len(commits)>=40 and commits[19]['state'][0]==11
    call=40 if lesson else 23
    steps=(5,9,13,17,18)
    assert [(e['n'],e['id'],e['beforeCommit']) for e in audio if e['screen']==1 and e['n']<=call]==[
        *((n,22,True) for n in steps),(call,23,False)],stem
    voice,=[e for e in audio if 23<=e['id']<=36 and e['n']<=call]
    assert (voice['screen'],voice['n'],voice['id'])==(1,call,23) and not voice['short'],(stem,voice)
    assert voice['lines']==voice['target']==11021 and not voice['bad'],(stem,voice)
    assert len(commits)>=call
    apple=json.loads((build/'karateka/web/pair/play-2.json').read_bytes())
    for n,c in enumerate(commits[:16 if lesson else 23],1):
        a=apple[n+7]
        assert c['n']==n and c['screen']==1 and a['id']==n+8
        assert c['state'][:10]==a['state'][:10],(stem,n,'opening fighter state')
    if lesson:
        # Stop the run, bow on B, then wait for the guard's response.
        bow=[11,12,13,13,13,13,12,11]
        assert [c['state'][0] for c in commits[19:27]]==bow
        assert [c['state'][4] for c in commits[22:30]]==bow
        assert commits[39]['state'][0]==6
        if stem!='lesson':assert commits[36]['keys']==192
    assert commits[call-1]['t']<=voice['t']<voice['end']
    if len(commits)>call:assert voice['end']<=commits[call]['t']
    windows=[s for s in log['scans'] if voice['t']<=s['t']<voice['end']]
    assert len(windows)>=20 and windows[-1]['v']-windows[0]['v']+1==len(windows)
    assert all(s['ready']==1 and s['screen']==1 and s['lit']==5 and not s['different']
               and s['n']==s['display']==call and s['play']==23 and s['image']==commits[call-1]['image']
               for s in windows),(stem,'unstable first kiai')
    if pins is not None:
        # One padding byte per 521-byte packet. Every 130 sample values
        # span 521 scanlines: four each, plus one more on sample 64.
        raw=np.fromfile(build/'karateka/voice-30-0/cartridge.pcm','u1')
        samples=raw[np.arange(len(raw))%521!=195]
        expected=np.repeat(192+samples,4+(np.arange(len(samples))%130==64))
        i=voice['firstPin']
        assert np.any(expected!=224) and np.array_equal(pins[i:i+voice['lines']],expected),(stem,'first kiai OUTX')
    print(stem,'stance kiai at commit',call,len(windows),'stable scans')
    return voice

def check(stem, export=True):
    log=json.loads((folder/(stem+'.json')).read_bytes())
    assert log['hash']==hashlib.sha256((build/'karateka-sd.gt1').read_bytes()).hexdigest()
    assert log['sdHash']==hashlib.sha256((build/'karateka.vhd').read_bytes()).hexdigest()
    assert log['stats']['frames']==55 and not log['stats']['dacErrors']
    pins=check_seams(log,stem)
    images=np.fromfile(folder/(stem+'.bin'),'u1').reshape(-1,120,160)
    # The regular audio checker only samples the actual playing window.
    # Inspect every gap, including loading, before and after each cue.
    quiet=log['audio'][0]['t']//200-300
    for cue in log['audio']:
        i=cue['firstPin']
        assert quiet<=i and np.all(pins[quiet:i]==224),(stem,cue,quiet)
        quiet=i+cue['target']
    assert np.all(pins[quiet:]==224)
    voice=check_first_kiai(log,stem,pins)
    i=voice['firstPin']
    if export:
        piece=pins[i-2500:i+voice['lines']+2500].astype('<i2')
        with wave.open(str(folder/(stem+'-kiai.wav')),'wb') as wav:
            wav.setparams((1,2,31250,0,'NONE','not compressed'))
            wav.writeframes(((piece-224)*1024).astype('<i2').tobytes())
    scans=log['scans']
    assert all(s['lit']==5 or (s['screen']==15 and 229<=s['opening']<=232 and s['lit']==0)
               for s in scans if s['ready']==1 and s['v']>=log['first'])
    # Actual scan samples, including transition frames, not atlas coordinates.
    ordered=check_climb(log,images,stem)
    assert not np.any(images[ordered[0],90:106,38:53]==63)
    assert not np.any(images[ordered[1:],101:105,38:53]==63)
    assert not np.any(images[ordered[-3:],100:103,42:57]==63)
    for c in log['commits'][:2]:
        img=images[c['image']]
        assert not np.any(img[94:96,45:74]==63)
        assert np.count_nonzero(img[94:96,45:74]==21)==6
    bad=[7,15,56]
    for k in ordered:
        assert not np.isin(images[k,96:102,44:51],bad).any()
    for c in log['commits'][:8]:
        assert any(s['image']==c['image'] for s in scans)
        assert not np.isin(images[c['image'],84:96,:85],bad).any()
    print(stem,len(pins),'pins',len(log['audio']),'cues, 8 opening poses OK')
    return pins,scans

def check_voice_frames(name):
    log=json.loads((folder/(name+'.json')).read_bytes())
    assert log['hash']==hashlib.sha256((build/'karateka-sd.gt1').read_bytes()).hexdigest()
    assert log['sdHash']==hashlib.sha256((build/'karateka.vhd').read_bytes()).hexdigest()
    pins=check_seams(log,name) if name!='mixed' else None
    check_first_kiai(log,name,pins)
    voices=[c for c in log['audio'] if 23<=c['id']<=36]
    assert len(voices)=={'verified':48,'lesson':48,'input':66,'mixed':1,'idle-demo':48}[name]
    count=0
    for cue in voices:
        # Only count complete refreshes contained in the voice interval.
        assert cue['lines']==cue['target'] and not cue['bad']
        frames=[s for s in log['scans'][cue['v']:cue['v']+150]
                if cue['t']+104200<=s['t']<=cue['end']]
        assert frames and len({s['image'] for s in frames})==1,(name,cue)
        assert all(s['lit']==5 and not s['different'] for s in frames),(name,cue)
        count+=len(frames)
    print(name,len(voices),'voices',count,'complete Mode 2 refreshes OK')

if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--trial',action='store_true',help='read trial captures and skip WAV export')
    group=parser.add_mutually_exclusive_group()
    group.add_argument('--edges-only',action='store_true',help='skip the chord-probe comparison')
    group.add_argument('--campaign',action='store_true')
    args=parser.parse_args()
    if args.trial:
        folder=build/'karateka/trial'
    p,a=check('edges',export=not args.trial)
    if not args.edges_only:
        q,b=check('chord-test',export=not args.trial)
        assert np.array_equal(p,q) and a==b
    if args.campaign:
        for name in ('verified','lesson','input','mixed','idle-demo'):
            check_voice_frames(name)
