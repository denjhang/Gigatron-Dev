"""Cliff entrance at combat scale, in the same coordinates as the live duel."""
import json
from pathlib import Path
import numpy as np
from sprite_art import clean_pose

# Pages 2..7 of the Apple cliff, reframed with the balanced viewport at
# player column 11. The hands, cuffs and contact points on the lip were
# redrawn where the original floor dither ran through the figure.
# Each pose specifies x, y and the two ends of the contact shadow.
INK={'#':63,'r':7,'+':21}
POSES=(
    (42,79,55,59,"""
........#####
.......#####
.......####
.......##rrr
.......##rrr
......###rrr
.....######
....#######
....########
..##########
..###########
..###########
..#######.####
....####...####
.######.....####
.######......rr
########
########
#######
####
"""),
    (45,78,53,62,"""
..............####
.............#####
.............###r
.............#rrr
..........####rrrr
........########rr
......##########
.....###########
..##..#########
.####..########
.##############
#########..####
.#########.####
....######.####
.....#####.####
.....####..####
.....###...++
....####..++++
....####
....###
"""),
    (48,78,53,63,"""
.............#####
.............###rr
........######rr
.......########rrr
..####..########rr
.######.#########
#######.####..####
############...####
##############..###
##############..####
.####....#####...####
.######..####....###
.######..####....rrr
..#####.#####
..#####.####
..####..####
..####...++
..####...++++
.####
.###
"""),
    (49,76,55,65,"""
............########
.........############
......###########rrr
.......########rrrr
....##..#######rrr
..#####.######
.#######.#####
#############
.###########
#############
.#############
..#####.######
...#####..####
....##########
.....#########
.....#########
....##########
...#####.####
..#####..++
.#####..++++
...###
"""),
    (49,71,51,67,"""
.............######
............######rr
...........#######rr
......###########rr
.....############r
......##########
.......#########
..#############
.#############
##############
#########.####
..########r###
..########rr##
....##########
......########
.......#######
........######
.......######
.....########
....#########
......######
......#######
........####
........++
........++++
"""),
    (53,62,48,68,"""
.......#####
......#####
......###rr
......##rrr
......##rrr
.....###rrr
....######
...#######
..########
.########
.########
.########
.#######r
..##rrrrr
#####.rr
#####
######
######
.#####
.#####
.######
..#####
..#####
...#####
...#####
...#####
...#####
...#####
...#####
..######
...#####
..####
...++
...++++
"""),
)

def climb(background,count):
    assert count==8
    base=np.frombuffer(b''.join(background),dtype='u1').reshape(120,160).copy()
    # Match game.c health(14,0) and the mirrored lower two video rows.
    for pip in range(14):
        x=2+5*pip
        for y,width in enumerate((1,2,3,2,1),114):
            base[y,x:x+width]=7
    frames=np.repeat(base[None,:,:],count,axis=0)
    for frame,(x,y,left,right,pose) in zip(frames[1:7],POSES):
        frame[96,left:right]=0
        for v,line in enumerate(pose.strip().splitlines(),y):
            for u,c in enumerate(line,x):
                if c!='.':frame[v,u]=INK[c]
    # The eighth pose is the same cleaned atlas cell as the first input
    # frame. Its camera shift is -13 when the guard is off screen.
    assets=Path(__file__).resolve().parents[2]/'build/karateka'
    key=[0,7,7]
    slot=json.loads((assets/'native-poses.json').read_bytes())['meta'].index(key)
    with (assets/'native-poses.bin').open('rb') as atlas:
        atlas.seek(19200*slot)
        standing=np.frombuffer(clean_pose(atlas.read(19200),key),'u1').reshape(120,160)
    frames[-1,96,48:68]=0
    y,x=standing.nonzero()
    frames[-1,y,x-13]=standing[y,x]
    # Only this rectangle is copied over the stationary background.
    changed=frames!=base
    changed[:,58:102,20:84]=False
    assert not changed.any()
    return frames.tobytes()
