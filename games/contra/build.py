"""Compile original player pose tables and user-supplied sprite images locally."""
import argparse
import base64
import hashlib
import html
import io
import json
from pathlib import Path
import re
import runpy
import shutil
import tempfile
import zipfile

from PIL import Image

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
SPRITES = 'docs/sprite_library/contra_sprites/'


def read_table(bank, label, size):
    line = bank.split('\n' + label + ':', 1)[1].strip().splitlines()[0]
    values = [int(v, 16) for v in re.findall(r'\$([0-9a-fA-F]{2})', line.split(';')[0])]
    if len(values) != size:
        raise ValueError(label)
    return values


def array(items):
    return '{' + ','.join(map(str, items)) + '}'


def sample(image, x, y, scale):
    # Choose an existing opaque color in each 2x2 cell. Favor details
    # over outlines on ties. A single corner pixel is transparent.
    colors = {}
    for j in range(y, min(y+scale, image.height)):
        for i in range(x, min(x+scale, image.width)):
            r, g, b, a = image.getpixel((i, j))
            if a:
                c = round(r/85) + 4*round(g/85) + 16*round(b/85)
                colors[c] = colors.get(c, 0) + 1
    if sum(colors.values()) < scale:
        return 0x10
    return max(colors, key=lambda c: (colors[c], bool(c)))


def header(archive, prefix, suffix, scale):
    bank = archive.read(prefix + 'src/bank2.asm').decode('utf-8-sig')
    table = lambda name, count: read_table(bank, name, count)
    runs = [array(table('player_frame_sprite_tbl_0' + str(i), 6)) for i in range(4)]
    still = table('player_small_seq_sprite_tbl', 3)
    curl = table('player_curled_sprite_code_tbl', 4)
    # Indices 24 and 25 select the upside-down half of the jump.
    curl[2:] = [n + 16 for n in curl[2:]]
    codes = set(still + curl + [n for i in range(4)
                                for n in table('player_frame_sprite_tbl_0' + str(i), 6)])
    poses = {}
    for left in (0, 1):
        for code in sorted(codes):
            flip = code >= 24
            raw = code - 16 if flip else code
            src = prefix + SPRITES + f'sprite_{raw:02x}{suffix}.png'
            image = Image.open(io.BytesIO(archive.read(src))).convert('RGBA')
            if image.width > 34 or image.height > 46:
                raise ValueError(src)
            rows = []
            for y in range(0, image.height, scale):
                row = [sample(image, x, y, scale) for x in range(0, image.width, scale)]
                rows.append(bytes(row[::-1] if left ^ flip else row))
            poses[left * 26 + code] = rows[::-1] if flip else rows

    # BLIT reads one source row per 256-byte page. Keep the GT stack above $f800.
    top = [0x90] * 256
    pages = {}
    addresses, widths, heights = ([0]*52 for _ in range(3))
    for index, rows in sorted(poses.items(), key=lambda item: (-len(item[1]), -len(item[1][0]))):
        w, h = len(rows[0]), len(rows)
        y, x = min((max(top[j:j+w]), j) for j in range(257-w))
        if y + h > 0xf8:
            raise ValueError('Player atlas overlaps stack')
        top[x:x+w] = [y+h]*w
        for off, row in enumerate(rows):
            pages.setdefault(y+off, bytearray(256))[x:x+w] = row
        addresses[index] = 256*y + x
        widths[index], heights[index] = w, h
    data = f'''#define SCALE {scale}
static const byte small_pose[3]={array(still)};
static const byte curl[4]={array(curl)};
static const byte running[4][6]={array(runs)};
static const unsigned addresses[52]={array(addresses)};
static const byte widths[52]={array(widths)}, heights[52]={array(heights)};
'''
    return data, pages


def gallery(archive, prefix, out):
    cards = []
    for path in sorted(archive.namelist()):
        if not path.startswith(prefix + SPRITES) or not path.lower().endswith(('.png','.gif')):
            continue
        data = archive.read(path)
        im = Image.open(io.BytesIO(data))
        name = html.escape(Path(path).stem)
        fmt = im.format.lower()
        encoded = base64.b64encode(data).decode()
        cards.append(f'<figure><div><img width="{im.width*3}" src="data:image/{fmt};base64,{encoded}" alt="{name}"></div>'
                     f'<figcaption>{name} · {im.width}×{im.height}</figcaption></figure>')
    out.write_text('''<!doctype html><html lang="zh"><meta charset=utf-8><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Contra · NES / US</title><style>
body{margin:4vw;background:#10171d;color:#e8eeed;font:15px system-ui}
h1{font-size:clamp(26px,4vw,52px);margin:0}p{color:#acc2c9}
input{background:#202c35;border:1px solid #54707d;padding:10px;color:white;font-size:16px}
main{display:grid;grid-template-columns:repeat(auto-fill,minmax(210px,1fr));gap:12px;margin-top:22px}
figure{margin:0;background:#23313b;border-radius:6px}div{height:168px;display:grid;place-items:center}
img{image-rendering:pixelated;max-width:100%;max-height:165px;object-fit:contain}
figcaption{padding:12px;background:#1a252e;color:#b3d3da;font:13px monospace}
</style><h1>Contra · NES / US</h1><p>美版精灵图 · ZIP 原始文件 · 尺寸以原图为准</p>
<input type=search placeholder="按文件名搜索" aria-label="按文件名搜索"> <output></output><main>''' +
                   ''.join(cards) + '''</main><script>
const input=document.querySelector('input'),cards=[...document.querySelectorAll('figure')];
function filter(){let n=0;for(const f of cards){f.hidden=!f.textContent.includes(input.value.trim().toLowerCase());if(!f.hidden)n++}
document.querySelector('output').textContent=n+' / '+cards.length}
input.oninput=filter;filter()</script></html>''', encoding='utf-8')
    print('US images:', len(cards))


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--project', type=Path, default=ROOT, help='Project containing the ZIP, GLCC and output build directory')
    project = parser.parse_args().project.resolve()
    out = project / 'build'
    out.mkdir(exist_ok=True)
    build = runpy.run_path(str(ROOT / 'scripts/build.py'))
    compile_gt1 = build['compile_gt1']
    cc = project / 'toolchain/glcc-20251127-2.6.37/lib/gigatron-lcc/glcc'
    if not cc.is_file():
        cc = build['GLCC'] / 'lib/gigatron-lcc/glcc'
    with zipfile.ZipFile(project / 'games/nes-contra-us-main.zip') as archive:
        prefix, = [n[:-len('src/bank2.asm')] for n in archive.namelist() if n.endswith('src/bank2.asm')]
        gallery(archive, prefix, out/'contra-us.html')
        for suffix, name, scale in [('', 'contra-p1', 2), ('_p2', 'contra-p2', 2),
                                    ('', 'contra-native-p1', 1), ('_p2', 'contra-native-p2', 1)]:
            with tempfile.TemporaryDirectory(dir=out) as temp:
                work = Path(temp)
                for src in ['player.c','rect.s']:
                    shutil.copyfile(HERE/src, work/src)
                code, pages = header(archive, prefix, suffix, scale)
                (work/'poses.h').write_text(code, encoding='ascii')
                overlay = (ROOT/'games/block-shooter/game.ovl').read_text(encoding='utf-8')
                overlay += '\nsegments[-1:] = [(0xdc0,0x8240,None,None,0),(0x6800,0x9000,None,None,7),(0x7fc,0xf800,None,None,0)]\n'
                (work/'player.ovl').write_text(overlay, encoding='utf-8')
                compile_gt1.__globals__['BUILD'] = work
                compile_gt1(cc, work, name, 'player.ovl', ['player.c','rect.s'])
                gt1 = work / (name+'.gt1')
                file = gt1.read_bytes()
                pos = 0
                while file[pos]:
                    start = int.from_bytes(file[pos:pos+2], 'big')
                    size = file[pos+2] or 256
                    if start < 0xf800 and start+size > 0x9000:
                        raise ValueError('Program overlaps sprite pages')
                    pos += 3+size
                if pos != len(file)-3:
                    raise ValueError('GT1 entry')
                chunks = b''.join(bytes([y,0,0])+row for y,row in sorted(pages.items()))
                data = file[:pos]+chunks+file[pos:]
                sidecar = work/(gt1.name+'.map.json')
                mapping = json.loads(sidecar.read_text(encoding='utf-8'))
                mapping['sha256'] = hashlib.sha256(data).hexdigest()
                sidecar.write_text(json.dumps(mapping,indent=2),encoding='utf-8')
                gt1.write_bytes(data)
                sidecar.replace(out/sidecar.name)
                gt1.replace(out/gt1.name)
                print(name, len(data), mapping['sha256'])


if __name__ == '__main__':
    main()
