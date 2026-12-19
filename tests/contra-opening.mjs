// Stock ROM playthrough. Optional PNGs show logical VRAM, without dark scanlines.
import assert from 'node:assert/strict';
import {readFileSync, writeFileSync} from 'node:fs';
import {join} from 'node:path';
import {createHash} from 'node:crypto';
import {crc32, deflateSync} from 'node:zlib';
import {Gigatron} from '../emulator/runjs/resources/gigatron.js';
import {findSysExec, loadGt1} from '../emulator/runjs/resources/gt1.js';
import {ROM_128K7S8} from '../emulator/runjs/resources/profile.js';
const base=process.argv[2]??'build';
const file=n=>readFileSync(join(base,n));
const rom=file('emulator/resources/gigatron.rom');
const mode=Number(process.argv.find(x=>x.startsWith('--mode='))?.slice(7)??2);
assert([1,2,3].includes(mode));
const game=mode===2?'contra':'contra-m'+mode;
const gt=file(game+'.gt1');
const map=JSON.parse(file(game+'.gt1.map.json'));
const sha=b=>createHash('sha256').update(b).digest('hex');
assert.equal(sha(rom),ROM_128K7S8);
assert.equal(sha(gt),map.sha256);
const cpu=new Gigatron({ramAddressWidth:17});
const r=cpu.ram;
const ptr=n=>map.fragments.find(f=>f.name===n).start;
const addr=Object.fromEntries(['state','ticks','room','partner','busy','heroX','heroY','mateX','mateShots','enemyHP','lives','kills'].map(n=>[n,ptr(n)]));
const v=n=>r[addr[n]];
const status=()=>Object.fromEntries(Object.keys(addr).map(n=>[n,v(n)]));
r.fill(0);
for(let i=0;i<cpu.rom.length;i++)cpu.rom[i]=rom.readUInt16BE(2*i);
const exec=findSysExec(cpu);
let boots=0;
for(let i=0;i<cpu.hz && boots<2;i++){
    cpu.tick();
    if(cpu.pc===0xaf || cpu.nextpc===exec) boots++;
}
assert.equal(boots,2);
loadGt1(cpu,new DataView(gt.buffer,gt.byteOffset,gt.length));
// Count P1's blue cloth on the actual VGA output, including partial draws.
let monitor=false, line=0, col=0, last=0, blue=0, scans=[], first=true;
function scan(){
    const value=cpu.out,falling=last&~value;
    if(falling&128){
        if(!first)scans.push(blue);
        blue=0;first=false;line=-1;
    }
    if(falling&64){line++;col=0;}
    if(line>=35+32 && line<35+240 && col>=52 && col<130 && (value&63)===53)blue++;
    col++;last=value;
}
const profile=process.argv.includes('--profile');
const names=Array(65536);
for(const {start,end,name} of map.fragments)names.fill(name,start,end);
const cycles={};
let profiling=false;
const logic=ptr('logicFrame');
let simFrames=0,onUpdate=null,onDraw=null;
function tick(n,key=0) {
    cpu.inReg=key^255;
    simFrames+=n;
    if(profiling)for(let i=0;i<n*104200;i++){
        cpu.tick();
        if(!(i&31)){
            const name=names[(r[23]<<8)|r[22]];
            cycles[name]=(cycles[name]||0)+32;
        }
    }
    else if(onUpdate){
        let prev=r[logic],draw=r[addr.ticks];
        for(let i=0;i<n*104200;i++){
            cpu.tick();
            if(r[logic]!==prev){prev=r[logic];onUpdate();}
            if(onDraw&&r[addr.ticks]!==draw){draw=r[addr.ticks];onDraw();}
        }
    }
    else if(monitor)for(let i=0;i<n*104200;i++){cpu.tick();scan();}
    else for(let i=0;i<n*104200;i++)cpu.tick();
}
function wait(fn,max=200,key=0) {
    for(let i=0;i<max;i++){
        if(fn())return i;
        tick(1,key);
    }
    throw Error(JSON.stringify({pc:cpu.pc,ram:r.slice(10,13).join(','),...status()}));
}
function scene(id,key=0){
    // Holding Start through the whole title cue invokes the ROM's reset.
    if(id===3&&key===16){tick(4,16);key=0;}
    const frames=wait(()=>v('state')===id&&!v('busy'),520,key);
    assert.deepEqual([...r.slice(10,13)],[null,[10,10,246],[246,10,246],[246,246,246]][mode]);
    console.log('state',id,'frames',frames,'mode',mode,'partner',v('partner'),'lives',v('lives'));
}
function capture(name) {
    if(!process.argv.includes('--capture'))return;
    const word=x=>{const s=Buffer.alloc(4);s.writeUInt32BE(x);return s;};
    const chunk=(type,data)=>{
        const bytes=Buffer.concat([Buffer.from(type),data]);
        return Buffer.concat([word(data.length),bytes,word(crc32(bytes))]);
    };
    const rows=[];
    for(let y=0;y<120;y++){
        const row=[0];
        for(let x=0;x<160;x++){
            const c=r[256*(8+y)+((x+(y>=8?r[273]:0))&255)];
            for(let j=0;j<4;j++)row.push(85*(c&3),85*((c>>2)&3),85*((c>>4)&3));
        }
        for(let j=0;j<4;j++)rows.push(Buffer.from(row));
    }
    writeFileSync(join(base,'contra-'+name+'.png'),Buffer.concat([
        Buffer.from('89504e470d0a1a0a','hex'),
        chunk('IHDR',Buffer.concat([word(640),word(480),Buffer.from([8,2,0,0,0])])),
        chunk('IDAT',deflateSync(Buffer.concat(rows))),chunk('IEND',Buffer.alloc(0))]));
}
if(process.argv.includes('--over')){
    scene(1);scene(3,16);scene(4);
    let lives=v('lives');
    // Hold right but never jump or fire. Verify exhaustion and restart
    // on a second visit to the field in the same ROM session.
    for(let f=0;f<10500&&v('state')===4;f++){
        tick(1,1);
        if(lives===v('lives'))continue;
        assert.equal(v('lives'),--lives);
    }
    scene(6);assert.equal(lives,0);
    scene(1,16);tick(5);
    scene(3,16);scene(4);
    assert.equal(v('lives'),3);assert.equal(v('room'),0);
    for(const name of ['bridge','broken','gateHP','tunnelStep','weapon','water'])
        assert.equal(r[ptr(name)],0,name);
    process.exit(0);
}
if(process.argv.includes('--code')){
    tick(60);
    for(const button of [8,8,4,4,2,1,2,1,64,128]){
        tick(5,button);tick(5);
    }
    scene(1);scene(3,16);scene(4);
    assert.equal(v('lives'),30);
    process.exit(0);
}
if(process.argv.includes('--ntsc')){
    scene(1);scene(3,16);tick(5);scene(4);
    const slots=Object.fromEntries(map.fragments.map(f=>[f.name,f.start]));
    const a=n=>r[slots[n]],w=p=>r[p]+256*r[p+1];
    const rows=[];
    onUpdate=()=>{
        const d=slots.drop;
        rows.push([2*w(slots.camera)+(v('heroX')===80?a('halfX'):0),2*(v('heroX')-16)+(v('heroX')<80?a('halfX'):0),
                   r[slots.bodyY+1],a('water'),a('waterTimer'),r[d+8]?r[d+1]:-1,r[d+3],r[d+11],a('bridge'),a('phase'),a('section'),a('broken')]);
    };
    for(let f=0;f<6000&&v('state')===4&&rows.length<1450;f++){
        // Clear earlier bullets, then tap for the US shot spawned at t=602.
        const fire=rows.length<420?f%5===0:rows.length>=600&&rows.length<606;
        tick(1,fire?65:1);
    }
    console.log('ntsc-trace',JSON.stringify(rows));
    process.exit(0);
}

// Diagnostic capture. Let the game decode and mix every effect. Only
// silence the other DACs, then sample the real ROM's OUTX at HSYNC.
if(process.argv.includes('--noise-test')){
    scene(1);tick(340);
    const next=ptr('mix_osc'),req=ptr('fxReq'),fx=ptr('fxTracks')+26;
    const result={table:Array.from({length:64},(_,i)=>r[0x700+4*i]),effects:{}};
    for(const [id,code,count] of [[6,0x25,140],[5,0x24,55],[1,10,34],[9,12,32],[3,0x52,67],[10,0x12,39]]){
        const pcm=[],rows=[];
        let active=false,prev=0;
        r[req]=id;
        for(let i=0;i<104200*(count+10)&&rows.length<=count;i++){
            r[0x1fa]=r[0x2fa]=r[0x3fa]=127;
            cpu.tick();
            if(cpu.out&64 && !(prev&64))pcm.push(cpu.outx>>4);
            prev=cpu.out;
            const pc=r[22]+256*r[23];
            if(pc===next&&!r[req])active=true;
            if(active&&names[pc]==='play_tick'){
                rows.push([pcm.length,r[fx]-96,r[fx+1],r[0x4fa],r[0x4fb],r[0x4fc]+128*r[0x4fd]]);
                active=false;
            }
        }
        assert.equal(rows.length,count+1);
        result.effects[code]={rows,pcm:Buffer.from(pcm).toString('base64')};
    }
    console.log(JSON.stringify(result));
    process.exit(0);
}
// Test-only entry into the same music command queue used by the game.
if(process.argv.includes('--score-test')){
    wait(()=>v('state')===1&&!v('busy'),520);
    const next=ptr('mix_osc'),head=ptr('tracks');
    const trace={},levels=new Set();
    const wave=n=>Array.from({length:64},(_,i)=>r[0x700+4*i+n]);
    const patterns=['01000000','01100000','01111000','10011111'].map(t=>[...t].map(x=>x.repeat(8)).join(''));
    const gains=ptr('volume'),noise=wave(0);
    const masks=new Set();
    assert.equal(noise.filter(x=>x===63).length,32);
    assert.equal(noise.filter(x=>x===0).length,32);
    const periods=new Set(),duties=[new Set(),new Set()];
    const tri=Array.from({length:64},(_,i)=>2*((i<32?31-i:i-32)>>1));
    function output(){
        const row=[0,1,2,3].flatMap(n=>[r[head+16*n+2],r[head+16*n+10],r[head+16*n+11]]);
        for(let n=0;n<4;n++){
            const reg=0x1fa+256*n;
            if(n===3)assert.equal(r[reg+1]&3,0);
            else assert.equal(r[reg+1],[2,3,1][n]);
            const fx=ptr('fxTracks')+26;
            const level=n===3&&r[fx]?r[fx+1]:row[3*n+2];
            assert.equal(r[reg],r[gains+level]);
        }
        for(let n=0;n<2;n++){
            const shape=wave(n+2);
            assert(shape.every(v=>v===0||v===63));
            const duty=patterns.indexOf(shape.map(v=>v?1:0).join(''));
            assert(duty>=0);
            row.push(duty);
            if(row[3*n+2])duties[n].add(duty);
        }
        assert.deepEqual(wave(1),tri);
        for(let n=0;n<3;n++){
            const reg=0x1fc+n*256;
            row.push(r[reg]+128*r[reg+1]);
            const val=row[3*n+1];
            if(val>=113)row[3*n+1]=val-(n===2?125:76);
        }
        assert.deepEqual(wave(0),noise);
        masks.add(r[0x4fb]);
        if(row[10]){
            assert(row[10]>=96&&row[10]<112);
            periods.add(row[10]-96);
        }
        row.push(r[ptr('fxTracks')+26],r[ptr('fxTracks')+27]);
        return row;
    }
    const queue=ptr('songReq');
    assert.equal(head&1,0);
    assert((head&255)<=160);
    for(const [id,count] of [[1,304],[2,3168],[3,232],[4,344]]){
        r[ptr('songReq')]=id;
        const rows=[];
        let active=false;
        for(let i=0;i<104200*(count+50)&&rows.length<count;i++){
            cpu.tick();
            let pc=r[22]+r[23]*256;
            if(id===2 && !(i&511))levels.add(cpu.outx>>4);
            if(pc===next&&!r[queue])active=true;
            if(active && names[pc]==='play_tick'){
                rows.push(output());
                active=false;
            }
        }
        assert.equal(rows.length,count);
        trace[id]=rows;
    }
    assert(levels.size>=3,'silent GT output');
    assert.equal(masks.size,64);
    assert(periods.has(1)&&periods.has(5)&&periods.size>=6);
    assert(!map.fragments.some(f=>f.name==='drums'||f.name==='hiss'));
    console.error('Duty codes',duties.map(d=>[...d]),'noise periods',periods.size);
    // Force each two-byte parameter across a page in test-only video RAM.
    // A vCPU DEEK at $xxff would fetch its high byte at $xx00.
    for(const [pc,data] of [
        [0x20fd,[0xd6,0xf7,0x84,3,0xe1,0x40]],
        [0x22fd,[0xfe,255,0x40,0]]
    ]){
        r.set(data,pc);
        r[pc&0xff00]=0x7e;
        if(data[0]===0xfe)r.set([0xd6,0xf7,0x84,3,0xe1,0x40],ptr('score')+0x40);
        r.fill(0,head,head+16);
        r[head]=pc&255;r[head+1]=pc>>8;r[head+2]=1;
        for(let j=0;j<310000&&r[head+10]===0;j++)cpu.tick();
        assert.equal(r[head+10],65);
        tick(1);
        assert.equal(r[head+14],3);
    }
    console.log(JSON.stringify(trace));process.exit(0);
}
// Diagnostic only. Run the real game in an independent machine per stem.
// Muting the other three wavA registers leaves the music driver unmodified.
if(process.argv.includes('--listen')){
    const stem=process.argv[process.argv.indexOf('--listen')+1];
    const index=['mix','pulse1','pulse2','triangle','drums'].indexOf(stem);
    assert(index>=0);
    scene(1);scene(3,16);tick(5);scene(4);
    const pcm=[],levels=new Set();
    let bias=15,prev=0,energy=0;
    for(let i=0;i<104200*480;i++){
        if(index)for(let n=1;n<=4;n++)if(n!==index)r[256*n+250]=127;
        cpu.tick();
        if(cpu.out&64 && !(prev&64)){
            const sample=cpu.outx>>4;
            levels.add(sample);
            bias+=(sample-bias)*0.01;
            energy+=(sample-bias)**2;
            pcm.push(Math.round((sample-bias)*2100));
        }
        prev=cpu.out;
    }
    const out=Buffer.alloc(44+2*pcm.length);
    out.write('RIFF');out.writeUInt32LE(out.length-8,4);out.write('WAVEfmt ',8);
    out.writeUInt32LE(16,16);out.writeUInt16LE(1,20);out.writeUInt16LE(1,22);
    out.writeUInt32LE(31250,24);out.writeUInt32LE(62500,28);out.writeUInt16LE(2,32);
    out.writeUInt16LE(16,34);out.write('data',36);out.writeUInt32LE(out.length-44,40);
    pcm.forEach((value,i)=>out.writeInt16LE(value,44+2*i));
    const rms=Math.sqrt(energy/pcm.length);
    console.log(stem,'OUTX levels',levels.size,'RMS',rms.toFixed(3));
    assert(rms>0.08);
    writeFileSync(join(base,'contra-'+stem+'.wav'),out);
    process.exit(0);
}
if(process.argv.includes('--patches')){
    // Compare every rebuilt patch against the unmodified atlas, before
    // paint() adds the sprite. GLCC passes the five words in R8..R12.
    scene(1);scene(3,16);tick(5);scene(4);
    wait(()=>v('room')===2&&r[273]===44,5500,65);
    const tiles=ptr('rooms'),shape=ptr('shapes'),start=ptr('rebuild');
    const word=p=>r[p]+256*r[p+1];
    let job=null,hits=0,pixels=0;
    cpu.inReg=190;
    for(let i=0;i<104200*510;i++){
        cpu.tick();
        const pc=word(22);
        if(!job&&pc===start)job=[word(160),word(162),word(164),word(166),word(168)];
        if(job&&names[pc]==='actor'){
            const [sx,sy,w,h,d]=job;
            assert(w>0&&h>0&&w<=32&&h<=32);
            for(let j=0;j<h;j++)for(let k=0;k<w;k++){
                const x=sx+k,y=sy+j,id=r[tiles+(x>>4)*7+(y>>4)];
                const q=shape+id*8+((y&8)>>1)+((x&8)>>2);
                assert.equal(r[d+j*256+k],r[32768+word(q)+(x&7)+256*(y&7)]);
                pixels++;
            }
            hits++;job=null;
        }
    }
    console.log('Rebuilt',hits,'patches',pixels,'pixels');
    assert(hits>20);process.exit(0);
}
if(process.argv.includes('--raster')||process.argv.includes('--river')){
    // Sample OUT during scanout. Reading VRAM only after a logical update
    // would miss a partially cleared edge or a vanished volley.
    const river=process.argv.includes('--river');
    scene(1);
    if(!process.argv.includes('--solo')){tick(10,4);tick(10);}
    scene(3,16);tick(5);scene(4);
    let cam=river?44:8;
    wait(()=>v('room')===(river?2:0)&&r[273]===cam,7600,65);
    const tiles=ptr('rooms'),shape=ptr('shapes'),foe=ptr('shotAddr')+10;
    function pixel(x,y){
        const ty=y-8,id=r[tiles+(x>>4)*7+(ty>>4)];
        const q=shape+id*8+((ty&8)>>1)+((x&8)>>2);
        return r[32768+r[q]+256*r[q+1]+(x&7)+256*(ty&7)];
    }
    let frames=0,seen=0,empty=0,checks=0,bad=0,steps=0,changes=0;
    // Compare successive scans byte for byte, counting an exact repeat
    // only once. This includes animation and shots as well as scrolling.
    const previous=new Uint8Array(128*112);
    let changed=false;
    const examples=[];
    cpu.inReg=190;
    for(let i=0;i<104200*(river?5200:1500);i++){
        cpu.tick();
        const val=cpu.out,fall=last&~val,c=val&63;
        if(fall&128){
            if(frames&&!seen)empty++;
            if(frames>1&&changed)changes++;
            changed=false;
            seen=0;line=-1;frames++;
        }
        if(fall&64){line++;col=0;}
        if(line===66&&cam!==r[273]){
            const advance=(r[273]-cam)&255;
            assert(advance===1||(advance===2&&!(cam&1)));
            steps+=advance;cam=r[273];
            if(steps===(river?316:98))break;
        }
        if(frames&&line>=67&&line<515&&((line-35)&3)===0){
            const y=(line-35)>>2;
            if(col>=52&&col<180){
                const p=(y-8)*128+col-52;
                if(previous[p]!==c){changed=true;previous[p]=c;}
            }
            if(river){
                // The swimming cel has skin tone 43 but no blue trousers.
                if(c===43&&col>=99&&col<=122)seen++;
                // $73 temporarily replaces the whole body with spray.
                if(c===47&&col>=111&&col<=121&&y>=94&&y<=108)seen++;
            }else if(col>=111&&col<180&&c===47&&y>31&&y<65)seen++;
            const edge=col===52||col===179;
            if((edge&&!river)||col===51||col===180||col===195){
                const expected=edge?pixel(cam+col-52,y):0;
                const shot=(c===7&&col===52&&((r[foe]-cam)&255)===16)||
                           (c===47&&col===179&&y>30&&y<65);
                if(c!==expected&&!shot){
                    bad++;
                    if(examples.length<5)examples.push([frames,cam,col,y,c,expected]);
                }
                checks++;
            }
        }
        last=val;col++;
    }
    console.log('VGA',river?'river':'opening',frames-1,'scans',steps,'steps',checks,'edge samples',bad,'errors',empty,'empty',JSON.stringify(examples));
    console.log('VGA',changes,'changed images', (changes*cpu.hz/104200/(frames-2)).toFixed(2),'per second');
    assert.equal(steps,river?316:98);
    assert.equal(bad,0);assert.equal(empty,0);
    process.exit(0);
}
if(process.argv.includes('--motion')){
    scene(1);scene(3,16);tick(5);scene(4);
    wait(()=>r[273]===8,2400,65);
    // The running animation has different silhouettes. Track one-pixel
    // translations of unchanged blue spans across the scroll boundary.
    const frames=[];
    let lo=500,hi=0,x1=500,x2=0,offset=0;
    cpu.inReg=190;
    for(let i=0;i<104200*160;i++){
        cpu.tick();
        const value=cpu.out,fall=last&~value;
        if(fall&128){
            frames.push([offset,lo,hi,x1,x2]);
            lo=x1=500;hi=x2=0;line=-1;
        }
        if(fall&64){line++;col=0;}
        if(line===80)offset=r[273];
        if(line>=35+8*4&&line<35+4*118&&value&63){
            lo=Math.min(lo,col);hi=Math.max(hi,col);
            if(line>35+35*4&&line<35+58*4&&(value&63)===53&&col>94&&col<119){
                x1=Math.min(x1,col);x2=Math.max(x2,col);
            }
        }
        last=value;col++;
    }
    let backward=0,steps=0;
    for(let i=2;i<frames.length;i++){
        const [x,l,h,u,v]=frames[i],prev=frames[i-1];
        assert.equal(l,52);assert.equal(h,179);assert(u<=v);
        if(x!==prev[0]){
            steps++;
            assert(x===prev[0]+1||(!(prev[0]&1)&&x===prev[0]+2));
            if(u<prev[3]&&prev[3]-u===prev[4]-v&&prev[3]-u<=x-prev[0])backward++;
        }
    }
    console.log('VGA frames',frames.length-2,'camera steps',steps,'backward shifts',backward);
    assert(steps>6);assert.equal(backward,0);
    process.exit(0);
}
if(process.argv.includes('--shots')){
    scene(1);scene(3,16);tick(4);scene(4);
    const levels=new Set(),head=ptr('fxTracks');
    let pulse=false,noise=false;
    // Four distinct two-frame presses. Release for two frames in between.
    for(let n=0;n<42;n++){
        cpu.inReg=(n<16&&n%4<2)?191:255;
        for(let i=0;i<104200;i++){
            cpu.tick();
            if((cpu.out&64)&&!(last&64))levels.add(cpu.outx>>4);
            last=cpu.out;
        }
        pulse ||= r[head+11]>0;
        noise ||= r[head+27]>0;
    }
    assert.equal(r[ptr('fired')],4);
    assert(pulse&&noise);
    assert(levels.size>=3);
    console.log('4 taps, 4 shots, both effect lanes,',levels.size,'OUTX levels');
    process.exit(0);
}
const solo=process.argv.includes('--solo');
scene(1);
assert.equal(v('partner'),0);
capture('title');
if(!solo) {
    tick(10,4);tick(10);
    assert.equal(v('partner'),1);
    capture('menu');
}
scene(3,16);
tick(10,16);
assert.equal(v('state'),3);
capture('stage');
tick(4);scene(4,solo?0:128);
assert.equal(v('room'),0);
assert.equal(v('lives'),3);
assert.equal(v('partner'),+!solo);
capture(solo?'solo':'field');
monitor=true;
const start=v('heroX');
wait(()=>v('heroY')===56,220);
if(!solo)wait(()=>v('mateShots')===1,220);
wait(()=>v('kills')===1,320,solo?64:0);
tick(3,129);
wait(()=>v('heroY')<56,32,1);
wait(()=>v('heroY')===56,500,65);
assert(v('heroX')>start);
if(!solo)wait(()=>v('mateX')>start-13,60,65);
assert.equal(v('kills'),1);
monitor=false;
console.log('VGA scans',scans.length,'minimum P1 blue pixels',Math.min(...scans),'missing',scans.filter(n=>n===0).length);
assert(scans.length>60 && scans.every(n=>n>0));
scene(5,16);
const frozen=v('ticks');
tick(18);
assert.equal(v('ticks'),frozen);
scene(4,16);
tick(4);
wait(()=>r[273]===18,1100,65);
capture('pan');
const panStart=simFrames;
let samples=0,stamp=simFrames,previousTick=v('ticks');
const gaps=[],areas=[];
function sample(){
    const n=(v('ticks')-previousTick)&255;
    if(!n)return;
    const dt=simFrames-stamp;
    samples+=n;gaps.push(dt);
    const room=v('room');
    const a=areas[room]??={ticks:0,frames:0};
    a.ticks+=n;a.frames+=dt;
    stamp=simFrames;previousTick=v('ticks');
}
profiling=profile;
wait(()=>{sample();return v('room')===1&&r[273]===128&&!v('busy');},3200,65);
profiling=false;
if(profile)console.log('native clocks/update',Object.fromEntries(Object.entries(cycles).map(([n,c])=>[n,Math.round(c/samples)])));
capture('second');
console.log('scroll',simFrames-panStart,'frames for 110 pixels',samples*cpu.hz/104200/(simFrames-panStart),'draw Hz',samples,'completed, camera Hz',110*cpu.hz/104200/(simFrames-panStart));
assert.equal(v('state'),4);
console.log('Second screen',status());
if(process.argv.includes('--long')){
    const lookup=Object.fromEntries(map.fragments.map(f=>[f.name,f.start]));
    const get=n=>r[lookup[n]];
    const bridges=[[],[]],tunnel=[],exit=[];
    let playing=true,jumpY;
    // Read both registers on the actual draw commit. At a VGA boundary
    // the next camera++ can have run before scrolled++.
    onDraw=()=>assert.equal(r[273],get('camera'));
    onUpdate=()=>{
        const t=get('finish')+256*r[lookup.finish+1]-1;
        if(t>0){
            playing=false;
            if(t===199)jumpY=r[lookup.bodyY]+256*r[lookup.bodyY+1];
            if(t>=200&&t<=252){
                jumpY+=-1040+35*(t-199);
                assert.equal(r[lookup.bodyY]+256*r[lookup.bodyY+1],jumpY);
                assert.equal(v('heroX'),16+((145+t-200)>>1));
            }
            if([62,69,198,253,304,305].includes(t))
                exit.push([t,v('heroX'),r[lookup.bodyY+1]]);
        }
        if(get('tunnelStep')>tunnel.length){
            tunnel.push(get('finish')+256*r[lookup.finish+1]-1);
        }
        const k=get('bridge');
        if(k<2 && (get('phase')||get('section'))){
            const row=[get('section'),get('phase'),get('delay'),get('broken'),get('bridgeCel')];
            if(get('delay')===4&&get('phase')<4){
                const j=get('phase')-1;
                assert(get('clouds')&(1<<j));
                const word=p=>r[p]+256*r[p+1];
                row.push(word(lookup.origin+2*j)-word(lookup.bridges+2*k));
            }
            bridges[k].push(row);
        }
    };
    let peakClouds=0;
    const jumps=[375,406,519,550,669,910,1005,1096,1136,1170,1217,1249,1276,1370,1402,1449,1494];
    let goal=0;
    let prev=v('ticks'),jump=0,lastRoom=1,lastLives=3,gate=false;
    for(let f=0;f<18000 && v('state')===4;f++){
        const dist=get('enemyX')-v('heroX');
        const x=get('camera')+256*r[lookup.camera+1]+v('heroX')-16;
        if(!jump&&!get('inAir')&&!get('edgeFall')&&!get('water')&&!get('dying')&&x>=jumps[goal]){
            goal++;jump=5;
        }
        tick(1,jump?193:v('room')===12&&v('heroX')>=80?73:65);
        if(playing)sample();
        if(jump)jump--;
        if(prev===v('ticks'))continue;
        prev=v('ticks');
        const count=get('clouds').toString(2).split('1').length-1;
        if(count>peakClouds){
            peakClouds=count;
            capture('clouds-'+count);
        }
        // The logic enters a room before the beam-safe screen commit.
        if(v('room')!==lastRoom && get('scrolled'))continue;
        if(v('room')!==lastRoom||v('lives')!==lastLives){
            lastRoom=v('room');lastLives=v('lives');
            console.log('room',lastRoom,'lives',lastLives,'kills',v('kills'),'Y',v('heroY'),'foe',get('enemyKind'),dist,get('enemyY'));
            if(lastRoom===6||lastRoom===12)capture('room-'+(lastRoom+1));
        }
        if(get('gateHP')>0)gate=true;
    }
    gaps.sort((a,b)=>a-b);
    console.log('field',samples,'updates',stamp-panStart,'VGA frames', (samples*cpu.hz/104200/(stamp-panStart)).toFixed(2),'Hz, p95/max gap',gaps[Math.floor(gaps.length*.95)],gaps.at(-1),'room Hz',areas.map(a=>(a.ticks*cpu.hz/104200/a.frames).toFixed(1)).join(' '));
    console.log('end',status(),get('gateHP'),get('tunnelStep'),get('broken'),bridges.map(b=>b.length));
    console.log('peak bridge clouds',peakClouds);assert(peakClouds>=2);
    assert(gate);
    assert.equal(get('bridge'),2);
    assert.equal(get('broken'),255);
    assert.equal(get('gateHP'),0);
    assert.equal(get('tunnelStep'),8);
    console.log('tunnel',tunnel.join(','));
    assert.deepEqual(tunnel,[53,61,69,77,85,93,101,109]);
    console.log('exit',JSON.stringify(exit));
    assert.deepEqual(exit,[[62,84,196],[69,88,196],[198,88,196],
        [253,115,180],[304,140,180],[305,140,180]]);
    scene(7,64);
    if(process.argv.includes('--trace-bridges'))console.log('bridge-trace',JSON.stringify(bridges));
    tick(6);capture('clear');
    scene(1,16);
    assert.equal(r[257],0);
}
