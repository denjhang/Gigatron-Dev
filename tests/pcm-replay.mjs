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

for (const name of ['comet','adventura']) {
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
    const dac=new Set();
    let last=-1, n=0,miss=0,done=0,first=[];

    for(let i=0;i<cpu.hz*8;i++){
        cpu.tick();
        if(ram[ready]!==1 || ram[0x1fd]!==4) continue;
        const k=ram[0x1ff]>>2;
        if(last===k)continue;
        last=k;
        if(!n && k!==0)continue;
        if(!done && ram[loops])done=n;
        if(n>=64) {
            dac.add(cpu.outx);
            const b=ram[0x700+4*k],expected=pcm[(n-64)%pcm.length];

            if(b!==expected) {
                if(first.length<4) first.push([n,k,b,expected]);
                miss++;
            }
        }
        if(++n>pcm.length+128)break;
    }
    console.log(name,{n,miss,done,first,levels:dac.size});
    assert(dac.size>8);
    assert(n>pcm.length && done && !miss);
}
