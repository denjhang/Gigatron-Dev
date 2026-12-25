"""Pair the existing Apple II browser capture with the GT browser scanout."""
import argparse
import csv
import gzip
import hashlib
import json
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw

from check_browser_video import session_directory
from check_cadence import original,flip_times
from check_scan import ROOT,BLACK
from disk import OUT
from demonstration import travel
from portal import POSTS

def verify(apple,folder):
    records=json.loads((ROOT/'actions.json').read_bytes())
    with (apple/'apple-export/browser/frames.csv').open() as file:
        pages={(int(e['scene']),int(e['page'])):e for e in csv.DictReader(file)
               if e['loop']=='1' and e['loading']=='0' and e['scene'] in ('2','3','4')}
    route={}
    lesson=travel()
    for stage,start in ((2,1),(3,1956),(4,3187)):
        raw=np.fromfile(OUT/f'play-{stage}/actors.bin','u1').reshape(-1,256)
        shots=[pages[stage,j] for j in range(1,len(raw)+1)]
        fields=[96,97,98,112,113,114]
        np.testing.assert_array_equal(raw[:,fields],
            [[int(s['zp_%02x'%k]) for k in fields] for s in shots])
        np.testing.assert_array_equal(np.diff(flip_times(stage)),np.diff([int(s['cycles']) for s in shots]))
        for n,(page,_,_) in enumerate(original(stage),start):
            if n in lesson:route[lesson[n]]=stage,page
    print('Verified pose fields and clock deltas of',len(pages),'Apple browser frames')
    rows=json.loads((ROOT/'scan-report.json').read_text())
    assert rows['session']==folder.name
    matched={int(a):i for a,i in rows['matched'].items()}
    events=[json.loads(line) for line in (folder/'frames.jsonl').read_bytes().splitlines()]
    scans=[json.loads(line) for line in (ROOT/('scan-'+folder.name+'.jsonl')).read_bytes().splitlines()]
    def gt(i):
        with Image.open(folder/events[i]['file']) as im:
            return np.array(im)[::4,::4,:3]
    def source(stage,page):
        e=pages[stage,page]
        ptr=int(e['offset'])+0xc000
        path=apple/'apple-browser'/('%05d.gz'%int(e['chunk']))
        with gzip.open(path,'rb') as file:
            file.seek(ptr)
            data=file.read(560*192*4)
        assert hashlib.sha256(data).hexdigest()==e['rgba_sha256']
        return Image.frombytes('RGBA',(560,192),data).convert('RGB')
    def paired(actions,name):
        actions=[lesson[n] if n>0 else n for n in actions]
        board=Image.new('RGB',(1080,416*len(actions)),'#141820')
        draw=ImageDraw.Draw(board)
        for j,n in enumerate(actions):
            if n not in matched:return
            stage,p=route[n]
            raw=gt(matched[n])
            draw.text((8,416*j+4),f'APPLE II   {stage} / {p}',fill='#f9ce84')
            draw.text((588,416*j+4),f'GT   CANVAS {matched[n]}',fill='#f9ce84')
            board.paste(source(stage,p).resize((560,384),Image.Resampling.NEAREST),(8,j*416+21))
            board.paste(Image.fromarray(raw).resize((480,360),Image.Resampling.NEAREST),(588,j*416+33))
        board.save(ROOT/(name+'.png'))
    paired([1,6,10,14,15,18],'landing-pair')
    paired([164,166,168,170,171,172],'courtyard-pair')
    paired([1948,1950,1952,1953,1954,1955],'exit-pair')
    # Keep the two prison shots between the exit and red-door entrance.
    cut=next(i for i in range(matched[lesson[1955]]+1,len(scans)) if scans[i][2]==BLACK)
    for i in (1,2):
        route[-100+i]=3,i
        matched[-100+i]=cut+i
    paired([1955,-99,-98,1956,1957,1958],'red-entry')
    # Look up the actual door break counter, independent of the lesson.
    raw=np.fromfile(OUT/'play-4/actors.bin','u1').reshape(-1,256)
    breaks=np.flatnonzero(np.diff(raw[:,0xc5])==1)+1
    kicks=[i for i in range(1,len(records)) if records[i]['doors']>records[i-1]['doors']]
    assert len(kicks)==len(breaks)==4
    for n,(a,b) in enumerate(zip(breaks,kicks)):
        assert [*raw[a,96:99],raw[a,107]]==[*records[b]['actors'][:3],records[b]['strike']]==[3,3,29,1]
        route[-120+n]=4,int(a+1)
        matched[-120+n]=matched[b+1]
    paired([-120,-119,-118,-117],'door-kicks')
    # A compact contact sheet keeps the two cuts and the first live
    # red-door pose visible together without scaling one side to fit.
    board=Image.new('RGB',(4*328,2*274),'#151a22')
    draw=ImageDraw.Draw(board)
    for j,n in enumerate((lesson[1955],-99,lesson[1956],lesson[1958])):
        x=4+328*j
        sc,p=route[n]
        draw.text((x,7),f'APPLE II     {sc} / {p}',fill='#ffce80')
        board.paste(source(sc,p).resize((320,220),Image.Resampling.BOX),(x,26))
        draw.text((x,270),f'GIGATRON     CANVAS {matched[n]}',fill='#9cd9ff')
        board.paste(Image.fromarray(gt(matched[n])).resize((320,240),0),(x,290))
    board.save(ROOT/'entry-overview.png')
    # Use submitted browser frames for the indoor follow shot.
    first=next(i for i in range(matched[next(r['actions'] for r in records
        if r['enc']==8)-1]+1,len(scans)) if scans[i][2]==BLACK)+1
    board=Image.new('RGB',(3*328,270),'#151a22')
    draw=ImageDraw.Draw(board)
    for j,i in enumerate((first,first+8,first+17)):
        x=j*328+4
        draw.text((x,4),f'CANVAS {i}     {events[i]["clock"]:.3f}s',fill='#9cd9ff')
        board.paste(Image.fromarray(gt(i)).resize((320,240),0),(x,22))
    board.save(ROOT/'indoor-runner.png')
    paired([3175,3177,3179,3181,3183,3185],'grille-pair')
    paired([3518,3519,3520,3521,3522,3523],'palace-pair')
    if lesson[190] in matched:
        first=next(i for i in range(matched[lesson[190]]+1,len(scans)-1) if scans[i][2]==BLACK)+1
        for off in range(21):
            route[-21+off]=2,234+off
            matched[-21+off]=first+off
        paired([-21,-17,-13,-9,-5,-1],'guard-pair')
    # Detect the actual face, excluding the ochre trim and static spikes.
    # A face hidden by a post is not evidence of motion or of stalling.
    paths=[(152,171),(1946,1955),(3173,3186),(3477,3485),(3518,3522),
           (3706,3710),(3885,3889),(4299,4302),(4318,4322)]
    # The retreat to avoid the first palace door moves the crossing
    # one running pose later. Keep the whole original stride sequence.
    paths=[(lesson[lo],lesson[hi]) for lo,hi in paths]
    table=[]
    board=Image.new('RGB',(7*246,len(paths)*140),'#141820')
    draw=ImageDraw.Draw(board)
    for row,(lo,hi) in enumerate(paths):
        if hi not in matched or len(scans)<matched[hi]+3:continue
        last=None
        for n in range(lo,hi+1):
            seq=matched[n]
            a=gt(seq)
            face=(a[59:69]//85 @ [1,4,16])==7
            if hi<=lesson[1955]:
                # The front bevel of each upright shares the skin colour.
                # Use the material profile, including the second lit dot.
                for left,_,wood in POSTS:
                    face[:,left:left+len(wood)] &= np.frombuffer(wood,'u1')!=7
            if hi==lesson[3186]:face[:,[117,121,126]]=False
            _,x=np.where(face)
            xpos=int(x.min()) if len(x) else None
            table.append([n,seq,records[n-1]['room'],records[n-1]['p'],records[n-1]['actors'][0],xpos])
            if xpos is not None:
                if last is not None:assert xpos>last,(lo,hi,n,last,xpos)
                last=xpos
        if hi in (lesson[171],lesson[1955]):
            # The last pose is already outside the post. The cue may
            # hold the empty yard, never a clipped sprite at the edge.
            assert not (gt(matched[hi])[58:96,151:]==255).all(axis=2).any()
        # Last five positions, the black transition and the next room.
        cut=next(i for i in range(matched[hi]+1,len(scans)) if scans[i][2]==BLACK)
        assert cut==matched[hi]+1,(hi,cut,matched[hi])
        showing=[matched[i] for i in range(hi-4,hi+1)]+[cut,cut+1]
        for j,i in enumerate(showing):
            tile=Image.fromarray(gt(i)[47:107,(0 if j==6 else 40):(120 if j==6 else 160)]).resize((240,120),Image.Resampling.NEAREST)
            x,y=246*j,140*row
            draw.text((x+4,y+2),f'Canvas {i}    {events[i]["clock"]:.3f}s',fill='white')
            board.paste(tile,(x,y+17))
    board.save(ROOT/'portal-scans.png')
    with (ROOT/'portals.csv').open('w',newline='') as out:
        w=csv.writer(out)
        w.writerow(['action','canvas','room','apple_column','pose','visible_face_x'])
        w.writerows(table)
    print('Gate poses',len(table))

if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('session')
    parser.add_argument('--apple',type=Path,default=OUT)
    a=parser.parse_args()
    verify(a.apple,session_directory(a.session))
