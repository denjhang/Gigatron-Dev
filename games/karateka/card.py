"""Read-only sector archive for unmodified 128K7S8 SPI."""
import json
from pathlib import Path
OUT=Path(__file__).resolve().parents[2]/'build/karateka'
def fit_short_call(path,samples):
    """Resample the existing short falcon call onto the 128K ROM DAC slots."""
    import numpy as np
    from scipy.io.wavfile import read
    from scipy.signal import firwin,resample_poly
    hz,a=read(path/'speaker.wav')
    assert hz==44100 and a.ndim==1
    src=np.frombuffer(samples,dtype='u1').astype(float)
    used=np.arange(len(src))%521!=195
    x=src[used]-32
    widths=np.full(len(x),4)
    widths[64::130]=5
    pos=np.cumsum(widths)-widths
    # A 31.25 kHz scanline spans 1.536 destination samples at 48 kHz.
    # Centre the fractional phase to within a tenth of a line (3.2 us).
    ref=resample_poly(a.astype(float),625,882)
    ref=np.interp(np.arange(widths.sum())+.1,np.arange(len(ref)),ref,right=0)
    kernel=firwin(161,[200,3400],fs=31250,pass_zero=False)
    def band(v):return np.convolve(v,kernel,'same')
    ref*=np.std(band(np.repeat(x,widths)))/np.std(band(ref))
    for _ in range(24):
        error=band(ref-np.repeat(x,widths))
        x=np.clip(x+.65*np.add.reduceat(error,pos)/widths,-32,31)
    src[used]=np.rint(32+x)
    src[0]=src[-1]=32
    return bytearray(src.astype('u1').tobytes())


def cartridge_pcm(track):
    """Match the first and last DAC slots to the running mixer's midpoint.
    Leave the raw Apple event integration and laboratory GT1s available
    separately. No splice, new sample or timing change in the SD tracks.
    """
    import math
    import struct
    path=OUT/track['name']
    source=(path/'gt.pcm').read_bytes()
    # $0C4C is the disk/scene click. Preserve its 51 slots so the next
    # sector and animation keep their timing. Keep the lab source intact.
    import sys
    if track['name']=='effect-0c4c' and '--apple-click' not in sys.argv:
        source=bytes([32])*len(source)
    samples=bytearray(source)
    length=len(samples)
    if track['name'].startswith('music-'):
        edges=(path/'edges.bin').read_bytes()
        first=struct.unpack_from('<I',edges)[0]
        last=struct.unpack_from('<I',edges,len(edges)-4)[0]
        # A held speaker before the very first toggle isn't a note. Avoid
        # a DC pedestal for up to 1.3 seconds in scene changes.
        lead=max(0,round(first*length/track['cycles'])-64)
        tail=max(0,round((track['cycles']-last)*length/track['cycles'])-64)
        duration=64
    else:
        lead=tail=0
        # Short transients need a much shorter window than the kiai.
        if track['name'].startswith('voice-'):
            duration=min(16,length//165)
            # A fast, already quiet edge needs only its boundary sample.
            if max(abs(source[0]-32),abs(source[-1]-32))<=7:duration=1
        else:
            duration=min(12,max(2,length//9))
    def ramp(start,reverse):
        for i in range(start+duration):
            slot=length-1-i if reverse else i
            gain=0.5-0.5*math.cos(math.pi*max(0,i-start)/duration)
            samples[slot]=32+round((source[slot]-32)*gain)
    ramp(lead,False)
    ramp(tail,True)
    if track['name']=='voice-6-1':
        samples=fit_short_call(path,samples)
    for i in range(195,length,521):samples[i]=samples[i-1]
    assert samples[0]==samples[-1]==32 and len(samples)==track['samples']
    (path/'cartridge.pcm').write_bytes(samples)
    return samples

def pack():
    rom=bytearray(b'KARATEKA'.ljust(512,b'\0'))
    addresses=[]
    lengths=[]
    for t in json.loads((OUT/'gt-audio.json').read_bytes())['tracks']:
        a=cartridge_pcm(t)
        addresses.append(len(rom)//512)
        lengths.append((len(a)+31)//32)
        rom+=a.ljust(((len(a)+511)//512)*512,b' ')
    rom+=b' '*512
    return addresses,lengths,rom
