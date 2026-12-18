"""Compare bank routines of the supplied US cartridge to the running GT1.
The game consumes no traces. Tests pass observations in memory via stdout.
"""
import json
import math
from pathlib import Path
import runpy
import subprocess
import sys

root=Path(__file__).resolve().parents[1]
project=Path(sys.argv[1]).resolve() if len(sys.argv)>1 else root
src=root/'games/contra'
rom,_=runpy.run_path(str(src/'extract.py'))['cartridge'](project)
Reference=runpy.run_path(str(src/'reference.py'))['Reference']


def replay(*args):
    return subprocess.check_output(['node',str(root/'tests/contra-opening.mjs'),
                                    str(project/'build'),*args],text=True)


def songs():
    trace=json.loads(replay('--score-test'))
    for i,code in enumerate([0x26,0x2a,0x46,0x4e],1):
        cpu=Reference(rom,1)
        m=cpu.m
        # Keep bank 1 selected when the driver starts a percussion effect.
        m[0xc16b:0xc16e]=bytes.fromhex('4c9b87')
        cpu.run(0x8712)
        cpu.run(0x879b,code)
        rows=trace[str(i)]
        checks=0
        for t,row in enumerate(rows):
            cpu.run(0x80d5)
            for k in range(4):
                left,pitch,vol=row[3*k:3*k+3]
                if not m[0x106+k]:
                    assert not vol,(code,t,k,vol)
                    continue
                assert left==m[0x100+k],(code,t,k,left,m[0x100+k])
                port=0x4000+4*k
                if k<2:
                    if vol:assert m[port]>>6==row[12+k],(code,t,k,m[port]>>6,row[12+k])
                    assert m[port]&15==vol,(code,t,k,m[port]&15,vol)
                if k<3 and pitch:
                    period=int.from_bytes(m[port+2:port+4],'little')&2047
                    hz=1789773/((32 if k==2 else 16)*(1+period))
                    expected=round(58+12*math.log2(hz/440))
                    assert pitch==expected,(code,t,k,pitch,expected)
                    key=round(hz*32768/7812.5)
                    assert row[14+k]==key,(code,t,k,key,row[14+k])
                    checks+=1
        print(f'Bank 1 ${code:02x}, {len(rows)} ticks, {checks} voiced pitch checks',flush=True)


def bridges():
    output=replay('--solo','--long','--trace-bridges')
    lines=output.splitlines()
    actual=json.loads(next(line[13:] for line in lines if line.startswith('bridge-trace ')))
    cpu=Reference(rom,0)
    m=cpu.m
    m[0x33e]=m[0x324]=128
    # Static camera, player in range. Stand in for unrelated sprite,
    # sound, collision map and PPU services. Retain the bank 0 timers.
    for addr in (0xe8a7,0xecf5,0xe78e,0xc193,0xea23,0xc16b,0xeb32,0xeab7,0xe81a,0xe809):
        cpu.hooks[addr]=lambda a,x,y,c:(a,x,y,0)
    cpu.run(0x8c5c)
    pc=0x8c73
    expected=[]
    mask=0
    for tick in range(60):
        cpu.run(pc)
        calls=[c[0] for c in cpu.calls]
        if 0xe809 in calls:break
        section,phase,delay=m[0x5b8],m[0x5c8],m[0x538]
        if 0xc193 in calls:mask|=1<<(section+phase-2)
        row=[section,phase,delay,mask]
        for target,a,x,y in cpu.calls:
            if target==0xeb32:
                dx=a if a<128 else a-256
                row.append(16*section+8+dx//2)
        expected.append(row)
        pc=0x8cf0 if pc==0x8c73 and 0xe78e in calls else 0x8c73
    assert len(expected)==55 and mask==15
    assert len(actual)==2
    for n,rows in enumerate(actual):
        assert len(rows)==len(expected),(n,len(rows))
        for i,(row,ref) in enumerate(zip(rows,expected)):
            state=ref[:3]+[(ref[3]<<4)|15 if n else ref[3]]+ref[4:]
            assert row==state,(n,i,row,state)
    print('Bank 0 $8c73/$8cf0, 55 steps per bridge, both passed')
    print(next(line for line in lines if line.startswith('scroll ')))


if __name__=='__main__':
    songs()
    bridges()
