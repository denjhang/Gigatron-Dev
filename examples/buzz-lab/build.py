"""Build the six-part, single-oscillator Buzz listening test."""
from pathlib import Path
import math
import runpy
import tempfile

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
build = runpy.run_path(str(ROOT / 'scripts/build.py'))
# AY DAC levels from the local ZXTune AYVolumeTab, rounded to six bits.
levels = [0, 0x0340, 0x04c0, 0x06f2, 0x0a44, 0x0f13, 0x1510, 0x227e,
          0x289f, 0x414e, 0x5b21, 0x7258, 0x905e, 0xb550, 0xd7a0, 0xffff]
env = [round(63 * levels[x // 4] / 65535) for x in range(64)]
tables = [[env[x] if (x - phase) % 32 >= 16 else 0 for x in range(64)]
          for phase in range(32)]
patches = []
for phase, table in enumerate(tables):
    changes = [(4 * x + 1, v) for x, v in enumerate(table) if (x - phase) % 16 == 15]
    check = tables[phase - 1].copy()
    for addr, v in changes:
        check[addr // 4] = v
    assert check == table
    patches.extend(n for pair in changes for n in pair)

def data(name, values):
    return 'const unsigned char ' + name + '[] = {' + ','.join(map(str, values)) + '};\n'

tracks = ['Saw', 'wavA clip', 'wavX XOR', 'wavA + wavX', 'AY full table', 'AY delta']
(build['BUILD']).mkdir(exist_ok=True)
with tempfile.TemporaryDirectory(dir=build['BUILD']) as tmp:
    work = Path(tmp)
    for name in ('lab.c', 'wave.s'):
        (work / name).write_bytes((HERE / name).read_bytes())
    (work / 'tables.h').write_text(data('waves', sum(tables, [])) + data('patches', patches)
        + data('sweep', [round(24 - 24 * math.cos(math.tau * i / 300)) for i in range(300)]))
    build['compile_gt1'](build['GLCC'] / 'lib/gigatron-lcc/glcc', work, 'buzz-lab', None,
                         ['lab.c', 'wave.s'], tracks=tracks)
