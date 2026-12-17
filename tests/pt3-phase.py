"""AY tone counters and sparse phase corrections on the 128K7 ROM."""
from pathlib import Path
import json
import runpy
import struct
import tempfile

fixture = runpy.run_path(str(Path(__file__).with_name('pt3-settings.py')))
bank = fixture['pack']['buzz_bank']
events = bank['phase_events']


def frame(a=789, b=100, c=785, period=350, shape=14, mixer=58, levels=(16,0,16)):
    return struct.pack('<3H5B H2B', a,b,c,0,mixer,*levels,period,shape,1)


# A register rewrite during the second half of a tone keeps its polarity
# and the number of elapsed clocks. A masked tone also keeps counting.
states = list(bank['tone_states'](frame(a=1500,mixer=63) + frame(a=1700)*2))
assert states[1][2][0] == 1433
assert states[2][2][0] == (1433 + 4433) % 3400
assert states[1][2][2] == 4433 % 1570
assert list(bank['tone_states'](frame(a=2600)+frame(a=2300)))[1][2][0] == 2300+1833
assert events(frame()*7) == []
assert events(b''.join(frame(a=p,c=p-4) for p in range(780,810))) == []
assert len(events(frame(a=1578,c=1574)*80)) > 1  # quantised pitch drift
assert events(frame(period=173)*32) == []
assert events(frame(period=346,shape=12)*32) == []
assert events(frame(shape=13)*32) == []
assert events(frame(c=789)*32) == []
assert events(frame(c=500)*32) == []
assert events(frame(mixer=62)*32) == []
assert events(frame(levels=(16,0,15))*32) == []
assert events(frame()*16, loop=8)[1][0] == 8
assert [code & 255 for _,code in events(frame(b=790,levels=(16,16,16),mixer=56)*8)] == [0x21,0x31]
assert events(frame(a=140,b=1578,c=1574,mixer=57,levels=(0,16,16))*8) == [(0,0x32)]

# Independent C and A counters span the WT-to-square handoff. Supply a
# synthetic trace at the converter boundary so no external PT3 is needed.
regs = [frame(period=p) for p in [33]*5+[59,85,111,137,163]+[189+26*i for i in range(130)]]
cues = events(b''.join(regs))
assert len(cues)==1 and cues[0][0]==10
n = 44334
delta = round(128*((n%1570)/785-(n%1578)/789)) & 255
assert cues[0][1] == delta*256+0x31
song = bytearray(b'PSG'+bytes([26])+bytes(12))
for i,row in enumerate(regs):
    song.append(255)
    for reg in range(14):
        if not i or (reg != 13 and row[reg] != regs[i-1][reg]):
            song.extend((reg,row[reg]))
song.append(253)


def selection(files, reader, root, *, phases, profile=None, traces=None):
    phases.append(cues)
    return set(bank['GATES'])


bank['select'] = selection
with tempfile.TemporaryDirectory(dir=fixture['ROOT']/'build') as folder:
    work = Path(folder)
    fixture['replay'](work,'beats',{'beats.psg':song},'--mode','2','--loop',
                      '--trace',work/'trace','--osc',work/'osc')
    trace = json.loads((work/'trace').read_bytes())
    osc = json.loads((work/'osc').read_bytes())
    assert len(osc) == len(trace) == len(regs)
    quiet = [r for r in trace[10:] if r[0][0] == 127]
    assert quiet and all(any(r[ch][2:]) for ch in (0,2) for r in quiet)
    for i in (10,40,80,120):
        predicted = (delta/256 + (i-10)*3*7812.5/32768/50) % 1
        actual = (osc[i][2]-osc[i][0])/32768
        error = (actual - predicted + .5)%1 - .5
        assert abs(error) < .06, (i,actual,predicted,error)
print('AY tone counters, slow T+E handoff, quiet ticks and phase drift OK')
