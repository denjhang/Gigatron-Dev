"""Audit the generated fighter masks and compare actual victory scanout."""
import ast
from pathlib import Path
from PIL import Image, ImageDraw

root=Path(__file__).resolve().parents[1]/'build/kungfu'

def pixels(data,w,h):
    assert len(data)==w*h and max(data)<64
    rgb=bytes(85*((c>>k)&3) for c in data for k in (0,2,4))
    return Image.frombytes('RGB',(w,h),rgb)

def spans(runs,w=30,h=20):
    data=bytearray(w*h)
    for offset,row in runs:
        y,x=divmod(offset,256)
        assert y<h and x+len(row)<=w
        data[y*w+x:y*w+x+len(row)]=bytes(row)
    assert any(data)
    return pixels(data,w,h)

def webnes(folder,frame):
    raw=(root/folder/f'{frame}.rgba').read_bytes()
    return Image.frombytes('RGBA',(256,240),raw).convert('RGB')

def enlarge(image,factor):
    return image.resize((factor*image.width,factor*image.height),Image.Resampling.NEAREST)

# These rows are the inputs to the GT assembler. Compare each horizontal
# phase separately, including both vertical phases of airborne poses.
with (root/'draw.s').open() as stream:
    header=[next(stream) for _ in range(5)]
masks,mirrors,fx=[ast.literal_eval(line.split('=',1)[1]) for line in header[2:]]
flip=Image.Transpose.FLIP_LEFT_RIGHT
poses=[]
for i,runs in enumerate(masks):
    w,h=(26,17) if i<14 else (22,15) if i<22 else (32,20)
    image=spans(runs,w,h)
    reflected=spans(mirrors[i if i<14 else i+4],w,h)
    assert reflected.tobytes()==image.transpose(flip).tobytes(),i
    label=('Lee '+str(i) if i<14 else 'Jump '+str(i-14) if i<18
           else 'Flying kick '+str(i-18) if i<22 else 'Wang '+str(i-19))
    poses.append((label,image))
for i in range(3):
    poses.insert(22+i,('Wang '+str(i),spans(mirrors[14+i]).transpose(flip)))
for i in (8,9,10,11,21,22,23):
    label='Lee KO' if i<10 else 'Wang KO' if i==23 else 'High kick'
    poses.append((label+' '+str(i),spans(fx[i])))
sheet=Image.new('RGB',(9*136,4*102+4*186),(30,32,36))
draw=ImageDraw.Draw(sheet)
for i,(name,image) in enumerate(poses):
    x,y=i%9*136,i//9*102
    draw.text((x+4,y+1),name)
    sheet.paste(enlarge(image,4),(x+4,y+98-4*image.height))

for stage,(name,folder,base) in enumerate([('Tao','tao',1966),('Chen','chen-atlas',3742),
                                         ('Lang','late4',244),('Mu','late5',244)],2):
    for i in range(8 if stage==3 else 9):
        left=120 if (stage,i)==(5,8) else 128
        original=webnes(folder,base+8*i).crop((left,152,left+60,192))
        converted=pixels((root/f'actor-{stage}-{i}.raw').read_bytes(),30,20)
        x,y=136*i+4,408+186*(stage-2)
        draw.text((x,y+1),f'{name} {i}')
        sheet.paste(enlarge(original,2),(x,y+18))
        sheet.paste(enlarge(converted,4),(x,y+100))
        poses.append((name,converted))
sheet.save(root/'fighters-atlas.png')
print(len(poses),'fighter cells,',len(masks),'mirror pairs')

# Run the Mode 2 demo with --save first. Locate Lee by the smile in the
# emitted pixels, independent of the RAM coordinate used by the VGA test.
win=root/'win'
strip=Image.new('RGB',(6*152,144),(30,32,36))
draw=ImageDraw.Draw(strip)
draw.text((6,2),'WebNES')
strip.paste(enlarge(webnes(win,1625).crop((100,152,148,192)),3),(4,20))
smile=spans(fx[12],5,5)
for stage in range(1,6):
    frame=pixels((win/f'stage-{stage}.scan').read_bytes(),160,120)
    hits=[x for x in range(156) if frame.crop((x,82,x+5,87)).tobytes()==smile.tobytes()]
    assert len(hits)==1,stage
    x=hits[0]
    draw.text((152*stage+6,2),f'GT {stage}')
    strip.paste(enlarge(frame.crop((x-10,76,x+14,96)),6),(152*stage+4,20))
strip.save(win/'victories.png')

# These are VGA frames, including opponents, contact and scoring. Keep
# vertical and diagonal launches separate even though both use $05.
moves=[(7,'High kick'),('diagonal','Rising kick'),(2,'Punch'),(3,'Middle kick'),
       (8,'Low punch'),(6,'Sweep'),('vertical','Vertical jump'),('descending','Late kick')]
if (root/'demo/pose-7.scan').exists():
    sheet=Image.new('RGB',(4*238,2*190),(30,32,36))
    draw=ImageDraw.Draw(sheet)
    bg=(root/'arena.gtpixels').read_bytes()
    for i,(key,title) in enumerate(moves):
        data=(root/f'demo/pose-{key}.scan').read_bytes()
        xs=[k%160 for k in range(60*160,96*160)
            if data[k] in (19,39) and (k>=76*160 or data[k]!=bg[k])]
        assert xs, title
        x=max(16,min(98,(min(xs)+max(xs))//2-23))
        dest=(i%4*238+4,i//4*190)
        draw.text((dest[0],dest[1]+2),title)
        frame=pixels(data,160,120).crop((x,63,x+46,96))
        sheet.paste(enlarge(frame,5),(dest[0],dest[1]+20))
    sheet.save(root/'demo/attacks.png')
