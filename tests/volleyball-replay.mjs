import assert from 'node:assert/strict';
import {readFileSync as read,writeFileSync as write} from 'node:fs';
import {cpu,r,v,word,dir,screen} from './volleyball-boot.mjs?reference';

const demo=JSON.parse(read(dir+'demo.json')), shapes=JSON.parse(read(dir+'shapes.json'));
const [waves,ids]=JSON.parse(read(dir+'sound.json'));
const src=read(dir+'court.pixels');
const expected=demo.map(([actors,x,y,s])=>{
 const buf=Buffer.from(src);
 function draw(id,x,y){
  shapes[id].forEach((row,j)=>row.forEach((ink,i)=>{if(ink!==24)buf[(y+j)*160+x+i]=ink}));
 }
 for(const [x,page,id] of actors)draw(id,x,page-8);
 if(s!==255)draw(17,x,s);
 if(y!==255)draw(16,x,y);
 return buf;
});
let pk=-1,first=0,mixed=0,n=0,err=0,maxlag=0,out=0;
let last=0,line=-1,col=0,mix=0,f=0,cur=Buffer.alloc(19200);
let peak=0,start=-1,w=0,soundErr=0;
const rasters=[];
const stats=[],pcm=[],seq=[],pixelDiff=[];
function check(c) {
 if(v("scene")!==2)return;
 const k=word('replayStep');
 if(pk===k || k>=425 || !v("stamp")&&pk<0)return;
 if(k<pk)return;
 if(!k)first=c;
 const t=(c-first)/104200;
 if(t-2*k>maxlag)maxlag=t-2*k;
 const a=screen(),b=expected[k];
 let wrong=0;
 for (let i=0;i<95*160;i++)if(a[i]!==b[i])wrong++;
 if(wrong)err++;
 pixelDiff.push([k,wrong,+t.toFixed(2)]);
 if(k%75===0||k===124)write(dir+'pic'+k+'.raw',a);
 pk=k;n++;
}
// The test-only image goes straight from the title to the WebMSX capture.
for(let t=0;t<3300*104200;t++){
 cpu.tick();
 if(t===50*104200){
  assert.equal(v("scene"),1);
  const title=screen(),strips=read(dir+'title-strip.pixels');
  assert(title.subarray(0,25*160).equals(strips.subarray(0,25*160)));
  assert(title.subarray(95*160).equals(strips.subarray(25*160)));
  write(dir+'title.raw',title);
 }
 const val=cpu.out,fall=last&~val;
 last=val;
 if(fall&128){
  if(pk>=0){
   const k=word('replayStep');
   if(k<pk)break;
   stats.push([f,k,mix]);
   rasters.push(Buffer.from(cur));
   if(mix){mixed++;peak=Math.max(peak,mix);out+=mix;}
  }
  f++;line=-1;mix=0;
 }
 if(fall&64){
  col=0;line++;
  if(pk>=0)pcm.push(cpu.outx);
  if(line===120&&pk>=0){
   const waveId=v("ticks",7);
   seq.push([f,waveId,r[0x1fb],r[0x1fa]]);
   if(waveId && start<0)start=seq.length-1-ids.findIndex(a=>a);
   if(waveId){
    w++;
    for(let i=0;i<64;i++)if(r[0x700+4*i+r[0x1fb]]!==waves[waveId-1][i]){soundErr++;break;}
   }
  }
  if(pk===424&&stats.length>=850&&seq.length>=850)break;
 }
 if(line>=35&&line<515&&col>=36&&col<196){
  const j=((line-35)>>2)*160+col-36;
  if(!((line-35)&3))cur[j]=val&63;
  else if(((line-35)&3)<3&&(val&63)!==cur[j])mix++;
 }
 col++;
 if(t%100===0)check(t);
}
// Keep the last quiet tail when fitting one fixed OUTX capture offset.
for(let t=0;t<2*104200;t++){
 cpu.tick();
 if(last&~cpu.out&64)pcm.push(cpu.outx);
 last=cpu.out;
}
write(dir+'probe.json',JSON.stringify({pixelDiff,seq,start,stats}));
write(dir+'vga.raw',Buffer.concat(rasters));
write(dir+'outx.raw',Buffer.from(pcm));

const elapsed=pixelDiff.at(-1)[2];
console.log({frames:n,elapsed,fps:424*60/elapsed,maxlag,wrongFrames:err,
 mixedScans:mixed,peakMixedPixels:peak,mixedPixels:out,waveFrames:w,soundErr,start});
assert.equal(n,425);
assert.equal(err,0);
assert.equal(mixed,0);
assert(maxlag<4);
assert(rasters.length>=850);
assert(Math.abs(elapsed-848)<3);
assert.equal(start,0);
assert.equal(soundErr,0);
assert.equal(w,ids.filter(Boolean).length);
assert.deepEqual(seq.slice(0,850).map(row=>row[1]),ids);
