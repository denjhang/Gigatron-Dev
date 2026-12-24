"""Build seven chase sprites from the 34 x 46 x 13 fighter-fly voxel stack."""
import math
from collections import Counter

# Local axes are wing, fuselage, height. The origin and nozzle centres
# follow the model data. Project into 160 columns with double-height rows.
WIDTH, LENGTH, LAYERS = 34, 46, 13
PIVOT, HEIGHT = 25.3, 5
CAMERA = 2.6 * LENGTH
SCALE = .91
PITCH = math.tan(math.radians(18))
# A little vertical exaggeration keeps the twin fins above the wings
# after two display lines collapse into one logical sprite row.
LIFT = 1.18
BANKS = (0, 16, 32, 48)


def _shade(samples):
    # Group the palette by material before quantising to Gigatron BBGGRR.
    # Retain the canopy and orange fin tips even on narrow edge pixels.
    families = Counter(px // 16 for px in samples)
    if families[2] >= 2:
        return 61 if max(px for px in samples if px // 16 == 2) >= 36 else 56
    if families[1] >= 4:
        return 7
    if families[3] >= 3:
        return 0
    tone = sum(px % 16 for px in samples) / len(samples)
    return 63 if tone > 4.7 else 42 if tone > 2.8 else 21


def _pose(vox, bank):
    a = math.radians(bank)
    c, s = math.cos(a), math.sin(a)
    sections = [(k*WIDTH, PIVOT-k, (1+(PIVOT-k)/CAMERA)/SCALE)
                for k in reversed(range(LENGTH))]
    body = {}
    # Unproject a 3 x 4 grid per pixel. Each subray walks from the
    # nearest slice towards the nose, stopping at its first solid voxel.
    for y in range(-10, 13):
        for x in range(-19, 19):
            samples = []
            for dx in (1/6, .5, 5/6):
                for dy in (-.75, -.25, .25, .75):
                    for k, z, inv in sections:
                        u = (x+dx)*inv
                        v = (-(2*y+dy)*inv - PITCH*z)/LIFT
                        i = math.floor(u*c - v*s + WIDTH/2)
                        j = math.floor(u*s + v*c + HEIGHT + .5)
                        if 0 <= i < WIDTH and 0 <= j < LAYERS:
                            shade = vox[j*WIDTH*LENGTH+k+i]
                            if shade:
                                samples.append(shade)
                                break
            if len(samples) >= 4:
                body[x,y] = _shade(samples)
    pixels = {(x+i,y+j): 0 for x,y in body for i,j in ((-1,0),(1,0),(0,-1),(0,1))}
    pixels.update(body)

    # The moving two-pixel exhaust starts at the centre of each nozzle.
    offsets = []
    for side in (-1, 1):
        x, h, z = side*1.96, 4.10-HEIGHT, PIVOT-43.6
        scale = SCALE/(1+z/CAMERA)
        dx = round((x*c+h*s)*scale)-1
        dy = round(((x*s-h*c)*LIFT-z*PITCH)*scale/2)
        for xx, yy in ((-1,0), (2,0), (0,-1), (1,-1)):
            pixels[dx+xx,dy+yy] = 7
        pixels[dx,dy] = pixels[dx+1,dy] = 31
        offsets.append((dx,dy))
    return pixels, offsets


def poses(vox):
    """Return left bank through right bank, each with two plume origins."""
    right = [_pose(vox, angle) for angle in BANKS]
    # x is the left edge of either one body pixel or two exhaust pixels.
    left = [({(-1-x,y): color for (x,y),color in pixels.items()},
             [(-2-x,y) for x,y in reversed(offsets)])
            for pixels, offsets in right[:0:-1]]
    return left + right
