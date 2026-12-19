"""Fit the GT table to isolated WebNES APU output, then test the real ROM OUTX."""
import base64
import json
from pathlib import Path
import runpy
import subprocess
import sys
import wave
import numpy as np

root=Path(__file__).resolve().parents[1]
project=Path(sys.argv[1]).resolve()
build=project/'build'
src=root/'games/contra'
rom,_=runpy.run_path(str(src/'extract.py'))['cartridge'](project)
sound=runpy.run_path(str(src/'reference.py'))['sound_frames']


def webnes(events):
    data=subprocess.check_output(['node',str(root/'tests/contra-webnes.mjs'),str(project)],
                                 input=json.dumps(events),text=True)
    return {int(k):np.concatenate([np.frombuffer(base64.b64decode(x),'<f4') for x in v])
            for k,v in json.loads(data).items()}


def pulse_effects():
    output=subprocess.check_output(['node',str(root/'tests/contra-opening.mjs'),
                                    str(build),'--shot-test'],text=True)
    tracks=json.loads(output.splitlines()[-1])
    events={k:[[(a,b) for a,b in writes if 0x4000<=a<=0x4003]
               for _,writes in sound(rom,int(k),len(rows))] for k,rows in tracks.items()}
    ref=json.loads(subprocess.check_output(
        ['node',str(root/'tests/contra-webnes.mjs'),str(project),'--pulse'],
        input=json.dumps(events),text=True))
    def pulse(v):return v/(8128+100*v)
    for k,rows in tracks.items():
        assert len(rows)==len(ref[k])
        errors=[]
        for t,((cfg,sweep,period,gain),(control,atten,key,duty)) in enumerate(zip(ref[k],rows)):
            hz=1789773/(16*(period+1))
            if gain:
                assert control==(cfg&192)|gain and duty==cfg&192,(k,t,cfg,gain,control,duty)
            offset=0 if sweep&8 else period>>(sweep&7)
            if not gain or period<8 or hz>=7812.5/2 or period+offset>=2048:
                assert (key,atten)==(0,127),(k,t,key,atten)
            else:
                expected=114-round(50*(pulse(gain)-pulse(1))/(pulse(15)-pulse(1)))
                assert atten==expected and key==round(hz*32768/7812.5),(k,t,period,hz,key,atten,expected)
                errors.append(abs(hz-key*7812.5/32768))
        print(f'{int(k):02X} pulse {len(rows)} ticks, {len(errors)} audible, max error {max(errors):.3f} Hz')


def bands(x):
    # 512 samples at HSYNC rate. Discard DC and compare the part of the
    # spectrum that OSC4 can reproduce at 7812.5 updates per second.
    z=np.abs(np.fft.rfft((x-x.mean(-1,keepdims=True))*np.hanning(512),axis=-1))[...,2:64]**2
    z/=np.maximum(1e-25,z.sum(-1,keepdims=True))
    return np.add.reduceat(z,[0,2,5,9,14,22,31,43,53],axis=-1),z.max(-1)


def fit(table):
    events={n:[[[0x400c,63],[0x400e,n],[0x400f,8]]]+[[]]*88 for n in range(16)}
    refs=webnes(events)
    target=np.stack([bands(refs[n][-512*80:].reshape(80,512))[0].mean(0) for n in range(16)])
    # PT3 band search, using the NES frequency bands and a slower tail
    # for the long NTSC periods that are common in explosions.
    w=np.where(np.array(table)>=32,1.,-1.)
    phase=np.random.default_rng(150).integers(0,32768,(64,1))
    masks=np.arange(64)[:,None]
    keys=np.arange(16,3551)
    scores=[]
    for k in np.array_split(keys,100):
        index=(k[:,None,None]*np.arange(128)+phase)>>9
        y=np.repeat(w[(index&63)^masks],4,axis=-1)
        power,peak=bands(y)
        diff=np.abs(power.mean(1)[:,None]-target).sum(-1)
        scores.append(diff+np.percentile(peak,95,axis=1)[:,None]*0.38)
    scores=np.concatenate(scores).T
    # Preserve descending rates with distinct keys. Reject candidates
    # whose oscillator repeats within a single video frame.
    scores[:,32768//np.gcd(32768,keys)<=132]=np.inf
    costs=scores[0]
    parents=[]
    for row in scores[1:]:
        best=np.minimum.accumulate(costs[::-1])[::-1]
        index=np.minimum.accumulate(np.where(best==costs,np.arange(len(keys)),len(keys))[::-1])[::-1]
        parents.append(np.r_[index[8:],np.full(8,-1)])
        costs=row+np.r_[best[8:],np.full(8,np.inf)]
    choice=[costs.argmin()]
    for p in reversed(parents):choice.append(p[choice[-1]])
    return keys[choice[::-1]].tolist()

def capture(report,check=True):
    keys=runpy.run_path(str(src/'music.py'))['NOISE_STEPS']
    effects=report['effects']
    events={}
    for key,record in effects.items():
        code=int(key)
        rows=record['rows']
        events[code]=[]
        for t,(r,writes) in enumerate(sound(rom,code,len(rows)-1)):
            events[code].append([(a,b) for a,b in writes if 0x400c<=a<=0x400f])
            if check:
                _,n,gain,atten,mask,step=rows[t]
                assert (n,gain)==(r[14]&15,r[12]&15),(key,t,n,gain,r[14],r[12])
                assert step==keys[n] and mask%4==0,(key,t,step,mask)
                assert (atten==127)==(gain==0)
    refs=webnes(events)
    results={}
    for key,record in effects.items():
        code=int(key)
        x=np.frombuffer(base64.b64decode(record['pcm']),np.uint8).astype(float)
        x=x[record['rows'][0][0]:]
        y=refs[code]
        size=min(len(x),len(y))//512*512
        def metrics(v):
            w=v[:size].reshape(-1,512)
            p,peak=bands(w)
            return np.average(p,axis=0,weights=w.var(-1)),np.percentile(peak,95)
        a,pk=metrics(x)
        b,refpk=metrics(y)
        if check:
            for kind,pcm in [('gt',x),('webnes',y)]:
                samples=pcm[:size]-pcm[:size].mean()
                with wave.open(str(build/f'contra-{code:02x}-{kind}.wav'),'wb') as out:
                    out.setparams((1,2,31250,0,'NONE','not compressed'))
                    out.writeframes((samples*26000/np.abs(samples).max()).astype('<i2').tobytes())
        results[code]=np.abs(a-b).sum()/2
        print(f'{code:02X} {len(events[code]):3d} frames, band distance {results[code]:.3f}, peak p95 GT {pk:.3f} WebNES {refpk:.3f}')
    return results


if __name__=='__main__':
    output=subprocess.check_output(['node',str(root/'tests/contra-opening.mjs'),str(build),'--noise-test'],text=True)
    report=json.loads(output.splitlines()[-1])
    if '--fit' in sys.argv:
        steps=fit(report['table'])
        print('Recomputed GT steps',steps)
        assert tuple(steps)==runpy.run_path(str(src/'music.py'))['NOISE_STEPS']
    capture(report)
    pulse_effects()
