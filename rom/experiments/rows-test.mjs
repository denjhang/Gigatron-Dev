// Run real vCPU7 programs at a fixed phase. No host timing shortcuts.
import assert from 'node:assert/strict';
import {Gigatron} from '../../emulator/runjs/resources/gigatron.js';
import {findSysExec,loadGt1} from '../../emulator/runjs/resources/gt1.js';
import {loadExperiment} from './blit-test.mjs';

const cpu=new Gigatron({ramAddressWidth:17});
const rom=['compact','place','pairs','unpack','runs','sustain','tiles','tones','rows3'].find(k=>process.argv.includes('--'+k))??'scroll';
const variant=['compact','place','pairs','unpack'].includes(rom)?'runs':rom;
const r=cpu.ram,image=loadExperiment(rom);
r.fill(0);
for(let i=0;i<cpu.rom.length;i++)cpu.rom[i]=image.readUInt16BE(2*i);
const exec=findSysExec(cpu);
let boots=0;
for(let i=0;i<cpu.hz&&boots<2;i++){
    cpu.tick();
    if(cpu.pc===0xaf||cpu.nextpc===exec)boots++;
}
assert.equal(boots,2);
loadGt1(cpu,new DataView(Uint8Array.of(6,0,2,0x90,254,0,6,0).buffer));
let limit=104200;
while(--limit&&cpu.pc!==0x307)cpu.tick();
assert(limit);
let saved={...cpu},ram=r.slice();
const word=p=>r[p]+256*r[p+1];
const put=(p,n)=>{r[p]=n;r[p+1]=n>>8;};
function reset(){
    Object.assign(cpu,saved);
    r.set(ram);
    // An irregular horizontal offset pattern must survive a Y remap.
    for(let i=0;i<120;i++)r[257+i*2]=(i*37+11)&255;
}
function run(code){
    assert(code.length<250);
    cpu.x=0;cpu.y=6;put(22,0x600);
    r.set(code,0x600);
    let t=0,last=-1;
    while(!(cpu.pc===0x307&&word(22)===0x600+code.length)){
        const prev=cpu.out;
        cpu.tick();
        if((prev&~cpu.out)&64){
            if(last>=0)assert.equal(t-last,200,'bad HSYNC at '+cpu.pc.toString(16));
            last=t;
        }
        if(++t>300000)throw Error('timeout at '+[word(22),cpu.pc]);
    }
    return t;
}
const mov=(d,x)=>[0xb1,d,x>>8,x&255];
const call=(addr,clocks)=>[...mov(0x22,addr),0xb4,(15-clocks/2)&255];
// Use the game's video schedule before taking the test snapshot.
run([0x59,2,...call(0x0b00,80)]);
saved={...cpu};ram=r.slice();
if(rom==='place'||rom==='compact'){
    const original=loadExperiment(rom==='place'?'pairs':'place');
    assert.deepEqual(image.subarray(0x09f5*2,0x09f7*2),Buffer.from([0,0xa6,0,1]));
    const keep=rom==='place'?[[0,0x09f5],[0x09f7,0xed00],[0xee00,0x10000]]:
        [[0,0xea76],[0xeaff,0xee00],[0xf000,0x10000]];
    for(const [start,end] of keep){
        assert.deepEqual(image.subarray(2*start,2*end),original.subarray(2*start,2*end));
    }
    const {checkPlace}=await import('./place-test.mjs');
    checkPlace({r,word,put,reset,run,call});
    reset();
}
if(variant==='runs'){
    const {checkRuns}=await import('./runs-test.mjs');
    checkRuns({r,word,put,reset,run,call});
    reset();
}
if(['runs','sustain'].includes(variant)){
    const {checkSustain}=await import('./sustain-test.mjs');
    checkSustain({r,word,put,reset,run,call});
    reset();
}
if(['tiles','sustain','runs'].includes(variant)){
    const {checkTiles}=await import('./tiles-test.mjs');
    checkTiles({r,word,put,reset,run,call});
    reset();
}
if(['tones','tiles','sustain','runs'].includes(variant)){
    const {checkVoices}=await import('./tones-test.mjs');
    checkVoices({r,word,put,reset,run,call});
    reset();
}
const mapCode=call(0xf100,64);
function params(y,n,base,phase){
    put(0x88,y+256*n);
    put(0x8a,base+256*phase);
}
function checkMap(y,n,base,phase,old){
    for(let i=0;i<120;i++){
        const expected=i>=y&&i<y+n?base+(phase+i-y)%n:old[2*i];
        assert.equal(r[256+2*i],expected,'map '+[y,n,base,phase,i]);
        assert.equal(r[257+2*i],old[2*i+1]);
    }
}
// The vCPU alternative runs two contiguous ascending spans. Both
// implementations leave the horizontal deltas and the HUD alone.
function fallback(y,n,base,phase){
    const code=mov(0xa0,256+2*y);
    for(const [page,count] of [[base+phase,n-phase],[base,phase]]){
        if(!count)continue;
        code.push(...mov(0xa2,page),...mov(0xa4,count));
        const loop=code.length;
        // LD page, POKE pointer, INC page, ADDSV 2,pointer, DBNE count,loop
        code.push(0x1a,0xa2,0xf0,0xa0,0x93,0xa2,0xc6,0xa0,2,0x7a,0xa4,(loop-2)&255);
    }
    return code;
}
let maps=0;
for(const [y,n,base] of [[0,120,8],[8,112,16],[16,96,28],[20,32,64],[119,1,127],[0,2,8]]){
    const costs=[0,0];
    for(let phase=0;phase<n;phase++){
        for(const native of [0,1]){
            reset();
            const old=r.slice(256,496);
            params(y,n,base,phase);
            costs[native]+=run(native?mapCode:fallback(y,n,base,phase));
            if(native)assert.equal(word(24),1);
            checkMap(y,n,base,phase,old);
        }
        maps++;
    }
    console.log('rows',n,'mean clocks (vCPU, SYS)',costs.map(x=>Math.round(x/n)));
}
// Cover every remainder on both sides of the seam. Alternate between
// touching the first and last possible screen row and physical page.
if(process.argv.includes('--all-phases')){
    let count=0;
    for(let n=1;n<=120;n++)for(let phase=0;phase<n;phase++){
        reset();
        const y=phase%2?0:120-n,base=phase%2?8:128-n;
        const old=r.slice(256,496);
        params(y,n,base,phase);
        run(mapCode);
        assert.equal(word(24),1);
        checkMap(y,n,base,phase,old);
        count++;
    }
    assert.equal(count,7260);
    console.log('All height and phase pairs',count);
}
const invalid=[[0,0,8,0],[119,2,8,0],[0,120,8,120],[0,120,9,0],[0,1,7,0],[0,1,128,0],[200,1,8,0],[127,127,8,1],[0,127,8,0],[0,1,8,255]];
for(const args of invalid){
    reset();
    const old=r.slice(256,496);
    params(...args);
    run(mapCode);
    assert.equal(word(24),0);
    assert.deepEqual(r.slice(256,496),old);
}
// Assemble an isolated moving patch from the old underlay and video RAM.
// Check all four sides, corners, a covered rectangle, X wrap and fallback.
let boxes=0;
for(const w of [1,2,4,8,13,16,23,32])for(const h of [1,7,13,24,32]){
    for(const x of [0,120,250,255])for(const dx of [-2,-1,0,1,2])for(const dy of [-2,-1,0,1,2]){
        if(Math.abs(dx)>=w||Math.abs(dy)>=h)continue;
        reset();
        const ox=Math.max(0,-dx),oy=Math.max(0,-dy),a=0x30d0,b=0x5000+x;
        const ow=w-Math.abs(dx),oh=h-Math.abs(dy);
        put(0xa0,a);put(0xa2,b);put(0xa4,w+h*256);put(0xa6,a+ox+256*oy);put(0xac,ow+256*oh);
        run(call(0xf000,54));
        const ww=r[24],hh=r[25],start=word(0x88)-a,left=start&255,top=start>>8;
        assert.equal(ww*hh,dx&&dy?w*h:w*h-ow*oh);
        assert.equal(word(0x8a),0x5000+256*top+((x+left)&255));
        for(let j=0;j<h;j++)for(let i=0;i<w;i++)
            assert((i>=ox&&i<ox+ow&&j>=oy&&j<oy+oh)||(i>=left&&i<left+ww&&j>=top&&j<top+hh));
        boxes++;
    }
}
console.log({maps,invalid:invalid.length,boxes});

// Stream a 128-pixel row through the horizontal seam. The test fixture
// supplies the new pixels. Real BLIT and SYS instructions update VRAM and
// the video table. No row outside the incoming band may change.
reset();
const height=112,firstPage=16,screenY=8,width=128,origin=225;
const mod=(x,n)=>((x%n)+n)%n;
const color=(x,y)=>(x*17+y*7+(x^y))&63;
const pixel=(page,x)=>page*256+((origin+x)&255);
let camera=0;
for(let y=0;y<height;y++){
    r[256+(screenY+y)*2]=firstPage+y;
    for(let x=0;x<width;x++)r[pixel(firstPage+y,x)]=color(x,y);
}
const old=r.slice(256,496);
let clocks=0,payload=0;
const steps=Array.from({length:128},(_,i)=>(i<52||i>=108?1:-1)*(i%4+1));
for(const delta of steps){
    const next=camera+delta,phase=mod(next,height);
    for(let j=0;j<Math.abs(delta);j++){
        const world=(delta>0?camera+height:next)+j,page=firstPage+mod(world,height);
        for(let x=0;x<width;x++)r[0x8000+x]=color(x,world);
        // Consume the staged row before preparing the next.
        clocks+=run([...mov(0x88,pixel(page,0)),...mov(0x8a,0x8000),0x11,width,1,0x35,0x48]);
        payload+=width;
    }
    params(screenY,height,firstPage,phase);
    clocks+=run(mapCode);
    checkMap(screenY,height,firstPage,phase,old);
    for(let j=0;j<height;j++){
        const page=r[256+2*(screenY+j)];
        for(let x=0;x<width;x++)assert.equal(r[pixel(page,x)],color(x,next+j),'vertical sequence');
    }
    camera=next;
}
console.log('vertical',steps.length,'remaps',payload,'new bytes',clocks,'clocks');
