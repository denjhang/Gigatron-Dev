"""Decode the US cartridge's CHR-RAM streams, PPU layout and Jungle map."""
import re

# PPU indices used by the US intro, mapped to 2 bits per RGB component.
RGB={
    0x00:0x15,0x0f:0,0x10:0x2a,0x20:63,0x30:63,0x28:10,
    0x16:7,0x15:19,0x38:47,0x36:43,0x26:27,0x2c:61,0x1c:40,0x0c:20,
    0x19:9,0x29:14,0x08:5,0x18:6,0x11:52,0x21:57,
}


def decode(data,ppu):
    i=0
    while True:
        addr=int.from_bytes(data[i:i+2],'little')
        i+=2
        while True:
            cmd=data[i]
            i+=1
            if cmd==255:
                if i!=len(data):raise ValueError('trailing PPU stream data')
                return
            if cmd==127:break
            if cmd&128:
                count=cmd&127
                raw=data[i:i+count]
                i+=count
            else:
                count=cmd or 256
                raw=data[i:i+1]*count
                i+=1
            if len(raw)!=count or addr+count>len(ppu):raise ValueError('invalid PPU data')
            ppu[addr:addr+count]=raw
            addr+=count


def pixels(ppu,tile,palette,sprite=False):
    base=16*tile+(0 if sprite else 0x1000)
    return [palette[((ppu[base+y]>>x)&1)+2*((ppu[base+y+8]>>x)&1)]
            for y in range(8) for x in reversed(range(8))]


def half(rows):
    for y in range(0,len(rows),2):
        row=bytearray()
        for x in range(0,len(rows[0]),2):
            p=rows[y][x:x+2]+rows[y+1][x:x+2]
            if len(rows)==240 and y<40:
                ink=sum(round(sum((c>>shift)&3 for c in p)/4)<<shift for shift in (0,2,4))
                row.append(2 if ink==1 else ink)
                continue
            if len(rows)==240 and y>=192:
                # The seven-pixel text has one-pixel gaps. Quantize coverage
                # rather than losing letter stems to the background majority.
                row.append((0,21,42,42,63)[sum(bool(c) for c in p)])
                continue
            row.append(max(p,key=lambda c:(p.count(c),c!=0,(c&3)+((c>>2)&3)+(c>>4))))
        yield bytes(row)


def block(src,label):
    s=src.split('\n'+label+':',1)[1].split('\n\n',1)[0]
    s=re.sub(r'\.ifdef Probotector.*?\.else(.*?)\.endif',r'\1',s,flags=re.S)
    return bytes(int(v,16) for line in s.splitlines() for v in re.findall(
        r'(?:\$|COLOR_\w+_)([0-9a-f]{2})\b',line.split(';')[0]))


def intro(parts,bank,campaign=False):
    ppu=bytearray(0x2400)
    for i in (1,2):decode(parts[f'graphic_data_{i:02x}'][2],ppu)
    pal=block(bank(6),'intro_background_palette2')[2:18]
    sp=block(bank(6),'intro_sprite_palettes')[:16]
    cols=[RGB[v] for v in pal+sp]
    rows=[bytearray(256) for _ in range(240)]
    for y in range(30):
        for x in range(32):
            tile=ppu[0x2000+y*32+x]
            attr=ppu[0x23c0+y//4*8+x//4]
            group=(attr>>((y&2)*2+(x&2)))&3
            pattern=pixels(ppu,tile,cols[group*4:])
            for j in range(8):rows[y*8+j][8*x:8*x+8]=bytes(pattern[8*j:8*j+8])
    # The portraits use 22 additional 8x16 sprites. OAM Y precedes the first row.
    overlay=block(bank(1),'sprite_ab')
    assert len(overlay)==1+4*overlay[0]
    for n in reversed(range(overlay[0])):
        dy,tile,attr,dx=overlay[1+4*n:5+4*n]
        x=(0xb3+dx)&255
        y=(0x77+dy+1)&255
        for bottom in (0,1):
            pattern=pixels(ppu,tile+bottom,range(4),True)
            for i,v in enumerate(pattern):
                if v:rows[y+8*bottom+i//8][x+i%8]=cols[16+4*(attr&3)+v]
    # Sample the source lettering at the centre of each stroke. A fixed
    # 2x2 box fills the counters of small characters like P and 0.
    font=[]
    for code in range(32,91):
        pattern=pixels(ppu,code if code!=32 else 0,[0,1,1,1])
        c=chr(code)
        ys=[0,1 if c=='Y' else 2,4 if c in 'APY' else 3,4 if c in 'SR' else 5,6]
        if c=='4':ys=[1,2,4,6,6]
        for x in (1,3,5):
            def phase(y):
                # Preserve the open counter, crossbar and single stem.
                if c=='4':return {1:0 if y==2 else 1,3:2,5:5}[x]
                if x==1 and y in (2,5,6) and c=='A':return 0
                if x==1 and y==2 and c=='2':return 0
                if c=='Y' and x==1 and y in (0,6):return 0
                if y==4 and c=='R':return {1:1,3:4,5:6}[x]
                if c=='N' and y==3 and x==3:return 4
                if c=='J' and x==3 and y in (2,3,5):return 2
                if c=='M' and x!=3:return 0 if x==1 else 6
                if x==5 and y==5 and c=='G':return 6
                return x
            font.append(sum(pattern[y*8+phase(y)]<<i for i,y in enumerate(ys)))
    scaled=list(map(bytearray,half(rows)))
    # Remove the upper logo. Keep the art to the right of the menu.
    for row in scaled[:22]+scaled[96:]:row[:]=bytes(128)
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
    for y,line in enumerate(wordmark,9):
        assert len(line)==64
        scaled[y][32:96]=bytes(63 if c=='#' else 0 for c in line)
    for row in scaled[64:96]:row[16:64]=bytes(48)
    def lettering(x,y,s):
        for c in s:
            offset=3*(ord(c)-32)
            columns=(4,2,4,8,4) if c=='~' else font[offset:offset+3]
            for i,bits in enumerate(columns):
                for j in range(5):
                    if bits&(1<<j):scaled[y+j][x+i]=63
            x+=len(columns)+1
    for line in (18,20,22):
        if campaign and line==18:
            lettering(23,64,'STAGE 1~4' if campaign==4 else 'STAGE 1~3')
            continue
        start=0x2000+line*32+4
        lettering(16,4*line-8,''.join(chr(t or 32) for t in ppu[start:start+12]))
    if campaign:
        # OAM and background together contain one-pixel eyes on NES line
        # 137. Keep each iris and its sclera separate at half resolution.
        for x in (81,92,96):
            eye=rows[137][2*x:2*x+4]
            assert 40 in eye and 63 in eye
            scaled[69 if x==81 else 68][x:x+2]=bytes((0,63) if eye[0]!=63 else (63,0))
        scaled[68][81:83]=bytes((27,27))
        scaled[67][91:93]=scaled[67][97:99]=bytes((6,6))
        # Preserve the nose highlights, lip edges and diagonal cigarette.
        # Give the thin orange shadows one darker GT intensity.
        for x,y in [(80,70),(82,71),(94,69),(94,70),(94,71)]:
            scaled[y][x]=63
        for x,y in [(80,72),(81,73),(82,73),(93,72),(94,72),(95,72),(96,73)]:
            scaled[y][x]=6
        for y in range(73,76):
            line=rows[2*y]
            x=next(x for x in range(185,192) if line[x]==20)//2
            scaled[y][x:x+2]=bytes((20,61))
        scaled[76][90:92]=bytes((7,47))
    lettering(28,88,'OPTIONS')
    lettering(42,100,'KONAMI 1988')
    # Use the same ROM letters and digits. Tile $26 is logo art, so the
    # ampersand alone gets a separate glyph with a one-pixel descender.
    credit='DENJHANG & CODEX 2026'
    x=(128-(4*len(credit)+1))//2
    for c in credit:
        if c=='&':
            for y,mask in enumerate((0b01100,0b10010,0b01100,0b10101,0b10010,0b01101),110):
                for i in range(5):
                    if mask & (16>>i):scaled[y][x+i]=63
            x+=6
        else:
            lettering(x,110,c)
            x+=4
    # SYS_VDrawBits emits bit 7 first.
    return list(map(bytes,scaled)),[int(f'{b:08b}'[::-1],2) for b in font],ppu


def hud_tiles(parts,bank):
    """Bank 1 draw_hud_sprites uses the same bank 4 CHR in every stage."""
    ppu=bytearray(0x2400)
    for i in block(bank(7),'level_1_graphic_data')[:-1]:
        decode(parts[f'graphic_data_{i:02x}'][2],ppu)
    result=[]
    for code in (2,4,6,8,10):
        src=pixels(ppu,code,range(4),True)+pixels(ppu,code+1,range(4),True)
        if code!=10:
            # Sample the strokes rather than blending them into the
            # black shadow. Row seven of each NES glyph is empty.
            ys={2:(0,2,3,6,8,10,12,14),4:(0,2,4,6,8,10,12,14),
                6:(0,2,4,6,8,11,12,14),8:(0,3,5,6,8,10,12,14)}[code]
            for x in (1,2,4,6):
                result.append(sum(128>>j for j,y in enumerate(ys) if src[8*y+x]==2))
            continue
        for x in range(0,8,2):
            bits=0
            for y in range(0,16,2):
                cell=[src[8*(y+j)+x+k] for j in range(2) for k in range(2)]
                if cell.count(2)>=2 or 1 in cell:
                    bits|=128>>(y//2)
            result.append(bits)
    return result


def jungle(parts,bank):
    ppu=bytearray(0x2400)
    for i in block(bank(7),'level_1_graphic_data')[:-1]:
        decode(parts[f'graphic_data_{i:02x}'][2],ppu)
    tiles=block(bank(3),'level_1_supertile_data')+block(bank(3),'level_1_nametable_update_supertile_data')
    attrs=block(bank(3),'level_1_palette_data')+block(bank(3),'level_1_nametable_update_palette_data')
    cols=block(bank(7),'game_palettes')
    atlas=[]
    layout=[]
    floors=[]
    updates=[]
    bridge_starts=[]
    collision=[]
    water=[]
    def pack(index):
        rows=[bytearray(32) for _ in range(32)]
        for n in range(16):
            t=tiles[16*index+n]
            offset=3*(2+((attrs[index]>>((n//8)*4+(n&2)))&3))
            pat=pixels(ppu,t,[0]+[RGB[v] for v in cols[offset:offset+3]])
            for j in range(8):
                u=n%4*8
                rows[n//4*8+j][u:u+8]=bytes(pat[j*8:j*8+8])
        image=tuple(half(rows))
        if image not in atlas:atlas.append(image)
        return atlas.index(image)

    for i in range(13):
        seq=iter(block(bank(2),f'level_1_supertiles_screen_{i:02x}'))
        screen=[]
        for code in seq:
            if code&128:screen.extend([next(seq)]*(code&127))
            else:screen.append(code)
        if len(screen)!=56:raise ValueError('invalid room')
        if i==0:updates.extend(pack(0x3b+n) if n<=8 or n>=15 else 0 for n in range(0x1e))
        if i==11:
            data=parts['alt_graphic_data_00'][2]
            ppu[0x1a80:0x1a80+len(data)]=data
        for c in range(8):
            column=screen[c::8]
            if column[3]==3 and screen[25+c:28+c]==[0x29,0x29,0x37]:
                bridge_starts.append(i*128+c*16)
            for side in (0,2):
                floor=120;mask=0;wet=0
                for y,index in enumerate(column):
                    for row in (0,8):
                        tile=tiles[16*index+row+side]
                        if 0xf9<=tile<0xff and 8+16*y+row==104:wet=1
                        if 1<=tile<6 or tile>=0xf9:
                            floor=min(floor,8+16*y+row)
                            mask|=1<<(2*y+row//8)
                floors.append(min(104,floor))
                water.append(wet)
                collision.append(mask)
            for index in column:
                layout.append(pack(index))
    updates.extend(pack(0x3b+n) for n in range(0x1e,0x2c))
    return atlas,layout,floors,updates,bridge_starts,collision,water
