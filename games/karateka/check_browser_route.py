"""Verify a stock runjs browser WAV against scan.mjs --capture-pins.

The first score fixes one integer sample offset and one discrete hardware
clock phase. Subsequent notes, effects, speech, gaps and silence are checked
at that same clock, with no gain normalisation, waveform edits or re-sync.
For --partial only the uncaptured suffix may remain pending. --seconds
limits the tested interval from the first score, useful for live inspection.
"""
import argparse
from collections import Counter
import hashlib
import json
import math
import mmap
from pathlib import Path
import struct

import numpy as np
from scipy.signal import correlate, lfilter

BASE = Path(__file__).resolve().parents[2]/'build/karateka'
CPU = 6250000
LINES = CPU//200
GAIN = .33*32768/128
LIMIT = 1.0  # PCM16 counts
DC = ([.99, -.99], [1., -.99])


class Wave:
    """Snapshot the published WAV length. Do not map a file being appended."""
    def __init__(self, path):
        self.file = path.open('rb')
        if self.file.read(12)[8:] != b'WAVE':
            raise ValueError('Expected a RIFF WAV')
        while True:
            kind, count = struct.unpack('<4sI',self.file.read(8))
            if kind == b'fmt ':
                fmt, channels, self.hz, _, stride, bits = struct.unpack('<HHIIHH',self.file.read(16))
                if (fmt,channels,stride,bits) != (3,1,4,32) or self.hz not in (44100,48000):
                    raise ValueError('Need 48 or 44.1 kHz mono float32 browser capture')
                self.file.seek(-16,1)
            elif kind == b'data':
                self.offset = self.file.tell()
                self.count = count//4
                if count%4 or self.offset+count > path.stat().st_size:
                    raise ValueError('Incomplete WAV data')
                break
            self.file.seek(count+(count&1),1)

    def read(self, at, count):
        self.file.seek(self.offset+4*at)
        x = np.frombuffer(self.file.read(4*count),dtype='<f4')
        if len(x) != count or not np.isfinite(x).all():
            raise ValueError(f'Missing or invalid sample near {at}')
        return x.astype(float)*32768


def locate(x, ref):
    if len(x)<len(ref):
        return 0,0.
    n = len(ref)
    power = np.r_[0.,np.cumsum(x*x)]
    norm = np.sqrt(np.maximum(1.,power[n:]-power[:-n])*np.sum(ref*ref))
    scores = correlate(x,ref,mode='valid',method='fft')/norm
    i = int(scores.argmax())
    return i,float(scores[i])


def lock(wav, pins, cue, a, b):
    """Find a single anchor, selecting only a legal phase of the DAC clock."""
    p = cue['firstPin']
    src = (pins[p:p+cue['lines']].astype(float)-224)*GAIN
    n = (len(src)-2)*a//b
    if n < wav.hz//4 or np.std(src)<1:
        raise ValueError('Anchor is too short or silent')
    index, rem = divmod(np.arange(n)*b,a)
    low, high = src[index],src[index+1]
    ref = lfilter(*DC,low)
    stride = 12*wav.hz
    for first in range(0,wav.count-n+1,stride):
        x = wav.read(first,min(wav.count-first,stride+n+64))
        if abs(x).max()<1:
            continue
        i, _ = locate(x[::4],ref[::4])
        left = max(0,i*4-32)
        j, score = locate(x[left:i*4+n+32],ref)
        if score<.60:
            continue
        best = (0.,0,0)
        for at in range(max(0,left+j-1),min(len(x)-n,left+j+1)+1):
            y = x[at:at+n]
            # Each sampled pin can advance just once as phase varies from
            # 0 to b-1. Bin the change in squared error at that phase.
            unfiltered = y+np.cumsum(y)/99
            diff = (unfiltered-high)**2-(unfiltered-low)**2
            cost = np.bincount(a-rem,weights=diff,minlength=b)[:b].cumsum()
            phase = int(cost.argmin())
            trial = lfilter(*DC,np.where(a-rem<=phase,high,low))
            norm = math.sqrt(max(1.,np.sum(y*y)*np.sum(trial*trial)))
            best = max(best,(float(np.sum(y*trial)/norm),first+at,phase))
        if best[0]>.91:
            return best
    raise ValueError(f'No complete, trustworthy anchor for #{cue["id"]} in this WAV prefix')


def clock_log(path, wav, first, stop):
    """Measure native scheduling and data transport separately from waveform errors."""
    log = path.parent/'audio.jsonl'
    if not log.exists() or not path.stem.startswith('audio'):
        return None
    context = int(path.stem.split('-',1)[1]) if '-' in path.stem else 1
    seq = cursor = different = sources = blocked = 0
    clock_mode = None
    expected = previous = origin = None
    maximum = 0.
    gaps = []
    def add(kind,left,right):
        if min(left,right)<stop and max(left,right)>=first:
            gaps.append(dict(kind=kind,at=left,next=right,missing=right-left,
                             atSeconds=round(left/wav.hz,6)))
    with log.open(encoding='utf8') as f:
        for line in f:
            if not line.endswith('\n'):
                break
            row = json.loads(line)
            if row['context']!=context:
                continue
            at = row['sample']
            if at>=stop:
                break
            if origin is None:
                origin = expected = row['start']
                clock_mode = row.get('clockMode')
            blocked = row.get('blockedTicks',blocked)
            if (row['seq'],at)!=(seq,cursor):
                add('packet',cursor,at)
            if row['start']!=expected:
                add('render clock',at,at+row['start']-expected)
            for edge,size,_,_ in row.get('edges',[]):
                sources+=int(edge-origin<stop and edge+size-origin>first)
                if previous is not None and edge!=previous:
                    add('source schedule', previous-origin,edge-origin)
                previous=edge+size
            cursor,expected,seq = at+row['count'],row['start']+row['count'],row['seq']+1
            if cursor>first:
                different+=row.get('different',0)
                maximum=max(maximum,row.get('maxError',0.))
    if cursor<stop:
        add('unlogged',cursor,stop)
    if previous is not None and previous-origin<stop:
        add('source schedule',previous-origin,stop)
    return dict(context=context,originSample=origin,packetsRead=seq,gaps=gaps,
                clockMode=clock_mode,sourceCount=sources,blockedTicks=blocked,
                renderFloatDifferences=different,renderPeakErrorPCM16=maximum*32768)


def scan_header(path):
    # scan.mjs writes the entire video trace after its audio directory.
    # Only deserialize the small prefix, never all the per-refresh objects.
    with path.open('rb') as f, mmap.mmap(f.fileno(),0,access=mmap.ACCESS_READ) as data:
        pos = data.find(b',"scans":')
        if pos>=0:
            return json.loads(data[:pos]+b'}')
        return json.loads(data[:])


def verify(args):
    path = args.capture
    stem = args.stem
    if not stem.with_suffix('.outx').exists():
        stem=BASE/'web/pair'/stem
    log = scan_header(stem.with_suffix('.json'))
    cues = log['audio']
    if any('firstPin' not in c for c in cues):
        raise ValueError('Run scan.mjs with --capture-pins')
    pins = np.memmap(stem.with_suffix('.outx'),dtype='u1',mode='r')
    wav = Wave(path)
    hz = wav.hz
    g = math.gcd(hz,LINES)
    a,b = hz//g,LINES//g
    anchor = next((c for c in cues if c['id']==args.anchor),None)
    if not anchor:
        raise ValueError(f'Scan has no anchor #{args.anchor}')
    corr,first,phase = lock(wav,pins,anchor,a,b)
    pin = anchor['firstPin']
    def sample(p):
        return first+((p-pin)*a-phase+b-1)//b
    end = sample(len(pins))
    stop = min(end,wav.count)
    if args.seconds is not None:
        stop = min(stop,first+round(args.seconds*hz))
    if stop<=first:
        raise ValueError('No samples after anchor')
    events=[]
    for index,cue in enumerate(cues):
        left = sample(cue['firstPin'])
        right = sample(cue['firstPin']+cue['lines'])
        track = cue['id']
        kind = 'speech' if 23<=track<=36 else 'effect' if 16<=track<=22 else 'music'
        bad = bool(cue.get('bad',0) or cue['lines']!=cue.get('target',cue['lines']))
        events.append(dict(index=index,id=track,kind=kind,screen=cue.get('screen'),action=cue.get('n'),
                           scanBad=bad,pin=cue['firstPin'],first=left,end=right,
                           seconds=round(left/hz,6),samples=0,errors=0,peakError=0.,
                           referencePeak=0.,recordedPeak=0.))
    clock = clock_log(path,wav,first,stop)
    spans=[]
    stats=dict(errors=0,peakError=0.,outsideCueErrors=0,outsideCuePeakError=0.)
    digest = hashlib.sha256()
    position=0
    # The bias filter is seeded only from the scan. Its output then runs
    # continuously, including all quiet intervals and block boundaries.
    warm = min(hz//4,(pin*a+phase)//b)
    state = np.zeros(1)
    for start in range(first-warm,stop,4*hz):
        finish = min(start+4*hz,stop)
        j = np.arange(start-first,finish-first,dtype=np.int64)
        x = (pins[pin+(j*b+phase)//a].astype(float)-224)*GAIN
        expected,state = lfilter(*DC,x,zi=state)
        if start<first:
            expected=expected[first-start:]
            start=first
        actual = wav.read(start,finish-start)
        digest.update((actual/32768).astype('<f4'))
        error = abs(actual-expected)
        stats['peakError']=max(stats['peakError'],float(error.max()))
        bad = np.flatnonzero(error>LIMIT)
        stats['errors']+=len(bad)
        if len(bad):
            for group in np.split(bad,np.flatnonzero(np.diff(bad)>hz//50)+1):
                left,right = int(group[0])+start,int(group[-1])+start+1
                level = float(error[group].max())
                if spans and left-spans[-1]['end']<hz//50:
                    spans[-1]['end']=right
                    spans[-1]['peakError']=max(spans[-1]['peakError'],level)
                else:
                    spans.append(dict(first=left,end=right,seconds=round(left/hz,6),peakError=level))
        while position<len(events) and events[position]['end']<=start:
            position+=1
        event_index=position
        while event_index<len(events) and events[event_index]['first']<finish:
            event=events[event_index]
            left=max(0,event['first']-start)
            right=min(finish,event['end'])-start
            if right>left:
                clip=slice(left,right)
                event['samples']+=right-left
                event['errors']+=int(np.count_nonzero(error[clip]>LIMIT))
                for key,data in [('peakError',error),('referencePeak',expected),('recordedPeak',actual)]:
                    event[key]=max(event[key],float(abs(data[clip]).max()))
                error[clip]=0.
            event_index+=1
        stats['outsideCueErrors']+=int(np.count_nonzero(error>LIMIT))
        stats['outsideCuePeakError']=max(stats['outsideCuePeakError'],float(error.max()))
    wav.file.close()
    for r in events:
        if r['end']<=first:
            status='before-anchor'
        elif r['first']>=stop:
            status='pending'
        elif r['scanBad']:
            status='bad-scan'
        elif r['errors']:
            status=('missing' if r['recordedPeak']<=LIMIT else
                    'unexpected' if r['referencePeak']<=LIMIT else 'mismatch')
        elif r['samples']<r['end']-r['first']:
            status='partial'
        else:
            status='silent-match' if r['referencePeak']<=LIMIT else 'match'
        r['status']=status
        if clock:
            r['clockGaps']=sum(g['at']<r['end'] and g['next']>r['first'] for g in clock['gaps'])
    counts=dict(Counter(r['status'] for r in events))
    complete = stop==end
    clean = (not stats['errors'] and 'bad-scan' not in counts and
             (not clock or (not clock['gaps'] and clock['renderPeakErrorPCM16']<=LIMIT)))
    passed=bool(clean and (complete or args.partial))
    summary=dict(capture=str(path.resolve()),scan=str(stem.resolve()),gt1=log.get('hash'),sd=log.get('sdHash'),
                 checkedFloat32Sha256=digest.hexdigest(),outxSha256=hashlib.sha256(pins).hexdigest(),
                 cpuHz=CPU,dacHz=LINES,rate=hz,integerRatio=[a,b],phase=phase,
                 anchor=args.anchor,anchorPin=pin,correlation=corr,first=first,firstSeconds=first/hz,
                 wavSamples=wav.count,end=end,stop=stop,secondsChecked=(stop-first)/hz,
                 tolerancePCM16=LIMIT,counts=counts,stats=stats,clockGaps=len(clock['gaps']) if clock else None,
                 completeFromAnchor=complete,checkedPrefixClean=clean,passed=passed)
    dest = args.output or BASE/'browser-audio'/(path.parent.name+'-'+path.stem)/('route-'+stem.name+'.json')
    dest.parent.mkdir(parents=True,exist_ok=True)
    dest.write_text(json.dumps(dict(**summary,clock=clock,errorSpans=spans,cues=events),indent=2),encoding='utf8')
    print(dest)
    print(json.dumps(summary,indent=2))
    return passed


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('capture',type=Path,help='Actual browser float32 mono WAV')
    parser.add_argument('stem',type=Path,help='scan.mjs stem or basename under web/pair')
    parser.add_argument('--anchor',type=int,default=0,help='First score ID, default 0')
    parser.add_argument('--partial',action='store_true',help='Allow an unrecorded suffix')
    parser.add_argument('--seconds',type=float,help='Verify this many seconds after anchor')
    parser.add_argument('--output',type=Path)
    args=parser.parse_args()
    raise SystemExit(0 if verify(args) else 1)
