// Check the physical output, including partially drawn transition frames.
// The regular stage captures crop the side columns and cannot see leakage.
import assert from 'node:assert/strict';
import {readFileSync as read} from 'node:fs';
import {Gigatron} from '../emulator/runjs/resources/gigatron.js';
import {loadGt1,findSysExec} from '../emulator/runjs/resources/gt1.js';
import {HSYNC,VSYNC} from '../emulator/runjs/resources/vga.js';
import {loadExperiment} from '../rom/experiments/blit-test.mjs';

const name=process.argv[2]||'place';
const rom=name==='stock'?read('build/emulator/resources/gigatron.rom'):loadExperiment(name);
const gt=read('build/contra-plus.gt1');
const map=JSON.parse(read('build/contra-plus.gt1.map.json'));
const symbols=list=>Object.fromEntries(list.map(f=>[f.name,f.start]));
const first=symbols(map.fragments),late=symbols(map.overlay);
const cpu=new Gigatron({ramAddressWidth:17}),r=cpu.ram;
for(let i=0;i<65536;i++)cpu.rom[i]=rom.readUInt16BE(i*2);
let seed=17;
for(let i=0;i<r.length;i++)r[i]=(seed=Math.imul(seed,1664525)+1013904223)>>>24;
const exec=findSysExec(cpu);
let boot=0,starts=0,watch=false,prev=0,row=0,col=0,scans=0,leaks=0,dots=0;
const stages=new Set();
let replay;
for(let i=0;i<36000*104200;i++){
    cpu.tick();
    if(boot<2&&(cpu.pc===0xaf||cpu.nextpc===exec)&&++boot===2){
        replay=loadGt1(cpu,new DataView(gt.buffer,gt.byteOffset,gt.length),{allowReplay:true}).replayRequested;
    }
    if(boot===2&&cpu.pc===0x307&&r[22]===0&&r[23]===2)starts++;
    const falling=prev&~cpu.out;
    prev=cpu.out;
    if(falling&VSYNC){
        scans++;
        if(watch&&leaks)assert.fail(`${name} scan ${scans} has ${leaks} lit side dots`);
        if(starts===1&&r[first.state]===1&&!r[first.busy]&&!watch){
            watch=true;
            console.log(name,'title settled at',scans);
        }
        if(watch&&dots){
            const stage=starts===1?(r[first.state]===4?1:0):r[late.stage];
            if(stage&&!stages.has(stage)){
                stages.add(stage);
                console.log(name,'stage',stage,'at',scans);
            }
        }
        if(replay?.())break;
        row=-1;
        dots=leaks=0;
    }
    if(falling&HSYNC){row++;col=0;}
    // 144 horizontal porch/sync pixels, four pixels per dot, 35 lines
    // before visible video. The eight HUD rows use the unrestricted mode.
    if(watch&&row>=35+32&&row<35+480&&col>=36&&col<196&&(prev&63)){
        dots++;
        if(col<52||col>=180)leaks++;
    }
    col++;
}
assert(watch&&replay?.(),'did not reach the replay request');
assert.deepEqual([...stages],[1,2,3,4,5]);
console.log(name,scans,'VGA scans through Snow, clean margins');
