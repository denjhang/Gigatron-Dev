"""Prepare and serve the offline Apple2js reference on loopback."""
import argparse
import base64
import functools
import hashlib

import json
from pathlib import Path
import subprocess
import sys
import tarfile
from urllib.request import urlopen
import zipfile

sys.path.insert(0,str(Path(__file__).resolve().parent))
from disk import HERE, OUT, images, read_disk
from windows_output import GameHandler, LocalServer

WEB=OUT/'web'
SOURCES={
    'apple2js':('ee0aed25f73c69d0245e86a2a5fccb3324c3056c','44dc66c0d91513462a1e9e6615c7667e25e08248265821de970c9d61f9d3f60f'),
    'cpu6502':('dca469ab95e38a3fa1a63e95be2f65aa155dc86d','3891523676985a2e7b3bcac1b4d8e3bdeee686affdf98afa898842d4e470eee4')
}


def get(path,url,fetch):
    if not path.exists():
        if not fetch:
            raise SystemExit(f'Missing {path.name}, run with --fetch to prepare the local dependencies')
        with urlopen(url,timeout=60) as src:
            path.write_bytes(src.read())
    return path.read_bytes()


def build(fetch):
    disk=read_disk()
    WEB.mkdir(parents=True,exist_ok=True)
    for project,(rev,sha) in SOURCES.items():
        path=OUT/(project+'.zip')
        data=get(path,f'https://codeload.github.com/whscullin/{project}/zip/{rev}',fetch)
        if hashlib.sha256(data).hexdigest()!=sha:
            raise ValueError(f'{project} archive mismatch')
        with zipfile.ZipFile(path) as z:
            z.extractall(OUT)
    lock=OUT/('apple2js-'+SOURCES['apple2js'][0])/'package-lock.json'
    ts=json.loads(lock.read_text(encoding='utf8'))['packages']['node_modules/typescript']
    archive=OUT/'typescript.tgz'
    data=get(archive,ts['resolved'],fetch)
    if 'sha512-'+base64.b64encode(hashlib.sha512(data).digest()).decode()!=ts['integrity']:
        raise ValueError('TypeScript integrity mismatch')
    with tarfile.open(archive) as pkg:
        for name in ('package/lib/typescript.js','package/LICENSE.txt'):
            dest=OUT/name
            dest.parent.mkdir(parents=True,exist_ok=True)
            dest.write_bytes(pkg.extractfile(name).read())
    subprocess.run(['node',HERE/'apple-build.mjs'],check=True)
    (WEB/'karateka.dsk').write_bytes(disk)
    for n,(m,_) in enumerate(images(disk)):
        (WEB/f'{n}.ram').write_bytes(m)
    subprocess.run(['node',HERE/'title.mjs'],check=True)


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('--fetch',action='store_true')
    parser.add_argument('--build',action='store_true')
    parser.add_argument('--port',type=int,default=8784)
    parser.add_argument('--pcm-text',action='store_true',help='Redirect the normal /_gt/pcm output to local samples, without opening a playback device.')
    opt=parser.parse_args()
    if opt.fetch or opt.build or not all((WEB/f).exists() for f in ('karateka.dsk','title.hgr','play.mjs','campaign.mjs','reference.html')):
        build(opt.fetch)
    if not opt.build:
        handler=functools.partial(GameHandler,directory=str(WEB))
        with LocalServer(('127.0.0.1',opt.port),handler) as server:
            capture=OUT/'muted-runs'
            capture.mkdir(exist_ok=True)
            server.recorder.capture=capture
            if opt.pcm_text:
                server.speaker.capture=capture
                print('PCM redirected to',capture,flush=True)
            print(f'http://127.0.0.1:{opt.port}/',flush=True)
            server.serve_forever(poll_interval=0.1)
