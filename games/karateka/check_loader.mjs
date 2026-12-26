// Boot through the ROM menu and its real serial receiver. Do not call loadGt1,
// set the PC, write game bytes into RAM, or attach a disk.
import {readFileSync as read} from 'node:fs'
import {createHash} from 'node:crypto'
import assert from 'node:assert/strict'
import {Gigatron} from '../../emulator/runjs/resources/gigatron.js'
import {ROM_128K7S8} from '../../emulator/runjs/resources/profile.js'

const file = path => read(new URL('../../build/'+path,import.meta.url))
const rom = file('emulator/resources/gigatron.rom')
const game = file('karateka.gt1')
const map = JSON.parse(file('karateka.gt1.map.json'))
const sha = bytes => createHash('sha256').update(bytes).digest('hex')
assert.equal(sha(rom), ROM_128K7S8)
assert.equal(sha(game), map.sha256)
const cpu = new Gigatron({ramAddressWidth:17})
const r = cpu.ram
r.fill(0)
r.fill(0xa5,0x10000)
for(let i=0;i<65536;i++)cpu.rom[i]=rom.readUInt16BE(2*i)

function edge(mask, rising=true){
    for(let t=0; t<2000000; t++){
        const before=cpu.out
        cpu.tick()
        if(((cpu.out^before)&mask) && !!(cpu.out&mask)===rising)return
    }
    throw Error('Lost sync')
}

function wait(n, mask=0){
    cpu.inReg = 255-mask
    while(n--)edge(128)
}

function bits(value,n=8){
    while(n--){
        cpu.inReg=((cpu.inReg<<1)&255)|((value>>n)&1)
        edge(64)
    }
}

let checksum=0, packets=0
function send(command, addr, data=[]){
    edge(128,false)
    edge(64)
    edge(64)
    bits(command)
    bits(data.length,6)
    bits(addr)
    bits(addr>>8)
    checksum+=command+(command<<6)+data.length+(addr&255)+(addr>>8)
    for(let i=0;i<60;i++){
        const v=data[i]||0
        bits(v)
        checksum+=v
    }
    checksum=(-checksum)&255
    bits(checksum)
    packets++
}
wait(100)
for(let i=0;i<10;i++){
    wait(1,4)
    wait(1)
}
wait(1,128)
wait(60)
send(255,0)
checksum=103 // 'g'
let pos=0, segments=0
while(game[pos]){
    const addr=game.readUInt16BE(pos)
    const len=game[pos+2]||256
    assert.ok((addr&255)+len<=256)
    pos+=3
    for(let off=0;off<len;off+=60){
        send(76,addr+off,game.subarray(pos+off,pos+Math.min(off+60,len)))
    }
    segments++
    pos+=len
}
assert.equal(pos+3,game.length,'data after GT1 footer')
const entry=game.readUInt16BE(pos+1)
send(76,entry)
cpu.inReg=255
console.log({segments,packets,entry})

const at=Object.fromEntries(map.fragments.map(f=>[f.name,f.start]))
const pc=()=>r[23]*256+r[22]
// Compare before staging reuses any packed input. The ROM is already
// executing in common RAM and has only begun writing bank 3.
wait(3)
for(let p=0;p<pos;){
    const addr=game.readUInt16BE(p)
    const size=game[p+2]||256
    p+=3
    assert.equal(Buffer.compare(r.subarray(addr,addr+size),game.subarray(p,p+size)),0,
                 'serial transfer at $'+addr.toString(16))
    p+=size
}
// The middle GT1Z stream spans the staging boundary. Reassemble from
// the two loader-visible windows without reading either expansion bank.
const packed=Buffer.concat([r.subarray(0x800,0x7c00),r.subarray(0x8000,0x10000)])
assert.deepEqual(map.gt1z.map(s=>s.name),['sprites','art','program'])
let cursor=0
for(const {name,size,sha256} of map.gt1z){
    const stream=packed.subarray(cursor,cursor+size)
    assert.equal(stream.subarray(0,4).toString('hex'),'00ff8000')
    assert.equal(stream.subarray(-3).toString('hex'),'008000')
    assert.equal(sha(stream),sha256,'GT1Z data for '+name)
    cursor+=size
}
console.log('Verified three GT1Z streams, bytes',cursor)
assert.equal(cpu.ctrl,0xfc)
const pcAtMain=0x02fe // vPC is two bytes behind, wrapping within $02xx
let ticks=0
while(pc()!==pcAtMain && ++ticks<104200*1200)cpu.tick()
assert.equal(pc(),pcAtMain)
assert.equal(cpu.ctrl,0x7c)
assert.ok(!r.subarray(0x36,0x7d).some(Boolean))
assert.equal(map.unpacked.length,4)
for(const {start,end,sha256} of map.unpacked)
    assert.equal(sha(r.subarray(start,end)),sha256,'decoded at $'+start.toString(16))
console.log('Memory verified at game entry after',3+ticks/104200,'refreshes')

function until(condition, mask=0, limit=6000){
    let elapsed=0
    while(!condition() && elapsed<limit){wait(1,mask);elapsed++}
    assert.ok(condition(),'Timeout at vPC $'+pc().toString(16))
    return elapsed
}
const title=until(()=>r[at.screen]===15 && r[at.ready]===1 && r[at.opening]===6,0,150)
console.log('ROM Loader reached title after transfer, refreshes', 3+Math.floor(ticks/104200)+title)
wait(6,128)
until(()=>r[at.screen]===15 && r[at.opening]>6 && r[at.ready])
wait(6,128)
until(()=>r[at.screen]===1 && r[at.ready] && r[at.shown]===1)
const hp=at.zp+182
const health=()=>[r[hp],r[hp+1]]
function move(mask,actions){
    const first=r[at.shown]
    until(()=>((r[at.shown]-first)&255)>=actions,mask,700)
    assert.equal(r[at.demo],0)
}
assert.deepEqual(health(),[14,14])
move(1,15)    // Right
move(192,5)   // A+B
move(0,2)
move(1,6)
move(128,14)  // A
assert.deepEqual(health(),[14,12])
move(72,10)   // Up+B
assert.deepEqual(health(),[14,11])
console.log('Controller play, demo off, hero and guard HP',health())
