"""Exercise gain and native PT3 loop points through real button presses on 128K7."""
import json
from pathlib import Path
import runpy
import shutil
import struct
import subprocess
import tempfile
from hashlib import sha256
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
DEMO = ROOT / 'examples/pt3-player'
build = runpy.run_path(str(ROOT / 'scripts/build.py'))
pack = runpy.run_path(str(DEMO / 'pack.py'))


def module(note):
    # Two identical two-second positions, looping back to the second.
    data = bytearray(210)
    data[:14] = b'ProTracker 3.6'
    struct.pack_into('<5BH', data, 98, 32, 2, 5, 2, 1, 204)
    data[201:204] = bytes([0, 0, 255])
    struct.pack_into('<3H', data, 204, 210, 210, 210)
    data.extend([0xb1, 1, 0xf0, 2, note] + [0xd0]*19 + [0])
    struct.pack_into('<H', data, 107, len(data))
    data.extend([0, 1, 1, 0x8f, 0, 0])
    struct.pack_into('<H', data, 169, len(data))
    data.extend([0, 1, 0])
    return data


def instrument_fixture():
    # Start in the zero-offset path, then store tone, N and E offsets.
    # A new note resets them. Effect 01 must take the generic slide path.
    data = module(0x70)[:210]
    data.extend([0xb1, 1, 0xf0, 2, 0xbc, 0, 35, 0x70, 0xd0, 0xd0,
                 0x60, 0xd0, 0xd0, 1, 0x71, 1, 2, 0, 0xd0, 0xc0,
                 0xb0, 0x74] + [0xd0]*10 + [0])
    struct.pack_into('<H', data, 107, len(data))
    # Transient N/E and tone deltas must leave the next row unchanged.
    # Store a tone offset once, reuse it, then cross the signed boundary.
    lines = [(0x80, 0x8f, 0), (1, 0x0f, 0), (0xc0, 0x8e, 0),
             (3, 0x0f, -5), (62, 0x8f, 1), (1, 0x8f, 0),
             (1, 0xcf, 32767), (1, 0x8f, -3), (1, 0xcf, 4),
             (0, 0x0f, 0), (1, 0x9f, 0), (1, 0xcf, 3),
             (5, 0x2c, 0), (4, 0xac, 0), (1, 0x8d, 0)]
    data.extend([0, len(lines)])
    for flags, level, delta in lines:
        data.extend(struct.pack('<BBh', flags, level, delta))
    struct.pack_into('<H', data, 169, len(data))
    data.extend([0, 5, 0, 7, 0xf9, 0x80, 0x7f])
    return data


def compare_instruments(dest):
    # Compact builds retain the generic instrument decoder.
    outputs = []
    for compact in (False, True):
        name = 'instrument' + str(int(compact))
        live, trace = dest/(name+'.live'), dest/(name+'.json')
        replay(dest, name, {'instrument.pt3': instrument_fixture()},
               '--loop', '--mode', '2', '--visual', '--live', live, '--trace', trace,
               compact=compact)
        packets = json.loads(trace.read_bytes())
        for tick in packets:
            tick[3][1] &= 3  # Only the noise permutation uses frameCount.
        assert len(packets) == 200 and len(live.read_bytes()) == 200*16
        outputs.append((live.read_bytes(), packets))
    assert outputs[0] == outputs[1], 'PT3 instrument fast path changed an AY packet'
    print('Ornaments, volume slides, noise, envelope and accumulated offsets OK')


def replay(dest, name, items, *args, compact=False):
    work = dest / name
    work.mkdir()
    files = []
    for filename, data in items.items():
        path = work / filename
        path.write_bytes(data)
        files.append(path)
    pack['emit'](work, files)
    sources = ['player.c', 'pt3.s', 'display.c', 'video.s']
    if files[0].suffix == '.psg':
        sources.append('ay_extra.c')
    for source in sources + ['voice.h']:
        shutil.copyfile(DEMO/source, work/source)
    shutil.copyfile(ROOT/'sdk/audio/sound.s', work/'sound.s')
    compile_gt1 = build['compile_gt1']
    compile_gt1.__globals__['BUILD'] = dest
    opts = ['-DPT_SMALL_KEYS', '--option=pt_small_keys'] if compact else []
    compile_gt1(build['GLCC']/'lib/gigatron-lcc/glcc', work, name, None,
                sources + ['sound.s'] + opts, tracks=[f.stem for f in files])
    subprocess.run(['node', 'tests/pt3-replay.mjs', '--gt1', dest/(name+'.gt1'), *args],
                   cwd=ROOT, check=True, stdout=subprocess.DEVNULL)


def compare_duets(dest, header):
    # GoAdReAM: two T+E users, with a third lane alternating between
    # silence and noise. Vary voice order so this cannot depend on A/B/C.
    song = bytearray(header)
    cases = []
    for low, high in [(0,1), (1,0), (0,2), (2,0), (1,2), (2,1)]:
        drum = 3-low-high
        for bass, env, cycles, shape in [(788,149,1,8), (394,37,2,8),
                                         (331,31,2,12), (394,74,1,12)]:
            for noisy, tone in enumerate((50,56,62)):
                regs = {7: 56 | (1<<drum), 8+low:16, 8+high:16, 8+drum:0,
                        6:4, 11:env, 12:0}
                if not noisy:
                    regs[13] = shape
                if noisy == 1:
                    regs[7] ^= 8<<drum
                    regs[8+drum] = 10
                for lane, period in [(low,bass), (high,tone)]:
                    regs[2*lane], regs[2*lane+1] = period%256, period//256
                song.append(255)
                for r,v in sorted(regs.items()):
                    song.extend([r,v])
                cases.append((low,high,env*cycles,shape,tone,noisy==1))
    # Away from a harmonic the two square pitches must survive. OSC4
    # carries the common ramp only while it is free.
    for tone,env,noise in [(50,42,False),(56,45,True),(62,48,False),(278,156,False)]:
        song.extend([255,0,tone%256,1,tone//256,4,20,5,3,6,4,7,42 if noise else 58,
                     8,16,9,10 if noise else 0,10,16,11,env,12,0,13,8])
        cases.append((2,0,env,None,tone,noise))
    song.append(253)
    def step(div):
        k = pack['key'](pack['CLOCK']/(16*div))
        return [k&127,k>>8]
    for compact in (False,True):
        name = 'duet'+str(int(compact))
        path = dest/(name+'.json')
        replay(dest,name,{'duet.psg':song},'--loop','--trace',path,compact=compact)
        rows = json.loads(path.read_bytes())
        assert len(rows) == len(cases)
        for j,(low,high,div,shape,tone,noise) in enumerate(cases):
            row = rows[j]
            if noise:
                assert row[3][0] == 127-26 and not row[3][1]&3, (j,row)
            if shape:
                assert row[low] == [64,253 if shape==8 else 1,*step(16*div)], (j,row)
                if not noise:
                    assert row[3][0] == 127, (j,row)
            elif not noise:
                assert row[low][1] == 2 and row[low][2:] == step(788), (j,row)
                assert row[3] == [90,255,*step(16*div)], (j,row)
            else:
                continue
            assert row[high] == [107,2,*step(tone)], (j,row)
    print('Wide shared saw duets, 3:1 and 3:2 gates and OSC4 noise priority OK')


def compare_upper_gates(dest, header):
    # Actual AY divisors from a two-gate bass and the transitions to/from
    # an ungated ramp. Include a non-harmonic C and a single-voice exit.
    cases = [(418,209,52,4), (0,209,52,4), (0,836,105,2),
             (1053,703,132,3), (527,703,66,0), (527,176,66,6),
             (332,83,41,8), (0,664,41,1), (418,700,52,None)]
    trace, song = bytearray(), bytearray(header)
    for a,c,p,_ in cases:
        r = bytearray(15)
        struct.pack_into('<3H', r, 0, a, 240, c)
        r[6:14] = bytes([5,40 if a else 41,16,10,16,p,0,12])
        trace.extend(r)
        song.append(255)
        for reg in range(14):
            song.extend([reg,r[reg]])
    song.extend([255,7,57,10,0,253])
    bank = pack['buzz_bank']
    def select(*args, traces, **kwargs):
        traces.append(trace)
        return set()
    assert bank['upper_gates']([trace]) == {0,1,2,3,4,6,8}
    path = dest/'upper.json'
    with patch.dict(bank, select=select):
        replay(dest, 'upper', {'upper.psg':song}, '--loop', '--trace',path)
    rows = json.loads(path.read_bytes())
    assert len(rows) == len(cases)+1
    for row,(_,_,p,n) in zip(rows, cases):
        assert row[3][0] < 127 and row[3][1]&3 == 0
        if n is None:
            assert row[2][:2] == [103,2], row
            continue
        for lane,period in [(0,p),(2,p if n else 2*p)]:
            k = pack['key'](pack['CLOCK']/(256*period))
            assert row[lane] == [64,lane+1,k&127,k>>8], row
    assert rows[-1][2][0] == 127
    print('Shared rising envelope, independent C gates, 3:2 and release OK')


def compare_harmonics(dest, header):
    # Keep OSC4 busy throughout. A pure envelope must not inherit a peer's
    # gate when the two users change lanes or one of them drops out.
    h = pack['harmonics']
    song, trace = bytearray(header), bytearray()
    cases = [(12,186,(1,93,0)), (12,186,(1,93,0)), (8,52,(0,1,52)),
             (14,105,(1,0,26)), (8,53,(0,0,558)), (12,52,(139,0,1))]
    for shape,period,tags in cases:
        row = bytearray(15)
        row[6:8] = bytes([5,7])
        for c,tag in enumerate(tags):
            if tag:
                row[8+c] = 16
            if tag > 1:
                row[7] ^= 1 << c
                struct.pack_into('<H',row,c*2,tag)
        row[11],row[13] = period,shape
        trace.extend(row)
        song.append(255)
        for reg in range(14):
            song.extend([reg,row[reg]])
    song.extend([255,7,56,8,15,9,15,10,15,253])
    def select(*args, traces, **kwargs):
        traces.append(trace)
        return set()
    key = sha256(song).hexdigest()[:20]
    accept = lambda *args: True
    path = dest/'harmonics.json'
    with patch.dict(pack['buzz_bank'], select=select), patch.dict(h['PROFILES'], {key:accept}):
        replay(dest, 'harmonics', {'harmonics.psg':song}, '--loop','--trace',path)
    rows = json.loads(path.read_bytes())
    states = list(h['states'](trace,accept))
    assert len(states) == len(cases) == len(rows)-1
    assert h['tuning'](53,(558,))[:2] == (2,(3,))
    for row,(signature,period,users,tones) in zip(rows,states):
        ramps,gates,step = h['tuning'](period,tones)
        step15 = (step & 127) + 128*(step >> 8)
        def freq(n):
            return abs((n*step15+16384)%32768-16384)*7812.5/32768
        assert abs(freq(ramps)*256*period/pack['CLOCK']-1) < .02
        for idx,c in enumerate(users):
            assert row[c] == [64,1+idx*2,step&127,step>>8], (signature,row)
            if tones[idx]:
                assert abs(freq(gates[idx])*16*max(29,tones[idx])/pack['CLOCK']-1) < .03
        assert row[3][0] < 127 and row[3][1]&3 == 0, row
    assert all(x[1] == 2 for x in rows[-1][:3]), rows[-1]
    print('Independent A/B, B/C and A/C envelope gates, 3:2 and release OK')


def compare_bass(dest, header):
    # A register fixture exercises the same mixer as PT3 without music
    # files or a local ZXTune installation. Force both converter paths.
    song = bytearray(header)
    trace = bytearray()
    for lane in range(3):
        other = (lane+1) % 3
        for p in (42, 54, 60, 71, 80):
            t = 48*p - 24
            for n, (tone, upper) in enumerate([
                    (t,0), (t,0), (t+8,0), (12*p,0), (24*p+4,0),
                    (16*p-4,0), (t,0), (t,t//2), (t,t//3), (t,t), (t,t)]):
                r = bytearray(15)
                r[7] = 63 ^ (1<<lane)
                r[8+lane] = 16
                struct.pack_into('<H',r,2*lane,tone)
                if upper:
                    r[7] ^= 1<<other
                    r[8+other] = 16
                    struct.pack_into('<H',r,2*other,upper)
                r[11],r[13] = (p//2,14) if upper else (p,12)
                trace.extend(r)
                song.append(255)
                for reg in range(14 if n in (0,4,7) else 13):
                    song.extend([reg,r[reg]])
    song.append(253)
    bank = pack['buzz_bank']
    original = bank['select']
    results = []
    try:
        for fast in (False, True):
            def select(*args, traces, **kwargs):
                if fast:
                    traces.append(trace*2)
                return set(bank['GATES'])
            bank['select'] = select
            name = 'bass'+str(int(fast))
            path, edges = dest/(name+'.json'), dest/(name+'.edges')
            replay(dest, name, {'bass.psg':song}, '--loop', '--trace',path,'--edges',edges)
            fragments = json.loads((dest/(name+'.gt1.map.json')).read_bytes())['fragments']
            assert any(f['name']=='bass_locks' for f in fragments) == fast
            rows = json.loads(path.read_bytes())
            # The noise permutation follows the real raster, not the PT3 tick.
            results.append(([row[:3]+[row[3][:1]+row[3][2:]] for row in rows],
                            json.loads(edges.read_bytes())))
    finally:
        bank['select'] = original
    assert results[0] == results[1], 'cached bass changed the mixer or moving gate'


def compare_phrases(dest):
    # A native first track and a dictionary-backed second track. The
    # transport test crosses both boundaries and loops at tick 100.
    items = {'low.pt3': module(0x70), 'high.pt3': module(0x80)}
    key = sha256(items['high.pt3']).hexdigest()
    intro = bytes([80,0,90,0,100,0,3,56,15,15,15,0,0,0,0])
    verse = bytes([40,0,45,0,50,0,3,56,15,15,15,0,0,0,0])
    trace = intro*100 + verse*100
    profile = (sha256(trace).hexdigest(), 10, 100)

    def select(*args, traces, **kwargs):
        traces.extend([intro*200, trace])
        return set()

    profiles = pack['phrases']['ALBUM_PHRASES']
    with patch.dict(pack['buzz_bank'], select=select), patch.dict(profiles, {key: profile}):
        replay(dest, 'phrase-order', items, '--settings-test', 'order')
        meta = json.loads((dest/'phrase-order.gt1.map.json').read_bytes())
        symbols = {f['name'] for f in meta['fragments']}
        assert {'phrase_score','track0'} <= symbols and 'track1' not in symbols
        # The format badge treats a null song pointer as a PSG stream.
        header = (dest/'phrase-order/album.h').read_text(encoding='ascii')
        assert '#define track1 phrase_bins0' in header
        # Different loop or stale trace must leave the native song intact.
        for stale in [(profile[0], 10, 0), ('0'*64, 10, 100)]:
            profiles[key] = stale
            work = dest/'phrase-order'
            pack['emit'](work, [work/name for name in items])
            header = (work/'album.h').read_text(encoding='ascii')
            assert '#define PT_PHRASE ' not in header and 'const byte track1[]' in header
    print('Mixed native/phrase order, intro loop and stale profile fallback OK')


def main():
    with tempfile.TemporaryDirectory(dir=ROOT/'build') as folder:
        dest = Path(folder)
        compare_instruments(dest)
        compare_phrases(dest)
        # Position 0 lasts two seconds, then the second position
        # loops. The transition must keep ready, ticks and the PT3 clock.
        replay(dest, 'one-track', {'loop.pt3': module(0x72)}, '--loop','--visual')
        replay(dest, 'transport', {'low.pt3': module(0x70), 'high.pt3': module(0x80)},
               '--settings-test', 'order')
        for compact in (False,True):
            replay(dest, 'rate-small' if compact else 'rate',
                   {'slow.pt3': module(0x70), 'fast.pt3': module(0x80)},
                   '--settings-test', 'rate', compact=compact)
        print('50/60 Hz rate, menu pixels, pause and track changes OK')
        header = b'PSG' + bytes([26]) + bytes(12)
        compare_bass(dest,header)
        compare_duets(dest,header)
        compare_upper_gates(dest,header)
        compare_harmonics(dest,header)
        mix = bytes([255,0,40,1,0,2,29,3,0,4,13,5,0,6,4,7,24,8,15,9,15,10,15])
        replay(dest, 'mix', {'mix.psg': header + mix + bytes([255])*600 + bytes([253])},
               '--settings-test', 'gain')
        print('Order, repeat, continuous mode and both gain ranges OK')

        steady = bytes([255,0,186,1,0,2,220,3,0,4,124,5,0,7,56,8,14,9,12,10,10])
        replay(dest, 'waves', {'waves.psg': header + steady + bytes([255])*960 + bytes([253])},
               '--settings-test', 'wave')
        print('Independent wave, PWM, channel ownership and restore OK')
        # All three replacements, with alternating AY and drum priority.
        overlay = bytearray(header)
        for _ in range(10):
            for mixer, level in [(56, 10), (56, 16), (40, 10)]:
                overlay.extend([255, 0, 186, 1, 0, 2, 220, 3, 0, 4, 206, 5, 1,
                                6, 7, 7, mixer, 8, 14, 9, 12, 10, level, 11, 44, 12, 0, 13, 10])
                overlay.extend([255]*23)
        overlay.append(253)
        replay(dest, 'overlay', {'overlay.psg': overlay}, '--settings-test', 'overlay')
        print('Three selected waves, PWM, AY reclaim and drum priority OK')

        # A/C claim both envelope slots for two cycles, then release
        # them together. B keeps requesting its saw across the boundary.
        pair = bytearray(header)
        for _ in range(8):
            for level in (16, 12):
                pair.extend([255, 0, 0, 1, 4, 2, 220, 3, 0, 4, 0, 5, 2,
                             7, 56, 8, level, 9, 12, 10, level, 11, 32, 12, 0, 13, 12])
                pair.extend([255]*15)
        pair.append(253)
        replay(dest, 'pair', {'pair.psg': pair}, '--settings-test', 'pair-release')
        print('Saw restored on first tick after octave pair OK')

        # Independent A pulse, fixed B noise, C detuned triangle.
        # OSC4 must stay with B while C sweeps out of the 3:1 lock.
        trial = bytearray(header)
        for shape, t in [(10, 462), (14, 476)]:
            trial.extend([255, 0, 186, 1, 0, 4, t & 255, 5, t >> 8, 6, 7, 7, 42,
                          8, 12, 9, 10, 10, 16, 11, 44, 12, 0, 13, shape])
            trial.extend([255]*79)
        trial.extend([255, 4, 155, 5, 1, 11, 38, 13, 10])
        for period in range(39, 55):
            trial.extend([255, 11, period])
        trial.append(253)
        path = dest/'third.json'
        noise_path = dest/'noise.json'
        replay(dest, 'third', {'third.psg': trial}, '--loop', '--edges', path, '--sid', 'A',
               '--trace', noise_path, '--visual')
        packets = json.loads(noise_path.read_bytes())
        # Level 10 is 21 DAC steps, rounded to 26 at 125% noise gain.
        # wavX changes the read order only, never the volume or pitch.
        assert len(packets) == 177 and packets[0][3][2:] != [0, 0]
        for tick, (_, _, _, noise) in enumerate(packets):
            assert noise[0] == 127-26 and not (noise[1] & 3), (tick, noise)
            assert noise[2:] == packets[0][3][2:], (tick, noise)
        print('Fixed noise stays at 125% through Buzz sweeps')
        edges = json.loads(path.read_bytes())
        assert len(edges) == 177
        for start, sign in [(0, -1), (80, 1)]:
            assert edges[start] == [start, 3, 0]
            for i in range(start+1, start+80):
                assert edges[i][1] == 3
                step = sign*3*(edges[i][2]-edges[i-1][2]) % 64
                assert 0 < step < 10
        assert all(6 <= mask <= 10 for _, mask, _ in edges[162:])
        print('Three gates, both drift directions and the sliding triangle OK')

        # B is a fixed pulse, then B+noise, then a fixed pulse alongside
        # a plain envelope on A. Only B+noise must bypass PWM.
        trial = bytearray(header)
        for mixer, a_level in [(56, 15), (40, 15), (57, 16), (56, 15)]:
            trial.extend([255, 0, 180, 1, 0, 2, 250, 3, 0, 4, 200, 5, 1,
                          6, 7, 7, mixer, 8, a_level, 9, 11, 10, 15, 11, 50, 12, 0, 13, 12])
            trial.extend([255] * 79)
        trial.append(253)
        # Check the entire gain range against the unmodified square.
        # The upper two test levels also exercise saturation.
        dry_path = dest/'dry.json'
        replay(dest, 'dry', {'test.psg': trial}, '--loop', '--trace', dry_path)
        baseline = json.loads(dry_path.read_bytes())
        assert len(baseline) == 320
        for percent in (0, 100, 150, 400):
            name = f'pwm{percent}'
            path = dest/(name+'.json')
            args = [] if percent == 150 else ['--sid-gain', str(percent)]
            replay(dest, name, {'test.psg': trial}, '--loop', '--trace', path,
                   '--sid', 'B', '--visual', *args)
            trace = json.loads(path.read_bytes())
            assert len(trace) == 320
            for tick, (dry, wet) in enumerate(zip(baseline, trace)):
                if tick < 80 or tick >= 160:
                    assert dry[1][1] == 2 and wet[1][1] in (3, 127), tick
                    gain = (127-dry[1][0]) * (percent//25)
                    assert wet[1][0] == 127-min(63, (gain+2)//4), (percent,tick)
                    wet[1][:2] = dry[1][:2]
                if 160 <= tick < 240:
                    # The same ramp moved from slot 3 to slot 1. Check the
                    # exact transform, including its phase and level bits.
                    assert dry[0][1] & 3 == 3, tick
                    assert wet[0][1] == dry[0][1] ^ 2, tick
                    wet[0][1] ^= 2
                # OSC4 high phase bits shuffle independently with frameCount.
                dry[3][1] &= 3
                wet[3][1] &= 3
                assert dry == wet, (percent,tick)
        print('PWM gain, noise bypass and simultaneous AY ramp OK')

        # Step across all original tone divisors, three per tick. OSC4 is
        # muted and its shuffled noise index depends on the frame counter.
        sweep = bytearray(header)
        for p in range(1, 4096, 3):
            sweep.append(255)
            for i in range(3):
                sweep.extend([2*i, (p+i)&255, 2*i+1, (p+i)>>8])
            sweep.extend([7,56,8,15,9,15,10,15])
        sweep.append(253)
        traces = []
        for name in ('normal', 'compact'):
            path = dest/(name+'.json')
            replay(dest, name, {'sweep.psg': sweep}, '--loop', '--trace', path,
                   compact=name == 'compact')
            traces.append([tick[:3] for tick in json.loads(path.read_bytes())])
        assert len(traces[0]) == 1365 and traces[0] == traces[1]
        print('All 4095 nonzero tone divisors match on 128K7')


if __name__ == '__main__':
    main()
