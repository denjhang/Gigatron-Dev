// Audio register capture for aleste-audio.py. --menu uses controller input only.
import {crc32,deflateSync} from 'node:zlib';
import {createHash} from 'node:crypto';
import assert from 'node:assert/strict';
import {readFileSync,writeFileSync,mkdirSync} from 'node:fs';
import {join} from 'node:path';
import {Gigatron} from '../emulator/runjs/resources/gigatron.js';
import {Vga, VSYNC, HSYNC} from '../emulator/runjs/resources/vga.js';
import {findSysExec,loadGt1} from '../emulator/runjs/resources/gt1.js';

const root = new URL('../build/',import.meta.url);
const rom = readFileSync(process.argv[2] || new URL('emulator/resources/gigatron.rom',root));
const gt = readFileSync(new URL('aleste-1.gt1',root));
const map = JSON.parse(readFileSync(new URL('aleste-1.gt1.map.json',root)));
assert.equal(createHash('sha256').update(gt).digest('hex'),map.sha256);
const symbols = Object.fromEntries(map.fragments.map(f=>[f.name,f.start]));
const cpu = new Gigatron({ramAddressWidth:17});
const {ram} = cpu;
const get = name=>ram[symbols[name]];
ram.fill(0xa5);
for(let i=0;i<cpu.rom.length;i++)cpu.rom[i]=rom.readUInt16BE(i*2);
const vga = new Vga({getContext:()=>({
    getImageData:()=>({data:new Uint8ClampedArray(640*480*4)}), putImageData(){}
})},cpu,{horizontal:{visible:640,pulse:96,backPorch:48},vertical:{visible:480,pulse:8,backPorch:27}});
const exec = findSysExec(cpu);
let boots=0;
for(let i=0;i<cpu.hz && boots<2;i++){
    cpu.tick();vga.tick();
    if(cpu.pc===0xaf || cpu.nextpc===exec)++boots;
}
assert.equal(boots,2);
loadGt1(cpu,new DataView(gt.buffer,gt.byteOffset,gt.length));

const zp=symbols.soundZp,tick=zp+18,request=zp+17,fx=zp+16;
let prev=ram[tick];
const menu=process.argv.includes('--menu');
const press=(key,frames=10)=>{
    cpu.inReg=255^key;
    for(let i=0;i<frames*104200;i++){
        if(i===104200)cpu.inReg=255;
        cpu.tick();
    }
};
// Clock real shots during a moving first-stage replay. Observe channel 2
// at each scanline instead of sampling only on logical tracker ticks.
if(process.argv.includes('--live')){
    // Begin before the first launch to include the entire first note.
    press(0,95);press(16,2);
    const trace=[];
    let previous=-1;
    for(let frame=-103;frame<480;frame++){
        cpu.inReg=frame<0?255:255^[0,1,0,2][Math.floor(frame/45)%4];
        for(let line=0;line<521;line++){
            for(let i=0;i<200;i++)cpu.tick();
            const key=ram[0x2fc]+256*ram[0x2fd],gain=ram[0x2fa];
            const state=key*256+gain;
            if(state!==previous)trace.push([frame*521+line,key,gain]);
            previous=state;
        }
    }
    assert.ok(get('lives')&&!get('title'));
    console.log(JSON.stringify(trace));
    process.exit(0);
}
let release=0;
function next(){
    for(let j=0;j<20000000;j++){
        if(release && !--release)cpu.inReg=255;
        cpu.tick();
        if(prev!==ram[tick]){prev=ram[tick];return;}
    }
    throw Error('audio stalled');
}
next();
// Keep the idle demo from issuing a stage song or gameplay effects
// while the test owns the PSG requests. Left on HOME is a no-op.
if(menu){
    press(8);press(8);assert.equal(get('cursor'),5);
    press(128,130);assert.equal(get('page'),14);assert.equal(get('playing'),0);
}else cpu.inReg=255^2;
let out={};
for(const [id,frames] of Object.entries(JSON.parse(process.argv[3]))){
    const [song,effect]=id.split('/').map(Number);
    if(menu){
        if(effect===1)press(4);
        if((effect || song)>1)press(1);
        assert.equal(get('cursor'),Number(!!effect));
        assert.equal(get(effect?'sfxChoice':'musicChoice'),(effect || song)-1);
        assert.equal(get('playing'),0);
        prev=ram[tick];cpu.inReg=255^128;release=104201;
    }else {ram[request]=song;ram[fx]=effect;}
    let rows=[];
    for(let j=0;j<frames;j++){
        next();
        rows.push([1,2,3,4].map(c=>{
            const k=c*256+250;
            return [ram[k+2]+256*ram[k+3],ram[k],ram[k+1]];
        }));
    }
    if(menu){
        assert.ok(rows.some(row=>row.some(([,a])=>a<127)),'silent '+id);
        press(0,2);
        if(effect && !process.argv.includes('--quick'))assert.equal(get('playing'),0,'effect end '+id);
    }
    out[id]=rows;
}
console.log(JSON.stringify({out,noise:[...ram.slice(0x700,0x800)].filter((v,i)=>!(i%4))}));
