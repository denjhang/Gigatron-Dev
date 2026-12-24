// node tests/fly.mjs — reference renderer, VGA check and flight exercise.
import {Gamepad} from '../emulator/runjs/resources/gamepad.js';
import {validMap,ROM_128K7S8} from '../emulator/runjs/resources/profile.js';
import {Gigatron} from '../emulator/runjs/resources/gigatron.js';
import {findSysExec,loadGt1} from '../emulator/runjs/resources/gt1.js';
import {Vga,VSYNC} from '../emulator/runjs/resources/vga.js';
import {readFileSync as read,writeFileSync as save} from 'node:fs';
import {createHash} from 'node:crypto';
import assert from 'node:assert/strict';
import {deflateSync,crc32} from 'node:zlib';
function png(path, pixels, width, height) {
    function be(v) { const a=Buffer.alloc(4); a.writeUInt32BE(v); return a; }
    function chunk(type,data) {
        const body=Buffer.concat([Buffer.from(type),data]);
        return Buffer.concat([be(data.length),body,be(crc32(body))]);
    }
    const rows=[];
    for (let y=0;y<height;y++) {
        rows.push(Buffer.of(0),Buffer.from(pixels.subarray(4*y*width,4*(y+1)*width)));
    }
    save(path,Buffer.concat([Buffer.from('89504e470d0a1a0a','hex'),
        chunk('IHDR',Buffer.concat([be(width),be(height),Buffer.of(8,6,0,0,0)])),
        chunk('IDAT',deflateSync(Buffer.concat(rows))),chunk('IEND',Buffer.alloc(0))]));
}

const rom=read('build/emulator/resources/gigatron.rom'), gt=read('build/fly.gt1'), m=JSON.parse(read('build/fly.gt1.map.json'));
assert.equal(createHash('sha256').update(rom).digest('hex'),ROM_128K7S8);
assert.ok(validMap(m,createHash('sha256').update(gt).digest('hex')));
const cpu=new Gigatron({ramAddressWidth:17}), a=cpu.ram;
a.fill(0xa5);
for(let i=0;i<cpu.rom.length;i++)cpu.rom[i]=rom.readUInt16BE(i*2);
const vga=new Vga({getContext:()=>({
    getImageData:()=>({data:new Uint8ClampedArray(640*480*4)}),putImageData(){}
})},cpu,{horizontal:{visible:640,pulse:96,backPorch:48},vertical:{visible:480,pulse:8,backPorch:27}});
let boots=0;
const exec=findSysExec(cpu);
for(let i=0;i<cpu.hz && boots<2;i++){
    cpu.tick();vga.tick();
    if(cpu.pc===0xaf||cpu.nextpc===exec)boots++;
}
assert.equal(boots,2);
loadGt1(cpu,new DataView(gt.buffer,gt.byteOffset,gt.length));
// Exercise RunJS's standard gamepad mapping, with no keyboard events.
const buttons=Array.from({length:16},()=>({pressed:false}));
Object.defineProperty(globalThis,'navigator',{configurable:true,value:{
    getGamepads:()=>[{axes:[0,0],buttons}]
}});
const pad=new Gamepad(cpu,{});
pad.enabled=true;
function input(mask){
    assert.equal(mask&0x30,0);
    for(const [bit,index] of [[1,15],[2,14],[4,13],[8,12],[64,1],[128,0]])
        buttons[index].pressed=!!(mask&bit);
    pad.tick();
    assert.equal(cpu.inReg,255^mask);
}
const raw=a.slice(0,65536);
const get=i=>raw[i]+raw[i+1]*256;
const rgb=Uint32Array.from({length:64},(_,i)=>0xff000000|(i&3)*85|(((i>>2)&3)*85<<8)|((i>>4)*85<<16));
const ref=new Uint8Array(160*120);
const pixels=new Uint32Array(640*480).fill(rgb[0]);

// Reconstruct the image directly from world coordinates. No row table or
// BLIT destinations from the program are used for the reference playfield.
function expected(){
    for(let y=0;y<8;y++)ref.set(raw.subarray(0x8800+256*y,0x88a0+256*y),160*y);
    assert.equal(a[m.WIN],Number(a[m.FLAGS]===15));
    for(let i=0;i<5;i++){
        const at=0xf600+a[m.WIN]*256+i*20;
        ref.set(raw.subarray(at,at+20),160*(1+i)+22);
    }
    for(let k=0;k<4;k++)for(let y=2;y<=4;y++){
        const i=160*y+50+10*k;
        ref.fill((a[m.FLAGS]>>k)&1?29:37,i,i+2);
    }
    for(const [base,reg,c] of [[104,m.ALT,61],[137,m.SPEED,31]]){
        for(let x=0;x<20;x++)ref[480+base+x]=x%4===3?16:(x<4*a[reg]?c:37);
    }
    for(let y=8;y<120;y++){
        const base=0x800+256*((a[m.Y+1]+y-63)&127);
        for(let x=0;x<160;x++)ref[160*y+x]=raw[base+((a[m.X+1]+x-80)&255)];
    }
    function draw(table,shift){
        let p=get(table+2*a[m.DIR]);
        while(raw[p+2]){
            const dx=(raw[p]<<24)>>24,dy=(get(p)-dx+32768&65535)/256-128;
            const dest=(63+shift+dy)*160+80+shift+dx;
            const n=raw[p+2];p+=3;
            if(shift)ref.fill(16,dest,dest+n);
            else {ref.set(raw.subarray(p,p+n),dest);p+=n;}
        }
    }
    draw(m.SHADOW,a[m.ALT]);draw(m.BODY,0);
    const flicker=(a[m.DRAWS]-1)&1;
    if(a[m.SPEED]===4)draw(flicker?m.LONG:m.PLUME,0);
    else if(flicker)draw(m.SHORT,0);
    for(let y=0;y<120;y++)for(let x=0;x<160;x++){
        const c=rgb[ref[y*160+x]],off=y*2560+x*4;
        for(let i=0;i<4;i++)pixels[off+i]=pixels[off+1280+i]=c;
    }
}

const targets=[[100,27],[170,42],[203,102],[53,91]];
let finished=0,cleared=false,reset=false;
function control(n){
    if(!finished){
        if(a[m.FLAGS]===15){
            assert.equal(a[m.WIN],1);cleared=true;finished=n;
            return 0;
        }
        const [x,y]=targets.find((_,i)=>!(a[m.FLAGS]&(1<<i)));
        const dx=(x-a[m.X+1]+384)%256-128,dy=(y-a[m.Y+1]+192)%128-64;
        const delta=(Math.round(Math.atan2(dx,-dy)*8/Math.PI)-a[m.DIR]+16)&15;
        return delta?(delta<=8?1:2):0;
    }
    const j=n-finished;
    if(j<6)return 0;
    if(j<9)return 0xc0;
    if(a[m.WIN]===0)reset=true;
    if(j<100)return 129|((j%32<16)?8:4);
    if(j<180)return 66;
    if(j<270)return 128;
    if(j<280)return 1;
    if(j<380)return 128;
    return (j%64<30?2:1)|(j%23<14?128:64)|(j%50<25?4:8);
}

const headings=new Set(),speeds=new Set(),heights=new Set();
let prev=0,seq=0,sync=0,lastTick=0,scans=0,draws=0,span=0,split=0,wrapX=0;
let checksum=-1,changes=0;
const preview=new Uint8Array(640*480*4);
const limit=Number(process.argv[2]||650);
for(let t=0;t<(limit*4+30)*104200;t++){
    const before=cpu.out;
    cpu.tick();vga.tick();
    if(before & ~cpu.out & VSYNC){
        if(sync)assert.equal(t-sync,104200);
        sync=t;seq++;
        if(draws){
            let bad=-1;
            for(let i=0;i<pixels.length;i++)if(vga.words[i]!==pixels[i]){ bad=i;break; }
            if(bad!==-1)throw Error('VGA draw '+draws+' scan '+scans+' x '+bad%640+' y '+(bad/640|0)+
                ' got '+vga.words[bad].toString(16)+' expected '+pixels[bad].toString(16));
            if(scans%3===0 && (draws===4 || draws===166)){
                for(let y=0;y<480;y++){
                    const start=(y&~1)*640;
                    preview.set(vga.pixels.subarray(start*4,(start+640)*4),y*640*4);
                }
                png('build/fly-'+draws+'.png',preview,640,480);
            }
            scans++;
            if(draws===4||draws===finished+2&&finished)
                png('build/'+(draws===4?'fly-vga':'fly-clear')+'.png',vga.pixels,640,480);
            if(draws===limit&&scans===3*limit)break;
        }
    }
    if(a[m.DRAWS]===(draws&255) || a[m.HEAD]!==1)continue;
    assert.equal(a[m.DRAWS],(draws+1)&255);
    if(draws){
        assert.equal(seq-prev,3,'VGA gap after '+draws);
        span+=t-lastTick;
    }
    assert.equal(a[m.LATE],0);
    prev=seq;lastTick=t;draws++;
    headings.add(a[m.DIR]);speeds.add(a[m.SPEED]);heights.add(a[m.ALT]);
    if(((a[m.TOP]+m.CENTRE)&127)>128-m.COUNT)split++;
    if(a[m.CX]>96)wrapX++;
    expected();
    const next=crc32(ref.subarray(1280));
    if(checksum!==next)changes++;
    checksum=next;
    assert.equal(a[m.KEYS]&0x30,0);
    input(control(draws));
}
console.log({draws,scans,changes,headings:headings.size,speeds:speeds.size,heights:heights.size,
    split,wrapX,finished,reset,nominal:60*(draws-1)*104200/span,actual:cpu.hz*(draws-1)/span});
assert.equal(changes,limit);assert.equal(draws,limit);assert.equal(scans,3*limit);
assert.ok(reset && cleared && split && wrapX);
assert.equal(headings.size,16);assert.equal(speeds.size,3);assert.equal(heights.size,5);
