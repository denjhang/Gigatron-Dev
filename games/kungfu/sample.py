"""Source sampling for the original 8x8 PPU cells and Mode 2 backgrounds."""
from functools import lru_cache

# WebNES RGB -> GT highlight, silhouette edge, fine line, deep crease.
# Keep all nontransparent indices nonzero. Zero is the OAM mask key.
SKIN = {
    (255,210,176): (47,27,27,6),  # Lee and Wang
    (255,239,166): (47,47,26,6),  # Tao
    (255,136,51):  (27,27,6,5),   # Chen
}
BLACK=(5,5,5)
HAIR=(255,34,0)

def victory_face(tile):
    """Sample the flipped $E2 face at its eye and mouth stroke centres."""
    # NES palette index 2 is opaque ink. Zero terminates many GT masks,
    # so use the darkest brown for the eyes and the smile.
    def pixel(x,y):
        return (0,3,5,47)[((tile[y]>>x)&1)+2*((tile[y+8]>>x)&1)]
    rows=[]
    for y in (2,3,4,5,6):
        row=bytes(pixel(x,y) for x in (1,3,4,5,7))
        rows.append(row)
    return rows

def actor_eyes(image,rows,oam):
    """Preserve the gap between eyes on Tao and Lang's small face tiles."""
    # (CHR row, left and right aperture). The holes show through to
    # black in WebNES. Skip occluded faces, including overlapping arms.
    eyes={0x51:(2,3,6), 0x61:(5,1,3), 0xf6:(5,1,3), 0x6b:(5,1,3),
          0xfd:(5,2,4), 0x65:(5,4,6), 0xc8:(4,2,4)}
    px=image.load()
    for top,t,a,x in zip(*[oam[i::4] for i in range(4)]):
        if t not in eyes or top>=231 or x>248:continue
        dy,u,v=eyes[t]
        if a&64:u,v=7-v,7-u
        y=top+1+(7-dy if a&128 else dy)
        if px[x+u,y][:3]!=BLACK or px[x+v,y][:3]!=BLACK:continue
        if px[x+u+1,y][:3] not in SKIN:continue
        row=bytearray(rows[y//2])
        k=16+(2*x+u+v)//4
        row[k-1:k+2]=bytes((5,47,5))
        rows[y//2]=bytes(row)

def sprite_detail(im,rows):
    """Distinguish enclosed sprite ink from the black outside a contour."""
    src=im.convert('RGB')
    px=src.load()
    w,h=im.size
    def ink(x,y):
        return 0<=x<w and 0<=y<h and px[x,y] in SKIN
    for j,line in enumerate(rows):
        if not any(c in line for c in (27,43,47)):continue
        row=bytearray(line)
        y=2*j
        displaced=[]
        for x in range(0,w,2):
            k=16+x//2
            if row[k] not in (27,43,47):continue
            block=px[x,y],px[x+1,y],px[x,y+1],px[x+1,y+1]
            skin=next((p for p in block if p in SKIN),None)
            if not skin:continue
            n=block.count(skin)
            light,edge,shade,crease=SKIN[skin]
            row[k]=light if n>=3 else edge
            if n==4:continue
            # A one-scanline tip in front of a two-pixel eye shouldn't
            # acquire the same thickness as the entire brow when reduced.
            # Measure toward the face in both orientations.
            if n==2 and block[:2]==(BLACK,BLACK) and block[2:]==(skin,skin):
                if any(not ink(u-d,y+1) and not ink(u,y+2) and not ink(u+d,y+2)
                       and ink(u+2*d,y) and ink(u+5*d,y)
                       and all(not ink(u+i*d,y) and ink(u+i*d,y-1) and ink(u+i*d,y+1)
                               for i in (3,4))
                       for u,d in ((x,1),(x+1,-1))):
                    row[k]=0
                    continue
            # A thin score sprite shares Lee's palette. There is no solid
            # 2x2 patch of skin anywhere in a digit or a single-pixel line.
            if n==2 and not any(ink(a,b) and ink(a+1,b) and ink(a,b+1) and ink(a+1,b+1)
                                for b in range(y-1,y+2) for a in range(x-1,x+2)):
                continue
            for i,p in enumerate(block):
                if p not in (BLACK,HAIR):continue
                u,v=x+i%2,y+i//2
                horizontal=ink(u-1,v)+ink(u+1,v)
                vertical=ink(u,v-1)+ink(u,v+1)
                inside=horizontal+vertical
                if p==HAIR:
                    if inside>=3 and n==2:row[k]=crease
                elif inside==4:
                    # Two isolated points three NES pixels apart can fall
                    # into adjacent GT cells at odd positions. Keep one
                    # clear cell between them inside the same silhouette.
                    d=-1 if u==x else 1
                    if (ink(u-4*d,v) and px[u-3*d,v]==BLACK and ink(u-2*d,v)
                            and ink(u-3*d,v-1) and ink(u-3*d,v+1)
                            and ink(u+3*d,v) and not ink(u-6*d,v)
                            and row[k+d]!=0):
                        displaced.append(k+d)
                    else:row[k]=5
                    break
                elif vertical==2 and n==3:
                    # A two-pixel mark straddling a cell edge, e.g. Wang's
                    # profile, has one quarter coverage on each side. Bias
                    # toward the interior so a mirrored pose stays symmetric.
                    d=1 if u==x else -1
                    if (ink(u-2*d,v) and ink(u+d,v) and px[u-d,v]==BLACK
                            and ink(u-d,v-1) and ink(u-d,v+1)
                            and sum(ink(u+i*d,v) for i in (2,3,4)) >
                                sum(ink(u-(i+1)*d,v) for i in (2,3,4))):
                        row[k]=5
                        break
                    row[k]=shade
                elif horizontal==2 or vertical==2:
                    row[k]=crease if n==2 else shade
        for k in displaced:row[k]=5
        rows[j]=bytes(row)
    return rows

def mask(im,x,y):
    px=im.load()
    return bytes(sum(128>>i for i in range(8) if px[x+i,y+j][2]==255) for j in range(8))

def load_sources(match,chr_data):
    # Labels identify the source tile, never supply replacement pixels.
    global names, backdrop, popups
    # The two zeros share one CHR sprite. Sample each three-pixel
    # stroke separately, keeping the open counters and the bearings.
    popups=[]
    for tile in range(0xd2,0xd6):
        offset=4096+16*tile
        bits=chr_data[offset:offset+8]
        xs={0xd2:(5,6,7),0xd5:(0,1,2)}.get(tile,(4,5,6))
        # $D3's upper left stroke occurs only on row 1. Row 2
        # contains just the right edge and leaves the 2 disconnected.
        ys=(0,1,4,5,6) if tile==0xd3 else (0,2,3,5,6)
        if tile==0xd5:assert all((v>>4)==(v&15) for v in bits)
        popups.append([bytes([*(47 if bits[y]&(128>>x) else 0 for x in xs),0]) for y in ys])
    backdrop=match[240]
    names={chr_data[i*16:i*16+8]:str(i-0x65) for i in range(0x65,0x6f)}
    for frame,x,y,line in [(25,80,112,'© 1985 KONAMI'),(25,88,160,'PLAY SELECT'),
                           (25,112,200,'LEVEL 2'),(240,24,40,'SCORE'),(240,96,40,'HI'),
                           (240,168,40,'STAGE-01'),(240,176,216,'WANG')]:
        for i,c in enumerate(line):
            names[mask(match[frame],x+8*i,y)]=c

@lru_cache(None)
def sample_cell(bits):
    # As in Contra graphics.py, read the stroke centres on the cartridge's
    # own grid. Only the sampling coordinates change. No GT bitmap font.
    if bits[0]==0 and bits[7]!=0:bits=bits[1:]+bytes(1)
    c=names.get(bits,'')
    ys=(0,2,3,5,6)
    if c in ('A','P','R','Y','4'):ys=(0,2,4,5,6)
    if c in ('S','9','3'):ys=(0,2,3,4,6)
    if c in ('5','6'):ys=(0,1,2 if c=='5' else 3,4,6)
    if c in ('W','N','M','K','8','1'):ys=(0,1,3,5,6)
    if c=='N':ys=(0,2,4,5,6)
    if c=='V':ys=(0,1,3,5,6)
    rows=[]
    for y in ys:
        xs=(1,3,5)
        if c in ('O','0','8') and y in (0,6):xs=(2,3,4)
        if c=='2' and y==3:xs=(2,3,5)
        if c in ('C','G') and y in (2,5):xs=(1,3,7 if c=='C' else 6)
        if c in ('S','5','9','3','6') and y in (0,6):xs=(2,3,4)
        if c=='8' and y==5:xs=(0,3,6)
        if c=='1' and y==1:xs=(2,3,6)
        if c=='I':xs=(2,3,5) if y in (0,6) else (1,3,5)
        if c=='2' and y==5:xs=(1,3,6)
        if c in ('A','Y') and y<=2:xs=(0,3,6) if c=='A' else (1,3,6)
        if c=='Y' and y==2:xs=(2,3,5)
        if c=='G' and y==3:xs=(1,4,6)
        if c=='V' and y==5:xs=(0,3,6)
        if c=='N' and y==4:xs=(1,2,5)
        if c=='M' and y==1:xs=(1,2,5)
        if c=='W' and y==5:xs=(1,4,5)
        if c=='K' and y in (1,5):xs=(0,2,5)
        # Follow the bowl to its right edge, then the diagonal leg.
        if c=='R' and y==4:xs=(1,3,4)
        if c=='R' and y==5:xs=(1,3,6)
        rows.append(bytes(63 if bits[y]&(128>>x) else 0 for x in xs)+bytes(1))
    return rows

def letters(im,r,x,y,n,top):
    for col in range(x,x+8*n,8):
        start=16+col//2
        for dy,line in enumerate(sample_cell(mask(im,col,y))):
            r[top+dy][start:start+4]=line

@lru_cache(None)
def cover(a,b):
    # Use the RGB coverage of fine details (one-pixel strokes and gaps).
    return sum(round((a[k]+a[k+3]+b[k]+b[k+3])/340)<<(2*k) for k in range(3))

def detail(im,r,left,top,right,bottom):
    rgb=im.crop((left,top,right,bottom)).convert('RGB').tobytes()
    stride=3*(right-left)
    for dy,k in enumerate(range(0,len(rgb),stride*2)):
        x=16+left//2
        r[top//2+dy][x:x+stride//6]=bytes(cover(rgb[i:i+6],rgb[i+stride:i+stride+6])
                                            for i in range(k,k+stride,6))

def phase(im,r,x0,y0,x1,y1,cols,lines):
    """Read the source texture at a repeated set of NES subpixel phases."""
    px=im.load()
    for dy,y in enumerate(range(y0,y1,2)):
        v=y+lines[dy%len(lines)]
        for dx,x in enumerate(range(x0,x1,2)):
            u=x+cols[dx%len(cols)]
            r[y//2][16+x//2]=sum(round(c/85)<<(2*k) for k,c in enumerate(px[u,v][:3]))

def sign(im,r):
    # Stay inside the two original 16x16 cells. Mix the mean ink coverage
    # with a stroke-centre sample so the fine diagonals don't turn solid.
    for x0,xs,ys in ((104,(0,2,4,7,9,11,13,15),(1,2,5,7,8,10,12,14)),
                     (136,(0,3,4,7,8,11,13,15),(1,4,5,8,9,11,13,14))):
        for j,y in enumerate(ys):
            for k,x in enumerate(xs):
                u=16+x0//2+k
                mean=r[40+j][u]//21
                point=round(im.getpixel((x0+x,80+y))[0]/85)
                r[40+j][u]=21*((mean+point+1)//2)

def logo(im,r):
    # The orange ink of the title uses a single NES palette entry.
    # Use the Contra coverage curve to keep small counters open.
    px=im.load()
    for y in range(80,96,2):
        for x in range(48,208,2):
            ink=[px[x+i,y+j] for i in (0,1) for j in (0,1) if px[x+i,y+j][0]>100]
            if ink:
                alpha=(0,.25,.6,1,1)[len(ink)]
                r[y//2][16+x//2]=sum(round(c*alpha/85)<<(2*k) for k,c in enumerate(ink[0][:3]))

def display(im,rows):
    r=list(map(bytearray,rows))
    if im.getpixel((0,8))[1]==128:
        detail(im,r,0,8,256,144)
        detail(im,r,0,192,256,232)
        sign(im,r)
        # The horizontal period of the lattice is exactly two NES pixels.
        # Alternate the source phase so both bars and openings survive.
        for x in (24,48,72,168,192,216):
            phase(im,r,x,124,x+16,144,(0,0,1,0,0,1,0,0),(0,1))
        for x in (24,56,192,224):
            phase(im,r,x,96,x+8,112,(0,1,0,1),(0,))
        for y in range(8,64,8):
            phase(im,r,0,y,256,y+6,(0,),(0,))
        for y,edge in ((192,128),(196,128),(200,128),(204,40),(208,32),
                       (212,32),(216,24),(220,24),(224,128),(228,128)):
            for x in (0,256-edge):
                phase(im,r,x,y,x+edge,y+2,(0,),(1,))
                # Preserve mortar at the boundary of each 8-pixel course.
                for i in range(x+2+y%8,x+edge,8):
                    if im.getpixel((i,y+2))[0]==5:r[y//2+1][16+i//2]=0
        # Where the airborne sprite covers the backdrop use exactly the
        # same sprite sampling rule as in the isolated atlas.
        if im.crop((0,112,256,144))!=backdrop.crop((0,112,256,144)):
            px=im.load()
            bg=backdrop.load()
            for y in range(112,144,2):
                for x in range(0,256,2):
                    if any(px[x+u,y+v]!=bg[x+u,y+v] for u in (0,1) for v in (0,1)):
                        r[y//2][16+x//2]=rows[y//2][16+x//2]
        # The text is one GT scanline taller than the original half cells.
        # Make room entirely within the existing black portions of the HUD.
        for y in range(11,16):r[y][52:108]=bytes(56)
        for y in range(16,28):r[y][24:136]=bytes(112)
        detail(im,r,80,24,88,32)
        letters(im,r,88,24,11,11)
        for x,n in ((24,5),(96,2),(168,8)):letters(im,r,x,40,n,17)
        for x in (24,96):letters(im,r,x,48,6,23)
        detail(im,r,168,48,184,56)
        for y in range(104,108):r[y][35:125]=rows[y][35:125]
        for y in range(108,114):r[y][28:132]=bytes(104)
        letters(im,r,48,216,3,109)
        letters(im,r,176,216,4,109)
        if any(mask(im,112,208)) and not any(mask(im,48,216)):
            letters(im,r,112,208,4,104)
    elif any(r[40][40:120]):
        detail(im,r,64,32,160,48)
        logo(im,r)
        detail(im,r,80,112,88,120)
        letters(im,r,88,112,12,56)
        letters(im,r,88,160,11,80)
        for y in (184,200):letters(im,r,112,y,7,y//2)
    elif any(r[48][60:100]):
        letters(im,r,96,96,8,48)
    return list(map(bytes,r))
