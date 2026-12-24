"""Build the wraparound elevation and shaded colour planes for Fly's terrain renderer."""

import math
import random

SIZE = 128
SLOPE = 1.16

# Fly's blue shallows, pale sand, forest, stone and snow on the BBGGRR DAC.
SEA, LAGOON, REEF, SURF, SAND = 36, 56, 57, 61, 47
SHADOW, CANOPY, FOREST, GRASS, LIGHT = 20, 4, 24, 9, 25
BASALT, STONE, SNOW_SHADE, SNOW = 21, 42, 58, 63
WATER = (SEA, LAGOON, REEF, SURF)

# Ridge control points: x, y, elevation, base radius before applying SLOPE.
# The first two ridges flank the northern pass seen from (64,118).
RIDGES = (
    ((40, 89, 6, 9), (50, 77, 32, 14), (45, 70, 18, 15), (48, 57, 14, 13)),
    ((88, 92, 8, 10), (83, 79, 10, 12), (78, 68, 28, 15), (84, 63, 22, 13), (89, 56, 15, 14)),
    ((51, 66, 13, 10), (58, 58, 22, 11), (65, 52, 4, 8)),
    ((71, 83, 9, 9), (80, 85, 11, 9)),
    ((63, 89, 3, 4), (53, 91, 6, 7)),
    ((26, 77, 7, 8), (38, 73, 15, 14)),
    ((85, 65, 18, 11), (92, 73, 21, 10)),
    ((94, 68, 8, 10), (105, 80, 6, 9)),
    # Far side of the strait, with a spire and a chain of outlying islets.
    ((48, 23, 9, 10), (61, 30, 15, 12), (70, 31, 28, 15), (78, 21, 14, 10)),
    ((84, 14, 5, 7), (89, 11, 8, 8)),
    ((102, 36, 3, 6), (106, 34, 6, 6)),
    # Cross the map seams with continuous land as well as open sea.
    ((4, 59, 8, 10), (11, 45, 21, 14), (4, 33, 25, 16), (-9, 28, 9, 11)),
    ((10, 23, 16, 16), (20, 16, 12, 13), (29, 14, 15, 12), (35, 3, 7, 10)),
    ((12, 102, 14, 13), (24, 108, 22, 15), (34, 116, 13, 11)),
    ((116, 84, 8, 10), (123, 94, 12, 11)),
    ((79, 124, 6, 7), (94, 114, 15, 12), (106, 116, 18, 14), (110, 126, 9, 11)),
    ((120, 56, 3, 5), (121, 54, 4, 6)),
    ((51, 115, 3, 6), (55, 114, 4, 5)),
)


def _noise(rng, step):
    """Smooth periodic value noise, with an integral number of cells per tile."""
    n = SIZE // step
    field = [[rng.uniform(-1, 1) for _ in range(n)] for _ in range(n)]

    def sample(x, y):
        i, s = divmod(x, step)
        j, t = divmod(y, step)
        s, t = s / step, t / step
        s, t = s*s*(3-2*s), t*t*(3-2*t)
        a, b = field[j], field[(j+1) % n]
        k = (i+1) % n
        return (a[i] + s*(a[k]-a[i]))*(1-t) + (b[i] + s*(b[k]-b[i]))*t
    return sample


def _relief(rng):
    bend_x, bend_y = _noise(rng, 8), _noise(rng, 8)
    coast, crags, detail = (_noise(rng, step) for step in (8, 4, 2))
    segments = []
    for ridge in RIDGES:
        for (x, y, h, r), (xx, yy, hh, rr) in zip(ridge, ridge[1:]):
            dx, dy = xx-x, yy-y
            # Depth 10 is below the darkest water even after adding noise.
            radius = max(r, rr)*(1 + 10/min(h, hh))/SLOPE
            extent = radius + max(abs(dx), abs(dy))
            segments.append((x, y, h, r, dx, dy, hh-h, rr-r, 1/(dx*dx+dy*dy), extent))

    field = []
    for y in range(SIZE):
        for x in range(SIZE):
            # Warp the horizontal domain before taking the nearest point on
            # each ridge. Keep submerged slopes for shallow-water shading.
            u, v = x + 3*bend_x(x, y), y + 3*bend_y(x, y)
            z = -10
            for cx, cy, h, r, dx, dy, dh, dr, inv, extent in segments:
                a = (u - cx + 64) % SIZE - 64
                b = (v - cy + 64) % SIZE - 64
                if abs(a) > extent or abs(b) > extent:
                    continue
                t = min(1, max(0, (a*dx + b*dy)*inv))
                dist = math.hypot(a - t*dx, b - t*dy)
                z = max(z, (h + t*dh)*(1 - SLOPE*dist/(r + t*dr)))
            rough = 2.1*coast(x, y) + crags(x, y) + .45*detail(x, y)
            field.append(z + rough - .4)
    return field


def _cell(x, y):
    return (y % SIZE)*SIZE + x % SIZE


def _smooth(field):
    """Filter the unquantized ridges once along each axis, including the seams."""
    for dx, dy in ((1, 0), (0, 1)):
        field = [(field[_cell(x-dx, y-dy)] + 2*field[_cell(x, y)] +
                  field[_cell(x+dx, y+dy)]) / 4
                 for y in range(SIZE) for x in range(SIZE)]
    return field


def _join_patches(colors):
    # A single unconnected texel can become a tall rectangle when skimming
    # a slope. Preserve thin, connected beaches and the land/water boundary.
    out = bytearray(colors)
    for i, color in enumerate(colors):
        y, x = divmod(i, SIZE)
        around = [colors[_cell(x+u, y+v)]
                  for v in (-1, 0, 1) for u in (-1, 0, 1) if u or v]
        if color not in around:
            same_side = [c for c in around if (c in WATER) == (color in WATER)]
            if same_side:
                out[i] = max(same_side, key=same_side.count)
    return bytes(out)


def world():
    """Return (height 0..31, colour 0..63) as bytes at (y & 127)*128 + (x & 127)."""
    rng = random.Random(1875)
    field = _smooth(_relief(rng))
    # The lowest 60% is water. Rounding the flat tips of the beaches to
    # zero then leaves about one third of the map raised above sea level.
    sea = sorted(field)[round(.60*len(field))]
    scale = 31/(max(field)-sea)
    forest, woods, leaves = (_noise(rng, step) for step in (8, 4, 2))
    heights, colors = bytearray(), bytearray()

    def z(x, y):
        return field[_cell(x, y)] - sea

    for y in range(SIZE):
        for x in range(SIZE):
            # Ease the foothills down to the beaches while retaining high
            # peaks. A wide normal keeps each lit face coherent as we turn.
            h = z(x, y)*scale
            if h > 0:
                h *= .53 + .47*(h/31)
            trees = forest(x, y) + .38*woods(x, y)
            sun = (z(x+2, y-1) - z(x-2, y+1))*.25
            crown = 0
            if h < -2.6:
                color = SEA
            elif h < -1.25:
                color = LAGOON
            elif h < -.38:
                color = REEF
            elif h < 0:
                color = SURF
            elif h < .58:
                color = SAND
            elif h < 12.8 + trees*1.7:
                # Group trees into stands and raise their crowns in the
                # height map so the nearer ones occlude the far slope.
                if trees > .15 and h < 11:
                    crown = min(h*.65, (trees-.15)*10, 1.8+leaves(x, y)*1.45)
                    color = CANOPY if trees < .33 or sun < -.3 else FOREST
                else:
                    color = SHADOW if sun < -1.2 else GRASS if sun < .3 else LIGHT
            elif h < 18 + trees:
                color = BASALT if sun < -.24 else STONE
            else:
                color = SNOW_SHADE if sun < -.4 else SNOW
            heights.append(min(31, max(0, round(.70*h+crown))))
            colors.append(color)
    return bytes(heights), _join_patches(colors)
