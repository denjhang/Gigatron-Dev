// node tests/aleste-rom.mjs [legacy Compact ROM] [Flight ABI 2 ROM]
import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import {createHash} from 'node:crypto';
import {Gigatron} from '../emulator/runjs/resources/gigatron.js';
import {findSysExec,loadGt1} from '../emulator/runjs/resources/gt1.js';
import {VSYNC,HSYNC} from '../emulator/runjs/resources/vga.js';

const root = new URL('../build/',import.meta.url);
const gt = readFileSync(new URL('aleste-1.gt1',root));
const map = JSON.parse(readFileSync(new URL('aleste-1.gt1.map.json',root)));
assert.equal(createHash('sha256').update(gt).digest('hex'),map.sha256);
const symbols = Object.fromEntries(map.fragments.map(f=>[f.name,f.start]));
const stock=readFileSync(new URL('emulator/resources/gigatron.rom',root));
const flight=readFileSync(new URL('rom-lab/flight.rom',root));

// Predict a SYS_Flight paint from the cartridge span list, including
// transparent pixels, before the first native store takes place.
function reference(ram){
    const x=ram[0xa0], y=ram[0xa1], p=ram[0xa2]+256*ram[0xa3];
    const w=ram[p-2],h=ram[p-1];
    const slot=ram[symbols.soundZp+12]-2;
    const a=symbols.patches+slot;
    const backup=ram[a]+256*ram[a+1];
    const rows=Array.from({length:h},(_,j)=>{
        const start=256*(16+(y-16+j)%112)+x;
        return {start,data:ram.slice(start,start+w),original:ram.slice(start,start+w),save:backup+j*256};
    });
    for(let a=p;ram[a+2];a+=3+ram[a+2])
        rows[ram[a+1]].data.set(ram.subarray(a+3,a+3+ram[a+2]),ram[a]);
    return rows;
}

function run(name,rom,expected){
    const cpu=new Gigatron({ramAddressWidth:17});
    const {ram}=cpu;
    ram.fill(0xa5);
    for(let i=0;i<cpu.rom.length;i++)cpu.rom[i]=rom.readUInt16BE(2*i);
    const exec=findSysExec(cpu);
    let boots=0;
    for(let i=0;i<cpu.hz&&boots<2;i++){
        cpu.tick();
        if(cpu.pc===0xaf||cpu.nextpc===exec)boots++;
    }
    assert.equal(boots,2);
    loadGt1(cpu,new DataView(gt.buffer,gt.byteOffset,gt.length));
    let pending,caller,verified=0;
    let moves=0,paints=0,covers=0,rows=0,vsync=0,hsync=0;
    for(let n=-200;n<32;n++){
        cpu.inReg=255^(n===-105?16:n>=0?1:0);
        for(let k=0;k<104201;k++){
            const before=cpu.out;
            cpu.tick();
            if(cpu.pc===0xfa00 && expected!==255)moves++;
            if(cpu.pc===0x6400){
                paints++;
                assert.ok(!pending);
                pending=reference(ram);
                caller=ram[22]+256*ram[23];
            }
            // vIRQ can enter the vCPU before the suspended paint finishes.
            if(pending&&cpu.pc===0x300&&caller===ram[22]+256*ram[23]){
                if(ram[24]){
                    for(const {start,data,original,save} of pending){
                        assert.deepEqual(ram.subarray(start,start+data.length),data,'native pixels');
                        assert.deepEqual(ram.subarray(save,save+data.length),original,'native backup');
                    }
                    verified++;
                }
                pending=null;
            }
            if(cpu.pc===0xee00 && ram[0x22]+256*ram[0x23]===0xee00)covers++;
            if(cpu.pc===0xf100)rows++;
            ++hsync;
            ++vsync;
            if(before&~cpu.out&HSYNC){
                if(n>-200)assert.equal(hsync,200,name+' line');
                hsync=0;
            }
            if(before&~cpu.out&VSYNC){
                if(n>-200)assert.equal(vsync,104200,name+' refresh');
                vsync=0;
                break;
            }
        }
        assert.equal(vsync,0,'missing VSYNC');
    }
    const z=symbols.soundZp;
    assert.equal(ram[z+13],expected,name+' ROM path');
    assert.equal(ram[z+14],expected&4,name+' pacing');
    assert.ok(ram[symbols.draws]>0&&ram[symbols.px]>72,name+' gameplay');
    assert.equal(paints>0,expected===6,name+' paint');
    assert.equal(covers>0,expected===6,name+' cover');
    assert.equal(rows>0,!!(expected&2),name+' map');
    assert.equal(verified>0,expected===6,name+' native results');
    assert.equal(moves>0,name==='flight',name+' native replacement');
    console.log(name, {paints,verified,covers,rows,moves});
}
run('stock',stock,0);
run('flight',flight,6);
for(const [name,addr] of [['revision',0x9f6],['different art',0x9f9]]){
    const incompatible=Buffer.from(flight);
    incompatible[2*addr+1]^=4;
    run(name,incompatible,0);
}
if(process.argv[2])run('Compact',readFileSync(process.argv[2]),255);
// An ABI 2 ROM still provides native paint, never SYS_FlightMove.
const previous=process.argv[3]?readFileSync(process.argv[3]):Buffer.from(flight);
if(!process.argv[3])previous[2*0x9f6+1]=2;
assert.equal(previous[2*0x9f6+1],2);
run('previous',previous,6);
