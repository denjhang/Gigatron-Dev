// node tests/aleste-campaign.mjs [ROM] [dump directory] [--dodge | --shield] [--long]
import {crc32,deflateSync} from 'node:zlib';
import {createHash} from 'node:crypto';
import assert from 'node:assert/strict';
import {readFileSync,writeFileSync,mkdirSync} from 'node:fs';
import {join} from 'node:path';
import {Gigatron} from '../emulator/runjs/resources/gigatron.js';
import {Vga, VSYNC, HSYNC} from '../emulator/runjs/resources/vga.js';
import {findSysExec,loadGt1} from '../emulator/runjs/resources/gt1.js';

const root = new URL('../build/',import.meta.url);
const rom = readFileSync(process.argv[2] || new URL('emulator/resources/gigatron.rom',root));
const gt = readFileSync(new URL('aleste-1.gt1',root));
const map = JSON.parse(readFileSync(new URL('aleste-1.gt1.map.json',root)));
assert.equal(createHash('sha256').update(gt).digest('hex'),map.sha256);
const symbols = Object.fromEntries(map.fragments.map(f=>[f.name,f.start]));
const cpu = new Gigatron({ramAddressWidth:17});
const {ram} = cpu;
const get = name=>ram[symbols[name]];
ram.fill(0xa5);
for(let i=0;i<cpu.rom.length;i++)cpu.rom[i]=rom.readUInt16BE(i*2);
const vga = new Vga({getContext:()=>({
    getImageData:()=>({data:new Uint8ClampedArray(640*480*4)}), putImageData(){}
})},cpu,{horizontal:{visible:640,pulse:96,backPorch:48},vertical:{visible:480,pulse:8,backPorch:27}});
const exec = findSysExec(cpu);
let boots=0;
for(let i=0;i<cpu.hz && boots<2;i++){
    cpu.tick();vga.tick();
    if(cpu.pc===0xaf || cpu.nextpc===exec)++boots;
}
assert.equal(boots,2);
loadGt1(cpu,new DataView(gt.buffer,gt.byteOffset,gt.length));

const dir=process.argv[3]?.startsWith('--')?null:process.argv[3];
if(dir)mkdirSync(dir,{recursive:true});
function screenshot(file) {
    function u32(n){const b=Buffer.alloc(4); b.writeUInt32BE(n);return b;}
    function chunk(name,data){
        const block=Buffer.concat([Buffer.from(name),data]);
        return Buffer.concat([u32(data.length),block,u32(crc32(block))]);
    }
    const rows=[];
    for(let y=0;y<480;y++){
        const row=Buffer.alloc(1+640*3);
        for(let x=0;x<640;x++){
            const offset=4*((y&~3)*640+x);
            row.set(vga.pixels.subarray(offset,offset+3),1+3*x);
        }
        rows.push(row);
    }
    writeFileSync(file,Buffer.concat([Buffer.from('89504e470d0a1a0a','hex'),
        chunk('IHDR',Buffer.concat([u32(640),u32(480),Buffer.from([8,2,0,0,0])])),
        chunk('IDAT',deflateSync(Buffer.concat(rows))),chunk('IEND',Buffer.alloc(0))]));
}

// The optional shield sets only the post-hit timer. All event, damage,
// score, aim, boss and transition logic continues running on the vCPU.
const shield=process.argv.includes('--shield');
const dodge=process.argv.includes('--dodge');
assert.ok(!(shield && dodge));
function evade(aim){
    const x=get('px'), y=get('py');
    let best=Infinity, dest=aim;
    // Compare reachable paths at the 20 Hz logic rate. Only the pad
    // is changed. In particular, do not shield a route that dodges.
    for(let pos=0;pos<=144;pos++){
        let cost=Math.abs(pos-aim)+0.2*Math.abs(x-pos);
        for(let tick=1;tick<=8;tick++){
            const at=x+Math.max(-3*tick,Math.min(3*tick,pos-x));
            for(let j=0;j<3;j++){
                const b=symbols.balls+j*2, by=ram[b+1];
                if(!by || Math.abs(by+4*tick-y-6)>7)continue;
                const dx=(ram[symbols.drift+j]<<24)>>24;
                const gap=Math.abs(ram[b]+dx*tick-at-6);
                if(gap<9)cost+=(9-gap)*(10-tick)*6;
            }
            for(let j=0;j<4;j++){
                const e=symbols.foe+j*8;
                if(!ram[e+3] || ram[e+4] || Math.abs(ram[e+1]+2*tick-y)>13)continue;
                const dx=(ram[e+7]<<24)>>24;
                const gap=Math.abs(ram[e]+dx*tick-at);
                if(gap<14)cost+=(14-gap)*(10-tick)*5;
            }
        }
        if(cost<best){dest=pos;best=cost;}
    }
    return dest;
}
let clears=0, held=0, previous=-1, last=0;
const draws=[0,0,0,0], frames=[0,0,0,0];
// Keep the original time limit for acceptance. A longer diagnostic
// replay lets us distinguish a slow campaign from a stalled wave.
const limit=process.argv.includes('--long')?75000:45000;
for(let n=-200;n<limit;n++){
    let key=n===-105?16:0;
    if(n>0 && !get('lives'))throw Error('lost '+[n,get('level'),get('sequence')]);
    const lv=get('level');
    if(n>=0){
        if(shield && get('grace')<6)ram[symbols.grace]=10;
        let target=72;
        if(get('boss')){
            const boss=get('boss');
            let closest=999;
            for(let k=0;k<get('pieces');k++){
                const pos=symbols.targets+18*(boss-1)+2*k;
                if(!ram[symbols.armor+k])continue;
                let dx=Math.abs(ram[pos]-8-get('px'));
                if(dx<closest){target=ram[pos]-8;closest=dx;}
            }
        }else{
            for(let k=0;k<4;k++){
                const p=symbols.foe+8*k;
                if(ram[p+3] && !ram[p+4] && ram[p+1]<62){target=ram[p];break;}
            }
        }
        if(dodge && get('grace')<6)target=evade(target);
        if(get('px')<target-2)key=1;
        if(get('px')>target+2)key=2;
        if(get('cleared')){
            if(!held++){
                console.log({rom:process.argv[2],shield,dodge,n,lv,sequence:get('sequence'),boss:get('boss'),lives:get('lives'),hits:get('hits'),fps:60*draws[lv]/frames[lv]});
                if(++clears===4)break;
            }
            key=held===12?16:0;
        }else held=0;
        if(get('draws')!==last){draws[lv]++;last=get('draws');}
        if(!get('cleared'))frames[lv]++;
    }
    cpu.inReg=255^key;
    for(let i=0;i<104200;i++){
        cpu.tick();
        if(dir)vga.tick();
    }
    let tag=get('title')?99:lv*10+get('boss');
    if(dir && tag!==previous && ((tag===99&&n===-120)||(!get('boss')&&get('sequence')===3)||(get('boss')&&get('spawn')===13))){
        screenshot(join(dir,tag+'.png'));previous=tag;
    }
    if(n>=0 && n%4000===0)console.log(n,lv,get('sequence'),get('boss'),get('px'),get('pieces'));
}
assert.equal(clears,4);
