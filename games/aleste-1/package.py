"""Publishable Aleste Preview 4 files. Run after building the game and Flight ROM."""
from hashlib import sha256
import json
from pathlib import Path

BUILD = Path(__file__).resolve().parents[2] / 'build'
OUT = BUILD / 'aleste-release-preview4'
# Pin the tested pair and the ABI 3 ROM with matching compiled sprite masks.
FILES = {
    'Aleste-1-Standard.gt1': ('aleste-1-standard.gt1',
        '25ec9fafa1155c01f0d9acae823effca0a9b2d83b22d0ae7a222d146882e4f4c'),
    'Aleste-1-Flight.gt1': ('aleste-1.gt1',
        '6b90ff09119792ad601c31591ea33d656aebeab8d2aa4ca2c331713d1a8229ca'),
    'Aleste-1-Flight.rom': ('rom-lab/flight.rom',
        '3727f87c084a825271843c21221f89fe6fd0dfaf3e01c003e04c76c4b75c38ec'),
}


def main():
    assets = {}
    for name, (path, expected) in FILES.items():
        data = (BUILD / path).read_bytes()
        if sha256(data).hexdigest() != expected:
            raise ValueError(f'Unexpected Preview 4 artifact: {path}')
        if name.endswith('.gt1'):
            layout = json.loads((BUILD / (path + '.map.json')).read_text(encoding='utf-8'))
            if layout['sha256'] != expected or data[-32772:-32768] != b'GTB3':
                raise ValueError(f'Invalid GTB3 trailer or mismatched map: {path}')
        assets[name] = data

    OUT.mkdir(parents=True, exist_ok=True)
    for name, data in assets.items():
        (OUT / name).write_bytes(data)
        print(f'{sha256(data).hexdigest()}  {name}')


if __name__ == '__main__':
    main()
