"""Build the three Contra Plus download kits from the verified Mode 2 files."""
from hashlib import sha256
from pathlib import Path
from zipfile import ZipFile, ZipInfo, ZIP_DEFLATED
import json

ROOT = Path(__file__).resolve().parents[2]
BUILD = ROOT / 'build'
OUT = BUILD / 'contra-release'
WEB = ROOT / 'emulator/runjs'
ROMS = {
    'Compact': ('rom-lab/compact.rom', 'ac669cabd81e90c6c2ce458fbd039e9b1e70492a0d4bcfa65b90ab9c7804d3d6'),
    'Place': ('rom-lab/place.rom', '44a34be5ec0cd4335fe55904d1e6aaa6bc4111ce82a1fcd2c4bec96b0b46f0cb'),
    '128k7s8': ('emulator/resources/gigatron.rom', '3b3be025f31b1e9158d61b37ef7393e4fcd536f43ce89e707823c307e43c1e59'),
}
LAUNCH = '''from http.server import ThreadingHTTPServer
from pathlib import Path
import runpy
import sys
import webbrowser

handler = runpy.run_path(str(Path(__file__).resolve().parent / 'emulator/runjs/serve.py'))['Handler']
with ThreadingHTTPServer(('127.0.0.1', 0), handler) as server:
    url = f'http://127.0.0.1:{server.server_port}/?gt1=contra-plus.gt1&rom=ROMNAME&sd=0'
    print(url, flush=True)
    if '--no-browser' not in sys.argv:
        webbrowser.open(url)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
'''


def checksums(files):
    return ''.join(f'{sha256(data).hexdigest()}  {name}\n'
                   for name, data in sorted(files.items())).encode()


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    game = (BUILD / 'contra-plus.gt1').read_bytes()
    layout = json.loads((BUILD / 'contra-plus.gt1.map.json').read_text())
    if sha256(game).hexdigest() != layout['sha256'] or b'GTB3' not in game:
        raise ValueError('GT1 and banked build map must match')
    assets = {'contra-plus.gt1': game}
    for edition, (path, digest) in ROMS.items():
        rom = (BUILD / path).read_bytes()
        name = Path(path).name
        if sha256(rom).hexdigest() != digest:
            raise ValueError(f'Unexpected {name}')
        files = {
            'build/contra-plus.gt1': game,
            'build/' + path: rom,
            'rom/LICENSE': (ROOT / 'rom/LICENSE').read_bytes(),
            'play.py': LAUNCH.replace('ROMNAME', name).encode(),
            'README.txt': f"""Contra Plus for Gigatron 128K | Mode 2 | {edition}

Extract all files, then run python -I play.py with Python 3.10 or later.
On Windows you can also use py -3 -I play.py. Leave the terminal open.
The launcher serves this folder on loopback and opens your browser.
The web interface needs internet access for its JavaScript and CSS libraries.
Press Ctrl+C in the terminal to stop the server.

Check for {name} above the screen and STAGE 1~4 on the title.
Arrow keys move and aim. Page Up starts, Delete jumps and Insert fires.
Wait five seconds after the title explosion to watch the AI run.
Press A (Delete) to exit the demo. 2 Players adds an AI companion.

Stages 1 through 4 lead to three Snow Field bonus encounters.
The GT1 needs a 128K loader that preserves its GTB3 trailer.
The included emulator supports replay. Physical hardware is untested.
This unofficial research port has no affiliation with Konami or Nintendo.
Only the Gigatron firmware and emulator carry their respective BSD licenses.
https://github.com/denjhang/Gigatron-Dev/tree/codex/contra-rom
""".encode(),
        }
        for source in [WEB/'LICENSE', WEB/'serve.py', *(WEB/'resources').iterdir()]:
            if source.name in ('LICENSE', 'serve.py', 'index_128k.html') or source.suffix in ('.js', '.css'):
                files[source.relative_to(ROOT).as_posix()] = source.read_bytes()
        files['SHA256SUMS.txt'] = checksums(files)
        archive = OUT / f'Contra-Plus-{edition}.zip'
        with ZipFile(archive, 'w') as z:
            for member, data in sorted(files.items()):
                z.writestr(ZipInfo(member), data, compress_type=ZIP_DEFLATED)
        assets[archive.name] = archive.read_bytes()
    (OUT/'contra-plus.gt1').write_bytes(game)
    (OUT/'SHA256SUMS.txt').write_bytes(checksums(assets))
    print(checksums(assets).decode())


if __name__ == '__main__':
    main()
