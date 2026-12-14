"""Run native GT1 replays through selected melodic stress sections."""
from pathlib import Path
import sys,json,subprocess,concurrent.futures
sys.path.insert(0,'scripts')
import catalog as c
out=c.build.BUILD=Path('build/musicbench-'+sys.argv[1]).resolve()
out.mkdir(exist_ok=True)
rows=json.loads(Path('build/musical.json').read_bytes())
cases={'klim':('Klim_69_',1000),'dracula':('Davos_-_DRACULA',1000),'boss':('Treasure_Hunters_-_Boss_Battle',0),'prosto':('Karbofos_-_Prosto_',0),'left':('oisee_-_TheLeft',0),'jump':('Alone_Coder_-_JumpNrun',0),'justrela':('luchibobra_-_JUSTRELA',0)}
def run(name):
 title,j=cases[name]
 score,_,k,lane,path=next(r for r in rows if title in r[-1] and r[1]==j)
 src=out/Path(path).name
 src.write_bytes(Path('build/ay-lab',k+'.pt3').read_bytes())
 c.compile_volume(name,[src])
 with (out/(name+'.log')).open('w') as log:
  subprocess.run(['node','tests/pt3-replay.mjs','--gt1',out/(name+'.gt1'),'--frames',str((j+500)*6//5+3),'--visual','--summary','--live',out/(name+'.bin')],stdout=log,check=True)
with concurrent.futures.ThreadPoolExecutor(3) as pool:list(pool.map(run,cases))
