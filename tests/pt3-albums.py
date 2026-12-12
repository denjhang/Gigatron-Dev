"""Compare each local GT1's first loop with the independent PT3 reader (no audio streams)."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
from pathlib import Path
import runpy
import struct
import subprocess

ROOT = Path(__file__).resolve().parents[1]
PACK = runpy.run_path(str(ROOT / 'examples/pt3-player/pack.py'))
REF = PACK['reader']


def reference(course, skip):
    # Independently derive a digest of audible tone increments. The renderer
    # bins long tone periods and transposes ultrasonic pitches by octaves.
    player = REF['Player'](course)
    digest = hashlib.sha256()
    count = buzz = slow = 0
    phase = level = 0
    rising = False
    for _, row, speed, cells in course.rows():
        player.begin_row(row, cells)
        if any(c and c.envelope and c.envelope[0] for c in cells):
            phase = 0
            rising = bool(player.shape & 4)
            level = 0 if rising else 31
        for _ in range(speed):
            sliding = player.env_slide.remaining
            player.tick()
            count += 1
            # Only silent steps affect the pitch digest. For the slow envelope
            # approximate its shape analytically, independent of the GT code.
            if not player.buzz and (sliding or any(v.amplitude & 16 for v in player.voices)):
                p = max(1, player.env_period)
                if player.shape >= 8 and p * (2 if player.shape in (10, 14) else 1) <= 288:
                    level = 24
                elif p < 70:
                    level = 0
                else:
                    steps, phase = divmod(phase + 4433, p)
                    if player.shape in (10, 14):
                        state = ((level if rising else 63 - level) + steps) % 64
                        rising = state < 32
                        level = min(state, 63 - state)
                    elif player.shape in (8, 12):
                        level = (level + steps * (1 if player.shape == 12 else -1)) % 32
                    else:
                        level = max(0, level - steps)
            if count <= skip:
                continue
            if player.buzz:
                buzz += 1
            vals = []
            used = False
            for voice in player.voices:
                hz = 0
                if voice.amplitude & 16 and player.buzz:
                    if not used:
                        divisor = 1024 if player.shape in (10, 14) else 512
                        hz = 1773400 / (divisor * max(player.env_period, 1))
                        used = True
                elif voice.tone and voice.amplitude:
                    if voice.amplitude & 16:
                        slow += 1
                    p = max(voice.period, 1)
                    if p >= 1024:
                        p = p // 4 * 4 + 2
                    if not voice.amplitude & 16 or level:
                        hz = 1773400 / (16 * p)
                while hz > 3906.25:
                    hz *= 0.5
                vals.append(round(hz * 32768 / 7812.5))
            digest.update(struct.pack('<3H', *vals))
    return count, buzz, slow, digest.hexdigest()


def check(job):
    file, index, module = job
    command = ['node', 'tests/pt3-replay.mjs', '--gt1', str(file), '--song', str(index), '--loop', '--summary']
    run = subprocess.run(command, cwd=ROOT, text=True, stdout=subprocess.PIPE)
    if run.returncode:
        print(f'{file.name} #{index} {module.name}: replay failed', flush=True)
        return False
    result = json.loads(run.stdout.splitlines()[-1])
    count, buzz, slow, expected = reference(REF['validate'](module.read_bytes()), result['initialTicks'])
    match = result['pitchHash'] == expected
    ticks = result['count'] + result['initialTicks']
    rate = result['count'] * 31250 / (521 * result['frames'])
    print(f'{file.name} #{index} {PACK["title"](module)}: {ticks}/{count} ticks, {rate:.3f} Hz, '
          f'gap {result["gapMs"]["min"]:.2f}..{result["maxGapMs"]:.2f} ms, '
          f'outside1ms {result["late"]}, decodeMax {result["decodeMs"]["max"]:.2f} ms, buzz {result["buzzTicks"]}/{buzz}, '
          f'slow {slow}, pitch {"OK" if match else "diff"}', flush=True)
    return (ticks == count and abs(rate - 50) < .1 and result['audioFrames'] > 0
            and result['buzzTicks'] == buzz and match
            and result['late'] <= count // 1000 and result['maxGapMs'] < 25)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('library', type=Path)
    parser.add_argument('--build', type=Path, default=ROOT / 'build', help='GT1 directory for before/after tests')
    parser.add_argument('--jobs', type=int, default=2)
    parser.add_argument('--first', type=int, help='check just the first N tracks')
    args = parser.parse_args()
    tasks = []
    for i, volume in enumerate(PACK['albums'](args.library, 31000), 1):
        filename = 'pt3.gt1' if i == 1 else f'pt3-{i:02d}.gt1'
        for j, path in enumerate(volume, 1):
            tasks.append((args.build.resolve() / filename, j, path))
    with ThreadPoolExecutor(args.jobs) as pool:
        ok = list(pool.map(check, tasks[:args.first]))
    print(f'{sum(ok)}/{len(ok)} passed')
    raise SystemExit(0 if all(ok) else 1)
