"""Supplement existing artist/year PT3 volumes without repacking mixed albums."""
from pathlib import Path
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
import struct
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
import catalog as c


def channels(b,t):
    if b.endswith(b'02TS') and b[-16:-12]==b[-10:-6]==b'PT3!':
        cut=int.from_bytes(b[-12:-10],'little')
        if not 203<=cut<=len(b)-219:
            raise ValueError('bad TurboSound footer')
        return [('AY1 '+t,b[:cut]),('AY2 '+t,b[cut:-16])]
    # The three NQ modules use mirrored pattern indices in a single PT3.
    if len(b)>203 and b[101] and b[98]==48 and max(b[201:201+b[101]])==141:
        v=bytearray(b)
        v[98]=32
        second=bytearray(v)
        for j in range(201,201+b[101]):
            second[j]=141-v[j]
        return [('AY1 '+t,bytes(v)),('AY2 '+t,bytes(second))]
    return [(t,b)]


def bounded_patterns(data, base, first):
    """Materialize shared/overlapping columns up to the end of channel A."""
    out = bytearray(data[:first])
    offsets = {}
    sizes = {1:3, 2:5, 3:1, 4:1, 5:2, 8:3, 9:1}
    for pattern in sorted(set(data[201:base-1])):
        limit = 256
        for lane in range(3):
            slot = base + 2*(pattern+lane)
            pos = int.from_bytes(data[slot:slot+2], 'little')
            if not first <= pos < len(data):
                raise ValueError('invalid column start')
            gap, row = 1, 0
            col = bytearray()
            while row < limit and (lane or data[pos]):
                params = 0
                while True:
                    op = data[pos]
                    pos += 1
                    if op < 16 and op not in sizes:
                        continue  # unused effects, including zero in B/C
                    col.append(op)
                    if 0x50 <= op < 0xb0 or op in (0xc0,0xd0):
                        break
                    if op < 16:
                        params += sizes[op]
                    if op == 0xb1:
                        gap = data[pos] or 256
                        col.append(data[pos])
                        pos += 1
                    if 0x11 <= op <= 0x1f or 0xb2 <= op <= 0xbf:
                        col.extend(data[pos:pos+2])
                        pos += 2
                    if 0x10 <= op <= 0x1f or op >= 0xf0:
                        value = data[pos]
                        col.append(value if value < 64 and not value % 2 else 0)
                        pos += 1
                col.extend(data[pos:pos+params])
                pos += params
                row += gap
            if not lane:
                if not row or row > 256 or data[pos]:
                    raise ValueError('unbounded A column')
                limit = row
            col = bytes(col)+b'\0'
            if col not in offsets:
                offsets[col] = len(out)
                out.extend(col)
            if len(out) > 0xc000:
                raise ValueError('oversized pattern bank')
            struct.pack_into('<H',out,slot,offsets[col])
    return out


def normalize(data):
    # Only used for the selected archive after ordinary validation fails.
    b=bytearray(data)
    if not b.startswith((b'ProTracker 3.',b'Vortex Tracker II 1.0 module:')):
        idx=b.find(b'ProTracker 3.')
        if idx>=203: b=b[idx:]
    if len(b)<203:
        raise ValueError('truncated PT3 header')
    if not b.startswith((b'ProTracker 3.',b'Vortex Tracker II 1.0 module:')):
        b[:14]=b'ProTracker 3.6'
        if b[98] in (0,4):
            b[98] = 32
        if b[99]>4:b[99]=0
    base=int.from_bytes(b[103:105],'little')
    if base < 203 or base > len(b) or base != 202 + b[101]:
        raise ValueError('invalid position count')
    first=base+6*(max(b[201:base-1])//3+1)
    end=len(b)
    empty_sample=b'\0\1\1\x90\0\0'
    empty_orn=b'\0\1\0'
    # Repack pointer targets, retaining partial objects with zero fill.
    # The player uses a byte for length, so the maximum explicit size is 255.
    bank={}
    for off,i in sorted(((v,i) for i,v in enumerate(struct.unpack_from('<48H',b,105)) if v),reverse=True):
        if off<first or off+2>end:continue
        width=4 if i<32 else 1
        loop,size=b[off:off+2]
        if size:
            count = min(size, (len(b)-off-2)//width)
            body = bytes(b[off+2:off+2+count*width])
            # Vortex initializes missing sample lines with all gates closed.
            stub = empty_sample[2:] if width == 4 else empty_orn[2:]
            # A truncated tail which loops into itself stays on a stub forever.
            if width == 4 and count < 64 and count < size and loop >= count:
                size, loop = count + 1, count
            body += stub*(size-count)
            if loop >= size and size < 255 and (width == 1 or size < 64):
                loop, size, body = size, size+1, body+stub
            bank[i] = bytes([min(loop,size-1),size])+body
            end=off
    try:
        out = bounded_patterns(b, base, first)
    except IndexError as exc:
        raise ValueError('truncated shared column') from exc
    for i in range(48):
        obj=bank.get(i,empty_sample if i<32 else empty_orn)
        struct.pack_into('<H',out,105+2*i,len(out))
        out.extend(obj)
    return bytes(out)


def plan():
    root=Path((c.build.ROOT/'.local/pt3-library.txt').read_text().strip()).parent
    report=[]
    jobs=[]
    for artist in c.ARTISTS+['mmcm']:
        if not (root/artist).is_dir():
            continue
        for folder in sorted((root/artist).iterdir()):
            if not folder.is_dir() or (artist=='mmcm' and folder.name<'1998'):
                continue
            prefix=f'{artist}-{folder.name}-'
            existing=Counter()
            for path in c.build.BUILD.glob(prefix+'*.gt1.map.json'):
                info=json.loads(path.read_bytes())
                gt1=path.with_name(path.name[:-9])
                if gt1.exists() and hashlib.sha256(gt1.read_bytes()).hexdigest()==info['sha256']:
                    existing.update(info['tracks'])
            groups=defaultdict(list)
            for path in sorted(folder.glob('*.pt3')):
                raw=path.read_bytes()
                if c.PACK['dual_ay'](path,raw):
                    continue
                for label,data in channels(raw,c.PACK['title'](path)):
                    item=dict(source=str(path.relative_to(root)),track=label)
                    report.append(item)
                    if existing[label]:
                        existing[label]-=1
                        item['status']='listed'
                        continue
                    try:
                        song=c.PACK['reader']['validate'](data,archive=True)
                    except ValueError as exc:
                        item['compatibility']=str(exc)
                        data=normalize(data)
                        song=c.PACK['reader']['validate'](data,archive=True)
                    dest=c.CACHE/'supplement'/artist/str(len(report))/folder.name
                    dest.mkdir(parents=True,exist_ok=True)
                    part=dest/(artist+'_-_'+label.replace(' ','_')+'.pt3')
                    part.write_bytes(data)
                    groups[song.version<=4,song.table,song.version<=3].append(part)
                    item['status']='new'
                    item['input']=str(part.relative_to(c.CACHE))
            serial=701
            for files in c.plan_volumes(groups,[])[0]:
                while (c.build.BUILD/(prefix+str(serial)+'.gt1')).exists():
                    serial+=1
                jobs.append((prefix+str(serial),files))
                serial+=1
    return report,jobs


if __name__=='__main__':
    report,jobs=plan()
    print('source files',len({i['source'] for i in report}),Counter(i['status'] for i in report),'volumes',len(jobs),flush=True)
    if jobs:
        (c.build.BUILD/'pt3-supplement.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf8')
        with ThreadPoolExecutor(4) as pool:
            list(pool.map(lambda pair:c.compile_volume(*pair),jobs))
        assert not plan()[1], 'catalog incomplete'
