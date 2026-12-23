// Shared boot, map checks and scanout on the stock 128K7S8 ROM.
import assert from 'node:assert/strict';
import {createHash} from 'node:crypto';
import {readFileSync as read, writeFileSync as write} from 'node:fs';
import {fileURLToPath} from 'node:url';
import {crc32,deflateSync} from 'node:zlib';
import {Spi} from '../../emulator/runjs/resources/spi.js';
import {Gigatron} from '../../emulator/runjs/resources/gigatron.js';
import {findSysExec,loadGt1} from '../../emulator/runjs/resources/gt1.js';
import {ROM_128K7S8} from '../../emulator/runjs/resources/profile.js';
process.chdir(fileURLToPath(new URL('../../build/',import.meta.url)));
const rom=read('emulator/resources/gigatron.rom');
const game=(process.argv[1]?.endsWith('check_pulse.mjs')?'karateka-listen':'karateka')+
    (process.argv.includes('--card')?'-sd':process.argv.includes('--candidate')?'-m2':process.argv.includes('--baseline')?'-baseline':'')+'.gt1';
const gt=read(game);
const map=JSON.parse(read(game+'.map.json'));
const sha=a=>createHash('sha256').update(a).digest('hex');
assert.equal(sha(rom),ROM_128K7S8);
assert.equal(sha(gt),map.sha256);
const cpu=new Gigatron({ramAddressWidth:17}), r=cpu.ram;
r.fill(0);
for(let i=0;i<cpu.rom.length;i++)cpu.rom[i]=rom.readUInt16BE(i*2);
const exec=findSysExec(cpu);
let boots=0;
for(let i=0;i<cpu.hz && boots<2;i++){
    cpu.tick();
    if(cpu.pc===0xaf || cpu.nextpc===exec) boots++;
}
assert.equal(boots,2);
loadGt1(cpu,new DataView(gt.buffer,gt.byteOffset,gt.length));
let spi;
if(process.argv.includes('--card')){
    spi=new Spi(cpu,0);
    const tick=cpu.tick.bind(cpu);
    spi.vhd=read(game.includes('-listen')?'karateka-listen.vhd':'karateka.vhd');spi.vhdlen=spi.vhd.length;
    if(map.sd_sha256)assert.equal(sha(spi.vhd),map.sd_sha256);
    cpu.tick=()=>{tick();if(cpu.prevctrl>=0)spi.tick();};
    if(process.argv.includes('--spi')){
        let j=0;
        const orig=spi.spibyte.bind(spi);
        spi.spibyte=m=>{const b=orig(m);if(j++<64)console.log(j,m,b);return b;};
    }
}
const addr=n=>map.fragments.find(f=>f.name===n).start;
function png(frame,path){
    const int=v=>{const b=Buffer.alloc(4);b.writeUInt32BE(v);return b;};
    const chunk=(n,b)=>{const p=Buffer.concat([Buffer.from(n),b]);return Buffer.concat([int(b.length),p,int(crc32(p))]);};
    const data=[];
    for(let y=0;y<480;y++) {
        data.push(0);
        for(let x=0;x<640;x++){
            const c=frame[160*(y>>2)+(x>>2)];
            data.push((c&3)*85,((c>>2)&3)*85,((c>>4)&3)*85);
        }
    }
    write(path,Buffer.concat([Buffer.from('89504e470d0a1a0a','hex'),
        chunk('IHDR',Buffer.concat([int(640),int(480),Buffer.from([8,2,0,0,0])])),
        chunk('IDAT',deflateSync(Buffer.from(data))),chunk('IEND',Buffer.alloc(0))]));
}

function frame(){
    const data=Buffer.alloc(19200);
    let x=0;
    for(let j=0;j<120;j++){
        const ptr=256*r[256+2*j];
        x=(x+r[257+2*j])&255;
        for(let k=0;k<160;k++)data[j*160+k]=r[ptr+((x+k)&255)]&63;
    }
    return data;
}
export {cpu,r,addr,map,sha,rom,gt,png,frame,spi};
