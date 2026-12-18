"""Audit and unpack the local US cartridge. All outputs stay under build/."""
import argparse
import csv
import hashlib
import json
from pathlib import Path, PureWindowsPath
import re
import wave
from zipfile import ZipFile


def digest(data):
    return hashlib.sha256(data).hexdigest()


def entries(archive, name):
    path, = [n for n in archive.namelist() if n.endswith('/'+name)]
    return archive.read(path).decode('utf-8-sig')


def cartridge(project):
    games=project/'games'
    with ZipFile(games/'Contra (USA).zip') as z:
        name,=[n for n in z.namelist() if n.lower().endswith('.nes')]
        rom=z.read(name)
    if len(rom)!=0x20010 or rom[:7]!=b'NES\x1a\x08\x00\x21':
        raise ValueError('Expected the US cartridge with eight PRG banks')
    with ZipFile(games/'nes-contra-us-main.zip') as z:
        expected=re.search(r'\$GAME_HASH = "([0-9A-F]{128})"',entries(z,'build.ps1'))[1].lower()
        manifest=entries(z,'assets.txt').splitlines()
        refs=set()
        for n in z.namelist():
            if n.endswith('.asm'):
                refs.update(re.findall(r'^\s*\.incbin "assets/([^"]+\.bin)"',
                                       z.read(n).decode('utf-8-sig'),re.M))
    # Different NES 2.0 header metadata must not change the PRG comparison.
    if hashlib.sha512(rom[:7]+bytes(9)+rom[16:]).hexdigest()!=expected:
        raise ValueError('PRG differs from US disassembly build.ps1')
    with ZipFile(games/'x16-contra-main.zip') as z:
        if entries(z,'assets.txt').splitlines()!=manifest:
            raise ValueError('X16 and NES extraction manifests differ')
    parts={}
    for line in manifest:
        name,off,size=line.split()
        path=PureWindowsPath(name).relative_to('src/assets')
        start,length=int(off),int(size)
        if '..' in path.parts or start<16 or length<=0 or start+length>len(rom) or path.stem in parts:
            raise ValueError(line)
        parts[path.stem]=(path.as_posix(),start,rom[start:start+length])
    if refs!={p for p,_,_ in parts.values()}:
        raise ValueError('Assembly references and manifest differ')
    return rom,parts


def preview(path,raw,level):
    # NTSC DMC rate $f. The first bit clocked is bit 0, with a 7-bit DAC.
    pcm=bytearray()
    for b in raw:
        for bit in range(8):
            value=level+(2 if b&(1<<bit) else -2)
            if 0<=value<128:level=value
            pcm.append(level*2)
    with wave.open(str(path),'wb') as out:
        out.setparams((1,1,round(1789773/54),0,'NONE','NONE'))
        out.writeframes(pcm)


def unpack(project):
    rom,parts=cartridge(project)
    out=project/'build/contra-assets'
    out.mkdir(exist_ok=True,parents=True)
    rows=[]
    for key,(name,start,raw) in parts.items():
        path=out/name
        path.parent.mkdir(exist_ok=True,parents=True)
        path.write_bytes(raw)
        if path.read_bytes()!=raw:raise IOError(name)
        rows.append(dict(file=name,offset=start,length=len(raw),sha256=digest(raw)))
    # Keep inline commands, pointers, palettes and tables alongside the incbins.
    for i in range(8):
        (out/f'bank{i}.prg').write_bytes(rom[16+16384*i:16+16384*(i+1)])
    with ZipFile(project/'games/nes-contra-us-main.zip') as z:
        doc=entries(z,'docs/Sound Documentation.md')
        bank1=entries(z,'src/bank1.asm')
    sound_table=bank1.split('\nsound_table_00:',1)[1].split('\nsound_01:',1)[0]
    labels=re.findall(r'\.addr (sound_[0-9a-f]{2})\b',sound_table)
    if len(labels)!=93:raise ValueError('Unexpected sound lookup table')
    table=16+0x4000+0x8e8
    with (out/'sounds.csv').open('w',encoding='utf-8-sig',newline='') as stream:
        writer=csv.writer(stream)
        writer.writerow(['ID','data label','name','description','channel','slot','CPU address','extra codes'])
        idx=0
        for line in doc.splitlines():
            if not line.startswith('|'):continue
            cols=[x.strip().strip(chr(96)) for x in line.split('|')[1:-1]]
            if len(cols)!=7:continue
            code,name,desc,key,slot,cmd,channel=cols
            if not re.fullmatch(r'sound_[0-9a-f]{2}',key):continue
            idx+=1
            if key!=labels[idx-1]:raise ValueError('Sound documentation disagrees with bank 1')
            pos=table+3*idx
            ctrl,lo,hi=rom[pos:pos+3]
            if not 0x8000<=lo+256*hi<0xc000:raise ValueError('Bad bank 1 sound address')
            writer.writerow([f'0x{idx:02x}',key,name,desc,channel,ctrl&7,f'${hi:02x}{lo:02x}',ctrl>>3 if code else ''])
        if idx!=0x59:raise ValueError('Incomplete sound index')
        samples=[]
        for i in range(3):
            code=f'sound_{0x5a+i:02x}'
            pos=table-13+i*4
            rate,level,addr,length=rom[pos:pos+4]
            start=0xc000+addr*64
            size=length*16+1
            data=rom[16+7*16384+start-0xc000:][:size]
            sample,=[k for k,(_,_,v) in parts.items() if k.startswith('dpcm_') and v==data]
            if rate!=15:raise ValueError('Unexpected DMC rate')
            preview(out/(code+'.wav'),data,level)
            samples.append(dict(code=code,sample=sample,address=start,length=size,level=level,rate=rate))
            writer.writerow([hex(0x5a+i),sample,'','snare' if i==1 else 'hi-hat','DMC','',hex(start),''])
    audit=dict(prg_sha256=digest(rom[16:]),files=rows,dmc=samples)
    (out/'manifest.json').write_text(json.dumps(audit,indent=2)+'\n',encoding='utf8')
    print(len(rows),'verified assets',samples)


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('--project',type=Path,default=Path(__file__).resolve().parents[2])
    unpack(parser.parse_args().project.resolve())
