"""Validate local PT3s and emit only original modules, labels and chip constants."""
import json
from pathlib import Path
import runpy

ROOT = Path(__file__).resolve().parents[2]
reader = runpy.run_path(str(ROOT / 'tools/pt3/inspect_pt3.py'))
CLOCK = 1_773_400


def key(freq):
    # Fold ultrasonic notes down by octaves rather than aliasing them.
    while freq > 3906.25:
        freq /= 2
    k = round(freq * 32768 / 7812.5)
    return (k & 127) | ((k >> 7) << 8)


def title(path):
    return path.stem.removeprefix('MmcM_-_').split('_(')[0].replace('_', ' ')


def albums(root, capacity):
    files = reader['corpus'](root)
    if not files:
        raise SystemExit('No PT3 files found; supply --library with the MmcM collection root')
    for path in files:
        try:
            reader['validate'](path.read_bytes())
        except ValueError as error:
            raise SystemExit(f'{path.name}: {error}') from error
    priority = ['Fret', 'di-stream nom-nom']
    first = [f for name in priority for f in files if title(f) == name]
    others = sorted((f for f in files if f not in first), key=lambda f: f.stat().st_size)
    volumes = [first]
    used = sum(f.stat().st_size for f in first)
    for f in others:
        if used + f.stat().st_size > capacity:
            break
        first.append(f)
        used += f.stat().st_size
    # Keep the largest possible first playlist, then best-fit the remaining modules.
    for f in reversed(others):
        if f in first:
            continue
        size = f.stat().st_size
        fits = [(capacity - sum(p.stat().st_size for p in vol) - size, i)
                for i, vol in enumerate(volumes) if i]
        best = min((pair for pair in fits if pair[0] >= 0), default=None)
        if best:
            volumes[best[1]].append(f)
        else:
            volumes.append([f])
    return volumes


def emit(work, files):
    with (work / 'album.h').open('w', encoding='ascii') as out:
        def array(name, values, kind='unsigned'):
            print(f'const {kind} {name}[] = {{', file=out)
            for i in range(0, len(values), 32):
                print(','.join(map(str, values[i:i+32])) + ',', file=out)
            print('};', file=out)
        array('periods', reader['ASM'])
        # Use exact divisors up to 1023, then four-period bins (< 0.2% error).
        divs = list(range(1024)) + list(range(1026, 4096, 4))
        # Fit each fragment in one 96-byte scanline tail, leaving the continuous
        # high window free for modules that use relative 16-bit pointers.
        def lookup(name, values):
            chunks = []
            for i in range(0, len(values), 48):
                chunk = f'{name}_{i}'
                array(chunk, values[i:i+48])
                # Three 16-word views avoid per-voice division by 48.
                for off in range(0, min(len(values) - i, 48), 16):
                    chunks.append(f'{chunk}+{off}')
            print('const unsigned *' + name + '[] = {', ','.join(chunks), '};', file=out)
        lookup('tone_keys', [key(CLOCK / (16 * max(p, 1))) for p in divs])
        lookup('buzz_keys', [key(CLOCK / (256 * max(p, 1))) for p in range(347)])
        array('noise_keys', [key(3600 / (1 + p / 6)) for p in range(32)])
        array('sync_keys', [key(hz) for hz in [50, 100, 25, 50]])
        gains = [0, 2, 3, 4, 5, 7, 9, 11, 14, 17, 21, 26, 32, 39, 48, 58]
        array('volume_table', [gains[(a * b + 7) // 15] for a in range(16) for b in range(16)], 'byte')
        for i, path in enumerate(files):
            array(f'track{i}', path.read_bytes(), 'byte')
        print('#define SONG_COUNT', len(files), file=out)
        print('const byte *songs[] = {', ','.join(f'track{i}' for i in range(len(files))), '};', file=out)
        labels = [json.dumps(title(f).encode('ascii', 'replace').decode()) for f in files]
        print('const char *titles[] = {', ','.join(labels), '};', file=out)
