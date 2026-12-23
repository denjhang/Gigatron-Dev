"""Verify native idle takeover, title cut, complete demo and exact badge pixels."""
import argparse
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0,str(Path(__file__).resolve().parent))
from check_film import check as check_film,load

# Keep the gold-on-black DEMO PLAY template independent of the captured ROM.
BADGE=np.array([[15 if c=='#' else 0 for c in row] for row in (
    '##..###.#.#.###..##..#....#..#.#',
    '#.#.#...###.#.#..#.#.#...#.#.#.#',
    '#.#.##..###.#.#..##..#...###..#.',
    '#.#.#...#.#.#.#..#...#...#.#..#.',
    '##..###.#.#.###..#...###.#.#..#.',
)],dtype='u1')

def check(name,route,original,trial=False):
    log,frames=load(name,trial)
    voice=check_film(name,log,frames)
    assert len(log['commits'])==len(route['commits'])==4412
    start=log['commits'][0]['v']
    scans=log['scans']
    # Count physical refreshes, independently of the wrapping ROM counter.
    auto=next(s['v'] for s in scans[start:] if s['demo'])
    assert auto-start==300,(start,auto)
    assert all(s['screen']==1 and s['ready']==1 and s['n']==s['display']==1
               and s['image']==log['commits'][0]['image'] and s['lit']==5 and not s['different']
               for s in scans[start:auto])
    assert scans[auto]['t']-scans[start]['t']==300*104200
    assert all(s['demo'] for s in scans[auto:log['commits'][-1]['v']+1])
    assert len(set(c['encounter'] for c in log['commits']))==18
    assert log['commits'][-1]['stage']==5 and scans[-1]['screen']==15
    assert any(s['screen']==6 and s['ready'] for s in scans[log['commits'][-1]['v']:])
    assert scans[-1]['ready'] and scans[-1]['opening']==6 and scans[-1]['image']==scans[log['first']]['image']
    assert not any(s['demo'] for s in route['scans'][route['commits'][0]['v']:route['commits'][-1]['v']])
    badge=frames[log['commits'][1]['image'],97:102,64:96]
    print(name,auto-start,'refreshes idle',len(scans),'scans')
    print('\n'.join(''.join('#' if v==15 else '.' for v in row) for row in badge))
    assert set(badge.ravel())=={0,15} and np.count_nonzero(badge)>60
    assert np.array_equal(badge,BADGE),(name,'DEMO PLAY lettering')
    assert np.array_equal(frames[scans[log['commits'][1]['v']]['image'],97:102,64:96],BADGE)
    # Both no-input routes must reach the original stance and first shout
    # under live demo control, with the badge visible throughout the call.
    assert auto<log['commits'][22]['v']<=voice['v']
    first=scans[voice['v']]
    assert first['demo']==1 and first['n']==23 and first['play']==23
    assert np.array_equal(frames[first['image'],97:102,64:96],BADGE)
    assert not any(e['n'] and e['t']<scans[auto]['t'] for e in log['audio'])
    different=[]
    for j,(c,r) in enumerate(zip(log['commits'],route['commits'])):
        for field in ('n','screen','stage','action','encounter','state'):
            assert c[field]==r[field],(j,field)
        f=frames[c['image']]
        # Rows 112, 113 and 119 use the black page around the health bar.
        # Gate scroll data must be completely outside the visible 160 dots.
        if c['screen'] in (1,2,3,4):
            assert not f[[112,113,119],:].any(),(j+1,c['screen'],'health surround')
        target=original[r['image']].copy()
        if j:target[97:102,64:96]=badge
        if not np.array_equal(f,target):different.append(j+1)
    assert not different,(len(different),different[:20])
    def cues(data):
        return [(c['n'],c['screen'],c['id'],c['lines']) for c in data['audio'] if c['n']]
    assert cues(log)==cues(route)
    print('4412 actions, all pixels outside the label and all campaign cues identical')

if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--trial',action='store_true')
    args=parser.parse_args()
    route,original=load('input',args.trial)
    check_film('input',route,original)
    for name in ('idle-demo','verified'):
        check(name,route,original,args.trial)
