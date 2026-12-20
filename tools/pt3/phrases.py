"""Optional PT3 phrase compiler for verified, repeat-heavy modules."""
from hashlib import sha256

# Day of Victory. Native PT3 replay on 128K7 has identical first and
# subsequent passes, position 0, no one-shots or silent enabled voices.
# Do not infer those properties for a new module from one AY trace.
MODULE = '5a1ab1fdd60057b96aa590010e5a1441e6b2f469374103b4c0f7bd4326ac72b3'
TRACE = 'd09f11cd00775d691c61f3525296189f269d1ba1dfb16389af3ba2bacffc5f5e'
SPAN = 12

# Module -> (ZXTune digest, ticks per phrase, loop tick). The intro and
# loop must both end on a phrase boundary. Only add a profile after
# comparing native playback through the second pass, including R13.
ALBUM_PHRASES = {
    # NQ, Delta's Shadow - Alien 3 (NES) Missions 5 & 6
    '473d121f41b9c8bd6d8002d5c7a45fa36ed17bfd699fb69fc2dccb61522d3a43':
        ('7eccef1f6a25cb2dc101a05fab2645b82760173e6eb58d081940f3e785d71057', 12, 0),
    # NQ, Delta's Shadow - PB2 Boss Fight
    '016c9d18c1ca5ec083fa738fd7aeade506dca583755e555d0a31cb6ab0146cb4':
        ('2f7640033f4ad25c117584ad856c8653b009e5f55f56dec1e0bb683d02eb37e0', 6, 84),
}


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
    emit_score(trace, gains, array, out, SPAN, 0)


def emit_album(files, traces, repeats, gains, array, out):
    # One dictionary per volume. All other tracks retain the native
    # decoder. Never choose by title or hard-code a playlist position.
    for i, (path, trace, repeat) in enumerate(zip(files, traces, repeats)):
        profile = ALBUM_PHRASES.get(sha256(path.read_bytes()).hexdigest())
        if profile:
            digest, span, loop = profile
            if repeat == loop and sha256(trace).hexdigest() == digest:
                emit_score(trace, gains, array, out, span, loop, i)
                return i


def emit_score(trace, gains, array, out, span, loop, track=None):
    assert len(trace) % (15*span) == 0 and loop % span == 0
    streams = columns(trace, gains)
    print('#define PT_PHRASE 1', file=out)
    if track is not None:
        print('#define PT_PHRASE_TRACK', track, file=out)
        print('#define PT_PHRASE_LOOP', 8*(loop//span), file=out)
    score = []
    for lane, stream in enumerate(streams):
        # Deduplicate both individual values and fixed-size phrases. A
        # score entry addresses eight short phrases for the three voices,
        # the shared noise mixer and the shared envelope including R13.
        values, phrases, offsets = {}, {}, []
        for start in range(0, len(stream), span):
            phrase = tuple(values.setdefault(v, len(values)) for v in stream[start:start+span])
            assert len(phrase) == span and len(values) <= 256
            offsets.append(phrases.setdefault(phrase, len(phrases)*span))
        array(f'phrase_values{lane}', [w for value in values for w in value])
        array(f'phrase_bins{lane}', [x for phrase in phrases for x in phrase], 'byte')
        score.append(offsets)
    print(f'#define PHRASE_SPAN {span}', file=out)
    print('const byte *phrase_score[] = {', file=out)
    for group in zip(*score):
        print(','.join(f'phrase_bins{lane}+{off}' for lane,off in enumerate(group))+',', file=out)
    print('0};', file=out)
    print('/* end PT_PHRASE */', file=out)
