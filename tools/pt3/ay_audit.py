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


def gate_reason(d, t, max_steps=1):
    """WT AUTO eligibility before build latency. One bin is the a1b5804 baseline."""
    if t < 64 or t >= 4096:
        return 'range'
    unit = 16*d
    double = t < unit - unit//4
    n = min(8, max(1, (t+unit//2-1)//unit))
    delta = t - (unit//2 if double else unit*n)
    if abs(delta) > 24:
        return 'ratio'
    slope = min(255, round(16*4096*pack['CLOCK']/(256*50*(16*(t>>4)+8)**2)))
    drift = abs(delta)*slope // (2 if double else 1)
    if drift > 64*max_steps:
        return 'drift'
    return 'eligible'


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
            if d <= 346:
                if len(env) > 1:
                    c['fast_shared'] += 1
                if env[0][1]:
                    reason = gate_reason(d, env[0][3])
                    c['wt_'+reason] += 1
                    if gate_reason(d, env[0][3], 2) == 'eligible':
                        c['two_bin_eligible'] += 1
                    if reason == 'drift':
                        for steps in (2, 4, 8):
                            if gate_reason(d, env[0][3], steps) == 'eligible':
                                c[f'drift_within_{steps}'] += 1
                else:
                    c['wt_no_tone'] += 1
                    if any(v[1] for v in env[1:]):
                        c['secondary_tone'] += 1
            elif d <= 692:
                c['slow_10_20hz'] += 1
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
