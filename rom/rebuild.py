"""Rebuild and verify both 128K images; no emulator or external tools required."""
import argparse
import hashlib
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
OUT = ROOT / 'build/rom'
IMAGES = {
    'dev128k7': ('[128k7]', 4, 'd7a8a347c1fe380a185a252c798a9c80e9315557e3589a9f4183554e0918cd72'),
    '128k7s8': ('128k7s8', 8, '3b3be025f31b1e9158d61b37ef7393e4fcd536f43ce89e707823c307e43c1e59'),
}

# Makefile: DEV7APPS followed by the dev128k7.rom-specific arguments, in ROM order.
APPS = '''
RacerHorizon=Apps/Racer/Horizon-256x16.gt1z
Racer=Apps/Racer/Racer.gt1z
SYS_Racer.py
Snake=Apps/Snake/Snake_v3.gt1z
Mandelbrot=Apps/Mandelbrot/Mandelbrot_v2.gt1z
Loader=Apps/Loader/Loader.gt1z
Bricks=Apps/Bricks/Bricks_v2.gt1z
GtMine=Apps/GtMine/gtmine.gt1z
TinyBASIC=Apps/TinyBASIC/TinyBASIC_v6.gt1z
TicTac=Apps/TicTac/TicTac_v2.gt1z
WozMon=Apps/WozMon/WozMon.gt1z
Apple1=Apps/Apple-1/Apple-1_v3.gt1z
MSBASIC=Apps/MSBASIC/MSBASIC.gt1z
Credits=Apps/Credits/Credits.gt1z
Frogstroll=Apps/More/frogstroll.gt1z
Shuttle=Apps/More/shuttle.gt1z
Egg=Apps/Horizon/Horizon_c.gt1z
SpiSd=Apps/SpiCard/system7.gt1z
Main=Apps/MainMenu/MainMenu_sd.gcl
Reset=Core/Reset.gcl
'''.split()

# Only the hash-checked subset is visible to the assembler, not the whole archive.
DRIVER = '''
import runpy, sys
sys.path.extend(['Core', 'Apps/Racer'])
runpy.run_path('Core/dev.asm.py', run_name='__main__')
'''


def stage(source, work):
    for line in (HERE / 'inputs.sha256').read_text('ascii').splitlines():
        expected, name = line.split('  ', 1)
        path = source / name
        if not path.is_file():
            raise SystemExit(f'Missing input: {path}')
        data = path.read_bytes()
        if hashlib.sha256(data).hexdigest() != expected:
            raise SystemExit(f'Wrong input SHA-256: {path}')
        target = work / name
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(data)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--source', type=Path, default=ROOT / '.local/rom/source',
                        help='Gigatron ROM source root containing Core/ and Apps/')
    args = parser.parse_args()
    OUT.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=OUT) as folder:
        work = Path(folder)
        stage(args.source, work)
        for name, (display, bits, expected) in IMAGES.items():
            command = [sys.executable, '-I', '-B', '-X', 'utf8', '-c', DRIVER,
                       f'-DROMNAME="{name}.rom"', f'-DDISPLAYNAME="{display}"',
                       '-DWITH_128K_BOARD=1', f'-DWITH_AUDIO_BITS={bits}', *APPS]
            result = subprocess.run(command, cwd=work, stdout=subprocess.PIPE)
            if result.returncode:
                sys.stdout.buffer.write(result.stdout)
                raise SystemExit(f'Assembly failed: {name}')
            data = (work / f'{name}.rom').read_bytes()
            actual = hashlib.sha256(data).hexdigest()
            if actual != expected:
                raise SystemExit(f'{name}: unexpected SHA-256 {actual}')
            print(f'{name}.rom: {len(data)} bytes, SHA-256 {actual} OK')
        for name in IMAGES:
            for ext in ('.lst', '.rom'):
                shutil.copyfile(work / (name + ext), OUT / (name + ext))


if __name__ == '__main__':
    main()
