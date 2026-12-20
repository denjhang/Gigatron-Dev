import assert from 'node:assert/strict';
import {captureNoise,comparison} from './kungfu-noise.mjs';
import {readFileSync as read,writeFileSync as write,existsSync} from 'node:fs';
import {execFileSync} from 'node:child_process';
import {Gigatron} from '../emulator/runjs/resources/gigatron.js';
import {findSysExec,loadGt1} from '../emulator/runjs/resources/gt1.js';
function checkEffects(cpu,trace,scenario){
 const noise=[3535,3527,3204,3190,3182,3166,2876,2866,2670,2642,348,238,152,113,58,26];
 const dac=v=>v/(8128+100*v);
 let tri=0,period=0,vol=0,idx=0;
 return f=>{
  for(const [a,v] of trace[f].apu){
   if(a===0x4008)tri=v;
   if(a===0x400b)period=(period&255)|((v&7)<<8);
   if(a===0x400a)period=(period&0x700)|v;
   if(a===0x400c)vol=v&15;
   if(a===0x400e)idx=v&15;
  }
  const key=tri&&period>7?Math.round(1789773*32768/(32*(period+1)*7812.5)):0;
  const gain=vol?13+Math.round(50*(dac(vol)-dac(1))/(dac(15)-dac(1))):0;
  const observed=[0x3fa,0x4fa].map(r=>cpu.ram[r]===127?0:cpu.ram[r+2]+128*cpu.ram[r+3]);
  observed.push(cpu.ram[0x3fa],cpu.ram[0x4fa]);
  assert.deepEqual(observed,[key,vol?noise[idx]:0,key?80:127,127-gain],scenario+' FX F'+f);
 };
}
function checkImpact(cpu,ref,frame,first,vars){
 // OAM is transferred on the next vblank. Slot 6 contains the flash
 // for both unmodified first-stage recordings.
 const oam=read(ref+(frame-1)+'.ram');
 const [y,tile,,x]=oam.subarray(0x218,0x21c);
 const scored=first===300,visible=frame>=first && frame<first+39;
 assert.equal(tile===(scored?241:239) && y<240,visible,'WebNES spark F'+frame);
 if(process.argv.includes('--pictures'))write(ref+frame+'.fxgt',
  Buffer.concat(Array.from({length:120},(_,j)=>cpu.ram.slice((8+j)*256,(8+j)*256+160))));
 if(frame===first-1){
  const trousers=cpu.ram.subarray(84*256,104*256).reduce((n,c,i)=>
   n+Number((i&255)<160 && (c===39 || c===19)),0);
  assert.ok(trousers>=25,'Lee incomplete immediately before impact F'+frame);
 }
 const anchor=visible?oam:read(ref+(first-1)+'.ram');
 const address=0x810+(anchor[0x21b]>>1)+(((anchor[0x218]+1)>>1)<<8);
 if(visible){
  assert.equal(cpu.ram[vars.flash]+256*cpu.ram[vars.flash+1],address,'spark anchor F'+frame);
  assert.equal(cpu.ram[vars.flashId],(scored?4:0)+((y+1)&1)*2+(x&1),'spark phase F'+frame);
 }
 // Read real screen RAM. Check the four outer CHR rays and the bright
 // core separately, so a missing frame cannot hide in a mean error.
 const tips=scored?[0,3,256,259,768,769,771]:[3,256,515,771,1024,1028];
 const core=scored?[257,258,514]:[258,513,514,769,770];
 const lit=tips.every(d=>cpu.ram[address+d]===(scored?3:52)) &&
           core.every(d=>cpu.ram[address+d]===(scored?47:63)) &&
           (!scored || (cpu.ram[address+2]===27 && cpu.ram[address+513]===6 &&
                        cpu.ram[address+515]===27));
 assert.equal(lit,visible,ref+' flash F'+frame);
}
function replay(scenario){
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
const gt=read('build/kungfu-ref.gt1');
loadGt1(cpu,new DataView(gt.buffer,gt.byteOffset,gt.byteLength));
const screens=['title','intro','arena'].map(name=>read('build/kungfu/'+name+'.gtpixels'));
const blink=read('build/kungfu/blink.gtpixels');
if(scenario==='demo')return replayDemo(cpu,screens);
if(scenario==='pictures'){
 const inputs=JSON.parse(read('build/kungfu/match/trace.json'));
 const shots=[25,140,240,290,330];
 for(let f=0;f<=shots.at(-1);f++){
  const b=inputs[f].buttons;
  cpu.inReg=255^((b&8?16:0)|(b&128?1:0));
  for(let c=0;c<104200;c++)cpu.tick();
  if(!shots.includes(f))continue;
  const picture=Buffer.concat(Array.from({length:120},(_,y)=>
   cpu.ram.slice(256*(8+y),256*(8+y)+160)));
  write('build/kungfu/match/'+f+'.gt',picture);
  if(f<=240)assert.ok(picture.equals(screens[shots.indexOf(f)]),'GT screen F'+f);
  if(f>=240){
   const field=picture.subarray(76*160,96*160);
   assert.ok(!field.includes(43),'pink skin in the playfield F'+f);
   assert.ok(field.includes(47) && field.includes(27),'lost skin highlights or edges F'+f);
   if(f===240 || f===290){
    const eyeLine=picture.subarray(83*160+42,83*160+56);
    const eyes=Array.from(eyeLine.keys()).filter(i=>eyeLine[i]===5);
    assert.equal(eyes.length,2,'Lee eye detail F'+f);
    assert.equal(eyes[1]-eyes[0],2,'Lee eye spacing F'+f);
    assert.equal(picture[81*160+(f===240?93:85)],0,'extended brow F'+f);
    assert.equal(picture[81*160+(f===240?95:87)],5,'Wang profile F'+f);
   }
  }
 }
 console.log('GT captures',shots,'matched title, stage and arena, checked fighter palette');
 return;
}
let stage=0,start=-100;
for(let frame=0;frame<450&&stage<3;frame++){
 cpu.inReg=frame>=start&&frame<start+6?239:255;
 for(let c=0;c<104200;c++)cpu.tick();
 const screen=screens[stage];
 let diff=0;
 for(let y=0;y<120;y++)
  for(let x=0;x<160;x++)
   if(cpu.ram[256*(8+y)+x]!==screen[y*160+x])diff++;
 if(frame>=32 && frame<112){
  const title=(frame>=33 && ((frame-33)&8)===0)?blink:screens[0];
  const startRow=72;
  for(let y=startRow;y<startRow+5;y++)for(let x=0;x<160;x++)
   assert.equal(cpu.ram[256*(8+y)+x],title[y*160+x],'start prompt F'+frame);
 }
 if(!diff){
  if(stage===2)assert.equal(frame,237,'arena timing');
  if(!stage)start=30;
  stage++;
 }
}
assert.equal(stage,3);
if(scenario==='win'){
 const vars=Object.fromEntries(JSON.parse(read('build/kungfu-ref.gt1.map.json')).fragments
   .filter(v=>v.kind==='BSS').map(v=>[v.name,v.start]));
 const ram=name=>cpu.ram[vars[name]];
 const inputs=Array(2200).fill(0);
 // Fixed button edges only. No writes to the game state.
 for(const [start,n,key] of [
  [30,4,8],[240,51,128],[291,2,2],[293,51,128],[349,7,128],[356,1,2],
  [416,7,128],[423,1,2],[424,54,128],[483,7,128],[490,1,2],[550,4,128],
  [554,3,64],[557,1,1],[558,1,64],[629,1,1],[704,1,1],[775,1,1],[851,1,1],
  [852,56,64],[908,7,128],[915,1,2],[975,7,128],[982,1,2],[1042,7,128],
  [1049,1,2],[1050,54,128],[1109,4,128],[1113,3,64],[1116,1,1],[1186,1,1],
  [1261,1,1],[1332,1,1],[1408,1,1],[1409,7,64]
 ])inputs.fill(key,start,start+n);
 const dir='build/kungfu/win/';
 if(process.argv.includes('--chen'))return replayChen(cpu,ram,vars,inputs);
 const parry=process.argv.includes('--parry'),dodge=process.argv.includes('--dodge');
 const tao=parry||dodge||process.argv.includes('--tao');
 const variant=parry?'punch':dodge?'leap':'far';
 const far=dir+variant+'/';
 const end=parry?2160:dodge?2111:2090;
 let taoFx;
 const visuals=new Map(),pixelErrors=[];
 if(parry){
  const data=read(far+'samples.bin'),size=23*160;
  for(let i=0;i<data.length;i+=size+2)
   visuals.set(data.readUInt16LE(i),data.subarray(i+2,i+2+size));
  assert.equal(visuals.size,45);
 }
 if(tao){
  // Each engine has its own winning prefix. Hold left from the start
  // of the second fight in both, without changing RAM or enemy state.
  const nes=JSON.parse(read(dir+'inputs.json'));
  inputs.fill(64,1952);
  nes.fill(64,1952);
  if(parry)inputs[2068]=nes[2068]=65;
  if(dodge)inputs[2084]=nes[2084]=16;
  const path=dir+variant+'-inputs.json';
  if(!existsSync(far+end+'.ram') || !existsSync(path) || read(path,'utf8')!==JSON.stringify(nes)){
   write(path,JSON.stringify(nes));
   execFileSync(process.execPath,['games/kungfu/reference.mjs',String(end+1),path,far,'--ram-only']);
  }
  const trace=JSON.parse(read(far+'trace.json'));
  assert.deepEqual(trace.slice(1952,end+1).map(r=>r.buttons),inputs.slice(1952,end+1));
  taoFx=checkEffects(cpu,trace,variant);
 }
 const cross=tao?far:dir;
 if(!existsSync(cross+'cross/trace.json') || !existsSync(cross+'gt-inputs.json') ||
    read(cross+'gt-inputs.json','utf8')!==JSON.stringify(inputs)){
  write(cross+'gt-inputs.json',JSON.stringify(inputs));
  execFileSync(process.execPath,['games/kungfu/reference.mjs','2200',cross+'gt-inputs.json',cross+'cross','--ram-only']);
 }
 const same=JSON.parse(read(cross+'cross/trace.json'));
 assert.deepEqual(same.map(frame=>frame.buttons),inputs);
 const gtHits=[],nesHits=[];
 let previous='',prior='';
 const ref=JSON.parse(read(dir+'trace.json'));
 const controls=[0x1fa,0x2fa,0x3fa,0x4fa];
 const pulses=[0,0,0,0,0,0,0,0];
 const fx=checkEffects(cpu,ref,'victory');
 let ko=0,second=0,score=0,health=0,firstTaoDiff=0;
 const errors=[];
 const dac=v=>v/(8128+100*v);
 const gain=v=>{
  const value=(13+Math.round(50*(dac(v)-dac(1))/(dac(15)-dac(1))))*82;
  return v?127-Math.max(13,value%100===50?2*Math.round(value/200):Math.round(value/100)):127;
 };
 for(let f=238;f<inputs.length;f++){
  const b=inputs[f];
  cpu.inReg=255^((b&128?1:0)|(b&64?2:0)|(b&16?8:0)|(b&2?64:0)|(b&1?128:0));
  for(let c=0;c<104200;c++)cpu.tick();
  if(!ko){
   const b=read(cross+'cross/'+f+'.ram');
   const current=ram('damage')+'/'+ram('loss'),target=b[0xdb]+'/'+b[0xdc];
   if(current!==previous)gtHits.push(f+' '+current);
   if(target!==prior)nesHits.push(f+' '+target);
   previous=current;prior=target;
  }
  if(!ko && ram('loss')===9){
   ko=f;
   score=Number(Array.from(cpu.ram.slice(vars.score,vars.score+4)).join(''));
   health=9-ram('damage');
  }
  if(!ko)continue;
  const n=f-ko;
  if(n>=1 && n<=304){
   try{fx(1370+n);}catch(e){errors.push([n,e.message.split('\n')[0]]);}
   for(const [a,v] of ref[1370+n].apu)if(a>=0x4000 && a<=0x4007)pulses[a-0x4000]=v;
   for(let i=0;i<2;i++){
    const r=controls[i],v=pulses[4*i]&15;
    const timer=pulses[4*i+2]+256*(pulses[4*i+3]&7);
    const key=Math.round(1789773*32768/(16*(timer+1)*7812.5));
    if(cpu.ram[r]!==gain(v) || (v && cpu.ram[r+2]+128*cpu.ram[r+3]!==key))
     errors.push([n,i,cpu.ram[r],gain(v)]);
   }
  }
  if(!second && ram('level')===2)second=f;
  if([42,80,110,140,170,200,230,260,311].includes(n) || (second&&[32,130,151].includes(f-second))){
   const screen=Buffer.concat(Array.from({length:120},(_,i)=>cpu.ram.slice((8+i)*256,(8+i)*256+160)));
   write(dir+'gt-'+(second?'tao'+(f-second):n)+'.bin',screen);
   if(n===311)assert.deepEqual(screen.subarray(74*160,76*160),screens[2].subarray(74*160,76*160),'score sprite residue');
   if(second && f-second===32)assert.ok(screen.equals(read(dir+'1850.gtpixels')),'stage 2 intro');
   if(!tao && second && f-second===130){
    const target=read(dir+'1956.gtpixels');
    let different=0;
    for(let j=0;j<screen.length;j++){
     const y=j/160|0,x=j%160;
     if(y>=23 && y<28 && ((x>=28&&x<52)||(x>=64&&x<88)))continue;
     if(screen[j]!==target[j])different++;
    }
    assert.equal(different,0,'stage 2 before movement, excluding different scores');
   }
  }
  if(tao && f>=1960){
   const target=read(far+f+'.ram');
   assert.equal(ram('damage'),target[0xdb],'Tao damage F'+f);
   assert.equal(ram('loss'),target[0xdc],'opponent damage F'+f);
   if(f<=(parry?2155:end)){
    assert.equal(ram('enemy'),target[0xcb],'Tao position F'+f);
    assert.equal(ram('state'),target[0xce],'Tao animation F'+f);
   }
   const active=[1,2,3].find(z=>target[0x1fc+4*z]===144+12*z)||0;
   assert.equal(ram('zone'),active,'Tao fireball height F'+f);
   if(active){
    assert.equal(ram('ball'),target[0x1ff+4*active],'fireball X F'+f);
    assert.equal(0xca+ram('flame'),target[0x1fd+4*active],'fireball tile F'+f);
   }
   taoFx(f);
   if(visuals.has(f)){
    const expected=visuals.get(f);
    let diff=0;
    for(let y=0;y<23;y++)for(let x=0;x<160;x++)
     if(cpu.ram[256*(y+81)+x]!==expected[y*160+x])diff++;
    if(diff)pixelErrors.push([f,diff]);
   }
   if(parry && f===2078)assert.equal(ram('parry'),26);
   if(dodge && f===2090)assert.ok(ram('jump'));
   if(f===end){
    assert.equal(ram('damage'),dodge?0:1);
    if(parry){
     assert.deepEqual(pixelErrors,[],'Tao punch and projectile 160x23');
     console.log('Tao 160x23 samples matched',visuals.size);
    }
    console.log('Tao',variant,'verified through F'+end);
    break;
   }
  }
  if(!tao && second && f>=1956){
   const target=read(dir+f+'.ram');
   if(!firstTaoDiff && (ram('enemy')!==target[0xcb] || ram('state')!==target[0xce]))
    firstTaoDiff=f;
  }
 }
 if(!tao){
  console.log('Idle Tao first pose or X difference',firstTaoDiff||'none through F2199');
  assert.ok(!firstTaoDiff || firstTaoDiff>=2179);
 }
 console.log('KO',ko,'Tao',second,'health',health,'score before',score,'after',Array.from(cpu.ram.slice(vars.score,vars.score+4)).join(''));
 console.log('Same-input damage (Lee/Wang) GT',gtHits.join(', '),'WebNES',nesHits.join(', '));
 assert.equal(gtHits[1],nesHits[1],'first kick');
 console.log('victory audio differences',errors.length,errors.slice(0,10));
 assert.ok(ko && second>ko);
 assert.equal(ram('level'),2);
 assert.equal(ram('lives'),2);
 assert.equal(Number(Array.from(cpu.ram.slice(vars.score,vars.score+4)).join('')),
  score+1+8*health+(health===9?50:0)+(parry?1:0));
 assert.deepEqual(errors,[]);
 return;
}
if(scenario==='round'){
 const vars=Object.fromEntries(JSON.parse(read('build/kungfu-ref.gt1.map.json')).fragments
   .filter(v=>v.kind==='BSS').map(v=>[v.name,v.start]));
 const ram=name=>cpu.ram[vars[name]];
 const blows=[],nesBlows=[];
 const dir='build/kungfu/idle/';
 const trace=JSON.parse(read(dir+'trace.json'));
 const nesPose=[];
 let lastHp=0;
 for(let f=238;f<1532;f++){
  const r=read(dir+(f-1)+'.ram');
  if(r[0xdb]>lastHp)nesBlows.push(f);
  lastHp=r[0xdb];
  nesPose[f]=r[0xcb]+'/'+r[0xce];
 }
 const fall=read(dir+'down1404.bin'),feet=read(dir+'down1443.bin');
 const retry=read(dir+'retry.bin');
 const field=()=>Buffer.concat(Array.from({length:20},(_,i)=>cpu.ram.slice((84+i)*256,(84+i)*256+160)));
 const diff=(a,b)=>a.reduce((s,v,i)=>s+(v!==b[i]),0);
 const check=checkEffects(cpu,trace,'KO');
 const downFrames=[];
 let delta=0,first=0;
 let previous=0,ko=0,restart=0;
 const changes=[];
 let old='';
 for(let f=238;f<2200;f++){
  cpu.inReg=255;
  for(let c=0;c<104200;c++)cpu.tick();
  const d=ram('damage');
  const pose=[ram('enemy'),ram('state')].join('/');
  if(!first && pose!==nesPose[f])first=f;
  if(pose!==old){changes.push(f+'='+pose);old=pose;}
  if(d!==previous){
   if(d)blows.push(f);
   previous=d;
  }
  if(d===9 && !ko)ko=f;
  if(ko && f-ko<=62)check(nesBlows[8]+f-ko);
  if(ko && f-ko>=57 && !restart && ram('lives')===2){
   const pic=field();
   const a=diff(pic,fall),b=diff(pic,feet);
   if(a!==b && downFrames.at(-1)?.raised!==(b<a))downFrames.push({f,raised:b<a});
   delta=Math.max(delta,Math.min(a,b));
  }
  if(ram('lives')===1 && !restart)restart=f;
  if(restart && !d && ram('enemy')===152 && f-restart>127)break;
 }
 console.log('Wang transitions',changes.length,'first pose difference',first);
 console.log('Hit frames GT',blows.join(' '),'WebNES',nesBlows.join(' '),'retry',restart);
 console.log('Fall pose changes',downFrames.map(r=>r.f).join(' '),'max diff',delta);
 assert.ok(first>=625,'Wang diverged before the first close range attack at '+first);
 assert.equal(delta,0,'fallen sprites and staff');
 assert.equal(downFrames.filter(r=>r.raised).length,6);
 assert.equal(downFrames.at(-1).raised,false,'last foot lowered');
 assert.equal(blows.length,9);
 assert.ok(restart>ko && restart-ko<200);
 assert.equal(ram('damage'),0);
 assert.equal(ram('lives'),1);
 const screen=Buffer.concat(Array.from({length:120},(_,i)=>cpu.ram.slice((8+i)*256,(8+i)*256+160)));
 assert.equal(diff(screen,retry),0,'retry screen including spare life');
 return;
}
if(scenario==='jump'||scenario==='fly'){
 const ref='build/kungfu/'+scenario+'/';
 const trace=JSON.parse(read(ref+'trace.json'));
 const check=checkEffects(cpu,trace,scenario);
 const target=read(ref+'air.bin');
 const errors=[];
 const firstBar=cpu.ram[113*256+36];
 let changed=0;
 const end=scenario==='fly'?340:296;
 assert.equal(target.length,(end-239)*6400);
 for(let f=238;f<end;f++){
  const key=trace[f].buttons;
  cpu.inReg=255^((key&128?1:0)|(key&2?64:0)|(key&16?8:0));
  for(let c=0;c<104200;c++)cpu.tick();
  check(f);
  if(f<239)continue;
  const crop=Buffer.concat(Array.from({length:40},(_,i)=>
    cpu.ram.slice((64+i)*256,(64+i)*256+160)));
  const expected=target.subarray((f-239)*6400,(f-238)*6400);
  const count=crop.reduce((n,v,i)=>n+(expected[i]!==v),0);
  errors.push(count);
  if(!changed && cpu.ram[113*256+36]!==firstBar)changed=f;
  if(count>=110)console.log(scenario,'F'+f,count,'pixels');
  if(f<=251 || (f>=297 && f<=314))assert.equal(count,0,scenario+' both fighters F'+f);
 }
 if(scenario==='fly')assert.equal(changed,316,'first reverse strike');
 console.log(scenario,'160x40, frames',errors.length,'exact',errors.filter(n=>!n).length,
  'max',Math.max(...errors),'average',(errors.reduce((a,b)=>a+b,0)/errors.length).toFixed(2));
 assert.ok(Math.max(...errors)<110,'jump or landing diverged');
 return;
}
if(scenario==='hit'||scenario==='match'){
 const ref='build/kungfu/'+scenario+'/';
 const trace=JSON.parse(read(ref+'trace.json'));
 const scores=read(ref+'scores.bin');
 const impacts=read(ref+'impact.bin'),residuals=[];
 const vars=Object.fromEntries(JSON.parse(read('build/kungfu-ref.gt1.map.json')).fragments
  .filter(v=>v.kind==='BSS').map(v=>[v.name,v.start]));
 const strike=scenario==='hit'?300:330;
 if(process.argv.includes('--noise'))return captureNoise(cpu,trace,scenario);
 const target=read(ref+'bar.bin');
 const bar=()=>Buffer.concat([105,106].map(y=>cpu.ram.slice((y+8)*256+36,(y+8)*256+124)));
 const full=bar();
 let changed=0;
 const check=checkEffects(cpu,trace,scenario);
 for(let f=238;f<376;f++){
  const key=trace[f].buttons;
  cpu.inReg=255^((key&128?1:0)|(key&2?64:0));
  for(let c=0;c<104200;c++)cpu.tick();
  check(f);
  if(f>=strike-1 && f<=strike+39)checkImpact(cpu,ref,f,strike,vars);
  if(f>=strike && f<strike+45){
   let diff=0,offset=(f-strike)*3200;
   for(let y=84;y<104;y++)for(let x=0;x<160;x++)
    if(cpu.ram[256*y+x]!==impacts[offset++])diff++;
   residuals.push(diff);
  }
  if(f>=337&&f<=375){
   const crop=(x,y,w,length=4)=>Buffer.concat(Array.from({length},(_,i)=>
    cpu.ram.slice((8+y+i)*256+x,(8+y+i)*256+x+w)));
   const result=Buffer.concat([crop(28,23,24,5),crop(64,23,24,5),crop(83,73,12,5)]);
   const expected=scores.subarray((f-337)*300,(f-336)*300);
   assert.ok(result.equals(expected),scenario+' score or popup mismatch on frame '+f);
  }
  if(!changed&&!bar().equals(full))changed=f;
 }
 console.log(scenario,changed,'different pixels',bar().reduce((n,v,i)=>n+(target[i]!=v),0));
 const peak=Math.max(...residuals);
 const mean=residuals.reduce((a,b)=>a+b,0)/residuals.length;
 console.log('strike',scenario,'160x20, frames',residuals.length,'max',peak,'average',mean.toFixed(2));
 assert.ok(peak<45 && mean<10,'recoil or spark mismatch');
 assert.equal(changed,scenario==='hit'?304:330,'first HUD change');
 assert.ok(bar().equals(target));
 return;
}
if(typeof scenario==='number'){
 const tick=key=>{
  cpu.inReg=255^key;
  for(let c=0;c<104200;c++)cpu.tick();
 };
 const field=()=>Buffer.concat(Array.from({length:20},(_,y)=>
  cpu.ram.slice((84+y)*256+20,(84+y)*256+140)));
 for(let f=0;f<48;f++)tick(1);
 for(let f=0;f<4;f++)tick(0);
 const idle=field();
 tick(scenario);
 for(let f=0;f<6;f++)tick(0);
 const active=field();
 // Lee is centered at x=72. Wang can change stance during recovery.
 const left=b=>Buffer.concat(Array.from({length:20},(_,i)=>b.subarray(i*120,i*120+56)));
 assert.ok(!left(active).equals(left(idle)),'attack missing');
 for(let f=0;f<50;f++)tick(0);
 assert.ok(left(field()).equals(left(idle)),'sprite damage after attack '+scenario);
 console.log('close-range restoration passed',scenario);
 return;
}
if(scenario){
 const inputs=JSON.parse(read('build/kungfu/'+scenario+'.json'));
 const check=checkEffects(cpu,JSON.parse(read('build/kungfu/'+scenario+'/trace.json')),scenario);
 const expected=read('build/kungfu/'+scenario+'/lee.bin');
 const errors=[];
 for(let f=238;f<=320;f++){
  const buttons=inputs[f];
  cpu.inReg=255^((buttons&1?128:0)|(buttons&2?64:0)|(buttons&32?4:0)|(buttons&128?1:0));
  for(let c=0;c<104200;c++)cpu.tick();
  check(f);
  const crop=Buffer.concat(Array.from({length:17},(_,y)=>
   cpu.ram.slice((87+y)*256+32,(87+y)*256+68)));
  const offset=(f-238)*crop.length;
  if(!crop.equals(expected.subarray(offset,offset+crop.length)))errors.push(f);
 }
 assert.deepEqual(errors,[],scenario+' mismatched frames');
 console.log(scenario,'83 Lee crops matched');
 return;
}
for(let f=0;f<48;f++){
 cpu.inReg=255^(f<16?1:f<32?2:0);
 for(let c=0;c<104200;c++)cpu.tick();
 const crop=Buffer.concat(Array.from({length:16},(_,y)=>
  cpu.ram.slice((88+y)*256+20,(88+y)*256+66)));
 if(f>=1 && f<=16){
  const expected=read('build/kungfu/right-'+(285+f)+'.bin');
  const errors=crop.reduce((n,v,i)=>n+Number(v!==expected[i]),0);
  assert.equal(errors,0,'Lee pixel differences at movement tick '+f);
 }
 if(f>=34){
  const idle=Buffer.concat(Array.from({length:16},(_,y)=>
   screens[2].subarray((80+y)*160+20,(80+y)*160+66)));
  assert.ok(crop.equals(idle),'residue after reversing at '+f);
 }
}
console.log('16 WebNES walk crops and 14 idle crops matched');
}
function replayDemo(cpu,screens){
 const {fragments}=JSON.parse(read('build/kungfu-ref.gt1.map.json'));
 const masks=fragments.filter(v=>v.name.startsWith('pose_mask') && v.kind==='DATA')
  .map(v=>({...v,initial:cpu.ram.slice(v.start,v.end)}));
 const vars=Object.fromEntries(fragments
   .filter(v=>v.kind==='BSS').map(v=>[v.name,v.start]));
 const ram=n=>cpu.ram[vars[n]];
 const screen=()=>Buffer.concat(Array.from({length:120},(_,y)=>cpu.ram.slice(256*(8+y),256*(8+y)+160)));
 const hud=read('build/kungfu/demo/hud.bin');
 let f=-1;
 function tick(keys=0){
  f++;
  cpu.inReg=255^keys;
  for(let c=0;c<104200;c++)cpu.tick();
 }
 function waitScreen(target,max,keys=0){
  for(let i=0;i<max;i++){
   tick(keys);
   if(screen().equals(target))return f;
  }
  assert.fail('screen timeout at F'+f);
 }
 const title=waitScreen(screens[0],60);
 while(f<title+299){tick();assert.equal(ram('demo'),0,'early attract');}
 tick();
 assert.equal(ram('demo'),1,'300 idle ticks');
 const begin=f,commands=new Set(),poses=new Set();
 let sound=false,first=0;
 const offsets=[];
 while(ram('demo') && f<begin+1800){
  tick();
  assert.equal(cpu.ram[0x1fa],127,'demo pulse 1');
  assert.equal(cpu.ram[0x2fa],127,'demo pulse 2');
  if(cpu.ram[0x3fa]!==127 || cpu.ram[0x4fa]!==127)sound=true;
  if(ram('demoPC')){
   if(!first)first=f;
   // Align the first jump to the NES command, independent of the title timeout.
   const frame=262+f-first;
   if(frame<317){
    const target=read('build/kungfu/demo/'+frame+'.ram');
    assert.equal(ram('enemy'),target[0xcb],'demo Wang X at NES F'+frame);
    const dx=Math.abs(ram('leeX')-target[0xbb]);
    assert.ok(dx<=4,'demo Lee X at NES F'+frame);
    if(dx || ram('state')!==target[0xce])offsets.push(frame);
   }
   commands.add(ram('demoPC'));
   poses.add(ram('leeX'));
   assert.equal(ram('loss')+ram('damage'),0);
   for(const n of ['score','best'])assert.equal(cpu.ram.slice(vars[n],vars[n]+4).some(Boolean),false);
  }
  if(f===begin+130){
   const picture=screen();
   assert.ok(Buffer.concat([picture.subarray(0,73*160),picture.subarray(96*160)]).equals(hud),'NES demo HUD');
  }
 }
 assert.equal(ram('demo'),0,'return to title');
 assert.equal(commands.size,40);
 assert.ok(offsets.length<=4,'demo first jump diverged at '+offsets);
 console.log('first command',first,'first jump position or pose differences at NES frames',offsets);
 assert.ok(poses.size>20 && sound,'demo action and effects');
 const end=f;
 waitScreen(screens[0],24);
 for(let i=0;i<150;i++)tick();
 for(let i=0;i<330;i++){tick(1);assert.equal(ram('demo'),0,'held Right');}
 const released=f;
 while(!ram('demo') && f<released+305)tick();
 const delay=f-released;
 assert.ok(delay>=300 && delay<=301,'idle reset after release '+delay);
 for(let i=0;i<80;i++)tick();
 tick(128);
 waitScreen(screens[0],25);
 for(let i=0;i<5;i++)tick();
 assert.equal(ram('demo'),0);
 for(let i=0;i<5;i++)tick(16);
 waitScreen(screens[1],130);
 waitScreen(screens[2],145);
 assert.equal(ram('demo'),0,'manual start');
 for(const v of masks)
  assert.deepEqual(cpu.ram.slice(v.start,v.end),v.initial,'sprite data overwritten '+v.name);
 console.log('title',title,'demo',begin,'end',end,'commands',commands.size,'idle after hold',delay,'A exit and manual Start passed');
}
function replayChen(cpu,ram,vars,inputs){
 const dir='build/kungfu/chen/';
 // No game memory writes. The two controllers win the first two fights
 // independently, then use the same input from the stage 3 transition.
 inputs.push(...Array(1500).fill(0));
 for(const [start,n,key] of [
  [1956,53,128],[2012,1,1],[2068,4,128],[2072,3,64],[2075,1,1],
  [2132,4,128],[2136,3,64],[2139,1,1],[2140,56,64],[2196,4,128],
  [2200,3,64],[2203,1,1],[2204,21,64],[2225,1,1],[2226,55,64],
  [2281,4,128],[2285,3,64],[2288,1,1],[2289,51,64],[2345,4,128],
  [2349,3,64],[2352,1,1],[2353,14,64],[2369,57,128],[2426,1,2],
  [2427,51,128],[2482,4,128],[2486,3,64],[2489,1,1],[2508,3,64],
  [2511,1,1],[2512,57,64],[2570,1,128],[2571,3,64],[2574,1,1],
  [2575,56,64],[2631,4,128],[2635,3,64],[2638,1,1],[2639,7,64]
 ])inputs.fill(key,start,start+n);
 const trace=JSON.parse(read(dir+'trace.json'));
 const fx=checkEffects(cpu,trace,'chain');
 const score=()=>Number(Array.from(cpu.ram.slice(vars.score,vars.score+4)).join(''));
 const diffs=[],hits=[];
 let samples=0;
 let start=0,ko=0,damage=0;
 for(let f=238;f<inputs.length;f++){
  const b=inputs[f];
  cpu.inReg=255^((b&128?1:0)|(b&64?2:0)|(b&2?64:0)|(b&1?128:0));
  for(let c=0;c<104200;c++)cpu.tick();
  if(!ko && ram('level')===2 && ram('loss')===9 && ram('damage')===0)ko=f;
  if(ram('level')!==3)continue;
  if(!start)start=f;
  const ref=3603+f-start;
  assert.equal(trace[ref].buttons,b,'Chen controller F'+ref);
  if(ref>=3731){
   const target=read(dir+ref+'.ram');
   if(ram('damage')!==damage){damage=ram('damage');hits.push(ref);}
   if(ref<=3912){
    assert.equal(ram('enemy'),target[0xcb],'Chen X F'+ref);
    assert.equal(ram('state'),target[0xce],'Chen animation F'+ref);
    assert.equal(ram('links'),target[0xa4]&15,'links F'+ref);
    if(ram('links'))assert.equal(ram('ball'),target[0xab],'chain X F'+ref);
    assert.equal(damage,target[0xdb],'chain hit F'+ref);
   }
   fx(ref);
  }
  if(existsSync(dir+ref+'.gtpixels')){
   samples++;
   // The stage card aliases blank rows while the hidden pages unpack poses.
   const screen=Buffer.concat(Array.from({length:120},(_,y)=>{
    const addr=256*cpu.ram[256+2*y];
    return cpu.ram.slice(addr,addr+160);
   }));
   const target=read(dir+ref+'.gtpixels');
   write(dir+ref+'.gt',screen);
   let diff=0;
   for(let j=0;j<screen.length;j++){
    const x=j%160,y=j/160|0;
    if(ref>=3731 && y>=23 && y<28 && ((x>=28&&x<52)||(x>=64&&x<88)))continue;
    if(screen[j]!==target[j])diff++;
   }
   if(diff)diffs.push([ref,diff]);
  }
  if(ref===3912)break;
 }
 console.log('Tao KO',ko,'Chen',start,'score x100',score(),'hit',hits,'pixel differences',JSON.stringify(diffs));
 assert.ok(ko && start>ko);
 assert.equal(score(),156);
 assert.deepEqual(hits,[3789,3863]);
 assert.equal(samples,38);
 assert.deepEqual(diffs,[],'Chen intro, chain, impact and HUD outside score');
}
if(process.argv.includes('--pictures')){
 replay('pictures');
 replay('hit');
 replay('match');
}else if(process.argv.includes('--demo')){
 replay('demo');
}else if(['--win','--tao','--parry','--dodge','--chen'].some(flag=>process.argv.includes(flag))){
 replay('win');
}else if(process.argv.includes('--round')){
 replay('round');
}else if(process.argv.includes('--noise')){
 replay('hit');
 replay('match');
 comparison();
}else{
replay('jump');
replay('fly');
replay('hit');
replay('match');
replay();
replay('actions');
replay('high');
replay('low');
for(const key of [128,64,132,68])replay(key);
}
