import assert from 'node:assert/strict';
import {readFileSync as read, writeFileSync as write} from 'node:fs';
import {cpu,r,addr} from './test_machine.mjs';
const tracks=JSON.parse(read('karateka/gt-audio.json')).tracks;

const tune=addr('tune');
let active=false,k=-1,n=0,lines=0,desired,levels,actual,recording=false,output=0;
let no=-1,bad=0,dac=0,total=0,done=0;
function begin(){
    active=true;n=0;k=-1;no=r[tune];lines=0;recording=false;
    desired=read('karateka/'+tracks[no].name+(process.argv.includes('--card')?'/cartridge.pcm':'/gt.pcm'));
    const samples=[];
    for(let j=0;j<desired.length;j++){
        if(j%521===195)continue;
        const count=samples.length%521===256?5:4;
        for(let c=0;c<count;c++)samples.push(desired[j]+192);
    }
    levels=Buffer.from(samples);actual=Buffer.alloc(levels.length);
    assert.equal(levels.length,tracks[no].lines);
}
for(let i=0;i<850000000;i++){
    cpu.tick();
    const rise=~output&cpu.out;output=cpu.out;
    if(r[0x1fd]!==4){
        if(active){
            console.log(no,tracks[no].name,n-64,desired.length,lines,levels.length,'errors',bad,dac);
            if(n-64<desired.length||lines!==levels.length)bad++;
            if(process.argv.includes('--card') && !bad && !dac && lines===levels.length)
                write('karateka/'+tracks[no].name+'/cartridge.outx',actual);
            total+=lines;
            done++;active=false;
            if(done===40||process.argv.includes('--single'))break;
        }
        continue;
    }
    if(!active)begin();
    const slot=r[0x1ff]>>2;
    if(slot!==k){
        k=slot;
        const j=n++-64;
        if(j>=0&&j<desired.length&&r[0x700+4*k]!==desired[j]&&++bad<=5)
            console.log('bad slot',no,j,desired[j],r[0x700+4*k]);
    }
    if(n===65&&(cpu.pc===0x2d8||cpu.pc===0x19b))recording=true;
    if(recording&&(rise&64)&&lines<levels.length){
        actual[lines]=cpu.outx;
        if(cpu.outx!==levels[lines]&&++dac<=5)console.log('bad DAC',no,lines,levels[lines],cpu.outx);
        lines++;
    }
    if(n>desired.length+4096)throw new Error('stream stalled at '+no);
}
console.log({done,total,bad,dac});
assert.equal(done,process.argv.includes('--single')?1:40);
assert.equal(bad,0);
assert.equal(dac,0);
