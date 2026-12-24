"""Build the cartridge from local SMS and Nokia assets without running either one."""
import io
from hashlib import sha256
from pathlib import Path
import struct
from zipfile import ZipFile

from PIL import Image


def resources(jar):
    for k in range(3):
        data = jar.read(f'res{k}.bin')
        header, count = struct.unpack_from('>HH', data)
        pos = 4
        for _ in range(count):
            size, = struct.unpack_from('>H', data, pos)
            pos += 2
            name = data[pos:pos+size].decode('ascii')
            pos += size
            offset, size = struct.unpack_from('>IH', data, pos)
            pos += 6
            yield name, data[header+offset:header+offset+size]
        assert pos == header



import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
from music import test_bank,cartridge,effects,ALL_SONGS,ALL_FX,FX,SILENT

# P9 campaign encoder, nonoverlapping matches for the stock COPY primitive.
def compress(src,dictionary=b'',mutable=(),*,candidates=24):
    """Shortest parse using literals and nonoverlapping near and far copies.

    The optional dictionary precedes the output. Matches must exclude every
    mutable offset because those bytes can change while Jungle is running.
    """
    from collections import defaultdict,deque
    src=bytes(dictionary)+bytes(src)
    start=len(dictionary)
    n=len(src)
    seen=defaultdict(lambda:deque(maxlen=candidates))
    # Limit each dictionary match at the next mutable byte in O(1).
    safe=[start]*(start+1)
    if mutable:
        for p in range(start-1,-1,-1):
            safe[p]=p if p in mutable else safe[p+1]
    cost=[0]+[n*2]*n
    prev=[None]*(n+1)
    for pos in range(start-2):
        if pos not in mutable:seen[src[pos:pos+3]].append(pos)
    cost[start]=0
    for i in range(start,n):
        best=cost[i]+1
        for j in range(i+1,min(n,i+63)+1):
            if best+j-i<cost[j]:
                cost[j]=best+j-i
                prev[j]=i,0
        key=src[i:i+3]
        longest=2
        for pos in reversed(seen[key]):
            d=i-pos
            limit=min(n-i,d,67)
            if pos<start:
                limit=min(limit,safe[pos]-pos)
            if limit<=longest or src[pos+longest]!=src[i+longest]:continue
            k=3
            while k<limit and src[pos+k]==src[i+k]:k+=1
            for length in range(longest+1,k+1):
                size=2 if d<=2048 and length<=18 else 3
                if length==3 and size==3:continue
                j=i+length
                if cost[i]+size<cost[j]:
                    cost[j]=cost[i]+size
                    prev[j]=i,d
            longest=max(k,longest)
            if longest==67:break
        seen[key].append(i)
    out=[]
    while n>start:
        i,d=prev[n]
        size=n-i
        if not d:chunk=bytes([size])+src[i:n]
        elif d<=2048 and size<=18:chunk=bytes([128+((size-3)<<3)+((d-1)>>8),(d-1)&255])
        else:chunk=bytes([64+size-4,d&255,d>>8])
        out.append(chunk)
        n=i
    return b''.join(reversed(out))+bytes(1)


def emit(out, name, data, kind='byte', attr=''):
    print(f'const {kind} {name}[] {attr} = {{', file=out)
    for i in range(0, len(data), 32):
        print(','.join(map(str, data[i:i+32])) + ',', file=out)
    print('};', file=out)


def color(pixel):
    r, g, b, _ = pixel
    return (r+42)//85 | ((g+42)//85 << 2) | ((b+42)//85 << 4)


def sprite(img):
    # Contra's portable pose representation: dx,dy,length,opaque pixels.
    out = list(img.size)
    for y in range(img.height):
        x = 0
        while x < img.width:
            if img.getpixel((x,y))[3] < 128:
                x += 1
                continue
            start = x
            while x < img.width and img.getpixel((x,y))[3] >= 128:
                x += 1
            out.extend((start, y, x-start))
            out.extend(color(img.getpixel((i,y))) for i in range(start,x))
    return out + [0,0,0]


def scale(n):
    return (7*n+4)//8


def scaled(img):
    return img.resize(tuple(map(scale,img.size)),Image.Resampling.NEAREST)


def field(img):
    assert img.width==128
    return scaled(img)


glyphs = {
    '0':(31,17,31),'1':(18,31,16),'2':(29,21,23),'3':(17,21,31),
    '4':(7,4,31),'5':(23,21,29),'6':(31,21,29),'7':(1,1,31),
    '8':(31,21,31),'9':(23,21,31),'A':(30,5,30),'C':(14,17,17),
    'D':(31,17,14),'E':(31,21,17),'F':(31,5,1),'G':(14,17,29),
    'H':(31,4,31),'I':(17,31,17),'L':(31,16,16),'M':(31,2,31),
    'O':(14,17,14),'P':(31,5,2),'R':(31,5,26),'S':(18,21,9),
    'T':(1,31,1),'U':(15,16,15),'V':(7,24,7),'W':(31,8,31),'B':(31,21,10),'N':(31,6,31),'X':(27,4,27),'K':(31,4,27),'Y':(3,28,3),
    'Z':(25,21,19),'Q':(15,25,31),'J':(8,16,15),'!':(0,23,0),
    '-':(4,4,4),'.':(0,16,0),'/':(24,4,3),':':(0,10,0),
    '>':(17,10,4),'<':(4,10,17),'#':(10,31,10),'+':(4,14,4)
}

# The same native 64x9 Gigatron grid as Contra P9 graphics.py.
WORDMARK=(
    '........ # ........ ........ #....... ........ ........ ........',
    '........ . ........ ........ #....... ........ ........ ........',
    '######## # ######## ######## ######## ######## ######## ########',
    '#......# # #......# .......# #....... #....... #......# #......#',
    '#......# # #......# ######## #....... #....... #......# #......#',
    '#......# # #......# #......# #....... #....... #......# #......#',
    '######## # ######## ######## ######## #....... ######## #......#',
    '.......# . .......# ........ ........ ........ ........ ........',
    '######## . ######## ........ ........ ........ ........ ........',
)


def title_sheet(img):
    # jsSMS frames 139,147,155,163,171,179. Only the palette changes.
    # Keep the Nokia outlines, lettering and highlights. Rows 32..88 are
    # read from clean bank 3, never shown behind the menu.
    def rgb(c):return tuple(((c>>s)&3)*85 for s in (0,2,4))+(255,)
    # Leave six clear scan rows between the wordmark and the title.
    # Translate the scaled pixels together so the lettering is unchanged.
    img.paste(img.crop((0,0,112,26)),(0,4))
    img.paste(rgb(0),(0,31,112,112))
    img.paste(rgb(41),(0,89,112,90))
    for y,line in enumerate(WORDMARK):
        for x,c in enumerate(line):
            if c=='#':img.putpixel((24+x,80+y),rgb(63))
    # Bake the three lines into the title so the menu needs no text redraw.
    for y,text,ink in [(91,'1988 COMPILE',63),(98,'2003  SQUARE ENIX',63),(105,'2026 DENJHANG & CODEX',60)]:
        x=57-2*len(text)-text.count('&')
        for c in text:
            columns=(10,21,21,10,16) if c=='&' else glyphs.get(c,(0,0,0))
            for i,bits in enumerate(columns):
                for j in range(5):
                    if bits&(1<<j):img.putpixel((x+i,y+j),rgb(ink))
            x+=len(columns)+1
    return img


def bank_pose(src,left):
    # Roll around the longitudinal axis between columns 6 and 7.
    # Keep the nose fixed. Compress the span, expose the high wing's
    # light edge and lower the shaded outboard engine on the other side.
    rows=(
        '......WW......',
        '......WW......',
        '.....SWWL.....',
        '.....LDDW.....',
        '.....LMDW..W..',
        '....SLWML..W..',
        '....MLLWLS.LW.',
        '....SDWLDWLWW.',
        '...SMLLDLLSWL.',
        '..SDMWLMWLSWL.',
        '.SMSDMWMDMLWL.',
        '.SLMDDMMDDDRD.',
        '.DMDRRDDRR....',
        '..RDFF..FF....',
    )
    ink=dict(zip('WLSMDRF',[(6,0),(8,2),(5,2),(6,4),(6,3),(4,12),(4,13)]))
    img=Image.new('RGBA',src.size)
    for y,row in enumerate(rows):
        assert len(row)==src.width==14
        for x,c in enumerate(row):
            if c!='.':img.putpixel((x if left else 13-x,y),src.getpixel(ink[c]))
    return img


def pack():
    source = Path(__file__).resolve().parent
    if Path.cwd() == source:
        raise SystemExit('Build using scripts/build.py aleste from the project root.')
    games = source.parent
    with ZipFile(games / 'Power-Strike_J2ME_ZH_v102-Nokia-N7260.jar') as z:
        art = dict(resources(z))
    def image(name):
        return Image.open(io.BytesIO(art[name+'.png'])).convert('RGBA')
    palette={(64,96,32):4,(96,128,32):5,(128,160,32):9}
    rom=cartridge()
    score,test_fx=test_bank(rom)
    # The bonus material temporarily replaces the clean scroll strip.
    # At boot park 4 KiB in bank 2 and the rest beyond the clean map.
    packed=compress(score[0x3c00:])
    rows=(len(packed)-4096+95)//96
    assert 0<rows<=31, len(packed)
    data=score[:0x3c00]+packed
    assert len(data)<=0x5780
    archive=effects(rom)
    scenes=[]
    def add(img,*layers):
        scenes.append(0x8000+len(archive))
        raw=bytes((palette.get(p[:3],color(p)) if p[3]>=128 else 0)
                  for layer in (img,*layers) for p in layer.get_flattened_data())
        assert len(raw)<=53*256
        archive.extend(compress(raw,candidates=64))
        print('scene',len(scenes),len(archive))
    for i in range(4):
        add(field(image('bg'+str(i))))
    # Positions relative to the core from c.java, round handlers 12..14.
    parts=[[(64,40),(40,32),(40,48),(88,32),(88,48),(56,64),(56,16),(72,16),(72,64)],
           [(48,20),(80,20),(64,51),(40,43),(88,43),(40,59),(88,59)],
           [(64,40),(14,15),(114,15),(14,65),(114,65)]]
    for i,targets in enumerate(parts,1):
        name='boss'+str(i)
        base=image(name+'base')
        bg=Image.new('RGBA',(128,128))
        if i==1:bg.alpha_composite(base,(24,0))
        else:
            bg.alpha_composite(base,(64-base.width,0))
            bg.alpha_composite(base.transpose(Image.Transpose.FLIP_LEFT_RIGHT),(64,0))
        # Nokia loads boss1's shutters for both of the first two bases.
        # Keep the original empty sockets in the clean layer. The last
        # 1024 bytes of the cache can hold both opaque tiles (784+196).
        prefix='boss3' if i==3 else 'boss1'
        center=scaled(image(prefix+'center0'))
        part=scaled(image(prefix+'part0'))
        assert center.size==(28,28) and part.size==(14,14)
        assert all(t.getextrema()[3]==(255,255) for t in (center,part))
        add(field(bg),center,part)
    title=Image.new('RGBA',(128,128))
    # The 27 bands in Nokia c.c6, sampled in phone coordinates.
    bands=[10,16,32,40,48,56]+[2112+2056*i for i in range(11)]+[549016+526344*i for i in range(10)]
    for y in range(128):
        rgb=bands[y*27//128]
        title.paste((rgb>>16,rgb>>8&255,rgb&255,255),(0,y,128,y+1))
    title.alpha_composite(image('logo1'),(10,7))
    title.paste((0,0,0,255),(0,35,128,103))
    for y in (34,103):title.paste((85,170,255,255),(0,y,128,y+1))
    add(title_sheet(field(title)))
    assert len(archive)<=28672
    # Move the last 10 KiB at boot. The hidden columns of the screen
    # then stay available for vCPU code during play and scene changes.

    with open('assets.h','w',encoding='ascii') as out:

        emit(out,'scenes',scenes,'unsigned')
        # Keep the background, shadows and white outlines outside the cycle.
        for i,colors in enumerate(((0,1,2,3,7,11),(2,3,7,11,15,31),(3,7,11,15,31,47))):
            lut=dict(zip((1,2,3,7,11,27),colors))
            emit(out,'heat'+str(i),[lut.get(c,c) for c in range(32)])
        emit(out,'targets',[b for group in parts for pair in (group+[(0,0)]*(9-len(group))) for b in (24+scale(pair[0]),scale(pair[1]))])
        emit(out,'waves',art['round.map'])
        runs={}
        banked=0
        addr=0x8300
        for name in ('player_0','zako1','zako4','zako8','bom0','bom1','bom2','pow_c','tekidan0','shot01_m','zako2','zako3','zako5_0','zako6','zako7','zako9_0','hodai_base','arm7','arm1_0','arm6a','arm8a','pow_1','twin','triple','arm1_1','arm2c','arm2d','arm6b','arm8b','arm8c','shot1a','player_1','player_left','player_right','forward'):
            if name=='forward':
                # Preserve Nokia painter order, type 5 over type 6.
                img=scaled(image('arm1_0'))
                img.alpha_composite(scaled(image('shot01_m')))
                img=img.crop((2,0,12,14))
                forward=addr>>8
            elif name in ('twin','triple'):
                img=Image.new('RGBA',(16,14))
                jet=scaled(image('shot01_m')).crop((4,0,9,14))
                for x in ((0,11) if name=='twin' else (0,6,11)):img.alpha_composite(jet,(x,0))
            elif name in ('player_left','player_right'):
                img=bank_pose(scaled(image('player_0')),name=='player_left')
            else:
                img=scaled(image(name))
            if name in ('pow_1','pow_c','shot01_m','arm1_0'):
                img=img.crop(img.getbbox())
            if name=='zako2':
                assert img.size==(12,27)
                diagonal=addr>>8
            elif name in ('zako1','zako4'):
                assert img.size==(14,14)
            elif name.startswith(('zako','hodai','bom')):
                box=Image.new('RGBA',(max(img.width,16),max(img.height,16)))
                box.paste(img,((box.width-img.width)//2,(box.height-img.height)//2))
                img=box
            raw=sprite(img)
            # P9 store_pose: DEEK and SYS_Runs fetch dx/dy together.
            # Even the terminator cannot start on the last byte of a page.
            starts=set()
            pos=2
            while pos<len(raw):
                starts.add(pos & 255)
                pos+=3+raw[pos+2]
            assert pos==len(raw)
            offset=next(k for k in range(0,254,2) if 255-k not in starts)
            if name=='shot01_m':shot=addr>>8
            if name=='player_left':left=addr>>8
            if name=='player_right':right=addr>>8
            if name=='forward':assert (left,right)==(forward-2,forward-1)
            if name in ('player_0','player_left','player_right','pow_c','pow_1','bom0','bom1','bom2','zako1','zako2','zako3','zako4','arm1_0','tekidan0','shot01_m','shot1a','forward'):
                runs[addr>>8]=(offset,raw)
            # Keep the two large late-stage ships with the long weapons.
            # Frees resident space for the wrap-aware flight masks.
            if name in ('zako6','hodai_base','arm7','arm2c','arm2d','arm6b','arm8c','arm8b'):
                # A resident four-byte descriptor points at runs in bank 2.
                while ((255-len(archive))&255) in starts:archive.append(0)
                dest=0x8000+len(archive)
                archive.extend(raw)
                emit(out,name,[*raw[:2],(dest+2)&255,(dest+2)>>8],
                     attr=f'__attribute__((org({0x8240+4*banked})))')
                banked+=1
                continue
            emit(out,name,raw,attr=f'__attribute__((org({addr+offset})))')
            if name in ('shot01_m','forward'):
                # At launch the pilot covers the tail. Keep the exposed
                # nose separate so scrolling cannot erase it with the jet.
                launch=sprite(img.crop((0,0,img.width,7)))
                assert offset+len(raw)<=160 and len(launch)<=95
                emit(out,'tip' if name=='shot01_m' else 'muzzle',launch,
                     attr=f'__attribute__((org({addr+160})))')
            addr+=256*((offset+len(raw)+255)//256)
            if name in ('pow_1','shot1a'):
                offsets=[]
                pos=2
                for y in range(3,10):
                    while raw[pos+1]!=y or raw[pos]>(img.width-7)//2 or raw[pos]+raw[pos+2]<(img.width-7)//2+7:
                        assert raw[pos+2], (name,y)
                        pos+=3+raw[pos+2]
                    offsets.append(pos+3+(img.width-7)//2-raw[pos])
                emit(out,name+'Rows',offsets)
        for n in range(1,9):
            number=image('num_'+str(n))
            badge=image('pow_1').crop((4,4,12,12))
            badge.alpha_composite(number)
            emit(out,f'num_{n}',[color(v) for v in scaled(badge).get_flattened_data()])
        # Slots 2..9 use off-screen columns. The second beam needs a
        # taller, narrower save than the second spread or burst.
        print('unsigned patches[16]={0xee00,0xee10,0x10a0,0x10bc,0x2ca0,0x2cbc,'
              '0x10d8,0x48a0,0x2cd8,0x48bc,0xee20,0xee30,0xee40,0xee50,0xee55,0xee5a};',file=out)
        print('sprite end',hex(addr),'bank 2 size',len(archive))
        assert len(archive)<=0x7000
        archive=archive.ljust(0x7000,b'\0')
        emit(out,'archive',archive[:0x4400],attr='__attribute__((org(0x1000)))')
        # Resident code starts in the margins of pages $54..$57.
        # Stage the final KiB on eight half pages instead of overwriting it.
        for i in range(8):
            emit(out,'seed'+str(i),archive[0x4400+i*128:0x4480+i*128],
                 attr=f'__attribute__((org({0x5400+i*256})))')
        Path('music.bank').write_bytes(b'GTB3'+data.ljust(0x5780,b'\0')+archive[0x4800:]+bytes(120)+b'ALESTE01')
        template=(source/'engine.s').read_text(encoding='ascii')
        tag=sha256(repr(runs).encode('ascii')).digest()[:4]
        header = f'SHOT = {shot}; FLIGHT_TAG = {list(tag)}\nFORWARD = {forward}\nDIAGONAL = {diagonal}\nRUNS = {runs!r}\n'
        for name, standard in [('engine.s', False), ('engine-standard.s', True)]:
            Path(name).write_text(header + f'STANDARD_ONLY = {standard}\n' + template, encoding='ascii')
        print(f'#define TEST_ROWS {rows}\n#define MUSIC_COUNT {len(ALL_SONGS)}\n'
              f'#define SFX_COUNT {len(ALL_FX)}\n#define LIVE_FX {len(FX)}\n'
              f'#define SILENT_TRACK {SILENT}',file=out)
        emit(out,'testFx',test_fx,'unsigned')
        for name,ids in [('musicIds',ALL_SONGS),('soundIds',ALL_FX)]:
            emit(out,name,[ord(c) for n in ids for c in f'{n:02X}'])
        emit(out,'font',[int(f"{v:05b}"[::-1],2)<<2 for c in range(32,91) for v in glyphs.get(chr(c),(0,0,0))])


if __name__ == '__main__':
    pack()
