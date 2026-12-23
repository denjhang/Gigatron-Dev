"""Measure voice-band fidelity of actual OUTX versus original speaker events."""
from pathlib import Path
import json
import sys

import numpy as np
from scipy.io import wavfile
from scipy.signal import butter, sosfiltfilt, resample_poly

sys.path.insert(0, str(Path(__file__).resolve().parent))
from disk import OUT

web = OUT/'web'
band = butter(6, [250, 3400], fs=44100, btype='bandpass', output='sos')
results = []
for i, t in enumerate(json.loads((OUT/'gt-audio.json').read_text())['tracks']):
    if not t['name'].startswith('voice-'):
        continue
    hz, a = wavfile.read(web/f'apple{i}.wav')
    if '--card' in sys.argv:
        from scipy.signal import lfilter
        x=np.fromfile(OUT/t['name']/'cartridge.outx','u1').astype(float)-224
        assert len(x)==t['lines'] and x[0]==x[-1]==0
        beta=0.992**(44100/31250)
        freq,b=31250,lfilter([beta,-beta],[1,-beta],x)*10000/31.5
    else:
        freq, b = wavfile.read(web/f'gt{i}.wav')
    assert hz == 44100 and freq == 31250
    assert np.max(np.abs(b.astype(float))) < 32767
    # Compare from the first sample without searching for a lag or fitting gain.
    b = resample_poly(b.astype(float), 882, 625)[:len(a)]
    a, b = sosfiltfilt(band, np.stack((a,b)), axis=1)
    corr = float(np.corrcoef(a,b)[0,1])
    level = float(20*np.log10(np.linalg.norm(b)/np.linalg.norm(a)))
    assert corr>=0.98 and abs(level)<3.1, (i,corr,level)
    results.append(dict(track=i, name=t['name'], correlation=corr, level_dB=level))
    print(t['name'], round(corr,5), round(level,3))
assert len(results)==14
(OUT/('cartridge-quality.json' if '--card' in sys.argv else 'voice-quality.json')).write_text(json.dumps(results,indent=2))
