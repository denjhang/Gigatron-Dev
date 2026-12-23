"""Encode original page flips for the stock vCPU. Only non-visible rows change."""
from collections import Counter,defaultdict
from pathlib import Path
import json,struct
D=Path(__file__).resolve().parents[2]/'build/karateka'

from functools import lru_cache
from scenery import movie_art
from lettering import letter

@lru_cache(None)
def art(index,scene,start,end):
    if index==5:
        from reunion_art import faces
        from scenery import draw
        raw=(D/'chamber.bin').read_bytes()
        room=draw([raw[i:i+160] for i in range(0,len(raw),160)],14)
        room[112:]=[bytes(160)]*8
        frames=[]
        for pose in faces():
            assert len(pose)==44*80
            rows=room.copy()
            for y in range(44):
                row=rows[58+y]
                rows[58+y]=row[:64]+pose[80*y:80*(y+1)]+row[144:]
            frames.append(b''.join(rows))
        assert len(frames)==end-start+1==21
        return b''.join(frames)
    name='opening' if not scene else f'play-{scene}'
    with (D/f'web/pair/{name}.bin').open('rb') as f:
        f.seek((start-1)*19200)
        return letter(index,movie_art(index,f.read((end-start+1)*19200)))

@lru_cache(None)
def lut():
    # Keep the 256-entry vCPU decoder. Share overlapping four-pixel
    # strings across the entire illustrated palette. Rare rows retain
    # all 160 original bytes via the SD literal-row escape.
    from pack_actors import join
    counts=Counter()
    for item in json.loads(Path(__file__).with_name('entrances.json').read_bytes())+[
            (15,0,1,511),(14,1,1,1),(7,2,180,214),(8,3,1,2),
            (9,4,1,6),(10,3,149,183),(5,5,1097,1117),(6,5,1118,1118)]:
        data=art(*item)
        prev=set()
        for i in range(0,len(data),19200):
            rows={data[j:j+160] for j in range(i,i+19200,160)}
            for r in sorted(rows-prev):
                counts.update(r[j:j+4] for j in range(0,160,4))
            prev=rows
    ranked=sorted(counts,key=lambda q:(-counts[q],q))
    for n in range(min(256,len(ranked)),0,-4):
        data=join(ranked[:n])
        if len(data)<=259:return data.ljust(259,b'\0')
    raise ValueError('film palette did not fit')

def available(meta):
    # Only overlay dormant fighter code and tables. A rebuild can change
    # the linker layout, so reject pages containing *any* other symbol.
    safe=set(('reaction regenerate reset_man start_encounter gate hawk controller controller_move '
              'build_cache player_input tick picture voice movie cache_pose actor health render '
              'present sound_events movie5 movie7 movie8 movie9 movie10 buffer0 buffer1 animation '
              'body_map reach ai upper_ids heads opponents cache rows screens boxes boxId box '
              'xs hot preloads scores loadpos copy_fighter command advance_fighter select_actor '
              'paint background short_wave load_art load_more guard_command distance_to strike '
              'climb climbHold roll advance cliff_scroll next_cliff_guard pursue approach bank_poses impact').split())
    pages=set(range(0x9d,0xd0))|set(range(0xd5,0xdd))
    for f in meta['fragments']:
        if f['name'] in safe:continue
        for page in list(pages):
            if f['start']<page*256+160 and f['end']>page*256:pages.discard(page)
    pages=sorted(pages)
    print('film overlay',len(pages),[hex(x) for x in pages])
    pool=[*range(8,124),125,126,127,*range(0x90,0x9d),*range(0xe0,0xe6),*pages]
    return pool

def build(meta,video):
    run=json.loads((D/'opening/run.json').read_bytes())
    raw=art(15,0,1,511)
    events=defaultdict(list)
    audio=json.loads((D/'gt-audio.json').read_bytes())
    for n,t,pc,p,v,e in run['events']:
        if pc==0xd00:cue=audio['refs']['music-0-%04x'%p]
        elif pc==0xdc0:cue=23+7*v+[30,40,18,4,5,6,7].index(p)
        elif 0xc40<=pc<=0xc52:cue=16+(pc-0xc40)//3
        else:continue
        events[n].append(cue)
    pages=available(meta)
    result=bytearray(video.read_bytes())
    directory=len(result)
    result+=bytes(512)
    def add(index,source,positions,events):
        (D/f'film-art-{index}.bin').write_bytes(source)
        struct.pack_into('<H',result,directory+2*index,len(result)//512)
        result.extend(encode(pages,index,source,positions,events))
    add(15,raw,run['frames']+[dict(t=run['end'])],events)
    entries=[]
    for index,scene,lo,hi in json.loads(Path(__file__).with_name('entrances.json').read_bytes()):
        trace=json.loads((D/f'play-{scene}/run.json').read_bytes())['events']
        # A flip is counted before its sound and the following input poll.
        assert not any(lo<=e[1]<hi and e[2]==0x6e69 for e in trace)
        cues=defaultdict(list)
        for e in trace:
            if lo<=e[1]<=hi and 0xc40<=e[2]<=0xc52:
                cues[e[1]].append(16+(e[2]-0xc40)//3)
        entries.append((index,scene,lo,hi,cues))
    for index,scene,lo,hi,sounds in entries+[
        (14,1,1,1,{1:[0,20]}),
        (7,2,180,214,{186:[21],190:[21],191:[21],194:[38],209:[21],213:[21]}),(8,3,1,2,{1:[8],2:[9]}),
        (9,4,1,6,{1:[8],2:[9],6:[10]}),(10,3,149,183,{155:[21],159:[21],160:[21],163:[39],178:[21],182:[21]}),
        (5,5,1097,1117,{1101:[12],1106:[13]}),(6,5,1118,1118,{1118:[15]})]:
        src=art(index,scene,lo,hi)
        times=json.loads((D/f'web/pair/play-{scene}.json').read_bytes())[lo-1:hi+1]
        if len(times)==hi-lo+1:times.append(dict(t=times[-1]['t']+1))
        add(index,src,times,defaultdict(list,{k-lo+1:v for k,v in sounds.items()}))
    video.write_bytes(result+bytes(512))

def encode(pages,index,raw,positions,events):
    memory={}
    old=set()
    age={p:-1 for p in pages}
    table=lut()
    quads={bytes(table[k:k+4]):k for k in range(256)}
    out=bytearray()
    desc=[]
    from lettering import story_strip
    strip=bytes(story_strip())
    assert len(strip)==230*160
    text=[strip[j:j+160] for j in range(0,len(strip),160)]
    for i,frame in enumerate(positions[:-1]):
        n=i+1
        if index==15 and (n<6 or 9<=n<=228):
            assert not events[n]
            continue
        rows=[raw[j:j+160] for j in range(i*19200,n*19200,160)]
        if index==15 and n==7:
            # Preload while the title is up. The first paragraph can
            # already be shown while we reuse the old title for the rest.
            rows=[bytes(160)]*18+text[:102]
            assert b''.join(rows)==raw[72*19200:73*19200]
        if index==15 and n==8:
            rows=[bytes(160)]*119+text+[bytes(160)]*120
        reuse={row:page for page,row in memory.items() if row in rows}
        # The final player frame remains visible until the first embrace
        # is complete. The two actor pages and the HUD occupy low RAM.
        candidates={p for p in pages if p>=0x90} if index==5 and n==1 else set(pages)
        free=sorted(candidates-old-set(reuse.values()),key=lambda p:(age[p],p),reverse=True)
        changes=[]
        rawrows=[]
        for row in rows:
            if row not in reuse:
                assert free, ('film row pool exhausted',index,n,len(pages),len(old),len(set(rows)))
                p=free.pop()
                if any(row[j:j+4] not in quads for j in range(0,160,4)):rawrows.append(bytes([255,p])+row)
                else:changes.append(bytes([p])+bytes(quads[row[j:j+4]] for j in range(0,160,4)))
                memory[p]=row
                reuse[row]=p
        order=[reuse[row] for row in rows]
        old=set(order)
        for p in old:age[p]=i
        assert [memory[p] for p in order]==rows
        if index==15 and n==8:
            addresses=bytes(j for p in order for j in (p,0))
            order=order[-120:]
        ticks=round(positions[n]['t']*6250000/1023000/104200)-round(frame['t']*6250000/1023000/104200)
        cues=events[n]
        if index==15 and n==233:
            # Tower and Akuma use the same $105B in two separate Apple
            # loops. The joined intro just played it over the tower.
            assert cues==[0]
            cues=[]
            ticks-=round(json.loads((D/'gt-audio.json').read_bytes())['tracks'][0]['cycles']*6250000/1023000/104200)
            assert ticks>0
        assert len(cues)<=3
        # One video table followed by six (destination,40 quads) per page.
        k=(len(changes)+5)//6+len(rawrows)
        blocks=(k+2)//2
        header=bytes(j for p in order for j in (p,0))+struct.pack('<HBB',ticks,k,blocks)+bytes(cues+[255])
        packet=bytearray(header.ljust(256,b'\0'))
        packet[251]=int(n==len(positions)-1)
        for j in range(0,len(changes),6):
            packet+=b''.join(changes[j:j+6]).ljust(256,b'\0')
        for row in rawrows:packet+=row.ljust(256,b'\0')
        out+=packet.ljust(blocks*512,b'\0')
        if index==15 and n==8:
            out+=addresses.ljust(1024,b'\0')+table.ljust(512,b'\0')
            memory.clear()
            old=set(order)
        desc.append([n,ticks,len(changes),blocks,cues])
    print('scene',index,len(out),'bytes',sum(len(c) for c in events.values()),'cues')
    if index==15:
        (D/'film.json').write_text(json.dumps(desc))
    return out
