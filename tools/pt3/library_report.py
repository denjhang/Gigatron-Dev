"""Join per-chip diagnostics to source names, preserving aliases in the detail CSV."""
import csv
import json
from collections import Counter, defaultdict
from pathlib import Path

base = Path('build/ay-lab')
parts = json.loads((base/'parts.json').read_bytes())


def read(name):
    return {k: row for k, *row in map(json.loads,(base/(name+'.jsonl')).read_text().splitlines())}


direct = read('compare')
retry = read('normalized')
features = read('features')
assert direct.keys() == parts.keys() == features.keys()
authors = defaultdict(Counter)
totals = Counter()
with (base/'detail.csv').open('w', newline='', encoding='utf-8-sig') as f:
    writer = csv.writer(f)
    writer.writerow(['author','file','chip','key','path','reference_ticks','checked_ticks',
                     'result','differences','first_tick','original_status','env2','env3','longest_windows'])
    for k, names in parts.items():
        n, errors, first, status = retry.get(k,direct[k])
        counts, windows = features[k]
        ok = status == 'ok' and not errors and n == counts['ticks']
        mode = 'normalized' if k in retry else 'direct'
        row = Counter({mode if ok else 'review':1, 'checked':n, 'reference':counts['ticks']})
        totals.update(row)
        for artist in {p.split('/')[0] for p, chip in names}:
            authors[artist].update(row)
        for p, chip in names:
            writer.writerow([p.split('/')[0],p,chip,k,mode,counts['ticks'],n,status,
                             json.dumps(errors),json.dumps(first),direct[k][-1],
                             counts.get('env2',0),counts.get('env3',0),json.dumps(windows)])
with (base/'coverage.csv').open('w', newline='', encoding='utf-8-sig') as f:
    writer = csv.writer(f)
    fields = ['direct','normalized','review','reference','checked']
    writer.writerow(['artist',*fields])
    for artist, counts in sorted(authors.items()):
        writer.writerow([artist,*(counts[k] for k in fields)])
    writer.writerow(['UNIQUE',*(totals[k] for k in fields)])
print(totals,authors['nq'])
if totals['review']:
    raise SystemExit('See detail.csv for unresolved cases')
