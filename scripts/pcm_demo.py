"""Build a silent offline test from a captured Z80 port trace, not a generic AY converter."""
from pathlib import Path
import tempfile, shutil, runpy, subprocess, hashlib, sys
sys.path.insert(0, str(Path(__file__).resolve().parent))
import build

DAC = [0,1,1,2,3,4,5,8,10,16,22,28,36,45,53,63]
SIZE = 51200

def samples(trace, beeper):
    # Integrate DAC levels over 448 T-states at 3.5 MHz = 7812.5 Hz.
    levels = [0,0,0]
    last = total = value = 0
    end = 448
    pcm = []
    with trace.open() as stream:
        for event in stream:
            t,reg,v = map(int,event.split())
            while t >= end:
                total += (end-last)*value
                pcm.append(total/448)
                total,last,end = 0,end,end+448
                if len(pcm) == SIZE:
                    break
            if len(pcm) == SIZE:
                break
            total += (t-last)*value
            last=t
            if beeper and reg == 254:
                value = (v>>4)&1
            elif not beeper and 8 <= reg <= 10:
                levels[reg-8]=DAC[v&15]
                value=sum(levels)
    if len(pcm)!=SIZE or min(pcm)==max(pcm):
        raise ValueError('short or silent capture')
    dc=sum(pcm[:512])/512
    for i,x in enumerate(pcm):
        dc += (x-dc)*0.018
        pcm[i]=(x-dc)*min(1,i/128,(SIZE-1-i)/128)
    scale=31/max(map(abs,pcm))
    return bytes(round(32+x*scale) for x in pcm)


def demo(trace, name, title):
    pcm=samples(trace, name=='adventura')
    with tempfile.TemporaryDirectory(dir=build.BUILD) as td:
        work=Path(td)
        with (work/'pcm.h').open('w') as out:
            glyph = runpy.run_path(str(build.ROOT/'examples/pt3-player/pixels.py'))['GLYPHS']
            def array(key, values):
                print('const byte '+key+'[] = {'+','.join(map(str,values))+'};',file=out)
            print('#define ACCENT',60 if name=='comet' else 15,file=out)
            for key,label in [('title',title.split(' (')[0]),('artist','YERZMYEY / AY DAC' if name=='comet' else 'NQ / ZX BEEPER'),('info','7812.5 HZ  /  6 BIT  /  LOOP 6.55 S')]:
                array(key,bytes.fromhex(''.join(glyph[c]+'00' for c in label.upper())))
            array('peaks',[max(abs(v-32) for v in pcm[i*SIZE//144:(i+1)*SIZE//144])*3//4 for i in range(144)])
            for key,place,part in [('first','',pcm[:24064]),('second',' __himem',pcm[24064:])]:
                print('const byte '+key+'[]'+place+' = {',file=out)
                for i in range(0,len(part),64):
                    print(','.join(map(str,part[i:i+64]))+',',file=out)
                print('};',file=out)
        for f in ('pcm.c','pcm.s'):
            shutil.copyfile(build.ROOT/'examples/pcm-lab'/f,work/f)
        build.compile_gt1(build.GLCC/'lib/gigatron-lcc/glcc',work,name,None,['pcm.c','pcm.s'],tracks=[title])
        (build.BUILD/(name+'.pcm')).write_bytes(pcm)


if __name__=='__main__':
    for key,log,digest in [
        ('comet','ports','8ae7fd7acfd560483acc5467c601216c550bec03e2a721ac6639a1e9551a0cee'),
        ('adventura','advports','938568083c02f4596ff12a5e767b0807dabc08b72a48057dae22f7b267e917c8')]:
        src=build.BUILD/(key+'.ay')
        if hashlib.sha256(src.read_bytes()).hexdigest()!=digest:
            raise ValueError('unexpected AY input: '+str(src))
        with (build.BUILD/(log+'.txt')).open('wb') as stream:
            subprocess.run([build.BUILD/'trace.exe',src],stdout=stream,check=True)
    demo(build.BUILD/'ports.txt','comet','Comet Day (PCM excerpt)')
    demo(build.BUILD/'advports.txt','adventura','Adventura Bipatoris (beeper excerpt)')
