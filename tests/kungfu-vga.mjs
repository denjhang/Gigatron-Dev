import {readFileSync as read,writeFileSync as write} from 'node:fs';
import {Gigatron} from '../emulator/runjs/resources/gigatron.js';
import {findSysExec,loadGt1} from '../emulator/runjs/resources/gt1.js';
import assert from 'node:assert/strict';
import {probe} from './kungfu-raster.mjs';

const binary='build/kungfu-'+(process.argv[2]||'m2')+'.gt1';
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
const gt=read(binary);
loadGt1(cpu,new DataView(gt.buffer,gt.byteOffset,gt.byteLength));
const fragments=JSON.parse(read(binary+'.map.json')).fragments;
const vars=Object.fromEntries(fragments.map(v=>[v.name,v.start]));
const v=n=>cpu.ram[vars[n]];
const audit=process.argv.includes('--raster');
let result;
function report(){
 if(!result)return;
 const stats=result();
 console.log(JSON.stringify(stats));
 if(vars.autoPlay===undefined)return;
 assert(stats.transfers>10,'missing v7 BLIT observations');
 assert.equal(stats.splits,0,'a visible BLIT straddled the VGA scan');
 assert.equal(stats.mixed,0,'the bright passes disagree');
 if(scene!=='demo'||vars.autoPlay!==undefined){
  assert(stats.intervals>50,'not enough active music samples');
  assert.equal(stats.irqMiss,0,'missing melody update');
  assert.equal(stats.uneven,0,'irregular melody clock during playback');
 }
}
const dir='build/kungfu/',scene=process.argv[3]||'match';
if(scene==='options'){
 const tick=(n,key=0)=>{
  cpu.inReg=255^key;
  while(n--)for(let i=0;i<104200;i++)cpu.tick();
 };
 const tap=(key,delay=10)=>{tick(4,key);tick(delay);};
 const picture=()=>Buffer.concat(Array.from({length:120},(_,y)=>{
  const a=cpu.ram[256+2*y]*256;
  return cpu.ram.slice(a,a+160);
 }));
 const snap=name=>write(dir+name+'.raw',picture());
 tick(40);
 assert(picture().equals(read(dir+'title.gtpixels')));
 snap('main');
 tap(8);tap(16,50);snap('options');
 tap(1);tick(3,128);
 assert(cpu.ram[0x3fa]<127||cpu.ram[0x4fa]<127,'hit preview');
 tick(10);tap(4);tap(128);
 assert(cpu.ram[0x1fa]<127||cpu.ram[0x2fa]<127,'music preview');
 tap(4);tap(1);
 assert.equal(v('noDemo'),1);
 tap(4);
 const stage=Number(process.argv[4]||3);
 for(let i=1;i<stage;i++)tap(1);
 assert.equal(v('startStage'),stage-1);
 snap('options-'+stage);
 tap(64,45);
 assert(picture().equals(read(dir+'title.gtpixels')));
 tick(320);
 assert.equal(v('demo'),0);
 if(vars.autoPlay!==undefined)assert.equal(v('autoPlay'),0);
 tap(16,208);
 assert.equal(v('level'),(stage-1)%5+1);
 assert.equal(v('stageNumber'),stage%100);
 if(stage>5&&!(stage===10&&process.argv[5]==='win')){
  tick(45);
  snap('stage-'+stage);
  const pic=picture(),cycle=Math.floor((stage-1)/5)%4;
  assert.equal(pic[96*160+16],[3,60,9,42][cycle]);
  assert.equal(pic[97*160+16],[2,40,5,21][cycle]);
  assert(pic.subarray(16*160,18*160).includes([9,39,11,39][cycle]));
  console.log('Later stage',stage,'opponent',v('level'),'palette',cycle);
  process.exit(0);
 }
 snap('stage-'+stage);
 if(stage>=4&&stage<=5){
  const ref=read(dir+'open'+stage+'/240.gtpixels'),screen=picture();
  const delta=[];
  for(let i=0;i<ref.length;i++)if(ref[i]!==screen[i])delta.push(i);
  // Mu's arm seam and trouser edge preserve nine enclosed source details.
  assert.deepEqual(delta,stage===4?[]:[85*160+90,85*160+98,
   ...[93,94,95,96,97,99,100].map(x=>87*160+x)],'WebNES opening frame');
 }
 if(stage>1&&stage<=5){
  if(vars.autoPlay!==undefined){
   for(const name of ['pulse0','pulse1','pulseGain','song13','song14','song15','song16']){
    const {start,end}=fragments.find(v=>v.name===name);
    assert.deepEqual(cpu.ram.slice(0x10000+start,0x10000+end),cpu.ram.slice(start,end),
     'music shadow mismatch in '+name);
   }
  }
  for(let i=0;i<(stage===3?8:9);i++){
   const ref=read(dir+'actor-'+stage+'-'+i+'.raw');
   const count=vars.autoPlay!==undefined?3:4;
   const addr=0x18000+(i%count)*0x1400+64*Math.floor(i/count);
   for(let y=0;y<20;y++){
    const row=ref.subarray(30*y,30*y+30),a=addr+256*y;
    assert(cpu.ram.slice(a,a+30).every((v,x)=>v===row[x]),'pose '+i+' row '+y);
    assert(cpu.ram.slice(a+32,a+62).every((v,x)=>v===row[29-x]),'mirror '+i+' row '+y);
   }
  }
 }
 const route=process.argv[5];
 const gong=(stage===5||stage===10)&&(route==='win'||route==='fly');
 const ring=[];
 let face=0,kick=false,swings=0,lastEdge;
 const observe={
  diff(f,i){if(v('loss')===9)assert.fail('gong scan split at '+f+' pixel '+i);},
  show(f,pic){
   if(v('loss')!==9)return;
   const r=cpu.ram;
   const tone=a=>r[a+2]+128*r[a+3];
   // The two Rev 1.4 pulse timers are $300 and $200. Capture their
   // envelopes at VGA OUT independently of the game request flag.
   if(!ring.length && (tone(0x1fa)!==610||tone(0x2fa)!==915))return;
   if(ring.length<94)ring.push([r[0x1fa],r[0x2fa],r[0x4fa],tone(0x4fa)]);
   if(ring.length<6&&v('kicking')&&v('saved')>=67&&v('saved')<=73){
    kick=true;
    if(process.argv.includes('--save'))write(dir+'gong-'+stage+'.scan',pic);
   }
   if(ring.length>=40 && !v('saved')){
    const edge=pic[62*160+71];
    if(lastEdge!==undefined&&edge!==lastEdge)swings++;
    lastEdge=edge;
    if(pic[62*160+87]!==edge)face++;
   }
  }
 };
 if(audit)result=probe(cpu,vars,process.argv[2]==='m1'?1:2,gong?observe:null);
 if(route==='bonus'){
  assert.equal(stage,3);
  for(let f=0;f<3300&&!v('bonus');f++){
   const dx=v('enemy')-v('leeX'),step=dx>0?1:2;
   tick(1,Math.abs(dx)>26?step:f%2?64|4:0);
  }
  assert(v('bonus'),'enter bonus after Chen');
  const lives=v('lives');
  let frames=0;
  for(;frames<900&&v('bonus');frames++){
   tick(1);
   if(frames===248)snap('bonus-idle');
   if(frames===385)snap('bonus-down');
  }
  assert.equal(v('hits'),0);
  assert.equal(v('outcome'),2);
  assert.equal(v('lives'),lives);
  assert.equal(v('level'),4);
  assert.equal(v('stageNumber'),4);
  tick(180);
  assert.equal(v('damage')+v('loss'),0);
  console.log('Bonus hit Lee, continued to Lang with',lives,'spare lives after',frames,'ticks');
 }else if(route==='special' || route==='win' || route==='fly'){
  assert(stage===4||stage===5||stage===10);
  const opponent=(stage-1)%5+1;
  const win=route!=='special';
  let previous=0,contact=-100;
  let special=0,first=0,finished=false,visible=0;
  // On the second circuit Mu can force a retry. Keep the original
  // opening circuit budget and let the second play through two lives.
  const budget=stage===10?5400:2700;
  for(let f=0;f<budget;f++){
   const dx=v('enemy')-v('leeX');
   const step=dx>0?1:2;
   // Approach Lang for a kick. Use the directional high kick against Mu.
   const spar=Math.abs(dx)>(stage===4?28:32)?step:f%2?(stage===4?64:65):0;
   const health=v('damage')*10+v('loss');
   if(health!==previous){contact=health?f:-100;previous=health;}
   // Keep the original high-kick replay. This alternative verifies
   // the same transition after jumping over the opponent.
   const leap=v('jump')?192:f-contact<53&&Math.abs(dx)<36?step^3:
    Math.abs(dx)>39?step:f%2?8|(Math.abs(dx)>24?step:0):0;
   tick(1,route==='fly'?leap:win?spar:f<75?2:0);
   if(!win && (stage===4?v('zone'):v('state')===8)){
    special++;
    if(stage===4){
     const star=picture().subarray(160*78,160*83);
     if(star.includes(42)){
      if(++visible===12)snap('shot-4');
     }
    }else if(special===6)snap('fly-5');
   }
   if(!win && v('damage')){first=f;break;}
   if(win && v('level')!==opponent){
    assert.equal(v('level'),stage===4?5:1);
    assert.equal(v('stageNumber'),stage+1);
    tick(180);
    assert.equal(v('damage')+v('loss'),0);
    snap('next-'+stage);
    finished=true;
    break;
   }
  }
  if(win)assert(finished,'stage transition');
  if(win&&gong&&audit){
   assert(kick&&face>80&&swings>=48,'missing flying kick or swinging gong');
   assert.equal(ring.length,94);
   for(let i=0;i<94;i++){
    const [a,b,n,step]=ring[i];
    assert.equal(a,b,'detuned voice envelope '+i);
    assert.equal(a<127,i<92,'gong pulse '+i);
    assert.equal(n<127,i<93,'gong noise '+i);
    if(i<93)assert([2866,2670,2642].includes(step),'noise pitch '+i);
   }
   console.log('Gong',stage,'swings',swings,'pulse 92, noise 93');
  }
  if(!win){
   assert(special>5&&first>0,'special attack and impact');
   if(stage===4)assert(visible>=12,'shuriken visible');
  }
  console.log({stage,route,first,special,visible,finished});
 }else if(route==='retry'){
  assert.equal(stage,4);
  const lives=[v('lives')];
  let f=0;
  for(;f<11500 && v('level')===4;f++){
   tick(1,f%230<75?2:0);
   if(v('lives')!==lives.at(-1))lives.push(v('lives'));
  }
  assert.deepEqual(lives,[2,1,0,2]);
  tick(45);
  assert(picture().equals(read(dir+'title.gtpixels')),'title after game over');
  report();
  console.log('Returned to title after',f,'ticks',lives);
  process.exit(0);
 }else tick(480);
 report();
 assert(v('enemy')>0&&v('enemy')<240);
 console.log('Title, FX, music, demo disable and stage selection passed',stage,v('enemy'),v('damage'));
 process.exit(0);
}
const trace=JSON.parse(read(dir+scene+'/trace.json'));
// As in Contra's bridge test, sample the ROM's VGA OUT, including the
// time spent in the middle of a BLIT. A logical screen has four passes.
let line=-1,col=0,last=0,vsync=-1;
const images=Array.from({length:4},()=>Buffer.alloc(19200));
const bg=read(dir+'arena.gtpixels'),title=read(dir+'title.gtpixels');
const passes=process.argv[2]==='m1'?[0,1,2]:[0,2];
const masks=fragments.filter(r=>r.kind==='DATA'&&r.name.startsWith('pose_mask'))
 .map(r=>[r.start,cpu.ram.slice(r.start,r.end)]);
let start=-1,firstTitle=-1,attract=-1,commands=0,minPink=Infinity,minBlue=Infinity;
let frames=0,noPink=0,noBlue=0,thin=0,changes=0,prev;
const missing=[],flash=[],popup=[];
const strides=[];
const demo=scene==='demo',scored=scene==='hit',strike=scored?300:330;
const auto=demo&&vars.autoPlay!==undefined;
const running=()=>v(auto?'autoPlay':'demo');
const wins=[],audible=new Set();
const attacks=new Set(), counters=new Set(), leaps=new Set();
let ducked=false,vaulted=false;
let fans=0,airStart=0,firstKick=0,lastPose=0,held=0;
const captured=new Set();
let lastLoss=0,lastScore=0,contact=-1,finish=-1,total=0;
const hits={flying:0,high:0,sweep:0,other:0},smiles=[];
const digits=()=>Number(cpu.ram.slice(vars.score,vars.score+4).join(''));
function trackGame(f){
 const stage=v('level'),loss=v('loss');
 if(v('bonus') && v('enemy')===255)fans=Math.max(fans,v('hits'));
 else if(v('parries')>=3&&v('enemy')!==255&&!loss)counters.add(stage);
 // The win tally drains the life bar after KO. Check the fight and
 // the actual final blow, before any remaining life is exchanged.
 if(loss<9&&cpu.ram[vars.ticks+23]&&!v('bonus')){
  assert.equal(v('damage'),0,'demo hurt at '+f+' on stage '+stage);
  const gap=Math.abs(v('leeX')-v('enemy'));
  if(stage===1&&v('state')>=3&&v('moveKey')===4&&gap<=44)ducked=true;
  if(stage===5&&v('state')===8&&v('jump')&&gap<=34)vaulted=true;
 }
 const pose=v('technique');
 held=lastPose===pose?held+1:1;
 lastPose=pose;
 if(!v('jump')){airStart=v('leeX');firstKick=0;}
 if(!v('bonus')&&pose===5&&!firstKick)firstKick=v('jump');
 if(!v('bonus')&&pose&&held>=5){
  attacks.add(pose);
  let key=pose;
  if(pose===5){
   key=firstKick>=31?'descending':airStart===v('leeX')?'vertical':'diagonal';
   leaps.add(key);
  }
  if(process.argv.includes('--save')&&!captured.has(key)){
   write(dir+'demo/pose-'+key+'.scan',images[0]);
   captured.add(key);
  }
 }
 if(loss===0&&cpu.ram[vars.ticks+23]&&Math.min(cpu.ram[0x1fa],cpu.ram[0x2fa])<127)
  audible.add(stage);
 if(loss===lastLoss+1)contact=f;
 if(contact>0&&f===contact+3){
  const pts=v('points');
  const high=pts===2&&cpu.ram[vars.anim+4]===7;
  hits[pts===3?(v('jump')?'flying':'sweep'):high?'high':'other']++;
 }
 // A previous high-kick popup can expire over a frozen flying kick.
 // The top six rows of every flying pose have at least 18 skin/ink
 // pixels. Count them in the scanout, independently of trouser colour.
 // Check after the old popup expires but before the kick retracts.
 if(contact>0&&f===contact+6&&v('jump')){
  assert(v('kicking'),'expected an active kick at '+f);
  const x=v('saved'),y=cpu.ram[vars.saved+1]-8;
  for(const pass of passes){
   let count=0;
   for(let j=0;j<6;j++)for(let i=0;i<22;i++){
    const c=images[pass][160*(y+j)+x+i];
    if(c===5||c===27||c===47)count++;
   }
   assert(count>=16,'airborne face obscured at '+f+' ('+count+' pixels)');
  }
 }
 if(loss===9&&lastLoss===8){
  assert.equal(v('damage'),0,'demo KO must have full life');
  finish=f;
  const score=digits();
  assert(score>lastScore);
  lastScore=score;
  wins.push(stage);
  console.log('KO',stage,f,'damage',v('damage'),'score before bonus',score*100);
 }
 if(finish>0&&f===finish+270){
  const x=13+((v('leeX')+1)>>1);
  for(const pass of passes){
   const pic=images[pass];
   assert(pic.subarray(56*160,76*160).equals(bg.subarray(56*160,76*160)),
          'jump or score residue after KO '+stage);
   const at=82*160+x;
   const face=Array.from({length:5},(_,y)=>[...pic.subarray(at+160*y,at+160*y+5)]);
   assert.deepEqual(face,[[47,5,47,5,47],[47,47,47,47,47],[47,5,47,5,47],
                          [0,47,5,47,0],[0,47,47,47,0]],'victory smile '+stage);
  }
  smiles.push(stage);
  if(process.argv.includes('--save'))write(dir+'win/stage-'+stage+'.scan',images[0]);
 }
 if(finish>0&&f===finish+420)total=digits()*100;
 lastLoss=loss;
 assert(cpu.ram.slice(vars.best,vars.best+4).every(b=>!b),'auto score changed high score');
}
const oam=demo?null:read(dir+scene+'/'+(strike-1)+'.ram');
const anchor=demo?0:16+(oam[0x21b]>>1)+160*((1+oam[0x218])>>1);
const tips=scored?[0,3,160,163,480,481,483]:[3,160,323,483,640,644];
const core=scored?[161,162,322]:[162,321,322,481,482];
function measure(f){
 const pic=images[0];
 if(audit && start>0 && !result)result=probe(cpu,vars,process.argv[2]==='m1'?1:2);
 if(firstTitle<0 && pic.equals(title))firstTitle=f;
 if(demo&&attract<0&&running())attract=f;
 if(auto&&running())trackGame(f);
 // Wang's blue trousers identify him only during the first fight.
 if(auto&&wins.length)return;
 if(start<0){
  if(f<180||!pic.subarray(80*160,96*160).includes(39)||!pic.subarray(80*160,96*160).includes(52))return;
  start=f;
 }
 if(demo&&!running())return;
 commands=Math.max(commands,v('demoPC'));
 if(auto&&f===start+1)assert(pic.equals(bg),'auto opens with full arena HUD');
 if(f===start+3){
  assert.deepEqual(images.map(p=>p.some(Boolean)),[true,passes.length===3,true,false]);
  if(!demo){
   assert(pic.equals(bg),'VGA arena');
   assert.equal(pic[81*160+93],0);
   assert.equal(pic[81*160+95],5);
  }
 }
 let pink=Infinity,blue=Infinity;
 for(const n of passes){
  const p=images[n];let a=0,b=0;
  for(let i=160*48;i<160*96;i++){
   const c=p[i];
   if(i<160*76&&c===bg[i])continue;
   if(c===19||c===39)a++;
   if(c===52)b++;
  }
  pink=Math.min(pink,a);blue=Math.min(blue,b);
 }
 if(!pink)noPink++;
 if(!blue)noBlue++;
 if(!pink||!blue)missing.push(f);
 if(pink<16)thin++;
 minPink=Math.min(pink,minPink);minBlue=Math.min(blue,minBlue);
 const area=pic.subarray(48*160,96*160);
 if(scene==='match'&&prev&&f>=285&&f<=324){
  for(let y=31;y<48;y++){
   const x=160*y+33;
   if(!prev.subarray(x,x+42).equals(area.subarray(x,x+42))){strides.push(f);break;}
  }
 }
 if(prev&&!prev.equals(area))changes++;
 prev=Buffer.from(area);
 if(!demo){
  if(f<strike+50&&tips.every(i=>pic[anchor+i]===(scored?3:52))&&core.every(i=>pic[anchor+i]===(scored?47:63)))flash.push(f);
  if(scored && pic[73*160+84]===47 && pic[73*160+88]===47 && pic[73*160+92]===47){
   popup.push(f);
   if(f===345){
    const ref=read(dir+scene+'/scores.bin').subarray((345-337)*300+240,(346-337)*300);
    for(let y=0;y<5;y++){
     const at=(73+y)*160+83;
     assert.deepEqual(pic.subarray(at,at+12),ref.subarray(y*12,y*12+12));
    }
   }
  }
 }
 if(process.argv.includes('--log')&&(!pink||!blue||pink<16||f%50===0))console.log(f,pink,blue,v('leeX'),v('enemy'),v('state'),v('jump'),v('demoPC'));
 if(process.argv.includes('--save'))write(dir+scene+'/'+f+'.scan',pic);
 frames++;
}
// Align the NES input recording after the extra title unpack on GT.
// The idle demo and reference build always start at cold boot.
if(!demo&&vars.autoPlay!==undefined){
 cpu.inReg=255;
 for(let t=0;t<12*104200;t++)cpu.tick();
}
for(let f=0;f<(auto?26000:demo?1850:trace.length);f++){
 const b=demo?0:trace[f].buttons;
 cpu.inReg=255^((b&8?16:0)|(b&128?1:0)|(b&64?2:0)|(b&2?64:0)|(b&1?128:0)|(b&16?8:0)|(b&32?4:0));
 for(let c=0;c<104200;c++){
  cpu.tick();
  const val=cpu.out,fall=last&~val;
  if(fall&128){
   const now=f*104200+c;
   if(vsync>=0&&f>2)assert.equal(now-vsync,104200,'VGA period at '+f);
   vsync=now;
   line=-1;
  }
  if(fall&64){line++;col=0;}
  if(line>=35&&line<515&&col>=36&&col<196)
   images[(line-35)&3][160*((line-35)>>2)+col-36]=val&63;
  if(line===514&&col===196)measure(f);
  last=val;col++;
 }
 // The musical demo now enters stage 06 instead of exiting at the gong.
 if(auto&&wins.length===5&&v('stageNumber')===6)break;
 if(demo&&start>=0&&!running())break;
}
report();
if(process.argv.includes('--save'))write(dir+scene+'/scan-mode.txt',process.argv[2]||'m2');
if(scene==='match'){
 console.log('Lee VGA changes over 40 refreshes',strides.length,strides.join(','));
 if(process.argv[2]==='m2')assert(strides.length>=19&&strides.length<=21,'30 Hz approach');
}
console.log(binary,scene,{firstTitle,attract,start,frames,commands,minPink,minBlue,noPink,noBlue,thin,changes},'missing',missing.slice(0,12));
if(!demo)console.log('spark',flash.length,flash[0],flash.at(-1),'popup',popup.length,popup[0],popup.at(-1));
assert(frames>=130);
if(vars.autoPlay!==undefined){
 assert.deepEqual(missing,[],'a fighter lost all trouser pixels during scanout');
 if(demo){
  if(auto){
   assert.deepEqual(wins,[1,2,3,4,5]);
   console.log('Demo hits',hits,'smiles',smiles,'score',total);
   assert.deepEqual(smiles,wins);
   assert(ducked&&vaulted,'must evade the staff and the diving kick');
   assert.deepEqual(counters,new Set([2,3,4]),'three parries before attacking each ranged opponent');
   assert.equal(fans,10);
   if(process.argv[2]==='m2'){
    console.log('attack sprites', [...attacks], 'flight', [...leaps], 'countered', [...counters], 'bonus',fans);
    assert.deepEqual(attacks,new Set([2,3,5,6,7,8]));
    assert.deepEqual(leaps,new Set(['vertical','diagonal','descending']));
    assert(hits.flying&&hits.sweep&&hits.high&&hits.other);
    assert.equal(thin,0,'score obscures the jumper');
   }
   assert.deepEqual([...audible],wins,'audible music in each fight');
   assert.equal(v('level'),1);
   assert.equal(v('stageNumber'),6);
   assert(v('autoPlay'));
  }else{
   assert.equal(commands,40);
   assert.equal(v('demo'),0);
  }
  assert(firstTitle>0&&attract-firstTitle>=300&&attract-firstTitle<=305);
 }else{
  assert.equal(start,238);
  assert.equal(flash.length,39);
  assert.equal(flash.at(-1)-flash[0],38,'missing intermediate spark');
  assert(Math.abs(flash[0]-strike)<=2);
  if(scored){
   assert.equal(popup.length,29);
   assert.equal(popup.at(-1)-popup[0],28);
   assert.equal(v('loss'),1,'one-frame kick');
  }else assert(v('damage')>0);
 }
}
for(const [a,b] of masks)assert.deepEqual(cpu.ram.slice(a,a+b.length),b,'mask overwritten at '+a);
