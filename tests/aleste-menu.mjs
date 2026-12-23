// node tests/aleste-menu.mjs [ROM] [dump directory] [--demo | --loop | --boss=1..3] [--special]
import {crc32,deflateSync} from 'node:zlib';
import {createHash} from 'node:crypto';
import assert from 'node:assert/strict';
import {readFileSync,writeFileSync,mkdirSync} from 'node:fs';
import {join} from 'node:path';
import {Gigatron} from '../emulator/runjs/resources/gigatron.js';
import {Vga} from '../emulator/runjs/resources/vga.js';
import {findSysExec,loadGt1} from '../emulator/runjs/resources/gt1.js';

const root = new URL('../build/',import.meta.url);
const rom = readFileSync(process.argv[2] || new URL('emulator/resources/gigatron.rom',root));
const gt = readFileSync(new URL('aleste-1.gt1',root));
const map = JSON.parse(readFileSync(new URL('aleste-1.gt1.map.json',root)));
assert.equal(createHash('sha256').update(gt).digest('hex'),map.sha256);
const symbols = Object.fromEntries(map.fragments.map(f=>[f.name,f.start]));
const cpu = new Gigatron({ramAddressWidth:17});
const {ram} = cpu;
const get = name=>ram[symbols[name]];
ram.fill(0xa5);
for(let i=0;i<cpu.rom.length;i++)cpu.rom[i]=rom.readUInt16BE(i*2);
const vga = new Vga({getContext:()=>({
    getImageData:()=>({data:new Uint8ClampedArray(640*480*4)}), putImageData(){}
})},cpu,{horizontal:{visible:640,pulse:96,backPorch:48},vertical:{visible:480,pulse:8,backPorch:27}});
const exec = findSysExec(cpu);
let boots=0;
for(let i=0;i<cpu.hz && boots<2;i++){
    cpu.tick();vga.tick();
    if(cpu.pc===0xaf || cpu.nextpc===exec)++boots;
}
assert.equal(boots,2);
loadGt1(cpu,new DataView(gt.buffer,gt.byteOffset,gt.length));

const dir=process.argv[3]?.startsWith('--')?null:process.argv[3];
if(dir)mkdirSync(dir,{recursive:true});
function screenshot(file) {
    function u32(n){const b=Buffer.alloc(4); b.writeUInt32BE(n);return b;}
    function chunk(name,data){
        const block=Buffer.concat([Buffer.from(name),data]);
        return Buffer.concat([u32(data.length),block,u32(crc32(block))]);
    }
    const rows=[];
    for(let y=0;y<480;y++){
        const row=Buffer.alloc(1+640*3);
        for(let x=0;x<640;x++){
            const offset=4*((y&~3)*640+x);
            row.set(vga.pixels.subarray(offset,offset+3),1+3*x);
        }
        rows.push(row);
    }
    writeFileSync(file,Buffer.concat([Buffer.from('89504e470d0a1a0a','hex'),
        chunk('IHDR',Buffer.concat([u32(640),u32(480),Buffer.from([8,2,0,0,0])])),
        chunk('IDAT',deflateSync(Buffer.concat(rows))),chunk('IEND',Buffer.alloc(0))]));
}

let clock=0, blackoutFrames=0;
function checkTransition(){
    // $0f is the last HUD row. Repeating any of its glyphs down
    // the playfield produces long vertical lines until the next map.
    if(ram[0x110]!==15 || ram[0x1ee]!==15)return;
    ++blackoutFrames;
    assert.ok(!ram.subarray(0xf00,0xfa0).some(c=>c&63),'nonblack repeated HUD at '+clock);
    for(let x=0;x<160;x++){
        let count=0;
        for(let y=8;y<120;y++)if(vga.words[y*2560+x*4]===0xffffffff)count++;
        assert.ok(count<60,'white column at '+[clock,x]);
    }
}
function scan(key=0,frames=1){
    cpu.inReg=255^key;
    while(frames--){
        for(let i=0;i<104200;i++){cpu.tick();vga.tick();}
        ++clock;checkTransition();
    }
}
function snap(tag){if(dir)screenshot(join(dir,tag+'.png'));}
function tap(key,frames=18){scan(key);scan(0,frames-1);}
const UP=8,DOWN=4,A=128,B=64,START=16;
function at(page,cursor=0){
    assert.equal(get('page'),page,'page at '+clock);
    assert.equal(get('cursor'),cursor,'cursor at '+clock);
}
function until(test,max){
    const end=clock+max;
    while(!test() && clock<end)scan();
    assert.ok(test(),'timeout at '+clock);
}
const record=()=>Buffer.from(ram.slice(0xed00,0xede8));
const muted=()=>[1,2,3,4].every(c=>ram[256*c+250]===127);
function soundTest(){
    const saved=record();
    tap(UP);tap(UP);at(1,5);snap('sound-test-menu');
    tap(A,130);at(14);assert.ok(muted());snap('sound-test');
    tap(2);assert.equal(get('musicChoice'),13);
    tap(A);assert.ok(get('playing')&&!muted());snap('music');
    tap(START);assert.ok(!get('playing')&&muted(),'stop');
    tap(1);assert.equal(get('musicChoice'),0);tap(A);
    assert.ok(get('playing'));tap(DOWN);at(14,1);assert.ok(muted());
    tap(2);assert.equal(get('sfxChoice'),24);tap(A);
    assert.ok(get('playing')&&!muted());snap('sfx');
    tap(1);assert.equal(get('sfxChoice'),0);tap(A,6);assert.ok(get('playing'));
    scan(0,320);at(14,1);assert.ok(muted()&&!get('playing'));
    tap(UP);tap(A);tap(B,100);at(1,5);
    assert.deepEqual(record(),saved);
    assert.ok(!muted(),'title music');
    tap(DOWN);tap(DOWN);at(1);
}
// Isolated rendering check. Skip only the waves. Let the actual AI fire,
// then remove moving sprites from a copy of VRAM in reverse paint order.
function bossPixels(n,alive){
    const cache=ram.subarray(0x1bc00,0x1f0d4);
    // Nokia 1.02 base at 7/8 scale followed by center0 and part0.
    assert.equal(crc32(cache),[0,0x7cdb4eec,0xc51fcb96,0xf8de9a7b][n],'boss bank');
    const screen=ram.slice(0,0x8000);
    for(let j=30;j>=0;j-=2){
        const word=name=>ram[symbols[name]+j]+256*ram[symbols[name]+j+1];
        let dst=word('saved');
        if(!dst)continue;
        const size=word('extent'),w=size&255;
        let src=word('patches');
        for(let y=0;y<(size>>8);y++,src+=256,dst+=256){
            if(dst>=0x8000)dst-=112*256;
            screen.set(ram.subarray(src,src+w),dst);
        }
    }
    const expected=cache.slice(0,112*112);
    for(let i=0;alive && i<get('pieces');i++){
        const offset=symbols.targets+18*(n-1)+2*i;
        const w=i===0 || (n===2 && i<3)?28:14;
        const x=ram[offset]-24-w/2, y=ram[offset+1]-w/2;
        let src=w===28?0x3100:0x3410;
        for(let row=0;row<w;row++,src+=w)
            expected.set(cache.subarray(src,src+w),112*(y+row)+x);
    }
    let mismatch=0;
    for(let i=0;i<expected.length;i++){
        const pos=(16+Math.floor(i/112))*256+24+i%112;
        if(screen[pos]!==expected[i])mismatch++;
    }
    assert.equal(mismatch,0,alive?'boss assembly':'bare hull');
}
function bossReplay(n){
    assert.ok([1,2,3].includes(n));
    until(()=>get('demo'),320);
    until(()=>get('draws'),160);
    ram[symbols.level]=n-1;
    ram[symbols.sequence]=63;
    ram[symbols.burst]=0;
    ram.fill(0,symbols.foe,symbols.foe+32);
    until(()=>get('boss')===n,350);
    until(()=>ram[0x110]===15,35);
    until(()=>ram[0x110]!==15,160);
    bossPixels(n,true);
    scan(0,14);snap('boss-'+n);
    until(()=>ram.subarray(symbols.armor,symbols.armor+get('pieces')).includes(0),500);
    scan(0,4);snap('blast-'+n);
    scan(0,36);snap('damage-'+n);
    until(()=>get('cleared'),4200);
    scan(0,36);snap('hull-'+n);
    bossPixels(n,false);
    console.log('OK Boss',n,'full assembly, damage and bare hull');
}
function completeDemo(){
    const saved=record(), start=clock-get('idle');
    until(()=>get('demo'),320);
    assert.equal(clock-start,300,'title idle before demo');
    const entered=clock;
    let clears=0, wave=false, boss=false, clear=false, checkpoint=0;
    let lastStage=-1,lastBoss=-1,previousLives=3,continues=0;
    for(let frame=0;frame<90000 && get('demo');frame++){
        // CPU only between screenshots. Never inject input, health or progress.
        assert.equal(cpu.inReg,255);
        if(checkpoint || ram[0x110]===15 || get('cleared')){
            scan();
            if(checkpoint && !--checkpoint)snap('demo-'+(lastStage+1)+(clear?'-clear':lastBoss?'-boss':'-wave'));
        }else{
            for(let t=0;t<104200;t++)cpu.tick();
            ++clock;
        }
        if(!get('demo'))break;
        const lv=get('level'), b=get('boss'), lives=get('lives');
        if(previousLives===1 && lives===3)continues++;
        if(lives)previousLives=lives;
        if(lv!==lastStage){
            assert.equal(lv,clears,'unexpected stage');
            lastStage=lv;lastBoss=0;wave=boss=clear=false;
        }
        if(!wave && !b && get('sequence')>=4){
            wave=true;checkpoint=12;
            console.log('wave',lv+1,'refresh',clock-entered,'lives',lives);
        }
        if(wave && b && !boss && get('armor')>0 && ram[0x110]!==15 && get('pieces')===11-2*b){
            if(lv<3)assert.equal(b,lv+1);
            assert.ok(b>=1&&b<=3);
            boss=true;lastBoss=b;checkpoint=90;
            console.log('boss',b,'stage',lv+1,'refresh',clock-entered,'lives',lives);
        }
        if(get('cleared') && !clear && boss){
            assert.ok(!ram.slice(symbols.armor,symbols.armor+get('pieces')).some(Boolean));
            assert.equal(lv,clears++);
            clear=true;checkpoint=38;
            console.log('cleared',lv+1,'refresh',clock-entered,'lives',lives);
        }
    }
    assert.equal(clears,4,'all three stages and EX');
    assert.equal(get('demo'),0,'return after EX');
    scan(0,90);at(1);
    assert.deepEqual(record(),saved);
    assert.ok(blackoutFrames>0);
    console.log('OK unattended campaign, EX, title and records',{continues,blackoutFrames});
}
until(()=>get('page')===1,115);scan(0,8);at(1);snap('start');
const bossOption=process.argv.find(s=>s.startsWith('--boss='));
if(bossOption){bossReplay(Number(bossOption.slice(7)));process.exit(0);}
if(process.argv.includes('--demo')){completeDemo();process.exit(0);}
// Only the interior of the title changes. Check the six SMS palette steps
// in VRAM after each completed paint, including the logo and credits.
const panels=new Set();
const ribbon=(first,h)=>Array.from({length:h},(_,j)=>{
    const p=ram[256+2*(first+j)]*256;
    return Buffer.from(ram.slice(p,p+160)).toString('hex');
}).join('');
const logo=ribbon(3,9),credits=ribbon(99,21);
assert.ok(!/^0+$/.test(logo) && !/^0+$/.test(credits));
assert.match(ribbon(12,6),/^0+$/,'gap between Gigatron and ALESTE');
for(const row of [99,106]){
    const pixels=Buffer.from(ribbon(row,5),'hex');
    assert.ok(pixels.includes(63) && pixels.every(p=>!p || p===63),'white copyright');
}
const flames=[];
for(let i=0;i<12;i++){
    const old=get('flame');
    until(()=>old!==get('flame'),12);
    const mask=ribbon(20,14);
    flames.push(mask);panels.add(mask);
    assert.equal(ribbon(3,9),logo);assert.equal(ribbon(99,21),credits);
    snap('flame'+i);
}
assert.equal(panels.size,4);
assert.deepEqual(flames.slice(0,6),flames.slice(6));
soundTest();
tap(UP);at(1,6);tap(A);at(6);tap(START,90);at(1);
tap(DOWN);tap(A);at(2);tap(A);at(7);snap('scores');
for(let j=0;j<6;j++)tap(DOWN);
at(7,6);snap('last');tap(B);tap(DOWN);tap(A,145);at(9,1);assert.equal(ram[0xec00],0);
tap(B);at(2,1);tap(DOWN);tap(A);at(9);assert.equal(ram[0xec00],2);
tap(B);tap(B);at(1,1);tap(DOWN);tap(A);at(3);snap('options');
for(const [key,value] of [[2,1],[2,2],[2,3],[2,3],[1,2],[1,1],[1,0],[1,0]]){
    tap(key);at(3);assert.equal(ram[0xede8],value);
    for(let i=0;i<64;++i){
        const wave=0x700+4*i;
        assert.ok([8*value,63].includes(ram[wave]));
        assert.equal(ram[wave+2],i<32?63:8*value);
    }
    if(value===2)snap('volume2');
}
tap(A);assert.equal(ram[0xed01],1);
for(let i=1;i<=4;i++)assert.equal(ram[i*256+250],127);
tap(A);tap(DOWN);tap(A);assert.equal(ram[0xed02],1);
tap(A);assert.equal(ram[0xed02],0);assert.ok(ram[0xec01]);tap(B);at(1,2);
tap(DOWN);tap(A);at(4);tap(DOWN);at(4,1);snap('help');
tap(6);tap(1);tap(8);tap(A);tap(9);assert.equal(get('page'),13);
tap(START);tap(UP);snap('snake');assert.ok(get('head'));tap(B,95);at(1);
tap(UP);tap(UP);tap(UP);tap(A);at(5);snap('about');tap(A);at(1,4);
tap(DOWN);tap(DOWN);tap(DOWN);at(1);snap('home');
const before=record(), first=clock-ram[symbols.idle];
until(()=>get('demo'),320);
const delay=clock-first;
assert.ok(delay>=299 && delay<=302,'delay '+delay);
until(()=>get('draws'),100);
const xs=new Set(),ys=new Set();
for(let i=0;i<650;i++){
    scan();xs.add(get('px'));ys.add(get('py'));
    if(i===405)snap('demo');
}
assert.ok(xs.size>15 && ys.size>5 && get('hits')>0 && get('demo'));
console.log({delay,hits:get('hits'),xs:xs.size,ys:ys.size});
tap(A,95);at(1);assert.equal(get('demo'),0);assert.deepEqual(record(),before);
tap(START,120);assert.ok(get('lives')===3 && !get('title') && !get('demo'));
tap(START,32);at(10);snap('pause');const still=get('draws');
tap(DOWN);tap(DOWN);tap(A);at(4);snap('pause-help');tap(B);at(10,2);
assert.equal(get('draws'),still);tap(START,35);assert.ok(!get('paused') && get('draws')!==still);
tap(START,30);tap(UP);at(10,3);tap(A,90);at(1);
soundTest();
// Inject only the final score and collision to test the name form.
tap(A,100);ram[symbols.scoreHigh]=2;ram[symbols.lives]=1;ram[symbols.grace]=0;
ram[symbols.orb+1]=0;ram[symbols.balls]=get('px')+6;ram[symbols.balls+1]=get('py')+2;
scan(0,25);assert.equal(get('lives'),0);tap(A,100);at(11);
tap(UP);snap('name');tap(A);at(7);snap('ranked');
assert.equal(record().subarray(4,7).toString(),'BAA');assert.equal(record()[3],1);
tap(B);tap(B);at(1,1);tap(UP);at(1);
if(process.argv.includes('--loop'))completeDemo();
if(process.argv.includes('--special')){
    at(1);tap(A,100);
    ram[symbols.scoreHigh]=3;ram[symbols.lives]=1;ram[symbols.grace]=0;
    ram[symbols.orb+1]=0;ram[symbols.balls]=get('px')+6;ram[symbols.balls+1]=get('py')+2;
    scan(0,25);tap(A,95);at(11);
    for(const c of 'CHRISMASTER'){
        const initial=ram[0xed00+194+get('position')];
        let n=c.charCodeAt(0)-(initial===32?64:initial);
        while(n-->0)tap(UP,10);
        tap(1,10);
    }
    tap(A);assert.equal(get('unlocked'),1);tap(B);tap(B);tap(UP);tap(A);at(12);
    for(let j=0;j<4;j++){tap(DOWN);tap(A);}
    for(const flag of ['unlimited','invincible','first','extra'])assert.equal(get(flag),1,flag);
    tap(DOWN);tap(A,100);assert.equal(get('level'),3);assert.equal(get('lives'),3);
    console.log('OK secret name and special options');
}
console.log('OK menu, settings, demo, resume, end game, high score');
