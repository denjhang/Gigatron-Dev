"""Validate local single-AY tracks and emit modules, UI data and chip constants."""
from hashlib import sha256
import json
import re
from pathlib import Path
import runpy

ROOT = Path(__file__).resolve().parents[2]
reader = runpy.run_path(str(ROOT / 'tools/pt3/inspect_pt3.py'))
buzz_bank = runpy.run_path(str(ROOT/'tools/pt3/buzz_bank.py'))
harmonics = runpy.run_path(str(ROOT/'tools/pt3/harmonics.py'))
phrases = runpy.run_path(str(ROOT/'tools/pt3/phrases.py'))
CLOCK = 1_773_400


def key(freq):
    # Fold ultrasonic notes down by octaves rather than aliasing them.
    while freq > 3906.25:
        freq /= 2
    k = round(freq * 32768 / 7812.5)
    return (k & 127) | ((k >> 7) << 8)


def title(path):
    return re.split(r'_\(\d{4}\)', path.stem.split('_-_', 1)[-1])[0].replace('_', ' ').strip()


# map128k has a 64K logical window, not 128K of contiguous GT1 storage.
# Leave the linker room for both the shared engine and the optional PSG decoder.
TRACK_LIMIT = 11
MODULE_BUDGET = 37000


def dual_ay(path, data):
    """Exclude TurboSound containers, mirrored PT3 and cached split parts."""
    if data.endswith(b'02TS') or re.match(r'^AY[12](?: |$)', title(path), re.I):
        return True
    return (len(data) > 203 and data[98] == 48 and data[101] > 0
            and max(data[201:201 + data[101]]) == 141)


def pator(root):
    """One PSG per volume. Reserve the featured PT3 before packing newest first."""
    files = [f for f in root.glob('20*/*.pt3') if not dual_ay(f, f.read_bytes())]
    logs = sorted(root.glob('20*/*.psg'), key=lambda f: (f.parent.name, f.name), reverse=True)
    if not files or not logs:
        raise SystemExit('Expected Pator year folders containing PT3 and PSG files')
    extra = runpy.run_path(str(Path(__file__).with_name('ay_extra.py')))
    volumes = [[log] for log in logs]
    # Leave room for the transport, settings and the PSG decoder.
    space = [MODULE_BUDGET - len(extra['encode'](log, min_match=3)) for log in logs]
    def rank(path):
        return (title(path).casefold() != 'she stole my cat', -int(path.parent.name),
                -path.stat().st_size, path.name)
    for path in sorted(files, key=rank):
        reader['validate'](path.read_bytes())
        size = path.stat().st_size
        for i, room in enumerate(space):
            if size <= room and len(volumes[i]) < TRACK_LIMIT:
                break
        else:
            if size > MODULE_BUDGET:
                raise ValueError(f'{path.name} exceeds the module budget')
            i = len(volumes)
            volumes.append([])
            space.append(MODULE_BUDGET)
        volumes[i].append(path)
        space[i] -= size
    return [sorted(volume, key=rank) for volume in volumes]


def albums(root, capacity):
    # Reserve space for the player and both common-RAM display tables.
    capacity = min(capacity, MODULE_BUDGET)
    files = [f for f in reader['corpus'](root) if not dual_ay(f, f.read_bytes())]
    if not files:
        raise SystemExit('No PT3 files found; supply --library with the MmcM collection root')
    for path in files:
        try:
            reader['validate'](path.read_bytes())
        except ValueError as error:
            raise SystemExit(f'{path.name}: {error}') from error
    priority = ['Fret', 'di-stream nom-nom']
    first = [f for name in priority for f in files if title(f) == name]
    others = sorted((f for f in files if f not in first), key=lambda f: f.stat().st_size)
    volumes = [first]
    used = sum(f.stat().st_size for f in first)
    for f in others:
        if len(first) == TRACK_LIMIT or used + f.stat().st_size > capacity:
            break
        first.append(f)
        used += f.stat().st_size
    # Keep the largest possible first playlist, then best-fit the remaining modules.
    for f in reversed(others):
        if f in first:
            continue
        size = f.stat().st_size
        fits = [(capacity - sum(p.stat().st_size for p in vol) - size, i)
                for i, vol in enumerate(volumes) if i and len(vol) < TRACK_LIMIT]
        best = min((pair for pair in fits if pair[0] >= 0), default=None)
        if best:
            volumes[best[1]].append(f)
        else:
            volumes.append([f])
    return volumes


def by_year(root, scratch):
    """Keep the player's volume curve and tuning bank uniform per GT1."""
    for folder in sorted(root.iterdir(), reverse=True):
        if not folder.is_dir() or not re.fullmatch(r'[0-9]{4}', folder.name) or int(folder.name) < 1998:
            continue
        groups = {}
        for path in sorted(folder.iterdir()):
            if path.suffix.lower() not in ('.pt3', '.ts', '.mt3', '.c'):
                continue
            data = path.read_bytes()
            # Spectrum CODE exports can embed a module after the Z80 player.
            if path.suffix.lower() == '.c':
                offset = data.find(b'Vortex Tracker II 1.0 module:')
                if offset < 0:
                    continue
                data = data[offset:]
                path = scratch / folder.name / path.with_suffix('.pt3').name
                path.parent.mkdir(exist_ok=True)
                path.write_bytes(data)
            if dual_ay(path, data):
                continue
            try:
                song = reader['validate'](data, archive=True)
            except ValueError as error:
                raise ValueError(f'{folder.name}/{path.name}: {error}') from error
            groups.setdefault((song.version <= 4, 2 if song.table == 3 else song.table, song.version <= 3), []).append(path)
        for files in groups.values():
            volumes = []
            for path in sorted(files, key=lambda p: -p.stat().st_size):
                for vol in volumes:
                    if len(vol) < TRACK_LIMIT and sum(f.stat().st_size for f in vol) + path.stat().st_size <= MODULE_BUDGET:
                        vol.append(path)
                        break
                else:
                    volumes.append([path])
            yield from volumes


def source_kind(path):
    # Imported files keep a PT3 payload but still need their own tables.
    kind = path.parent.parent.name.lower()
    if path.suffix.lower() == '.psg':
        return 'psg'
    return kind if kind in ('pt2','stc') else 'pt3'


def emit(work, files, *, archive=False):
    # Eleven rows x ten invisible scanlines, plus glyph descenders, fit in 120.
    if not 1 <= len(files) <= TRACK_LIMIT:
        raise ValueError(f'Expected 1..{TRACK_LIMIT} tracks per GT1')
    kinds = [source_kind(path) for path in files]
    if 'pt3' not in kinds and len(set(kinds)) > 1:
        raise ValueError('keep non-PT3 formats in separate volumes')
    if kinds.count('psg') > 1:
        raise ValueError('only one PSG stream per volume')
    victory = next((i for i, path in enumerate(files) if kinds[i] == 'pt3'
                    and sha256(path.read_bytes()).hexdigest() == phrases['MODULE']), None)
    with (work / 'album.h').open('w', encoding='ascii') as out:
        # Dense albums already carry titles and credits.
        # Omit the duplicate PT3 text, retaining the table at byte 99.
        trim = 0
        # Existing archive volumes can exceed the new packing budget.
        if sum(f.stat().st_size for f in files) > MODULE_BUDGET and all(f.suffix.lower() == '.pt3' for f in files):
            trim = 99
            versions = [f.read_bytes()[13] for f in files]
            if len(set(versions)) == 1 and 49 <= min(versions) <= 56:
                print('#define ALBUM_VERSION', min(versions)-48, file=out)
            else:
                # Match init_module's fallback for Vortex Tracker headers.
                values = [v - 48 if 49 <= v <= 56 else 6 for v in versions]
                print('const byte album_versions[] = {', ','.join(map(str, values)), '};', file=out)
                print('#define ALBUM_VERSION album_versions[song_index]', file=out)
        print('#define PT_TRIM', trim, file=out)
        def array(name, values, kind='unsigned'):
            # In a large six-track volume the largest two modules may not
            # fit below the bank boundary together. Keep track order intact.
            high = len(values) > 16000 or (name in ('track0', 'track1') and len(files) == 6 and len(values) > 7400)
            # Balance six-track PT3 volumes across the bank boundary.
            if len(files) == 6 and all(f.suffix.lower() == '.pt3' for f in files):
                sizes = [f.stat().st_size for f in files]
                if sum(sizes) > 42000:
                    high = name in {f'track{i}' for i in sorted(range(6), key=sizes.__getitem__, reverse=True)[:3]}
            # Separate two large modules so glink does not oscillate when
            # placing the branches around the low-bank boundary.
            if not archive and name == 'track0' and len(files) == 2 and len(values) > 10000:
                high = True
            place = ' __himem' if name.startswith('track') and high else ''
            if name == 'step_lo' and len(files) == 6 and all(f.suffix.lower() == '.pt3' for f in files) and sum(f.stat().st_size for f in files) > 42000:
                place = ' __himem'
            writable = name in ('volume_table','volume_alt') and 'pt2' in kinds and 'pt3' in kinds
            qualifier = '' if writable else 'const '
            print(f'{qualifier}{kind} {name}[]{place} = {{', file=out)
            for i in range(0, len(values), 32):
                print(','.join(map(str, values[i:i+32])) + ',', file=out)
            print('};', file=out)
        runpy.run_path(str(Path(__file__).with_name('pixels.py')))['emit'](array)
        levels = [0, 1, 1, 2, 3, 4, 5, 8, 10, 16, 22, 28, 36, 45, 53, 63]
        saw = [v for v in levels for _ in range(4)]
        tri = saw[::2] + saw[::2][::-1]
        array('ay_saw', saw, 'byte')
        # One AY ramp gated by several square cycles. Integrate partial
        # bins so non-power-of-two ratios keep an even duty cycle.
        phases, traces = [], []
        glide = runpy.run_path(str(ROOT/'tools/pt3/glides.py'))
        profile = {}
        selected = buzz_bank['select'](files, reader, ROOT, phases=phases, profile=profile, traces=traces)
        if profile:
            astra = runpy.run_path(str(ROOT/'tools/pt3/astra.py'))
            if astra['TRACK'] in profile:
                print('#define PT_SCAN 1', file=out)
                astra['emit'](profile[astra['TRACK']],tri,key,array)
                astra['intro'](profile[astra['TRACK']],tri,buzz_bank,array)
                astra['glides'](profile[astra['TRACK']],saw,key,array,glide['glide_wave'])
                traces.clear()  # Dedicated profile already owns the table.
        upper = buzz_bank['upper_gates'](traces)
        harmonics['emit'](files, traces, saw, tri, array, out)
        selected.update(n for n in upper if n >= 3)
        if 0 in upper:
            selected.add('3:2')
        for n in (*range(3, 9), 16):
            if n not in selected:
                continue
            # Offset the three-gate square from the ramp reset. AY tone
            # phase runs independently and R13 resets only the envelope.
            phase = 52*16 if n == 3 else 0
            gated = [round(v * sum(((i*16+j)*n + phase) % 1024 >= 512
                                   for j in range(16)) / 16) for i,v in enumerate(saw)]
            array(f'fast_gate_{n}', gated, 'byte')
        # Three tone cycles over two AY ramps (tone/envelope = 3/2).
        if '3:2' in selected:
            array('duet_gate', [round(saw[2*i % 64] * sum(((i*16+j)*3 + 16*16) % 1024 >= 512
                                      for j in range(16)) / 16) for i in range(64)], 'byte')
        slots = [('duet_gate' if n == '3:2' else f'fast_gate_{n}')
                 if n in selected else 'ay_saw' for n in buzz_bank['GATES']]
        print('const byte *fast_gate[] = {', ','.join(slots), '};', file=out)
        if upper:
            print('#define PT_AC 1', file=out)
            # Also used for the initial double gate of the lower voice.
            for n in (1, 2):
                if n in upper or n == 2:
                    array(f'fast_gate_{n}', [v if (i*n)&32 else 0
                                             for i,v in enumerate(saw)], 'byte')
            curves = ['0' if n not in upper else f'fast_gate_{n}' if n else 'duet_gate'
                      for n in range(9)]
            print('const byte *ac_gates[] = {', ','.join(curves), '};', file=out)
            print('/* end PT_AC */', file=out)
        array('ay_triangle', tri, 'byte')
        array('noise_tiles', [232 + 12*(n & 1) + (5*(n//2) << 8) for n in range(32)])
        array('noise_digits', [(200 + 4*(n//10)) | ((200 + 4*(n%10)) << 8) for n in range(32)])
        array('ay_down', tri[32:] + tri[:32], 'byte')
        # R13=10/14, three square periods per triangle, phase zero.
        for name, curve in [('down',tri[32:]+tri[:32]),('up',tri)]:
            array('third_'+name, [v if (3*i)&32 else 0 for i,v in enumerate(curve)], 'byte')
        primary = next((f for f,k in zip(files,kinds) if k == 'pt3'), files[0])
        header = primary.read_bytes()[:100] if archive else None
        legacy = archive and header[13] in b'1234' and header.startswith(b'ProTracker')
        bank = {0:'OLD_PT' if header[13] in b'123' else 'NEW_PT', 1:'ST', 4:'NATURAL'}.get(header[99], 'ASM') if archive else 'ASM'
        old_tuning = legacy and header[13] in b'123'
        if old_tuning and bank == 'ASM':
            bank = 'OLD_ASM'
        imported = kinds[0] if len(set(kinds)) == 1 else ''
        if 'stc' in kinds:
            # Read before trimming the PT3 header. Older imports lack metadata.
            array('stc_cursor_map', [int(k == 'stc' and f.read_bytes()[30:37] == b'STCCUR1')
                                     for f,k in zip(files,kinds)], 'byte')
            print('#define STC_CURSOR 1', file=out)
        if 'pt3' in kinds:
            for kind in ('pt2','stc'):
                if kind not in kinds:
                    continue
                print('#define MIX_' + kind.upper() + ' 1', file=out)
                array('use_' + kind, [int(k == kind) for k in kinds], 'byte')
                alternate = list(reader['ST'])
                if kind == 'stc':
                    alternate[23], alternate[46] = 0x3f0, 0x10b
                if alternate == list(reader[bank]):
                    print('#define '+kind+'_periods asm_periods',file=out)
                else:
                    array(kind+'_periods',alternate)
        periods = list(reader[bank])
        if imported == 'stc':
            periods[23], periods[46] = 0x3f0, 0x10b
        array('asm_periods', periods)
        # Avoid carrying an unused 192-byte tuning bank in crowded volumes.
        if any(f.suffix.lower() != '.psg' and f.read_bytes()[99] == 3 for f in files):
            array('real_periods', reader['OLD_REAL' if old_tuning else 'REAL'])
        else:
            print('#define real_periods asm_periods', file=out)
        # Use exact divisors up to 1023, then four-period bins (< 0.2% error).
        divs = list(range(512))
        # Above 511 the high bits of the linear step change only at three
        # boundaries. Keep exactly the same quantisation as the old word LUT.
        tail = list(range(512, 1024)) + list(range(1026, 4096, 4))
        steps = [round(CLOCK * 32768 / (16 * 7812.5 * p)) for p in tail]
        for p, k in zip(tail, steps):
            assert k >> 8 == (p < 606) + (p < 909) + (p < 1820)
        # pt_output computes the rare 3072..4095 range directly.
        # Verify every four-period bin against the previous full LUT.
        for q in range(768, 1024):
            assert steps[256+q] == 111 + (232332-221*q)//(2*q+1)
        # Large volumes can trade the 1 KiB LUT for one division and
        # a quotient base per 32 or 64 periods. Keep the same rounding.
        scale = round(CLOCK * 32768 / (16 * 7812.5))
        assert scale == 464886
        bases = [scale // end for end in (*range(287, 512, 32), *range(575, 4096, 64))]
        for p in list(range(256, 512)) + tail:
            k = round(CLOCK * 32768 / (16 * 7812.5 * p))
            base = bases[(p >> 5) - 8 if p < 512 else p >> 6]
            rem = scale + p//2 - base*p
            assert 0 <= rem < 65536 and base + rem//p == k
        print('#ifdef PT_SMALL_KEYS', file=out)
        array('step_base', bases)
        print('#else', file=out)
        if victory is not None:
            print('#define PT_VICTORY', victory, file=out)
        # Use spare album space for packed low notes and PWM phase steps.
        # The linker can drop both without changing the menu or mixer.
        wide = victory is not None or (
            set(kinds) == {'pt3'} and sum(f.stat().st_size for f in files) <= 23500)
        if wide:
            print('#define PT_WIDE_KEY 1', file=out)
            print('#ifdef PT_WIDE_KEY', file=out)
            # Bias the signed ornament by 128. An indexed word read now
            # includes the PT3 clamp at both ends of the 96-note range.
            # Keep the original Victory layout and indirect lookup for
            # mixed banks, whose tuning can change on a song boundary.
            if victory is None and all(f.read_bytes()[99] != 3 for f in files):
                print('#define PT_ORN_KEYS 1', file=out)
                array('orn_keys', [periods[max(0, min(j-128, 95))] for j in range(351)])
            # PWM only admits a carrier below keyH=54. After rounding
            # the seven-bit fraction the largest phase index is 216.
            array('sid_delta', [(k*k+1)//2 for k in range(217)])
            array('packed_tail', [(k & 127) | ((k >> 7) << 8) for k in steps])
            print('#else', file=out)
        array('step_lo', [k & 255 for k in steps[:1024]], 'byte')
        if wide:
            print('#endif', file=out)
        print('#endif', file=out)
        # Gate displacement in 1/64 bin per tick per period of detuning.
        slopes = [min(255, round(16 * 4096 * CLOCK / (256 * 50 * (16*i+8)**2)))
                  for i in range(256)]
        array('slope', slopes, 'byte')
        locks, paired = buzz_bank['bass_locks'](traces, slopes)
        if locks:
            # Only store the open bins. The closed half is written as zeros.
            print('#define PT_BASS 1', file=out)
            array('bass_bins', [saw[(3*i) & 63] for i in
                                (*range(32,64), *range(16,32), *range(48,64))], 'byte')
            if paired:
                print('#define PT_BASS_PAIR 1', file=out)
                array('bass_pair', [tri[(3*i) & 63] if i & bit else 0
                                    for i in range(64) for bit in (32, 16)], 'byte')
            array('bass_locks', locks)
            print('/* end PT_BASS */', file=out)
        array('clamp_gain', [0]*15 + list(range(16)) + [15]*15, 'byte')
        # Direct word addressing saves a pointer lookup on every audible
        # pulse. The compact build shortens this table at period 256.
        # Clamp percussion to the highest in-band AY note (period 29).
        tone_keys = [key(CLOCK / (16 * max(p, 29))) for p in divs]
        print('#ifdef PT_SMALL_KEYS', file=out)
        array('tone_keys', tone_keys[:256])
        print('#else', file=out)
        array('tone_keys', tone_keys)
        array('sid_width', [abs(i-32) | ((127 if i < 32 else 3) << 8) for i in range(64)])
        # Up to three 6-bit AY contributions. Match the mixer exactly:
        # knee, rounded half amplitude, then rounded 125% gain.
        knee = [n if n <= 40 else 40 + (n-40)//4 for n in range(3*63+1)]
        array('noise_125', [(((n+1)//2)*5+2)//4 for n in knee], 'byte')
        print('#endif', file=out)
        array('buzz_keys', [key(CLOCK / (256 * max(p, 1))) for p in range(347)])
        # Bound slot 0 to 80..833 Hz of table rotation. Avoid short
        # repeating phase patterns (notably a third of the phase range).
        noise_steps = [
            3492, 3474, 3425, 3403, 3227, 3056, 3038, 3026,
            2865, 2830, 2639, 2600, 2445, 2410, 2219, 2016,
            1958, 1793, 1701, 1609, 1584, 1538, 1513, 1448,
            1405, 1387, 407, 392, 378, 362, 350, 334,
        ]
        array('noise_keys', [(k & 127) | ((k >> 7) << 8) for k in noise_steps])
        # R13 resets the envelope, not the AY square. In an N:1 WT
        # choose the nearest envelope origin to the running carrier phase.
        array('wt_origins', [(((((2*i+1)*n+16)//32)*64+n-1)//n % 64)*4
                             for n in range(1,9) for i in range(16)], 'byte')
        array('sync_keys', [key(hz) for hz in [50, 100, 25, 50]])
        # ZXTune AYM volume_table.h, AYVolumeTab (each DAC code occurs twice).
        # Preserve the established 58/63 fixed-voice peak against envelopes.
        ay_dac = (0, 0x0340, 0x04c0, 0x06f2, 0x0a44, 0x0f13, 0x1510, 0x227e,
                  0x289f, 0x414e, 0x5b21, 0x7258, 0x905e, 0xb550, 0xd7a0, 0xffff)
        gains = [(v * 58 + 32767) // 65535 for v in ay_dac]
        def level(a, b):
            if imported == 'pt2':
                return (17*a + (a > 7))*b // 256
            return (a+1)*b//16 if legacy else (a*b+7)//15
        array('volume_table', [gains[level(a,b)] for a in range(16) for b in range(16)], 'byte')
        if 'pt2' in kinds and 'pt3' in kinds:
            array('volume_alt', [gains[(17*a+(a>7))*b//256] for a in range(16) for b in range(16)], 'byte')
        pointers, labels, credits, lengths = [], [], [], []
        deferred = {}
        # Match the original module, independent of title, packing order,
        # trace cache and the optional single-song phrase accelerator.
        if len(files) == len(traces) == 1 and locks and kinds == ['pt3']:
            phrases['emit'](
                files[0], traces[0], gains, array, out)
        durations, repeats = [], []
        for i, path in enumerate(files):
            data = path.read_bytes()
            if path.suffix.lower() == '.psg':
                extra = runpy.run_path(str(Path(__file__).with_name('ay_extra.py')))
                extra['emit'](work, path)
                print('#define HAS_PSG 1', file=out)
                pointers.append('0')
                ticks = sum(1 for _ in extra['_frames'](data))
                repeat = 0
            else:
                if sha256(data).hexdigest() in phrases['ALBUM_PHRASES']:
                    deferred[i] = data[trim:]
                else:
                    array(f'track{i}', data[trim:], 'byte')
                pointers.append(f'track{i}')
                if i == victory and len(files)>1:
                    # Three drum instruments with a fixed 3..10 sustain.
                    # Verify the exact invariants used by the vCPU shortcut.
                    hits = []
                    for sample in (1,10,13):
                        j = 105 + sample*2
                        base = int.from_bytes(data[j:j+2], 'little')
                        assert data[base:base+2] == bytes((3,11))
                        for row in range(11):
                            first, flags, lo, hi = data[base+2+4*row:base+6+4*row]
                            assert first == (129 if row==10 else 1)
                            assert flags & 0x30 == 0 and not (lo or hi)
                        hits.append(f'track{i}+{base-trim}')
                    print('#define PT_HITS 1', file=out)
                    print('const byte *hit_samples[] = {', ','.join(hits), '};', file=out)
                module = reader['validate'](data, archive=archive)
                ticks = repeat = 0
                for pos, _, speed, _ in module.rows():
                    ticks += speed
                    if pos < module.loop:
                        repeat += speed
            author = path.stem.split('_-_')[0].replace('_', ' ')
            if author == 'Сергей Бульба':
                author = 'Sergey Bulba'
            if data[66:98].lower().startswith(b'mch & pator'):
                author = 'MCH & Pator'
            # Keep the original Unicode title in the map and web library.
            # The GT font has only the 64 glyphs from space to underscore.
            label = title(path)
            if label == 'Именины у Кристины (группа Секрет)':
                label = 'Imeniny u Kristiny'
            labels.append(label)
            credits.append(f'{author} / {path.parent.name}'[:25])
            seconds = ticks // 50
            lengths.append(f'{seconds // 60:02d}:{seconds % 60:02d}')
            durations.append(max(1, seconds))
            repeats.append(repeat)
        phrase_track = None
        if traces and set(kinds) == {'pt3'}:
            sequences = [glide['detect'](r) for r in traces]
            # A cached phrase must never bypass an independent timing
            # cue. Keep the native decoder for volumes with such cues.
            if victory is None and not any(phases) and not any(sequences):
                phrase_track = phrases['emit_album'](files, traces, repeats, gains, array, out)
            # Do not let a synthetic or very dense song overflow a
            # 16-bit cursor or force an unbounded wave bank into GLCC.
            slots = {event[1:] for seq in sequences for event in seq}
            cost = 70*len(slots) + 4*sum(len(seq)+bool(seq) for seq in sequences)
            if slots and cost <= 4096:
                # Optional data is indivisible. A failed link can drop this
                # section without changing the decoder or the other banks.
                print('#define PT_GLIDE 1', file=out)
                glide['emit'](sequences, repeats, saw, key, array)
                print('/* end PT_GLIDE */', file=out)
        if any(phases):
            # Four bytes per correction, shared end marker for empty tracks.
            print('#define PT_PHASE 1', file=out)
            words = [65535, 0]
            starts = []
            loops = []
            for seq, repeat in zip(phases, repeats):
                starts.append(len(words) if seq else 0)
                loops.append(len(words) + 2*sum(t < repeat for t, _ in seq) if seq else 0)
                if seq:
                    for tick, code in seq:
                        words.extend((tick, code))
                    words.extend((65535, 0))
            array('phase_data', words)
            array('phase_start', starts)
            array('phase_loop', loops)
        array('durations', durations)
        array('loop_seconds', [v // 50 for v in repeats])
        array('loop_fraction', [v % 50 for v in repeats], 'byte')
        print('#define SONG_COUNT', len(files), file=out)
        # Keep the source available for the linker's compact retry, but
        # never spend GT RAM on two representations of the same song.
        for i, data in deferred.items():
            if i == phrase_track:
                print('#ifdef PT_PHRASE_TRACK', file=out)
                # The UI reserves a null entry for PSG streams.
                print(f'#define track{i} phrase_bins0', file=out)
                print('#else', file=out)
            array(f'track{i}', data, 'byte')
            if i == phrase_track:
                print('#endif', file=out)
        print('const byte *songs[] = {', ','.join(pointers), '};', file=out)
        for name, items in [('titles', labels), ('credits', credits), ('lengths', lengths)]:
            strings = [json.dumps(item.encode('ascii', 'replace').decode()) for item in items]
            print(f'const char *{name}[] = {{', ','.join(strings), '};', file=out)
