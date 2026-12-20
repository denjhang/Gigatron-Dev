// Reproduce Mu retreating into the right pillar, then crossing Lee in flight.
// Drive the real menu and sample each lit pass at VGA OUT.
import assert from 'node:assert/strict';
import {readFileSync as read} from 'node:fs';
import {Gigatron} from '../emulator/runjs/resources/gigatron.js';
import {findSysExec,loadGt1} from '../emulator/runjs/resources/gt1.js';
import {probe} from './kungfu-raster.mjs';

const rom=read('../../../build/emulator/resources/gigatron.rom');
const arena=read('build/kungfu/arena.gtpixels');
const title=read('build/kungfu/title.gtpixels');
for(const mode of [1,2])for(const jumping of [false,true]){
 const file='build/kungfu-m'+mode+'.gt1';
 const gt=read(file);
 const vars=Object.fromEntries(JSON.parse(read(file+'.map.json')).fragments.map(f=>[f.name,f.start]));
 const cpu=new Gigatron({ramAddressWidth:17}),r=cpu.ram,v=name=>r[vars[name]];
 r.fill(0);
 for(let i=0;i<cpu.rom.length;i++)cpu.rom[i]=rom.readUInt16BE(i*2);
 const exec=findSysExec(cpu);
 let boots=0;
 for(let i=0;i<cpu.hz&&boots<2;i++){
  cpu.tick();
  if(cpu.pc===0xaf||cpu.nextpc===exec)boots++;
 }
 assert.equal(boots,2);
 loadGt1(cpu,new DataView(gt.buffer,gt.byteOffset,gt.byteLength));
 let seen=false,ready=false,checks=0,diving=0,edge=0;
 probe(cpu,vars,mode,{
  diff(f,i){
   if(ready&&i%160>=140&&i%160<144&&i>=52*160&&i<96*160)
    assert.fail('pillar changed between lit passes on refresh '+f);
  },
  show(f,pic){
   if(!ready){
    if(pic.equals(title))seen=true;
    if(v('level')!==5||!pic[96*160+16]||!r[vars.ticks+23])return;
    ready=true;
   }
   if(!pic[96*160+16]||v('level')!==5||!r[vars.ticks+23])return;
   for(let y=52;y<96;y++){
    const i=y*160+140;
    assert(pic.subarray(i,i+4).equals(arena.subarray(i,i+4)),
           'Mode '+mode+' missing wall at row '+y+' on refresh '+f);
   }
   checks++;
   if(v('state')===8)diving++;
   if(v('enemy')>=216)edge++;
  }
 });
 function input(n,key=0){
  cpu.inReg=key^255;
  for(let i=n*104200;i>0;i--)cpu.tick();
 }
 const tap=(key,delay=10)=>{input(4,key);input(delay);};
 input(40);
 assert(seen,'missing complete title');
 tap(8);tap(16,50);tap(4);tap(4);tap(4);
 for(let i=0;i<4;i++)tap(1);
 tap(64,45);tap(16,208);
 assert.equal(v('stageNumber'),5);
 for(let f=0;f<(jumping?1550:320);f++)input(1,jumping&&f%2?9:1);
 assert(checks>=260);
 assert(jumping?diving>0:edge>0,'did not exercise the intended Mu pose');
 console.log('Mode',mode,'wall checks',checks,'diving',diving,'at edge',edge);
}
