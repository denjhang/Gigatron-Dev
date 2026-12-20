// Compare the derived contact samples, then listen to the actual OUTX port
// in the three live rallies. Do not normalize individual hits in the WAV.
import assert from 'node:assert/strict';
import {readFileSync,writeFileSync} from 'node:fs';
import {cpu,v,dir,vars} from './volleyball-boot.mjs';

const [waves,clips]=JSON.parse(readFileSync(dir+'impacts.json'));
const [original,sequence]=JSON.parse(readFileSync(dir+'sound.json'));
assert(!('demoFX' in vars || 'replayStep' in vars));
const rms=a=>{
    const mean=a.reduce((s,x)=>s+x,0)/a.length;
    return Math.sqrt(a.reduce((s,x)=>s+(x-mean)**2,0)/a.length);
};
const classes=['serve','pass','return','spike'];
function checkLevels(levels){
    for(let i=0;i<levels.length;i++) {
        if(i===3 || !(i%4))continue;
        assert(levels[i]>levels[i-1],'expected stronger attack at '+i);
    }
}
const levels=clips.map(clip=>rms(clip.slice(0,2).flatMap(id=>waves[id-1])));
checkLevels(levels);
assert(levels[7]<levels[8] && levels[11]<levels[12]);
for(const [start,end] of [[1925,1937],[1960,2039]]){
    for(const i of sequence.slice(start-1550,end-1550))if(i)
        assert(waves.some(w=>w.every((n,j)=>n===original[i-1][j])));
}

const hits=[],out=[],levelsSeen=new Map();
let last=0,line=0,prevId=0,prevAge=0,prevStamp=0,priorFall=0,active=false;
for(let t=0;t<2100*104200;t++){
    cpu.tick();
    const val=cpu.out,fall=last&~val;
    last=val;
    if(fall&128)line=0;
    if(!(fall&64))continue;
    if(v('stamp')!==prevStamp){
        prevStamp=v('stamp');
        if(v('scene')===4){
            if(v('age')===0){
                const index=v('impact'),kind=index>>2;
                const span=Math.abs(v('tx')-v('bx'))+Math.abs(v('ty')-v('by'));
                const [near,far]=[[98,117],[20,35],[50,74],[50,74]][kind];
                const power=Number(span>=near)+Number(span>=far);
                const fast=kind!==0 && priorFall+1>=(kind===3?9:10);
                assert.equal(index%4,power+Number(fast));
                assert.equal(v('dropBoost'),[power,power>>1,power,3+power][kind]);
                assert.equal(v('bz'),(kind===3?42:24)+3*v('dropBoost'));
            } else if(prevAge+1===v('age') && v('age')+2===v('flight')){
                assert.equal(v('down'),priorFall+1+v('dropBoost'));
            }
            priorFall=v('down');
            prevAge=v('age');
        }
    }
    if(++line===120){
        const id=v('ticks',7);
        const index=clips.findIndex(clip=>clip[0]===id);
        if(v('scene')===3)active=true;
        if(index>=0 && id!==prevId){
            assert.equal(index,v('impact'));
            hits.push({index,start:out.length-120});
        }
        prevId=id;
        if(hits.length===36 && v('scene')===5)break;
    }
    if(active)out.push(cpu.outx);
}
assert.equal(hits.length,36);
for(const {index,start} of hits){
    const signal=out.slice(start,start+521*2);
    assert.equal(signal.length,1042);
    const group=levelsSeen.get(index)??[];
    group.push(rms(signal));
    levelsSeen.set(index,group);
}
for(const [n,name] of classes.entries()){
    const records=[...levelsSeen].filter(([k])=>(k>>2)===n).sort(([a],[b])=>a-b);
    console.log(name,records.map(([i,values])=>[i%4,values.length,+Math.min(...values).toFixed(2),+Math.max(...values).toFixed(2)]));
    if(n===1 || n===3) assert(records.length>=2);
    for(let i=1;i<records.length;i++)
        assert(Math.min(...records[i][1])>Math.max(...records[i-1][1]),name+' volume order');
}
// One short example of each observed intensity in increasing order, at
// the original 31,250 HSYNC samples/s and a common playback gain.
const pcm=[];
for(const index of [...levelsSeen.keys()].sort((a,b)=>a-b)){
    const {start}=hits.find(h=>h.index===index);
    const clip=out.slice(start-120,start+521*7);
    const bias=clip.at(-1);
    for(const sample of clip)pcm.push((sample-bias)*120);
    pcm.push(...Array(9000).fill(0));
}
const wav=Buffer.alloc(44+pcm.length*2);
wav.write('RIFF');wav.writeUInt32LE(wav.length-8,4);wav.write('WAVEfmt ',8);
wav.writeUInt32LE(16,16);wav.writeUInt16LE(1,20);wav.writeUInt16LE(1,22);
wav.writeUInt32LE(31250,24);wav.writeUInt32LE(62500,28);
wav.writeUInt16LE(2,32);wav.writeUInt16LE(16,34);
wav.write('data',36);wav.writeUInt32LE(pcm.length*2,40);
pcm.forEach((sample,i)=>wav.writeInt16LE(sample,44+2*i));
writeFileSync(dir+'impacts.wav',wav);
