// Exercise the stock 128K7S8 controller input. Fork only at the first
// playable cliff frame, before the five-second attract timer runs.
import assert from 'node:assert/strict'
import {cpu,r,addr,frame,png} from './test_machine.mjs'
const [z,screen,opening,shown,ready,demo,state,room,encounter,stage]=
    ['zp','screen','opening','shown','ready','demo','state','room','encounter','stage'].map(addr)
const hp=()=>r[z+182]
function refresh(mask=0){
    cpu.inReg=255-mask
    for(let i=0;i<104200;i++)cpu.tick()
}
function until(done,mask=0){
    for(let i=0;i<7000;i++){
        if(done())return
        refresh(mask)
    }
    assert.fail('did not reach the next playable frame')
}
until(()=>r[screen]===15&&r[ready]&&r[opening]===6&&!r[opening+1])
for(let i=0;i<6;i++)refresh(128)
until(()=>r[screen]===15&&r[ready]&&r[opening]>6)
for(let i=0;i<6;i++)refresh(128)
until(()=>r[screen]===1&&r[ready]&&r[shown]===1)
const snapshot=Object.fromEntries(Object.entries(cpu).map(([k,v])=>[k,k==='ram'?v.slice():v]))
function play(name,keys,actions){
    for(const [k,v] of Object.entries(snapshot)){
        if(k==='ram')r.set(v)
        else cpu[k]=v
    }
    let scans=0,parked=0,braked=false,guard=false,auto=false,manual=false
    while(r[shown]<=actions){
        assert(++scans<2000)
        const n=r[shown]-1
        refresh(keys(n))
        assert.deepEqual([r[screen],r[stage],r[encounter],r[state]],[1,1,0,0],name+' at '+n)
        assert.equal(hp(),14,name+' lost health at '+n)
        const pixels=frame()
        assert(pixels[20*160+80]&&pixels[100*160+80],name+' blank scan '+scans)
        if(!r[ready])parked++
        if(r[demo])auto=true
        else if(auto)manual=true
        if(r[z+96]===41)braked=true
        if(!r[z+111]&&r[z+96]===6)guard=true
    }
    assert(braked,name+' missed the stopping pose')
    assert.equal(r[demo],0)
    if(name==='release'){
        assert.equal(r[z+96],7)
        assert.equal(r[z+105],0)
        assert(r[z+114]-r[z+98]>=12)
    }else{
        assert(guard&&parked>0)
        assert.equal(r[room],16)
        assert.equal(r[z+111],0)
        // The actor buffer's five bottom rows once replaced the railing.
        assert.equal(frame()[51*160+90],0)
        if(name==='takeover')assert(auto&&manual)
    }
    png(frame(),'karateka/right-'+name+'.png')
    console.log(name,{scans,parked,gap:r[z+114]-r[z+98],hp:hp(),auto,manual})
}
play('held',()=>1,32)
play('release',n=>n<12?1:0,28)
play('takeover',n=>n<8?0:1,32)
