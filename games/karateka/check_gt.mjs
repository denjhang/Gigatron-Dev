// Measure completed, distinct frames on the unmodified local ROM.
import assert from 'node:assert/strict';
import {createHash} from 'node:crypto';
import {readFileSync as read, writeFileSync as write} from 'node:fs';
import {fileURLToPath} from 'node:url';
import {crc32,deflateSync} from 'node:zlib';
import {Gigatron} from '../../emulator/runjs/resources/gigatron.js';
import {findSysExec,loadGt1} from '../../emulator/runjs/resources/gt1.js';
import {ROM_128K7S8} from '../../emulator/runjs/resources/profile.js';
process.chdir(fileURLToPath(new URL('../../build/',import.meta.url)));
const meta=JSON.parse(read('karateka/gt-audio.json'));
const rom=read('emulator/resources/gigatron.rom');
const volumes=meta.volumes.filter(v=>!process.argv[2]||process.argv.includes(v.name));
assert.ok(volumes.length);
const reports=[];
for(const volume of volumes) {
const game=volume.name+'.gt1';
const gt=read(game);
const map=JSON.parse(read(game+'.map.json'));
const sha=a=>createHash('sha256').update(a).digest('hex');
assert.equal(sha(rom),ROM_128K7S8);
assert.equal(sha(gt),map.sha256);
const cpu=new Gigatron({ramAddressWidth:17}), r=cpu.ram;
r.fill(0);
for(let i=0;i<cpu.rom.length;i++)cpu.rom[i]=rom.readUInt16BE(i*2);
const exec=findSysExec(cpu);
let boots=0;
for(let i=0;i<cpu.hz && boots<2;i++){
    cpu.tick();
    if(cpu.pc===0xaf || cpu.nextpc===exec) boots++;
}
assert.equal(boots,2);
loadGt1(cpu,new DataView(gt.buffer,gt.byteOffset,gt.length));
const addr=n=>map.fragments.find(f=>f.name===n).start;
const [shown,track,missed,front]=['shown','track','missed','front'].map(addr);
const list=meta.tracks.slice(volume.first,volume.end);
const test=list.map(t=>{
    const expected=read('karateka/'+t.name+'/gt.pcm');
    const out=[];
    for(let j=0;j<expected.length;j++){
        if(j%521===195)continue;
        const n=out.length%521===256?5:4;
        for(let k=0;k<n;k++)out.push(expected[j]+192);
    }
    assert.equal(out.length,t.lines);
    return {expected,levels:Buffer.from(out),dac:Buffer.alloc(t.lines)};
});
const ready=addr('ready');
const debug=process.argv.includes('--trace');
function capture(){
    const frame=Buffer.alloc(19200);
    for(let y=0;y<120;y++){
        const page=r[256+2*y];
        assert.equal(page,(y>=62 && y<=95 && r[front])?144+y-62:8+y);
        frame.set(r.subarray(page*256,page*256+160),160*y);
    }
    return frame;
}
function png(frame,path){
    const int=v=>{const b=Buffer.alloc(4);b.writeUInt32BE(v);return b;};
    const chunk=(n,b)=>{const p=Buffer.concat([Buffer.from(n),b]);return Buffer.concat([int(b.length),p,int(crc32(p))]);};
    const data=[];
    for(let y=0;y<480;y++) {
        data.push(0);
        for(let x=0;x<640;x++){
            const c=frame[160*(y>>2)+(x>>2)];
            data.push((c&3)*85,((c>>2)&3)*85,((c>>4)&3)*85);
        }
    }
    write(path,Buffer.concat([Buffer.from('89504e470d0a1a0a','hex'),
        chunk('IHDR',Buffer.concat([int(640),int(480),Buffer.from([8,2,0,0,0])])),
        chunk('IDAT',deflateSync(Buffer.from(data))),chunk('IEND',Buffer.alloc(0))]));
}
let lastFlip=0,prev=0,prevVga=0,prior,distinct=0,first=0;
let count=0,gaps={},worst=0,bad=0,outputErrors=0;
const quick=process.argv.includes('--quick');
let lastOut=0,row=0,col=0,rasterErrors=0,scanned=0;
let lastPhase=-1,n=0,dacPos=0,current=-1,active=false,recording=false;
const scans=list.reduce((total,t)=>total+Math.ceil(t.lines/521)+23,10);
const target=quick?120:1250*Math.ceil(scans/1250);
const offset=60000; // after the first audio sync, before the first publication
const limit=(target+1500)*104200;
let total=0;
for(let i=1;i<limit;i++){
    cpu.tick();
    const rising=~lastOut & cpu.out;
    // Compare the first physical scanline of each combat row against
    // the image published by the program. Mode 3 also has dark lines.
    const falling=lastOut & ~cpu.out;
    if(falling&128)row=-1;
    if(falling&64){row++;col=0;}
    lastOut=cpu.out;
    const line=row-35;
    if(count && line>=248 && line<384 && !(line&3) && col>=36 && col<196) {
        if((cpu.out&63)!==prior[(line>>2)*160+col-36])rasterErrors++;
        if(line===248 && col===36)scanned++;
    }
    col++;
    if(first && i-first-offset===target*104200){
        total=i-first-offset;break;
    }
    if(r[ready]!==1 || r[0x1fd]!==4) {active=false;continue;}
    if(!active) {
        active=true;lastPhase=-1;n=0;dacPos=0;recording=false;
        current=r[track]-volume.first;
        if(debug)console.log('sync',r[track],r[2],r[9],r[14],scanned);
        if(!first)first=i;
    }
    const k=r[0x1ff]>>2;
    if(lastPhase!==k){
        lastPhase=k;
        const j=n-64;
        const {expected}=test[current];
        if(j>=0 && j<expected.length && r[0x700+4*k]!==expected[j]){
            if(++bad<=4)console.log('slot',r[track],j,r[0x700+4*k],expected[j]);
        }
        n++;
    }
    if(n===65 && (cpu.pc===0x2d8 || cpu.pc===0x19b))recording=true;
    if(recording && (rising&64)){
        const {levels,dac}=test[current];
        if(dacPos<levels.length){
            if(cpu.outx!==levels[dacPos] && ++outputErrors<=4)
                console.log('output',r[track],dacPos,dacPos%521,cpu.outx,levels[dacPos]);
            dac[dacPos++]=cpu.outx;
            if(dacPos===levels.length) test[current].complete=true;
        }
    }
    if(lastFlip!==r[shown]){
        const frame=capture(), gap=(r[14]-prevVga)&255;
        if(count) {
            gaps[gap]=(gaps[gap]||0)+1;
            if(!prior.subarray(62*160,96*160).equals(frame.subarray(62*160,96*160)))distinct++;
            worst=Math.max(worst,i-prev);
        }
        lastFlip=r[shown];prevVga=r[14];prev=i;prior=frame;count++;
        if(count===18 || count===58)png(frame,'karateka/gt-'+count+'.png');
    }

}
const stats={game,rom:ROM_128K7S8,gt:map.sha256,scanned,rasterErrors,missed:r[missed],count,distinct,
    fps:count*cpu.hz/total,gaps,worstMs:worst/6250,tracks:test.filter(t=>t.complete).length,
    slots:list.reduce((n,t)=>n+t.samples,0),lines:list.reduce((n,t)=>n+t.lines,0),bad,outputErrors};
console.log(stats);
assert.ok(first && total);
assert.equal(bad,0);
assert.equal(outputErrors,0);
assert.equal(rasterErrors,0);
assert.equal(r[missed],0);
assert.equal(distinct,count-1);
assert.ok(Object.keys(gaps).every(x=>[2,3].includes(+x)));
if(!quick) {
    assert.equal(stats.fps,25);
    assert.equal(stats.tracks,list.length);
    test.forEach(({dac},i)=>write('karateka/'+list[i].name+'/outx.bin',dac));
}
reports.push(stats);
}
if(!process.argv[2])write('karateka/gt-performance.json',JSON.stringify(reports,null,2));
