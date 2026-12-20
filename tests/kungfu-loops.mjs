import {Worker,isMainThread,workerData,parentPort} from 'node:worker_threads';
import {readFileSync as read,writeFileSync as write,mkdirSync} from 'node:fs';
import {createHash} from 'node:crypto';
import {Gigatron} from '../emulator/runjs/resources/gigatron.js';
import {findSysExec,loadGt1} from '../emulator/runjs/resources/gt1.js';
import assert from 'node:assert/strict';
const binary='build/kungfu-'+(process.argv[2]||'m2')+'.gt1',gt=read(binary);
const id=createHash('sha256').update(gt).digest('hex');
const path='build/kungfu/loops/'+id.slice(0,12)+'/';
const map=JSON.parse(read(binary+'.map.json'));
assert.equal(map.sha256,id);
const vars=Object.fromEntries(map.fragments.map(v=>[v.name,v.start]));
const rom=read('../../../build/emulator/resources/gigatron.rom');
const poses=[1404,1443].map(n=>read('build/kungfu/idle/down'+n+'.bin'));
function play(seed){
 const cpu=new Gigatron({ramAddressWidth:17}),r=cpu.ram,v=n=>r[vars[n]];
 r.fill(0);
 for(let i=0;i<cpu.rom.length;i++)cpu.rom[i]=rom.readUInt16BE(2*i);
 let boots=0,exec=findSysExec(cpu);
 for(let i=0;i<cpu.hz&&boots<2;i++){cpu.tick();if(cpu.pc===0xaf||cpu.nextpc===exec)boots++;}
 assert.equal(boots,2);
 loadGt1(cpu,new DataView(gt.buffer,gt.byteOffset,gt.byteLength));
 const masks=map.fragments.filter(m=>m.kind==='DATA'&&m.name.startsWith('pose_mask')).map(m=>[m.start,r.slice(m.start,m.end)]);
 const demo=seed<0,auto=demo&&vars.autoPlay!==undefined,inputs=[],issues={};
 const passes=process.argv[2]==='m1'?[0,1,2]:[0,2];
 const rows=passes.map(()=>Buffer.alloc(48*160));
 const wins=[];
 let f=0,line=-1,col=0,last=0,period=-1,seen=0,ko=0,ended=0,quiet=0,legs=0,raised=false,old='',key=0;
 let pink=0,blue=0,stale=0,matched=0,down=0,commands=0,bonus=0,blows=[],wait=0;
 let rnd=seed+1;
 function random(n){rnd=(Math.imul(1664525,rnd)+1013904223)>>>0;return (rnd>>>8)%n;}
 function input(){
  if(demo||ko)return 255;
  // Release builds unpack the menu before accepting the first edge.
  const start=vars.autoPlay===undefined?30:42;
  if(f<start+208)return f>=start&&f<start+4?239:255;
  const d=v('enemy')-v('leeX'),towards=d>=0?1:2;
  const t=f-start-208,style=seed%10;
  if(style===0)return t<Math.floor(seed/10)*7?254:255;
  if(style===1)return 255^towards;
  if(style===2||style===3)return 255^(Math.abs(d)>27+Math.floor(seed/10)?towards:
   (t%(style===2?2:3)===0?(style===2?64:128):0));
  if(t<320+seed*3){
   if(style===4)return 255^(t%(56+seed%5)===0?8|towards:0);
   if(style===5)return 255^(t%60===0?8|towards:t%60===7?64:0);
   if(style===6)return 255^(4|(t%24===0?(t%48?64:128):0));
   if(!wait--){wait=random(14);key=[0,1,2,4,8,16<<2,128,towards,towards|8,towards|64,68,132][random(12)];}
   return 255^key;
  }
  return 255;
 }
 function issue(name){issues[name]??=f;}
 function scan(){
  if(!seen||ended)return;
  const d=v('damage'),l=v('loss');
  if(d>9||l>9)issue('health');
  if(auto&&v('autoPlay')&&l===9&&old.endsWith('/8'))wins.push(v('level'));
  if(d+'/'+l!==old){old=d+'/'+l;blows.push([f,d,l]);}
  if(auto&&(wins.length||!v('autoPlay')))return;
  if(!ko&&(d===9||l===9))ko=f;
  if(demo)commands=Math.max(commands,v('demoPC'));
  if(ko&&(v('level')!==1||v('lives')!==2)){ended=f;return;}
  if(v('life'))bonus++;
  quiet=v('jump')||v('life')?0:quiet+1;
  const falling=ko&&d===9&&l<9&&f-ko>=62;
  if(falling)down++;
  let noPink=false,noBlue=false,residue=false;
  for(const p of rows){
   let red=0,cyan=0;
   for(let i=8*160;i<p.length;i++){
    const c=p[i];if(c===19||c===39&&i>=24*160)red++;if(c===52)cyan++;
   }
   if(!red)noPink=true;
   if(!cyan)noBlue=true;
   if(quiet>=5)for(let y=25;y<28;y++)for(let x=20;x<140;x++)if(p[y*160+x])residue=true;
   if(falling&&seed===0){
    const region=p.subarray(28*160);
    const pose=poses.findIndex(q=>q.equals(region));
    if(pose<0)issue('fallPose');
    else if(p===rows[0]){matched++;if(!raised&&pose===1)legs++;raised=pose===1;}
   }
  }
  if(!ko||falling||l===9){
   if(noPink){pink++;issue('lee');}
   if(noBlue&&l<9){blue++;issue('wang');}
  }
  if(residue&&(!ko||falling)){stale++;issue('popup');}
 }
 for(;f<(auto?26000:4400);f++){
  cpu.inReg=input();inputs.push(255^cpu.inReg);
  for(let i=0;i<104200;i++){
   cpu.tick();
   const out=cpu.out,fall=last&~out;
   if(fall&128){
    line=-1;
    const now=f*104200+i;
    if(f>2&&period>=0&&now-period!==104200)issue('vsync');
    period=now;
   }
   if(fall&64){line++;col=0;}
   if(line>=227&&line<419&&col>=36&&col<196){
    const a=passes.indexOf((line-227)&3);if(a>=0)rows[a][160*((line-227)>>2)+col-36]=out&63;
   }
   if(line===418&&col===196)scan();
   last=out;col++;
  }
  if(!seen&&v('enemy')===152&&v('leeX')&&f>180)seen=f;
  if(auto&&v('stageNumber')===6&&v('autoPlay')){ended=f;break;}
  if(demo&&seen&&!v(auto?'autoPlay':'demo')){
   if(auto)issue('returnedToTitle');
   ended=f;break;
  }
  if(ended&&f>ended+135)break;
 }
 if(!seen||!ended)issue('unfinished');
 if(auto?wins.join(',')!=='1,2,3,4,5':demo&&commands!==40)issue('demo');
 if(seed===0&&(legs!==6||raised||matched<95))issue('legs');
 for(const [a,b] of masks)if(!r.slice(a,a+b.length).every((n,i)=>n===b[i]))issue('mask');
 const result={seed,f,seen,ko,ended,commands,wins,down,legs,matched,bonus,pink,blue,stale,blows,issues};
 write(path+seed+'.json',JSON.stringify({...result,id,inputs}));
 return result;
}
if(!isMainThread){
 for(const seed of workerData)parentPort.postMessage(play(seed));
}else{
 mkdirSync(path,{recursive:true});
 const count=Number(process.argv[3]||50);
 const seeds=[-1,...Array.from({length:count},(_,i)=>i)];
 const all=[],n=Math.min(4,seeds.length);
 await Promise.all(Array.from({length:n},(_,i)=>new Promise((done,fail)=>{
  const w=new Worker(new URL(import.meta.url),{argv:process.argv.slice(2),workerData:seeds.filter((_,k)=>k%n===i)});
  w.on('message',result=>{
   all.push(result);
   console.log(result.seed,result.f,result.blows.at(-1),result.down,result.legs,result.pink,result.blue,result.stale,result.issues);
  });
  w.on('error',fail);w.on('exit',code=>code?fail(Error(String(code))):done());
 })));
 all.sort((a,b)=>a.seed-b.seed);
 write(path+'results.json',JSON.stringify({id,all},null,2));
 console.log(id,all.length,'runs',all.reduce((n,v)=>n+v.f+1,0),'frames',path);
 assert.equal(all.length,seeds.length);
 assert(!all.some(r=>Object.keys(r.issues).length),'See per-run input logs');
}
