"""Build-time AY register analysis for PT3 wave-table selection."""
from pathlib import Path
from functools import lru_cache
import hashlib
import os
import subprocess
import tempfile

GATES = (3, 4, 5, 6, 7, 8, 16, '3:2')


def classify(t, p):
    # R11/R12 zero is one. Slow envelopes and one-shots never use
    # these static gates. Keep both choices if routing depends on peers.
    if not 1 <= p <= 346:
        return
    unit = p * 16
    if p <= 173 and t >= 256:
        if abs(3*t-unit) <= t//32:
            yield 3
        if abs(3*t-2*unit) <= t//32:
            yield '3:2'
    if 29 <= t < 512:
        if t == p:
            yield 16
        elif 2*t + t//2 <= unit <= 8*t + t//2:
            yield max(3, (unit - t//2 + t-1)//t)


@lru_cache(maxsize=1)
def ratio_bank():
    # All 12-bit tone periods. E=0 aliases 1. E>346 takes the slow
    # path and all non-saw shapes are independent of these eight tables.
    bits = {gate: 1 << i for i, gate in enumerate(GATES)}
    rows = [bytes(4096)]
    for p in range(1, 347):
        row = bytearray(4096)
        for t in range(4096):
            for gate in classify(t, p):
                row[t] |= bits[gate]
        rows.append(bytes(row))
    rows[0] = rows[1]
    return tuple(rows)


def scan(regs):
    bank = ratio_bank()
    used = 0
    for i in range(0, len(regs), 15):
        r = regs[i:i+15]
        period = r[11] + 256*r[12]
        if r[13] not in (8, 12) or period >= len(bank):
            continue
        for ch in range(3):
            if r[8+ch] & 16 and not r[7] & (1 << ch):
                tone = r[2*ch] + 256*(r[2*ch+1] & 15)
                used |= bank[period][tone]
    return {gate for i, gate in enumerate(GATES) if used & (1 << i)}


def select(files, reader, root):
    # The helper is linked against libzxtune, including its AYM device.
    # Use isolated jobs: two parallel volumes can contain the same PT3.
    exe = root/'build/ay-converter/ref.exe'
    if not exe.is_file() or any(f.suffix.lower() != '.pt3' for f in files):
        return set(GATES)
    env = os.environ.copy()
    env['PATH'] = env.get('MINGW_BIN', 'D:/msys64/mingw64/bin') + os.pathsep + env['PATH']
    selected = set()
    try:
        with tempfile.TemporaryDirectory() as folder:
            d = Path(folder)
            for f in files:
                data = f.read_bytes()
                song = reader['validate'](data, archive=True)
                ticks = sum(speed for _, _, speed, _ in song.rows())
                key = hashlib.sha256(data).hexdigest()[:20]
                (d/(key+'.pt3')).write_bytes(data)
                subprocess.run([exe], cwd=d, env=env, input=(key+'\n').encode(),
                               check=True, timeout=90, stdout=subprocess.DEVNULL)
                fields = (d/(key+'.result')).read_text().split()
                buf = (d/(key+'.regs')).read_bytes()
                if (not 0 < ticks < 180000 or len(fields) != 4 or fields[3] != 'PT3'
                        or list(map(int, fields[:2])) != [ticks,ticks]
                        or len(buf) != 15*int(fields[2]) or len(buf) < ticks*15):
                    raise ValueError(f'incomplete ZXTune trace for {f.name}')
                selected.update(scan(buf[:ticks*15]))
    except (OSError, ValueError, subprocess.SubprocessError) as err:
        print('Using complete AY gate bank', err)
        return set(GATES)
    print('ZXTune AY gates', [g for g in GATES if g in selected])
    return selected
