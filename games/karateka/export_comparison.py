"""Join verified GT browser frames and archived Apple II pages for visual review.

The GT audio clock and the GT-only audio track are preserved. The Apple side
is a visual reference by page. Akuma uses different live inputs, so label
parallel action ordinals and the explicit switch to the last hit. Never use
a nearest-image search to silently choose a better match.
"""
import argparse
from bisect import bisect_right
import csv
from functools import lru_cache
import gzip
import hashlib
import io
import json
from pathlib import Path
import subprocess
import sys
import tempfile

from PIL import Image, ImageDraw, ImageFont

sys.path.insert(0, str(Path(__file__).resolve().parent))
from apple_export import BASE, DECODE, OUT, RAM, RES, RGBA, binary, chapter5

HZ = 48000
PAIR = BASE / 'web/pair'
COLD = OUT / 'browser'
LABELS = ('片头', '月下塔楼', '山崖', '城门', '宫殿与飞鹰', '决战与团聚')


def rows(path):
    with path.open(encoding='utf-8-sig', newline='') as stream:
        return list(csv.DictReader(stream))


@lru_cache(maxsize=2)
def chunk(number):
    return gzip.decompress((BASE / 'apple-browser' / f'{number:05d}.gz').read_bytes())


def source_images(needed):
    pages = {(int(r['scene']), int(r['page'])): r for r in rows(COLD / 'frames.csv')
             if r['loading'] == '0' and (r['scene'] != '0' or r['loop'] == '0')}
    tower = subprocess.check_output(['node', '--input-type=module', '-e',
        DECODE.replace('play-5/pages.hgr', 'web/pair/play-1.hgr')], cwd=BASE)
    assert len(tower) == RGBA
    final = {}
    archived = {int(f['page']): f for f in rows(OUT / 'chapter5/frames.csv')}

    def store(f, ram, color, *extra):
        if (5, f['page']) in needed:
            final[f['page']] = color
    chapter5(store)

    @lru_cache(maxsize=2)
    def read(scene, page):
        if scene == 1:
            return Image.frombytes('RGBA', RES, tower), 'tower', ''
        if scene == 5:
            f = archived[page]
            raw, archive = final[page], 'play-5'
        else:
            f = pages[scene, page]
            start = int(f['offset']) + RAM
            raw = chunk(int(f['chunk']))[start:start+RGBA]
            archive = 'browser'
        assert hashlib.sha256(raw).hexdigest() == f['rgba_sha256'], (scene, page)
        return Image.frombytes('RGBA', RES, raw), archive, f['seconds']
    return read


def alignment(scan, audit):
    slots = {}
    boss = [c for c in scan['commits'] if c['screen'] == 4]
    hit = next(c['n'] for c in boss if c['action'] == 1)
    won = next(c['n'] for c in scan['audio'] if c['id'] == 14)
    rescue = next(c['n'] for c in boss if c['action'] == 6)
    assert won - hit == 6 and rescue > won
    last = boss[-1]['n']
    for r in audit['rows']:
        v = r['v']
        if v is None:
            continue
        s, p, n = r['scene'], r['id'], r['n']
        how = '按原盘页号'
        if s == 1:
            how = '塔楼快照'
        elif s == 5 and n:
            if n < hit:
                how = '打法不同，按动作序号并列'
            elif n <= won:
                p, how = 1049 + n - hit, '按最后一击及胜利曲对齐'
            elif n < rescue:
                p, how = 1055, '胜利曲结束，等待起步'
            else:
                p = 1056 + round(40 * (n-rescue)/(last-rescue))
                how = '按接近公主的进度对齐'
        elif s == 5:
            how = '按团聚页号'
        assert v not in slots
        slots[v] = (s, p, how)
    assert len(slots) == 4973
    assert sum(s in (2, 3, 4) for s, p, key in slots.values()) == 4362
    return slots


def emit(session):
    folder, = (BASE / 'browser-captures').glob('*'+session)
    dest = BASE / 'browser-video' / folder.name
    route = json.loads((dest / 'route.json').read_bytes())
    scan = json.loads((PAIR / 'verified.json').read_bytes())
    audit = json.loads((PAIR / 'verified-audit.json').read_bytes())
    assert scan['hash'] == audit['hash'] == route['physical']['gt1']
    assert route['complete'] and route['prefixExact']
    movie = json.loads((dest / 'demo-timing.json').read_bytes())
    runs = {int(r['v']): r for r in rows(dest / 'route.csv')}
    assert len(runs) == route['matched']
    slots = alignment(scan, audit)
    changes = sorted(runs)
    origin = movie['first_sample']
    length = movie['end_sample'] - origin
    assert movie['first_canvas'] == int(runs[changes[0]]['seq'])
    assert movie['last_canvas'] == int(runs[changes[-1]]['seq'])
    pts = [round(float(runs[v]['audioMs'])*48) for v in changes]
    assert pts[0] == 0 and pts[-1] < length
    read = source_images({(s,p) for s,p,_ in slots.values()})
    records = []
    heading = ImageFont.truetype('msyhbd.ttc', 21)
    small = ImageFont.truetype('msyh.ttc', 18)
    ink, gold, muted = '#edf1f7', '#f5cc85', '#b7cbe0'
    last = None
    with tempfile.TemporaryDirectory(dir=dest) as tmp:
        root = Path(tmp)
        for v in sorted(slots.keys() | runs.keys()):
            k = bisect_right(changes, v) - 1
            assert k >= 0
            current = runs[changes[k]]
            assert changes[k] <= v <= int(current['lastV'])
            stamp = pts[k]
            # A new Apple page can correspond to an unchanged GT bitmap.
            # Interpolate only those page markers between adjacent Canvas PTS.
            if v != changes[k]:
                stamp += round((pts[k+1]-pts[k])*(v-changes[k])/(changes[k+1]-changes[k]))
            if v in slots:
                scene, page, method = slots[v]
            if v == changes[-1]:
                scene, page, method = 0, 6, '通关后返回标题'
            left, archive, seconds = read(scene, page)
            label = {'tower':'塔楼快照', 'browser':'冷启动录制', 'play-5':'决战通关存档'}[archive]
            if last != current['file']:
                raw = (folder / current['file']).read_bytes()
                assert hashlib.sha256(raw).hexdigest() == current['pngSha256']
                right = Image.open(io.BytesIO(raw)).convert('RGB')
                assert right.size == (640,480)
                last = current['file']
            rec = dict(pts=stamp, seconds=stamp/HZ, vga=v, seq=int(current['seq']),
                       scene=scene, page=page, appleSource=archive, appleSeconds=seconds,
                       pairing=method, applePageMarker=int(v in slots), canvasChange=int(v in runs))
            im = Image.new('RGB', (1328, 600), '#0f1821')
            im.paste(left.resize((640,480), Image.Resampling.NEAREST), (16,54))
            im.paste(right, (672,54))
            pen = ImageDraw.Draw(im)
            pen.text((16,11), 'Apple II    /    '+label, font=heading, fill=ink)
            pen.text((672,11), 'Gigatron    /    128K7S8    ·    Mode 2', font=heading, fill=ink)
            pen.text((655,15), f'{LABELS[scene]}    {scene} / {page}', font=small, fill=gold, anchor='ra')
            pen.text((1310,15), f"Canvas {rec['seq']}    /    VGA {v}", font=small, fill=gold, anchor='ra')
            pen.text((16,553), method, font=small, fill=muted)
            pen.text((672,553), '右侧为网页原始画面与声音，按 Web Audio 时钟播放', font=small, fill=muted)
            im.save(root / f'{len(records):05d}.png', compress_level=1)
            records.append(rec)
        assert sum(r['canvasChange'] for r in records) == route['matched']
        assert sum(r['applePageMarker'] for r in records) == len(slots)
        with (dest / 'side-by-side.csv').open('w', encoding='utf-8-sig', newline='') as fp:
            writer = csv.DictWriter(fp, list(records[0]))
            writer.writeheader()
            writer.writerows(records)
        encode(root, dest, [r['pts'] for r in records] + [length-1], length)


def encode(root, dest, points, length):
    movie = dest / 'side-by-side.mp4'
    playlist = root / 'frames.ffconcat'
    with playlist.open('w', encoding='utf-8') as f:
        f.write('ffconcat version 1.0\n')
        for i, t in enumerate(points):
            f.write(f"file '{min(i,len(points)-2):05d}.png'\noption framerate 48000\n")
            if i+1 < len(points):
                us = round(points[i+1]*1e6/HZ) - round(t*1e6/HZ)
                assert us > 0
                f.write(f'duration {us/1e6:.6f}\n')
    subprocess.run([binary('ffmpeg'), '-y', '-v', 'error', '-nostdin', '-threads', '2',
        '-f', 'concat', '-safe', '0', '-i', playlist, '-i', dest/'demo.mp4',
        '-map', '0:v:0', '-map', '1:a:0', '-vf', 'format=yuv420p', '-c:v', 'libx264',
        '-crf', '11', '-preset', 'veryfast', '-threads', '3', '-bf', '0', '-fps_mode', 'passthrough',
        '-enc_time_base:v', '1:48000', '-video_track_timescale', '48000',
        '-c:a', 'copy', '-movflags', '+faststart', movie], check=True)
    probe = binary('ffprobe')
    raw = subprocess.check_output([probe,'-v','error','-select_streams','v','-show_entries',
        'packet=pts','-of','csv=p=0',movie])
    measured = [int(x) for x in raw.splitlines()]
    error = max(abs(a-b) for a,b in zip(points,measured,strict=True))
    assert error <= 1
    streams = json.loads(subprocess.check_output([probe, '-v', 'error', '-show_entries',
        'stream=codec_name,width,height,duration,nb_frames', '-of', 'json', movie]))['streams']
    assert len(streams)==2 and all(abs(float(s['duration'])-length/HZ)<.004 for s in streams)
    def audio_digest(path):
        return subprocess.check_output([binary('ffmpeg'),'-nostdin','-v','error','-i',path,
            '-map','0:a:0','-c:a','copy','-f','hash','-hash','sha256','-']).decode().strip()
    digest = audio_digest(movie)
    assert digest == audio_digest(dest/'demo.mp4')
    print(movie, streams, digest, 'max_pts_error', error)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('session')
    emit(parser.parse_args().session)
