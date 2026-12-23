"""Build the local dual-fighter and sound test with the project's standard GLCC."""
import hashlib
import json
from pathlib import Path
import runpy
import shutil
import subprocess
import sys
import tempfile

sys.path.insert(0,str(Path(__file__).resolve().parent))
from disk import OUT,HERE
from gt_audio import music

ROOT = HERE.parents[1]
NAME = 'karateka-25'
VOLUMES = [('',0,7),('-b',7,13),('-c',13,15),('-end',15,16),('-voice',16,37),('-timing',37,40)]


def build():
    tools = runpy.run_path(str(ROOT/'scripts/build.py'))
    cc = tools['GLCC']/'lib/gigatron-lcc/glcc'
    subprocess.run(['node',HERE/'gt_art.mjs'],check=True)
    art = (OUT/'gt-art.bin').read_bytes()
    assert len(art)==19200+18*48*34
    rows = {8+y:bytearray(art[y*160:(y+1)*160]+bytes(96)) for y in range(120)}
    for y in range(34):
        rows[0x90+y] = rows[70+y].copy()
    # Six slots behind the visible field, two behind the alternate buffer
    # and ten above both. A 3-dot border erases motion up to 2 dots per flip.
    slots = [(y,x) for y in (8,42,76,144) for x in (160,208)]
    slots += [(y,x) for y in (178,212) for x in range(0,240,48)]
    for i,(y,x) in enumerate(slots):
        for j in range(34):
            offset = 19200+(i*34+j)*48
            rows.setdefault(y+j,bytearray(256))[x:x+48]=art[offset:offset+48]
    for i,y in enumerate((70,144)):
        rows[0xf6+i]=bytearray(b''.join(bytes([y+j,0]) for j in range(34)))
    digits = (0o75557,0o26227,0o71747,0o71717,0o55711,0o74717,0o74757,0o71111,0o75757,0o75717)
    for n,bits in enumerate(digits):
        for y in range(5):
            for x in range(3):
                rows[119+y][160+4*n+x]=63 if bits & (1<<(14-y*3-x)) else 0
    overlay = (ROOT/'games/block-shooter/game.ovl').read_text()
    overlay += '\nsegments[-1:] = [(0xdc0,0x8240,None,None,0),(0x6800,0x9000,None,None,7),(0x7fc,0xf800,None,None,0)]\n'
    subprocess.run(['node',HERE/'voices.mjs'],check=True)
    meta,streams=music()
    volumes=[]
    for suffix,first,end in VOLUMES:
        name=NAME+suffix
        payload=bytearray()
        starts=[]
        blocks=[]
        for i in range(first,end):
            starts.append(0x8000+len(payload))
            if first==16:
                t=meta['tracks'][i]
                payload+=(OUT/t['name']/'gt.pcm').read_bytes().ljust(32*t['blocks'],bytes([32]))
            else:
                payload+=streams[i]
            blocks.append(meta['tracks'][i]['blocks'])
        # A separation between audition items is outside their measured lengths.
        gap=0x8000+len(payload)
        payload+=bytes([32])*2048 if first==16 else bytes([66])*64
        assert len(payload)<=32768,(name,len(payload))
        header=f'#define FIRST {first}\n#define LAST {end-1}\n#define GAP {gap}u\n'
        header+='static const unsigned starts[]={'+','.join(map(str,starts))+'};\n'
        header+='static const unsigned blocks[]={'+','.join(map(str,blocks))+'};\n'
        volumes.append(dict(name=name,first=first,end=end,size=len(payload)))
        if len(sys.argv)==1 or name in sys.argv:
            compile_volume(tools,cc,name,rows,slots,overlay,header,payload)
    meta['volumes']=volumes
    (OUT/'gt-audio.json').write_text(json.dumps(meta,indent=2))


def compile_volume(tools,cc,game,rows,slots,overlay,header,payload):
    with tempfile.TemporaryDirectory(dir=OUT) as tmp:
        work=Path(tmp)
        (work/'lab.ovl').write_text(overlay)
        (work/'lab.h').write_text(header+'\nstatic const unsigned tile[]={'+
                                 ','.join(str(256*y+x) for y,x in slots)+'};\n')
        for name in ('lab.c','transfer.s','stream.s'):
            shutil.copyfile(HERE/name,work/name)
        if game.endswith('-voice'):
            path=work/'stream.s'
            asm=path.read_text()
            asm=asm[:asm.index("        label('.token')")]+'''        MOVQB(4,R10)
        label('.literal')
        for _ in range(8):
            PEEKV(R8);POKE(R9);INCV(R8);ADDSV(4,R9)
        DBNE(R10,'.literal')
        LDWI(0x7c);SYS(40)
        LDW(R8);RET()
''' + asm[asm.index('    module('):]
            path.write_text(asm)
        compile=tools['compile_gt1']
        compile.__globals__['BUILD']=work
        compile(cc,work,game,'lab.ovl',['lab.c','transfer.s','stream.s'])
        gt=work/(game+'.gt1')
        data=gt.read_bytes()
        pos=0
        while data[pos]:
            addr=int.from_bytes(data[pos:pos+2],'big')
            size=data[pos+2] or 256
            assert all((addr+i)>>8 not in rows for i in range(size))
            pos+=3+size
        assert pos==len(data)-3
        pages=b''.join(bytes((y,0,len(row)%256))+row for y,row in sorted(rows.items()))
        data=data[:pos]+pages+data[pos:]+b'GTB3'+payload.ljust(32768,b'\0')
        gt.write_bytes(data)
        side=work/(gt.name+'.map.json')
        metadata=json.loads(side.read_text())
        metadata['sha256']=hashlib.sha256(data).hexdigest()
        side.write_text(json.dumps(metadata,indent=2))
        side.replace(OUT.parent/side.name)
        gt.replace(OUT.parent/gt.name)
        print(game,len(data),'bytes',metadata['sha256'])


if __name__=='__main__':
    build()
