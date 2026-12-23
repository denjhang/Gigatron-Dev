"""Deploy the user's unmodified Famicom cartridge and local WebNES on loopback."""
from pathlib import Path
from hashlib import sha256,sha1
import zipfile,re,shutil
here=Path(__file__).resolve().parent
project=here.parents[1]/'build/WebNES/project'
out=here.parents[1]/'build/karateka/web/nes'
out.mkdir(exist_ok=True,parents=True)
with zipfile.ZipFile(here.parent/'Karateka (J) [p1].zip') as z:
    rom=z.read('Karateka (J) [p1].nes')
assert sha256(rom).hexdigest()=='cf8dba68f3254d30aebeb857973ac095565195ab71fef769d65fe3fc854b1ae7'
(out/'game.nes').write_bytes(rom)
src=re.findall(r'src="(js/(?:utils|nes|interface)/[^"]+\.js)"',(project/'index_app.html').read_text(encoding='utf8'))
scripts=[]
for name in src:
    if re.search('mapper[1-9]|decompress7z',name):continue
    scripts.append((project/name).read_bytes())
assert scripts
(out/'webnes.js').write_bytes(b'\n;\n'.join(scripts))
(out/'index.html').write_text((here/'nes.html').read_text(encoding='utf8').replace('ROM_DIGEST',sha1(rom[16:]).hexdigest()),encoding='utf8')
print('http://127.0.0.1:8784/nes/index.html')
