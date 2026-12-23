"""Export corresponding RGB scanouts and the original Apple colour pages."""
from pathlib import Path
import json,shutil
from hashlib import sha256
d=Path(__file__).resolve().parents[2]/'build/karateka'
web=d/'web'
data=web/'pair'
old=d/'floor-before'
prior=json.loads((old/'input-report.json').read_bytes())
rec=json.loads((data/'input.json').read_bytes())
audit=json.loads((data/'input-audit.json').read_bytes())
assert rec['hash']==audit['hash']==sha256((d.parent/'karateka-sd.gt1').read_bytes()).hexdigest()
assert rec['hash']!=prior['gt1']
cases=[]
content=bytearray()
with (data/'input.bin').open('rb') as video:
    for src in sorted(old.glob('*.bin'),key=lambda f:tuple(map(int,f.stem.split('-')))):
        s,i=map(int,src.stem.split('-'))
        row=next(r for r in audit['rows'] if r['scene']==s and r['id']==i)
        assert row['v'] is not None and not row['scanDiff']
        with (data/f'play-{s}.hgr').open('rb') as hgr:
            hgr.seek((i-1)*8192)
            content.extend(hgr.read(8192))
        content.extend(src.read_bytes())
        video.seek(row['gtImage']*19200)
        content.extend(video.read(19200))
        cases.append([s,i,row['v'],row['pose']])
assert len(content)==len(cases)*(8192+38400)
(data/'surfaces.bin').write_bytes(content)
(data/'surfaces.json').write_text(json.dumps(dict(cases=cases,previous=prior['gt1'],current=rec['hash'])))
shutil.copyfile(Path(__file__).with_name('surfaces.html'),web/'surfaces.html')
print('http://127.0.0.1:8784/surfaces.html')
