import assert from 'node:assert/strict';
import {readFileSync as read} from 'node:fs';
import {Gigatron} from '../emulator/runjs/resources/gigatron.js';
import {findSysExec,loadGt1} from '../emulator/runjs/resources/gt1.js';

const file=process.argv.includes('--mode1')?'build/kungfu-m1.gt1':'build/kungfu-m2.gt1',gt=read(file),rom=read('../../../build/emulator/resources/gigatron.rom');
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
function stack(){
 const cpu=boot(),r=cpu.ram,word=p=>r[p]+256*r[p+1];
 const banks=new Set();
 let low=0xfffc,previous;
 for(let i=0;i<650*frame;i++){
  cpu.tick();
  if(cpu.pc!==0x307)continue; // vCPU instruction boundary in 128K7
  const sp=word(0x1c),bank=(cpu.ctrl>>>6)&3;
  if(previous===undefined){
   if(word(0x16)!==vars._gt1exec+5)continue; // LDWI and STW SP
   assert.equal(sp,0xfffc,'unexpected initial stack pointer');
  }
  assert.ok(sp>=0xff00&&sp<=0xfffc,'stack outside reserved page at $'+sp.toString(16));
  if(bank!==1)assert.equal(sp,previous,'stack moved outside the program bank');
  previous=sp;
  low=Math.min(low,sp);
  banks.add(bank);
 }
 assert.deepEqual(banks,new Set([1,2,3]));
 assert.ok(low<0xfffc);
 assert.equal(r[vars.autoPlay],1,'demo did not start');
 console.log(file,'stack low $'+low.toString(16),'banks 1/2/3 OK');
}
function fight(route){
 const cpu=boot(),r=cpu.ram;
 // A second CPU receives identical input. Briefly mute its FX mixer
 // after each trigger to isolate the first audible change on OUTX.
 const control=boot(),muted=control.ram,output={};
 let event='',until=0;
 // The NES trace presses Start at frame 30. Both CPUs must finish
 // unpacking the narrow title rows before the recording begins.
 input(cpu,12);input(control,12);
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
 const cpu=boot(),r=cpu.ram,v=name=>r[vars[name]];
 const target=process.argv.includes('--wrap')?101:6;
 let last=0,started=false,bonus=false,previous=-1,seen=0;
 const wins=[],hits=[],damage=[],parries=[],attacks=new Set();
 const digits=()=>[...r.slice(vars.score,vars.score+4)].join('');
 for(let f=0;f<target*2300+2000;f++){
  input(cpu,1);
  if(!started){
   assert(f<500,'no demo after title timeout');
   if(!v('autoPlay'))continue;
   started=true;
  }
  assert(v('autoPlay'),'unexpected title at '+f);
  assert(!r.slice(vars.best,vars.best+4).some(Boolean),'demo changed HI');
  const stage=v('stageNumber'),loss=v('loss');
  if(v('bonus')&&v('enemy')===255){
   if(!bonus){bonus=true;seen=0;}
   seen=Math.max(seen,v('hits'));
  }else if(!v('bonus')&&bonus){
   hits.push(seen);
   assert.equal(seen,10,'bonus after '+stage+' at '+f);
   bonus=false;
  }
  if(!v('bonus')&&v('technique'))attacks.add(v('technique'));
  if(loss===9&&last===8){
   const n=wins.length+1;
   assert.equal(stage,n%100,'wrong stage at '+f);
   assert.equal(v('level'),(n-1)%5+1);
   assert.equal(v('roundNo'),Math.floor((n-1)%100/5));
   wins.push(stage);
   parries.push(v('parries'));
   damage.push(v('damage'));
   console.log('KO',stage,'frame',f,'damage',v('damage'),'parries',v('parries'),'bonus',hits.at(-1),'score',digits());
   if(n===target)break;
  }
  if(f-previous>3600)assert.fail('stalled at '+stage+' '+f+' '+[v('enemy'),v('leeX'),v('damage'),loss]);
  if(last!==loss)previous=f;
  last=loss;
 }
 assert.equal(wins.length,target);
 assert.equal(hits.length,(target-1)/5);
 assert.deepEqual(attacks,new Set([2,3,5,6,7,8]));
 assert.deepEqual(parries.slice(1,4),[3,3,3]);
 input(cpu,1,16);input(cpu,110);
 assert.equal(v('autoPlay'),0);
 console.log('Continuous demo',file,wins.length,'wins',hits.length,'perfect bonuses, damage',damage.reduce((a,b)=>a+b,0),'exit OK');
}
if(process.argv.includes('--stack'))stack();
else if(process.argv.includes('--cycle')||process.argv.includes('--wrap'))cycle();
else if(process.argv.includes('--cancel-bonus'))cancelBonus();
else if(process.argv.includes('--interrupt'))interrupt();
else {fight('hit');fight('match');}
