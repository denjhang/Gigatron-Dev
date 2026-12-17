"""Optional single-track composite tables for Pator's Add Astra, acts 2+3."""

TRACK = '7765dd685a4736997393'


def composite(a, b, p, triangle):
    # Fit both tone gates and the shared triangle into one repeating
    # table. Keep the envelope exact and limit the carrier harmonic error.
    ratios = [32*p/t for t in (a,b)]
    def score(m):
        return sum(((max(1,round(m*r))/(m*r)-1)**2) for r in ratios) + .0006*m
    m = min(range(1, min(16,int(18/max(ratios)))+1), key=score)
    gates = [max(1,round(m*r)) for r in ratios]
    data = []
    for i in range(64):
        for g in gates:
            # Integrate partial gate bins. Center a high half-cycle on
            # the first envelope peak to retain energy near unison.
            acc = 0
            for j in range(8):
                x = (i+(j+.5)/8)/64
                if ((x-.5/m)*g+.25)%1 < .5:
                    acc += triangle[int(x*m*64)%64]
            data.append(round(acc/8))
    return 1773400/(512*p*m),data


def emit(regs, triangle, key, array):
    offsets = [0]*256
    data = [0]*8
    for i in range(0,len(regs),15):
        r = regs[i:i+15]
        lanes = [j for j in range(3) if r[8+j]&16 and not r[7]&(1<<j)]
        p = r[11]+256*r[12]
        if r[13]!=14 or not 2<=p<=23 or len(lanes)!=2 or lanes[0]!=0:
            continue
        a,b = (r[j*2]+256*(r[j*2+1]&15) for j in lanes)
        if (a,b) not in ((789,395),(395,1578),(789,1578)) and not (a<=264 and b>=49):
            continue
        if a==789 and p==16:
            continue
        idx = (a+2*b+2*p)&255
        signature = [a&255,a>>8,b&255,b>>8,2*p,0]
        if offsets[idx]:
            assert data[offsets[idx]:offsets[idx]+6]==signature
            continue
        offsets[idx] = len(data)
        freq,table = composite(a,b,p,triangle)
        step = key(freq)
        data.extend(signature+[step&127,step>>8]+table)
    array('scan_offsets',offsets)
    array('scan_tables',data,'byte')


def intro(regs, triangle, bank, array):
    # Track AY's free-running square separately from R13. Its low
    # half is silent, so the open half may contain fractional ramps.
    fp, step = bank['_FP'], bank['_FRAME']
    pos = carry = err = 0
    lookup, bins, packets = {}, [0]*32, []
    prev = None
    for tick, (r, periods, counts) in enumerate(bank['tone_states'](regs[:576*15])):
        clocks, carry = divmod(carry+step,fp)
        p = r[11] + 256*r[12]
        if r[14]:
            pos = 0
        phase = pos/(64*p)
        pos = (pos+clocks) % (64*p)
        if not r[9]&16:
            packets.extend((0,0,0))
            prev = None
            continue
        t = periods[1]
        tone = counts[1]/(2*t)
        ratio = t/(32*p)
        # Evaluate the envelope at the gate centre closest to mid-tick.
        mid = tone + clocks/(4*t)
        centre = .75 + round(mid-.75)
        origin = (phase + (centre-tone)*ratio + (r[13]==10)*.5) % 1
        bucket = round(32*origin)%32
        signature = t,p,bucket
        if signature not in lookup:
            lookup[signature] = len(bins)-32
            for j in range(32):
                bins.append(round(sum(triangle[int((64*bucket/32 + (j-16+(k+.5)/8)*ratio)%64)]
                                      for k in range(8))/8))
        start = 0
        if prev != t or r[14]:
            start = 1 + round(255*tone)
            err = 0
        prev = t
        target = 1773400*32768/(16*7812.5*t)+err
        inc = round(target)
        err = target-inc
        packets.extend((lookup[signature],(inc&127)|((inc>>7)<<8),start))
    array('intro_bins',bins,'byte')
    array('intro_steps',packets)


def glide_wave(period, saw):
    """Fit the B square, the shared E=3 ramp and their sidebands in 64 bins."""
    from cmath import exp, pi
    envelope = 1773400 / (256 * 3)
    square = 1773400 / (16 * period)
    # One 15-bit GT phase step drives an integer number of cycles of
    # both sources. Fit the two audible lines, including key rounding.
    quantum = 7812.5 / 32768
    choices = []
    for m in range(2, 25):
        n = round(m * square / envelope)
        if not 0 < n < m:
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
            # The GT readout attenuates the 2.31 kHz ramp more than
            # the lower square. Equalise the two lines at the output.
            if h == 0 and g == 1:
                gate *= .86
            coeffs[k] = coeffs.get(k,0) + ramp[h]*gate
    values = [2*sum((v*exp(2j*pi*k*i/64)).real for k,v in coeffs.items())
              for i in range(64)]
    # Keep the DAC offset constant between frames, leaving headroom for
    # constructive interference. A small level boost compensates for the
    # removed harmonics.
    return base, [max(0,min(63,round(25 + 1.45*x))) for x in values]


def glides(regs, saw, key, array):
    offsets = [0]*70
    tables = [0,0]
    for i in range(0,len(regs),15):
        r = regs[i:i+15]
        if r[13]!=12 or r[11:13]!=bytes((3,0)) or r[7]&2 or not r[9]&16:
            continue
        if (r[8]|r[10]) & 16:
            continue
        tone = r[2] + 256*(r[3]&15)
        if not 52 <= tone <= 121 or offsets[tone-52]:
            continue
        freq, bins = glide_wave(tone, saw)
        offsets[tone-52] = len(tables)
        k = key(freq)
        tables.extend([k&255,k>>8]+bins)
    array('glide_offsets', offsets)
    array('glide_tables', tables, 'byte')
