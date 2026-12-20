"""Build the local MSX-derived artwork and a native dev7 GT1."""
from array import array
import argparse
from hashlib import sha1, sha256
import json
import os
from pathlib import Path
import runpy
import shutil
import subprocess

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
MAIN = ROOT.parents[2] if ROOT.parent.name == "worktrees" else ROOT
OUT = ROOT / "build/volleyball"
REF = OUT / "webmsx"
WORK = OUT / "compile"
WORK.mkdir(parents=True, exist_ok=True)

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("--rom", type=Path, default=MAIN / "games/Attack Four Volleyball (Japan).rom")
parser.add_argument("--webmsx", default=os.environ.get("WEBMSX_ROOT"))
args = parser.parse_args()
cart = args.rom.read_bytes()
if sha1(cart).hexdigest() != "c5f1897c416f62cd58cd6257282e3428155cd698":
    raise SystemExit("Expected the 32 KiB Japanese Attack Four Volleyball cartridge")
snapshots = {
    "court": "657ba232d1bbdc9e3f653ccaa8c1ab48f0b81600c3cbdc1defd881d7a10c8d4f",
    "title": "08e799a023739da7e55b3b5c51e2b09d7fe2ed9e4742b8a9e1cdbcc9e63493ee",
}
inputs = ["mono.f32", "demo.vram", "trace.json", "title.vram", "court.vram"]
if not all((REF / path).exists() for path in inputs):
    if not args.webmsx:
        raise SystemExit("Set WEBMSX_ROOT for the first build (see README.md)")
    subprocess.run(["node", HERE / "reference.mjs", args.webmsx, args.rom], check=True)
court, title = [bytearray((REF / (name + ".vram")).read_bytes()) for name in snapshots]
for data, digest in zip((court, title), snapshots.values()):
    if sha256(data).hexdigest() != digest:
        raise SystemExit("Stale WebMSX snapshot. Run reference.mjs again.")

# Screen 2, register 7 = 02. Colour zero takes the backdrop colour.
GREEN = 24
RGB = [GREEN, 0, GREEN, 29, 52, 54, 3, 61, 7, 27, 11, 31, 8, 39, 42, 63]
SAMPLE = (0, 2, 4, 5, 7)


def pixel(mem, tile, x, y):
    p = tile * 8 + y
    pair = mem[p + 8192]
    return RGB[pair >> 4 if mem[p] & (128 >> x) else pair & 15]


def screen(mem):
    rows = [bytearray(160) for _ in range(120)]
    for cell, name in enumerate(mem[6144:6912]):
        tile = (cell & 768) + name
        for j, y in enumerate(SAMPLE):
            for i, x in enumerate(SAMPLE):
                rows[cell // 32 * 5 + j][cell % 32 * 5 + i] = pixel(mem, tile, x, y)
    return rows


# Undo the eight six-tile writes at frame 1550. Across rows 12..17 the
# lines of the empty court are addressed by the low byte of the cell.
for x, y in [(13,13), (11,10), (7,12), (9,15), (17,12), (29,10), (24,12), (20,15)]:
    pos = y * 32 + x
    for i, offset in enumerate((0,1,32,33,64,65)):
        n = pos + offset
        assert court[6144+n] == court[6144+pos]+i
    for offset in (0,1,32,33,64,65):
        n = pos + offset
        row = n // 32
        court[6144+n] = n & 255 if row >= 12 else 0x73 if row == 11 and n % 32 < 28 else 255
court[6144+246:6144+253] = bytes([255])*7  # SERVICE
field = screen(court)
intro = screen(title)
for y in range(95, 120):
    if 100 <= y < 115:
        field[y][:44] = field[y][116:] = bytes([GREEN])*44
    else:
        field[y][:] = bytes([GREEN])*160
# Keep thin lines that fall between adjacent samples, especially the pole.
for sy in range(48, 152):
    for sx in range(256):
        cell = sy//8*32 + sx//8
        tile = (cell & 768) + court[6144+cell]
        color = pixel(court, tile, sx%8, sy%8)
        if color != GREEN and field[sy*5//8][sx*5//8] == GREEN:
            field[sy*5//8][sx*5//8] = color

# Each pair contains the original two poses. Numbering groups left/right
# jump, dig, walk and cheer together. Store transparent spans as vCPU code.
shapes = []
for start in (0,6,20,26,32,38,52,58,64,70,84,90,96,102,116,122):
    rows = [[pixel(court, 256 + start + j//5*2 + i//5, SAMPLE[i%5], SAMPLE[j%5])
             for i in range(10)] for j in range(15)]
    shapes.append(rows)
assert court[0x3800:0x3820] == cart[0x36b0:0x36d0]
# Stable ball mask from the two priority planes, independent of subpixel phase.
bits = cart[0x36b0:0x36d0]
shapes.append([[42 if bits[8+y] & (128 >> x) else 63 if bits[16+y] & (128 >> x)
                else GREEN for x in (1,2,4,5,6)] for y in (1,2,3,4,6)])
shapes.append([[0 if bits[24+y] & (128 >> x) else GREEN for x in (1,2,4,5,6)]
               for y in (0,2,3)])
shapes.append([[11,11,11,11,11], [GREEN,11,11,11,GREEN], [GREEN,GREEN,11,GREEN,GREEN]])
shapes.append([[31,31,GREEN,31,31], [31,GREEN,GREEN,GREEN,31], [31,31,GREEN,31,31]])
# The upper slots are rewritten during dives and spikes. Sample settled
# patterns for each side. Keep the cheer frames from the initial VRAM.
demo = (REF / "demo.vram").read_bytes()
trace = json.loads((REF / "trace.json").read_text())["trace"]
assert len(demo) == 850*16384 and len(trace) == 850
starts = [0,6,20,26,32,38,52,58,64,70,84,90,96,102,116,122]
variants = {}
def tiles(mem, name):
    return [[pixel(mem, 256 + name + j//5*2 + i//5, SAMPLE[i%5], SAMPLE[j%5])
             for i in range(10)] for j in range(15)]

for f, name in [(1700,102),(1721,96),(1844,102),(1862,96),
                (2171,116),(2179,122),(2234,122),(2240,116)]:
    mem = demo[(f-1550)*16384:(f-1549)*16384]
    pose = tiles(mem, name)
    if pose not in shapes:
        shapes.append(pose)
    variants[f,name] = shapes.index(pose)

# Preserve facial contrast and the team colours on every sampled pose.
# Shade only existing pixels so no additional outline obscures the court.
for i, rows in enumerate(shapes):
    if 16 <= i < 20:
        continue
    for y, row in enumerate(rows):
        for x, c in enumerate(row):
            if c == GREEN:
                continue
            above = y == 0 or rows[y-1][x] == GREEN
            if c == 11 and above:
                row[x] = 31
            elif c == 0 and above and y < 10:
                row[x] = 16
            elif c == 3 and (x == 0 or row[x-1] == GREEN):
                row[x] = 7
            elif c == 63 and y > 5 and (x == 9 or row[x+1] == GREEN):
                row[x] = 58
            elif c == 27 and y >= 12 and y < 14 and (x == 9 or row[x+1] == GREEN):
                row[x] = 23
    # Replace single-pixel holes left by sampling a narrow cheek.
    for y in range(4,9):
        for x in range(1,9):
            if rows[y][x] == GREEN and rows[y][x-1] == rows[y][x+1] == 27:
                rows[y][x] = 0

for y in range(20):
    for x in range(160):
        if field[y][x] == GREEN:
            field[y][x] = 16 if y%10 < 7 else 0
        elif field[y][x] == 0 and y%10 == 0:
            field[y][x] = 21
for y in range(100,115):
    for x in range(45,115):
        if field[y][x] == 0 and field[y-1][x] == GREEN:
            field[y][x] = 16
for x in (5,119):
    for y in range(98,116):
        field[y][x:x+36] = bytes([16 if y in (98,115) else 0])*36
    field[99][x:x+36] = bytes([7 if x==5 else 61])*36
# Keep the original SAT priority, with a contrasting lower rim.
shapes[16][-1] = [GREEN,42,42,42,GREEN]
shapes[16][0] = [GREEN,63,63,63,GREEN]
shapes[17] = [[GREEN,8,8,8,GREEN],[8,0,0,0,8],[GREEN,8,8,8,GREEN]]
# Retouch at the target grid. Each profile has its own eye position, since
# a one-sample shift can otherwise turn a cheek into part of the ponytail.
eyes = [(6,5),(6,7),(3,7),(3,5),(4,6),(4,6),(5,6),(5,6),
        (5,6),(5,5),(4,5),(3,6),None,None,None,None,
        None,None,None,None,(5,4),(5,5),(5,6),(5,6),(4,4),(3,4),(4,6),(4,6)]
assert len(shapes) == len(eyes)
for i,eye in enumerate(eyes):
    if eye:
        x,y = eye
        shapes[i][y][x] = 0
    elif 12 <= i <= 15:
        # Keep a skin-coloured gap around the eyes and under the smile.
        # The hair and hands move at the edges, leaving the face stable.
        hair,shine = (11,31) if i < 14 else (0,16)
        ink = {'.':GREEN,'h':hair,'H':shine,'s':27,'p':23,'e':0,'m':3}
        up = i & 1
        head = [
            '...HHHH...',
            'p.HhhhhH.p' if up else '..HhhhhH..',
            's.hhsshh.s' if up else '..hhsshh..',
            'shsssssshs' if up else '.hssssssh.',
            'shsesseshs',
            'shpsmmsphs',
            'shhsssshhs' if up else 'hhhsssshhh',
        ]
        for y,row in enumerate(head):
            shapes[i][y] = [ink[c] for c in row]
    if not 16<=i<20:
        # Leave negative space between the feet when the MSX one-pixel
        # separation disappeared. Preserve the two-colour team shoes.
        for y in (12,13,14):
            row=shapes[i][y]
            body=[x for x,c in enumerate(row) if c!=GREEN]
            if len(body)>=4 and max(body)-min(body)+1==len(body):
                row[(max(body)+min(body))//2] = GREEN
        if i in (8,9,10,11):
            shapes[i][8][4 if i<10 else 5] = 31 if i<10 else 61
# Curve the grey seam around the white leading face.
shapes[16][1][3] = shapes[16][2][2] = shapes[16][3][1] = 42
shapes[18][0] = [7,31,63,31,7]
shapes[19][1] = [63,GREEN,GREEN,GREEN,63]

# Both tapes follow the same slope. The mesh has a constant projected
# height, with court markings visible through the open cells.
for y in range(30,95):
    field[y][74:87] = bytes([63 if y in (59,90) else GREEN])*13
    if 59 < y < 90:
        field[y][84-(y-59)*8//31] = 63

for x in range(77,84):
    top = 33 + 3*(84-x)
    for j in range(19):
        if j < 3:
            field[top+j][x] = 63
        elif j >= 16:
            field[top+j][x] = 16
        elif x%2 == 0 or j%4 == 0:
            field[top+j][x] = 20

# Uprights, red tips and shaded pads. The near post meets the mesh
# at the front of the court, just above the rear boundary in projection.
for x,top,base in ((84,33,59),(76,57,90)):
    for y in range(top-3,base+1):
        field[y][x] = 7 if y < top else 63 if y < top+3 else 16
    for y in range(base-6,base+2):
        field[y][x-1:x+1] = bytes([42 if y>base-6 else 7,16])
# Give the stands a double tier and alternate team scarves. Keep the
# referee's tile and the original foreground spectators' silhouettes.
for y in range(20):
    for x in range(160):
        if 80<=x<90 and y>=10:
            continue
        c=field[y][x]
        sector=(x//5+3*(y//10))%7
        if c in (3,11,52,61) and 4<=y%10<=7:
            field[y][x]=(7,52,11,53,39,61,3)[sector]
        if y%10==9:
            field[y][x]=21
        if y%10==1 and x%5==2:
            field[y][x]=16
# The text on the advertising boards needs a fresh pixel grid.
glyphs = dict(zip("ABCDEFGHIJKLMNOPQRSTUVWXYZ",[
    "25755","65656","34443","65556","74647","74644","34553","55755","72227",
    "11152","55655","44447","57755","57555","25552","65644","25573","65655",
    "34216","72222","55557","55552","55775","55255","55222","71247"]))
def lettering(bg, x, y, msg, fg, scale=1):
    for ch in msg:
        if ch!=' ':
            for j,n in enumerate(glyphs[ch]):
                for i in range(3):
                    if int(n)&(4>>i):
                        for b in range(scale):
                            p=x+i*scale
                            bg[y+scale*j+b][p:p+scale]=bytes([fg])*scale
        x+=4*scale

for y in range(20,25):
    for x in range(160):
        if not 80<=x<90:
            field[y][x] = 39 if x<50 else 61 if x>=110 else 11
for x in (19,129):
    lettering(field,x,20,"PAX",16)
# Match the Kung Fu header shape, and keep Attack Four's green field,
# white title and black credit type. All source pixels are cartridge-local.
# Native 64x9 grid of the white Gigatron wordmark, without the
# small tagline. https://gigatronttl.eu/uploads/2018/02/cropped-logo2.png
wordmark=(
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
for y in range(25):
    intro[y][:]=bytes([GREEN])*160
for y,line in enumerate(wordmark,1):
    assert len(line)==64
    intro[y][48:112]=bytes(63 if c=="#" else GREEN for c in line)

# The original 16-line title includes the VolleyBall wordmark.
# Keep the V and lowercase strokes. Draw the remaining letters on the same grid.
source=[]
for y in range(16,32):
    source.append([pixel(title,title[6144+y//8*32+x//8],x%8,y%8)
                   for x in range(64,192)])
title_y=(0,2,4,5,7,8,9,11,13,15)
def cut(left,width,columns):
    return ["".join("#" if source[y][left+(i*width+width//2)//columns]==63
                    else "." for i in range(columns)) for y in title_y]

headline={
    "A":["...###...","...###...","..##.##..","..##.##..",".##...##.",".##...##.",".#######.","##.....##","##.....##","###...###"],
    "t":[".....","..#..",".##..","#####",".##..",".##..",".##..",".##..",".##.#","..##."],
    "a":cut(98,13,7),
    "c":[".......",".......",".......","..####.",".##..##","##.....","##.....","##.....",".##..##","..####."],
    "k":["###....",".##....",".##....",".##.###",".##.##.",".####..",".####..",".##.##.",".##..##","###..##"],
    "4":[".....##..","....###..","...####..","..##.##..",".##..##..","##...##..","#########","#########",".....##..","....####."],
    "o":[".......",".......",".......","..####.",".######","##...##","##...##","##...##",".#####.","..###.."],
    "V":cut(0,16,9),
    "l":cut(33,7,4),
    "e":cut(49,13,7),
    "y":cut(64,15,8),
    "b":["###....",".##....",".##....",".#####.",".##..##",".##..##",".##..##",".##..##",".##..##","######."],
    " ":["..."]*10,
}
# Restore the bowl of the a and the opening of the e after downsampling.
headline["a"][3:7]=[".####..","....##.",".#####.","##..##."]
headline["e"][6]="##....."
words=[headline[c] for c in "Attack 4 Volleyball"]
assert all(len(part)==10 and len(set(map(len,part)))==1 for part in words)
for y in range(10):
    row=".".join(part[y] for part in words)
    x=(160-len(row))//2
    assert x>=1
    intro[13+y][x:x+len(row)]=bytes(63 if c=="#" else GREEN for c in row)

# Use the bottom Screen 2 bank for all three credits. The MSX font
# has no ampersand. Fit one to its six-column, seven-row character cell.
def credit(y,text,ink=0):
    wide=y==112 or y==95
    x=(160-(7 if wide else 6)*len(text))//2
    for c in text:
        if c=="&":
            rows=bytes([0,0x70,0xd8,0x70,0x60,0xd4,0xcc,0x74])
        elif c==" ":
            rows=bytes(8)
        else:
            start=8*(0x2a0+"0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZ".index(c))
            rows=title[start:start+8]
        indices=range(1,8) if wide else (1,2,4,5,7)
        bits=(128,64,32,16,8,4) if wide else (128,64,32,16,4)
        for j,n in enumerate(indices):
            for i,bit in enumerate(bits):
                if rows[n]&bit:
                    intro[y+j][x+i]=ink
        x+=7 if wide else 6
for y in range(95,120):
    intro[y][:]=bytes([GREEN])*160
credit(95,"PRESS START",63)
credit(104,"PAX SOFTONICA  UMINEKOTOU")
credit(112,"DENJHANG & CODEX 2026")
(OUT / "title-strip.pixels").write_bytes(b"".join(intro[:25]+intro[95:]))
(OUT / "shapes.json").write_text(json.dumps(shapes))
(OUT / "court.pixels").write_bytes(b"".join(field))

# Demo is a sequence of pose and position changes. It uses the same
# compositing code as free play. Ignore partially written name table cells.
def pose_id(mem, name, prev):
    if name not in starts:
        return prev
    if name < 96:
        return starts.index(name)
    current = tiles(mem, name)
    choices = [starts.index(name)] + [v for (f,n),v in variants.items() if n == name]
    return min(choices, key=lambda i:sum((a==GREEN)!=(b==GREEN)
               for r,s in zip(current,shapes[i]) for a,b in zip(r,s)))

frames = []
poses = [8]*4 + [10]*4
last = [None]*8
for k in range(0,850,2):
    frame = trace[k]
    mem = demo[k*16384:(k+1)*16384]
    for i, (pos,name,state) in enumerate(frame["players"]):
        poses[i] = pose_id(mem,name,poses[i])
        item = [(pos%32)*5, (pos//32)*5+8, poses[i]]
        last[i] = item
    sat = bytes.fromhex(frame["sat"])
    x = sat[5]*5//8
    y = ((sat[4]+1)&255)*5//8
    shadow = ((sat[12]+1)&255)*5//8
    if y > 115 or x > 155: y = 255
    if shadow > 117 or x > 155 or not sat[15]: shadow = 255
    frames.append([last.copy(),x,y,shadow])
(OUT / "demo.json").write_text(json.dumps(frames))

# Precompose the demo's overlapping poses during the title. A frame sends
# only rectangles that actually change. The live game still draws freely.
# Store 150 patches in bank 3. Leave the first 30 hidden columns of
# pages 35..41 free for the celebration compositor. Pages 08..16 hold
# live sprite backups, so they cannot retain any replay patches.
def slot(i):
    if i < 150:
        return 0xa400 + i//25*15*256 + i%25*10
    i = i-150+3
    assert i < 45
    return 0x35a0 + i//9*15*256 + i%9*10

def composite(team):
    result = bytearray(b"".join(field))
    for x, page, id in team:
        for j,row in enumerate(shapes[id]):
            for i,ink in enumerate(row):
                if ink != GREEN:
                    result[(page-8+j)*160+x+i] = ink
    return result

def pair(a):
    return [a%256,a//256]

cache = {}
plans = []
stream = []
previous = b"".join(field)
old = []
prev_ball = (0,255)
for team,x,y,s in frames:
    image = composite(team)
    commands = []
    covered = set()
    for left,page,id in team+old:
        base = (page-8)*160+left
        idx = [base+j*160+i for j in range(15) for i in range(10)]
        if not any(image[n]!=previous[n] and n not in covered for n in idx):
            continue
        covered.update(idx)
        pixels = bytes(image[n] for n in idx)
        if pixels not in cache:
            cache[pixels] = slot(len(cache))
            plans.extend([*pair(cache[pixels]),left,page])
            for u,v,pose in team:
                if abs(u-left)<10 and abs(v-page)<15:
                    plans.extend([u-left+170,v-page+23,pose])
            plans.append(0)
        commands.extend([left,page,*pair(cache[pixels])])
    assert all(a==b or n in covered for n,(a,b) in enumerate(zip(previous,image)))
    # Publish actor patches touching the old ball last. The projectile can
    # stay on screen during all the other transfers.
    early,late = [],[]
    u,v = prev_ball
    for i in range(0,len(commands),4):
        left,page = commands[i:i+2]
        hit = -9<=left-u<=4 and -14<=page-8-v<=4
        (late if hit else early).extend(commands[i:i+4])
    assert len(late)<32 and len(early)<128
    assert y==255 or s==255 or abs(s-y)>=5
    # High bit of shadow Y means the new shadow crosses the old ball.
    if v!=255 and s!=255 and abs(x-u)<5 and abs(s-v)<5:
        s |= 128
    stream.extend([len(early)//4+len(late)*8,*early,*late,x,y,s])
    prev_ball = x,y
    previous,old = image,team
print("Demo cache",len(cache),"plans",len(plans))

# One traversal of the Gigatron's 64-sample wavetable per video tick.
# Integrate the actual mono WebMSX signal over each output bin. Preserve
# sub-frame attacks and decay tails, including writes within the same tick.
pcm = array("f", (REF / "mono.f32").read_bytes())
assert len(pcm) == 2400*1866
waves = []
sound = []
for f in range(1550,2400):
    row = pcm[f*1866:(f+1)*1866]
    wave = []
    for j in range(64):
        part = row[j*1866//64:(j+1)*1866//64]
        wave.append(min(63, round(sum(part)*110/len(part))))
    if max(wave) == min(wave) == 3:
        sound.append(0)
    else:
        if wave not in waves:
            waves.append(wave)
        sound.append(waves.index(wave)+1)
assert len(waves) < 255
(OUT / "sound.json").write_text(json.dumps([waves,sound]))

def emit(handle, name, values):
    print("const byte " + name + "[]={",file=handle)
    for i in range(0,len(values),32):
        print(",".join(map(str,values[i:i+32]))+",",file=handle)
    print("};",file=handle)

def effect(start, stop):
    return sound[start-1550:stop-1550]

def impact_bank(h):
    """Bake pitch and level changes into the sampled hits, never into the IRQ."""
    bank = []
    def index(row):
        if row not in bank:
            bank.append(row)
        return bank.index(row) + 1

    for name,start,stop in [("pointFX",1925,1937),("cheerFX",1960,2039)]:
        emit(h,name,[index(waves[i-1]) if i else 0 for i in effect(start,stop)]+[255])

    # Keep the original transients. A pass uses a softer, slower dig.
    # Normalize each resampled peak to fit the six-bit output without clipping.
    clips = []
    for start,count,rate,peaks in [(1615,2,0.94,(18,26,35)),
                                    (2084,3,0.82,(12,16,20,24)),
                                    (2084,3,0.98,(26,31,36,41)),
                                    (1862,6,1.00,(40,47,54,62))]:
        src = [x for i in effect(start,start+count) for x in waves[i-1]]
        for level,peak in enumerate(peaks):
            speed = rate + level*0.055
            row = []
            for k in range(len(src)):
                pos = k*speed
                j = int(pos)
                val = src[j] + (src[j+1]-src[j])*(pos-j) if j+1<len(src) else 3
                # Return to the original quiet level at the end of the tail.
                row.append((val-3)*min(1,(len(src)-1-k)/16))
            gain = (peak-3)/max(row)
            pcm = [round(3+x*gain) if x>=0 else round(3+x*min(1,gain)) for x in row]
            assert min(pcm)>=0 and max(pcm)==peak
            clips.append([index(pcm[j:j+64]) for j in range(0,len(pcm),64)]+[255])
        if len(peaks)==3:
            clips.append(clips[-1])
    for i,clip in enumerate(clips):
        emit(h,"hit%d"%i,clip)
    print("const byte * const hitFX[]={"+",".join("hit%d"%i for i in range(len(clips)))+"};",file=h)
    (OUT/"impacts.json").write_text(json.dumps([bank,clips]))
    return bank

def assets(h, reference):
    if reference:
        print("#define REFERENCE_REPLAY 1",file=h)
        emit(h,"replay",stream)
        emit(h,"plans",plans+[0,0])
        emit(h,"demoFX",sound+[255])
        for name,start,stop in [("serveFX",1615,1617),("digFX",2084,2089),
                                ("smashFX",1862,1873),("pointFX",1925,1937),
                                ("cheerFX",1960,2039)]:
            emit(h,name,effect(start,stop)+[255])
        bank = waves
    else:
        bank = impact_bank(h)
    emit(h,"elevation",[i*5//8 for i in range(128)])
    # Each page holds four consecutive 60 Hz waveforms, selected by wavX.
    padded = bank + [[3]*64]*(-len(bank)%4)
    assert len(padded)<=112
    emit(h,"waves",[padded[k+i][j] for k in range(0,len(padded),4)
                    for j in range(64) for i in range(4)])
print("Demo bytes",len(stream),"poses",len(shapes),"audio waves",len(waves))

shutil.copyfile(ROOT / "games/block-shooter/game.ovl", WORK / "game.ovl")
with (WORK / "game.ovl").open("a") as ovl:
    print("""
def map_place(module,names):
    return [('PLACE',n,0x8800,0xa3ff) for n in names if n in ('waves','demoFX')]
""",file=ovl)
shutil.copyfile(HERE / "audio.s", WORK / "audio.s")
shutil.copyfile(HERE / "game.c", WORK / "game.c")
(WORK / "draw.s").write_text("SHAPES=" + repr(shapes) + "\n" + (HERE / "draw.s").read_text())
cc = Path(os.environ.get("GLCC_ROOT", MAIN / "toolchain/glcc-20251127-2.6.37")) / "lib/gigatron-lcc/glcc"
compile_gt1 = runpy.run_path(str(ROOT / "scripts/build.py"))["compile_gt1"]
compile_gt1.__globals__["BUILD"] = OUT
# Hide the streamed court until the title has been assembled. Pack its
# top/bottom strips in columns 160..239, freeing these for scratch afterwards.
strip = intro[:25] + intro[95:]
hidden = [row[x:x+80] for x in (0,80) for row in strip]
blank = bytes([127,0,160]) + bytes(160) + bytes([1,0,240]) + bytes([127,0])*120
payload = bytearray(blank)
for y, row in enumerate(field):
    data = row + (hidden[y] if y < 100 else b"")
    payload.extend(bytes([8+y,0,len(data)]) + data)
# Keep the fixed replay available to comparison tests only. The normal
# browser program has no replay data and never leaves the live court.
for reference, target in [(True, OUT / "reference.gt1"), (False, OUT.parent / "volleyball.gt1")]:
    with (WORK / "assets.h").open("w") as h:
        assets(h,reference)
    compile_gt1(cc, WORK, "volleyball", "game.ovl", ["game.c", "draw.s", "audio.s"])
    raw = (OUT / "volleyball.gt1").read_bytes()
    game = raw[:-3] + payload + raw[-3:]
    layout = json.loads((OUT / "volleyball.gt1.map.json").read_text())
    for fragment in layout["fragments"]:
        if fragment["name"] in ("waves","demoFX"):
            assert 0x8800 <= fragment["start"] < fragment["end"] <= 0xa400
        if fragment["name"] in ("silence","sound_irq","fx_stop"):
            assert fragment["end"] <= 0x700
    layout["sha256"] = sha256(game).hexdigest()
    for suffix, data in [(".map.json", json.dumps(layout, indent=2).encode()), ("", game)]:
        dest = target.with_name(target.name + suffix)
        if not dest.exists() or dest.read_bytes() != data:
            tmp = WORK / dest.name
            tmp.write_bytes(data)
            tmp.replace(dest)
    print("Reference GT1:" if reference else "Playable GT1:", dest, len(game), layout["sha256"])
