"""Validate 128K browser PCM after the final mixer, without a playback device."""
import json
import sys
import wave
from pathlib import Path

import numpy as np
from scipy.signal import correlate, lfilter

base=Path(__file__).resolve().parents[2]/'build/karateka'
pair=base/'web/pair'
folder=base/'muted-runs'
rate=31250

def read(path):
    return [json.loads(line) for line in path.read_text().splitlines()]

def check(path,manual):
    rows=read(path)
    samples=np.fromfile(path.with_suffix('.pcm'),'<i2')
    pointer=0
    groups=[]
    busy=[]
    for when,offset,n,tag,peak,queue in rows:
        assert offset==pointer and len(samples)>=offset+n
        piece=samples[offset:offset+n]
        assert np.max(np.abs(piece))==peak and peak<24576
        if offset:busy.append(queue)
        if tag:
            if groups and groups[-1][2]==offset and groups[-1][0]==tag:
                groups[-1][2]+=n
            else:groups.append([tag,offset,offset+n])
        pointer+=n
    expected=[23] if manual else [23,30]
    assert [g[0] for g in groups[:len(expected)]]==expected,groups
    stem='edges' if manual else 'verified'
    log=json.loads((pair/(stem+'.json')).read_bytes())
    raw=np.fromfile(pair/(stem+'.outx'),'u1')
    result=[]
    for tag,start,end in groups[:len(expected)]:
        cue=next(c for c in log['audio'] if c['id']==tag and c['screen']==(1 if manual else 15))
        i=cue['firstPin']
        # Use the same 33% master and 2x speech gain. No fitted gain,
        # time stretching or retrospective replacement of missing samples.
        v=(raw[i:i+cue['lines']].astype(float)-224)*2*.33/128
        target=np.rint(32767*(v-lfilter([.01127],[1,-.98873],v)))
        clip=samples[start:end]
        delay=int(np.argmax(correlate(clip.astype(float),target,'valid')))
        error=int(np.abs(target-clip[delay:delay+len(target)]).max())
        assert error==0 and len(target)==11021,(tag,error)
        assert not np.any(samples[start-800:start+delay])
        # Decay of the DC filter is part of the captured signal.
        # The second shout is immediately followed by a real hit sound.
        # Test only the area before the next cue, after filter decay.
        # Six hundred fifty lines exceeds the filter decay at this gain.
        assert not np.any(samples[end+650:end+780]),tag
        with wave.open(str(pair/f'{stem}-browser-{tag}.wav'),'wb') as f:
            f.setparams((1,2,rate,0,'NONE','not compressed'))
            f.writeframes(samples[start-1400:end+1400].tobytes())
        result.append(dict(id=tag,start=start+delay,lines=len(target),maxError=error,
                           peak=int(abs(clip).max()),rms=float(np.sqrt(np.mean(clip.astype(float)**2)))))
    report=dict(gt1=log['hash'],sd=log['sdHash'],recording=path.stem,route=stem,
                sampleRate=rate,packets=len(rows),samples=pointer,emptyQueue=busy.count(0),voices=result)
    print(report)
    assert not report['emptyQueue'],[row for row in rows[1:] if row[-1]==0][:5]
    (pair/(stem+'-browser.json')).write_text(json.dumps(report,indent=2))

if __name__=='__main__':
    check(folder/(sys.argv[1]+'.jsonl'),'--manual' in sys.argv)
