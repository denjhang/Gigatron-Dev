"""Compare the four-stage artwork with the bonus pack and verify the handoff."""
import argparse
import json
from pathlib import Path
import runpy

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
    seed = first[0xcf00:0xd500]+first[0xf300:0xfb00]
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
    assert staged[stop:] == first[0x800+stop:0x8000]
    rest, pos = read_stream(bank, 768, seed+part)
    program = part+rest
    assert program == (plus / 'campaign-program.bin').read_bytes()
    assert pos == word(bank, 8) - 32768
    sprites, end = read_stream(bank, pos, first[0x800:0x4200])
    start, limit = info['recycled']
    assert start == 768 and limit <= end and 0x4200+len(sprites) <= 0x7c00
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
            unused = {0x64} if i == 1 else {9,0x43,0x61,0x62,128,129,133,134,136}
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
