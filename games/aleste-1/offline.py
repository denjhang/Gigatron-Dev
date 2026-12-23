"""Build a self-contained local Aleste page from the same GT1 and both ROMs."""
from base64 import b64encode
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
WEB = ROOT / 'emulator/runjs'
BUILD = ROOT / 'build'


def encode(filename):
    data = (BUILD / filename).read_bytes()
    if filename.endswith('.rom') and len(data) != 131072:
        raise ValueError(filename)
    return b64encode(data).decode('ascii')


def main():
    # Reuse the emulator directly. An inline module runs under file://
    # without the HTTP loader or any of the remote UI dependencies.
    modules = ['gigatron', 'vga', 'audio', 'gt1', 'aleste']
    source = '\n'.join((WEB / 'resources' / (name+'.js')).read_text('utf8')
                       for name in modules)
    licenses = '\n'.join(path.read_text('utf8') for path in (WEB/'LICENSE', ROOT/'rom/LICENSE'))
    html = PAGE.replace('@LICENSES@', licenses).replace('@CORE@', source)
    html = html.replace('@GAME@', encode('aleste-1.gt1'))
    html = html.replace('@STOCK@', encode('emulator/resources/gigatron.rom'))
    html = html.replace('@FLIGHT@', encode('rom-lab/flight.rom'))
    output = BUILD / 'Aleste-1.html'
    output.write_text(html, encoding='utf8')
    print(output)


PAGE = """<!doctype html>
<html lang="en">
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>Aleste 1 · Gigatron</title>
<style>
*{box-sizing:border-box}
body{margin:0;background:#090f17;color:#edf4fa;font:15px system-ui;display:grid;place-items:center;min-height:100vh}
main{width:min(96vw,1000px,calc((100vh - 125px)*4/3));min-width:min(340px,95vw);margin:14px auto}
header,footer{display:flex;align-items:center;flex-wrap:wrap;gap:10px}
strong{font:700 17px monospace;letter-spacing:2px;margin-right:auto}
button{background:#192635;color:inherit;border:1px solid #405268;padding:7px 12px;border-radius:5px;cursor:pointer}
button[aria-pressed=true]{background:#69ead8;color:#05191d;border-color:#69ead8}
canvas{display:block;background:#000;width:100%;height:auto;image-rendering:pixelated;margin:12px 0}
canvas:fullscreen{object-fit:contain}
footer{font-size:13px;justify-content:space-between;color:#acc0d3}
kbd{font:bold 13px monospace;color:#fff}
</style>
<main>
<header><strong>ALESTE 1</strong>
<button id="stock">Standard</button><button id="flight">Flight</button>
<button id="audio">Enable sound</button><button id="full">Fullscreen</button></header>
<canvas id="screen" width="640" height="480"></canvas>
<footer><span><kbd>↑ ↓ ← →</kbd> Move</span><span><kbd>Page Up</kbd> Start / Pause</span>
<span><kbd>Delete</kbd> Fire / Confirm</span><span><kbd>Insert</kbd> Auto / Back</span></footer>
<p id="error" role="alert" hidden></p>
</main>
<!--
@LICENSES@
-->
<script type="module">
@CORE@
const el=id=>document.getElementById(id);
const decode=s=>new DataView(Uint8Array.from(atob(s),c=>c.charCodeAt(0)).buffer);
const cartridge=decode('@GAME@');
const roms={stock:'@STOCK@',flight:'@FLIGHT@'};
const canvas=el('screen');
let cpu,vga,sound,host,timer,last,cycles;
function boot(mode){
    clearInterval(timer);
    host?.dispose();
    const rom=decode(roms[mode]);
    cpu=new Gigatron({ramAddressWidth:17});
    for(let i=0;i<cpu.rom.length;i++)cpu.rom[i]=rom.getUint16(i*2);
    vga=new Vga(canvas,cpu,{
        horizontal:{visible:640,pulse:96,backPorch:48},
        vertical:{visible:480,pulse:8,backPorch:27}
    });
    const exec=findSysExec(cpu);
    let boots=0;
    for(let i=0;i<cpu.hz&&boots<2;i++){
        cpu.tick();vga.tick();
        if(cpu.pc===0xaf||cpu.nextpc===exec)boots++;
    }
    if(boots!==2)throw Error('ROM startup failed');
    loadGt1(cpu,cartridge);
    host=alesteHost(cpu,cartridge);
    if(sound)sound.cpu=cpu;
    for(const name of Object.keys(roms))el(name).setAttribute('aria-pressed',String(name===mode));
    cycles=0;
    last=performance.now();
    timer=setInterval(step,8);
}
function step(){
    const now=performance.now();
    const elapsed=sound?sound.elapsed(now/1000,true):Math.min((now-last)/1000,0.1);
    last=now;
    cycles+=elapsed*cpu.hz;
    const play=sound?.running;
    while(cycles>=1){
        cpu.tick();vga.tick();
        if(play)sound.tick();
        cycles--;
    }
    host?.();
}
function enableAudio(){
    if(!window.AudioContext&&!window.webkitAudioContext)return;
    if(!sound)sound=new Audio(cpu,8);
    if(sound.context.state==='suspended')sound.context.resume();
    el('audio').textContent=sound.mute?'Unmute':'Mute';
}
el('audio').onclick=()=>{
    if(sound)sound.mute=!sound.mute;
    enableAudio();
};
el('full').onclick=()=>canvas.requestFullscreen?.();
canvas.onclick=enableAudio;
const keys={ArrowRight:1,ArrowLeft:2,ArrowDown:4,ArrowUp:8,PageUp:16,PageDown:32,Insert:64,Delete:128};
window.addEventListener('keydown',event=>{
    const bit=keys[event.code];
    if(!bit)return;
    event.preventDefault();
    if(!event.repeat)enableAudio();
    cpu.inReg&=~bit;
});
window.addEventListener('keyup',event=>{cpu.inReg|=keys[event.code]||0;});
window.addEventListener('blur',()=>{cpu.inReg=255;});
function start(mode){
    try{boot(mode);}
    catch(error){el('error').hidden=false;el('error').textContent=error.message;}
}
for(const name of Object.keys(roms))el(name).onclick=()=>start(name);
start(location.hash==='#stock'?'stock':'flight');
</script>
</html>
"""


if __name__ == '__main__':
    main()
