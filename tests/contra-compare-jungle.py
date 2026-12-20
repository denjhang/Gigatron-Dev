"""Compare completed Jungle draws at common simulation ticks on two ROMs."""
import argparse
import json
from pathlib import Path


def read(folder, rom, mate):
    route = 'mate' if mate else 'solo'
    data = json.loads((folder / f'jungle-{rom}-{route}.json').read_text('utf8'))
    assert data['rom'] == rom and data['mate'] == mate
    draws = data['draws']
    # The new demo picks up F before S and releases fire one step sooner.
    assert draws[0]['logic'] == 2 and draws[-1]['logic'] in (4988,5000)
    assert draws[-1]['kills'] == 20 and draws[-1]['camera'] == 1536
    assert all(a['scan'] <= b['scan'] and b['logic'] - a['logic'] in (2, 4)
               for a, b in zip(draws, draws[1:]))
    return data['gt'], {row['logic']: row for row in draws}


def compare(folder, left, right):
    errors = []
    for mate in (False, True):
        route = 'companion' if mate else 'solo'
        a_id, a = read(folder, left, mate)
        b_id, b = read(folder, right, mate)
        assert a_id == b_id, 'Use identical GT1s for this ROM comparison'
        assert max(a)==max(b),'The two runs must complete on the same tick'
        common = sorted(a.keys() & b.keys())
        print(route, len(a), len(b), 'common', len(common),
              'only', left, len(a)-len(common), 'only', right, len(b)-len(common))
        for tick in common:
            changed = [k for k in a[tick] if k != 'scan' and a[tick][k] != b[tick][k]]
            if changed:
                errors.append((route, tick, changed))
    if errors:
        raise SystemExit(f'{len(errors)} different draws, first differences {errors[:10]}')
    print('All shared simulation ticks matched, including all 128x112 pixels.')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('left')
    parser.add_argument('right')
    parser.add_argument('--folder', type=Path, default=Path('build/plus'))
    args = parser.parse_args()
    compare(args.folder, args.left, args.right)
