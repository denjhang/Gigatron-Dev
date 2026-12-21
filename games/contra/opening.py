"""Compile the local US source archive and its half-scale pixel data for GT."""
import argparse
from collections import Counter
from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path
import re
import runpy
import shutil
import tempfile
from zipfile import ZipFile

from PIL import Image

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
helpers = runpy.run_path(str(HERE/'build.py'))
sample, array, read_table = [helpers[k] for k in ('sample','array','read_table')]


graphics=runpy.run_path(str(HERE/'graphics.py'))
cartridge=runpy.run_path(str(HERE/'extract.py'))['cartridge']


def pair_columns(cells,shapes,layout,updates):
    """Place common 8x16 halves in adjacent bands, without duplicating cells."""
    # The first eight columns are loaded by rebuild(), before scrolling starts.
    # Reserve ID 19 for the black sky. IDs below it take one tall BLIT.
    chosen=[]
    slots={}
    pairs=set()
    for tile,_ in Counter(layout[8*7:]).most_common():
        a,b,c,d=shapes[4*tile:4*tile+4]
        new=sorted({(a,c),(b,d)}-pairs)
        need={x for pair in new for x in pair}
        if len(need)!=2*len(new) or not need.isdisjoint(slots):continue
        for upper,lower in new:
            band,col=divmod(len(pairs),26)
            slots[upper]=band*52+col
            slots[lower]=slots[upper]+26
            pairs.add((upper,lower))
        chosen.append(tile)
        if len(chosen)==19:break
    if len(chosen)!=19 or 19 in chosen:raise ValueError('Incompatible scroll atlas')
    free=iter(sorted(set(range(len(cells)))-set(slots.values())))
    result=[None]*len(cells)
    for old,cell in enumerate(cells):
        if old not in slots:slots[old]=next(free)
        result[slots[old]]=cell
    order=chosen+[19]+[i for i in range(len(shapes)//4) if i not in chosen and i!=19]
    remap={old:new for new,old in enumerate(order)}
    indices=[slots[c] for t in order for c in shapes[4*t:4*t+4]]
    for i,old in enumerate(shapes):
        new=indices[remap[i//4]*4+i%4]
        assert result[new]==cells[old]
        if remap[i//4]<19 and i%4<2:
            assert new<130 and indices[remap[i//4]*4+i%4+2]==new+26
    return result,indices,[remap[t] for t in layout],[remap[t] for t in updates]


def scenery(parts,bank,columns=False):
    atlas,layout,floors,updates,bridges,collision,water=graphics['jungle'](parts,bank)
    # Share identical 8x8 quadrants between supertiles to fit the direct bank.
    # stream() leaves black columns intact in the incoming border.
    if any(any(row) for row in atlas[19]):raise ValueError("Sky tile changed")
    cells=[]
    shapes=[]
    for t in atlas:
        for y in (0,8):
            for x in (0,8):
                cell=tuple(row[x:x+8] for row in t[y:y+8])
                if cell not in cells:cells.append(cell)
                shapes.append(cells.index(cell))
    if columns:cells,shapes,layout,updates=pair_columns(cells,shapes,layout,updates)
    shapes=[0xc800+(i//26)*2048+i%26*8 if i<156 else 0xba18+(i-156)*8 for i in shapes]
    print('Cells',len(cells))
    if len(cells)>185:raise ValueError("Tile pages overflow")
    pages=[bytearray(208) for _ in range(48)]+[bytearray(232) for _ in range(8)]
    for n,cell in enumerate(cells):
        x=n%26*8 if n<156 else (n-156)*8
        for j,row in enumerate(cell):pages[min(6,n//26)*8+j][x:x+8]=row
    return pages,shapes,layout,floors,updates,bridges,collision,water


# Half-size redraw of the US $2f..$34 pickup family. At 12x8 the
# 2x2 vote drops the diamond, the feather cuts and the letter counters.
# Keep the silhouette shared, but hint the letters individually. M needs
# six columns for the notch, with a shadow where it meets either wing.
BADGE_FRAME = (
    '....#pr#....',
    '############',
    'wpr######rpw',
    'r#d######d#r',
    '#ps######sp#',
    '..r######r..',
    '...######...',
    '...######...',
)
BADGE_FACE = {
    'S': ('dpss', 'sd##', 'dssd', '##ds', 'sssd'),
    'L': ('p###', 'sr##', 'sr##', 'sr##', 'sssr'),
    'F': ('psss', 'sr##', 'sss#', 'sr##', 'sr##'),
    'B': ('pssd', 'sd#s', 'sssd', 'sd#s', 'sssd'),
    'R': ('pssd', 'sd#s', 'sssd', 's#s#', 's##s'),
    'M': ('dp####pd', 'dss##ssd', 'dsdssdsd', '#s####s#', 's####s'),
}
# Red enamel, dark red edges and pale highlights. The GT's dim scan
# modes need the face one level brighter than the feather shadows.
BADGE_INK = {'.':16, '#':0, 'd':2, 'r':3, 's':23, 'p':47, 'w':63}


def badge_row(badge,y):
    row=list(BADGE_FRAME[y])
    if 2<=y<=6:
        face=BADGE_FACE[badge][y-2]
        x=(12-len(face))//2
        row[x:x+len(face)]=face
    # stamp_badge copies a fixed silhouette, even at the ring seam.
    inset=(4,0,0,0,0,2,3,3)[y]
    assert len(row)==12 and all((c!='.')==(inset<=x<12-inset) for x,c in enumerate(row))
    return [BADGE_INK[c] for c in row]


def mask(im, flip, upside, badge=None):
    # Each run carries a 16-bit position relative to the sprite origin and
    # its length. A zero length ends the list. No background color key.
    im=im.convert('RGBA')
    w,h=(im.width+1)//2,(im.height+1)//2
    data=[]
    for j in range(h):
        y=h-1-j if upside else j
        if badge:
            assert (w,h)==(12,8)
            row=badge_row(badge,y)
        else:
            row=[sample(im,2*x,2*y,2) for x in range(w)]
        if flip: row.reverse()
        start=0
        while start<w:
            if row[start]==16:
                start+=1
                continue
            end=start+1
            while end<w and row[end]!=16:end+=1
            data.extend([start,j,end-start,*row[start:end]])
            start=end
    return w,h,data+[0,0,0]


def deck_cache(terrain,shapes,bridges,updates,phases):
    """Build a 30-cell copy list, shared by both Jungle bridges."""
    rows={}
    for start in bridges:
        cells=list(terrain)
        for section in range(4):
            pos=(start//16+section)*7+3
            for step in range(2):
                code=phases[2*section+step]
                if code:cells[pos+7*(step-1)]=updates[code]
            bands=[]
            for dy,offset in ((-1,2),(0,0),(0,2)):
                bands.append(tuple(shapes[4*cells[pos+dy+col*7]+offset+half]
                                   for col,half in ((-1,1),(0,0),(0,1),(1,0))))
            # A single center tile must uniquely identify all three bands.
            if rows.setdefault(cells[pos],bands)!=bands:
                raise ValueError('Ambiguous deck cache')
    if sorted(rows)!=[20,22,23]:raise ValueError('Unexpected deck keys')
    # The three skylines overlap by 24 pixels. The other two bands
    # of each state are consecutive at offsets 48, 112 and 176.
    a,b,c=[rows[k] for k in sorted(rows)]
    if a[0][1:]!=b[0][:3] or b[0][1:]!=c[0][:3]:
        raise ValueError('Unexpected deck overlap')
    tiles=a[0]+b[0][-1:]+c[0][-1:]+sum((m+l for _,m,l in (a,b,c)),())
    # Encode a column offset and one of six 8-page groups in a byte.
    assert len(tiles)==30 and all(0xc800<=t<0xf800 and not t&0x707 for t in tiles)
    return bytes((t&255)|((t-0xc800)>>11) for t in tiles)


def make(archive,prefix,parts,decks=False,columns=False,optimized=False,campaign=False):
    def bank(i):return archive.read(prefix+f'src/bank{i}.asm').decode('utf-8-sig')
    b=bank(2)
    pages,shapes,terrain,floors,updates,bridges,collision,water=scenery(parts,bank,columns)
    title,font,_=graphics['intro'](parts,bank,campaign)
    # Only 96 pixels fit outside a 160-pixel viewport on a 256-byte
    # row. Decode the last 32 separately once the left edge has entered.
    packed=bytearray()
    for start,end in [(0,96),(96,128)]:
        if campaign and not start:
            # The first columns can expand backwards while the beam is
            # on a blank row. The last 32 must still stream during motion.
            encode=runpy.run_path(str(HERE/'campaign.py'))['pack']
            packed.extend(bytes(0x100))
            packed.extend(encode(bytes(p for row in title for p in row[:96])))
            assert len(packed)<3324
            packed.extend(bytes(3324-len(packed)))
            continue
        tail=0x8000+len(packed)
        for row in title:
            line=row[start:end]
            x=0
            while x<len(line):
                y=x+1
                while y<len(line) and line[x]==line[y]:y+=1
                if y-x>=3:
                    packed.extend([y-x-1+128,line[x]])
                else:
                    while y<len(line) and not (y+2<len(line) and line[y]==line[y+1]==line[y+2]):y+=1
                    packed.append(y-x-1)
                    packed.extend(line[x:y])
                x=y
    groups=[read_table(b,'player_frame_sprite_tbl_0'+str(n),6) for n in range(4)]
    still=read_table(b,'player_small_seq_sprite_tbl',3)
    curl=read_table(b,'player_curled_sprite_code_tbl',4)
    curl[2:]=[n+16 for n in curl[2:]]
    # Adjacent jungle columns have identical collision layers until the gate.
    assert collision[:200:2]==collision[1:200:2] and water[::2]==water[1::2]
    # Floor heights repeat in each 16-pixel tile, except for the
    # right half of the gate ledge. Keep its original 8-pixel probe.
    assert len(floors)==208 and [i for i in range(1,208,2) if floors[i]!=floors[i-1]]==[201]
    assert all(floors[i]==56 for start in (48,66) for i in range(start,start+8))
    out=[f'#define TITLE_TAIL {tail}u',
         'static const byte font[]='+array(font)+';',
         'static const byte hudTiles[]='+array(graphics['hud_tiles'](parts,bank))+';',
         'static const byte runPose[]='+array([pose for pose in groups[1] for _ in range(8)])+';',
         'static const byte walkseq[]='+array(sum(groups,[]))+';',
         'static const byte stand[]='+array(still)+';',
         'const byte spinseq[]='+array([pose for pose in curl for _ in range(5)])+';',
         'const unsigned levels[]='+array(collision[:200:2]+collision[200:])+';',
         'static const byte lake[]='+array(water[::2])+';',
         'static byte land[]='+array(floors[::2])+';',
         f'#define GATE_LEDGE {floors[201]}',
         'static const unsigned bridges[]='+array(bridges)+';',
         'static const byte changes[]='+array(updates)+';',
         'static const byte bridge_tiles[]='+array(graphics['block'](bank(0),'exploding_bridge_destroyed_supertile_tbl')+bytes([0x1d]))+';',
         'static const byte tunnel[]='+array(graphics['block'](bank(0),'wall_plated_door_supertile_tbl'))+';']
    # First enemy screen starts loading once camera scrolls. The high two
    # bits of the type byte encode additional Y/attribute records.
    events=[]
    for screen in range(13):
        src=iter(graphics['block'](b,f'level_1_enemy_screen_{screen:02x}'))
        for pos in src:
            if pos==255:break
            kind=next(src)
            for _ in range(1+(kind>>6)):
                param=next(src)
                if kind&63 in (3,4,5,6,7):
                    events.append((screen*128+pos//2,kind&63,param))
    out+=['static const unsigned at_scroll[]='+array([e[0] for e in events]+[65535])+';',
          'static const byte kinds[]='+array([e[1] for e in events])+';',
          'static const byte params[]='+array([e[2] for e in events])+';']
    # Restore only changeable cells on restart.
    sites=[(x//16+n)*7+3 for x in bridges for n in range(4)]
    sites.extend([100*7+3,101*7+3])
    sites.extend(x*7+y for x in range(100,104) for y in (4,5))
    boxes=[]
    for i in range(12):
        seq=iter(graphics['block'](b,f'level_1_enemy_screen_{i:02x}'))
        for pos in seq:
            if pos==255:break
            kind=next(seq)
            for _ in range(1+(kind>>6)):
                attr=next(seq)
                if (kind&63)==2:boxes.append(attr&7)
    for i,t in enumerate(terrain):
        if t==updates[0]:sites.append(i)
    guns=[(pos+120,(p&240)//2) for pos,k,p in events if k in (4,7)]
    assert len(sites)==21 and all(x%16==8 and y%16==0 for x,y in guns)
    sites.extend(x//16*7+y//16-1 for x,y in guns)
    out.append('static const unsigned gunWorld[]='+array([x for x,y in guns])+';')
    out+=['static const unsigned sites[]='+array(sites)+';',
          'static const byte original[]='+array([terrain[i] for i in sites])+';',
          'static const byte boxType[]='+array(boxes)+';']
    out+=['static const unsigned boxWorld[]='+array([i//7*16+8 for i in sites[18:21]])+';',
          'static const byte boxY[]='+array([16+(i%7)*16 for i in sites[18:21]])+';']
    print('Dynamic tiles',sites,'contents',boxes)
    sprites=['0']*146
    title_size=len(packed)
    raw={}
    meta={}
    widths=[0]*146
    heights=[0]*146
    def add(index,code,p2=False,flip=False,upside=False):
        filename=code if isinstance(code,str) else f'sprite_{code:02x}'+('_p2' if p2 else '')+'.png'
        im=Image.open(BytesIO(archive.read(prefix+helpers['SPRITES']+filename)))
        w,h,data=mask(im,flip,upside,'SLFBRM'[index-124] if 124<=index<130 else None)
        # The three firing strides share a screen envelope. Preserve
        # every pixel and the original foot/centre anchors so a stride
        # change can reuse the sliding underlay.
        if index%26 in (13,14,15) and index<104:
            assert w//2==6 and h in (16,17)
            k=0
            while data[k+2]:
                data[k+1]+=17-h
                k+=3+data[k+2]
            w,h=13,17
        # DEEKV wraps the second byte at x=255. Keep every run's
        # 16-bit offset together, including on flipped animations.
        starts=set()
        k=0
        while k<len(data):
            starts.add(k&255)
            k+=3+data[k+2]
        while ((255-len(packed))&255) in starts:packed.append(0)
        sprites[index]=str(0x8000+len(packed))
        widths[index],heights[index]=w,h
        raw[index]=bytes(data)
        packed.extend(data)
    for p2 in range(2):
        for left in range(2):
            for n in sorted(set(sum(groups,[])+still+curl)):
                if p2 and n not in groups[1]:continue
                inv=n>=24
                add(p2*52+left*26+n,n-16 if inv else n,p2,left^inv,inv)
    for i,n in enumerate([0x27,0x28,0x43,0x36,0x37,0x4d,0x3b,0x3c]):
        add(104+i,n)
    add(112,0xaa)
    for i,n in enumerate((0xa,0xb,0xa,0xb,0xc)):
        add(115+i,n,False,i in (2,3),i in (2,3))
    for i,n in enumerate((0x35,0x38,0x39,0x3a,0x2f,0x30,0x31,0x32,0x33,0x34,0x2c,0x26,0x18)):
        if n!=0x26:add(120+i,n)
    for i,n in enumerate((0x19,0x1d,0x1b,0x1c)):
        add(133+i,n)
        add(137+i,n,False,True)
    add(141,0x73)
    add(142,0x73,False,True)
    add(143,0x1a)
    add(144,0x1a,False,True)
    # Relative positions within the combined bridge patch. Index 0
    # denotes an inactive burst. Resolve the half-pixel rounding here.
    offsets=[]
    for cx,cy in ((8,16),(16,8),(24,16),(16,16)):
        offsets.append(0)
        for id in (108,120,107):
            dx=cx-widths[id]//2
            dy=cy-(heights[id]+1)//2
            assert cx-8<=dx<=cx+8-widths[id] and cy-8<=dy<=cy+8-heights[id]
            offsets.append(dy*256+dx)
    # One byte holds all four 2-bit explosion poses. Phase 1, 2, 3
    # and the final deck burst start at ticks 0, 4, 8 and 14.
    def plume(t):
        return (1,2,3,1)[t//10] if 0<t<40 else 0
    smoke=[sum(plume(t-start)<<(2*i) for i,start in enumerate((0,4,8,14)))
           for t in range(60)]
    out.append('static const byte plume[]='+array(smoke)+';')
    out.append('const unsigned cloudOffset[]='+array(offsets)+';')
    if optimized:
        art=runpy.run_path(str(HERE/'artcode.py'))
        index,boxes=art['smoke_boxes'](smoke,offsets,raw)
        out+=['const byte plumeIndex[]='+array(index)+';',
              'const unsigned plumeBounds[]='+array(boxes)+';']
        packed,tail,addresses,meta=art['pack'](packed[:title_size],raw,campaign=campaign==4)
        for i,address in addresses.items():sprites[i]=str(address)
    if len(packed)>0x3a00:raise ValueError(f'Sprite bank overflow {len(packed)}')
    print('Title and masks',len(packed))
    # Two 12x8 item underlays occupy the first 24 bytes of these pages.
    assert widths[124:130]==[12]*6 and heights[124:130]==[8]*6
    assert (widths[109],heights[109])==(12,7)
    packed.extend(bytes(0x3a00-len(packed)))
    for row in pages[48:]:packed.extend(bytes(24)+row)
    assert len(packed)==0x4200
    packed.extend(terrain)
    if decks:
        phases=graphics['block'](bank(0),'exploding_bridge_destroyed_supertile_tbl')+bytes([0x1d])
        if len(packed)>0x44e0:raise ValueError('No space for deck offset table')
        packed.extend(bytes(0x44e0-len(packed)))
        packed.extend(deck_cache(terrain,shapes,bridges,updates,phases))
    packed.extend(bytes(0x4500-len(packed)))
    for p in shapes:packed.extend(p.to_bytes(2,'little'))
    if len(packed)>0x4800:raise ValueError('Shape bank overflow')
    packed.extend(bytes(0x4800-len(packed)))
    for row in pages[:48]:packed.extend(row+bytes(48))
    if optimized:
        for j in range(8):
            for i in range(4):
                dest=0x4800+256*(8*i+j)+208
                src=256*j+96+i*40
                packed[dest:dest+40]=tail[src:src+40]
    assert len(packed)==0x7800
    out+=['const unsigned pics[]='+array(sprites)+';',
          'static const byte widths[]='+array(widths)+';',
          'static const byte heights[]='+array(heights)+';']
    return '\n'.join(out)+'\n',raw,packed,meta


def bullet_shapes(archive,prefix):
    # Bank 6 uses $1f for M, $22 for F, $1f..$21 for S and
    # $23..$25 for the laser. Keep the same 2:1 scale as the player.
    bolts={}
    for n,code in enumerate([0x1f,0x22,0x1f,0x20,0x21,0x23,0x24,0x25,0x25],1):
        name=prefix+helpers['SPRITES']+f'sprite_{code:02x}.png'
        im=Image.open(BytesIO(archive.read(name))).convert('RGBA')
        w,h,data=mask(im,n==9,False)
        # Preserve small, bright cores that majority sampling drops.
        runs=[]
        k=0
        while data[k+2]:
            x,y,count=data[k:k+3]
            row=data[k+3:k+3+count]
            for j in range(count):
                sx=w-1-x-j if n==9 else x+j
                tile=im.crop((2*sx,2*y,2*sx+2,2*y+2))
                if any(a and min(r,g,b)>240 for r,g,b,a in (tile.getpixel((u,v)) for u in range(2) for v in range(2))):
                    row[j]=63
            runs.append((x,y,row))
            k+=3+count
        assert w<=8 and h<=8
        bolts[n]=(w,h,runs)
    return bolts


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('--project',type=Path,default=ROOT)
    parser.add_argument('--campaign',action='store_true',help='Build the campaign prefix with a bank 3 handoff')
    parser.add_argument('--base2',action='store_true',help='Build the separate four-stage prefix')
    parser.add_argument('--modes',nargs='+',type=int,choices=(1,2,3),default=[2])
    experiments=parser.add_mutually_exclusive_group()
    experiments.add_argument('--portable',action='store_true',help='Build a separate GT1 with optional ROM acceleration')
    experiments.add_argument('--window',action='store_true',help='Probe for the centered Mode 2 viewport as well')
    experiments.add_argument('--tones',action='store_true',help='Enable optional viewport and tracker extensions')
    experiments.add_argument('--tiles',action='store_true',help='Probe for tile strips, viewport and tracker extensions')
    experiments.add_argument('--sustain',action='store_true',help='Also accelerate tracker sustain and decay')
    experiments.add_argument('--runs',action='store_true',help='Also accelerate transparent sprite spans')
    experiments.add_argument('--preview5',action='store_true',help='Build the previous renderer separately for comparison')
    experiments.add_argument('--optimized',action='store_true',help='Build the integrated renderer separately')
    experiments.add_argument('--columns',action='store_true',help='Pack frequent terrain halves into 16-row BLITs')
    experiments.add_argument('--decks',action='store_true',help='Preload shared bridge backgrounds in the art bank')
    experiments.add_argument('--batch',action='store_true',help='Group underlay transfers in one art bank visit')
    experiments.add_argument('--strips',action='store_true',help='Build a separate experimental GT1 with exposed-strip copies')
    args=parser.parse_args()
    if args.base2:args.campaign=4
    if args.campaign and not args.runs:parser.error('--campaign requires --runs')
    if (args.window or args.tones or args.tiles or args.sustain or args.runs) and args.modes!=[2]:parser.error('The viewport requires Mode 2')
    project=args.project.resolve()
    out=project/'build'
    out.mkdir(exist_ok=True)
    compile_gt1=runpy.run_path(str(ROOT/'scripts/build.py'))['compile_gt1']
    cc=project/'toolchain/glcc-20251127-2.6.37/lib/gigatron-lcc/glcc'
    if not cc.exists():cc=compile_gt1.__globals__['GLCC']/'lib/gigatron-lcc/glcc'
    with ZipFile(project/'games/nes-contra-us-main.zip') as z:
        prefix,=[n[:-len('src/bank2.asm')] for n in z.namelist() if n.endswith('src/bank2.asm')]
        rom,parts=cartridge(project)
        integrated=not any((args.preview5,args.columns,args.decks,args.batch,args.strips))
        header,raw,packed,meta=make(z,prefix,parts,args.decks,args.columns or integrated,integrated,args.campaign)
        bolts=bullet_shapes(z,prefix)
        header+=runpy.run_path(str(HERE/'music.py'))['compile_music'](rom,array,fortress=args.campaign==4)
    for mode in args.modes:
        name='contra' if mode==2 else f'contra-m{mode}'
        if args.preview5:name+='-preview5'
        if args.strips:name+='-strips'
        if args.batch:name+='-batch'
        if args.decks:name+='-decks'
        if args.columns:name+='-columns'
        if args.optimized:name+='-optimized'
        if args.portable:name+='-portable'
        if args.window:name+='-window'
        if args.tones:name+='-tones'
        if args.tiles:name+='-tiles'
        if args.sustain:name+='-sustain'
        if args.runs:name+='-runs'
        print(f'Mode {mode}')
        build(out,header,raw,packed,bolts,cc,compile_gt1,mode,name,meta,args.campaign)


def build(out,header,raw,packed,bolts,cc,compile_gt1,mode,name,meta,campaign=False):
    batch=name.endswith('-batch')
    decks=name.endswith('-decks')
    native_runs=name.endswith('-runs')
    sustain=name.endswith('-sustain') or native_runs
    tiles=name.endswith('-tiles') or sustain
    tones=name.endswith('-tones') or tiles
    window=name.endswith('-window') or tones
    portable=name.endswith('-portable') or window
    if campaign:
        name='contra-prefix4' if campaign==4 else 'contra-prefix'
        header='#define CAMPAIGN 1\n'+header
    header=f'#define VIEWPORT {int(window)}\n#define WINDOW_MASK {20 if tiles else 4}\n#define TILE_STREAM {int(tiles)}\n'+header
    header=f'#define VIDEO_MODE {mode}\n#define BATCH {int(batch)}\n#define OPTIMIZED {int(bool(meta))}\n#define PORTABLE {int(portable)}\n'+header
    with tempfile.TemporaryDirectory(dir=out) as tmp:
        work=Path(tmp)
        (work/'opening.h').write_text(header,encoding='ascii')
        for f in ['opening.c','stage.h','hud.h','rect.s']:shutil.copyfile(HERE/f,work/f)
        (work/'score.s').write_text(f'CAMPAIGN={campaign}\nSUSTAIN={sustain}\nTONES={tones}\n'+(HERE/'score.s').read_text('utf8'),encoding='utf8')
        # Keep the original masked stream available for pixel comparisons.
        # Specialize the high-frequency poses without embedding any artwork
        # in the checked-in assembler.
        pics=re.search(r'pics\[\]=\{([^}]+)',header).group(1).split(',')
        hot={}
        for i in (13,14,15,108,120,107,109,8,9,24,25):
            # Free program space for the pickup compositor. The capsule
            # and the small burst already have identical art-bank spans.
            if native_runs and i in (108,109) or campaign and i==107:continue
            # The full campaign needs the large blast's duplicate code
            # space for the metal hit. Its mask remains in the atlas.
            if campaign==4 and i==120:continue
            if i in meta:continue
            if campaign==4 and i in (13,14,15):assert int(pics[i])==i
            address=int(pics[i])
            data=raw[i]
            k=0
            runs=[]
            while data[k+2]:
                length=data[k+2]
                offset=int.from_bytes(data[k:k+2],'little')
                runs.append((offset,list(data[k+3:k+3+length])))
                k+=3+length
            hot[address]=runs
        # The three firing strides share the first seven opaque spans.
        # Normalize to the leftmost pose so scratch never underflows.
        stride={int(pics[i]):dx for i,dx in ((13,1),(14,257),(15,0))}
        torso=hot[int(pics[15])][:7]
        for address,delta in stride.items():
            assert hot[address][:7]==[(off+delta,row) for off,row in torso]
            hot[address]=hot[address][7:]
        hot['torso']=torso
        bursts=[int(pics[i]) for i in (108,120,107)]
        (work/'mask.s').write_text(f'TITLE_LZ={bool(campaign)}\nRUNS={native_runs}\nBANKED={bool(meta)}\nDECKS={decks}\nSTRIDE={stride!r}\nBURSTS={bursts!r}\nHOT={hot!r}\n'+(HERE/'mask.s').read_text(encoding='utf8'),encoding='utf8')
        strips=name.endswith('-strips')
        columns=name.endswith('-columns') or bool(meta)
        flags=f'RUNS={native_runs}\nSUSTAIN={sustain}\nTILES={tiles}\nTONES={tones}\nWINDOW={window}\nPORTABLE={portable}\n'
        (work/'fast.s').write_text(flags+f'OPTIMIZED={bool(meta)}\nCOLUMNS={columns}\nDECKS={decks}\nBATCH={batch}\nSTRIPS={strips}\nVIDEO_MODE={mode}\nBOLTS={bolts}\n'+(HERE/'fast.s').read_text(encoding='utf8'),encoding='utf8')
        overlay=(ROOT/'games/block-shooter/game.ovl').read_text(encoding='utf8')
        (work/'game.ovl').write_text(overlay,encoding='ascii')
        compile_gt1.__globals__['BUILD']=work
        extra=[]
        if campaign:
            shutil.copyfile(HERE/'handoff.s',work/'handoff.s')
            extra=['handoff.s']
        compile_gt1(cc,work,'contra','game.ovl',['opening.c','score.s','fast.s','mask.s','rect.s']+extra)
        binary=work/'contra.gt1'
        gt=binary.read_bytes()
        off=0
        while not off or gt[off]:
            start=int.from_bytes(gt[off:off+2],'big')
            size=gt[off+2] or 256
            if start<0x8000 and start+size>0x800:raise ValueError('video page overlap')
            off+=size+3
        if len(gt)!=off+3:raise ValueError('GT1 entry missing')
        # Video RAM is temporary staging space until boot copies it to bank 2.
        # Redirect all rows before the first payload page arrives. The
        # padding at $4100 remains black until the startup clear.
        if any(packed[0x3900:0x3a00]):raise ValueError('Boot blank page occupied')
        blackout=bytes([0x41,0,0])+bytes(256)+bytes([1,0,240])+bytes([0x41,0])*120
        gt=gt[:-3]+blackout+b''.join(bytes((8+y,0,0))+packed[256*y:256*y+256] for y in range(120) if 8+y!=0x41)+gt[-3:]
        binary.write_bytes(gt)
        side=work/'contra.gt1.map.json'
        info=json.loads(side.read_text())
        # The linker can otherwise place live data in the descending stack.
        if campaign and max(f['end'] for f in info['fragments']) > 0xff00:
            raise ValueError('Campaign prefix must leave the last page for the stack')
        if tones:
            symbols={f['name']:f['start'] for f in info['fragments']}
            for symbol,length in [('fxTracks',28),('volume',16),('pulseGain',16)]:
                if (symbols[symbol]&255)+length>256:raise ValueError(symbol+' crosses a mixer page')
            if (symbols['tonekeys']|symbols['fxkeys'])&1:raise ValueError('unaligned keys')
        if meta:
            bounds,=[f for f in info['fragments'] if f['name']=='plumeBounds']
            if bounds['start']&1:raise ValueError('Unaligned smoke bounds for LDXW')
            info['artCode']=meta
        info['sha256']=sha256(gt).hexdigest()
        side.write_text(json.dumps(info,indent=2),encoding='utf8')
        side.replace(out/(name+'.gt1.map.json'))
        binary.replace(out/(name+'.gt1'))
        print('Final',len(gt),info['sha256'])


if __name__=='__main__':main()
