"""Draw a circular RGB222 panorama and encode its rows for the GT1."""
from itertools import groupby
from math import isqrt
from pathlib import Path
from random import Random
import sys


def rgb(r, g, b):
    return r + 4 * g + 16 * b


ink, navy, dusk, violet = rgb(0, 0, 0), rgb(0, 0, 1), rgb(1, 0, 1), rgb(1, 1, 2)
rose, pink, coral, orange = rgb(2, 1, 2), rgb(3, 2, 2), rgb(3, 1, 1), rgb(3, 2, 1)
gold, cream, white = rgb(3, 3, 0), rgb(3, 3, 2), rgb(3, 3, 3)
blue, water, foam = rgb(0, 1, 2), rgb(1, 2, 3), rgb(2, 3, 3)


def panorama():
    rng = Random(214)
    rows = [bytearray(256) for _ in range(120)]

    def line(x, y, width, color):
        for i in range(width):
            rows[y][(x + i) & 255] = color

    def box(x, y, width, height, color):
        for j in range(y, y + height):
            line(x, j, width, color)

    def streaks(start, end, count, colors, size):
        for _ in range(count):
            line(rng.randrange(256), rng.randrange(start, end), rng.randint(1, size), rng.choice(colors))

    # Only let the horizon and upper sky drift independently across flat colours.
    for y, h, c in [(0, 10, navy), (10, 13, violet), (23, 10, rose),
                    (33, 11, coral), (44, 19, orange), (63, 20, pink)]:
        box(0, y, 256, h, c)
    for y, c in [(10, navy), (23, violet), (33, rose), (44, coral)]:
        streaks(y, y + 3, 22, [c], 11)
    streaks(2, 20, 51, [pink, water, white], 1)
    for x, y in [(19, 8), (105, 15), (177, 5), (220, 12)]:
        box(x, y - 1, 1, 3, pink)
        line(x - 1, y, 3, pink)
        line(x, y, 1, white)
    for x, y, w in [(4, 17, 24), (63, 12, 13), (139, 17, 32), (191, 15, 19),
                    (82, 29, 37), (206, 31, 26), (7, 37, 15), (161, 39, 21)]:
        for k in range(4):
            line(x + k * 2, y - k, w - k * 4, violet if y < 21 else rose)
        line(x - 6, y + 1, w + 12, coral if y < 21 else pink)
        line(x + w + 9, y + 1, 4, pink)

    for dy in range(-16, 17):
        radius = isqrt(264 - dy * dy)
        if dy not in (4, 8, 11, 13):
            line(48 - radius, 41 + dy, 2 * radius + 1, cream if dy < 0 else gold)
    # Across the bay, the second half of the wrap brings a crescent into view.
    for dy in range(-10, 11):
        for dx in range(-10, 11):
            if dx*dx + dy*dy <= 106 and (dx-4)**2 + (dy+3)**2 > 90:
                line(181 + dx, 36 + dy, 1, cream)
    for x, y in [(18, 32), (24, 29), (29, 34), (133, 38), (159, 33), (171, 29)]:
        line(x - 2, y, 2, dusk)
        line(x + 1, y, 2, dusk)
        line(x, y + 1, 1, dusk)

    def ridge(points, bottom, color, light):
        for (x0, y0), (x1, y1) in zip(points, points[1:]):
            for x in range(x0, x1):
                y = y0 + (y1 - y0) * (x - x0) // (x1 - x0) + rng.randrange(2)
                box(x, y, 1, bottom - y, color)
                if y1 < y0 and x % 5:
                    box(x, y, 1, min(bottom - y, rng.randint(1, 3)), light)

    ridge([(0, 48), (11, 43), (40, 57), (60, 53), (90, 36), (112, 47),
           (136, 42), (151, 50), (176, 37), (184, 42), (195, 34), (224, 51),
           (235, 46), (256, 48)], 59, rose, pink)
    ridge([(0, 49), (19, 56), (54, 58), (72, 54), (100, 46), (124, 56),
           (148, 51), (165, 57), (194, 46), (224, 55), (256, 49)], 59, violet, dusk)

    # One continuous island strip. The two headlands are 128 pixels apart.
    box(0, 59, 256, 23, violet)
    for x in range(256):
        y = 73 - rng.randrange(6)
        box(x, y, 1, 82 - y, navy)
    for x in range(0, 256, 8):
        y = rng.randint(67, 74)
        box(x, y, 7, 6, dusk)
        for j in range(3):
            line(x + j, y - j, 7 - 2 * j, navy)
        line(x + 1, y + 2, 2, orange)
        line(x + 5, y + 2, 1, cream)
    for x in (114, 242):
        for dx in range(-32, 33):
            y = 71 + abs(dx) // 4 + rng.randrange(2)
            box(x + dx, y, 1, 82 - y, navy)
            if dx % 4 == 0 and abs(dx) > 7:
                for k in range(7):
                    line(x + dx - k // 3, y - 6 + k, 1 + 2 * (k // 3), ink)
        for k in range(12):
            line(x - 12 + 2 * k, 77 + k % 4, 4, dusk)
        # Light cone, lantern, red cap and striped tapered tower.
        for k in range(16):
            box(x - 5 - 2 * k, 64 - k // 6, 2, 1 + 2 * (k // 6), pink if k > 6 else orange)
        for k in range(13):
            width = 2 + k // 5
            line(x - width - 1, 67 + k, 2 * width + 3, navy)
            line(x - width, 67 + k, 2 * width + 1, coral if k in (3, 4, 9, 10) else cream)
            line(x + 1, 67 + k, width, dusk if k in (3, 4, 9, 10) else rose)
        box(x - 3, 62, 7, 5, ink)
        box(x - 2, 63, 5, 3, gold)
        box(x - 2, 63, 3, 2, white)
        line(x - 4, 66, 9, navy)
        for k in range(4):
            line(x - k, 59 + k, 2 * k + 1, coral if k < 3 else navy)
        box(x - 1, 77, 2, 3, navy)
    streaks(80, 82, 32, [violet, rose], 6)

    # Lake reflections move with their source, with a small per-row refraction.
    for y in range(82, 106):
        line(0, y, 256, blue if y < 98 else navy)
        for x in range(0, 256, 3):
            line(x, y, rng.randrange(1, 5), rng.choice([blue, violet, blue, water if y < 97 else navy]))
        for _ in range(6):
            line(48 + rng.randint(-16, 12), y, rng.randint(2, 12), rng.choice([orange, pink, gold, cream]))
    for y in range(82, 105):
        line(181 + rng.randint(-8, 3), y, rng.randint(3, 11), rng.choice([water, foam, pink]))
    streaks(82, 106, 76, [navy, blue, water, foam], 10)
    # Foreground pier, hanging ropes, and warm harbour lights.
    box(0, 106, 256, 14, navy)
    streaks(106, 117, 58, [blue, violet], 9)
    box(0, 117, 256, 3, ink)
    for x in range(0, 256, 32):
        for k in range(32):
            line(x + k, 109 + k * (32 - k) // 40, 1, ink)
        box(x - 2, 108, 5, 10, ink)
        line(x - 2, 108, 5, rose)
        box(x - 2, 109, 1, 5, dusk)
        if x % 64 == 0:
            box(x - 3, 106, 7, 5, ink)
            box(x - 2, 107, 5, 3, orange)
            line(x - 1, 108, 3, cream)
        line(x + 6, 117, 19, dusk)
    return rows


def encode(rows):
    # A packet stays on one page: 1..127 literal bytes, or 0x80 | run length.
    data = bytearray()
    for row in rows:
        literals = bytearray()
        for color, group in groupby(row):
            count = len(list(group))
            if count < 4:
                literals.extend([color] * count)
                if len(literals) < 125:
                    continue
                count = 0
            if literals:
                data.append(len(literals))
                data.extend(literals)
                literals.clear()
            while count:
                n = min(127, count)
                data.extend((128 | n, color))
                count -= n
        if literals:
            data.append(len(literals))
            data.extend(literals)
    return data


if __name__ == '__main__':
    data = encode(panorama())
    with Path(sys.argv[1]).open('w', encoding='ascii') as f:
        f.write('static const byte image[] = {\n')
        for i in range(0, len(data), 32):
            f.write(','.join(map(str, data[i:i + 32])) + ',\n')
        f.write('};\n')
