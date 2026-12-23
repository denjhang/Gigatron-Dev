"""Export only pixels and PCM recorded by the browser, without starting a game."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import shutil
import tempfile

BASE=Path(__file__).resolve().parents[2]/'build/karateka'
HZ=48000
FFMPEG=shutil.which('ffmpeg')
PROBE=shutil.which('ffprobe')


def emit(session,coast=False):
    folder,=list((BASE/'browser-captures').glob('*'+session))
    dest=BASE/'browser-video'/folder.name
    dest.mkdir(parents=True,exist_ok=True)
    journal=[json.loads(line) for line in (folder/'frames.jsonl').read_bytes().splitlines() if line.endswith(b'}')]
    assert all(f['seq']==i for i,f in enumerate(journal))
    audio=json.loads((BASE/'browser-audio'/(folder.name+'-audio')/'report.json').read_bytes())
    assert audio['passed']
    song=audio['music']['startSeconds']
    title=next(f for f,b in zip(journal,journal[1:]) if b['clock']-f['clock']>4.8 and f['clock']<5)
    if coast:
        first=round((song-2.4)*HZ)
        stop=round((audio['voice']['end']/HZ+2)*HZ)
        name='coast'
    else:
        returned=next(f for f in journal if f['clock']>song+30 and f['sha256']==title['sha256'])
        first=round(title['clock']*HZ)
        stop=round((returned['clock']+1.5)*HZ)
        name='demo'
    assert (folder/'audio.wav').stat().st_size>=44+stop*4
    before=next(f for f in reversed(journal) if round(f['clock']*HZ)<=first)
    selected=[before]+[f for f in journal if first<round(f['clock']*HZ)<stop-1]
    events=[(max(0,round(f['clock']*HZ)-first),f) for f in selected]
    events.append((stop-first-1,selected[-1]))
    with tempfile.TemporaryDirectory(dir=dest) as tmp:
        playlist=Path(tmp)/'frames.ffconcat'
        with playlist.open('w',encoding='utf8') as fp:
            fp.write('ffconcat version 1.0\n')
            for i,(pts,frame) in enumerate(events):
                path=folder/frame['file']
                assert hashlib.sha256(path.read_bytes()).hexdigest()==frame['sha256']
                assert path.name==f"frame{frame['seq']:06d}.png"
                fp.write(f"file '{path.as_posix()}'\noption framerate 48000\n")
                if i+1<len(events):
                    duration=round(events[i+1][0]*1e6/HZ)-round(pts*1e6/HZ)
                    assert duration>0,(frame['seq'],pts)
                    fp.write(f'duration {duration/1e6:.6f}\n')
        movie=dest/(name+'.mp4')
        subprocess.run([FFMPEG,'-y','-v','error','-nostdin','-f','concat','-safe','0',
            '-i',playlist,'-ss',f'{first/HZ:.9f}','-t',f'{(stop-first)/HZ:.9f}','-i',folder/'audio.wav',
            '-vf','format=yuv420p','-c:v','libx264','-crf','10','-preset','veryfast',
            '-threads','2','-bf','0','-fps_mode','passthrough','-enc_time_base:v','1:48000',
            '-video_track_timescale','48000','-c:a','aac','-b:a','160k','-movflags','+faststart',movie],check=True)
        details=json.loads(subprocess.check_output([PROBE,'-v','error','-show_entries',
            'stream=codec_name,width,height,duration,time_base,nb_frames','-of','json',movie]))
        assert all(abs(float(stream['duration'])-(stop-first)/HZ)<.004 for stream in details['streams'])
        raw=subprocess.check_output([PROBE,'-v','error','-select_streams','v','-show_entries','packet=pts','-of','csv=p=0',movie])
        pts=[int(s) for s in raw.splitlines()]
        assert len(pts)==len(events),(len(pts),len(events),pts[-1],events[-1][0])
        error=max(abs(i-t)for i,(t,_)in zip(pts,events))
        assert error<=1
        details.update(session=folder.name,clock='Web Audio sample clock',first_sample=first,end_sample=stop,
                       first_canvas=selected[0]['seq'],last_canvas=selected[-1]['seq'],
                       actual_elapsed_s=(selected[-1]['ms']-selected[0]['ms'])/1000,max_pts_error=error)
        (dest/(name+'-timing.json')).write_text(json.dumps(details,indent=2))
        print(movie,details)


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('session')
    parser.add_argument('--coast',action='store_true')
    opts=parser.parse_args()
    emit(opts.session,opts.coast)
