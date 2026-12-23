"""Audit the demo using a real-clock capture and a separate GT pin trace.

Keep check_browser_route's single-clock verdict unchanged. For diagnostics
only, enumerate the actual scheduled buffers, checking every rendered PCM
sample against its GT pin position. Gaps are measured, never filled or
deleted. All outputs are measurements, never replacement audio.
"""
import argparse
from collections import Counter
from itertools import groupby
import csv
import hashlib
import json
from pathlib import Path
import sys

import numpy as np
from scipy.io import wavfile
from scipy.signal import butter, lfilter, resample_poly, sosfiltfilt

sys.path.insert(0,str(Path(__file__).resolve().parent))
import check_browser_route as sound
from check_canvas_route import BASE, WEB, SCAN_MS, locate
import check_cadence as cadence
import check_original_sound
import check_recording


def read(path):
    return json.loads(path.read_bytes())


def rows(path):
    with path.open(encoding='utf8',newline='') as f:
        return list(csv.DictReader(f))


def write(path,data):
    with path.open('w',encoding='utf8',newline='') as f:
        writer=csv.DictWriter(f,fieldnames=list(data[0]))
        writer.writeheader()
        writer.writerows(data)


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def clock_intervals(folder,rate):
    # All sample coordinates refer to the WAV, including the initial delay.
    packets=[json.loads(x) for x in (folder/'audio.jsonl').read_text().splitlines()]
    gaps=[]
    end=last=None
    for seq,p in enumerate(packets):
        assert p['seq']==seq and p['rate']==rate and p['context']==1
        assert p['sample']==p['start'] and p['backend']=='offline'
        assert end is None or p['sample']==end
        end=p['sample']+p['count']
        for pos,n,delta,when in p['edges']:
            if last is not None:
                assert pos-last==delta and delta>=0
                if delta:
                    gaps.append(dict(first=last,end=pos,samples=delta,
                        seconds=round(last/rate,6),ms=round(delta*1000/rate,3),
                        submittedLateMs=round((when-last)*1000/rate,3)))
            last=pos+n
    return gaps


def inspect_audio(folder,log,doc,out):
    rate=doc['rate']
    assert rate==48000
    a,b=doc['integerRatio']
    first,phase,pin=doc['first'],doc['phase'],doc['anchorPin']
    pins=np.memmap(WEB/'pair/verified.outx','u1','r')
    assert digest(WEB/'pair/verified.outx')==doc['outxSha256']
    hz,pcm=wavfile.read(folder/'audio.wav',mmap=True)
    assert rate==hz and pcm.ndim==1 and pcm.dtype==np.float32
    gaps=clock_intervals(folder,rate)
    events=doc['cues']
    assert len(events)==len(log['audio'])==1018
    end=doc['end']
    offset=0
    ranges=[]
    for g in gaps:
        lo,hi=g['first'],g['end']
        g['peakPCM16']=float(np.max(abs(pcm[lo:hi]))*32768)
        g['borderPCM16']=float(max(abs(pcm[lo-1]),abs(pcm[hi]))*32768)
        if hi<=first or lo>=end+offset:continue
        g['pinTimelineSample']=lo-offset
        g['cueIndices']=[e['index'] for e in events if e['first']<lo-offset<e['end']]
        ranges.append((lo-offset,offset))
        offset+=hi-lo
    assert len(pcm)>=end+offset
    ranges.append((end,offset))
    origin=first-min(rate//4,(pin*a+phase)//b)
    errors=np.zeros(end-first,dtype=bool)
    state=np.zeros(1)
    peak=0
    for stop,delta in ranges:
        for pos in range(origin,stop,rate*4):
            last=min(pos+rate*4,stop)
            j=np.arange(pos-first,last-first,dtype=np.int64)
            raw=(pins[pin+(j*b+phase)//a].astype(float)-224)*sound.GAIN
            expected,state=lfilter(*sound.DC,raw,zi=state)
            start=max(pos,first)
            if start>=last:continue
            got=pcm[start+delta:last+delta].astype(float)*32768
            err=abs(got-expected[start-pos:])
            assert np.isfinite(err).all()
            peak=max(peak,float(err.max()))
            errors[start-first:last-first]=err>sound.LIMIT
        origin=stop
    def actual(index):
        return index+next(delta for stop,delta in ranges if index<stop)
    # Test the raw wall-clock recording against the stored Apple waveform
    # with no per-event lag search, time stretch, or amplitude fitting.
    band=butter(6,[250,3400],fs=44100,btype='bandpass',output='sos')
    cues=[]
    masks=errors.copy()
    catalog=read(BASE/'gt-audio.json')['tracks']
    for e,s in zip(events,log['audio'],strict=True):
        i=e['id']
        assert (i,e['pin'])==(s['id'],s['firstPin']) and not s['bad']
        left,right=e['first'],e['end']
        x,y=actual(left),actual(right-1)+1
        lo,hi=left-first,right-first
        masks[lo:hi]=False
        samples=pcm[x:y].astype(float)*32768
        mx=float(np.max(abs(samples)))
        corr=None
        quiet=None
        if y-x==right-left and i!=20:
            fs,orig=wavfile.read(WEB/f'apple{i}.wav')
            assert fs==44100
            signal=resample_poly(samples,147,160)
            n=min(len(signal),len(orig))
            aa,gt=orig[:n],signal[:n]
            if e['kind']=='speech':
                aa,gt=sosfiltfilt(band,np.stack((aa,gt)),axis=1)
                quiet=min(float(np.sqrt(np.mean(part*part))) for part in np.array_split(samples,round(len(samples)/480)))
            if np.std(gt)>0:
                corr=round(float(np.corrcoef(aa,gt)[0,1]),6)
        scan=log['scans'][s['v']]
        cues.append(dict(index=e['index'],id=i,kind=e['kind'],screen=e['screen'],
            page=scan['opening'],action=e['action'],scan=s['v'],seconds=round(x/rate,6),
            startSample=x,endSample=y,gapSamples=(y-x)-(right-left),
            appleMs=round(catalog[i]['cycles']*1000/1023000,4),
            gtMs=round((right-left)*1000/rate,4),peakPCM16=round(mx,5),
            strictStatus=e['status'],scheduledErrors=int(errors[lo:hi].sum()),
            correlation=corr,minVoice10msRms=round(quiet,4) if quiet is not None else None))
    write(out/'cues.csv',cues)
    calls=[r for r in cues if r['kind']=='speech']
    write(out/'calls.csv',calls)
    assert len(calls)==48
    # The ROM emits startup sound before the title. Audit the subsequent
    # quiet title and story separately from the score-anchored comparison.
    frames=rows(out/'route.csv')
    origin=json.loads((folder/'frames.jsonl').read_text().splitlines()[int(frames[0]['seq'])])['clock']
    early=pcm[round(origin*rate):first]
    return dict(gaps=gaps,extraSamples=offset,samplesChecked=end-first,
        scheduledErrors=int(errors.sum()),scheduledPeakErrorPCM16=peak,
        scheduledErrorsOutsideCues=int(masks.sum()),
        preScorePeakPCM16=round(float(abs(early).max())*32768,6),
        kinds=dict(Counter(e['kind'] for e in events)),muted=[r['index'] for r in cues if r['peakPCM16']<1],
        firstVoice=calls[0],voiceIds=dict(Counter(r['id'] for r in calls)),
        validVoiceCount=sum(1 for r in calls if r['correlation'] is not None and
            r['correlation']>=.97 and r['minVoice10msRms']>=10 and not r['scheduledErrors']),
        voiceCorr=[min(values),max(values)] if (values:=[r['correlation'] for r in calls if r['correlation'] is not None]) else [],
        clipped=int(np.count_nonzero(abs(pcm)>=1))),cues

def source_check(archive,out):
    assert digest(BASE/'apple-export/browser/events.json')==digest(archive/'apple-export/browser/events.json')
    check_recording.check(archive,out/'source-pages.csv')
    traces=check_original_sound.timeline(archive)
    (out/'source-audio.json').write_text(json.dumps(traces),encoding='utf8')


def reference(archive,out,cues):
    # The cold recording loses the last duel. Use the separately archived
    # winning branch for chapter five only. Keep its provenance explicit.
    ch5=read(BASE/'play-5/run.json')
    assert ch5['events']==read(archive/'apple-export/chapter5/events.json')['events']
    assert digest(BASE/'play-5/pages.hgr')==digest(WEB/'pair/play-5.hgr')
    ending=rows(archive/'apple-export/chapter5/frames.csv')
    states=(BASE/'play-5/actors.bin').read_bytes()
    assert len(ending)*256==len(states)
    for n,row in enumerate(ending):
        assert int(row['page'])==n+1
        for key in check_recording.STATE:
            assert int(row['zp_'+key])==states[n*256+int(key,16)]
    traces=read(out/'source-audio.json')
    pages=rows(out/'source-pages.csv')
    cold={}
    for scene in (0,2,3,4,5):
        group=[r for r in pages if int(r['scene'])==scene]
        cold[scene]=dict(pages=len(group),hgr=sum(r['hgr_match']=='True' for r in group),
                         states=sum(r['actor_match']=='True' for r in group) if scene else None)
    # The GT demo follows the interactive branch after the title, without
    # replaying the Apple attract fight or the losing restart.
    music=[]
    for scene in (0,2,3,4):
        for e in traces[str(scene)]:
            if scene==0 and e['page']>344:continue
            if 16<=e['track']<=36:continue
            music.append((scene,e['page'],e['track']))
    finish=read(archive/'apple-export/chapter5/report.json')['end_cycle']
    for e in ch5['events']:
        if e[2]!=0xd00:continue
        track=check_original_sound.identify(5,e[2],e[13],e[14],e[15])
        cycles=read(BASE/'gt-audio.json')['tracks'][track]['cycles']
        if e[0]+cycles<=finish:
            music.append((5,e[1],track))
    got=[r for r in cues if r['kind']=='music']
    table=[]
    # Pair by chapter and occurrence, never match a missing cliff theme
    # against a later gate victory with the same score identifier.
    by_chapter={0:[r for r in got if r['screen'] in (14,15)],
                2:[r for r in got if r['screen'] in (11,1,7)],
                3:[r for r in got if r['screen'] in (2,8,10)],
                4:[r for r in got if r['screen'] in (3,9)],
                5:[r for r in got if r['screen'] in (4,5,6)]}
    for scene in by_chapter:
        expected=[(p,i) for s,p,i in music if s==scene]
        observed=by_chapter[scene]
        for n in range(max(len(expected),len(observed))):
            page,track=expected[n] if n<len(expected) else (None,None)
            r=observed[n] if n<len(observed) else {}
            status='matched' if track==r.get('id') else 'missing' if not r else 'extra' if track is None else 'different'
            table.append(dict(source='chapter5' if scene==5 else 'cold',scene=scene,
                applePage=page,appleTrack=track,gtIndex=r.get('index'),gtTrack=r.get('id'),
                gtScreen=r.get('screen'),gtPage=r.get('page'),gtAction=r.get('action'),
                seconds=r.get('seconds'),correlation=r.get('correlation'),status=status))
    write(out/'music.csv',table)
    return dict(cold=cold,winningPages=len(ending),expectedMusic=len(music),playedMusic=len(got),
        sequence=dict(Counter(r['status'] for r in table)),differences=[r for r in table if r['status']!='matched'])


def video_check(log,vid,out,cues):
    scans=log['scans']
    canvas=rows(out/'route.csv')
    transitions=[]
    for r in vid['physical']['blackRuns']:
        i,j=r['firstV'],r['lastV']
        before,after=scans[i-1],scans[j+1]
        group=('title' if before['screen']==after['screen']==15 else
               'same-screen reload' if before['screen']==after['screen'] else 'scene transition')
        seq=next((int(x['seq']) for x in canvas if int(x['v'])==i),None)
        transitions.append(dict(**r,kind=group,seq=seq,beforeScreen=before['screen'],
            afterScreen=after['screen'],beforeAction=before['n'],afterAction=after['n'],
            readyScans=sum(s['ready'] for s in scans[i:j+1]),
            cueStarts=' '.join(str(e['id']) for e in cues if i<=e['scan']<=j)))
    write(out/'black.csv',transitions)
    cad=cadence.report(log)
    (out/'cadence.json').write_text(json.dumps(cad,indent=2),encoding='utf8')
    missing=[]
    committed=[]
    seen=Counter(s['image'] for s in scans)
    for c in log['commits']:
        v=cadence.visible(c,scans)
        committed.append(dict(action=c['n'],screen=c['screen'],encounter=c['encounter'],
            state=cadence.ACTIONS[c['action']],image=c['image'],submitScan=c['v'],
            displayedScan=v,scansWithImage=seen[c['image']]))
        if v is None:
            missing.append(dict(action=c['n'],scan=c['v'],image=c['image'],scansWithImage=seen[c['image']],
                observedNearby=[s['v'] for s in scans[c['v']-2:c['v']+4] if s['image']==c['image']]))
    write(out/'actions.csv',committed)
    falls=[]
    for key,group in groupby(log['commits'],key=lambda c:(c['encounter'],c['action'])):
        encounter,action=key
        if action!=cadence.ACTIONS.index('down'):continue
        part=list(group)
        cues_here=[c for c in cues if c['kind']=='music' and part[0]['n']<=c['action']<=part[-1]['n']]
        falls.append(dict(encounter=encounter,first=part[0]['n'],last=part[-1]['n'],
            actions=len(part),endPose=part[-1]['state'][4],
            scores=' '.join(str(c['id']) for c in cues_here)))
    write(out/'falls.csv',falls)
    # No inference about the physical monitor. The timestamps are taken
    # from canvas submission, before the browser or GPU presents it.
    times=np.array([float(r['canvasHoldErrorMs']) for r in canvas if r['canvasHoldErrorMs']])
    stats={k:vid[k] for k in ('complete','passed','pixelExact','returnedToTitle','matched',
        'missing','extra','rasterErrors','physicalErrors','timingOutliers','canvasLateByOneScan',
        'canvasEarlyByOneScan','maxAbsCanvasHoldErrorMs','maxAbsAudioHoldErrorMs')}
    stats.update(scans=vid['physical']['scans'],actions=len(log['commits']),
        durationSec=round(float(canvas[-1]['canvasMs'])/1000,4),
        p95AbsErrorMs=round(float(np.percentile(abs(times),95)),3),actionTimingExceptions=missing,
        blackCount=len(transitions),blackSeconds=round(sum(r['durationMs'] for r in transitions)/1000,3),
        byType=dict(Counter(r['kind'] for r in transitions)),film=cad['film'],
        fallsWithoutScore=[f for f in falls if not f['scores']])
    return stats


def audit(session,archive,source_ready=False):
    folder=locate(session)
    out=BASE/'browser-video'/folder.name
    vid=read(out/'route.json')
    doc=read(BASE/'browser-audio'/(folder.name+'-audio')/'route-verified.json')
    log=read(WEB/'pair/verified.json')
    assert vid['physical']['gt1']==doc['gt1']==log['hash']==digest(WEB/'gt/karateka-sd.gt1')
    assert vid['physical']['sd']==doc['sd']==log['sdHash']==digest(WEB/'gt/sd.vhd')
    assert Path(doc['capture']).resolve()==(folder/'audio.wav').resolve()
    assert doc['clock']['clockMode']=='128-frame wall clock' and doc['completeFromAnchor']
    if not source_ready:source_check(archive,out)
    audio,cues=inspect_audio(folder,log,doc,out)
    video=video_check(log,vid,out,cues)
    source=reference(archive,out,cues)
    strict={k:doc[k] for k in ('passed','completeFromAnchor','secondsChecked','counts','stats',
            'checkedFloat32Sha256','outxSha256','clockGaps','tolerancePCM16')}
    result=dict(session=folder.name,gt1=log['hash'],sd=log['sdHash'],rom=digest(WEB/'gt/gigatron.rom'),
        recordingSha256=digest(folder/'audio.wav'),video=video,strictAudio=strict,
        scheduledAudio=audio,apple=source)
    result['passed']=bool(video['passed'] and strict['passed'] and not source['differences']
                          and audio['validVoiceCount']==48 and not audio['scheduledErrors']
                          and not video['actionTimingExceptions'] and not video['fallsWithoutScore'])
    (out/'campaign.json').write_text(json.dumps(result,indent=2)+'\n',encoding='utf8')
    print(out/'campaign.json')
    print('video',video['matched'],'timing outliers',video['timingOutliers'])
    print('strict audio',strict['passed'],'gaps',strict['clockGaps'],'sample errors by submitted buffer',
          audio['scheduledErrors'],'calls',audio['validVoiceCount'])
    print('music by chapter',source['sequence'])
    return result['passed']


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('session')
    parser.add_argument('--archive',type=Path,default=BASE,help='original build/karateka archive')
    parser.add_argument('--source-ready',action='store_true',help='reuse source checks for this same session')
    args=parser.parse_args()
    raise SystemExit(0 if audit(args.session,args.archive,args.source_ready) else 1)
