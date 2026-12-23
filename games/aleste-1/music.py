"""Lower the translated PSG score to GT notes, envelopes and vibrato patterns."""
from struct import pack
from sms import cartridge, Driver
from score import tracks,word,envelope,signed

SONGS=(3,1,0x19,0x1f,5,0xa,4,0x1a,2,0x1e)
FX=(0x0d,0x0e,0x0f,0x12,0x10,0x27,0x28,0x29,0x2a,0x2b,0x2c,6,0x2e)

# Keep the gameplay indexes stable. Exclude the three empty PSG commands.
# The five aliases have the same ROM stream as another entry.
EXTRA_SONGS=(0x0b,0x1d,0x20,0x21)
EXTRA_FX=(0,8,9,0x0c,0x11,0x13,0x14,0x15,0x16,0x17,0x18,0x22)
ALIASES={0x1c:0x13,0x24:0x10,0x25:0x17,0x26:0x0c,0x2d:0x0b}
ALL_SONGS=SONGS+EXTRA_SONGS
ALL_FX=FX+EXTRA_FX
SILENT=len(ALL_SONGS)+1

def gtkey(p):
    k=round(3579545*32768/(32*p*7812.5)) if p else 0
    return (k&127)+((k>>7)<<8) if k<16384 else 0

def volume(g):
    # Contra P9's DAC curve. Preserve PSG rests and the first audible step.
    def pulse(v):return v/(8128+100*v)
    return 127-(13+round(50*(pulse(g)-pulse(1))/(pulse(15)-pulse(1)))) if g else 127

def binary(n):
    return pack('<H',n)

def compile_music(rom):
    data=bytearray(SILENT*16)
    cache={}
    def store(blob):
        if len(blob)%2:blob+=b'\0'
        if blob not in cache:
            cache[blob]=len(data)+0x8000
            data.extend(blob)
        return cache[blob]

    for idx,num in enumerate(ALL_SONGS):
        if idx==len(SONGS):
            assert len(data)<=0x3c00
            data.extend(bytes(0x3c00-len(data)))
        for slot,v in tracks(rom,num):
            s,m=v.s,v.m
            notes=[]
            seen={}
            loop=None
            clock=None
            for frame in range(12000):
                t=v.tick()
                if not t:break
                if not t[0]:continue
                _,ch,p,g,b,k=t
                tag=bytes(s[:19]+s[24:27]+s[29:32]+s[34:])
                if tag in seen:
                    loop=seen[tag]
                    break
                seen[tag]=len(notes)
                # Build one volume contour and one pitch contour, independently.
                amps=[]
                pos=0
                for i in range(128):
                    level=15
                    if s[2]:level,pos=envelope(m,word(m,0x8b84+s[2]*2),pos,True)
                    amps.append(volume(max(0,s[1]+level-15)) if p else 127)
                while len(amps)>1 and amps[-1]==amps[-2]:amps.pop()
                # Bit 7 marks a sustained gain. The player never reads past it.
                if p and not s[3] and not gtkey(p) and not (k&2):amps=[127]
                amps[-1]|=128
                amp=store(bytes(amps))
                if k&2:
                    assert b==4 or not p,(num,b,p)
                    p=0
                    key=phase(3700)
                elif not s[3] or not p:
                    key=gtkey(p)
                else:
                    arr=[p]
                    pos=s[33]
                    for i in range(1,8 if s[3]==1 else 32):
                        delta,pos=envelope(m,word(m,0x8b46+2*s[3]),pos,True)
                        arr.append(arr[-1]-signed(delta))
                    key=store(b''.join(binary(gtkey(x&1023)) for x in arr[-8:]))
                delay=s[14]*s[5]
                if num==4:
                    # Finite fanfare with tempo changes.
                    delay=(delay*256+s[20]-1-s[21])//s[20]
                assert 0<delay<65536
                clock=0 if num==4 else s[20]
                flags=0
                if getattr(v,'request',0):
                    assert v.request==0x2e
                    flags|=1
                    v.request=0
                notes.append(store(binary(delay)+bytes([flags,232 if s[3]==2 and p else 0])+binary(amp)+binary(key)))
            else:raise ValueError('missing score terminator')
            head=0x8000+len(data)
            data.extend(b''.join(map(binary,notes)))
            data.extend(binary(0)+binary(head+loop*2 if loop is not None else 0))
            addr=idx*16+ch*4
            data[addr:addr+4]=binary(head)+bytes([clock,128])
        print(f"PSG ${num:02x} up to {len(data)} bytes")
    return data

def phase(step):
    return (step&127)+((step>>7)<<8)

def noise(control,period):
    if control&4:
        if control!=7:return phase((3700,245,115)[control&3])
        divs=(16,32,64,96,128,192,256,384,512,768,1024)
        steps=(3700,245,115,77,54,39,27,18,12,7,5)
        return phase(steps[min(range(len(divs)),key=lambda i:abs(divs[i]-period))])
    return gtkey(16*((16,32,64,period)[control&3]))

def effects(rom):
    headers=bytearray(len(FX)*4)
    body=bytearray()
    for idx,n in enumerate(FX):
        [(slot,v)]=list(tracks(rom,n))
        head=0x8000+len(headers)+len(body)
        assert not head%2
        count=0
        while t:=v.tick():
            new,c,p,g,b,k=t
            key=gtkey(p)
            body+=binary(key)+bytes([volume(g) if key and k&1 else 127,volume(g) if k&2 else 255])
            if k&2:body+=binary(noise(b,p))
            count+=1
        # Bit 7 enables the refresh-clocked mixer. Low bits reserve the
        # affected oscillators so music can advance without overwriting FX.
        assert c in (1,2) and count
        headers[4*idx:4*idx+4]=binary(head)+bytes([count,128|(1<<c)|(8 if k&2 else 0)])
    return headers+body

def test_bank(rom):
    """Overlay the clean terrain strip only while the sound test is open."""
    data=compile_music(rom)
    descriptors=[]
    for num in EXTRA_FX:
        # Use the actual SMS mixer for effects with simultaneous voices
        # and shared noise. Each active channel needs a gain and a GT key.
        frames=list(Driver(rom).frames(num,1024))
        assert len(frames)<1024 and not any(g for _,g in frames[-1])
        channels=[c for c in range(4) if any(row[c][1] for row in frames)]
        assert channels
        descriptors.extend([0x8000+len(data),len(frames),sum(1<<c for c in channels),len(channels)*3])
        for row in frames:
            for c in channels:
                p,g=row[c]
                key=noise(p,row[2][0]) if c==3 else gtkey(p)
                data.append(volume(g) if key else 127)
                data.extend(binary(key))
    assert len(data)<=0x8000,len(data)
    return data,descriptors
