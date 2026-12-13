"""Exercise album budgets with synthetic file sizes, without opening the music collection."""
from pathlib import Path
from tempfile import TemporaryDirectory
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]/'scripts'))
from catalog import plan_volumes

with TemporaryDirectory() as temp:
    base = Path(temp)
    pt3 = [base/'artist'/'2000'/f'{i}.pt3' for i in range(4)]
    pt3[0].parent.mkdir(parents=True)
    for f in pt3:
        f.write_bytes(b'ProTracker 3.5')
    pt2 = base/'pt2'/'2000'/'a.pt3'
    stc = base/'stc'/'2000'/'b.pt3'
    psg = base/'artist'/'2000'/'log.psg'
    sizes = dict.fromkeys([*pt3,pt2,stc,psg], 3000)
    groups = {(False,1): pt3, '.pt2':[pt2], '.stc':[stc]}
    volumes, logs = plan_volumes(groups,[psg],sizes)
    assert len(volumes)==1 and set(volumes[0])==set(sizes) and not logs
    volumes, logs = plan_volumes(groups,[psg],{**sizes,psg:25000})
    assert logs==[psg] and len(volumes)==1
    volumes, logs = plan_volumes({'.pt2':[pt2],'.stc':[stc]},[psg],sizes)
    assert volumes==[[pt2],[stc]] and logs==[psg]
    volumes, logs = plan_volumes({(False,1):pt3[:1],'.pt2':[pt2]},[],sizes)
    assert len(volumes)==2
    volumes, logs = plan_volumes({(False,1):pt3}, [psg,base/'other.psg'],
                                 {**sizes,base/'other.psg':100})
    assert len(logs)==1 and len(volumes[0])==5
    print('Catalog planning OK')
