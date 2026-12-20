// Compare each winning team's 10x15 boxes on actual VGA scans, through
// both phases of every celebration. No direct edits to emulated RAM.
import assert from 'node:assert/strict';
import {readFileSync as read,writeFileSync as write} from 'node:fs';
import {cpu,v,dir} from './volleyball-boot.mjs';

const shapes=JSON.parse(read(dir+'shapes.json'));
const court=read(dir+'court.pixels'), screen=Buffer.alloc(160*120);
const results=[];
let line=-1,col=0,last=0,current=null,mixed=0;
for(const sprite of shapes.slice(12,16)){
 // Each dark eye has skin on both sides. Separate the smile from the jersey.
 assert.deepEqual(sprite[4].slice(2,8),[27,0,27,27,0,27]);
 assert.deepEqual(sprite[5].slice(4,6),[3,3]);
 assert.deepEqual(sprite[6].slice(4,6),[27,27]);
}
function references(team){
 const boxes=[];
 for(let i=4*team;i<4*team+4;i++){
  boxes.push(v('old',2*i)+160*(v('old',2*i+1)-8));
 }
 const phases=[0,1].map(phase=>{
  const out=Buffer.from(court), sprite=shapes[12+2*team+phase];
  for(const base of boxes)for(let y=0;y<15;y++)for(let x=0;x<10;x++){
   if(sprite[y][x]!==24)out[base+y*160+x]=sprite[y][x];
  }
  return out;
 });
 return {boxes,phases};
}
function capture(){
 if(v('scene')!==5){current=null;return;}
 if(!current){
  const team=v('winner');
  const stats={team,good:0,bad:0,switches:0,peak:0};
  results.push(stats);
  current={...references(team),stats,phase:-1,finished:false};
 }
 const {boxes,phases,stats}=current;
 if(current.finished)return;
 if(v('clock30')===59||v('clock30')===60){current.finished=true;return;}
 const errors=phases.map(p=>{
  let n=0;
  for(const base of boxes)for(let y=0;y<15;y++)for(let x=0;x<10;x++){
   const i=base+y*160+x;
   if(screen[i]!==p[i])n++;
  }
  return n;
 });
 const phase=errors.indexOf(0);
 if(phase<0){
  if(current.phase>=0){
   stats.bad++;
   stats.peak=Math.max(stats.peak,Math.min(...errors));
  }
  return;
 }
 assert.equal(mixed,0,'a repeated VGA line changed during the cheer');
 if(current.phase!==phase){
  if(current.phase>=0)stats.switches++;
  write(dir+'cheer'+stats.team+'-'+phase+'.raw',screen);
  current.phase=phase;
 }
 stats.good++;
}
for(let t=0;t<2300*104200;t++){
 cpu.tick();
 const val=cpu.out,fall=last&~val;
 last=val;
 if(fall&128){
  line=-1;capture();mixed=0;
  if(results.length===3 && v('scene')===3)break;
 }
 if(fall&64){line++;col=0;}
 if(line>=35&&line<515&&col>=36&&col<196){
  const index=((line-35)>>2)*160+col-36,copy=(line-35)&3;
  if(!copy)screen[index]=val&63;
  else if(copy<3&&index<95*160&&screen[index]!== (val&63))mixed++;
 }
 col++;
}
console.log(results);
assert.deepEqual(results.map(r=>r.team),[0,1,1]);
for(const s of results){
 assert.equal(s.bad,0,'incomplete cheer frames');
 assert.equal(s.switches,7);
 assert(s.good>=110);
}
