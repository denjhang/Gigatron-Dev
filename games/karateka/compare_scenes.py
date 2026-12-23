"""Contact sheets from recorded colour HGR and stock Mode 2 output only."""
import argparse
import csv
import gzip
import hashlib
import json
from pathlib import Path
import sys
import subprocess

import numpy as np
from PIL import Image,ImageDraw,ImageFont
sys.path.insert(0,str(Path(__file__).resolve().parent))
from apple_export import BASE,OUT,RGBA,RAM,RES,chapter5,DECODE

PAIR=BASE/'web/pair'
SHEETS=[
    ('coast','片头与上岸',[(0,6,'红色标题'),(0,73,'故事概要'),(1,1,'月下塔楼'),(0,233,'反派过场'),
                        (2,3,'攀上山崖'),(2,8,'上岸主题曲'),(2,14,'第一声脚步'),(2,31,'架势与首喊')]),
    ('campaign','从山崖到飞鹰',[(2,48,'第一场交手'),(2,1830,'经过守卫'),(3,255,'城门飞鹰'),(3,1233,'闸门落下'),
                            (4,7,'进入宫殿'),(4,329,'踢开第一道门'),(4,942,'击中飞鹰'),(4,983,'飞鹰战胜利曲')]),
    ('ending','决战与团聚',[(5,1,'决战初态'),(5,1049,'击倒反派'),(5,1055,'胜利音乐'),(5,1096,'接近公主'),
                         (5,1097,'拥抱第一帧'),(5,1102,'拥抱第二个姿势'),(5,1111,'抬腿'),(5,1118,'片尾')])]
def main(session):
    scan=json.loads((PAIR/'verified.json').read_bytes())
    audit=json.loads((PAIR/'verified-audit.json').read_bytes())
    assert scan['hash']==audit['hash']
    shots={(r['scene'],r['id']):r for r in audit['rows'] if r['id']}
    px=np.memmap(PAIR/'verified.bin',dtype='u1',mode='r').reshape(-1,120,160)
    page={(int(r['scene']),int(r['page'])):r for r in csv.DictReader((OUT/'browser/frames.csv').open())
          if int(r['loading'])==0 and (int(r['scene']) or int(r['loop'])==0)}
    tower=subprocess.check_output(['node','--input-type=module','-e',DECODE.replace('play-5/pages.hgr','web/pair/play-1.hgr')],cwd=BASE)
    assert len(tower)==RGBA
    fifth={}
    pick={n for s,n,_ in SHEETS[-1][2]}
    def add(f,mem,rgba,*args):
        if f['page'] in pick:fifth[f['page']]=rgba
    chapter5(add)
    dst=BASE/'comparison'/scan['hash'][:8]
    captures={}
    if session:
        folder,=list((BASE/'browser-captures').glob('*'+session))
        dst=BASE/'browser-video'/folder.name
        compare=json.loads((dst/'route.json').read_bytes())
        assert compare['physical']['gt1']==scan['hash'] and compare['complete']
        frames=list(csv.DictReader((dst/'route.csv').open()))
        captures={i:r for r in frames for i in range(int(r['v']),int(r['lastV'])+1)}
    dst.mkdir(exist_ok=True,parents=True)
    records=[]
    font=lambda size:ImageFont.truetype('msyh.ttc',size)
    for stem,title,group in SHEETS:
        sheet=Image.new('RGB',(1416,1292),'#101821')
        pen=ImageDraw.Draw(sheet)
        pen.text((26,16),title,fill='white',font=font(29))
        label='Apple II 决战通关存档' if stem=='ending' else 'Apple II 录制及塔楼快照' if stem=='coast' else 'Apple II 单次冷启动录制'
        src='浏览器 Canvas' if session else 'VGA 实扫'
        note='决战按事件配对，双方打法和时长不同' if stem=='ending' else '按原盘翻页号配对'
        pen.text((26,65),f'左图为 {label}     右图为 GT {src}，取每组扫描线首行     {note}     GT1 {scan["hash"][:8]}',font=font(18),fill='#adc1d5')
        for j,(scene,n,name) in enumerate(group):
            r=shots[scene,n]
            v=r['v']
            if scene==1:
                color=tower
            elif scene==5:
                color=fifth[n]
                if n in (1049,1055,1096):
                    # The final fight uses a different input policy. Pair
                    # semantic events only, never align hits by similarity.
                    if n==1096:c=scan['commits'][-2]
                    elif n==1049:c=next(c for c in scan['commits'] if c['stage']==4 and c['action']==1)
                    else:c=scan['commits'][next(e['n'] for e in scan['audio'] if e['id']==14)-1]
                    v=next(s['v'] for s in scan['scans'][c['v']:] if s['image']==c['image'])
            else:
                f=page[scene,n]
                buf=gzip.decompress((BASE/'apple-browser'/('%05d.gz'%int(f['chunk']))).read_bytes())
                k=int(f['offset'])+RAM
                color=buf[k:k+RGBA]
                assert hashlib.sha256(color).hexdigest()==f['rgba_sha256']
            orig=Image.frombytes('RGBA',RES,color).convert('RGB')
            assert v is not None,(scene,n)
            image=scan['scans'][v]['image']
            raw=px[image]
            sample=np.stack([raw%4,(raw//4)%4,raw//16],axis=-1)*85
            seq=''
            if session:
                observed=captures[v]
                blob=(folder/observed['file']).read_bytes()
                assert hashlib.sha256(blob).hexdigest()==observed['pngSha256']
                seq=int(observed['seq'])
                rgb=np.asarray(Image.open(folder/observed['file']).convert('RGB'))[::4,::4]
                assert np.array_equal(sample,rgb)
                sample=rgb
            second=Image.fromarray(sample)
            x,y=26+700*(j%2),112+292*(j//2)
            tag=f'{name}    Apple {scene} / {n}     GT VGA {v}'
            pen.text((x,y),tag,font=font(17),fill='#f7cc7f')
            for off,img in ((0,orig),(334,second)):
                sheet.paste(img.resize((320,240),Image.Resampling.NEAREST),(x+off,y+32))
            records.append(dict(name=name,source='play-5' if scene==5 else 'tower snapshot' if scene==1 else 'apple-browser',scene=scene,
                                page=n,vga=v,canvas=seq,hash=scan['hash']))
        sheet.save(dst/(stem+'-comparison.png'))
    with (dst/'comparisons.csv').open('w',newline='',encoding='utf-8-sig') as stream:
        writer=csv.DictWriter(stream,list(records[0]))
        writer.writeheader()
        writer.writerows(records)
    print(dst,len(records))

if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--session')
    main(parser.parse_args().session)
