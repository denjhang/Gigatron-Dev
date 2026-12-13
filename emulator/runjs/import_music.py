"""Import the legacy bin/music collection into the local GT1 catalog."""
import argparse
from pathlib import Path
import re

BUILD = Path(__file__).resolve().parents[2] / 'build'


def import_music(root, target):
    files = sorted((root / 'music_gt1').glob('*.gt1'))
    if not files:
        raise SystemExit('Expected a music_gt1 folder containing GT1 files')
    if (root / 'music_128k.gt1').is_file():
        files.append(root / 'music_128k.gt1')
    target.mkdir(parents=True, exist_ok=True)
    added = 0
    for src in files:
        name = src.name.replace(' ', '-')
        if not re.fullmatch(r'[A-Za-z0-9_][A-Za-z0-9_.-]*[.]gt1', name, re.I):
            raise SystemExit(f'Unsupported filename: {src.name}')
        dest = target / name
        data = src.read_bytes()
        if dest.exists():
            if dest.read_bytes() != data:
                raise SystemExit(f'Refusing to overwrite {dest}')
            continue
        with dest.open('xb') as out:
            out.write(data)
        added += 1
    print(f'{len(files)} GT1 files, {added} added, {len(files) - added} unchanged')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('music', type=Path, help='legacy bin/music directory')
    import_music(parser.parse_args().music, BUILD)
