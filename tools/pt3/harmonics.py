"""Compile selected PT3 tone/envelope combinations for the 64-bin GT oscillator.

Only a traced state may take the fast path. Track digests scope the listening
profiles. There are no playback timestamps or host-side register streams.
"""
from functools import lru_cache
from hashlib import sha256

RATE = 7812.5
CLOCK = 1773400
# Select groups of instruments, not every envelope of the same song.
# Arguments are shape, raw envelope divider, tone divider, simultaneous users.
PROFILES = {
    'd779b391f32c26b1c4e3': lambda s,p,t,k: k == 2 or 16*p >= 9*t,   # OFFENCE
    '4fdd0dd8e3a14893daac': lambda s,p,t,k: k == 2 or s == 14 or 16*p > 9*t,  # ! can be
    'f1dcf14a9a4d0d83d794': lambda s,p,t,k: (s == 14 and 32*p > 5*t) or (p,t) == (117,93),  # My m!nd
    # Keep the native phase scan on neighbouring 2:1 and 4:1 notes.
    '45503954c9afbad33612': lambda s,p,t,k: s == 14 and p in (28,31,93) and 32*p > 3*t,  # SCR2 13
    # HapPy ZS
    'f6f82d9540d01e67b157': lambda s,p,t,k: (s == 14 and (p,t) in ((26,209),(26,558),(35,745)))
        or (s == 8 and (t == 249 or (t >= 550 and 16*p > 3*t))),
    '1b1f5664958bb4d1b521': lambda s,p,t,k: (p == 47 and 80 <= t <= 88) or (p,t) == (53,558),  # WoW
    '53de525bc14d0d71a077': lambda s,p,t,k: s == 14 and 32*p > 7*t,  # SCR2 15
    'dbc154f36e277b464f52': lambda s,p,t,k: k == 1 and s == 12 and
        (p,t) in ((140,558),(148,558),(148,1116)),  # preserve existing A/C scans
    'd241e60bcfd8a224fbe3': lambda s,p,t,k: k == 2 or s == 14 or 16*p >= 8*t,  # W!lDJuN9
    'dbd5663fdae4919d500c': lambda s,p,t,k: s == 14 or (p,t) == (62,83),  # SCR2 14
    '8aab6be704c9efae5689': lambda s,p,t,k: (p,t) == (23,249) or 16*p > 10*t,  # K!Ss+mE
    '97d7c7d7835df33aca6d': lambda s,p,t,k: k == 2 or 1.32*t <= 16*p <= 1.68*t or 16*p >= 8*t,  # You Life
}


@lru_cache(maxsize=2048)
def tuning(period, tones):
    """Find one GT step shared by all gates. Units are 15-bit phase steps."""
    env = CLOCK * 32768 / (256 * period * RATE)
    targets = [CLOCK * 32768 / (16 * max(t,29) * RATE) if t else 0 for t in tones]
    ratios = [v/env for v in targets]
    # A single table holds at most 32 square cycles. For higher ratios
    # the envelope can wrap modulo the sample rate. E.g. with phase step
    # (sample_rate+fEnv)/3, three ramps still advance at fEnv on the DAC.
    # Prefer few ramps, low phase step and small errors in both frequencies.
    wide = max(ratios) > 32.5
    best = None
    for ramps in range(1, 17 if wide else 13):
        if ramps == 5 and not wide and best and best[0] < .035:
            break
        for wrap in range((ramps-1)//2+1 if wide or ramps > 4 else 1):
            step = round((32768*wrap+env)/ramps)
            if not 1 <= step < 16384:
                continue
            err = abs((step*ramps-32768*wrap)/env-1)
            cost = 2*err + .003*(ramps-1) + .003*wrap
            gates = []
            for target in targets:
                if not target:
                    gates.append(0)
                    continue
                def delta(n):
                    actual = abs((step*n+16384) % 32768 - 16384)
                    return abs(actual/target-1)
                n = min(range(1,33),key=delta)
                gates.append(n)
                cost += delta(n)
            val = cost,ramps,tuple(gates),step
            if best is None or val < best:
                best = val
    _,ramps,gates,step = best
    return ramps,gates,(step & 127) | ((step >> 7) << 8)


def states(stream, accept):
    for i in range(0,len(stream),15):
        r = stream[i:i+15]
        shape,p = r[13],r[11]
        if r[12] or shape not in (8,12,14) or p < 3:
            continue
        period = p * (2 if shape == 14 else 1)
        if period > 346:
            continue
        users = [c for c in range(3) if r[8+c]&16]
        if not 1 <= len(users) <= 2:
            continue
        # Zero means inactive, one means envelope with the tone disabled.
        # Do not alias a real tone divider of zero or one to either tag.
        tags = [0]*3
        for c in users:
            tags[c] = 1 if r[7]&(1<<c) else r[2*c]+256*(r[2*c+1]&15)
        if any(tags[c]<2 and not r[7]&(1<<c) for c in users):
            continue
        tones = tuple(tags[c] if tags[c]>1 else 0 for c in users)
        if any(t and accept(shape,p,t,len(users)) for t in tones):
            yield (shape,p,*tags),period,tuple(users),tones


def emit(files,traces,saw,tri,array,out):
    if not traces or len(files)!=len(traces) or len(files)>16:
        return
    entries = set()
    for song,(path,stream) in enumerate(zip(files,traces)):
        accept = PROFILES.get(sha256(path.read_bytes()).hexdigest()[:20])
        if accept:
            entries.update((song,*row) for row in states(stream,accept))
    if not entries:
        return
    curves = {}
    buckets = [[] for _ in range(64)]
    for song,(shape,p,a,b,c),period,users,tones in sorted(entries):
        ramps,gates,step = tuning(period,tones)
        wave = {8:saw[::-1],12:saw,14:tri}[shape]
        indexes = []
        for n in gates:
            samples = tuple(wave[(ramps*j)&63] if not n or (n*j+n//2)&32 else 0
                            for j in range(64))
            indexes.append(curves.setdefault(samples,len(curves)))
        if len(indexes)==1:
            indexes.append(255)
        lanes = sum((lane+1) << (8*k) for k,lane in enumerate(users))
        # pt_harmonic probes 14-byte records. Compare all four signature
        # words after hashing, then fetch lane IDs, the key and wave IDs.
        tag = p + (shape<<8) + (song<<12)
        buckets[(p+a+b+c)&63].extend([tag,a,b,c,lanes,step,indexes[0]+256*indexes[1]])
    if len(curves)>255 or len(entries)>512:
        return
    print('#define PT_HARMONICS 1',file=out)
    if any(len(users)==2 for _,_,_,users,_ in entries):
        print('#define PT_HARMONIC_PAIR 1',file=out)
    offsets,table = [],[0]
    for bucket in buckets:
        offsets.append(2*len(table) if bucket else 0)
        if bucket:
            table.extend(bucket+[0])
    array('harm_index',offsets)
    array('harm_states',table)
    names = []
    for bins,idx in curves.items():
        names.append(f'harm_curve_{idx}')
        array(names[-1],bins,'byte')
    print('const byte *harm_waves[] = {',','.join(names),'};',file=out)
    print('/* end PT_HARMONICS */',file=out)
    print('Harmonic states',len(entries),'curves',len(curves))
