"""Measure every recorded voice against the disk sample at its observed cue.

One initial sound anchor from check_browser_route fixes every boundary.
Do not correlate to align individual calls, change speed or normalize level.
"""
import argparse
from collections import Counter
import csv
import json
from math import gcd
from pathlib import Path
import sys

import numpy as np
from scipy.io import wavfile
from scipy.signal import butter, resample_poly, sosfiltfilt

sys.path.insert(0, str(Path(__file__).resolve().parent))
from check_browser_route import BASE, Wave


def check(route, output, partial=False, expected_calls=66):
    log = json.loads(route.read_bytes())
    assert log['passed'] and (partial or log['completeFromAnchor'])
    capture = Wave(Path(log['capture']))
    rate = capture.hz
    records = []
    for cue in log['cues']:
        if cue['kind'] != 'speech':
            continue
        if partial and cue['end'] > log['stop']:
            continue
        assert cue['status']=='match' and not cue['errors'] and not cue['clockGaps']
        signal = capture.read(cue['first'], cue['end']-cue['first'])
        hz, original = wavfile.read(BASE/'web'/f"apple{cue['id']}.wav")
        factor = gcd(rate, hz)
        observed = resample_poly(signal, hz//factor, rate//factor)
        n = min(len(original), len(observed))
        filt = butter(6, [250, 3400], fs=hz, btype='bandpass', output='sos')
        a, b = sosfiltfilt(filt, np.stack([original[:n], observed[:n]]), axis=1)
        rms = lambda x: float(np.sqrt(np.mean(x*x)))
        correlation = float(np.corrcoef(a, b)[0, 1])
        rms_min = min(rms(x) for x in np.array_split(signal, round(len(signal)*100/rate)))
        records.append(dict(index=cue['index'], track=cue['id'], action=cue['action'],
            first=cue['first'], end=cue['end'], seconds=cue['seconds'],
            durationMs=round(1000*len(signal)/rate, 3),
            correlation=round(correlation,6), lowest10msRms=round(rms_min,3),
            levelDbFS=round(20*np.log10(rms(signal)/32768),3),
            peakPCM16=round(float(abs(signal).max()),3)))
    capture.file.close()
    assert records
    with output.open('w',newline='') as f:
        writer=csv.DictWriter(f, list(records[0]))
        writer.writeheader()
        writer.writerows(records)
    print(len(records),dict(Counter(r['track'] for r in records)))
    print('first', records[0])
    for key in ['correlation','lowest10msRms','levelDbFS','peakPCM16']:
        vals = [r[key] for r in records]
        print(key, min(vals), max(vals))
    assert partial or len(records)==expected_calls,(len(records),expected_calls)
    assert all(r['correlation']>=.97 and r['lowest10msRms']>=10 for r in records)


if __name__=='__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('session')
    parser.add_argument('--prefix', type=Path)
    parser.add_argument('--lesson', action='store_true',help='verify the 48 calls in the nine-strike demo')
    args = parser.parse_args()
    folder, = (BASE/'browser-captures').glob('*'+args.session)
    doc = BASE/'browser-audio'/(folder.name+'-audio')
    if args.prefix:
        check(args.prefix,doc/'calls-prefix.csv',True)
    else:
        check(doc/'route-verified.json',doc/'calls.csv',expected_calls=48 if args.lesson else 66)
