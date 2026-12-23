// Single pass from the Disk II reset vector. The first attract loop is
// untouched. Start a game in the next loop using the recorded keyboard
// timings, relative to actual overlay entry, never a RAM snapshot.
import {machine} from './machine.mjs';
const status=document.querySelector('output'), canvas=document.querySelector('canvas');
const ctx=canvas.getContext('2d');
const request=async path=>{const r=await fetch(path);if(!r.ok)throw Error(path+' '+r.status);return r};
const disk=await (await request('karateka.dsk')).arrayBuffer();
const inputs=await (await request('keys')).json();
const hz=1023000,entries=[0xb77c,0x250,0x2b4,0xb700,0xb700,0x1bf9];
const listen=new Set([0xd00,0xdc0,0xc40,0xc43,0xc46,0xc49,0xc4c,0xc4f,0xc52]);
let scene=-1,loading=true,base=0,page=0,loop=0,pos=0,seq=0,total=0,end=0,bytes=[],frames=[],events=[],edges=[],keys=[],audio=0;
const vm=machine({disk,context:ctx,onPage(n,ram,t){
    const pixels=vm.render(n);
    ctx.putImageData(pixels,0,0);
    if(!loading)page++;
    frames.push({t:t+1,n,scene,loading,loop,page,regs:cpu.getState()});
    // Every visible HGR page and the full 48K RAM are saved losslessly,
    // together with the emulator's actual Apple II colour rendering.
    bytes.push(m.slice(),pixels.data.slice());
    total++;
},onEdge(t){edges.push(t+1);audio++}});
const {cpu,bytes:m,io}=vm;
function trace(){
    const pc=cpu.getPC();
    if(loading){
        if(pc!==entries[scene+1]||(pc===0xb700&&(m[pc]!==0xa9||m[pc+1]!==scene)))return;
        scene++;loading=false;page=pos=0;base=cpu.getCycles();
        events.push({type:'overlay',scene,base,regs:cpu.getState()});
        return;
    }
    if(pc===0x300||pc===0xc600){
        events.push({type:'exit',scene,page,regs:cpu.getState()});
        loading=true;return;
    }
    if(!scene&&pc===0xb77c){
        loop++;base=cpu.getCycles();page=pos=0;
        events.push({type:'loop',scene,loop,base});return;
    }
    if(pc<=0xdc0&&pc>=0xc40&&listen.has(pc)){
        events.push({type:'sound',scene,loop,page,regs:cpu.getState(),edge:audio,music:m[247]+256*m[248],voice:m[186],variant:m[155]>>7});
    }
    if(!scene&&!loop)return;
    const input=inputs[scene][pos];
    if(input&&cpu.getCycles()-base>=input[0]){
        io.keyDown(input[1]);io.keyUp();
        keys.push([cpu.getCycles(),scene,page,input[1]]);pos++;
    }
    if(scene===5&&page>=1118&&!end)end=cpu.getCycles()+hz*30;
}
async function post(path,body){
    const r=await fetch(path,{method:'POST',body});
    if(!r.ok)throw Error(path+' '+r.status);
}
async function flush(final){
    const info={seq,scene,loop,base,page,total,audio,t:cpu.getCycles(),end,frames,events,keys,final};
    const header=new TextEncoder().encode(JSON.stringify(info));
    const raw=new Blob([new Uint32Array([header.length,edges.length]),header,new Uint32Array(edges),...bytes]);
    const gz=await new Response(raw.stream().pipeThrough(new CompressionStream('gzip'))).blob();
    await post('chunk/'+seq,gz);
    status.textContent=Math.floor(info.t/hz)+' s · '+total+' frames · '+audio+' speaker edges · scene '+scene+(final?' · saved':'');
    frames=[];bytes=[];keys=[];edges=[];events=[];seq++;
}
async function take(){
    await post('begin','');
    while(cpu.getCycles()<(end||hz*1600)){
        cpu.stepCyclesDebug(170500,trace);io.tick();
        if(frames.length>=15||edges.length>=4000||events.length>=24)await flush(false);
        if(frames.length)await new Promise(resolve=>setTimeout(resolve,0));
    }
    await flush(true);
}
document.querySelector('button').onclick=async function(){
    this.disabled=true;
    try{await take()}catch(e){status.textContent=e.toString();throw e}
};
status.textContent='Disk II ready';
