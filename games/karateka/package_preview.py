"""Package a verified Preview 1 web build, without the Apple disk or test endpoints."""
import csv
import hashlib
import json
from pathlib import Path
import re
import zipfile

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
BUILD = ROOT / 'build/karateka'
WEB = BUILD / 'web/gt'
DEST = BUILD / 'release-preview1'
NAME = 'Karateka-128K7-2026.12.23-preview.1'


def digest(data):
    return hashlib.sha256(data).hexdigest()


def main():
    report = json.loads((HERE/'verification/browser.json').read_bytes())
    files = {}
    for name, key in [('karateka-sd.gt1', 'gt1'), ('sd.vhd', 'sd'), ('gigatron.rom', 'rom')]:
        data = (WEB/name).read_bytes()
        if digest(data) != report[key]:
            raise ValueError('Unexpected Preview 1 asset ' + name)
        files['gt/'+name] = data
    # Only the stock scripts and styles belong in the public player.
    for src in (ROOT/'emulator/runjs/resources').iterdir():
        if src.suffix in ('.js','.css'):
            data = (WEB/src.name).read_bytes()
            if data.replace(b'\r\n',b'\n') != src.read_bytes().replace(b'\r\n',b'\n'):
                raise ValueError('Unexpected player code in '+src.name)
            files['gt/'+src.name] = data
    for name in ('programs.json','karateka-sd.gt1.map.json','index_128k.html'):
        files['gt/'+name] = (WEB/name).read_bytes()
    html = files['gt/index_128k.html'].decode('utf8')
    if '__capture' in html or 'capture_' in html or 'https://' in html:
        raise ValueError('Use the local vendor build from pair.py')
    for folder in ('fonts','vendor'):
        for f in (WEB/folder).iterdir():
            if f.is_file() and f.suffix in ('.css','.txt','.js','.eot','.otf','.svg','.ttf','.woff'):
                files['gt/'+folder+'/'+f.name] = f.read_bytes()
    for path in re.findall(r'(?:src|href)="\./([^"]+)"',html):
        if 'gt/'+path not in files:
            raise ValueError('Missing browser resource '+path)
    for name in ('rom','emulator/runjs'):
        files['licenses/'+name.split('/')[-1]+'.txt'] = (ROOT/name/'LICENSE').read_bytes()
    shots = HERE/'screenshots'
    files['screenshots/frames.csv'] = (shots/'frames.csv').read_bytes()
    with (shots/'frames.csv').open(encoding='utf8') as fp:
        for row in csv.DictReader(fp):
            pic = (shots/row['filename']).read_bytes()
            if digest(pic) != row['sha256']:
                raise ValueError('Screenshot mismatch')
            files['screenshots/'+row['filename']] = pic
    files['verification.json'] = (HERE/'verification/browser.json').read_bytes()
    doc = (ROOT/'README.md').read_text(encoding='utf8')
    start = doc.index('Climb the cliff')
    cut = doc.index('## Source and verification')
    body = doc[start:cut].replace('games/karateka/screenshots/', 'screenshots/')
    body = body.replace('](games/karateka/verification/', '](https://github.com/denjhang/Gigatron-Dev/blob/karateka-2026.12.23-preview.1/games/karateka/verification/')
    files['README.md'] = ('# Karateka for Gigatron 128K · Preview 1\n\n'+body+
        'See `licenses/` for ROM and runJS licenses and `gt/vendor/` for the third-party licenses.\n').encode('utf8')
    files['SHA256SUMS.txt'] = ''.join(digest(files[k])+'  '+k+'\n' for k in sorted(files)).encode()
    DEST.mkdir(exist_ok=True,parents=True)
    archive = DEST/(NAME+'.zip')
    with zipfile.ZipFile(archive,'w') as z:
        for name,data in sorted(files.items()):
            info = zipfile.ZipInfo(NAME+'/'+name, (2026,12,23,0,0,0))
            info.external_attr = 0o100644 << 16
            info.create_system = 3
            z.writestr(info,data,compress_type=zipfile.ZIP_DEFLATED,compresslevel=9)
    value = digest(archive.read_bytes())
    (DEST/'SHA256SUMS.txt').write_bytes((value+'  '+archive.name+'\n').encode())
    print(archive.name,len(files),archive.stat().st_size,value)


if __name__ == '__main__':
    main()
