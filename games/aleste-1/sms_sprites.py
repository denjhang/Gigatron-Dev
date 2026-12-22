"""Decode Mode 4 sprite pattern data and SAT captures from jsSMS."""
from pathlib import Path
import hashlib
from PIL import Image

ROOT=Path(__file__).resolve().parents[2]
BASE=ROOT/'build/aleste-sms'


def patterns(vram,palette):
    image=Image.new('RGBA',(128,128))
    for tile in range(256):
        for y in range(8):
            off=tile*32+4*y
            for x in range(8):
                index=sum(((vram[off+p]>>(7-x))&1)<<p for p in range(4))
                if not index:
                    continue
                start=(16+index)*3
                image.putpixel((tile%16*8+x,tile//16*8+y),(*palette[start:start+3],255))
    return image


if __name__=='__main__':
    for v in sorted(BASE.glob('frame*.vram')):
        f=v.stem
        vram=v.read_bytes()
        pal=v.with_suffix('.pal').read_bytes()
        display=Image.frombytes('RGBA',(256,192),v.with_suffix('.rgba').read_bytes())
        display.convert('RGB').save(v.with_suffix('.png'))
        tiles=patterns(vram,pal)
        tiles.save(BASE/(f+'-tiles.png'))
        ship=Image.new('RGBA',(16,16))
        for i in range(4):
            x=32+i*8
            ship.paste(tiles.crop((x,8,x+8,16)),(8*(i//2),8*(i%2)))
        ship.save(BASE/(f+'-player.png'))
        print(f,hashlib.sha256(vram[640:768]).hexdigest()[:12],hashlib.sha256(ship.tobytes()).hexdigest()[:12])
