"""Exercise gain and native PT3 loop points through real button presses on 128K7."""
import json
from pathlib import Path
import runpy
import shutil
import struct
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[1]
DEMO = ROOT / 'examples/pt3-player'
build = runpy.run_path(str(ROOT / 'scripts/build.py'))
pack = runpy.run_path(str(DEMO / 'pack.py'))


def module(note):
    # Two identical two-second positions, looping back to the second.
    data = bytearray(210)
    data[:14] = b'ProTracker 3.6'
    struct.pack_into('<5BH', data, 98, 32, 2, 5, 2, 1, 204)
    data[201:204] = bytes([0, 0, 255])
    struct.pack_into('<3H', data, 204, 210, 210, 210)
    data.extend([0xb1, 1, 0xf0, 2, note] + [0xd0]*19 + [0])
    struct.pack_into('<H', data, 107, len(data))
    data.extend([0, 1, 1, 0x8f, 0, 0])
    struct.pack_into('<H', data, 169, len(data))
    data.extend([0, 1, 0])
    return data


def replay(dest, name, items, *args, compact=False):
    work = dest / name
    work.mkdir()
    files = []
    for filename, data in items.items():
        path = work / filename
        path.write_bytes(data)
        files.append(path)
    pack['emit'](work, files)
    sources = ['player.c', 'pt3.s', 'display.c', 'video.s']
    if files[0].suffix == '.psg':
        sources.append('ay_extra.c')
    for source in sources + ['voice.h']:
        shutil.copyfile(DEMO/source, work/source)
    shutil.copyfile(ROOT/'sdk/audio/sound.s', work/'sound.s')
    compile_gt1 = build['compile_gt1']
    compile_gt1.__globals__['BUILD'] = dest
    opts = ['-DPT_SMALL_KEYS', '--option=pt_small_keys'] if compact else []
    compile_gt1(build['GLCC']/'lib/gigatron-lcc/glcc', work, name, None,
                sources + ['sound.s'] + opts, tracks=[f.stem for f in files])
    subprocess.run(['node', 'tests/pt3-replay.mjs', '--gt1', dest/(name+'.gt1'), *args],
                   cwd=ROOT, check=True, stdout=subprocess.DEVNULL)


def main():
    with tempfile.TemporaryDirectory(dir=ROOT/'build') as folder:
        dest = Path(folder)
        replay(dest, 'transport', {'low.pt3': module(0x70), 'high.pt3': module(0x80)},
               '--settings-test', 'order')
        header = b'PSG' + bytes([26]) + bytes(12)
        mix = bytes([255,0,40,1,0,2,29,3,0,4,13,5,0,6,4,7,24,8,15,9,15,10,15])
        replay(dest, 'mix', {'mix.psg': header + mix + bytes([255])*600 + bytes([253])},
               '--settings-test', 'gain')
        print('Order, repeat, continuous mode and both gain ranges OK')

        # Step across all original tone divisors, three per tick. OSC4 is
        # muted and its shuffled noise index depends on the frame counter.
        sweep = bytearray(header)
        for p in range(1, 4096, 3):
            sweep.append(255)
            for i in range(3):
                sweep.extend([2*i, (p+i)&255, 2*i+1, (p+i)>>8])
            sweep.extend([7,56,8,15,9,15,10,15])
        sweep.append(253)
        traces = []
        for name in ('normal', 'compact'):
            path = dest/(name+'.json')
            replay(dest, name, {'sweep.psg': sweep}, '--loop', '--trace', path,
                   compact=name == 'compact')
            traces.append([tick[:3] for tick in json.loads(path.read_bytes())])
        assert len(traces[0]) == 1365 and traces[0] == traces[1]
        print('All 4095 nonzero tone divisors match on 128K7')


if __name__ == '__main__':
    main()
