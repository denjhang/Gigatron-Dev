"""Export audition WAVs only after verifying all the actual ROM captures."""
from array import array
from hashlib import sha256
import json
from pathlib import Path
import shutil
import sys
import wave

import numpy as np
from scipy.io import wavfile
from scipy.signal import resample_poly

sys.path.insert(0, str(Path(__file__).resolve().parent))
from disk import OUT

WEB = OUT/'web'
scenes = ('片头','月夜城堡','山崖','城门','宫殿','决战')
meta = json.loads((OUT/'gt-audio.json').read_text())
reports = json.loads((OUT/'gt-performance.json').read_text())
assert len(reports)==len(meta['volumes'])
for vol,r in zip(meta['volumes'],reports):
    assert r['game']==vol['name']+'.gt1'
    assert r['gt']==sha256((OUT.parent/r['game']).read_bytes()).hexdigest()
    assert r['tracks']==vol['end']-vol['first']
    assert not any(r[k] for k in ('bad','missed','outputErrors','rasterErrors'))
verified = json.loads((OUT/'calls-verified.json').read_text())
assert meta['calls']==[{k:v for k,v in c.items() if k not in ('duration','loop')} for c in verified]


def wav(name,data):
    with wave.open(str(WEB/(name+'.wav')),'wb') as w:
        w.setparams((1,2,31250,0,'NONE','not compressed'))
        w.writeframes(data)


items=[]
albums={key:bytearray() for key in ('music','voice','fx')}
pairs=[]
pause=np.zeros(17640,dtype=np.int16)
alpha=1-0.992**(44100/31250)
for i,t in enumerate(meta['tracks']):
    folder=OUT/t['name']
    clip=(folder/'outx.bin').read_bytes()
    assert len(clip)==t['lines'] and 192<=min(clip)<max(clip)<=255
    # Match analyze.pcm's gain and DC-blocking time constant for listening.
    # Never send this playback filter back to the game's wave table.
    samples=array('h')
    bias=0
    for v in clip:
        value=(v-192)*2/63-1
        bias+=alpha*(value-bias)
        samples.append(round((value-bias)*10000))
    if sys.byteorder!='little':
        samples.byteswap()
    data=samples.tobytes()
    wav(f'gt{i}',data)
    shutil.copyfile(folder/'speaker.wav',WEB/f'apple{i}.wav')
    hz,orig=wavfile.read(WEB/f'apple{i}.wav')
    assert hz==44100
    gt=resample_poly(np.frombuffer(data,dtype='<i2').astype(float),882,625)
    assert abs(gt).max()<32767
    pair=np.concatenate([orig,pause,gt.round().astype(np.int16)])
    wavfile.write(WEB/f'ab{i}.wav',hz,pair)
    if t['name'].startswith('voice-'):
        pairs.extend([pair,pause,pause])
        group='voice'
        _,speed,bit=t['name'].split('-')
        title=f'原盘采样 · 速度参数 {speed} · 起始位 {bit}'
    elif t['name'].startswith('effect-'):
        group='fx'
        title='音效 $'+t['name'][-4:].upper()
    else:
        group='music'
        sources=list(dict.fromkeys(scenes[c['scene']] for c in verified if c['id']==i))
        title=' · '.join(sources)
        if 'base' in t:
            title+=f" · 曲 {t['base']:02} 的跨页时序"
        if i==15:
            title+=' · 结尾循环'
    if albums[group]:
        albums[group].extend(bytes(25000))
    albums[group].extend(data)
    items.append(dict(id=i,title=title,group=group,gt=len(clip)/31250,apple=t['cycles']/1023000))
wavfile.write(WEB/'karateka-voice-ab.wav',44100,np.concatenate(pairs[:-2]))
for key,album in albums.items():
    wav('karateka-'+key,album)
drift=max(abs(t['gt']-t['apple']) for t in items)
assert drift<=5/31250
(WEB/'listen.html').write_text(Path(__file__).with_name('listen.html').read_text(encoding='utf-8-sig')
    .replace('/*TRACKS*/',json.dumps(items,ensure_ascii=False)),encoding='utf8')
print('Local comparison clips:',len(items),'max duration difference (ms):',round(drift*1000,4))
