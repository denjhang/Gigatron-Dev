"""Check the two moving spectral components without requiring a PT3 file."""
import cmath
import runpy
import struct
from pathlib import Path

root = Path(__file__).resolve().parents[1]
profile = runpy.run_path(str(root / 'tools/pt3/astra.py'))
pack = runpy.run_path(str(root / 'examples/pt3-player/pack.py'))
saw = [v for v in (0,1,1,2,3,4,5,8,10,16,22,28,36,45,53,63) for _ in range(4)]
tables = {}


def emit(name, values, kind=None):
    tables[name] = values


def row(tone, mixer=16, shape=12, a=15):
    return struct.pack('<3H5BH2B', 100, tone, 180, 0, mixer, a, 31, 15, 3, shape, 0)


# Verify a descending sweep with the other lanes using noise. Repeated
# periods share data, while other shapes and simultaneous envelopes do not
# allocate a single-lane table.
periods = sorted(set(range(52, 58)) | set(range(52, 122, 3)))
regs = b''.join(map(row, periods))*4
regs += row(59, mixer=18) + row(60, shape=14) + row(62, a=31)
wave = runpy.run_path(str(root / 'tools/pt3/glides.py'))['glide_wave']
profile['glides'](regs, saw, pack['key'], emit, wave)
bank = tables['glide_tables']
offsets = tables['glide_offsets']
assert len(bank) == 2+66*len(periods)
assert [i+52 for i,p in enumerate(offsets) if p] == periods
last = 9999
for t in periods:
    pos = offsets[t-52]
    base = (bank[pos]+128*bank[pos+1])*7812.5/32768
    wave = bank[pos+2:pos+66]
    assert len(wave)==64 and min(wave)>=0 and max(wave)<=63
    peaks = []
    for freq in (1773400/(16*t), 1773400/(256*3)):
        harmonic = round(freq/base)
        assert abs(harmonic*base-freq) < 24, (t, freq, harmonic*base)
        line = sum(v*cmath.exp(-2j*cmath.pi*harmonic*i/64) for i,v in enumerate(wave))
        peaks.append(abs(line)/32)
    assert min(peaks) > 4 and 0.55 < peaks[0]/peaks[1] < 1.6, (t, peaks)
    current = round(1773400/(16*t)/base)*base
    assert current < last
    last = current
print('Add Astra: 28 descending pitches retain both tone and envelope')
