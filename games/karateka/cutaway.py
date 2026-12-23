"""Enemy cutaways use the same palette, scale, foot line and HP as a live duel."""
from functools import lru_cache
import json
from pathlib import Path

import numpy as np

from disk import OUT
from sprite_art import clean_pose
from scenery import draw

@lru_cache(None)
def poses():
    meta=json.loads((OUT/'native-poses.json').read_text())['meta']
    raw=(OUT/'native-poses.bin').read_bytes()
    return {tuple(key):np.frombuffer(clean_pose(raw[j*19200:(j+1)*19200],key),'u1').reshape(120,160)
            for j,key in enumerate(meta) if key[0] in range(1,9) and key[1]>=34}

def cutaway(index,scene,start,end):
    # Cut 22 follows the runner away from the post. Gate cutaways use
    # the right stop, including its raised grille.
    stage=1 if index==22 else 16 if scene==2 else 18
    raw=(OUT/'web/pair/play-3.bin').read_bytes()[1055*19200:1056*19200] if stage==18 else bytes(19200)
    rows=[raw[y*160:y*160+160] for y in range(120)]
    if stage==18:
        for y in range(58,102):
            edge=bytes([56,56,63,63,63]) if y<90 else bytes(5)
            rows[y]=bytes([rows[y][0]])*110+edge+bytes([rows[y][0]])*34+rows[y][149:]
    rows=draw(rows,stage)
    if stage==1:
        for y in (50,53,54,55):
            line=bytearray(rows[y])
            for x in (16,80,144):
                line[x:x+5]=bytes([0,0,0,0,63])
            rows[y]=bytes(line)
    base=np.frombuffer(b''.join(rows),'u1').reshape(120,160)
    state=np.fromfile(OUT/f'play-{scene}/actors.bin','u1').reshape(-1,256)
    result=[]
    for flags in state[start-1:end]:
        a=base.copy()
        sprite=poses()[int(flags[62])+1,int(flags[112]),int(flags[113])]
        # Keep the whole running pose in the shot, including both heels.
        shift=(int(flags[114])-22)*4
        y,x=np.nonzero(sprite[58:96])
        shift=min(157-int(x.max()),max(2-int(x.min()),shift))
        a[58+y,x+shift]=sprite[58+y,x]
        a[96,75+shift:95+shift]=0
        a[112:]=0
        for j in range(int(flags[183])):
            x=157-5*j
            for y,n in enumerate((1,2,3,2,1)):
                a[114+y,x+1-n:x+1]=56
        result.append(a.tobytes())
    assert len(result)==end-start+1
    return b''.join(result)
