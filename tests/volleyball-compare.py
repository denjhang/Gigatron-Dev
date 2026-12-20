"""Compare physical GT VGA and OUTX from volleyball-replay.mjs to WebMSX."""
from pathlib import Path
import json
import wave

import numpy as np
from PIL import Image, ImageDraw

root = Path(__file__).resolve().parents[1] / "build/volleyball"
ref = root / "webmsx"
vga = np.fromfile(root / "vga.raw", np.uint8).reshape(-1,120,160)[:850]
vram = np.fromfile(ref / "demo.vram", np.uint8).reshape(850,16384)
trace = json.loads((ref / "trace.json").read_text())["trace"]
pal = np.array([24,0,24,29,52,54,3,61,7,27,11,31,8,39,42,63],np.uint8)
rgb = np.array([[(i>>s&3)*85 for s in (0,2,4)] for i in range(64)],np.uint8)
msx = np.array([list(bytes.fromhex(c)) for c in
                 "21c842 000000 21c842 5edc78 5455ed 7d76fc d4524d 42ebf5 fc5554 ff7978 d4c154 e6ce80 21b03b c95bba cccccc ffffff".split()],np.uint8)
sample = np.array([0,2,4,5,7])
xs = (np.arange(160)//5)*8 + sample[np.arange(160)%5]
ys = xs[:120]
grid = (ys[:,None]//8)*32+xs//8
mask = np.asarray(json.loads((root / "shapes.json").read_text())[16])
on_ball = mask!=24


def decode(mem):
    # Independent 5:8 read of the original name, colour and sprite tables.
    at = ((grid&768) + mem[6144+grid].astype(int))*8 + ys[:,None]%8
    colors = mem[8192+at]
    pixels = np.where(mem[at] & (128 >> (xs%8)), colors>>4, colors&15)
    for slot in (12,8,4):
        y,x,tile,c = map(int,mem[0x1b00+slot:0x1b04+slot])
        if not c or 191<=y<248:
            continue
        y = y+1 if y<248 else y-255
        for j in np.where((ys>=y)&(ys<y+8))[0]:
            bits = mem[0x3800+8*tile+ys[j]-y]
            for i in np.where((xs>=x)&(xs<x+8))[0]:
                if bits&(128>>(xs[i]-x)):
                    pixels[j,i]=c&15
    return pixels


original = np.array([decode(mem) for mem in vram])
assert original[249].tobytes()==(ref/"sample.gt-index").read_bytes()
assert len(vga)==len(original)
mismatch=(vga[:,25:95]!=pal[original[:,25:95]]).mean()
print(f"Direct WebMSX 5:8 vs VGA, rows 25..94, 850 scans: {1-mismatch:.3%} pixel agreement")
# Measured independently from the selected cartridge's SAT. Search
# adjacent updates so a one-frame phase error is distinct from a lost ball.
count=exact=near=0
for f in range(850):
    k=f&~1
    sat=bytes.fromhex(trace[k]["sat"])
    if (sat[4]+1)%256*5//8>115:
        continue
    count+=1
    for offset in (0,-2,2,-4,4):
        j=k+offset
        if not 0<=j<850:
            continue
        sat=bytes.fromhex(trace[j]["sat"])
        x,y=sat[5]*5//8, (sat[4]+1)%256*5//8
        if y<=115 and x<=155 and np.array_equal(vga[f,y:y+5,x:x+5][on_ball],mask[on_ball]):
            exact+=offset==0
            near+=1
            break
print(f"Full 21-pixel ball: {exact}/{count} at scheduled position, {near}/{count} within two updates")
assert exact/count>.80 and near/count>.96
assert mismatch<.06

# HSYNC latches the actual 8-bit OUTX. Fit one delay for the whole run.
# No realignment at impacts. The WebMSX feed uses 1866 samples per tick.
samples = np.fromfile(ref/"mono.f32","<f4")[1550*1866:].astype(float)
out = np.fromfile(root/"outx.raw",np.uint8).astype(float)
length=min(len(out)-521, len(samples)*521//1866)
orig=np.interp(np.arange(length)*1866/521,np.arange(len(samples)),samples)
a=orig-orig.mean()
b=out-out.mean()
size=1<<(len(out)+length-1).bit_length()
corr=np.fft.irfft(np.fft.rfft(b,size)*np.conj(np.fft.rfft(a,size)),size)
delay=int(np.argmax(corr[:522]))
gt=out[delay:delay+length]
coef=np.corrcoef(orig,gt)[0,1]
print(f"OUTX vs WebMSX: r={coef:.4f} after {delay} HSYNC samples relative to capture start")
assert coef>.94 and length==850*521
# Compare activity in each entire tick to the raw PSG, with a small
# noise floor to exclude the quietest 8-bit quantisation residue.
n=length//521
def active(data):
    return np.ptp(data[:n*521].reshape(n,521),axis=1)>.025*(data.max()-data.min())
audible,actual=active(orig),active(gt)
print(f"Audio windows: original {audible.sum()}, GT {actual.sum()}, both {(actual&audible).sum()} / {n}")
for name,signal in (("WebMSX",orig),("Gigatron",gt)):
    with wave.open(str(root/(name+".wav")),"wb") as wav:
        wav.setparams((1,2,31250,0,"NONE","NONE"))
        wav.writeframes(((signal-signal.mean())*24000/np.ptp(signal)).astype("<i2").tobytes())

# Include the literal source sampling and the scanned, enhanced GT view.
sheet=Image.new("RGB",(1304,1060),(15,23,40))
pen=ImageDraw.Draw(sheet)
for col,text in enumerate(("WebMSX   /   MSX1   /   5:8","Gigatron   /   128K7   /   Mode 1")):
    pen.text((8+648*col,8),text,fill="white",font_size=20)
for row,f in enumerate((1,249)):
    for col,data in enumerate((msx[original[f]],rgb[vga[f]])):
        img=Image.fromarray(data).resize((640,480),Image.Resampling.NEAREST)
        sheet.paste(img,(8+648*col,40+510*row))
    pen.text((8,523+510*row),f"Frame {1550+f}",fill="#add6ff",font_size=16)
sheet.save(root/"comparison.png")
