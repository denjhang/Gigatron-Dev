"""Compare two sets of Contra Plus --pixels replays on the same ROMs."""
import argparse
from pathlib import Path
import re

STAGES = ('Jungle', 'Base', 'Waterfall', 'Base2', 'Snow')
HZ = 6250000 / 104200


def read_route(prefix, route, rom):
    path = Path(f'{prefix}{route}{rom}.log')
    log = path.read_text(encoding='utf-8')
    if f'{rom} campaign clear, lives' not in log:
        raise ValueError(f'Missing campaign clear in {path}')
    hashes = dict(re.findall(r'^playfield (\w+) ([0-9a-f]{64})$', log, re.M))
    counts = {name: (int(scans), int(draws)) for name, scans, draws in
              re.findall(r'^rate (\w+) (\d+) (\d+) ', log, re.M)}
    if set(hashes) != set(STAGES) or not counts.keys() >= set(STAGES):
        raise ValueError(f'Incomplete --pixels run in {path}')
    return hashes, counts


def compare(baseline, candidate, variants):
    errors = []
    for previous,rom in variants:
        for route in ('solo', 'mate'):
            name = f'{rom} {route}'
            a, before = read_route(baseline, route, previous)
            b, after = read_route(candidate, route, rom)
            for stage in STAGES:
                if a[stage] != b[stage]:
                    errors.append(f'{name} {stage} playfield changed')
                if before[stage][1] != after[stage][1]:
                    errors.append(f'{name} {stage} draw count changed')
                if after[stage][0] > before[stage][0]:
                    errors.append(f'{name} {stage} took more video samples')
            for label, data in [('before', before), ('after', after)]:
                times, draws = zip(*(data[k] for k in STAGES))
                fps = [HZ*n/t for n, t in zip(draws, times)]
                print(name, label, ' '.join(f'{x:.2f}' for x in fps),
                      f'combined {HZ*sum(draws)/sum(times):.2f}')
    if errors:
        raise SystemExit('\n'.join(errors))
    print(f'All {10*len(variants)} playfield hashes and draw counts match. No stage slowed down.')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('baseline', help='Log prefix before solo or mate and ROM name')
    parser.add_argument('candidate', help='Log prefix for the new build')
    modes=parser.add_mutually_exclusive_group()
    modes.add_argument('--pairs',action='store_true',help='Compare Unpack with Pairs on identical game binaries')
    modes.add_argument('--place',action='store_true',help='Compare Pairs with Place')
    modes.add_argument('--same',choices=('pairs','place'),help='Compare GT1 builds on one experimental ROM')
    options = parser.parse_args()
    variants=[('stock','stock'),('unpack','unpack')]
    if options.pairs:variants=[('unpack','pairs')]
    if options.place:variants=[('pairs','place')]
    if options.same:variants=[(options.same,options.same)]
    compare(options.baseline, options.candidate, variants)
