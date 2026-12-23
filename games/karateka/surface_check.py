"""Check actual emitted RGB, including repeated screens and the static floor.
Histogram differences against HGR remain in the normal audit. This tests
whether the native picture still contains scaled phase or dither bands.
"""
import json
import sys
from pathlib import Path
import numpy as np
sys.path.insert(0,str(Path(__file__).resolve().parent))
from scenery import STONE,INDIGO,CEDAR
from hashlib import sha256

D=Path(__file__).resolve().parents[2]/'build/karateka/web/pair'

def striped(im):
    # Look along both axes. A 24-pixel-wide flat strip with at least
    # three transitions that repeats exactly after two to eight pixels
    # indicates an enlarged alternating pattern. Ignore HUD pips.
    for axis,p in [('horizontal',im[:113]),('vertical',im[:113].T)]:
        # Sample both ends of six-pixel spans. Require matching neighbours
        # in the same row so a small moving sprite cannot fire the test.
        a=p[:,::6]
        b=p[:,5::6]
        n=min(a.shape[1],b.shape[1])
        a=a[:,:n]
        eq=a==b[:,:n]
        ch=np.diff(a,axis=0)!=0
        for period in (2,3,4,5,6,7,8):
            w=max(10,2*period)
            same=(a[period:]==a[:-period])&eq[period:]&eq[:-period]
            def count(data,k):
                t=np.empty((len(data)+1,n),dtype='i2');t[0]=0
                data.cumsum(axis=0,out=t[1:])
                return t[k:]-t[:-k]
            changes=count(ch,w-1)
            cand=(count(same,w-period)==w-period)&(changes>=3)
            found=cand[:,3:]&cand[:,2:-1]&cand[:,1:-2]&cand[:,:-3]
            if found.any():
                for y,col in zip(*found.nonzero()):
                    x=int(col)*6;y=int(y)
                    crop=p[y:y+w,x:x+24]
                    if (crop==crop[:,:1]).all() and len(np.unique(crop))==2:
                        return [axis,period,x,y]
    return None

def check(label):
    rec=json.loads((D/f'{label}.json').read_bytes())
    assert rec['hash']==sha256((D.parents[2]/'karateka-sd.gt1').read_bytes()).hexdigest()
    frames=np.memmap(D/f'{label}.bin',mode='r',dtype='u1').reshape(-1,120,160)
    seen={};suspects=[];n=0;portcullis=[];rechecked={}
    for s in rec['scans']:
        if not s['ready'] or s['v']<rec['first']:continue
        i=s['image']
        if i not in seen:seen[i]=striped(frames[i])
        if seen[i]:
            axis,period,y,x=seen[i]
            # The portcullis in room 18 really is made of iron bars.
            # Require the documented geometry and the exact white/black
            # mask, then check the rest of the same frame again.
            # The inner bars have a five-pixel pitch. The outer pair
            # at x=132 and 138 has six. Check the cross rail as well.
            grille={(115,60,5):[0,63,63,0,0],(132,60,6):[63,63,0,0,0,0]}
            pattern=grille.get((x,y,period))
            if (s['screen']==2 and axis=='vertical' and pattern
                and np.all(frames[i,57,115:149]==63)
                and np.all(frames[i,y:y+24,x:x+2*period]==pattern*2)):
                portcullis.append(s['v'])
                if i not in rechecked:
                    other=frames[i].copy()
                    other[58:102,(116,117,121,122,126,127,131,132,133,138,139)]=0
                    rechecked[i]=striped(other)
                check_other=rechecked[i]
                if check_other:suspects.append([s['v'],i,2,s['opening'],check_other])
            else:suspects.append([s['v'],i,s['screen'],s['opening'],seen[i]])
        n+=1
    # A demo can take another route after the approach. The live climb
    # always hands over immediately after Apple page 8. Check these 14
    # scans directly, then check the floor of every later combat page.
    coast=[];bad=[];tested=0
    for c in rec['commits']:
        s=c['screen']
        f=frames[c['image']]
        if c['n']<=14:
            page=c['n']+8
            # Check every sea pixel, down to the last one at the rock
            # edge. Even a single extra black line must fail on a pan.
            width=(52,52,47,47,41,30,17,13,11,0,0,0,0,0)[page-9]
            edge=[52]*31+[36,35,34,34,34,34,34,34,33,32,30,29,27,26,26]+[24]*7
            water=np.arange(52)<np.array(edge)[:,None]+width-52
            assert np.array_equal(f[58:111,:52]==INDIGO,water),(label,page)
            # The guard was doubled when the second buffer still held
            # his upper body from page 20. Page 22 has no gate yet.
            if page==22:
                assert f[58:89,134:143].any() and not f[58:89,143:].any(),label
            coast.append(page)
        if s not in (1,2,3,4):continue
        # Away from the shadows, stairs, end pillars and moving bars.
        color={1:STONE,2:CEDAR,3:INDIGO,4:INDIGO}[s]
        if not np.all(f[102:110,48:110]==color):bad.append([c['n'],s])
        tested+=1
    assert coast==list(range(9,23))
    out=dict(hash=rec['hash'],refreshes=n,images=len(seen),actions=tested,coast=coast,portcullis=len(portcullis),striped=suspects,floor=bad)
    (D/f'{label}-surface.json').write_text(json.dumps(out))
    print(label,n,'scans',len(seen),'images',tested,'actions',len(suspects),'striped',suspects[:2],len(bad),'floor',bad[:3])
    assert not suspects and not bad
if __name__=='__main__':
    for name in sys.argv[1:] or ['mixed','verified','input']:check(name)
