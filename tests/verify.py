"""Run the GT1 regression builds. Use --archive with local music and the C++ converter."""
import argparse
import hashlib
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]


def check(name, expected, *args):
    result = subprocess.run([sys.executable, '-I', 'scripts/build.py', *args], cwd=ROOT,
                            stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    if result.returncode:
        sys.stdout.buffer.write(result.stdout)
        raise SystemExit(f'Build failed: {name}')
    data = (ROOT / 'build' / name).read_bytes()
    actual = hashlib.sha256(data).hexdigest()
    if actual != expected:
        raise SystemExit(f'{name}: expected {expected}, got {actual}')
    print(f'OK: {name} ({len(data)} bytes; {args[-1]})')
    return data


def check_harbor(data):
    # Unlike the standard 160-column display, this panorama uses every page tail.
    offset = 0
    while offset == 0 or data[offset]:
        address = int.from_bytes(data[offset:offset + 2], 'big')
        size = data[offset + 2] or 256
        if address < 0x8000 and address + size > 0x0800:
            raise SystemExit(f'Harbor segment overlaps VRAM: {address:#06x} + {size}')
        offset += size + 3
    if data[offset:] != b'\x00\x02\x00':
        raise SystemExit('Unexpected harbor GT1 entry')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--archive', action='store_true')
    args = parser.parse_args()
    check('Block-Shooter.gt1', '3d9c809c6ce6155ed918936ac1d1f256a90de54086c0b147178c22ca02906715', 'game')
    check('scrolling.gt1', '3631e755945afe0bbed038a7df6736a89d0df6b2f514c76f4789386fec28c0eb', 'scrolling')
    harbor = check('tide-harbor.gt1', 'fc9921cabba9a2239f84ec0793e795bfe90e16d144b9cbc9fbf43b22b2758a6a', 'harbor')
    check_harbor(harbor)
    check('music-chord.gt1', '6d1129e9bf622e4e8dea03bf5fdaee3b4466af5b270617ae7aa482a60cd118e2', 'music')
    events = (ROOT / 'build/music_data_c/chord.gbas.c').read_text(encoding='utf-8').replace('\n', '').replace(' ', '')
    for event in ['W(4,72,109,3)', 'X(4)', 'D(126),D(24)']:
        if event not in events:
            raise SystemExit(f'Missing event: {event}')
    if args.archive:
        short = 'd9c0d9dd22af1dd198d1217ebe2607e32d1739e53be830e061607ff824b9a1a1'
        check('music-bwv883f1701.gt1', '8bcc4408bad9950c2485de77a042812ae4418093bf3df5ebf9f01c488aa604be',
              'music', '--song', '.local/music/bwv883f1701.gbas.c')
        check('music-bwv881p.gt1', short, 'music', '--song', '.local/music/bwv881p.gbas')
        check('music-bwv881p.gt1', short, 'music', '--song', '.local/music/bwv881p.mid',
              '--time', '5', '--piano-accuracy', '5')


if __name__ == '__main__':
    main()
