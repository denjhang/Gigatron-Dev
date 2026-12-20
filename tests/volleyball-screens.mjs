// Capture one lit line per Mode 1 row from the VGA signal, using controller input only.
import assert from 'node:assert/strict';
import {mkdirSync,readFileSync,writeFileSync} from 'node:fs';
import {crc32,deflateSync} from 'node:zlib';
import {cpu,v,dir} from './volleyball-boot.mjs';

const out = dir+'screens/';
mkdirSync(out,{recursive:true});
const pixels = Buffer.alloc(160*120);
function be(n) {
    const b=Buffer.alloc(4);
    b.writeUInt32BE(n);
    return b;
}
function chunk(kind,data) {
    const record=Buffer.concat([Buffer.from(kind),data]);
    return Buffer.concat([be(data.length),record,be(crc32(record))]);
}
function capture(name,height=120) {
    // Preserve the 6-bit VGA palette and integer pixels in Markdown viewers.
    const palette=Buffer.from(Array.from({length:64*3},(_,i)=>
        85*((Math.floor(i/3)>>(2*(i%3)))&3)));
    const rows=Buffer.alloc(641*height*4);
    for(let y=0;y<height*4;y++)for(let x=0;x<640;x++)
        rows[641*y+1+x]=pixels[160*(y>>2)+(x>>2)];
    writeFileSync(out+name+'.png',Buffer.concat([
        Buffer.from('89504e470d0a1a0a','hex'),
        chunk('IHDR',Buffer.concat([be(640),be(height*4),Buffer.from([8,3,0,0,0])])),
        chunk('PLTE',palette),chunk('IDAT',deflateSync(rows)),chunk('IEND',Buffer.alloc(0))]));
    console.log(name,frame);
}
let frame=0, line=-1, col=0, last=0, play=false, spikes=0;
const shots=new Set();
function save(name){
    if(!shots.has(name)){capture(name);shots.add(name);}
}
// Pick a completed VGA scan with both yellow cues and the corresponding
// illuminated key. A scan can also cross the middle of a sprite update.
function guideVisible(key) {
    const marker=slot=>(v('small',slot*2+1)-8)*160+v('small',slot*2);
    const arrow=marker(1),box=marker(0);
    return pixels[arrow+2]===63 && pixels[arrow+322]===11 &&
        pixels[box+160]===63 && pixels[box+164]===63 &&
        pixels[110*160+(key===128?24:34)]===(key===128?31:61);
}
function controller() {
    const scene=v('scene'), demo=v('exhibition'), age=v('age');
    if(scene===1 && frame===50)save('title');
    if(demo && scene===4 && !v('side') && age>=v('flight')-4) {
        if((v('shownKeys')&128) && guideVisible(128))save('demo-pass');
        if((v('shownKeys')&64) && v('touches') && guideVisible(64))save('demo-spike');
    }
    if(demo && scene===4 && v('flight')===12 && age===5) {
        if(!spikes)save('block');
        spikes++;
    }
    if(demo && scene===5 && v('clock30')===11){
        save('cheer');
        if(shots.has('block')){play=true;return 16;}
    }
    if(!play || demo)return 0;
    if(scene===3 && !v('server') && v('clock30')>10){
        save('serve');
        return 133;
    }
    if(scene===4){
        if(v('flight')===12 && v('side') && age===3)save('spike');
        if(v('side'))return 0;
        if(age===10)save(v('touches')?'pass':'receive');
        const i=v('receiver'), x=v('tx')-v('px',i), y=v('ty')-v('py',i);
        return (x>1?1:x<-1?2:0)|(y>0?4:y<0?8:0)|(v('touches')?64:128);
    }
    return 0;
}
for(let cycles=0;cycles<2400 && shots.size<9;cycles++) {
    for(let t=0;t<104200;t++){
        cpu.tick();
        const val=cpu.out,fall=last&~val;
        last=val;
        if(fall&128){
            line=-1;
            frame++;
            cpu.inReg=255^controller();
        }
        if(fall&64){line++;col=0;}
        if(line>=35&&line<515&&((line-35)&3)===0&&col>=36&&col<196)
            pixels[((line-35)>>2)*160+col-36]=val&63;
        col++;
    }
}
assert.equal(shots.size,9);

// A reference sheet from the same build, separate from the VGA captures.
const shapes=JSON.parse(readFileSync(dir+'shapes.json'));
pixels.fill(24);
for(const [team,ids] of [[4,5,8,9,0,1,20,21,22,23,12,13],
                          [6,7,10,11,2,3,24,25,26,27,14,15]].entries()){
    for(const [index,id] of ids.entries()){
        const x=4+Math.floor(index/2)*26+(index%2)*12;
        const y=4+team*20;
        for(const [row,data] of shapes[id].entries())pixels.set(data,(y+row)*160+x);
    }
}
capture('poses',43);
