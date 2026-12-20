import assert from 'node:assert/strict';
import {writeFileSync as write,readFileSync as read} from 'node:fs';
import {cpu,r,v,vars,dir,screen} from './volleyball-boot.mjs';

function wholeMatch(){
// Whole match through the gamepad. No writes to the game's RAM.
let f=0,previous=0,lastSets=0,sideOuts=0,points=0,hold=0,done=false;
for(;f<23000;f++){
 const state=v('scene');
 let key=0;
 if(state===1&&f>40) key=16;
 if(state===3&&!v('server')&&v('clock30')>=4)key=128;
 if(state===6){
   if(!done) {
     assert.equal(v('sets',1),3);
     done=true;
     console.log('Match end',f,'CPU points',points,'sets',lastSets,'side-outs',sideOuts);
   }
   if(++hold>30)key=16;
 }
 if(state===3&&done&&v('sets',1)===0){
   assert.equal(v('points',1),0);assert.equal(v('server'),0);
   console.log('Start restarted match at',f);break;
 }
 cpu.inReg=255^key;
 for(let t=0;t<104200;t++)cpu.tick();
 if(previous!==v('scene')){
  previous=v('scene');
  if(previous===3&&v('server')&&v('points',1)===0&&v('sets',1)===0)sideOuts++;
  if(previous===3&&v('points',1)===0&&v('server')===1)console.log('CPU service',f,v('sets',1));
 }
 if(v('sets',1)!==lastSets&&!done){
  assert.equal(v('sets',1),lastSets+1);
  assert.equal(v('points',1),15);
  lastSets++;
  points+=15;
 }
}
assert(f<23000&&done&&lastSets===3&&sideOuts===1);
}
function rally(){
let humanPasses=0,humanSpikes=0;
let samples=0,oldStep=0,paused=false,resumed=false,delay=0;
let sc=0,lastStamp=0,step=0,clock=0,peak=0,served=0,appears=0,flights=0,f=0,last=0,line=-1,col=0,mix=0;
let screenOut=Buffer.alloc(19200),prev=null,changed=0;
const ball=JSON.parse(read(dir+'shapes.json'))[16],history=[],stats={},miss=[];
function capture(){
 if(sc!==4||v('scene')!==4)return;
 const x=v('bx')-2,y=v('by')-2-Math.floor(v('bz')*5/8);
 history.push([x,y]);if(history.length>5)history.shift();
 let best=0;
 for(const [x,y] of history){
  let n=0;
  for(let j=0;j<5;j++)for(let i=0;i<5;i++)if(ball[j][i]!==24&&screenOut[(y+j)*160+x+i]===ball[j][i])n++;
  best=Math.max(best,n);
 }
 if(best>=20)appears++;
 else miss.push([f,x,y,best,v('age'),v('lag')]);
 stats[best]=(stats[best]||0)+1;
 flights++;
 if(prev&&!prev.equals(screenOut))changed++;
 prev=Buffer.from(screenOut);
}
for(f=0;f<4200;f++){
 let k=f>=42&&f<47?16:0;
 if(sc===3&&v('clock30')>10)k=128|1|4;
 if(sc===4&&!v('side')){
   const i=v('receiver'),dx=v('tx')-v('px',i),dy=v('ty')-v('py',i);
   k=(dx>1?1:dx<-1?2:0)|(dy>0?4:dy<0?8:0)|(v('touches')?64:128);
 }
 if(sc===4&&f>115&&!paused){k=16;paused=true;}
 if(sc===7&&++delay===36)k=16;
 if(sc===4&&delay>=36)resumed=true;
 cpu.inReg=255^k;
 for(let t=0;t<104200;t++){
  cpu.tick();
  const val=cpu.out,fall=last&~val;last=val;
  if(fall&128){capture();line=-1;}
  if(fall&64){col=0;line++;}
  if(t%200===0 && v('scene')===4 && v('stamp')!==oldStep){
    oldStep=v('stamp');
    if(v('age')===0 && v('hitter')<4){
     if(v('flight')===18)humanPasses++;
     if(v('flight')===12){
      assert(humanPasses>humanSpikes,'a spike needs a previous pass');
      humanSpikes++;
     }
    }
    if(v('age')>0&&v('age')<v('flight')){
     const pos=v('small',6)+256*v('small',7);
     if(pos){
      for(let j=0;j<5;j++)for(let i=0;i<5;i++){
       const ink=ball[j][i];
       if(ink!==24)assert.equal(r[pos+j*256+i],ink,'ball at '+f);
      }
      samples++;
     }
    }
  }
  if(line>=35&&line<415&&col>=36&&col<196){
   const j=((line-35)>>2)*160+col-36;
   if(!((line-35)&3))screenOut[j]=val&63;
   else if(((line-35)&3)<3&&sc===4&&(val&63)!==screenOut[j])mix++;
  }
  col++;
 }
 if(f===36)write(dir+'title.raw',screen());
 if(sc!==v('scene'))console.log(f,v('scene'),v('points'),v('points',1));
 if(sc===4&&v('scene')===4){
   step+=(v('stamp')-lastStamp+256)&255;clock++;peak=Math.max(peak,v('lag'));
 }
 sc=v('scene');lastStamp=v('stamp');oldStep=lastStamp;
 if(sc===3&&v('clock30')===3)write(dir+'serve.raw',screen());
}
console.log({step,clock,fps:step*60/clock,changes:changed,peak,mix,flights,appears,samples,stats});
assert(resumed&&samples>500);
console.log({humanPasses,humanSpikes});
assert(humanSpikes>0,'A followed by B must produce a spike');
assert.equal(mix,0);
assert(step*60/clock>29);
assert(peak<13);
}
function refresh(keys=0){
 cpu.inReg=255^keys;
 for(let c=0;c<104200;c++)cpu.tick();
}
function exhibition(){
 let title=-1,begin=-1,sc=0,previous=0,stamp=0,frames=0,steps=0,lag=0;
 let strikes=0,blocks=0,ready=false,loop=false;
 const hits=[0,0,0], players=new Set(), scores=[];
 for(let f=0;f<3200;f++){
  refresh();
  const scene=v('scene'),round=v('exhibition');
  if(title<0&&scene===1)title=f;
  if(begin<0&&round){
   begin=f;
   assert(title>=0);
   assert(Math.abs(begin-title-300)<=1,'5 seconds of idle time');
  }
  assert.notEqual(scene,2,'recorded replay interrupted live exhibition');
  if(round===3)loop=true;
  if(loop&&scene===3&&round===1){
   assert.equal(round,1);
   assert.equal(v('points')+v('points',1),0);
   assert.deepEqual(hits,[17,7,12]);
   assert.deepEqual(scores,[[1,0,0],[1,0,1],[1,1,1]]);
   assert.equal(players.size,8);
   assert.equal(strikes,12);
   assert(blocks>=10);
   assert(steps*60/frames>29.5&&lag<=12);
   console.log({title,begin,hits,strikes,blocks,scores,steps,frames,fps:steps*60/frames,lag,loopAt:f});
   return;
  }
  if(scene===4){
   if(sc===4){
    steps+=(v('stamp')-stamp+256)&255;
    frames++;
    lag=Math.max(lag,v('lag'));
   }
   if(sc!==4||v('age')<previous){
    hits[round-1]++;
    players.add(v('hitter'));
    ready=v('flight')===12;
    if(ready)strikes++;
   }
   const front=v('side')?4:0;
   if(ready&&v('age')>=2&&v('age')<=7&&front!==v('receiver')&&
       v('pose',front)===(front?27:22)){
    blocks++;ready=false;
   }
  }
  if(scene===5&&sc===4){
   // scene changes at the start of scoring, before the board is updated.
   for(let i=0;i<5;i++){refresh();f++;}
   scores.push([v('points'),v('points',1),v('server')]);
  }
  sc=scene;previous=v('age');stamp=v('stamp');
 }
 throw Error('Exhibition did not loop');
}
function idle(){
 let begin=-1,pressed=false;
 for(let f=0;f<900;f++){
  // Hold during title preparation, then cancel the countdown near its end.
  let key=f>=43&&f<60?1:f>=269&&f<289?8:0;
  if(!pressed&&v('scene')===4&&v('flight')===12&&v('age')>=2){
   key=16;pressed=true;
  }
  refresh(key);
  if(v('exhibition')&&begin<0){
   begin=f;
   assert(Math.abs(begin-289-300)<=2);
  }
  if(pressed&&v('scene')===3&&!v('exhibition')){
   assert.equal(v('server'),0);
   assert.equal(v('points')+v('points',1),0);
   for(let i=0;i<20;i++)refresh();
   assert.equal(v('scene'),3);
   console.log('Idle after release',begin-289,'refreshes. Start during spike reset the match at',f);
   return;
  }
 }
 throw Error('Idle reset or live demo interrupt timed out');
}
function interrupt(){
 let seenDemo=false,pressed=false;
 for(let f=0;f<3000;f++){
  if(v('exhibition')===3)seenDemo=true;
  const start=seenDemo&&!pressed&&v('ticks',7)>4;
  if(start)pressed=true;
  cpu.inReg=start?239:255;
  for(let c=0;c<104200;c++)cpu.tick();
  if(pressed&&v('scene')===3&&!v('exhibition')){
   assert.equal(v('server'),0);
   assert.equal(v('ticks',7),0);
   console.log('Single Start tap during active audio entered play at',f);
   return;
  }
 }
 throw Error('Demo interrupt timed out');
}
// Seed the scoreboard at deuce and let the CPU earn two real points.
function deuce(){
 let stage=0;
 for(let f=0;f<1400;f++){
  const state=v('scene');
  cpu.inReg=255^(state===1?16:state===3&&!v('server')?128:0);
  if(state===3&&v('server')&&v('clock30')===4){
   if(stage===0){
    assert.equal(v('points'),0);
    assert.equal(v('points',1),0);
    r[vars.points]=r[vars.points+1]=14;
    stage=1;
   }else if(stage===1&&v('points',1)===15){
    assert.equal(v('sets',1),0);
    stage=2;
   }else if(stage===2&&v('sets',1)){
    assert.equal(v('sets',1),1);
    assert.equal(v('points',1),0);
    console.log('Deuce: side-out, 14-14, 14-15, 14-16 and new set verified');
    return;
   }
  }
  for(let t=0;t<104200;t++)cpu.tick();
  if(stage===2&&v('sets',1)&&v('scene')===5&&v('points',1)){
   assert.equal(v('points',1),16);
  }
 }
 throw Error('Deuce test timed out');
}
if(process.argv.includes('--deuce')){deuce();}
else if(process.argv.includes('--exhibition'))exhibition();
else if(process.argv.includes('--idle'))idle();
else if(process.argv.includes('--interrupt'))interrupt();
else if(process.argv.includes('--whole'))wholeMatch();
else rally();
