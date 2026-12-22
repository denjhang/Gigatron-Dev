// node tests/aleste-scroll-cost.mjs [ROM] [--centre-only] [--vertical]
// Both runs load the identical GT1. Only in the control run, once play has
// begun, replace the emulator's side-strip copier entry with its own RET.
// The ROM, campaign, actor bounds, sound and controller sequence stay intact.
import {createHash} from 'node:crypto';
import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import {Gigatron} from '../emulator/runjs/resources/gigatron.js';
import {VSYNC} from '../emulator/runjs/resources/vga.js';
import {findSysExec,loadGt1} from '../emulator/runjs/resources/gt1.js';
const root = new URL('../build/',import.meta.url);
const rom = readFileSync(process.argv.slice(2).find(s=>!s.startsWith('--')) || new URL('emulator/resources/gigatron.rom',root));
const gt = readFileSync(new URL('aleste-1.gt1',root));
const map = JSON.parse(readFileSync(new URL('aleste-1.gt1.map.json',root)));
assert.equal(createHash('sha256').update(gt).digest('hex'),map.sha256);
const symbols = Object.fromEntries(map.fragments.map(f=>[f.name,f.start]));
const cpu = new Gigatron({ramAddressWidth:17});
const {ram} = cpu;
const get = name=>ram[symbols[name]];
ram.fill(0xa5);
for(let i=0;i<cpu.rom.length;i++)cpu.rom[i]=rom.readUInt16BE(i*2);
const exec = findSysExec(cpu);
let boots=0;
for(let i=0;i<cpu.hz && boots<2;i++){
    cpu.tick();
    if(cpu.pc===0xaf || cpu.nextpc===exec)++boots;
}
assert.equal(boots,2);
loadGt1(cpu,new DataView(gt.buffer,gt.byteOffset,gt.length));

const centre=process.argv.includes('--centre-only');
const vertical=process.argv.includes('--vertical');
const [fn,...others]=map.fragments.filter(f=>f.name==='wings');
assert.ok(fn && !others.length && fn.end<4096);
assert.equal(ram[fn.end-1],255,'vCPU RET');
const keys=[0,0,1,1,2,2,0,0,0,0];
const ticks=104200;
let frames=0,moves=0,rows=0,cost=0,last=0,old=0,prev=0,peak=0;
for(let n=-200;n<960;++n){
    if(n===0){
        assert.equal(get('title'),0);
        if(centre)ram[fn.start]=ram[fn.end-1];
        old=get('top');last=get('draws');
    }
    const k=n<0?(n===-105?16:0):
        vertical?(n%480<95?8:n%480<165?1:n%480<270?4:n%480<380?2:n%480<470?8:4):
        n>=60&&n<110?1:n>=165&&n<275?2:n>=295&&n<350?1:n>=360?keys[Math.floor(n/18)%10]:0;
    cpu.inReg=255^k;
    let clocks=0;
    for(;;){
        const before=cpu.out;
        cpu.tick();
        if(n>=0 && !(clocks&15)){
            const pc=ram[22]+256*ram[23];
            if(pc>=fn.start && pc<fn.end)cost+=16;
        }
        ++clocks;
        if(before & ~cpu.out & VSYNC)break;
        assert.ok(clocks<=ticks);
    }
    if(n!==-200)assert.equal(clocks,ticks);
    if(n<0)continue;
    assert.ok(get('lives'));
    const frame=get('draws'),top=get('top');
    if(frame!==last){last=frame;++frames;}
    if(top!==old){
        ++moves;rows+=(old-top+119)%119;old=top;
        peak=Math.max(peak,n-prev);prev=n;
    }
    const count=n+1;
    if(count%480===0)console.log(JSON.stringify({width:centre?112:160,vertical,count,frames,
        fps:60*frames/count,moves,rows,peak,sidePct:+(100*cost/(ticks*count)).toFixed(3),hits:get('hits')}));
}
