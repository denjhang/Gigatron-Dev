"""Build the optional Aleste 128k7s8 cartridge ROM in isolation."""
from pathlib import Path
from hashlib import sha256
import ast
import runpy
import sys
import subprocess
import tempfile

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
base = runpy.run_path(str(HERE / 'rebuild.py'))
OUT = ROOT / 'build/rom-lab'


def build(work, engine):
    data = next(line for line in engine.read_text('ascii').splitlines() if line.startswith('RUNS = '))
    masks = ast.literal_eval(data.split(' = ', 1)[1])
    tag = sha256(repr(masks).encode('ascii')).digest()[:4]
    # Never compile mutable badge pixels into ROM.
    assert list(masks) == [131,132,133,135,136,137,138,139,140,141,142,146,149,153,155,156,157]
    del masks[149], masks[153]
    base['stage'](ROOT / '.local/rom/source', work)
    core = work / 'Core/dev.asm.py'
    original = core.read_text('utf8')
    anchor = "trampoline()\n\n#-----------------------------------------------------------------------\n#\n#  $0a00 ROM page 10"
    assert original.count(anchor) == original.count('\nend()\n') == 1
    marker = f"""
assert 0x0900 <= pc() <= 0x09f0
fillers(until=0xf0)
for value in b'GTR\\x01\\x06F\\x03'+{tag!r}: ld(value)
"""
    native = f'\nmasks = {masks!r}\n' + (HERE / 'flight_native.py').read_text('utf8')
    native += "\nalign(0x100)\nwhile pc()<0xf100: nop()\n" + (HERE / 'flight_rows.py').read_text('utf8')
    # Keep the original BLIT handler and all public opcode addresses.
    # Only redirect the FSM entry in this private ROM build.
    pos = original.index("label('blit#17')")
    end = original.index("label('blit#3a')",pos)
    stub = original[pos:end].replace("ld('blit#3a')","ld('strip_dispatch')").replace(
        "ld(hi('FSM23_ENTER'))","ld(hi('strip_enter'))")
    assert "ld('strip_dispatch')" in stub and "ld(hi('strip_enter'))" in stub
    original = original[:pos]+stub+original[end:]
    native += "\n" + (HERE / 'flight_blit.py').read_text('utf8')
    native += "\n" + (HERE / "flight_move.py").read_text("utf8")
    core.write_text(original.replace(anchor, marker+anchor).replace('\nend()\n', native+'\nend()\n'), 'utf8')
    apps = ['Loader=Apps/Loader/Loader.gt1z', 'SpiSd=Apps/SpiCard/system7.gt1z',
            'Main=Apps/Loader/Loader.gt1z', 'Reset=Core/Reset.gcl']
    command = [sys.executable, '-I', '-B', '-X', 'utf8', '-c', base['DRIVER'],
               '-DROMNAME="flight.rom"', '-DDISPLAYNAME="128k7s8"',
               '-DWITH_128K_BOARD=1', '-DWITH_AUDIO_BITS=8', *apps]
    result = subprocess.run(command, cwd=work, stdout=subprocess.PIPE)
    if result.returncode:
        sys.stdout.buffer.write(result.stdout[-800:])
        raise SystemExit(result.returncode)
    for ext in ('.lst', '.rom'):
        data = (work / ('flight'+ext)).read_bytes()
        (OUT / ('flight'+ext)).write_bytes(data)
    print('flight.rom', sha256(data).hexdigest())


if __name__ == '__main__':
    OUT.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=OUT) as folder:
        work = Path(folder)
        if len(sys.argv) > 1:
            engine = Path(sys.argv[1])
        else:
            subprocess.run([sys.executable, '-I', ROOT/'games/aleste-1/pack.py'], cwd=work, check=True)
            engine = work/'engine.s'
        build(work, engine)
