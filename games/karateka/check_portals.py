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


def check_torii(image):
    # Each scan pair advances four dots. The two exterior ramps must
    # stay parallel, with a clear strip of sky between the warm faces.
    for offset,ys in ((171,range(14,32,2)),(197,range(30,38,2))):
        for y in ys:
            x=offset-2*y
            assert image[y,x:x+4].tolist()==[57,42,27,11],(y,x)
            np.testing.assert_array_equal(image[y,x:x+4],image[y+1,x:x+4])
    for x in range(124,141):
        lit=np.flatnonzero(image[11:44,x]==11)+11
        divisions=np.flatnonzero(np.diff(lit)>1)
        assert len(divisions)==1,(x,lit)
        j=divisions[0]
        assert np.count_nonzero(image[lit[j]+1:lit[j+1],x]==56)>=4,(x,lit)
    # Both mortises interrupt the side plane, leaving the front upright.
    socket=image[26:32,144:149]
    np.testing.assert_array_equal(image[38:44,120:125],socket)
    assert (socket[:,0]==1).all() and (socket[:4,2:4]==11).all()
    assert (socket[-2:,3:]==0).all()
    assert (image[38:44,116:120]==image[48,116:120]).all()
    assert (image[26:32,141:144]==image[48,141:144]).all()
    assert not (image[11:50,110:]==63).any()
    for left,right,base in ((116,124,90),(141,151,99)):
        assert (image[89:base+1,left:right]==image[48,left:right]).all()
        assert not (image[base+1,left:right]==63).any()


def check_snow(roof):
    # In the gate scene the two-line courses carry the ridge at y=42
    # and y=46. The fork has its own single scan at 44.
    for y,left,pattern in (
        (42,73,'W..XWWWWWWWWW.W'),
        (43,73,'W..XWWWWWWWWW.W'),
        (44,68,'W........XW.XWWWWWW..XW'),
        (46,65,'W...............XWWWWWW.......XW'),
        (47,65,'W...............XWWWWWW.......XW'),
    ):
        expected=[{'W':63,'.':36 if y>=44 else 37,'X':0}[p] for p in pattern]
        assert roof[y,left:left+len(pattern)].tolist()==expected,(y,'snow channels')
    for y in range(32,48):
        row=roof[y,53:110]
        start,end=np.flatnonzero(row!=56)[[0,-1]]
        assert 63 in row and np.count_nonzero(row==0)<=3,y
        assert row[start] in (37,57,58) and row[end] in (21,41,57),y
    assert not np.isin(roof[48,56:107],[56,63]).any()
    assert np.isin(roof[49,53:110],[16,36]).all()


def check_route(name):
    log,images=load(name)
    counts=Counter()
    roof=np.array([list(row) for row in draw([bytes(160)]*120,16)])
    check_torii(roof)
    check_snow(roof)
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
            assert f[60:100,15:23].all()
            for u in range(8):
                assert f[104-(u+1)//2,15+u]==42
            counts['locked']+=1
    prev=None
    for c in log['commits']:
        n=c['n']
        f=images[c['image']]
        if 1<=n<=14:
            # Only the foreground railing moves against the distant ridge.
            peak=np.flatnonzero(f[31]!=56)
            assert peak.tolist()==list(range(79,84)),(name,n,'summit',peak)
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
            shafts=np.zeros(34,dtype=np.uint8)
            for x in (116,121,126,131,138):
                shafts[x-115:x-113]=[42,63]
            assert (f[47:57,115:149]==shafts).all() and (f[57,115:149]==63).all(),(n,'static grille')
            assert np.all(f[46:58,110:115]==[36,36,63,63,63]),n
            counts['grille']+=1
        if c['action']==4 or (prev==4 and c['action']==2):
            assert np.all(f[44:68,135:137]==63) and np.all(f[44:68,145:148]==[63,63,56]),n
            if c['action']==4:
                assert np.all(f[44:68,137:145]==[36,56,56,56,56,56,56,36]),(n,'door')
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
