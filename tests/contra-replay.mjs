// Replay the same inputs through the stock ROM. No emulator-side drawing.
import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import {join} from 'node:path';
import {createHash} from 'node:crypto';
import {Gigatron} from '../emulator/runjs/resources/gigatron.js';
import {findSysExec, loadGt1} from '../emulator/runjs/resources/gt1.js';
import {ROM_128K7S8} from '../emulator/runjs/resources/profile.js';

const base = process.argv[2] ?? 'build';
const rom = readFileSync(join(base, 'emulator/resources/gigatron.rom'));
const sha = bytes => createHash('sha256').update(bytes).digest('hex');
assert.equal(sha(rom), ROM_128K7S8);
// Keep both scales away from their different clipping boundaries.
const inputs = [[0,12],[2,16],[1,48],[9,24],[2,29],[6,32],[66,24],[8,18],[4,21],
                [129,5],[1,33],[0,36],[130,6],[2,33],[0,45]];
const keys = inputs.flatMap(([k,n]) => Array(n).fill(k));

function test(name, scale) {
    const path = join(base, name+'.gt1');
    const gt = readFileSync(path);
    const map = JSON.parse(readFileSync(path+'.map.json'));
    assert.equal(map.sha256, sha(gt));
    const addr = id => map.fragments.find(f => f.name===id).start;
    const [ready,ticks,pose,face,cx,feet,fill,addresses,widths,heights,air,jumpLeft] =
        ['ready','ticks','pose','face','cx','feet','rect_fill','addresses','widths','heights','air','jump_left'].map(addr);
    const cpu = new Gigatron({ramAddressWidth:17});
    const r = cpu.ram;
    r.fill(0);
    for(let i=0;i<cpu.rom.length;i++) cpu.rom[i]=rom.readUInt16BE(i*2);
    const exec = findSysExec(cpu);
    let boots=0;
    for(let i=0;i<cpu.hz && boots<2;i++){
        cpu.tick();
        if(cpu.pc===0xaf || cpu.nextpc===exec) boots++;
    }
    assert.equal(boots,2);
    loadGt1(cpu,new DataView(gt.buffer,gt.byteOffset,gt.length));
    let t=0, start=0, begin=0, last=0, old=0;
    const costs=[],gaps=[],poses=new Set(),positions=[], log=[];
    let pixels=0,previousSize=0;
    const expected = new Uint8Array(160*120);
    while (costs.length < keys.length) {
        if (++t > 104200*1200) throw Error(JSON.stringify({name,pc:cpu.pc,tick:r[ticks],ready:r[ready],n:costs.length}));
        if(cpu.pc===0x307 && cpu.y*256+cpu.x===fill) start=t;
        cpu.tick();
        if(!r[ready] || r[ticks]===old) continue;
        old=r[ticks];
        if(!begin){
            begin=last=t;
            cpu.inReg=255^keys[0];
            previousSize=r[widths+15]*r[heights+15];
            continue;
        }
        assert(start>last && start<t);
        costs.push(t-start);
        gaps.push(t-last);
        last=t;
        cpu.inReg=255^(keys[costs.length]??0);
        const id=r[pose], left=r[air]?r[jumpLeft]:r[face];
        poses.add(id);
        positions.push(r[feet]);
        log.push([r[cx]-(scale===2?128:80),id,left]);
        const j=id+26*left, w=r[widths+j], h=r[heights+j];
        const src=r[addresses+2*j]+256*r[addresses+2*j+1];
        const x=(scale===2?16+(r[cx]>>1):r[cx])-(w>>1);
        const y=r[feet]-(r[air]?Math.floor(17/scale)+(h>>1):h);
        assert(w>0 && h>0 && x>=0 && x+w<=160 && y>=0 && y+h<=120);
        pixels+=previousSize+w*h;
        previousSize=w*h;
        expected.fill(0);
        for(let a=0;a<120;a++)expected.fill(16,a*160+(scale===2?16:0),a*160+(scale===2?144:160));
        for(let a=0;a<h;a++)expected.set(r.subarray(src+256*a,src+256*a+w),(a+y)*160+x);
        for(let a=0;a<120;a++)for(let b=0;b<160;b++) {
            const v=r[(a+8)*256+b];
            if(v!==expected[160*a+b])throw Error(JSON.stringify({name,frame:costs.length,a,b,id,left,x,y,w,h,src,v,ref:expected[160*a+b]}));
        }
    }
    const avg = a=>a.reduce((a,b)=>a+b,0)/a.length;
    assert.equal(poses.size,20);
    assert.equal(Math.min(...positions),scale===2?79:50);
    assert.equal(positions.at(-1),108);
    assert.equal(Math.max(...log.map(a=>a[0])),56);
    assert.equal(Math.min(...log.map(a=>a[0])),-30);
    assert(Math.max(...gaps)<1.25*104200);
    assert.equal(r[0x0b],10);
    assert.equal(r[0x0a],246);
    console.log(name,{n:costs.length,poses:[...poses],minY:Math.min(...positions),pixels:pixels/costs.length,
      avgMs:avg(costs)/6250,maxMs:Math.max(...costs)/6250,hz:cpu.hz/avg(gaps),maxGap:Math.max(...gaps)/6250});
    return log;
}

for(const p of ['p1','p2']){
    const small=test('contra-'+p,2);
    const native=test('contra-native-'+p,1);
    assert.deepEqual(small,native);
}
