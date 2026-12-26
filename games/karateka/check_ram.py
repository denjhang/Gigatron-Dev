"""Verify the RAM build against unmodified runjs Canvas and offline WebAudio."""
import json
import hashlib
import sys

import numpy as np
from PIL import Image

from check_browser_video import session_directory, load_frame
from disk import OUT, HERE
from portal import leaf
from scenery import draw
from check_runs import runs,check_guard
from demonstration import playback,travel
TOTAL=len(playback())

ROOT = OUT/'ram-test'


def raster(path):
    with Image.open(path) as im:
        return (np.array(im.convert('RGB'))[::4,::4]//85) @ [1,4,16]


def canvas_hash(path):
    with Image.open(path) as im:
        rgba=np.array(im.convert('RGBA'))
    rgba[1::2,:,:3]=0
    return hashlib.sha256(rgba.tobytes()).hexdigest()


def check_capture(folder):
    page = json.loads((folder/'events.jsonl').read_text().splitlines()[0])
    assert page['sink']=='OfflineAudioContext' and page['url'].endswith('karateka.gt1&sd=0')
    records = (folder/'frames.jsonl').read_bytes().splitlines()
    # A repeated image may be submitted at several points during the game.
    seen = {}
    for data in records:
        event=json.loads(data)
        seen.setdefault(event['rgbaSha256'],[]).append(event)
    return seen


def check():
    build=hashlib.sha256((OUT.parent/'karateka.gt1').read_bytes()).hexdigest()
    assert build==(ROOT/'build.txt').read_text()
    log=json.loads((ROOT/'trace.json').read_bytes())
    assert log[-1]['actions']==TOTAL and log[-1]['sc']==15 and log[-1]['op']==6
    assert any(r['play']==15 and r['sc']==6 for r in log)
    # Sample each submitted action once. The pre-flip room register can
    # already refer to the next arena at the end of an action.
    live={}
    cuts={}
    for r in log:
        if not r['ready']: continue
        if r['sc'] in (1,2,3,4):
            live.setdefault(r['actions'],r)
        if 16<=r['sc']<=22 and r['op']:
            cuts.setdefault((r['sc'],r['op']),r)
    # At two room boundaries the display counter advances and ready
    # falls in the same scan. Count those commits from shown, not ready.
    assert set(range(1,TOTAL+1)) <= {r['actions'] for r in log if 1<=r['sc']<=4}
    assert len({live[i]['ridge'] for i in range(1,15) if i in live})==1
    assert len({r['pan'] for r in log if 1<=r['actions']<=14})>=7
    assert len({live[i]['ridge'] for i in range(15,23)})==1
    assert len({live[i]['posts'][0] for i in range(15,23)})==8
    assert len({r['pan'] for r in live.values() if r['room']==3})>20
    for room in (3,4,13):
        image=np.array(list(map(list,draw([bytes(160)]*120,room))))
        assert np.array_equal(image[36:95,:10],image[36:95,150:][:,::-1])
    view=raster(ROOT/'15-320-0.png')
    for u in range(8):
        top=57+u//3
        sill=104-(u+1)//2
        assert all(view[y,15+u]==leaf(u,y,top,sill) for y in range(top,sill+1))
    runs()
    from check_showcase import audit
    audit()
    samples=[]
    for sc,_,lo,hi in json.loads((HERE/'entrances.json').read_bytes()):
        rows=[cuts[sc,k] for k in range(1,hi-lo+2)]
        assert rows[-1]['j']-rows[0]['j']<300
        start=None
        for r in rows:
            op=r['op']
            png=ROOT/f"{sc}-{op}-{r['actions']}.png"
            image=raster(png)
            check_guard(sc,op,image)
            x=16+2*(op-1)
            if sc in (20,21):
                # Scroll roof, gate, threshold and window at the same
                # rate. Test every pixel, including the last two poses
                # where the window save area used to bleed into the wall.
                base=np.array(list(map(list,draw([bytes(160)]*120,18))))
                for j in range(x,100,64):
                    base[30:48,j:j+3]=0
                    base[30:48,j+3]=63
                dx=x-16
                base[:,103+dx:]=base[:,103:160-dx].copy()
                base[:,103:103+dx]=base[:,:dx]
                # Mask only the actual opaque actor pixels, not its box.
                from check_runs import poses,states
                src=states(3)[lo+op-2]
                pose=poses()[src[62]+1,src[112],src[113]]
                yy,xx=np.nonzero(pose[58:96])
                off=min(148-max(94,xx.max()),max(2-xx.min(),(src[114]-22)*4))
                base[58+yy,xx+off]=pose[58+yy,xx]
                base[96,75+off:95+off]=0
                np.testing.assert_array_equal(image[9:111],base[9:111],err_msg=f'{sc} / {op}')
            else:
                if start is None:start=image.copy()
                np.testing.assert_array_equal(image[31:50,:110],start[31:50,:110])
                if sc<20:
                    dx=2*(op-1)
                    # The torii moves with the rail at two dots per pose.
                    np.testing.assert_array_equal(image[11:50,110+dx:],start[11:50,110:160-dx])
                    assert (image[11:50,110:110+dx]==56).all()
                    np.testing.assert_array_equal(image[97:102,110+dx:],start[97:102,110:160-dx])
                assert (image[50,x:x+4]==0).all() and image[50,x-1]==63,(sc,op,'rail')
            assert np.count_nonzero(image[114:119]==56)>0
            samples.append(png)
    print('GT1',build,'commits',log[-1]['actions'],'guard poses',len(samples),flush=True)
    return samples,log


def check_cell(folder,seen,frames,hits,records,log):
    """The door state determines the palette throughout the rescue."""
    def shot(sc,op):
        row=next(r for r in log if r['ready'] and r['sc']==sc and r['op']==op)
        sample=ROOT/f"{sc}-{op}-{row['actions']}.png"
        # The seated pose recurs in two cutaways. Test each at its own cut.
        seq=hits.get(row['actions'],-1)
        event=next(e for e in seen[canvas_hash(sample)] if e['seq']>seq)
        return event['seq'],load_frame(folder,event)[1]

    before,lit=shot(15,319)
    after,dark=shot(15,320)
    assert after==before+1,'partial scan while latching the door'
    assert not lit[99,15:23].any()
    assert (lit[86:90,16:22]==56).sum()==0
    assert (dark[86:90,16:22]==56).all()
    shots=[(before,lit),(after,dark),shot(15,343)]
    shots.extend(shot(sc,op) for sc,count in ((8,2),(9,6)) for op in range(1,count+1))
    for seq,cell in shots:
        opened=seq==before
        for y in range(106,114):
            ink=np.flatnonzero(cell[y])
            assert len(ink)>20 and (cell[y,ink[0]:ink[-1]+1]==(36 if opened else 21)).all()
        assert cell[99,150]==(56 if opened else 16)
        for x,y in ((125,83),(158,91)):
            assert all(cell[y+i,x-i]==(58 if opened else 21) for i in range(6))
    # Check the first playable room frame as well as the wider reunion shot.
    entry=next(r['actions'] for r in records if r['room']==14)
    seq=hits[entry]
    _,room=load_frame(folder,frames[seq])
    reunion,ending=shot(5,1)
    for view in (room,ending):
        assert (view[102:110]==36).all()
        assert (view[83:86,154:]==56).all()
    print('Cell palette at latch, entry and reunion',before,after,seq,reunion)


def check_art(folder,seen,hits,log):
    """Use the actual scanned frames for mirrors, the coast and the gate."""
    from PIL import ImageDraw
    board=Image.new('RGB',(976,1200),'#141820')
    draw=ImageDraw.Draw(board)
    entries=[]
    for sc,op in ((15,233),(7,1),(10,1)):
        row=next(r for r in log if r['ready'] and r['sc']==sc and r['op']==op)
        name=ROOT/f"{sc}-{op}-{row['actions']}.png"
        image=raster(name)
        np.testing.assert_array_equal(image[51:113,:30],image[51:113,130:][:,::-1])
        # More than one shot can have identical opening poses. Check
        # each appearance at its own time, after the corresponding cut.
        group=seen[canvas_hash(name)]
        entry=next(e for e in group if e['seq']>=hits.get(row['actions'],0))
        entries.append((entry,'Palace' if sc==15 else 'Guard summons'))
    frames=list(map(json.loads,(folder/'frames.jsonl').read_bytes().splitlines()))
    ledge=frames[hits[1]]
    _,pixels=load_frame(folder,ledge)
    edge=np.argmax(pixels[102:111]==42,axis=1)
    assert edge.tolist()==[32,33,35,37,39,41,43,45,47]
    assert not (pixels[49,56:106]==56).any()
    # Compare the pair of beams, not only a few orange pixels. Between
    # uprights, each column must show two bright faces with sky between.
    records=json.loads((ROOT/'actions.json').read_bytes())
    lesson=travel()
    _,yard=load_frame(folder,frames[hits[lesson[20]]])
    from check_portals import check_torii,check_snow
    check_torii(yard)
    check_snow(yard)
    check_cell(folder,seen,frames,hits,records,log)
    # The reversed tracking window is 48 dots wide. The same strip
    # must slide out of it without residue on any individual course.
    origin=lesson[172]
    for action in range(origin,origin+9):
        offset=records[action-1]['pan']
        _,view=load_frame(folder,frames[hits[action]])
        expected=np.full((39,50),56)
        if offset<48:
            expected[:,:48-offset]=yard[11:50,110:][:,::-1][:,offset:48]
        np.testing.assert_array_equal(view[11:50,:50],expected)
    entries=[(ledge,'Cliff and Fuji'),entries[1]]
    for op in (1,7,14,21):
        row=next(r for r in log if r['ready'] and r['sc']==16 and r['op']==op)
        name=ROOT/f"16-{op}-{row['actions']}.png"
        entries.append((seen[canvas_hash(name)][0],f'Guard   {op:02d} / 21'))
    for j,(event,title) in enumerate(entries):
        x,y=(j%2)*488+4,(j//2)*400+26
        draw.text((x+5,y-20),f"{title}    Canvas {event['seq']}    {event['clock']:.3f} s",fill='white')
        with Image.open(folder/event['file']) as image:
            pixels=np.asarray(image)[::4,::4,:3]
            board.paste(Image.fromarray(pixels).resize((480,360),Image.Resampling.NEAREST),(x,y))
    board.save(ROOT/'showcase.png')
    print('Browser art: 3 mirrored doors, 9 distinct lower cliff rows, solid summit base')

def check_steps(folder,hits):
    """Check movement sounds in actual Web Audio, including the two stops."""
    from check_runs import CUTS
    from check_scan import BLACK
    from check_cadence import original
    wave=np.memmap(folder/'audio.wav','<f4',mode='r',offset=44)
    frames=list(map(json.loads,(ROOT/('scan-'+folder.name+'.jsonl')).read_bytes().splitlines()))
    events=[]
    trace=json.loads((ROOT/'trace.json').read_bytes())
    step_ticks={}
    for row in trace:
        if 1<=row['sc']<=4 and row['play']>=0:
            step_ticks.setdefault(row['actions'],{}).setdefault(row['play'],row['j'])
    guard_offset=None
    def pulse(stage,page,kind,seq,trigger=None,lead=0):
        nonlocal guard_offset
        # The sink reports the end of each 16 ms batch. The oscillator
        # can start before or after the matching video scan completes.
        t=frames[seq][1]
        if trigger is None:
            a=round((t-.045)*48000)
            data=wave[a:a+5040]
        else:
            # Cutaway commands fire during a pose. Locate them on the CPU
            # clock, then require a real onset inside that same Canvas pose.
            a=round(t*48000)
            if kind!='guard':
                # Calibrate from the two actual cue starts in this pose.
                a+=round(lead*.016672*48000)
            # Canvas timestamps label an entire 768-sample batch.
            # Keep the independent CPU offset check to one sample.
            data=wave[a:round(frames[seq+1][1]*48000)+768]
        audible=np.flatnonzero(abs(data)>.01)
        assert len(audible)>=40,(stage,page,kind,seq,len(audible))
        onset=a+int(audible[0])
        if trigger is not None and kind=='guard':
            offset=onset-round(trigger*48000*104200/6250000)
            if guard_offset is None:guard_offset=offset
            assert abs(offset-guard_offset)<=1,(stage,page,offset,guard_offset)
        events.append([stage,page,kind,seq,round(onset/48000,6)])
    lesson=travel()
    for stage,base in [(2,1),(3,1956),(4,3187),(5,4299)]:
        pages=[p for p,*_ in original(stage)] if stage!=5 else range(1061,1097)
        audio=json.loads((OUT/f'play-{stage}/run.json').read_bytes())['events']
        foot={e[1] for e in audio if e[2]==0xc52}
        states=np.fromfile(OUT/f'play-{stage}/actors.bin','u1').reshape(-1,256)
        for i,p in enumerate(pages,base):
            if p in foot:
                action=lesson[i]
                # A door cue can precede a separately dispatched step.
                # Verify the actual step command, not the earlier sound.
                cues=step_ticks.get(action,{})
                cue=cues.get(22)
                pulse(stage,p,'run' if states[p-1,96]==36 else 'stop',hits[action],
                      cue, cue-min(cues.values()) if cue else 0)
    for sc,stage,lo,hi in CUTS:
        previous=next(r for r in trace
                      if r['sc']==sc and r['ready'] and r['op']==1)
        start=hits[previous['actions']]
        cut=next(i for i in range(start,len(frames)) if frames[i][2]==BLACK)
        audio=json.loads((OUT/f'play-{stage}/run.json').read_bytes())['events']
        # A periodic sample can repeat a still-active footstep. Keep its
        # onset, just as for the live player commands above.
        triggers={}
        for r in trace:
            if r['sc']==sc and r['ready'] and r['play']==21:
                triggers.setdefault(r['op'],r['j'])
        contacts=[e[1] for e in audio if e[2]==0xc4f and lo<=e[1]<=hi]
        assert sorted(triggers)==[p-lo+1 for p in contacts]
        for p in contacts:
            op=p-lo+1
            pulse(stage,p,'guard',cut+op,triggers[op])
    import csv
    from collections import Counter
    with (ROOT/'footsteps.csv').open('w',newline='') as out:
        w=csv.writer(out)
        w.writerow(['stage','page','event','canvas','signal_s'])
        w.writerows(sorted(events))
    print('Web Audio signals at source footfalls',dict(Counter(e[2] for e in events)))

def check_audio(folder,log):
    wave=np.memmap(folder/'audio.wav','<f4',mode='r',offset=44)
    bits=np.unpackbits(np.frombuffer((OUT/'0.ram').read_bytes()[0xe00:0xf00],'u1'))
    # The final bit is the neutral drain sample. Check every preceding
    # transition against the stored Apple bit sequence at the GT key.
    expected=(np.flatnonzero(np.diff(bits))+1)[:-1]*512/381*48000/7812.5
    calls=[r for i,r in enumerate(log) if 23<=r['play']<=36 and log[i-1]['play']!=r['play']]
    assert sum(r['play'] in (23,30) for r in calls)==40
    # Each corridor interception has an approach and a contact call.
    # The final falcon defeat uses the human shout instead of a squawk.
    actions=json.loads((ROOT/'actions.json').read_bytes())
    birds=[q for q in actions if q['bird']==1]
    assert [q['enc'] for q in birds]==[8,9,10]+[16]*5
    assert [q['actions'] for q in calls if q['play']==35]==[q['actions'] for q in birds[:-1]]
    approaches=[q for q in calls if q['play']==36]
    assert [q['enc'] for q in approaches]==[8,9,10]
    assert all(a['actions']<b['actions'] for a,b in zip(approaches,birds))
    assert len(calls)==40+len(approaches)+len(birds)-1
    # Use the first call for one clock offset. The browser's cold boot
    # includes ROM startup, whereas the native trace begins at GT1 load.
    def tick(r):
        return round(48000*r['j']*104200/6250000)
    first=tick(calls[0])
    offset=24000+int(np.flatnonzero(abs(wave[first+24000:first+72000])>.025)[0])
    errors=[]
    for r in calls:
        start=tick(r)+offset
        x=wave[start-480:start+17000]
        assert len(x)==17480 and np.isfinite(x).all()
        if r['play'] not in (23,30):
            # Hawk calls run at a different pitch. Test for signal only.
            assert np.count_nonzero(abs(x[:5800])>.015)>4000,r['j']
            continue
        onset=np.flatnonzero(abs(x)>.025)[0]
        assert abs(onset-480)<3,r['j']
        edges=np.flatnonzero(np.diff(x[onset:onset+16900]>0))+1
        assert len(edges)==len(expected),r['j']
        errors.append(float(abs(edges-expected).max()))
    assert max(errors)<7
    print(len(errors),'shouts, worst edge error',round(max(errors)/48,3),'ms,',
          len(calls)-len(errors),'other calls with signal')


if __name__=='__main__':
    samples,log=check()
    if len(sys.argv)>1:
        folder=session_directory(sys.argv[1])
        seen=check_capture(folder)
        matched=[]
        for name in samples:
            key=canvas_hash(name)
            if key in seen:
                event=seen[key][0]
                _,actual=load_frame(folder,event)
                assert np.array_equal(actual,raster(name))
                matched.append((name.name,event['seq']))
        print('browser matches',len(matched),'of',len(samples))
        print('missing',sorted(set(i.name for i in samples)-set(n for n,j in matched)))
        (ROOT/'browser.json').write_text(json.dumps(dict(session=folder.name,matched=matched),indent=2))
        assert len(matched)==len(samples)
        # One complete scan per guard pose. A previous version showed
        # the new threshold a frame before the roof and actor moved.
        for sc,_,lo,hi in json.loads((HERE/'entrances.json').read_bytes()):
            seq=[v for name,v in matched if name.startswith(f'{sc}-')]
            assert seq==list(range(seq[0],seq[0]+hi-lo+1)),(sc,seq)
        from check_scan import check as check_scan
        hits=check_scan(folder,complete=True)
        check_steps(folder,hits)
        check_art(folder,seen,hits,log)
        for sc,op,action in ([(15,i,0) for i in range(233,345)]+
                             [(5,5,TOTAL),(6,1,TOTAL),(15,6,TOTAL)]):
            name=ROOT/f'{sc}-{op}-{action}.png'
            assert canvas_hash(name) in seen,name
        assert len(seen[canvas_hash(ROOT/'15-6-0.png')])>=2
        check_audio(folder,log)
