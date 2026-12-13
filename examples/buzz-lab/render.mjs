import {readFileSync, writeFileSync, mkdirSync} from 'node:fs';
import assert from 'node:assert/strict';
import {Gigatron} from '../../emulator/runjs/resources/gigatron.js';
import {loadGt1,findSysExec} from '../../emulator/runjs/resources/gt1.js';

const cpu = new Gigatron({ramAddressWidth:17}), ram = cpu.ram;
ram.fill(0);
const rom = readFileSync('build/emulator/resources/gigatron.rom');
for (let i=0;i<65536;i++) cpu.rom[i]=rom.readUInt16BE(2*i);
const exec=findSysExec(cpu);
let count=0;
for (let i=0;i<cpu.hz && count<2;i++) {
    cpu.tick();
    if (cpu.pc===175 || cpu.nextpc===exec) count++;
}
assert.equal(count,2);
const gt=readFileSync('build/buzz-lab.gt1');
loadGt1(cpu,new DataView(gt.buffer,gt.byteOffset,gt.length));
const map=JSON.parse(readFileSync('build/buzz-lab.gt1.map.json'));
const addr=name=>map.fragments.find(f=>f.name===name).start;
const section=addr('section'), measuring=addr('measuring');
const parts=Array.from({length:7},()=>[]);
const costs={5:[],6:[]};
const snapshots=[];
const waves=addr('waves');
let prev=0,start=0,mark=0,old=0;
for (let i=0;i<cpu.hz*44;i++) {
    cpu.tick();
    if (ram[measuring]!==mark) {
        if (mark) {
            costs[mark].push(i-start);
            const index=costs[mark].length;
            const samples=Array.from({length:64},(_,x)=>ram[0x701+4*x]);
            const base=waves+64*(index%32);
            assert.deepEqual(samples,Array.from(ram.slice(base,base+64)));
            if (mark===5) snapshots.push(samples);
            else assert.deepEqual(samples,snapshots[index-1]);
        }
        mark=ram[measuring];
        start=i;
    }
    const s=ram[section];
    if (s!==prev) {
        if (prev===6) break;
        prev=s;
    }
    if (s && (~old & cpu.out & 64)) parts[s].push(cpu.outx);
    old=cpu.out;
}
const dir='build/buzz-listen';
mkdirSync(dir,{recursive:true});
function wav(name,pcm) {
    const header=Buffer.alloc(44);
    header.write('RIFF');header.writeUInt32LE(36+pcm.length,4);header.write('WAVEfmt ',8);
    header.writeUInt32LE(16,16);header.writeUInt16LE(1,20);header.writeUInt16LE(1,22);
    header.writeUInt32LE(31250,24);header.writeUInt32LE(62500,28);header.writeUInt16LE(2,32);
    header.writeUInt16LE(16,34);header.write('data',36);header.writeUInt32LE(pcm.length,40);
    writeFileSync(dir+'/'+name+'.wav',Buffer.concat([header,pcm]));
}
const all=[];
for (let s=1;s<=6;s++) {
    const p=parts[s], n=p.length;
    console.log(s,n,new Set(p).size);
    assert(Math.abs(n-360*521)<521);
    if (s>=5) {
        const times=costs[s].map(c=>c/cpu.hz*1000);
        assert.equal(times.length,38);
        const total=times.reduce((a,b)=>a+b);
        console.log('ms min/avg/max, elapsed %',Math.min(...times),total/times.length,Math.max(...times),total*3125/n);
    }
    let bias=p[0];
    const signal=p.map(x=>{bias+=.005*(x-bias);return x-bias;});
    const rms=Math.sqrt(signal.reduce((a,x)=>a+x*x,0)/n);
    assert(rms>1);
    const gain=Math.min(4000/rms,28000/signal.reduce((a,x)=>Math.max(a,Math.abs(x)),0));
    const pcm=Buffer.alloc(n*2);
    signal.forEach((x,i)=>pcm.writeInt16LE(Math.round(x*gain*Math.min(1,i/320,(n-1-i)/320)),2*i));
    wav(map.tracks[s-1].replaceAll(' ','-'),pcm);
    if (s>1) all.push(Buffer.alloc(31250));
    all.push(pcm);
}
wav('Buzz-Lab',Buffer.concat(all));
