"""Replay both versions against the unmodified local JAR. No network or RMS."""
import argparse
import hashlib
import os
from pathlib import Path
import subprocess
import sys
from zipfile import ZipFile

root = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(root/'games/aleste-1'))
from midp import sources
from recover import OUT

def run(version, seed, frames):
    work = OUT/version
    jar = work/'midlet.jar'
    if version=='nokia102':
        data = (root/'games/Power-Strike_J2ME_ZH_v102-Nokia-N7260.jar').read_bytes()
        digest = '79aadee0976cfed5ec4a132881dea393a1225bd5f2701559437d6f7683556625'
    else:
        with ZipFile(root/'games/Power-Strike_J2ME_EN_v103.zip') as archive:
            data = archive.read(next(n for n in archive.namelist() if n.endswith('.jar')))
        digest = '91f0857274dbc767113fae38e4e6bd84419916bc8f364172f8e7eeafaf64833e'
    if hashlib.sha256(data).hexdigest()!=digest:
        raise ValueError('Unknown local JAR')
    jar.write_bytes(data)
    traces = []
    for kind in ['original','compiled']:
        path = work/('turns' if args.turn else f'replay-{seed}')/kind
        cp = [adapter]
        if kind=='compiled':
            cp.append(work/'compiled')
        cp.append(jar)
        subprocess.run(['java','-Djava.awt.headless=true','-Dmicroedition.platform=Nokia7260','-cp',os.pathsep.join(map(str,cp)),
                        'AlesteReplay',path,kind,version,str(seed),str(frames),*(['turn'] if args.turn else ['pilot'] if args.pilot else [])],check=True,timeout=120)
        traces.append((path/'frames.tsv').read_text().splitlines())
    if traces[0]!=traces[1]:
        for i,(a,b) in enumerate(zip(*traces)):
            if a!=b:
                raise AssertionError(f'{version} first mismatch {i}: {a[:220]} / {b[:220]}')
        raise AssertionError('unequal lengths')
    if args.weapons:
        weapon=SEEDS[version].index(seed)+1
        rows=[row.split('\t') for row in traces[0][1:]]
        def actor(row,kind,id):
            return any(s.startswith(f'{kind},{id},') for s in row[16:])
        def first(predicate,after):
            return next(i for i,row in enumerate(rows) if i>after and predicate(row))
        pod=first(lambda r:actor(r,8,weapon-1),0)
        opened=first(lambda r:actor(r,9,weapon-1),pod)
        equipped=first(lambda r:r[10:13]==[str(weapon),'2' if weapon==1 else '1','800'],opened)
        shot=first(lambda r:actor(r,6,weapon),equipped)
        print(version,weapon,'pod/open/collect/fire',pod,opened,equipped,shot,flush=True)
    else:
        print(version,len(traces[0])-1,'frames identical')

SEEDS={'nokia102':[16,10,9,41,3,20,1,5], 'english103':[9,10,16,3,6,4,2,1]}

if __name__=='__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--seed',type=int,default=41)
    parser.add_argument('--frames',type=int,default=400)
    parser.add_argument('--nokia',action='store_true')
    parser.add_argument('--pilot',action='store_true')
    parser.add_argument('--weapons',action='store_true')
    parser.add_argument('--turn',action='store_true')
    args = parser.parse_args()
    adapter=OUT/'adapter'
    adapter.mkdir(exist_ok=True)
    subprocess.run(['javac','-J-Duser.language=en','-encoding','UTF-8','-d',adapter,
                    *sources(adapter),root/'tests/AlesteReplay.java'],check=True)
    for version in (['nokia102'] if args.nokia else ['nokia102','english103']):
        if args.weapons:
            args.pilot=True
            for seed in SEEDS[version]:
                run(version,seed,325)
        else:
            run(version,args.seed,args.frames)
