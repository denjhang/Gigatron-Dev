"""Package a verified Preview 2 web build, without the Apple disk or test endpoints."""
import csv
import hashlib
import io
import json
from pathlib import Path
import re
import zipfile

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
BUILD = ROOT / 'build/karateka'
WEB = BUILD / 'web/gt'
DEST = BUILD / 'release-preview2'
NAME = 'Karateka-128K7-2026.12.23-preview.2'


def digest(data):
    return hashlib.sha256(data).hexdigest()


def main():
    shots = HERE/'verification/route-a6322308'
    campaign = (shots/'campaign.json').read_bytes()
    report = json.loads(campaign)
    video, audio = report['video'], report['scheduledAudio']
    # This preview documents nine timing exceptions in the otherwise complete run.
    if not (video['pixelExact'] and video['returnedToTitle'] and video['complete']
            and video['matched'] == 3484 and not video['missing'] and not video['extra']
            and video['timingOutliers'] <= 9 and report['strictAudio']['passed']
            and audio['validVoiceCount'] == audio['kinds']['speech'] == 48 and not audio['gaps']
            and report['apple']['sequence'] == {'matched': 36} and audio['kinds']['music'] == 36):
        raise ValueError('Preview 2 campaign does not match release checks')
    programs = ['karateka-1984-128.gt1', 'karateka-sd.gt1']
    if json.loads((WEB/'programs.json').read_bytes()) != programs:
        raise ValueError('Unexpected program list')
    files = {}
    for name, key in [(p, 'gt1') for p in programs] + [('sd.vhd', 'sd'), ('gigatron.rom', 'rom')]:
        data = (WEB/name).read_bytes()
        if digest(data) != report[key]:
            raise ValueError('Unexpected Preview 2 asset ' + name)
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
    images = {pic.name for pic in shots.glob('frame*.png')}
    table = io.StringIO()
    with (shots/'timing.csv').open(encoding='utf8', newline='') as fp:
        rows = csv.DictReader(fp)
        writer = csv.DictWriter(table, fieldnames=rows.fieldnames, lineterminator='\n')
        writer.writeheader()
        for row in rows:
            name = row['file']
            if name in images:
                pic = (shots/name).read_bytes()
                if digest(pic) != row['pngSha256']:
                    raise ValueError('Screenshot mismatch '+name)
                files['screenshots/'+name] = pic
                writer.writerow(row)
                images.remove(name)
    if images or len(list(shots.glob('frame*.png'))) != 11:
        raise ValueError('Missing screenshot or frame metadata')
    files['screenshots/frames.csv'] = table.getvalue().encode('utf8')
    files['verification.json'] = campaign
    doc = (ROOT/'README.md').read_text(encoding='utf8')
    body = doc[doc.index('Climb the cliff'):doc.index('### Akuma and the palace doorway')]
    body = body.replace('](games/karateka/verification/'+shots.name+'/frame', '](screenshots/frame')
    body = body.replace('](games/karateka/', '](https://github.com/denjhang/Gigatron-Dev/blob/karateka-2026.12.23-preview.2/games/karateka/')
    files['README.md'] = ('# Karateka for Gigatron 128K \u00b7 Preview 2\n\n'+body+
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
