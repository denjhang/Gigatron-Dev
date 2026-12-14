"""Compile PT2 and compiled Sound Tracker modules into the GT player's pattern format.
Semantics checked against local libzxtune protracker2.cpp, pt2_supp.cpp,
soundtracker_compiled.cpp and soundtracker.cpp. No frame dump is used.
"""
from struct import error as StructError, pack, pack_into, unpack_from


def signed(b):
    return b if b < 128 else b - 256


def line(level, tone_off, noise_off, noise, vibrato):
    return pack('<BBh', 0 if noise_off else (noise & 31) << 1,
                level | (16 if tone_off else 0) | (128 if noise_off else 0), vibrato)


def column(data, pos, limit, stc, transpose, used, first):
    cells = []
    row, gap = 0, 1
    while row < limit:
        if data[pos] == (255 if stc else 0) and first:
            break
        commands = bytearray()
        effects = []
        for _ in range(64):
            c = data[pos]
            pos += 1
            if stc:
                if c < 96:
                    end = 80 + max(0, min(95, c + transpose))
                    break
                if c < 112:
                    used.add(c-96)
                    commands.append(209 + c-96)
                elif c < 128 or c == 130:
                    commands.extend([176, 64 + (c-112 if c < 128 else 0)])
                elif c in (128,129):
                    end = 192 if c == 128 else 208
                    break
                elif c <= 142:
                    commands.extend([64,177+c-128,0,data[pos]])
                    pos += 1
                elif c >= 161:
                    gap = c-160
                else:
                    raise ValueError('STC invalid spacing')
                continue
            if c > 224:
                used.add(c-224)
                commands.append(c-16)
            elif c >= 128:
                end = 192 if c == 224 else c-48
                break
            elif c == 127:
                commands.append(176)
            elif c > 112:
                commands.extend([177+c-112,data[pos+1],data[pos]])
                pos += 2
            elif c == 112:
                end = 208
                break
            elif c >= 96:
                commands.append(c-32)
            elif c >= 32:
                gap = c-31
            elif c >= 16:
                commands.append(192 + max(1,c-16))
            elif c == 15:
                effects.append((9,bytes([data[pos]])))
                pos += 1
            elif c in (13,14):
                step = pack('<h',signed(data[pos]))
                effects.append((1 if c==14 else 2, b'\1' + (bytes(2) if c==13 else b'') + step))
                pos += 1 if c==14 else 3
            elif c == 12:
                effects.append((1,bytes(3)))
            elif c:
                commands.append(32 + (data[pos]&31))
                pos += 1
        else:
            raise ValueError('unterminated tracker cell')
        commands.extend(code for code,_ in effects)
        commands.append(end)
        for _,args in reversed(effects):
            commands.extend(args)
        cells.append((min(gap,limit-row),commands))
        row += gap
    if not cells:
        raise ValueError('empty column')
    out = bytearray()
    previous = 1
    for distance, commands in cells:
        if distance != previous:
            out.extend([177,distance])
            previous = distance
        out.extend(commands)
    out.append(0)
    return bytes(out), min(row,limit)


def convert(path):
    data = path.read_bytes()
    stc = path.suffix.lower() == '.stc'
    used = set()
    if stc:
        pos, orn, pat = unpack_from('<HHH',data,1)
        order = [(data[pos+1+2*i],signed(data[pos+2+2*i])) for i in range(data[pos]+1)]
        patterns = {}
        while data[pat] != 255 and len(patterns)<32:
            patterns[data[pat]] = unpack_from('<3H',data,pat+1)
            pat += 7
        loop = 0
    else:
        pat = unpack_from('<H',data,99)[0]
        order = [(x,0) for x in data[131:data.index(255,131)]]
        patterns = {n:unpack_from('<3H',data,pat+6*n) for n,_ in order}
        loop = min(data[2],len(order)-1)
    unique = list(dict.fromkeys(order))
    if not 0 < len(order) < 256 or len(unique)>85:
        raise ValueError('unsupported position count')
    base = 202 + len(order)
    result = bytearray(base + 6*len(unique))
    result[:14] = b'ProTracker 3.5'
    result[30:33] = b'STC' if stc else b'PT2'
    if stc:
        result[33:37] = b'CUR1'
    pack_into('<5BH',result,98,32,1,data[0],len(order),loop,base)
    result[201:base] = bytes([unique.index(key)*3 for key in order]+[255])
    offsets = {}
    for idx,(n,transpose) in enumerate(unique):
        length = 128
        for channel, start in enumerate(patterns[n]):
            payload, length = column(data,start,length,stc,transpose,used,channel==0)
            if payload not in offsets:
                offsets[payload] = len(result)
                result.extend(payload)
            pack_into('<H',result,base+6*idx+2*channel,offsets[payload])
    def obj(index, start, payload, width):
        size = len(payload)//width
        if not size:
            return
        pack_into('<H',result,105+2*index,len(result))
        result.extend([min(start,size-1),size])
        result.extend(payload)
    if stc:
        for p in range(27,pos-98,99):
            if data[p] not in used:
                continue
            rows = []
            for j in range(p+1,p+97,3):
                a,b,c = data[j:j+3]
                v = (a & 240)*16 + c
                rows.append(line(a&15,b&64,b&128,b,v if b&32 else -v))
            start,size = data[p+97:p+99]
            loop_row = 31
            if start >= 32:
                # A zero-length loop still emits row 31 on the wrap tick.
                rows.append(bytes([1,144,0,0]))
                loop_row = 32
                start = 0
            elif not start:
                rows[-1] = bytes([1,144,0,0])
            else:
                rows = rows[:31]+rows[start-1:min(31,start+size)]
            # ZXTune SoundTracker uses one 32-row cursor for sample and
            # ornament. Store the original loop before the PT3 object.
            result.append(start & 31)
            obj(data[p]+1, loop_row, b''.join(rows),4)
        for p in range(orn,unpack_from('<H',data,5)[0]-32,33):
            if data[p]<16:
                obj(32+data[p],0,data[p+1:p+33],1)
    else:
        for i,p in enumerate(unpack_from('<48H',data,3)):
            if not p or (i<32 and i not in used):
                continue
            size,start = data[p:p+2]
            if i>=32:
                obj(i,start,data[p+2:p+2+size],1)
            else:
                rows = []
                for j in range(size):
                    a,b,c = (data[p+2+((3*j+k)&255)] for k in range(3))
                    v = (b&15)*256+c
                    rows.append(line(b>>4,a&2,a&1,a>>3,v if a&4 else -v))
                obj(i,start,b''.join(rows),4)
    if result[169:171] == bytes(2):
        obj(32,0,bytes(1),1)
    return bytes(result)
