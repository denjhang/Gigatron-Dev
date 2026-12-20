import assert from 'node:assert/strict';
import {readFileSync as read} from 'node:fs';
import {Gigatron} from '../emulator/runjs/resources/gigatron.js';
import {findSysExec,loadGt1} from '../emulator/runjs/resources/gt1.js';

const file='build/kungfu-m2.gt1',gt=read(file),rom=read('../../../build/emulator/resources/gigatron.rom');
const vars=Object.fromEntries(JSON.parse(read(file+'.map.json')).fragments.map(f=>[f.name,f.start]));
const frame=104200;
function boot(){
 const cpu=new Gigatron({ramAddressWidth:17});
 cpu.ram.fill(0);
 for(let i=0;i<cpu.rom.length;i++)cpu.rom[i]=rom.readUInt16BE(2*i);
 const exec=findSysExec(cpu);
 let boots=0;
 for(let i=0;i<cpu.hz&&boots<2;i++){
  cpu.tick();
  if(cpu.pc===0xaf||cpu.nextpc===exec)boots++;
 }
 assert.equal(boots,2);
 loadGt1(cpu,new DataView(gt.buffer,gt.byteOffset,gt.byteLength));
 return cpu;
}
function input(cpu,n,key=0){
 cpu.inReg=255^key;
 for(let i=n*frame;i>0;i--)cpu.tick();
}
function fight(route){
 const cpu=boot(),r=cpu.ram;
 // A second CPU receives identical input. Briefly mute its FX mixer
 // after each trigger to isolate the first audible change on OUTX.
 const control=boot(),muted=control.ram,output={};
 let event='',until=0;
 const trace=JSON.parse(read('build/kungfu/'+route+'/trace.json'));
 const delays={},requests={},walk=[];
 let last='',keyFrame=0;
 for(let f=0;f<380;f++){
  const b=trace[f].buttons;
  cpu.inReg=255^((b&8?16:0)|(b&128?1:0)|(b&2?64:0));
  control.inReg=cpu.inReg;
  if(b&2)keyFrame=f;
  for(let c=0;c<frame;c++){
   cpu.tick();
   control.tick();
   if(f<238)continue;
   const t=f*frame+c;
   const fx=r[vars.ticks+1];
   if(fx===1)requests.swing??=t;
   if(fx===2)requests.hit??=t;
   if(r[vars.damage])requests.hurt??=t;
   if(r[0x3fa]===80){
    const freq=r[0x3fc]+256*r[0x3fd];
    if(freq===0x1a17&&requests.swing)delays.swing??=t-requests.swing;
    if(freq===0x475&&requests.hit)delays.hit??=t-requests.hit;
   }
   if(r[0x4fa]===67&&requests.hurt)delays.hurt??=t-requests.hurt;
   if(t===requests.swing||t===requests.hit||t===requests.hurt){
    event=t===requests.swing?'swing':t===requests.hit?'hit':'hurt';
    until=t+frame;
    assert.equal(cpu.outx,control.outx);
   }
   if(t<until){
    muted[0x3fa]=muted[0x4fa]=127;
    if(cpu.outx!==control.outx)output[event]??=t-requests[event];
   }
  }
  // Lee is still separate from Wang on the uninterrupted approach.
  if(f>=284&&f<325){
   const patch=[];
   for(let y=79;y<96;y++){
    const p=r[256+2*y]*256;
    patch.push(...r.subarray(p+33,p+75));
   }
   const now=Buffer.from(patch).toString('base64');
   if(last&&now!==last)walk.push(f);
   last=now;
  }
 }
 console.log(route,'FX cycles',delays,'OUTX cycles',output,'walk',walk.join(','),'kick input',keyFrame);
 for(const name of route==='hit'?['swing','hit']:['hurt']){
  assert(delays[name]>=0&&delays[name]<frame/4,'slow or missing '+name);
  assert(output[name]>=delays[name]&&output[name]<frame/2,'late OUTX '+name);
 }
 if(route==='match')assert(walk.length>=18&&walk.length<=22);
}
function interrupt(){
 const cpu=boot(),r=cpu.ram,v=name=>r[vars[name]];
 const title=read('build/kungfu/title.gtpixels');
 input(cpu,40);
 for(const [key,delay] of [[1,8],[2,120],[4,230],[8,320],[16,400],[32,870],[64,1310],[128,1540]]){
  let wait=0;
  while(!v('autoPlay')&&wait++<315)input(cpu,1);
  assert(v('autoPlay'));
  input(cpu,delay);
  assert(v('autoPlay'));
  const level=v('level');
  input(cpu,1,key);
  let latency=0;
  while(v('autoPlay')&&latency++<50)input(cpu,1);
  console.log('interrupt',key,delay,level,latency);
  assert(!v('autoPlay'));
  input(cpu,36);
  assert.equal(r[vars.ticks+23],0);
  for(const a of [0x1fa,0x2fa,0x3fa,0x4fa])assert.equal(r[a],127);
  for(let y=0;y<120;y++){
   const p=r[256+2*y]*256;
   assert(title.subarray(160*y,160*y+160).equals(r.subarray(p,p+160)),'title row '+y);
  }
 }
 input(cpu,4,16);
 input(cpu,235);
 assert(!v('autoPlay')&&v('level')===1&&v('leeX')===64&&v('loss')+v('damage')===0);
 input(cpu,14,1);
 assert(v('leeX')>70);
 input(cpu,2,9);
 assert(v('jump')>0);
 input(cpu,4,1);
 input(cpu,4,65);
 assert(v('kicking'));
 input(cpu,54);
 assert(!v('jump')&&v('leeX')>150);
 console.log('manual walk, diagonal leap, flying kick and landing passed');
}
function cancelBonus(){
 const cpu=boot(),v=name=>cpu.ram[vars[name]];
 // The eight rotations borrow the first 48 columns of Wang's
 // adjacent advance and guard cells during the bonus.
 const cells=()=>Buffer.concat(Array.from({length:20},(_,y)=>{
  const p=0x5da0+y*256;
  return Buffer.from(cpu.ram.subarray(p,p+48));
 }));
 input(cpu,100);
 const wang=cells();
 assert(wang.some(Boolean));
 let f=100;
 while(f<9000&&!(v('bonus')&&v('enemy')===255&&v('hits')>=2)){input(cpu,1);f++;}
 assert(f<9000&&v('autoPlay'));
 assert(!cells().equals(wang));
 input(cpu,1,16);
 input(cpu,100);
 assert.equal(v('autoPlay'),0);
 assert.deepEqual(cells(),wang,'restore Wang after cancelling bonus');
 input(cpu,4,16);
 input(cpu,263);
 assert.equal(v('level'),1);
 assert.equal(v('bonus'),0);
 assert(v('leeX')&&v('enemy')!==255);
 assert.deepEqual(cells(),wang,'manual restart must use the original cells');
 console.log('Bonus cancelled and Wang restored at',f);
}
function cycle(){
 const cpu=boot(),v=name=>cpu.ram[vars[name]];
 input(cpu,350);
 assert(v('autoPlay'));
 let f=350;
 // Replay through a second title timeout. Ambient GT entropy changes
 // across games, but the recorded controls must still clear every fight.
 for(let game=1;game<=2;game++){
  const wins=[];
  let last=0,total=0;
  const sprites=new Set(),parries=new Set();
  let fans=0;
  while(v('autoPlay')&&f<26000*game){
   if(v('bonus'))fans=Math.max(fans,v('hits'));
   else if(v('technique'))sprites.add(v('technique'));
   if(v('parries')>=3&&v('loss')===0&&v('enemy')!==255)parries.add(v('level'));
   const loss=v('loss');
   if(last===8&&loss===9){
    assert.equal(v('damage'),0,'demo took damage');
    wins.push(v('level'));
   }
   if(wins.length===5&&v('damage')===9)
    total=Number(cpu.ram.slice(vars.score,vars.score+4).join(''))*100;
   last=loss;
   input(cpu,1);f++;
  }
  assert.deepEqual(wins,[1,2,3,4,5]);
  assert.deepEqual(sprites,new Set([2,3,5,6,7,8]));
  assert.deepEqual(parries,new Set([2,3,4]));
  assert.equal(fans,10);
  assert(!v('autoPlay')&&total>0);
  console.log('game',game,'ended at',f,'score',total);
  if(game===2)break;
  let idle=0;
  while(!v('autoPlay')&&idle<340){input(cpu,1);idle++;f++;}
  assert(idle>=300&&v('autoPlay'));
  console.log('automatic restart after',idle,'ticks');
  input(cpu,270);f+=270;
  assert.equal(v('level'),1);
  assert(v('leeX')>64&&v('loss')<9);
 }
}
if(process.argv.includes('--cycle'))cycle();
else if(process.argv.includes('--cancel-bonus'))cancelBonus();
else if(process.argv.includes('--interrupt'))interrupt();
else {fight('hit');fight('match');}
