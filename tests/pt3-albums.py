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


def reference(course, skip, high):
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
                        # One-shot shapes 4..7 rise from zero. After crossing
                        # either endpoint, hold at zero until the next trigger.
                        level += steps if rising else -steps
                        if not 0 <= level <= 31:
                            level = 0
                            rising = False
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
                        hz = (2 if high else 1) * 1773400 / (divisor * max(player.env_period, 1))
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


def psg_reference(data, skip, high):
    # Parse the original log, not the packed GT1 stream. Compare all four
    # voices, including noise, muted gates and repeated envelope triggers.
    assert data[:4] == b'PSG'
    regs = bytearray(14)
    gains = [0, 2, 3, 4, 5, 7, 9, 11, 14, 17, 21, 26, 32, 39, 48, 58]
    digest = hashlib.sha256()
    count = buzz = slow = level = phase = 0
    step = 1
    i = 16
    while i < len(data) and data[i] != 253:
        assert data[i] == 255
        i += 1
        while i < len(data) and data[i] < 14:
            reg, val = data[i:i+2]
            regs[reg] = val
            i += 2
            if reg == 13:
                phase = 0
                step = 1 if val & 4 else -1
                level = 0 if step > 0 else 31
        count += 1
        p = max(1, regs[11] + 256 * regs[12])
        triangle = regs[13] in (10, 14)
        cycle = p * (2 if triangle else 1)
        if any(v & 16 for v in regs[8:11]) and cycle > 173:
            if cycle <= 288:
                level = 24
            else:
                steps, phase = divmod(phase + 4433, p)
                for _ in range(steps):
                    if triangle and not 0 <= level + step <= 31:
                        step = -step
                    else:
                        level = (level + step) % 32
        if count <= skip:
            continue
        used = False
        noise = 0
        for v in range(3):
            vol = regs[8+v]
            env = vol & 16
            gain = 38 if env else gains[vol & 15]
            if not regs[7] & (8 << v):
                noise = max(noise, gain)
            if env and cycle <= 173:
                gain = 0 if used else 55
                wave = 3
                freq = 1773400 * (1 + high) / (512 * cycle)
                used = True
            else:
                wave = 2
                if env:
                    gain = 2 * level
                    slow += 1
                if regs[7] & (1 << v):
                    gain = 0
                tone = max(1, regs[2*v] + 256 * (regs[2*v+1] & 15))
                freq = 1773400 / (16 * (tone if tone < 1024 else tone // 4 * 4 + 2))
            digest.update(struct.pack('<BBH', 127-gain, wave, PACK['key'](freq) if gain else 0))
        buzz += used
        key = PACK['key'](3600 / (1 + (regs[6] & 31) / 6)) if noise else 0
        digest.update(struct.pack('<BBH', 127-noise, 0, key))
    return count, buzz, slow, digest.hexdigest()


def check(job):
    file, index, module, mode = job
    # The legacy digest describes a single saw oscillator at the high setting.
    command = ['node', 'tests/pt3-replay.mjs', '--gt1', str(file), '--song', str(index), '--classic', '--high', '--loop', '--summary']
    if mode is not None:
        command.extend(['--mode', str(mode)])
    run = subprocess.run(command, cwd=ROOT, text=True, stdout=subprocess.PIPE)
    if run.returncode:
        print(f'{file.name} #{index} {module.name}: replay failed', flush=True)
        return False
    result = json.loads(run.stdout.splitlines()[-1])
    data = module.read_bytes()
    if module.suffix.lower() == '.psg':
        count, buzz, slow, expected = psg_reference(data, result['initialTicks'], result['high'])
        match = result['registerHash'] == expected
    else:
        count, buzz, slow, expected = reference(REF['validate'](data), result['initialTicks'], result['high'])
        match = result['pitchHash'] == expected
    ticks = result['count'] + result['initialTicks']
    rate = result['count'] * 31250 / (521 * result['frames'])
    print(f'{file.name} #{index} {PACK["title"](module)} (mode {result["mode"]}): '
          f'{ticks}/{count} ticks, {rate:.3f} Hz, '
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
    parser.add_argument('--mode', type=int, choices=range(4), help='override the GT1 display mode after setup')
    parser.add_argument('--pator', action='store_true', help='test the standalone Pator selection')
    parser.add_argument('--jobs', type=int, default=2)
    parser.add_argument('--first', type=int, help='check just the first N tracks')
    args = parser.parse_args()
    tasks = []
    prefix = 'pator' if args.pator else 'pt3'
    volumes = PACK['pator'](args.library) if args.pator else PACK['albums'](args.library, PACK['MODULE_BUDGET'])
    for i, volume in enumerate(volumes, 1):
        filename = f'{prefix}.gt1' if i == 1 else f'{prefix}-{i:02d}.gt1'
        for j, path in enumerate(volume, 1):
            tasks.append((args.build.resolve() / filename, j, path, args.mode))
    with ThreadPoolExecutor(args.jobs) as pool:
        ok = list(pool.map(check, tasks[:args.first]))
    print(f'{sum(ok)}/{len(ok)} passed')
    raise SystemExit(0 if all(ok) else 1)
