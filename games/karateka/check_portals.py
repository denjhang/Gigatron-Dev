"""Check native architecture, flight colours and moving doors after scanout.

Run after the two scan.mjs --verify routes. Both input paths must retain
the same timber, ironwork and thresholds at the displayed coordinates.
"""
from collections import Counter
import json
from pathlib import Path
import sys

import numpy as np

sys.path.insert(0,str(Path(__file__).resolve().parent))
from check_film import D,load
from scenery import draw
from sprite_art import clean_pose


def check_atlas():
    raw=np.memmap(D/'native-poses.bin',dtype='u1',mode='r').reshape(-1,120,160)
    keys=json.loads((D/'native-poses.json').read_text())['meta']
    assert len(raw)==len(keys)==527
    birds={}
    for key,source in zip(keys,raw):
        img=np.frombuffer(clean_pose(source.tobytes(),key),'u1').reshape(120,160)
        assert img[58:102].any() and img.max()<64,key
        kind,lo,_=key
        if kind==9 and lo in (*range(6),*range(15,21)):
            assert (img==56).sum()>4*(img==7).sum() and (img==63).sum()>=8,key
            birds[lo]=img[:,img.any(0)]
        if kind==8 and lo in (2,3,4):
            assert not ((img[78:92]==0)&(img[77:91]==7)&(img[79:93]==7)).any()
    for n in range(6):assert np.array_equal(birds[n],birds[n+15][:,::-1])
    return len(keys)


def check_route(name):
    log,images=load(name)
    counts=Counter()
    roof=np.array([list(row) for row in draw([bytes(160)]*120,16)])
    # Test the actual transition along the full beam, not the position
    # of a single edge colour. A two-line course has a wider ramp.
    x=np.argmax(roof[13:36,110:]!=56,axis=1)+110
    assert x[0]==149 and x[-1]==111 and np.all(np.diff(x)<=0)
    assert not any(i==j==k for i,j,k in zip(x,x[1:],x[2:]))
    for y,start in enumerate(x[6:],19):
        face=roof[y,start:start+4]
        assert face[0] in (57,58,62) and 63 in face,(y,face)
        # The half-covered pixel is the geometric edge of the beam.
        edge=start+np.argmax(face>=58)
        assert abs(edge-149+1.64*(y-13))<1.6,(y,edge)
    # Keep the old fork and its one-pixel snow bridge. The dark rocks
    # on the interior of the mountain must survive scanline sharing.
    for y,pattern in {
            39: 'WWWW.WWWW',
            41: 'WW..XWWW',
            43: 'W........XW.XWWWWWW..XW',
            44: 'W........XW.XWWWWWW..XW',
            47: 'W................XWWWWWWW........XW',
            }.items():
        left={39:-9,41:-9,43:-13,44:-13,47:-17}[y]+81
        expected=[{'W':63,'.':56,'X':0}[p] for p in pattern]
        assert roof[y,left:left+len(pattern)].tolist()==expected,(y,'snow channels')
    # Only the outer contour gets a narrow blue transition.
    for scene,c in ((1,81),(15,101),(16,81)):
        slope=draw([bytes(160)]*120,scene)
        for y in range(32,50):
            row=np.frombuffer(slope[y],dtype='u1')[c-28:c+29]
            if scene==15 and y>=47:
                # The nearer black fence post crosses the snow at x=120.
                assert bytes(row[47:52])==bytes((0,0,0,0,63))
                row=np.delete(row,np.s_[47:52])
            start,end=np.flatnonzero(row!=56)[[0,-1]]
            assert 63 in row and np.count_nonzero(row==0)<=3,(scene,y)
            assert row[start] in (37,57,58) and row[end] in (21,41,57),(scene,y)
    # During approach() the sky swaps before the next player action.
    # The extra scan image must keep the old hero and both health bars
    # and use the new skyline and the intact edge of the right column.
    commits=log['commits']
    submitted={c['image'] for c in commits}
    bridge=[s for s in log['scans'] if s['ready'] and s['n'] and 1<=s['screen']<=4
            and s['image'] not in submitted]
    assert bridge and {s['display'] for s in bridge}=={14}
    assert len({s['image'] for s in bridge})==1
    held=images[bridge[0]['image']]
    old,new=(images[c['image']] for c in commits[13:15])
    assert np.array_equal(held[:58],new[:58])
    assert np.array_equal(held[58:102,:110],old[58:102,:110])
    assert np.array_equal(held[58:102,135:],new[58:102,135:])
    assert np.array_equal(held[102:],old[102:])
    for s in log['scans']:
        if not s['ready']:continue
        screen=s['screen']
        f=images[s['image']]
        if screen in (7,8,9,10,*range(16,23)) and s['opening']==0:
            # The SD reader already has the next scene number. Before
            # its first flip every dot must still be the committed action.
            prev=log['commits'][s['n']-1]
            assert s['n'] and s['lit']==5 and not s['different']
            assert s['image']==prev['image']==s['snap']==s['end'],(name,s['v'],'torn hold')
        elif screen in range(16,20):
            assert np.array_equal(f[9:58],roof[9:58]),(s['v'],'cutaway roof')
            counts['cutaway']+=1
        elif (screen==15 and 320<=s['opening']<=344) or screen in (8,9):
            assert np.all(f[60:100,13:15]==[56,63])
            assert np.all(f[60:100,23:26]==[36,63,63])
            assert f[60:100,15:23].all() and (f[100,14:26]==42).all()
            counts['locked']+=1
    prev=None
    for c in log['commits']:
        n=c['n']
        f=images[c['image']]
        if 1<=n<=14:
            # The mountain must translate as a unit before the cut to
            # the gate. Include the foreground fence in this comparison.
            peak=np.flatnonzero(f[31]!=56)
            assert len(peak)==5,(name,n,'summit',peak)
            crop=f[31:50,peak[2]-28:peak[2]+29]
            if n==1:pan_reference=crop.copy()
            assert np.array_equal(crop,pan_reference),(name,n,'moving ridge')
        if c['screen']==1 and ((c['encounter']==0 and 20<=n<=120) or c['encounter']==6):
            assert np.array_equal(f[9:58],roof[9:58]),(n,'roof')
            assert np.array_equal(f[97:102],roof[97:102]),(n,'post shadows')
            counts['torii']+=1
        if c['screen']==2 and c['encounter']==7 and c['state'][6]>=42 and c['action']==0:
            assert np.all(f[37:55,3:5]==63) and np.all(f[37:55,20:23]==[2,0,2]),n
            counts['leaves']+=1
        if c['action']==3:
            assert not f[47:57,115:149].any() and (f[57,115:149]==63).all(),(n,'static grille')
            assert np.all(f[46:58,110:115]==[36,36,63,63,63]),n
            counts['grille']+=1
        if c['action']==4 or (prev==4 and c['action']==2):
            assert np.all(f[44:68,135:137]==63) and np.all(f[44:68,145:148]==[63,63,56]),n
            if c['action']==4:
                assert np.all(f[44:68,137:145]==56),(n,'door')
                counts['closed']+=1
            else:
                assert not f[44:68,137:145].any(),(n,'hanging panel')
                # A half-open frame can be present on the physical pins
                # even if both submitted frames pass. During the switch
                # the lit panel above and below y=58 must change together.
                for scan in log['scans'][log['commits'][n-2]['v']:c['v']+2]:
                    pin=images[scan['image']]
                    assert np.array_equal(pin[50,137:145],pin[62,137:145]),(n,scan['v'],'split panel')
                counts['breach']+=1
        prev=c['action']
    assert counts['breach']==3 and len(counts)==7,counts
    print(name,dict(counts))
    return dict(counts)


if __name__=='__main__':
    print(check_atlas(),'poses')
    for path in sys.argv[1:] or ('verified','lesson'):
        check_route(path)
