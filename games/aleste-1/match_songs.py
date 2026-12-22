"""Find melodic interval runs in both supplied editions. Diagnostic only."""
from pathlib import Path
from difflib import SequenceMatcher
import sys,io,struct
from zipfile import ZipFile
sys.path.insert(0,str(Path(__file__).resolve().parent))
from pack import resources
from score import tracks
from sms import cartridge

def events(data):
    """Parse PPQN MIDI including running status. Only collect notes and tempo."""
    tracks, division = struct.unpack_from('>HH', data, 10)
    assert data[:4] == b'MThd' and 0 < division < 32768
    start = 14
    out = []
    def number():
        nonlocal pos
        value = 0
        while True:
            b = data[pos]
            pos += 1
            value = value * 128 + (b & 127)
            if b < 128:
                return value
    for _ in range(tracks):
        assert data[start:start+4] == b'MTrk'
        pos = start + 8
        start = pos + int.from_bytes(data[pos-4:pos], 'big')
        tick = status = 0
        while pos < start:
            tick += number()
            if data[pos] >= 128:
                status = data[pos]
                pos += 1
            if status == 255:
                kind = data[pos]
                pos += 1
                n = number()
                if kind == 81:
                    out.append((tick, -1, 0, int.from_bytes(data[pos:pos+n], 'big')))
                pos += n
            elif status in (240,247):
                n = number()
                pos += n
            else:
                kind = status >> 4
                if kind in (8,9):
                    out.append((tick, status & 15, data[pos], data[pos+1] if kind == 9 else 0))
                pos += 1 if kind in (12,13) else 2
    t = prev = 0
    tempo = 500000
    for tick, channel, key, velocity in sorted(out, key=lambda item: item[0]):
        t += (tick - prev) * tempo
        prev = tick
        if channel == -1:
            tempo = velocity
        else:
            yield round(t * 60 / (division * 1000000)), channel, key, velocity



def intervals(notes):
    return [(b-a)%12 for a,b in zip(notes,notes[1:])]

def main():
    rom=cartridge()
    patterns={}
    for n in set(rom[0x2287:0x2295]) | set(rom[0x7e2:0x7e9]):
        for lane,voice in tracks(rom,n):
            notes=[]
            for tick in range(5000):
                event=voice.tick()
                if not event:break
                if event[0] and voice.s[19] and event[5]&1:
                    notes.append(voice.s[19]+voice.s[4])
            if notes:patterns[n,lane]=intervals(notes)
    games=Path(__file__).resolve().parent.parent
    with ZipFile(games/'Power-Strike_J2ME_EN_v103.zip') as z:
        with ZipFile(io.BytesIO(z.read(next(n for n in z.namelist() if n.endswith('.jar'))))) as jar:
            data=dict(resources(jar))
    with ZipFile(games/'Power-Strike_J2ME_ZH_v102-Nokia-N7260.jar') as z:
        nokia=dict(resources(z))
    assert len(nokia['round.map'])==192 and nokia['round.map']==data['round.map']
    assert nokia['round.map'][63::64]==bytes([12,13,14])
    out=games.parent/'build/aleste-sms'
    out.mkdir(exist_ok=True)
    with (out/'melodies.tsv').open('w',encoding='ascii') as f:
        f.write('midi\tchannel\tSMS\tlane\tJava start\tSMS start\tintervals\n')
        for song in range(5,15):
            groups={}
            for t,ch,key,velocity in events(data[str(song)+'.mid']):
                if velocity and ch!=9:groups.setdefault(ch,[]).append(key)
            for ch,notes in sorted(groups.items()):
                matches=[]
                for (n,lane),target in patterns.items():
                    span=SequenceMatcher(None,intervals(notes),target,autojunk=False).find_longest_match()
                    matches.append((span.size,n,lane,span.a,span.b))
                size,n,lane,a,b=max(matches)
                f.write(f'{song}\t{ch}\t{n:02X}\t{lane}\t{a}\t{b}\t{size}\n')
                if ch==0:print(f'{song}.mid ch0 ~ ${n:02X} lane {lane}, {size} intervals')
if __name__=='__main__':main()
