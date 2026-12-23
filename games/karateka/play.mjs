import {machine} from './machine.mjs';
import {layout} from './viewport.mjs';
import {Campaign,TitleClock,HZ} from './campaign.mjs';

const $=id=>document.getElementById(id);
const ctx=document.querySelector('canvas').getContext('2d');
const query=new URLSearchParams(location.search);
if(query.has('scene'))location.replace('reference.html'+location.search);
async function file(name){
    const r=await fetch(name);
    if(!r.ok)throw Error(name);
    return r.arrayBuffer();
}
const [disk,title]=await Promise.all([file('karateka.dsk'),file('title.hgr')]);
const clock=new TitleClock(0);
const scenes=['片头','山崖','城门','宫殿','决战'];
let mode='title',paused=false,ready=false,last=0,vm,game,visible=1,positions;
let audio,volume,until=0,muted=false;
const sources=new Set();
function flush(){
    for(const s of sources)s.stop();
    sources.clear();until=0;
}
function soundState(){
    if(volume)volume.gain.value=muted?0:0.28;
    $('sound').textContent=muted||audio?.state!=='running'?'开启声音':'静音';
}
function attach(){
    if(!audio || !vm)return;
    vm.io.sampleRate(audio.sampleRate,1024);
    vm.io.addSampleListener(samples=>{
        if(mode==='title'||!ready||paused||muted||audio.state!=='running')return;
        const b=audio.createBuffer(1,samples.length,audio.sampleRate);
        b.copyToChannel(Float32Array.from(samples),0);
        const s=audio.createBufferSource();
        s.buffer=b;s.connect(volume);
        until=Math.max(audio.currentTime+0.025,until);
        s.onended=()=>sources.delete(s);
        sources.add(s);s.start(until);until+=b.duration;
    });
}
function enable(){
    if(!window.AudioContext)return;
    if(!audio){
        audio=new AudioContext();
        volume=audio.createGain();volume.connect(audio.destination);
        audio.onstatechange=soundState;
        attach();
    }
    if(!muted)audio.resume().catch(soundState);
    soundState();
}
function paint(){
    const view=mode==='title'||game.endingAt!==null?'apple':$('view').value;
    const native=view==='apple';
    const src=vm.render(visible);
    const frame=native?src:new ImageData(layout(src.data,view,...positions),160,120);
    if(ctx.canvas.width!==frame.width){
        ctx.canvas.width=frame.width;ctx.canvas.height=frame.height;
    }
    ctx.putImageData(frame,0,0);
}
let previousState;
function update(){
    const state=[mode,ready,paused,vm.bytes[0xd0],game.endingAt].join('/');
    if(state===previousState)return;
    previousState=state;
    $('menu').hidden=mode!=='title';
    $('back').hidden=$('pause').hidden=mode==='title';
    $('demo').hidden=mode!=='demo';
    $('touch').hidden=mode!=='play';
    $('pause').textContent=paused?'继续':'暂停';
    const atTitle=mode==='title';
    $('status').textContent=atTitle?'标题画面':!ready?'正在读盘…':
      (mode==='demo'?'自动演示':'游戏中')+' · '+(game.endingAt!==null?'结局':scenes[vm.bytes[0xd0]]??'读盘')+(paused?' · 已暂停':'');
    $('hint').textContent=atTitle?'按 Enter 开始，空闲 5 秒自动演示。':
      mode==='demo'?'演示由原盘实时运行。按 Enter、空格或点击画面返回标题。':
      '靠近对手前按空格摆好架势。按 P 暂停，按 Esc 返回标题。';
}
function titleScreen(){
    held='';flush();paused=false;ready=false;mode='title';positions=[0,0,0,0];visible=1;
    // Render the original credit page in a separate display buffer. No
    // title graphics or cold-start shortcuts are injected into game RAM.
    vm=machine({context:ctx});
    vm.bytes.set(new Uint8Array(title),8192);
    paint();
    const next=machine({disk,context:ctx,onPage(n){
        visible=n;
        const m=next.bytes;
        positions=[m[0x62],m[0x72],m[0xb6],m[0xb7]];
    }});
    vm=next;game=new Campaign(vm);
    attach();
    $('start').disabled=false;
    clock.clear(performance.now());update();
}
function begin(demo){
    if(mode!=='title')return;
    mode=demo?'demo':'play';paused=false;
    if(!demo)enable();
    last=performance.now();update();
}
function pause(value){
    if(mode==='title')return;
    release();paused=value;last=performance.now();
    if(paused)flush();
    else enable();
    update();
}
let held='',repeatAt=0;
const code=k=>({ArrowRight:21,ArrowLeft:8,Enter:13})[k]??
    (k.length===1?k.toUpperCase().charCodeAt(0):0);
function press(key){
    if(mode!=='play'||paused||!ready)return;
    const c=code(key);
    if(c&&c<128){
        held=key;repeatAt=key===' '?Infinity:performance.now()+260;
        vm.io.keyDown(c);
    }
}
function release(){held='';vm.io.keyUp();}
function loop(now){
    if(!document.hidden){
        if(!ready){
            const end=performance.now()+10;
            do{ready=game.prepare();}while(!ready && performance.now()<end);
            last=now;
        }
        if(mode==='title'){
            const left=clock.remaining(now);
            const notice=left?Math.ceil(left/1000)+' 秒后自动演示':'正在读盘…';
            if($('clock').textContent!==notice)$('clock').textContent=notice;
            if(!left)begin(true);
        }else if(ready&&!paused){
            if(mode==='play'&&held&&now>=repeatAt){
                vm.io.keyDown(code(held));repeatAt=now+125;
            }
            const elapsed=Math.max(0,Math.min(80,now-last));
            last=now;
            game.advance(Math.round(elapsed*HZ/1000),mode==='demo');
            if(mode==='demo' && game.finished)titleScreen();
            else{paint();update();}
        }
    }
    requestAnimationFrame(loop);
}
$('start').onclick=()=>begin(false);
$('back').onclick=()=>{release();titleScreen();};
$('pause').onclick=()=>pause(!paused);
$('sound').onclick=()=>{
    muted=audio?.state==='running'?!muted:false;
    enable();
};
$('view').onchange=()=>{$('view').blur();if(mode!=='title'&&ready)paint();};
ctx.canvas.onclick=()=>{
    if(mode==='demo')titleScreen();
    else if(mode==='title')begin(false);
    else pause(!paused);
};
window.addEventListener('keydown',e=>{
    if(e.altKey||e.metaKey||e.ctrlKey)return;
    if(mode==='title')clock.input(e.code,true,performance.now());
    if(e.target.matches('select')&&e.key!=='Escape')return;
    if(e.target.matches('button:focus-visible')&&['Enter',' '].includes(e.key)&&mode!=='demo')return;
    if(!code(e.key)&&!['Escape','ArrowUp','ArrowDown'].includes(e.key))return;
    e.preventDefault();
    if(e.repeat)return;
    if(mode==='title'){
        if(['Enter',' '].includes(e.key))begin(false);
    }else if(e.key==='Escape'||(mode==='demo'&&['Enter',' '].includes(e.key))){
        release();titleScreen();
    }else if(e.key.toLowerCase()==='p')pause(!paused);
    else press(e.key);
});
window.addEventListener('keyup',e=>{
    if(mode==='title')clock.input(e.code,false,performance.now());
    if(e.key===held)release();
});
for(const button of document.querySelectorAll('[data-k]')){
    button.onpointerdown=e=>{
        e.preventDefault();button.setPointerCapture(e.pointerId);
        press(button.dataset.k);
    };
    button.onlostpointercapture=release;
}
document.addEventListener('pointerdown',e=>{
    if(mode==='title')clock.input('p'+e.pointerId,true,performance.now());
});
for(const event of ['pointerup','pointercancel'])document.addEventListener(event,e=>{
    if(mode==='title')clock.input('p'+e.pointerId,false,performance.now());
});
window.addEventListener('blur',()=>{release();clock.clear(performance.now());});
document.addEventListener('visibilitychange',()=>{
    release();clock.clear(performance.now());
    if(document.hidden&&mode==='play')pause(true);
    if(document.hidden)flush();
    last=performance.now();
});
titleScreen();
requestAnimationFrame(loop);
