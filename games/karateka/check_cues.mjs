// Enter at each real music JSR, including the otherwise untested castle overlay.
// The caller's surrounding game conditions are NOT simulated by this test.
import {fileURLToPath} from 'node:url';
import {readFileSync as read,writeFileSync as write} from 'node:fs';
import assert from 'node:assert/strict';
import {machine} from '../../build/karateka/web/machine.mjs';
process.chdir(fileURLToPath(new URL('../../build/karateka/',import.meta.url)));
const {tracks,calls}=JSON.parse(read('gt-audio.json'));
globalThis.window=globalThis;
const results=[];
for(const call of calls){
    const pc=parseInt(call.caller,16), edges=[];
    const {cpu,bytes}=machine({onEdge:t=>edges.push(t+1)});
    bytes.set(read(call.scene+'.ram').subarray(0,0xc000));
    bytes[0x4f]=bytes[0x86]=1;
    const begin=()=>cpu.setState({pc,a:0,x:0,y:0,sp:255,s:32,cycles:0});
    assert.equal(bytes[pc],0x20);
    begin();
    while(cpu.getPC()!==0xd00 && cpu.getCycles()<500)cpu.step();
    assert.equal(cpu.getPC(),0xd00);
    // Indexed reads may cross different page boundaries in another overlay.
    const t=cpu.getCycles();
    const duration=Number(read(call.score+'/trace.txt','utf8').trim().split(/\r?\n/).at(-1).split(' ')[1]);
    assert.equal(bytes[0xf7]+256*bytes[0xf8],parseInt(call.score.slice(-4),16));
    cpu.stepCycles(duration);
    assert.equal(cpu.getCycles(),t+duration);
    assert.equal(cpu.getPC(),pc+3);
    const ref=read(call.score+'/edges.bin');
    assert.equal(tracks[call.id].cycles,duration);
    assert.ok(ref.equals(read(tracks[call.id].name+'/edges.bin')));
    assert.equal(edges.length*4,ref.length);
    for(let i=0;i<edges.length;i++)assert.equal(edges[i]-t,ref.readUInt32LE(i*4));
    let loop=false;
    if(call.scene===5 && pc===0xb819){
        while(cpu.getPC()!==pc && cpu.getCycles()<t+duration+2000)cpu.step();
        assert.equal(cpu.getPC(),pc);
        loop=true;
    }
    edges.length=0;
    for(const gate of [0x4f,0x86]){
        bytes[0x4f]=bytes[0x86]=1;
        bytes[gate]=0;
        begin();
        while(cpu.getPC()!==pc+3 && cpu.getCycles()<500)cpu.step();
        assert.equal(cpu.getPC(),pc+3);
        assert.equal(edges.length,0);
    }
    results.push({...call,duration,loop});
}
assert(results.some(r=>r.loop));
write('calls-verified.json',JSON.stringify(results,null,2));
console.log('Verified music calls and both mute gates:',results.length,'including final loop');
