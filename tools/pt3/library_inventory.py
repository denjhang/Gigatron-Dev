"""Local-only inventory. No GT1 conversion and no sound device."""
from pathlib import Path
import collections, csv, struct, subprocess

BASE = Path(__file__).resolve().parents[2]
BUILD = BASE/'build'


def image(b):
    def word(i):
        return struct.unpack_from('>H', b, i)[0]
    def ptr(i):
        p = i+struct.unpack_from('>h', b, i)[0]
        if not 0 <= p < len(b):
            raise ValueError('invalid pointer')
        return p
    if b[:8]!=b'ZXAYEMUL' or b[17]>b[16]:
        raise ValueError('not a ZXAYEMUL song')
    desc = ptr(ptr(18)+4*b[17]+2)
    pts = ptr(desc+10)
    init,play = word(pts+2),word(pts+4)
    start = ptr(desc+12)
    mem = bytearray(65536)
    mem[:256] = bytes([0xc9])*256
    mem[256:0x4000] = bytes([255])*0x3f00
    for i in range(start,len(b),6):
        addr=word(i)
        if not addr:
            break
        init=init or addr
        src=ptr(i+4)
        size=min(word(i+2),65536-addr,len(b)-src)
        mem[addr:addr+size]=b[src:src+size]
    if not init:
        raise ValueError('no init')
    boot = bytes([0xf3,0xcd,init&255,init>>8,0xed,0x56 if play else 0x5e,0xfb,0x76])
    boot += bytes([0xcd,play&255,play>>8,0x18,0xf9]) if play else bytes([0x18,0xfc])
    mem[:len(boot)]=boot
    mem[56:58]=bytes([0xfb,0xc9])
    return b[pts:pts+2]+b[desc+8:desc+10]+mem


def scan(root,probe):
    with (BUILD/'ay-ports.csv').open('w',encoding='utf-8-sig',newline='') as out:
        writer=csv.writer(out)
        writer.writerow(['file','probe','speaker_edges','ay_writes','volume_writes','other_out'])
        for f in sorted(root.glob('*/*/*.ay')):
            try:
                raw=image(f.read_bytes())
                probe.stdin.write(raw)
                probe.stdin.flush()
                e,a,v,o=map(int,probe.stdout.readline().split())
            except (ValueError,struct.error):
                writer.writerow([f.relative_to(root),'unknown'])
                continue
            kind = 'AY DAC' if v>=2000 else 'AY' if a>=20 else ''
            if e>=100:
                kind = 'Beeper + '+kind if kind else 'Beeper'
            writer.writerow([f.relative_to(root),kind or 'unknown',e,a,v,o])


def dst_stats(data):
    """Digital Studio raw/compiled page layouts, counting referenced samples only."""
    if len(data) not in (0x1b200,0x1c200) or not 1 <= data[101] <= 99:
        return None
    patterns=set(data[1:1+data[101]])
    if max(patterns)>=32 or not data[100]:
        return None
    used=set()
    for pattern in patterns:
        base=0x4200+384*pattern
        for line in range(base,base+384,6):
            for i in range(line,line+6,2):
                if 0<data[i]<128:
                    used.add(data[i+1])
            if 130 in data[line:line+6:2]:
                break
    samples=[]
    for num in sorted(used):
        if num>=16:
            return None
        addr,loop,page,_,size=struct.unpack_from('<HHBBH',data,256+16*num)
        if not size:
            continue
        if page not in (81,83,84,86,87) or not addr<=loop<=addr+size:
            return None
        shift=len(data)-0x1b200
        page_base={81:0x7200,83:0xb200,84:0xf200,86:0x13200,87:0x17200}[page]+shift
        if page==87 and addr<0xc000:
            if addr<0x8000:
                return None
            n=min(size,0xc000-addr)
            blocks=[data[512+addr-0x8000:512+addr-0x8000+n],data[page_base:page_base+size-n]]
        else:
            if addr<0xc000:
                return None
            start=page_base+addr-0xc000
            blocks=[data[start:start+size]]
        sample=b''.join(block.split(b'\xff')[0] for block in blocks)
        if sample:
            samples.append(sample)
    if not samples:
        return None
    # Count potential 4-bit savings only for unambiguous A0..AF sample bytes.
    packed=sum((len(s)+1)//2 if all(160<=v<=175 for v in s) else len(s) for s in samples)
    return len(patterns),len(samples),sum(map(len,samples)),packed


def inventory(root):
    counts=collections.Counter()
    with (BUILD/'dst-samples.csv').open('w',encoding='utf-8-sig',newline='') as out:
        writer=csv.writer(out)
        writer.writerow(['file','bytes','patterns','samples','sample_bytes','packed_estimate'])
        for f in sorted(root.glob('*/*/*')):
            if not f.is_file():
                continue
            suffix=f.suffix.lower()
            counts[suffix]+=1
            if suffix in ('.dst','.m'):
                stats=dst_stats(f.read_bytes())
                if stats or suffix=='.dst':
                    writer.writerow([f.relative_to(root),f.stat().st_size,*(stats or [])])
    with (BUILD/'formats.csv').open('w',encoding='utf-8-sig',newline='') as out:
        writer=csv.writer(out)
        writer.writerow(['extension','count'])
        writer.writerows(counts.most_common())


if __name__=='__main__':
    root=Path((BASE/'.local/pt3-library.txt').read_text().strip()).parent
    inventory(root)
    with subprocess.Popen([BUILD/'port_scan.exe'],stdin=subprocess.PIPE,stdout=subprocess.PIPE) as probe:
        scan(root,probe)
        probe.stdin.close()
        if probe.wait():
            raise RuntimeError('probe failed')
