// Isolate OSC4 in the running GT ROM and replay the matching NES noise writes.
import assert from 'node:assert/strict';
import {readFileSync,writeFileSync} from 'node:fs';
import vm from 'node:vm';

const rate=31250;
function wav(path,samples){
 const data=Buffer.alloc(44+2*samples.length);
 data.write('RIFF');data.writeUInt32LE(data.length-8,4);
 data.write('WAVEfmt ',8);data.writeUInt32LE(16,16);
 data.writeUInt16LE(1,20);data.writeUInt16LE(1,22);
 data.writeUInt32LE(rate,24);data.writeUInt32LE(rate*2,28);
 data.writeUInt16LE(2,32);data.writeUInt16LE(16,34);
 data.write('data',36);data.writeUInt32LE(data.length-44,40);
 let dc=samples[0],peak=0;
 const values=samples.map(v=>{
  dc+=(v-dc)*.01;
  peak=Math.max(peak,Math.abs(v-dc));
  return v-dc;
 });
 assert.ok(peak>0,'silent capture '+path);
 values.forEach((v,i)=>data.writeInt16LE(Math.round(24000*v/peak),44+2*i));
 writeFileSync(path,data);
}

export function captureNoise(cpu,trace,scenario){
 const ctx=vm.createContext({console:{log(){}}});
 for(const file of ['Blip_Buffer','Blip_Synth','Nes_Oscs','Nes_Apu']){
  const path='../../../build/WebNES/project/js/nes/apulib/'+file+'.js';
  vm.runInContext(readFileSync(path,'utf8'),ctx);
 }
 const apu=new ctx.Nes.Nes_Apu(),buf=new ctx.Nes.Blip_Buffer();
 buf.clock_rate(1789773);
 buf.sample_rate(rate);
 apu.osc_output(3,buf);
 apu.write_register(0,0x4015,8);
 const gt=[],nes=[];
 const onset=scenario==='hit'?301:330;
 for(const {f,buttons,apu:writes} of trace.slice(238,onset+16)){
  cpu.inReg=255^((buttons&128?1:0)|(buttons&2?64:0));
  for(const [a,v] of writes)if(a>=0x400c && a<=0x400f)apu.write_register(0,a,v);
  apu.end_frame(29781);buf.end_frame(29781);
  const frame=new Float32Array(buf.samples_avail());
  buf.read_samples(frame,frame.length);
  if(f>=onset-5)nes.push(...frame);
  for(let c=0;c<104200;c++){
   cpu.ram[0x1fa]=cpu.ram[0x2fa]=cpu.ram[0x3fa]=127;
   const prev=cpu.out;
   cpu.tick();
   if(f>=onset-5 && (cpu.out&64) && !(prev&64))gt.push(cpu.outx>>4);
  }
 }
 assert.equal(gt.length,21*521);
 const audible=Array.from({length:21},(_,i)=>new Set(gt.slice(i*521,(i+1)*521)).size);
 console.log(scenario,'levels per frame',audible.join(' '));
 assert.ok(audible.slice(5,9).some(v=>v>1),'no GT noise at impact');
 const name='build/kungfu/'+(scenario==='hit'?'hit':'hurt');
 wav(name+'-gt.wav',gt);
 wav(name+'-webnes.wav',nes);
 console.log(name,'isolated noise, GT HSYNC samples',gt.length,'WebNES samples',nes.length);
}

export function comparison(){
 const chunks=[];
 for(const event of ['hit','hurt']){
  const clips=['webnes','gt'].map(platform=>
   readFileSync('build/kungfu/'+event+'-'+platform+'.wav').subarray(44));
  for(let repeat=0;repeat<2;repeat++)chunks.push(...clips);
  chunks.push(Buffer.alloc(rate));
 }
 const header=readFileSync('build/kungfu/hit-gt.wav').subarray(0,44);
 const combined=Buffer.concat([header,...chunks]);
 combined.writeUInt32LE(combined.length-8,4);
 combined.writeUInt32LE(combined.length-44,40);
 writeFileSync('build/kungfu/noise-ab.wav',combined);
}
