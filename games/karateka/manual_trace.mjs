// Reproduce the dual UI's mixed manual inputs in the actual Apple II loop.
import {readFileSync as read,writeFileSync as write} from 'node:fs';
import {fileURLToPath} from 'node:url';
import {machine} from '../../build/karateka/web/machine.mjs';
globalThis.window=globalThis;
process.chdir(fileURLToPath(new URL('../../build/karateka/',import.meta.url)));
let id=0;
const times=[],pages=[],actors=[];
const {cpu,bytes:m,io}=machine({onPage:(page,data,t)=>{
    id++;times.push([t,page]);pages.push(Buffer.from(data));actors.push(Buffer.from(m.subarray(0,256)));
}});
m.set(read('2.ram').subarray(0,49152));m[196]=1;
cpu.setState({pc:0x2b4,s:32,a:0,x:0,y:0,sp:255,cycles:0});
const keys={R:[21,1],L:[8,2],T:[32,192],Q:[81,72],Z:[90,68],W:[87,136],S:[83,128],X:[88,132],A:[65,64],'.':[0,0]};
const sequence=process.argv[2]||'.'+'R'.repeat(15)+'T...R'+'S'.repeat(19)+'QQQLLRRZZZZWWWW';
const controls=[],states=[];
for(const [i,ch] of [...sequence].entries()){
    const [key,mask]=keys[ch];
    if(key)io.keyDown(key);
    const end=cpu.getCycles()+12000000;
    while(id<i+9&&cpu.getCycles()<end)cpu.step();
    if(id!==i+9)throw Error('no flip '+(i+9));
    io.tick();io.keyUp();
    states.push(Buffer.from(m.subarray(0,256)));controls.push(mask);
}
write('manual-ref.bin',Buffer.concat(states));write('manual-pad.bin',Buffer.from(controls));
write('mixed-ref.hgr',Buffer.concat(pages));
write('mixed-ref.bin',Buffer.concat(actors));
write('mixed-times.json',JSON.stringify(times));
console.log('Apple II manual',sequence.length,'frames');
