// No network or hardware. Drive the browser packet queue from a real GT
// scan, with a slow consumer and a 500 ms limit like the Windows backend.
import {readFileSync} from 'node:fs';
import assert from 'node:assert/strict';
import {DesktopOutput} from './desktop-audio.mjs';

const dir=new URL('../../build/karateka/web/pair/',import.meta.url);
const log=JSON.parse(readFileSync(new URL('edges.json',dir)));
const pins=readFileSync(new URL('edges.outx',dir));
const out=new DesktopOutput();
let busy=0, starved=0, count=0, failed, high=0, waits=0;
const stream=[];
const old=globalThis.setTimeout;
globalThis.setTimeout=(f,n)=>{if(n===35){waits++;queueMicrotask(f);}};
out.post=async(block,id)=>{
    if(!block.length)busy=Math.max(0,busy-1875);
    else{
        if(busy>15625)throw Error('409');
        if(!busy&&count)starved++;
        stream.push(block);
        count+=block.length;
        busy+=block.length;
        high=Math.max(high,busy);
    }
    return {queued:busy};
};
out.active=true;out.stats={queued:0};
out.fallback=e=>{failed=e;};
let offset=0,bias=0;
const target=new Int16Array(pins.length);
for(let i=0;i<pins.length;i++){
    while(offset<log.audio.length&&i>=log.audio[offset].firstPin+log.audio[offset].lines)offset++;
    const c=log.audio[offset];
    const id=c&&i>=c.firstPin?c.id:-1;
    const value=id<0?0:(pins[i]-224)*(id>=23?2:id>=16?0.48:1)*.33/128;
    out.sample(value,id);
    bias+=.01127*(value-bias);
    target[i]=Math.round((value-bias)*32767);
    if(out.queued>3)await out.pending;
}
out.flush();
await out.pending;
globalThis.setTimeout=old;
assert.ifError(failed);
assert(waits&&high<15625);
assert.equal(starved,0);
const bytes=Buffer.concat(stream.map(v=>Buffer.from(v.buffer)));
const original=Buffer.from(target.buffer);
const skipped=original.length+7500-bytes.length;
assert(skipped>=0&&!original.subarray(0,skipped).some(Boolean));
assert(bytes.subarray(7500).equals(original.subarray(skipped)));
console.log({count,high,waits,starved,exact:true});
