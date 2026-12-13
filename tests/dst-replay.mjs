// Silent ROM test. Sample the exact bin selected by the physical oscillator.
import assert from 'node:assert/strict';
import { createHash } from 'node:crypto';
import { readFileSync } from 'node:fs';
import { join } from 'node:path';
import { fileURLToPath } from 'node:url';
import { Gigatron } from '../emulator/runjs/resources/gigatron.js';
import { Vga } from '../emulator/runjs/resources/vga.js';
import { findSysExec, loadGt1 } from '../emulator/runjs/resources/gt1.js';
import { ROM_128K7S8, validMap } from '../emulator/runjs/resources/profile.js';

// Each tuple contains the oscillator step, optional build name and score length.
const runs=[[3],[2],[1],[3.25],[2.5,'ironman-1995-01',640],[2.5,'ea-1996-01',1344],[2.5,'ea-1996-02',2176]];
for (const [mode,album,rows=768] of runs) {
    const black=mode===3.25;
    const name=album || `ironman-unknown-0${black?4:4-mode}`;
    if(process.argv[2] && name!==process.argv[2])continue;
    const build = fileURLToPath(new URL('../build/', import.meta.url));
    const path = join(build, name+'.gt1');
    const gt1 = readFileSync(path);
    const map = JSON.parse(readFileSync(path + '.map.json', 'utf8'));
    const sha256 = data => createHash('sha256').update(data).digest('hex');
    const hash = sha256(gt1);
    assert(validMap(map, hash), `Invalid or stale ${path}.map.json`);
    function address(name, size = 1, module) {
        const matches = map.fragments.filter(f => (!module || f.module === module) &&
            f.kind !== 'CODE' && f.name.replace(/^_+|_+$/g, '') === name);
        assert(matches.length === 1 && matches[0].end - matches[0].start >= size,
            `Expected one ${size}-byte ${name} in ${path}.map.json`);
        const start = matches[0].start;
        // _map128ksetup relocates the CPU high window into physical bank 2.
        return start >= 0x8000 && map.fragments.some(f => f.name === '_map128ksetup') ? start + 0x8000 : start;
    }
    assert(!map.fragments.some(f => !f.name.includes('dst_pcm_') && (f.start < 0x7e00 && f.end > (album?0x6000:0x4200) || f.start < 0xf800 && f.end > (album?0x8400:0x9000))),
        'Linker allocation overlaps unpacked samples');
    const rom = readFileSync(join(build, 'emulator/resources/gigatron.rom'));
    assert.equal(sha256(rom), ROM_128K7S8, 'Expected 128k7s8 ROM');
    const cpu = new Gigatron({ ramAddressWidth: 17 });
    const { ram } = cpu;
    ram.fill(0);
    for (let i = 0; i < cpu.rom.length; i++) cpu.rom[i] = rom.readUInt16BE(i * 2);
    const canvas = { getContext: () => ({
        getImageData: () => ({ data: new Uint8ClampedArray(640 * 480 * 4) }),
        putImageData() {},
    }) };
    const vga = new Vga(canvas, cpu, {
        horizontal: { visible: 640, pulse: 96, backPorch: 48 },
        vertical: { visible: 480, pulse: 8, backPorch: 27 },
    });
    // Replace Main, not Reset, as in loader_d.js and harbor-replay.mjs.
    const exec = findSysExec(cpu);
    let boots = 0;
    for (let i = 0; i < cpu.hz && boots < 2; i++) {
        cpu.tick();
        vga.tick();
        if (cpu.pc === 0xaf || cpu.nextpc === exec) boots++;
    }
    assert.equal(boots, 2, 'ROM did not reach Main');
    loadGt1(cpu, new DataView(gt1.buffer, gt1.byteOffset, gt1.byteLength));


    const pcm = readFileSync(join(build,name+'.pcm'));
    const ready=address('ready'),loops=address('loops');
    const old=black?0:address('shown',3), active=address('active',3), moved=[0,0,0], lag=[0,0,0], peak=[0,0,0];
    const count=[0,0,0], prev=[-1,-1,-1], skew=[0,0,0];
    const dac=new Set();
    let onset;
    const keyX=address('keyX',49),sharp=address('sharp',49);
    function checkKeys(){
        for(let c=0;c<3;c++){
            const note=ram[old+c], color=[7,15,13][c];
            const image=new Uint8Array(160*20);
            function fill(x,y,w,h,v){
                for(let j=y;j<y+h;j++)image.fill(v,j*160+x,j*160+x+w);
            }
            for(let j=0;j<28;j++)fill(13+5*j,0,4,20,63);
            for(let j=1;j<=48;j++)if(ram[sharp+j])fill(ram[keyX+j],0,3,12,0);
            if(note){
                const x=ram[keyX+note];
                if(ram[sharp+note])fill(x,1,2,10,color);
                else { fill(x+1,0,2,12,color); fill(x,12,4,8,color); }
            }
            for(let j=0;j<20;j++){
                const start=(ram[256]+27+c*27+j)*256;
                for(let x=12;x<153;x++)assert.equal(ram[start+x],image[j*160+x]);
            }
        }
    }
    let row=0;
    let last=-1, n=0,miss=0,done=0,first=[];

    for(let i=0;i<cpu.hz*(rows*0.12+18);i++){
        cpu.tick();
        // Read between oscillator updates (at least 800 CPU clocks per slot).
        if((i&63)!==0)continue;
        if(ram[ready]!==1 || ram[0x1fa]!==(album?0:64)) continue;
        for(let c=0;c<3;c++){
            const phase=ram[511+c*256], slot=phase>>2;
            skew[c]=Math.max(skew[c],Math.abs(((phase-ram[511]+128)&255)-128));
            if(slot===prev[c])continue;
            prev[c]=slot;
            if(!count[c] && slot!==0)continue;
            const idx=count[c]++-64;
            if(idx<0 || idx>=pcm.length/3)continue;
            const b=ram[0x700+4*slot+c]&63,expected=pcm[3*idx+c];
            if(b!==45 && onset===undefined)onset=i/cpu.hz;
            if(b!==expected){
                if(first.length<4)first.push([idx,c,slot,b,expected]);
                miss++;
            }
        }
        const k=ram[0x1ff]>>2;
        if(last===k)continue;
        last=k;
        if(!n && k!==0)continue;
        if(!black && row<rows && n===Math.ceil(row*1875*mode/256)*32+(album?200:[0,173,160,240][mode])){
            checkKeys();
            row++;
        }
        if(!black && n%32===0 && n>0){
            for(let c=0;c<3;c++){
                if(ram[old+c]) moved[c]++;
                if(ram[old+c]!==ram[active+c] && ram[old+c]) lag[c]+=32;
                else lag[c]=0;
                peak[c]=Math.max(peak[c],lag[c]);
            }
        }
        if(!done && ram[loops])done=n;
        if(n>=64) dac.add(cpu.outx);
        n++;
        if((n>=pcm.length/3+64 && count.every(v=>v>=pcm.length/3+64)) || miss>100)break;
    }
    console.log(name,{n,miss,done,first,onset,levels:dac.size,peak,moved,skew,count});
    assert(onset<1);
    assert(count.every(v=>v>=pcm.length/3+64) && skew.every(v=>v<=Math.ceil(mode)));
    if(!black) assert(row===rows && Math.max(...peak)<=128);
    assert(dac.size>8 && (black || moved.every(count=>count>0)));
    assert(n>=pcm.length/3+64 && Math.abs(done-rows*1875*mode/8)<64 && !miss);
}
