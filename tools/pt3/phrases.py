"""Optional PT3 phrase compiler for verified, repeat-heavy single-song builds."""
from hashlib import sha256

# Day of Victory. Native PT3 replay on 128K7 has identical first and
# subsequent passes, position 0, no one-shots or silent enabled voices.
# Do not infer those properties for a new module from one AY trace.
MODULE = '5a1ab1fdd60057b96aa590010e5a1441e6b2f469374103b4c0f7bd4326ac72b3'
TRACE = 'd09f11cd00775d691c61f3525296189f269d1ba1dfb16389af3ba2bacffc5f5e'
SPAN = 12


def columns(trace, gains):
    """Keep the inputs of pt_buzz and pt_output. No oscillator packets."""
    streams = [[] for _ in range(8)]
    for pos in range(0, len(trace), 15):
        r = trace[pos:pos+15]
        noise = pure = env_n = 0
        for j in range(3):
            period = r[2*j] + 256*(r[2*j+1] & 15)
            level = r[8+j]
            gates = ((~r[7] >> j) & 9)*16 if level else 0
            tone = gates & 16
            amp = 63 if level & 16 else gains[level]
            gain = amp if tone else 0
            buzz = 0
            if level & 16:
                buzz = 1 if tone else 2
                gates |= 4
            if gates & 128:
                if buzz:
                    env_n += 1
                else:
                    noise += amp
                    if not tone:
                        pure += amp
                    elif period < 56:
                        noise -= amp//2
                    elif period < 112:
                        gain -= amp//4
                    else:
                        gain = (amp+1)//2
            streams[j].append((period,))
            streams[3+j].append((buzz+256*gain, gates+256*amp))
        streams[6].append((r[6]+256*noise, pure+256*env_n))
        streams[7].append((r[11]+256*r[12], r[13]+256*r[14]))
    return streams


def emit(path, trace, gains, array, out):
    if sha256(path.read_bytes()).hexdigest() != MODULE or sha256(trace).hexdigest() != TRACE:
        return
    streams = columns(trace, gains)
    print('#define PT_PHRASE 1', file=out)
    score = []
    for lane, stream in enumerate(streams):
        # Deduplicate both individual values and 12-tick phrases. A
        # score entry addresses eight short phrases for the three voices,
        # the shared noise mixer and the shared envelope including R13.
        values, phrases, offsets = {}, {}, []
        for start in range(0, len(stream), SPAN):
            phrase = tuple(values.setdefault(v, len(values)) for v in stream[start:start+SPAN])
            assert len(phrase) == SPAN and len(values) <= 256
            offsets.append(phrases.setdefault(phrase, len(phrases)*SPAN))
        array(f'phrase_values{lane}', [w for value in values for w in value])
        array(f'phrase_bins{lane}', [x for phrase in phrases for x in phrase], 'byte')
        score.append(offsets)
    print(f'#define PHRASE_SPAN {SPAN}', file=out)
    print('const byte *phrase_score[] = {', file=out)
    for group in zip(*score):
        print(','.join(f'phrase_bins{lane}+{off}' for lane,off in enumerate(group))+',', file=out)
    print('0};', file=out)
    print('/* end PT_PHRASE */', file=out)
