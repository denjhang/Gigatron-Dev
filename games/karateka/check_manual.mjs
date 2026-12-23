import assert from 'node:assert/strict';
import {readFileSync as read, writeFileSync as write} from 'node:fs';
import {cpu,r,addr,png,frame} from './test_machine.mjs';
const [shown,screen,stage,ready,zp,late,demo,unknown,encounter]=['shown','screen','stage','ready','zp','late','demo','unknown','encounter'].map(addr);
function scan(mask=0){
    cpu.inReg=(~mask)&255;
    for(let i=0;i<104200;i++)cpu.tick();
}
function until(fn,limit=1200,mask=0){
    for(let j=0;j<limit;j++){if(fn())return j;scan(mask);}
    throw new Error('timeout at '+[r[screen],r[stage],r[shown],r[demo],r[17],r[zp+96],r[zp+98],r[23].toString(16),r[22].toString(16),cpu.bank,Array.from(r.slice(zp+96,zp+128))]);
}
function press(mask){
    scan(mask);scan(mask);scan();
}
function steps(mask,num){
    const a=r[shown];
    until(()=>((r[shown]-a)&255)>=num,500,mask);
    console.log('steps',mask,num,r[stage],r[demo],r[shown],r[17],r[15],r[zp+96],r[zp+98],r[zp+112],r[zp+114],r[zp+111],r[zp+182],r[zp+183]);
}
until(()=>r[ready]===1);
for(let j=0;j<45;j++)scan();
press(128);
until(()=>r[shown]>0);
console.log('start',r[stage],r[demo],r[screen]);
steps(0,3);
steps(192,5);
steps(0,6);
steps(1,12);
steps(128,20);
steps(72,10);
png(frame(),'karateka/manual.png');
assert.equal(r[demo],0);
assert.equal(r[zp+111],0);
assert(r[zp+183]<14);
until(()=>r[stage]!==1||r[17]===239,40,16);
scan(16);scan(16);scan();
until(()=>r[ready]&&r[screen]===0);
assert(frame().equals(read('karateka/native-title.bin')));
console.log('manual start, A+B, right, A/B combat, return OK');
const seen=r[shown];
until(()=>r[demo]===1&&r[shown]!==seen);
press(64);
until(()=>r[ready]&&r[screen]===0);
assert(frame().equals(read('karateka/native-title.bin')));
console.log('idle demo and interrupt OK');
const origin=r[shown];
for(let i=0;i<45;i++)scan();
press(128);
until(()=>r[shown]!==origin);
assert.equal(r[demo],0);
steps(1,6);
until(()=>r[zp+0x5d]===0);
assert.equal(r[zp+0xb6],0);
until(()=>r[addr('playing')]&&r[addr('tune')]===37);
until(()=>r[ready]&&r[screen]===0);
assert(frame().equals(read('karateka/native-title.bin')));
console.log('manual defeat, loss music and title return OK');
