// Export real outgoing rows, never an offscreen pose or a command list.
import assert from 'node:assert/strict';
import {readFileSync as read} from 'node:fs';
import {png,map} from './test_machine.mjs';

const root='karateka/web/pair/';
const log=JSON.parse(read(root+'idle-demo.json'));
assert.equal(log.hash,map.sha256);
const bin=read(root+'idle-demo.bin');
const output=(name,pick)=>{
    const scan=log.scans.find(pick);
    assert(scan&&scan.lit===5&&!scan.different);
    png(bin.subarray(scan.image*19200,(scan.image+1)*19200),'karateka/demo-'+name+'.png');
    console.log(name,scan.v,scan.n);
};
output('moon',s=>s.ready&&s.screen===14);
output('akuma',s=>s.ready&&s.screen===15&&s.opening===252);
output('princess',s=>s.ready&&s.screen===15&&s.opening===342);
output('climb',s=>s.ready&&s.screen===11&&s.opening===4);
output('idle',s=>s.ready&&s.n===1&&!s.demo);
output('fight',s=>s.ready&&s.n===23&&s.play===23);
output('gate',s=>s.ready&&s.stage===2&&s.n>3020&&s.screen===2);
output('ending',s=>s.ready&&s.screen===6);
