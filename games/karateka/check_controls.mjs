// Check the installed Karateka pad adaptor without changing the shared emulator.
import assert from 'node:assert/strict';
import {readFileSync as read} from 'node:fs';
const gt=new URL('../../build/karateka/web/gt/',import.meta.url);
const {Gamepad}=await import(new URL('gamepad.js',gt));
const main=read(new URL('main.js',gt),'utf8');
assert(!main.includes('PageDown'));
const html=read(new URL('index_128k.html',gt),'utf8');
assert(!html.includes('PageDown')&&html.includes('A+B'));
const keys={};
for(const [,name,list] of main.split('new Gamepad(cpu, {')[1].split('});')[0]
    .matchAll(/(\w+): \[(.*?)\]/g)){
    keys[name]=[...list.matchAll(/'([^']+)'/g)].map(m=>m[1]);
}
const cpu={},pad=new Gamepad(cpu,keys);
const buttons=Array.from({length:16},()=>({pressed:false}));
Object.defineProperty(globalThis,'navigator',{value:{getGamepads:()=>[{buttons,axes:[0,0]}]},configurable:true});
pad.enabled=true;
const down=key=>pad.onDown({key,preventDefault(){}});
const state=mask=>{pad.tick();assert.equal(cpu.inReg,255-mask);};
for(const key of ['PageDown','s','S','0','Tab','Escape','Enter']){down(key);state(0);}
buttons[8].pressed=true;state(0);
for(const [key,mask] of Object.entries({Delete:128,Insert:64,PageUp:16,' ':192,
    ArrowLeft:2,ArrowRight:1,ArrowDown:4,ArrowUp:8})){
    down(key);state(mask);pad.onUp({key});state(0);
}
down('Insert');down(' ');state(192);pad.onUp({key:' '});state(64);
down('Delete');state(192);pad.release();state(0);
buttons[0].pressed=true;state(128);
buttons[1].pressed=true;state(192);
buttons[9].pressed=true;state(208);
for(const file of ['native-inputs.bin','manual-pad.bin']){
    const stream=read(new URL('../../build/karateka/'+file,import.meta.url));
    assert(stream.every(mask=>!(mask&32)));
    console.log(file,stream.length,'actions, no Select');
}
console.log('GT keyboard, overlapping A+B, USB pad, Start and disabled Select OK');
