"""Build-time AY register analysis for PT3 wave-table selection."""
from pathlib import Path
from functools import lru_cache
import hashlib
import os
import subprocess
import tempfile

GATES = (3, 4, 5, 6, 7, 8, 16, '3:2')


def upper_gates(traces):
    """C gates over one shared rising ramp, or two ramps for 3:2."""
    ratios = set()
    for stream in traces:
        for i in range(0, len(stream), 15):
            r = stream[i:i+15]
            if r[13] != 12 or r[12] or not 3 <= r[11] <= 173:
                continue
            if not (r[8] & r[10] & 16) or r[9] & 16 or r[7] & 4:
                continue
            t = r[4] + 256*(r[5] & 15)
            unit = 16*r[11]
            if not 64 <= t < 2048:
                continue
            if not r[7] & 1:
                a = r[0] + 256*(r[1] & 15)
                if abs(a - unit//2) > 24 or abs(a-t) <= 2:
                    continue
            n = (unit + t//2)//t
            if 1 <= n <= 8 and abs(unit - n*t) <= unit//32:
                ratios.add(n)
            elif abs(2*unit - 3*t) <= unit//32:
                ratios.add(0)
    return ratios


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


def bass_locks(traces, slopes):
    """Select moving saw bass lines and precompute tune_buzz's signed drift."""
    from collections import Counter
    locks = Counter()
    changes = 0
    pair = False
    for stream in traces:
        previous = None
        for i in range(0, len(stream), 15):
            r = stream[i:i+15]
            if r[12] or r[13] not in (12, 14):
                continue
            lanes = [j for j in range(3) if r[8+j] & 16]
            tones = [r[2*j] + 256*(r[2*j+1] & 15) for j in lanes if not r[7] & (1 << j)]
            p = r[11]
            if r[13] == 14:
                if len(tones) == len(lanes) == 2:
                    high, low = sorted(tones)
                    pair |= abs(2*high-low) <= 4 and abs(low-96*p) <= low//32
                continue
            if len(tones) != 1 or len(lanes) != 1 or not 32 <= p <= 85:
                continue
            t = tones[0]
            if abs(t-48*p) <= t//32:
                # Extended bass lock, slope at the midpoint. Integer
                # division in tune_buzz truncates towards zero.
                index, anchor = 4, 48*p
                drift = int((t-anchor)*slopes[(t+anchor)//64]/4)
            elif abs(t-24*p) <= 24 or abs(t-16*p) <= 24:
                index = 10 if abs(t-24*p) <= 24 else 2
                base = (24 if index == 10 else 16)*p
                anchor = base if t >= 1024 and index == 2 else 0
                drift = int((t-base)*slopes[t//16]/(2 if index == 10 else 1))
                if abs(drift) > 128:
                    continue
            else:
                continue
            if previous is not None and previous != index:
                changes += 1
            previous = index
            locks[t, p, index, anchor, drift] += 1

    # Steady bass notes are already cached by the player. Only pay for
    # this table on repeated ratio switches involving the triple ramp.
    if changes < 16 or sum(locks.values()) < 128 or not any(k[2] == 4 for k in locks):
        return None, False
    table = [0]*256
    for (t, p, index, anchor, drift), _ in locks.most_common():
        # Match pt_buzz. Both tags are verified before using a slot.
        slot = (((t+p) >> 4) & 63)*4
        if not table[slot]:
            table[slot:slot+4] = [t, p+256*index, anchor, drift & 65535]
    return table, pair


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


# Match libzxtune's 48 kHz ClockSource for 50 Hz PT3. Each frame
# finishes one sample at the microsecond boundary, then allocates 959
# ordinary samples. Both divisions truncate to 16.16 *before* adding.
_FP = 65536
_PSG = 1773400 // 8
_FRAME = (959 * (_PSG * _FP // 48000)
          + (1000000 * _FP // 48000) * (_PSG * _FP // 1000000) // _FP)


def tone_states(regs):
    """AY tone counters at each register write, including muted oscillators."""
    counters = [0, 0, 0]
    periods = [1, 1, 1]
    carry = 0
    for i in range(0, len(regs), 15):
        row = regs[i:i+15]
        for ch in range(3):
            p = max(1, row[ch*2] | ((row[ch*2+1] & 15) << 8))
            old = periods[ch]
            # SetPeriod keeps both the flip-flop and ticks since the edge.
            # Neither R7 nor an R13 write resets a tone counter.
            counters[ch] = (counters[ch] % old + (counters[ch] >= old)*p) % (2*p)
            periods[ch] = p
        yield row, tuple(periods), tuple(counters)
        clocks, carry = divmod(carry + _FRAME, _FP)
        for ch in range(3):
            counters[ch] = (counters[ch] + clocks) % (2*periods[ch])


def _tone_step(period):
    # Same bins as pack.py's tone_keys and step_lo.
    if period >= 1024:
        period = (period & ~3) + 2
    return round(1773400 * 32768 / (16 * 7812.5 * period))


def phase_events(regs, loop=0):
    """Sparse relative phase for sustained detuned squares sharing slow E."""
    # Tick indices occupy one word. Never let long tracks alias a prior cue.
    if len(regs) // 15 >= 65535:
        return []
    # Skip counter simulation entirely for ordinary single-envelope tunes.
    if not any((regs[i] & 16) + (regs[i+1] & 16) + (regs[i+2] & 16) >= 32
               and (regs[i+3] | regs[i+4] << 8) > 173
               for i in range(8, len(regs), 15)):
        return []
    events = []
    runs = {}
    for tick, (row, tones, counts) in enumerate(tone_states(regs)):
        p = row[11] | (row[12] << 8)
        shape = row[13]
        if tick == loop:
            runs.clear()
        if shape not in (8, 10, 12, 14) or p <= (173 if shape in (10,14) else 346):
            runs.clear()
            continue
        active = [ch for ch in range(3) if row[8+ch] & 16 and not row[7] & (1 << ch)]
        pairs = {}
        for j, dst in enumerate(active):
            for src in active[:j]:
                a, b = tones[src], tones[dst]
                if not 0 < abs(a-b)*32 <= min(a,b):
                    continue
                beat = 1773400/16 * (1/b - 1/a)
                if abs(beat) > 3:
                    continue
                # Avoid retuning the follower every frame. Re-anchor only if
                # GT key rounding has accumulated 1/16 of a relative cycle.
                # A pitch slide has no sustained beat. Do not impose a
                # phase reset on each new period or on brief SFX.
                pair = src, dst, a, b
                if pair not in runs:
                    start = tick
                    delta = round(128*(counts[dst]/b - counts[src]/a)) & 255
                    first = (tick, (src+1) | ((dst+1)<<4) | (delta<<8))
                    error = (beat - (_tone_step(b)-_tone_step(a))*7812.5/32768)/50
                    last = start
                else:
                    start, first, error, last = runs[pair]
                if tick-start == 7:
                    events.append(first)
                if tick-start >= 7 and abs((tick-last)*error) >= 1/16:
                    delta = round(128*(counts[dst]/b - counts[src]/a)) & 255
                    events.append((tick, (first[1] & 255) | (delta<<8)))
                    last = tick
                pairs[pair] = start, first, error, last
                break  # one phase reference per follower
        runs = pairs
    return sorted(events)


def select(files, reader, root, *, phases=None, profile=None, traces=None):
    # The helper is linked against libzxtune, including its AYM device.
    # Use isolated jobs: two parallel volumes can contain the same PT3.
    exe = root/'build/ay-converter/ref.exe'
    if not exe.is_file() or any(f.suffix.lower() != '.pt3' for f in files):
        return set(GATES)
    env = os.environ.copy()
    env['PATH'] = env.get('MINGW_BIN', 'D:/msys64/mingw64/bin') + os.pathsep + env['PATH']
    selected = set()
    anchors, streams = [], []
    try:
        with tempfile.TemporaryDirectory() as folder:
            d = Path(folder)
            for f in files:
                data = f.read_bytes()
                song = reader['validate'](data, archive=True)
                ticks = loop = 0
                for pos, _, speed, _ in song.rows():
                    ticks += speed
                    if pos < song.loop:
                        loop += speed
                key = hashlib.sha256(data).hexdigest()[:20]
                # Opt in to a local ZXTune archive only when the source
                # bytes match. The same frame/format checks apply below.
                cache = os.environ.get('PT3_TRACE_CACHE')
                source = Path(cache) if cache else d
                if not (cache and all((source/(key+ext)).is_file()
                                      for ext in ('.pt3', '.result', '.regs'))
                        and (source/(key+'.pt3')).read_bytes() == data):
                    source = d
                    (d/(key+'.pt3')).write_bytes(data)
                    subprocess.run([exe], cwd=d, env=env, input=(key+'\n').encode(),
                                   check=True, timeout=90, stdout=subprocess.DEVNULL)
                fields = (source/(key+'.result')).read_text().split()
                buf = (source/(key+'.regs')).read_bytes()
                if (not 0 < ticks < 180000 or len(fields) != 4 or fields[3] != 'PT3'
                        or list(map(int, fields[:2])) != [ticks,ticks]
                        or len(buf) != 15*int(fields[2]) or len(buf) < ticks*15):
                    raise ValueError(f'incomplete ZXTune trace for {f.name}')
                trace = buf[:ticks*15]
                selected.update(scan(trace))
                if traces is not None:
                    streams.append(trace)
                if profile is not None and len(files)==1:
                    profile[key] = trace
                if phases is not None:
                    anchors.append(phase_events(trace, loop))
    except (OSError, ValueError, subprocess.SubprocessError) as err:
        print('Using complete AY gate bank', err)
        return set(GATES)
    if traces is not None:
        traces.extend(streams)
    if phases is not None:
        phases.extend(anchors)
    print('ZXTune AY gates', [g for g in GATES if g in selected])
    return selected
