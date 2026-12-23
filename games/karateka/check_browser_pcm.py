"""Check a real browser capture at the end of the audio chain, without playback.

Pass a WAV path (the default runjs WebAudio sink) or a capture id from the
legacy --pcm-text sink. References only locate and measure the recorded audio.
WAV and text exports always contain the recorded samples, including any gaps.
"""
import argparse
import bisect
import hashlib
import json
from math import gcd
from pathlib import Path

import numpy as np
from scipy.io import wavfile
from scipy.signal import butter, correlate, find_peaks, lfilter, resample_poly, sosfiltfilt

BASE = Path(__file__).resolve().parents[2] / 'build/karateka'
RATE = 31250
TRACKS = json.loads((BASE/'gt-audio.json').read_bytes())['tracks']


def read_audio(path):
    if path.suffix.lower() == '.wav':
        rate, raw = wavfile.read(path)
        if raw.dtype.kind not in ('f', 'i'):
            raise ValueError('Expected a signed PCM or floating-point WAV')
        scale = 32768 if raw.dtype.kind == 'f' else 32768 / (2**(8*raw.dtype.itemsize - 1))
        samples = raw.astype(float)*scale
        if samples.ndim == 2:
            samples = samples.mean(axis=1)
        return rate, raw, samples, None
    with path.open('rb') as f:
        if not f.readline().startswith(b'#'):
            f.seek(0)
        values = np.fromfile(f, dtype='i4', sep=' ')
    if np.any(abs(values.astype(float)) > 32767):
        raise ValueError('Invalid PCM16 sample')
    raw = values.astype('<i2')
    rows = [json.loads(line) for line in path.with_suffix('.jsonl').read_bytes().splitlines()]
    cursor = 0
    gaps = []
    for i, (timestamp, at, size, _tag, peak, queued) in enumerate(rows):
        block = raw[at:at+size]
        if at != cursor or len(block) != size or abs(block).max() != peak:
            raise ValueError(f'Incomplete text capture at packet {i}')
        if i and not queued:
            gaps.append(dict(sample=at, packet=i, receiveInterval=round(timestamp-rows[i-1][0], 6)))
        cursor += size
    if len(raw) != cursor:
        raise ValueError('Packet log and text length differ. Close the recording first.')
    binary = path.with_suffix('.pcm')
    if binary.exists() and raw.tobytes() != binary.read_bytes():
        raise ValueError('PCM and text capture differ')
    return RATE, raw, values.astype(float), gaps


def pins(track):
    a = np.fromfile(BASE/TRACKS[track]['name']/'cartridge.outx', 'u1').astype(float)-224
    assert len(a) == TRACKS[track]['lines']
    return a


def reference(track, hz, desktop, phase=0):
    """Model runjs's rational sample clock from the measured DAC stream."""
    a = pins(track)
    if desktop:
        v = a*32767*.33*(2 if track >= 23 else 1)/128
        return np.rint(v-lfilter([.01127], [1, -.98873], v))
    div = gcd(hz, RATE)
    indices = np.arange(phase, len(a)*(hz//div), RATE//div) // (hz//div)
    out = a[indices]*32768*.33/128
    return lfilter([.99, -.99], [1, -.99], out)


def locate(samples, ref):
    # Normalized cross-correlation must match both waveform and polarity.
    # #30 is a second capture of the same shout with different phase.
    n = len(ref)
    if len(samples) < n:
        return 0, 0.
    # Bounded memory when an entire playthrough is present. The overlap
    # contains each candidate start exactly once, even at block boundaries.
    stride = max(1_000_000, n)
    if len(samples) >= stride+n:
        best = (0, -1.)
        for start in range(0, len(samples)-n+1, stride):
            pos, score = locate(samples[start:start+stride+n-1], ref)
            if score > best[1]:
                best = start+pos, score
        return best
    energy = np.r_[0., np.cumsum(samples*samples)]
    norm = np.sqrt(np.maximum(1., energy[n:]-energy[:-n])*np.sum(ref*ref))
    score = correlate(samples, ref, mode='valid', method='fft') / norm
    best = int(np.argmax(score))
    return best, float(score[best])


def locate_track(samples, track, hz, desktop):
    ref = reference(track, hz, desktop)
    # Coarse search at 1/4 rate, followed by sample-level alignment.
    coarse, _ = locate(samples[::4], ref[::4])
    start = max(4*coarse-20, 0)
    pos, score = locate(samples[start:4*coarse+len(ref)+20], ref)
    pos += start
    if not desktop and score > .65 and hz >= RATE:
        # For a device clock A/B times faster than the DAC, sample j reads
        # pin (j*B+phase)//A. There are only B possible clock phases. As
        # phase increases each sample can advance just once, so distribute
        # its error change to that phase instead of filtering B entire clips.
        div = gcd(hz, RATE)
        A, B = hz//div, RATE//div
        n = len(ref)-((hz+RATE-1)//RATE)
        j, rem = divmod(np.arange(n)*B, A)
        t = A-rem
        src = pins(track)*32768*.33/128
        before = src[j]
        after = src[j+1]
        for lo in range(max(pos-1, 0), pos+2):
            # Invert WebAudio's DC blocker only to infer clock phase.
            # The final measurement uses unmodified captured samples.
            clip = samples[lo:lo+n]
            x = clip + np.cumsum(clip)/99
            delta = (x-after)**2-(x-before)**2
            phases = np.bincount(t, weights=delta, minlength=B)[:B].cumsum()
            candidate = reference(track, hz, False, int(phases.argmin()))
            y = samples[lo:lo+len(candidate)]
            if len(y) != len(candidate):
                continue
            s = float(np.sum(y*candidate)/np.sqrt(max(1.,np.sum(y*y)*np.sum(candidate*candidate))))
            if s > score:
                ref, score, pos = candidate, s, lo
    return pos, score, ref


def rms(signal):
    return float(np.sqrt(np.mean(signal*signal)))


def measure(samples, track, hz, desktop, start, stop):
    offset, corr, ref = locate_track(samples[start:stop], track, hz, desktop)
    result = dict(track=track, found=corr >= .90, match=round(corr, 6))
    if not result['found']:
        return result
    offset += start
    signal = samples[offset:offset+len(ref)]
    ahz, a = wavfile.read(BASE/'web'/f'apple{track}.wav')
    div = gcd(hz, ahz)
    b = resample_poly(signal, ahz//div, hz//div)
    n = min(len(a), len(b))
    band = butter(6, [250, 3400], fs=ahz, btype='bandpass', output='sos')
    a, b = sosfiltfilt(band, np.stack([a[:n], b[:n]]), axis=1)
    # No gain fitting, time stretching or realignment to improve Apple score.
    result.update(first=offset, end=offset+len(signal), startSeconds=round(offset/hz, 6),
                  durationMs=round(1000*len(signal)/hz, 4),
                  peak=round(float(abs(signal).max()), 3), rms=round(rms(signal), 3),
                  rmsDbFS=round(20*np.log10(rms(signal)/32768), 3),
                  appleVoiceBand=round(float(np.corrcoef(a, b)[0, 1]), 6),
                  errorSamples=int(np.sum(abs(signal-ref)>1)),
                  maxError=round(float(abs(signal-ref).max()), 3),
                  lowest10msRms=round(min(rms(x) for x in np.array_split(signal, round(len(signal)*100/hz))), 3))
    return result


def packet_summary(path, length, lo, hi, samples=None):
    """Validate worklet sample clocks independently of POST arrival times."""
    log = path.parent/'audio.jsonl'
    if not log.exists() or not path.stem.startswith('audio'):
        return None
    context = int(path.stem.split('-', 1)[1]) if '-' in path.stem else 1
    rows = [row for line in log.read_bytes().splitlines()
            if (row := json.loads(line)).get('context') == context and row['sample'] < length]
    gaps = []
    cursor = seq = 0
    clock = rows[0]['start'] if rows else 0
    for row in rows:
        if row['start'] != clock or row['sample'] != cursor or row['seq'] != seq:
            gaps.append(dict(sample=cursor, actualSample=row['sample'], start=row['start'],
                             expectedStart=clock, seq=row['seq'], expectedSeq=seq))
        cursor = row['sample']+row['count']
        clock = row['start']+row['count']
        seq = row['seq']+1
    result = dict(context=context, firstClock=rows[0]['start'] if rows else None,
                  packets=len(rows), loggedSamples=cursor, recordedSamples=length,
                  gaps=gaps, gapsInClip=sum(lo <= g['sample'] < hi for g in gaps))
    if rows and rows[0].get('backend') == 'offline':
        # Compare scheduled node ends across disk packets too, so a long
        # scheduling stall split into silent render batches cannot disappear.
        edges = [edge for row in rows for edge in row['edges']]
        clips = [row for row in rows if row['sample'] < hi and row['sample']+row['count'] > lo]
        boundaries = []
        for (a, size, _, _), (b, _, _, _) in zip(edges, edges[1:]):
            if a+size != b:
                edge = dict(at=a+size, next=b, missing=b-a-size)
                if samples is not None:
                    n = rows[0]['rate']//1000
                    before = abs(samples[max(0,a+size-n):a+size]).max(initial=0.)
                    after = abs(samples[b:b+n]).max(initial=0.)
                    edge.update(beforePeak=round(float(before),4), afterPeak=round(float(after),4))
                boundaries.append(edge)
        in_clip = [p for p in boundaries if min(p['at'],p['next']) < hi and max(p['at'],p['next']) >= lo]
        result.update(backend='OfflineAudioContext', sourceCount=len(edges),
                      clockMode=rows[0].get('clockMode','128-frame wall clock'),
                      blockedTicks=rows[-1].get('blockedTicks',0),
                      initialPadding=edges[0][0] if edges else None, sourceDiscontinuities=boundaries,
                      sourceGapsTotal=len(boundaries),
                      sourceMissingSamples=sum(max(0,p['missing']) for p in boundaries),
                      sourceGapsNearSignal=sum(max(p['beforePeak'],p['afterPeak'])>1
                                               for p in boundaries if 'beforePeak' in p),
                      sourceGapsInClip=len(in_clip), renderMismatches=sum(r['different'] for r in rows),
                      subnormalDifferences=sum(r['different'] for r in rows
                                               if r['maxError'] < np.finfo(np.float32).tiny),
                      renderMismatchesInClip=sum(r['different'] for r in clips
                                                 if r['maxError'] > 1/32768),
                      maxRenderError=max(r['maxError'] for r in rows),
                      lastSourceEnd=(edges[-1][0]+edges[-1][1]) if edges else None)
    return result


def scan_voices(samples, hz, desktop):
    """Find every complete #23-36 waveform, including inverted-polarity siblings."""
    matches = {}
    step = 4
    # 4 s search blocks bound FFT memory on a multi-minute run. Ignore only
    # blocks below the DAC noise floor. Overlap covers the longest utterance.
    hop = hz*4
    for lo in range(0, len(samples), hop):
        chunk = samples[lo:lo+hop+hz//2:step]
        if not len(chunk) or np.abs(chunk).max() < 1:
            continue
        energy = np.r_[0., np.cumsum(chunk*chunk)]
        for track in range(23, 37):
            ref = reference(track, hz, desktop)
            base = ref[::step]
            n = len(base)
            if len(chunk)<n:
                continue
            norm = np.sqrt(np.maximum(1., energy[n:]-energy[:-n])*np.sum(base*base))
            score = correlate(chunk, base, mode='valid', method='fft')/norm
            candidates = find_peaks(np.r_[0., score, 0.], height=.40, distance=n//2)[0]-1
            for index in candidates:
                rough = lo+int(index)*step
                result = measure(samples, track, hz, desktop, max(0, rough-32),
                                 min(len(samples), rough+len(ref)+32))
                if result['found']:
                    matches[track,result['first']] = result
    return sorted(matches.values(), key=lambda result:result['first'])


def annotate_frames(matches, path, packets, hz):
    """Look up which changed canvas image was visible at each measured onset."""
    frames = path.parent/'frames.jsonl'
    if not packets or not frames.exists() or packets['firstClock'] is None:
        return
    rows = [row for line in frames.read_bytes().splitlines()
            if (row := json.loads(line)).get('context') == packets['context'] and 'clock' in row]
    times = [row['clock'] for row in rows]
    for match in matches:
        time = (match['first']+packets['firstClock'])/hz
        index = bisect.bisect_right(times,time)-1
        match['contextSeconds'] = round(time,6)
        if index >= 0:
            match.update(frame=rows[index]['file'],frameSeconds=times[index])
        if index+1 < len(rows):
            match.update(nextFrame=rows[index+1]['file'],nextFrameSeconds=times[index+1])


def footfalls(gap, hz, desktop, after):
    """Match complete #22 steps, checking every other sample against silence."""
    steps=[]
    residual=gap.copy()
    ref=reference(22,hz,desktop)
    n=len(ref)
    if len(gap)<n:
        return steps,residual
    energy=np.r_[0.,np.cumsum(gap*gap)]
    scale=np.sqrt(np.maximum(1.,energy[n:]-energy[:-n])*np.sum(ref*ref))
    scores=correlate(gap,ref,mode='valid',method='fft')/scale
    peaks=find_peaks(np.r_[0.,scores,0.],height=.65,distance=n)[0]-1
    for peak in peaks:
        left=max(0,int(peak)-24)
        pos,score,clip=locate_track(gap[left:int(peak)+n+24],22,hz,desktop)
        if score<.9:
            continue
        first=left+pos
        end=first+len(clip)
        residual[first:end]-=clip
        # The mixer DC blocker continues after the last neutral pin.
        stop=min(len(gap),end+hz//8)
        residual[end:stop]-=clip[-1]*(.98873 if desktop else .99)**np.arange(1,stop-end+1)
        steps.append(dict(track=22,first=after+first,end=after+end,
                          startSeconds=round((after+first)/hz,6),match=round(score,6),
                          maxError=round(float(abs(residual[first:end]).max()),6)))
    return steps,residual


def check(source, max_delay, exact=False, voices=False, mode='demo'):
    path = Path(source)
    if not path.suffix:
        path = BASE/'muted-runs'/f'{source}.txt'
    hz, raw, samples, gaps = read_audio(path)
    if not len(samples) or not np.isfinite(samples).all():
        raise ValueError('Empty or invalid capture')
    desktop = gaps is not None
    music = measure(samples, 2, hz, desktop, 0, len(samples))
    after = music.get('end', 0)
    stop = min(len(samples),after+round(max(30.,(max_delay or 0.)+.5)*hz))
    # Reject an extra immediate shout even if a second, valid one follows.
    calls = scan_voices(samples[after:stop],hz,desktop)
    voice = next((v for v in calls if v['track']==23),None)
    if voice:
        voice.update(first=voice['first']+after,end=voice['end']+after)
        voice['startSeconds']=round(voice['first']/hz,6)
    else:
        voice=measure(samples,23,hz,desktop,after,stop)
    idle_end=after+(5*hz if mode=='demo' else 0)
    report = dict(source=str(path.resolve()), sampleSha256=hashlib.sha256(raw).hexdigest(),
                  rate=hz, samples=len(samples), music=music, voice=voice,
                  mode=mode,idleEnd=idle_end,footsteps=[])
    issues = []
    if not music['found']:
        issues.append('Landing music #2 missing or incomplete')
    if not voice['found']:
        issues.append('First shout #23 missing or incomplete')
        report['alternateVoice'] = measure(samples, 30, hz, desktop, after, stop)
    if voice['found']:
        if voice['appleVoiceBand'] < .97 or voice['lowest10msRms'] < 10:
            issues.append('Voice-band mismatch or dropout')
        if (desktop or exact) and voice['maxError'] > 1:
            issues.append('Voice differs from mixer samples')
    if music['found'] and (desktop or exact) and music['maxError'] > 1:
        issues.append('Music differs from mixer samples')
    if music['found'] and voice['found']:
        delay = (voice['first']-after)/hz
        report['musicToVoiceSeconds'] = round(delay, 6)
        if voice['first']<idle_end:
            issues.append('Unexpected shout during landing hold')
        if max_delay is not None and delay > max_delay:
            issues.append('Shout starts late')
        # Predict the high-pass tail from the measured final music sample
        # (the last OUTX slot is idle). Checking the residual from sample
        # one also covers a transition shorter than a filter settling time.
        gap = samples[after:voice['first']]
        if len(gap):
            tail = samples[after-1] * (.98873 if desktop else .99)**np.arange(1, len(gap)+1)
            steps,residual=footfalls(gap-tail,hz,desktop,after)
            report['footsteps']=steps
            if any(step['first']<idle_end for step in steps):
                issues.append('Footstep during landing hold')
            residual=abs(residual)
            report['gapFrames'] = len(gap)
            report['gapResidualPeak'] = round(float(residual.max()), 3)
            report['gapResidualSamplesOver1'] = int(np.sum(residual>1))
            if residual.max()>1:
                issues.append('Unexpected audio outside the five #22 steps')
        if len(report['footsteps'])!=5:
            issues.append('Expected five #22 steps before the first stance shout')
    lo = max(0, music.get('first', 0)-hz//4)
    hi = min(len(samples), voice.get('end', stop)+hz//4)
    if desktop:
        report['queueEmpty'] = gaps
        if any(lo <= x['sample'] < hi for x in gaps):
            issues.append('Queue exhausted during landing')
    else:
        packets = packet_summary(path, len(samples), lo, hi, samples)
        if packets is not None:
            report['capture'] = packets
            if packets['gapsInClip'] or packets['loggedSamples'] < hi:
                issues.append('WebAudio packet discontinuity during landing')
            if packets.get('sourceGapsInClip'):
                issues.append('AudioBufferSourceNode scheduling gap during landing')
            if packets.get('renderMismatchesInClip'):
                issues.append('Offline rendering differs from scheduled buffers during landing')
    report.update(scope='landing music through first shout',clipFirst=lo, clipEnd=hi,
                  issues=issues, passed=not issues)
    key = path.parent.name+'-'+path.stem if path.parent.parent.name == 'browser-captures' else path.stem
    dest = BASE/'browser-audio'/key
    dest.mkdir(parents=True, exist_ok=True)
    if voices:
        matches = scan_voices(samples, hz, desktop)
        annotate_frames(matches, path, report.get('capture'), hz)
        (dest/'voices.json').write_text(json.dumps(matches,indent=2),encoding='utf8')
        report['voices'] = [[m['track'], m['startSeconds'], m['match'], m['errorSamples']] for m in matches]
    wavfile.write(dest/'landing.wav', hz, raw[lo:hi])
    if voice['found']:
        wavfile.write(dest/'first-shout.wav', hz, raw[voice['first']:voice['end']])
    else:
        (dest/'first-shout.wav').unlink(missing_ok=True)
    np.savetxt(dest/'landing.txt', raw[lo:hi], fmt='%.9g' if raw.dtype.kind=='f' else '%d',
               header=f'{hz} Hz, first frame {lo}, one row per frame, original units')
    (dest/'report.json').write_text(json.dumps(report, indent=2), encoding='utf8')
    print(dest)
    brief = {k:v for k,v in report.items() if k!='queueEmpty'}
    if 'capture' in brief:
        brief['capture'] = {k:v for k,v in brief['capture'].items() if k!='sourceDiscontinuities'}
    print(json.dumps(brief, indent=2))
    if gaps:
        print('maximum interpacket interval at starvation', max(x['receiveInterval'] for x in gaps))
    return not issues


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('capture', help='Actual browser .wav, .txt, or recording id')
    parser.add_argument('--max-delay', type=float, help='Maximum seconds from end of music to first stance shout')
    parser.add_argument('--mode', choices=('demo','manual'), default='demo',
                        help='Demo requires a 5 s hold. Both modes require five steps before #23')
    parser.add_argument('--exact', action='store_true',
                        help='Require stock 33%% WebAudio at the original context rate within 1 PCM16 count')
    parser.add_argument('--voices', action='store_true', help='Scan the recording for all #23-36 utterances')
    args = parser.parse_args()
    raise SystemExit(0 if check(args.capture, args.max_delay, args.exact, args.voices, args.mode) else 1)
