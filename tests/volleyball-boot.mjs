import assert from 'node:assert/strict';
import {readFileSync as read, writeFileSync as write} from 'node:fs';
import {Gigatron} from '../emulator/runjs/resources/gigatron.js';
import {findSysExec,loadGt1} from '../emulator/runjs/resources/gt1.js';
import {existsSync} from 'node:fs';
import {createHash} from 'node:crypto';
const local='build/emulator/resources/gigatron.rom';
const dir='build/volleyball/';
const file=new URL(import.meta.url).searchParams.has('reference')?dir+'reference.gt1':'build/volleyball.gt1';
const gt=read(file),rom=read(existsSync(local)?local:'../../../'+local);
assert.equal(createHash('sha256').update(rom).digest('hex'),
 '3b3be025f31b1e9158d61b37ef7393e4fcd536f43ce89e707823c307e43c1e59','128k7s8 required');
assert.equal(createHash('sha256').update(gt).digest('hex'),JSON.parse(read(file+'.map.json')).sha256);
const vars=Object.fromEntries(JSON.parse(read(file+'.map.json')).fragments.map(f=>[f.name,f.start]));
const cpu=new Gigatron({ramAddressWidth:17});
const r=cpu.ram,v=(n,i=0)=>r[vars[n]+i],word=n=>v(n)+256*v(n,1);
r.fill(0);
for(let i=0;i<cpu.rom.length;i++)cpu.rom[i]=rom.readUInt16BE(2*i);
const exec=findSysExec(cpu);
let boots=0;
for(let i=0;i<cpu.hz&&boots<2;i++){
 cpu.tick();
 if(cpu.pc===0xaf||cpu.nextpc===exec)boots++;
}
assert.equal(boots,2);
loadGt1(cpu,new DataView(gt.buffer,gt.byteOffset,gt.byteLength));
function screen(){
 const buf=Buffer.alloc(19200);
 for(let y=0;y<120;y++){
  const p=r[256+2*y]*256;
  buf.set(r.subarray(p,p+160),160*y);
 }
 return buf;
}
export {cpu,r,v,vars,word,dir,screen};
