"""Deploy the local comparison UI alongside the cached Apple2js build."""
import re
import shutil
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from disk import HERE,OUT
root=HERE.parents[1]
resident='--resident' in sys.argv
web=OUT/('web-ram' if resident else 'web')
dest=web/'pair'
dest.mkdir(exist_ok=True,parents=True)
for name in ['pair.html','pair.mjs','pair-audio.mjs','desktop-audio.mjs','frames.html','frames.mjs']:
    if (HERE/name).exists():shutil.copyfile(HERE/name,web/name)
for file in ['gt1.js','gigatron.js','spi.js']:
    shutil.copyfile(root/'emulator/runjs/resources'/file,dest/file)
shutil.copyfile(root/'build/emulator/resources/gigatron.rom',dest/'gigatron.rom')
for label,suffix in [('sd','-sd'),('native',''),('baseline','-baseline'),('m2','-m2')]:
    for ext in ('.gt1','.gt1.map.json'):
        p=OUT.parent/('karateka'+suffix+ext)
        if p.exists():shutil.copyfile(p,dest/(label+ext))
if resident or (OUT.parent/'karateka-sd.gt1').exists():
    gt=web/'gt'
    gt.mkdir(exist_ok=True)
    for ext in ('*.js','*.css','index_128k.html'):
        for file in (root/'emulator/runjs/resources').glob(ext):shutil.copyfile(file,gt/file.name)
    shutil.copyfile(dest/'gigatron.rom',gt/'gigatron.rom')
    if resident:
        shutil.copyfile(HERE/'index_ram.html',gt/'index.html')
        shutil.copyfile(OUT.parent/'karateka.gt1',gt/'karateka.gt1')
        (gt/'programs.json').write_text('["karateka.gt1"]')
        assert not (gt/'sd.vhd').exists()
    else:
        shutil.copyfile(OUT.parent/'karateka.vhd',gt/'sd.vhd')
        for ext in ('.gt1','.gt1.map.json'):shutil.copyfile(dest/('sd'+ext),gt/('karateka-sd'+ext))
        # The stock player recognises the year/number filename and allocates
        # its longer music queue. The short-latency entry remains available.
        shutil.copyfile(gt/'karateka-sd.gt1',gt/'karateka-1984-128.gt1')
        (gt/'programs.json').write_text('["karateka-1984-128.gt1","karateka-sd.gt1"]')
    # Local, integrity-checked copies of the same runjs UI dependencies.
    import hashlib,base64
    vendor=root/'build/desktop339/vendor'
    if vendor.is_dir():
        shutil.copytree(vendor,gt/'vendor',dirs_exist_ok=True)
        (gt/'fonts').mkdir(exist_ok=True)
        for font in vendor.glob('open-iconic.*'):
            shutil.copyfile(font,gt/'fonts'/font.name)
        html=gt/'index_128k.html'
        def local(match):
            url=match.group(0)
            name='slate.min.css' if 'bootswatch/' in url else url.split('/')[-1]
            assert (gt/'vendor'/name).is_file()
            return './vendor/'+name
        markup=re.sub(r'https://[^"]+',local,html.read_text(encoding='utf-8'))
        markup=markup.replace('src="./vendor/rxjs.umd.min.js"','src="./vendor/rxjs.umd.min.js" integrity="sha256-IVLop5SYIXCkwdrjKnTjGoEhj9dHgcJ7DWKKAr9TJBM="')
        for name,algo,expected in re.findall(r'\./vendor/([^"]+)" integrity="(sha\d+)-([^"]+)"',markup):
            assert base64.b64encode(hashlib.new(algo,(vendor/name).read_bytes()).digest()).decode()==expected,name
        html.write_text(markup,encoding='utf-8')
    else:print('Offline support requires build/desktop339/vendor')
    for file in (root/'emulator/runjs/resources').glob('*.js'):
        assert (gt/file.name).read_bytes()==file.read_bytes(),file.name
    for stale in ['audit128.mjs','cartridge-audio.mjs']:
        (gt/stale).unlink(missing_ok=True)
    if resident:
        print('http://127.0.0.1:8796/gt/index.html')
        sys.exit(0)
    print('http://127.0.0.1:8784/gt/index_128k.html?gt1=karateka-1984-128.gt1')
for page,extension in [('pair.html','.gt1'),('frames.html','-audit.json')]:
    p=web/page
    s=p.read_text(encoding='utf-8-sig')
    def available(m):
        if m[1] not in ('native','baseline','m2'):return m[0]
        return m[0] if (dest/(m[1]+extension)).is_file() else ''
    p.write_text(re.sub(r'<option value="([a-z0-9]+)">[^<]*</option>',available,s),encoding='utf-8')
print('http://127.0.0.1:8784/pair.html')
