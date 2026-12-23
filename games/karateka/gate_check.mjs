// Fork the original and GT at the same interactive page, then supply
// new inputs on both controllers. Never reseed the fighters or the AI.
import {cpu,r,addr,map,spi,sha,rom} from './test_machine.mjs';
import {readFileSync as read,writeFileSync as write} from 'node:fs';
import assert from 'node:assert/strict';
import {machine} from '../../build/karateka/web/machine.mjs';
globalThis.window=globalThis;
const root='karateka/web/pair/';
const [shown,ready,entry,zp,demo]=['shown','ready','tick','zp','demo'].map(addr);
const fields=[96,97,98,111,112,113,114,127,182,183,72,80,81,82,83,93,94,144,145,146,147,148,149,150,164,167,168,169,170];
const buttons={R:[21,1],L:[8,2],T:[32,192],Q:[81,72],Z:[90,68],W:[87,136],S:[83,128],X:[88,132],A:[65,64],'.':[0,0]};
const result=[],appleSound=[],gtSound=[];
const [playing,tune]=['playing','tune'].map(addr);
const refs=JSON.parse(read('karateka/gt-audio.json')).refs;
function check(page,commands,tag){
    const stem=root+'gate-'+page;
    const m=JSON.parse(read(stem+'.json')),data=read(stem+'.bin');
    assert.deepEqual([map.sha256,map.sd_sha256,sha(rom),sha(data)],[m.hash,m.sd,m.rom,m.digest]);
    let count=0,prev=m.prev;
    const a=machine({onPage(){count++}});
    a.bytes.set(data.subarray(0,49152));a.cpu.setState(m.apple);
    Object.assign(cpu,m.gt);Object.assign(spi,m.spi);
    r.set(data.subarray(49152,49152+r.length));spi.buffer.set(data.subarray(49152+r.length));
    function stepApple(){
        const pc=a.cpu.getPC();
        if(tag==='crush'){
            if(pc===0xd00)appleSound.push([page+count,refs['music-3-'+(a.bytes[247]+256*a.bytes[248]).toString(16)]]);
            if(pc>=0xc40&&pc<=0xc52&&(pc-0xc40)%3===0)appleSound.push([page+count,16+(pc-0xc40)/3]);
            assert.notEqual(pc,0xdc0,'unexpected voice during gate crush');
        }
        a.cpu.step();
    }
    function advanceGT(queued,initial){
        let sent=initial;
        if(sent)cpu.inReg=255-queued;
        for(let k=0;k<12000000;k++){
            const old=r[playing];
            cpu.tick();
            if(tag==='crush'&&!old&&r[playing])gtSound.push([page+count-(initial||r[playing]===2?0:1),r[tune]]);
            if(!sent&&r[ready]&&r[23]*256+r[22]===entry){
                cpu.inReg=255-queued;sent=true;
            }
            if(r[ready]&&prev!==r[shown]){
                prev=r[shown];assert.ok(sent);assert.equal(r[demo],0);
                return;
            }
        }
        throw Error('No GT action at '+(page+count));
    }
    for(let i=0;i<=commands.length;i++){
        if(i){
            const [key]=buttons[commands[i-1]];
            if(key)a.io.keyDown(key);
            const stop=a.cpu.getCycles()+2000000;
            while(count<i&&a.cpu.getCycles()<stop)stepApple();
            a.io.tick();a.io.keyUp();
            assert.equal(count,i);
        }
        const next=buttons[commands[i]||'.'][1];
        advanceGT(next,i===0);
        const apple=fields.map(k=>a.bytes[k]),gt=fields.map(k=>r[zp+k]);
        const errors=fields.flatMap((k,j)=>apple[j]===gt[j]?[]:[k.toString(16)+':'+apple[j]+'/'+gt[j]]);
        assert.deepEqual(errors,[],tag+' page '+(page+i)+' '+errors.join(' '));
        result.push({tag,page:page+i,button:commands[i-1]||null,apple,gt});
    }
    if(tag==='crush'){
        // The music begins after the last page, with the gate fully raised.
        const stop=a.cpu.getCycles()+500000;
        while(appleSound.length<2&&a.cpu.getCycles()<stop)stepApple();
        for(let k=0;k<1000000&&!r[playing];k++)cpu.tick();
        assert.equal(r[playing],1);
        gtSound.push([page+count,r[tune]]);
        assert.deepEqual(appleSound,[[1233,17],[1297,37]]);
        assert.deepEqual(gtSound,appleSound);
        console.log('crush cues',gtSound);
    }
    console.log(tag,page,count+' inputs,',fields.length,'fields matched per page');
}
check(3,'RRRRRRQLX','entrance');
check(245,'RRRRRRXXXX','dive');
check(1214,'RRRRRLLLLLSSSS','approach');
check(1230,'R'.repeat(67),'crush');
write(root+'gate-manual.json',JSON.stringify({hash:map.sha256,fields,result,appleSound,gtSound}));
