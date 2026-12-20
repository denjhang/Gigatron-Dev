// Run from the worktree root with Node 24 after build.py --mode 1.
// Use the web emulator's native scanout and never send a controller input.
import {readFileSync as read,writeFileSync as write,mkdirSync} from 'node:fs';
import {crc32,deflateSync} from 'node:zlib';
import assert from 'node:assert/strict';
import {Gigatron} from '../../emulator/runjs/resources/gigatron.js';
import {Vga} from '../../emulator/runjs/resources/vga.js';
import {findSysExec,loadGt1} from '../../emulator/runjs/resources/gt1.js';

const cpu=new Gigatron({ramAddressWidth:17});
const rom=read('../../../build/emulator/resources/gigatron.rom');
cpu.ram.fill(0);
for(let i=0;i<cpu.rom.length;i++)cpu.rom[i]=rom.readUInt16BE(2*i);
const exec=findSysExec(cpu);
let boots=0;
for(let i=0;i<cpu.hz&&boots<2;i++){
 cpu.tick();
 if(cpu.pc===0xaf||cpu.nextpc===exec)boots++;
}
assert.equal(boots,2);
const gt=read('build/kungfu-m1.gt1');
loadGt1(cpu,new DataView(gt.buffer,gt.byteOffset,gt.byteLength));
const dir='games/kungfu/screenshots/';
const frames=new Map([
 [120,'title'],
 [640,'wang'],
 [842,'score-200'],
 [1066,'score-300'],
 [1935,'tao'],
 [3420,'chen'],
 [5150,'bonus'],
 [5945,'lang'],
 [7465,'mu'],
 [8725,'gong'],
]);
mkdirSync(dir,{recursive:true});
const canvas={getContext:()=>({
 getImageData:(x,y,w,h)=>({data:new Uint8ClampedArray(w*h*4)}),
 putImageData(){}
})};
const vga=new Vga(canvas,cpu,{
 horizontal:{frontPorch:16,pulse:96,backPorch:48,visible:640},
 vertical:{frontPorch:6,pulse:8,backPorch:27,visible:480}
});
function word(n){const b=Buffer.alloc(4);b.writeUInt32BE(n);return b;}
function chunk(type,data=Buffer.alloc(0)){
 const body=Buffer.concat([Buffer.from(type),data]);
 return Buffer.concat([word(data.length),body,word(crc32(body))]);
}
function save(name,rgba){
 const w=640,h=480,stride=w*4;
 const rows=Buffer.alloc((1+stride)*h);
 for(let y=0;y<h;y++)rows.set(rgba.subarray(y*stride,(y+1)*stride),y*(1+stride)+1);
 const header=Buffer.concat([word(w),word(h),Buffer.from([8,6,0,0,0])]);
 write(dir+name+'.png',Buffer.concat([Buffer.from('89504e470d0a1a0a','hex'),chunk('IHDR',header),
  chunk('IDAT',deflateSync(rows)),chunk('IEND')]));
}
let f=0;
vga.onFrame=pixels=>{
 if(frames.has(f)){
  // Mode 1 displays three identical scanlines and leaves the fourth dark.
  const data=Buffer.from(pixels.buffer,pixels.byteOffset,pixels.byteLength);
  const lines=[0,0,0,0];
  for(let y=0;y<480;y++){
   for(let i=y*2560;i<(y+1)*2560;i+=4){
    if(data[i]|data[i+1]|data[i+2]){lines[y%4]++;break;}
   }
  }
  assert(lines[0]>0 && lines[0]===lines[1] && lines[1]===lines[2] && !lines[3],
         'Expected Mode 1 scanlines at frame '+f+' but got '+lines);
  save(frames.get(f),pixels);
 }
 f++;
};
cpu.inReg=255;
const last=Math.max(...frames.keys());
while(f<=last){cpu.tick();vga.tick();}
console.log('Mode 1 VGA frames',f);
