"""Index audible shared envelopes and retain longest contiguous test windows."""
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
import struct, json, csv
base = Path('build/ay-lab')


def classify(k):
    length = int((base / (k+'.result')).read_text().split()[0])
    raw = (base / (k+'.regs')).read_bytes()
    assert len(raw) >= length*15
    counts = Counter(ticks=length)
    spans = {}
    prev = None
    last = 0
    for j, r in enumerate(struct.iter_unpack('<HHHBBBBBHBB', raw[:length*15])):
        if r[10] and last == r[9]:
            counts['retrigger'] += 1
        last = r[9]
        if not (r[5] | r[6] | r[7]) & 16:
            prev = None
            continue
        e = [i for i in range(3) if r[5+i] & 16]
        p, shape = r[8:10]
        d = max(1, p) * (2 if shape in (10, 14) else 1)
        counts['env'+str(len(e))] += 1
        if not p:
            counts['zero'] += 1
        if len(e) == 1:
            prev = None
            continue
        tones = sorted((r[i] & 4095 for i in e if not r[4] & (1 << i)), reverse=True)
        if any(not r[4] & (8 << i) for i in e):
            counts['shared_noise'] += 1
        if shape not in (8, 10, 12, 14):
            name = 'one_shot'
        elif d > 346:
            name = 'slow'
        elif not tones:
            name = 'pure'
        elif len(tones) == 1:
            name = 'pure+tone'
        elif tones[0] == tones[-1]:
            name = 'unison'
        elif len(tones) == 3:
            name = 'three_tones'
        else:
            a, b = tones
            unit = 16*d
            n = (a+unit//2)//unit
            if abs(a-2*b) <= 4 and 1 <= n <= 8 and abs(a-n*unit)*32 <= a:
                name = f'{n}:2:1'
            elif abs(a-b)*32 <= a:
                name = 'detune'
            elif abs(a-2*b) <= 4:
                name = 'octave_other'
            else:
                name = 'other'
        counts[name] += 1
        if name != prev:
            start = j
        prev = name
        if name not in spans or spans[name][0] < j-start+1:
            spans[name] = (j-start+1, start)
    return k, counts, spans


if __name__ == '__main__':
    parts = json.loads((base/'parts.json').read_bytes())
    authors = {}
    with ProcessPoolExecutor(3) as pool, (base/'features.jsonl').open('w') as out:
        for k, c, spans in pool.map(classify, parts, chunksize=5):
            print(json.dumps([k,c,spans]), file=out)
            for artist in set(path.split('/')[0] for path, label in parts[k]):
                authors.setdefault(artist, Counter()).update(c)
    total = sum(authors.values(), Counter())
    with (base/'authors.csv').open('w', encoding='utf-8-sig', newline='') as f:
        writer = csv.DictWriter(f, ['artist', *total])
        writer.writeheader()
        for artist, c in sorted(authors.items()):
            writer.writerow(dict(c, artist=artist))
    print(total, authors['nq'])
