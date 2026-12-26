// Stock ROM, ordinary controller port. Add held Right to close attacks
// without changing ANY pose, AI state, health, or animation timer.
import {cpu,r,addr} from './test_machine.mjs'
import {readFileSync as read} from 'node:fs'
import assert from 'node:assert/strict'
const pad=read('karateka/resident-pad.bin')
const [shown,z,demo,room,state,stage,enc,screen]=['shown','zp','demo','room','state','stage','encounter','screen'].map(addr)
// At tick entry the pad has been sampled. The serial port now
// prepares the following tick, using its pre-action gap.
const ref=read('karateka/ram-test/controller.bin')
assert.equal(ref.length,17*pad.length)
const tick=addr('tick')
let sent=0
let n=0,held=0,hits=0,last=0
const defeated=new Set()
// Button presses must be relative to the game, not to the compressed loader.
let boot=0
while((r[23]!==2 || r[22]!==254) && ++boot<1200*104200)cpu.tick()
assert.ok(boot<1200*104200,'GT1 bootstrap did not reach $0200')
for(let v=0;v<32000&&r[stage]!==3;v++){
  if(v===100||v===240)cpu.inReg=127
  if(v===106||v===246)cpu.inReg=255
  for(let j=0;j<104200;j++){
    cpu.tick()
    if(sent===n && r[screen]>=1&&r[screen]<=4 && (r[23]*256+r[22])===tick){
      let mask=pad[++sent]
      // The lesson encodes a latched Apple run. A physical controller
      // now needs an explicit hold between the start and the brake.
      if(!mask && r[z+111] && r[z+105]===1)mask=1
      const base=(sent-1)*17
      if(ref[base]===2 && ref[base+2]===0 && ref[base+8]-ref[base+5]<=8 &&
         ref[base+3]<34 && [64,68,72,128,132,136].includes(mask)){
        mask|=1
        held++
      }
      cpu.inReg=255-mask
    }
    if(r[shown]===last)continue
    last=r[shown]
    n++
    const a=(n-1)*17
    assert.deepEqual([r[stage],r[enc],r[state],r[z+96],r[z+97],r[z+98],r[z+112],r[z+113],r[z+114]],
      [...ref.subarray(a,a+9)],'pose at '+n)
    assert.equal(r[demo],0,'demo took over at '+n)
    assert.ok([0,4].includes(r[z+64]),'damage at '+n)
    if(r[stage]===2 && r[z+65])hits++
    if(r[stage]===2&&r[state]===1&&!r[z+183])defeated.add(r[enc])
    if(n%250===0)console.log(n,'scene',r[screen],r[room],'guard',r[enc],held,hits)
  }
}
assert.equal(r[stage],3)
assert(held>10)
assert.deepEqual([...defeated],[7,8,9,10,11])
console.log('Manual input, held Right + attack',held,'indoor contacts',hits,'guards defeated',[...defeated])
