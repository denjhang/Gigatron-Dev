from pathlib import Path
from functools import lru_cache
import hashlib, zipfile, json, os, runpy, shutil, subprocess
from PIL import Image
import sample
import menu
import argparse
args=argparse.ArgumentParser()
args.add_argument('--mode',type=int,choices=(1,2),default=2)
args.add_argument('--reference',action='store_true',help='build original Mode 2 WebNES replay target')
args.add_argument('--trial',action='store_true',help='leave the watched browser build unchanged')
opts=args.parse_args()
mode=2 if opts.reference else opts.mode

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
PROJECT = ROOT.parents[2]
default_glcc = ROOT/'build/glcc-current'
if not (default_glcc/'lib/gigatron-lcc/glcc').is_file():
    default_glcc = PROJECT/'toolchain/glcc-20251127-2.6.37'
glcc_root = Path(os.environ.get('GLCC_ROOT', default_glcc)).resolve()
cc = glcc_root/'lib/gigatron-lcc/glcc'
if not cc.is_file():
    raise SystemExit(f'GLCC driver not found at {cc}. Set GLCC_ROOT to the installation prefix.')
# The Python driver can otherwise pick up another installation's tools.
os.environ['LCCDIR'] = str(cc.parent)
version = runpy.run_path(str(cc.with_name('glccver.py')))['ver']
legacy = version.startswith('GLCC_RELEASE_2.6')
print(version, 'legacy overlay' if legacy else 'segment pragmas')
OUT = ROOT / 'build/kungfu'
OUT.mkdir(parents=True, exist_ok=True)
MATCH = OUT / 'match'
if not all((MATCH / f'{f}.rgba').exists() for f in (25, 140, 240)):
    subprocess.run(['node', HERE/'reference.mjs', '420', 'wang', MATCH], check=True)

def action_reference(name, buttons, count=350):
    folder = OUT/name
    script = OUT/(name+'.json')
    values = [8 if 30<=i<34 else buttons(i) for i in range(count)]
    if not script.exists() or json.loads(script.read_text()) != values or not (folder/f'{count-1}.rgba').exists():
        script.write_text(json.dumps(values))
        subprocess.run(['node', HERE/'reference.mjs', str(count), script, folder], check=True)
    return folder

ACTIONS = action_reference('actions',lambda i:
    1 if 240<=i<265 else 2 if 275<=i<300 else 32 if i>=310 else 0)
HIGH = action_reference('high',lambda i:
    130 if i in (240,272) else 128 if i==267 else 0)
LOW = action_reference('low',lambda i:
    33 if i==240 else 34 if i==270 else 32 if 238<=i<260 or 265<=i<290
    else 1 if i==295 else 128 if i>=296 else 0)

HIT = action_reference('hit',lambda i:128 if 240<=i<291 else 2 if i==291 else 0, 380)
JUMP = action_reference('jump',lambda i:16 if i==240 else 144 if i==278 else 2 if i==286 else 0)
FLY = action_reference('fly',lambda i:144 if i==240 else 2 if 246<=i<=263 else 0)
IDLE=OUT/'idle'
WIN=OUT/'win'
TAO=OUT/'tao'
CHEN=OUT/'chen'
CHAIN=OUT/'chen-atlas'
DEMO=OUT/'demo'
if not (DEMO/'330.rgba').exists() or not (DEMO/'1270.ram').exists():
    empty=OUT/'idle-title.json'
    empty.write_text('[]')
    subprocess.run(['node',HERE/'reference.mjs','1272',empty,DEMO,'--ram-only','--pixels=330'],check=True)
if not (CHEN/'3790.rgba').exists() or not (CHEN/'inputs.json').exists():
    frames=[3177,3630,3731,3732,3735,3740,3750,3756,*range(3760,3791),3800,3900]
    subprocess.run(['node',HERE/'reference.mjs','4200','spar2',CHEN,'--ram-only',
                    '--pixels='+','.join(map(str,frames))],check=True)
if not (CHAIN/'3806.rgba').exists():
    subprocess.run(['node',HERE/'reference.mjs','3810',CHEN/'inputs.json',CHAIN,
                    '--ram-only','--hide-lee','--chen-atlas',
                    '--pixels=3177,3742,3750,3758,3766,3774,3782,3790,3798,3806'],check=True)
if not (WIN/'2100.rgba').exists() or not (WIN/'inputs.json').exists() or any(json.loads((WIN/'inputs.json').read_text())[1828:]):
    subprocess.run(['node',HERE/'reference.mjs','2200','spar',WIN,'--ram-only',
                    '--pixels=1413,1445,1475,1505,1535,1565,1595,1625,1721,1850,1955,1956,1960,1980,1990,2020,2050,2100'],check=True)
if not (TAO/'2030.rgba').exists():
    subprocess.run(['node',HERE/'reference.mjs','2034',WIN/'inputs.json',TAO,
                    '--ram-only','--hide-lee','--tao-atlas',
                    '--pixels=1413,1966,1974,1982,1990,1998,2006,2014,2022,2030'],check=True)
if not (IDLE/'1660.rgba').exists():
    buttons=OUT/'idle.json'
    buttons.write_text(json.dumps([8 if 30<=f<34 else 0 for f in range(1700)]))
    subprocess.run(['node',HERE/'reference.mjs','1700',buttons,IDLE,'--ram-only',
                    '--pixels=1348,1404,1443,1550,1660'],check=True)
for actor in (4,5):
    dest=OUT/f'late{actor}'
    if not (dest/'308.rgba').exists():
        subprocess.run(['node',HERE/'reference.mjs','311',OUT/'idle.json',dest,
                        '--ram-only','--hide-lee','--late-atlas',f'--stage={actor}',
                        '--pixels='+','.join(str(244+8*i) for i in range(9))],check=True)
WANG=OUT/'poses'
if not (WANG/'308.rgba').exists():
    subprocess.run(['node',HERE/'reference.mjs','310','wang',WANG,'--hide-lee','--wang-atlas'],check=True)
SOLO = OUT/'solo'
if not (SOLO/'323.rgba').exists():
    subprocess.run(['node', HERE/'reference.mjs', '324', 'wang', SOLO, '--hide-lee'],check=True)

def tables(h):
    with zipfile.ZipFile(next((PROJECT/'games').glob('Yie*Japan*1.4*.zip'))) as z:
        rom=z.read(z.namelist()[0])
        prg=rom[16:16400]
        chr_data=rom[16400:]
    runpy.run_path(str(HERE/"music.py"))["generate"](prg,OUT,not opts.reference)
    # $D6BE interprets these 40 commands, including approach ($30) and
    # end ($FF). The idle screen uses the original DEMO legend.
    script=prg[0x170a:0x1733]
    assert script[-1]==255 and script.count(255)==1
    encode(h,'demoScript',[script])
    demo=screen(330,DEMO)
    encode(h,'demoLabel',[r[72:88] for r in demo[104:109]])
    (DEMO/'hud.bin').write_bytes(b''.join(demo[:73]+demo[96:]))
    encode(h,'impactY',[bytes(y+1 for y in prg[0x1dc8:0x1dcc])])
    # Two OAM impact tiles, with all four subpixel alignments. Transparent
    # pixels leave the existing fighter or staff visible below the spark.
    import re
    for number,palette in [(239,[0,0,0x34,63]),(241,[0,3,0,47])]:
        start=4096+number*16
        tile=chr_data[start:start+16]
        # Each diagonal ray ends in a single coloured pixel. Preserve its
        # farthest opaque sample per quadrant even in a mostly empty cell.
        rays={}
        ink=2 if number==239 else 1
        source=Image.new('RGB',(8,8))
        for y in range(8):
            for x in range(8):
                v=(tile[y]>>(7-x)&1)+2*(tile[y+8]>>(7-x)&1)
                if v==ink:
                    key=(x//4,y//4)
                    rays[key]=max(rays.get(key,()),((2*x-7)**2+(2*y-7)**2,x,y))
                if number==241:
                    source.putpixel((x,y),((5,5,5),(255,34,0),(5,5,5),(255,210,176))[v])
        assert len(rays)==4
        for dy in (0,1):
            for dx in (0,1):
                cells=[[[] for x in range(5)] for y in range(5)]
                for y in range(8):
                    for x in range(8):
                        v=(tile[y]>>(7-x)&1)+2*(tile[y+8]>>(7-x)&1)
                        cells[(y+dy)//2][(x+dx)//2].append(v)
                def reduce_cell(c):
                    # Outside an odd-aligned sprite the other samples are
                    # background too. Count each palette entry separately.
                    visible=max(range(1,4),key=lambda v:(c.count(v),v))
                    if c.count(visible)<4-len(c)+c.count(0):return 0
                    if number==241 and visible==3 and c.count(3)<3:return 27
                    return palette[visible]
                if number==241:
                    # Use the same warm highlights as the rest of palette 1.
                    im=Image.new('RGB',(10,10),(5,5,5))
                    im.paste(source,(dx,dy))
                    rows=[bytearray(r[16:-16]) for r in quantize(im)]
                    # Only extend the bright core above the lowest ray.
                    # Filling the last scanline joins its two red tips into
                    # a solid bar on top of the fighter's foot.
                    bottom=(7+dy)//2
                    for row,blocks in zip(rows[:bottom],cells):
                        for i,block in enumerate(blocks):
                            if not row[i] and block.count(0)==1 and 3 in block:
                                row[i]=reduce_cell(block)
                else:
                    rows=[bytearray(map(reduce_cell,r)) for r in cells]
                for _,x,y in rays.values():
                    rows[(y+dy)//2][(x+dx)//2]=palette[ink]
                sparks.append([(256*j+m.start(),list(m.group())) for j,r in enumerate(rows)
                               for m in re.finditer(rb'[^\x00]+',r)])
    # For a straight punch at a projectile, the only underlying sprite
    # is Lee's fist. Composite $F1 at NES resolution before downsampling.
    hand=Image.frombytes('RGBA',(256,240),(ACTIONS/'244.rgba').read_bytes())
    hand=hand.crop((84,172,92,182)).convert('RGB')
    colors=[None,(255,34,0),(5,5,5),(255,210,176)]
    tile=chr_data[4096+241*16:4096+242*16]
    for y in range(8):
        for x in range(8):
            c=((tile[y]>>(7-x))&1)+2*((tile[y+8]>>(7-x))&1)
            if c:hand.putpixel((x,y+1),colors[c])
    punch_flash.extend((256*j,list(r[16:20])) for j,r in enumerate(quantize(hand)))
    # Chen's palette 0 uses green in place of Wang's blue. Composite
    # the mid-height impact against the normal standing pose.
    torso=Image.frombytes('RGBA',(256,240),(MATCH/'240.rgba').read_bytes())
    # Include a row pair above the flash for the stroke neighbourhood.
    torso=torso.crop((64,170,80,182)).convert('RGB')
    # Tile $29 continues behind the forearm as the chain reaches Lee.
    # Preserve opaque black sprite pixels using the OAM coverage mask.
    covered=set()
    oam=(MATCH/'239.ram').read_bytes()[0x224:0x254]
    for y,t,a,x in zip(*[oam[i::4] for i in range(4)]):
        for j in range(8):
            k=4096+16*t+(7-j if a&128 else j)
            for i in range(8):
                if (chr_data[k]|chr_data[k+8])&(1<<i if a&64 else 128>>i):
                    covered.add((x+i-64,y+j+1-172))
    for y in range(4):
        bits=chr_data[16*0x29+4+y]
        for x in range(16):
            if (x,y) not in covered and bits&(128>>(x&7)):
                torso.putpixel((x,y+2),(255,255,255))
    tile=chr_data[4096+239*16:4096+240*16]
    for y in range(8):
        for x in range(8):
            c=((tile[y]>>(7-x))&1)+2*((tile[y+8]>>(7-x))&1)
            if c:torso.putpixel((x,y+3),(5,143,0) if c==2 else (255,255,255))
    chain_flash.extend((256*j,list(r[16:24])) for j,r in enumerate(quantize(torso)[1:]))
    # OAM coverage separates the grounded player from the staff underneath.
    for f in (1404,1443):
        oam=(IDLE/f'{f-1}.ram').read_bytes()[548:596]
        im=Image.frombytes('RGBA',(256,240),(IDLE/f'{f}.rgba').read_bytes())
        down=Image.new('RGB',(40,16),(5,5,5))
        for y,t,a,x in zip(*[oam[i::4] for i in range(4)]):
            if y>=191:continue
            start=4096+16*t
            for j in range(8):
                k=start+(7-j if a&128 else j)
                bits=chr_data[k]|chr_data[k+8]
                for i in range(8):
                    if bits & (1<<i if a&64 else 128>>i) and y+1+j<192:
                        down.putpixel((x+i-44,y+1+j-176),im.getpixel((x+i,y+1+j))[:3])
        sparks.append([(256*j+m.start(),list(m.group())) for j,r in enumerate(quantize(down))
                       for m in re.finditer(rb'[^\x00]+',r[16:-16])])
        (IDLE/f'down{f}.bin').write_bytes(b''.join(screen(f,IDLE)[76:96]))
    (IDLE/'retry.bin').write_bytes(b''.join(screen(1660,IDLE)))
    encode(h,'wangChance',[prg[0x2583:0x2589]])
    # The high kick is shared with the victory dance. Isolate Lee's OAM
    # from the defeated opponent. Here x=125, so the crop has odd phase.
    for f,first,end,x0,y0,w,hgt in [(1475,9,21,90,156,36,36),(1625,7,8,120,164,8,8)]:
        oam=(WIN/f'{f-1}.ram').read_bytes()[512+first*4:512+end*4]
        im=Image.frombytes('RGBA',(256,240),(WIN/f'{f}.rgba').read_bytes())
        tile=Image.new('RGB',(w,hgt),(5,5,5))
        for y,t,a,x in zip(*[oam[i::4] for i in range(4)]):
            for j in range(8):
                for i in range(8):
                    u,v=x+i-x0,y+1+j-y0
                    if not (0<=u<w and 0<=v<hgt):continue
                    k=4096+t*16+(7-j if a&128 else j)
                    if (chr_data[k]|chr_data[k+8])&(1<<i if a&64 else 128>>i):
                        tile.putpixel((u,v),im.getpixel((x+i,y+1+j))[:3])
        if w==8:
            # $E2 uses opaque black ink for both eyes and the three
            # corners of the smile. Keep that ink distinct from the
            # transparent index in the GT span stream.
            y,t,a,x=oam
            assert (x,y+1,t,a)==(x0,y0,0xe2,0x41)
            grin=sample.victory_face(chr_data[4096+t*16:4096+t*16+16])
            sparks.append([(256*j,list(r)) for j,r in enumerate(grin)])
            continue
        for pic in [tile,tile.transpose(Image.Transpose.FLIP_LEFT_RIGHT)]:
            sparks.append([(256*j+m.start(),list(m.group())) for j,r in enumerate(quantize(pic))
                           for m in re.finditer(rb'[^\x00]+',r[16:-16])])
            shifted=pic.crop((1,0,w+1,hgt))
            extra_kicks.append([(256*j+m.start(),list(m.group())) for j,r in enumerate(quantize(shifted))
                              for m in re.finditer(rb'[^\x00]+',r[16:-16])])
    for i in (3,4):
        for key,base,n in [('Ranges',0x247e,6),('Strike',0x235d,27),('Body',0x21f5,72)]:
            encode(h,'actor'+key+str(i+1),[prg[base+i*n:base+(i+1)*n]])
        move={3:6,4:3,5:2,2:4,1:8,7:0} if i==3 else {5:4,2:6,1:3,3:5,4:2}
        encode(h,'actorMoves'+str(i+1),[bytes(move[prg[0x2d57+4*i+prg[0x2bce+j]]] for j in range(9))])
    encode(h,'lateTiming',[prg[0x2a88:0x2a8e]])
    encode(h,'taoRanges',[prg[0x2484:0x248a]])
    encode(h,'taoStrike',[prg[0x2378:0x2393]])
    encode(h,'taoBody',[prg[0x223d:0x2285]])
    # Tao's $CA and $CB fireballs occupy odd Y coordinates in OAM.
    for t in (0xca,0xcb):
        k=4096+16*t
        image=Image.new('RGB',(8,10),(5,5,5))
        colors=[(5,5,5),(33,85,255),(255,97,139),(255,41,80)]
        for j in range(8):
            for x in range(8):
                i=7-x
                v=((chr_data[k+j]>>i)&1)+2*((chr_data[k+8+j]>>i)&1)
                image.putpixel((x,j+1),colors[v])
        flames.append([(256*j+m.start(),list(m.group())) for j,r in enumerate(quantize(image))
                       for m in re.finditer(rb'[^\x00]+',r[16:20])])
    second=screen(1956,WIN)
    encode(h,'taoName',[r[104:120] for r in second[109:114]])
    encode(h,'chenName',[r[104:120] for r in screen(3731,CHEN)[109:114]])
    encode(h,'chenRanges',[prg[0x248a:0x2490]])
    encode(h,'chenStrike',[prg[0x2393:0x23ae]])
    encode(h,'chenBody',[prg[0x2285:0x22cd]])
    encode(h,'chenMoves',[bytes(prg[0x2d57+8+prg[0x2bce+i]+prg[0x2175+16]]+2 for i in range(9))])
    for f in (3630,3731,3732,3735,3740,3750,3756,*range(3760,3791)):
        (CHEN/f'{f}.gtpixels').write_bytes(b''.join(screen(f,CHEN)))
    for f in (1850,1956,1721):
        (WIN/f'{f}.gtpixels').write_bytes(b''.join(screen(f,WIN)))
    # Background digits $65..$6E and floating point sprites $D2..$D5.
    for n in range(14):
        start=(0x65+n)*16
        rows=sample.sample_cell(chr_data[start:start+8]) if n<10 else sample.popups[n-10]
        for y,row in enumerate(rows):
            atlas[5*n+y][90:94]=row
    # Rev 1.2 and 1.4 are offset differently. $EC29 indexes the level
    # sequence with Y=$10. $EBCE and $ED57 then select a response to Lee.
    moves=[prg[0x2d57+prg[0x2bce+i]+prg[0x2175+16]] for i in range(9)]
    encode(h,'wangMoves',[bytes(moves)])
    # Tao's command table at $EC75 uses 4 for a step and 1/2 for
    # the two close strikes. Resolve these through the original jump table.
    moves=[prg[0x2d57+4+prg[0x2bce+i]+prg[0x2175+16]] for i in range(9)]
    encode(h,'taoMoves',[bytes({4:0,1:8,2:6}[v] for v in moves)])
    encode(h,'wangRanges',[prg[0x247e:0x2484]])
    encode(h,'wangTiming',[prg[0x2a7f:0x2a82]])
    encode(h,'jumpDelta',[prg[0x11d9:0x11f2]])
    encode(h,'rewards',[prg[0x1af1:0x1afa]])
    for name,address,size in [('leeStrike',0xe42c,27),('leeBody',0xe3e4,72),
                              ('wangStrike',0xe35d,27),('wangBody',0xe1f5,72)]:
        encode(h,name,[prg[address-0xc000:address-0xc000+size]])

with zipfile.ZipFile(next((PROJECT/'games').glob('Yie*Japan*1.4*.zip'))) as z:
    sample.load_sources({f:Image.frombytes('RGBA',(256,240),(MATCH/f'{f}.rgba').read_bytes())
                         for f in (25,240)},z.read(z.namelist()[0])[16400:])

# Use the same NES strokes for stage selection, credits and the results
# panel as for the HUD. SYS_VDrawBits reads three columns, MSB first.
columns=bytearray(menu.font)
for bits,c in sample.names.items():
    if c in '0123456789R':
        rows=sample.sample_cell(bits)
        offset=3*(ord(c)-32)
        for x in range(3):
            columns[offset+x]=sum(128>>y for y,row in enumerate(rows) if row[x])
menu.font=bytes(columns)

def screen(frame, source=MATCH, shift=0):
    image = Image.frombytes('RGBA', (256,240), (source/f'{frame}.rgba').read_bytes())
    if shift:
        image.paste(image.copy(),(shift,0))
    rows=quantize(image)
    if shift:return rows
    rows=sample.display(image,rows)
    if source in (WIN,TAO,OUT/'late4',OUT/'open4',WIN/'punch'):
        sample.actor_eyes(image,rows,(source/f'{frame-1}.ram').read_bytes()[512:768])
    if source==MATCH and frame in (25,33):return menu.title(rows)
    return rows

def scored_screen(frame, source):
    rows=screen(frame,source)
    oam=(source/f'{frame-1}.ram').read_bytes()
    for i in range(512,764,4):
        y,tile,_,x,_,tail=oam[i:i+6]
        if y!=147 or tile not in range(210,213) or tail!=213:continue
        a=15+x//2
        for j,(lead,zero) in enumerate(zip(sample.popups[tile-210],sample.popups[3])):
            row=rows[73+j]
            rows[73+j]=row[:a]+lead+zero+zero+row[a+12:]
    return rows

@lru_cache(maxsize=32768)
def pair(top, bottom):
    block=(top[:3],top[3:],bottom[:3],bottom[3:])
    color=max(block,key=lambda c:(block.count(c),sum(c)))
    return sum(round(v/85) << (2*k) for k,v in enumerate(color))

def quantize(image):
    rgb=image.convert('RGB').tobytes()
    width=image.width*3
    rows=[]
    for i in range(0,len(rgb),2*width):
        row=bytes(pair(rgb[x:x+6],rgb[x+width:x+width+6]) for x in range(i,i+width,6))
        rows.append(bytes(16)+row+bytes(16))
    return sample.sprite_detail(image,rows)

def encode(h,name,rows):
    data = b''.join(rows)
    print('static const byte '+name+'[]={'+','.join(map(str,data))+'};',file=h)

# Normal controller input only. Capture the punch, points and the second
# fireball in flight, including the background uncovered by its movement.
parry_dir=WIN/'punch'
parry_inputs=WIN/'punch-inputs.json'
frames=[2079,2080,2081,2082,2084,2085,2086,2090,2100,2106,*range(2118,2153)]
buttons=json.loads((WIN/'inputs.json').read_text())
buttons[1952:]=[64]*(len(buttons)-1952)
buttons[2068]=65
if (not parry_inputs.exists() or json.loads(parry_inputs.read_text())!=buttons or
        not all((parry_dir/f'{f}.rgba').exists() for f in frames)):
    parry_inputs.write_text(json.dumps(buttons,separators=(',',':')))
    subprocess.run(['node',HERE/'reference.mjs','2161',parry_inputs,parry_dir,
                    '--ram-only','--pixels='+','.join(map(str,frames))],check=True)
with (parry_dir/'samples.bin').open('wb') as out:
    for frame in frames:
        out.write(frame.to_bytes(2,'little'))
        out.write(b''.join(scored_screen(frame,parry_dir)[73:96]))

# Compare NES positions directly with independent WebNES frames.
for frame in range(286,302):
    rows=screen(frame)
    (OUT/f'right-{frame}.bin').write_bytes(b''.join(r[20:66] for r in rows[80:96]))

for source in (ACTIONS, LOW, HIGH):
    with (source/'lee.bin').open('wb') as crops:
        for frame in range(238,321):
            image = Image.frombytes('RGBA',(256,240),(source/f'{frame}.rgba').read_bytes())
            crops.write(b''.join(r[16:-16] for r in quantize(image.crop((32,158,104,192)))))

# The right 96 bytes of each video page are invisible. Store three
# 30x20 cells per page group for the vCPU7 rectangular copy instruction.
masks=[]
origins=[]
mirrors=[]
sparks=[]
extra_kicks=[]
flames=[]
punch_flash=[]
chain_flash=[]
atlas=[bytearray(90) for _ in range(120)]
# Chain tiles $2A/$29/$AA. At half resolution the high row is solid,
# the low row alternates. Keep both orientations in offscreen RAM.
for y,row in enumerate((bytes([63])*40,bytes([63,63])+bytes([0,63])*19)):
    atlas[110+y][24:64]=row
    atlas[112+y][24:64]=row if not y else bytes([0,63])*18+bytes([0,0,63,63])
def cell(h,key,index,rows):
    x=30*(index%3)
    y=sum(17 if k<14 else 20 for k in range(index%3,index,3))
    for j,row in enumerate(rows):
        atlas[y+j][x:x+len(row)]=row
    import re
    mirrors.append([(256*j+m.start(),list(m.group())) for j,r in enumerate(rows)
                    for m in re.finditer(rb'[^\x00]+',r[::-1])])
    if index<14:
        origins.append((8+y)*256+160+x)
        import re
        masks.append([(256*j+m.start(),list(m.group())) for j,r in enumerate(rows)
                      for m in re.finditer(rb'[^\x00]+',r)])
    print(f'#define {key} ((const byte *)0x{(8+y)*256+160+x:04x})',file=h)

for source in (HIT,MATCH):
    start=300 if source==HIT else 330
    with (source/'impact.bin').open('wb') as out:
        for frame in range(start,start+45):
            out.write(b''.join(scored_screen(frame,source)[76:96]))
    with (source/'scores.bin').open('wb') as out:
        for frame in range(337,376):
            pic=scored_screen(frame,source)
            for x in (28,64):
                out.write(b''.join(r[x:x+24] for r in pic[23:28]))
            out.write(b''.join(r[83:95] for r in pic[73:78]))

def airborne_masks():
    import re
    for folder,frame,x,y in [(JUMP,242,64,191),(FLY,248,80,173)]:
        image=Image.frombytes('RGBA',(256,240),(folder/f'{frame}.rgba').read_bytes())
        pose=image.crop((x-16,y-27,x+26,y+1))
        for dy in (0,1):
            for dx in (0,1):
                tile=Image.new('RGBA',(44,30),(5,5,5,255))
                tile.paste(pose,(dx,dy))
                rows=quantize(tile)
                mirrors.append([(256*j+m.start(),list(m.group())) for j,r in enumerate(rows)
                                for m in re.finditer(rb'[^\x00]+',r[16:-16][::-1])])
                masks.append([(256*j+m.start(),list(m.group())) for j,r in enumerate(rows)
                              for m in re.finditer(rb'[^\x00]+',r[16:-16])])

for source in (JUMP,FLY):
    with (source/'air.bin').open('wb') as out:
        for f in range(239,340 if source==FLY else 296):
            image=Image.frombytes('RGBA',(256,240),(source/f'{f}.rgba').read_bytes())
            # Compare against a fresh WebNES frame, including the gong and
            # the lattice windows behind the airborne characters.
            out.write(b''.join(sample.display(image,quantize(image))[56:96]))

unique = {}
# Store two 80-pixel strips side by side in the boot framebuffer. The
# first 40 rows are centred backgrounds with at least 40 blank columns
# on either side. Their other half holds packed fighter data.
for f in (25,140,240):
    for y,row in enumerate(screen(f)):
        if f==25 and y>=110:continue
        if f==240 and 76<=y<96:
            row=row[:20]+bytes(120)+row[140:]
        if not any(row[:40]+row[120:]) and row not in unique and len(unique)<40:
            unique[row]=len(unique)
narrow=len(unique)
assert narrow>=39
with (OUT/'screens.h').open('w') as h:
    tables(h)
    encode(h,'menuFont',[menu.font])
    encode(h,'amp',[bytes(sum(128>>j for j,b in enumerate((12,18,12,21,18,13))
                                 if b&(16>>i)) for i in range(5))])
    for source,f in [(MATCH,335),(HIT,310)]:
        (source/'bar.bin').write_bytes(b''.join(r[36:124] for r in screen(f,source)[105:107]))
    (OUT/'blink.gtpixels').write_bytes(b''.join(screen(33)))
    for name,frame in [('title',25),('intro',140),('arena',240)]:
        rows = screen(frame)
        (OUT/f'{name}.gtpixels').write_bytes(b''.join(rows))
        if name=='title':rows[110:]=[bytes(160)]*10
        if name=='arena':
            poses = [(MATCH,240,48),(MATCH,289,50),(ACTIONS,311,48),
                     (ACTIONS,242,48),(ACTIONS,277,48),(LOW,242,48),(LOW,272,48)]
            ids = []
            for source, f, center in poses:
                for shift in (0,1):
                    key = 'pose'+str(len(ids))
                    ids.append(key)
                    pic = screen(f,source,shift)
                    cell(h,key,len(ids)-1,[r[center-8:center+18] for r in pic[79:96]])
            print('static const byte *poses[]={'+','.join(ids)+'};',file=h)
            for key,f,x in [('wang',240,152),('advance',261,144),('guard',309,136),('staff',323,136)]:
                start=4+x//2
                cell(h,key,len(ids),[r[start:start+30] for r in screen(f,SOLO)[76:96]])
                ids.append(key)
            for y in range(76,96):
                rows[y]=rows[y][:20]+bytes(120)+rows[y][140:]
        for row in rows:
            if row not in unique:
                unique[row]=len(unique)+40-narrow
        encode(h,name,[bytes(unique[r] for r in rows)])
        if name=='arena':
            assert all(not any(r[20:140]) for r in rows[73:78])
            # Map repeated static rows to one physical page. The 20
            # contiguous freed pages form a scratch surface during combat.
            pages=list(range(8,128))
            pool=iter(i for i in (*range(56),116) if not 28<=i<48 and
                      i not in range(17,28) and rows[i] in rows[:i])
            seen={}
            for i in (*range(17),*range(48,56),*range(28,48)):
                if rows[i] not in seen:
                    seen[rows[i]]=8+(next(pool) if 28<=i<48 else i)
                pages[i]=seen[rows[i]]
            assert not set(pages).intersection(range(36,56))
            assert rows[116]==rows[0]
            encode(h,'arenaPages',[bytes(pages[:56])])
            if not opts.reference:
                # Two black footer pages hold Chen's previous swing while
                # the renderer replaces the links and the fist underneath.
                assert rows[117]==rows[118]==rows[0]
                pages[116:119]=[8]*3
                for tag,table in [('blankMap',[127]*120),('plainMap',range(8,128)),('arenaMap',pages)]:
                    encode(h,tag,[bytes(v for p in table for v in (p,0))])
            # The mirrored staff poses are extracted individually below.
            mirrors[17]=[]
airborne_masks()
import re
# Alternate staff strikes. Extracted from the ROM with the pose index
# fixed for eight frames, never used as a reference for game timing.
for state in (3,4,5,6):
    frame=244+state*8
    ram=(WANG/f'{frame}.ram').read_bytes()
    assert ram[0xce]==state and ram[0xcb]==152
    pic=screen(frame,WANG)
    rows=[r[78:110] for r in pic[76:96]]
    for seq,flip in [(masks,False),(mirrors,True)]:
        seq.append([(256*j+m.start(),list(m.group())) for j,r in enumerate(rows)
                    for m in re.finditer(rb'[^\x00]+',r[::-1] if flip else r)])
print(len(unique),'unique rows')
assert max(unique.values())<112
# Capture both fighters independently, without forcing a pose or hiding Lee.
for k in (4,5):
    dest=OUT/f'open{k}'
    if not (dest/'240.rgba').exists():
        subprocess.run(['node',HERE/'reference.mjs','242',OUT/'idle.json',dest,
                        '--ram-only',f'--stage={k}','--pixels=240'],check=True)
    (dest/'240.gtpixels').write_bytes(b''.join(screen(240,dest)))

# Store two palette indices per byte. Expand both orientations once per
# stage in bank 3. The original anchor (NES X=152) maps to column 12.
palette=bytes((0,3,5,6,8,19,26,27,39,47,54,63))
blocks={k:[bytearray(80) for _ in range(18)] for k in range(2,6)}
spec=[]
for k in range(2,6):
    col=0
    for i in range(9):
        if k==3 and i==8:
            spec.append(bytes(4))
            continue
        if k==2:pic=screen(1966+8*i,TAO)
        elif k==3:pic=screen(3742+8*i,CHAIN)
        else:pic=screen(244+i*8,OUT/f'late{k}')
        x=76 if (k,i)==(5,8) else 80
        rows=[r[x:x+30] for r in pic[76:96]]
        if k==5:
            # Mu has a one-pixel black seam at the arm and a white belt.
            # Preserve thin enclosed ink and make the skin edge distinct
            # where the original meets the white trousers.
            src=Image.frombytes('RGBA',(256,240),(OUT/f'late5/{244+i*8}.rgba').read_bytes())
            px=src.convert('RGB').load()
            rows=list(map(bytearray,rows))
            for y,row in enumerate(rows):
                for u,v in enumerate(row):
                    if v not in (27,47):continue
                    a,b=2*(x+u-16),152+2*y
                    if any(px[m,n]==sample.BLACK and
                           (px[m-1,n] in sample.SKIN and px[m+1,n] in sample.SKIN or
                            px[m,n-1] in sample.SKIN and px[m,n+1] in sample.SKIN)
                           for m in (a,a+1) for n in (b,b+1)):
                        row[u]=5
                    elif y<19 and rows[y+1][u]==63:row[u]=27
        if k==3:
            # The spinning chain is a separate background pattern.
            rows[2:4]=[r.replace(b'\x3f',b'\0') for r in rows[2:4]]
            if i!=7:
                left=0 if i==6 else 4
                rows=[bytes(left)+r[left:left+20]+bytes(10-left) for r in rows]
        assert not any(b''.join(rows[:2]))
        top=next(j for j,r in enumerate(rows) if any(r))
        cols=[j for r in rows for j,v in enumerate(r) if v]
        left=min(cols)
        width=(max(cols)-left+2)//2
        assert left+2*width<=30
        # Mu's flying attack shares the unused end of Lang's block.
        spill=(k,i)==(5,8)
        if spill: col=64
        assert col+width<=(64 if k==4 else 80),(k,i,col,width)
        block=blocks[4 if spill else k]
        for j,r in enumerate(rows[top:]):
            for p in range(width):
                a,b=r[left+2*p:left+2*p+2]
                block[j][col+p]=palette.index(a)+16*palette.index(b)
        spec.append(bytes((left,top,80 if spill else col,width)))
        col+=width
        (OUT/f'actor-{k}-{i}.raw').write_bytes(b''.join(rows))
with (OUT/'screens.h').open('a') as h:
    encode(h,'actorPalette',[palette])
    encode(h,'actorSpec',spec)
    for k in (4,5):
        encode(h,'actorName'+str(k),[r[104:120] for r in screen(244,OUT/f'late{k}')[109:114]])
extra=[a+b for a,b in zip(blocks[2],blocks[4])]+[bytes(160)]*2
chen_rows=blocks[3]+blocks[5]
# Preserve the effect IDs used by game.c. Tao's high strike is a cell now.
sparks.extend(([],[]))
assert len(sparks)==15 and len(flames)==2
sparks.extend(flames)
sparks.append(punch_flash)
for i in (0,2):
    sparks.append([(d,[8 if v==0x34 else v for v in row]) for d,row in sparks[i]])
sparks.append(chain_flash)
assert len(sparks)==21 and len(extra_kicks)==2
sparks.extend(extra_kicks)
rows=[r[61:81] for r in screen(1413,TAO)[84:96]]
sparks.append([(256*j+m.start(),list(m.group())) for j,r in enumerate(rows)
               for m in re.finditer(rb'[^\x00]+',r)])
# OAM $D0/$D1 use palette entry 3 (white) at odd Y. Keep single
# points at reduced intensity so the two spokes remain distinguishable.
with zipfile.ZipFile(next((PROJECT/'games').glob('Yie*Japan*1.4*.zip'))) as z:
    chr_data=z.read(z.namelist()[0])[16400:]
for tile in (0xd0,0xd1):
    k=4096+tile*16
    bits=bytes([0])+chr_data[k:k+8]+bytes([0])
    rows=[bytes((0,42,63,63,63)[sum(((v>>x)&3).bit_count() for v in bits[y:y+2])]
                for x in (6,4,2,0)) for y in range(0,10,2)]
    sparks.append([(256*j+m.start(),list(m.group())) for j,r in enumerate(rows)
                   for m in re.finditer(rb'[^\x00]+',r)])
# $FD47 contains two hardware sprites per object. Decode colour, offset
# and flip bits before reducing. The upper and lower fans share their art.
if not opts.reference:
    with zipfile.ZipFile(next((PROJECT/'games').glob('Yie*Japan*1.4*.zip'))) as z:
        prg=z.read(z.namelist()[0])[16:16400]
    with (OUT/'screens.h').open('a') as h:
        encode(h,'throws',[prg[0x3d07:0x3d07+41]])
        encode(h,'tempo',[prg[0x2892:0x28a6]])
        # Keep the coverage of fine brickwork and highlights during the
        # $F855 colour rotation. The roof and gong have separate palettes.
        tints=[]
        for dark,shade,solid,light,edge,shine in [
                (20,40,60,41,61,62), (4,5,9,25,26,46), (21,21,42,42,42,63)]:
            palette=bytearray(range(64))
            for old,new in zip((1,2,3,22,23,43),(dark,shade,solid,light,edge,shine)):
                palette[old]=new
            tints.append(palette)
        encode(h,'wallTints',tints)
    for i in range(8):
        y,t,a,_,dy,u,b,dx=prg[0x3d47+8*i:0x3d4f+8*i]
        rows=[bytearray(12) for j in range(14)]
        for tile,attr,left,top in [(t,a,0,y+1),(u,b,dx-256 if dx>=128 else dx,y+1+(dy-256 if dy>=128 else dy))]:
            k=4096+16*tile
            for j in range(8):
                for col in range(8):
                    v=k+(7-j if attr&128 else j)
                    bit=col if attr&64 else 7-col
                    ink=((chr_data[v]>>bit)&1)+2*((chr_data[v+8]>>bit)&1)
                    if ink:
                        rows[(top+j-(160 if i<4 else 176))//2][(left+col+8)//2 if i<4 else (left+col)//2]=(0,39,9,63)[ink]
        sparks.append([(256*j+m.start(),list(m.group())) for j,r in enumerate(rows)
                       for m in re.finditer(rb'[^\x00]+',r)])
    digits=[a+b+b for a,b in zip(sample.popups[2],sample.popups[3])]
    sparks.append([(256*j+m.start(),list(m.group())) for j,r in enumerate(digits)
                   for m in re.finditer(rb'[^\x00]+',r)])

# Pack the literal span streams into bank 3 around the expanded fighters
# ($8000..$bbff) and the IRQ mirror ($c800..$dfff). The loader only
# writes normal RAM. Transpose 32-byte strips into the 96 hidden columns
# and unpack the hot walking cells there once the bank is populated.
def stage_masks():
    inline={0,1,9,14,16,18,20,56,58,59,60,71,72}
    if mode==1:
        inline.update((80,81))  # Lang's rotating shuriken
        # Keep a whole page for the stack. Store occasional hit sparks
        # in the bank space freed by the four superseded popup digits.
        inline.difference_update((56,58,59))
    inline.add(len(masks)+len(mirrors)+34)  # monochrome 300 popup
    streams=masks+mirrors+sparks
    for i in (14,15,16):
        streams.append([(d//256*256+30-d%256-len(r),r[::-1]) for d,r in mirrors[i]])
    digit_rows=50 if mode==1 else 70
    streams.append([(j*256,list(r[90:94])) for j,r in enumerate(atlas[:digit_rows])])
    streams.append([(j*256,list(r[24:64])) for j,r in enumerate(atlas[110:114])])
    if mode==1:
        # One contiguous cell per score. Only the flight score needs a
        # transparent mask. Pack the three 12x5 cells side by side.
        streams.append([(y*256,list(b''.join(sample.popups[n][y]+sample.popups[3][y]*2
                                               for n in range(3)))) for y in range(5)])
    data=bytearray(44*256)
    head=len(streams)*2
    # Keep both walking poses inline. Fit a reflected jump before the
    # IRQ mirror and place the longer kick after the other spans.
    order=[i for i in range(len(streams)) if i not in (8,45)]
    order.insert(order.index(25),45)
    for i in order+[8]:
        if i in inline:continue
        spans=streams[i]
        packed=bytes(v for d,row in spans for v in [d&255,d>>8,len(row),*row])+b'\xff'
        if head<3072<head+len(packed):head=3072
        assert head+len(packed)<=len(data),(i,head,len(packed))
        addr=head+(0xbc00 if head<3072 else 0xd400)
        data[2*i:2*i+2]=addr.to_bytes(2,'little')
        data[head:head+len(packed)]=packed
        head+=len(packed)
    print('Bank 3 mask bytes',head)
    strips=[bytearray(96) for _ in range(120)]
    copies=[]
    first=last=0
    for col,n in enumerate((3,3,2)):
        top=0
        for height in [32]*n+[12]*((120-32*n)//12):
            base=12 if height==32 else 0
            x=32*(last if base else first)
            if base:last+=1
            else:first+=1
            for j in range(height):
                offset=(base+j)*256+x
                strips[top+j][32*col:32*col+32]=data[offset:offset+32]
            copies.append(((0xe000 if base else 0xbc00)+x,0x08a0+256*top+32*col,256*height+32))
            top+=height
    assert first==last==8
    return strips,copies,sorted(inline)
if opts.reference:
    packed_atlas=atlas
    copies=inline=[]
else:
    import choreography
    packed_atlas,copies,inline=stage_masks()
    with (OUT/'screens.h').open('a') as h:
        encode(h,'groups',[bytes(5*g for g in choreography.GROUPS)])
        print('#define AUX_MASK',len(masks)+len(mirrors)+len(sparks),file=h)
        print('static const unsigned uploads[][3]={'+','.join('{%d,%d,%d}'%s for s in copies)+'};',file=h)
if not opts.reference:
    # The flight renderer excludes a transparent row and two columns
    # when saving the background. Check all orientations and subpixels.
    for spans in masks[14:22]+mirrors[18:26]:
        assert all(1<=t>>8<15 and 1<=t%256 and t%256+len(row)<=21 for t,row in spans)
    # A jump tick publishes both the old and new rectangles. The chain
    # can stay at $5600 only when both end above it (odd ticks 21..35).
    y=191
    for tick,dy in enumerate(prg[0x11d9:0x11f2]):
        y=(y+dy)&255
        if 19<=2*tick+3<=35:
            assert 9+((y-27)>>1)+14<=0x56
    lee_masks=masks[:22]+mirrors[:14]+mirrors[18:26]+[sparks[i] for i in (10,11,21,22)]
    (OUT/'attack-masks.json').write_text(json.dumps(lee_masks))
    # The bonus renderer trims only empty borders from the eight ROM
    # masks. Fail the build if a later art change needs larger cells.
    rotations=sparks[26:34]
    for i,spans in enumerate(rotations):
        y,h,w=(2,11,12) if i<4 else (1,7,7)
        assert spans and all(y<=n//256<y+h and n%256+len(row)<=w for n,row in spans)
    (OUT/'throw-masks.json').write_text(json.dumps(rotations))
    # Prove the range used by fan_step's broad phase for both facings.
    body=prg[0x23e4:0x242c]
    for x,w in zip(body[::2],body[1::2]):
        if x!=128:
            dx=x if x<128 else x-256
            assert -22<=dx<=dx+w<=22

(OUT/'game.c').write_text(f'#define VIDEO_MODE {mode}\n#define REFERENCE {int(opts.reference)}\n'+(HERE/'game.c').read_text())
(OUT/'audio.s').write_text(f'REFERENCE={opts.reference};VIDEO_MODE={mode}\n'+(HERE/'audio.s').read_text())
(OUT/'draw.s').write_text(f'REFERENCE={opts.reference};VIDEO_MODE={mode}\nORIGINS={origins!r}\nMASKS={masks!r}\nMIRRORS={mirrors!r}\nSPARKS={sparks!r}\nINLINE={inline!r}\n'+(HERE/'draw.s').read_text())
# GLCC 2.6 lacks segment pragmas. Keep the overlay only for those builds.
mirrored = ('pulse0','pulse1','pulseGain','song13','song14','song15','song16','effects',
            'fx1','fx2','fx3','fx4','fx5','fx7','fx9','fx10','fx11','fx12','song20','song21','fx22')
overlay = None
if legacy:
    overlay = 'game.ovl'
    shared_map = (ROOT/'games/block-shooter/game.ovl').read_text()
    (OUT/overlay).write_text(shared_map + '\ninitsp = 0xfffc\n')
    (OUT/'memory.h').write_text('/* GLCC 2.6 uses game.ovl. */\n')
else:
    # Keep the 64K map's startup and common RAM. Exclude the video pages,
    # machine check stub and stack. GLCC 2.7 needs page-sized segments
    # before the IRQ mirror to respect PLACE bounds on long functions.
    with (OUT/'memory.h').open('w') as h:
        print('#pragma glcc initsp(0xfffc)',file=h)
        def segment(start,end,uses='CDH'):
            print(f'#pragma glcc segment({start:#06x},{end:#06x},"{uses}")',file=h)
        segment(0x0500,0x0600)
        segment(0x0600,0x0700)
        segment(0x0700,0x8030,'')
        segment(0x8030,0x8100)
        segment(0x8100,0x8200)
        segment(0x8200,0x8240,'')
        segment(0x8240,0x8300)
        for page in range(0x8300,0xc800,0x100):
            segment(page,page+0x100)
        segment(0xc800,0xff00)
        segment(0xff00,0x10000,'')
compile_gt1 = runpy.run_path(str(ROOT/'scripts/build.py'))['compile_gt1']
staging=OUT/'assembled'
staging.mkdir(exist_ok=True)
compile_gt1.__globals__['BUILD'] = staging
compile_gt1(cc,OUT,'kungfu',overlay,['game.c','draw.s','audio.s'],pragma_layout=not legacy)

target=staging/'kungfu.gt1'
gt=target.read_bytes()
payload=b''.join(bytes([8+y,160,len(row)])+row for y,row in enumerate(packed_atlas))
assert len(unique)<120
# The loader copies the 160 visible bytes on each page into expansion RAM.
# Keep the last row blank while the GT1 is streaming over the loader.
blank=bytes([127,0,160])+bytes(160)+bytes([1,0,240])+bytes([127,0])*120
tao=[r[x:x+80] for x in (0,80) for r in extra]
chen=[r[x:x+40] for base in (0,18) for x in (0,40) for r in chen_rows[base:base+18]]
rows=[bytes(160)]*112
for row,i in unique.items():rows[i]=row
if opts.reference:
    strips=[r[40:120]+tao[i] for i,r in enumerate(rows[:40])]
else:
    # The narrow rows use seven colours. Pair two indices per byte
    # to carry a 40-byte recording alongside each row during boot.
    palette=bytes(sorted(set(b''.join(r[40:120] for r in rows[:40]))))
    assert len(palette)<=16
    strips=[]
    for i,pad in enumerate(choreography.recordings()):
        pixels=[palette.index(c) for c in rows[i][40:120]]
        packed=bytes(a+16*b for a,b in zip(pixels[::2],pixels[1::2]))
        strips.append(packed+pad+tao[i])
strips.extend(r[16:144]+actor[:30] for r,actor in zip(rows[40:],chen))
# 72 short tails, transposed in six rows of twelve 10-pixel strips.
strips.extend(b''.join(actor[30:] for actor in chen[i::6]) for i in range(6))
if not opts.reference: strips[112]+=palette
bank=b''.join(bytes([8+i,0,len(r)])+r for i,r in enumerate(strips))
target.write_bytes(gt[:-3]+blank+bank+payload+gt[-3:])
print('With atlas:',target.stat().st_size)

sidecar=target.with_suffix('.gt1.map.json')
layout=json.loads(sidecar.read_text())
if not legacy:
    required = {"Segment(0x700,0x8030,'')", "Segment(0x8200,0x8240,'')",
                "Segment(0xff00,0x10000,'')", "Segment(0xc800,0xff00,'CDH')",
                "InitSP(0xfffc)"}
    missing = required.difference(layout['segments'])
    if missing:
        raise SystemExit(f'GLCC --segments did not confirm the memory layout: {sorted(missing)}')
# Check the emitted startup stub before replacing any working binary.
# The map64k entry starts with LDWI $fffc followed by STW SP ($1c).
entry = int.from_bytes(gt[-2:], 'big')
pos = 0
while pos < len(gt)-3:
    start = int.from_bytes(gt[pos:pos+2], 'big')
    size = gt[pos+2] or 256
    pos += 3
    if start <= entry < start+size:
        ip = pos+entry-start
        if gt[ip:ip+5] != bytes.fromhex('11 fc ff 2b 1c'):
            raise SystemExit('Unexpected GLCC startup code. Expected LDWI $fffc and STW SP.')
        break
    pos += size
else:
    raise SystemExit('Missing GT1 entry point')
if any(f['end']>0xff00 for f in layout['fragments']):
    raise SystemExit('GLCC placed a fragment inside the reserved stack page $ff00-$ffff')
if not opts.reference:
    # init_masks shadows the IRQ's banked code and data in bank 3.
    missing = set(mirrored)
    for frag in layout['fragments']:
        if frag['name'] in mirrored:
            if not 0xc800 <= frag['start'] < frag['end'] <= 0xe000:
                raise SystemExit(f'Audio fragment outside bank 3 mirror: {frag}')
            missing.discard(frag['name'])
    if missing:
        raise SystemExit(f'Missing audio fragments: {sorted(missing)}')
layout['sha256']=hashlib.sha256(target.read_bytes()).hexdigest()
sidecar.write_text(json.dumps(layout,indent=2)+'\n')
name='kungfu-ref.gt1' if opts.reference else f'kungfu-m{mode}.gt1'
sidecar.replace(OUT.parent/(name+'.map.json'))
# Do not restart a running browser game just because the tests rebuilt it.
live=OUT.parent/name
if not live.exists() or live.read_bytes()!=target.read_bytes():
    target.replace(live)
if mode==2 and not opts.reference and not opts.trial:
    # Publish a complete pair for the browser's watch endpoint.
    for ext in ('.map.json',''):
        src=OUT.parent/(name+ext)
        dest=OUT.parent/('kungfu.gt1'+ext)
        if not dest.exists() or src.read_bytes()!=dest.read_bytes():
            tmp=staging/dest.name
            shutil.copyfile(src,tmp)
            tmp.replace(dest)
print('Final GT1 SHA-256:',layout['sha256'])
