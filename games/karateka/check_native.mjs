import assert from 'node:assert/strict';
import {readFileSync as read, writeFileSync as write} from 'node:fs';
import {cpu,r,addr,map,sha,rom,gt,png,frame} from './test_machine.mjs';
const [shown,screen,stage,ready,zp,late,demo,unknown,encounter]=['shown','screen','stage','ready','zp','late','demo','unknown','encounter'].map(addr);
const scratch=map.fragments.find(f=>f.name==='working')?.start;
const field=j=>scratch!==undefined&&j>=32&&j<48?scratch+j-32:zp+j;
let prev=0,start=0,frames=0,last=0,max=0;
const gaps={},calls={};
const tune=addr('tune'),playing=addr('playing');
const {tracks,refs}=JSON.parse(read('karateka/gt-audio.json'));
const music=[],expectedMusic=[];
for(let scene=0;scene<6;scene++){
    const {events}=JSON.parse(read('karateka/play-'+scene+'/run.json'));
    for(const e of events)if(e[2]===0xd00){
        const ptr=e[13].toString(16).padStart(4,'0');
        expectedMusic.push(refs['music-'+(scene===1?0:scene)+'-'+ptr]);
    }
}
// The Apple run ends after re-entering the final loop. GT returns to title.
assert.equal(expectedMusic.pop(),15);
const style=addr('style'),visible=addr('guardVisible');
const atlas=read('karateka/native-poses.bin'),poses=new Map();
for(const [i,key] of JSON.parse(read('karateka/native-poses.json')).meta.entries()){
    const ink=[];
    for(let p=160*58;p<160*102;p++){
        const value=atlas[i*19200+p];
        if(value)ink.push([p%160,Math.floor(p/160),value]);
    }
    poses.set(key.join(','),ink);
}
let heroPixels=0,guardPixels=0;
function checkFighters(tick){
    const p=r[zp+0x62],g=r[zp+0x72],s=r[state];
    const clamp=x=>Math.max(-48,Math.min(44,x));
    const duel=r[visible]&&![3,4,5,8].includes(s);
    const offset=s===3||s===4?clamp(100-p*5):s===5||s===8?26:
        r[screen]===4&&r[zp+0x44]===6?clamp(90-p*5):
        duel?Math.min(26,Math.max(0,Math.floor((g-p-5)*14/5))):clamp(80-p*5);
    const hero=poses.get([0,r[zp+0x60],r[zp+0x61]].join(','));
    assert(hero,'missing player pose at '+tick);
    let right=0;
    for(const [x,y,color] of hero){
        const col=x-offset;
        assert.equal(r[256*r[256+2*y]+col],color,'player '+[tick,col,y]);
        if(col>right)right=col;
        heroPixels++;
    }
    if(duel){
        const guard=poses.get([r[style],r[zp+0x70],r[zp+0x71]].join(','));
        assert(guard,'missing opponent pose at '+tick);
        // The player is composited last, with up to 3 padding pixels
        // and the unused portion of the fixed-width cache tile.
        for(const [x,y,color] of guard){
            const col=x+offset;
            if(col<=Math.max(right+3,105-offset))continue;
            assert.equal(r[256*r[256+2*y]+col],color,'guard '+[tick,col,y]);
            guardPixels++;
        }
    }
}
const counts=Array(40).fill(0);
const levels=tracks.map(t=>{
    const a=[];
    let j=0;
    for(const b of read('karateka/'+t.name+(process.argv.includes('--card')?'/cartridge.pcm':'/gt.pcm'))){
        if(j++%521===195)continue;
        const length=a.length%521===256?5:4;
        for(let u=0;u<length;u++)a.push(192+b);
    }
    return Uint8Array.from(a);
});
let bad=0,slot=-1,n=0,pcm=null,pos=0,recording=false,out=0,lines=0,ending=false;

const manual=process.argv.includes('--manual');
const controls=manual?read('karateka/native-inputs.bin'):null;
const entry=addr('tick'),mask=addr('mask');
let inputs=0,misses=0;
const route=read('karateka/native-route.bin'),state=addr('state');
const reference=new Map([[0,'native-title'],[2,'cut-2-7'],[8,'cut-3-0'],[9,'cut-3-1'],[10,'cut-4-5'],[12,'cut-5-1100'],[13,'cut-5-1105'],[15,'native-ending'],[38,'cut-2-193'],[39,'cut-3-162']]);
let idle=0,end=0,elapsed=0,active=0,intervals=0,paused=false;
let mismatch=false,oldState=-1,oldScreen=-1,first=0;
const names=[];
for(const f of map.fragments)for(let j=0;j<f.end-f.start;j++)names[f.start+j]=f.name;
for(let v=0;v<+(process.argv[2]||740);v++){
    if(v===1000)assert(frames>0,'start timed out');
    if(manual&&start){
        if(v===start+250)cpu.inReg=254;
        if(v===start+254)cpu.inReg=255;
        if(!inputs&&r[screen]===1)cpu.inReg=255-controls[0];
    }
    if(start&&!idle&&r[demo]){idle=v-start-1;console.log('title idle',idle);}
    for(let i=0;i<104200;i++){
        cpu.tick();
        if(manual&&inputs===frames&&r[ready]&&r[screen]>=1&&r[screen]<=4&&
           r[23]*256+r[22]===entry){
            assert.equal(r[mask],controls[inputs],'serial input '+inputs);
            cpu.inReg=255-(controls[++inputs]||0);
        }
        if(r[playing]&&r[0x1fd]===4){
            if(!pcm){
                if(r[playing]===1)paused=true;
                if(r[tune]<16||r[tune]>=37)music.push(r[tune]);
                if(reference.has(r[tune])){
                    const name=reference.get(r[tune]);
                    png(frame(),'karateka/test-'+name+'.png');
                    assert(frame().equals(read('karateka/'+name+'.bin')),name);
                }
                pcm=levels[r[tune]];pos=0;slot=-1;n=0;recording=false;counts[r[tune]]++;
            }
            const k=r[0x1ff]>>2;
            if(k!==slot){n++;slot=k;}
            if(n===(r[playing]===2?2:65)&&(cpu.pc===0x2d8||cpu.pc===0x19b))recording=true;
            if(recording&&(cpu.out&~out&64)&&pos<pcm.length){
                if(cpu.outx!==pcm[pos]&&++bad<=8)console.log('dac',frames,r[tune],pos,pcm[pos],cpu.outx);
                lines++;pos++;
            }
            out=cpu.out;
        }else if(pcm){
            if(pos!==pcm.length&&++bad<8)console.log('short',frames,r[tune],pos,pcm.length);
            pcm=null;
        }
        if(r[shown]!==prev&&r[ready]&&r[screen]>0&&r[screen]<=4&&!mismatch){
            assert.equal(r[demo],manual?0:1);
            if(manual)assert.equal(inputs,frames+1);
            const expected=route.subarray(259*frames+3,259*frames+259);
            for(let j=0;j<256;j++)if(r[field(j)]!==expected[j]){
                console.log('mismatch',frames,j.toString(16),r[field(j)],expected[j]);mismatch=true;break;
            }
            assert.deepEqual([r[stage],r[encounter],r[state]],Array.from(route.subarray(259*frames,259*frames+3)));
            for(let j=0;j<24;j++){
                for(const [start,delta,hp,color] of [[2,3,0xb6,7],[156,-3,0xb7,56]]){
                    const x=start+j*delta;
                    const c=j<r[zp+hp]?color:0;
                    assert.equal(r[0x7d00+x],c,'health bar at frame '+frames);
                    assert.equal(r[0x7e01+x],c);
                    assert.equal(r[0x7f00+x],c);
                }
            }
            checkFighters(frames);
            if(r[late]!==misses){misses=r[late];console.log('late',v,frames+1,r[state],r[zp+96],r[zp+112]);}
            prev=r[shown];
            const gap=v-last;
            if(last){
                gaps[gap]=(gaps[gap]||0)+1;
                if(!paused){active+=gap;intervals++;}
            }
            paused=false;last=v;frames++;
            if(!first)first=v;
            elapsed=v-first;
            if(oldState!==r[state]||oldScreen!==r[screen]||frames%500===0||[4110,4180,4380,5290,5746,5773,5789].includes(frames)){
                oldScreen=r[screen];oldState=r[state];
                console.log(v,frames,r[screen],r[stage],r[encounter],r[demo],r[late],r[unknown],
                    ...[0x60,0x61,0x62,0x70,0x71,0x72,0xb6,0xb7].map(x=>r[zp+x]));
                png(frame(),'karateka/test-'+frames+'.png');
            }
        }
        if(frames>5&&!(i&63)){
            const name=names[r[23]*256+((r[22]+2)&255)]||'?';
            calls[name]=(calls[name]||0)+64;
        }
    }
    if(!r[ready])continue;
    if(r[screen]===6&&!ending){ending=true;png(frame(),'karateka/test-ending.png');}
    if(ending&&!r[screen]){end=v;console.log('end',v);break;}
    if(!start){
        start=v;
        png(frame(),'karateka/test-title.png');
        console.log('title',v,frame().equals(read('karateka/native-title.bin')));
    }

}
console.log(Object.entries(calls).map(([k,n])=>[k,Math.round(n/(frames-5))]).sort((a,b)=>b[1]-a[1]).slice(0,20))
console.log('frames',frames,gaps,'vPC',r[23].toString(16),r[22].toString(16),'bank',cpu.bank);
console.log('audio',lines,bad,'triggers',counts.join(','));
if(+process.argv[2]>=40000){
    assert.equal(frames*259,route.length);
    assert.deepEqual(music,expectedMusic);
    assert.equal(counts[4],17);
    for(const id of reference.keys())assert(counts[id]>0,'missing cue '+id);
    assert.equal(counts[36],3);
    assert.equal(misses,0);
    assert(ending&&end&&!mismatch);
    const hz=6250000/104200;
    const report={sha256:sha(gt),rom:sha(rom),frames,first,idle,elapsed,end,gaps,music,heroPixels,guardPixels,late:r[late],lines,bad,counts,
        active,intervals,activeFPS:intervals*hz/active,overallFPS:(frames-1)*hz/elapsed};
    console.log('fps',report.activeFPS,report.overallFPS,'late',r[late]);
    if(!manual)assert(idle>=299&&idle<=301);
    write(manual?'karateka/serial-result.json':'karateka/native-result.json',JSON.stringify(report,null,2));
    assert.equal(bad,0);
    assert.equal(r[unknown],0);
}
