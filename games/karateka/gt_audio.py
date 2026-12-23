"""Index the game's music calls and compile measured Apple II events for 128K7S8."""
from pathlib import Path
import json
import re
import struct
from itertools import groupby
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from disk import OUT

CLOCK = 1023000
SPEEDS = [30,40,18,4,5,6,7]


def data(name):
    folder = OUT / name
    lines = (folder / 'trace.txt').read_text().splitlines()
    edges = [t for t, in struct.iter_unpack('<I', (folder / 'edges.bin').read_bytes())]
    end = int(lines[-1].split()[1])
    assert lines[-1].split()[2] == 'ffff'
    return lines, edges, end


def voice_levels(edges,end,output,lines):
    """Fit legal DAC values to the pulse train through the ROM's actual hold times."""
    import numpy as np
    from scipy.signal import firwin

    # Integrate every original edge again at scanline resolution.
    e=np.array([0,*edges,end],dtype=np.int64)*125
    z=np.arange(lines+1,dtype=np.int64)*4092
    j=np.searchsorted(e,z,side='right')-1
    level=(1-np.arange(len(e))%2)*63.
    level[-1]=32
    area=np.r_[0,np.cumsum(np.diff(e)*level[:-1])]
    target=np.diff(area[j]+(z-e[j])*level[j])/4092

    slots=np.frombuffer(output,dtype=np.uint8).astype(float)
    audible=np.arange(len(slots))%521!=195
    x=slots[audible]
    step=np.full(len(x),4)
    step[64::130]=5
    assert step.sum()==lines
    pos=np.cumsum(step)-step
    # Leave headroom for transients. Project the filtered scanline error
    # back onto the legal 4/5-line holds. Keep a full-band residual term.
    target=31.5+0.8*(target-31.5)
    kernel=firwin(205,3630,fs=31250)
    for _ in range(36):
        diff=target-np.repeat(x,step)
        correction=np.convolve(diff,kernel,'same')+0.02*diff
        x=np.clip(x+np.add.reduceat(correction,pos)/step,0,63)
    slots[audible]=x.round()
    slots[195::521]=slots[:-1][194::521]
    return bytearray(slots.astype(np.uint8).tobytes())


def integrate(name):
    # 1,023,000 Apple cycles/s and 31,250 scanlines/s. In units of
    # 1/125 cycle one line lasts 4092. One DAC value spans 4 lines,
    # except for the final visible value which the ROM holds for 5.
    _,edges,end = data(name)
    output=bytearray()
    last=area=start=0
    step=4*4092
    lines=0
    def emit(value):
        # Channel 1 rotates onto the discarded line once in four scans.
        # Supply an extra slot there so no content is lost in the mixer.
        if len(output)%521==195:
            output.append(output[-1])
        output.append(value)
    for i,t in enumerate(edges+[end]):
        stop=t*125
        while last<stop:
            bound=min(stop,start+step)
            if not i&1:
                area+=bound-last
            last=bound
            if last==start+step:
                emit((area*63+step//2)//step)
                lines+=step//4092
                start=last
                step=(5 if lines%521==256 else 4)*4092
                area=0
    if last!=start:
        emit((area*63+(step-(last-start))*32+step//2)//step)
        lines+=step//4092
    if name.startswith('voice-'):
        output=voice_levels(edges,end,output,lines)
    (OUT/name/'gt.pcm').write_bytes(output)
    return dict(name=name,cycles=end,edges=len(edges),samples=len(output),lines=lines)


def pack(track):
    samples=(OUT/track['name']/'gt.pcm').read_bytes()
    # Pad only between auditions. Gate the gap to a constant level.
    samples+=bytes([32])*(-len(samples)%32)
    result=bytearray()
    for i in range(0,len(samples),32):
        for amp,run in groupby(samples[i:i+32]):
            n=len(list(run))
            if amp in (0,63,32) and n>1:
                result.append({0:64,63:65,32:66}[amp]+4*(32-n))
            else:
                result.extend([amp]*n)
    track['blocks']=len(samples)//32
    track['packed']=len(result)
    return result


def music():
    entries = json.loads((OUT/'music.json').read_text())
    distinct, tracks, refs = {}, [], {}
    for name, song in entries.items():
        raw = bytes([song['speed'],song['speaker_page']]+[b for e in song['events'] for b in e['bytes']])

        if raw not in distinct:
            distinct[raw] = len(tracks)
            tracks.append(integrate(name))
        i = distinct[raw]
        refs[name] = i

    assert len(tracks)==16
    # The same score can run with different indexed-load page penalties.
    # Map only cycle-identical traces to the same exported ID.
    variants=[]
    timing={}
    for name,i in list(refs.items()):
        _,edges,end=data(name)
        key=(i,end,tuple(edges))
        if key not in timing:
            if name==tracks[i]['name']:
                timing[key]=i
            else:
                timing[key]=37+len(variants)
                variants.append(dict(integrate(name),base=i))
        refs[name]=timing[key]
    assert len(variants)==3
    calls = []
    for scene in range(6):
        m = (OUT/f'{scene}.ram').read_bytes()
        asm = (OUT/f'scene-{scene}.asm').read_text()
        for caller,addr in re.findall(r'^([0-9A-F]{4}) .*? (?:JSR|JMP) \$(10[0-9A-F]{2}) ',asm,re.M):
            if caller.startswith('10'):
                continue
            p = int(addr,16)
            if m[p]==76:
                p = m[p+1]+256*m[p+2]
            assert m[p]==169 and m[p+2]==162
            ptr = m[p+1]+256*m[p+3]
            name = f'music-{0 if scene==1 else scene}-{ptr:04x}'
            i = refs[name]
            base = i if i<16 else variants[i-37]['base']
            raw = next(k for k,v in distinct.items() if v==base)
            assert m[ptr:ptr+len(raw)]==raw
            calls.append(dict(scene=scene,caller=caller,entry=addr,score=name,id=i))
    assert {c['id'] for c in calls} == set(refs.values())
    for p in range(0xc40,0xc55,3):
        tracks.append(integrate(f'effect-{p:04x}'))
    for bit in (0,1):
        for delay in SPEEDS:
            tr=integrate(f'voice-{delay}-{bit}')
            from analyze import pcm
            source=OUT/tr['name']
            pcm((source/'edges.bin').read_bytes(),tr['cycles'],source/'speaker.wav')
            tracks.append(tr)
    tracks.extend(variants)
    streams=[pack(t) for t in tracks]
    return dict(tracks=tracks,calls=calls,refs=refs),streams


if __name__=='__main__':
    meta,streams=music()
    print([len(s) for s in streams])
