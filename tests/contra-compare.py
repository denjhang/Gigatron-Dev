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
        checks=0;intro=[]
        for t,row in enumerate(rows):
            cpu.run(0x80d5)
            if i==1 and m[0x10b]==0x25:
                intro.append(t)
                assert row[17:19]==[96+(m[0x400e]&15),m[0x400c]&15],(t,row[17:19],m[0x400e],m[0x400c])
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
        if i==1:
            assert intro==list(range(144,284)),intro
            print('Title $25 explosion, 140 noise frames')
        print(f'Bank 1 ${code:02x}, {len(rows)} ticks, {checks} voiced pitch checks',flush=True)


def balance():
    """Compare isolated RMS ratios, independent of each DAC's absolute scale."""
    data={}
    for i,(code,count) in enumerate(((0x26,284),(0x2a,480)),1):
        cpu=Reference(rom,1)
        cpu.m[0xc16b:0xc16e]=bytes.fromhex('4c9b87')
        cpu.run(0x8712)
        cpu.run(0x879b,code)
        rows=data[str(i)]=[]
        for _ in range(count):
            cpu.run(0x80d5)
            rows.append(cpu.writes.copy())
    nes=json.loads(subprocess.check_output(
        ['node',str(root/'tests/contra-webnes.mjs'),str(project),'--balance'],
        input=json.dumps(data),text=True))
    gt=json.loads(replay('--balance'))
    def ratio(p1,p2,tri):
        return tri/math.sqrt((p1*p1+p2*p2)/2)
    for key in data:
        a,b=ratio(*nes[key]),ratio(*gt[key])
        delta=20*math.log10(b/a)
        print(f'Song {key} triangle/pulse RMS: WebNES {a:.3f}, GT {b:.3f}, {delta:+.2f} dB')
        assert abs(delta)<3


def bridges():
    output=replay('--solo','--long','--trace-bridges')
    lines=output.splitlines()
    actual=json.loads(next(line[13:] for line in lines if line.startswith('bridge-trace ')))
    cpu=Reference(rom,0)
    m=cpu.m
    m[0x33e],m[0x324]=32,112
    m[0x30a]=m[0x4b8]=1
    m[0x598]=8
    for addr in (0xe8a7,0xecf5,0xc193,0xea23,0xc16b,0xeb32,0xeab7):
        cpu.hooks[addr]=lambda a,x,y,c:(a,x,y,0)
    def dispatch():
        p=0x8c52+2*(m[0x4b8]-1)
        cpu.run(m[p]+256*m[p+1])
    dispatch()
    expected=[]
    mask=0
    for tick in range(230):
        dispatch()
        calls=[c[0] for c in cpu.calls]
        if not m[0x4b8]:break
        section,phase,delay=m[0x5b8],m[0x5c8],m[0x538]
        if 0xc193 in calls:mask|=1<<(section+phase-2)
        cel=(1 if m[0x568]==255 else 2+m[0x568]) if m[0x4b8]==4 else 6 if m[0x4b8]==5 else 0
        row=[section,phase,delay,mask,cel]
        for target,a,x,y in cpu.calls:
            if target==0xeb32:
                dx=a if a<128 else a-256
                row.append(16*section+8+dx//2)
        expected.append(row)
    assert len(expected)==223 and mask==15,(len(expected),mask)
    assert len(actual)==2
    for n,rows in enumerate(actual):
        assert len(rows)==len(expected),(n,len(rows))
        for i,(row,ref) in enumerate(zip(rows,expected)):
            state=ref[:3]+[(ref[3]<<4)|15 if n else ref[3]]+ref[4:]
            assert row==state,(n,i,row,state)
    print('Bank 0 $8c52 + bank 7 $e74b/$e7b0, 223 steps per bridge, both passed')
    print(next(line for line in lines if line.startswith('scroll ')))


if __name__=='__main__':
    if '--balance' in sys.argv:
        balance()
    else:
        songs()
        bridges()
