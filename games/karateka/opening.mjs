// Unskipped, unmodified Apple II prologue. Record at each soft-switch access.
import {readFileSync as read,writeFileSync as write,mkdirSync} from 'node:fs';
import {fileURLToPath} from 'node:url';
import {machine} from '../../build/karateka/web/machine.mjs';
import assert from 'node:assert/strict';
globalThis.window=globalThis;
process.chdir(fileURLToPath(new URL('../../build/karateka/',import.meta.url)));
mkdirSync('opening',{recursive:true});
const pages=[],frames=[],events=[],edges=[];
const {cpu,bytes:m}=machine({onPage(page,ram,t){
    frames.push({page,t:t+1,pc:cpu.getPC()});
    pages.push(Buffer.from(ram));
},onEdge:t=>edges.push(t+1)});
m.set(read('0.ram').subarray(0,49152));m[0xc4]=1;
cpu.setState({pc:0xb77c,s:32,a:0,x:0,y:0,sp:255,cycles:0});
let count=0;
while(cpu.getCycles()<230000000){
    const pc=cpu.getPC();
    if(pc===0x300||pc===0xc600)break;
    if(pc===0xd00||pc===0xdc0||pc>=0xc40&&pc<=0xc52&&(pc-0xc40)%3===0||pc===0xb77c||pc===0x7b00){
        const e=[pages.length,cpu.getCycles(),pc,pc===0xd00?m[247]+256*m[248]:m[186],m[155]>>7,edges.length];
        events.push(e);
        if(pc===0xd00||pc===0xb77c||pc===0x7b00)console.log(...e);
        if(pc===0xb77c&&count++)break;
    }
    cpu.step();
}
const end=cpu.getCycles();
console.log('end',end,cpu.getPC().toString(16),frames.length,edges.length);
assert.equal(frames[5].t,13430298);
write('opening/pages.hgr',Buffer.concat(pages));
write('opening/run.json',JSON.stringify({frames,events,end,edges}));
