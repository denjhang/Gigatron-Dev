"""Save continuous recordings from the two scan.mjs --capture-pins runs.

Use the whole OUTX stream, including times when the game declares no
sound. Preserve elapsed time and never gate/silence unlabelled pulses.
"""
from pathlib import Path
import hashlib
import json
import wave

import numpy as np
from scipy.signal import lfilter

root=Path(__file__).resolve().parents[2]/'build'
out=root/'karateka/web/pair'
rate=31250
def recording(name):
    log=json.loads((out/(name+'.json')).read_bytes())
    assert log['hash']==hashlib.sha256((root/'karateka-sd.gt1').read_bytes()).hexdigest()
    pin=np.fromfile(out/(name+'.outx'),'u1')
    # This export uses the same relative voice and effect levels as the
    # local player, at the pin rate, without device-rate resampling.
    x=(pin.astype(np.float32)-224)/128
    for c in log['audio']:
        i=c['firstPin']
        x[i:i+c['lines']]*=2 if 23<=c['id']<=36 else .48 if 16<=c['id']<=22 else 1
    pole=.99**(48000/rate)
    x-=x[0]
    y=lfilter([pole,-pole],[1,-pole],x)*.33
    assert abs(y).max()<1
    data=np.rint(y*32767).astype('<i2')
    # Extend any cut within a note to a quiet boundary.
    def save(label,lo,hi):
        lo,hi=max(0,lo),min(len(data),hi)
        while lo and np.any(data[lo:lo+100]):lo-=1
        while hi<len(data) and np.any(data[hi-100:hi]):hi+=1
        section=data[lo:hi]
        with wave.open(str(out/(label+'.wav')),'wb') as f:
            f.setparams((1,2,rate,0,'NONE','not compressed'))
            f.writeframes(section.tobytes())
        print(label,len(section)/rate,'seconds')
    if name=='edges':
        save('tower-to-guard',log['audio'][0]['firstPin']-rate//2,len(data))
        return
    if name=='verified':
        for key in [23,30]:
            c=next(q for q in log['audio'] if q['screen']==15 and q['id']==key)
            save('intro-shout-'+str(key),c['firstPin']-rate//8,c['firstPin']+c['lines']+rate//8)
        return
    save('campaign-output',0,len(data))
    for label,n in [('first-cut',171),('cliff-gate',1955)]:
        cue=next(q for q in log['audio'] if q['n']==n and q['screen'] in (7,8))
        i=cue['firstPin']
        save(label,i-rate//2,i+(7 if n==171 else 6)*rate)

if __name__=='__main__':
    for label in ['edges','input','verified']:recording(label)
