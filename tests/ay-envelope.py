"""Exercise all sixteen R13 shapes in the real GT1/ROM via synthetic PSG writes."""
import json
from pathlib import Path
import runpy
import shutil
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[1]
DEMO = ROOT / 'examples/pt3-player'
build = runpy.run_path(str(ROOT / 'scripts/build.py'))
pack = runpy.run_path(str(DEMO / 'pack.py'))
dac = [0,1,1,2,3,4,5,8,10,16,22,28,36,45,53,63]


def level(shape, step):
    rising = bool(shape & 4)
    if step >= 32:
        if shape in (11, 13):
            return 31
        if shape not in (8,10,12,14):
            return 0
        if shape in (10,14) and step & 32:
            rising = not rising
    return step % 32 if rising else 31-step%32


def noise(gain, pure=0):
    level = gain if gain <= 40 else 40 + (gain-40)//4
    mixed = min(63, (level+1)//2 + min(27, pure//2))
    return 127 - min(63, (mixed*6+2)//4)


def square_gain(period, gain, mixed=False):
    if period >= 40:
        return gain
    gain = (gain * (3*period + 8) + 127) // 128
    if mixed and period < 15:
        gain = (gain+3)//4
    return min(63, (gain*10+2)//4)


def main():
    expected = []
    psg = bytearray(b'PSG' + bytes([26]) + bytes(12))
    for shape in range(16):
        for period, duration in [(4434, 80), (4434, 5), (65535, 35)]:
            for tick in range(duration):
                psg.append(255)
                if not tick:
                    # A tone, B noise, shared envelope. Repeated R13 resets.
                    psg.extend([0, 200, 1, 1, 6, 4, 7, 46, 8, 16, 9, 16,
                                11, period & 255, 12, period >> 8, 13, shape])
                if tick == 9:
                    psg.extend([8, 0, 9, 0])
                if tick == 18:
                    psg.extend([8, 16, 9, 16])
                pos = tick * 8867 // (2 * period)
                expected.append((shape, period, tick, 127 if 9 <= tick < 18 else 127-dac[level(shape,pos)//2]))
    # Same generator routed to one, two and three DACs, including
    # ordinary+envelope combinations at the top of the dynamic range.
    checks = []
    for vol, level0 in [(10,21),(15,58),(16,63)]:
        for gates in range(1,4):
            for tick in range(12):
                psg.append(255)
                if not tick:
                    psg.extend([7,63 ^ (((1<<gates)-1)<<3),8,vol,9,vol,10,vol,
                                11,255,12,255,13,8])
                checks.append(noise(level0*gates, pure=level0*gates if vol != 16 else 0))
    # A silent or weak N-only lane must not boost the whole T+N bus.
    # C slides through the GT pitch ceiling as in Vision Re.
    mixed_start = len(expected) + len(checks)
    mixed_cases = [(332,0,0), (166,0,0), (83,0,0), (41,1,1), (21,15,58),
                   (55,0,0), (56,0,0), (111,0,0), (112,0,0)]
    for period,vol,pure in mixed_cases:
        psg.extend([255,4,period&255,5,period>>8,6,4,7,19,8,vol,9,0,10,13])
        checks.append(noise((21 if period < 56 else 41)+pure, pure))
    # Four sustained detunes. Each runs over a full table, advancing
    # by both one and two bins. The 2:1 case has two mirrored gates.
    cases = [(20,321), (20,319), (40,322), (40,318)]
    for period, tone in cases:
        psg.extend([255,0,tone&255,1,tone>>8,7,62,8,16,9,0,10,0,11,period,12,0,13,12])
        psg.extend([255]*95)
    # Fixed saw, square sliding through the 3:1 ratio without an R13 reset.
    psg.extend([255,0,47,1,5,7,62,8,16,11,28,12,0,13,12]+[255]*23)
    for tone in range(1339,1604,12):
        psg.extend([255,0,tone&255,1,tone>>8])
    # Hold the last detuning, exercising the cached assembly path too.
    psg.extend([255]*12)
    # Fixed B tone and optional noise, straddling the AY period cutoff.
    probes = [(p, mixed) for p in (0, 1, 8, 14, 15, 21, 28, 29, 30, 35, 39, 40, 41) for mixed in (True, False)]
    probe_start = len(expected)+len(checks)+96*len(cases)+24+len(range(1339,1604,12))+12
    for period, mixed in probes:
        psg.extend([255,2,period,3,0,6,0,7,45 if mixed else 61,8,0,9,15,10,0])
    slide = [89,90,91,92,93,97,101,104]
    for period in slide:
        psg.extend([255,2,period,3,0,7,61,9,16,11,0,12,0,13,8])
    # Cross the 6x/5x boundary during a saw slide, then test each slot.
    gates = [(35,89,8),(33,90,8),(33,91,8),(33,92,8),(33,93,8),
             (35,97,8),(33,98,8),(33,101,8),(33,102,8)]
    gates += [(4*n,64,12) for n in range(3,9)]
    for env,period,shape in gates:
        psg.extend([255,2,period,3,0,11,env,12,0,13,shape,255])
    # Spleen bass: 4 envelope cycles per square, +/-32 timer counts.
    bass = [(37,2400,12), (19,2400,14), (32,2016,12)]
    for env,tone,shape in bass:
        psg.extend([255,2,tone&255,3,tone>>8,11,env,12,0,13,shape]+[255]*11)
    # Lower/upper octave lanes in every order, changing the shared
    # envelope on entry, then leave for a plain ungated ramp.
    pairs = [(0,2,12), (2,0,10), (1,2,14), (2,1,8), (0,1,12), (1,0,12)]
    pairs = [(a,b,s,3) for a,b,s in pairs] + [(0,1,12,n) for n in range(1,9)]
    pairs = [(*pair,2) for pair in pairs]
    # Change only the upper gate at equal stride, then reverse lanes.
    pairs += [(0,1,12,8,4), (0,1,12,8,2), (1,0,8,4,4), (2,1,10,2,4),
              (1,2,14,3,4), (2,0,12,2,4), (0,2,8,4,4)]
    # Hold R11/R12 and shape while changing the required cycle count.
    pairs = [(*pair,2366) for pair in pairs]
    pairs += [(1,0,8,4,4,3832), (1,0,8,2,4,1920), (1,0,8,4,4,3832)]
    for low,high,shape,n,ratio,bass_period in pairs:
        env = round(bass_period/(16*n*(2 if shape in (10,14) else 1)))
        regs = {7:56,8:0,9:0,10:0,11:env,12:0,13:shape}
        for lane,period in [(low,bass_period),(high,round(bass_period/ratio))]:
            regs[2*lane],regs[2*lane+1],regs[8+lane] = period&255,period>>8,16
        psg.append(255)
        for reg,value in sorted(regs.items()):
            psg.extend([reg,value])
        psg.extend([255,255])
    psg.extend([255,7,63,8,16,9,0,10,0,11,49,12,0,13,12,255])
    # Three equal notes and one independent square sharing the envelope.
    psg.extend([255,0,64,1,1,2,64,3,1,4,64,5,1,7,56,8,16,9,16,10,16,11,20,12,0,13,12])
    psg.extend([255]*10+[255,4,160,5,0])
    # Vision Re B: the minimum-period triangle must survive a sliding
    # tone gate. Include both sides of the bounded ratio range.
    triangles = [(shape,period) for shape in (14,10)
                 for period in (400,399,332,332,314,278,242,206,179,144,143)]
    for shape,period in triangles:
        psg.extend([255,2,period&255,3,period>>8,7,61,8,0,9,16,10,0,11,0,12,0])
        if period == 400:
            psg.extend([13,shape])
    # Enter and leave 3:2 without R13 writes, changing both dividers.
    # Outside the windows, retain a free triangle up to the 2:1 lock.
    unlocked = [(40, 1820), (40, 1920), (41, 1968), (41, 2050), (42, 1369), (43, 2727), (44, 2816)]
    for i,(env,tone) in enumerate(unlocked):
        psg.extend([255,2,tone&255,3,tone>>8,11,env,12,0])
        if not i:
            psg.extend([13,14])
        psg.extend([255]*11)
    # Don't Think About Link: a high square slides over a much slower
    # triangle. On the middle tick noise must reclaim oscillator four.
    sweep = [(31,61), (35,45), (37,61), (39,61), (41,61), (62,61), (74,61)]
    for i,(tone,mixer) in enumerate(sweep):
        psg.extend([255,2,tone,3,0,7,mixer,11,41,12,0])
        if not i:
            psg.extend([13,14])
    # Cover every compressed bin as well as both sides of the cutoff.
    deep = [3071] + list(range(3072,4096,4)) + [4095]
    for tone in deep:
        psg.extend([255,2,tone&255,3,tone>>8,9,15])
    # MmcM short gates. Check the very first tick and repeated notes.
    # (envelope, square, shape, table divisor, wavX, mask)
    short = [(21,1989,14,2016,1,32), (21,994,14,2016,1,16),
             (23,1116,14,2208,1,16), (23,372,14,736,1,16),
             (25,395,14,800,1,16), (21,332,14,672,1,16),
             (47,2980,14,3008,1,32),
             (70,1116,12,1120,1,32), (132,132,12,2112,1,0),
             (166,166,12,2656,1,0), (0,140,8,140,253,32),
             (0,279,8,279,253,32), (1,352,12,352,1,32)]
    for env,tone,shape,*_ in short:
        psg.extend([255,2,tone&255,3,tone>>8,7,61,9,16,11,env,12,0,13,shape,255,255])
    # A slow DAC with neither gate, with an ultrasonic square, and with
    # a real tone. Exercise both WT directions and the shared phase path.
    slow = [(14,350,63,0), (10,350,61,0), (12,600,61,0),
            (8,600,63,0), (1,1488,61,0), (14,350,61,418)]
    for shape,period,mixer,tone in slow:
        psg.extend([255,2,tone&255,3,tone>>8,7,mixer,8,0,9,16,10,0,
                    11,period&255,12,period>>8,13,shape])
    psg.extend([255,7,63,8,16,9,16,10,16,11,94,12,1,13,14])
    # Elysium State and a chord with three independent carriers.
    for tones in [(2505,2507,2507), (480,640,960)]:
        psg.append(255)
        for lane,tone in enumerate(tones):
            psg.extend([2*lane,tone&255,2*lane+1,tone>>8])
        psg.extend([7,56,11,1,12,0,13,12])
    psg.extend([255]*3)
    psg.append(253)
    with tempfile.TemporaryDirectory(dir=ROOT/'build') as folder:
        work = Path(folder)
        fixture = work/'shapes.psg'
        fixture.write_bytes(psg)
        pack['emit'](work, [fixture])
        sources = ['player.c','pt3.s','display.c','video.s','ay_extra.c']
        for src in sources + ['voice.h']:
            shutil.copyfile(DEMO/src,work/src)
        shutil.copyfile(ROOT/'sdk/audio/sound.s',work/'sound.s')
        # Keep the fixture outside the program catalog.
        dest = work/'out'
        dest.mkdir()
        compile_gt1 = build['compile_gt1']
        compile_gt1.__globals__['BUILD'] = dest
        compile_gt1(build['GLCC']/'lib/gigatron-lcc/glcc',work,'shapes',None,
                    sources+['sound.s'],tracks=['Shapes'])
        trace = work/'registers.json'
        subprocess.run(['node','tests/pt3-replay.mjs','--gt1',str(dest/'shapes.gt1'),
                        '--gate-times',str(work/'times.json'),'--frames','3750','--visual','--edges',str(work/'edges.json'),'--trace',str(trace)],cwd=ROOT,check=True,
                       stdout=subprocess.DEVNULL)
        actual = json.loads(trace.read_text())
        assert len(actual) >= len(expected)+len(checks)
        for ref, channels in zip(expected,actual):
            for i in (0,3):
                value = ref[-1] if i == 0 else noise(127-ref[-1])
                assert channels[i][0] == value, (ref,i,channels)
        for value, channels in zip(checks, actual[len(expected):]):
            assert channels[3][0] == value, (value,channels)
        for i,(period,_,_) in enumerate(mixed_cases):
            pulse = actual[mixed_start+i][2]
            key = pack['key'](pack['CLOCK'] / (16*max(29, period)))
            gain = 41 if period < 56 else 31 if period < 112 else 21
            assert pulse == [127-square_gain(period,gain),2,key&127,key>>8], pulse
        for i,(period,mixed) in enumerate(probes):
            channels = actual[probe_start+i]
            pulse = channels[1]
            key = pack['key'](pack['CLOCK'] / (16*max(29, period)))
            gain = square_gain(period,58,mixed)
            assert pulse[0] == 127-gain and pulse[2:] == [key&127,key>>8], channels
            assert channels[3][0] == (noise(29) if mixed else 127), channels
        for i,period in enumerate(slide):
            pulse = actual[probe_start+len(probes)+i][1]
            k = pack['key'](pack['CLOCK'] / (16*period))
            assert pulse[0] < 127 and pulse[2:] == [k&127,k>>8], (period,pulse)
        start = probe_start + len(probes) + len(slide)
        for i,(env,period,shape) in enumerate(gates):
            n = round(16*env/period)
            k = pack['key'](pack['CLOCK'] / (16*period*n))
            for tick in (start+2*i, start+2*i+1):
                pulse = actual[tick][1]
                assert pulse == [64,253 if shape==8 else 1,k&127,k>>8], (tick,pulse)
        print('Percussion ceiling, fast-envelope slide and 3-8 gates OK')
        edges = json.loads((work/'edges.json').read_text())
        start += 2*len(gates)
        for i,(env,tone,shape) in enumerate(bass):
            tick = start + 12*i
            div = env*4*(2 if shape==14 else 1)
            k = pack['key'](pack['CLOCK'] / (256*div))
            for row in actual[tick:tick+12]:
                assert row[1] == [64,1,k&127,k>>8], (tick,row)
            phase = [e for j,m,e in edges if tick <= j < tick+12 and m==32]
            assert len(phase)==12 and phase[0]==0, phase
            direction = 1 if tone > 16*div else -1
            assert 5 <= (direction*phase[-1])%64 <= 16, phase
        start += 12*len(bass)
        for i,(low,high,shape,n,ratio,bass_period) in enumerate(pairs):
            factor = n*(2 if shape in (10,14) else 1)
            div = round(bass_period/(16*factor))*factor
            k = pack['key'](pack['CLOCK'] / (256*div))
            for j in range(start+3*i,start+3*i+3):
                for lane,slot in [(low,1),(high,3)]:
                    assert actual[j][lane] == [64,slot^(252 if shape==8 else 0),k&127,k>>8], (j,actual[j])
        assert actual[start+3*len(pairs)][0][1] == 3
        last = start+3*len(pairs)+2
        for row in actual[last:last+11]:
            assert row[0]==row[1]==row[2] and row[0][0]<127, row
        independent = actual[last+11][2]
        k = pack['key'](pack['CLOCK'] / (16*160))
        assert independent[0]<127 and independent[2:]==[k&127,k>>8], independent
        for i,(_,period) in enumerate(triangles):
            pulse = actual[last+12+i][1]
            if 144 <= period < 400:
                n = (period+16)//32
                key = pack['key'](pack['CLOCK'] / (512*n))
                assert pulse == [64,1,key&127,key>>8], (i,pulse)
            else:
                assert pulse[:2] == [89,2], (i,pulse)
        start = last + 12 + len(triangles)
        for i,(env,tone) in enumerate(unlocked):
            div = env * (4 if tone == env*64 else 6 if tone == env*48 else 2)
            mask = 32 if tone == env*64 else 16 if tone == env*48 else 0
            assert any(j==start+12*i+11 and m==mask for j,m,_ in edges), (env,tone,mask)
            k = pack['key'](pack['CLOCK'] / (256*div))
            assert actual[start+12*i+11][1] == [64,1,k&127,k>>8], (env,tone,actual[start+12*i+11])
        start += 12*len(unlocked)
        for i,(tone,mixer) in enumerate(sweep):
            _,pulse,_,aux = actual[start+i]
            k = pack['key'](pack['CLOCK'] / (16*tone))
            gain = square_gain(tone, 10 if mixer == 45 else 20)
            assert pulse == [127-gain,2,k&127,k>>8], (i,pulse)
            if mixer == 45:
                assert aux[0] == noise(38) and not aux[1]&3, aux
            else:
                k = pack['key'](pack['CLOCK'] / (256*82))
                assert aux[0] == 90 and aux[1]&1 and aux[2:] == [k&127,k>>8], aux
        for i,tone in enumerate(deep):
            k = pack['key'](pack['CLOCK'] / (16*((tone&~3)+2)))
            pulse = actual[start+len(sweep)+i][1]
            assert pulse[2:] == [k&127,k>>8], (tone,pulse,k)
        start += len(sweep) + len(deep)
        for i,(_,_,_,div,slot,mask) in enumerate(short):
            tick = start + 3*i
            key = pack['key'](pack['CLOCK'] / (16*div))
            for j in range(tick,tick+3):
                pulse = actual[j][1]
                assert pulse == [64,slot,key&127,key>>8], (i,j,pulse,key)
                assert any(k==j and m==mask for k,m,_ in edges), (i,j,mask)
        start += 3*len(short)
        for i,(shape,period,mixer,tone) in enumerate(slow):
            pulse = actual[start+i][1]
            if tone:
                assert pulse[1]==2, pulse
                continue
            key = pack['key'](pack['CLOCK'] / (256*period*(2 if shape in (10,14) else 1)))
            assert pulse == [64 if mixer==63 else 90, 253 if shape in (1,8) else 1,
                             key&127, key>>8], (shape,pulse)
        start += len(slow)
        assert actual[start][:3] == [[64,1,42,0]]*3, actual[start]
        k = pack['key'](pack['CLOCK']/256)
        assert actual[start+1][0]==[64,3,k&127,k>>8], actual[start+1]
        assert all(p[1]==2 for p in actual[start+2][:3]), actual[start+2]
        print('Pure slow envelopes, period-zero T+E and minimum saw unison OK')
        print('Short 3:1, 3:2, 16x and minimum saw gates OK')
        print('High square sweep, noise priority and deep tone keys OK')
        print('Free triangle sweep and 2:1 lock OK')
        print('Minimum-period triangle with sliding tone gate OK')
        print('Shared envelope, one- and two-octave pairs and three active lanes OK')
        print('Detuned 4:1 saw and triangle bass gates OK')
        for i, (period, tone) in enumerate(cases):
            start = len(expected)+len(checks)+96*i
            samples = [(m,e) for tick,m,e in edges if start+10 <= tick < start+96]
            assert len(samples) == 86, (period,tone,len(samples))
            direction = 1 if tone > 320 else -1
            steps = [(direction*(b-a))%64 for (_,a),(_,b) in zip(samples,samples[1:])]
            assert set(steps) == {1,2} and sum(steps) > 64, (period,tone,steps)
            assert all(m == (32 if period == 20 else 16) for m,_ in samples)
        start = len(expected)+len(checks)+96*len(cases)+24
        slide = [e for tick,m,e in edges if start <= tick < start+23 and m == 32]
        assert len(slide) == 23, slide
        speeds = [(b-a+32)%64-32 for a,b in zip(slide,slide[1:])]
        assert max(speeds[:3]) <= 3 and min(speeds[-3:]) >= 14, speeds
        times = json.loads((work/'times.json').read_text())
        # Each interval contains the previous packet's tail and the next half.
        for tick in range(start+6, start+34):
            halves = [ms for t,ms in times if t == tick]
            assert len(halves) == 2 and halves[1] > halves[0], (tick, halves)
        print('Continuous 3:1 gate sweep and two updates per fast tick OK')
        print('Forward and reverse two-bin wraps OK on both gate masks')
        print(len(checks), 'shared noise ticks OK')
        print(len(expected), 'envelope ticks OK on both tone and noise')


if __name__ == '__main__':
    main()
