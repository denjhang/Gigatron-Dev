"""Rebuild lb3361's pinned dev128k7 and isolated 8-bit audio controls."""
import argparse
import hashlib
from pathlib import Path
import runpy
import subprocess
import sys
import tempfile
import urllib.request

lab=runpy.run_path(str(Path(__file__).with_name('column.py')))
base=lab['base']
OUT=lab['OUT']
REVISION='86d763cb9671b9e6f1b9aa247cd48bb36b1d1a73'
OFFICIAL='1bd2f582047ee24e9100f3b0fa1d79376a43ba9049f6d275735f9a417328e0fc'
INPUTS="""
6dbcd23b2b7f75905fd885a6ed788741252d71f056bfa24c9346ce803d9fff5b  Apps/Credits/Credits.gt1z
0e68afe84d240b4c3a65f80242fae7ad33c044d146a76d908a0cd0b1d39d9955  Apps/GtMine/gtmine.gt1z
ff5a598022b42606a086d7d31270a1f0ec51489e6e27b4ee3e34a1973692e579  Apps/Horizon/Horizon_c.gt1z
27cfa550ecc63bfa6e0e9ad6d020f7fddab2b40f36b65d1ae0780766e38cc844  Apps/Frogstroll/frogstroll.gt1z
206831bae4dbede2ea86485f62b7beb6af071fd9d8c33ed0e4abed46e67f1c95  Apps/Shuttle/shuttle.gt1z
9e38291bda2c555bc4d7f34a95ca08e93afdc3f9f87f3fa6c37eac8066bd8a88  Apps/SpiCard/system7.gt1z
fc31496796ddf360056e55e22f04c4ce92c1d5ad29db73a49e592cfe532554f0  Core/Reset.gcl
f1198f2a7d4f21e248069c531e64798b82a0080bad86b93ad284122107f1e7b7  Core/dev.asm.py
424c1d33040b352d38e824cffbbab2991bf61225bf8fcfdc3aac5b37fc5e8ea0  Core/interface-dev.json
"""
def digest(data):
    return hashlib.sha256(data).hexdigest()

def stage(work,download):
    for row in INPUTS.strip().splitlines():
        expected,name=row.split('  ')
        cache=OUT/REVISION[:10]/name
        if not cache.is_file():
            if not download:
                raise SystemExit(f'Missing {name}. Use --fetch for the nine pinned public inputs.')
            url=f'https://raw.githubusercontent.com/lb3361/gigatron-rom/{REVISION}/{name}'
            with urllib.request.urlopen(url,timeout=30) as response:
                data=response.read()
            if digest(data)!=expected:raise ValueError(name)
            cache.parent.mkdir(parents=True,exist_ok=True)
            cache.write_bytes(data)
        data=cache.read_bytes()
        if digest(data)!=expected:raise ValueError(name)
        target=work/name
        target.parent.mkdir(parents=True,exist_ok=True)
        target.write_bytes(data)

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--source',type=Path,default=lab['ROOT']/'.local/rom/source')
    parser.add_argument('--fetch',action='store_true')
    args=parser.parse_args()
    OUT.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory(dir=OUT) as folder:
        work=Path(folder)
        base['stage'](args.source,work)
        stage(work,args.fetch)
        apps=[x.replace('Apps/More/frog','Apps/Frogstroll/frog').replace('Apps/More/shuttle','Apps/Shuttle/shuttle') for x in base['APPS']]
        for key,name in [('lb4','dev128k7'),('lb8','128k7s8'),('lbmid','128k7s8')]:
            display,bits,_=base['IMAGES'][name]
            if key=='lbmid':
                src=work/'Core/dev.asm.py'
                src.write_text(lab['add_blit'](src.read_text('utf8'),'mid'),encoding='utf8')
            cmd=[sys.executable,'-I','-B','-X','utf8','-c',base['DRIVER'],
                 f'-DROMNAME="{name}.rom"',f'-DDISPLAYNAME="{display}"',
                 '-DWITH_128K_BOARD=1',f'-DWITH_AUDIO_BITS={bits}',*apps]
            result=subprocess.run(cmd,cwd=work,stdout=subprocess.PIPE)
            if result.returncode:
                sys.stdout.buffer.write(result.stdout[-1000:])
                raise SystemExit('Upstream assembly failed')
            rom=(work/(name+'.rom')).read_bytes()
            if key=='lb8': stock=rom
            if key=='lbmid': rom=lab['overlay'](stock,rom,0xeb00,'mid')
            print(key,digest(rom))
            if key=='lb4' and digest(rom)!=OFFICIAL:raise SystemExit('Upstream ROM mismatch')
            (OUT/(key+'.rom')).write_bytes(rom)
            (OUT/(key+'.lst')).write_bytes((work/(name+'.lst')).read_bytes())

if __name__=='__main__':main()
