"""Show the same WebNES and GT input frames at equal playfield size."""
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

folder=Path(__file__).resolve().parents[1]/'build/kungfu/match'
panels=[]
for frame in (25,140,240,290,330):
    src=Image.frombytes('RGBA',(256,240),(folder/f'{frame}.rgba').read_bytes())
    raw=(folder/f'{frame}.gt').read_bytes()
    assert len(raw)==160*120
    rgb=bytes(85*((p>>shift)&3) for p in raw for shift in (0,2,4))
    actual=Image.frombytes('RGB',(160,120),rgb)
    # Both machines use their actual pixel values and integer enlargement.
    # Exclude only the GT's two 16-pixel pillarboxes.
    left=src.convert('RGB').resize((512,480),Image.Resampling.NEAREST)
    right=actual.crop((16,0,144,120)).resize((512,480),Image.Resampling.NEAREST)
    panel=Image.new('RGB',(1032,480),(32,32,32))
    panel.paste(left)
    panel.paste(right,(520,0))
    panel.save(folder/f'compare-{frame}.png')
    if frame>=240:panels.append(panel.crop((0,304,1032,384)))
sheet=Image.new('RGB',(1032,240))
for i,panel in enumerate(panels):sheet.paste(panel,(0,i*80))
sheet.save(folder/'fighters.png')

# First active frame, recoil, and the two sides of both transitions. Keep
# the frame numbers in the gutter, outside the actual emulator pixels.
def caption(size):
    try:
        return ImageFont.truetype('consola.ttf',size)
    except OSError:
        return ImageFont.load_default(size=size)

frames=(-1,0,4,38,39)
width,height=36*6,20*6
half=64+width*2+8
grid=Image.new('RGB',(half*2+8,36+len(frames)*(height+4)),(24,28,34))
draw=ImageDraw.Draw(grid)
for group,(scene,first,x) in enumerate((('hit',300,68),('match',330,55))):
    root=folder.parent/scene
    left=group*(half+8)
    for column,label in enumerate(('WebNES','GT')):
        draw.text((left+64+column*(width+4)+width//2,18),label,
                  font=caption(18),fill='white',anchor='mm')
    for index,offset in enumerate(frames):
        f=first+offset
        top=36+index*(height+4)
        draw.text((left+32,top+height//2),f'F{f}',font=caption(16),anchor='mm',
                  fill='#ffe18c' if 0<=offset<39 else '#b3bcc9')
        raw=(root/f'{f}.fxgt').read_bytes()
        assert len(raw)==160*120
        rgb=bytes(85*((c>>k)&3) for c in raw for k in (0,2,4))
        gt=Image.frombytes('RGB',(160,120),rgb).crop((x,76,x+36,96))
        src=Image.frombytes('RGBA',(256,240),(root/f'{f}.rgba').read_bytes())
        nes=src.crop((2*x-32,152,2*x+40,192)).convert('RGB')
        for column,screen in enumerate((nes,gt)):
            grid.paste(screen.resize((width,height),Image.Resampling.NEAREST),
                       (left+64+column*(width+4),top))
grid.save(folder/'impact-comparison.png')

# Raw VGA samples, not the offscreen composition surface. Compare at
# identical scale including the area above the fighters used by scores.
if (folder.parent/'hit/345.scan').is_file() and (folder/'240.scan').is_file():
    def mode(path):
        tag=path/'scan-mode.txt'
        return tag.read_text() if tag.exists() else 'm1'
    target=mode(folder)
    assert target==mode(folder.parent/'hit'),'capture both scenes with the same build'
    legend={'m1':'Mode 1','m2':'Mode 2','ref':'Reference'}[target]
    w,h=48*6,24*6
    sheet=Image.new('RGB',(2*w+8,2*h+40),(24,28,34))
    labels=ImageDraw.Draw(sheet)
    for col,name in enumerate(('WebNES','GT '+legend)):
        labels.text(((w+8)*col+w//2,17),name,font=caption(18),fill='white',anchor='mm')
    for row,(scene,frame,x) in enumerate((('match',240,72),('hit',345,62))):
        base=folder.parent/scene
        raw=(base/f'{frame}.scan').read_bytes()
        gt=Image.frombytes('RGB',(160,120),bytes(85*((v>>k)&3) for v in raw for k in (0,2,4)))
        nes=Image.frombytes('RGBA',(256,240),(base/f'{frame}.rgba').read_bytes())
        for col,pic in enumerate((nes.crop((2*x-32,144,2*x+64,192)),gt.crop((x,72,x+48,96)))):
            sheet.paste(pic.resize((w,h),Image.Resampling.NEAREST),((w+8)*col,36+(h+4)*row))
    sheet.save(folder/(legend.lower().replace(' ','')+'-vga.png'))
