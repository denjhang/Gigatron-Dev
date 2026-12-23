// Save both actual machines. The GT is always booted from the stock ROM
// and plays the cliff using the serial input path with the demo disabled.
import {cpu,r,addr,map,spi,sha,rom} from './test_machine.mjs';
import {readFileSync as read,writeFileSync as write} from 'node:fs';
import {machine} from '../../build/karateka/web/machine.mjs';
import assert from 'node:assert/strict';
globalThis.window=globalThis;
const root='karateka/',out=root+'web/pair/gate-',src=root+'play-3/';
const pages=[3,245,1214,1230],snapshots=new Map();
const {times,start,key,keys}=JSON.parse(read(src+'run.json'));
const raw=read(src+'pages.hgr');
let flip=0,ap;
const a=machine({onPage(p,b,t){
    assert.equal(t+1,times[flip][0]);
    assert.ok(raw.subarray(flip*8192,(flip+1)*8192).equals(b));
    ap=p;flip++;
}});
a.bytes.set(read(src+'entry.ram').subarray(0,49152));
a.cpu.setState({...start,cycles:0});
if(key&128){a.io.keyDown(key&127);a.io.keyUp();}
let pos=0;
for(const page of pages){
    while(flip<page){
        if(pos<keys.length&&a.cpu.getCycles()>=keys[pos][0]){
            a.io.keyDown(keys[pos++][1]);a.io.keyUp();
        }
        a.cpu.step();
    }
    snapshots.set(page,{apple:a.cpu.getState(),mem:Buffer.from(a.bytes),ap});
}
const held=read(root+'native-inputs.bin'),route=read(root+'native-route.bin');
const [shown,ready,screen,entry,demo,zp]=['shown','ready','screen','tick','demo','zp'].map(addr);
const cuts=[[149,183],[204,221],[452,465]];
const first=Array.from({length:held.length},(_,j)=>j).find(j=>route[259*j]===2);
assert.equal(first,1955);
const want=new Map(pages.map(p=>[first+p-3-cuts.reduce((s,[lo,hi])=>s+(hi<p?hi-lo+1:0),0),p]));
let n=0,prev=-1,old=0,row=-1,x=0,scans=0,inputs=0,save;
const registers=obj=>Object.fromEntries(Object.entries(obj).filter(([,v])=>['boolean','number'].includes(typeof v)));
for(let t=1;t<25000*104200&&want.size;t++){
    if(t<=104200*246+1&&(t-1)%104200===0){
        const v=(t-1)/104200;
        if(v===100||v===240)cpu.inReg=127;
        if(v===106||v===246)cpu.inReg=255;
    }
    cpu.tick();
    const fall=old&~cpu.out;old=cpu.out;
    if(fall&128)row=-1;
    if(fall&64){x=0;if(++row===515)scans++;}
    x++;
    if(r[ready]===1&&r[screen]>=1&&r[screen]<=4&&inputs===n&&r[23]*256+r[22]===entry){
        if(want.has(n)){
            assert.equal(r[demo],0);
            const page=want.get(n),{mem,apple,ap}=snapshots.get(page);
            const data=Buffer.concat([mem,r,spi.buffer]);
            save={page,data,meta:{page,apple,ap,gt:registers(cpu),spi:registers(spi),old,row,x,scans,flips:n,prev,t,
                hash:map.sha256,sd:map.sd_sha256,rom:sha(rom),digest:sha(data)}};
        }
        cpu.inReg=255-(held[++inputs]||0);
    }
    if(prev!==r[shown]&&r[ready]===1){
        if(prev!==-1){
            if(save){
                const {page,data,meta}=save;
                assert.equal(want.get(n),page);
                for(const k of [96,97,98,111,112,113,114,127,182,183,72,80,82,144,145,167])
                    assert.equal(r[zp+k],data[k],page+' byte '+k);
                write(out+page+'.bin',data);
                write(out+page+'.json',JSON.stringify(meta));
                console.log('saved',page,'commit',n+1,'scan',scans,'tick',t);
                save=null;want.delete(n);
            }
            n++;
        }
        prev=r[shown];
    }
}
assert.equal(want.size,0);
