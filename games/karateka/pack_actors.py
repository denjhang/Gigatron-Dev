"""Losslessly intern pose strips and four-pixel groups for the GT renderer."""
from pathlib import Path
import json
import sys
from struct import pack
sys.path.insert(0,str(Path(__file__).resolve().parent))
from disk import OUT
from sprite_art import clean_pose


def join(items):
    # A four-pixel group can point into a longer row of adjacent groups.
    chains=sorted(items)
    for k in (3,2,1):
        next_chains=[]
        while chains:
            a=chains.pop()
            while True:
                j=next((i for i,b in enumerate(chains) if b[:k]==a[-k:]),None)
                if j is None:break
                a+=chains.pop(j)[k:]
            next_chains.append(a)
        chains=next_chains
    return b''.join(chains)


def images():
    raw=(OUT/'native-poses.bin').read_bytes()
    meta=json.loads((OUT/'native-poses.json').read_text())
    assert len(raw)==19200*len(meta['meta'])
    frames={}
    for j,key in enumerate(meta['meta']):
        pixels=clean_pose(raw[19200*j:19200*(j+1)],key)
        rows=[]
        for y in range(58,102):
            row=pixels[160*y:160*y+160]
            content=row.strip(b'\0')
            if not content:
                rows.append((0,b''))
                continue
            first=row.index(content)
            x=first&~1
            n=(len(content)+first-x+3)&~3
            rows.append((x,row[x:x+n]))
        frames[tuple(key)]=tuple(rows)
    return frames


def group(frames):
    # Reserve index zero for a transparent quartet between the feet.
    groups={a[i:i+4] for f in frames.values() for x,a in f for i in range(0,len(a),4) if any(a[i:i+4])}
    # Offsets 1..63 are opaque. Both banks use the same split so the
    # decoder can test a tile once and copy four solid pixels together.
    opaque=b'\xff'+join({t for t in groups if 0 not in t})
    # Opaque quads past slot 63 take the generic masked path too.
    tiles=opaque.ljust(64,b'\xff')+join({t for t in groups if 0 in t})
    if len(tiles)>256:
        # Cross the opaque/masked boundary only after the last fast tile.
        # Extend both ends when joining the remaining pixel quartets.
        import random
        rng=random.Random(83)
        def chain(words):
            rest=sorted(words)
            rng.shuffle(rest)
            for size in (3,2,1):
                taken=[]
                while rest:
                    word=rest.pop()
                    while True:
                        for j,b in enumerate(rest):
                            if b[:size]==word[-size:]:
                                word+=rest.pop(j)[size:]
                                break
                            if b[-size:]==word[:size]:
                                word=rest.pop(j)[:-size]+word
                                break
                        else:break
                    taken.append(word)
                rest=taken
            return b''.join(rest)
        for _ in range(128):
            trial=(b'\xff'+chain({t for t in groups if 0 not in t})).ljust(64,b'\xff')+chain({t for t in groups if 0 in t})
            if len(trial)<len(tiles):tiles=trial
            if len(tiles)<=256:break
    print('pixel LUT',len(tiles))
    assert len(tiles)<=256
    tokens=sorted({(x,len(a)//4) for f in frames.values() for x,a in f})
    assert len(tokens)<255
    def encode(x,a):
        return bytes([1+tokens.index((x,len(a)//4))]+[
            0 if not any(a[i:i+4]) else tiles.index(a[i:i+4],64 if 0 in a[i:i+4] else 1)
            for i in range(0,len(a),4)])
    strips={}
    for key,frame in frames.items():
        y=next(i for i,r in enumerate(frame) if r[1])
        h=max(i for i,r in enumerate(frame) if r[1])+1
        strips[key]=(y,tuple(encode(x,a) for x,a in frame[y:h]))
    return tiles,tokens,strips


def store(strips):
    # Use a three-byte reference (pointer + height), without terminators
    # between rows. References may start and stop inside earlier strips.
    pool=bytearray()
    refs={}
    index={}
    for y,rows in sorted(set(strips.values()),key=lambda item:(-len(item[1]),item)):
        n=len(rows)
        plan=[(0,n)]*(n+1)
        for i in range(n-1,-1,-1):
            size=0
            opts=[]
            for j in range(i+1,n+1):
                size+=len(rows[j-1])
                opts.append((3+plan[j][0]+(0 if rows[i:j] in index else size),j))
            plan[i]=min(opts)
        i=0
        parts=[]
        while i<n:
            j=plan[i][1]
            word=rows[i:j]
            if word not in index:
                for k in range(i,j):
                    for end in range(k+1,j+1):index.setdefault(rows[k:end],len(pool))
                    pool+=rows[k]
            parts.append((index[word],j-i))
            i=j
        refs[y,rows]=parts
    return pool,refs


def pack_actors(running=False):
    frames={k:f for k,f in images().items() if (1<=k[0]<=8 and k[1]>=34)==running}
    tiles,tokens,strips=group(frames)
    pool,refs=store(strips)
    poses=json.loads((OUT/'native-poses.json').read_text())['poses']
    data=bytearray(768+(7*110 if running else 10*110+120))
    data[:len(tiles)]=tiles
    for i,(x,w) in enumerate(tokens,1):
        data[256+i]=x
        data[512+i]=w
    base=0x8000+len(data)
    data+=pool
    addresses={}
    for key,parts in refs.items():
        # vCPU DEEKV reads its second byte in the same 256-byte page.
        while any((len(data)+delta)%256==255 for delta in [0]+[2+3*i for i in range(len(parts))]):
            data.append(0)
        addresses[key]=pack('<H',0x8000+len(data))
        data.extend([key[0],len(parts)])
        for ptr,h in parts:
            data+=pack('<HB',base+ptr,h)
    for (kind,l,u),strip in strips.items():
        if kind==0 and u in (25,26,27,28,29) and (l==6 or 23<=l<=33):
            idx=768+10*110+2*(5*(0 if l==6 else l-22)+u-25)
        else:
            slot=l if kind==9 else poses.index([l,u])
            idx=768+kind*110+slot*2
        data[idx:idx+2]=addresses[strip]
        # Decode the exact byte stream used by vCPU, including run boundaries.
        p=int.from_bytes(data[idx:idx+2],'little')-32768
        test=[(0,b'')]*data[p]
        count=data[p+1]
        p+=2
        for _ in range(count):
            pos=int.from_bytes(data[p:p+2],'little')-32768
            for row in range(data[p+2]):
                t=data[pos]
                pos+=1
                w=data[512+t]
                test.append((data[256+t],b''.join(data[a:a+4] if a else bytes(4) for a in data[pos:pos+w])))
                pos+=w
            p+=3
        assert tuple(test+[(0,b'')]*(44-len(test)))==frames[kind,l,u]
    print('actors',len(strips),'unique',len(refs),'bank 2' if running else 'bank 3',len(data))
    assert len(data)<=32768
    return data


if __name__=='__main__':
    pack_actors(True)
    pack_actors()
