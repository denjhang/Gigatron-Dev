"""Build from the project root or any other directory. Never modify source inputs."""
import argparse
import hashlib
import os
from pathlib import Path
import re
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
    for filename in ('sound.s', 'clock.s'):
        shutil.copyfile(ROOT / 'sdk/audio' / filename, work / filename)
    shutil.copyfile(PLAYER / 'music.ovl', work / 'music.ovl')
    return f'music-{name}', 'music.ovl', ['sound.s', 'clock.s', 'music.c', data.name]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('target', choices=['game', 'music', 'scrolling', 'harbor'])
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
    cc = GLCC / 'lib/gigatron-lcc/glcc'
    if not cc.is_file():
        raise SystemExit('Set GLCC_ROOT or restore the local toolchain; see toolchain/README.md.')
    BUILD.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(dir=BUILD) as folder:
        work = Path(folder)
        if args.target == 'music':
            song = args.song.resolve() if args.song else PLAYER / 'chord.gbas'
            name, overlay, sources = prepare_music(work, song, args.time, args.piano_accuracy)
        elif args.target == 'harbor':
            demo = ROOT / 'examples/tide-harbor'
            run([sys.executable, '-I', demo / 'panorama.py', 'panorama.h'], work)
            shutil.copyfile(demo / 'harbor.c', work / 'harbor.c')
            # All 256 columns are pixels, just like the scrolling game's reserved pages.
            shutil.copyfile(ROOT / 'games/block-shooter/game.ovl', work / 'game.ovl')
            name, overlay, sources = 'tide-harbor', 'game.ovl', ['harbor.c']
        elif args.target == 'game':
            game = ROOT / 'games/block-shooter'
            shutil.copyfile(game / 'src/main.c', work / 'main.c')
            shutil.copyfile(game / 'game.ovl', work / 'game.ovl')
            name, overlay, sources = 'Block-Shooter', 'game.ovl', ['main.c']
        else:
            shutil.copyfile(ROOT / 'examples/scrolling-test/scrolling.c', work / 'scrolling.c')
            name, overlay, sources = 'scrolling', None, ['scrolling.c']
        filename = name + '.gt1'
        opts = ['-map=64k,./' + overlay, '--no-runtime-bss'] if overlay else ['-map=64k']
        # On Windows glcc's os.execv can return control before lcc exits.
        # Drain the inherited pipe to EOF before removing the build directory.
        result = subprocess.run([sys.executable, '-B', cc, '-o', filename, '-rom=dev7', *opts, *sources],
                                cwd=work, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
        sys.stdout.buffer.write(result.stdout)
        if result.returncode or not (work / filename).is_file():
            raise SystemExit(f'GLCC failed to produce {filename}')
        for data in work.glob('*.gbas.c'):
            dest = BUILD / 'music_data_c'
            dest.mkdir(exist_ok=True)
            data.replace(dest / data.name)
        out = BUILD / filename
        (work / filename).replace(out)
        print(f'{out.name}: {out.stat().st_size} bytes, SHA-256 {hashlib.sha256(out.read_bytes()).hexdigest()}')


if __name__ == '__main__':
    main()
