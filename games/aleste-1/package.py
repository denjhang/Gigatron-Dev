"""Package the tested Aleste 1 GT1 and the two browser kits for Preview 2."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

ROOT = Path(__file__).resolve().parents[2]
BUILD = ROOT / 'build'
WEB = ROOT / 'emulator/runjs'
OUT = BUILD / 'aleste-release-preview2'
BASELINE = '9a0db14828c6a1b0a02ed23258614ce15e1a55eefeadebfc5ad9103a1a3b4fe5'
FIRMWARE = {
    '128k7s8': '3b3be025f31b1e9158d61b37ef7393e4fcd536f43ce89e707823c307e43c1e59',
    'Compact': 'ac669cabd81e90c6c2ce458fbd039e9b1e70492a0d4bcfa65b90ab9c7804d3d6',
}

LAUNCH = """from http.server import ThreadingHTTPServer
from pathlib import Path
import runpy
import sys
import webbrowser

root = Path(__file__).resolve().parent
handler = runpy.run_path(str(root / 'emulator/runjs/serve.py'))['Handler']
rom = 'gigatron.rom'
compact = root / 'build/compact.rom'
if compact.is_file():
    handler.compact = compact
    rom = compact.name
with ThreadingHTTPServer(('127.0.0.1', 0), handler) as server:
    url = f'http://127.0.0.1:{server.server_port}/?gt1=aleste-1.gt1&rom={rom}&sd=0'
    print(url, flush=True)
    if '--no-browser' not in sys.argv:
        webbrowser.open(url)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
"""

HELP = """Aleste 1 / Power Strike | Gigatron 128K | Mode 2 | Preview 2 | {edition}

Extract the whole ZIP. Run python -I play.py with Python 3.10 or newer.
On Windows you can use py -3 -I play.py. Leave the terminal open while
playing. The server listens on loopback. Press Ctrl+C to stop it.
The browser needs internet access for its JavaScript and CSS libraries.
Enable sound in the emulator. The title starts a demo after five seconds.

Arrow keys move and navigate. Page Up starts, pauses and resumes.
Delete fires or confirms. Insert toggles auto-fire or returns to the menu.
In Sound Test, use Up/Down to switch between music and sound effects,
Left/Right to select a track, Delete to play and Page Up to stop.

In Settings select VOLUME and press Left/Right for levels 1 through 4.
Press Delete to mute or unmute. The emulator volume is independent.

This preview includes three stages and EX. Frame pacing can slow down
and some projectiles can briefly disappear. Physical hardware is untested.
The game requires a 128K loader supporting the GTB3 bank extension.
The original game and its assets belong to their respective owners.
The included BSD licenses apply to the Gigatron firmware and emulator.
https://github.com/denjhang/Gigatron-Dev/releases/tag/aleste-2026.12.23-preview.2
"""


def checksums(files):
    return ''.join(f'{sha256(data).hexdigest()}  {name}\n'
                   for name, data in sorted(files.items())).encode()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--compact-rom', type=Path, default=BUILD/'rom-lab/compact.rom')
    args = parser.parse_args()
    game = (BUILD/'aleste-1.gt1').read_bytes()
    layout = json.loads((BUILD/'aleste-1.gt1.map.json').read_text(encoding='utf-8'))
    if sha256(game).hexdigest() != BASELINE or layout['sha256'] != BASELINE:
        raise ValueError('Expected the Preview 2 GT1 and matching map')
    roms = {'128k7s8': (BUILD/'emulator/resources/gigatron.rom').read_bytes(),
            'Compact': args.compact_rom.read_bytes()}
    for name, data in roms.items():
        if sha256(data).hexdigest() != FIRMWARE[name]:
            raise ValueError(f'Unexpected {name} firmware')

    common = {'play.py': LAUNCH.encode(), 'build/aleste-1.gt1': game}
    resources = 'index_128k.html main.js aleste.js audio.js blinkenlights.js gamepad.js gigatron.js loader_d.js spi.js vga.js gt1.js profile.js monitor.js monitor.css library.js library.css'
    for path in [ROOT/'rom/LICENSE', WEB/'LICENSE', WEB/'serve.py',
                 *(WEB/'resources'/name for name in resources.split())]:
        common[path.relative_to(ROOT).as_posix()] = path.read_bytes().replace(b'\r\n', b'\n')

    OUT.mkdir(parents=True, exist_ok=True)
    assets = {'aleste-1.gt1': game}
    for edition, rom in roms.items():
        files = dict(common)
        member = 'build/compact.rom' if edition == 'Compact' else 'build/emulator/resources/gigatron.rom'
        files[member] = rom
        files['README.txt'] = HELP.format(edition=edition).encode()
        files['SHA256SUMS.txt'] = checksums(files)
        archive = OUT/f'Aleste-1-{edition}.zip'
        with ZipFile(archive, 'w') as z:
            for name, data in sorted(files.items()):
                z.writestr(ZipInfo(name), data, compress_type=ZIP_DEFLATED)
        assets[archive.name] = archive.read_bytes()
    (OUT/'aleste-1.gt1').write_bytes(game)
    (OUT/'SHA256SUMS.txt').write_bytes(checksums(assets))
    print(checksums(assets).decode())


if __name__ == '__main__':
    main()
