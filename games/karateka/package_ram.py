"""Build the card-free Preview 3 distribution from the tested player."""
import csv
import hashlib
import json
import re
from pathlib import Path
from zipfile import ZipFile, ZipInfo, ZIP_DEFLATED

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
BUILD = ROOT / 'build/karateka'
WEB = BUILD / 'web-ram/gt'
OUT = BUILD / 'release-preview3'
PROOF = HERE / 'verification/preview3'
NAME = 'Karateka-128K7-2026.12.25-preview.3'


def digest(data):
    return hashlib.sha256(data).hexdigest()


def sums(files):
    return ''.join(f'{digest(files[k])}  {k}\n' for k in sorted(files)).encode()


def main():
    report = json.loads((PROOF / 'summary.json').read_bytes())
    files = {}
    for name, key in [('karateka.gt1', 'gt1'), ('gigatron.rom', 'rom')]:
        data = (WEB / name).read_bytes()
        if digest(data) != report[key]:
            raise ValueError('Mismatched ' + name)
        files['gt/' + name] = data
    for src in (ROOT / 'emulator/runjs/resources').iterdir():
        if src.suffix in ('.js', '.css'):
            data = (WEB / src.name).read_bytes()
            if data.replace(b'\r\n', b'\n') != src.read_bytes().replace(b'\r\n', b'\n'):
                raise ValueError('Modified player script ' + src.name)
            files['gt/' + src.name] = data
    for name in ('index.html', 'index_128k.html', 'programs.json'):
        files['gt/' + name] = (WEB / name).read_bytes()
    if json.loads(files['gt/programs.json']) != ['karateka.gt1']:
        raise ValueError('Unexpected program list')
    for name in ('vendor', 'fonts'):
        for src in (WEB / name).iterdir():
            if src.is_file() and src.suffix in ('.js', '.css', '.txt', '.woff', '.ttf', '.svg', '.otf', '.eot'):
                files['gt/' + name + '/' + src.name] = src.read_bytes()
    for name in ('index.html', 'index_128k.html'):
        html = files['gt/' + name].decode('utf8')
        if any(k in html for k in ('__capture', 'capture_')):
            raise ValueError('Expected local production player')
        for path in re.findall(r'(?:src|href)="([^"#]+)"', html):
            if 'gt/' + path.split('?')[0].removeprefix('./') not in files:
                raise ValueError('Missing player resource ' + path)
    for name in ('rom', 'emulator/runjs'):
        files['licenses/' + name.split('/')[-1] + '.txt'] = (ROOT / name / 'LICENSE').read_bytes()
    for src in PROOF.iterdir():
        if src.suffix in ('.png', '.csv', '.json'):
            files['verification/' + src.name] = src.read_bytes()
    with (PROOF / 'frames.csv').open(encoding='utf8') as fp:
        for row in csv.DictReader(fp):
            if digest(files['verification/' + row['file']]) != row['sha256']:
                raise ValueError('Screenshot mismatch')
    body = (ROOT / 'README.md').read_text('utf8').split('## Play locally')[1].split('## Preview 3 results')[0]
    files['README.md'] = ('# Karateka for Gigatron 128K - Preview 3\n\n## Play locally' + body +
                          'See licenses/ for the ROM and player licenses and gt/vendor/ for dependencies.\n').encode()
    files['SHA256SUMS.txt'] = sums(files)
    OUT.mkdir(exist_ok=True, parents=True)
    archive = OUT / (NAME + '.zip')
    with ZipFile(archive, 'w') as z:
        for name, data in sorted(files.items()):
            info = ZipInfo(NAME + '/' + name, (2026, 12, 25, 0, 0, 0))
            info.create_system = 3
            info.external_attr = 0o100644 << 16
            z.writestr(info, data, compress_type=ZIP_DEFLATED, compresslevel=9)
    with ZipFile(archive) as z:
        if z.testzip() or any(z.read(NAME + '/' + name) != data for name, data in files.items()):
            raise ValueError('Archive verification failed')
    (OUT / 'karateka.gt1').write_bytes(files['gt/karateka.gt1'])
    checksums = sums({archive.name: archive.read_bytes(), 'karateka.gt1': files['gt/karateka.gt1']})
    (OUT / 'SHA256SUMS.txt').write_bytes(checksums)
    print(checksums.decode())


if __name__ == '__main__':
    main()
