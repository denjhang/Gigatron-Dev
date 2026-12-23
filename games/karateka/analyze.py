"""Rebuild the local reference, compare executable C with the instruction runner."""
import json
import os
from pathlib import Path
import shutil
import struct
import subprocess
import sys
import wave
from hashlib import sha256

sys.path.insert(0,str(Path(__file__).resolve().parent))
from cpu import OPS, lift
from disk import HERE, OUT, read_disk, images
from recover import recover
from hgr import screen, offset, RGB, GT
from PIL import Image, ImageDraw

CLOCK = 1023000
FILES = ['trace.txt','sound.bin','video.bin','last.ram']


def compiler(lifted):
    cc=os.environ.get('CC')
    if not cc:
        local=Path('D:/msys64/ucrt64/bin/gcc.exe')
        cc=str(local) if local.exists() else shutil.which('gcc') or 'cc'
    env=os.environ.copy()
    env['PATH']=str(Path(cc).parent)+os.pathsep+env['PATH']
    name=OUT/('lifted' if lifted else 'reference')
    if os.name=='nt':
        name=name.with_suffix('.exe')
    cmd=[cc,'-std=c11','-I.',*(['-O1','-DLIFTED'] if lifted else ['-O2']),
         HERE/'runtime.c','-o',name]
    subprocess.run(cmd,cwd=OUT,check=True,env=env)
    return name


def invoke(exe,args,keys=''):
    work=OUT/'run'
    work.mkdir(exist_ok=True)
    ram=f'{args[0]}.ram'
    shutil.copyfile(OUT/ram,work/ram)
    p=subprocess.run([exe,*map(str,args)],cwd=work,input=keys.encode(),capture_output=True)
    if p.returncode:
        raise RuntimeError(f'{args}: {p.stderr.decode()}')
    return [(work/name).read_bytes() for name in FILES],p.stderr.decode().splitlines()


def parse(trace,tag):
    return [line.split()[1:] for line in trace.decode().splitlines() if line.startswith(tag+' ')]


def pcm(edges,end,target):
    # Integrate a square wave between actual speaker edges, including silence.
    rate=44100
    data=bytearray()
    prev=0
    acc=0
    sign=1
    dc=0
    for tick in [t for t, in struct.iter_unpack('<I',edges)]+[end]:
        stop=tick*rate
        while prev<stop:
            bound=min(stop,(prev//CLOCK+1)*CLOCK)
            acc+=(bound-prev)*sign
            prev=bound
            if not prev%CLOCK:
                dc+=(acc-dc)*0.008
                data.extend(struct.pack('<h',round((acc-dc)*10000/CLOCK)))
                acc=0
        sign=-sign
    with wave.open(str(target),'wb') as w:
        w.setparams((1,2,rate,0,'NONE','not compressed'))
        w.writeframes(data)


def score(m,start):
    pos=start+2
    events=[]
    while pos-start<256:
        op=m[pos]
        length={255:1,254:1,253:2}.get(op,3)
        events.append(dict(pc=f'{pos:04x}',kind={255:'end',254:'independent',253:'reload_y'}.get(
            op,'rest' if m[pos+1]&128 else 'tone'),bytes=list(m[pos:pos+length])))
        if op==255:
            return dict(speed=m[start],speaker_page=m[start+1],events=events)
        pos+=length
    raise ValueError(f'No score terminator at {start:04x}')


def songs(scene,m):
    if scene==1:
        return
    for pc in range(0x1000,0x1056):
        if m[pc]==169 and m[pc+2]==162 and m[pc+3] in (15,16,17) and m[pc+4] in (76,133):
            p=m[pc+1]+256*m[pc+3]
            yield p,score(m,p)


def word(m,lo,hi,i):
    return m[lo+i]+256*m[hi+i]


def signed(x):
    return (x^128)-128


def motions(m):
    layers={}
    for name,base,count in [('lower',0x6000,42),('floor',0x60a8,42),('upper',0x6226,38)]:
        layers[name]=[dict(id=i,source=f'{word(m,base,base+count,i):04x}',
                           dx=signed(m[base+count*2+i]),dy=m[base+count*3+i])
                      for i in range(count)]
    layers['head']=[[f'{word(m,base+3,base,i):04x}' for i in range(3)]
                    for base in (0x61ca,0x61d0,0x62e8,0x62ee,0x62f4,0x62fa,0x6aea,0x6af0)]
    for name,start,end in [('upper_dx',0x6150,0x617a),('upper_shift',0x617a,0x61a4),
                           ('head_shift',0x61a4,0x61ca),('head_dx',0x61da,0x6200),
                           ('head_y',0x6200,0x6226),('mirror',0x62be,0x62e8),
                           ('lower_seq',0x6300,0x6360),('movement',0x6360,0x63be),
                           ('upper_seq',0x63be,0x6400)]:
        layers[name]=list(m[start:end])
    return layers


def poses():
    # Pair the two motion streams, resolving $80/$84/$86 with all three heights.
    pairs=[(i,i) for i in range(20)]+[(20,20),(21,21),(22,22),(22,23),(22,24),
           (22,25),(22,26),(22,27),(6,28),(6,29)]
    pairs.extend((i,6) for i in range(23,34))
    pairs.extend(zip([39,40,34,35,36,37,34,35,36,38,41],[35,36,30,30,32,33,31,31,32,34,37]))
    return [(lo,hi,face,head) for face,head in [(0,0),(1,1)] for lo,hi in pairs]+[
        (6,6,1,head) for head in range(7)]


def page(data,k):
    return data[8192*k:8192*(k+1)]


def sheet(video,items):
    out=Image.new('RGB',(8*88,((len(items)+7)//8)*76),(19,30,51))
    draw=ImageDraw.Draw(out)
    for i,(lo,hi,face,head) in enumerate(items):
        x,y=i%8*88,i//8*76
        tile=screen(page(video,i)).crop((98,108,182,168))
        out.paste(tile,(x+2,y))
        draw.text((x+5,y+60),f'{lo:02}/{hi:02}  '+('L' if face else 'R')+str(head),fill='#ffc580')
    out.resize((out.width*2,out.height*2),0).save(OUT/'fighters.png')


def main():
    OUT.mkdir(exist_ok=True,parents=True)
    disk=read_disk()
    maps=list(images(disk))
    for scene,(m,_) in enumerate(maps):
        (OUT/f'{scene}.ram').write_bytes(m)
    (OUT/'ops.inc').write_text(''.join(f'case {i}: {lift(i)} break;\n' for i in OPS))
    runner=compiler(False)
    checks=[]
    traces=[set() for _ in maps]
    sprites={}
    motions_checked={}
    def run(name,args,keys=''):
        data,_=invoke(runner,args,keys)
        checks.append((name,args,keys,[sha256(d).hexdigest() for d in data]))
        trace,edges,frames,last=data
        motions_checked[name]=int(parse(trace,'motion_checks')[0][0])
        scene=args[0]
        folder=OUT/name
        folder.mkdir(exist_ok=True)
        (folder/'trace.txt').write_bytes(trace)
        (folder/'edges.bin').write_bytes(edges)
        traces[scene].update(int(p,16) for p,_ in parse(trace,'pc') if int(p,16)<0xc000)
        end,pc,count,nedges,draws=parse(trace,'end')[0]
        assert int(count)*8192==len(frames) and int(nedges)*4==len(edges)
        if frames:
            (folder/'pages.hgr').write_bytes(frames)
        if edges:
            pcm(edges,int(end),folder/'speaker.wav')
        for entry in parse(trace,'draw'):
            addr=int(entry[2],16)
            add_sprite(scene,addr,name)
        return data

    def add_sprite(n,addr,source):
        m,pages=maps[n]
        h,w=m[addr:addr+2]
        if not (0<h<=192 and 0<w<=40 and addr+2+h*w<=0xc000):
            raise ValueError((source,hex(addr),h,w))
        raw=m[addr:addr+2+h*w]
        key=sha256(raw).hexdigest()
        offsets=[pages[i]*256 for i in range(addr//256,(addr+len(raw)-1)//256+1)]
        record=sprites.setdefault(key,dict(width_bytes=w,height=h,refs=[],sources=[]))
        ref=[n,f'{addr:04x}',offsets]
        if ref not in record['refs']:
            record['refs'].append(ref)
        if source not in record['sources']:
            record['sources'].append(source)

    samples=[]
    for n,k in enumerate([5,0,10,36,20,22]):
        data=run(f'scene-{n}',[n,70000000,'play'])
        samples.append(page(data[2],k))
        print('scene',n,parse(data[0],'end')[0],flush=True)
    for n in (2,3,4,5):
        keys=''.join(f'{t} {key:x}\n' for t,key in zip(range(6000000,30000000,250000),
                     [21]*16+[32]+list(b'QAZWSX')*14))
        run(f'keys-{n}',[n,45000000,'play'],keys)
    preview=Image.new('RGB',(560,384))
    for i,n in enumerate((1,2,3,5)):
        preview.paste(screen(samples[n]),(i%2*280,i//2*192))
    preview.resize((1120,768),0).save(OUT/'color.png')
    tracks={}
    for n,(m,_) in enumerate(maps):
        for p,track in songs(n,m):
            key=f'music-{n}-{p:04x}'
            data=run(key,[n,50000000,'music',f'{p:x}'])
            actual=[addr for _,addr in parse(data[0],'event')]
            assert actual==[e['pc'] for e in track['events']],(key,actual)
            tracks[key]=track
    for p in [*range(0xc40,0xc55,3),0xdc0]:
        run(f'effect-{p:04x}',[2,5000000,'effect',f'{p:x}'])
    motion=motions(maps[2][0])
    items=poses()
    assert set(i[0] for i in items)==set(range(42))
    assert set(i[1] for i in items)==set(range(38))
    result=run('poses',[2,30000000,'pose'],''.join('%d %d %d %d\n'%item for item in items))
    assert len(result[2])==len(items)*8192
    sheet(result[2],items)
    for name in ('lower','floor','upper'):
        for layer in motion[name]:
            add_sprite(2,int(layer['source'],16),name)
    for group in motion['head']:
        for addr in group:
            add_sprite(2,int(addr,16),'head')
    motion['examples']=items
    art=OUT/'sprites'
    art.mkdir(exist_ok=True)
    for key,record in sprites.items():
        n,addr,_=record['refs'][0]
        p=int(addr,16)
        (art/f'{key}.bin').write_bytes(maps[n][0][p:p+2+record['width_bytes']*record['height']])
    for scene,pcs in enumerate(traces):
        campaign=OUT/f'play-{scene}'/'run.json'
        if campaign.exists():
            full=json.loads(campaign.read_text())
            pcs.update(pc for pc in full['pcs'] if pc<0xc000)
            for event in full['events']:
                if event[2]==0x6811 and event[10]==255 and scene in (0,3,4):
                    assert event[12] in (0,5)
    stats=recover(disk,maps,traces)
    report=dict(disk_sha256=sha256(disk).hexdigest(),scenes=stats,songs=len(tracks),
                unique_images=len(sprites),motion_calls=sum(motions_checked.values()),cases=len(checks),palette=RGB,gt=GT)
    for name,obj in [('music',tracks),('motions',motion),('sprites',sprites),
                     ('pages',[pages for _,pages in maps]),('coverage',report)]:
        (OUT/f'{name}.json').write_text(json.dumps(obj,indent=2))
    print(report,flush=True)
    if '--quick' in sys.argv:
        return
    translated=compiler(True)
    patched=set()
    for name,args,keys,hashes in checks:
        data,live=invoke(translated,args,keys)
        patched.update(live)
        for filename,digest,actual in zip(FILES,hashes,data):
            if sha256(actual).hexdigest()!=digest:
                raise ValueError(f'C mismatch for {name}/{filename}')
    report['verified']=len(checks)
    report['live_patches']=sorted(patched)
    (OUT/'coverage.json').write_text(json.dumps(report,indent=2))
    print('Matched',len(checks),'runs. Dynamic instructions:',sorted(patched))


if __name__=='__main__':
    main()
