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
const batch=process.argv.includes('--batch');
const decks=process.argv.includes('--decks');
const featureMasks={portable:1,window:5,tones:13,tiles:29,sustain:61,runs:125};
const romFeatures={rim:1,scroll:3,rows3:3,window:7,tones:15,tiles:31,sustain:63,runs:127,unpack:255,pairs:255,place:255,compact:255};
const variants=['batch','decks','strips','columns','optimized','preview5',...Object.keys(featureMasks)].filter(k=>process.argv.includes('--'+k));
assert(variants.length<=1,'select one rendering experiment');
const auditDrawing=process.argv.includes('--render-audit');
if(auditDrawing){
    assert(process.argv.includes('--demo')&&process.argv.includes('--profile'),'--render-audit needs --demo --profile');
    assert(!variants.length||['optimized','preview5',...Object.keys(featureMasks)].includes(variants[0]),'audit needs the reference or integrated build');
}
const game=(mode===2?'contra':'contra-m'+mode)+(variants.length?'-'+variants[0]:'');
const gt=file(game+'.gt1');
const map=JSON.parse(file(game+'.gt1.map.json'));
const sha=b=>createHash('sha256').update(b).digest('hex');
assert.equal(sha(rom),ROM_128K7S8);
assert.equal(sha(gt),map.sha256);
// Always authenticate the standard image. An explicit lab run also
// requires the independently pinned native build in this worktree.
const experiment=process.argv.find(x=>x.startsWith('--rom-lab='))?.split('=')[1];
const selectedMask=(featureMasks[variants[0]]??0)&(romFeatures[experiment]??0);
const viewportMask=variants.some(k=>['tiles','sustain','runs'].includes(k))?20:4;
const windowActive=(selectedMask&viewportMask)===viewportMask;
const compareBlit=process.argv.includes('--blit-test');
let image=rom,lab;
if(experiment!==undefined){
    const {loadExperiment}=await import('../rom/experiments/blit-test.mjs');
    lab=loadExperiment(experiment);
    if(!compareBlit)image=lab;
    console.log('ROM experiment',experiment,sha(lab));
}else assert(!compareBlit,'specify a pinned --rom-lab variant');
const cpu=new Gigatron({ramAddressWidth:17});
const r=cpu.ram;
const ptr=n=>map.fragments.find(f=>f.name===n).start;
const addr=Object.fromEntries(['state','ticks','room','partner','busy','heroX','heroY','mateX','mateShots','enemyHP','lives','kills'].map(n=>[n,ptr(n)]));
const v=n=>r[addr[n]];
const status=()=>Object.fromEntries(Object.keys(addr).map(n=>[n,v(n)]));
r.fill(0);
for(let i=0;i<cpu.rom.length;i++)cpu.rom[i]=image.readUInt16BE(2*i);
const exec=findSysExec(cpu);
let boots=0;
for(let i=0;i<cpu.hz && boots<2;i++){
    cpu.tick();
    if(cpu.pc===0xaf || cpu.nextpc===exec) boots++;
}
assert.equal(boots,2);
loadGt1(cpu,new DataView(gt.buffer,gt.byteOffset,gt.length));
if(compareBlit){
    const {compare}=await import('../rom/experiments/blit-test.mjs');
    compare(cpu,lab);
    process.exit(0);
}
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
if(process.argv.includes('--probe-test')){
    assert.equal(experiment,'runs');
    assert.equal(game,'contra-runs');
    const pc=()=>r[22]+256*r[23];
    let budget=104200*60;
    while(--budget&&!(cpu.pc===0x307&&pc()===ptr('probe_blit')))cpu.tick();
    assert(budget,'missing feature lookup');
    const initial={...cpu},ram=r.slice(),tag=cpu.rom.slice(0x9f0,0x9f5);
    assert.deepEqual(Array.from(tag,x=>x&255),[71,84,82,1,127]);
    function check(index,value,expected){
        Object.assign(cpu,initial);
        r.set(ram);
        cpu.rom.set(tag,0x9f0);
        cpu.rom[0x9f0+index]=(tag[index]&0xff00)|value;
        let clocks=104200;
        do {
            cpu.tick();
            assert(cpu.pc<0xf000,'extension called during discovery');
        } while(--clocks&&(cpu.pc!==0x307||names[pc()]==='probe_blit'));
        assert(clocks&&names[pc()]==='main','probe did not return to main');
        assert.equal(r[24]+256*r[25],expected,'field '+index+' byte '+value);
    }
    for(let value=0;value<256;value++){
        check(4,value,value&125);
        for(let i=0;i<4;i++)if(value!==(tag[i]&255))check(i,value,0);
    }
    console.log('Verified 256 feature masks and 1020 invalid signatures or ABI versions');
    process.exit(0);
}
const cycles={};
let profiling=false;
const logic=ptr('logicFrame');
let simFrames=0,onUpdate=null,onDraw=null,onScan=null;
function tick(n,key=0) {
    cpu.inReg=key^255;
    simFrames+=n;
    if(profiling && !onUpdate)for(let i=0;i<n*104200;i++){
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
            if(profiling && !(i&31)){
                const name=names[(r[23]<<8)|r[22]];
                cycles[name]=(cycles[name]||0)+32;
            }
            if(r[logic]!==prev){prev=r[logic];onUpdate();}
            if(onDraw&&r[addr.ticks]!==draw){draw=r[addr.ticks];onDraw();}
        }
    }
    else if(monitor)for(let i=0;i<n*104200;i++){cpu.tick();scan();}
    else for(let i=0;i<n*104200;i++)cpu.tick();
    if(onScan)onScan(n);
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
    const centered=windowActive&&(id===4||id===5);
    assert.deepEqual([...r.slice(10,13)],[null,[10,10,246],[246,centered?251:10,246],[246,246,246]][mode]);
    console.log('state',id,'frames',frames,'mode',mode,'partner',v('partner'),'lives',v('lives'));
}
function capture(name,width=160,height=120,scale=4) {
    if(!process.argv.includes('--capture'))return;
    const word=x=>{const s=Buffer.alloc(4);s.writeUInt32BE(x);return s;};
    const chunk=(type,data)=>{
        const bytes=Buffer.concat([Buffer.from(type),data]);
        return Buffer.concat([word(data.length),bytes,word(crc32(bytes))]);
    };
    const rows=[];
    for(let y=0;y<height;y++){
        const row=[0];
        for(let x=0;x<width;x++){
            const c=r[256*(8+y)+((x+(y>=8?r[273]:0))&255)];
            for(let j=0;j<scale;j++)row.push(85*(c&3),85*((c>>2)&3),85*((c>>4)&3));
        }
        for(let j=0;j<scale;j++)rows.push(Buffer.from(row));
    }
    writeFileSync(join(base,'contra-'+name+'.png'),Buffer.concat([
        Buffer.from('89504e470d0a1a0a','hex'),
        chunk('IHDR',Buffer.concat([word(width*scale),word(height*scale),Buffer.from([8,2,0,0,0])])),
        chunk('IDAT',deflateSync(Buffer.concat(rows))),chunk('IEND',Buffer.alloc(0))]));
}
if(process.argv.includes('--boot')){
    // Sample the stock ROM's physical VGA stream from the GT1 entry.
    // The first 160 columns of every scanline must start on a blank page.
    for(let y=0;y<120;y++){
        const offset=256*r[256+2*y];
        assert.equal(r[257+2*y],0);
        assert(!r.slice(offset,offset+160).some(Boolean));
    }
    const scans=[];
    let cur,rolling=false;
    for(let i=0;i<104200*450;i++){
        cpu.tick();
        const val=cpu.out,fall=last&~val,c=val&63;
        if(fall&128){
            if(v('state')===1&&!v('busy'))break;
            cur={pixels:new Uint8Array(160*480),shift:0};
            scans.push(cur);line=-1;
        }
        if(fall&64){line++;col=0;}
        if(cur&&line===34)cur.shift=r[257];
        if(cur&&line>=35&&line<515&&col>=36&&col<196)
            cur.pixels[(line-35)*160+col-36]=c;
        col++;last=val;
    }
    assert.equal(v('state'),1);
    let first=-1,checked=0;
    for(const [n,{shift,pixels}] of scans.entries()){
        if(shift)rolling=true;
        for(let i=0;i<pixels.length;i++){
            const x=(i%160+shift)&255,y=Math.floor(i/640);
            if(pixels[i]&&first<0)first=n;
            if(!rolling||shift>=112&&shift<144&&x>=112){
                assert.equal(pixels[i],0);
            }else if(pixels[i]||!(Math.floor(i/160)&3)){
                if(!pixels[i]&&x>=34&&x<42&&y>=72&&y<77)continue;
                const expected=r[(8+y)*256+x];
                if(pixels[i]!==expected)assert.fail(JSON.stringify({n,shift,x,y,actual:pixels[i],expected}));
            }
            checked++;
        }
    }
    assert(first>0&&first<scans.length-100);
    console.log('Black frames',first,'boot scans',scans.length,'pixels checked',checked);
    // Start manually just before attract mode takes over.
    tick(290);tick(3,16);wait(()=>v('state')===3&&!v('busy'),30);
    tick(6);tick(3,128);wait(()=>v('state')===4&&!v('busy'),110);
    assert.equal(v('lives'),3);
    tick(100);scene(5,16);tick(3);
    const music=ptr('tracks'),frozen=r.slice(music,music+64);
    assert(r[0x1fa]<127);
    tick(40);
    assert.deepEqual([r[0x1fa],r[0x2fa],r[0x3fa],r[0x4fa]],[127,127,127,127]);
    assert.deepEqual(r.slice(music,music+64),frozen);
    scene(4,16);tick(12);
    assert.notDeepEqual(r.slice(music,music+64),frozen);
    process.exit(0);
}
if(process.argv.includes('--quick-back')){
    scene(1);tick(4,8);tick(5);scene(2,128);tick(8);
    // A on BACK, then a short Start tap entirely inside the title redraw.
    tick(4,8);tick(6);tick(5,128);tick(4);tick(3,16);
    wait(()=>v('state')===3&&!v('busy'),95);
    tick(5);scene(4);
    assert.equal(v('partner'),0);
    assert.equal(r[ptr('demo')],0);
    process.exit(0);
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
    // Latch Right before the first field NMI, independently of the card render time.
    scene(1);scene(3,16);tick(5);scene(4,1);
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

// Audio diagnostics can run longer than the title timeout. Use the
// game's sound-test screen to keep the mixer running without attract play.
function audioLab(){
    // Keep stdout reserved for the JSON consumed by the comparison tools.
    wait(()=>v('state')===1&&!v('busy'),520);
    tick(4,8);tick(5);
    wait(()=>v('state')===2&&!v('busy'),100,128);
    tick(8);
    assert.equal(v('state'),2);
}
// Diagnostic capture. Let the game decode and mix every effect. Only
// silence the other DACs, then sample the real ROM's OUTX at HSYNC.
if(process.argv.includes('--shot-test')){
    audioLab();
    const next=ptr('mix_osc'),req=ptr('fxReq'),fx=ptr('fxTracks')+10;
    const output={},wave=ptr('toneCache')+8;
    for(const [id,code,count] of [[1,10,53],[2,25,49],[3,82,76],[4,84,32],
            [7,3,6],[8,31,65],[9,12,50],[10,18,41]]){
        const rows=[];
        r[ptr('songReq')]=5;
        r[req]=id;
        let active=false;
        for(let i=0;i<104200*(count+6)&&rows.length<count;i++){
            cpu.tick();
            const pc=r[22]+256*r[23];
            if(pc===next&&!r[req])active=true;
            if(active&&names[pc]==='play_tick'){
                rows.push([r[fx+1]&207,r[0x1fa],r[0x1fc]+128*r[0x1fd],r[wave]]);
                active=false;
            }
        }
        assert.equal(rows.length,count);
        output[code]=rows;
    }
    console.log(JSON.stringify(output));
    process.exit(0);
}

if(process.argv.includes('--noise-test')){
    audioLab();
    const next=ptr('mix_osc'),req=ptr('fxReq'),fx=ptr('fxTracks')+26;
    const result={table:Array.from({length:64},(_,i)=>r[0x700+4*i]),effects:{}};
    for(const [id,code,count] of [[6,0x25,140],[5,0x24,55],[1,10,34],[9,12,32],[3,0x52,67],[10,0x12,39],[7,3,5]]){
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
if(process.argv.includes('--options')||process.argv.includes('--demo')||process.argv.includes('--idle')){
    const read=n=>r[ptr(n)],word=n=>read(n)+256*r[ptr(n)+1];
    function tap(key){tick(4,key);tick(5);}
    // Compare the centered image at the exact tick publication, before
    // any writes from the next draw. Ignore off-screen scratch and high
    // color bits. This metric excludes a completed but unchanged pose.
    let compareFrame,changed=0,completed=0;
    if(process.argv.includes('--unique')){
        assert(profile&&process.argv.includes('--demo'));
        const previous=new Uint8Array(128*120);
        compareFrame=()=>{
            let diff=0,k=0;
            for(let y=0;y<120;y++){
                const p=(8+y)*256,dx=y<8?0:r[273];
                for(let x=16;x<144;x++,k++){
                    const color=r[p+((x+dx)&255)]&63;
                    diff|=previous[k]^color;
                    previous[k]=color;
                }
            }
            return Number(diff!==0);
        };
    }
    // Count from field entry to destruction of the core. Include the
    // approach to the first scroll and overlapping drops only once.
    if(profile&&process.argv.includes('--demo')){
        const audit=auditDrawing?await import('./contra-render-audit.mjs'):null;
        const study=(audit||process.argv.includes('--render-study'))?await import('./contra-render-study.mjs'):null;
        let transfers;
        const item=ptr('drop'),stride=map.fragments.find(f=>f.name==='drop').end-item;
        const starts=[null,null],sections={};
        const measure=(name,dt,dd)=>{
            const s=sections[name]??={frames:0,draws:0,ticks:0,stall:0,gap:0,slow:0};
            s.frames++;s.draws+=dd;s.ticks+=dt;
            // Attribute the whole interval to the scene at presentation.
            if(dd && frames-lastDraw>=5)s.slow++;
            s.gap=dd?0:s.gap+1;
            s.stall=Math.max(s.stall,s.gap);
        };
        let started=false,prev=0,last=0,draws=0,ticks=0,frames=0,air=0,lastDraw=0;
        onScan=n=>{
            if(v('state')!==4||v('busy'))return;
            if(!started){
                if(featureMasks[variants[0]]){
                    const selected=r[ptr('romPath')];
                    console.log('ROM patch path',selected);
                    assert.equal(selected,selectedMask);
                }
                started=true;prev=v('ticks');last=r[logic];
                if(compareFrame){
                    compareFrame();
                    onUpdate=()=>{};
                    onDraw=()=>{changed+=compareFrame();completed++;};
                }
                transfers=study?.traceTransfers(cpu,names,audit?.auditDrawing(cpu,names,ptr,map.artCode),map.artCode);
                return;
            }
            assert.equal(n,1);
            const dt=(r[logic]-last)&255,dd=(v('ticks')-prev)&255;
            ticks+=dt;last=r[logic];
            draws+=dd;prev=v('ticks');
            frames++;
            let falling=false;
            for(let i=0;i<2;i++){
                const p=item+i*(stride/2);
                if(r[p+8]&&!r[p+11]&&r[p+14]!==1){
                    if(!starts[i])starts[i]=[ticks,frames,r[p+10]];
                    falling=true;
                }else if(starts[i]){
                    const [t,f,type]=starts[i];
                    console.log('reward','RMFSL'[type],ticks-t,'logic',frames-f,'VGA');
                    starts[i]=null;
                }
            }
            const cam=word('camera');
            measure('all',dt,dd);
            transfers?.(cam,read('clouds'),word('finish'),addr.ticks);
            if(falling){air++;measure('air',dt,dd);}
            if(read('clouds'))measure('blast',dt,dd);
            if(cam>=320&&cam<576)measure('bridges',dt,dd);
            if(cam>=1161&&cam<1175)measure('crossing',dt,dd);
            if(r[item+8]&&r[item+stride/2+8])measure('two',dt,dd);
            if(dd)lastDraw=frames;
            if(word('finish')){
                for(const [name,s] of Object.entries(sections)){
                    const hz=cpu.hz/104200/s.frames;
                    console.log('section',name,s.frames,'scans',s.draws,'draws',
                        (s.ticks*hz).toFixed(2),'logic Hz',(s.draws*hz).toFixed(2),'draw Hz',s.stall,'max gap',s.slow,'intervals >=5 scans');
                }
                const rate=cpu.hz/104200/frames;
                if(compareFrame){
                    assert.equal(completed,draws);
                    console.log('Verified gameplay images',changed,'changed of',draws,(changed*rate).toFixed(2),'per second');
                }
                console.log('showcase performance',frames,'scans',ticks,'ticks',draws,'draws',
                    (ticks*rate).toFixed(2),'logic Hz',(draws*rate).toFixed(2),'draw Hz',air,'reward scans');
                // Keep the fixed-work benchmark above and also measure
                // every draw through the last tunnel and exit animation.
                const gate=frames;
                onScan=n=>{
                    assert.equal(n,1);
                    if(v('state')!==4||v('busy')){
                        assert.equal(read('tunnelStep'),8);
                        assert(frames>gate);
                        draws+=(v('ticks')-prev)&255;
                        if(compareFrame){
                            assert.equal(completed,draws);
                            console.log('Verified stage images',changed,'changed of',draws,
                                (changed*cpu.hz/104200/frames).toFixed(2),'per second');
                        }
                        console.log('section complete',frames,'scans',draws,'draws',
                            (draws*cpu.hz/104200/frames).toFixed(2),'draw Hz',frames-gate,'exit scans');
                        onScan=null;
                        return;
                    }
                    frames++;
                    draws+=(v('ticks')-prev)&255;
                    prev=v('ticks');
                };
            }
        };
    }
    scene(1);capture('title');
    if(process.argv.includes('--idle')){
        // Cold boot through actual field play, no input or RAM injection.
        const arm=()=>{
            // Observe the actual noise voice, independently of the title counter.
            const blast=ptr('fxTracks')+16;
            const playing=()=>r[blast]||r[blast+1];
            wait(playing,180);
            const start=simFrames;
            wait(()=>!playing(),170);
            // Mode 1 can process two mixer ticks between consecutive VGA samples.
            assert(Math.abs(simFrames-start-140)<=1);
            assert.equal(word('idle'),0);
            return simFrames;
        };
        const menuReady=simFrames,start=arm();
        tick(296);
        assert.equal(v('state'),1);
        assert.equal(read('demo'),0);
        wait(()=>read('demo')===1,10);
        const elapsed=simFrames-start;
        assert(elapsed>=299 && elapsed<=302);
        assert.equal(word('idle'),300);
        assert.equal(read('demoEnabled'),0);
        scene(4);
        assert.equal(v('partner'),0);
        console.log('title blast end',start-menuReady,'idle trigger',elapsed,'field',simFrames-start);
        wait(()=>word('camera')>0 && read('fired')>0 && v('heroX')===80,400);
        console.log('AI running and shooting',word('camera'),read('fired'));
        capture('attract');
        if(!process.argv.includes('--demo')){
            scene(1,128);tick(5);assert.equal(read('demo'),0);
            arm();tick(240);tap(2);tick(280);
            assert.equal(v('state'),1);assert.equal(read('demo'),0);
            assert(word('idle')>=280 && word('idle')<300);
            wait(()=>read('demo')===1,24);
            scene(4);scene(1,128);tick(5);
            scene(3,16);assert.equal(read('demo'),0);
            process.exit(0);
        }
    }else{
        tap(4);tap(4);scene(2,128);tick(5);capture('options');
        assert.equal(read('demoEnabled'),0);
        if(process.argv.includes('--options')){
            // A large clear-and-redraw would briefly erase these fixed labels.
            const ink=[];
            for(const row of [32,48,64,80])for(let x=34;x<72;x++){
                const p=256*(8+row)+x;
                if(r[p])ink.push(p);
            }
            assert(ink.length>20);
            for(const key of [1,2,4,8]){
                for(let f=0;f<8;f++){
                    cpu.inReg=f<4?255^key:255;
                    for(let i=0;i<104200;i++){
                        cpu.tick();
                        if(!(i&255))for(const p of ink)assert.equal(r[p],63);
                    }
                }
            }
        }
        tap(128);assert(word('fxTracks'));assert.equal(word('tracks'),0);
        tap(2);assert.equal(read('soundChoice'),9);
        tap(4);tap(1);tap(128);
        assert(word('tracks'));assert.equal(word('fxTracks'),0);
        tap(4);tap(128);assert.equal(read('demoEnabled'),1);capture('options-on');
        scene(1,64);tick(5);
        if(process.argv.includes('--mate'))tap(4);
        scene(3,16);tick(5);scene(4);
        assert.equal(read('demo'),1);
        if(!process.argv.includes('--demo')){
            tick(150,18);
            assert.equal(v('state'),4);assert(v('heroX')>40);
            // Mode 1 has only one vCPU scanline. P1 is still approaching
            // the scroll threshold after 150 VGA frames in that mode.
            if(mode===1)wait(()=>word('camera')>0,160);
            assert(word('camera')>0);
            scene(1,128);tick(8);assert.equal(read('demo'),0);
            assert.equal(read('demoEnabled'),1);
            process.exit(0);
        }
    }
    const seen=new Set(),loot=[],released=[],cleared=[];
    const drop=ptr('drop'),lastDrop=[false,false];
    const stride=(map.fragments.find(f=>f.name==='drop').end-drop)/2;
    const lastY=[0,0];
    // Compare every published letter to the initial cache, including
    // high arcs that previously retired the slot until Y returned to 12.
    const auditFaces=process.argv.includes('--badge-faces');
    const atlas=r.slice(0x800,0x1000);
    let faces=0,highFaces=0;
    // oldY describes the last rendered pose. Sampling it with the
    // live physics flags on a VGA boundary can mix two updates, e.g.
    // the item is already at rest but its landing has not been drawn.
    let moves=0,airMoves=0,largest=0;
    onUpdate=()=>{};
    const publish=onDraw;
    onDraw=()=>{
        publish?.();
        for(let j=0;j<2;j++){
            const p=drop+j*stride;
            const slot=j?6:1;
            const id=r[ptr('oldPose')+slot];
            const y=r[ptr('oldW')+slot]&&id>=124&&id<=129?r[ptr('oldY')+slot]:0;
            if(auditFaces && r[p+8]>=22 && r[p+8]<=138 && !r[p+11] && r[p+9]<=116){
                const expected=[128,129,126,124,125,127][r[p+10]];
                const x=r[p+8]+word('camera')-6;
                assert.equal(id,expected);
                assert.equal(y,Math.max(12,r[p+9])-4);
                for(let j=2;j<=6;j++)for(let i=3;i<=8;i++){
                    assert.equal(r[(y+j+8)*256+((x+i)&255)],atlas[j*256+184+12*(id-124)+i],
                        'badge '+id+' slot '+slot+' camera '+word('camera')+' at '+i+','+j);
                }
                faces++;
                if(r[p+9]<12)highFaces++;
            }
            if(y&&lastY[j]&&y!==lastY[j]){
                moves++;
                if(r[p+8]&&!r[p+11]&&!r[p+14])airMoves++;
                largest=Math.max(largest,Math.abs(y-lastY[j]));
            }
            lastY[j]=y;
        }
    };
    const medals=map.fragments.some(f=>f.name==='hudTiles');
    const equipped=new Set(),visible=new Set();
    let pairs=0;
    const legible=slot=>{
        const id=r[ptr('oldPose')+slot];
        if(!r[ptr('oldW')+slot]||id<124||id>129)return false;
        const src=0x08b8+12*(id-124);
        const x=16+r[ptr('oldX')+2*slot],y=8+r[ptr('oldY')+slot];
        const screenX=(x-word('camera'))&255;
        if(screenX<16||screenX>132)return false;
        for(let row=1;row<=6;row++)for(let col=3;col<=8;col++)
            if(r[src+row*256+col]!==r[(y+row)*256+((x+col)&255)])return false;
        visible.add('SLFBRM'[id-124]);
        return true;
    };
    const iconMatches=(x,id)=>{
        const src=0x08b8+12*(id-124);
        for(let y=0;y<8;y++)for(let col=0;col<12;col++)
            if(r[src+y*256+col]!==r[0x800+x+y*256+col])return false;
        return true;
    };
    let lives=v("lives"),previousKills=0;
    let photo='',delay=0;
    const highlights=new Map([[7,'machine'],[10,'air-catch'],[34,'vault'],[43,'flame'],[72,'double'],[93,'plunge'],[110,'wall']]);
    // Before the fort, kills and pickups are the only scoring events.
    // A kill increments kills before adding points, so sample increases only.
    // Sample every scan, including the ones used for turret screenshots.
    for(let i=0;i<24000&&v('state')===4;i++){
        tick(1);
        for(let j=0;j<2;j++){
            const p=drop+j*stride;
            const falling=r[p+8]&&!r[p+11];
            if(falling&&!lastDrop[j])released.push('RMFSL'[r[p+10]]);
            lastDrop[j]=falling;
        }
        const first=legible(1),second=legible(6);
        if(first&&second&&++pairs===4)capture('demo-pair');
        if(v('room')<12 && word('points')>10*(v('kills')+loot.length)){
            loot.push(read('rapid')?'R':' MFSL'[read('weapon')]);
            console.log('pickup',loot.length,loot.at(-1),word('camera'));
        }
        if(read('weapon')===1&&(medals||iconMatches(44,129)))equipped.add('M');
        if(read('weapon')===3&&(medals||iconMatches(44,124)))equipped.add('S');
        if(read('rapid')&&(medals||iconMatches(58,128)))equipped.add('R');
        if(v('kills')!==previousKills){
            previousKills=v('kills');
            const kind=read('enemyKind');
            cleared.push([4,7].includes(kind)?read('gunSite'):kind);
        }
        if(v('lives')!==lives){
            lives=v('lives');
            console.log('hit',word('camera')+v('heroX')-16,v('heroY'),read('enemyX'),read('enemyY'),read('goal'));
        }
        if(delay && !--delay)capture(photo);
        const cue=read('goal');
        if(highlights.has(cue)){
            photo='demo-'+highlights.get(cue);delay=12;
            highlights.delete(cue);
        }
        if(![4,7].includes(read('enemyKind'))||!v('enemyHP'))continue;
        const site=read('gunSite'),cel=read('gunCel');
        if(!seen.has(site)&&cel===4){
            seen.add(site);console.log('turret',site,word('camera'),v('lives'));
            photo='turret-'+site;delay=4;
        }
    }
    console.log('demo end',status(),word('camera'),read('goal'),seen.size);
    assert.equal(v('state'),7);
    console.log('showcase',loot.join(''),cleared.join(','),'points',word('points'),'cannons',word('cannon'));
    console.log('released',released.join(''),'badge moves',moves,'airborne',airMoves,'max step',largest);
    console.log('visible', [...visible].sort().join(''),pairs,'paired scans');
    if(auditFaces){
        console.log('complete faces',faces,'above HUD boundary',highFaces);
        assert(faces>300&&highFaces>20);
    }
    assert.deepEqual([...visible].sort(),['F','L','M','R','S']);
    assert(pairs>0);
    assert.deepEqual([...equipped].sort(),['M','R','S']);
    assert.equal(released.join(''),'MRSFSLR');
    assert(moves>=179&&airMoves>=175&&largest<=4,'sparse badge motion');
    assert.equal(seen.size,8);
    assert.equal(v('lives'),3);
    assert.equal(loot.join(''),medals?'MRSFSR':'MRSSR');
    assert.equal(read('weapon'),3);
    assert.equal(read('rapid'),1);
    assert.equal(read('opened'),3);
    assert.equal(read('wave'),22);
    assert.deepEqual(cleared,[5,5,5,6,5,6,21,6,6,6,22,23,24,25,6,26,27,28,6,6]);
    assert.equal(v('kills'),20);
    assert.equal(word('cannon'),0);
    assert.equal(read('gateHP'),0);
    assert.equal(word('points'),medals?960:950);
    if(v('partner'))assert(v('mateShots')>0);
    scene(1);
    process.exit(0);
}

// Measure actual OUTX with one oscillator audible at a time. Use
// identical first-order DC rejection for the WebNES and GT captures.
if(process.argv.includes('--balance')){
    audioLab();
    const ram=r.slice(),saved={...cpu},out={};
    for(const [song,count] of [[1,284],[2,480]]){
        out[song]=[];
        for(let channel=1;channel<=3;channel++){
            Object.assign(cpu,saved);r.set(ram);r[ptr('songReq')]=song;
            let bias=15,prev=0,energy=0,samples=0;
            for(let i=0;i<count*104200;i++){
                for(let n=1;n<=4;n++)if(n!==channel)r[n*256+250]=127;
                cpu.tick();
                if(cpu.out&64&&!(prev&64)){
                    const x=cpu.outx>>4;
                    bias+=(x-bias)*0.01;
                    energy+=(x-bias)**2;samples++;
                }
                prev=cpu.out;
            }
            out[song].push(Math.sqrt(energy/samples));
        }
    }
    console.log(JSON.stringify(out));process.exit(0);
}

// Test-only entry into the same music command queue used by the game.
if(process.argv.includes('--score-test')){
    audioLab();
    const next=ptr('mix_osc'),head=ptr('tracks');
    const trace={},levels=new Set();
    const wave=n=>Array.from({length:64},(_,i)=>r[0x700+4*i+n]);
    const patterns=['01000000','01100000','01111000','10011111'].map(t=>[...t].map(x=>x.repeat(8)).join(''));
    const gains=ptr('volume'),noise=wave(0);
    const masks=new Set();
    assert.equal(noise.filter(x=>x===63).length,32);
    assert.equal(noise.filter(x=>x===0).length,32);
    const periods=new Set(),duties=[new Set(),new Set()];
    const tri=Array.from({length:64},(_,i)=>{
        const step=(i<32?31-i:i-32)>>1;
        return step*4+(step>>2);
    });
    function output(){
        const row=[0,1,2,3].flatMap(n=>[r[head+16*n+2],r[head+16*n+10],r[head+16*n+11]]);
        for(let n=0;n<4;n++){
            const reg=0x1fa+256*n;
            if(n===3)assert.equal(r[reg+1]&3,0);
            else assert.equal(r[reg+1],[2,3,1][n]);
            const fx=ptr('fxTracks')+26;
            const level=n===3&&r[fx]?r[fx+1]:row[3*n+2];
            assert.equal(r[reg],r[(n<2?ptr('pulseGain'):gains)+level]);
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
if(process.argv.includes('--turrets')){
    // Use a normal AI route and inject only the last collision at each
    // emplacement. Verify both the CPU map and the bank used by stream.
    scene(1);r[ptr('demoEnabled')]=1;scene(3,16);scene(4);
    const word=p=>r[p]+256*r[p+1],read=n=>r[ptr(n)];
    for(let site=21;site<=28;site++){
        wait(()=>read('gunSite')===site&&read('gunCel')===4&&v('enemyHP')>0,3600);
        const code=read('enemyKind')===7&&read('gunAttr')?23:22;
        const n=word(ptr('sites')+2*site),target=r[ptr('changes')+code];
        const savedCPU={...cpu},savedRam=r.slice();
        r[addr.enemyHP]=1;
        const p=ptr('shots');
        r[p]=read('enemyX');r[p+1]=read('enemyY')-8;
        r[ptr('velocity')]=r[ptr('velocity')+1]=0;
        wait(()=>!v('enemyHP')&&r[0x14200+n]===target,80);
        assert.equal(read('gunWait'),0);
        console.log('Destroyed',site,'backing',code);
        // Resume the exact unmodified AI path for the next site.
        Object.assign(cpu,savedCPU);
        r.set(savedRam);
    }
    process.exit(0);
}
if(process.argv.includes('--underlay')){
    scene(1);
    const solo=process.argv.includes('--solo');
    if(!solo){tick(10,4);tick(10);}
    scene(3,16);tick(5);scene(4);
    const word=p=>r[p]+256*r[p+1],camera=ptr('camera');
    const tiles=0x14200,shape=0x14500,under=ptr('under');
    const px=ptr('oldX'),py=ptr('oldY'),width=ptr('oldW'),height=ptr('oldH');
    const offsets=[new Set(),new Set()];
    let pixels=0,checks=0,rolls=0;
    let prev=0;
    onUpdate=()=>{};
    onDraw=()=>{
        const cam=word(camera);
        if(cam<4||cam>126)return;
        for(let k=solo?5:4;k<=5;k++){
            const sx=word(px+2*k),sy=r[py+k]-8,d=word(under+2*k);
            const w=r[width+k],h=r[height+k];
            assert(d%256>=208 && d%256<=224 && d%256+w<=240);
            offsets[k-4].add(d%256);
            if(k===5){
                if(prev-d>10)rolls++;
                prev=d;
            }
            for(let j=0;j<h;j++)for(let i=0;i<w;i++){
                const x=sx+i,y=sy+j,id=r[tiles+(x>>4)*7+(y>>4)];
                const q=shape+id*8+((y&8)>>1)+((x&8)>>2);
                const expected=r[32768+word(q)+(x&7)+256*(y&7)];
                const actual=r[32768+d+256*j+i];
                assert.equal(actual,expected,JSON.stringify({cam,k,x,y,d,id,actual,expected}));
                pixels++;
            }
            checks++;
        }
    };
    wait(()=>word(camera)>=128,1600,65);
    assert(rolls>3 && offsets[1].size>=8);
    if(!solo)assert(offsets[0].size>=8);
    console.log('Verified',checks,'underlays',pixels,'pixels',rolls,'P1 window resets');
    process.exit(0);
}
if(process.argv.includes('--masks')){
    // Replay the same real call site for all specialized blitters.
    // Compare the entire scratch patch, including untouched holes.
    scene(1);scene(3,16);tick(5);scene(4);
    const word=p=>r[p]+256*r[p+1],paint=ptr('paint'),pics=ptr('pics');
    let budget=104200*40;
    while(--budget && !(word(22)===paint && names[word(26)]==='actor'))cpu.tick();
    assert(budget);
    const save={...cpu},ram=r.slice(),dst=0x10e0;
    let count=0;
    for(let id=0;id<146;id++){
        const address=word(pics+2*id);
        const leaf=map.artCode?.[id];
        if(!leaf&&!map.fragments.some(f=>f.name==='mask'+address)&&!(variants.includes('runs')&&[108,109].includes(id)))continue;
        Object.assign(cpu,save);r.set(ram);
        r[160]=dst&255;r[161]=dst>>8;r[162]=address&255;r[163]=address>>8;
        const patch=new Uint8Array(1024);
        for(let i=0;i<1024;i++)patch[i]=r[dst+(i>>5)*256+(i&31)]=64+(i&63);
        if(!leaf)for(let p=32768+address;r[p+2];p+=3+r[p+2])
            patch.set(r.subarray(p+3,p+3+r[p+2]),r[p]+32*r[p+1]);
        let left=104200;
        // Scanout briefly maps program RAM even inside an art-bank leaf.
        while(--left && (cpu.pc!==0x307||cpu.bank!==0||names[word(22)]!=='actor'))cpu.tick();
        assert(left,'blitter did not return '+id);
        if(leaf){
            assert.equal(leaf.start,address);
            const actual=patch.map((_,i)=>r[dst+(i>>5)*256+(i&31)]);
            assert.equal(sha(actual),leaf.sha256,'banked pose '+id);
        }else for(let i=0;i<1024;i++)assert.equal(r[dst+(i>>5)*256+(i&31)],patch[i],'pose '+id+' pixel '+i);
        count++;
    }
    assert.equal(count,map.artCode?17:11);
    console.log('Verified',count,'masks against art bank');
    process.exit(0);
}
if(process.argv.includes('--patches')){
    // Compare every rebuilt patch against the unmodified atlas, before
    // paint() adds the sprite. GLCC passes the five words in R8..R12.
    scene(1);scene(3,16);tick(5);scene(4);
    wait(()=>v('room')===2&&r[273]===44,5500,65);
    const tiles=0x14200,shape=0x14500,start=ptr('rebuild');
    const word=p=>r[p]+256*r[p+1];
    if(decks){
        // Reconstruct both bridges from the runtime tile updates, independently
        // of the packed copy list. Check all rows, including the shared skyline.
        const layout=r.slice(tiles,shape);
        let checked=0;
        for(let b=0;b<2;b++)for(let section=0;section<4;section++){
            const center=word(ptr('bridges')+b*2)+section*16;
            const pos=(center>>4)*7+3;
            for(let phase=0;phase<2;phase++){
                const code=r[ptr('bridge_tiles')+section*2+phase];
                if(code)layout[pos+7*(phase-1)]=r[ptr('changes')+code];
            }
            const key=[20,22,23].indexOf(layout[pos]);
            assert(key>=0);
            for(let j=0;j<24;j++)for(let k=0;k<32;k++){
                const x=center-8+k,y=40+j,id=layout[(x>>4)*7+(y>>4)];
                const q=shape+id*8+((y&8)>>1)+((x&8)>>2);
                const band=j<8?key*8:48+key*64+(j>=16?32:0);
                assert.equal(r[0x17800+band+k+(j&7)*256],r[32768+word(q)+(x&7)+(y&7)*256],
                    'cached deck '+b+' section '+section+' pixel '+k+','+j);
                checked++;
            }
        }
        console.log('Verified',checked,'preloaded bridge pixels');
    }
    const bridgeStart=ptr('bridge_base');
    // fast.s groups these low-memory descriptors under mateDest.
    // The cache tag occupies the first word of that BSS fragment.
    const cache=ptr('mateDest');
    const smoke=ptr('paint_smoke'),offsets=ptr('cloudOffset'),pics=ptr('pics');
    let job=null,hits=0,pixels=0,bridges=0,shortened=0,narrow=0,bursts=0,painting=null;
    let saved=null,backups=0;
    cpu.inReg=190;
    for(let i=0;i<104200*510;i++){
        cpu.tick();
        const pc=word(22);
        if(!job&&pc===start&&names[word(26)]==='actor'){
            job=[word(160),word(162),word(164),word(166),word(168)];
            if(batch)saved=[word(170),word(172),r[174],r[175]];
        }
        if(!job&&pc===bridgeStart&&names[word(26)]==='draw_clouds'){
            const skip=r[165],left=r[164],width=word(166);
            assert(skip===0||skip===8);
            assert([0,8,16].includes(left)&&[16,24,32].includes(width)&&left+width<=32);
            if(skip||width<32)assert.equal(word(cache),word(160),'partial restore on a cold bridge cache');
            if(skip)shortened++;
            if(width<32)narrow++;
            job=[word(160)+left,40+skip,width,24-skip,word(162)+word(164),true];
        }
        if(!painting&&pc===smoke){
            // Overlay the original run lists independently of the new
            // assembly dispatch. Include holes and all patch margins.
            const base=word(160),expected=r.slice(base,base+24*256);
            for(let mask=word(162),i=0;mask;mask>>=2,i+=4){
                const cel=mask&3;
                if(!cel)continue;
                const at=word(offsets+2*(i+cel));
                for(let p=32768+word(pics+2*[0,108,120,107][cel]);r[p+2];p+=3+r[p+2])
                    expected.set(r.subarray(p+3,p+3+r[p+2]),at+word(p));
            }
            painting={base,expected};
        }
        if(painting&&names[pc]==='draw_clouds'){
            const {base,expected}=painting;
            for(let y=0;y<24;y++)for(let x=0;x<32;x++){
                const i=y*256+x;
                assert.equal(r[base+i],expected[i],'smoke pixel '+i);
            }
            bursts++;painting=null;
        }
        if(job&&names[pc]===(job[5]?'draw_clouds':'actor')){
            if(job[5])bridges++;
            const [sx,sy,w,h,d]=job;
            assert(w>0&&h>0&&w<=32&&h<=32);
            for(let j=0;j<h;j++)for(let k=0;k<w;k++){
                const x=sx+k,y=sy+j,id=r[tiles+(x>>4)*7+(y>>4)];
                const q=shape+id*8+((y&8)>>1)+((x&8)>>2);
                const expected=r[32768+word(q)+(x&7)+256*(y&7)];
                if(r[d+j*256+k]!==expected)
                    assert.fail(JSON.stringify({job,j,k,id,q,expected,actual:r[d+j*256+k],hits}));
                pixels++;
            }
            if(saved){
                const [dst,src,sw,sh]=saved;
                assert(dst>=32768&&sw>0&&sh>0&&sw<=w&&sh<=h);
                for(let j=0;j<sh;j++)for(let k=0;k<sw;k++)
                    assert.equal(r[32768+dst+j*256+k],r[src+j*256+k],'batched actor underlay');
                saved=null;backups++;
            }
            hits++;job=null;
        }
    }
    console.log('Rebuilt',hits,'patches',pixels,'pixels',bridges,'bridge backgrounds',shortened,'partial',narrow,'narrow',bursts,'smoke overlays');
    if(batch){
        assert(backups>0&&backups===hits-bridges);
        console.log('Verified',backups,'batched actor underlays');
    }
    assert(narrow>0&&bursts>0);
    assert(shortened>0&&shortened<bridges);assert(hits>20);process.exit(0);
}
if(process.argv.includes('--raster')||process.argv.includes('--river')||process.argv.includes('--bridge-vga')){
    // Sample OUT during scanout. Reading VRAM only after a logical update
    // would miss a partially cleared edge or a vanished volley.
    const vault=process.argv.includes('--bridge-vga');
    const river=vault||process.argv.includes('--river');
    scene(1);
    if(vault){
        // Drive the actual demo through both decks, including the
        // airborne poses the held-right water route never visits.
        const tap=key=>{tick(4,key);tick(5);};
        tap(4);tap(4);scene(2,128);tick(5);
        tap(4);tap(4);tap(128);
        assert.equal(r[ptr('demoEnabled')],1);
        scene(1,64);tick(5);
    }
    if(!process.argv.includes('--solo')){tick(10,4);tick(10);}
    scene(3,16);tick(5);scene(4);
    let cam=river?44:8;
    wait(()=>v('room')===(river?2:0)&&r[273]===cam,7600,65);
    const tiles=0x14200,shape=0x14500,foe=ptr('shotAddr')+6;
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
            // Catch-up strips stop at the quadrant boundary. Check each
            // intervening margin pixel as well as the outside edge.
            assert(advance>=1&&advance<=4&&(cam&7)+advance<=8);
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
            if((edge&&!river)||(col>=48&&col<=51)||(col>=180&&col<=183)||col===195){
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
    if(vault){assert.equal(r[ptr('demo')],1);assert.equal(v('lives'),3);}
    console.log('VGA',vault?'vault':river?'river':'opening',frames-1,'scans',steps,'steps',checks,'edge samples',bad,'errors',empty,'empty',JSON.stringify(examples));
    console.log('VGA',changes,'changed images', (changes*cpu.hz/104200/(frames-2)).toFixed(2),'per second');
    assert.equal(steps,river?316:98);
    assert.equal(bad,0);assert.equal(empty,0);
    process.exit(0);
}
if(process.argv.includes('--capsule')){
    // Match the real seven-row ROM mask on VGA, not the logical X.
    // Stop before it reaches P1 and the silhouettes can overlap.
    scene(1);scene(3,16);tick(5);scene(4);
    const w=i=>r[i]+256*r[i+1],camera=ptr('camera'),item=ptr('drop'),cam=()=>w(camera);
    wait(()=>cam()>=108,1200,65);
    const cells=[];
    for(let p=32768+w(ptr('pics')+109*2);r[p+2]&&cells.length<128;p+=3+r[p+2])
        for(let i=0;i<r[p+2];i++)cells.push([r[p]+i,r[p+1],r[p+3+i]]);
    assert.equal(cells.length,56);
    let scans=0,prevX=-1,back=0,missing=0,bad=0,passes=0;
    const sample=new Uint8Array(160*120);
    cpu.inReg=254;
    for(let i=0;i<104200*940;i++){
        cpu.tick();
        const val=cpu.out,fall=last&~val;
        if(fall&128){
            if(scans&&r[item+11]&&r[item+8]>=29&&r[item+8]<=56){
                let best=0,x0;
                for(let x=r[item+8]-10;x<=r[item+8]+10;x++)for(let y=r[item+9]-10;y<=r[item+9]+10;y++){
                    let good=0;
                    const p=160*(y-3)+x-6;
                    for(const [dx,dy,color] of cells)if(sample[p+dy*160+dx]===color)good++;
                    if(good>best){best=good;x0=x;}
                }
                if(best<cells.length*0.8){if(bad++<4)console.log('partial',scans,r[item+8],best);}
                if(best<cells.length/2)missing++;
                if(x0<prevX)back++;
                prevX=x0;passes++;
            }
            if(cam()>=204)break;
            scans++;line=-1;
        }
        if(fall&64){line++;col=0;}
        if(line>=35&&line<515&&((line-35)&3)===0&&col>=36&&col<196)
            sample[((line-35)>>2)*160+col-36]=val&63;
        col++;last=val;
    }
    console.log('capsule',scans,passes,back,missing,bad,cam());
    assert(passes>50);
    assert.equal(missing,0);
    assert.equal(back,0);
    assert.equal(bad,0);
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
if(process.argv.includes('--weapons')){
    scene(1);scene(3,16);tick(4);scene(4);
    const word=p=>r[p]+256*r[p+1],shot=ptr('shotAddr'),kind=ptr('bolt');
    wait(()=>v('heroY')===56&&!r[ptr('inAir')],240);tick(10);
    const saved={...cpu},ram=r.slice();
    // First real press and first visible draw for each weapon and laser axis.
    for(const [weapon,keys,style] of [[1,64,1],[2,64,2],[3,65,3],[4,64,7],[4,72,6],[4,73,8],[4,69,9]]){
        Object.assign(cpu,saved);r.set(ram);r[ptr('weapon')]=weapon;
        wait(()=>word(shot)!==0,60,keys);
        assert.equal(r[kind],style);
        tick(1,keys);
        if(weapon===3)assert.equal(r[kind+1],3);
        tick(6,keys);
        capture('weapon-'+style);
    }
    Object.assign(cpu,saved);r.set(ram);
    // Both shots must separate after a real trigger, even when a held
    // burst follows a hit by only one pellet. Check the actual screen
    // addresses, not just the selected weapon or its velocity table.
    for(const keys of [64,72,73,69]){
        Object.assign(cpu,saved);r.set(ram);r[ptr('weapon')]=3;
        r[addr.enemyHP]=0;
        const axes=new Set();
        for(let n=0;n<350&&axes.size<2;n++){
            tick(1,keys);
            if(!word(shot)||!word(shot+2))continue;
            const axis=keys===72?0:1;
            const offset=r[shot+2+axis]-r[shot+axis];
            if(Math.abs(offset)<5||Math.abs(offset)>32)continue;
            axes.add(Math.sign(offset));
            if(keys===64&&axes.size===1&&Math.abs(offset)===10)capture('spread');
        }
        assert.equal(axes.size,2,'no alternating spread for '+keys);
    }
    Object.assign(cpu,saved);r.set(ram);
    const put=ptr('bullet_put'),pc=()=>word(22);
    function until(fn){
        let clocks=12*104200;
        while(!fn()&&--clocks)cpu.tick();
        assert(clocks,'projectile renderer timeout');
    }
    until(()=>pc()===put);
    const base={...cpu},screen=r.slice(),p=ptr('shots');
    // Force each drawing through the 255 -> 0 ring seam, then let the
    // regular restore run. Sentinel bytes also expose any write to a hole.
    const cases=[[0,0,2,2,4],[1,0,3,3,6],[2,0,4,4,12],[3,0,3,3,6],
        [3,16,3,3,9],[3,32,4,4,12],[6,0,3,8,16],[7,0,8,3,18],[8,0,4,7,10],[9,0,4,7,10]];
    for(const [style,age,w,h,count] of cases){
        Object.assign(cpu,base);r.set(screen);
        r[ptr('camera')]=165;
        r[p]=90;r[p+1]=16;r[kind]=style;r[ptr('born')]=r[logic]-age;
        const cells=[];
        for(let y=19;y<30;y++)for(let x=248;x<263;x++){
            const q=y*256+(x&255);cells.push(q);r[q]=64+(q&63);
        }
        until(()=>names[pc()]==='draw');
        assert.equal(word(0x08b0),256*h+w,'size '+style+' age '+age);
        const ink=cells.filter(q=>r[q]<64);
        assert.equal(ink.length,count,'mask '+style+' age '+age);
        if(style)assert(ink.some(q=>r[q]===63));
        until(()=>pc()===put);
        for(const q of cells)assert.equal(r[q],64+(q&63),'trail '+style+' at '+q);
    }
    console.log('Verified weapon selection, spread growth, laser axes and',cases.length,'wrapped masks');
    process.exit(0);
}
if(process.argv.includes('--muzzle')){
    scene(1);scene(3,16);tick(4);scene(4);
    const word=p=>r[p]+256*r[p+1];
    const pose=ptr('oldPose')+5,shot=ptr('shotAddr'),checked=new Set();
    wait(()=>v('heroY')===56 && r[pose]===4,240);
    tick(8);
    const saved={...cpu},ram=r.slice();
    // Distance from P1's rendered centre and foot to the upper-left
    // of the 2x2 volley, measured on the half-resolution cel.
    const tips=[[7,-8,12],[7,-8,11],[6,-8,12],
                [5,-7,19],[5,-7,18],[4,-6,19],
                [6,-7,9],[6,-7,8],[5,-7,9],[1,-3,25],[8,-10,5]];
    for(const left of [0,1])for(const aim of [0,4,8,1,9,5])
    for(const lead of (aim&1?[0,8,16,24,32,40]:[0])){
        Object.assign(cpu,saved);r.set(ram);
        if(left && lead){
            // Leave enough ledge to run through the entire left stride.
            r[addr.enemyHP]=0;
            wait(()=>v('heroX')>=66,240,1);
        }
        if(left){tick(5,2);tick(12);}
        assert.equal(r[pose],left?30:4);
        const keys=(aim&12)|64|((aim&1)?(left?2:1):0);
        if(lead)tick(lead,keys&3);
        wait(()=>word(shot)!==0,60,keys);
        const cel=r[pose]-(left?26:0);
        if(!(aim&1))assert.equal(cel,aim===8?22:aim===4?23:15);
        else assert.equal(Math.floor((cel-13)/3),aim===9?1:aim===5?2:0);
        const [right,mirror,h]=tips[cel-13];
        const foot=r[ptr('oldY')+5]+r[ptr('oldH')+5];
        const center=16+word(ptr('oldX')+10)+(r[ptr('oldW')+5]>>1);
        const expected=((foot-h+8)<<8)+((center+(left?mirror:right))&255);
        checked.add(r[pose]);
        console.log('muzzle',left,aim,cel,word(shot),expected);
        assert.equal(word(shot),expected);
        wait(()=>[0,1,256,257].every(off=>r[expected+off]===47),5,keys);
        if(!aim){
            capture(left?'gun-left':'gun-right');
            wait(()=>r[pose]===(left?30:4),90);
        }
    }
    assert.equal(checked.size,22);
    console.log('Verified muzzle on',checked.size,'facing/pose combinations');
    process.exit(0);
}
if(process.argv.includes('--reward')){
    // Inject a falling M behind P1 on the opening ledge. From here
    // the stock collision, compositor, pad and weapon code do all work.
    scene(1);scene(3,16);tick(4);scene(4);
    const read=n=>r[ptr(n)],w=p=>r[p]+256*r[p+1];
    wait(()=>!read('inAir') && v('heroY')===56,260);tick(16);
    const p=ptr('drop'),x=34,y=map.fragments.some(f=>f.name==='hudTiles')?52:53;
    r[addr.enemyHP]=0;
    r.set([0,2*(x-16),0,104,0,0,0,1,x,52,1,0,0,0,0],p);
    // The badge uses black outlines, two shades of red and a coral
    // face. Read the bright letter strokes, excluding the feather tips.
    const glyphs=[[14,16,12,2,28],[16,24,24,24,30],[30,24,28,24,24],
        [28,18,28,18,28],[28,18,28,20,18],[33,51,45,33,33]];
    const badgeMask=[];
    for(let i=0;i<6;i++){
        const mask=new Int16Array(96).fill(-1);
        for(let q=32768+w(ptr('pics')+2*(124+i));r[q+2];q+=3+r[q+2])
            mask.set(r.subarray(q+3,q+3+r[q+2]),r[q]+12*r[q+1]);
        const rows=Array(5).fill(0);
        for(let y=0;y<8;y++)for(let x=0;x<12;x++){
            const ink=mask[y*12+x];
            const inset=[4,0,0,0,0,2,3,3][y];
            assert.equal(ink<0,x<inset||x>=12-inset);
            assert.equal(r[0x08b8+12*i+256*y+x],Math.max(0,ink));
            if(y>=2&&y<=6&&x>=3&&x<=8&&[3,23,47].includes(ink))rows[y-2]|=1<<(8-x);
        }
        assert.deepEqual(rows,glyphs[i],'badge '+'SLFBRM'[i]);
        assert.deepEqual([...mask.slice(4,8)],[0,47,3,0]);
        for(let y=1;y<5;y++)for(let x=0;x<3;x++)
            assert.equal(mask[y*12+x],mask[y*12+11-x]);
        badgeMask.push(mask);
    }

    // Exercise both moving slots at the real assembly entry. The old
    // and new rectangles overlap. Verify the restored background too.
    const landing={...cpu},landingRam=r.slice();
    // Start away from P1. A near catch deliberately takes the late path.
    r[p+1]=128;r[p+8]=80;r[p+3]=64;r[p+9]=32;
    const move=ptr('move_badge');
    let seek=104200*80;
    while(--seek && w(22)!==move)cpu.tick();
    assert(seek,'no stationary item call');
    const initial={...cpu},snapshot=r.slice();
    for(const slot of [1,6])for(const id of [109,124,128,129])for(const dst of [92,250]){
        Object.assign(cpu,initial);r.set(snapshot);
        const write=(p,x)=>{r[p]=x;r[p+1]=x>>8;};
        const h=id===109?7:8,top=48,cam=dst-74,old=dst-2;
        const save=w(ptr('under')+2*slot);
        write(ptr('camera'),cam);
        r.fill(0,ptr('oldW'),ptr('oldW')+7);
        r.fill(0,ptr('shotAddr'),ptr('shotAddr')+8);
        r[ptr('oldPose')+slot]=id;r[ptr('oldW')+slot]=12;r[ptr('oldH')+slot]=h;
        write(ptr('oldX')+2*slot,old-16);r[ptr('oldY')+slot]=top+3;
        write(160,slot);write(162,80);write(164,top+h-4);write(166,id);
        const addr=(x,y)=>(top+8+y)*256+((dst+x)&255);
        const bg=(x,y)=>64+((x+13*y)&63);
        for(let y=0;y<h+3;y++)for(let x=-2;x<12;x++){
            r[addr(x,y)]=bg(x,y);
            if(y>=3&&x<10){
                r[32768+save+(y-3)*256+x+2]=bg(x,y);
                r[addr(x,y)]=222;
            }
        }
        let left=104200;
        while(--left && names[w(22)]!=='draw_item')cpu.tick();
        assert(left,'item did not return');
        if(id===109&&dst>244){
            assert.equal(w(24),0,'capsule seam must use scratch');
            continue;
        }
        assert.equal(w(24),1);
        assert.equal(w(ptr('oldX')+2*slot),dst-16);
        assert.equal(r[ptr('oldY')+slot],top);
        const mask=new Int16Array(h*12).fill(-1);
        for(let q=32768+w(ptr('pics')+2*id);r[q+2];q+=3+r[q+2])
            mask.set(r.subarray(q+3,q+3+r[q+2]),r[q]+12*r[q+1]);
        for(let y=0;y<h+3;y++)for(let x=-2;x<12;x++){
            const inside=x>=0&&y<h,ink=inside?mask[12*y+x]:-1;
            assert.equal(r[addr(x,y)],ink<0?bg(x,y):ink,'slot '+slot+' sprite '+id+' at '+x+','+y);
            if(inside)assert.equal(r[32768+save+y*256+x],bg(x,y),'item underlay');
        }
    }
    Object.assign(cpu,landing);r.set(landingRam);
    // Replay a real vCPU call across the ring seam. Sentinel pixels
    // outside the wing outline must survive every one of the six poses.
    const stamp=ptr('stamp_badge');
    let budget=104200*80;
    while(--budget && !(w(22)===stamp && names[w(26)]==='actor'))cpu.tick();
    assert(budget,'no first pickup draw');
    const save={...cpu},original=r.slice(),ram=r.slice();
    const replay=(i,dst)=>{
        Object.assign(cpu,save);r.set(ram);
        r[160]=dst&255;r[161]=dst>>8;r[162]=184+i*12;r[163]=8;
        let left=104200;
        while(--left && names[w(22)]!=='actor')cpu.tick();
        assert(left);
    };
    for(let i=0;i<6;i++){
        for(const x of [244,251,253,255]){
            const dst=0x2800+x;
            for(let j=0;j<10*256;j++)ram[0x2700+j]=64+(j&63);
            replay(i,dst);
            for(let j=0;j<10*256;j++){
                const dx=(j-x)&255,dy=(j>>8)-1;
                const ink=dx<12&&dy>=0&&dy<8?badgeMask[i][dy*12+dx]:-1;
                assert.equal(r[0x2700+j],ink<0?ram[0x2700+j]:ink);
            }
        }
    }
    Object.assign(cpu,save);r.set(original);
    const cells=[];
    for(let q=32768+w(ptr('pics')+2*129);r[q+2];q+=3+r[q+2])
        for(let j=0;j<r[q+2];j++)cells.push([r[q]+j-6,r[q+1]-4,r[q+3+j]]);
    const shown=()=>cells.filter(([dx,dy,c])=>r[(y+dy+8)*256+x+dx]===c).length;
    wait(()=>r[p+14]===1 && r[ptr('oldPose')+1]===129,90);
    tick(14);
    assert.equal(r[p+9],y);
    assert.equal(read('weapon'),0);
    assert.equal(shown(),cells.length,'M lost pixels inside the runner rectangle');
    capture('reward-overlap');
    wait(()=>v('heroX')>=55,150,1);tick(15);
    assert.equal(r[p+8],x);
    assert.equal(cells.length,72);
    if(process.argv.includes('--capture')){
        // Use the actual blitter and HUD palette for a six-badge proof.
        const state={...cpu},before=r.slice();
        ram.set(original);
        for(let y=8;y<22;y++)ram.fill(0,y*256,y*256+108);
        for(let i=0;i<6;i++){
            replay(i,0x0b00+3+i*18);
            ram.set(r.subarray(0x0b00,0x1300),0x0b00);
        }
        capture('badge-lineup',108,14,8);
        Object.assign(cpu,state);r.set(before);
    }
    assert.equal(shown(),cells.length);
    capture('reward-behind');
    wait(()=>read('weapon')===1,180,2);
    tick(16);
    assert.equal(r[p+8],0);
    assert.equal(r[ptr('oldW')+1],0);
    assert.equal(read('fxReq'),0);
    wait(()=>read('fired')>0,60,64);
    console.log('Recovered M after retreat',v('heroX'),cells.length,'pixels');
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
    // Two flight slots. Remaining taps fire only when a slot is free.
    const slots=ptr('shots');
    assert.equal(map.fragments.find(f=>f.name==='shots').end-slots,8);
    wait(()=>r[ptr('fired')]===4,170);
    assert.equal(r[ptr('pending')],0);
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
    profiling=profile;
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
            playing=profiling=false;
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
    const jumps=[375,406,519,550,669,910,1005,1063,1134,1170,1217,1249,1276,1363,1402,1449,1494];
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
    if(profile){
        const clocks=(stamp-panStart)*104200;
        const budget=cpu.hz/30;
        const grouped={};
        for(const [name,t] of Object.entries(cycles)){
            const k=/^mask[0-9]+$/.test(name)?'compiled masks':name;
            grouped[k]=(grouped[k]||0)+t;
        }
        console.log('field clocks/draw',Math.round(clocks/samples),'30 Hz budget',Math.floor(budget));
        console.log('field vPC samples',Object.entries(grouped).sort((a,b)=>b[1]-a[1]).slice(0,24)
            .map(([name,t])=>name+' '+(t*100/clocks).toFixed(1)+'%').join(', '));
    }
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
