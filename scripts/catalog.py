"""Build selected local artist/year catalogs. Never run as part of a normal player refresh."""
import argparse
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
import shutil
from pathlib import Path
import runpy
import sys
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parent))
import build
import tracker_import

DEMO = build.ROOT / 'examples/pt3-player'
PACK = runpy.run_path(str(DEMO / 'pack.py'))
CC = build.GLCC / 'lib/gigatron-lcc/glcc'
ARTISTS = 'nq oisee jaan fatalsnipe kuvo scalesmann yerzmyey pator'.split()
CACHE = build.BUILD / 'catalog-work'


def tracks(folder, artist, kind):
    groups = defaultdict(list)
    logs = []
    for f in sorted(folder.iterdir()):
        if not f.is_file() or f.suffix.lower() not in ('.pt2','.pt3','.stc','.psg','.mt3','.ts'):
            continue
        # No automatic conversion of arbitrary executable AY or other chip formats.
        if f.suffix.lower() == '.psg':
            if kind in ('all','logs'):
                logs.append(f)
            continue
        if kind == 'logs':
            continue
        old = f.suffix.lower() in ('.pt2', '.stc')
        if (old and kind == 'native') or (not old and kind == 'tracker'):
            continue
        if old:
            try:
                data = tracker_import.convert(f)
                dest = CACHE / artist / f.suffix[1:] / folder.name
                dest.mkdir(exist_ok=True, parents=True)
                target = dest / f.with_suffix('.pt3').name
                PACK['reader']['validate'](data, archive=True)
                target.write_bytes(data)
                groups[f.suffix.lower()].append(target)
            except (ValueError, IndexError, KeyError, OverflowError, tracker_import.StructError):
                print('Unsupported tracker:', f, file=sys.stderr)
            continue
        data = f.read_bytes()
        parts = [f]
        if data.endswith(b'02TS') and data[-16:-12] == data[-10:-6] == b'PT3!':
            cut = int.from_bytes(data[-12:-10], 'little')
            parts = []
            for i, payload in enumerate((data[:cut], data[cut:-16]), 1):
                dest = CACHE / artist / 'parts' / folder.name
                dest.mkdir(exist_ok=True, parents=True)
                part = dest / (artist + '_-_AY' + str(i) + '_' + f.stem.split('_-_', 1)[-1] + '.pt3')
                part.write_bytes(payload)
                parts.append(part)
        for part in parts:
            try:
                song = PACK['reader']['validate'](part.read_bytes(), archive=True)
            except ValueError as exc:
                print('Unsupported module:', part, exc, file=sys.stderr)
                continue
            bank = 2 if song.table == 3 else song.table
            groups[song.version <= 4, bank, song.version <= 3 and bank in (0, 2)].append(part)
    return plan_volumes(groups, logs)


def plan_volumes(groups, logs, sizes=None):
    """Keep PT3 banks compatible. Fill their gaps only in PT3-majority years."""
    size = {} if sizes is None else dict(sizes)
    for tracks in groups.values():
        for f in tracks:
            if f not in size:
                size[f] = f.stat().st_size
    native = {k:fs for k,fs in groups.items() if isinstance(k,tuple)}
    imports = {k:fs for k,fs in groups.items() if not isinstance(k,tuple)}
    majority = sum(map(len,native.values())) > sum(map(len,imports.values())) + len(logs)
    volumes = []

    def pack(files):
        bins = []
        for f in sorted(files, key=lambda p: -size[p]):
            for vol in bins:
                if len(vol)<PACK['TRACK_LIMIT'] and sum(size[x] for x in vol)+size[f]<=38000:
                    vol.append(f)
                    break
            else:
                bins.append([f])
        volumes.extend(bins)

    for files in native.values():
        pack(files)
    # The final link is authoritative. Reserve room for the PSG decoder,
    # per-song selectors, volume table and alternate tuning tables as needed.
    extras = {k:list(fs) for k,fs in imports.items()}
    extras['.psg'] = list(logs)
    if majority and (imports or logs):
        extra = runpy.run_path(str(DEMO/'ay_extra.py'))
        for f in logs:
            if f not in size:
                try:
                    size[f] = len(extra['encode'](f))
                except ValueError:
                    size[f] = 65536
        # Spend spare space on small modules before large register logs.
        for k in ('.pt2', '.stc', '.psg'):
            files = extras.get(k, [])
            for f in sorted(files, key=lambda p: -size[p]):
                choices = []
                for i,vol in enumerate(volumes):
                    native_count = sum(PACK['source_kind'](x)=='pt3' for x in vol)
                    if len(vol)>=PACK['TRACK_LIMIT'] or native_count*2 <= len(vol)+1:
                        continue
                    header = vol[0].read_bytes()[:14]
                    if k != '.pt2' and header.startswith(b'ProTracker') and header[13] in b'1234':
                        continue
                    kinds = {PACK['source_kind'](x) for x in vol}
                    if k=='.psg' and 'psg' in kinds:
                        continue
                    kinds.add(k[1:])
                    cost = sum(size[x] for x in vol)+size[f]
                    cost += sum(n for fmt,n in [('psg',1024),('pt2',576),('stc',256)] if fmt in kinds)
                    if cost<=40000:
                        choices.append((40000-cost,i))
                if choices:
                    volumes[min(choices)[1]].append(f)
                    files.remove(f)
    for k,files in extras.items():
        if k != '.psg':
            pack(files)
    return volumes, extras['.psg']


def compile_volume(name, files):
    with tempfile.TemporaryDirectory(dir=CACHE) as td:
        work = Path(td)
        PACK['emit'](work, files, archive=files[0].suffix.lower() != ".psg")
        sources = ['player.c', 'pt3.s', 'display.c', 'video.s']
        if (work/'extra.h').exists():
            sources.append('ay_extra.c')
        for file in sources + ['voice.h']:
            shutil.copyfile(DEMO/file, work/file)
        shutil.copyfile(build.ROOT/'sdk/audio/sound.s', work/'sound.s')
        build.compile_gt1(CC, work, name, None, sources+['sound.s'], tracks=[PACK['title'](f) for f in files])


def catalog(args):
    for artist in args.artists:
        for folder in sorted((args.root / artist).iterdir()):
            if not folder.is_dir() or not (folder.name.isdigit() or folder.name == 'unknown'):
                continue
            volumes, logs = tracks(folder, artist, args.kind)
            prefix = artist + '-' + folder.name + '-'
            if args.kind != 'logs':
                counters = defaultdict(int)
                for files in volumes:
                    offset = 50 if files[0].parent.parent.name in ('pt2','stc') else 0
                    counters[offset] += 1
                    yield prefix + f'{offset+counters[offset]:02}', files
            if args.kind in ('all','logs'):
                for n, f in enumerate(logs, 1):
                    yield prefix + f'{n+600:03}', [f]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('artists', nargs='+', choices=ARTISTS)
    parser.add_argument('--kind', choices=['native', 'tracker', 'logs', 'all'], default='all')
    parser.add_argument('--root', type=Path)
    parser.add_argument('--jobs', type=int, default=4)
    parser.add_argument('--resume', action='store_true', help='skip already built volumes of the same input set')
    args = parser.parse_args()
    if not args.root:
        args.root = Path((build.ROOT/'.local/pt3-library.txt').read_text().strip()).parent
    CACHE.mkdir(parents=True, exist_ok=True)

    def job(pair):
        name, files = pair
        try:
            if not (args.resume and (build.BUILD/(name+'.gt1')).exists()):
                try:
                    compile_volume(name, files)
                except SystemExit:
                    if len(files)<2:
                        raise
                    # A contiguous module may not fit the remaining bank.
                    # Split the smallest distinct format out intact, so
                    # the fallback cannot put a PSG at the head of a PT3 bank.
                    half = next((i for i,f in enumerate(files) if PACK['source_kind'](f) !=
                                 PACK['source_kind'](files[0])),len(files)//2)
                    if len({PACK['source_kind'](f) for f in files[half:]}) > 1:
                        half = len(files)-1
                    compile_volume(name, files[:half])
                    compile_volume(name[:-2]+str(500+int(name[-2:])), files[half:])
            return name, len(files), ''
        except (Exception, SystemExit) as e:
            return name, 0, f'{files[0].name}: {e}'

    with ThreadPoolExecutor(args.jobs) as pool:
        futures = [pool.submit(job, pair) for pair in catalog(args)]
        results = []
        for future in futures:
            row = future.result()
            print(*row, flush=True)
            results.append(row)
    print('total', sum(r[1] for r in results), 'failed volumes', sum(bool(r[2]) for r in results))


if __name__ == '__main__':
    main()
