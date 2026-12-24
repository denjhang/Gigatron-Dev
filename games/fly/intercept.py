"""World-space interceptors, line of sight and cannon hits for Fly's terrain ROM."""
import math
import art
import scene
from world import *

HORIZONTAL = 72
VERTICAL, LEVEL = 112, 113
PLANES, FIRE = 114, 120


def data():
    # Flight vectors use full 8.8 precision. For the view matrix, pairs of
    # signed 1.7 trig and 7.1 relative coordinates yield an 8.8 product.
    for i in range(256):
        value = round(127*math.sin(i*math.pi/128))
        put(tail(SINE+i//32)+64+i%32,[value&255])
    for z in range(8,48):
        tier = sum(z<=t for t in (31,23,17,12))
        put(tail(HORIZONTAL+z-8),
            bytes(max(0,min(159,80+round(76*x/z))) for x in range(-48,48)))
        put(tail(VERTICAL)+2*(z-8), word(round(6144/z)))
        put(tail(LEVEL)+z-8, [PLANES+tier])
    for i in range(5):
        raw=scene.interceptor(i)
        pixels={(x,(y+1)//2):c for (x,y),c in raw.items()
                if not y%2 or (x,y-1) not in raw}
        span_pages(pixels,PLANES+i,2 if i==4 else 1)
    for i in range(7):
        fire={}
        for j in range(8):
            angle = j*math.pi/4 + i*.28
            x = round(math.sin(angle)*(2+i*1.65))
            y = round(math.cos(angle)*(1+i*.6))
            fire[x,y] = 31 if i<5 else 7
            fire[x+1,y] = 63 if i<3 else 3
        if i<5:
            for j in range(-2,3):fire[j,0] = 63 if i<3 else 11
        span_pages(fire,FIRE+i,1)
