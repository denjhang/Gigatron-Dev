"""Exhaust the static saw gate selector and all three-lane T/N/E combinations."""
from pathlib import Path
import runpy

core = runpy.run_path(str(Path(__file__).resolve().parents[1]/'tools/pt3/buzz_bank.py'))
harmonics = runpy.run_path(str(Path(__file__).resolve().parents[1]/'tools/pt3/harmonics.py'))
rows = core['ratio_bank']()
assert rows[0] == rows[1]
for p in range(1,347):
    u = p*16
    for t, bits in enumerate(rows[p]):
        expected = 0
        if 29 <= t < 512:
            if t == p:
                expected |= 64
            elif 5*t//2 <= u <= 17*t//2:
                n = 3
                while n*t < u-t//2:
                    n += 1
                expected |= 1 << (n-3)
        if t >= 256 and p <= 173:
            for scale, mask in ((1,1),(2,128)):
                if 32*abs(u*scale-3*t) <= t:
                    expected |= mask
        assert bits == expected, (t,p,bits,expected)
song = bytearray(b'PSG' + bytes([26]) + bytes(12))
checks = []
for shape in range(16):
    for gates in range(512):
        r = bytearray(15)
        r[11],r[13] = 37,shape
        expected = set()
        for lane,(period,gate) in enumerate([(394,'3:2'),(37,16),(100,6)]):
            flags = gates >> (3*lane)
            r[2*lane:2*lane+2] = period.to_bytes(2,'little')
            r[7] |= (not flags&1)<<lane | (not flags&2)<<(3+lane)
            r[8+lane] = 16 if flags&4 else 15
            if flags&5 == 5 and shape in (8,12):
                expected.add(gate)
        # Only rewrite the mixer and volume bits that actually changed.
        song.append(255)
        for reg in range(14):
            if gates == 0 or prev[reg] != r[reg]:
                song.extend([reg, r[reg]])
        prev = r
        if shape in (8,12) and gates & 5 == 5 and not gates & (4<<3 | 4<<6):
            checks.append((shape*512+gates, shape))
        assert core['scan'](r) == expected, (shape,gates)
        # A disabled tone is a pure envelope, not another tone gate.
        # The noise mask must never prevent an otherwise valid match.
        users = tuple(c for c in range(3) if gates & (4 << (3*c)))
        active = [bool(gates & (1 << (3*c))) for c in users]
        match = list(harmonics['states'](r, lambda *args: True))
        assert bool(match) == (shape in (8,12,14) and len(users) <= 2 and any(active))
        if match:
            (signature,period,lanes,tones), = match
            assert lanes == users and period == (74 if shape == 14 else 37)
            assert tuple(map(bool,tones)) == tuple(active)
            for idx,c in enumerate(users):
                assert signature[c+2] == (tones[idx] or 1)
print('347 x 4096 saw periods and 16 x 512 mixer states OK')

# Run the same stream through GLCC and the actual ROM.
import json
import tempfile
fixture = runpy.run_path(str(Path(__file__).with_name('pt3-settings.py')))
song.append(253)
with tempfile.TemporaryDirectory(dir=fixture['ROOT']/'build') as folder:
    dest = Path(folder)
    fixture['replay'](dest, 'mixers', {'mixers.psg':song}, '--mode','2','--loop',
                      '--trace',dest/'trace.json')
    actual = json.loads((dest/'trace.json').read_bytes())
    assert len(actual)==8192, len(actual)
    step = fixture['pack']['key'](1773400/(256*74))
    for j,shape in checks:
        assert actual[j][0] == [64,253 if shape==8 else 1,step&127,step>>8], (j,actual[j])
    print('128K7 replayed all 8192 states and checked',len(checks),'single 3:2 gates')
