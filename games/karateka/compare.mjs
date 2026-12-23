// Independent execution using Apple2js and its pinned NMOS 6502 core.
import {readFileSync,writeFileSync} from 'node:fs';
import {fileURLToPath} from 'node:url';
import {machine} from '../../build/karateka/web/machine.mjs';
import assert from 'node:assert/strict';
globalThis.window=globalThis;
process.chdir(fileURLToPath(new URL('../../build/karateka/',import.meta.url)));
const file=readFileSync;
const disk=file('web/karateka.dsk');
const boot=machine({disk:disk.buffer.slice(disk.byteOffset,disk.byteOffset+disk.byteLength)});
while(boot.cpu.getPC()!==0xb77c && boot.cpu.getCycles()<14000000) boot.cpu.step();
assert.equal(boot.cpu.getPC(),0xb77c,'no disk boot');
const initial=file('0.ram');
assert.deepEqual(Buffer.from(boot.bytes.subarray(0x800,0xc000)),initial.subarray(0x800,0xc000));
console.log('Booted Disk II from reset, cycles',boot.cpu.getCycles());
const entries=[0xb77c,0x250,0x2b4,0xb700,0xb700,0x1bf9];
const results=[];
function test(n,keys=false,track=null) {
    const name=track || (keys?'keys-':'scene-')+n;
    const trace=file(name+'/trace.txt','utf8').trim().split(/\r?\n/);
    const frames=trace.filter(s=>s.startsWith('frame ')).map(s=>s.split(' ').slice(1).map(Number));
    const reference=frames.length?file(name+'/pages.hgr'):null;
    const expected=file(name+'/edges.bin');
    const edges=[], times=[], wrong=[];
    const {cpu,bytes,io}=machine({
        onPage(no,page,t) {
            const k=times.length;
            if (!reference || !reference.subarray(8192*k,8192*k+8192).equals(page)) wrong.push(k);
            // CPU6502.readByte increments cycles after the memory callback.
            // Record the completed bus cycle, just as in the C trace.
            times.push(t+1);
        },
        onEdge(t){ edges.push(t+1); }
    });
    bytes.set(file(n+'.ram').subarray(0,0xc000));
    bytes[0xc4]=1;
    let state={pc:entries[n],s:32,a:0,x:0,y:0,sp:255,cycles:0};
    if(track) {
        const p=parseInt(track.split('-').at(-1),16);
        if (track.startsWith('music')) {
            bytes[0xf7]=p&255; bytes[0xf8]=p>>8; bytes[0x86]=bytes[0x4f]=1;
            state.pc=0xd00;
        } else { bytes[0xba]=30; state.pc=p; }
        bytes[0x1ff]=255; bytes[0x1fe]=254; state.sp=253;
    } else {
        if(n===5) Object.assign(state,{s:bytes[0x1e5],a:128,x:0xd5,y:1,sp:0xe7});
        times.push(0);
        const off=n<2?16384:8192;
        assert.ok(reference.subarray(0,8192).equals(bytes.subarray(off,off+8192)));
    }
    cpu.setState(state);
    const end=Number(trace.at(-1).split(' ')[1]);
    const step=t=>{if(t>cpu.getCycles()) cpu.stepCycles(t-cpu.getCycles());};
    if(keys) {
        for(let t=6000000,i=0;t<30000000 && t<end;t+=250000,i++) {
            step(t);
            io.keyDown(i<16?21:i===16?32:'QAZWSX'.charCodeAt((i-17)%6));
            io.keyUp();
        }
    }
    step(end);
    const videoOffset=times.findIndex((t,i)=>t!==frames[i]?.[1]);
    const audioOffset=edges.findIndex((t,i)=>i*4>=expected.length || t!==expected.readUInt32LE(i*4));
    const ok=!wrong.length && videoOffset<0 && audioOffset<0 && times.length===frames.length &&
             edges.length*4===expected.length && cpu.getPC()===parseInt(trace.at(-1).split(' ')[2],16);
    if(!ok) console.log(name,'bad',wrong.length,wrong.slice(0,3),'frames',times.length,frames.length,
        't',videoOffset,times[videoOffset],frames[videoOffset]?.[1],'edges',edges.length,expected.length/4,
        't',audioOffset,edges[audioOffset],audioOffset>=0?expected.readUInt32LE(audioOffset*4):null,
        'pc',cpu.getPC().toString(16),trace.at(-1));
    results.push({name,ok,frames:times.length,edges:edges.length,wrong,videoOffset,audioOffset});
}
for (let n=0;n<6;n++) test(n);
for (let n=2;n<6;n++) test(n,true);
for (const key of Object.keys(JSON.parse(file('music.json')))) test(+key.split('-')[1],false,key);
for (const p of ['0c40','0c43','0c46','0c49','0c4c','0c4f','0c52','0dc0']) test(2,false,'effect-'+p);
// Exercise the original compositor directly, including the 7-bit HGR shift
// and the left-facing renderer. Compare all bytes, even unused row holes.
const poses=JSON.parse(file('motions.json')).examples;
const atlas=file('poses/pages.hgr');
const actor=machine();
actor.bytes.set(file('2.ram').subarray(0,0xc000));
actor.bytes[7]=32;
actor.bytes[0x50]=actor.bytes[0x4d]=0;
assert.equal(atlas.length,poses.length*8192);
for (const [i,[lo,hi,left,head]] of poses.entries()) {
    const m=actor.bytes;
    m.fill(128,8192,16384);
    m[0x20]=lo; m[0x21]=hi; m[0x22]=left?22:17;
    m[0x2c]=left?255:1; m[0x3e]=head;
    m[0x1ff]=255; m[0x1fe]=254;
    actor.cpu.setState({...actor.cpu.getState(),pc:0x6811,sp:253,cycles:0});
    while(actor.cpu.getPC()!==65535 && actor.cpu.getCycles()<100000)actor.cpu.step();
    assert.equal(actor.cpu.getPC(),65535);
    assert.ok(atlas.subarray(i*8192,i*8192+8192).equals(m.subarray(8192,16384)),'pose '+i);
}
results.push({name:'poses',ok:true,frames:poses.length,edges:0});
writeFileSync('compare.json',JSON.stringify(results,null,2));
console.log(results.filter(r=>r.ok).length,'of',results.length,'matched');
if (results.some(r=>!r.ok)) process.exitCode=1;
