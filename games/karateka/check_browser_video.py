"""Check the saved Canvas change stream against the captured WebAudio clock.

Usage: python check_browser_video.py bf6d1304
Run check_browser_pcm.py on the same session's audio.wav first. The browser
sink records changes to the final canvas, not duplicate physical refreshes.
No simulator or output device is opened.
"""
import argparse
from bisect import bisect_right
import hashlib
import io
import json
from pathlib import Path
import struct

import numpy as np
from PIL import Image

BASE = Path(__file__).resolve().parents[2] / 'build' / 'karateka'
CAPTURES = BASE / 'browser-captures'
AUDIO = BASE / 'browser-audio'
# Canvas timestamps come from the browser's wall clock. Sound arrives via
# runjs's scheduled WebAudio buffers. Keep a single budget for all cues,
# independent of the measured onsets, and allow three 60 Hz scan intervals.
AUDIO_LAG_MS = 80
TOLERANCE_MS = 50


def require(condition, why):
    if not condition:
        raise ValueError(why)


def session_directory(name):
    if name:
        candidate = Path(name)
        if candidate.is_dir():
            return candidate.resolve()
        matches = [p for p in CAPTURES.iterdir() if p.is_dir() and p.name.endswith(name)]
        require(len(matches) == 1, f'Expected a unique capture ending in {name!r}, got {matches}')
        return matches[0]
    choices = [p for p in CAPTURES.iterdir() if (AUDIO / f'{p.name}-audio' / 'report.json').is_file()]
    require(choices, 'No browser capture has an audio report')
    return max(choices, key=lambda p: p.name)


def check_audio(folder):
    report = json.loads((AUDIO / f'{folder.name}-audio' / 'report.json').read_bytes())
    require(report['passed'], f"Audio check failed: {report['issues']}")
    rate = report['rate']
    clock = report['capture']
    require(clock['backend'] == 'OfflineAudioContext' and not clock['gapsInClip'],
            'Expected continuous offline WebAudio')
    for label, track in [('music', 2), ('voice', 23)]:
        cue = report[label]
        require(cue['found'] and cue['track'] == track, f'Cannot identify {label}')
    music, voice = report['music'], report['voice']
    require(0 < music['first'] < music['end'] <= voice['first'] < voice['end'] <= report['samples'],
            'Unexpected music or voice order')
    # The take may have continued since check_browser_pcm.py ran. Verify the
    # original prefix only, with the float32 WAV layout of capture_browser.py.
    with (folder / 'audio.wav').open('rb') as f:
        header = f.read(44)
        require(header[36:40] == b'data' and struct.unpack_from('<HHI', header, 20) == (3, 1, rate),
                'Expected the mono WebAudio capture WAV')
        remaining = report['samples'] * 4
        checksum = hashlib.sha256()
        while remaining:
            part = f.read(min(remaining, 1 << 20))
            require(part, 'Incomplete WAV relative to audio report')
            checksum.update(part)
            remaining -= len(part)
    require(checksum.hexdigest() == report['sampleSha256'], 'Audio report refers to other samples')
    return report


def load_frame(folder, row):
    name = f"frame{row['seq']:06d}.png"
    require(row['file'] == name, f'Unexpected frame name at {name}')
    data = (folder / name).read_bytes()
    require(hashlib.sha256(data).hexdigest() == row['sha256'], f'Changed or damaged PNG {name}')
    with Image.open(io.BytesIO(data)) as im:
        pixels = np.array(im.convert('RGBA'))
    require(pixels.shape == (480, 640, 4) and np.all(pixels[..., 3] == 255), f'Bad canvas {name}')
    # Both lit rows of every Mode 2 pixel must agree, across the full 640
    # columns. Checking only the upper left pixel can hide a torn scanline.
    reduced = pixels[::4, ::4, :3]
    rgb = reduced // 85
    expanded = np.repeat(np.repeat(reduced, 2, axis=0), 4, axis=1)
    require(np.array_equal(rgb * 85, reduced) and np.array_equal(pixels[::2, :, :3], expanded)
            and not pixels[1::2, :, :3].any(), f'Unexpected Mode 2 raster {name}')
    return pixels, rgb @ [1, 4, 16]


def stance_reference(path):
    """Bind the native demo scans to the first $0dc0 call on the disk."""
    apple = BASE / 'play-2'
    events = json.loads((apple / 'run.json').read_bytes())['events']
    first_call = next(e for e in events if e[2] == 0xdc0)
    step_pages = [e[1] for e in events if e[2] == 0xc52 and e[0] < first_call[0]]
    require(len(step_pages) == 5, 'Expected five steps in the original approach')
    require((first_call[1], first_call[14], first_call[15]) == (31, 30, 0),
            'Apple II first voice should be #23 at page 31')
    actors = np.fromfile(apple / 'actors.bin', dtype='u1').reshape(-1, 256)
    fields = [96, 97, 98, 111, 112, 113, 114, 127, 182, 183]
    scan = json.loads(path.read_bytes())
    pixels = np.memmap(path.with_suffix('.bin'), dtype='u1', mode='r').reshape(-1, 120, 160)
    require(len(pixels) == scan['images'], f'{path} and its binary disagree, check for a scan in progress')
    targets = []
    for action in range(1, 25):
        c = scan['commits'][action-1]
        require(c['n'] == action and c['screen'] == 1 and c['state'][:10] ==
                actors[action+7, fields].tolist(), f'Apple action mismatch at {action}')
        require(action == 1 or scan['scans'][c['v']]['demo'], 'Need the idle-demo scan reference')
        targets.append(pixels[c['image']])
    return targets, dict(file=str(path), gt1=scan['hash'], appleCallCycle=first_call[0],
                         appleStepPages=step_pages)


def check_demo(folder, rows, samples, last, audio, reference):
    targets, source = stance_reference(reference)
    matched = []
    changes = []
    sheet = Image.new('RGBA', (3 * 640, 480))
    for i in range(last, len(rows)):
        raw, frame = load_frame(folder, rows[i])
        n = len(matched)
        if not np.array_equal(frame, targets[n]):
            # During the first gate scroll, the landscape and gate post move
            # first, with fighters still on their preceding page. Only the
            # overlap between the guard and the gate can belong to either.
            require(n == 14 and not changes, f'Unexpected canvas {i} or missing action {n+1}')
            before, after = targets[n-1:n+1]
            gate = (np.array_equal(frame[:58], after[:58]) and
                    np.array_equal(frame[97:], after[97:]) and
                    np.array_equal(frame[:, 143:], after[:, 143:]))
            fighters = np.array_equal(frame[58:97, :136], before[58:97, :136])
            require(gate and fighters and np.all((frame == before) | (frame == after)),
                    f'Damaged gate or fighters on intermediate canvas {i}')
            changes.append(dict(seq=i, afterAction=n, gatePostComplete=True))
            continue
        matched.append(i)
        if 22 <= n+1 <= 24:
            sheet.paste(Image.fromarray(raw), ((n-21) * 640, 0))
        if len(matched) == 24:
            break
    require(len(matched) == 24, 'Need the first 24 complete demo actions')
    rate = audio['rate']
    music, voice = audio['music'], audio['voice']
    after_music = music['end']
    moving = samples[matched[1]]
    require(moving < audio['samples'], 'Incomplete WebAudio recording at demo takeover')
    # Ignore only the measured DC-blocker tail of the music. The subsequent
    # approach contains footsteps, so test silence only until movement.
    wav = np.memmap(folder / 'audio.wav', dtype='<f4', offset=44, mode='r', shape=(audio['samples'],))
    quiet = wav[after_music:moving].astype(float)
    tail = float(wav[after_music-1]) * .99 ** np.arange(1, len(quiet)+1)
    peak = float(np.max(abs(quiet-tail), initial=0)) * 32768
    delay = (moving-after_music) / rate
    action, following = matched[22], matched[23]
    onset = bisect_right(samples, voice['first']) - 1
    issues = []
    if not 4.75 <= delay <= 5.35:
        issues.append(f'Demo movement {delay:.3f}s after music, expected about five seconds')
    if peak > 1:
        issues.append(f'Audio during the stationary wait, residual peak {peak:.1f} PCM16')
    if onset != action or not (samples[action]+128 <= voice['first'] < voice['end'] <= samples[following]):
        issues.append(f"First #23 is on Canvas {onset}, expected the full call on action 23, Canvas {action}")
    for track, seconds, *_ in audio.get('voices', []):
        if after_music <= round(seconds*rate) < voice['first']:
            issues.append(f'Earlier voice #{track} at {seconds}s')
    footsteps = []
    for page, step in zip(source['appleStepPages'], audio.get('footsteps', [])):
        seq = bisect_right(samples, step['first']) - 1
        expected_seq = matched[page-9]
        delta = 1000 * (step['first'] - samples[expected_seq]) / rate
        observed = bisect_right(matched, seq)
        aligned = (step['track'] == 22 and observed == page-8 and
                   abs(delta - AUDIO_LAG_MS) <= TOLERANCE_MS)
        if not aligned:
            issues.append(f'Apple page {page} needs step on action {page-8}, '
                          f'observed action {observed} at {delta:+.3f} ms')
        footsteps.append(dict(first=step['first'], end=step['end'], seq=seq, applePage=page,
                              expectedAction=page-8, expectedSeq=expected_seq, action=observed,
                              onsetMinusFrameMs=round(delta, 3), aligned=aligned,
                              residualMs=round(delta - AUDIO_LAG_MS, 3)))
    if len(audio.get('footsteps', [])) != 5:
        issues.append('Expected five recorded footsteps on the approach')
    result = dict(reference=source, matchedActions=matched, intermediateChanges=changes,
                  stepsStartingBeforeTarget=sum(s['onsetMinusFrameMs'] < 0 for s in footsteps),
                  offsetBudgetMs=AUDIO_LAG_MS, offsetToleranceMs=TOLERANCE_MS,
                  musicOffsetMs=round(1000*(music['first']-samples[last])/rate, 3),
                  stanceOffsetMs=round(1000*(voice['first']-samples[action])/rate, 3),
                  footsteps=footsteps,
                  musicEndToMotionSeconds=round(delay, 6), stationaryResidualPeak=round(peak, 4),
                  stance=dict(action=23, applePage=31, seq=action, fromSample=samples[action],
                              untilSample=samples[following], voiceSeq=onset,
                              voice=[voice['first'], voice['end']]))
    return result, sheet, issues


def check(folder, reference):
    audio = check_audio(folder)
    rate = audio['rate']
    zero = audio['capture']['firstClock']
    context = audio['capture']['context']
    rows = [json.loads(line) for line in (folder / 'frames.jsonl').read_bytes().splitlines()]
    samples = [round(row['clock'] * rate) - zero for row in rows]
    music, voice = audio['music'], audio['voice']
    last = bisect_right(samples, music['first']) - 1
    first, following = last - 7, last + 1
    require(first >= 1 and following < len(rows), 'Missing frames before or after landing')
    demo, stance_sheet, issues = check_demo(folder, rows, samples, last, audio, reference)
    through = demo['matchedActions'][-1]
    for i, row in enumerate(rows[:through + 1]):
        require(row['seq'] == i, f'Frame sequence discontinuity at {i}')
        require(not i or samples[i] >= samples[i - 1], f'Canvas clock reversal at {i}')
        require(row['context'] == context and row['state'] == 'running', f'Context changed at {i}')
    # The offline clock is rounded down to a 128-sample quantum. Require
    # containment even if the final landing change was at its latest edge.
    require(samples[last] + 128 <= music['first'] and music['end'] <= samples[following],
            f'Canvas changed or capture ended during the music interval near {last}')
    art_data = (BASE / 'film-art-11.bin').read_bytes()
    art = np.frombuffer(art_data, dtype=np.uint8).reshape(8, 120, 160)
    require(len({a.tobytes() for a in art}) == 8, 'Climbing art has duplicate poses')
    hud = np.zeros((5, 160), dtype=np.uint8)
    for x in range(2, 72, 5):
        for y, width in enumerate((1, 2, 3, 2, 1)):
            hud[y, x:x+width] = 7
    previous = load_frame(folder, rows[first-1])[1]
    poses = []
    sheet = Image.new('RGBA', (4 * 640, 2 * 480))
    for j, i in enumerate(range(first, following)):
        raw, frame = load_frame(folder, rows[i])
        require(frame.any(), f'Black frame inside climb at {i}')
        require(np.array_equal(frame[114:119], hud), f'14 health triangles damaged at {i}')
        diff = int(np.count_nonzero(frame != art[j]))
        require(diff == 0, f'Unexpected or skipped climbing pose {j+1} at {i}, {diff} wrong pixels')
        require(samples[i+1] > samples[i], f'Indeterminate pose duration at {i}')
        sheet.paste(Image.fromarray(raw), ((j % 4) * 640, (j // 4) * 480))
        poses.append(dict(pose=j+1, seq=i, clock=rows[i]['clock'], sha256=rows[i]['sha256'],
                          heldSamples=samples[i+1]-samples[i], pixelErrors=diff))
    next_frame = load_frame(folder, rows[following])[1]
    require(np.array_equal(next_frame[114:119], hud), 'HUD changed immediately after landing')
    y, x = np.nonzero(next_frame != art[-1])
    require(len(y) and y.min() >= 58 and y.max() <= 101, 'Unexpected change outside actors after landing')
    before = None
    if not previous.any():
        before = dict(seq=first-1, clock=rows[first-1]['clock'],
                      durationSeconds=round((samples[first]-samples[first-1])/rate, 6))
    report = dict(session=folder.name, passed=not issues, issues=issues, demo=demo,
                  scope='Climb, demo takeover, five timed footsteps and first stance call.',
                  capture='Canvas changes only, not repeated scanouts',
                  sampleSha256=audio['sampleSha256'], artSha256=hashlib.sha256(art_data).hexdigest(),
                  clockHz=rate, clockQuantum=128, preClimbBlack=before, poses=poses,
                  checkedSequence=[0, through], missingSequenceNumbers=0, triangleCount=14,
                  blackFramesDuringClimb=0, unexpectedFramesDuringClimb=0,
                  held=dict(seq=last, fromSample=samples[last], untilSample=samples[following],
                            music=[music['first'], music['end']],
                            canvasChangesDuringMusic=0),
                  nextChange=dict(seq=following, clock=rows[following]['clock'], changedPixels=len(y),
                                  bounds=[int(x.min()), int(y.min()), int(x.max()), int(y.max())]))
    dest = BASE / 'browser-video' / folder.name
    dest.mkdir(exist_ok=True, parents=True)
    sheet.save(dest / 'climb.png')
    stance_sheet.save(dest / 'stance.png')
    (dest / 'report.json').write_text(json.dumps(report, indent=2), encoding='utf8')
    print(dest)
    print(f'Canvas {first}..{last}: 8 exact climbing poses, 14 triangles, no missing sequence numbers')
    print(f'Music: {music["first"]/rate:.6f}..{music["end"]/rate:.6f}s, '
          f'held on {last} ({samples[last]/rate:.6f}..{samples[following]/rate:.6f}s)')
    print('Next change', report['nextChange'], 'pre-climb black', before)
    print('Footsteps', demo['footsteps'])
    print('Demo movement after music', demo['musicEndToMotionSeconds'], 's, stance', demo['stance'])
    for issue in issues:
        print('FAIL', issue)
    return report


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('capture', nargs='?', help='session id, suffix or directory')
    parser.add_argument('--session', help='session id, suffix or directory')
    parser.add_argument('--reference', type=Path, default=BASE / 'web/pair/idle-demo.json',
                        help='existing idle-demo JSON and adjacent binary for the first 24 action images')
    opts = parser.parse_args()
    result = check(session_directory(opts.session or opts.capture), opts.reference)
    raise SystemExit(0 if result['passed'] else 1)
