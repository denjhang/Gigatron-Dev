"""Pack the Apple II campaign into the 128K CPU banks, without block I/O."""
from collections import defaultdict
from itertools import groupby
from struct import pack
import json, hashlib
from disk import OUT, HERE, images

def source():
    import disk
    from zipfile import ZipFile
    name='Karateka (1984)(Broderbund).zip'
    path=next((q/'games'/name for q in HERE.parents if (q/'games'/name).is_file()),None)
    if not path:raise FileNotFoundError(name)
    with ZipFile(path) as z:
        raw=z.read(next(n for n in z.namelist() if n.lower().endswith('.dsk')))
    assert hashlib.sha256(raw).hexdigest()==disk.SHA
    ram=[]
    for i,(m,blocks) in enumerate(images(raw)):
        assert m==(OUT/f'{i}.ram').read_bytes()
        ram.append(m)
    print('DSK',len(raw),'bytes,',len(set(raw[p:p+256] for p in range(0,len(raw),256))),'distinct sectors')
    return ram

def actors():
    import pack_actors as p
    frames=p.images()
    tiles,tokens,strips=p.group(frames)
    pool,refs=p.store(strips)
    poses=json.loads((OUT/'native-poses.json').read_bytes())['poses']
    data=bytearray(768+10*110+120)
    data[:len(tiles)]=tiles
    for i,(x,w) in enumerate(tokens,1):
        data[256+i]=x
        data[512+i]=w
    base=0x8000+len(data)
    data+=pool
    addresses={}
    suffix={}
    for key,parts in sorted(refs.items(),key=lambda a:-len(a[1])):
        code=[]
        for i,(ptr,h) in enumerate(parts):
            rest=tuple(parts[i:])
            if rest in suffix:
                code.append((suffix[rest],0))
                break
            code.append((base+ptr,h))
        while any((len(data)+delta)%256==255 for delta in [0]+[2+3*i for i in range(len(code))]):
            data.append(0)
        addresses[key]=pack('<H',0x8000+len(data))
        data.extend([key[0],len(parts)])
        for i,(ptr,h) in enumerate(code):
            if h:suffix[tuple(parts[i:])]=0x8000+len(data)
            data+=pack('<HB',ptr,h)
    for (kind,l,u),strip in strips.items():
        if kind==0 and u in (25,26,27,28,29) and (l==6 or 23<=l<=33):
            idx=768+10*110+2*(5*(0 if l==6 else l-22)+u-25)
        else:
            slot=l if kind==9 else poses.index([l,u])
            idx=768+kind*110+slot*2
        data[idx:idx+2]=addresses[strip]
        a=int.from_bytes(data[idx:idx+2],'little')-32768
        test=[(0,b'')]*data[a]
        count=data[a+1]
        a+=2
        while count:
            pos=int.from_bytes(data[a:a+2],'little')-32768
            if not data[a+2]:
                a=pos
                continue
            for _ in range(data[a+2]):
                t=data[pos]
                pos+=1
                w=data[512+t]
                test.append((data[256+t],b''.join(data[b:b+4] if b else bytes(4) for b in data[pos:pos+w])))
                pos+=w
            a+=3
            count-=1
        assert tuple(test+[(0,b'')]*(44-len(test)))==frames[kind,l,u]
    print(len(frames),'actors with shared strip tails:',len(data))
    return data

def lz(raw):
    # Literal strings, short copies, extended copies. Every source offset
    # precedes its destination, allowing repeating patterns to overlap.
    raw=bytes(raw)
    offsets=defaultdict(list)
    result=bytearray()
    i=0
    lit=0
    while i<len(raw):
        k=raw[i:i+3]
        best=2
        if len(k)==3:
            # Look back past the padded tails of multiple scanlines.
            # A shorter chain mostly finds runs of zeroes in that padding.
            for j in reversed(offsets[k][-512:]):
                if i-j<8:continue
                if raw[i+best:i+best+1]!=raw[j+best:j+best+1]:continue
                n=3
                while n<255 and i+n<len(raw) and raw[i+n]==raw[j+n]:n+=1
                if n>best:
                    best=n
                    src=j
                    if n==255:break
        if best==3 and i-src>256:best=2
        if best<3:
            if not lit:
                start=len(result)
                result.append(0)
            result.append(raw[i])
            lit+=1
            result[start]=lit
            if lit==63:lit=0
            best=1
        else:
            lit=0
            if i-src<=256 and best<67:result.extend([best+61,i-src-1])
            elif best<130:result+=pack('<BH',best+125,src)
            else:result+=pack('<BBH',255,best,src)
        for p in range(i,i+best):offsets[raw[p:p+3]].append(p)
        i+=best
    return result+b'\0'

def animation(i,o,k):
    import numpy as np
    frames=np.frombuffer((OUT/f'film-art-{i}.bin').read_bytes(),'u1').reshape(-1,120,160)[o:k]
    stream=bytearray()
    for a,b in zip(frames,frames[1:]):
        y,x=np.where(a!=b)
        if len(y):
            # The door closes as the prisoner lifts her head. Do not
            # copy the 31 empty columns between these independent changes.
            cols=np.unique(x)
            groups=[cols]
            if np.ptp(x)>=40 and np.ptp(y)>=40:
                split=np.argmax(np.diff(cols))+1
                groups=[cols[:split],cols[split:]]
            for j,part in enumerate(groups):
                l,r=int(part[0]),int(part[-1])+1
                yy=y[(x>=l)&(x<r)]
                top,bottom=int(yy.min()),int(yy.max())+1
                assert r-l<128
                stream+=bytes([l,top,(r-l)|(128 if j+1<len(groups) else 0),bottom-top])
                stream+=b[top:bottom,l:r].tobytes()
        else:stream.append(255)
    return frames[0].tobytes(),stream

def assets(bank):
    import numpy as np
    from native import array
    from lettering import FONT,STORY,ENDING,WIDTH
    ram=source()
    from film import art
    for entry in ((15,0,1,511),(14,1,1,1),(7,2,180,214),(8,3,1,2),
                  (9,4,1,6),(10,3,149,183),(5,5,1097,1117),(11,2,1,8)):
        (OUT/f'film-art-{entry[0]}.bin').write_bytes(art(*entry))
    lookup={}
    def alloc(raw):
        raw=bytes(raw)
        if raw not in lookup:
            # Startup blanks $7c00..7c9f before the bank transfer.
            # Keep each asset contiguous, including the final score.
            if len(bank)<0x74a0 and len(bank)+len(raw)>0x7400:
                bank.extend(bytes(0x74a0-len(bank)))
            lookup[raw]=32768+len(bank)
            bank.extend(raw)
        return lookup[raw]
    def position(sc,lo,hi,runner=False):
        times=json.loads((OUT/f'web/pair/play-{sc}.json').read_bytes())[lo-1:hi+1]
        if runner:
            # Quantize absolute deadlines, so a rounded step cannot
            # accumulate a one-refresh advance at every footfall.
            scale=1023000*104200
            ticks=[((r['t']-times[0]['t'])*6250000+scale-1)//scale for r in times]
        else:ticks=[round(r['t']*6250000/1023000/104200) for r in times]
        if len(ticks)==hi-lo+1:ticks.append(ticks[-1]+1)
        return [min(255,b-a) for a,b in zip(ticks,ticks[1:])]
    print('atlas+samples',len(bank))
    heads=[0]*24
    moves=[0]*24
    run=json.loads((OUT/'opening/run.json').read_bytes())
    refs=json.loads((OUT/'gt-audio.json').read_bytes())['refs']
    ticks=[round(f['t']*6250000/1023000/104200) for f in run['frames']]
    opening={n:(ticks[n]-ticks[n-1],[]) for n in range(233,345)}
    for n,t,pc,p,v,e in run['events']:
        if n not in opening:continue
        if pc==0xd00:
            if n==233:
                a=json.loads((OUT/'gt-audio.json').read_bytes())['tracks'][0]
                opening[n]=(opening[n][0]-round(a['cycles']*6250000/1023000/104200),[])
            else:opening[n][1].append(refs['music-0-%04x'%p])
        elif 0xc40<=pc<=0xc52:opening[n][1].append(16+(pc-0xc40)//3)
        elif pc==0xdc0:raise ValueError('unexpected opening voice')
    # Build from the source controller states, not a string of bitmaps.
    from cutaway import poses
    slots=json.loads((OUT/'native-poses.json').read_bytes())['poses']
    for i,sc,lo,hi in json.loads((HERE/'entrances.json').read_bytes()):
        steps=bytearray()
        for state,t in zip(np.fromfile(OUT/f'play-{sc}/actors.bin','u1').reshape(-1,256)[lo-1:hi],position(sc,lo,hi,True)):
            kind,l,u=int(state[62])+1,int(state[112]),int(state[113])
            x=np.nonzero(poses()[kind,l,u][58:96])[1]
            delta=min(157-int(x.max()),max(2-int(x.min()),(int(state[114])-22)*4))
            if i in (20,21):
                # Keep both heel and contact shadow inside the near jamb.
                delta=min(delta,148-max(94,int(x.max())))
            if i<20 and len(steps)>=8*3:
                assert x.max()+delta<110 and 75+delta+20<=110
            # The moving torii is copied behind the beam, one scan
            # before the next flip. Include that scan in the deadline.
            if i!=22 and len(steps)//3<hi-lo:
                assert t>1
                t-=1
            steps+=bytes([slots.index([l,u]),delta&255,t])
        heads[i]=alloc(bytes([kind,int(state[183]),hi-lo+1])+steps)
    for id,i,o,k,sc,lo,cues in [
        (0,15,5,6,0,0,{}),(14,14,0,1,1,1,{}),
        (23,15,232,286,0,0,{}),(15,15,286,319,0,0,{}),(1,15,319,344,0,0,{}),
        (7,7,0,35,2,180,{7:21,11:21,12:21,15:38,30:21,34:21}),
        (10,10,0,35,3,149,{7:21,11:21,12:21,15:39,30:21,34:21}),
        (8,8,0,2,3,1,{1:8,2:9}),(9,9,0,6,4,1,{1:8,2:9,6:10}),
        (5,5,0,21,5,1097,{5:12,10:13}),(11,11,0,8,2,1,{})]:
        raw=(OUT/f'film-art-{i}.bin').read_bytes()[o*19200:k*19200]
        # Assign each independent animated row once. Both palace angles
        # reuse their backdrops. All later commands only update rectangles.
        if i!=11:
            rows=[b''.join(raw[j:j+160] for j in range(y*160,len(raw),19200)) for y in range(120)]
            pool=list(dict.fromkeys(rows))
            if id==15:assert len(pool)<=50
            # Static mirrored sills can use any row below the script at $4200.
            # Once the last lit pose is displayed, its script space can
            # hold the entire unlit shot, including the remaining poses.
            first=0x43 if id==1 else 9
            table=bytes(q for r in rows for q in (first+pool.index(r),0))
            encoded=table.ljust(256,b'\0')+b''.join(r[:160].ljust(256,b'\0') for r in pool)
            if i==14:
                assert len(pool)==120
                # Page $7c stays black while the castle expands. Its
                # visible row is stored in two unused scanline tails.
                encoded=bytearray(encoded[256:])
                encoded[160:240]=encoded[0x7400:0x7450]
                encoded[416:496]=encoded[0x7450:0x74a0]
                encoded[0x7400:0x74a0]=bytes(160)
            elif k-o>1:assert len(encoded)<=0x3a00
            if id!=1:heads[id]=alloc(lz(encoded))
        if k-o==1:continue
        a,b=animation(i,o,k)
        if i==15:
            timing=[opening[n] for n in range(o+1,k+1)]
        else:
            timing=[(t,[] if j not in cues else [cues[j]]) for j,t in enumerate(position(sc,lo,lo+k-o-1),1)]
        script=bytearray([len(timing)])
        for t,c in timing:
            assert len(c)<=1
            script+=bytes([t&255,(c[0] if c else 63)+(t//256)*64])
        script+=b
        assert len(script)<0x3a00
        if id==1:
            assert len(encoded)+len(script)<=0x3a00
            moves[id]=0x4200+len(encoded)
            heads[id]=alloc(lz(encoded+script))
        else:moves[id]=alloc(lz(script))
    print('scenes',len(bank))
    letters=list(FONT)
    font=b''.join(bytes([WIDTH[c]]+[q<<(8-WIDTH[c]) for q in FONT[c][:7]]).ljust(8,b'\0') for c in letters)
    assert len(font)==8*len(letters)
    def encode(text):
        b=bytearray()
        for line in text.splitlines():
            if not line:b.append(254)
            else:
                b.append(6 if text==STORY else (161-sum(1+WIDTH[c] for c in line))//2)
                b+=bytes(letters.index(c) for c in line)+b'\xff'
        return b+b'\0'
    def text_address(data):
        assert len(data)<=512
        return alloc(data)
    print('before sound',len(bank))
    return (array('sets',heads,'unsigned')+array('moves',moves,'unsigned')+
        '#define GLYPHS %d\n#define STORY %d\n#define ENDING %d\n'%(text_address(font),text_address(encode(STORY)),text_address(encode(ENDING)))+
        score(bank,ram,alloc))


def score(bank,ram,alloc):
    """Retain the source note boundaries and both Apple speaker timers.
    Render the changing pulse width on the native oscillator. No PCM song.
    """
    import pulse
    from native import array
    a=json.loads((OUT/'gt-audio.json').read_bytes())['tracks']
    assert all(m[0xe00:0xf00]==ram[0][0xe00:0xf00] for m in ram)
    # The low accumulator is seven bits. 512 is one sample per DAC tick.
    def key_word(value):
        return (value//128)*256+(value%128)
    speeds=[key_word(round(512*2048/a[i]['samples'])) for i in range(23,30)]
    songs=[0]*40
    for i,track,edges,notes in pulse.tracks():
        # Use the recorded switch times solely for clock conversion from
        # each recovered score event. Nothing is recorded at run time.
        prev=0
        song=bytearray()
        def time(t):return round(t*6250000/1023000/104200)
        def add(end,key=0,width=0,incr=0):
            nonlocal prev
            while end>prev:
                ticks=min(255,end-prev)
                song.extend(pack('<BHBB',ticks,key,width,incr))
                prev+=ticks
        for t,gaps,event in notes:
            add(time(t))
            # Measure the carrier from full cycles. The two detuned
            # countdowns produce a triangle of successive pulse widths.
            p=sum(gaps[:len(gaps)&~1])/(len(gaps)//2)
            key=round(1023000*32768/(p*7812.5))
            key=key_word(key)
            width=max(1,round(64*gaps[0]/p))
            delta=0 if max(gaps[::2])-min(gaps[::2])<30 else round(64*256*17055*(18*event[1])/(p*p))
            # Eight substeps per table slot for the width sweep.
            add(max(prev+1,time(t+sum(gaps))),key,width,min(255,round(delta/32)))
        add(time(track['cycles']))
        songs[i]=alloc(song+b'\0')
    print('total incl. scores',len(bank))
    return (array('songs',songs,'unsigned')+'#define VOICE %d\n'%alloc(ram[0][0xe00:0xf00])+
            array('voiceSpeed',speeds,'unsigned'))
