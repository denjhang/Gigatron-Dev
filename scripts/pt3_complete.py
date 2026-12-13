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


def normalize(data):
    # Only used for the selected archive after ordinary validation fails.
    b=bytearray(data)
    if len(b)<203:
        raise ValueError('truncated PT3 header')
    if not b.startswith((b'ProTracker 3.',b'Vortex Tracker II 1.0 module:')):
        b[:14]=b'ProTracker 3.6'
    base=int.from_bytes(b[103:105],'little')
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
        if not size and off+1026<=end and width==4:
            size=255
        if size and loop<=size:
            body=bytes(b[off+2:min(end,off+2+size*width)])
            bank[i]=bytes([min(loop,size-1),size])+body.ljust(size*width,b'\0')
            end=off
    out=b[:end]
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
                for label,data in channels(path.read_bytes(),c.PACK['title'](path)):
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
                    groups[song.version<=4,song.table,song.version==3].append(part)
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
