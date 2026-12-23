"""Export existing Apple II captures only. No CPU, disk boot or audio device.

browser is the entire one-shot Apple2js capture, including any restart.
chapter5 is the separate pre-existing play-5 trace, never spliced into it.
"""
import argparse
import csv
import gzip
import hashlib
import json
import math
from pathlib import Path
import shutil
import struct
import subprocess
import tempfile
import wave

import numpy as np
from PIL import Image
from scipy.signal import lfilter

BASE = Path(__file__).resolve().parents[2] / 'build' / 'karateka'
OUT = BASE / 'apple-export'
HZ, RATE = 1023000, 48000
RES = (560, 192)
RGBA = 560 * 192 * 4
RAM = 0xc000
STATE = (0x60, 0x61, 0x62, 0x6f, 0x70, 0x71, 0x72, 0x7f, 0xb6, 0xb7,
         0x3e, 0x44, 0x4d, 0x90, 0x91, 0xa7, 0x5e, 0x82, 0x84)


def binary(name):
    path = shutil.which(name)
    if not path:
        raise FileNotFoundError(name)
    return path


def browser(add):
    source = BASE / 'apple-browser'
    chunks = sorted(source.glob('*.gz'))
    journal = [json.loads(line) for line in (source / 'timeline.jsonl').read_bytes().splitlines()]
    if not journal or not journal[-1]['final'] or len(journal) != len(chunks):
        raise RuntimeError('Recording is not finalized')
    times, keys, events = [], [], []
    count = 0
    for seq, path in enumerate(chunks):
        data = memoryview(gzip.decompress(path.read_bytes()))
        size, n = struct.unpack_from('<II', data)
        h = json.loads(bytes(data[8:8 + size]))
        frames = h.pop('frames')
        assert seq == h['seq'] and h == journal[seq] and path.stem == f'{seq:05d}'
        pos = 8 + size
        times.extend(np.frombuffer(data, '<u4', count=n, offset=pos).tolist())
        keys.extend(h['keys'])
        events.extend(h['events'])
        pos += 4 * n
        for frame in frames:
            add(frame, data[pos:pos + RAM], data[pos + RAM:pos + RAM + RGBA], seq, pos)
            pos += RAM + RGBA
            count += 1
        assert len(data) == pos and len(times) == h['audio'] and count == h['total']
        if seq % 100 == 0:
            print('chunks', seq + 1, '/', len(chunks), flush=True)
    return journal[-1]['t'], times, keys, events


# Colour decode the saved HGR pages through the same renderer as the take.
# This imports only canvas.mjs. No emulated machine or keyboard is created.
DECODE = """
import fs from 'node:fs';
import {HiresPage2D} from './web/apple/canvas.mjs';
const context={createImageData(w,h){return {data:new Uint8ClampedArray(w*h*4)}}};
const display={context,hiresMode:true,an3State:true,setHiresPage(){}};
const ram=new Uint8Array(8192);
const view=new HiresPage2D(display,1,[{getBuffer:()=>ram}]);
const pages=fs.readFileSync('play-5/pages.hgr');
for(let i=0;i<pages.length;i+=8192){
    ram.set(pages.subarray(i,i+8192));view.refresh();
    const frame=view.imageData.data;
    let pos=0;
    while(pos<frame.length)pos+=fs.writeSync(1,frame,pos,frame.length-pos);
}
"""


def chapter5(add):
    source = BASE / 'play-5'
    trace = json.loads((source / 'run.json').read_bytes())
    duration = trace['end']['cycles'] - trace['start']['cycles']
    edges = np.fromfile(source / 'edges.bin', '<u4').tolist()
    states = (source / 'actors.bin').read_bytes()
    assert len(states) == 256 * len(trace['times']) == 256 * 1118
    with subprocess.Popen([binary('node'), '--input-type=module', '-e', DECODE],
                          cwd=BASE, stdout=subprocess.PIPE) as decoder:
        for i, (t, n) in enumerate(trace['times']):
            rgba = decoder.stdout.read(RGBA)
            assert len(rgba) == RGBA
            frame = dict(t=t, n=n, loop='', scene=5, page=i+1, loading=False)
            add(frame, states[i*256:i*256+256], rgba, '', i*8192)
        assert not decoder.stdout.read() and decoder.wait() == 0
    return duration, edges, trace['keys'], trace['events']


def audio(path, end, times):
    """Exact 1-bit occupancy in each PCM sample, then remove static cone offset.

    Each transition splits its signed step over two successive samples in
    proportion to the fractional cycle. Integrate with a 35 Hz leakage pole,
    combining the box integration and DC blocker without a start-up impulse.
    """
    ticks = np.asarray(times, dtype='int64')
    assert ticks.size and ticks[0] >= 0 and ticks[-1] <= end and np.all(np.diff(ticks) > 0)
    sample, frac = np.divmod(ticks * RATE, HZ)
    frac = frac / HZ
    signs = np.ones(len(ticks))
    signs[1::2] = -1
    length = (end * RATE + HZ // 2) // HZ
    alpha = math.exp(-2 * math.pi * 35 / RATE)
    carry = np.zeros(1)
    peak = 0
    with wave.open(str(path), 'wb') as wav:
        wav.setparams((1, 2, RATE, length, 'NONE', 'not compressed'))
        for start in range(0, length, RATE * 8):
            stop = min(start + RATE * 8, length)
            left, right = np.searchsorted(sample, [start - 1, stop])
            sel = slice(left, right)
            d = np.zeros(stop - start + 2)
            index = sample[sel] - start + 1
            np.add.at(d, index, signs[sel] * (1 - frac[sel]))
            np.add.at(d, index + 1, signs[sel] * frac[sel])
            pcm, carry = lfilter([1], [1, -alpha], d[1:-1], zi=carry)
            peak = max(peak, float(np.max(np.abs(pcm))))
            assert peak < 1.08
            wav.writeframesraw(np.rint(pcm * 30000).astype('<i2').tobytes())
    return dict(samples=length, hz=RATE, peak=round(peak * 30000))


def export(kind):
    OUT.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(dir=OUT) as folder:
        tmp = Path(folder)
        rows = []
        images = {}
        def add(frame, mem, rgba, seq, pos):
            digest = hashlib.sha256(rgba).hexdigest()
            if digest not in images:
                images[digest] = f'p{len(images)}.png'
                Image.frombytes('RGBA', RES, bytes(rgba)).save(tmp / images[digest], compress_level=1)
            t = frame['t']
            row = dict(index=len(rows)+1, cycles=t, seconds=f'{t/HZ:.9f}', duration_cycles=0,
                       scene=frame['scene'], loop=frame['loop'], loading=int(frame['loading']),
                       page=frame['page'], hgr=frame['n'], chunk=seq, offset=pos)
            row.update(frame.get('regs', {}) | {'cycles': t})
            row.update({f'zp_{x:02x}': mem[x] for x in STATE})
            row['rgba_sha256'] = digest
            rows.append(row)
        end, edges, keys, events = (browser if kind == 'browser' else chapter5)(add)
        for i, row in enumerate(rows):
            row['duration_cycles'] = (rows[i+1]['cycles'] if i+1 < len(rows) else end) - row['cycles']
            assert row['duration_cycles'] > 0
        with (tmp / 'frames.csv').open('w', newline='', encoding='utf8') as f:
            out = csv.DictWriter(f, fieldnames=rows[0])
            out.writeheader()
            out.writerows(rows)
        (tmp / 'events.json').write_text(json.dumps(dict(keys=keys, events=events)), encoding='utf8')
        print(kind, 'flips', len(rows), 'unique', len(images), 'edges', len(edges), 'seconds', end/HZ, flush=True)
        sound = audio(tmp / 'speaker.wav', end, edges)
        Image.new('RGBA', RES, (0, 0, 0, 255)).save(tmp / 'initial.png')
        # Use cumulative (not per-frame) rounding to avoid time drift. The
        # duplicate at the last microsecond closes the final held frame.
        timeline = [(0, 'initial.png')] + [(r['cycles'], images[r['rgba_sha256']]) for r in rows]
        timeline.append((end - 1, timeline[-1][1]))
        usec = [(ts*1000000 + HZ//2)//HZ for ts, name in timeline]
        with (tmp / 'frames.ffconcat').open('w', encoding='ascii') as f:
            f.write('ffconcat version 1.0\n')
            for i, (_, name) in enumerate(timeline):
                f.write(f'file {name}\noption framerate 1000000\n')
                if i + 1 < len(timeline):
                    f.write(f'duration {(usec[i+1]-usec[i])/1000000:.6f}\n')
        print('Encoding', kind, flush=True)
        subprocess.run([binary('ffmpeg'), '-v', 'error', '-nostdin', '-f', 'concat',
                        '-safe', '0', '-i', 'frames.ffconcat', '-i', 'speaker.wav',
                        '-vf', 'setsar=16/35,format=yuv420p', '-c:v', 'libx264',
                        '-crf', '12', '-preset', 'veryfast', '-bf', '0', '-threads', '4',
                        '-fps_mode', 'passthrough', '-enc_time_base:v', '1:1023000',
                        '-video_track_timescale', str(HZ), '-c:a', 'aac', '-b:a', '160k',
                        '-movflags', '+faststart', 'movie.mp4'], cwd=tmp, check=True)
        probe = json.loads(subprocess.check_output([binary('ffprobe'), '-v', 'error',
                           '-show_entries', 'stream=codec_name,duration,time_base,width,height,sample_aspect_ratio,display_aspect_ratio',
                           '-of', 'json', 'movie.mp4'], cwd=tmp))
        v, a = probe['streams']
        pts = subprocess.check_output([binary('ffprobe'), '-v', 'error', '-select_streams', 'v',
                                       '-show_entries', 'packet=pts', '-of', 'csv=p=0', 'movie.mp4'], cwd=tmp)
        decoded = [int(t) for t in pts.splitlines() if t.strip()]
        assert len(decoded) == len(timeline), (len(decoded), len(timeline))
        error = max(abs(ts - actual) for (ts, _), actual in zip(timeline, decoded))
        print(probe, 'max PTS error cycles', error, flush=True)
        assert v['time_base'] == f'1/{HZ}' and error <= 1 and v['display_aspect_ratio'] == '4:3'
        assert all(abs(float(stream['duration']) - end / HZ) < .003 for stream in (v, a))
        active = [r for r in rows if not r['loading']]
        counts = {}
        for r in active:
            k = f"{r['scene']}/{r['loop']}"
            counts[k] = counts.get(k, 0) + 1
        status = dict(source='apple-browser' if kind == 'browser' else 'play-5',
                      clock_hz=HZ, end_cycle=end, frames=len(rows), active_scene_loop_counts=counts,
                      last_active=active[-1], trailing_loading_frames=len(rows)-active[-1]['index'],
                      edges=len(edges), audio=sound, pts_max_error_cycles=error, streams=probe['streams'])
        (tmp / 'report.json').write_text(json.dumps(status, indent=2), encoding='utf8')
        dest = OUT / kind
        dest.mkdir(exist_ok=True)
        for name in ['movie.mp4', 'speaker.wav', 'frames.csv', 'events.json', 'report.json']:
            (tmp / name).replace(dest / name)
        print('Saved', dest, flush=True)


if __name__ == '__main__':
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('source', choices=('browser', 'chapter5', 'both'), default='both', nargs='?')
    mode = ap.parse_args().source
    for project in (['chapter5', 'browser'] if mode == 'both' else [mode]):
        export(project)
