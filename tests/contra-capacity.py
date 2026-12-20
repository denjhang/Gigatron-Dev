"""Measure the remaining four stages against the actual four-stage 128K bundle."""
import argparse
import json
from pathlib import Path
import runpy
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[1]
game = runpy.run_path(str(ROOT / 'games/contra/campaign.py'))
music = runpy.run_path(str(ROOT / 'games/contra/music.py'))
pack = game['pack']


def read_stream(data, pos, history=b''):
    # Independent reconstruction of the lengths and bounds of stored blocks.
    out = bytearray(history)
    while data[pos]:
        token = data[pos]
        pos += 1
        if token < 64:
            out.extend(data[pos:pos + token])
            pos += token
            continue
        if token < 128:
            distance = int.from_bytes(data[pos:pos + 2], 'little')
            pos += 2
            count = token - 60
        else:
            distance = 1 + 256 * (token & 7) + data[pos]
            pos += 1
            count = (token >> 3) - 13
        assert count <= distance <= len(out)
        i = len(out) - distance
        out.extend(out[i:i + count])
    return bytes(out[len(history):]), pos + 1


def score_size(rom, songs):
    # Run the score compiler's phrase pass with virtual envelope IDs.
    # Compute the envelope pool separately, without truncating at 256.
    src = bytes(0x8000) + rom[0x4010:0x8010]

    def word(i):
        return int.from_bytes(src[i:i + 2], 'little')

    heads = [word(0x88e9 + 3 * (code + i)) for code in songs for i in range(4)]
    commands = music['read_tracks'](src, heads, shared=True)
    env = {}
    for pos, cmd in commands.items():
        if cmd[0] >> 4 == 13 and len(cmd) == 4 and cmd[2] < 128:
            a = word(0x8001 + 2 * cmd[2])
            wave = src[a:src.index(255, a) + 1]
            index = env.setdefault(wave, len(env))
            commands[pos] = cmd[:2] + bytes([index, cmd[3]])
    pool = bytes([255])
    for item in sorted(env, key=len, reverse=True):
        if item not in pool:
            pool += item
    score, heads, phrases = music['pack_tracks'](commands, heads)
    return len(pack(score)), len(pool)


def compact(screens, flips):
    # Byte indices are sufficient for Snow Field. Palette-independent
    # patterns use 2 bits per pixel. Reflections are per tile definition.
    shapes, colors, cells, layouts = {}, {}, {}, {}
    order = bytearray()
    lookup = bytearray()
    for screen in screens:
        page = bytearray()
        for line in screen:
            for cell, _ in line:
                if cell not in cells:
                    options = []
                    for mode in range(4 if flips else 1):
                        mask = (7 if mode & 1 else 0) | (56 if mode & 2 else 0)
                        variant = bytes(cell[j ^ mask] for j in range(64))
                        pal = bytes(dict.fromkeys(variant))
                        assert len(pal) <= 4
                        raw = bytes(pal.index(c) for c in variant)
                        options.append((raw, pal, mode, mask))
                    raw, pal, mode, mask = min(options)
                    assert bytes(pal[raw[j ^ mask]] for j in range(64)) == cell
                    packed = bytes(sum(raw[i+j] << (2*j) for j in range(4)) for i in range(0,64,4))
                    pattern = shapes.setdefault(packed, len(shapes))
                    group = colors.setdefault(pal.ljust(4, b'\0'), len(colors))
                    assert group < 64
                    lookup.extend((pattern, group | (mode << 6)))
                    cells[cell] = len(cells)
                page.append(cells[cell])
        order.append(layouts.setdefault(bytes(page), len(layouts)))
    image = order + b''.join(layouts) + lookup + b''.join(colors) + b''.join(shapes)
    compressed = pack(image)
    assert read_stream(compressed, 0)[0] == image
    print('Snow', 'mirrored' if flips else 'indexed', 'screens', len(order),
          'unique', len(layouts), 'cells', len(cells), 'shapes', len(shapes),
          'palettes', len(colors), 'packed', len(compressed))
    return len(compressed)


def indexed(screens, blocks=None):
    # Compare the four-stage atlas representation and a map of one-byte
    # cell IDs. The latter must be expanded to BLIT addresses at load time.
    cells = {}
    ids = bytearray()
    pointers = bytearray()
    for line in sum(screens, []):
        for cell, _ in line:
            i = cells.setdefault(cell, len(cells))
            ids.append(i)
            pointers.extend((0x8000 + i//32*2048 + i%32*8).to_bytes(2, 'little'))
    unique = {}
    sequence = bytes(unique.setdefault(bytes(ids[i:i+224]),len(unique)) for i in range(0,len(ids),224))
    assert b''.join(list(unique)[i] for i in sequence) == ids
    atlas = bytearray(((len(cells)+31)//32)*2048)
    for cell, i in cells.items():
        start = i//32*2048 + i%32*8
        for y in range(8):
            atlas[start+256*y:start+256*y+8] = cell[8*y:8*y+8]
    sheet = game['indexed_art'](bytes(256)+atlas,256,len(atlas)+256)[259:]
    candidates = [pointers, ids, sequence+b''.join(unique)]
    lengths = []
    for table in candidates:
        block = table+sheet
        encoded = pack(block)
        assert read_stream(encoded, 0)[0] == block
        lengths.append(len(encoded))
    print('4x4 atlas, word / byte / deduplicated maps', lengths)
    if blocks is not None:
        blocks.append(candidates[lengths.index(min(lengths))]+sheet)
    return min(lengths)


def late_stages(rom, parts, source, room):
    # Provisional GT colors only for palette entries missing from stages 1-5.
    colors = {**game['rgb'], 1:16, 0x1b:24, 0xb:4, 4:17, 0x35:59, 3:32}
    block = game['block']
    layouts = [(i, block(source(2), f'level_{i}_header')[10:14]) for i in range(5,9)]
    maps, events = [], []
    sets = []
    for i in range(1,9):
        # Compare unmodified sprite pattern tiles, independent of palettes,
        # animation, pose tables and the eventual GT span representation.
        ppu = bytearray(0x4000)
        for code in block(source(7), f'level_{i}_graphic_data')[:-1]:
            if code != 16:  # Reversed background tiles only
                game['gfx']['decode'](parts[f'graphic_data_{code:02x}'][2], ppu)
        sets.append({bytes(ppu[j:j+16]) for j in range(0,4096,16)} - {bytes(16)})
    resident = set.union(*sets[:4])
    late = set.union(*sets[4:])
    print('Late sprite patterns, also in first four, new', len(late), len(late & resident), len(late - resident))
    for i, screens in enumerate(game['terrain'](parts, source, layouts=layouts, colors=colors), 5):
        assert len(screens) == (21,13,15,11)[i-5]
        size = indexed(screens, maps)
        count = 22 if i == 5 else len(screens)
        event = b''.join(block(source(2), f'level_{i}_enemy_screen_{n:02x}') for n in range(count))
        events.append(event)
        print('Stage, sections, terrain, events', i, len(screens), size, len(pack(event)))
    def joined(chunks):
        raw = b''.join(chunks)
        encoded = pack(raw)
        assert read_stream(encoded, 0)[0] == raw
        return len(encoded)
    terrain_bytes, event_bytes = joined(maps), joined(events)
    # Stage 7 uses Jungle. Assume a redesign retains that track for free.
    old, _ = score_size(rom, list(game['songs']))
    new, env = score_size(rom, [*game['songs'], 0x32, 0x36, 0x3a, 0x4a])
    print('Joined terrain, events, extra score incl. ending, pool', terrain_bytes, event_bytes, new-old, env)
    print('Estimated deficit excluding sprites and logic', terrain_bytes+event_bytes+new-old-room)


def test(project):
    bundle = (ROOT / 'build/contra-base2.gt1').read_bytes()
    assert bundle[-32772:-32768] == b'GTB3'
    bank = bundle[-32768:]
    assert bank[:2] == b'G3'
    first = game['ram']((project / 'build/contra-prefix4.gt1').read_bytes())
    history = first[0xd000:0xd800] + first[0xe800:0xe900] + first[0xf300:0xfa00]
    program, end = read_stream(bank, 768, history)
    assert program == (ROOT / 'build/base2/campaign-program.bin').read_bytes()
    layout = json.loads((project / 'build/contra-prefix4.gt1.map.json').read_text())
    dirty = bytearray(first)
    for part in layout['fragments']:
        if part['kind'] == 'BSS':
            for i in range(part['start'], part['end']):
                dirty[i] ^= 255
    alternate = dirty[0xd000:0xd800] + dirty[0xe800:0xe900] + dirty[0xf300:0xfa00]
    assert alternate != history
    assert read_stream(bank, 768, alternate) == (program, end)
    print('Program without / with dictionary', len(pack(program)), end - 768)
    offsets = [int.from_bytes(bank[i:i+2], 'little') - 32768 for i in range(16,34,2)]
    assert offsets[1] == offsets[7] and len(set(offsets)) == 8
    for pos in sorted(set(offsets)):
        assert pos == end
        _, end = read_stream(bank, pos)
    assert not any(bank[end:])
    room = 32768 - end
    print('Bank used / free', end, room)

    rom, parts = game['game']['cartridge'](project)
    with ZipFile(project / 'games/nes-contra-us-main.zip') as z:
        prefix, = [p[:-len('src/bank2.asm')] for p in z.namelist() if p.endswith('src/bank2.asm')]
        def source(i):
            return z.read(prefix + f'src/bank{i}.asm').decode('utf-8-sig')
        _, _, screens = game['terrain'](parts, source, True)
        events = b''.join(game['block'](source(2), f'level_5_enemy_screen_{n:02x}') for n in range(22))
        late_stages(rom, parts, source, room)
    assert len(screens) == 21
    size = min(compact(screens, False), compact(screens, True), indexed(screens))
    before, env = score_size(rom, list(game['songs']))
    after, bigger = score_size(rom, [*game['songs'], 0x32])
    print('Standalone packed score delta', after - before, 'envelope pool', env, '->', bigger)
    print('Event bytes packed', len(pack(events)))
    print('Map-only deficit', size-room, 'map + events + score deficit', size+len(pack(events))+after-before-room)
    print('Excludes new code, sprite art, envelope storage and tables.')


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--project', type=Path, required=True)
    test(parser.parse_args().project.resolve())
