"""Compare the single Apple2js browser take with the fixed GT audio route.

No emulator is started. Sequence numbers come from the Apple speaker soft
switch and the GT HSYNC audio bytes, never a microphone or soundtrack mix.
"""
import argparse
import csv
import gzip
import hashlib
import json
from pathlib import Path
import struct

import numpy as np

D=Path(__file__).resolve().parents[2]/'build/karateka'
A=D/'apple-export/browser'
P=D/'web/pair'
CLOCK=1023000
catalog=json.loads((D/'gt-audio.json').read_bytes())
events=json.loads((A/'events.json').read_bytes())['events']

def identify(s,pc,ptr,p,v):
    if pc==0xd00:
        return catalog['refs']['music-%d-%04x'%(0 if s==1 else s,ptr)]
    if pc==0xdc0:
        return 23+7*v+(30,40,18,4,5,6,7).index(p)
    if 0xc40<=pc<=0xc52 and not (pc-0xc40)%3:
        return 16+(pc-0xc40)//3

def timeline(archive=D):
    edges=[]
    for path in sorted((archive/'apple-browser').glob('*.gz')):
        # Avoid decompressing 48K RAM and 560x192 RGBA for each page.
        with gzip.open(path) as f:
            n,k=struct.unpack('<II',f.read(8))
            f.read(n)
            edges.append(np.frombuffer(f.read(4*k),'<u4'))
    edges=np.concatenate(edges).astype(np.int64)
    traces={}
    for s in range(6):
        actual=[]
        for e in events:
            if e['type']!='sound' or e['scene']!=s:continue
            pc=e['regs']['pc']
            t=identify(s,pc,e['music'],e['voice'],e['variant'])
            assert t is not None
            start=e['regs']['cycles']
            track=catalog['tracks'][t]
            raw=edges[e['edge']:e['edge']+track['edges']]-start
            saved=np.fromfile(D/track['name']/'edges.bin','<u4')
            assert len(raw)==len(saved) and len(raw)>0
            same=np.array_equal(raw,saved)
            actual.append(dict(scene=s,page=e['page'],track=t,cycle=start,
                seconds=round(start/CLOCK,6),address=f'${pc:04X}',
                score=f"${e['music']:04X}" if pc==0xd00 else '',
                length_ms=round(track['cycles']*1000/CLOCK,4),
                edges=len(raw),edge_match=int(same),edge_offset_max_cycles=int(np.abs(raw-saved).max()),
                edge_sha256=hashlib.sha256(raw.astype('<u4').tobytes()).hexdigest()))
        # Cross-reference with the already archived per-overlay traces.
        if 1<=s<=4:
            prior=[]
            for e in json.loads((D/f'play-{s}/run.json').read_bytes())['events']:
                t=identify(s,e[2],e[13],e[14],e[15])
                if t is not None:prior.append((e[1],t))
            assert [(x['page'],x['track']) for x in actual]==prior,s
        traces[s]=actual
    return traces

def audit(session,full=False):
    take,=list((D/'browser-captures').glob('*'+session))
    doc=D/'browser-audio'/(take.name+'-audio')
    audio=json.loads((doc/'report.json').read_bytes())
    assert audio['mode']=='demo' and audio['passed']
    traces=timeline()
    with (doc/'apple-cues.csv').open('w',newline='') as f:
        writer=csv.DictWriter(f,list(traces[0][0]))
        writer.writeheader()
        for scene in traces.values():writer.writerows(scene)
    attract=[x for x in traces[0] if 350<=x['page']<=372]
    landing=[x for x in traces[2] if 8<=x['page']<=31]
    assert [x['track'] for x in attract]==[2,22,22,22,22,22,23]
    assert [x['track'] for x in landing]==[2,20,22,22,22,22,22,23]
    assert attract[0]['edge_match'] and attract[0]['edge_sha256']==landing[0]['edge_sha256']
    gt=[audio['music'],*audio['footsteps'],audio['voice']]
    compare=[]
    for o,a,k in zip(attract,[x for x in landing if x['track']!=20],gt,strict=True):
        assert o['track']==a['track']==k['track']
        gtTime=k['first']/audio['rate']
        delay=(gtTime-gt[0]['first']/audio['rate'])-(a['cycle']-landing[0]['cycle'])/CLOCK
        compare.append(dict(track=a['track'],apple_demo_page=o['page'],apple_play_page=a['page'],
            apple_demo_s=o['seconds'],apple_play_s=a['seconds'],gt_browser_s=round(gtTime,6),
            relative_drift_ms=round(delay*1000,4),minus_idle_ms=round((delay-(5 if a['track']!=2 else 0))*1000,4),
            correlation=k['match']))
    report=dict(take=take.name,apple_event_counts={i:len(v)for i,v in traces.items()},
        apple_edges_matching={i:sum(x['edge_match'] for x in v)for i,v in traces.items()},
        landing=compare,apple_transition_click=landing[1],gt_transition='preserved duration, muted',
        next_song=next(x for x in traces[2] if x['track']<16 and x['page']>8))
    if full:
        gtlog=json.loads((doc/'route-verified.json').read_bytes())
        assert gtlog['passed'] and gtlog['completeFromAnchor']
        assert gtlog['gt1']==hashlib.sha256((D.parent/'karateka-sd.gt1').read_bytes()).hexdigest()
        cues=gtlog['cues']
        summary=[]
        for c in cues:
            if c['id']<16 or c['id']>=37:
                summary.append([c['seconds'],c['id'],c['action'],c['screen']])
        assert [x[1] for x in summary[:6]]==[0,6,7,1,5,2]
        assert summary[6][1]==4 and summary[6][2]==146
        assert summary[-1][1]==15
        # Lock at the first playable climb theme. Keep the two entry pulses
        # before the first HGR pages of the gate and palace in this stream.
        lo = next(e['index'] for e in cues if e['id']==2)
        hi = next(e['index'] for e in cues if e['screen']==4)
        source = [e for s in (2,3,4) for e in traces[s]]
        assert len(source)==hi-lo==1468
        paired=[]
        for a,b in zip(source,cues[lo:hi],strict=True):
            assert a['track']==b['id'] and b['status']==('silent-match' if a['track']==20 else 'match')
            assert not b['errors'] and not b['clockGaps']
            paired.append(dict(scene=a['scene'],apple_page=a['page'],track=a['track'],kind=b['kind'],
                apple_s=a['seconds'],gt_s=b['seconds'],gt_index=b['index'],gt_action_at_start=b['action'],
                apple_ms=a['length_ms'],gt_ms=round(1000*b['samples']/gtlog['rate'],4),
                apple_edges=a['edges'],exact_source_edges=a['edge_match'],
                source_edge_max_cycles=a['edge_offset_max_cycles'],gt_status=b['status'],
                gt_peak_pcm16=round(b['recordedPeak'],4)))
        with (doc/'cue-pairs.csv').open('w',newline='') as stream:
            writer=csv.DictWriter(stream,list(paired[0]))
            writer.writeheader()
            writer.writerows(paired)
        report.update(gt_music=summary,gt_cue_counts=gtlog['counts'],
            paired_through_hawk=len(paired),before_first_page=sum(x['apple_page']==0 for x in paired),
            source_edge_max_cycles=max(x['source_edge_max_cycles'] for x in paired))
        print(len(paired),'paired browser cues through the falcon, including two entry pulses')
    (doc/'original-timing.json').write_text(json.dumps(report,indent=2))
    print(report['apple_event_counts'],report['apple_edges_matching'])
    print('matched landing speaker toggles',landing[0]['edges'])
    for line in compare:print(line)
    print('first victory',report['next_song'])

if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('session')
    parser.add_argument('--full',action='store_true')
    args=parser.parse_args()
    audit(args.session,args.full)
