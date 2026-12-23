"""Render actual combat frames through the same live viewport as the web reference."""
import subprocess
import sys
from pathlib import Path
from PIL import Image

sys.path.insert(0,str(Path(__file__).resolve().parent))
from disk import HERE, OUT

subprocess.run(['node',HERE/'framing.mjs'],check=True)
pixels=(OUT/'framing.rgba').read_bytes()
size=160*120*4
assert len(pixels)==12*size
out=Image.new('RGB',(488,492),(23,34,49))
for i in range(12):
    img=Image.frombytes('RGBA',(160,120),pixels[size*i:size*(i+1)]).convert('RGB')
    out.paste(img,(164*(i%3),124*(i//3)))
    if i==1:
        img.resize((640,480),0).save(OUT/'duel.png')
out.crop((0,0,488,120)).resize((1464,360),0).save(OUT/'scale.png')
out.resize((1464,1476),0).save(OUT/'framing.png')
