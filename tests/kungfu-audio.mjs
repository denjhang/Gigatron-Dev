import assert from 'node:assert/strict';
import {readFileSync as read,writeFileSync,existsSync} from 'node:fs';
import {execFileSync} from 'node:child_process';
import {Gigatron} from '../emulator/runjs/resources/gigatron.js';
import {findSysExec,loadGt1} from '../emulator/runjs/resources/gt1.js';
const cpu=new Gigatron({ramAddressWidth:17});
cpu.ram.fill(0);
const rom=read('../../../build/emulator/resources/gigatron.rom');
for(let i=0;i<cpu.rom.length;i++)cpu.rom[i]=rom.readUInt16BE(2*i);
const exec=findSysExec(cpu);
let boots=0;
for(let i=0;i<cpu.hz && boots<2;i++){
 cpu.tick();
 if(cpu.pc===0xaf||cpu.nextpc===exec) boots++;
}
assert.equal(boots,2);
const file=process.argv.includes('--trial')?'build/kungfu-m2.gt1':'build/kungfu.gt1';
const gt=read(file);
loadGt1(cpu,new DataView(gt.buffer,gt.byteOffset,gt.byteLength));
// Alternate diagonal jumps so Wang doesn't end the round during the first loop.
// Finish the extra title unpack before replaying the NES Start edge.
for(let c=0;c<12*104200;c++)cpu.tick();
const inputs=Array.from({length:1850},(_,f)=>f>=30&&f<34?8:f%55===0?(f/55%2?144:80):0);
const dir='build/kungfu/bgm';
if(!existsSync(dir+'/trace.json')||!existsSync(dir+'.json')||read(dir+'.json','utf8')!==JSON.stringify(inputs)){
 writeFileSync(dir+'.json',JSON.stringify(inputs));
 execFileSync(process.execPath,['games/kungfu/reference.mjs','1850',dir+'.json',dir,'--trace-only']);
}
const trace=JSON.parse(read(dir+'/trace.json'));
assert.deepEqual(trace.map(r=>r.buttons),inputs);
assert.ok(trace.slice(235).every(r=>r.state===5),'round ended before the loop');
const map=JSON.parse(read(file+'.map.json'));
const clock=map.fragments.find(f=>f.name==='ticks').start;
const actual=[],orders=new Set();
const wave=i=>Array.from({length:64},(_,j)=>cpu.ram[0x700+i+4*j]);
let table,previous;
for(let f=0;f<1850;f++){
 const key=inputs[f];
 cpu.inReg=255^((key&8?16:0)|(key&16?8:0)|(key&64?2:0)|(key&128?1:0));
 for(let c=0;c<104200;c++)cpu.tick();
 if(f>=34){
  const order=cpu.ram[0x4fb];
  if(previous!==undefined)assert.equal(order,(previous+4)&255,'noise wavX at '+f);
  orders.add(order); previous=order;
  table??=wave(0);
  assert.deepEqual(wave(0),table,'noise table at '+f);
 }
 actual.push([cpu.ram[clock],...[1,2,3,4].map(i=>{
  const base=256*i+250;
  return [cpu.ram[base],cpu.ram[base+2]+128*cpu.ram[base+3],i<=2?wave(i+1):null];
 })]);
}
assert.equal(orders.size,64);
assert.ok(table.every(v=>v===0||v===63));
assert.equal(table.filter(Boolean).length,32);
console.log('noise table stable, 64 wavX orders');
const first=actual.findIndex(a=>a[1][0]<127&&a[1][1]===Math.round(1789773*32768/(16*76*7812.5)));
assert.equal(first,32,'first pulse after Start');
const pulse=v=>v/(8128+100*v);
// Round exact half steps to even like the Contra table generator.
const gain=v=>{
 const full=13+Math.round(50*(pulse(v)-pulse(1))/(pulse(15)-pulse(1)));
 const value=full*82;
 const rounded=value%100===50?2*Math.round(value/200):Math.round(value/100);
 return v?127-Math.max(13,rounded):127;
};
const duty=['01000000','01100000','01111000','10011111'].map(seq=>
 Array.from({length:64},(_,j)=>63*Number(seq[j>>3])));
for(let i=0;i<2;i++){
 const regs=[0,0,0,0];
 let events=0;
 for(const frame of trace.slice(32,1826)){
  const f=frame.f;
  for(const [addr,value] of frame.apu){
   const r=addr-0x4000-4*i;
   if(r<0||r>=4)continue;
   regs[r]=value;
   if(r===2&&f<1825)events++;
  }
  const [level,step,waveform]=actual[first+f-32][1+i];
  const vol=regs[0]&15;
  assert.equal(level,gain(vol),'pulse '+i+' gain F'+f);
  if(!vol)continue;
  const timer=regs[2]+256*(regs[3]&7);
  const phase=Math.round(1789773*32768/(16*(timer+1)*7812.5));
  assert.equal(step,phase,'pulse '+i+' pitch F'+f);
  assert.deepEqual(waveform,duty[regs[0]>>6],'pulse '+i+' duty F'+f);
 }
 assert.equal(events,[97,121][i]);
 assert.deepEqual(actual[first+1793][1+i],actual[first][1+i],'loop restart');
 console.log('pulse',i+1,events,'WebNES notes, 1792 ticks, transition hold and loop restart matched');
}
