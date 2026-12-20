// Verify the centered Mode 2 scan schedule independently of game logic.
import assert from 'node:assert/strict';
import {Gigatron} from '../../emulator/runjs/resources/gigatron.js';
import {findSysExec,loadGt1} from '../../emulator/runjs/resources/gt1.js';
import {loadExperiment} from './blit-test.mjs';

function probe(name,window){
    const cpu=new Gigatron({ramAddressWidth:17}),r=cpu.ram,rom=loadExperiment(name);
    r.fill(0);
    for(let i=0;i<cpu.rom.length;i++)cpu.rom[i]=rom.readUInt16BE(i*2);
    const exec=findSysExec(cpu);
    let boots=0;
    for(let i=0;i<cpu.hz&&boots<2;i++){
        cpu.tick();
        if(cpu.pc===0xaf||cpu.nextpc===exec)boots++;
    }
    assert.equal(boots,2);
    const code=[0x59,2,0xb1,0x22,11,0,0xb4,231,0x59,255,0x5e,44,0x59,window?251:10,0x5e,11,0x90,14];
    loadGt1(cpu,new DataView(Uint8Array.of(6,0,code.length,...code,0,6,0).buffer));
    for(let ch=1;ch<=4;ch++)r.set([ch*7,ch-1,50+ch,2+ch,0,0],256*ch+250);
    const expected=new Uint8Array(120*160);
    for(let y=0,dx=0;y<120;y++){
        const page=127-y;
        r[256+2*y]=page;
        r[257+2*y]=(y*13)&255;
        dx=(dx+y*13)&255;
        for(let x=0;x<256;x++){
            const color=(y*37+x*19)%63+1;
            r[page*256+((dx+x)&255)]=color;
            if(x<160)expected[y*160+x]=color;
        }
    }
    let frame=0,line=-1,col=0,h=-1,v=-1,count=0;
    const samples=[];
    for(let t=0;t<15*104200;t++){
        const prev=cpu.out;
        cpu.tick();
        const pins=cpu.out,fall=prev&~pins;
        if(fall&128){
            if(v>=0)assert.equal(t-v,104200,'VSYNC');
            v=t;line=-1;
            if(++frame===13)break;
        }
        if(fall&64){
            if(h>=0)assert.equal(t-h,200,'HSYNC '+[frame,line,cpu.pc.toString(16)]);
            h=t;line++;col=0;
        }
        if(~prev&pins&64){
            if(h>=0)assert.equal(t-h,24,'pulse');
            samples.push(cpu.outx);
        }
        if(frame>1&&line>=35&&line<515&&col>=36&&col<196){
            const y=(line-35)>>2,x=col-36;
            const black=((line-35)&1)||(window&&line!==35&&(x<16||x>=144));
            const color=black?0:expected[y*160+x];
            if((pins&63)!==color)assert.fail(JSON.stringify({frame,line,x,y,color,actual:pins&63,pc:cpu.pc.toString(16)}));
            count++;
        }
        col++;
    }
    assert.equal(count,11*480*160);
    assert(new Set(samples).size>8);
    console.log(name,window,count,'VGA samples',samples.length,'audio samples');
    return samples;
}
const baseline=probe('rows3',false);
assert.deepEqual(probe('window',false),baseline);
assert.deepEqual(probe('window',true),baseline);
assert.deepEqual(probe('runs',false),baseline);
assert.deepEqual(probe('runs',true),baseline);

// Replay the actual Select routine at its normal entry, including
// its branch delay slots, for all standard configurations.
const modes=[[10,10,10],[10,10,246],[246,10,246],[246,246,246]];
for(const name of ['rows3','window','runs']){
    const cpu=new Gigatron({ramAddressWidth:17}),rom=loadExperiment(name);
    for(let i=0;i<cpu.rom.length;i++)cpu.rom[i]=rom.readUInt16BE(2*i);
    for(const [i,mode] of [...modes,[246,251,246]].entries()){
        if(i===4&&name==='rows3')break;
        cpu.ram.set(mode,10);
        cpu.ram[17]=223;cpu.ram[5]=2;
        cpu.pc=0x1ce;cpu.nextpc=0x1cf;
        for(let n=0;n<14;n++)cpu.tick();
        assert.equal(cpu.pc,0x2ff);
        assert.equal(cpu.ram[17],255);
        assert.deepEqual([...cpu.ram.slice(10,13)],i===4?mode:modes[(i+1)%4]);
    }
}
