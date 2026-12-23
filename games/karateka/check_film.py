"""Check the native scanout from the red title to the first live battle."""
import argparse
import hashlib
import itertools
import json
import sys
from functools import lru_cache
from pathlib import Path

import numpy as np

sys.path.insert(0,str(Path(__file__).resolve().parent))
from check_transitions import check_climb,check_first_kiai
from lettering import story_frame

D=Path(__file__).resolve().parents[2]/'build/karateka'
web=D/'web/pair'
story_frame=lru_cache(None)(story_frame)
# These scan.mjs routes tap A on the title and again during the story.
# idle-demo then leaves the controller alone in the live arena.
MANUAL_STORY={'lesson','input','mixed','scroll','edges','chord-test','idle-demo',
              'quick','serial','pad','route-pins'}

def load(name,trial=False):
    folder=D/'trial' if trial else web
    log=json.loads((folder/(name+'.json')).read_bytes())
    for key,file in [('hash','karateka-sd.gt1'),('sdHash','karateka.vhd')]:
        assert log[key]==hashlib.sha256((D.parent/file).read_bytes()).hexdigest(),(name,'stale',file)
    images=np.memmap(folder/(name+'.bin'),mode='r',dtype='u1').reshape(-1,120,160)
    assert len(images)==log['images'],(name,'incomplete capture')
    return log,images

def check_story(name,story):
    pages=[n for n,_ in itertools.groupby(s['opening'] for s in story)]
    positions=[s['scroll'] for s in story if 9<=s['opening']<=228]
    moves=[j-i for i,j in zip(positions,positions[1:])]
    assert moves and max(map(abs,moves))<=1,(name,'story skips a row')
    title=sum(s['opening']==6 for s in story)
    if name in MANUAL_STORY:
        assert 0<title<300 and pages[:2]==[6,73] and positions[0]==101,(name,title,pages[:2])
        if name=='scroll':
            runs=[(k,len(list(v))) for k,v in itertools.groupby(moves)]
            assert (1,72) in runs and (-1,95) in runs,runs
        else:
            assert pages==[6,73] and set(positions)=={101},(name,pages)
    else:
        assert title==300,(name,'title refreshes',title)
        assert pages==list(range(6,229)),(name,'story pages',pages)
        assert list(dict.fromkeys(positions))==list(range(349)) and -1 not in moves
    print(name,'title',title,'story',len(positions),'forward',moves.count(1),'reverse',moves.count(-1))

def check(name,log,images):
    scans=log['scans']
    assert log['commits'] and not log['stats']['dacErrors'],(name,'incomplete game or bad audio')
    start=log['commits'][0]['v']
    intro=scans[:start]
    assert all(s['n']==0 and s['v']==i for i,s in enumerate(intro))
    assert all(b['t']-a['t']==104200 for a,b in zip(intro,intro[1:])),(name,'missing refresh')
    assert not any(s['screen']==15 and s['opening']>344 for s in intro),(name,'prerecorded combat')
    groups=[(k,list(v)) for k,v in itertools.groupby((s for s in intro if s['ready']),key=lambda s:s['screen'])]
    assert [k for k,_ in groups]==[15,14,15,11,1],(name,'intro order',[k for k,_ in groups])
    story,castle,drama,climb,handoff=[rows for _,rows in groups]
    for scene,rows in groups:
        assert rows[-1]['v']-rows[0]['v']+1==len(rows),(name,'interrupted scene',scene)
    assert all(6<=s['opening']<=228 for s in story)
    check_story(name,story)
    assert len(castle)>=215 and all(s['opening']==1 for s in castle)
    pages=[(n,len(list(rows))) for n,rows in itertools.groupby(drama,key=lambda s:s['opening'])]
    assert [n for n,_ in pages]==list(range(229,345))
    holds={n:ticks for n,ticks,*_ in json.loads((D/'film.json').read_bytes())}
    for n,count in pages:
        assert count>=holds[n],(name,'shortened cutscene page',n,count,holds[n])
    assert castle[-1]['v']<drama[0]['v']<=drama[-1]['v']<climb[0]['v']<handoff[0]['v']
    art=np.memmap(D/'film-art-15.bin',mode='r',dtype='u1').reshape(-1,120,160)
    tower=(web/'play-1.bin').read_bytes()
    for s in story+castle+drama:
        n=s['opening']
        if s['screen']==14:
            expected=tower
        elif 9<=n<=228:
            p=s['scroll']
            assert 0<=p<=348 and n==9+(218+p*219)//348,(name,n,p)
            expected=story_frame(p)
        else:
            expected=art[n-1].tobytes()
        assert images[s['image']].tobytes()==expected and not s['different'],(name,s['v'],n)
        assert s['lit']==(5 if any(expected) else 0),(name,s['v'],'Mode 2',n)
    # The tower plays the opening theme once. Page 233 remains visible
    # without repeating that theme. The climb ends on the silent 20 cue.
    expected=[(14,1,0),(14,1,20),
              (15,236,6),(15,320,16),(15,321,7),(15,329,1),(15,342,5),
              (11,8,2),(11,8,20)]
    cues=[e for e in log['audio'] if e['n']==0]
    actual=[]
    for e in cues:
        s=intro[e['v']]
        assert s['ready']==1 and s['screen']==e['screen'],(name,e)
        assert e['lines']==e['target'] and not e['bad'] and e['end']<=log['commits'][0]['t'],(name,e)
        actual.append((e['screen'],s['opening'],e['id']))
    assert actual==expected,(name,'intro cues',actual)
    assert cues[-1]['lines']==204 and cues[-1]['end']<=handoff[0]['t']
    check_climb(log,images,name)
    print(name,'tower',len(castle),'Akuma',len(drama),'scans, pages 229..344, intro cues OK')
    if name=='scroll' and len(log['commits'])==6:
        # The scroll test explicitly stops after the first footstep.
        assert [(e['n'],e['id']) for e in log['audio'] if e['n']]==[(5,22)]
        return
    return check_first_kiai(log,name)

if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('name',nargs='?',default='verified')
    parser.add_argument('--trial',action='store_true')
    args=parser.parse_args()
    check(args.name,*load(args.name,args.trial))
