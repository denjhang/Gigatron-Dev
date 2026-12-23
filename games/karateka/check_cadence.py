"""Compare Apple II HGR flip intervals with captured 128K Gigatron scanout.

Read-only. Use the existing original captures. No simulator or sound device is
started. Timings in apple_steps() are in seconds, indexed by one-based page.
"""
import argparse
from bisect import bisect_right
from collections import defaultdict
from functools import lru_cache
import json
from pathlib import Path
from statistics import mean, median

ROOT = Path(__file__).resolve().parents[2]
BUILD = ROOT / 'build' / 'karateka'
PAIR = BUILD / 'web' / 'pair'
APPLE_HZ = 1_023_000
GT_HZ = 6_250_000


def read(path):
    return json.loads(path.read_bytes())


@lru_cache(None)
def capture(scene):
    folder = 'opening' if scene == 0 else f'play-{scene}'
    return read(BUILD / folder / 'run.json')


@lru_cache(None)
def speaker_cycles(scene):
    """Cycles consumed by synchronous Apple speaker routines after each flip."""
    catalog = read(BUILD / 'gt-audio.json')
    result = defaultdict(int)
    for event in capture(scene)['events']:
        if scene:
            _, page, pc = event[:3]
            param, variant = (event[13] if pc == 0xd00 else event[14]), event[15]
        else:
            page, _, pc, param, variant = event[:5]
        if pc == 0xd00:
            track = catalog['refs'][f'music-{0 if scene == 1 else scene}-{param:04x}']
        elif pc == 0xdc0:
            track = 23 + 7 * variant + (30, 40, 18, 4, 5, 6, 7).index(param)
        elif 0xc40 <= pc <= 0xc52 and (pc - 0xc40) % 3 == 0:
            track = 16 + (pc - 0xc40) // 3
        else:
            continue
        result[page] += catalog['tracks'][track]['cycles']
    return dict(result)


@lru_cache(None)
def flip_times(scene):
    data = capture(scene)
    return ([t for t, _ in data['times']] if scene else
            [frame['t'] for frame in data['frames']])


@lru_cache(None)
def apple_steps(scene):
    """Map page i to seconds held before flip i+1, minus speaker time.

    Includes movie pages. The last page has no following flip and is omitted.
    For gameplay use scene 2..5, the same numbers as play-*/run.json.
    """
    times = flip_times(scene)
    audio = speaker_cycles(scene)
    return {i: (b - a - audio.get(i, 0)) / APPLE_HZ
            for i, (a, b) in enumerate(zip(times, times[1:]), 1)}


# Original page boundaries in the existing route. Keep the short films outside
# active play, including the interruption during the second cliff encounter.
STARTS = {2: [9, 234, 541, 793, 1224, 1494, 1831],
          3: [3, 204, 452, 733, 1007], 4: [7, 343, 531, 710, 886], 5: [1]}
OFFSETS = {2: 0, 3: 7, 4: 12, 5: 17}
ACTIONS = ('duel', 'down', 'travel', 'gate', 'door', 'hawk', 'princess', 'lost')
ACTOR = (96, 97, 98, 111, 112, 113, 114, 127, 182, 183)
BAND_START = (480 - 58 * 4) * 200  # clocks from fighter row 58 to the scan timestamp


def original(scene):
    """Return active flips and their actor pose, facing, position and health."""
    cuts = {2: [(1, 8), (180, 214)], 3: [(1, 2), (149, 183)],
            4: [(1, 6)], 5: [(1097, 1118)]}[scene]
    for _, stage, lo, hi in read(Path(__file__).with_name('entrances.json')):
        if stage == scene:
            cuts.append((lo, hi))
    raw = (BUILD / f'play-{scene}' / 'actors.bin').read_bytes()
    assert len(raw) == 256 * len(flip_times(scene))
    rows = []
    for i in range(1, len(raw) // 256 + 1):
        if any(lo <= i <= hi for lo, hi in cuts):
            continue
        z = raw[(i - 1) * 256:i * 256]
        encounter = OFFSETS[scene] + bisect_right(STARTS[scene], i) - 1
        # Seven death poses precede walking, even where $82 stays at 1.
        if z[0x4d] == 5:
            action = 'hawk'
        elif z[0x4d] == 2:
            action = 'princess'
        elif z[0x5e]:
            action = 'duel' if scene != 5 or z[0x44] == 4 else 'duel-pre-965'
        else:
            if raw[(i - 2) * 256 + 0x5e]:
                down = i
            if i - down < 7:
                action = 'down'
            elif scene == 4:
                action = 'travel' if 329 <= i <= 342 or 517 <= i <= 530 or 696 <= i <= 709 else 'door'
            else:
                action = 'gate' if encounter == 11 else 'travel'
        rows.append((i, (scene, encounter, action), [z[k] for k in ACTOR]))
    return rows


def apple_interval(scene, i):
    """(motion, wall) seconds for flip i to i+1."""
    seconds = apple_steps(scene)[i]
    return seconds, seconds + speaker_cycles(scene).get(i, 0) / APPLE_HZ


def visible(commit, scans):
    # Same binding as audit_frames.py, independent of image similarity.
    v = commit['v']
    if scans[v]['t'] - BAND_START < commit['t']:
        v += 1
    if v < len(scans):
        scan = scans[v]
        if (scan['lit'] == 5 and not scan['different'] and
                scan['image'] == commit['image'] and
                0 <= scan['t'] - BAND_START - commit['t'] < 104200):
            return v
    return None


def gt_intervals(log):
    scans = log['scans']
    cues = sorted((e['t'], e['end']) for e in log['audio'] if 'end' in e)
    index = 0
    points = []
    groups = defaultdict(list)
    samples = {}
    for c in log['commits']:
        key = (c['screen'] + 1, c['encounter'], ACTIONS[c['action']])
        points.append((c, key, visible(c, scans)))
    for (c, key, v), (d, other, w) in zip(points, points[1:]):
        if key != other or v is None or w is None or w <= v:
            continue
        # Exclude movies, scene load and the deliberate wait for demo takeover.
        if any(not s['ready'] or s['screen'] != c['screen'] for s in scans[v:w]):
            continue
        if c['n'] == 1 and scans[w]['t'] - scans[v]['t'] >= GT_HZ:
            continue
        start, end = scans[v]['t'] - BAND_START, scans[w]['t'] - BAND_START
        while index < len(cues) and cues[index][1] <= start:
            index += 1
        busy, last = 0, start
        for j in range(index, len(cues)):
            a, b = cues[j]
            if a >= end:
                break
            busy += max(0, min(b, end) - max(a, last))
            last = max(last, b)
        interval = (end - start - busy) / GT_HZ, (end - start) / GT_HZ
        samples[c['n']] = interval
        groups[key].append(interval)
    return points, groups, samples


def stats(intervals):
    if not intervals:
        return {'count': 0}
    motion, wall = zip(*intervals)
    quiet = [a for a, b in intervals if a == b]
    return dict(count=len(intervals), mean_ms=round(1000 * mean(motion), 2),
                median_ms=round(1000 * median(motion), 2),
                quiet_count=len(quiet), quiet_ms=round(1000 * mean(quiet), 2) if quiet else None,
                wall_ms=round(1000 * mean(wall), 2), wall_s=round(sum(wall), 3))


def paired_summary(pairs):
    if not pairs:
        return {'count': 0}
    left, right = zip(*pairs)
    def errors(k):
        diffs = sorted(abs(a[k] - b[k]) for a, b in pairs)
        return dict(drift_pct=round(100 * (sum(x[k] for x in right) / sum(x[k] for x in left) - 1), 3),
                    mae_ms=round(mean(diffs) * 1000, 2),
                    p95_ms=round(diffs[int((len(diffs) - 1) * .95)] * 1000, 2))
    return dict(count=len(pairs), apple=stats(left), gt=stats(right),
                motion=errors(0), wall=errors(1))


def film(log):
    """Only consecutive pages of a single clip, including all sound."""
    result = {}
    for name, screen, scene, lo, hi in [('title_story', 15, 0, 6, 228),
                                        ('villain', 15, 0, 229, 344),
                                        ('climb', 11, 2, 1, 8)]:
        points = []
        for s in log['scans']:
            if s['n'] or s['screen'] != screen or not s['ready'] or not lo <= s['opening'] <= hi:
                continue
            if not points or points[-1]['opening'] != s['opening']:
                points.append(s)
        a2, gt = [], []
        for a, b in zip(points, points[1:]):
            if a['opening'] + 1 != b['opening']:
                continue
            a2.append(apple_interval(scene, a['opening'])[1])
            gt.append((b['t'] - a['t']) / GT_HZ)
        result[name] = dict(paired=len(a2), possible=hi - lo,
                            apple_wall_s=round(sum(a2), 3), gt_wall_s=round(sum(gt), 3))
    return result


def report(log):
    points, gt, samples = gt_intervals(log)
    reference = defaultdict(list)
    stages = {}
    for scene in STARTS:
        rows = original(scene)
        commits = [p for p in points if p[1][0] == scene]
        # Compare by ordinal only when both the pose tuple and the action
        # agree. Later rooms use different inputs, never stretch to fit.
        matches = [k == key and c['state'][:10] == state
                   for (i, k, state), (c, key, v) in zip(rows, commits)]
        pairs = []
        for j, ((i, key, _), (next_i, other, _)) in enumerate(zip(rows, rows[1:])):
            if i + 1 != next_i or key != other:
                continue
            original_step = apple_interval(scene, i)
            reference[key].append(original_step)
            if j + 1 < len(matches) and matches[j] and matches[j + 1]:
                scan = samples.get(commits[j][0]['n'])
                if scan:
                    pairs.append((original_step, scan))
        stages[scene] = dict(apple_actions=len(rows), gt_actions=len(commits),
                             state_matches=sum(matches),
                             pose_matches=sum(c['state'][:10]==z for (_,_,z),(c,_,_) in zip(rows,commits)),
                             classification_differences=[i for (i,key,z),(c,k,_) in zip(rows,commits)
                                                         if c['state'][:10]==z and k!=key],
                             missing_scans=sum(v is None for _, _, v in commits),
                             paired=paired_summary(pairs))
    comparisons = []
    for scene, encounter, action in sorted(set(reference) | set(gt)):
        key = scene, encounter, action
        comparisons.append(dict(scene=scene, encounter=encounter, action=action,
                                apple=stats(reference[key]), gt=stats(gt[key])))
    return dict(hash=log['hash'], sdHash=log.get('sdHash'), film=film(log),
                stages=stages, intervals=comparisons)


def show(name, result):
    print(name, result['hash'], result['sdHash'])
    for clip, values in result['film'].items():
        print(clip, values)
    for scene, values in result['stages'].items():
        print('play-' + str(scene), values)
    print('scene encounter action         Apple / GT intervals    mean ms minus audio   mean ms with audio')
    for r in result['intervals']:
        def fmt(key):
            return ' / '.join(str(r[k].get(key, '-')).rjust(7) for k in ('apple', 'gt'))
        print(f"{r['scene']:5} {r['encounter']:9} {r['action']:14}  "
              f"{fmt('count')}       {fmt('mean_ms')}    {fmt('wall_ms')}")


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('labels', nargs='*', default=['input'], help='scan labels or paths to scan JSON')
    parser.add_argument('--json', action='store_true', help='emit JSON to stdout')
    args = parser.parse_args()
    reports = {}
    for name in args.labels:
        path = Path(name)
        reports[name] = report(read(path if path.is_file() else PAIR / (name + '.json')))
    if args.json:
        print(json.dumps(reports, indent=2))
    else:
        for name, result in reports.items():
            show(name, result)
