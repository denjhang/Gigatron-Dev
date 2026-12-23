"""Check the projected robe and occlusion order on GT scanout."""
from pathlib import Path
import sys

import numpy as np

sys.path.insert(0,str(Path(__file__).resolve().parent))
from check_film import D,load


def verify_sleeves(frame,centre,page):
    # Check continuous runs across BOTH arm joints. A test that only
    # checks for non-black pixels can also pass on the hair or falcon.
    scene,n=page
    facing=1 if scene==15 else -1
    raised=236<=n<=282 if scene==15 else 15<=n<=33

    def seam(y,offset,colors):
        cols=centre+facing*np.arange(offset,offset+len(colors))
        assert frame[y,cols].tolist()==colors,(page,'sleeve',y,offset)

    seam(81,-7,[63,63,63,7,7])
    seam(82,-8,[63,63,63,7,7])
    for y in (79,80):seam(y,6,[7,63,63,63])
    if raised:seam(78,6,[7,7,63,63])
    else:seam(81,5,[7,63,63,63])


def verify_crest(frame,centre,page,original):
    # The original back is only six dots across. Both views centre
    # between pixels, mirrored either side of the actor's axis.
    left=centre-3 if page[0]==15 else centre-2
    # Check the full silhouette while unobstructed. On crossing frames
    # Mariko's hair can legitimately add red to these scanlines.
    if page[0]!=15 or page[1] in (233,286):
        for y,width in ((77,6),(84,4),(85,4),(86,6),(89,9),(98,15)):
            line=frame[y,centre-9:centre+10]
            assert np.isin(line,(2,7)).sum()==width,(page,y,'robe width')
    back=frame[78:82,left:left+6]
    disc=back==63
    assert disc.sum(axis=1).tolist()==[2,4,4,2],page
    assert disc.sum(axis=0).tolist()==[0,2,4,4,2,0],page
    assert np.array_equal(disc,disc[::-1,::-1]),page
    assert (back[~disc]==7).all(),(page,'crest border')
    assert (frame[85,left+1:left+5]==2).all(),(page,'waist')
    # Keep the source shoulder, waist, skirt and two white trim arcs.
    # Do not count the passing dress behind Akuma as part of the robe.
    for y in (77,82,83,84,*range(86,102)):
        radius=7 if y>=87 else 4
        region=slice(centre-radius,centre+radius+1)
        ref=original[y,region]
        mask=(ref==7)|(ref==63)
        assert np.array_equal(frame[y,region][mask],ref[mask]),(page,y,'robe')
    floor=frame[96:106,centre-10:centre+11]
    assert np.all(floor!=0),(page,'black fringe')
    assert np.all(floor[-4:]==36),(page,'robe base')


def check(name):
    log,frames=load(name)
    pages={}
    for s in log['scans']:
        if not s['ready']:continue
        idx,n=s['screen'],s['opening']
        if idx==15 and 233<=n<=344 or idx in (7,10) and 1<=n<=35:
            key=idx,n
            assert pages.setdefault(key,s['image'])==s['image'],(key,s['v'],'unstable')
    for idx,start,stop,cx in [(15,233,286,104),(7,1,35,99),(10,1,35,99)]:
        file,first={15:('opening',233),7:('play-2',180),10:('play-3',149)}[idx]
        initial=np.memmap(D/f'web/pair/{file}.bin',mode='r',dtype='u1').reshape(-1,120,160)[first-1]
        for n in range(start,stop+1):
            verify_crest(frames[pages[idx,n]],cx,(idx,n),initial)
            verify_sleeves(frames[pages[idx,n]],cx,(idx,n))

    for idx,scene,first in [(7,2,180),(10,3,149)]:
        original=np.memmap(D/f'web/pair/play-{scene}.bin',mode='r',dtype='u1').reshape(-1,120,160)
        for n in (8,9,10,11,26,27,28,29):
            f=frames[pages[idx,n]]
            assert (f[74:101,13:15]==[56,63]).all(),(idx,n,'guard front post')
            ink=original[first+n-2,71:99,23:26]
            mask=(ink==63)|(ink==7)
            assert np.array_equal(f[71:99,23:26][mask],ink[mask]),(idx,n,'guard rear post')

    def shot(n):
        return frames[pages[15,n]]

    raw=np.memmap(D/'web/pair/opening.bin',mode='r',dtype='u1').reshape(-1,120,160)
    # An isolated stride in the original room projection supplies the
    # reference mask. Every occupied dot must survive the far jamb.
    crossings={}
    for start,stop,near,far,colour in [(277,286,145,134,[63,56]),(287,296,13,23,[56,63])]:
        hits=0
        prev=None
        for n in range(start,stop+1):
            f=shot(n)
            assert (f[66:101,near:near+2]==colour).all(),(n,'front post')
            pose=raw[296+(n-297)%4,74:101,26:42]
            y,x=np.nonzero((pose==63)|(pose==7))
            # Measure placement from the hair. Avoid the pillar's white
            # pixels, which must not stand in for the orange hair stripe.
            offset=126 if start==277 else 15
            hair=np.flatnonzero(f[84,offset:near if near==145 else 40]==7)+offset
            assert len(hair),(n,'missing hair')
            pos=hair[0]-np.flatnonzero(pose[10]==7)[0]
            col=x+pos
            assert np.array_equal(f[74+y,col],pose[y,x]),(n,'lost dress or hair')
            anchor=pos+int(np.flatnonzero(pose[0]==63)[0])
            if prev is not None:assert 0<=anchor-prev<=2,(n,'step',anchor-prev)
            prev=anchor
            hits+=int(np.count_nonzero((col>=far)&(col<far+3)))
        assert hits>0
        crossings[start]=hits
    # The same walking direction continues across the cut, with the
    # figure inside the opening on both sides.
    for n,x in ((286,137),(287,15)):
        assert np.any(shot(n)[77:86,x:x+8]==7)
        assert np.any(shot(n)[90:99,x:x+8]==63)
    for n in range(320,345):
        assert shot(n)[58:100,15:23].all()
    print(name,'124 round crests, 248 joined sleeves, no black floor border, dress/hair overlaps',crossings)
    return crossings


if __name__=='__main__':
    for name in sys.argv[1:] or ('verified','lesson'):
        check(name)
