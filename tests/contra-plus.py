"""Compare the four-stage artwork with the bonus pack and verify the handoff."""
import argparse
from io import BytesIO
import json
from pathlib import Path
import runpy
from zipfile import ZipFile
from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
BUILD = ROOT / 'build'
tools = runpy.run_path(str(ROOT / 'tests/contra-capacity.py'))
read_stream = tools['read_stream']
ram = tools['game']['ram']


def word(buf, off):
    return int.from_bytes(buf[off:off+2], 'little')


def poses(folder, index, art):
    layout = json.loads((folder / 'late-map.json').read_text())
    name = 'fallsPics' if index & 1 else 'basePics'
    src = next(f['start'] for f in layout['fragments'] if f['name'] == name)
    prog = (folder / 'campaign-program.bin').read_bytes()
    table = src - 32768 + 1280
    result = {}
    for i in range(160):
        off = word(prog, table + 2*i) - 32768
        if off < 0:
            continue
        end = off + 2
        while art[end+2]:
            assert end % 256 != 255
            end += 3 + art[end+2]
        result[i] = art[off:end+3]
    return result


def verify_waterfall(project, art, sprites):
    # Compare the four 8x8 pointers in every affected map cell to a
    # known intact rock or water cell. The live poses must still exist.
    def cell(x,y):
        off=64*y+4*x
        return art[off:off+4]+art[off+32:off+36]
    rock, water=cell(2,64), cell(4,40)
    assert rock!=water
    counts={0x47:0,0x4a:0,0x5b:0,0x5c:0}
    with ZipFile(project/'games/nes-contra-us-main.zip') as z:
        path,=[p for p in z.namelist() if p.endswith('/src/bank2.asm')]
        source=z.read(path).decode('utf-8-sig')
    game=tools['game']
    for section in range(9):
        raw=game['block'](source,f'level_3_supertiles_screen_{section:02x}')
        for i,tile in enumerate(game['unpack'](raw)):
            if tile not in counts:continue
            counts[tile]+=1
            assert cell(i%8,8*(8-section)+i//8)==(water if tile==0x5c else rock)
    assert list(counts.values())==[4,6,13,4]
    for pose in (96,98,101,107,110,113,115):
        assert sprites[pose][:2]==bytes([16,16])
    print('Waterfall backing checked at all 27 cells and seven live poses')


def verify_motion(project, index, sprites):
    game=tools['game']['game']
    block=tools['game']['block']
    with ZipFile(project/'games/nes-contra-us-main.zip') as z:
        root,=[p[:-len('src/bank0.asm')] for p in z.namelist() if p.endswith('/src/bank0.asm')]
        bank=z.read(root+'src/bank0.asm').decode('utf-8-sig')
        def check(ids, source=None, flags=(0,)):
            assert len({sprites[i] for i in ids})==len(ids)
            for j,i in enumerate(ids):
                name=f'sprite_{source or i:02x}.png'
                im=Image.open(BytesIO(z.read(root+game['helpers']['SPRITES']+name)))
                attr=flags[j] if source else 0
                w,h,runs=game['mask'](im,attr&64,attr&128)
                assert sprites[i]==bytes([w,h,*runs]), (index,i,name,attr)
        if index==1:
            check([121,41,42,43],0x79,block(bank,'bullet_04_palette_mirror_tbl'))
            check([74,56,57,58],0x4a,block(bank,'falling_rock_sprite_attr_tbl'))
            check([73,59],0x49,(0,64))
        else:
            check(range(153,157))
            check(range(109,115))
            flags=block(bank,'eye_projectile_sprite_attr_tbl')
            check(range(89,93),0x63,flags)
            check(range(100,104),0x64,flags)
    print('Distinct motion poses matched US graphics and attributes',index+2)


def verify_indoor(project, plus, program, first, fragments):
    # Check full NTSC arcs independently of the builder's 6502 runner.
    info=json.loads((plus/'late-map.json').read_text())
    addresses={f['name']:f['start']-0x7b00 for f in info['fragments']}
    for start,velocity,clearance,length in ((0,-880,8,49),(49,-1040,1,60)):
        pos=0
        for tick in range(length):
            assert program[addresses['indoorY']+start+tick]==max(0,-(pos//512))
            assert program[addresses['indoorSpin']+tick]==(8,9,24,25)[tick//5%4]
            assert (pos//256 > -clearance and velocity>=0)==(tick==length-1)
            velocity+=35
            pos+=velocity
    # The first row of the three impact effects must match bank 1
    # before hardware sweep has clocked. Only $16 requests noise.
    ref=runpy.run_path(str(ROOT/'tests/contra-check-continuation.py'))
    rom,_=ref['cartridge'](project)
    def check_attack(program,addresses,slot,code):
        cpu=ref['start_song'](rom,0x3e)
        cpu.run(0x879b,code)
        cpu.run(0x80d5)
        off=addresses['fx_heads']+4*(slot-1)
        head=word(program,off)-0x7b00
        assert program[head:head+2]==bytes([255,cpu.m[0x104]])
        note=addresses['fxnotes']+program[head+2]*2
        assert program[note+1]==cpu.m[0x4000]&0xcf
        timer=word(cpu.m,0x4002)&2047
        key=round(1789773*32768/(16*(timer+1)*7812.5))
        assert word(program,addresses['fxkeys']+2*program[note])==(key&127)+((key>>7)<<8)
        noise=word(program,off+2)-0x7b00
        assert bool(program[noise])==(code==0x16)
        if code==0x16:
            note=addresses['fxnotes']+program[noise+2]*2
            assert program[note]==96+(cpu.m[0x400e]&15)
            assert program[note+1]==cpu.m[0x400c]&15
    for slot,code in ((11,0x14),(12,0x16),(2,0x19)):
        check_attack(program,addresses,slot,code)
    jungle={f['name']:f['start']-0x7b00 for f in fragments}
    check_attack(first[0x7b00:],jungle,11,0x16)
    print('Indoor jump arcs, indoor attacks $14, $16/$17, $19 and Jungle $16/$17 verified')


def verify(project):
    base, plus = BUILD / 'base2', BUILD / 'plus'
    gt = (plus / 'contra-plus.gt1').read_bytes()
    # The loader page also contains unrelated overlay bytes after seed.
    def opening(blob):
        image = ram(blob[:-32775] + bytes([0, 2, 0]))
        return image[:0x500]+image[0x600:0x800]+image[0x7800:]
    assert opening(gt) == opening((base / 'contra-base2.gt1').read_bytes())
    info = json.loads((plus / 'contra-plus.gt1.map.json').read_text())
    bank = gt[-32768:]
    first = ram((project / 'build/contra-prefix4.gt1').read_bytes())
    seed = first[0xd200:0xda00]+first[0xf500:0xfb00]
    image = ram(gt[:-32775] + bytes([0, 2, 0]))
    staged, _ = read_stream(image, 0x800)
    assert staged[:154] == image[0x500:0x59a]
    assert staged[154:256] == image[0x7e9a:0x7f00]
    title, off = read_stream(staged, 256)
    assert len(title) == 96*120 and max(title) < 64
    assert off == info['artTailStart']
    assert staged[256:off] == first[0x900:0x800+off]
    part, stop = read_stream(staged, off, seed)
    assert stop == off + info['artTail'] <= 3324
    atlas=bytearray()
    expected=bytearray(first[0x800:0x8000])
    for start,n in [(0x32b0,1872)]+[(0x68f0+256*i,16) for i in range(8)]+[(0x70d0+256*i,48) for i in range(8)]:
        assert not any(expected[start:start+n])
        expected[start:start+n]=staged[start:start+n]
        atlas+=staged[start:start+n]
    assert staged[stop:]==expected[stop:]
    extra, stop=read_stream(atlas,0,seed+part)
    assert stop==info['atlasTail'] and not any(atlas[stop:])
    rest, pos = read_stream(bank, 768, seed+part+extra)
    program = bytearray(part+extra+rest)
    for off,header in ((0x600,256),(0x300,512)):
        assert not any(program[off:off+256])
        program[off:off+256]=bank[header:header+256]
    assert program == (plus / 'campaign-program.bin').read_bytes()
    verify_indoor(project,plus,program,first,info['fragments'])
    assert pos == word(bank, 8) - 32768
    sprites, end = read_stream(bank, pos, staged[:0x2900])
    assert sprites==read_stream(bank,pos,first[0x800:0x3100])[0]
    start, limit = info['recycled']
    assert start == 768 and limit <= end and 0x3100+len(sprites) <= 0x7c00
    cache = bytearray()
    for i in range(4):
        addr = 16 + 6*i
        m, s, a = [word(bank, addr+j)-32768 for j in (0,2,4)]
        assert m == end
        header, end = read_stream(bank, m)
        assert a == end
        art = (plus / f'campaign-art{i}.bin').read_bytes()
        cut = (header[1]-128)*256
        atlas_start=header[0]*256
        at=word(header,3)-0x800
        for j in range(0,atlas_start,2):
            cell=header[at]
            at+=1
            if cell==254:
                assert word(art,j)==0
                continue
            if cell==255:
                cell=254+header[at]
                at+=1
            assert word(art,j)==32768+atlas_start+(cell//32)*2048+(cell%32)*8
        assert at==len(header)
        data = art[cut:].ljust(header[2]*256, b'\0')
        if i < 2:
            assert start + len(cache) == s
            assert sprites[:len(data)] == data
            sprites = sprites[len(data):]
            for k in range(0,len(data),63):
                row = data[k:k+63]
                cache.append(len(row))
                cache.extend(row)
            cache.append(0)
        assert read_stream(cache, s-start)[0] == data
        atlas, end = read_stream(bank, a, header+data)
        # Independently render the four-color cells from their two-bit rows.
        offset = len(header)-3
        assert len(atlas)*2 == cut-offset
        for k in range(0,len(atlas),8):
            palette=atlas[k:k+4]
            dst=offset+(k//512)*1024+(k%512)//2
            for y,indices in enumerate(atlas[k+4:k+8]):
                row=bytes(palette[(indices>>shift)&3] for shift in (6,4,2,0))
                assert row==art[dst+256*y:dst+256*y+4], (i,k,y)
        if i < 3:
            old = (base / f'campaign-art{i}.bin').read_bytes()
            assert old[:cut] == art[:cut]
            original, updated = poses(base,i,old), poses(plus,i,art)
            if i==1:verify_waterfall(project,art,updated)
            verify_motion(project,i,updated)
            unused = {0x17,0x64} if i == 1 else {0x43,0x4a,0x61,0x62,128,133,134,136,152}
            assert (12 if i==1 else 86) in updated, 'missing death pose'
            assert original.keys()-updated.keys() == unused
            for key in original.keys()-unused:
                assert original[key] == updated[key], (i, key)
            print('Identical terrain and retained poses', i+2, len(original)-len(unused))
    assert not sprites and start+len(cache) == limit and not any(bank[end:])
    print('Verified recycled cache', len(cache), 'bank used', end, 'free', 32768-end)


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--project', type=Path, required=True)
    verify(parser.parse_args().project.resolve())
