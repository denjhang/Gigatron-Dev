// node tests/aleste-video.mjs [ROM] [--standard] [--vertical | --short] [--target]
import {createHash} from 'node:crypto';
import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import {Gigatron} from '../emulator/runjs/resources/gigatron.js';
import {Vga, VSYNC} from '../emulator/runjs/resources/vga.js';
import {findSysExec,loadGt1} from '../emulator/runjs/resources/gt1.js';

const root = new URL('../build/',import.meta.url);
const rom = readFileSync(process.argv.slice(2).find(s=>!s.startsWith("--")) || new URL('emulator/resources/gigatron.rom',root));
const game = process.argv.includes('--standard') ? 'aleste-1-standard.gt1' : 'aleste-1.gt1';
const gt = readFileSync(new URL(game,root));
const map = JSON.parse(readFileSync(new URL(game+'.map.json',root)));
assert.equal(createHash('sha256').update(gt).digest('hex'),map.sha256);
const symbols = Object.fromEntries(map.fragments.map(f=>[f.name,f.start]));
const cpu = new Gigatron({ramAddressWidth:17});
const {ram} = cpu;
const get = name=>ram[symbols[name]];
let seed=17;
for(let i=0;i<ram.length;i++)ram[i]=(seed=Math.imul(seed,1664525)+1013904223)>>>24;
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

const vertical=process.argv.includes('--vertical');
const count=vertical||process.argv.includes('--short')?480:960;
const keys=[0,0,1,1,2,2,0,0,0,0];
function input(n){
    if(n<0)return n===-105?16:0;
    if(vertical)return n<95?8:n<165?1:n<270?4:n<380?2:n<470?8:4;
    return n>=60&&n<110?1:n>=165&&n<275?2:n>=295&&n<350?1:n>=360?keys[Math.floor(n/18)%10]:0;
}
function mask(name){
    const shape=[];
    let start=symbols[name]+2;
    if(start>>8===0x82)start=0x8000+ram[start]+ram[start+1]*256;
    for(let p=start;ram[p+2];p+=3+ram[p+2])
        for(let x=0;x<ram[p+2];x++)shape.push([ram[p]+x+ram[p+1]*160,ram[p+3+x]]);
    return shape;
}
const pilots=['player_0','player_left','player_right','player_1'].map(mask);
// Roll leaves the nose on the longitudinal axis and lowers one wing.
const silhouette=points=>points.map(([p])=>p).sort((a,b)=>a-b);
const nose=points=>silhouette(points).filter(p=>p<2*160);
const [neutral,left,right]=pilots;
assert.deepEqual(nose(left),nose(neutral));
assert.deepEqual(nose(right),nose(neutral));
assert.deepEqual(silhouette(right),silhouette(left.map(([p])=>[p-p%160+13-p%160])));
const lowWing=left.filter(([p])=>p%160<=2);
const highWing=left.filter(([p])=>p%160>=11);
assert.ok(lowWing.length && highWing.length && Math.min(...silhouette(lowWing))>Math.min(...silhouette(highWing))+160);
const terrain=ram.subarray(0x1bc00,0x20000);
const out=new Uint8Array(112*160);
const frames=[], moves=[];
// A camera refresh may retain the existing actors. Count simulation
// updates separately so a faster display cannot hide slower controls.
let logicTicks=0,lastFraction;
let lastDraw=0,prevX=72,prevY=93,margin=0,dark=0,steps=0;
const stats=[0,2].map(line=>({line,checked:0,empty:0,partial:0,reverse:0,tears:0,
    scrollBack:0,pods:0,podBack:0,podMissing:0}));

function locate(shape,x0,x1,y0,y1){
    let best=-1,x,y;
    for(let j=y0;j<=y1;j++)for(let i=x0;i<=x1;i++){
        const start=160*j+i;
        let match=0;
        for(let k=0;k<shape.length;k++){
            const [offset,c]=shape[k];
            if(out[start+offset]===c)match++;
        }
        if(match>best){best=match;x=i;y=j;}
    }
    return {x,y,match:best/shape.length};
}

// Infer the camera from VGA output. The vCPU may already be preparing
// the next frame. RAM narrows the search but never selects the winner.
function camera(){
    let best=Infinity,top;
    for(let dt=-10;dt<=10;dt++){
        let diff=0;
        const start=(get('top')+dt+119)%119;
        for(let y=0;y<112;y++){
            const base=((start+y)%119)*112;
            for(let x=1;x<112;x+=7)diff+=out[y*160+24+x]!==terrain[base+x];
        }
        if(diff<best){best=diff;top=start;}
    }
    return top;
}
// Observe what reached VGA during partial paints, then independently
// compare every finished frame's slots to the simulated positions.
const sprites=['','zako1','zako2','zako3','zako4','zako5_0','zako6','zako7','zako8','zako9_0','hodai_base'];
let masks;
function loadMasks(){
    masks=Object.fromEntries([...sprites.slice(1),'shot01_m','tekidan0','arm1_0','twin','triple','arm8a','arm6a','arm7','arm2c','arm8b'].map(name=>[name,mask(name)]));
    // Nokia sorts type 6 behind type 5. Reconstruct their union from the
    // two independent source masks and check the packed artwork exactly.
    const merged=new Map(masks.arm1_0.map(([p,c])=>[p+2*160,c]));
    for(const [p,c] of masks.shot01_m)merged.set(p+2,c);
    masks.forward=[...merged].sort(([a],[b])=>a-b);
    assert.deepEqual(mask('forward'),masks.forward);
    assert.deepEqual(mask('tip'),masks.shot01_m.filter(([p])=>p<7*160));
    assert.deepEqual(mask('muzzle'),masks.forward.filter(([p])=>p<7*160));
}
function objects(){
    const a=[];
    for(let j=0;j<4;j++){
        const p=symbols.foe+8*j,k=ram[p+2],d=k===10 || k===6?-6:k===2?2:k===1||k===4?1:0;
        if(ram[p+3]&&!ram[p+4])a.push(['enemy',j,ram[p]+d,ram[p+1]+(k===10?-3:k===2?-5:d),sprites[k]]);
    }
    for(const key of ['fire','balls','orb']){
        for(let j=0;j<(key==='orb'?1:3);j++){
            const p=symbols[key]+2*j;
            if(!ram[p+1])continue;
            let x=ram[p],y=ram[p+1],name='tekidan0';
            if(key==='fire'){
                name=get('power')>=8?'triple':get('power')>=4?'twin':'shot01_m';
                x-=name==='shot01_m'?1:6;
            }else if(key==='orb'){
                name=['arm1_0','arm2c','arm8b','arm1_0','arm1_0','arm6a','arm7','arm8a'][get('weapon')-1];
                if(get('paired') && name==='arm1_0')name='forward';
                x+=8-(get(name)>>1);y+=8-(ram[symbols[name]+1]>>1);
            }
            a.push([key,j,x,y,name]);
        }
    }
    for(const o of a){
        const slot={enemy:2,orb:6,fire:10,balls:13}[o[0]]+o[1];
        const linked=get('paired')===1+o[1] && o[0]==='fire';
        const p=symbols.saved+2*(linked?6:slot);
        if(ram[p+1])o.push(ram[p]+(linked?2:0),(ram[p+1]-16-get("phase")+112)%112);
    }
    return a;
}
const motion={};
let priorX,priorTurn;
const lateral={checks:0,stall:0};
function auditPoses(){
    const py=get('py');
    const check=(kind,i,x,y)=>{
        const p=symbols.saved+2*i;
        const r=motion[kind]??={samples:0,stale:0};
        ++r.samples;
        if(x!==ram[p] || 16+(get('phase')+y)%112!==ram[p+1]){
            if(process.env.TRACE && !r.stale)console.log('stale',get('draws'),kind,i,x,y,ram[p],(ram[p+1]-16-get('phase')+112)%112);
            ++r.stale;
        }
    };
    check('pilot',0,get('px')+1,py+1);
    // jsSMS moves by two or three pixels on every held lateral step.
    // Compare displacements per submission separately from wall-clock FPS.
    const turn=get('turn'),px=get('px');
    if(turn===priorTurn && (turn===1 || turn===2) && priorX>=3 && priorX<=141){
        ++lateral.checks;
        if(![2,3].includes((px-priorX)*(turn===1?1:-1)))++lateral.stall;
    }
    priorX=px;priorTurn=turn;
    if(ram[symbols.item+1])check('item',1,get('item')+(get('capsule')?1:4),ram[symbols.item+1]+1);
    for(const [kind,j,x,y] of objects()){
        if(kind==='enemy')check(kind,2+j,x,y);
        if(kind==='balls')check(kind,13+j,x,y);
        if(kind==='fire' && get('paired')!==j+1){
            let top=y;
            if(get('power')<4 && py-y<19){
                if(py-y<10){if(y>=4)top-=4;}
                else if(py===93)top+=2;
            }
            check(kind,10+j,x,top);
        }
    }
    for(let j=0;j<get('slots');j++){
        const p=symbols.orb+5*j;
        if(!ram[p+1])continue;
        if(!j && get('paired')){
            let y=ram[p+1]+1;
            if(py-ram[p+1]<=19){
                if(y>=4 && py-y<10)y-=4;
                else if(py===93)y+=2;
            }
            check('orb',6,ram[p]+3,y);
        }else{
            const w=ram[symbols.extent+12+j*2],h=ram[symbols.extent+13+j*2];
            let x=ram[p]+8-(w>>1),y=ram[p+1]+8-(h>>1);
            if(get('shape')+256*ram[symbols.shape+1]===symbols.arm1_0 && ram[p+3] && ram[p+2]<=1)x+=ram[p+3]>127?-6:6;
            check('orb',6+j,Math.max(0,Math.min(160-w,x)),Math.max(0,Math.min(107-h,y)));
        }
    }
}
let snapshots=[];
const reports={};
const outstanding=new Map();
function coverage(s,n){
    if(!snapshots.length)return;
    const prev=snapshots.at(-1);
    for(const [type,id,x,y,name] of prev){
        const poses=snapshots.concat([objects()]).map(list=>list.find(t=>t[0]===type&&t[1]===id&&name===t[4]));
        if(poses.some(o=>!o||Math.abs(o[2]-x)>12||Math.abs(o[3]-y)>26))continue;
        const shape=masks[name];
        let m=0;
        for(const [, ,a,b] of poses.flatMap(p=>p.length===7?[p,[null,null,p[5],p[6]]]:[p])){
            for(let dy=-3;dy<=3;dy++){
                let matches=0;
                for(const [offset,c] of shape)if(out[160*(b+dy)+a+offset]===c)matches++;
                m=Math.max(m,matches/shape.length);
            }
        }
        const r=reports[type]??={sites:0,lost:0,partial:0,longest:0};
        const key=s.line+'/'+type+'/'+id;
        if(m<.25){
            const old=outstanding.get(key);
            const length=old?.n===n-1?old.length+1:1;
            outstanding.set(key,{n,length});
            r.longest=Math.max(r.longest,length);
        }
        r.sites++;
        if(m<.25)r.lost++;
        else if(m<.7)r.partial++;
        if(m<.7 && process.env.TRACE && !s.line)console.log(n,type,id,x,y,name,m.toFixed(2));
    }
}

function observe(n,s){
    for(let y=0;y<112;y++){
        let p=((y+8)*4+s.line)*640*4;
        for(let x=0;x<160;x++,p+=16){
            const c=(vga.pixels[p]+4*vga.pixels[p+1]+16*vga.pixels[p+2])/85;
            out[y*160+x]=c;
            if(vga.words[(p>>2)+640]!==0xff000000)dark++;
        }
    }
    if(n<0)return;
    if(!masks)loadMasks();
    coverage(s,n);
    const top=camera();
    for(let y=0;y<112;y++){
        let diff=0;
        const base=((top+y)%119)*112;
        for(let x=0;x<112;x++)diff+=out[y*160+24+x]!==terrain[base+x];
        // A torn scanline has an entire strip from another camera.
        if(diff>12){
            // Reject a row that agrees much better with an adjacent step.
            let nearest=diff;
            for(let dy=-3;dy<=3;dy++)if(dy){
                let errors=0;
                const other=((top+y+dy+119)%119)*112;
                for(let x=0;x<112;x++)errors+=out[y*160+24+x]!==terrain[other+x];
                nearest=Math.min(nearest,errors);
            }
            if(diff>48 || diff-nearest>12){s.tears++;break;}
        }
    }
    if(s.top!=null){
        const d=(s.top-top+119)%119;
        if(d>59)s.scrollBack++;
        else if(d && !s.line){steps+=d;moves.push(n);}
    }
    s.top=top;
    // Check the left and right landscape against the same VGA camera.
    // One ship or shot may cover a few rows but never a whole side.
    for(const x0 of [0,136]){
        let equal=0;
        for(let y=0;y<112;y++)for(let x=x0;x<x0+24;x++){
            const sy=(top+y+119+(x0?-30:30))%119;
            if(out[y*160+x]===terrain[sy*112+(x+88)%112])equal++;
        }
        if(equal<112*16)margin++;
    }
    const px=get('px'),py=get('py');
    {
        s.checked++;
        const {x,y,match}=pilots.map(ship=>locate(ship,Math.max(0,Math.min(px,prevX)-7),Math.min(146,Math.max(px,prevX)+9),
            Math.max(0,Math.min(py,prevY)-8),Math.min(98,Math.max(py,prevY)+10))).sort((a,b)=>b.match-a.match)[0];
        if(match<0.75 && process.env.TRACE && !s.line)console.log('pilot',n,get('draws'),px,py,x,y,match.toFixed(2),get('phase'),get('grace'),get('turn'));
        if(match<0.2)s.empty++;
        else if(match<0.75)s.partial++;
        else {
            // Ignore direction changes while the last sampled key is in flight.
            const k=input(n);
            if(!vertical && y!==94)s.reverse++;
            if(k && k===input(n-6) && (k===1&&x<s.x || k===2&&x>s.x ||
                k===4&&y<s.y || k===8&&y>s.y)){s.reverse++;if(process.env.TRACE && !s.line)console.log('reverse',n,k,x,y,s.x,s.y,px,py,get('phase'),top);}
            s.x=x;s.y=y;
        }
    }
    const addr=symbols.item,ix=ram[addr]+1,iy=ram[addr+1]+1;
    if(get('capsule') && iy>6 && iy<90){
        const {y,match}=locate(mask('shot1a'),ix,ix,iy-5,iy+3);
        s.pods++;
        if(match<0.5){
            if(!s.line && process.env.TRACE)console.log('overlap',n,JSON.stringify(objects()),Array.from(ram.slice(symbols.saved,symbols.saved+12)).join(','));
            s.podMissing++;
            if(process.env.TRACE && !s.line)console.log('pod',n,ix,iy,y,match.toFixed(2),get('ground'),ram[symbols.saved+2],ram[symbols.saved+3]);
        }
        else if(y<s.lastPod)s.podBack++;
        s.lastPod=y;
    }else s.lastPod=undefined;
}
for(let n=-200;n<count;n++){
    cpu.inReg=255^input(n);
    let clocks=0;
    do{
        cpu.tick();
        const end=vga.out&~cpu.out&VSYNC;
        vga.tick();
        clocks++;
        if(ram[symbols.draws]!==lastDraw){
            lastDraw=ram[symbols.draws];
            snapshots.push(objects());if(snapshots.length>2)snapshots.shift();if(n>=0){frames.push(n);auditPoses();}
        }
        if(end)break;
    }while(clocks<=104200);
    if(n!==-200)assert.equal(clocks,104200);
    if(n>=-120)for(const s of stats)observe(n,s);
    // A VSYNC can interrupt between +=2 and the wrap subtraction.
    const fraction=get('shotFraction')%5;
    if(n>=0){
        if(fraction!==lastFraction){
            assert.equal(fraction,(lastFraction+2)%5,'skipped logic tick');
            ++logicTicks;
        }
        assert.equal(stats[0].top,stats[1].top);
        assert.ok(get('lives') && !get('title'));
        prevX=get('px');prevY=get('py');
    }
    lastFraction=fraction;
}
function gaps(a){
    const b=a.slice(1).map((v,i)=>v-a[i]).sort((x,y)=>x-y);
    return {p95:b[Math.floor(.95*b.length)],max:b.at(-1),short:b.filter(n=>n<2).length};
}
// The linker emits a single symbol for the whole zero-page block.
const target=ram[symbols.soundZp+14]?30:25;
const fps=60*frames.length/count;
console.log(JSON.stringify({vertical,target,count,fps,draws:frames.length,drawGaps:gaps(frames),
    moves:moves.length,scrollGaps:gaps(moves),steps,logicTicks,logicHz:60*logicTicks/count,
    motion,lateral,pixelsPerSecond:60*steps/count,margin,dark,stats,reports}));
for(const [kind,r] of Object.entries(motion))assert.equal(r.stale,0,'stale '+kind);
assert.ok(Math.abs(logicTicks-frames.length)<=1,'every draw must advance simulation');
assert.ok(lateral.checks && !lateral.stall,'continuous lateral motion');
assert.equal(margin+dark,0);
assert.ok(moves.length && frames.length && steps>0);
for(const s of stats){
    assert.equal(s.checked,count);
    if(count===960)assert.ok(s.pods>0);
    for(const key of ['empty','partial','reverse','tears','scrollBack','podBack','podMissing'])
        assert.equal(s[key],0,key+' on scanline '+s.line);
}
for(const type of ['enemy','fire','orb','balls'])assert.ok(reports[type]?.sites>0,type);
assert.equal(reports.enemy.lost,0,'unmatched enemy');
if(process.argv.includes('--target')){
    const failures=[];
    if(fps<target || logicTicks+1<count*target/60 || moves.length+1<count*target/60)failures.push('FPS');
    if(gaps(moves).max>Math.ceil(60/target) || gaps(moves).short)failures.push('cadence');
    for(const [name,r] of Object.entries(reports))if(r.lost)failures.push(name);
    assert.deepEqual(failures,[],'strict video acceptance');
}
