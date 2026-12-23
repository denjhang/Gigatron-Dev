"""The five poses of the reunion, in the live chamber's coordinate system."""
from pathlib import Path

# Traced from play-5 HGR pages 1097, 1102, 1107, 1110 and 1111. Anchor
# Mariko at her walking-room position. Both pairs of feet meet row 95.
# The two heads draw closer first, then the rear leg lifts in two stages.
# '#' clothing, 'o' skin, 's' dark shoe, '-' floor shadow, '.' background.
HEADS = (
    (
        '..#####',
        '..####',
        '..##o..#####',
        '..#ooo.######',
        '..#ooooo#####',
        '.oooo.ooo####',
        'oooooo.ooo####',
        '.###ooooooo###',
        '.#####oooooo##',
        '.############',
        '.###########',
        '..##########',
        '..##########',
        '....#####ooo',
        '.........ooo',
        '..###....###',
    ),
    (
        '..#####',
        '..####.#####',
        '..##oo.######',
        '..#ooo.######',
        '..#oooooo####',
        '.oooo...oo####',
        'ooooooo.oo####',
        '.###ooooooo###',
        '.#####.######',
        '.############',
        '.###########',
        '..##########',
        '..##########',
        '....#####ooo',
        '.........###',
        '..###....####',
    ),
    (
        '....#####',
        '...#########',
        '...##oo######',
        '...##oo######',
        '...##oooo####',
        '..ooooo.oo####',
        '..ooooo.oo####',
        '..###ooooooo##',
        '..####ooo####',
        '..###########',
        '..##########',
        '...#########',
        '...#########',
        '....#####ooo',
        '.........###',
        '..###....####',
    ),
)
# Rows 78..84. Keep the belt and trouser gap legible on a Mode 2 screen.
WAIST = (
    ('..#####.#####', '..###########', '..###########', '..##########',
     '..##########', '..###########', '..#####.#####'),
    ('..###########', '..###########', '..##########', '..##########',
     '..##########', '..#####.#####', '..#####.#####'),
)
LEGS = (
    (
        '..#####.#####',
        '..#####.#####',
        '..####..######',
        '.#####..######',
        '.#####..#######',
        '#####....######',
        '#####....######',
        '#####...#######',
        '#####....######',
        'ssss.....ooo###',
        'sssss...ooooo',
        '---------------',
    ),
    (
        '..#####.#####',
        '..#####.######',
        '..####..######',
        '.#####..#######',
        '.#####...######',
        '#####....######',
        '#####....######',
        '#####....######',
        '#####....######',
        'ssss.....oooo',
        'sssss...oooo',
        '--------------',
    ),
    (
        '..#####.######',
        '..#####.########',
        '..#####.#######ooo',
        '.#####..#######ooo',
        '.#####...######oooo',
        '#####....####....oooo',
        '#####....####......oo',
        '#####....####......oo',
        '#####....####......oo',
        'ssss.....oooo',
        'sssss...oooo',
        '-------------',
    ),
    (
        '..#####.#######',
        '..#####.#######oooooo',
        '..#####.#######ooooooo',
        '.#####..#######.....oooo',
        '.#####...####',
        '#####....####',
        '#####....####',
        '#####....####',
        '#####....####',
        'ssss.....oooo',
        'sssss...oooo',
        '-------------',
    ),
)
# One entry per original page. Durations and the two music cues come from
# the game clock, so the sheets themselves contain no duplicated timebase.
ORDER = (0,)*5 + (1,)*5 + (2,)*3 + (3,) + (4,)*3 + (3, 2, 1, 0)
INK = {'#': 63, 'o': 7, 's': 21, '-': 0}


def faces() -> list[bytes]:
    """Return 21 row-major 80x44 patches at (64, 58), without the demo HUD."""
    from scenery import draw
    source = Path(__file__).resolve().parents[2] / 'build/karateka/chamber.bin'
    chamber = source.read_bytes()
    if len(chamber) != 160 * 120:
        raise ValueError('Expected a 160x120 chamber')
    rows = draw([chamber[i:i+160] for i in range(0, len(chamber), 160)], 14)
    background = b''.join(row[64:144] for row in rows[58:102])
    poses = []
    for head, waist, legs in ((0, 0, 0), (1, 1, 1), (2, 1, 1), (2, 1, 2), (2, 1, 3)):
        frame = bytearray(background)
        for y, row in enumerate(HEADS[head] + WAIST[waist] + LEGS[legs], 62):
            for x, c in enumerate(row, 106):
                if c != '.':
                    frame[(y-58)*80+x-64] = INK[c]
        poses.append(bytes(frame))
    return [poses[i] for i in ORDER]
