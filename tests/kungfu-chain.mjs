// Compare the overhead swing and the hit pause with the Rev 1.4 PPU.
// The GT runs use controller input and inspect physical VGA passes only.
import assert from 'node:assert/strict';
import {execFileSync} from 'node:child_process';
import {readFileSync as read,writeFileSync as write} from 'node:fs';
import {Gigatron} from '../emulator/runjs/resources/gigatron.js';
import {findSysExec,loadGt1} from '../emulator/runjs/resources/gt1.js';
import {probe} from './kungfu-raster.mjs';

if(process.argv.includes('--webnes')){
 const dir='build/kungfu/chain-check';
 const pad=Array(350).fill(0);
 pad.fill(8,30,34);
 pad.fill(128,240,291);
 for(let i=291;i<=295;i+=2)pad[i]=2;
 write(dir+'.json',JSON.stringify(pad));
 const frames=Array.from({length:112},(_,i)=>i+238);
 execFileSync(process.execPath,['games/kungfu/reference.mjs','350',dir+'.json',dir,
   '--stage=3','--ram-only','--pixels='+frames.join(',')]);
 const white=frames.map(f=>{
  const picture=read(dir+'/'+f+'.rgba');
  let n=0;
  for(let i=156*256;i<157*256;i++)if(picture.readUInt32LE(4*i)===0xffffffff)n++;
  return n;
 });
 assert.equal(read(dir+'/295.ram')[0xdc],1);
 assert.deepEqual(white.slice(0,12),[8,8,12,12,16,16,16,16,12,12,8,8]);
 for(const f of frames)assert.equal(white[f-238]>0,f<300||f>=346,'PPU frame '+f);
 console.log('WebNES swing 238-299, hit stop 300-345, resumed at 346');
}

const rom=read('../../../build/emulator/resources/gigatron.rom');
for(const mode of [1,2])for(const attack of [false,true]){
 const file='build/kungfu-m'+mode+'.gt1',gt=read(file);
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
 let open=true,held=0,hit=0,last=0,stops=0,resumed=0;
 const widths=new Set();
 probe(cpu,vars,mode,{
  diff(f,i){
   if(i>=78*160&&i<80*160)assert.fail('mixed chain rows on refresh '+f);
  },
  show(f,pic){
   if(v('level')!==3||!r[vars.ticks+23]||v('bonus'))return;
   let white=0;
   for(let i=78*160+20;i<78*160+140;i++)if(pic[i]===63)white++;
   if(v('state')>=2||v('loss'))open=false;
   if(open&&(held||white)){
    assert(white,'missing swing on refresh '+f);
    held++;
    widths.add(white);
   }
   if(v('loss')>last)hit=f;
   if(hit&&f-hit>=36&&white){resumed++;hit=0;}
   last=v('loss');
   // Allow for impact and the pending PPU/GT transfer at either end.
   if(hit&&f-hit>=8&&f-hit<36){
    assert.equal(white,0,'chain fragment during recoil on refresh '+f);
    if(f-hit===35)stops++;
   }
  }
 });
 function input(n,key=0){
  cpu.inReg=key^255;
  for(let i=n*104200;i>0;i--)cpu.tick();
 }
 const tap=(key,delay=10)=>{input(4,key);input(delay);};
 input(40);
 tap(8);tap(16,50);tap(4);tap(4);tap(4);tap(1);tap(1);
 tap(64,45);tap(16,208);
 assert.equal(v('stageNumber'),3);
 for(let f=0;f<(attack?760:165);f++){
  const dx=v('enemy')-v('leeX');
  input(1,!attack?0:Math.abs(dx)>29?(dx>0?1:2):f%2?64:0);
 }
 assert(held>=30&&widths.size>=5,'incomplete swing');
 if(attack){
  assert(stops>=2,'missing repeated hits');
  assert(resumed>=2,'swing failed to resume after recoil');
 }
 console.log('Mode',mode,attack?'approach':'idle',held,'continuous refreshes,',stops,'complete hit stops,',resumed,'restarts');
}
