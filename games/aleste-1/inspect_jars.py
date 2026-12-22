"""Offline reference export. Run only the verified CFR tool and JDK javap."""
from pathlib import Path
from zipfile import ZipFile
import hashlib
import io
import re
import subprocess

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / 'build/aleste-java'
CFR = OUT / 'tools/cfr-0.152.jar'
DIGEST = 'f686e8f3ded377d7bc87d216a90e9e9512df4156e75b06c655a16648ae8765b2'


def export(jar, target):
    folder = OUT / target
    folder.mkdir(parents=True, exist_ok=True)
    names = list('bcdef')
    if sorted(n for n in jar.namelist() if n.endswith('.class')) != [n+'.class' for n in names]:
        raise ValueError('Expected the five Aleste MIDlet classes')
    files = [folder / (n+'.class') for n in names]
    for path in files:
        path.write_bytes(jar.read(path.name))
    output = folder / 'expanded'
    subprocess.run(['java', '-Xmx512m', '-jar', CFR, *files, '--outputdir', output,
                    '--renameillegalidents', 'true', '--renamedupmembers', 'true',
                    '--silent', 'true', '--removeboilerplate', 'false',
                    '--hidebridgemethods', 'false', '--liftconstructorinit', 'false',
                    '--outputencoding', 'utf-8'], check=True)
    # Count Code attributes separately for each class. Include constructors
    # and static initializers. This checks coverage, not recompilability.
    total = 0
    with (folder/'bytecode.txt').open('wb') as out:
        for name in names:
            listing = subprocess.check_output(['javap','-classpath',folder,'-c','-p','-s',name])
            listing = listing.replace(b'\r',b'')
            out.write(listing)
            source = (output/(name+'.java')).read_text(encoding='utf-8')
            count = len(re.findall(rb'^ +Code:$',listing,re.M))
            bodies = len(re.findall(r'^    (?:public |private |protected |static ).*\{$',source,re.M))
            if not count or count != bodies or 'Exception decompiling' in source:
                raise ValueError(f'{target}/{name}: {count} bytecode bodies, {bodies} Java bodies')
            total += count
    print(target, '5 classes,',total,'method and initializer bodies')


if __name__ == '__main__':
    if not CFR.exists() or hashlib.sha256(CFR.read_bytes()).hexdigest() != DIGEST:
        raise SystemExit(f'Expected verified CFR 0.152 at {CFR}')
    with ZipFile(ROOT/'games/Power-Strike_J2ME_ZH_v102-Nokia-N7260.jar') as jar:
        export(jar,'nokia102')
    with ZipFile(ROOT/'games/Power-Strike_J2ME_EN_v103.zip') as archive:
        with ZipFile(io.BytesIO(archive.read(next(n for n in archive.namelist() if n.endswith('.jar'))))) as jar:
            export(jar,'english103')
