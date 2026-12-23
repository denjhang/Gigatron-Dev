// Re-enter the unmodified $0DC0 bit player with each observed delay and
// both possible initial sign bits of $9B. The last bit survives into replays.
import assert from 'node:assert/strict';
import {fileURLToPath} from 'node:url';
import {readFileSync as read,writeFileSync as write,mkdirSync} from 'node:fs';
import {machine} from '../../build/karateka/web/machine.mjs';
globalThis.window=globalThis;
process.chdir(fileURLToPath(new URL('../../build/karateka/',import.meta.url)));
const m=read('2.ram'), delays=new Set();
for(let s=0;s<=5;s++){
    const b=read(s+'.ram');
    assert.ok(b.subarray(0xdc0,0xf00).equals(m.subarray(0xdc0,0xf00)));
    assert.ok(b.subarray(0xc40,0xcbe).equals(m.subarray(0xc40,0xcbe)));
    const lines=read('scene-'+s+'.asm','utf8').split(/\r?\n/).filter(l=>/^[A-F0-9]{4} /.test(l));
    const load=i=>{
        const match=lines[i].match(/LDA #\$([A-F0-9]{2})/);
        assert.ok(match,lines[i]);
        delays.add(parseInt(match[1],16));
    };
    lines.forEach((l,i)=>{
        if(!l.includes('STA $BA '))return;
        if(lines[i-1].includes('LDA #'))load(i-1);
        else lines.forEach((line,j)=>{if(line.includes('JSR $'+l.slice(0,4)+' '))load(j-1);});
    });
}
assert.deepEqual([...delays].sort((a,b)=>a-b),[4,5,6,7,18,30,40]);
for(const delay of delays)for(const bit of [0,1]){
    const edges=[];
    const {cpu,bytes}=machine({onEdge:t=>edges.push(t+1)});
    bytes.set(m.subarray(0,0xc000));
    bytes[0xba]=delay;bytes[0x9b]=bit<<7;
    bytes[0x1ff]=255;bytes[0x1fe]=254;
    cpu.setState({pc:0xdc0,a:0,x:0,y:0,sp:253,s:32,cycles:0});
    while(cpu.getPC()!==65535 && cpu.getCycles()<1000000)cpu.step();
    assert.equal(cpu.getPC(),65535);
    assert.equal(bytes[0x9b]>>7,1);
    const out=Buffer.alloc(edges.length*4);
    edges.forEach((t,i)=>out.writeUInt32LE(t,4*i));
    if(delay===30 && !bit)assert.ok(out.equals(read('effect-0dc0/edges.bin')));
    const name='voice-'+delay+'-'+bit;
    mkdirSync(name,{recursive:true});
    write(name+'/edges.bin',out);
    write(name+'/trace.txt','end '+cpu.getCycles()+' ffff 0 '+edges.length+' 0\n');
    console.log(name,edges.length,cpu.getCycles());
}
