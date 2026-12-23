// Sample the vCPU address every 16 native cycles. Video, SPI and waits are
// charged to the interrupted routine. Use scan.mjs for actual output times.
import {cpu,r,addr,map} from './test_machine.mjs';
import {readFileSync as read, writeFileSync as write} from 'node:fs';
import assert from 'node:assert/strict';

const held=read('karateka/native-inputs.bin');
const [ready,shown,entry,screen,playing,tune]=
    ['ready','shown','tick','screen','playing','tune'].map(addr);
const count=Number(process.argv[2]||120);
assert(Number.isInteger(count)&&count>1&&count<held.length);
const fns=Array(65536).fill('?');
for(const f of map.fragments)if(f.kind==='CODE')fns.fill(f.name,f.start,f.end);
const record=[];
let inputs=0,prev=-1,last=0,fn='?',totals={},audio=[],mark=0,lastplay=0;
function charge(t){
    totals[fn]=(totals[fn]||0)+t-mark;
    mark=t;
}
for(let t=0;t<104200*39000;t++){
    if(t<=104200*246&&(t)%104200===0){
        const v=(t)/104200;
        if(v===100||v===240)cpu.inReg=127;
        if(v===106||v===246)cpu.inReg=255;
    }
    cpu.tick();
    const pc=(r[23]<<8)+r[22];
    if(r[ready]===1&&r[screen]>=1&&r[screen]<=4&&inputs===record.length&&pc===entry)
        cpu.inReg=255-(held[++inputs]||0);
    if(!record.length&&(!r[ready]||r[screen]!==1))continue;
    if((t&15)===0&&fns[pc]!==fn){
        charge(t);
        fn=fns[pc];
    }
    if(r[playing]&&!lastplay)audio.push(r[tune]);
    lastplay=r[playing];
    if(r[ready]===1&&r[shown]!==prev){
        if(prev!==-1){
            charge(t);
            record.push({i:record.length+1,t,d:t-last,totals,audio});
            if(record.length===count)break;
        }
        prev=r[shown];
        last=mark=t;
        totals={};
        audio=[];
    }
}
assert.equal(record.length,count);
write('karateka/profile-'+map.sha256.slice(0,8)+'.json',JSON.stringify(record));
function report(title,rows){
    if(!rows.length)return;
    const sum={};
    for(const v of rows)for(const [k,t] of Object.entries(v.totals))sum[k]=(sum[k]||0)+t;
    const ms=t=>(t/6250/rows.length).toFixed(2);
    console.log(title,rows.length,ms(rows.reduce((s,v)=>s+v.d,0))+' ms',
        Object.entries(sum).sort((x,y)=>y[1]-x[1]).slice(0,16)
            .map(([k,t])=>k+' '+ms(t)).join(', '));
}
// The first 23 actions include the camera pan and arena setup.
const rows=record.slice(count>23?23:1);
report('All',rows);
report('No cue',rows.filter(v=>!v.audio.length));
report('With cue',rows.filter(v=>v.audio.length));
