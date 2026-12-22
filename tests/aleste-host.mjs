// Exercise the optional browser bridge without a browser or third-party I/O.
import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import {alesteHost} from '../emulator/runjs/resources/aleste.js';
const gt=readFileSync(new URL('../build/aleste-1.gt1',import.meta.url));
const data=new DataView(gt.buffer,gt.byteOffset,gt.length);
const cpu={ram:new Uint8Array(131072)};
const save=0xed00, ctl=0xec00, ram=cpu.ram;
const storage=new Map();
Object.defineProperty(globalThis,'localStorage',{value:{
    getItem:k=>storage.get(k),setItem:(k,v)=>storage.set(k,v)
}});
assert.equal(alesteHost(cpu,new DataView(new ArrayBuffer(16))),undefined);
let service=alesteHost(cpu,data);
ram.set([161,1,0,1],save);
for(let i=0;i<12;i++){
    const start=save+4+i*19;
    ram.set(Buffer.from('GT'),start);ram.set(Buffer.from('021000'),start+12);
}
ram[save+232]=2;
ram[ctl+2]++;
service();
ram.fill(0);
service=alesteHost(cpu,data);
assert.deepEqual([...ram.slice(save,save+4)],[161,1,0,1]);
assert.equal(ram[save+240],65);
assert.equal(ram[save+232],2);
let calls=0;
globalThis.location={hostname:'localhost'};
globalThis.fetch=async (url,options)=>{
    assert.equal(url,'./aleste-scores.json');
    const row={name:'GT',score:'021000'};
    if(!calls++)assert.deepEqual(JSON.parse(options.body),row);
    else assert.ok(!options.body);
    return {ok:true,json:async()=>[row]};
};
for(let command of [10,9]){
    ram[ctl]=command;
    service();service();
    await new Promise(resolve=>setImmediate(resolve));
    assert.equal(ram[ctl],1);
    assert.equal(Buffer.from(ram.slice(ctl+16,ctl+18)).toString(),'GT');
}
assert.equal(calls,2);
console.log('OK: local record persistence, upload and board response');
