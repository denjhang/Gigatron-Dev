"""Run from any directory. Requires Python 3.10+, GALasm 2.1 and Icarus 13 on PATH."""
import itertools
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parent
if not __debug__:
    raise SystemExit("Assertions must be enabled")

def run(folder, *args):
    result = subprocess.run(args, cwd=folder, stdout=subprocess.PIPE,
                            stderr=subprocess.STDOUT, timeout=180,
                            creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0))
    text = result.stdout.decode(errors="replace")
    if result.returncode:
        raise RuntimeError(text)
    return text

def test(version):
    src = ROOT / version
    with tempfile.TemporaryDirectory() as temp:
        work = Path(temp) / version
        work.mkdir()
        shutil.copytree(ROOT / 'board', work.parent / 'board')
        if version == 'r3':
            (work.parent / 'r2').mkdir()
            shutil.copy(ROOT / 'r2' / 'verify.py', work.parent / 'r2')
        for path in src.iterdir():
            if path.suffix in {'.py', '.pld', '.sv', '.jed'}:
                shutil.copy(path, work)
        for p in sorted(work.glob('*.pld')):
            jed = p.with_suffix('.jed')
            golden = jed.read_bytes()
            jed.unlink()
            run(work, 'galasm', '-w', p.name)
            assert golden == jed.read_bytes(), p.name
            print(version, p.stem, "binary rebuild OK")
        print(run(work,sys.executable,'-I','verify.py').strip())
        if version == 'r2':
            print(run(work,sys.executable,'-I','check_banks.py').strip())
        for a,b,c,d in itertools.product([3,15],repeat=4):
            timing = ([f'-Ptb.G5={c}',f'-Ptb.CO={2 if b==3 else 8}',f'-Ptb.AP={3 if c==3 else 20}']
                      if version=='r2' else [f'-Ptb.CO={2 if c==3 else 8}'])
            out = run(work,'iverilog','-g2012','-Wall','-s','tb',
                      f'-Ptb.G2={a}',f'-Ptb.G3={b}',f'-Ptb.G6={d}',*timing,
                      '-o','test.vvp','fitted.v','tb.sv')
            if out.strip():
                print(out.strip())
            sim=run(work,'vvp','test.vvp')
            assert 'PASS G2' in sim and 'addresses=524288' in sim, sim
            assert sim.count('EXPECTED RISK')==3 and 'POSSIBLE OVERLAP' in sim, sim
            print(next(l for l in sim.splitlines() if l.startswith('PASS G2')))
        print(version, "16 timing cases passed, including negative controls. Simulated only.")

if __name__ == '__main__':
    for v in sys.argv[1:] or ['r2','r3']:
        if v not in ('r2','r3'):
            raise SystemExit('Unknown version')
        test(v)
