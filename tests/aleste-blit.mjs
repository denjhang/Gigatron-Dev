// Compare Flight BLIT and stock ROM blit#17 without video scheduling.
// A normal game replay separately exercises vIRQ and scanline deadlines.
import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import {Gigatron} from '../emulator/runjs/resources/gigatron.js';

function machine(file){
    const data=readFileSync(new URL('../build/'+file,import.meta.url));
    const cpu=new Gigatron({ramAddressWidth:17});
    for(let i=0;i<cpu.rom.length;i++)cpu.rom[i]=data.readUInt16BE(2*i);
    return cpu;
}
const stock=machine('emulator/resources/gigatron.rom');
const flight=machine('rom-lab/flight.rom');
const seed=new Uint8Array(65536);
let x=127;
for(let i=0;i<seed.length;i++)seed[i]=(x=Math.imul(x,1664525)+1013904223)>>>24;
// Verify the charged ticks of each slice, including the dispatch delay
// slot, before refilling the interpreter budget.
function work(cpu,entry,limit){
    let ticks=0,prev=-entry;
    while(true){
        const done=cpu.pc===0x300;
        if(done || cpu.pc===0x2301 || cpu.pc===0xef01 || (cpu.pc>=0xf300 && cpu.pc!==0xfa01 && (cpu.pc&255)===1)){
            const charge=(256-cpu.ac)*2;
            const actual=ticks-prev+(done?1:0);
            assert.equal(charge,actual,'timing at '+cpu.pc.toString(16)+' after '+ticks);
            if(done)return ticks;
            prev=ticks;
            cpu.ram[0x15]=100;
        }
        cpu.tick();
        assert.ok(++ticks<limit,'native routine did not return');
    }
}
function run(cpu,w,h,src,dst){
    const ram=cpu.ram;
    cpu.reset();
    ram.set(seed);
    ram[0x18]=w;ram[0x19]=h;
    ram[0x88]=dst;ram[0x89]=dst>>8;
    ram[0x8a]=src;ram[0x8b]=src>>8;
    cpu.pc=0x230a;cpu.nextpc=cpu.pc+1;
    const ticks=work(cpu,17,400000);
    assert.equal(ram[5],2);
    assert.deepEqual(ram.slice(0x88,0x8c),Uint8Array.of(dst,dst>>8,src,src>>8));
    assert.equal(ram[0x18]+256*ram[0x19],w+256*h);
    return ticks;
}
let cases=0;
const accelerated=[5,7,10,12,14,16];
for(const w of [...accelerated,1,3,6,8,13,15,17,28,32,64]){
    let a=0,b=0;
    for(const h of [1,5,7,14,16,27,64,112]){
        for(const [src,dst] of [[0x1040,0x1102],[0x1102,0x1040],[0x1408,0x1410],
            [0x1410,0x1408],[0x1400,0x1400],[0x1000,0x1010],[0x13b0,0x3ed0-w],
            [0x16e8-w,0x16f0-w],[0x60f0-w,0x2050],[0x2050,0x60f0-w]]){
            const n=run(stock,w,h,src,dst),m=run(flight,w,h,src,dst);
            assert.deepEqual(flight.ram.subarray(256,65536),stock.ram.subarray(256,65536),
                             'BLIT '+[w,h,src,dst].join(','));
            if((src>>8)!==(dst>>8) && h>=5){a+=n;b+=m;}
            ++cases;
        }
    }
    if(accelerated.includes(w)){
        console.log(w+'px',a,b,((1-b/a)*100).toFixed(1)+'%');
        assert.ok(b<a);
    }
}
console.log(cases+' copies matched with exact interpreter cycle counts');

// Exercise the native overlap scan against a rectangle model, including
// signed byte boundaries and the playfield's wrap at page 127.
function scan(x,y,w,h,slot){
    flight.reset();
    const r=flight.ram;
    r.set([w,h,x,y],0xa6);
    r[0x18]=slot*2;r[0x19]=0;
    flight.pc=0xee00;flight.nextpc=0xee01;
    work(flight,15,2000);
    let expected=0;
    for(let j=slot+1;j<=15;j++){
        const p=0xeb00+2*j,q=0xeae0+2*j;
        const dy=(r[p+1]-y+112)%112;
        if(r[p+1]!==0 && x<r[p]+r[q] && r[p]<x+w && (dy<h || dy+r[q+1]>112)){
            expected=j*2;
            break;
        }
    }
    assert.equal(r[0x18]+256*r[0x19],expected,'cover '+[x,y,w,h,slot].join(','));
}
function rand(n){
    x=(Math.imul(x,1664525)+1013904223)>>>0;
    return (x>>>10)%n;
}
for(let i=0;i<12000;i++){
    for(let j=1;j<=15;j++){
        const w=1+rand(28);
        flight.ram.set([rand(161-w),rand(4)?16+rand(112):0],0xeb00+j*2);
        flight.ram.set([w,1+rand(70)],0xeae0+j*2);
    }
    const w=1+rand(32);
    scan(rand(161-w),16+rand(112),w,1+rand(86),rand(16));
}
console.log('12000 overlap queries matched');

// Check each replacement decision, beam window, and restored rectangle.
let fast=0,slow=0;
function plan(slot,phase,x,y,w,h){
    flight.reset();
    const r=flight.ram;
    const oldX=r[0xeb00+slot],oldY=r[0xeb01+slot];
    const oldW=r[0xeae0+slot],oldH=r[0xeae1+slot];
    r.set([x,y,160,140,phase,0],0xa0);r[0xb0]=slot;r[0xb1]=0;
    r.set([w,h],0x8ca0);
    r[9]=rand(256);
    r.set([160,16],0x8a);
    flight.pc=0xfa00;flight.nextpc=0xfa01;
    work(flight,15,180000);
    const dx=Math.abs(x-oldX),dy=Math.abs(y-oldY);
    const left=Math.min(x,oldX),top=Math.min(y,oldY);
    let use=oldY!==0 && w===oldW && h===oldH && dx<16 && dy<16 && dx+w<=32;
    const swept=use;
    for(let j=slot+2;use && j<=30;j+=2){
        const p=0xeb00+j,q=0xeae0+j;
        const d=(r[p+1]-top+112)%112;
        if(r[p+1] && left<r[p]+r[q] && r[p]<left+w+dx && (d<h+dy || d+r[q+1]>112))use=false;
    }
    const result=r[0x18]+256*r[0x19];
    const guard=slot>=26?[26,40]:slot>=20?[37,65]:slot<4||slot>=12?[64,96]:
        oldH>16?[80,136]:oldY>111?[72,106]:[52,86];
    const beam=16+2*((oldY-16-phase+112)%112);
    const waiting=slot!==0 && ((r[9]-beam+guard[0])&255)<guard[1];
    const expected=(!slot && oldY)||use ? waiting?1:oldY+oldH>128?2:oldW+oldH*256:swept?65535:0;
    assert.equal(result,expected,'move '+[slot,x,y,w,h,oldX,oldY,phase,beam,r[9]].join(','));
    if(result===65535)assert.deepEqual([...r.subarray(0xa6,0xaa)],[w+dx,h+dy,left,top]);
    if(!result||result===65535){slow++;return;}
    fast++;
    assert.deepEqual([...r.subarray(0xa6,0xaa)],[oldW,oldH,oldX,oldY]);
    if(slot)assert.deepEqual([...r.subarray(0xb2,0xb6)],[beam,0,...guard]);
    if(result>2){
        assert.deepEqual([...r.subarray(0xeb00+slot,0xeb02+slot)],[x,y]);
        for(let row=0;row<oldH;row++){
            const start=(oldY+row)*256+oldX,src=(16+row)*256+160;
            assert.deepEqual(r.subarray(start,start+oldW),r.subarray(src,src+oldW));
        }
    }
}
for(let n=0;n<24000;n++){
    const slot=2*rand(16);
    for(let j=0;j<=30;j+=2){
        const w=1+rand(28),h=1+rand(70);
        flight.ram.set([rand(161-w),rand(4)?16+rand(112):0],0xeb00+j);
        flight.ram.set([w,h],0xeae0+j);
    }
    const r=flight.ram,w=r[0xeae0+slot],h=r[0xeae1+slot];
    const x=r[0xeb00+slot],y=r[0xeb01+slot];
    plan(slot,rand(112),n%7?Math.max(0,Math.min(160-w,x+rand(31)-15)):rand(161-w),
        Math.max(16,Math.min(127,y+rand(33)-16)),w,h+(n%11===0));
}
assert.ok(fast>3000 && slow>3000);
console.log({fast,slow});
