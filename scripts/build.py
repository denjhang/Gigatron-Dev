"""Build from the project root or any other directory. Never modify source inputs."""
import argparse
import hashlib
import itertools
import json
import os
from pathlib import Path, PureWindowsPath
import re
import runpy
import shutil
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
BUILD = ROOT / 'build'
PLAYER = ROOT / 'examples/music-player'
GLCC = Path(os.environ.get('GLCC_ROOT', ROOT / 'toolchain/glcc-20251127-2.6.37')).resolve()


def run(command, cwd):
    subprocess.run([os.fspath(arg) for arg in command], cwd=cwd, check=True)


def parse_fragments(report):
    # GLCC prints inclusive hexadecimal ranges and appends e.g. (2/4) to split code.
    fragments = []
    for line in report.decode('utf-8', errors='replace').splitlines():
        if not line.strip():
            continue
        match = re.fullmatch(r'([0-9a-fA-F]{4})-([0-9a-fA-F]{4})\s+\((\d+) bytes?\)\s+'
                             r'(CODE|DATA|BSS)\s+(\S+)(?:\s+\(\d+/\d+\))?\s+(.+)', line.strip())
        if not match:
            raise SystemExit(f'Unexpected GLCC fragment: {line}')
        first, last, size, kind, name, module = match.groups()
        start, end = int(first, 16), int(last, 16) + 1
        if end - start != int(size) or start >= end:
            raise SystemExit(f'Invalid GLCC fragment range: {line}')
        fragments.append(dict(start=start, end=end, kind=kind, name=name,
                              module=PureWindowsPath(module).name))
    if not fragments:
        raise SystemExit('GLCC did not report any fragments')
    return fragments


def copy_audio(work):
    sources = ['sound.s', 'clock.s']
    for filename in sources:
        shutil.copyfile(ROOT / 'sdk/audio' / filename, work / filename)
    return sources


def prepare_music(work, song, seconds, piano_accuracy):
    if not song.is_file():
        raise SystemExit(f'Missing music input: {song}')
    name = song.name.removesuffix('.gbas.c') if song.name.endswith('.gbas.c') else song.stem
    if not re.fullmatch(r'[A-Za-z_][A-Za-z_0-9]*', name):
        raise SystemExit('The song name must be a C identifier (e.g. chord.mid).')
    data = work / f'{name}.gbas.c'
    if song.name.endswith('.gbas.c'):
        shutil.copyfile(song, data)
    else:
        gbas = work / f'{name}.gbas'
        if song.suffix.lower() == '.mid':
            exe = BUILD / 'midi-converter' / ('midi_converter.exe' if os.name == 'nt' else 'midi_converter')
            if not exe.is_file():
                raise SystemExit('Build tools/midi-converter first; see docs/build-guide.md.')
            config = ROOT / 'tools/midi-converter/midi_config.ini'
            if piano_accuracy is not None:
                # Historical test tracks used different macro rates. Keep the INI immutable.
                data_ini, count = re.subn(rb'(\[Instrument_0\][^\[]*?\baccuracy=)\d+',
                                          lambda match: match[1] + str(piano_accuracy).encode(),
                                          config.read_bytes(), count=1)
                if count != 1:
                    raise SystemExit('Missing Instrument_0 accuracy in midi_config.ini.')
                config = work / 'piano.ini'
                config.write_bytes(data_ini)
            command = [exe, song, gbas.name, '-d', '-config', config]
            if seconds is not None:
                command.extend(['-time', str(seconds)])
            run(command, work)
        elif song.suffix.lower() == '.gbas':
            shutil.copyfile(song, gbas)
        else:
            raise SystemExit('Expected .mid, .gbas or .gbas.c')
        run([sys.executable, '-I', '-X', 'utf8', ROOT / 'tools/music-compiler/gbas_to_c.py', gbas.name], work)
    if not re.search(rb'\bW\(\d+,', data.read_bytes()):
        raise SystemExit('No W events found; check the GBAS music_data marker and input format.')
    template = (PLAYER / 'music.c').read_text(encoding='utf-8')
    if template.count('bwv883f1701') != 3:
        raise SystemExit('Player template changed; check the declaration and playlist.')
    (work / 'music.c').write_text(template.replace('bwv883f1701', name), encoding='utf-8')
    shutil.copyfile(PLAYER / 'music.ovl', work / 'music.ovl')
    return f'music-{name}', 'music.ovl', [*copy_audio(work), 'music.c', data.name]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('target', choices=['game', 'aleste', 'fly', 'fly-3d', 'fly-world', 'fly-stock', 'music', 'scrolling', 'harbor', 'pt3', 'pator', 'mmcm'])
    parser.add_argument('--project', type=Path, help='source project containing the Fly model archive')
    parser.add_argument('--library', type=Path, help='MmcM or Pator year-folder root')
    parser.add_argument('--song', type=Path, help='trusted local .mid, .gbas or generated .gbas.c')
    parser.add_argument('--time', type=float, help='pass a positive time limit to the MIDI converter')
    parser.add_argument('--piano-accuracy', type=int, metavar='HZ', help='override Instrument_0 macro rate')
    args = parser.parse_args()
    if args.piano_accuracy is not None and (not args.song or args.song.suffix.lower() != '.mid' or not 1 <= args.piano_accuracy <= 60):
        parser.error('--piano-accuracy requires a .mid input and 1..60 Hz')
    if args.target != 'music' and (args.song or args.time is not None):
        parser.error('music options require target music')
    if args.time is not None and (not args.song or args.song.suffix.lower() != '.mid' or not 0 < args.time < float('inf')):
        parser.error('--time requires a .mid input and positive seconds')
    if args.target in ('fly', 'fly-3d', 'fly-world', 'fly-stock'):
        if args.library:
            parser.error('--library requires pt3, mmcm or pator')
        command = [sys.executable, '-I', str(ROOT / 'games/fly/build.py'),
                   '--project', str(args.project or ROOT)]
        if args.target == 'fly-3d':
            command.append('--chase')
        if args.target in ('fly-world', 'fly-stock'):
            command.append('--' + args.target[4:])
        subprocess.run(command, check=True)
        return
    if args.project:
        parser.error('--project is for fly')
    cc = GLCC / 'lib/gigatron-lcc/glcc'
    if not cc.is_file():
        raise SystemExit('Set GLCC_ROOT or restore the local toolchain; see toolchain/README.md.')
    BUILD.mkdir(exist_ok=True)
    if args.target in ('pt3', 'pator', 'mmcm'):
        demo = ROOT / 'examples/pt3-player'
        pack = runpy.run_path(str(demo / 'pack.py'))
        config = ROOT / '.local/pt3-library.txt'
        library = args.library or os.environ.get('PT3_ROOT')
        if not library:
            library = config.read_text(encoding='utf-8').strip() if config.is_file() else ROOT / '.local/mmcm'
        if args.target == 'mmcm':
            with tempfile.TemporaryDirectory(dir=BUILD) as scratch:
                volumes = pack['by_year'](Path(library), Path(scratch))
                build_volumes(cc, demo, pack, volumes, args.target)
            return
        if args.target == 'pator':
            root = args.library or os.environ.get('PATOR_ROOT') or Path(library).parent / 'pator'
            volumes = pack['pator'](Path(root))
        else:
            volumes = pack['albums'](Path(library), pack['MODULE_BUDGET'])
        build_volumes(cc, demo, pack, volumes, args.target)
        return
    if args.library:
        parser.error('--library requires pt3, mmcm or pator')
    with tempfile.TemporaryDirectory(dir=BUILD) as folder:
        work = Path(folder)
        if args.target == 'music':
            song = args.song.resolve() if args.song else PLAYER / 'chord.gbas'
            name, overlay, sources = prepare_music(work, song, args.time, args.piano_accuracy)
        elif args.target == 'harbor':
            demo = ROOT / 'examples/tide-harbor'
            sources = []
            for src in sorted(demo.iterdir(), key=lambda path: path.name):
                if src.is_file() and src.suffix in ('.c', '.s', '.h'):
                    shutil.copyfile(src, work / src.name)
                    if src.suffix != '.h':
                        sources.append(src.name)
            run([sys.executable, '-I', demo / 'panorama.py', 'panorama.h'], work)
            run([sys.executable, '-I', demo / 'ornaments.py', 'ornaments.h'], work)
            sources.extend(copy_audio(work))
            # All 256 columns are pixels, just like the scrolling game's reserved pages.
            shutil.copyfile(ROOT / 'games/block-shooter/game.ovl', work / 'game.ovl')
            name, overlay = 'tide-harbor', 'game.ovl'
        elif args.target == 'aleste':
            game = ROOT / 'games/aleste-1'
            sources = ['main.c', 'engine.s']
            for src in ['main.c', 'menu.h', 'aleste.ovl']:
                shutil.copyfile(game / src, work / src)
            run([sys.executable, '-I', game / 'pack.py'], work)
            name, overlay = 'aleste-1', 'aleste.ovl'
        elif args.target == 'game':
            game = ROOT / 'games/block-shooter'
            shutil.copyfile(game / 'src/main.c', work / 'main.c')
            shutil.copyfile(game / 'game.ovl', work / 'game.ovl')
            name, overlay, sources = 'Block-Shooter', 'game.ovl', ['main.c']
        else:
            shutil.copyfile(ROOT / 'examples/scrolling-test/scrolling.c', work / 'scrolling.c')
            name, overlay, sources = 'scrolling', None, ['scrolling.c']
        compile_gt1(cc, work, name, overlay, sources, args.target == 'music')
        if args.target == 'aleste':
            compile_gt1(cc, work, 'aleste-1-standard', overlay, ['main.c', 'engine-standard.s'])


def build_volumes(cc, demo, pack, volumes, target):
    year = None
    for i, volume in enumerate(volumes, 1):
        if target == 'mmcm':
            if year != volume[0].parent.name:
                year, number = volume[0].parent.name, 1
            name = f'mmcm-{year}-{number:02d}'
        else:
            name = target if i == 1 else f'{target}-{i:02d}'
        with tempfile.TemporaryDirectory(dir=BUILD) as folder:
            work = Path(folder)
            pack['emit'](work, volume, archive=target == 'mmcm')
            sources = ['player.c', 'pt3.s', 'display.c', 'video.s']
            if (work / 'extra.h').exists():
                sources.append('ay_extra.c')
            for src in [*sources, 'voice.h']:
                shutil.copyfile(demo / src, work / src)
            shutil.copyfile(ROOT / 'sdk/audio/sound.s', work / 'sound.s')
            print(name, [pack['title'](f) for f in volume], flush=True)
            compile_gt1(cc, work, name, None, [*sources, 'sound.s'],
                        tracks=[pack['title'](f) for f in volume])
            if target == 'mmcm':
                number += 1


def place_album_tracks(header, target=11600):
    """Reserve contiguous module blocks before glink places smaller fragments."""
    text = header.read_text(encoding='ascii')
    # pack.py emits decimal bytes, with a trailing comma for every byte.
    pattern = re.compile(r'(const byte track\d+\[\])(?: __himem)? = \{([^}]*)\};')
    sizes = {m[1]: m[2].count(',') for m in pattern.finditer(text)}
    if not 2 <= len(sizes) <= 11:
        return False
    # Leave the lower bank room for player code and tables. The upper
    # bank starts at 0x8240. The linker still checks the actual fit.
    total = sum(sizes.values())
    choices = []
    for count in range(1, len(sizes)):
        for low in itertools.combinations(sizes, count):
            used = sum(sizes[name] for name in low)
            if used <= 15000 and total - used <= 0x10000 - 0x8240:
                choices.append((abs(used - target), low))
    if not choices:
        return False
    low = min(choices)[1]

    def place(match):
        attr = '__attribute__((place(0x0800,0x7fff)))' if match[1] in low else '__himem'
        return match[1] + ' ' + attr + ' = {' + match[2] + '};'

    header.write_text(pattern.sub(place, text), encoding='ascii')
    return True


def compile_gt1(cc, work, name, overlay, sources, music=False, tracks=None):
    filename = name + '.gt1'
    opts = ['-map=64k,./' + overlay, '--no-runtime-bss'] if overlay else ['-map=64k']
    if tracks is not None:
        opts = ['-map=128k', '--no-runtime-bss']
    # On Windows glcc's os.execv can return control before lcc exits.
    # Drain the inherited pipe to EOF before removing the build directory.
    command = [sys.executable, '-B', cc, '-o', filename, '-rom=dev7', *opts,
               '--fragments', *sources]
    gt1 = work / filename
    header = work / 'album.h'
    # Keep the generic assembly for STC imports and manual GLCC builds.
    # A volume with only native PT3 cursor semantics can omit three checks
    # per instrument tick, including the STC-only ornament adjustment.
    album = header.read_text(encoding='ascii') if 'pt3.s' in sources and header.is_file() else ''
    if album and '#define STC_CURSOR' not in album:
        command.append('--option=pt_no_stc')
    if '#define PT_PHRASE_TRACK ' in album:
        command.append('--option=pt_album_phrase')
    for feature in ('PT_PHASE', 'PT_SCAN', 'PT_GLIDE', 'PT_AC', 'PT_HARMONICS', 'PT_HARMONIC_PAIR',
                    'PT_BASS', 'PT_BASS_PAIR', 'PT_PHRASE', 'PT_WIDE_KEY', 'PT_HITS', 'PT_ORN_KEYS'):
        if f'#define {feature} 1' in album:
            command.append('--option=' + feature.lower())
    if 'pt3.s' in sources and 'ay_extra.c' not in sources:
        command.append('--option=pt_no_psg')
    # glink 2.6.37 oscillates instead of reporting a fit error for these
    # volumes. Use the same placement pass before starting the linker.
    preplace = name in {'pt3', 'fatalsnipe-unknown-72', 'kuvo-2020-01', 'mmcm-2015-01'}
    # At 11600 the compact linker cycles between placements on NQ 2003
    # volume 4. The 11000 target keeps all eight tracks in their order.
    if name == 'nq-2003-04' and header.is_file():
        placed = place_album_tracks(header, 11000)
    else:
        placed = preplace and header.is_file() and place_album_tracks(header)
    result = subprocess.run(command, cwd=work, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    # An optional score for a single track must not displace the fast
    # tables used by the entire volume.
    if ((result.returncode or not gt1.is_file()) and '--option=pt_wide_key' in command
            and '--option=pt_album_phrase' not in command
            and (b'cannot fit ' in result.stdout or b'map memory exhausted' in result.stdout)):
        header.write_text(album.replace('#define PT_WIDE_KEY 1\n', '').replace('#define PT_HITS 1\n', '').replace('#define PT_ORN_KEYS 1\n', ''), encoding='ascii')
        print(f'{name}: retrying with compact bass keys', flush=True)
        return compile_gt1(cc, work, name, overlay, sources, music, tracks)
    if ((result.returncode or not gt1.is_file()) and '--option=pt_phrase' in command
            and (b'cannot fit ' in result.stdout or b'map memory exhausted' in result.stdout)):
        before, rest = album.split('#define PT_PHRASE 1\n', 1)
        after = rest.split('/* end PT_PHRASE */\n', 1)[1]
        header.write_text(before + after, encoding='ascii')
        print(f'{name}: retrying with the native PT3 decoder', flush=True)
        return compile_gt1(cc, work, name, overlay, sources, music, tracks)
    if ((result.returncode or not gt1.is_file()) and '--option=pt_ac' in command
            and (b'cannot fit ' in result.stdout or b'map memory exhausted' in result.stdout)):
        before, rest = album.split('#define PT_AC 1\n', 1)
        header.write_text(before + rest.split('/* end PT_AC */\n', 1)[1], encoding='ascii')
        print(f'{name}: retrying without secondary ramp gates', flush=True)
        return compile_gt1(cc, work, name, overlay, sources, music, tracks)
    if ((result.returncode or not gt1.is_file()) and '--option=pt_bass' in command
            and b'cannot fit ' in result.stdout):
        # Lose only the accelerator before sacrificing any glide or controls.
        before, rest = album.split('#define PT_BASS 1\n', 1)
        after = rest.split('/* end PT_BASS */\n', 1)[1]
        header.write_text(before + after, encoding='ascii')
        print(f'{name}: retrying without optional bass cache', flush=True)
        return compile_gt1(cc, work, name, overlay, sources, music, tracks)
    if ((result.returncode or not gt1.is_file()) and '--option=pt_glide' in command
            and (b'cannot fit ' in result.stdout or b'map memory exhausted' in result.stdout)):
        # Preserve the original waveform/PWM options before considering
        # compact keys. Never publish a partial event bank.
        print(f'{name}: no room for optional glides, retrying original bank', flush=True)
        before, rest = album.split('#define PT_GLIDE 1\n', 1)
        after = rest.split('/* end PT_GLIDE */\n', 1)[1]
        header.write_text(before + after, encoding='ascii')
        return compile_gt1(cc, work, name, overlay, sources, music, tracks)
    if ((result.returncode or not gt1.is_file()) and tracks is not None
            and b"cannot fit DATA fragment 'track" in result.stdout
            and not placed and header.is_file() and place_album_tracks(header)):
        print(f'{name}: retrying with contiguous track placement', flush=True)
        result = subprocess.run(command, cwd=work, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    if ((result.returncode or not gt1.is_file()) and tracks is not None
            and b'cannot fit BSS fragment' in result.stdout and 'display.c' in sources):
        print(f'{name}: retrying with a temporary title buffer', flush=True)
        result = subprocess.run([*command, '-DPT_TITLE_ON_STACK'], cwd=work,
                                stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    if ((result.returncode or not gt1.is_file()) and tracks is not None
            and b'cannot fit ' in result.stdout and 'pt3.s' in sources
            and header.is_file() and 'PT_SMALL_KEYS' in header.read_text(encoding='ascii')):
        print(f'{name}: retrying with compact pitch table', flush=True)
        result = subprocess.run([*command, '-DPT_TITLE_ON_STACK', '-DPT_SMALL_KEYS',
                                 '--option=pt_small_keys'], cwd=work,
                                stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    if ((result.returncode or not gt1.is_file()) and '--option=pt_harmonics' in command
            and (b'cannot fit ' in result.stdout or b'map memory exhausted' in result.stdout)):
        before, rest = header.read_text(encoding='ascii').split('#define PT_HARMONICS 1\n', 1)
        header.write_text(before + rest.split('/* end PT_HARMONICS */\n', 1)[1], encoding='ascii')
        print(f'{name}: retrying without harmonic profiles', flush=True)
        return compile_gt1(cc, work, name, overlay, sources, music, tracks)
    if result.returncode or not gt1.is_file():
        sys.stdout.buffer.write(result.stdout)
        raise SystemExit(f'GLCC failed to produce {filename}')
    diagnostics, _, report = result.stdout.partition(b'\nFragment map')
    if diagnostics.strip():
        sys.stdout.buffer.write(diagnostics.rstrip() + b'\n')
    if name in ('aleste-1', 'aleste-1-standard'):
        with gt1.open('ab') as stream:
            stream.write((work / 'music.bank').read_bytes())
    digest = hashlib.sha256(gt1.read_bytes()).hexdigest()
    layout = dict(sha256=digest, fragments=parse_fragments(report))
    if tracks is not None:
        # These lookups run while bank 1 replaces the upper program bank.
        for fragment in layout['fragments']:
            if fragment['name'] in ('meter_height', 'decimal_pair') and fragment['end'] > 0x8000:
                raise SystemExit(f"{name}: {fragment['name']} outside common RAM")
        layout['tracks'] = tracks
    sidecar = work / (filename + '.map.json')
    sidecar.write_text(json.dumps(layout, indent=2) + '\n', encoding='utf-8')
    if music:
        dest = BUILD / 'music_data_c'
        dest.mkdir(exist_ok=True)
        for data in work.glob('*.gbas.c'):
            data.replace(dest / data.name)
    # Publish the map before replacing the GT1 that triggers live reload.
    sidecar.replace(BUILD / sidecar.name)
    out = gt1.replace(BUILD / filename)
    print(f'{out.name}: {out.stat().st_size} bytes, SHA-256 {digest}')


if __name__ == '__main__':
    main()
