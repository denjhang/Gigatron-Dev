"""Exercise isolated high T+E glides, including song changes and repeats."""
import cmath
from pathlib import Path
import runpy
import struct

root = Path(__file__).resolve().parents[1]
g = runpy.run_path(str(root / 'tools/pt3/glides.py'))
detect = g['detect']
pack = runpy.run_path(str(root / 'examples/pt3-player/pack.py'))
saw = [v for v in (0,1,1,2,3,4,5,8,10,16,22,28,36,45,53,63) for _ in range(4)]


def phrase(tones, lane=1, shape=12, p=3, mixer=56, shared=False, reset=False):
    result = bytearray()
    for t in tones:
        notes, levels = [200]*3, [15]*3
        notes[lane], levels[lane] = t, 31
        if shared:
            levels[(lane+1)%3] = 31
        result.extend(struct.pack('<3H5BH2B', *notes, 0, mixer, *levels, p, shape, reset))
    return bytes(result)


seq = [52,55,58,61,64,67]
for lane in range(3):
    for mixer in range(64):
        for shape in range(16):
            found = detect(phrase(seq,lane,shape,mixer=mixer))
            safe = shape in (8,12) and mixer & (9 << lane) == 8 << lane
            assert len(found) == (6 if safe else 0)
    assert not detect(phrase(seq,lane,shared=True))
for p in (0,1,2,6,259):
    assert not detect(phrase(seq,p=p))
assert not detect(phrase(seq,reset=True))
assert not detect(phrase([52,55,52,55,52,55]))
assert not detect(phrase(seq[::-1]))
assert not detect(phrase(seq)[:-1])
assert not detect(phrase([52])*65535)
assert not detect(phrase([46,47,48,49,50]))
assert not detect(phrase([52,54]))
silence = bytes(15)
first = detect(phrase(range(52,58)) + silence*10 + phrase([52,54]))
assert [x[0] for x in first] == [0,1,2,3,4,5,16,17]
assert len(detect(phrase(seq)+silence*32+phrase([52,55]))) == 6
assert len(detect(phrase(seq)+silence+phrase([52,55],lane=2))) == 6
second = detect(phrase([99,107,115,123,131,139],lane=2,p=5,shape=8))
buf = {}
g['emit']([first,[],second,first],[16,0,6,0],saw,pack['key'],buf.__setitem__)
assert len(buf['glide_waves']) == 12*35
assert buf['glide_loop'][0] == buf['glide_start'][0]+12
assert buf['glide_start'][1] == buf['glide_loop'][1] == 0
assert buf['glide_events'][buf['glide_loop'][2]] == 65535
for start, events in zip(buf['glide_start'], [first,[],second,first]):
    for tick, lane, shape, p, tone in events:
        t, off = buf['glide_events'][start:start+2]
        start += 2
        assert t == tick
        ch, period, key = buf['glide_waves'][off:off+3]
        assert (ch,period) == (lane+256*shape,p+256*tone)
        wave = struct.pack('<32H', *buf['glide_waves'][off+3:off+35])
        assert max(wave) <= 63
        base = ((key&127)+128*(key>>8))*7812.5/32768
        for freq in (1773400/(16*tone),1773400/(256*p)):
            k = round(freq/base)
            assert abs(k*base-freq) < 25
            coeff = sum(x*cmath.exp(-2j*cmath.pi*i*k/64) for i,x in enumerate(wave))
            assert abs(coeff)/32 > 3
    assert buf['glide_events'][start:start+2] == [65535,0]
print('PT3 isolated glides: 3072 gate combinations, spectral lines, repeats and song isolation OK')
