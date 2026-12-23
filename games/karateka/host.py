"""Compile and play the same native rules at host speed for development."""
import os
import json
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
from native import HERE,OUT,tables,subprocess

cc=Path(os.environ.get('CC','D:/msys64/ucrt64/bin/gcc.exe'))
env=os.environ.copy()
env['PATH']=str(cc.parent)+os.pathsep+env['PATH']
exe=OUT/'native-host.exe'
(OUT/'assets.h').write_text(tables())
subprocess.run([cc,'-std=c11','-I.', '-Wall','-O2',HERE/'host.c','-o',exe],cwd=OUT,check=True,env=env)
if sys.argv[1:]==['--lesson']:
    # Reproduce the checked-in teaching sequence, including release ticks.
    from itertools import groupby
    subprocess.run([exe],cwd=OUT,env=env,check=True)
    trainer=OUT/'lesson.exe'
    subprocess.run([cc,'-std=c11','-I.','-O3',HERE/'lesson.c','-o',trainer],cwd=OUT,check=True,env=env)
    subprocess.run([trainer],cwd=OUT,env=env,check=True)
    data=(OUT/'lesson.bin').read_bytes()
    assert len(data)%260==0 and data[-259]==5 and set(data[68::260])<={0,4}
    names={0:'.',1:'R',2:'L',192:'AB',128:'A',136:'UA',132:'DA',64:'B',72:'UB',68:'DB'}
    words=[f'{names[m]}*{len(list(v))}' for m,v in groupby(data[::260])]
    assert words==(HERE/'lesson.txt').read_text().split(), 'replanned lesson differs from cartridge'
    print('Teaching inputs verified:',len(data)//260,'actions in',len(words),'runs')
    sys.exit(0)
result=subprocess.run([exe,*sys.argv[1:]],cwd=OUT,env=env)
if not result.returncode and len(sys.argv)==1:
    import numpy as np
    route=np.fromfile(OUT/'native-route.bin','u1').reshape(-1,259)
    expected=np.fromfile(OUT/'play-2/actors.bin','u1').reshape(-1,256)
    cuts=[(180,214)]+[(lo,hi) for _,s,lo,hi in json.loads((HERE/'entrances.json').read_bytes()) if s==2]
    ids=[i-1 for i in range(9,len(expected)+1) if not any(lo<=i<=hi for lo,hi in cuts)]
    observed=route[route[:,0]==1,3:]
    assert len(ids)==len(observed)==1955
    fields=[*range(96,128),48,62,64,65,66,67,68,69,70,71,72,75,76,80,81,82,83,
            91,92,93,94,130,133,136,137,139,176,177,182,183,184,185,208,215,216,217]
    np.testing.assert_array_equal(observed[:,fields],expected[ids][:,fields])
    print(len(ids),'cliff actions matched',len(fields),'source bytes per update')
    expected=np.fromfile(OUT/'play-3/actors.bin','u1').reshape(-1,256)
    cuts=[(149,183)]+[(lo,hi) for _,s,lo,hi in json.loads((HERE/'entrances.json').read_bytes()) if s==3]
    ids=[i-1 for i in range(3,len(expected)+1) if not any(lo<=i<=hi for lo,hi in cuts)]
    observed=route[route[:,0]==2,3:]
    assert len(ids)==len(observed)==1231
    # $97 is consumed while drawing the bird on the Apple. The GT uses
    # it until sound_events(), after the renderer has committed the pose.
    fields+=[0x35,0x4e,0x90,0x91,0x92,0x93,0x94,0x95,0x96,0x98,0xa4,0xa7,0xa8,0xa9,0xaa,0xba]
    np.testing.assert_array_equal(observed[:,fields],expected[ids][:,fields])
    print(len(ids),'gate actions matched',len(fields),'source bytes per update')
    expected=np.fromfile(OUT/'play-4/actors.bin','u1').reshape(-1,256)[6:]
    observed=route[route[:,0]==3,3:]
    assert len(observed)==len(expected)==977
    # The last room has its own door-contact latch and command timing.
    # Check the displayed actors, motion sequences, camera, HP and RNG.
    fields=[*range(96,128),48,62,64,66,67,68,69,71,72,75,76,80,81,82,83,
            91,92,93,94,130,133,136,137,139,176,177,182,183,184,185,208,215,216,217]
    np.testing.assert_array_equal(observed[:,fields],expected[:,fields])
    assert (OUT/'native-inputs.bin').read_bytes()[3186:4163]==(OUT/'play-4/pad.bin').read_bytes()[6:]
    print(len(observed),'palace actions matched',len(fields),'source bytes per update')
    print('palace contact and command latch differences',
          {hex(i):int(np.count_nonzero(observed[:,i]!=expected[:,i])) for i in (0x41,0x46)})
if not result.returncode and '--manual' in sys.argv:
    import numpy as np
    expected=np.fromfile(OUT/'manual-ref.bin','u1').reshape(-1,256)
    observed=np.fromfile(OUT/'manual-vcpu-model.bin','u1').reshape(-1,256)
    fields=[96,97,98,111,112,113,114,127,182,183,72,80,82,83]
    np.testing.assert_equal(observed[:,fields],expected[:,fields])
    print(len(expected),'manual Apple II inputs matched poses, positions, stance, HP, RNG and camera')
if not result.returncode and '--poses' in sys.argv:
    atlas=json.loads((OUT/'native-poses.json').read_text())['meta']
    data=(OUT/'native-poses-tested.bin').read_bytes()
    missing=[list(data[i:i+3]) for i in range(0,len(data),3) if list(data[i:i+3]) not in atlas]
    assert not missing,missing
    print('Observed poses verified against the native atlas')
sys.exit(result.returncode)
