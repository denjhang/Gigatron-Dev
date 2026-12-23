"""Verify native idle takeover, title cut, complete demo and exact badge pixels."""
import argparse
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0,str(Path(__file__).resolve().parent))
from check_film import check as check_film,load,D
from check_transitions import check_voice_frames

# Keep the gold-on-black DEMO PLAY template independent of the captured ROM.
BADGE=np.array([[15 if c=='#' else 0 for c in row] for row in (
    '##..###.#.#.###..##..#....#..#.#',
    '#.#.#...###.#.#..#.#.#...#.#.#.#',
    '#.#.##..###.#.#..##..#...###..#.',
    '#.#.#...#.#.#.#..#...#...#.#..#.',
    '##..###.#.#.###..#...###.#.#..#.',
)],dtype='u1')

def check_fighters(log,frames):
    """Both fighter silhouettes must survive the drawing order at contact."""
    import json
    from sprite_art import clean_pose
    raw=(D/'native-poses.bin').read_bytes()
    poses={}
    for j,key in enumerate(json.loads((D/'native-poses.json').read_text())['meta']):
        img=clean_pose(raw[j*19200:(j+1)*19200],key)
        poses[tuple(key)]=np.frombuffer(img,'u1').reshape(120,160)[58:89]
    shifts=(0,0,0,0,0,0,2,5,8,11,14,16,19,22,25)
    samples=[]
    for c in log['commits']:
        lo,hi,x,_,gl,gh,g=c['state'][:7]
        d=g-x
        if c['action'] or c['stage']!=1 or not 5<=d<=14 or lo not in (2,3,4,22):continue
        a=np.roll(poses[0,lo,hi],-shifts[d],axis=1)
        b=np.roll(poses[1+c['state'][10],gl,gh],shifts[d],axis=1)
        if not np.any((a!=0)&(b!=0)):continue
        actual=frames[c['image'],58:89]
        lost=np.count_nonzero((b!=0)&(a==0)&(actual==0))
        samples.append((c['n'],lo,lost))
    return samples

def check_scenery(log,frames):
    import json
    from cutaway import cutaway
    from scenery import STONE,INDIGO,CEDAR
    # Scanout, including any duplicate refreshes, must show the same eight
    # filled columns between the jambs from the closure onward.
    closed=set()
    for s in log['scans']:
        if s['ready'] and s['screen']==15 and 320<=s['opening']<=344:
            f=frames[s['image']]
            assert np.all(f[58:100,15:23]!=0) and np.all(f[100,14:26]==42)
            closed.add(s['opening'])
    assert len(closed)==25
    for i,scene,start,end in json.loads(Path(__file__).with_name('entrances.json').read_text()):
        want=np.frombuffer(cutaway(i,scene,start,end),'u1').reshape(-1,120,160)
        flags=np.fromfile(D/f'play-{scene}/actors.bin','u1').reshape(-1,256)
        pages={}
        for s in log['scans']:
            if s['ready'] and s['screen']==i and s['opening']:
                n=s['opening']-1
                assert np.array_equal(frames[s['image']],want[n]),(i,n,s['v'])
                pages[n]=s['image']
        assert list(pages)==list(range(len(want))),(i,pages)
        for n,img in pages.items():
            hud=np.zeros((5,160),dtype='u1')
            for j in range(int(flags[start-1+n,183])):
                x=157-5*j
                for y,width in enumerate((1,2,3,2,1)):
                    hud[y,x-width+1:x+1]=56
            assert np.array_equal(frames[img,114:119],hud),(i,n,'enemy HP')
    for c in log['commits']:
        f=frames[c['image']]
        color={1:STONE,2:CEDAR,3:INDIGO,4:INDIGO}[c['screen']]
        assert np.all(f[102:110,48:110]==color),(c['n'],'floor')
        if c['screen']==1 and c['encounter']==0 and 21<c['n']<60:
            assert np.all(f[40:58,116:124]==[63,63,7,6,6,6,2,0]),c['n']
            assert np.all(f[40:58,141:151]==[63,63,7,6,6,6,6,6,2,0]),c['n']
    print('Door closure, both posts, solid floors and all seven enemy shots OK')

def check_handoffs(name,log):
    from check_cadence import visible
    scans=log['scans']
    commits=log['commits']
    # A correct RAM snapshot is insufficient if a cut replaces the image
    # before the beam reaches it. Bind each action to the first legal scan.
    for c in commits:
        assert visible(c,scans) is not None,(name,'unscanned action',c['n'])
    start=next(s['v'] for s in scans if s['screen']==15 and s['opening']==344)
    for s in scans[start:]:
        assert s['lit']==5 and not s['different'],(name,'blank or torn scan',s['v'])
        assert s['image'] in (s['snap'],s['end']),(name,'mixed scene',s['v'])
    fall=[c for c in commits if c['encounter']==6 and c['action']==1]
    assert [c['state'][4] for c in fall]==[14,15,16,17,18,19,19]
    assert [e['n'] for e in log['audio'] if e['id']==4 and
            fall[0]['n']<=e['n']<=fall[-1]['n']]==[fall[-1]['n']]
    cues=[e['id'] for e in log['audio']]
    assert sum(i<16 or i>=37 for i in cues)==36
    assert sum(23<=i<=36 for i in cues)==48
    print(name,len(commits),'visible actions, full cliff fall and score, no blackout through credits')


def check(name,route,original,trial=False):
    log,frames=load(name,trial)
    voice=check_film(name,log,frames)
    check_handoffs(name,log)
    check_handoffs('lesson',route)
    check_scenery(log,frames)
    impacts=check_fighters(log,frames)
    assert {2,3,4,22}=={lo for n,lo,lost in impacts}
    assert not any(lost for n,lo,lost in impacts),[r for r in impacts if r[2]][:6]
    print(len(impacts),'contact poses with intact guard silhouettes')
    if not trial:check_voice_frames(name)
    pad=(D/'lesson-pad.bin').read_bytes()
    assert len(log['commits'])==len(route['commits'])==len(pad)
    assert not any(x&0x30 for x in pad)
    assert all(c['hurt'] in (0,4) and not c['unknown'] for c in log['commits'])
    assert set(c['strike'] for c in log['commits'])==set(range(9))|{255}
    assert 2 in pad and 192 in pad and set((136,128,132,72,64,68))<=set(pad)
    assert not log['stats']['dacErrors']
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
    badge=frames[log['commits'][1]['image'],2:7,64:96]
    print(name,auto-start,'refreshes idle',len(scans),'scans')
    print('\n'.join(''.join('#' if v==15 else '.' for v in row) for row in badge))
    assert set(badge.ravel())=={0,15} and np.count_nonzero(badge)>60
    assert np.array_equal(badge,BADGE),(name,'DEMO PLAY lettering')
    assert np.array_equal(frames[scans[log['commits'][1]['v']]['image'],2:7,64:96],BADGE)
    # Both no-input routes must reach the original stance and first shout
    # under live demo control, with the badge visible throughout the call.
    assert auto<log['commits'][39]['v']<=voice['v']
    first=scans[voice['v']]
    assert first['demo']==1 and first['n']==40 and first['play']==23
    assert np.array_equal(frames[first['image'],2:7,64:96],BADGE)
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
        assert c['keys']==pad[j],(j,c['keys'],pad[j])
        if j:
            assert np.array_equal(f[2:7,64:96],BADGE)
            assert not f[:9,34:64].any() and not f[:9,96:].any()
            for bit,x,y,ink in [(1,12,4,63),(2,4,4,63),(4,8,6,63),(8,8,2,63),(64,31,4,61),(128,22,4,31)]:
                assert np.all(f[y,x:x+3]==(ink if pad[j]&bit else 21)),(j,bit,f[y,x:x+3])
            target[:9]=f[:9]
        if not np.array_equal(f,target):different.append(j+1)
    assert not different,(len(different),different[:20])
    def cues(data):
        return [(c['n'],c['screen'],c['id'],c['lines']) for c in data['audio'] if c['n']]
    assert cues(log)==cues(route)
    print(len(pad),'actions, no damage, all 9 strikes and exact pixels outside the teaching header')

if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--trial',action='store_true')
    parser.add_argument('--idle',action='store_true',help='also verify the separate title-skip capture')
    args=parser.parse_args()
    route,original=load('lesson',args.trial)
    check_film('lesson',route,original)
    if not args.trial:check_voice_frames('lesson')
    for name in (('idle-demo','verified') if args.idle else ('verified',)):
        check(name,route,original,args.trial)
