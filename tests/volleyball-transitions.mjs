// Inspect the scanout, including the refreshes while a scene is being built.
import assert from 'node:assert/strict';
import {cpu,v} from './volleyball-boot.mjs';

const quick=process.argv.includes('--quick');
let frame=0, last=0, line=-1, col=0, start=-1, title=-1;
let run=0, longest=0, bad=0, worst=0, ink=0, matches=true;
const previous=new Uint8Array(160);
const changes=[];
for(let t=0;t<(quick?650:2700)*104200;t++){
 cpu.tick();
 const val=cpu.out,fall=last&~val;
 last=val;
 if(fall&128){
  if(title>=0 && frame>title+2){
   // A uniform green page would pass the black-pixel check but still blank
   // the court. All 120 rows must remain independently addressable.
   for(let y=0;y<120;y++)assert.equal(cpu.ram[0x100+2*y],y+8);
   worst=Math.max(worst,longest);
   if(longest>=16){
    if(bad<6)console.log('Repeated scanlines',frame,longest);
    bad++;
   }
  }
  frame++;
  line=-1;run=longest=0;
  const scene=v('scene');
  if(scene!==changes.at(-1)?.[1])changes.push([frame,scene]);
  if(title<0&&scene===1)title=frame;
  assert.notEqual(scene,2);
  if(start<0&&scene===4&&v('age')>=10&&(quick||changes.filter(c=>c[1]===5).length===3))start=frame;
  cpu.inReg=frame===start?239:255;
  if(start>=0&&frame>start+45&&scene===3&&!v('exhibition'))break;
 }
 if(fall&64){col=0;line++;}
 if(line>=35&&line<515&&((line-35)&3)===0&&col>=36&&col<196){
  const x=col-36,c=val&63;
  if(!x){matches=true;ink=0;}
  if(previous[x]!==c)matches=false;
  previous[x]=c;
  if(c===0)ink++;
  if(x===159){
   run=ink?(matches?run+1:1):0;
   longest=Math.max(longest,run);
  }
 }
 col++;
}
console.log({changes,start,worst,bad});
assert(title>=0&&start>title);
assert.equal(v('scene'),3);
assert.equal(v('exhibition'),0);
assert.equal(bad,0,'a scanline containing black pixels was repeated across the screen');
