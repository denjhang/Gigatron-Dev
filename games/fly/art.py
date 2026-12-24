"""Offline voxel projection and island generator. No browser code at runtime."""
import base64
import math
import random
import re
import zipfile

W, H = 256, 128
BEACONS = [(100, 27), (170, 42), (203, 102), (53, 91)]
# Gigatron xxBBGGRR
NAVY, SEA, WAVE, REEF, FOAM = 16, 36, 53, 57, 62
FONT = {
    'H': '55755', '1': '26227', '2': '71747', '3': '71717', '4': '55711',
    'F': '74644', 'L': '44447', 'Y': '55222', 'A': '25755',
    'T': '72222', 'B': '65656', 'S': '74217', 'P': '65644',
    'D': '65556', 'C': '34443', 'E': '74647', 'R': '65655',
    'G': '34553', 'I': '72227', 'O': '25552', 'N': '57555',
    ' ': '00000', '+': '02720',
}


def label(p, x, y, text, ink):
    for c in text:
        for j, row in enumerate(FONT[c]):
            for i in range(3):
                if int(row) & (4 >> i):
                    p[y+j][x+i] = ink
        x += 4


def hud(clear=False):
    p = [bytearray([NAVY]*160) for _ in range(8)]
    label(p, 3, 1, 'FLY', 63)
    label(p, 22, 1, 'CLEAR' if clear else 'GATES', 29 if clear else 61)
    for k in range(4):
        label(p, 46+10*k, 1, str(k+1), 31)
    label(p, 91, 1, 'ALT', 57)
    label(p, 124, 1, 'SPD', 57)
    for x in (17, 86):
        for y in range(1,6):
            p[y][x] = 37
    return p


def islands():
    rng = random.Random(1875)
    def noise(n):
        grid = [[rng.uniform(-1,1) for _ in range(W//n)] for _ in range(H//n)]
        def sample(x,y):
            u,v = x//n,y//n
            a,b = x%n/n,y%n/n
            def f(j):
                row = grid[j%len(grid)]
                return row[u]*(1-a)+row[(u+1)%len(row)]*a
            return f(v)*(1-b)+f(v+1)*b
        return sample
    octaves = [(noise(n),amp) for n,amp in [(16,.23),(8,.13),(4,.09),(2,.055)]]
    peaks = [(38,31,48,28),(54,58,27,31),(17,74,29,26),(148,79,32,26),
             (170,91,20,22),(226,8,36,31),(113,7,13,10),(215,62,10,8),
             (98,96,12,8),(67,17,21,16),(244,42,11,14)]
    def height(x,y):
        return max(1-(((x-cx+128)%256-128)/rx)**2-(((y-cy+64)%128-64)/ry)**2
                   for cx,cy,rx,ry in peaks)+sum(f(x,y)*a for f,a in octaves)
    field = [[height(x,y) for x in range(W)] for y in range(H)]
    p = [bytearray(W) for _ in range(H)]
    trees = []
    for y,row in enumerate(field):
        for x,h in enumerate(row):
            r = rng.random()
            slope = field[y-1][x-1] - h
            if h < -.65:
                c = WAVE if r<.025 else SEA
            elif h < -.32:
                c = SEA if r<.23 else WAVE
            elif h < -.075:
                c = FOAM if r<.08 else REEF
            elif h < 0:
                c = 63 if r<.55 else FOAM
            elif h < .14:
                c = 31 if r<.6 else 47
            elif h < .78:
                c = (9 if r<.75 else 13) if slope<.045 else 8
                if .34<h<.76 and r<.17:
                    trees.append((x,y))
            else:
                c = (42 if slope<.01 else 21) if h<1.02 else (63 if slope<.01 else 42)
            p[y][x] = c
    def dot(x,y,c):
        p[y%H][x%W] = c
    for x,y in trees:
        dot(x+1,y+1,4); dot(x,y,8); dot(x-1,y,8); dot(x,y-1,9)
        if rng.random()<.23:
            dot(x-1,y-1,13)
    for _ in range(105):
        x,y = rng.randrange(255),rng.randrange(128)
        if p[y][x]==SEA:
            dot(x,y,WAVE); dot(x+1,y,57)
    for x,y in [(19,11),(81,105),(161,21),(133,64),(183,110),(238,79),(25,64),(69,48)]:
        for off,ink in [(6,16),(0,63)]:
            for dx,dy,radius in [(-4,0,2),(0,-1,3),(3,0,2),(6,1,1)]:
                for j in range(-radius,radius+1):
                    for i in range(-radius,radius+1):
                        if i*i+j*j<=radius*radius:
                            dot(x+dx+i+off,y+dy+j+off,ink if off or j<radius-1 else FOAM)
    for k,(x,y) in enumerate(BEACONS):
        for j in range(-8,9):
            for i in range(-8,9):
                d = math.hypot(i,j)
                if d<7.5:
                    dot(x+i,y+j, NAVY if d<5 or d>=6.75 else (31 if j<2 else 11))
        label(p,x-1,y-2,str(k+1),63)
    return p


def model(path):
    with zipfile.ZipFile(path) as z:
        s = z.read('fighter-fly-master/src/lib/jet-model.ts').decode()
    data = s.split('const DATA = [',1)[1].split('].join',1)[0]
    rle = base64.b64decode(''.join(re.findall("'([^']+)'",data)),validate=True)
    vox = b''.join(bytes([v])*n for n,v in zip(rle[::2],rle[1::2]))
    assert len(vox)==34*46*13 and sum(map(bool,vox))==2564
    return vox


# Project the full stack into the ground plane, looking slightly forward.
# Samples retain the nearest occupied layer. Recolour for the 6-bit DAC.
PALETTE = dict(zip([1,2,3,4,5,6,7,8,9,17,18,19,20,21,22,33,34,35,36,37,38,49,50,51,52,53],
                   [0,21,37,42,42,42,63,63,63,3,3,7,7,11,31,16,20,56,61,62,63,3,7,11,31,63]))


def project(vox, angle, scale=.56):
    a = angle*math.pi/8
    co,si = math.cos(a),math.sin(a)
    pixels = {}
    for y in range(-15,16):
        for x in range(-15,16):
            # Orthographic ray through a pitched stack, along the view axis.
            for z in range(12,-1,-1):
                v = y+(z-5)*.19
                i = math.floor(17+(x*co+v*si)/scale)
                j = math.floor(23+(-x*si+v*co)/scale)
                if 0<=i<34 and 0<=j<46:
                    c = vox[(z*46+j)*34+i]
                    if c:
                        pixels[x,y] = PALETTE[c]
                        break
    outline = {(x+u,y+v):0 for x,y in pixels for u,v in [(1,0),(-1,0),(0,1),(0,-1)]}
    outline.update(pixels)
    for p in (-1,1):
        for t,c in [(10,7),(11,31),(12,63),(13,11)]:
            outline[round(p*co-t*si),round(p*si+t*co)] = c
    return outline


def spans(pixels):
    # Signed offsets relative to the centre, followed by length and payload.
    data = bytearray()
    for y in sorted(set(y for x,y in pixels)):
        row = sorted(x for x,j in pixels if j==y)
        while row:
            start = row.pop(0)
            colours = [pixels[start,y]]
            while row and row[0]==start+len(colours):
                colours.append(pixels[row.pop(0),y])
            data.extend(((y*256+start)&65535).to_bytes(2,'little'))
            data.extend([len(colours),*colours])
    return data+b'\0\0\0'
