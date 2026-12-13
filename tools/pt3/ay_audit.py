"""Count AY features in the first pass of the packed PT3 and PSG tracks."""
from collections import Counter
from pathlib import Path
import json
import runpy
import sys

ROOT = Path(__file__).resolve().parents[2]
DEMO = ROOT / 'examples/pt3-player'
pack = runpy.run_path(str(DEMO / 'pack.py'))
reader = pack['reader']
frames = runpy.run_path(str(DEMO / 'ay_extra.py'))['_frames']


def stream(path):
    data = path.read_bytes()
    if path.suffix.lower() == '.psg':
        r = bytearray(14)
        for mask, block in frames(data):
            vals = iter(block)
            for i in range(14):
                if mask & (1 << i):
                    r[i] = next(vals)
            yield r[13], r[11]+256*r[12], bool(mask & 8192), [
                (r[8+i], not r[7] & (1 << i), not r[7] & (8 << i),
                 r[2*i]+256*(r[2*i+1] & 15)) for i in range(3)]
    else:
        song = reader['validate'](data)
        player = reader['Player'](song)
        for _, row, speed, cells in song.rows():
            player.begin_row(row, cells)
            write = any(c and c.envelope and c.envelope[0] for c in cells)
            for tick in range(speed):
                player.tick()
                yield player.shape, player.env_period, write and tick == 0, [
                    (v.amplitude, v.tone, v.noise, v.period) for v in player.voices]


def audit(path):
    c = Counter()
    last = None
    for shape, period, write, voices in stream(path):
        c['ticks'] += 1
        if write:
            c['trigger'] += 1
            if shape == last:
                c['same_shape_trigger'] += 1
            last = shape
        active = [v for v in voices if v[0]]
        if any(n for _, _, n, _ in active):
            c['noise'] += 1
        if any(n and t for _, t, n, _ in active):
            c['tone_and_noise'] += 1
        if any(t and p < 29 for _, t, _, p in active):
            c['above_nyquist'] += 1
        env = [v for v in active if v[0] & 16]
        if not env:
            continue
        c['env'] += 1
        c[f'shape_{shape:X}'] += 1
        if len(env) > 1:
            c['multi_env'] += 1
        if any(v[2] for v in env):
            c['env_noise'] += 1
        if any(v[1] for v in env):
            c['env_tone'] += 1
        if shape not in (8, 10, 12, 14):
            c['oneshot'] += 1
        else:
            d = max(1, period) * (2 if shape in (10, 14) else 1)
            if d > 346:
                c['auto_slow'] += 1
            elif d > 288:
                c['extended'] += 1
            c['fast' if d <= 173 else 'transition' if d <= 288 else 'slow'] += 1
    return c


if __name__ == '__main__':
    root = Path(sys.argv[1]) if len(sys.argv)>1 else Path((ROOT/'.local/pt3-library.txt').read_text(encoding='utf-8-sig').strip())
    pator = Path(sys.argv[2]) if len(sys.argv)>2 else root.parent/'pator'
    songs = {}
    for prefix, volumes in [('pt3', pack['albums'](root, pack['MODULE_BUDGET'])), ('pator', pack['pator'](pator))]:
        for volume, paths in enumerate(volumes, 1):
            for index, path in enumerate(paths, 1):
                songs[f"{prefix}-{volume:02d}/{index} {pack['title'](path)}"] = audit(path)
    print(json.dumps(dict(total=sum(songs.values(), Counter()), songs=songs), indent=2))
