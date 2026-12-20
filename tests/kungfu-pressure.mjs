// Read-only pressure test. The controller selects 99 via OPTIONS, then
// plays across the wrap, including the bonus rounds. --demo supplies no input.
import {probe} from './kungfu-raster.mjs';
import {readFileSync as read,writeFileSync as write} from 'node:fs';
import {createHash} from 'node:crypto';
import assert from 'node:assert/strict';
import {Gigatron} from '../emulator/runjs/resources/gigatron.js';
import {findSysExec,loadGt1} from '../emulator/runjs/resources/gt1.js';

const mode=process.argv.includes('--mode1')?1:2;
const dir='build/kungfu/',file='build/kungfu-m'+mode+'.gt1';
const tag=mode===1?'m1-':'';
const game=read(file),map=JSON.parse(read(file+'.map.json'));
assert.equal(createHash('sha256').update(game).digest('hex'),map.sha256);
const vars=Object.fromEntries(map.fragments.map(f=>[f.name,f.start]));
const soak=process.argv.includes('--soak');
const demo=soak||process.argv.includes('--demo');
// Move away from the opening position for 26 ticks, then hold still.
// This exercises the idle fighter path while the weapon keeps moving.
const shotStage=process.argv.includes('--tao')?2:process.argv.includes('--lang')?4:0;
// --bonus uses the same controller from stage 3 through the first bonus.
const ring=map.fragments.find(f=>f.name==='pads');
const capacity=ring.end-ring.start;
// --chen replays the stage 3 pad recorded on 8b7768b, starting just
// after the same OPTIONS sequence. Each pair is [buttons, refreshes].
// Keep this separate from --bonus, which reacts to the current fight.
const fixed=process.argv.includes('--chen');
const recorded=[
 [1,42],[0,1],[9,1],[0,1],[192,95],[2,13],[10,1],[0,1],[10,1],[0,1],
 [10,1],[0,1],[10,1],[192,51],[1,21],[0,1],[9,1],[0,1],[192,95],[2,13],
 [10,1],[0,1],[10,1],[0,1],[10,1],[0,1],[10,1],[192,51],[1,21],[0,1],
 [9,1],[0,1],[192,95],[2,13],[10,1],[0,1],[10,1],[0,1],[10,1],[0,1],
 [10,1],[192,50],[1,21],[9,1],[0,1],[192,95],[2,9],[10,1],[0,1],[10,1],
 [0,1],[10,1],[0,1],[10,1],[192,51],[1,21],[0,1],[9,1],[0,1],[192,95],
 [0,1],[10,1],[0,1],[10,1],[0,1],[10,1],[0,1],[192,56],[1,21],[0,1],
 [9,1],[0,1],[192,98],[10,1],[0,1],[10,1],[0,1],[10,1],[0,1],[10,1],
 [0,1],[10,1],[192,61],[1,20],[9,1],[0,1],[9,1],[0,1],[9,1],[0,1],
 [9,1],[0,1],[192,52],[2,11],[0,1],[10,1],[0,1],[10,1],[0,1],[10,1],
 [0,1],[10,1],[0,1],[192,89],[1,9],[9,1],[0,1],[192,51],[2,21],[10,1],
 [0,1],[10,1],[192,94],[1,11],[9,1],[0,1],[192,51],[2,13],[8,1],[0,1],
 [8,1],[0,1],[8,1],[0,1],[8,1],[0,1],[8,1],[0,1],[8,1],[0,1],
 [8,1],[0,1],[8,1],[0,1],[8,1],[0,1],[8,1],[0,1],[8,1],[0,1],
 [8,1],[0,1],[8,1],[0,1],[8,1],[0,1],[8,1],[0,1],[8,1],[0,1],
 [8,1],[0,1],[8,1],[0,1],[8,1],[0,1],[8,1],[0,1],[8,1],[0,1],
 [8,1],[0,1],[8,1],[0,1],[8,1],[0,1],[8,1],[0,1],[8,1],[0,1],
 [8,1],[0,1],[8,1],
].flatMap(([buttons,n])=>Array(n).fill(buttons));
assert.equal(recorded.length,1650);
const bonusOnly=fixed||process.argv.includes('--bonus');
assert(Number(demo)+Number(bonusOnly)+Number(!!shotStage)<=1);
const cpu=new Gigatron({ramAddressWidth:17});
const rom=read('../../../build/emulator/resources/gigatron.rom');
const ram=cpu.ram,v=name=>ram[vars[name]],hz=6250000,period=104200;
ram.fill(0);
for(let i=0;i<cpu.rom.length;i++)cpu.rom[i]=rom.readUInt16BE(2*i);
const exec=findSysExec(cpu);
let boots=0;
for(let i=0;i<cpu.hz&&boots<2;i++){
 cpu.tick();
 if(cpu.pc===0xaf||cpu.nextpc===exec)boots++;
}
assert.equal(boots,2);
loadGt1(cpu,new DataView(game.buffer,game.byteOffset,game.byteLength));

// Match the foreground against all generated orientations and half-pixel
// variants. Use multiple trouser pixels as anchors in case one is covered.
// Flashes and scores intentionally cover some pixels. Save the worst fit
// for inspection instead of treating a colour count as a proof of fidelity.
const bg=read(dir+'arena.gtpixels');
const shapes=JSON.parse(read(dir+'attack-masks.json')).map(spans=>{
 const pixels=spans.flatMap(([offset,row])=>row.map((c,i)=>[160*(offset>>8)+(offset&255)+i,c]));
 const marks=pixels.filter(p=>p[1]===19).map(p=>p[0]);
 assert(marks.length);
 return {pixels,marks:[marks[marks.length>>1],marks[0],marks.at(-1)]};
});
function coverage(pic){
 const seeds=[];
 for(let i=50*160;i<96*160;i++)
  if(pic[i]===19&&(i>=76*160||bg[i]!==19))seeds.push(i);
 let best=0;
 for(const {pixels,marks} of shapes){
  for(const mark of marks)for(const seed of seeds){
   const k=seed-mark;
   let same=0;
   for(let j=0;j<pixels.length;j++){
    if(pic[k+pixels[j][0]]===pixels[j][1])same++;
    if(same+pixels.length-j-1<=best*pixels.length)break;
   }
   best=Math.max(best,same/pixels.length);
   if(best===1)return best;
  }
 }
 return best;
}

// Match each orientation directly at VGA OUT. The middle knife's tip
// extends through row 12. Comparing only the cache would miss clipping
// in either the offscreen compositor or its final transfer.
const throws=JSON.parse(read(dir+'throw-masks.json')).map(spans=>
 spans.flatMap(([n,row])=>row.map((c,j)=>[(n>>8)*160+(n&255)+j,c])));
const rotations=new Set();
function inspectThrows(pic){
 for(let id=0;id<8;id++){
  if(rotations.has(id))continue;
  const pixels=throws[id];
  for(const y of id<4?[80]:[76,88]){
   for(let x=20;x<=128;x++){
    // Near Lee the full-height character copy could hide a short
    // weapon transfer. Count only independent distant copies.
    if(Math.abs(x-((v('leeX')>>1)+16))<30)continue;
    if(pixels.every(([i,c])=>pic[160*y+x+i]===c)){
     rotations.add(id);break;
    }
   }
  }
 }
}

// Check the 24 lit pixels of the original flying score at OUT, after
// publication but before the next flight step can cross the digits.
const flyingScore=['##...#...#.','..#.#.#.#.#','##..#.#.#.#','..#.#.#.#.#','##...#...#.']
 .flatMap((row,y)=>[...row].flatMap((c,x)=>c==='#'?[(73+y)*160+x]:[]));
let completeScores=0,checkedScore=false;
const groups={},faults=[],previous=Buffer.alloc(19200);
const route=shotStage===2?'tao':shotStage===4?'lang':fixed?'chen':soak?'soak':demo?'demo':bonusOnly?'bonus':'pad';
// All bright passes can agree while the top and bottom of LEVEL arrive
// on different refreshes. Compare the whole 28x5 rectangle at VGA OUT.
const title=read(dir+'title.gtpixels');
const labelAt=(pic,y)=>Buffer.concat(Array.from({length:5},(_,i)=>pic.subarray((y+i)*160+72,(y+i)*160+100)));
const label=labelAt(title,72);
let blinkOff=false,blinks=0,partialLabels=0;
const completePopups=[0,0,0,0],missingDigits=[0,0,0,0];
const numbers=[
 ['010','101','101','101','010'],
 ['010','010','010','010','010'],
 ['010','101','010','100','111'],
 ['110','001','110','001','110']
].map(rows=>rows.join(''));
const margin=Buffer.alloc(16);
let marginErrors=0;
function checkText(f,pic){
 if(demo&&pic.subarray(13*160,22*160).equals(title.subarray(13*160,22*160))){
  const area=labelAt(pic,72);
  if(!area.some(Boolean))blinkOff=true;
  else if(!area.equals(label)){
   if(!partialLabels++)write(dir+tag+route+'-partial-label.scan',pic);
  }else if(blinkOff){blinks++;blinkOff=false;}
 }
 const value=v('popup'),x=v('marker')-1;
 // Sample once per refresh in the middle of the grounded score's lifetime.
 // The first copy and the final erase may still be in progress in RAM.
 if(!v('life')||v('life')>23||v('life')<10||v('jump')||v('airPopup')||
    !ram[vars.ticks+23]||v('out')||!value||value>3||v('bonus'))return;
 for(let i=0;i<15;i++)for(let j=0;j<3;j++){
  if(numbers[j?0:value][i]==='1'&&pic[(73+(i/3|0))*160+x+4*j+i%3]!==47){
   if(!missingDigits[value]++){
    console.log('incomplete score',f,value,x,v('level'));
    write(dir+tag+route+'-missing-'+value+'.scan',pic);
   }
   return;
  }
 }
 completePopups[value]++;
}
let lastTime=0,lastTick=0,live=false,misses=0,frames=0,longest=0,run=0;
let worst=1,worstFrame=0;
function add(group,delta,changed){
 const row=groups[group]??={refreshes:0,steps:0,images:0,maxLag:0};
 // At the last active line the interrupt clock can be ahead of the
 // last input sample consumed. Check against the linked ring capacity.
 const lag=(v('ticks')-v('fightTick'))&255;
 if(lag>row.maxLag){
  row.maxLag=lag;
  row.peak={frame:frames,stage:v('stageNumber'),jump:v('jump'),state:v('state')};
 }
 row.refreshes++;row.steps+=delta;row.images+=Number(changed);
}
// During the first demo circuit the three projectile lanes are black
// outside the fighters. Test the union of visible pixels, including
// frames after the weapon disappears. A single flame or shuriken fits
// inside four columns. Looking at sprite RAM alone misses stale pixels.
const weapons={2:0,4:0},trails={2:0,4:0};
let handTrails=0,retreatChecks=0;
function inspectShot(pic,level){
 const a=16+(v('leeX')>>1),b=16+(v('enemy')>>1);
 // After backing away the odd-X fist used to leave skin pixels
 // at y=85. Check the clear strip before the first weapon hits.
 if(shotStage&&!v('damage')&&v('zone')&&a<=36&&b-a>=40){
  retreatChecks++;
  if(pic.subarray(85*160+a+9,85*160+b-19).includes(27))handTrails++;
 }
 let min=140,max=0,ink=0;
 for(let x=20;x<140;x++){
  if(Math.abs(x-a)<=18||Math.abs(x-b)<=19)continue;
  for(let y=78;y<95;y++){
   const c=pic[160*y+x];
   if(level===2?(c===19||c===39):(c===42||c===63)){
    min=Math.min(min,x);max=Math.max(max,x);ink++;
   }
  }
 }
 if(ink>=5)weapons[level]++;
 if(max-min>=4){
  if(!trails[level])write(dir+tag+'trail-'+level+'.scan',pic);
  trails[level]++;
 }
}

// The bonus screen stops both melodies. PERFECT must still play fx10
// on channel three, then return all four channel gains to silence.
const bonusHits=[],damageAtKO=[];
let perfect=0,quiet=0,pulseLeak=0,results=0;
const fxEnd=map.fragments.find(f=>f.name==='fx10').end;
function inspectResult(){
 if(++results<3)return; // allow the foreground to finish muting
 if(results===3)bonusHits.push(v('hits'));
 if(ram[0x1fa]!==127||ram[0x2fa]!==127)pulseLeak++;
 if(v('hits')!==10)return;
 const ptr=ram[vars.ticks+14]+256*ram[vars.ticks+15];
 if(ptr>vars.fx10&&ptr<fxEnd&&ram[0x3fa]!==127)perfect++;
 if(perfect&&[0x1fa,0x2fa,0x3fa,0x4fa].every(k=>ram[k]===127))quiet++;
}

const finish=probe(cpu,vars,mode,{
 diff(f,i,first,second){
  if(f>2){
   misses++;
   if(faults.length<8)faults.push({f,x:i%160,y:i/160|0,first,second});
  }
 },
 show(f,pic,time){
  if(f>2)assert.equal(time-lastTime,period,'VGA period at '+f);
  frames++;lastTime=time;
  checkText(f,pic);
  // A flight patch taller than 20 rows can spill into aliased arena
  // pages even when every scanline and every individual BLIT agrees.
  if(f>2 && pic[96*160+16]){
   for(let y=0;y<120;y++){
    const i=y*160;
    if(pic.subarray(i,i+16).equals(margin)&&pic.subarray(i+144,i+160).equals(margin))continue;
    if(!marginErrors++){
     console.log('dirty margin',f,y);
     write(dir+tag+route+'-margin.scan',pic);
    }
    break;
   }
  }
  if(v('bonus')&&v('out'))inspectResult();
  else results=0;
  if((demo||shotStage)&&!v('out')&&ram[vars.ticks+23]&&[2,4].includes(v('level')))
   inspectShot(pic,v('level'));
  const tick=v('fightTick'),delta=(tick-lastTick)&255;
  const active=!!(ram[vars.ticks+23]&&v('enabled')&&!v('out')&&v('damage')<9&&v('loss')<9
      &&v('enemy')&&(v('enemy')!==255||v('bonus'))&&pic[96*160+16]);
  if(active&&live){
   if(v('level')===3&&!v('bonus'))assert(v('links')<=9,'chain underflow at '+f);
   assert(delta<30,'simulation clock jumped at '+f);
   const changed=!pic.subarray(48*160,96*160).equals(previous.subarray(48*160,96*160));
   if(fixed){
    if(!v('life')||v('life')>25)checkedScore=false;
    else if(!checkedScore&&v('airPopup')&&v('popup')===3&&v('life')>=21){
     checkedScore=true;
     const x=v('marker')-1;
     assert(x>=20&&x+11<=140,'score outside arena at '+f);
     assert(flyingScore.every(i=>pic[i+x]===47),'incomplete 300 at '+f);
     completeScores++;
    }
   }
   add('play',delta,changed);
   add(v('bonus')?'bonus':'fight',delta,changed);
   add(v('hitStop')?'impact':'normal',delta,changed);
   run=delta?0:run+1;longest=Math.max(longest,run);
   if(changed){
    if(v('bonus')&&rotations.size<8)inspectThrows(pic);
    const fit=coverage(pic);
    if(fit<worst){
     worst=fit;worstFrame=f;
     write(dir+tag+'worst-'+route+'.scan',pic);
    }
   }
  }else run=0;
  // The opening poses appear before the first pad read. Start the
  // interval after that read, when fightTick belongs to this fight.
  live=active&&(live||delta>0);lastTick=tick;pic.copy(previous);
 }
});
// Listen to the DAC as well as the gain registers. Sample a full
// 35-refresh window after the jingle, before the next stage starts.
let tailMin=255,tailMax=0,tailFrames=0;
function input(n,key=0){
 cpu.inReg=key^255;
 if(demo&&results>=110&&results<145){
  tailFrames+=n;
  for(let i=n*period;i>0;i--){
   cpu.tick();
   const sample=cpu.outx>>4; // exclude the status LEDs
   tailMin=Math.min(tailMin,sample);tailMax=Math.max(tailMax,sample);
  }
 }else for(let i=n*period;i>0;i--)cpu.tick();
}
const tap=(key,delay=10)=>{input(4,key);input(delay);};
const wins=[];
if(!demo){
 input(40);tap(8);tap(16,50);tap(4);tap(4);tap(4);
 const stage=shotStage||(bonusOnly?3:99);
 for(let i=0;i<(stage===99?2:stage-1);i++)tap(stage===99?2:1);
 assert.equal(v('startStage'),stage-1);
 tap(64,45);tap(16,208);
 assert.equal(v('stageNumber'),stage);
}
let lastLoss=0,lastDamage=0,contact=-1000;
const duration=shotStage?600:fixed?recorded.length:demo&&!soak?9800:bonusOnly?6000:Math.ceil(600*hz/period);
for(let i=0;i<duration;i++){
 const l=v('level'),x=v('leeX'),dx=v('enemy')-x,step=dx>0?1:2,dist=Math.abs(dx);
 if(bonusOnly&&!fixed&&l===4)break;
 const a=v('damage'),b=v('loss');
 if(b===9&&lastLoss===8){
  wins.push(v('stageNumber'));
  damageAtKO.push(a);
 }
 if(a!==lastDamage||b!==lastLoss)contact=a+b?i:-1000;
 lastDamage=a;lastLoss=b;
 let cmd;
 if(shotStage)cmd=i<26?2:0;
 else if(fixed)cmd=recorded[i];
 else if(demo)cmd=0;
 else if(v('bonus')&&v('enemy')===255){
  cmd=0;
  // Account for the controller latch and Mode 1's longer input queue.
  // From stage 03 step left between throws to separate the close pair.
  const lead=mode===1?2+((v('ticks')-v('fightTick'))&255):2;
  const reachFast=bonusOnly?41+2*lead:mode===1?50:40;
  const reachSlow=bonusOnly?36+lead:mode===1?43:35;
  let best=256;
  for(let j=0;j<3;j++){
   const t=ram[vars.fan+j],u=ram[vars.fanX+j],gap=t&64?x-u:u-x;
   if(t&&gap>0&&gap<best&&gap<=((t&128)?reachFast:reachSlow)){
    best=gap;cmd=(t&64?2:1)|(j===0?64:j===1?128:68);
   }
  }
  const stop=bonusOnly?(mode===1?88+lead:88):112;
  if((mode===1||bonusOnly)&&!cmd&&(!v('thrown')||x>stop))cmd=2;
 }else if(mode===1&&!bonusOnly&&(l===3||(l===1&&v('lives')<2))){
  // Mode 1 can miss the same jumping approach on every retry.
  // High kick just outside Chen's reach, or after losing a life to Wang.
  const range=l===3?32:30;
  cmd=dist>range?step:i%2?step|64:0;
 }else if(l===4)cmd=dist>28?step:i%2?64:0;
 else if(v('jump'))cmd=192;
 else if(i-contact<53&&dist<36)cmd=step^3;
 else cmd=dist>39?step:i%2?8|(dist>24?step:0):0;
 input(1,cmd);
}
const stats=finish();
for(const row of Object.values(groups)){
 const seconds=row.refreshes*period/hz;
 row.logicalPairsPerSecond=row.steps/2/seconds;
 row.distinctArenaFramesPerSecond=row.images/seconds;
}
const report={sha256:map.sha256,route,capacity,frames,wins,completeScores:fixed?completeScores:undefined,rotations:[...rotations].sort(),groups,longest,worst,worstFrame,misses,faults,stats,
 blinks,partialLabels,completePopups,missingDigits,marginErrors,bonusHits,damageAtKO,
 weapons,trails,retreatChecks,handTrails,perfect,quiet,pulseLeak,tailFrames,tailRange:tailFrames?tailMax-tailMin:undefined};
write(dir+tag+'pressure-'+route+'.json',JSON.stringify(report,null,2)+'\n');
console.log(report);
assert.equal(pulseLeak,0,'bonus screen restarted a pulse channel');
if(demo){
 assert(perfect>=20&&quiet>=50,'missing PERFECT jingle or silent tail');
 assert.equal(partialLabels,0,'partial LEVEL label during title blink');
 assert.equal(blinks,5,'expected one title sequence');
 assert(completePopups[2]>0,'no 200-point score observed');
 assert.deepEqual(missingDigits,[0,0,0,0],'incomplete grounded score');
 // Long runs must progress through the later levels without resetting.
 assert(v('autoPlay'),'demo stopped before a button press');
 assert(wins.length>=(soak?20:5),'not enough completed fights');
 assert.deepEqual(wins,Array.from({length:wins.length},(_,i)=>(i+1)%100));
 assert(bonusHits.length>=(soak?4:1));
 assert(bonusHits.every(n=>n===10),'each bonus must be PERFECT');
 assert.equal(tailFrames,35*bonusHits.length,'incomplete PERFECT tail');
 assert.equal(tailMax,tailMin,'oscillation after PERFECT');
}
if(demo||shotStage){
 for(const level of demo?[2,4]:[shotStage]){
  assert(weapons[level]>0,'no distant projectile on stage '+level);
  assert.equal(trails[level],0,'projectile trail on stage '+level);
 }
}
if(shotStage){
 assert(groups.fight.refreshes>300&&stats.transfers>10);
 assert(retreatChecks>0,'no retreat before the opening shot');
 assert.equal(handTrails,0,'fist pixels left behind while retreating');
}else if(fixed){
 // Different presentation costs shift the pad edges seen by the game.
 // Compare load over the tape. The adaptive route checks the victory.
 assert(groups.fight.refreshes>1200&&stats.chainWrites>0&&stats.flightSaves>0);
 assert(completeScores>=5,'insufficient flying score coverage');
 assert(groups.fight.maxLag<16,'Chen input backlog');
}else if(bonusOnly){
 assert.deepEqual(wins,[3]);
 assert.deepEqual(bonusHits,[10]);
 assert.equal(v('level'),4);
 assert(groups.bonus.refreshes>300);
 assert(groups.bonus.maxLag<16,'bonus input queue overrun');
}else{
 assert.deepEqual(wins.slice(0,5),demo?[1,2,3,4,5]:[99,0,1,2,3]);
 assert(groups.bonus.refreshes>300&&groups.play.refreshes>4500);
 assert(stats.intervals>4000&&stats.transfers>1000&&stats.fxTicks>100&&stats.fxStarts>10);
}
assert(groups.play.maxLag<capacity,'input ring overrun');
if(!fixed&&!shotStage)assert.equal(rotations.size,8,'missing rotation at VGA OUT');
assert.equal(marginErrors,0,'pixels outside arena');
assert.equal(misses+stats.splits+stats.mixed,0,'scanout mismatch');
assert.equal(stats.fxMiss+stats.irqMiss+stats.uneven,0,'audio clock');
// A bright-line comparison alone misses a whole refresh containing
// half of one pose and half of the next. Require a majority of a single
// silhouette even in the presence of attack sparks and scoring overlays.
assert(worst>0.5,'incomplete Lee at refresh '+worstFrame);
