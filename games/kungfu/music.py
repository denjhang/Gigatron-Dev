"""Compile Konami's two music streams and short APU effects from Rev 1.4."""
from pathlib import Path
import json

# Same phase encoding and noise fit as the working Contra player.
NOISE=(3535,3527,3204,3190,3182,3166,2876,2866,2670,2642,348,238,152,113,58,26)

def key(step):
    return [step&127,step>>7]

def notes(prg,n):
    def word(addr):
        return int.from_bytes(prg[addr-0xc000:addr-0xc000+2],'little')
    def byte(addr):
        return prg[addr-0xc000]
    pc=word(0xcb40+2*n)
    repeat=0
    while True:
        if byte(pc)==255:
            return
        if byte(pc)==254:
            count=byte(pc+1)
            if count==255:
                assert word(pc+2)==word(0xcb40+2*n)
                return
            repeat+=1
            if repeat==count:
                repeat=0
                pc+=4
            else:
                pc=word(pc+2)
        if byte(pc)>>4==13:
            tempo=byte(pc)&15
            volume=byte(pc+1)
            assert byte(pc+2)==0x44
            pc+=3
        if byte(pc)>>4==14:
            octave=byte(pc)&15
            pc+=1
        pitch,length=divmod(byte(pc),16)
        pc+=1
        duration=tempo*(length+1)
        assert pitch<=12
        period=(byte(0xd0d1+pitch*2)*256+byte(0xd0d2+pitch*2))>>(4-octave) if pitch<12 else 0
        yield duration,volume if period else 0,period

def generate(prg,out,gong=False):
    def pulse(v):return v/(8128+100*v)
    gains=[13+round(50*(pulse(v)-pulse(1))/(pulse(15)-pulse(1))) for v in range(1,16)]
    tables={'pulseGain':[127]+[127-max(13,round(g*.82)) for g in gains]}
    for lane in (13,14,15,16):
        stream=[]
        for duration,volume,period in notes(prg,lane):
            step=round(1789773*32768/(16*(period+1)*7812.5)) if period else 0
            stream.extend([duration,volume,*key(step)])
        if lane>=15:
            # Two long rests keep the one-shot cue silent until stage change.
            stream.extend([255,0,0,0]*2)
        tables['song'+str(lane)]=stream+[0]
        print(lane,len(stream)//4,'notes',sum(stream[::4]),'frames')
    for n in (1,2,3,4,5,7,9,10,11,12):
        pc=int.from_bytes(prg[0xb40+2*n:0xb42+2*n],'little')-0xc000
        stream=[]
        while prg[pc]!=255:
            if prg[pc]==254:
                assert int.from_bytes(prg[pc+2:pc+4],'little')==int.from_bytes(prg[0xb40+2*n:0xb42+2*n],'little')
                stream*=prg[pc+1]
                pc+=4
                continue
            if prg[pc]>>4==2:
                length=prg[pc]&15
                pc+=2
            a,b=prg[pc:pc+2]
            pc+=2
            if n in (3,5,12):
                step=NOISE[b&15]
                gain=127-gains[(a>>4)-1] if a else 127
            else:
                timer=(a&7)*256+b
                step=round(1789773*32768/(32*(timer+1)*7812.5)) if timer>7 else 0
                gain=80 if step else 127
            stream.extend([*key(step),gain]*length)
        tables['fx'+str(n)]=stream+[0,0,255]
    if gong:
        assert all(not v&64 for i in range(13,17) for v in tables["song"+str(i)][1::4])
        # $D598 starts two detuned pulses and a noise tail. F8 escapes
        # a low amplitude (otherwise $2x would select a duration).
        for n in (20,21,22):
            pc=int.from_bytes(prg[0xb40+2*n:0xb42+2*n],'little')-0xc000
            stream=[]
            while prg[pc]!=255:
                if prg[pc]>>4==2:
                    length=prg[pc]&15
                    pc+=2
                if prg[pc]==248:pc+=1
                a,b=prg[pc:pc+2]
                pc+=2
                if n==22:
                    stream.extend([*key(NOISE[b&15]),127-gains[(a>>4)-1]]*length)
                else:
                    step=round(1789773*32768/(16*(((a&7)<<8)+b+1)*7812.5))
                    # Bit 6 marks a held effect envelope. The normal
                    # music decoder never emits this duty combination.
                    stream.extend([length,0xf0+(a>>4),*key(step)])
            if n==22:
                assert len(stream)==93*3
                tables['fx22']=stream+[0,0,255]
            else:
                assert sum(stream[::4])==92
                tables['song'+str(n)]=stream+[255,0,0,0,0]
    (out/'music.h').write_text(''.join('const byte IRQ_DATA '+name+'[]={'+','.join(map(str,data))+'};\n' for name,data in tables.items()))
    (out/'music.json').write_text(json.dumps(tables))
