import {cpu,r,frame,png,map,spi,sha} from './test_machine.mjs'
import {writeFileSync,mkdirSync,readFileSync as read} from 'node:fs'
import assert from 'node:assert/strict'
assert.equal(spi,undefined)
assert.equal(map.storage,'ram')
const at=Object.fromEntries(map.fragments.map(f=>[f.name,f.start]))
assert.ok(!map.sd_sha256 && !map.fragments.some(f=>/^(sd_|pcm_sd|init_sd|stream_)/.test(f.name)))
const root=process.argv.includes('--trial')?'karateka/ram-trial/':'karateka/ram-test/'
mkdirSync(root,{recursive:true})
writeFileSync(root+'build.txt',map.sha256)
const lesson=read('karateka/resident-pad.bin')
const saved=new Set()
const guardData=()=>[0,1,2,3].map(i=>{const p=at['guards'+i];assert.ok(p);return r.slice(p,p+29)})
// The linker map describes the unpacked program. Until its entry point
// the same addresses contain compressed data, including the guard table.
let aiBefore
let prev='',trace=[],actions=0,last=0,started=false,end=false
const max=Number(process.argv[2]||92000)
const commits=[]
const digest=f=>sha(Buffer.from(f))
for(let j=0;j<max;j++){
 if(!aiBefore){
   for(let k=0;k<104200;k++){
     cpu.tick()
     if(!aiBefore && r[23]===2 && r[22]===254)aiBefore=guardData()
   }
   assert.ok(j<1200,'GT1 bootstrap did not reach $0200')
   assert.ok(!frame().some(Boolean),'visible pixels at boot')
   continue
 }
 for(let block=0;block<100;block++){
   for(let k=0;k<1042;k++)cpu.tick()
   if(started&&r[at.shown]!==last){
     last=r[at.shown];actions++
     const pixels=frame()
     const rec={actions,j,sc:r[at.screen],stage:r[at.stage],enc:r[at.encounter],room:r[at.room],state:r[at.state],
       runStep:r[at.runStep]+256*r[at.runStep+1],p:r[at.zp+98],g:r[at.zp+114],cam:7*r[at.zp+82]+r[at.zp+80],pan:r[at.pan],pad:r[at.padMove],
       hurt:r[at.zp+64],hit:r[at.zp+65],strike:r[at.zp+107],incoming:r[at.zp+123],hp:r[at.zp+182],enemy:r[at.zp+183],bird:r[at.zp+151],doors:r[at.zp+197],actors:[...r.slice(at.zp+96,at.zp+99),...r.slice(at.zp+112,at.zp+115)],hash:digest(pixels)}
     if(actions>1){
       for(let y=0;y<9;y++)assert(!pixels.subarray(y*160+96,(y+1)*160).some(Boolean),
         'art beside DEMO PLAY at '+actions)
     }
     if(rec.room===1 && rec.state===0){
       for(let y=58;y<89;y++)assert(!pixels.subarray(y*160,y*160+24).some(Boolean),
         'stale pixels at left edge at '+actions)
     }
     commits.push(rec)
     if(actions%100===0)writeFileSync(root+'actions.json',JSON.stringify(commits))
     if((actions>=140&&actions<=195)||(actions>=1938&&actions<=1956)||(actions>=3166&&actions<=3186)||actions>lesson.length-55){
        const name=rec.sc+'-0-'+actions
        png(pixels,root+name+'.png');saved.add(name)
     }
   }
 }
 const sc=r[at.screen],op=r[at.opening]+256*r[at.opening+1],shown=r[at.shown],play=r[at.playing]?r[at.tune]:-1
 if(r[at.ready]&&sc===15&&op===6)started=true

 const key=[sc,op,actions,play,r[at.ready]].join('_')
 if(key!==prev||!(j%500)){
   const f=frame()
   const row={j,sc,op,actions,play,ready:r[at.ready],demo:r[at.demo],pc:(r[22]+256*r[23]).toString(16),lit:f.filter(x=>x!==0).length,unk:r[at.unknown],stage:r[at.stage],enc:r[at.encounter],state:r[at.state],late:r[at.late],room:r[at.room],pan:r[at.pan],post:r[at.postX],runStep:r[at.runStep]+256*r[at.runStep+1],p:r[at.zp+98],g:r[at.zp+114],cam:7*r[at.zp+82]+r[at.zp+80]}
   if(row.ready && (sc===1||sc===2||sc>=16&&sc<=22)){
     row.ridge=Buffer.from(f.subarray(160*31,160*50)).toString('base64')
     row.posts=Array.from(f.subarray(160*50,160*50+110).keys()).filter(i=>f[160*50+i]===0&&f[160*50+i-1]===63)
   }
   trace.push(row)
   if(!j||j%500===0||sc!==trace.at(-2)?.sc||play>=0&&play<16)console.log(j,key,row.pc,row.lit,row.unk,row.enc,row.late)
   const name=sc+'-'+op+'-'+actions
   if(r[at.ready]&&(!saved.has(name))&&(sc>4||actions%10===0||actions<40||actions>lesson.length-180)&&!(sc===15&&op>10&&op<228)){
     png(f,root+name+'.png');saved.add(name)
   }

   prev=key
   if(sc===6&&r[at.ready])end=true
   if(end&&sc===15&&op===6&&r[at.ready])break
 }
}
writeFileSync(root+'actions.json',JSON.stringify(commits))
writeFileSync(root+'trace.json',JSON.stringify(trace))
console.log('ram',actions,started,end)
if(max>=80000){
 assert.deepEqual(guardData(),aiBefore)
 assert.ok(commits.every((a,i)=>a.pad===lesson[i] && (a.hurt===0||a.hurt===4)))
 assert.ok(started&&end&&actions===lesson.length&&!trace.some(t=>t.unk))
 assert.ok(trace.some(t=>t.sc===6&&t.play===15))
 assert.ok(trace.at(-1).sc===15&&trace.at(-1).op===6)
}
