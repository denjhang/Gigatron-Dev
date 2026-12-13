"""Build the fixed-tempo DST selections and a host-only PCM oracle."""
from pathlib import Path
import runpy, hashlib, struct, tempfile, shutil
import build

def main(mode, black=False):
    # Black keeps VGA sync for OUTX. Oscillator step is 3 + 32/128.
    assert not black or mode==3
    rate=1953.125*(3.25 if black else mode)
    row_ticks,block_ticks=(1875*13,1024) if black else (1875*mode,256)
    profile='Black' if black else f'Mode {mode}'
    root = Path((build.ROOT/'.local/pt3-library.txt').read_text().strip()).parent
    b = (root/'ironman/unknown/Ironman_-_DEATHRIDE.dst').read_bytes()
    assert len(b)==0x1c200 and b[0]==0 and b[100:102]==bytes([6,12])
    assert hashlib.sha256(b).hexdigest() == 'be7fcdef29cc288f25c8e62090e45950d35a0940851223d70005d41e8d161fe8'
    emit(b,mode,black,rate,row_ticks,block_ticks,profile,'DEATHRIDE','IRONMAN',
         'ironman-unknown-04' if black else f'ironman-unknown-0{4-mode}',False)


def emit(b,mode,black,rate,row_ticks,block_ticks,profile,title,artist,name,linear):
    order=b[1:1+b[101]]
    if linear:
        assert b[0]==0 and b[100]==6 and max(order)<32
    else:
        assert set(order)==set(range(6))
    high=0x8400 if linear else 0x9000
    used={b[i+1] for p in order for i in range(0x4200+p*384,0x4380+p*384,2)
          if 0<b[i]<128}
    # For one-shot samples the loop offset is the playable length.
    # Move the largest fitting sample into the spare low RAM window only
    # when expansion would exceed the high window (0x8400..0xf4ff).
    spill=None
    if linear:
        sizes={}
        for num in used:
            addr,end=struct.unpack_from('<HH',b,256+16*num)
            sizes[num]=end-addr+224
        if sum(sizes.values())+272>0x7400:
            spill=max((k for k in used if sizes[k]<=0x1e00),key=sizes.get)
    raw=bytearray([12]*256+[0]*16)
    samples={}
    cache={}
    # ROM masks bit 6 when wavA=0. A tagged tail sounds like
    # silence but needs just one end check per 32-sample block.
    guard=bytes([28])*224 if linear else bytes(32)
    banks=[]
    for num in sorted(used):
        addr,loop,page,_,size,label=struct.unpack_from('<HHBBH8s',b,256+16*num)
        if page==87 and 0x8000<=addr<0xc000:
            assert addr+size<=0xc000
            start=512+addr-0x8000
        else:
            assert addr>=0xc000
            start={86:0x13200,83:0xb200,84:0xf200}[page]+len(b)-0x1b200+addr-0xc000
        data=b[start:start+size].split(b'\xff')[0]
        assert len(data)<size and loop-addr in (0,len(data))
        assert not linear or loop-addr==len(data)
        values=bytes((x&15)+1 for x in data)
        assert all(160<=x<=175 for x in data)
        source=values
        # B uses one pitch per drum. Align its end with the refill boundary.
        if not linear and num in (6,7):
            note={6:25,7:20}[num]
            step=round(256*3497*2**((note-1)/12)/rate)
            values=bytes(values[i>>8] for i in range(0,len(values)*256,step))
            values+=bytes([12])*(-len(values)%32)
            data=bytes(v-1 for v in values)
        # Put one sample in low memory when the expanded bank would overflow.
        if num==spill:
            offset=0x6000-high
            banks.append((0x6000,values+guard))
        else:
            offset=len(raw)
            raw.extend(values+guard)
        samples[num]=(offset,source,loop==addr)
    rest=None
    pitches=[0]
    notes=[(0,0,0)]
    pattern=bytearray()
    for i in range(0x4200,0x4200+384*(max(order)+1),2):
        note,num=b[i:i+2]
        if (i-0x4200)//384 not in order:
            pattern.append(0)
            continue
        if linear and note==128:
            if rest is None:
                rest=len(notes)
                notes.append((0,0,0))
                pitches.append(0)
            pattern.append(rest)
            continue
        assert note<=45
        lane=(i//2)%3
        assert linear or lane!=2 or (num==1 and note)
        if not note:
            pattern.append(0)
            continue
        base,_,repeat=samples[num]
        cmd=(base,round(256*3497*2**((note-1)/12)/rate),base if repeat else 0)
        if linear:
            assert cmd[1]*32<=224*256
        elif lane==1:
            assert note=={6:25,7:20}[num]
            cmd=(base,0,0)
        # C retriggers each row. Reserve 960 bytes per pitch in two free regions.
        if not linear and lane==2:
            if note not in cache:
                idx=len(cache)
                cache[note]=(0x4200+idx*960 if idx<16 else 0xe400+(idx-16)*960,cmd[1])
            cmd=(cache[note][0]-0x9000,0,0)
        if cmd not in notes:
            pitches.append(note)
            notes.append(cmd)
        pattern.append(notes.index(cmd))
    assert len(notes)<=256
    # 28 white keys at five pixels per key. The top stem clears both sharps.
    keys=[(0,0)]
    white=0
    for n in range(48):
        is_sharp=n%12 in (1,3,6,8,10)
        keys.append((13+white*5-(2 if is_sharp else 0), int(is_sharp)))
        white+=not is_sharp
    with tempfile.TemporaryDirectory(dir=build.BUILD) as td:
        work=Path(td)
        with (work/'song.h').open('w') as out:
            print(f'#define DST_MODE {mode}',file=out)
            print(f'#define ROW_TICKS {row_ticks}',file=out)
            print(f'#define BLOCK_TICKS {block_ticks}',file=out)
            if linear:
                print('#define DST_LINEAR 1',file=out)
            if black:
                print('#define DST_BLACK 1',file=out)
            glyph=runpy.run_path(str(build.ROOT/'examples/pt3-player/pixels.py'))['GLYPHS']
            def text(s):
                return bytes.fromhex(''.join(glyph[c]+'00' for c in s))
            assert len(raw)<=(0x7400 if linear else 0x5400) and len(cache)<=20
            print(f'#define raw ((byte *){high})',file=out)
            for key,data in [('title',text(title)),('artist',text(artist+' / DIGITAL STUDIO')),('info',text(f'3 VOICES / {int(rate)} HZ / {len(order)*7.68:.2f} S')),('patterns',pattern),('order',order)]:
                print('const byte',key+'[]','={',file=out)
                for i in range(0,len(data),64):
                    print(','.join(map(str,data[i:i+64]))+',',file=out)
                print('};',file=out)
            for k,data in [('keyX',[x for x,b in keys]),('sharp',[b for x,b in keys]),('pitch',pitches)]:
                print('const byte '+k+'[]={' + ','.join(map(str,data))+'};',file=out)
            print('const Voice notes[]={',file=out)
            for base,step,loop in notes:
                print(f'{{(const byte *){base+high},0,{step},raw+{loop}}},',file=out)
            print('};',file=out)
        src=build.ROOT/'examples/dst-player'
        shutil.copyfile(src/'main.c',work/'main.c')
        # Link the playback bytes at their final addresses. No target-side unpack.
        banks.append((high,raw))
        for dest,step in cache.values():
            source=samples[1][1]
            length=960 if mode==3 else mode*256
            banks.append((dest,bytes(source[(i*step)>>8] for i in range(length))))
        with (work/'mix.s').open('w') as out:
            print(f'DST_MODE={mode}\nLINEAR={linear}',file=out)
            print('PCM=[',file=out)
            for addr,data in banks:
                pcm=bytes(4*v-3 if v else 0 for v in data)
                print(f'({addr},{pcm!r}),',file=out)
            print(']',file=out)
            print((src/'mix.s').read_text(),file=out)
        build.compile_gt1(build.GLCC/'lib/gigatron-lcc/glcc',work,name,None,['main.c','mix.s'],tracks=[f'{title} (DST) - {profile} - {int(rate)} Hz'])
    pcm=bytearray()
    lanes=[(bytes([12]),0,0,True)]*3
    for row in range(64*len(order)+2):
        for c in range(3):
            off=0x4200+384*order[(row//64)%len(order)]+6*(row%64)+2*c
            note,num=b[off:off+2]
            if note==128:
                lanes[c]=(bytes([12]),0,0,True)
            elif note:
                _,values,repeat=samples[num]
                lanes[c]=(values,0,round(256*3497*2**((note-1)/12)/rate),repeat)
        while len(pcm)//3<((row+1)*row_ticks+block_ticks-1)//block_ticks*32:
            for c,(values,p,step,repeat) in enumerate(lanes):
                if p>>8>=len(values):
                    p=0
                    if not repeat:
                        values,step=bytes([12]),0
                pcm.append(values[p>>8]*4-3)
                lanes[c]=(values,p+step,step,repeat)
    (build.BUILD/(name+'.pcm')).write_bytes(pcm)

def albums():
    root=Path((build.ROOT/'.local/pt3-library.txt').read_text().strip()).parent
    for title,artist,year,volume in [('O.ZONE','IRONMAN',1995,1),('SECTOR','EA',1996,1),('GreatIde','EA',1996,2)]:
        b=next(root.glob(f'{artist.lower()}/{year}/*_-_{title}_*.dst')).read_bytes()
        emit(b,2,False,4882.8125,18750,1024,'Mode 3',title.upper(),artist,
             f'{artist.lower()}-{year}-{volume:02}',True)


if __name__=='__main__':
    albums()
    for mode in (3,2,1):
        main(mode)
    main(3,black=True)
