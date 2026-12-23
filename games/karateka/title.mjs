// The sixth original credit swap shows the complete title and copyright.
import {readFileSync,writeFileSync} from 'node:fs';
import assert from 'node:assert/strict';
import {machine} from '../../build/karateka/web/machine.mjs';
globalThis.window=globalThis;
const web=new URL('../../build/karateka/web/',import.meta.url);
let flips=0;
const {bytes,cpu}=machine({onPage(n,page,cycle){
    if(++flips!==6)return;
    assert.equal(n,2);
    assert.equal(cycle+1,13430298);
    writeFileSync(new URL('title.hgr',web),page);
}});
bytes.set(readFileSync(new URL('0.ram',web)).subarray(0,0xc000));
bytes[0xc4]=1;
cpu.setState({pc:0xb77c,s:32,a:0,x:0,y:0,sp:255,cycles:0});
cpu.stepCycles(13500000);
assert.equal(flips,6);
