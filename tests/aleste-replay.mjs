// node tests/aleste-replay.mjs [ROM] [dump directory]
import {crc32,deflateSync} from 'node:zlib';
import {createHash} from 'node:crypto';
import assert from 'node:assert/strict';
import {readFileSync,writeFileSync,mkdirSync} from 'node:fs';
import {join} from 'node:path';
import {Gigatron} from '../emulator/runjs/resources/gigatron.js';
import {Vga, VSYNC, HSYNC} from '../emulator/runjs/resources/vga.js';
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
const dir=process.argv[3];
if(dir)mkdirSync(dir,{recursive:true});
const samples=[];

const frames=[];
const terrain = ram.subarray(0x1bc00,0x20000);
const colors = new Uint8Array(112*160);
let last=0, wraps=0, prevPhase=0, maxSlots=0, bumps=0, active=0;
const check = (b,msg)=>{if(!b)throw Error(msg+' at draw '+frames.length);};
function verify() {
    const phase=get('phase'), top=get('top');
    if(phase>prevPhase)++wraps;
    prevPhase=phase;
    for(let y=0;y<120;y++){
        const page=ram[256+2*y];
        check(ram[257+2*y]===0,'horizontal shift at row '+y);
        check(page===(y<8?8+y:16+(phase+y-8)%112),'bad video ring');
        if(y<8)continue;
        colors.set(ram.subarray(page*256,page*256+160),(page-16)*160);
    }
    // Undo all layers on a private copy and compare every pixel to the
    // original scroll strip. Overlap and ring crossings must be lossless.
    const slots=ram[symbols.soundZp+12]/2;
    check(Number.isInteger(slots) && slots<=16,'save stack overflow');
    // Each layer has a permanent save slot. Empty slots have no page.
    let activeSlots=0;
    check(slots===16,'missing actor slots');
    for(let i=slots-1;i>=0;i--){
        const s=symbols.saved+2*i, e=symbols.extent+2*i;
        if(!ram[s+1])continue;
        activeSlots++;
        const dx=ram[s], dy=ram[s+1]-16, w=ram[e], h=ram[e+1];
        check(dx>=0 && dx+w<=160 && dy>=0 && dy<112 && w<=28 && h<=70,'unclipped sprite');
        for(let y=0;y<h;y++){
            const p=ram[symbols.patches+2*i]+256*(ram[symbols.patches+2*i+1]+y);
            colors.set(ram.subarray(p,p+w),160*((dy+y)%112)+dx);
        }
    }
    maxSlots=Math.max(activeSlots,maxSlots);
    for(let y=0;y<112;y++){
        const a=160*((phase+y)%112), row=(top+y)%119;
        const skew=[30,15,0,0][get('level')];
        for(let j=0;j<160;++j){
            const sy=(119+row+(j<24?skew:j>=136?-skew:0))%119;
            const b=112*sy+(j+88)%112;
            if(colors[a+j]!==terrain[b])
                throw Error('terrain mismatch '+[frames.length,j,y,colors[a+j],terrain[b],top,phase]);
        }
    }
}
const profile=process.argv.includes('--profile')?new Uint32Array(65536):null;
let sawShot=false,atDraw;
const primary=symbols.fire;
function scan(keys,n){
    cpu.inReg=255^keys;
    const addr=symbols.draws;
    for(let i=0;i<104201;i++){
        cpu.tick();
        if(n>=1090 && n<1100 && (ram[primary+1]|ram[primary+3]|ram[primary+5]))sawShot=true;
        if(profile && n>=0 && !(i&15))profile[ram[22]+256*ram[23]]++;
        if(ram[addr]!==last) {
            last=ram[addr];frames.push(n);verify();
            if(atDraw){const apply=atDraw;atDraw=null;apply();}
        }
        const end=vga.out & ~cpu.out & VSYNC;
        if(~vga.out & cpu.out & HSYNC)samples.push(cpu.outx);
        vga.tick();
        if(end){
            if(n!==-200)assert.equal(i+1,104200);
            return;
        }
    }
    assert.fail('missing vsync '+n);
}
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
const startDelay=Number(process.argv.find(s=>s.startsWith('--delay='))?.split('=')[1]||0);
const levelTest=process.argv.find(s=>s.startsWith('--terrain='));
const area=Number(levelTest?.split('=')[1]);
for(let n=-200;n<0;n++){
    if(levelTest && n===-105){
        assert.ok(area>=0 && area<=3);
        // Set only the two options exposed in the special menu.
        ram[symbols.first]=area===3?0:area;
        ram[symbols.extra]=Number(area===3);
    }
    scan(n===-105+startDelay?16:0,n);
}
if(process.argv.includes('--seam')){
    // Two main shots overlap across the 127 -> 16 page boundary. One
    // frame later the lower slot's swept box straddles the seam, even
    // though its new sprite fits entirely before the end of the ring.
    let stage=0;
    function watch(){
        atDraw=watch;
        if(!stage){
            if(get('phase')>68 || get('phase')<46 || get('autoFire'))return;
            const delta=get('gunPhase')===9?10:9;
            const shift=get('phase')-Math.floor((get('scrollFrac')+102)/60);
            const y=102-shift+delta;
            ram.set([22,y,22,y+10],symbols.fire);
            ++stage;
        }else if(stage===1){
            assert.deepEqual([...ram.slice(symbols.saved+20,symbols.saved+24)],[21,118,21,16]);
            ++stage;
        }else ++stage;
    }
    atDraw=watch;
    for(let n=0;n<200 && stage<5;n++)scan(n===0?64:0,n);
    assert.equal(stage,5);
    console.log('OK: overlapping main shots across the page seam');
    process.exit(0);
}
if(levelTest){
    assert.equal(get('level'),area);
    for(let n=0;n<630 && wraps<3;n++){
        scan([1,2,2,1][(n>>6)&3],n);
        if(dir && n===116)screenshot(join(dir,'area'+area+'.png'));
    }
    console.log({area,wraps,draws:frames.length});
    assert.ok(wraps>=3 && get('lives'));
    process.exit(0);
}
frames.length=0;
// The game starts in 1P mode. Every column group must be inked and
// separated by ten black columns, including the gaps around A/M.
if(!levelTest){
    const groups=[[7,38],[49,69],[80,96],[107,115],[126,128],[139,152]];
    const ink=new Set();
    for(let y=8;y<16;y++)for(let x=0;x<160;x++)if(ram[y*256+x]){
        const group=groups.findIndex(([lo,hi])=>x>=lo && x<=hi);
        assert.ok(group>=0,'unexpected HUD ink at '+x);
        ink.add(group);
    }
    assert.equal(ink.size,groups.length);
}
// Track independent shot pools at draw boundaries. A shared mask must
// disappear as soon as either pool loses its half of the forward shot.
if(process.argv.includes('--ordnance')){
    const rows=readFileSync(new URL('aleste-java/nokia102/replay-41/original/frames.tsv',root),'utf8')
        .trim().split(/\r?\n/).slice(1).map(row=>row.split('\t').slice(16).map(a=>a.split(',').map(Number)));
    const first=rows.findIndex(list=>list.some(a=>a[0]===6 && a[1]===1));
    const coords=(i,k)=>rows[first+i].find(a=>a[0]===k).slice(2,4);
    const pilot=coords(0,4);
    for(let i=0;i<10;++i)assert.deepEqual(coords(i,5),coords(i,6));
    const dy=(pilot[1]-coords(0,5)[1])*7/(8*65536);
    let tick=0,fraction=-1,launches=0,fused=0,split=0,maxError=0;
    const rounds=[];
    function watch(){
        atDraw=watch;
        const link=get('paired');
        assert.ok(link<=3);
        if(link){
            const p=primary+2*(link-1),q=symbols.orb;
            assert.equal(get('weapon'),1);assert.equal(get('rank'),1);
            assert.ok(ram[p+1] && ram[q+1]);
            assert.equal(ram[p],ram[q]+6);
            assert.equal(ram[p+1],ram[q+1]+1);
            assert.equal(ram[symbols.saved+21+2*(link-1)],0);
            assert.ok(ram[symbols.saved+13]);
            ++fused;
        }else if(ram[symbols.orb+1])++split;
        if(fraction===get('shotFraction'))return;
        fraction=get('shotFraction');++tick;
        for(let j=0;j<3;++j){
            const p=primary+j*2,x=ram[p],y=ram[p+1];
            if(!y){rounds[j]=null;continue;}
            if(!rounds[j] || y>rounds[j].y){
                if(y>=get('py')-10){
                    rounds[j]={x,base:get('py')+1,start:tick};++launches;
                }else continue;
            }
            const shot=rounds[j];shot.y=y;
            assert.equal(x,shot.x);
            maxError=Math.max(maxError,Math.abs(shot.base-y-dy*(tick-shot.start+1)));
            assert.ok(maxError<1);
        }
    }
    atDraw=watch;
    for(let n=0;n<480;n++)scan(n>=115 && n<195?1:n>=245 && n<340?2:0,n);
    console.log({tick,dy,launches,fused,split,maxError});
    assert.ok(fused>=20 && split>0 && launches>=16);
    process.exit(0);
}
// Compare motion per logic tick against measured Nokia displacements.
// The wider world, screen entry clipping and RNG change the starting point.
// Use the first uninterrupted flight of each type and compare relative travel.
if(process.argv.includes('--formation')){
    const rows=readFileSync(new URL('aleste-java/nokia102/replay-41/original/frames.tsv',root),'utf8')
        .trim().split(/\r?\n/).slice(1).map(row=>row.split('\t').slice(16).map(a=>a.split(',').map(Number)));
    const types=[1,4,2], step={}, counts={}, worst={},lastPose=[];
    for(const k of types){
        const i=rows.findIndex(list=>list.some(a=>a[0]===10+k));
        assert.ok(i>0,'generate the 325-frame Nokia seed 41 replay first');
        const actor=i=>rows[i].find(a=>a[0]===10+k);
        const a=actor(i+(k===4?1:0)),b=actor(i+(k===4?2:1));
        step[k]=[2,3].map(p=>Math.abs(b[p]-a[p])*7/(8*65536));
        counts[k]=worst[k]=0;
    }
    let fraction=-1,tick=0;
    function watch(){
        atDraw=watch;
        if(fraction===get('shotFraction'))return;
        fraction=get('shotFraction');++tick;
        for(let j=0;j<4;++j){
            const p=symbols.foe+8*j;
            const [x,y,k,alive,blast,hp]=ram.slice(p,p+6);
            if(!alive||blast||!step[k]){lastPose[j]=null;continue;}
            const previous=lastPose[j];
            if(!previous || previous.k!==k){
                lastPose[j]={x,y,k,tick};
                if(k!==4)assert.equal(hp,1);
                continue;
            }
            const dt=tick-previous.tick;
            // End before any boundary reflection.
            if(dt>32)continue;
            const delta=[Math.abs(x-previous.x),Math.abs(y-previous.y)];
            const error=Math.max(...step[k].map((v,i)=>Math.abs(delta[i]-dt*v)));
            assert.ok(error<1.1,JSON.stringify({k,dt,delta,step:step[k],error,previous,x,y}));
            worst[k]=Math.max(worst[k],error);
            counts[k]++;
        }
    }
    atDraw=watch;
    for(let n=0;n<1800 && types.some(k=>counts[k]<16);++n)scan(0,n);
    console.log({tick,step,counts,worst});
    for(const k of types)assert.ok(counts[k]>=16,'no sustained flight for type '+k);
    process.exit(0);
}
// Natural pod run. All game input is via the controller.
if(process.argv.includes('--pickup')){
    let id=0,opened=0,acquired=0,seen=false,armed=0,first=0,key=0;
    for(let n=0;n<1420;++n){
        const x=get('item'),y=ram[symbols.item+1],dx=x-get('px'),dy=y-get('py');
        if(!get('lives'))break;
        if(y && get('number') && !acquired){
            if(get('capsule')){
                if(!id){
                    id=get('number');first=n;
                    console.log('capsule',n,id,x,y,get('px'),get('py'));
                }
                if(y<23)key=x<72?1:2;
                else key=dx>3?1:dx< -3?2:0;
                if(y>=32 && y<=36 && dir)screenshot(join(dir,'capsule.png'));
            }else if(id){
                if(!opened){opened=n;console.log('open',n,x,y,get('px'),get('py'));}
                if(n===opened+6 && dir)screenshot(join(dir,'open.png'));
                key=(dx>3?1:dx< -3?2:0)|(dy>3?4:dy< -3?8:0);
            }
        }else key=0;
        scan(key,n);
        if(opened && !acquired && !ram[symbols.item+1] && get('weapon')===id &&
                (id!==1 || get('rank')>1)){
            acquired=n;
            console.log('collect',n,id,get('px'),get('py'),get('rank'));
        }
        if(acquired && n>acquired+2){
            for(let i=0;i<4;++i)if(ram[symbols.orb+i*5+1] && ram[symbols.saved+13+2*i])seen=true;
            if(seen && !armed)armed=n;
            if(armed && n===armed+5 && dir)screenshot(join(dir,'armed.png'));
            if(n>=acquired+50)break;
        }
    }
    console.log({first,opened,acquired,armed,seen,weapon:get('weapon'),lives:get('lives')});
    assert.ok(first && opened>first && acquired>opened && armed>acquired);
    process.exit(0);
}
if(process.argv.includes('--edges')){
    let n=0;
    const shot=[false,false],entered=[false,false];
    function run(key,count){
        while(count--){
            scan(key,n++);
            for(let j=0;j<4;j++){
                const p=symbols.foe+8*j;
                if(!ram[p+3])continue;
                if(ram[p]<16)entered[0]=true;
                if(ram[p]>128)entered[1]=true;
            }
            for(let j=0;j<3;j++){
                const p=primary+2*j;
                if(ram[p+1] && ram[p]===6)shot[0]=true;
                if(ram[p+1] && ram[p]===150)shot[1]=true;
            }
        }
    }
    for(const side of [1,0]){
        const x=144*side;
        for(let k=0;k<400 && get('px')!==x;++k)run(side?1:2,1);
        assert.equal(get('px'),x);
        run(0,28);
        if(dir)screenshot(join(dir,side?'right.png':'left.png'));
        assert.ok(shot[side]);
        // Inject one drop and one contact per edge. The actual pickup,
        // homing, shooting and collision code is still run by the ROM.
        ram[symbols.item]=x;ram[symbols.item+1]=get('py')-4;
        ram[symbols.capsule]=0;ram[symbols.number]=side?8:5;
        run(0,24);
        assert.equal(get('weapon'),side?8:5);
        ram[symbols.grace]=0;ram[symbols.lives]=3;
        ram.fill(0,symbols.orb,symbols.orb+20);
        ram[symbols.balls]=x+6;ram[symbols.balls+1]=get('py')+2;
        run(0,22);
        assert.equal(get('lives'),2);
    }
    for(let i=0;i<1200 && !entered.every(Boolean);i++)run(0,1);
    console.log({n,entered,shot,wraps});
    assert.ok(entered.every(Boolean));
    process.exit(0);
}
let pausedAt;
const keys=[0,0,1,1,2,2,0,0,0,0];
for(let n=0;n<960;n++){
    let key=0;
    if(n===205)assert.equal(get('px'),144);
    if(n===465)assert.equal(get('px'),0);
    if(n>=60 && n<200)key=1;
    if(n>=215 && n<460)key=2;
    if(n>=480 && n<592)key=1;
    if(n>=605)key=keys[Math.floor(n/18)%10];
    scan(key,n);


    if(n>45 && ram[0x1fa]<127 && ram[0x2fa]<127){
        ++active;
        if(ram[0x3fb]===2 && ram[0x3fa]<127)++bumps;
    }
    if(dir && n%30===0)screenshot(join(dir,n+'.png'));
}
if(profile){
    const counts={};
    for(const {name,start,end} of map.fragments)
        counts[name]=(counts[name]||0)+profile.slice(start,end).reduce((a,b)=>a+b,0);
    console.log(Object.entries(counts).sort((a,b)=>b[1]-a[1]).slice(0,30).map(([k,v])=>k+':'+(100*v*16/(104200*960)).toFixed(1)).join(' '));
}
const fps=60*frames.filter(n=>n>=60).length/900;
console.log({draws:frames.length,fps,wraps,maxSlots,active,bumps,origin:ram[0x111],hits:get('hits'),lives:get('lives')});
assert.ok(wraps>=4 && maxSlots>=4 && active>100 && bumps>5 && get('hits')>0 && get('lives')>0);
for(let n=960;n<1050;n++){
    const key=(n===960 || n===1000)?16:n===1020?64:0;
    scan(key,n);
    if(n===980){assert.equal(get('paused'),1);pausedAt=last;}
    if(n===998)assert.equal(last,pausedAt);
}
assert.equal(get('paused'),0);
assert.notEqual(last,pausedAt);
assert.equal(get('autoFire'),0);
assert.ok(new Set(samples.slice(521*260,521*1160)).size>50);
if(dir)writeFileSync(join(dir,'out.raw'),Buffer.from(samples));
// Dodge while the last automatic shots drain. On Flight the stationary
// pilot can lose its final life before the tap, making A exit to the title.
const dodge=get('px')<72?1:2;
for(let n=1050;n<1090;n++)scan(n<1080?dodge:0,n);
assert.ok(get('lives')>0 && !get('title'),'live pilot before manual fire');
assert.ok(!ram.slice(symbols.fire,symbols.fire+6).some((v,i)=>i%2 && v));
// A projectile may have hit an enemy by the final scan.
for(let n=1090;n<1100;n++){
    scan(n===1090?128:0,n);
}
assert.ok(sawShot);
console.log('OK: pause, resume, auto-fire toggle, one-refresh A tap and OUTX');
if(process.argv.includes('--weapons')){
    let n=1100;
    function step(key=0){scan(key,n++);}
    // The pickup itself sets grace to 61 ticks, longer than the 96
    // refresh firing window. Isolate the eight injected pickup trials.
    assert.ok(get('lives')>0);
    step(64);
    for(let id=1;id<=8;id++){
        // A VSYNC can land in the middle of a drop update. Inject
        // between frames so the old object cannot overwrite the new one.
        atDraw=()=>{
            ram[symbols.grace]=100;
            ram[symbols.item]=get('px');ram[symbols.item+1]=get('py')-4;
            ram[symbols.number]=id;ram[symbols.capsule]=0;
        };
        // Another enemy can drop a new item in the same update. Check
        // the pickup's grace reset and the actual weapon, not slot vacancy.
        let collected=false;
        for(let j=0;j<30;j++){
            step();
            if(!atDraw && get('grace')<=61 && get('grace')>=58 && get('weapon')===id){
                collected=true;break;
            }
        }
        assert.ok(collected,JSON.stringify({id,n,grace:get('grace'),weapon:get('weapon'),
            x:get('px'),y:get('py'),drop:get('item'),height:ram[symbols.item+1],capsule:get('capsule'),number:get('number'),draws:get('draws')}));
        assert.equal(get('weapon'),id);
        let seen=false;
        for(let j=0;j<84;j++){
            if(get('grace')<6)ram[symbols.grace]=10;
            step();
            if(ram[symbols.orb+1])seen=true;
        }
        assert.ok(seen,'secondary did not fire '+id);
    }
    // Force one fatal contact, then exercise the actual restart input.
    ram[symbols.lives]=1;ram[symbols.grace]=0;ram[symbols.orb+1]=0;
    ram[symbols.balls]=get('px')+6;ram[symbols.balls+1]=get('py')+2;
    for(let j=0;j<14;j++)step();
    assert.equal(get('lives'),0);
    step(16);
    for(let j=0;j<95;j++)step();
    assert.equal(get('lives'),3);
    assert.equal(get('level'),0);
    assert.equal(get('weapon'),1);
    console.log('OK: all eight injected pickups fired, fatal hit and restart');
}
