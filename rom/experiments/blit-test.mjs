import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import {createHash} from 'node:crypto';
import {ROM_SCROLL,ROM_ROWS3,ROM_RUNS,ROM_UNPACK,ROM_PAIRS,ROM_PLACE,ROM_COMPACT} from '../../emulator/runjs/resources/profile.js';

const hashes={
    compact:ROM_COMPACT,
    place:ROM_PLACE,
    pairs:ROM_PAIRS,
    unpack:ROM_UNPACK,
    runs:ROM_RUNS,
    sustain:'e806372216a7f69d0ee3af8205ac8e044619e532d70f37b12f4ae2dd0047a8d6',
    scroll:ROM_SCROLL,
    rows3:ROM_ROWS3,
    window:'82c34c67b62e1a35933453c4c8b6de5c00760c8a1ab5206c4c2dee1e4678b3cb',
    tones:'cb063c1cbc3ef5c9156a24ffc66201c86ddf7e9133c8c68a1d2401ffc44da254',
    tiles:'527fd209c57b9bded9c99d05af39d26b53e30bae1afccbd051c97294c8012449',
    rim:'cb93d8f7a2c4fdf65753d5b9660010cdacd9f42d6fafd72fa8a0f6ead707217a',
    lb4:'1bd2f582047ee24e9100f3b0fa1d79376a43ba9049f6d275735f9a417328e0fc',
    lb8:'2532664663e68996085e3e05382c0b5dd18ea63f6853730371039b551c17f3f8',
    lbmid:'ced33a64f71647fb35521a0598bfbff9d05f9382a625c68558240343e04fd7f2',
    mid:'d9a206d3453435672a3573ccf4c82c095772edb31b950a2b7941b8d78abf829c',
    column:'d29cd8dd22eb68d55760520f43c55af2501347017c6ea163e0f290c59425b56c',
    wide:'e7d44b341e868d241dc0b146af0d67db3fed4327ae12a97506b7b7e7619366e1',
};

export function loadExperiment(name){
    assert(Object.hasOwn(hashes,name),'unknown experimental ROM');
    const data=readFileSync(new URL('../../build/rom-lab/'+name+'.rom',import.meta.url));
    assert.equal(createHash('sha256').update(data).digest('hex'),hashes[name]);
    return data;
}

export function compare(cpu,custom){
    // Run inside the stock test after loading the GT1. Snapshot a real BLIT entry.
    let waitEntry=104200*600;
    while(--waitEntry && !(cpu.pc===0x1748 && cpu.nextpc===0x1749))cpu.tick();
    assert(waitEntry);
    const r=cpu.ram;
    const initial={...cpu},ram=r.slice(),stock=cpu.rom.slice();
    const candidate=stock.map((_,i)=>custom.readUInt16BE(2*i));
    const p=0x2000,size=0x5000;
    const data=Uint8Array.from({length:size},(_,i)=>(i*57+(i>>8)*19+(i>>4))&255);
    let total=0;
    const costs={};
    for (const w of [1,2,3,4,5,6,7,8,9,10,11,12,13,14,15,16,32]){
        const cycles=[0,0];
        for (const h of [1,2,8,16,24,32])for(const x of [0,43,254,255]){
            for(const [dx,dy] of [[0,0],[1,0],[-1,0],[0,1],[0,-1],[127,4],[3,-3],[128,0],[0,32]]){
                const y=12,tx=(x+dx)&255,ty=y+dy;
                const want=data.slice();
                for(let j=0;j<h;j++)for(let i=0;i<w;i++)
                    want[(ty+j)*256+((tx+i)&255)]=data[(y+j)*256+((x+i)&255)];
                let expected;
                for(const [k,rom] of [stock,candidate].entries()){
                    Object.assign(cpu,initial,{rom});r.set(ram);r.set(data,p);
                    r.set([tx,ty+(p>>8),x,y+(p>>8)],0x88);
                    r.set([w,h],24);
                    let last=-1,n=0;
                    while(cpu.pc!==0x307){
                        const out=cpu.out;
                        cpu.tick();
                        if((out&~cpu.out)&64){
                            if(last>=0)assert.equal(n-last,200,'HSync '+[w,h,x,dx,dy,k,n,last]);
                            last=n;
                        }
                        if(++n>200000)throw Error('stuck '+[w,h,x,dx,dy,k]);
                    }
                    cycles[k]+=n;
                    const got=r.slice(p,p+size);
                    if(!k)expected=got;
                    else if(Buffer.compare(got,expected))throw Error('stock mismatch '+[w,h,x,dx,dy]);
                    if(w<=2&&Buffer.compare(got,want))throw Error('memmove mismatch '+[w,h,x,dx,dy,k]);
                    assert.deepEqual([...r.slice(136,140)],[tx,ty+(p>>8),x,y+(p>>8)]);
                    assert.deepEqual([...r.slice(24,26)],[w,h]);
                }
                total++;
            }
        }
        costs[w]=cycles;
    }
    console.log('cases',total,JSON.stringify(costs));
}
