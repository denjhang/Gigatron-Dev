"""Compile short, isolated high T+E slides into sparse song-local cues."""


def glide_wave(period, saw, divider=3):
    """Fit the square, the shared ramp and their sidebands in 64 bins."""
    from cmath import exp, pi
    envelope = 1773400 / (256 * divider)
    square = 1773400 / (16 * period)
    # One 15-bit GT phase step drives an integer number of cycles of
    # both sources. Fit the two audible lines, including key rounding.
    quantum = 7812.5 / 32768
    choices = []
    for m in range(2, 32 if square > envelope else 25):
        n = round(m * square / envelope)
        if n == m and square != envelope:
            n += 1 if square > envelope else -1
        if not 0 < n < 32 or n == m:
            continue
        step = round((n*square + m*envelope) / ((n*n + m*m) * quantum))
        base = step * quantum
        choices.append(((n*base-square)**2 + (m*base-envelope)**2, m, n, base))
    _, m, n, base = min(choices)

    # Multiply the square gate by the exponential AY ramp in frequency
    # space. Keep the difference component even when the sum is ultrasonic.
    # Limit both the 64-bin table and the ROM's 7812.5 Hz readout.
    ramp = [sum(x * exp(-2j*pi*h*(i+.5)/64) for i,x in enumerate(saw))/64
            for h in range(4)]
    coeffs = {}
    for h in range(4):
        for g in (0,-1,1,-3,3,-5,5):
            k = h*m + g*n
            if (not h and g < 0) or not 0 < abs(k) < 32 or abs(k)*base > 3850:
                continue
            gate = .5 if not g else 1j/(pi*g)
            # The GT readout attenuates the E=3 ramp more than
            # the lower square. Equalise the two lines at the output.
            if h == 0 and g == 1:
                gate *= .86 if divider == 3 else 1
            coeffs[k] = coeffs.get(k,0) + ramp[h]*gate
    values = [2*sum((v*exp(2j*pi*k*i/64)).real for k,v in coeffs.items())
              for i in range(64)]
    # Keep the DAC offset constant between frames, leaving headroom for
    # constructive interference. A small level boost compensates for the
    # removed harmonics.
    return base, [max(0,min(63,round(25 + 1.45*x))) for x in values]


def detect(regs):
    # One ZXTune record per music tick. Never truncate a longer song to
    # 16-bit timestamps or interpret a partial trace as a completed slide.
    if len(regs) % 15 or len(regs) >= 65535*15:
        return []
    hits, run = [], []

    def finish():
        if not run:
            return
        if len(run) >= 4 and run[-1][4]-run[0][4] >= 5:
            hits.extend(run)
        elif len(run) >= 2 and hits and run[0][0]-hits[-1][0] <= 32:
            # A brief echo must reuse a verified contour on this lane.
            recent = {h[1:] for h in hits[-32:] if run[0][0]-h[0] <= 32}
            if all(x[1:] in recent for x in run):
                hits.extend(run)

    for i in range(0, len(regs), 15):
        r = regs[i:i+15]
        candidate = None
        # At E=1/2 pt_output already uses the live square.
        if r[13] in (8, 12) and not r[12] and 3 <= r[11] <= 5:
            lanes = [ch for ch in range(3) if r[8+ch] & 16]
            if len(lanes) == 1:
                ch = lanes[0]
                t = r[2*ch] + 256*(r[2*ch+1] & 15)
                if 40 <= t <= 160 and t != 16*r[11] and (r[7] & (9 << ch)) == (8 << ch):
                    candidate = (i//15, ch+1, r[13], r[11], t)
        # Require a coherent pitch trajectory. An arpeggio, a new R13
        # write, a rest or any gate/shape change breaks the phrase.
        if run:
            prev = run[-1]
            if (not candidate or r[14] or candidate[1:4] != prev[1:4]
                    or not 1 <= t-prev[4] <= 16
                    or len(run)>1 and abs(t-2*prev[4]+run[-2][4]) > 1):
                finish()
                run = []
        if candidate:
            run.append(candidate)
    finish()
    return hits


def emit(sequences, loops, saw, key, array):
    # Offsets are word indices. Keep every DEEK aligned even across a
    # 256-byte page boundary. Only complete phrases are installed.
    events, tables, seen = [65535, 0], [], {}
    if len(sequences) != len(loops):
        raise ValueError('Mismatched glide sequences and album tracks')
    starts, repeats = [], []
    for seq, loop in zip(sequences, loops):
        starts.append(len(events) if seq else 0)
        repeats.append(len(events)+2*sum(x[0] < loop for x in seq) if seq else 0)
        for tick, lane, shape, p, tone in seq:
            sig = lane, shape, p, tone
            if sig not in seen:
                freq, bins = glide_wave(tone, saw if shape == 12 else saw[::-1], p)
                seen[sig] = len(tables)
                tables.extend([lane+256*shape, p+256*tone, key(freq)])
                tables.extend(a+256*b for a,b in zip(bins[::2], bins[1::2]))
            events.extend((tick, seen[sig]))
        if seq:
            events.extend((65535, 0))
    array('glide_start', starts)
    array('glide_loop', repeats)
    array('glide_events', events)
    array('glide_waves', tables)
