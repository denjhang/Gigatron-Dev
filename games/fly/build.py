"""Assemble Fly and its RunJS memory map."""
from pathlib import Path
from hashlib import sha256
import sys
import argparse
import json
import math

sys.path.insert(0, str(Path(__file__).resolve().parent))
from art import islands, hud, model, project, spans
from engine import *
import v7
import chase, scene

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT/'build'


def pack_runs(ptr,data,solid=False):
    # DEEKV fetches both bytes in one 256-byte page. COPY may cross a
    # boundary, but a span's destination word must never start at xxFF.
    offsets=[]
    i=0
    while i<len(data):
        offsets.append(i)
        i+=3+(0 if solid else data[i+2])
    assert i==len(data)
    while any((ptr+i)&255==255 for i in offsets):
        ptr+=1
    put(ptr,data)
    return ptr


def assets(path):
    vox = model(path)
    for y,row in enumerate(islands()):
        put(0x800+256*y,row)
    for y,row in enumerate(hud()):
        put(0x8800+256*y,row)
    for clear in [False,True]:
        put(0xf600+256*clear,b''.join(row[22:42] for row in hud(clear)[1:6]))
    put(0x88a0,bytes([16])*48)
    put(0x89a0,bytes([61,61,61,16])*5+bytes([37,37,37,16])*5)
    put(0x89c8,bytes([31,31,31,16])*5+bytes([37,37,37,16])*5)
    put(0xf500,bytes(160))
    put(0x100,bytes(b for y in range(120) for b in (136+y if y<8 else 245,0)))
    put(ROWS,bytes(b for y in range(256) for b in (8+y%128,0)))
    put(MAPS,bytes(b for y in range(COUNT*2) for b in (STRIP+y,0)))
    ptr = 0xd840
    for k in range(16):
        a = math.pi*k/8
        dx,dy = math.sin(a),-math.cos(a)
        put(DX+2*k,word(round(256*dx)))
        put(DY+2*k,word(round(256*dy)))
        pixels = project(vox,k)
        assert all(-15<=y<=COUNT-16-5 for x,y in pixels)
        packed = spans(pixels)
        ptr=pack_runs(ptr,packed)
        put(BODY+2*k,word(ptr)); ptr+=len(packed)
        shadow = bytearray()
        i=0
        while i<len(packed):
            shadow.extend(packed[i:i+3])
            assert packed[i+2]<=48
            i+=3+packed[i+2]
        ptr=pack_runs(ptr,shadow,True)
        put(SHADOW+2*k,word(ptr)); ptr+=len(shadow)
        # Animated exhaust occupies unused columns in off-screen strips.
        for idx,(table,tail) in enumerate([(PLUME,[63,31,11,7]),(SHORT,[31,7,3]),(LONG,[63,63,31,11])]):
            flame = {}
            for sign in (-1,1):
                for t,c in enumerate(tail,12):
                    flame[round(-dx*t-dy*sign),round(-dy*t+dx*sign)] = c
            assert all(-15<=y<=18 for x,y in flame)
            p = spans(flame)
            addr = (STRIP+16*idx+k)*256+160
            assert len(p)<=96
            put(table+2*k,word(addr)); put(addr,p)
    print('Sprite end',hex(ptr))


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('--project',type=Path,default=ROOT)
    mode=parser.add_mutually_exclusive_group()
    mode.add_argument('--chase',action='store_true')
    mode.add_argument('--world',action='store_true')
    mode.add_argument('--stock',action='store_true')
    args=parser.parse_args()
    project=args.project.resolve()
    OUT.mkdir(exist_ok=True)
    if args.world or args.stock:
        import world
        publish('fly-world' if args.world else 'fly-stock',
                *world.assemble(model(project/'games/fighter-fly-master.zip'),args.world))
        return
    if args.chase:
        scene.generate(model(project/'games/fighter-fly-master.zip'),pack_runs)
        chase.assemble()
        data=gt1(0x200)
        fragments=[]
        routines=['start','loop','control','project','weapons','sprite','restore','lights','save','map','hud','sight','tracer','explosion',
                  'hudSync','erasePosts','posts','mast','parallax','exhaust']
        for name in routines:
            start=v7.names[name]
            end=start
            while v7.used[end] and (end==start or end not in [v7.names[k] for k in routines]):
                end+=1
            fragments.append(dict(module='fly3d',name=name,start=start,end=end,kind='CODE'))
        for start,end,name,kind in [(0x100,0x1f0,'display','DATA'),(0xf000,0xf0f0,'next rows','BSS'),
                                    (0xf100,0xf200,'camera','DATA'),(0xf200,0xfc00,'jet','DATA'),
                                    (0xfc00,0xfd00,'scale','DATA'),(0xfd00,v7.used.rindex(1)+1,'enemy','DATA')]:
            fragments.append(dict(module='fly3d',name=name,start=start,end=end,kind=kind))
        for y in range(8,240):
            buf=88<=y<200
            name=('chase buffer' if buf else 'ocean' if y>=200 else 'backdrop') if y<232 else 'HUD'
            fragments.append(dict(module='fly3d',name=name,start=y*256,end=y*256+(192 if y<232 else 160),
                                  kind='BSS' if buf else 'DATA'))
        meta={k:v for k,v in vars(chase).items() if k.isupper() and type(v)==int}
        publish('fly-3d',data,meta,fragments)
        return
    assets(project/'games/fighter-fly-master.zip')
    build_code()
    data = gt1(0x200)
    fragments=[]
    routines=['start','loop','prepare','move','background','sprites','gates','panel']
    for name in routines:
        start=v7.names[name]
        end=start
        while v7.used[end] and (end==start or end not in [v7.names[k] for k in routines]):
            end+=1
        fragments.append(dict(module='fly',name=name,start=start,end=end,kind='CODE'))
    for name,start,end,kind in [
        ('videoTable',0x100,0x1f0,'DATA'),('islands',0x800,0x8800,'DATA'),
        ('nextRows',NEXT,NEXT+224,'BSS'),('rows',ROWS,LUT,'DATA'),
        ('flightTables',LUT,MAPS+COUNT*4,'DATA')]:
        fragments.append(dict(module='fly',name=name,start=start,end=end,kind=kind))
    for y in range(STRIP,STRIP+2*COUNT):
        fragments.append(dict(module='fly',name='strip'+str((y-STRIP)//COUNT),
                              start=y*256,end=y*256+160,kind='BSS'))
    meta = {k:v for k,v in globals().items() if k.isupper() and type(v)==int}
    publish('fly',data,meta,fragments)


def publish(stem,data,meta,fragments):
    meta.update(symbols=v7.names,sha256=sha256(data).hexdigest(),fragments=fragments)
    # Publish the GT1 last, so the watch poller never sees a partial build.
    for name,payload in [(stem+'.gt1.map.json',json.dumps(meta,indent=2).encode()),(stem+'.gt1',data)]:
        tmp=OUT/(name+'.tmp')
        tmp.write_bytes(payload)
        tmp.replace(OUT/name)
    print(stem+'.gt1',len(data),meta['sha256'])


if __name__=='__main__':
    main()
