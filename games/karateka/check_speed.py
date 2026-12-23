"""Compare stock-ROM action times, output frames and audio with a saved capture.

Pass --baseline DIR containing the archived scan.mjs pairs of .bin and .json.
The standalone arena measurement needs only the current capture.
"""
import argparse
import hashlib
import json
from collections import defaultdict
from pathlib import Path

import numpy as np

BUILD = Path(__file__).resolve().parents[2] / 'build'
NEW = BUILD / 'karateka/web/pair'
HZ = 6250000
SCAN = 104200


def read(folder, label):
    data = json.loads((folder / (label+'.json')).read_bytes())
    frames = np.memmap(folder / (label+'.bin'), mode='r', dtype='u1').reshape(-1,120,160)
    assert len(frames) == data['images']
    return data, frames


def compare(old, current):
    ref, previous = old
    recording, pixels = current
    n = len(recording['commits'])
    assert n and n <= len(ref['commits'])
    errors = []
    for a, b in zip(ref['commits'], recording['commits']):
        for key in ('stage','action','encounter','state'):
            assert a[key] == b[key], (key, a, b)
        diff = previous[a['image']] != pixels[b['image']]
        if diff.any():
            y, x = diff.nonzero()
            errors.append([b['n'], b['stage'], b['action'], int(diff.sum()),
                           int(x.min()), int(y.min()), int(x.max()), int(y.max())])
    # Include final music and cutscenes on a complete route.
    def sounds(data):
        return [(e['n'],e['screen'],e['id'],e['target']) for e in data['audio']
                if e['n'] < n or n == len(ref['commits'])]
    baseline, observed = sounds(ref), sounds(recording)
    if n == 55 and baseline != observed:
        # Old mixed recording stopped between the final hit and kick.
        assert baseline[-1][:3] == (55,1,16)
        assert observed == baseline + [(55,1,19,48)]
        print('Additional final kick captured after impact, 48 DAC lines')
    else:
        assert baseline == observed
    print(n, 'actions, changed images', len(errors), errors[:5])
    return errors


def summarize(capture, count):
    data, frames = capture
    commits = data['commits'][:count]
    # Use the exact last-visible-line comparison in kungfu-pressure.mjs.
    # Karateka has no hitStop byte. Report all combat refreshes first, then
    # separately classify the refreshes occupied by effect 16, 17 or 18.
    groups = defaultdict(lambda: [0,0])
    previous = None
    last_encounter = None
    # 60 physical refresh intervals at 521 lines x 200 clocks per line.
    # Keep every sound and every held pose in a continuous combat window.
    import collections
    window=collections.deque(maxlen=60)
    windows=[]
    for s in data['scans']:
        if s['n'] >= count:
            break
        c = commits[s['n']-1] if s['n'] else None
        if not (c and s['ready'] and 1 <= s['screen'] <= 4 and c['action'] == 0):
            previous = None
            window.clear()
            continue
        image = s['image']
        if previous is not None and last_encounter == c['encounter']:
            changed = image != previous and not np.array_equal(
                frames[image,48:96], frames[previous,48:96])
            window.append(int(changed))
            if len(window)==60:windows.append(sum(window))
            for key in ('duel', 'stage'+str(c['stage']),
                        'hitAudio' if s['play'] in (16,17,18) else 'outsideHitAudio'):
                groups[key][0] += 1
                groups[key][1] += int(changed)
        else:window.clear()
        previous, last_encounter = image, c['encounter']
    arena = {k:dict(scans=n, changes=m, fps=round(m*HZ/(n*SCAN),4))
             for k,(n,m) in groups.items() if n}
    # A change outside the active rows can still be scanned intact even
    # if the page address changed in that refresh. Check the complete
    # RGB image within each action's own interval (including the flip
    # scan), rather than looking for a matching pose elsewhere in play.
    scans = data['scans']
    missing=[]
    mixed=[]
    split=[]
    for j,c in enumerate(commits):
        stop=commits[j+1]['v'] if j+1<len(commits) else min(c['v']+5,len(scans)-1)
        if not any(s['image']==c['image'] and not s['different']
                   for s in scans[c['v']:stop+1]):
            missing.append(c['n'])
    for s in scans:
        if count<len(data['commits']) and s['n']>count:
            break
        if not s['ready'] or s['v']<data['first']:
            continue
        if s['image'] not in (s['snap'],s['end']) or s['different']:
            mixed.append(s['v'])
            rgb=frames[s['image']]
            if (np.array_equal(rgb[:114],frames[s['snap'],:114])
                    and np.array_equal(rgb[114:],frames[s['end'],114:])):
                split.append(s['v'])
    # Classify by actual playback time. A kick can run before the next
    # commit, and a shout can cross multiple physical refresh boundaries.
    # Keep the unfiltered intervals for the overall result.
    events = data['audio']
    index = 0
    gaps = []
    costs = defaultdict(list)
    for a,b in zip(commits,commits[1:]):
        if a['action'] or b['action'] or a['encounter']!=b['encounter']:
            continue
        while index<len(events) and events[index]['end']<=a['t']:
            index+=1
        j=index
        ids=[]
        while j<len(events) and events[j]['t']<b['t']:
            ids.append(events[j]['id'])
            j+=1
        group=('quiet' if not ids else
               'speech' if any(23<=n<=36 for n in ids) else
               'impact' if any(16<=n<=18 for n in ids) else
               'kick' if all(n==19 for n in ids) else 'other')
        gap=b['t']-a['t']
        gaps.append(gap)
        costs[group].append(gap)
    breakdown = {k:dict(count=len(v),meanMs=round(sum(v)*1000/(HZ*len(v)),3),
                        medianMs=round(float(np.median(v))*1000/HZ,3))
                 for k,v in costs.items()}
    total = commits[-1]['t']-commits[0]['t']
    return dict(gt1=data['hash'], commits=count, seconds=round(total/HZ,4),
                fullFPS=round((count-1)*HZ/total,4),
                duelFPS=round(len(gaps)*HZ/sum(gaps),4) if gaps else None,
                combatIntervals=len(gaps),
                combatByAudio=breakdown, missingScans=missing,
                mixedScans=mixed, earlyHealthScans=split,
                combatP95ms=round(float(np.percentile(gaps,95))*1000/HZ,3) if gaps else None,
                windows60=len(windows),
                medianChanges60=float(np.median(windows)) if windows else None,
                maxChanges60=max(windows,default=0),arena=arena)


def run(label, baseline):
    now = read(NEW, label)
    recording = now[0]
    assert recording['hash'] == hashlib.sha256((BUILD/'karateka-sd.gt1').read_bytes()).hexdigest()
    assert recording['sdHash'] == hashlib.sha256((BUILD/'karateka.vhd').read_bytes()).hexdigest()
    assert not recording['stats']['dacErrors']
    # The only allowed illuminated scanlines in Mode 2 are 0 and 2.
    masks=recording['stats']['masks']
    assert masks.get('5') and set(masks)<= {'0','5'},masks
    count = len(recording['commits'])
    results = dict(current=summarize(now,count))
    if baseline:
        prior = read(baseline,'input' if label in ('quick','serial') else label)
        if label in ('mixed','verified','input'):
            assert len(prior[0]['commits']) == count
        results['previous'] = summarize(prior,count)
        results['differences'] = compare(prior, now)
    for variant in ('previous','current'):
        if variant in results:
            x = results[variant]
            print(label,variant,x['gt1'][:8],x['fullFPS'],x['duelFPS'],x['arena'].get('duel'))
    (NEW/(label+'-speed.json')).write_text(json.dumps(results,indent=2))
    assert not results.get('differences')
    assert not results['current']['missingScans'], results['current']['missingScans'][:10]
    return results['current']


if __name__=='__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('labels',nargs='+')
    parser.add_argument('--baseline',type=Path)
    args = parser.parse_args()
    for label in args.labels:
        run(label,args.baseline)
