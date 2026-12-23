// Full input-only Apple2js run. Capture at the boundaries of the original
// disk overlays, so graphics, combat and sound can be checked independently.
import {readFileSync as read, writeFileSync as write, mkdirSync} from 'node:fs';
import {fileURLToPath} from 'node:url';
import assert from 'node:assert/strict';
import {machine} from '../../build/karateka/web/machine.mjs';
import {Campaign,HZ} from './campaign.mjs';

process.chdir(fileURLToPath(new URL('../../build/karateka/',import.meta.url)));
globalThis.window=globalThis;
const disk=Uint8Array.from(read('web/karateka.dsk')).buffer;
const entries=[0xb77c,0x250,0x2b4,0xb700,0xb700,0x1bf9];
const scenes=[], input=[];
let current=null;
const vm=machine({disk,onPage(page,ram,t){
    if(!current)return;
    current.pages.push(Buffer.from(ram));
    current.times.push([t+1-current.start.cycles,page]);
    current.actors.push(Buffer.from(m.subarray(0,256)));
},onEdge(t){if(current)current.edges.push(t+1-current.start.cycles);}});
const {cpu,bytes:m,io}=vm;
const run=new Campaign(vm);
const tap=run.tap.bind(run);
run.tap=key=>{
    input.push([cpu.getCycles(),key]);
    if(current)current.keys.push([cpu.getCycles()-current.start.cycles,key]);
    tap(key);
};
function start(n){
    const path='play-'+n+'/';
    mkdirSync(path,{recursive:true});
    current={path,n,start:cpu.getState(),key:io.read(0xc0,0),page:vm.page,
        keys:[],times:[],pages:[],actors:[],edges:[],seen:new Uint8Array(65536),events:[]};
    write(path+'entry.ram',m);
}
function finish(){
    const {path,n,start,key,page,keys,times,pages,actors,edges,seen,events}=current;
    const end=cpu.getState();
    const pcs=[];
    seen.forEach((v,i)=>{if(v)pcs.push(i);});
    const info={n,start,key,page,end,keys,times,events,pcs};
    const audio=Buffer.alloc(edges.length*4);
    edges.forEach((v,k)=>audio.writeUInt32LE(v,k*4));
    write(path+'edges.bin',audio);
    write(path+'pages.hgr',Buffer.concat(pages));
    write(path+'actors.bin',Buffer.concat(actors));
    write(path+'exit.ram',m);
    write(path+'run.json',JSON.stringify(info));
    scenes.push({n,start:start.cycles,end:end.cycles,pc:end.pc,flips:times.length,edges:edges.length,addresses:pcs.length});
    console.log(scenes.at(-1));
    current=null;
}
const hooks=new Uint8Array(65536);
for(const addr of [0x6400,0x6540,0x6811,0x6b00,0x6e69,0x7366,0x7207,0x7600,0xd00,0xdc0,
                   0xc40,0xc43,0xc46,0xc49,0xc4c,0xc4f,0xc52,0xb819])hooks[addr]=1;
function trace(){
    const pc=cpu.getPC();
    if(!current){
        if(pc!==entries[scenes.length])return;
        // The resident Disk II loader itself also executes at $B700
        // before its page is replaced by the gate / palace overlay.
        if(pc===0xb700 && (m[pc]!==0xa9||m[pc+1]!==scenes.length-1))return;
        start(scenes.length);
    }
    if(pc===0x300||pc===0xc600){finish();return;}
    current.seen[pc]=1;
    if(hooks[pc]){
        const {a,x,y,sp,cycles}=cpu.getState();
        const caller=m[257+sp]+256*m[258+sp]-2;
        current.events.push([cycles-current.start.cycles,current.times.length,pc,caller,a,x,y,
          m[0x20],m[0x21],m[0x22],m[0x2c],m[0x3e],m[0x4d],m[0xf7]+256*m[0xf8],m[0xba],m[0x9b]>>7]);
    }
}
cpu.stepCycles=n=>cpu.stepCyclesDebug(n,trace);
while(!run.prepare()){}
while(!run.finished && run.at<1210*HZ)run.advance(HZ/10,true);
assert(run.finished);
finish();
assert.equal(scenes.length,6);
write('full-input.json',JSON.stringify({scenes,input}));
