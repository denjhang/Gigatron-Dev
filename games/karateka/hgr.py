"""Apple II HGR color reference and 6-bit GT palette. No monochrome intermediate."""
from functools import lru_cache
from PIL import Image

# RGB reference swatches. Composite color varies between receivers.
RGB = [(5,6,14),(185,58,239),(42,209,67),(38,134,255),(255,133,30),(254,252,242)]
GT = [0x00,0x32,0x0d,0x38,0x07,0x3f]


def offset(y):
    return (y&7)*1024 + (y>>3&7)*128 + (y>>6)*40


@lru_cache(maxsize=4096)
def row(data):
    # Read 40 bytes as a continuous stream. Color phase follows the screen
    # position, so crossing a 7-dot boundary reverses even/odd within the byte.
    bits = [0]+[(b>>k)&1 for b in data for k in range(7)]+[0]
    colors = bytearray(280)
    for x in range(280):
        if bits[x+1]:
            colors[x] = 5 if bits[x] or bits[x+2] else 1+(x&1)+((data[x//7]>>6)&2)
    # Fill the gap within an alternating-color run. Give isolated lit dots
    # a two-sample chroma footprint, without widening touching white dots.
    for x in range(280):
        if not bits[x+1]:
            if bits[x] and colors[x-1]!=5:
                colors[x]=colors[x-1]
            elif bits[x+2] and colors[x+1]!=5 and not x&1:
                colors[x]=colors[x+1]
    return bytes(colors)


def screen(buf,gt=False):
    if len(buf)!=8192:
        raise ValueError('Expected exactly one HGR page')
    pixels=b''.join(row(buf[offset(y):offset(y)+40]) for y in range(192))
    img=Image.frombytes('P',(280,192),pixels)
    colors=[[(c>>s&3)*85 for s in (0,2,4)] for c in GT] if gt else RGB
    img.putpalette(bytes(k for rgb in colors for k in rgb))
    return img.convert('RGB')
