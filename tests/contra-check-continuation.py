"""Compare --detail campaign replays with the supplied US cartridge's music driver."""
import argparse
import hashlib
import json
from pathlib import Path
import runpy

ROOT = Path(__file__).resolve().parents[1]
GAME = ROOT / 'games/contra'
BUILD = ROOT / 'build'
Reference = runpy.run_path(str(GAME / 'reference.py'))['Reference']
cartridge = runpy.run_path(str(GAME / 'extract.py'))['cartridge']
CODES = {1: 0x3e, 2: 0x42, 3: 0x2e, 4: 0x46, 6: 0x32}


def start_song(rom, code):
    cpu = Reference(rom, 1)
    m = cpu.m
    # The bank 7 play_sound stub calls the actual bank 1 entry.
    m[0xc16b:0xc16e] = bytes.fromhex('4c9b87')
    cpu.run(0x8712)
    cpu.run(0x879b, code)
    return cpu


def check_gun_channels(rom):
    """Isolate the original driver's APU changes from the background song."""
    for song in (0x2a, 0x3e):
        def trace(effect):
            cpu = start_song(rom, song)
            for _ in range(150):
                cpu.run(0x80d5)
            if effect:
                cpu.run(0x879b, effect)
            frames = []
            for _ in range(90):
                cpu.run(0x80d5)
                frames.append(bytes(cpu.m[0x4000:0x4010]))
            return frames

        baseline = trace(None)
        for effect in (0x0a, 0x0c, 0x12):
            changes = {i//4 for a, b in zip(baseline, trace(effect))
                       for i in range(16) if a[i] != b[i]}
            assert changes == {0, 3}, (song, effect, changes)
    print('US bank 1 gun effects changed pulse 1 and noise in Jungle and Base.')


def reference(rom, code, length):
    cpu = start_song(rom, code)
    m = cpu.m
    rows = []
    for _ in range(length):
        cpu.run(0x80d5)
        rows.append([(m[0x106+i], m[0x100+i], m[0x4000+4*i]) for i in range(4)])
    return rows


def check_climb(events):
    """Track slot reuse and kills, including kills in the spawning draw."""
    frames = [e for e in events if e[0] == 3]
    live, killed, escaped = {}, [], []
    count = 0
    # Only HP is cleared at loading. Age may still contain atlas bytes.
    old = bytes(frames[0][14])
    assert frames[0][9] == 0 and not any(old[5::8])
    caves, drops, rearmed, broken = set(), set(), set(), []
    heights, bounced = {}, set()
    start = points = frames[0][12]
    for frame in frames:
        slots = bytes(frame[14])
        before = len(killed)+len(broken)
        for i in range(0, 80, 8):
            entry = slots[i:i+8]
            kind, hp, _, age = entry[4:]
            # A new soldier can be hit immediately by a shot in flight.
            if i not in live and (hp or (age == 1 and entry != old[i:i+8])):
                live[i] = count
                count += 1
            if i in live and kind in (18, 19) and hp:
                event = live[i]
                caves.add(event)
                y = int.from_bytes(entry[2:4], 'little')
                if kind == 19:
                    assert 72 <= age < 224 and y < 1152 and y <= frame[8]+112
                    heights.setdefault(event,set()).add(y)
                    if old[i+4]==19 and age>old[i+7] and y<int.from_bytes(old[i+2:i+4],'little'):
                        bounced.add(event)
                    if old[i+7] < 72 and event in drops:
                        rearmed.add(event)
                    drops.add(event)
                elif age >= 72 and old[i+4] == 19 and y < 1152 and y <= frame[8]+112:
                    broken.append(event)
            if i in live and not hp:
                event = live.pop(i)
                x = int.from_bytes(entry[:2], 'little')
                y = int.from_bytes(entry[2:4], 'little')
                if x >= 128 or y > frame[8]+112 or (kind == 3 and y <= frame[8]):
                    if kind not in (16, 17, 18, 19):
                        escaped.append((event, kind))
                else:
                    killed.append(event)
        assert min(frame[9], 45) == count, (frame[:14], count)
        assert frame[12]-points == 10*(len(killed)+len(broken)-before), (frame[:14], killed, broken)
        points, old = frame[12], slots
        if not frame[8]:
            break
    assert count == 45 and frame[9] == 48 and not escaped and not live, (count, escaped, live)
    assert drops == caves == rearmed == {1, 4, 7, 8, 10}
    # The very lowest cave drops directly off the bottom of the level.
    assert bounced == caves-{1} and all(len(rows)>=6 for rows in heights.values())
    assert len(killed)==35 and points-start == 10*(35+len(broken))
    print('Waterfall caves', sorted(caves), 'rearmed', sorted(rearmed), 'rocks shot', broken)
    print('Waterfall events cleared', killed)


def verify(rom, traces):
    lengths = {}
    for _, trace in traces:
        for song in trace['songs']:
            code = CODES[song['idx']]
            lengths[code] = max(lengths.get(code, 0), len(song['rows']))
    originals = {code: reference(rom, code, n) for code, n in lengths.items()}
    errors = []
    for name, trace in traces:
        print(name)
        events = trace['eventsLog']
        assert {e[0] for e in events} == {2, 3, 4, 5}
        assert all(e[4] == 3 and not e[17] for e in events), 'Demo took damage'
        check_climb(events)
        print('Waterfall drops', trace['capsules'], 'caught', trace['collected'])
        assert set(trace['capsules']) == set('RMFSLB')
        assert 'S' in trace['collected']
        sprites = trace['ordnance']
        print('Indoor shots and runners', [hex(i) for i in sprites])
        assert {30, 147, 148, 149}.issubset(sprites)
        assert set(range(89, 93)).intersection(sprites)
        assert set(range(0x64, 0x68)).issubset(sprites)
        assert set(range(0x6d, 0x73)).issubset(sprites)
        clears = []
        for song in trace['songs']:
            code = CODES[song['idx']]
            rows = song['rows']
            assert rows
            if code == 0x46:
                assert len(rows) == 232 and not any(t[0] for t in originals[code][-1])
                clears.append(song['stage'])
            masked = 0
            for tick, (row, expected) in enumerate(zip(rows, originals[code])):
                masked += bool(row[16])
                for lane, (active, duration, value) in enumerate(expected):
                    if not active:
                        continue
                    left, _, volume, duty = row[lane*4:lane*4+4]
                    if (left != duration or lane < 2 and
                            (volume != value & 15 or volume and duty != value >> 6)):
                        errors.append((name, code, tick, lane, left, duration, volume, value & 15))
            print(f"Stage {song['stage']} track ${code:02x}, {len(rows)} ticks, "
                  f"tonal FX requests {masked}/{len(rows)}")
        assert clears == [2, 3, 4, 5]
    assert not errors, (len(errors), errors[:5])
    print('All active lane durations and both pre-mix pulse envelopes and duties matched.')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--project', type=Path, required=True)
    parser.add_argument('runs', nargs='+', help='place, stock, place-mate or stock-mate')
    args = parser.parse_args()
    rom, _ = cartridge(args.project.resolve())
    selected = [(name, json.loads((BUILD / 'plus' / f'detail-{name}.json').read_text()))
                for name in args.runs]
    assert all(t['gt'] == hashlib.sha256((BUILD / 'contra-plus.gt1').read_bytes()).hexdigest()
               for _, t in selected)
    check_gun_channels(rom)
    verify(rom, selected)
