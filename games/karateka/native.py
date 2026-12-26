"""Build the native 128K7S8 cartridge from the verified campaign trace."""
import hashlib
from itertools import groupby
import json
from pathlib import Path
import runpy
import shutil
import subprocess
import sys
import tempfile

sys.path.insert(0,str(Path(__file__).resolve().parent))
from disk import OUT,HERE
from pack_actors import pack_actors
from pulse import encode,BASE

ROOT=HERE.parents[1]


def array(name,data,kind='unsigned char'):
    return 'static const '+kind+' '+name+'[]={'+','.join(map(str,data))+'};\n'


def clip(n,first,last,events):
    """Keep rows sharing the same *history* on a single video page."""
    times=json.loads((OUT/f'play-{n}/run.json').read_text())['times']
    frames=[(OUT/f'cut-{n}-{j}.bin').read_bytes() for j in range(first,last+1)]
    lines=[tuple(f[x:x+160] for f in frames) for x in range(0,19200,160)]
    pool=list(dict.fromkeys(lines))
    assert len(pool)<=60
    pages=bytes(8+pool.index(line) for line in lines)
    stream=bytearray()
    current=[bytearray(row[0]) for row in pool]
    for k in range(len(frames)):
        for y,line in enumerate(pool):
            row=line[k]
            diff=[x for x in range(160) if current[y][x]!=row[x]]
            if not diff:continue
            start=diff[0]&~3
            end=(diff[-1]+4)&~3
            stream.extend((8+y,start,(end-start)//4))
            for x in range(start,end,4):
                stream.append(sum([0,7,56,63].index(row[x+i])<<(2*i) for i in range(4)))
            current[y][start:end]=row[start:end]
        assert b''.join(current[p-8] for p in pages)==frames[k]
        j=first+k
        cue=events.get(j,255)
        # Retain source holds between movements. Music already consumes its time.
        delay=round((times[j+1][0]-times[j][0])/17055)
        if cue!=255:delay=max(0,delay-round(clip.tracks[cue]['lines']/521)-2)
        stream.extend((0,cue,min(delay,254)))
    stream.append(255)
    return [line[0] for line in pool],pages,stream


def artwork():
    data=bytearray() if '--resident' in sys.argv else pack_actors(True) if '--card' in sys.argv else bytearray(j>>6 for j in range(256))
    bodies=[0]*20
    pointers=[]
    counts=[]
    clip.tracks=json.loads((OUT/'gt-audio.json').read_text())['tracks']
    movies={
        5:(5,1096,1116,{1100:12,1105:13}),
        7:(2,179,193,{193:38}),
        8:(3,0,1,{0:8,1:9}),
        9:(4,0,5,{0:8,1:9,5:10}),
        10:(3,148,162,{162:39})
    }
    stream=''
    for idx,name in enumerate(['native-title','scene-2-400','scene-3-310','scene-4-400','scene-5-200',
                               'native-reunion','native-ending','cut-2-179','cut-3-0','cut-4-0',
                               'cut-3-148','cut-2-7','cut-3-147','scene-5-1075','chamber','scene-2-8','fort','entry','bars','scene-4-400'] if '--card' in sys.argv else ['native-title','scene-2-400','scene-3-310','scene-4-400','scene-5-200','native-reunion','native-ending','cut-2-179','cut-3-0','cut-4-0','cut-3-148','cut-2-7','cut-3-147','scene-5-1075','chamber']):
        pages=[]
        if '--card' in sys.argv and idx in (0,5,6,7,8,9,10,11,12):
            pointers.append(0);counts.append(0)
            continue
        if idx in (17,18):
            gate=(OUT/'web/pair/play-3.bin').read_bytes()
            page=3 if idx==17 else 1056
            pixels=gate[(page-1)*19200:page*19200]
        elif idx==16:
            pixels=(OUT/'web/pair/play-2.bin').read_bytes()[35*19200:36*19200]
        else:pixels=(OUT/(name+'.bin')).read_bytes()
        assert len(pixels)==19200
        rows=[pixels[y:y+160] for y in range(0,19200,160)]
        if idx in (17,18):
            # Gate room at either camera stop. Keep the door, remove
            # fighters. At the right stop the moving grille is separate.
            for y in range(58,102):
                row=rows[y]
                if idx==17:rows[y]=row[:40]+bytes([row[145]])*120
                else:
                    pillar=(bytes([56])*2+bytes([63])*3) if y<90 else bytes(5)
                    rows[y]=bytes([row[0]])*110+pillar+bytes([row[0]])*34+row[149:]
        if idx==16:
            # Preserve the roof and pillar once the camera leaves the cliff.
            # Remove the two fighters and shadows. Quantize only static rows.
            for y in range(58,102):
                row=rows[y]
                rows[y]=bytes([row[0]])*132+row[132:]
        if idx==15:
            pixels=(OUT/'web/pair/play-2.bin').read_bytes()[8*19200:9*19200]
            rows=[pixels[y:y+160] for y in range(0,19200,160)]
            for y in range(58,97):
                row=rows[y]
                rows[y]=row[:54]+row[120:132]+row[66:]
        if '--card' in sys.argv and (1<=idx<=4 or idx>=13):
            from scenery import draw
            rows=draw(rows,idx)
        cap=21 if idx in (1,2) else 28 if idx in (16,17) else 23
        if idx==15 and '--resident' in sys.argv:cap=28
        if 1<=idx<=4 or idx>=13:
            from collections import Counter
            indices=[*range(58),*range(102,112)]
            import numpy as np
            if idx in (1,16,17,18) or idx==15 and '--resident' in sys.argv:indices=[y for y in indices if any(rows[y])]
            if idx==1:indices=[y for y in indices if not 50<=y<=57]
            if idx in (15,16,17,18,19):
                # Replacing any of these courses with the closest row
                # breaks the continuity of a diagonal. Fail at build time.
                assert len({rows[y] for y in indices})<=cap, (idx,cap)
            while len(freq:=Counter(rows[y] for y in indices))>cap:
                keys=list(freq)
                a=np.frombuffer(b''.join(keys),dtype='u1').reshape(-1,160)
                cost=(a[None,:,:]!=a[:,None,:]).sum(axis=2)*np.array(list(freq.values()))[:,None]
                np.fill_diagonal(cost,100000)
                if idx==16:
                    # Never merge roof courses, plumb posts or rail edges.
                    for y in (*range(31),31,*range(47,58)):
                        cost[keys.index(rows[y]),:]=100000
                if 111 in indices:cost[keys.index(rows[111]),:]=100000
                i,j=divmod(int(cost.argmin()),len(keys))
                for y in indices:
                    if rows[y]==keys[i]:rows[y]=keys[j]
        if 1<=idx<=4 or idx>=13:
            pool=[]
            for y,row in enumerate(rows):
                if 58<=y<102:
                    p=36+y-58
                elif (idx==1 and 50<=y<=57) or (idx==2 and y in (30,39,40) and '--resident' not in sys.argv):
                    p=29 if y in (30,50,55,40) else 30 if y in (47,48,49,53,54) else 124
                elif (idx in (1,16,17,18) or (idx in (2,15) and '--resident' in sys.argv)) and y<112 and not any(row):
                    p=124
                elif y>=112:
                    p=124+[0,0,1,2,3,2,1,0][y-112]
                else:
                    if row not in pool:pool.append(row)
                    p=8+pool.index(row)
                if idx in (16,17) and 31<=p<=35:p+=88
                if idx==15 and '--resident' in sys.argv and 31<=p<=35:p+=0xe0-31
                pages.extend((p,0))
            if idx==16:assert pages[100]==120 and pages[106]==122
            if idx in (2,18) and '--resident' in sys.argv:
                # All and only these window rows receive the moving posts.
                start,stop=(8,24) if idx==2 else (14,25)
                window=set(range(start,stop))
                assert set(pages[60:96:2])-{124}==window,(idx,pages[60:96:2])
                assert not window.intersection(pages[:60:2]+pages[96::2])
            assert len(pool)<=cap,len(pool)
            # Clear moving shadows on the floor. Keep the original stair edges.
            for y in range(89,102) if idx<14 and '--card' not in sys.argv else ():
                row=rows[y]
                c=max(set(row),key=row.count)
                rows[y]=row[:12]+bytes([c])*136+row[148:]
            if '--card' in sys.argv and idx in (3,4,13,14,19):
                # Keep two ceiling layouts resident in disjoint rows.
                assert len(pool)<=12
                offset=11 if idx in (14,19) else 0
                pages=[v+offset if not j%2 and 8<=v<31 else v for j,v in enumerate(pages)]
                pool=[None]*offset+pool+[None]*(28-offset-len(pool))
            if idx==15 and '--card' in sys.argv:
                assert all(row[-54:]==bytes([42])*54 for row in rows[89:102])
            rows=pool+[bytes(160)]*(28-len(pool))+rows[58:102]
        elif idx in movies:
            rows,video,commands=clip(*movies[idx])
            pages=[v for p in video for v in (p,0)]
            stream+=array(f'movie{idx}',commands)
        else:
            unique=list(dict.fromkeys(rows))
            assert len(unique)<=60
            for row in rows:pages.extend([8+unique.index(row),0])
            rows=unique
        pointers.append(32768+len(data))
        counts.append(len(rows))
        if '--card' in sys.argv and idx!=15:
            # The first live image always scans buffer 1. Bake that
            # address choice into the staged table, except the roof alias.
            for y in range(58,97 if idx in (16,17) else 102):
                pages[2*y]+=44
            if idx in (16,17):
                for y in range(97,102):pages[2*y]=152+y-97
        split='--card' in sys.argv and idx!=15
        for index,row in enumerate(rows):
            if split and index==28:
                data+=bytes(pages[::2])
                counts[-1]=28
                if idx in (1,2):break
                bodies[idx]=32768+len(data)
            if row is None:
                data.append(128)
                continue
            if idx==16 and index==28:
                fort='#define FORT_BODY '+str(32768+len(data))+'\n'
                fort+=array('fortFloor',[row[0] for row in rows[59:66]])
                fortPages=[p-44 if not i%2 and 80<=p<119 else p-77 if not i%2 and 152<=p<157 else p for i,p in enumerate(pages)]
            # $40 has a zero run length. Copy the same side of the
            # doorway from the preceding line, without touching its tail.
            # FORT_BODY is also entered separately at row 28.
            if index not in (0,28) and row==rows[index-1]:
                data.append(0x40)
                continue
            for color,run in groupby(row):
                n=len(list(run))
                # Keep $40 for a repeated line. $41..7F encode one
                # RGB222 pixel directly, including coverage on diagonals.
                # Two literal pixels cost two bytes instead of a three-byte
                # extended run. Spend the extra decode work behind the
                # black entrance cut, away from the moving skyline.
                if idx in (17,18,19) and n==2 and color not in (0,56,63):
                    data.extend((64+color,)*2)
                    continue
                if n==1 and color:
                    data.append(64+color)
                    continue
                if color not in (0,56,63):
                    data.extend((0,n,color))
                    continue
                code=[0,7,56,63].index(color)<<6
                while n:
                    w=min(63,n)
                    data.append(code+w)
                    n-=w
        assert len(pages)==240
        if idx==15:
            artwork.cliff_table=bytes(pages)
        if not split:data+=bytes(pages[::2])
        print(name,len(data)+32768-pointers[-1])
    h=('' if '--card' in sys.argv else stream)+array('screens',pointers,'unsigned')+array('rows',counts)
    if '--card' in sys.argv:h+=fort+array('bodies',bodies,'unsigned')
    if '--card' in sys.argv:
        # Align the source of each 240-byte video table for BLIT.
        for name,table in [('blackTable',[0x7c,0]*120),('fortTable',fortPages),
                           ('fortTemp',[p-16 if 119<=p<124 else p+72 if 8<=p<31 else p for p in fortPages])]:
            if '--resident' in sys.argv and name!='blackTable':continue
            data+=bytes(-len(data)%256)
            h+='#define %s %d\n'%(name,32768+len(data))
            data+=bytes(table)
    else:h+=array('blackTable',[0x7c,0]*120)
    for name,base in [('buffer0',36),('buffer1',80)]:
        addresses=[v for j in range(44) for v in (j+base,0)]
        if '--card' in sys.argv:
            if len(data)%256>168:data+=bytes(-len(data)%256)
            h+='#define %s %d\n'%(name,32768+len(data))
            data+=bytes(addresses)
        else:h+=array(name,addresses)
    if '--card' in sys.argv:
        # The video tables leave just 16 bytes to the page boundary.
        # Put the 128 + 128 + 3 byte decoder here so each BLIT fits.
        from film import lut
        data+=bytes(-len(data)%256)
        h+='#define pixelLUT %d\n'%(32768+len(data))
        if '--resident' not in sys.argv:data+=lut()
    blocks=[]
    samples=[]
    for track in json.loads((OUT/'gt-audio.json').read_text())['tracks'][16:23 if '--card' in sys.argv else 37]:
        from card import cartridge_pcm
        source=cartridge_pcm(track) if '--card' in sys.argv else (OUT/track['name']/'gt.pcm').read_bytes()
        samples.append(32768+len(data))
        blocks.append(track['blocks'])
        source=source.ljust(32*track['blocks'],b' ')
        if track['name'].startswith('voice'):
            for k in range(0,len(source),4):
                a,b,c,d=source[k:k+4]
                assert (a|b|c|d)<64
                triple=(a|((d>>4)<<6),b|((d>>2&3)<<6),c|((d&3)<<6))
                assert (a,b,c,d)==(*(q&63 for q in triple),sum((q>>6)<<(4-2*j) for j,q in enumerate(triple)))
                data+=bytes(triple)
        else:data+=source
    return h+array('sampleData',samples,'unsigned')+array('blocks',blocks),data


def tables(bank=None):
    data=[(OUT/f'{n}.ram').read_bytes() for n in range(2,6)]
    m=data[0]
    h=''
    for name,p,q in [('animation',0x6300,0x6400),('body_map',0x70c6,0x70f0),
                     ('limits',0x6c6c,0x6c71),('reach',0x7300,0x745c)]:
        assert all(a[p:q]==m[p:q] for a in data),name
        # $7366..$7445 contains the Apple strike routine itself.
        # Only the two tables on either side are indexed on vCPU.
        if name=='reach' and '--resident' in sys.argv:
            h+=array('reach',m[p:p+52])+array('contacts',m[p+52:p+102])+array('fists',m[p+0x146:q])
        elif name=='animation' and '--resident' in sys.argv:
            # Separate the legs, displacement and arms so they fit into
            # row tails. The last two displacement indices overlap arms.
            h+=array(name,m[p:p+96])+array('travelMotion',m[p+96:p+192])+array('armMotion',m[p+190:q])
        else:h+=array(name,m[p:q])
    if '--resident' in sys.argv:
        for i,a in enumerate(data):
            h+=array(f'guards{i}',a[0xbfe1:0xbffe])
        h+='static const unsigned char * const guardSet[]={guards0,guards1,guards2,guards3};\n'
    else:h+=array('ai',b''.join(a[0xbfe1:0xbffe] for a in data))
    poses=json.loads((OUT/'native-poses.json').read_text())['poses']
    h+=array('upper_ids',[next((k for k,(lo,hi) in enumerate(poses) if lo==j),255) for j in range(42)])
    if '--resident' in sys.argv:
        # The fast dispatch in actor() accounts for all duplicate pairs.
        for j,(lo,hi) in enumerate(poses):
            if lo==22 or (lo==6 or 23<=lo<=33) and 25<=hi<=29:continue
            first=next(i for i,pose in enumerate(poses) if pose[0]==lo)
            assert j==first+4*((lo==34 or lo==35) and hi==31)
    else:h+=array('heads',[x for a in poses for x in a])
    controls=(OUT/'play-2/pad.bin').read_bytes()
    cuts=[(180,214)]+[(lo,hi) for _,s,lo,hi in json.loads((HERE/'entrances.json').read_bytes()) if s==2]
    codes=[0,1,128,192,136,132,2,72]
    keys=[codes.index(mask) for i,mask in enumerate(controls,1) if i>=9 and not any(lo<=i<=hi for lo,hi in cuts)]
    h+='#define CLIFF_INPUTS '+str(len(keys))+'\n'
    cuts=[(149,183)]+[(lo,hi) for _,s,lo,hi in json.loads((HERE/'entrances.json').read_bytes()) if s==3]
    keys.extend(codes.index(mask) for i,mask in enumerate((OUT/'play-3/pad.bin').read_bytes(),1)
                if i>=3 and not any(lo<=i<=hi for lo,hi in cuts))
    h+='#define GATE_INPUTS '+str(len(keys))+'\n'
    # The palace starts at the last gate tick and ends with the falcon.
    keys.extend(codes.index(mask) for mask in (OUT/'play-4/pad.bin').read_bytes()[6:])
    h+='#define PALACE_INPUTS '+str(len(keys))+'\n'
    # A three-bit button index and a five-bit run length. The first
    # stationary page is displayed before the first controller poll.
    assert len(keys)==4163 and keys[0]==0
    packed=bytearray()
    for key,run in groupby(keys[1:]):
        n=len(list(run))
        while n:
            count=min(32,n)
            packed.append(key+8*(count-1))
            n-=count
    assert [b&7 for b in packed for _ in range(1+(b>>3))]==keys[1:]
    if bank is None:h+=array('cliffKeys',packed)
    else:
        names=['.','R','L','AB','A','UA','DA','B','UB','DB']
        codes=[0,1,2,192,128,136,132,64,72,68]
        packed=bytearray()
        route=bytearray()
        for i,word in enumerate((HERE/'lesson.txt').read_text().split()):
            key,count=word.split('*')
            idx=names.index(key)
            n=int(count)
            if n<=0:raise ValueError(f"invalid lesson run {word}")
            route+=bytes([codes[idx]])*n
            if i==0:n-=1 # idle first page precedes the first pad poll
            while n:
                count=min(16,n)
                packed.append(idx+16*(count-1))
                n-=count
        assert bytes(codes[v&15] for v in packed for _ in range(1+(v>>4)))==route[1:] and route[0]==0
        if '--resident' in sys.argv:
            # Only normal pad combinations enter the game. Keep original
            # travel inputs, replace the fights and dangerous approaches.
            from demonstration import playback
            route=playback()
            packed.clear()
            for key,run in groupby(route[1:]):
                n=len(list(run))
                if not key and n==1 and packed and packed[-1]<128:
                    # A single key release is common between strikes.
                    packed[-1]|=128
                    continue
                while n:
                    count=min(8,n)
                    packed.append(codes.index(key)+16*(count-1))
                    n-=count
            assert b''.join(bytes([codes[v&15]])*(1+((v>>4)&7))+bytes(v>>7)
                            for v in packed)==route[1:]
            (OUT/'resident-pad.bin').write_bytes(route)
        else:
            (OUT/'lesson-pad.bin').write_bytes(route)
        h+='#define cliffKeys %d\n#define LESSON_RUNS %d\n'%(32768+len(bank),len(packed))
        bank+=packed
    h+=array('cliffButtons',codes)
    return h


def levels():
    data=bytearray()
    for size in [16368,20460]:
        for i in range(size//256+1+(size==16368)):
            q=lambda low: (63*(i*256+low)+size//2)//size
            k=next((j for j in range(1,256) if q(j)!=q(0)),0)
            data.extend([q(0) if k else q(0)-1,k])
    return data


def correction():
    lut=bytearray()
    for i in range(64):
        quant=lambda a: (a*63+8184)//16368
        a=i*256
        k=next((j for j in range(1,256) if quant(a+j)!=quant(a)),0)
        adjustment=((quant(a)-i)*256+(256-k if k else 0))&65535
        lut+=adjustment.to_bytes(2,'little')
    return lut


def compile_game(header,bank2,bank3,extra=()):
    resident='--resident' in sys.argv
    card='--card' in sys.argv
    if card:
        if resident:
            header+='#define CARD 1\n#define RESIDENT 1\n'
            card_bytes=bytearray()
        else:
            from card import pack
            sectors,sizes,card_bytes=pack()
            header+='#define CARD 1\n'+array('sectors',sectors,'unsigned')+array('sizes',sizes,'unsigned')
        from film import art
        if '--listen' not in sys.argv and not resident:
            # Keep the actual video table alongside the seven moving cels.
            # The first frame is just the live cliff and its health meter.
            header+='#define CLIMB %d\n'%(len(card_bytes)//512)
            card_bytes+=artwork.cliff_table.ljust(512,b'\0')
            climb=art(11,2,1,8)
            (OUT/'film-art-11.bin').write_bytes(climb)
            for j in range(1,8):
                frame=climb[j*19200:(j+1)*19200]
                rect=bytearray()
                for y in range(120):
                    row=frame[y*160:(y+1)*160]
                    base=climb[y*160:(y+1)*160]
                    if 58<=y<102:
                        assert row[:40]+row[72:]==base[:40]+base[72:]
                        rect+=row[40:72]
                    else:assert row==base
                card_bytes+=rect.ljust(1536,b'\0')
        else:header+='#define CLIMB 0\n'
        times=json.loads((OUT/'play-2/run.json').read_bytes())['times']
        v=[round((t[0]-times[0][0])*6250000/(1023000*104200)) for t in times[:8]]
        header+=array('climbHold',[b-a for a,b in zip(v,v[1:])])
        # Derive animation time from the original HGR switches. Keep the
        # first 25 intervals individually, then group by opponent and move.
        from check_cadence import original,apple_steps
        from statistics import mean
        times={}
        for scene in range(2,6):
            steps=apple_steps(scene)
            rows=original(scene)
            for (i,key,_),(j,other,_) in zip(rows,rows[1:]):
                if key==other and j==i+1:
                    times.setdefault(key[1:],[]).append(steps[i])
        landing=[apple_steps(2)[i] for i in range(9,34)]
        if resident:
            from check_cadence import flip_times,APPLE_HZ
            # While running the short footfall plays concurrently with
            # the pose. Retain its time. A shout stops the CPU separately.
            def duration(s,p):
                t=flip_times(s)
                silent=apple_steps(s).get(p,.17)
                if p==len(t):return silent
                whole=(t[p]-t[p-1])/APPLE_HZ
                return whole if whole-silent<.04 else silent
            landing=[duration(2,i) for i in range(9,34)]
            stride=bytearray()
            for s in range(2,6):
                state=(OUT/f'play-{s}/actors.bin').read_bytes()
                pages=[p for p,*_ in original(s)] if s<5 else range(1061,1097)
                # Carry fractional time through each continuous run.
                # Record the original flip intervals INCLUDING audio.
                # The game clock keeps counting while the speaker stalls.
                previous=total=deadline=0
                t=flip_times(s)
                for p in pages:
                    if s==2 and p<34:continue
                    if not any(34<=state[(p-1)*256+x]<=40 for x in (96,112)):continue
                    if p!=previous+1:total=deadline=0
                    previous=p
                    if p==len(t) or (s==2 and p==179):
                        # An overlay switch is not an animation hold.
                        # Time its exit pose as the preceding stride.
                        delta=t[p-1]-t[p-2]
                    else:delta=t[p]-t[p-1]
                    total+=delta
                    limit=(total*6250000+APPLE_HZ*104200-1)//(APPLE_HZ*104200)
                    assert 0<limit-deadline<125,(s,p,limit-deadline)
                    stride.append(limit-deadline)
                    deadline=limit
            assert len(stride)==604,len(stride)
        header+=array('landingPace',[round(31250*t) for t in landing],'unsigned')
        for name,action,default in [('duel','duel',.196),('fall','down',.19),('walk','travel',.17),('door','door',.21)]:
            values=[round(31250*mean(times.get((i,action),[default]))) for i in (range(12,16) if name=='door' else range(18))]
            if resident and name in ('walk','door'):
                # In manual play keep nonblocking footstep time too.
                for j in range(len(values)):
                    i=j+(12 if name=='door' else 0)
                    samples=[duration(s,p) for s in (2,3,4)
                             for p,(_,n,k),_ in original(s)
                             if n==i and k==action and p<len(flip_times(s))
                             and duration(s,p)<.4]
                    if samples:values[j]=max(values[j],round(31250*mean(samples)))
            assert min(values)>0 and max(values)<32000,values
            header+=array(name+'Pace',values,'unsigned')
        header+='#define FILM %d\n'%(len(card_bytes)//512)
        program,starts,cache=b'',{},{}
    else:program,starts,cache=encode()
    args=[]
    idx=[]
    for j in range(40):
        idx.append(len(args))
        args+=cache.get(j,[])+[0]
    if not card:
        header+=array('preloads',args,'unsigned')+array('loadpos',idx,'unsigned')
        header+=array('scores',[starts.get(i,0) for i in range(40)],'unsigned')
    if card:
        # DEMO PLAY, one 32-dot gold-on-black line per screen row.
        glyphs={'D':[6,5,5,5,6],'E':[7,4,6,4,7],'M':[5,7,7,5,5],
                'O':[7,5,5,5,7],'P':[6,5,6,4,4],'L':[4,4,4,4,7],
                'A':[2,5,7,5,5],'Y':[5,5,2,2,2]}
        glyphs['B']=[6,5,6,5,6]
        banner=bytearray(320)
        for x,c in [(14,'A'),(23,'B')]:
            for y,bits in enumerate(glyphs[c]):
                for i in range(3):
                    if bits&(4>>i):banner[y*64+x+i]=63
        for j,c in enumerate('DEMOPLAY'):
            for y,bits in enumerate(glyphs[c]):
                for x in range(3):
                    if bits&(4>>x):banner[y*64+32+j*4+(j>=4)+x]=15
        if resident:
            assert len(bank3)<=0x7900 and len(stride)<=0x7ec0-0x7900
            header+='#define RUN_PACE 0xf900\n#define RUN_COUNT %d\n'%len(stride)
            bank3=bank3.ljust(0x7900,b'\0')+stride
        assert len(bank3)<=0x7ec0
        bank3=bank3.ljust(0x7ec0,b'\0')+banner
    header+='#define AUDITION %d\n'%(int(sys.argv[-1])+1 if '--listen' in sys.argv else 0)
    area=program.ljust(8192,b'\0')+levels()+bytes(32-j//4 for j in range(128))+correction()
    name='karateka-listen' if '--listen' in sys.argv else 'karateka'
    if resident:name+=''
    elif card:name+='-sd'
    elif '--candidate' in sys.argv:name+='-m2'
    tools=runpy.run_path(str(ROOT/'scripts/build.py'))
    cc=tools['GLCC']/'lib/gigatron-lcc/glcc'
    overlay=(ROOT/'games/block-shooter/game.ovl').read_text()
    overlay+='\nsegments[-1:] = [(0xdc0,0x8240,None,None,0),(0xd00,0x9000,None,None,7),(0x3300,0x9d00,None,None,0),(0x2300,0xd000,None,None,7),(0xcfc,0xf300,None,None,0)]\n'
    if card:overlay=overlay.replace('(0x2300,0xd000,None,None,7),(0xcfc,0xf300,None,None,0)','(0x500,0xd000,None,None,7),(0xb00,0xd500,None,None,0),(0x600,0xe000,None,None,7),(0x19fc,0xe600,None,None,0)')
    if card:
        # The last 96 bytes of every 160-pixel floor template are never
        # scanned, decoded or touched by the cliff pan. Use them for data.
        overlay=overlay.replace('(0xd00,0x9000,None,None,7)', '(0x60,0x90a0,0x100,0x9d00,1)')
    if resident:
        # GLCC's default top leaves only four bytes for the stack.
        # Reserve the complete measured high-water area on every link.
        # Health templates and the scroll table never touch this tail.
        overlay=overlay.replace('(0x500,0xd000,None,None,7)', '(0x4a0,0xd000,None,None,7),(0x60,0xd4a0,None,None,1)')
        overlay=overlay.replace('(0x19fc,0xe600','(0x1960,0xe600')
        # The last two row tails can hold short routines as well as data.
        overlay=overlay.replace('(0x60,0x90a0,0x100,0x9d00,1)',
            '(0x60,0x90a0,0x100,0x9c00,1),(0x60,0x9ca0,None,None,0)')
        overlay=overlay.replace('(0x60,0xd4a0,None,None,1)','(0x60,0xd4a0,None,None,0)')
        from resident import assets
        header+=assets(bank2)
        # Bank 2 ends at $f800. Put timing in the unused actor tail.
        assert not any(bank2[0x7400:0x74a0]), 'boot scanline overwritten'
    print('bank 2',len(bank2))
    assert len(bank2)<=(30720 if resident else 15360 if card else 32768) and len(bank3)<=32768
    with tempfile.TemporaryDirectory(dir=OUT) as tmp:
        work=Path(tmp)
        (work/'native.ovl').write_text(overlay)
        (work/'assets.h').write_text(header)
        sources=['game.c','display.s','memory.s' if resident else 'card.s' if card else 'pulse.s',*extra]
        for f in (*sources,'memory.h','film.h','card.h','motion.h','combat.h','reaction.h','world.h'):
            if (HERE/f).exists():shutil.copyfile(HERE/f,work/f)
        if resident:
            asm=work/'display.s'
            body=asm.read_text().replace("LD(R14);BNE('.voice')", "")
            asm.write_text(body[:body.index("        label('.voice')")]+body[body.index("        label('.blank')"):])
        compile=tools['compile_gt1']
        compile.__globals__['BUILD']=work
        compile(cc,work,name,'native.ovl',sources)
        gt=work/(name+'.gt1')
        data=gt.read_bytes()
        pos=0
        # A zero-page segment is legal at the very start of a GT1.
        while pos==0 or data[pos]:
            addr=int.from_bytes(data[pos:pos+2],'big')
            size=data[pos+2] or 256
            assert not (2048<=addr<32768)
            pos+=3+size
        assert pos==len(data)-3
        pages=b''.join(bytes([(8+i//256 if i<30720 else 144+(i-30720)//256),0,len(bank2[i:i+256])%256])+bank2[i:i+256]
                       for i in range(0,len(bank2),256))
        if card:area=b''
        pages+=b''.join(bytes([BASE//256+i//256,0,len(area[i:i+256])%256])+area[i:i+256]
                        for i in range(0,len(area),256))
        if resident:
            # Install a black video table as part of the GT1 load itself,
            # before ROM dispatch or the first instruction of main().
            assert not any(bank2[0x7400:0x74a0])
            pages+=bytes((1,0,240))+bytes((124,0))*120
        data=data[:pos]+pages+data[pos:]
        sprites=bank3.ljust(32768,b'\0')
        if resident:
            from standard import build as standard_gt1
            data,unpacked,streams=standard_gt1(data,sprites,cc.parent)
        else:
            data+=b'GTB3'+sprites
        gt.write_bytes(data)
        side=work/(gt.name+'.map.json')
        meta=json.loads(side.read_text())
        meta['sha256']=hashlib.sha256(data).hexdigest()
        if resident:
            meta['storage']='ram'
            meta['unpacked']=unpacked
            meta['gt1z']=streams
            meta['fragments'].append(dict(name='zp',module='world.h',kind='BSS',start=0xd000,end=0xd100))
        if card and '--listen' not in sys.argv:
            # __near byte operations encode a single address byte. Refuse
            # a linker layout that spills hot state into ordinary RAM.
            layout={f['name']:f for f in meta['fragments']}
            for key in ('working','valid','video_ticks','stage','state','front',
                        'screen','ready','shown','quick','playing','phase','tune'):
                f=layout[key]
                assert 0x36<=f['start']<f['end']<=0x80,(key,f)
            # park_sky() borrows only the first 160 bytes of these pages,
            # after tick() and before the next action. Fail closed if GLCC
            # ever moves live code or tables into that span.
            idle=set("reaction regenerate reset_man start_encounter new_game gate hawk controller "
                     "page swap_table player_input cliff_scroll next_cliff_guard pursue tick".split())
            # keep_coast() borrows 19 pages between tick and present.
            # Check the entire span, including any link-time filler.
            for item in meta['fragments']:
                for page in range(0x9d,0xb0 if resident else 0xb4):
                    if item['start']<page*256+160 and item['end']>page*256:
                        assert item['name'] in idle or (resident and item['name']=='slide_gate'), ('live skyline overlay',item)
            if not resident:
                from film import build
                image=work/'karateka.vhd'
                image.write_bytes(card_bytes)
                build(meta,image)
                meta['sd_sha256']=hashlib.sha256(image.read_bytes()).hexdigest()
                image.replace(OUT.parent/image.name)
        elif card:
            (OUT.parent/'karateka-listen.vhd').write_bytes(card_bytes)
        side.write_text(json.dumps(meta,indent=2))
        side.replace(OUT.parent/side.name)
        gt.replace(OUT.parent/gt.name)
        print(name,len(data),'bytes',meta['sha256'])


if __name__=='__main__':
    if not {'--resident','--card','--listen'}.intersection(sys.argv):sys.argv.append('--resident')
    if '--card' not in sys.argv:sys.argv.insert(1,'--card')
    if '--art' in sys.argv:subprocess.run(['node',HERE/'native_art.mjs'],check=True)
    h,b=artwork()
    if '--resident' in sys.argv:
        from resident import actors
        compile_game(h+tables(b),b,actors())
    else:compile_game(h+tables(b),b,pack_actors())
