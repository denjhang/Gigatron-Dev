"""Compile the lead's pitch gestures into the last 16 frames of a half-bar."""
from pathlib import Path
import sys


def WV(c, n, v, w, cents):
    hz = 440 * 2 ** (((n - 69) * 100 + cents) / 1200)
    key = round(32768 * hz / 7812.5)
    if not (1 <= c <= 4 and 0 < key <= 16384 and 64 <= v <= 127 and 0 <= w <= 3):
        raise ValueError((c, n, v, w, cents))
    return f'{179 + c},{v},{w},{key & 127},{key >> 7}'


# Two frames per step. Return to equal temperament before the next beat.
GESTURES = {
    'VIB': (89, (0, 12, 21, 10, -10, -21, -12, 0)),
    'GLIDE': (74, (-85, -58, -34, -16, -6, 0, 0, 0)),
}


def ending(note, attenuation, curve):
    # Interleave the existing END(z) accompaniment at frames 0, 5 and 11.
    events = {0: 'HARP(z)', 5: 'FADE(z)', 11: 'X(3),X(2)'}
    for i, cents in enumerate(curve):
        if i and cents == curve[i - 1]:
            continue
        pitch = WV(1, note, attenuation, 2, cents)
        t = 2 * i
        events[t] = pitch + ',' + events[t] if t in events else pitch
    times = sorted(events) + [16]
    return ','.join(f'{events[a]},D({b-a})' for a, b in zip(times, times[1:]))


if __name__ == '__main__':
    with Path(sys.argv[1]).open('w', encoding='ascii') as out:
        for name, (attenuation, curve) in GESTURES.items():
            for n in range(60, 85):
                print(f'#define {name}_{n}(z) {ending(n, attenuation, curve)}', file=out)
