"""Verify local inputs, optionally restoring missing files from an old workspace."""
import argparse
import hashlib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('archive', nargs='?', type=Path, help='original Gigatron root; omit to verify only')
    args = parser.parse_args()
    checked = restored = 0
    errors = []
    for line in (ROOT / 'scripts/local-inputs.tsv').read_text(encoding='utf-8').splitlines():
        expected, target, source = line.split('\t')
        dest = ROOT / target
        if not dest.resolve().is_relative_to(ROOT / '.local') and not dest.resolve().is_relative_to(ROOT / 'toolchain'):
            raise SystemExit(f'Unexpected destination: {target}')
        new = not dest.exists()
        path = args.archive / source if new and args.archive else dest
        if not path.is_file():
            errors.append(f'Missing: {path}')
            continue
        data = path.read_bytes()
        if hashlib.sha256(data).hexdigest() != expected:
            errors.append(f'SHA-256 mismatch, skipped: {path}')
            continue
        if new:
            dest.parent.mkdir(parents=True, exist_ok=True)
            with dest.open('xb') as output:
                output.write(data)
            restored += 1
        checked += 1
    print(f'{checked} verified, {restored} restored, {len(errors)} errors.')
    if errors:
        raise SystemExit('\n'.join(errors))


if __name__ == '__main__':
    main()
