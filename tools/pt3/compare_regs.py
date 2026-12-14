"""Compare first-loop reference .regs dumps with the PT3 inspection decoder."""
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
import json, struct, sys
sys.path.insert(0, 'tools/pt3')
from inspect_pt3 import validate, Player
base = Path('build/ay-lab')


def compare(k, data=None):
    counts = Counter()
    first = {}
    def miss(field):
        counts[field] += 1
        first.setdefault(field, j)
    try:
        song = validate(data if data is not None else (base / (k+'.pt3')).read_bytes(), archive=True)
        player = Player(song)
        length = int((base / (k+'.result')).read_text().split()[0])
        frames = struct.iter_unpack('<HHHBBBBBHBB', (base / (k+'.regs')).read_bytes())
        j = 0
        for _, row, speed, cells in song.rows():
            player.begin_row(row, cells)
            write = any(c and c.env_write for c in cells)
            for tick in range(speed):
                player.tick()
                if j >= length:
                    return k, j, counts, first, 'longer'
                r = next(frames)
                if bool(r[10]) != (write and tick == 0):
                    miss('trigger')
                if (r[5] | r[6] | r[7]) & 16:
                    if r[8] != player.env_period:
                        miss('period')
                    if r[9] != player.shape:
                        miss('shape')
                noise = False
                for i, v in enumerate(player.voices):
                    a = r[5+i]
                    if (16 if a & 16 else a) != (16 if v.amplitude & 16 else v.amplitude):
                        miss('volume')
                    if not a:
                        continue
                    tone = not r[4] & (1 << i)
                    n = not r[4] & (8 << i)
                    noise |= n
                    if tone != v.tone or n != v.noise:
                        miss('gates')
                    if tone and (r[i] & 4095) != v.period:
                        miss('pitch')
                if noise and (r[3] & 31) != player.noise_period:
                    miss('noise')
                j += 1
        return k, j, counts, first, 'ok' if j == length else 'shorter'
    except Exception as err:
        return k, 0, counts, first, repr(err)


if __name__ == '__main__':
    keys = json.loads((base/'parts.json').read_bytes())
    with ProcessPoolExecutor(5) as pool, (base/'compare.jsonl').open('w') as out:
        for i, row in enumerate(pool.map(compare, keys, chunksize=3)):
            print(json.dumps(row), file=out, flush=True)
            if i % 200 == 0 or i < 3:
                print(i, row)
