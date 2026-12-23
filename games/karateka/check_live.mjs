// No DOM or audio device is needed. Feed the deployed VGA and sound
// modules actual CPU cycles, including the loader, SPI and the vblank IRQ.
import assert from 'node:assert/strict';
import {readFileSync as read,writeFileSync as write} from 'node:fs';
import {cpu,r,addr,map} from './test_machine.mjs';
import {Vga} from '../../build/karateka/web/gt/vga.js';
import {DesktopOutput} from '../../build/karateka/web/desktop-audio.mjs';
import {monitorVoice} from '../../build/karateka/web/gt/cartridge-audio.mjs';
const dir='karateka/web/pair/';
const keys=read('karateka/manual-pad.bin');
const buf=new Uint8ClampedArray(640*480*4);
let presented=false;
const ctx={getImageData(){return {data:buf};},putImageData(){presented=true;}};
const vga=new Vga({getContext:()=>ctx},cpu,{
    horizontal:{visible:640,pulse:96,backPorch:48},vertical:{visible:480,pulse:8,backPorch:27}});
const [shown,screen,ready,entry,playing,tune]=['shown','screen','ready','tick','playing','tune'].map(addr);
const output=new DesktopOutput();
const view={output,label:{},player:{},audio:{volume:.33}};
const monitor=monitorVoice(cpu,view);
const chunks=[];
output.active=true;
output.stats={queued:0};
output.fallback=e=>{throw e;};
output.post=async (block,id)=>{chunks.push(Buffer.from(block.buffer));return {queued:0};};
let inputs=0,scans=0,held=0,voices=0,changes=0,black=0,previous,spoken=0;
const snap=()=>Buffer.from(vga.words.buffer).slice();
for(let t=0;t<3900*104200;t++){
    if(t===100*104200||t===240*104200)cpu.inReg=127;
    if(t===106*104200||t===246*104200)cpu.inReg=255;
    const before=cpu.out;
    cpu.tick();vga.tick();monitor();
    if(r[ready]===1&&r[screen]>=1&&r[screen]<=4&&inputs===r[shown]&&(r[23]<<8|r[22])===entry)
        cpu.inReg=inputs<keys.length?255-keys[++inputs]:255;
    if(!(before&~cpu.out&128))continue;
    scans++;
    if(output.queued>3)await output.pending;
    if(!vga.gameLoaded)continue;
    if(!r[ready]&&!presented)held++;
    if(presented&&r[screen]!==15&&!vga.words.some(n=>n!==0xff000000))black++;
    if(r[playing]===1&&r[tune]===23&&r[screen]===1){
        if(previous){
            if(!previous.equals(snap()))changes++;
            voices++;
        }else previous=Buffer.from(snap());
    }else if(previous){spoken++;previous=null;}
    presented=false;
    if(r[shown]===55&&r[ready]&&!r[playing])break;
}
output.flush();await output.pending;
assert.equal(changes+black,0);
assert(held>0&&voices>=20&&spoken===1);
assert.equal(r[shown],55);
const streamed=Buffer.concat(chunks);
const reference=read(dir+'edges.outx');
const voice=JSON.parse(read(dir+'edges.json')).audio.find(c=>c.id===23);
const target=Buffer.alloc(2*voice.lines);
let bias=0;
for(let i=0;i<voice.lines;i++){
    const v=(reference[voice.firstPin+i]-224)*.66/128;
    bias+=.01127*(v-bias);
    target.writeInt16LE(Math.round((v-bias)*32767),i*2);
}
const pos=streamed.indexOf(target);
assert(pos>=0&&streamed.indexOf(target,pos+1)===-1);
const clip=streamed.subarray(pos-5000,pos+target.length+5000);
const header=Buffer.from(read(dir+'edges-kiai.wav').subarray(0,44));
header.writeUInt32LE(clip.length+36,4);header.writeUInt32LE(clip.length,40);
write(dir+'live-128k.wav',Buffer.concat([header,clip]));
const report={gt1:map.sha256,scans,inputs,held,voices,spoken,changes,black,voiceLines:voice.lines,exact:true};
write(dir+'live-128k.json',JSON.stringify(report,null,2));
console.log(report);
