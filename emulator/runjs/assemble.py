"""Stage the 128K frontend and verified local assets. Never start the emulator."""
import argparse
import gzip
import hashlib
from pathlib import Path
import shutil

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
OUT = ROOT / 'build/emulator'
LOCAL = ROOT / '.local/emulator'
FRONTEND = ('index_128k.html', 'main.js', 'audio.js', 'blinkenlights.js',
            'gamepad.js', 'gigatron.js', 'loader_d.js', 'spi.js', 'vga.js',
            'gt1.js', 'aleste.js', 'profile.js', 'monitor.js', 'monitor.css', 'library.js', 'library.css')
DESKTOP = {
    'neutralino-win_x64.exe': 'a237c71f197e5a25af1b74297a838659ef9c9dd37bb6d39faab9a19d241c9aa4',
    'neutralino.js': '70e3cbb8eda2452d1a7625b6d35045074acc8d2fe607786868fd8e7a4ae91dbc',
    'favicon.ico': '6334c8432558113df8a4a0f797fe60c70633f0622ba183af0d16ad2d86683f5b',
}


def verified(path, expected):
    if not path.is_file():
        raise SystemExit(f'Missing: {path} (see docs/hardware/rom128k7.md)')
    data = path.read_bytes()
    if hashlib.sha256(data).hexdigest() != expected:
        raise SystemExit(f'Wrong SHA-256: {path}')
    return data


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--web-only', action='store_true', help='skip Neutralino files')
    args = parser.parse_args()
    rom = ROOT / '.local/rom/128k7s8.rom'
    if not rom.is_file():
        rom = ROOT / 'build/rom/128k7s8.rom'
    image = verified(rom, '3b3be025f31b1e9158d61b37ef7393e4fcd536f43ce89e707823c307e43c1e59')
    disk = gzip.decompress(verified(LOCAL / 'sd.vhd.gz',
        '96df76d443944d1eed00275ea05668aeee04577f164d57d986826fccf880cd54'))
    if hashlib.sha256(disk).hexdigest() != '6779fc068bbf295ab68e6c8c541ffa615ee034f21ea08d19cca710ba2d578623':
        raise SystemExit('Unexpected decompressed sd.vhd')
    desktop = {} if args.web_only else {f: verified(LOCAL / f, h) for f, h in DESKTOP.items()}

    resources = OUT / 'resources'
    resources.mkdir(parents=True, exist_ok=True)
    for name in FRONTEND:
        shutil.copyfile(HERE / 'resources' / name, resources / name)
    (resources / 'gigatron.rom').write_bytes(image)
    (resources / 'sd.vhd').write_bytes(disk)
    if desktop:
        shutil.copyfile(HERE / 'neutralino.config.json', OUT / 'neutralino.config.json')
        for name, data in desktop.items():
            target = OUT if name.endswith('.exe') else resources
            (target / name).write_bytes(data)
    print(f'Staged {resources / "index_128k.html"} (ROM: {len(image)}, SD: {len(disk)} bytes)')


if __name__ == '__main__':
    main()
