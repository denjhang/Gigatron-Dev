import {machine} from '../../build/karateka/web/machine.mjs';
import {Campaign,TitleClock,HZ} from './campaign.mjs';
import {readFileSync as read,writeFileSync as write} from 'node:fs';
import assert from 'node:assert/strict';
globalThis.window=globalThis;
const clock=new TitleClock(0);
assert.equal(clock.remaining(4999),1);
assert.equal(clock.remaining(5000),0);
clock.input('Right',true,5);
assert.equal(clock.remaining(6000),5000);
clock.input('Right',false,7000);
assert.equal(clock.remaining(11999),1);
assert.equal(clock.remaining(12000),0);
const disk=Uint8Array.from(read(new URL('../../build/karateka/web/karateka.dsk',import.meta.url))).buffer;
// A manual start must not inject the demonstration's first movement.
const manual=new Campaign(machine({disk}));
while(!manual.prepare()){}
manual.advance(8*HZ,false);
assert.equal(manual.vm.bytes[0xc4],1);
const origin=manual.vm.bytes[0x62];
assert.equal(origin,11);
manual.tap(21);
manual.advance(HZ,false);
assert.notEqual(manual.vm.bytes[0x62],origin);
let frames=0,edges=0;
const vm=machine({disk,onPage(){frames++;},onEdge(){edges++;}});
const run=new Campaign(vm);
while(!run.prepare()){}
const m=vm.bytes;
assert.equal(m[0xd0],1);
assert.equal(m[0x62],11);
const out=new URL('../../build/karateka/',import.meta.url);
const stages=[],screens=[];
let gate=false,bird=false,reunion=false,firstHit=false;
let downs=0,dead=0,hp=m[0xb7],life=m[0xb6];
const short=process.argv.includes('--quick');
const cadence=process.argv.includes('--jitter')?[7161,32736,11253,22506,28644]:[17050];
const capture=name=>{
    if(screens.includes(name))return;
    screens.push(name);
    write(new URL('play-'+name+'.hgr',out),m.slice(vm.page*8192,(vm.page+1)*8192));
};
for(let i=0;run.at<(short?60:1210)*HZ&&!run.finished;i++){
    run.advance(cadence[i%cadence.length],true);
    if(hp&&!m[0xb7])downs++;
    if(life&&!m[0xb6])dead++;
    life=m[0xb6];hp=m[0xb7];
    const stage=m[0xd0];
    if(stage===m[0xd2] && stage!==stages.at(-1)?.stage){
        const entry={stage,seconds:run.at/HZ,downs,dead};
        stages.push(entry);
        console.log(entry);
    }
    if(stage===1 && hp===12){firstHit=true;capture('cliff');}
    if(stage===2 && m[0xaa]===10 && m[0xa7]===160){gate=true;capture('gate');}
    if(stage===3 && m[0xb1]===5 && hp===3){bird=true;capture('hawk');}
    if(stage===4 && hp===11)capture('boss');
    if(stage===4 && m[0x9a]===2 && m[0x3b]===18){reunion=true;capture('reunion');}
    if(run.endingAt!==null)capture('ending');
}
const report={frames,edges,stages,downs,dead,gate,bird,reunion,endingAt:run.endingAt/HZ,
    seconds:run.at/HZ,finished:run.finished,screens};
console.log(report);
assert(firstHit && downs && edges && frames>100);
if(!short){
    assert.deepEqual(stages.map(s=>s.stage),[1,2,3,4]);
    assert(gate && bird && reunion && run.finished);
    assert.equal(dead,0);
    assert.equal(downs,18);
    assert.equal(m[0xf7]+256*m[0xf8],0x110a);
    write(new URL('web-playthrough'+(cadence.length===1?'':'-jitter')+'.json',out),JSON.stringify(report,null,2));
}
