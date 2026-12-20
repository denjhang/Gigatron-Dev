// Measure time between completed rally updates, excluding dead balls and menus.
// Drive only the controller. Sample each scanline (521 x 200 clocks per refresh).
import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import {cpu,r,v,vars,dir,screen} from './volleyball-boot.mjs';

const sets=process.argv.includes('--sets');
const limit=sets?23000:process.argv.includes('--long')?20500:4200;
const cycles=104200, gaps=[], rounds=[];
let stamp=0,previous=0,points=0,serves=0,peak=0,resets=0,sc=0;
let priorAge=0,hits=0,lastSet=0,first=0,restarted=0;
const field=readFileSync(dir+'court.pixels'), shapes=JSON.parse(readFileSync(dir+'shapes.json'));
function checkLayers(){
 const expected=Buffer.from(field);
 function draw(name,offset,id){
  const a=vars[name]+offset;
  if(!r[a+1])return;
  const base=r[a]+(r[a+1]-8)*160;
  const rows=shapes[id];
  for(let y=0;y<rows.length;y++)for(let x=0;x<rows[y].length;x++)
   if(rows[y][x]!==24)expected[base+y*160+x]=rows[y][x];
 }
 for(let i=0;i<8;i++)draw('old',i*2,v('pose',i));
 [19,18,17,16].forEach((id,i)=>draw('small',i*2,id));
 assert(screen().subarray(25*160,95*160).equals(expected.subarray(25*160,95*160)),
        'sprite composition at update '+gaps.length);
}
function summary(a){
 const b=a.slice().sort((a,b)=>a-b);
 const q=p=>+b[Math.floor((b.length-1)*p)].toFixed(3);
 return {steps:a.length,fps:+(60*a.length/a.reduce((sum,t)=>sum+t,0)).toFixed(3),
  p95:q(.95),p99:q(.99),max:q(1),over50ms:a.filter(t=>t>3).length};
}
function input(scene,f){
 if(scene===1&&f>=42||scene===6)return 16;
 if(scene===3&&!v('server')&&v('clock30')>=5)return 128|1|4;
 if(scene!==4||v('side')||(sets&&hits>=3))return 0;
 const i=v('receiver'),x=v('tx')-v('px',i),y=v('ty')-v('py',i);
 // Alternate normal play, persistent reversals through the landing
 // marker, and running upcourt. In set mode let the CPU finish rallies.
 if(points%3===1)return (x>0?1:2)|(y>0?4:8)|64;
 if(points%3===2)return 1|8|64;
 return (x>1?1:x<-1?2:0)|(y>0?4:y<0?8:0)|(v('touches')?64:128);
}
for(let f=0;f<limit;f++){
 const scene=v('scene');
 if(scene===4&&v('age')<priorAge)hits++;
 priorAge=v('age');
 if(scene===5&&sc!==5)points++;
 if(scene===3&&sc!==3){
  hits=0;serves++;
  const set=v('sets')+v('sets',1);
  if(sc===6||set!==lastSet){
   rounds.push(summary(gaps.slice(first)));
   first=gaps.length;lastSet=set;
   if(sc===6)restarted=f;
  }
 }
 cpu.inReg=255^input(scene,f);
 sc=scene;
 for(let j=0;j<cycles;j+=200){
  for(let i=0;i<200;i++)cpu.tick();
  if(r[vars.stamp]===stamp)continue;
  stamp=r[vars.stamp];
  if(r[vars.scene]!==4){previous=0;continue;}
  const t=f*cycles+j;
  if(previous){
   const gap=(t-previous)/cycles,lag=v('lag');
   gaps.push(gap);
   peak=Math.max(peak,lag);
   if(lag>12)resets++;
   if(!(gaps.length%8)||gap>3)checkLayers();
  }
  previous=t;
 }
 if(restarted&&f>restarted+800)break;
}
if(sets)console.log('Sets and restart',rounds,summary(gaps.slice(first)));
const result=summary(gaps);
console.log(result,{serves,points,restarted,peak,resets});
assert(gaps.length>limit*.06);
if(sets){
 assert(restarted&&rounds.length>=3);
 assert(rounds.every(x=>x.fps>29.75&&x.p99<3.4));
}
assert(result.fps>29.8 && result.p95<2.85 && result.p99<3.55);
assert.equal(resets,0);
