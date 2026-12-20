import fs from 'node:fs';
import vm from 'node:vm';
import {execFileSync} from 'node:child_process';
import {createHash} from 'node:crypto';
import {fileURLToPath} from 'node:url';
const root=fileURLToPath(new URL('../../../../../',import.meta.url));
const project=root+'build/WebNES/project/';
const rom=execFileSync('python',['-c',`import sys,zipfile,zlib
with zipfile.ZipFile(sys.argv[1]) as z:
 b=z.read(z.namelist()[0])
 assert len(b)==24592 and zlib.crc32(b[16:])==0x86cefc12
 sys.stdout.buffer.write(b)`,root+'games/Yie Ar Kung-Fu (Japan) (En) (Rev 1.4).zip']);
const ctx=vm.createContext(vm.constants.DONT_CONTEXTIFY);
ctx.window=ctx; ctx.console={log(){},warn:console.warn,error:console.error};
for(const [,src] of fs.readFileSync(project+'index_app.html','utf8').matchAll(/src="(js\/(?:utils|nes|interface)\/[^"]+\.js)"/g)){
 if(/mapper[1-9]|decompress7z/.test(src)) continue;
 vm.runInContext(fs.readFileSync(project+src,'utf8'),ctx,{filename:src});
}
const N=ctx.Nes;
N.dbLookup=(_,cb)=>cb(null,null);
N.calculateSha1=(b,i)=>createHash('sha1').update(b.subarray(i)).digest('hex');
const pixels=new Uint32Array(256*240);
const priority=new Uint8Array(pixels.length);
const board=new N.mainboard({writeToBuffer(layer,i,c){
 if(layer+1>=priority[i]){priority[i]=layer+1; pixels[i]=c|0xff000000;}
}});
board.enableSound(false);
const cart=new N.cartridge(board);
await new Promise((resolve,reject)=>cart._loadData('Kung Fu (J).nes',rom,e=>e?reject(e):resolve()));
board.loadCartridge(cart);
// Capture Wang without occlusion, keeping CPU execution and sprite-zero intact.
if(process.argv.includes('--hide-lee')){
 const render=board.renderBuffer.renderSpritePixel;
 board.renderBuffer.renderSpritePixel=function(index,...args){
  if(index<9 || index>=21) return render.call(this,index,...args);
 };
}
const pad=board.inputdevicebus.getJoypad(0);
const events=[];
const write=board.apu.writeToRegister;
board.apu.writeToRegister=function(addr,value){
 events.push([addr,value]);
 return write.call(this,addr,value);
};
const frames=Number(process.argv[2]??600);
// Stage-select captures are for art extraction and isolated stage tests.
// Normal input-only recordings never enter this branch.
const stage=Number(process.argv.find(a=>a.startsWith('--stage='))?.slice(8)||1);
if(!Number.isInteger(stage)||stage<1||stage>100)throw Error('stage 1..100');
const bonus=process.argv.includes('--bonus');
const spar=process.argv[3]==='spar'||process.argv[3]==='spar2';
const opponents=process.argv[3]==='spar2'?2:1;
const inputs=spar?[]:process.argv[3]==='wang'?Array.from({length:frames},(_,f)=>f>=30&&f<34?8:f>=285?128:0):process.argv[3]?JSON.parse(fs.readFileSync(process.argv[3],'utf8')):[];
const output=process.argv[4];
const snapshots=new Set((process.argv.find(arg=>arg.startsWith('--pixels='))??'').slice(9).split(',').map(Number));
if(output) fs.mkdirSync(output,{recursive:true});
const digest=data=>createHash('sha256').update(data).digest('hex');
const records=[];
for(let f=0;f<frames;f++){
 if(spar){
  const b=board.memory.ramPage,d=b[0xcb]-b[0xbb];
  inputs[f]=f>=30&&f<34?8:f<240||b[0]!==5||b[0xdc]>=9||b[0x68]>=opponents?0:Math.abs(d)>29?(d>0?128:64):f%2?2:0;
 }
 const buttons=inputs[f]??0;
 for(let i=0;i<8;i++) pad.pressButton(i,!!(buttons&(1<<i)));
 pixels.fill(board.renderBuffer.pickColour(board.ppu.getBackgroundPaletteIndex())|0xff000000);
 board.renderBuffer.clearBuffer();
 priority.fill(0);
 events.length=0;
 if(f===113&&(stage>1||bonus)){
  const ram=board.memory.ramPage;
  ram[0x61]=((Math.floor(stage/10)%10)<<4)|(stage%10);
  ram[0x63]=stage-1;
  ram[0x68]=bonus?0:(stage-1)%5;
  ram[0xf8]=Math.floor((stage-1)/5);
  ram[0x64]=Number(bonus);
 }
 // Isolated graphics extraction only. Never use this mode for input comparisons.
 const atlasStart=process.argv.includes('--chen-atlas')?3736:process.argv.includes('--tao-atlas')?1960:238;
 if(['--wang-atlas','--tao-atlas','--chen-atlas','--late-atlas'].some(k=>process.argv.includes(k)) && f>=atlasStart){
  const ram=board.memory.ramPage;
  ram[0xce]=Math.floor((f-atlasStart)/8)%9;
  ram[0x71]=152; ram[0x72]=0;
  ram[0xc2]=12; ram[0xdd]=0;
  if(process.argv.includes('--late-atlas')){
   ram[0xcb]=152;ram[0xca]=191;ram[0xcf]=0;
   ram[0xc3]=0;
  }
 }
 board.doFrame();
 const ram=Buffer.from(board.memory.ramPage);
 const rgba=Buffer.from(pixels.buffer);
 records.push({f,buttons,state:ram[0],ram:digest(ram),screen:digest(rgba),apu:events.slice()});
 if(output && !process.argv.includes("--trace-only")){
  fs.writeFileSync(output+'/'+f+'.ram',ram);
  if(!process.argv.includes('--ram-only') || snapshots.has(f))fs.writeFileSync(output+'/'+f+'.rgba',rgba);
 }
}
if(output) fs.writeFileSync(output+'/trace.json',JSON.stringify(records));
if(spar && output)fs.writeFileSync(output+'/inputs.json',JSON.stringify(inputs));
console.log({frames,unique:new Set(records.map(r=>r.screen)).size,
 writes:records.reduce((n,r)=>n+r.apu.length,0),trace:digest(JSON.stringify(records)),
 transitions:records.filter((r,i)=>r.state!==records[i-1]?.state).map(r=>[r.f,r.state])});
