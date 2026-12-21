"""Build the local US Base 1 and Waterfall continuation for the 128K board."""
import argparse
from io import BytesIO
import hashlib
import json
from pathlib import Path
import runpy
import shutil
import tempfile
from zipfile import ZipFile
from PIL import Image

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[1]
game=runpy.run_path(str(HERE/'opening.py'))
gfx=game['graphics']
block=gfx['block']
array=game['array']
songs={0x3e:'BASE',0x42:'EYE',0x2e:'FALLS',0x46:'CLEAR',0x4e:'OVER'}
rgb={**gfx['RGB'],0x02:32,0x06:2,0x07:2,0x0a:4,0x1a:8,0x12:48,0x17:7,0x27:27,0x37:47,0x22:57,0x13:49,0x14:50,0x24:59,0x09:4}
def unpack(data):
    it=iter(data)
    out=[]
    for i in it:
        if i&128:out.extend([next(it)]*(i&127))
        else:out.append(i)
    return out


def terrain(parts,bank,extra=False,*,layouts=None,colors=rgb,encounters=False,updates=None):
    cols=block(bank(7),'game_palettes')
    if layouts is None:
        layouts=[(2,[9,10,4,36]),('2_4_boss',[17,18,19,4]),(3,[11,12,4,13])]
        if extra:layouts=[(4,[44,45,4,46]),('4_boss',[25,26,28,30]),(5,[61,62,4,98])]
    for level,groups in layouts:
        boss=isinstance(level,str)
        ppu=bytearray(0x4000)
        for i in block(bank(7),'level_'+('2_boss' if level=='2_4_boss' else str(level))+'_graphic_data')[:-1]:
            if i==16:
                # Bank 4 code $10 reuses $0a with reversed bitplanes.
                ppu[0x1600:0x1a20]=bytes(int(f'{x:08b}'[::-1],2) for x in ppu[0x1100:0x1520])
            else:gfx['decode'](parts[f'graphic_data_{i:02x}'][2],ppu)
        prefix='level_2_4_boss_' if boss else f'level_{level}_'
        tiles=block(bank(3),prefix+'supertile_data')+block(bank(3),('level_2_4_' if boss else prefix)+'nametable_update_supertile_data')
        attrs=block(bank(3),prefix+'palette_data')+block(bank(3),prefix+'nametable_update_palette_data')
        palettes=[[0]+[colors[v] for v in cols[3*i:3*i+3]] for i in groups]
        if (level==3 or boss) and updates is not None:
            # Bank 0 updates the nametable for these enemies. Use bank 3's
            # actual 4x4 tile pictures before installing the summit tiles.
            src='level_2_4_' if boss else prefix
            cells=block(bank(3),src+'nametable_update_supertile_data')
            dyes=block(bank(3),prefix+'nametable_update_palette_data')
            for n in ((5,) if boss else (0,2,5,11,14,17,19)):
                image=[bytearray(32) for _ in range(32)]
                for j in range(16):
                    palette=palettes[(dyes[n]>>((j//8)*4+(j%4//2)*2))&3]
                    data=gfx['pixels'](ppu,cells[n*16+j],palette)
                    x,y=j%4*8,j//4*8
                    for k in range(8):image[y+k][x:x+8]=bytes(data[8*k:8*k+8])
                updates[99 if boss else 96+n]=list(gfx['half'](image))
        rooms=[]
        sequence=[int(level=='4_boss')] if boss else range(9 if level==3 else 6)
        if level in (5,6,7,8):
            import re
            count=block(bank(2),f'level_{level}_header')[18]+2
            sequence=[int(x,16) for x in re.findall(rf'\.addr level_{level}_supertiles_screen_([0-9a-f]{{2}})',bank(2))][:count]
            assert len(sequence)==count
        if encounters:
            assert level==5
            sequence=[9,9,15]
        for scene,n in enumerate(sequence):
            if level==3 and n==7:
                data=parts['alt_graphic_data_01'][2]
                ppu[0x1460:0x1460+len(data)]=data
            screen=unpack(block(bank(2),prefix+f'supertiles_screen_{n:02x}'))
            if level==3:
                # NES scrolling streams the last row of each section under
                # the next one. Its half-raised turrets must never remain
                # in the GT map. Boxes and guns are also live actors here.
                # Keep the original bank 3 rock / water backing tiles.
                first=len(block(bank(3),'level_3_supertile_data'))//16
                backing={0:0x16,3:0x16,0x14:0x16,0x15:0x17}
                for k,tile in enumerate(screen):
                    key=tile-first
                    if key in backing:
                        if key in (0x14,0x15):assert k>=56
                        screen[k]=first+backing[key]
            if encounters:
                if scene==2:
                    alt=parts['alt_graphic_data_02'][2]
                    ppu[0x16a0:0x16a0+len(alt)]=alt
                    top=block(bank(0),'boss_ufo_supertile_update_ptr_tbl')
                    for j,tile in enumerate(top):screen[11+8*(j//2)+j%2]=len(block(bank(3),'level_5_palette_data'))+tile
                else:
                    tank=unpack(block(bank(2),'level_5_supertiles_screen_0a'))
                    for y in (24,32):screen[y+5-scene:y+8-scene]=tank[y:y+3]
            assert len(screen)==(64 if boss or level==3 else 56)
            rows=[]
            for y in range(16 if level==3 else 14):
                line=[]
                for x in range(16):
                    index=screen[(y//2)*8+x//2]
                    offset=(y%2)*8+(x%2)*2
                    palette=palettes[(attrs[index]>>(offset//2+(x%2)))&3]
                    a=16*index+offset
                    cell=[bytearray(16) for _ in range(16)]
                    for j in (0,1,4,5):
                        pic=gfx['pixels'](ppu,tiles[a+j],palette)
                        for k in range(8):
                            d=(j%2)*8
                            cell[(j//4)*8+k][d:d+8]=bytes(pic[k*8:k*8+8])
                    line.append((b''.join(gfx['half'](cell)),0<tiles[a]<7))
                rows.append(line)
            rooms.append(rows)
        yield rooms


def indoor_jump(rom,location):
    # Execute the original velocity, gravity, subpixel movement and
    # landing test. Sprite Y starts on the bank 7 landing row.
    cpu=runpy.run_path(str(HERE/'reference.py'))['Reference'](rom,7)
    m=cpu.m
    m[0x40]=location
    m[0x31a]=floor=168 if location==1 else 201
    cpu.run(0xd6d3)
    heights=[0]
    for _ in range(64):
        if m[0xc6]<128 and cpu.run(0xd9a3)[0]:return heights
        cpu.run(0xd9c8)
        heights.append(max(0,(floor-m[0x31a]+1)//2))
    raise ValueError('indoor jump never landed')


def jump_deltas():
    # Bank 7 starts outdoor jumps at $fbf0. On the GT collision grid
    # rows 41 and 36 have a 40-pixel gap with no static step in between.
    # Keep launch speed, but grant enough airtime to cross that gap.
    y=0
    v=-1040
    for _ in range(108):
        old=y
        v=min(1280,v+24)
        y+=v
        yield (y>>9)-(old>>9)


def capsule_motion():
    # Bank 0 flying_capsule_routine_00 and bank 7 set_flying_capsule_path.
    # Start 32 NES pixels right of the anchor. Sample two NTSC updates
    # per action, closing the subpixel drift at the 36-step cycle seam.
    x,v=32<<8,0
    for i in range(36):
        previous=x>>9
        for _ in range(2):
            v-=2*(x>>8)
            x+=v
        yield (16 if i==35 else x>>9)-previous

def rock_path(masks,x,rise):
    # US bank 0, rock_cave and falling_rock. Sample on the four-tick
    # flip clock. Use the real platform grid, including the +8 NES probe.
    path=[]
    origin=1152-rise
    pos=v=limit=0
    for tick in range(224):
        y=origin+pos//512
        if tick>=68 and not tick%4:path.append(max(0,1152-y))
        if tick<72:continue
        if y>=limit and y+4<1152 and masks[(y+4)//8]&(1<<(x//8)):
            v=-320
            limit=y+8
        v+=16
        pos+=v
    return path

def route(masks,bonus=False):
    """Attract input cues on stable ledges, never player coordinates.

    Ledge row, walk to, jump towards, signed firing time before takeoff.
    Positive holds aim up, negative fires horizontally. The last field
    selects whether to aim up during travel and after lining up. Every input
    runs through collision, ammunition, pickup and enemy routines.
    """
    plan=[
        (140,78 if bonus else 86,76,-35,0),(136,76,18,2,3),(132,18,30,0,0),(128,26,54,-7,1),
        (123,52,96,-2,3),(119,100,46,-1,1),(114,46,110,8,0),(110,98,70,-22,3),
        (108,80,8,-18,0),(105,8,60,36,0),(100,68,64,-15,3),(96,64,18,16,2),
        (91,18,6,5,0),(88,14,80,-22,0),(84,102,84,-8,0),(82,102,108,-47,0),
        (77,112,90,-11,3),(74,116,46,28,0),(72,14,80,37,0),(68,80,74,8,3),
        (65,90,96,-13,3),(62,108,36,-16,3),(60,36,88,-16,0),(55,88,100,-9,0),
        (50,100,86,6,3),(45,94,42,11,2),(41,46,96,35,3),(36,108,58,0,1),
        (32,58,30,0,1),(28,30,80,0,2),(23,80,64,0,1),(19,64,64,4,2),
        (16,64,64,0,2),
    ]
    for row,x,target,hold,mode in plan:
        assert masks[row]&(1<<(x//8)) and 6<=target<=122 and abs(hold)<128
        assert not target&1 and 0<=mode<4
    # Even X targets leave bits 7 and 0 free for diagonal and vertical aim.
    return [v for y,x,t,h,m in plan for v in
            (y,x,t|(129,0,1,128)[m],abs(h)+(128 if h<0 else 0))]+[0,64,65,0]


def data(project,out,preview=False,extended=False,bonus=False,shots=None,gains=None):
    rom,parts=game['cartridge'](project)
    z=ZipFile(project/'games/nes-contra-us-main.zip')
    prefix,=[n[:-len('src/bank2.asm')] for n in z.namelist() if n.endswith('src/bank2.asm')]
    def bank(i):return z.read(prefix+f'src/bank{i}.asm').decode('utf-8-sig')
    updates={}
    base,eye,falls=terrain(parts,bank,updates=updates)
    if extended:
        second,gemini,_=terrain(parts,bank,True)
    if bonus:
        snow,=terrain(parts,bank,layouts=[(5,[61,62,4,98])],encounters=True)
    climb=sum(reversed(falls),[])
    rows=sum(base+eye,[])+climb
    if extended:rows+=sum(second+gemini,[])
    if bonus:rows+=sum(snow,[])
    if preview:
        pic=Image.new('RGB',(128,len(rows)*8))
        pic.putdata([tuple(((v>>s)&3)*85 for s in [0,2,4]) for row in rows for y in range(8)
                     for cell,_ in row for v in cell[8*y:8*y+8]])
        pic.save(out/'campaign-terrain.png')
    masks=[sum(int(flag)<<i for i,(_,flag) in enumerate(row)) for row in climb]
    text=['typedef unsigned char U8;',f'#define EXTENDED {int(extended)}',f'#define BONUS {int(bonus)}']
    def emit(name,values,kind='byte'):
        text.append(f'static const {kind} {name}[]='+array(values)+';')
    emit('font',gfx['intro'](parts,bank)[1])
    emit('hudTiles',gfx['hud_tiles'](parts,bank))
    text.append('const unsigned floors[]='+array(masks)+';')
    emit('route',route(masks,bonus))
    emit('jumpY',list(jump_deltas()),'signed char')
    normal,boss=(indoor_jump(rom,loc) for loc in (1,128))
    assert (len(normal),len(boss))==(49,60)
    emit('indoorY',normal+boss)
    curls=block(bank(2),'player_curled_sprite_code_tbl')[:4]
    assert list(curls)==[8,9,8,9]
    emit('indoorSpin',[curls[(i//5)%4]+(16 if i%20>=10 else 0) for i in range(60)])
    emit('capsuleDX',list(capsule_motion()),'signed char')
    rooms=[]
    wall_mask=[]
    for ordinal in range(15 if extended else 6):
        level,i,last=(2,ordinal,5) if ordinal<6 else (4,ordinal-6,8)
        raw=block(bank(2),f'level_{level}_enemy_screen_{i:02x}')
        targets=[]
        for pos,code,attr in zip(raw[1::3],raw[2::3],raw[3::3]):
            kind=code&63
            if kind in (0x19,0x1a,0x20):continue
            x=(pos&15)*8+(4 if code&64 else 0)
            y=(pos>>4)*8+(4 if code&128 else 0)
            # Plating cycles through three 5-HP layers before the 8-HP core.
            hp={20:23 if attr&4 else 16 if attr&8 else 8,19:4,8:6,10:5,16:28,28:10}[kind]
            if i!=last:y-=4
            elif kind in (8,10):y-=8  # centre of the two visible 8-pixel rows
            if extended:
                radius=9 if i==last else 6
                assert radius<=x<=127-radius and 5<=y<=106,(level,i,x,y)
            targets.extend([x,y,kind,hp])
        if i<last:
            targets=sum(sorted([targets[j:j+4] for j in range(0,len(targets),4)],key=lambda v:-v[2]),[])
            assert targets[2]==20
        assert len(targets)<=28
        rooms.extend(targets+[0]*(28-len(targets)))
        if extended:continue
        # Project the seven hit boxes onto each axis. The intersection
        # preserves ascending target priority, including the eye gate.
        for axis,width,radius in [(0,128,9 if i==5 else 6),(1,112,5)]:
            wall_mask.extend(sum(1<<(n//4) for n in range(0,len(targets),4)
                                 if abs(targets[n+axis]-p)<=radius) for p in range(width))
    emit('rooms',rooms)
    if not extended:emit('wallMask',wall_mask)
    if extended:
        emit('geminiFrames',block(bank(0),'boss_gemini_sprite_tbl'))
        emit('backgrounds',[0,0,0,4,5,6,0,0,0,0,0,4,0,5,6])
    events=[]
    for i in range(8):
        it=iter(block(bank(2),f'level_3_enemy_screen_{i:02x}'))
        for pos in it:
            if pos==255:break
            kind=next(it)
            for _ in range(1+(kind>>6)):
                p=next(it)
                rise=i*128+pos//2
                if kind&63==5 and rise<=52:rise=32  # opening ledge
                events.append((rise,(p>>4)*8,kind&63,p&7))
    if bonus:
        paths=[]
        for i,(rise,x,kind,attr) in enumerate(events):
            if kind==18:
                events[i]=(rise,x,kind,len(paths))
                paths.extend(rock_path(masks,x,rise))
        assert len(paths)==5*39
        emit('rockY',paths)
    emit('waveY',[a for a,*_ in events]+[65535],'unsigned')
    emit('waveInfo',[n for _,*v in events for n in v])
    # Art pages are reused after the eye fight. The row table is 32 bytes
    # wide and contains the actual upper-window addresses for BLIT.
    common=[0x08,0x09,0x1f,0x20,0x22,0x23,0x27,0x28,0x35,0x36,0x37,0x43,0x4a,0x64]
    # Indoor runner $93..95 and bullet type 3 ($1e) are distinct from
    # the outdoor soldier and the eye's mirrored $64 projectile.
    sets=[[i for i in common if i not in (0x27,0x28)]+[0x1e,0x93,0x94,0x95]+
          list(range(0x50,0x59))+list(range(0x5d,0x63))+list(range(0x6d,0x73)),
          common+[2,3,4,5,6,0xc,0xd,0xe,0xf,0x10,0x11,0x12,0x16,0x17,0x24,0x25,0x48,0x49,0x4c,0x4d,0x79,0x7a,0x7b]+list(range(0x2f,0x35))]
    banks=[]
    layers=[sum(base+eye,[]),climb]
    if extended:
        layers.append(sum(second+gemini,[]))
        sets[0]+=list(range(0x68,0x6d))
        sets[0].append(0x91)
    if bonus:
        layers.append(sum(snow,[]))
        # These IDs have no call sites in the corresponding renderer.
        sets[0]=[i for i in sets[0] if i not in (0x43,0x61,0x62)]
        sets[0].remove(0x4a)
        sets[0].extend(range(0x99,0x9d))
        sets[1].append(0x1e)
        sets[1].remove(0x17)
        sets[1].remove(0x64)
        sets[1].extend([0x7c,0x7d,0x7e])
    elif not extended:
        # Base 2's projectiles and the two trailing eye frames are absent
        # from the three-stage build. Only Base 1 uses the blue ring.
        sets[0]=[i for i in sets[0] if i not in (0x43,0x61,0x62) and not 0x6d<=i<=0x72]
        sets[1]=[i for i in sets[1] if i not in (0x17,0x64)]
    for stage,lines in enumerate(layers):
        phase=stage&1
        if bonus and not phase:
            # The two bases share a static border during the approach.
            # Only the boss (screen 6) and the first room need full draws.
            for screen in range(1,6):
                for y in range(14):
                    for x in range(16):
                        if 2<=y<12 and 2<=x<14:continue
                        assert lines[14*screen+y][x][0]==lines[y][x][0], (stage,screen,x,y)
            # Validate the narrower wipe from 2 to 3 and the last
            # untouched strip when returning from 3 to a playable room.
            for prev,n,left,bottom in ((2,3,3,10),(3,0,2,11),(3,4,2,11),(3,5,2,11)):
                for y in range(2,12):
                    for x in range(2,14):
                        if left<=x<16-left and y<bottom:continue
                        assert lines[14*prev+y][x]==lines[14*n+y][x],(stage,prev,n,x,y)
        cells=list(dict.fromkeys(c for line in lines for c,_ in line))
        atlas=(len(lines)*32+255)&~255
        end=atlas+((len(cells)+31)//32)*2048
        if stage==3:
            assert end<=banks[1][2]
            end=banks[1][2]
        buf=bytearray(end)
        offsets={}
        for i,c in enumerate(cells):
            a=atlas+(i//32)*2048+(i%32)*8
            offsets[c]=a+32768
            for y in range(8):buf[a+y*256:a+y*256+8]=c[y*8:y*8+8]
        for j,line in enumerate(lines):
            for k,(c,_) in enumerate(line):
                a=32*j+2*k
                buf[a:a+2]=offsets[c].to_bytes(2,'little')
        poses=[0]*160
        def store_pose(i,w,h,raw):
            if bonus:assert w<=16 and h<=23,(i,w,h)
            if shots is not None and i in (31,32):
                # Two common bullets can be drawn directly in program RAM.
                expected=shots.setdefault(i,list(raw))
                assert w==h==3 and expected==list(raw)
            # DEEK and SYS_Runs both need the dx,dy word in one page.
            starts=set()
            k=0
            while k<len(raw):
                starts.add(k&255)
                k+=3+raw[k+2]
            while ((253-len(buf))&255) in starts:buf.append(0)
            poses[i]=32768+len(buf)
            buf.extend([w,h,*raw])
        def add(i,im,mirror=False,badge=None):
            w,h,raw=game['mask'](im,mirror,False,badge)
            assert w<=16 and h<=24,(i,w,h)
            store_pose(i,w,h,raw)
        def picture(i,p2=''):
            return Image.open(BytesIO(z.read(prefix+game['helpers']['SPRITES']+f'sprite_{i:02x}{p2}.png')))
        for i in sets[phase]:
            im=picture(i)
            add(i,im,badge='SLFBRM'[i-47] if 47<=i<=52 else None)
            if phase and i in (1,2,3,4,5,6,13,14,15,16,17,18):add(i+128,im,True)
        if phase:
            add(0x26,picture(0x25),True)
            for i in (0x41,0x4b):add(i,picture(i))
            if bonus:
                # Preserve the NES attribute order, including the double
                # flip. IDs are local to each stage's atlas.
                for i,table,first in ((0x79,'bullet_04_palette_mirror_tbl',41),
                                      (0x4a,'falling_rock_sprite_attr_tbl',56)):
                    for j,flags in enumerate(block(bank(0),table)[1:4]):
                        store_pose(first+j,*game['mask'](picture(i),flags&64,flags&128))
                add(59,picture(0x49),True)
        else:
            for i in (8,9):store_pose(i+16,*game['mask'](picture(i),True,True))
        for i,rows in updates.items():
            if (i==99)==bool(phase):continue
            raw=[]
            for y,line in enumerate(rows):raw.extend((0,y,16,*line))
            store_pose(i,16,16,raw+[0,0,0])
        if not phase:
            if bonus:
                for j,flags in enumerate(block(bank(0),'eye_projectile_sprite_attr_tbl')[:4]):
                    store_pose(89+j,*game['mask'](picture(0x63),flags&64,flags&128))
            for i,(x,y) in enumerate(((True,False),(True,True),(False,True)),0x65):
                store_pose(i,*game['mask'](picture(0x64),x,y))
        # Keep the full set for the four-stage reference build. In Plus
        # only the outdoor Snow exit uses a third companion stride.
        count=2 if (bonus and not phase) or not extended else 3
        for j in range(count):add(150+j,picture((13 if phase else 80)+j,'_p2'))
        if extended and not phase:add(146,picture(0x91,'_p2'))
        if not phase:
            ppu=bytearray(0x4000)
            gfx['decode'](parts['graphic_data_11'][2],ppu)
            for n in range(11):
                if bonus and n not in (1,2,3,4,7,9,10):continue
                raw=block(bank(3),'level_2_4_tile_animation')[5*n+1:5*n+5]
                pic=[bytearray(16) for _ in range(16)]
                for k,t in enumerate(raw):
                    pix=gfx['pixels'](ppu,t,[0,7,63,42])
                    for y in range(8):pic[y+8*(k//2)][8*(k%2):8*(k%2)+8]=bytes(pix[8*y:8*y+8])
                raw=[]
                for y,line in enumerate(gfx['half'](pic)):raw.extend([0,y,8,*line])
                store_pose(n+128,8,8,raw+[0,0,0])
        # Page-local vCPU7 leaves for frequent poses. Keep all span lists
        # for actors straddling the wrap, and for the native renderer.
        compile_pose=runpy.run_path(str(HERE/'artcode.py'))['compile_pose']
        leaves=[0]*160
        hot=([84,0x93,0x94,0x95,0x20,0x64,0x1f,0x5d,0x5e,0x5f,0x60,150,151] if not phase else
             [8,9,22,0x20,0x79,0x1f,0x27,0x28,0x7a,0x7b,0x4d,0x48,150,151])
        # The legacy single-bank program has room for four accelerated
        # poses per atlas alongside the new Waterfall pictures.
        for i in ([] if extended else hot[:4]):
            code,literals,_=compile_pose(buf[poses[i]-32766:])
            if len(code)>256:continue
            start=len(buf)
            if (start&255)+len(code)>256:start=(start+255)&~255
            if start+len(code)+len(literals)>127*256:continue
            # Legacy three-stage loads the complete indexed bank at once.
            # Keep less frequent poses on its general span renderer.
            limit=start+len(code)+len(literals)
            if 3+atlas+((limit-end+255)&~255)+(end-atlas)//2>0x5800:continue
            buf.extend(bytes(start-len(buf)))
            leaves[i]=32768+start
            code[2:4]=(leaves[i]+len(code)).to_bytes(2,'big')
            buf.extend(code+literals)
        if not extended:emit('fallsLeaves' if phase else 'baseLeaves',leaves,'unsigned')
        if bonus:
            # On stock ROM the card builds short routines in unused art pages.
            # The last 111 bytes of the sprite stream describe the inputs.
            ids=([84,147,148,149,150,151,100,93,94,95,96,8] if not phase else
                 [121,150,151,8,9,22,13,14,15,16,17,18,39,40,72,73,74,76,77,
                  122,123,124,125,126,67,53,54,55,2,3,4,5,6,34,35])
            limit=(len(buf)+111+255)&~255
            # Leave the rarest poses on the general renderer when the
            # elevator sprites occupy the final preparation pages.
            ids=ids[:(0x7f00-limit)//256]
            assert limit-len(buf)>=111 and limit+len(ids)*256<=0x7f00
            buf.extend(bytes(limit-len(buf)))
            assert 3*len(ids)<111 and all(poses[i] for i in ids)
            for j,i in enumerate(ids):
                off=limit-111+3*j
                buf[off:off+3]=bytes([i])+(poses[i]+2).to_bytes(2,'little')
        print('art',phase,len(buf),'leaf count',sum(bool(p) for p in leaves))
        assert len(buf)<=127*256
        if stage>=2:
            assert end==banks[phase][2] and buf[end:]==banks[phase][0][end:]
        else:
            emit('fallsPics' if phase else 'basePics',poses,'unsigned')
            if not bonus:emit('fallsSize' if phase else 'baseSize',[int.from_bytes(buf[a-32768:a-32766],'little') if a else 0 for a in poses],'unsigned')
        banks.append((bytes(buf),atlas,end))
    tracks={**songs,0x32:'SNOW'} if bonus else songs
    text.append(runpy.run_path(str(HERE/'music.py'))['compile_music'](rom,array,tracks,0x32 if bonus else None,gains))
    return '\n'.join(text),banks


def pack_map(src, atlas):
    # Tile pointers are 8-byte aligned with 32 cells per 2 KiB band.
    # The encoded suffix can be expanded in place from left to right.
    data=bytearray()
    for off in range(0,atlas,2):
        addr=int.from_bytes(src[off:off+2],'little')
        if not addr:
            data.append(254)
            continue
        delta=addr-32768-atlas
        assert delta>=0 and not delta&0x707
        idx=(delta>>11)*32+((delta&255)>>3)
        if idx>=254:data.extend((255,idx-254))
        else:data.append(idx)
    pad=atlas-len(data)
    assert pad>=2
    return (0x803+pad).to_bytes(2,'little')+bytes(pad-2)+data

def indexed_art(src,start,end):
    """Keep the live 8x8 BLIT layout. Only the on-disk atlas uses 4x4 cells."""
    assert 0<start<end<=len(src) and not (start|end)&255
    sprite_pages=(len(src)-end+255)//256
    out=bytearray([start>>8,128+(end>>8),sprite_pages])
    out.extend(src[:start])
    out.extend(src[end:].ljust(sprite_pages*256,b'\0'))
    shapes=set()
    colors=set()
    for y in range(start,end,1024):
        for x in range(0,256,4):
            cell=b''.join(src[y+x+i:y+x+i+4] for i in range(0,1024,256))
            # First-use order makes recolored cells produce identical shape
            # bytes regardless of the numerical order of their GT colors.
            palette=bytes(dict.fromkeys(cell))
            assert len(palette)<=4
            shape=bytes(sum(palette.index(cell[i+j])<<(6-2*j) for j in range(4))
                        for i in range(0,16,4))
            colors.add(cell)
            shapes.add(shape)
            out.extend(palette.ljust(4,b'\0')+shape)
    assert len(out)<=0x6000-0x800, 'work buffer overlaps the stage card'
    print('4x4 colors',len(colors),'shapes',len(shapes),'variants',len(colors)-len(shapes))
    return out

def pack(src,dictionary=b'',mutable=(),*,candidates=96):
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
def ram(gt):
    mem=bytearray(65536)
    i=0
    while not i or gt[i]:
        a=int.from_bytes(gt[i:i+2],'big')
        n=gt[i+2] or 256
        mem[a:a+n]=gt[i+3:i+n+3]
        i+=n+3
    assert gt[i:]==bytes([0,2,0])
    return mem


def segment(a,s):
    data=bytearray()
    while s:
        n=min(len(s),256-(a&255))
        data.extend([a>>8,a&255,n&255])
        data.extend(s[:n])
        s=s[n:]
        a+=n
    return data


def title_end(art):
    """Find the first free byte, including the LZ terminator in the title."""
    pos=256
    size=0
    while pos<3324:
        token=art[pos]
        pos+=1
        if token==0:
            if size!=96*120:
                raise ValueError(f'Title expands to {size} pixels, expected 11520')
            return pos
        if token<64:
            size+=token
            pos+=token
        elif token<128:
            size+=token-60
            pos+=2
        else:
            size+=(token>>3)-13
            pos+=1
    raise ValueError('Missing title terminator before the right-hand columns')


def build(project,out,preview,extended=False,recycle=False):
    assert not recycle or extended
    name='contra-plus' if recycle else 'contra-base2' if extended else 'contra-campaign'
    prefix=project/'build'/('contra-prefix4.gt1' if extended else 'contra-prefix.gt1')
    first=ram(prefix.read_bytes())
    tail_start=title_end(first[0x800:0x800+3324])
    layout=json.loads(prefix.with_suffix('.gt1.map.json').read_text())
    seed_pages=[(0xd200,8),(0xf500,6)] if recycle else [(0xd100,9),(0xf500,6)]
    dictionary=bytearray()
    holes=set()
    if extended:
        for addr,count in seed_pages:
            for f in layout['fragments']:
                if f['kind']=='BSS':
                    holes.update(len(dictionary)+p-addr for p in range(max(addr,f['start']),min(addr+count*256,f['end'])))
            dictionary.extend(first[addr:addr+256*count])
        assert len(dictionary)==(14 if recycle else 15)*256
    out.mkdir(parents=True,exist_ok=True)
    shots={}
    gains={}
    header,art=data(project,out,preview,extended,recycle,shots if recycle else None,None if recycle else gains)
    sprite_pages=[(len(src)-end+255)//256 for src,_,end in art[:2]]
    cc=project/'toolchain/glcc-20251127-2.6.37/lib/gigatron-lcc/glcc'
    compile_gt1=runpy.run_path(str(ROOT/'scripts/build.py'))['compile_gt1']
    with tempfile.TemporaryDirectory(dir=out) as tmp:
        work=Path(tmp)
        (work/'campaign.h').write_text(header,'ascii')
        for f in ['campaign.c','hud.h','rect.s']:shutil.copyfile(HERE/f,work/f)
        leave=next(f['end'] for f in layout['fragments'] if f['name']=='show_art')-5
        assert first[leave]==0x21 and first[leave+2]==0xb4 and first[leave+4]==255,first[leave:leave+5]
        (work/'campaign.s').write_text(f'TITLE_END={tail_start}\nSHOW_LEAVE={leave}\nEXTENDED={extended}\nSEED_PAGES={seed_pages!r}\nRECYCLE={recycle}\nSPRITE_PAGES={sprite_pages}\nSHOTS={shots!r}\nGAINS={gains!r}\n'+(HERE/'campaign.s').read_text('utf8'),'utf8')
        (work/'score.s').write_text('CAMPAIGN=True\nSUSTAIN=True\nTONES=True\n'+(HERE/'score.s').read_text('utf8'),'utf8')
        overlay=(ROOT/'games/block-shooter/game.ovl').read_text('utf8')
        overlay=overlay.replace('(0x7800, 0x0800, None,   None,   7)','(0x7600,0x0800,None,None,7),(95,0x7e00,None,None,0),(59,0x7e5f,None,None,7),(57,0x7e9a,None,None,0),(301,0x7ed3,None,None,7)')
        if extended:
            flags=0 if recycle else 7
            overlay=overlay.replace('(0x7600,0x0800,None,None,7)',f'(0x7500,0x0800,None,None,7),(144,0x7d00,None,None,{flags}),(57,0x7d90,None,None,0),(55,0x7dc9,None,None,7)')
        (work/'game.ovl').write_text(overlay,'utf8')
        compile_gt1.__globals__['BUILD']=work
        compile_gt1(cc,work,'late','game.ovl',['campaign.c','score.s','campaign.s','rect.s'])
        image=ram((work/'late.gt1').read_bytes())
        info=json.loads((work/'late.gt1.map.json').read_text())
    # Runtime scratch above the 24-row sprite underlays and indoor hit masks.
    scratch={'saved','extent','priorXY','priorID','changes','ringTable','foe','rounds','shots','fxTracks'}
    end=max(f['end'] for f in info['fragments'] if f['name'] not in scratch)
    for f in info['fragments']:
        if f['name'] in scratch:assert 0xf900<=f['start']<f['end']<=0xfd00,f
    symbols={f['name']:f['start'] for f in info['fragments']}
    if extended:
        seed=[(f['start'],f['end']) for f in info['fragments'] if f['name']=='seed']
        assert len(seed)==1 and seed[0][0]==0x59a and seed[0][1]<=0x600,seed
    for symbol,length in [('fxTracks',28),('volume',16),('pulseGain',16)]:
        assert (symbols[symbol]&255)+length<=256,symbol+' crosses a mixer page'
    assert not (symbols['tonekeys']|symbols['fxkeys'])&1
    assert end<=(0xe200 if recycle else 0xe100),hex(end)
    pages=(end-0x8000+255)//256
    assert pages<=110,(pages,end)
    escaped=[f for f in info['fragments'] if 0x800<=f['start']<0x8000 and f['name'] not in ('first_stage','recycle','title_expand','gather')]
    assert not escaped,escaped
    # The final installation still copies whole pages. Stop decoding
    # before the live handoff at $7cf0. No code reads the tail padding.
    # The installer copies entire pages over channels 2..4. Preserve
    # the silent attenuation while replacing the code under the IRQ.
    for reg in (0x2fa,0x3fa,0x4fa):
        assert not any(image[reg:reg+6])
        image[reg]=127
    program=image[0x200:0x700]+image[0x8000:end]
    assert 0x800+len(program)+len(dictionary)<=0x7cf0,(len(program),len(dictionary))
    (out/'campaign-program.bin').write_bytes(program)
    (out/'late-map.json').write_text(json.dumps(info))
    bank=bytearray(256)
    bank[:2]=b'G3'
    bank[6]=pages
    bank.extend(image[0x8100:0x8200]+image[0x500:0x600])
    depth=2048 if extended else 96
    payload=bytearray(program)
    # The two verbatim boot pages in the header double as program
    # pages. The loader copies them back after the final LZ token.
    for off in (0x300,0x600):payload[off:off+256]=bytes(256)
    stream=pack(payload,dictionary,holes,candidates=depth)
    spill=b''
    extra=b''
    if extended:
        # Keep the handoff in the unused tail of the compressed title.
        # Cut at a token boundary. The second stream continues writing
        # at the first stream's final address, preserving all LZ distances.
        k=0
        capacity=3324-tail_start-1
        while k<capacity:
            token=stream[k]
            size=2 if token>=128 else 3 if token>=64 else token+1
            if k+size>capacity:break
            k+=size
        spill=stream[:k]+bytes(1)
        stream=stream[k:]
        # Leave room for Jungle partner saves in the first eight rows. At
        # handoff gather these behind the padding after the mask data.
        k=0
        atlas_base=0xb2b0 if recycle else 0xb790
        while k<0xbc00-atlas_base-1:
            token=stream[k]
            size=2 if token>=128 else 3 if token>=64 else token+1
            if k+size>=0xbc00-atlas_base:break
            k+=size
        extra=stream[:k]+bytes(1)
        stream=stream[k:]
        bank[64:256]=image[0x7d00:0x7dc0]
        bank[48:64]=image[0x7dc0:0x7dd0]
    layout['atlasTail']=len(extra)
    layout['artTail']=len(spill)
    layout['artTailStart']=tail_start
    bank.extend(stream)
    print('overlay',len(program),'packed',len(bank)-768)
    pieces={}
    if recycle:
        # Opt in to loader-assisted replay. The on-disk status stays zero.
        bank[40:44]=b'RLD1'
        bank[8:10]=(0x8000+len(bank)).to_bytes(2,'little')
        poses=bytearray()
        pos=768
        for (src,_,end),count in zip(art,sprite_pages):
            raw=src[end:].ljust(count*256,b'\0')
            pieces[raw]=pos
            pos+=len(raw)+(len(raw)+62)//63+1
            poses.extend(raw)
        assert 0x3100+len(poses)<=0x7c00
        # The installed loader and the program spill replace the padding
        # in the standalone prefix. Neither can serve as a zero dictionary.
        changed=set(range(256))|set(range(tail_start,3324))
        bank.extend(pack(poses,first[0x800:0x3100],changed,candidates=depth))
        assert pos<=len(bank)
        print('recycled sprite bytes',len(poses),'packed',len(bank)-(int.from_bytes(bank[8:10],'little')-32768))
        layout['recycled']=[768,pos]
    for i,(src,start,end) in enumerate(art):
        if extended:
            raw=indexed_art(src,start,end)
            if recycle:raw[3:start+3]=pack_map(src,start)
            n=start+3
            m=n+256*raw[2]
            for j,chunk in enumerate([bytes(raw[:n]),bytes(raw[n:m]),bytes(raw[m:])]):
                ptr=16+6*i+2*j
                # stage_art expands map, sprites and atlas consecutively.
                # Keep shared sprites independent of each room's map, but
                # allow a private atlas to read both preceding blocks.
                history=bytes(raw[:m]) if recycle and j==2 else b''
                key=(chunk,history) if history else chunk
                if key not in pieces:
                    pieces[key]=len(bank)
                    packed=pack(chunk,history,candidates=depth)
                    print('stage',2+i,'part',j,'packed',len(packed))
                    bank.extend(packed)
                bank[ptr:ptr+2]=((32768+pieces[key])&65535).to_bytes(2,'little')
            continue
        assert len(bank)<32768,len(bank)
        bank[2+2*i:4+2*i]=(32768+len(bank)).to_bytes(2,'little')
        indexed=pack(indexed_art(src,start,end))
        plain=pack(src)
        print('art',i,'plain LZ',len(plain),'indexed LZ',len(indexed))
        assert len(indexed)<len(plain)
        bank.extend(indexed)
    print('bank 3 total',len(bank),'free',32768-len(bank))
    assert len(bank)<=32768
    bank.extend(bytes(32768-len(bank)))
    stage_art=bytearray(first[0x800:0x8000])
    stage_art[:0x9a]=image[0x500:0x59a]
    stage_art[0x9a:0x100]=image[0x7e9a:0x7f00]
    assert tail_start+len(spill)<=3324
    assert not any(stage_art[tail_start:tail_start+len(spill)])
    stage_art[tail_start:tail_start+len(spill)]=spill
    if extended:
        for dst,length in [(atlas_base-32768,0xba00-atlas_base)]+[(a,16) for a in range(0x68f0,0x7000,256)]+[(a,48) for a in range(0x70d0,0x7800,256)]:
            assert not any(stage_art[dst:dst+length]),hex(dst)
            stage_art[dst:dst+length]=extra[:length].ljust(length,b'\0')
            extra=extra[length:]
        assert not extra
    assert title_end(stage_art)==tail_start
    assets=pack(stage_art)
    code=pack(first[0x8000:])
    assert len(assets)<0x7000 and len(code)<28416
    print('jungle packed',len(assets),len(code))
    dark=segment(0x7f00,bytes(256))+segment(0x100,bytes([127,0])*120)
    decoder=segment(0x500,image[0x500:0x600])+segment(0x7e00,image[0x7e00:0x7f00])
    gt=dark+decoder+segment(0x7800,first[0x200:0x700])+segment(0x0800,assets)+segment(0x8000,code)
    gt+=bytes([0,126,0])+b'GTB3'+bank
    layout.update(sha256=hashlib.sha256(gt).hexdigest(),overlay=info['fragments'],
                  overlayMatch=dict(address=0x8100,data=list(image[0x8100:0x8110])))
    (out/(name+'.gt1.map.json')).write_text(json.dumps(layout,indent=2))
    (out/(name+'.gt1')).write_bytes(gt)
    if extended:
        for suffix in ['.gt1.map.json','.gt1']:
            shutil.copyfile(out/(name+suffix),out.parent/(name+suffix))
    (out/'campaign-program.bin').write_bytes(program)
    for i,(buf,_,_) in enumerate(art):(out/f'campaign-art{i}.bin').write_bytes(buf)
    print('campaign',len(gt),layout['sha256'])


if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('--project',type=Path,default=ROOT)
    p.add_argument('--preview',action='store_true')
    p.add_argument('--base2',action='store_true')
    p.add_argument('--plus',action='store_true')
    args=p.parse_args()
    build(args.project.resolve(),ROOT/('build/plus' if args.plus else 'build/base2' if args.base2 else 'build'),args.preview,args.base2 or args.plus,args.plus)
