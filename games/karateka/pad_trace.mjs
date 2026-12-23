// Re-run a disk overlay and sample only what the keyboard handler read.
// Do not derive the controller stream from poses, distances or opponent AI.
import {readFileSync as read,writeFileSync as write} from 'node:fs';
import {fileURLToPath} from 'node:url';
import {machine} from '../../build/karateka/web/machine.mjs';
import assert from 'node:assert/strict';
globalThis.window=globalThis;
process.chdir(fileURLToPath(new URL('../../build/karateka/',import.meta.url)));
for(const scene of process.argv.slice(2).length?process.argv.slice(2):[2]){
    const folder='play-'+scene+'/';
    const {start,end,times,keys,key}=JSON.parse(read(folder+'run.json'));
    const ref=read(folder+'pages.hgr');
    let flip=0;
    const latch=Buffer.alloc(times.length);
    const {cpu,bytes,io}=machine({onPage(n,page,t){
        assert.equal(t+1,times[flip][0],'flip '+(flip+1));
        assert.ok(ref.subarray(flip*8192,(flip+1)*8192).equals(page));
        flip++;
    }});
    bytes.set(read(folder+'entry.ram').subarray(0,49152));
    cpu.setState({...start,cycles:0});
    if(key&128){io.keyDown(key&127);io.keyUp();}
    const bus=io.read.bind(io);
    io.read=(p,i)=>{
        const v=bus(p,i);
        if(p===192&&!i&&cpu.getPC()===0x6e6f&&v>=128)latch[flip]=v&127;
        return v;
    };
    for(const [cycle,k] of keys){
        if(cpu.getCycles()<cycle)cpu.stepCycles(cycle-cpu.getCycles());
        io.keyDown(k);io.keyUp();
    }
    cpu.stepCycles(end.cycles-start.cycles-cpu.getCycles());
    assert.equal(flip,times.length);
    const pad={0:0,75:0,21:1,8:2,32:192,81:72,65:64,90:68,87:136,83:128,88:132};
    assert.ok(latch.some(Boolean));
    assert.ok(latch.every(k=>k in pad));
    write(folder+'pad.bin',latch.map(k=>pad[k]));
    console.log(scene,flip,'flips verified, latch values',[...new Set(latch)]);
}
