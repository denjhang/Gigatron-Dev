"""Compare changed Canvas PNGs with every physical GT scan in one demo.

    python check_canvas_route.py 3320bd9b [--partial]
    python check_canvas_route.py --session PATH --reference PATH/verified.json

The sink only publishes changes. Each uninterrupted run of identical physical
scans therefore requires one PNG, including black frames and transitions.
Both browser clocks are measured independently. Neither is a GPU timestamp.
"""
import argparse
from bisect import bisect_left
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor
import csv
import hashlib
import io
import json
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

import numpy as np
from PIL import Image

BASE = Path(__file__).resolve().parents[2] / 'build' / 'karateka'
WEB = BASE / 'web'
GT_HZ = 6250000
SCAN = 104200
SCAN_MS = 1000 * SCAN / GT_HZ
ROM = '3b3be025f31b1e9158d61b37ef7393e4fcd536f43ce89e707823c307e43c1e59'


def require(test, detail):
    if not test:
        raise ValueError(detail)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def locate(name):
    if Path(name).is_dir():
        return Path(name).resolve()
    matches = [p for p in (BASE / 'browser-captures').iterdir()
               if p.is_dir() and p.name.endswith(name)]
    require(len(matches) == 1, f'Capture suffix {name!r} is absent or ambiguous')
    return matches[0]


def journal(path, partial):
    data = path.read_bytes()
    if data and not data.endswith(b'\n'):
        require(partial, f'Incomplete final record in {path}')
        data = data[:data.rfind(b'\n')+1]
    return [json.loads(line) for line in data.splitlines()]


def physical(path):
    """Keep all transitions from the first red title until its actual return."""
    log = json.loads(path.read_bytes())
    size = 120 * 160
    require(path.with_suffix('.bin').stat().st_size == size * log['images'],
            'Scan JSON and binary disagree. Wait for scan.mjs to finish.')
    pixels = np.memmap(path.with_suffix('.bin'), 'u1', 'r').reshape(-1, 120, 160)
    require(int(pixels.max()) < 64, 'Invalid physical colour')
    index = {sha(a): i for i, a in enumerate(pixels)}
    require(len(index) == len(pixels), 'Physical image index is not unique')
    black = index.get(sha(bytes(size)))
    scans = log['scans']
    title = lambda s: s['ready'] and s['screen'] == 15 and s['opening'] == 6
    start = next((i for i, s in enumerate(scans) if title(s)), None)
    require(start is not None, 'Missing original red title in verified.json')
    finish = next((i for i, s in enumerate(scans) if s['screen'] == 6 and s['ready']), None)
    require(finish is not None and start < finish, 'Missing screen 6 in verified.json')
    stop = next((i for i in range(finish+1, len(scans)) if title(scans[i])), None)
    require(stop is not None and scans[start]['image'] == scans[stop]['image'],
            'Physical reference did not return to the identical red title')
    runs, errors = [], []
    for i in range(start, stop+1):
        s = scans[i]
        if s['v'] != i or (i > 0 and s['t'] - scans[i-1]['t'] != SCAN):
            errors.append(dict(v=i, reason='nonconsecutive physical scan', ticks=s['t']))
        if s['different'] or s['lit'] != (0 if s['image'] == black else 5):
            errors.append(dict(v=i, reason='Mode 2 raster', different=s['different'], lit=s['lit']))
        if s['image'] not in (s['snap'], s['end']):
            errors.append(dict(v=i, reason='raster differs from both bounding images',
                               image=s['image'], before=s['snap'], after=s['end']))
        if not runs or s['image'] != runs[-1]['image']:
            runs.append({k: s[k] for k in ('v', 't', 'image', 'screen', 'ready', 'opening', 'n', 'display')})
        runs[-1]['lastV'] = i
    require(sum(r['image'] == runs[0]['image'] for r in runs) == 2,
            'Red title occurs more than twice in the physical route')
    info = dict(gt1=log['hash'], sd=log['sdHash'], firstScan=start, endingScan=finish,
                lastScan=stop, scans=stop-start+1, changesIncludingTitle=len(runs),
                endingImage=scans[finish]['image'], actionCount=len(log['commits']),
                blackRuns=[dict(firstV=r['v'], lastV=r['lastV'], screen=r['screen'],
                                durationMs=round((r['lastV']-r['v']+1) * SCAN_MS, 3))
                           for r in runs if r['image'] == black])
    return runs, pixels, index, info, errors


def decode(folder, row):
    """Return the logical picture and verify every sample of the Mode 2 raster."""
    name = f"frame{row['seq']:06d}.png"
    require(row['file'] == name, f'Frame naming mismatch for {name}')
    blob = (folder / name).read_bytes()
    require(row['sha256'] == sha(blob), f'PNG checksum mismatch for {name}')
    with Image.open(io.BytesIO(blob)) as im:
        require(im.size == (640, 480), f'Incorrect canvas size in {name}')
        rgba = np.asarray(im.convert('RGBA'))
    rgb = rgba[::4, ::4, :3] // 85
    picture = rgb @ np.array([1, 4, 16], dtype='u1')
    # Compare RGBA words (including the two dark lines) at all 307,200
    # positions. A correct sample at the top left cannot hide a torn row.
    expected = np.full((120, 4, 160, 4), 0xff000000, dtype='<u4')
    red, green, blue = rgb.astype('u4').transpose(2, 0, 1)
    color = 0xff000000 | ((red | green << 8 | blue << 16) * 85)
    expected[:, ::2] = color[:, None, :, None]
    actual = rgba.view('<u4').reshape(120, 4, 160, 4)
    return picture, int(np.count_nonzero(expected != actual))


def browser(folder, rows, index, pixels, title, workers):
    def probe(row):
        try:
            picture, wrong = decode(folder, row)
            image = index.get(sha(picture))
            if image is not None and not np.array_equal(picture, pixels[image]):
                image = None
            return dict(row, image=image, rasterErrors=wrong)
        except (ValueError, OSError) as exc:
            return dict(row, image=None, rasterErrors=None, error=str(exc))
    active = []
    with ThreadPoolExecutor(max_workers=workers) as pool:
        for item in pool.map(probe, rows):
            if not active and item['image'] != title:
                continue  # Boot ROM, before the game draws the red title.
            active.append(item)
            if len(active) > 1 and item['image'] == title:
                break
    require(active, 'No matching first red title in the browser stream')
    return active


def align(expected, actual):
    """Exact longest common subsequence of image IDs with no timing warps.

    A missing change cannot shift every subsequent comparison by one. Every
    nonpaired image on either side is still a failure, including duplicates.
    """
    positions = defaultdict(list)
    for i, image in enumerate(expected):
        positions[image].append(i)
    ends, nodes = [], []
    for j, image in enumerate(actual):
        for i in reversed(positions.get(image, ())):
            k = bisect_left(ends, i)
            if k < len(ends) and ends[k] == i:
                continue
            node = i, j, nodes[k-1] if k else None
            if k == len(ends):
                ends.append(i)
                nodes.append(node)
            else:
                ends[k], nodes[k] = i, node
    path = []
    node = nodes[-1] if nodes else None
    while node:
        i, j, node = node
        path.append((i, j))
    return path[::-1]


def differences(folder, row, target):
    if 'error' in row:
        return dict(error=row['error'])
    image, _ = decode(folder, row)
    ys, xs = np.nonzero(image != target)
    return dict(pixels=len(ys), bounds=[int(xs.min()), int(ys.min()), int(xs.max()), int(ys.max())]
                if len(ys) else None)


def compare(folder, runs, active, pixels, partial, info):
    expected = [s['image'] for s in runs]
    actual = [r['image'] for r in active]
    pairs = align(expected, actual)
    returned = len(active) > 1 and actual[-1] == expected[0]
    covered = pairs[-1][0]+1 if partial and not returned else len(expected)
    # In prefix mode, do not claim a final duration for a still-held page.
    table, edits, gaps, raster, timing = [], [], [], [], []
    last_i = last_j = -1
    for j, b in enumerate(active):
        if b.get('rasterErrors') != 0:
            raster.append(dict(seq=b['seq'], errors=b['rasterErrors'], reason=b.get('error')))
        if j and (b['seq'] != active[j-1]['seq']+1 or b['clock'] < active[j-1]['clock']
                  or b['ms'] < active[j-1]['ms'] or b['context'] != active[0]['context']
                  or b.get('state') != 'running'):
            gaps.append(dict(previous=active[j-1]['seq'], seq=b['seq'], clock=b['clock'], ms=b['ms']))
    for i, j in pairs + [(covered, len(active))]:
        if i > last_i+1 or j > last_j+1:
            missing = [dict(runs[k], index=k) for k in range(last_i+1, i)]
            extra = [active[k] for k in range(last_j+1, j)]
            near = [dict(seq=b['seq'], v=a['v'], **differences(folder, b, pixels[a['image']]))
                    for a, b in zip(missing, extra)]
            edits.append(dict(afterSeq=active[last_j]['seq'] if last_j >= 0 else None,
                              missing=missing, extra=extra, positionalDifferences=near))
        if j == len(active):
            break
        a, b = runs[i], active[j]
        gt = 1000 * (a['t'] - runs[0]['t']) / GT_HZ
        ctx = 1000 * (b['clock'] - active[0]['clock'])
        wall = b['ms'] - active[0]['ms']
        row = dict(**a, seq=b['seq'], file=b['file'], pngSha256=b.get('sha256'), gtMs=round(gt, 3),
                   canvasMs=round(wall, 3), audioMs=round(ctx, 3),
                   canvasDriftMs=round(wall-gt, 3), audioDriftMs=round(ctx-gt, 3),
                   canvasMinusAudioMs=round(wall-ctx, 3), rasterErrors=b['rasterErrors'])
        if last_i >= 0 and i == last_i+1 and j == last_j+1:
            duration = 1000 * (a['t'] - runs[last_i]['t']) / GT_HZ
            dw = b['ms'] - active[last_j]['ms'] - duration
            dc = 1000 * (b['clock'] - active[last_j]['clock']) - duration
            row.update(previousHoldMs=round(duration, 3), canvasHoldErrorMs=round(dw, 3),
                       audioHoldErrorMs=round(dc, 3))
            if abs(dw) >= SCAN_MS or abs(dc) >= SCAN_MS:
                timing.append(dict(afterSeq=active[last_j]['seq'], **row))
        table.append(row)
        last_i, last_j = i, j
    ending = [b['seq'] for b in active if b['image'] == info['endingImage']]
    complete = returned and bool(ending)
    pixel_exact = not (gaps or raster or edits)
    summary = dict(titleSeq=active[0]['seq'], lastSeq=active[-1]['seq'], endingSeq=ending,
                   returnedToTitle=returned, complete=complete,
                   referenceChangesCompared=covered, observedChanges=len(active), matched=len(pairs),
                   missing=covered-len(pairs), extra=len(active)-len(pairs),
                   sequenceErrors=gaps, rasterErrors=raster, pixelExact=pixel_exact,
                   comparisonsByScreen=dict(Counter(row['screen'] for row in table)),
                   clockIntervalThresholdMs=SCAN_MS, timingOutliers=len(timing),
                   canvasLateByOneScan=sum(r['canvasHoldErrorMs'] >= SCAN_MS for r in timing),
                   consumerLateByOneScan=sum(r['audioHoldErrorMs'] >= SCAN_MS for r in timing),
                   canvasEarlyByOneScan=sum(r['canvasHoldErrorMs'] <= -SCAN_MS for r in timing),
                   consumerEarlyByOneScan=sum(r['audioHoldErrorMs'] <= -SCAN_MS for r in timing),
                   maxAbsCanvasHoldErrorMs=max(abs(r.get('canvasHoldErrorMs', 0)) for r in table),
                   maxAbsAudioHoldErrorMs=max(abs(r.get('audioHoldErrorMs', 0)) for r in table),
                   lastAligned=table[-1], edits=edits, timingDetails=timing)
    return summary, table


def check(folder, path, partial, workers):
    runs, pixels, index, info, errors = physical(path)
    events = journal(folder / 'events.jsonl', partial)
    page = next(e for e in events if e['what'] == 'page')
    query = parse_qs(urlsplit(page['url']).query)
    program = query.get('gt1')
    require(program in (['karateka-sd.gt1'], ['karateka-1984-128.gt1']), 'Expected the SD game URL')
    require(sha((WEB / 'gt' / program[0]).read_bytes()) == info['gt1'], 'Game alias differs from GT1')
    files = {name: sha((WEB / 'gt' / name).read_bytes())
             for name in ('karateka-sd.gt1', 'sd.vhd', 'gigatron.rom')}
    require(files['karateka-sd.gt1'] == info['gt1'] and files['sd.vhd'] == info['sd']
            and files['gigatron.rom'] == ROM, 'Served assets differ from the physical reference')
    rows = journal(folder / 'frames.jsonl', partial)
    active = browser(folder, rows, index, pixels, runs[0]['image'], workers)
    result, table = compare(folder, runs, active, pixels, partial, info)
    exact = result['pixelExact'] and not errors
    result.update(session=folder.name, partial=partial, reference=str(path), physical=info,
                  physicalErrors=errors, currentServedFiles=files, page=page,
                  scope='Changed Canvas pixels only. Repeated identical refreshes are not uploaded. '
                        'The browser log records a URL, not a historical binary digest. '
                        'Wall time includes scheduling. No GPU completion timestamp is available.',
                  prefixExact=exact, passed=bool(exact and result['complete'] and not result['timingOutliers']))
    output = BASE / 'browser-video' / folder.name
    output.mkdir(exist_ok=True, parents=True)
    stem = 'route-partial' if partial else 'route'
    with (output / (stem+'.csv')).open('w', newline='', encoding='utf8') as f:
        fields = dict.fromkeys(k for row in table for k in row)
        writer = csv.DictWriter(f, fieldnames=list(fields))
        writer.writeheader()
        writer.writerows(table)
    (output / (stem+'.json')).write_text(json.dumps(result, indent=2), encoding='utf8')
    print(output / (stem+'.json'))
    print(json.dumps({k: result[k] for k in ('complete', 'passed', 'prefixExact', 'titleSeq',
                     'lastSeq', 'endingSeq', 'matched', 'missing', 'extra', 'timingOutliers',
                     'canvasLateByOneScan', 'consumerLateByOneScan')}))
    return result['passed'] or (partial and exact and not result['timingOutliers'])


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('capture', nargs='?', help='session directory or unique suffix')
    parser.add_argument('--session', help='session directory or unique suffix')
    parser.add_argument('--reference', type=Path, default=WEB / 'pair/verified.json')
    parser.add_argument('--partial', action='store_true', help='compare an unfinished browser prefix')
    parser.add_argument('--workers', type=int, default=4, help='concurrent PNG decoders')
    opts = parser.parse_args()
    if not (opts.session or opts.capture):
        parser.error('A browser session is required')
    raise SystemExit(0 if check(locate(opts.session or opts.capture), opts.reference,
                                opts.partial, opts.workers) else 1)
