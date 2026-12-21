// Controller-only campaign replay. The separate --game-over fixture hands
// control to a stationary human at Base 1 by clearing just the demo flag.
import assert from 'node:assert/strict';
import {readFileSync,writeFileSync} from 'node:fs';
import {createHash} from 'node:crypto';
import {Gigatron} from '../emulator/runjs/resources/gigatron.js';
import {loadGt1,findSysExec} from '../emulator/runjs/resources/gt1.js';
import {ROM_128K7S8} from '../emulator/runjs/resources/profile.js';
import {loadExperiment} from '../rom/experiments/blit-test.mjs';

const file=name=>readFileSync('build/'+name);
const cpu=new Gigatron({ramAddressWidth:17}),r=cpu.ram;
const plus=process.argv.includes('--plus');
const extended=plus||process.argv.includes('--base2');
const filename=plus?'contra-plus.gt1':extended?'contra-base2.gt1':'contra-campaign.gt1';
const folder=plus?'plus/':extended?'base2/':'';
const gt=file(filename),layout=JSON.parse(file(filename+'.map.json'));
const name=process.argv[2]||'unpack';
const rom=name==='stock'?file('emulator/resources/gigatron.rom'):loadExperiment(name);
const sha=b=>createHash('sha256').update(b).digest('hex');
if(name==='stock')assert.equal(sha(rom),ROM_128K7S8);
assert.equal(sha(gt),layout.sha256);
for(let i=0;i<65536;i++)cpu.rom[i]=rom.readUInt16BE(2*i);
r.fill(0);
let boots=0;
const exec=findSysExec(cpu);
for(let i=0;i<cpu.hz&&boots<2;i++){cpu.tick();if(cpu.pc===0xaf||cpu.nextpc===exec)boots++;}
assert.equal(boots,2);
const binary=new DataView(gt.buffer,gt.byteOffset,gt.length);
const reload=process.argv.includes('--reload');
const leave=process.argv.includes('--exit-demo');
const gameOver=process.argv.includes('--game-over');
const fallback=process.argv.includes('--fallback');
const {replayRequested}=loadGt1(cpu,binary,{allowReplay:reload});
if(reload)assert(plus&&replayRequested);
if(fallback)assert(plus&&!reload);
const w=p=>r[p]+(r[p+1]<<8);
const symbols=fs=>Object.fromEntries(fs.map(f=>[f.name,f.start]));
const first=symbols(layout.fragments),late=symbols(layout.overlay);
const mixer=layout.overlay.find(f=>f.name==='mix_osc').start;
// RET in play_tick is reached after either the native or the portable mixer.
const afterMix=fragments=>fragments.find(f=>f.name==='play_tick').end-1;
const firstMixed=afterMix(layout.fragments),mixed=afterMix(layout.overlay);
const prefix=readFileSync('../../../build/contra-prefix'+(extended?'4':'')+'.gt1');
const expected=new Uint8Array(65536);
for(let i=0;!i||prefix[i];){
    const n=prefix[i+2]||256;
    expected.set(prefix.subarray(i+3,i+3+n),prefix.readUInt16BE(i));
    i+=3+n;
}
const program=file(folder+'campaign-program.bin');
if('artTail' in layout){
    // Independently decode the first GT1 stream including the title's
    // loader and the continuation bytes in its unused suffix.
    const flat=new Uint8Array(65536);
    for(let i=0;!i||gt[i];){
        const size=gt[i+2]||256;
        flat.set(gt.subarray(i+3,i+3+size),gt.readUInt16BE(i));i+=size+3;
    }
    const art=new Uint8Array(0x7800);
    let end=0;
    for(let p=0x800;flat[p];){
        const c=flat[p++];
        if(c<64){art.set(flat.slice(p,p+c),end);p+=c;end+=c;continue;}
        const d=c<128?flat[p++]+256*flat[p++]:1+256*(c&7)+flat[p++];
        const n=c<128?c-60:(c>>3)-13;
        assert(d>=n&&d<=end);
        art.copyWithin(end,end-d,end-d+n);end+=n;
    }
    assert.equal(end,art.length);
    expected.set(art.slice(0,256),0x800);
    const offset=layout.artTailStart;
    assert(offset>256&&offset+layout.artTail<=3324&&art[offset-1]===0);
    expected.set(art.slice(offset,offset+layout.artTail),0x800+offset);
    if(layout.atlasTail){
        for(const [p,len] of [plus?[0x32b0,1872]:[0x3790,624],...Array.from({length:8},(_,k)=>[0x68f0+256*k,16]),...Array.from({length:8},(_,k)=>[0x70d0+256*k,48])]){
            assert(!expected.slice(0x800+p,0x800+p+len).some(Boolean));
            expected.set(art.slice(p,p+len),0x800+p);
        }
    }
    assert.deepEqual(art,expected.slice(0x800,0x8000));
}
const moreRooms=new Set();
let gemini=false,duo=false,clearScans=0;
const snowRooms=new Set();
const label=level=>['','','Base','Waterfall','Base2','Snow'][level];
let starts=0,stage=0,prev='',camera=1040,min=1040,air=0,frames=0,stops=0;
const rooms=new Set(),stages=new Set();
const quick=process.argv.includes('--boot');
const mate=process.argv.includes('--mate');
const inputs=[[1,4],[1,4],[1,128],[2,4],[2,4],[2,128],[2,64],[1,4],[1,16]];
let step=0,wait=0,escort=false;
const captures=new Set(),cards=new Set();
const rates=new Map(),costs=new Map();
const hot=process.argv.includes('--hot');
const labels=[null,...[layout.fragments,layout.overlay].map(fs=>{
    const a=Array(65536).fill('?');
    for(const f of fs)if(f.kind==='CODE')a.fill(f.name,f.start,f.end);
    return a;
})];
let active,slide=0;
let pending=false,checked=0,edgeCount=0,snowChecks=0;
const audit=process.argv.includes('--pixels');
const auditRuns=process.argv.includes('--check-spans');
const timeline=process.argv.includes('--jungle-timeline');
const captureLogic=Number(process.argv.find(a=>a.startsWith('--logic='))?.slice(8));
if(captureLogic)assert(timeline&&captureLogic>0&&Number.isInteger(captureLogic));
const draws=[];
const transitions=process.argv.includes('--transitions');
const rewards=process.argv.includes('--rewards');
const detail=process.argv.includes('--detail');
const songs=[],eventsLog=[],capsules=[],collected=[],ordnance=new Set();
let previousPower=0;
const edgeColumns=[new Set(),new Set()];
let lastStage=0,lastSong=0,previousLife=3,previousGun=-1,stepTick=-1;
const pulseSteps=['01000000','01100000','01111000','10011111'];
const pulseChecks=[0,0],bassChecks={fx:0,bass:0};
let fxActive=false,restores=0;
function checkAudioOutput(scan,voice,level){
    // Check the oscillator registers and the actual 64 cells after mixing.
    // A correct note trace can still be silent if its wave was never installed.
    const hasFx=!!(w(voice.fxkeys+2*r[voice.fxTracks+10])&&(r[voice.fxTracks+11]&15));
    for(let i=0;i<3;i++){
        const fx=i===2&&hasFx;
        const p=fx?voice.fxTracks:voice.tracks+16*i;
        const reg=0x1fa+256*i;
        const duty=r[p+(fx?11:7)]>>6;
        const key=w((fx?voice.fxkeys:voice.tonekeys)+2*r[p+10]);
        const gain=fx&&!key?0:r[p+11]&15;
        const msg='oscillator '+(i+1)+' stage '+level+' scan '+scan;
        assert.equal(r[reg+1],[2,3,1][i],msg+' waveform selector');
        assert.equal(w(reg+2),key,msg+' frequency');
        assert.equal(r[reg],r[(i===2?voice.volume:voice.pulseGain)+gain],msg+' gain');
        for(let j=0;j<64;j++){
            const sample=r[0x700+4*j+r[reg+1]];
            const level=(j<32?31-j:j-32)>>1;
            const want=i===2&&!fx?(level<<2)+(level>>2):63*Number(pulseSteps[duty][j>>3]);
            if(sample!==want)
                assert.fail(msg+' duty '+duty+' sample '+j+' = '+sample+' expected '+want);
        }
        if(i===2)bassChecks[fx?'fx':'bass']++;
        else if(key&&gain)pulseChecks[i]++;
    }
    if(fxActive&&!hasFx)restores++;
    fxActive=hasFx;
}
function trackMusic(scan){
    const idx=r[late.songReq];
    if(idx){
        lastSong=idx;
        songs.push({stage:r[late.stage],idx,scan,rows:[]});
    }
}
function trackRow(scan){
    const song=songs.at(-1);
    if(!song||!lastSong)return;
    const p=late.tracks;
    const row=[0,1,2,3].flatMap(k=>{
        const a=p+k*16;
        return [r[a+2],r[a+10],r[a+11],r[a+7]>>6];
    });
    row.push(r[late.fxTracks+10],r[late.fxTracks+26]);
    song.rows.push(row);
    if(lastSong===4&&![0,16,32,48].some(d=>w(p+d))) {
        console.log('CLEAR ends',song.stage,song.rows.length,scan-song.scan);
        lastSong=0;
    }
}
// Take control at the first stable ledge, fire in six directions and
// rewind the machine after each input so the regular route is unchanged.
function checkLaser(){
    const state={...cpu},before=r.slice(),s=late.shots;
    for(const [keys,id,dx,dy] of [[1,36,5,0],[2,36,-5,0],[8,35,0,-5],
            [9,37,4,-5],[10,38,-4,-5],[5,38,5,3]]){
        Object.assign(cpu,state);r.set(before);
        r[late.demo]=r[late.partner]=r[late.delay]=0;
        r[late.weapon]=4;r.fill(0,s,s+16);
        // Isolate the shot from the weapon box at (72,1120) and the
        // moving soldiers. A hit can expire it before the first draw.
        r[late.px]=64;r[late.foeCount]=0;
        cpu.inReg=255^(64|keys);
        let publishing=false,drawn=false;
        for(let cycle=0;cycle<24*104200;cycle++){
            cpu.tick();
            if(cpu.pc!==0x307)continue;
            if(w(22)===late.publish)publishing=true;
            if(publishing&&w(22)===(late.audio??late.music)){
                publishing=false;
                if(r[s+6]){drawn=true;break;}
            }
        }
        assert(drawn,'laser draw '+[keys,w(late.px),w(late.py),r[late.weapon],...r.slice(s,s+16)]);
        assert.equal(r[s+7],4,'laser input '+keys);
        assert.deepEqual([r[s+4],r[s+5]],[dx&255,dy&255],'laser velocity '+keys);
        const ids=[];
        for(let i=0;i<r[late.sprite_state];i+=2)ids.push(w(late.priorID+i));
        assert(ids.includes(id),'laser sprite '+[keys,id,ids]);
        capture('laser'+keys);
    }
    Object.assign(cpu,state);r.set(before);
    console.log('Six Waterfall laser directions verified');
}
let testedLaser=false;
const hitEntry=layout.overlay.find(f=>f.name==='waterfall_hit')?.start;
let targetChecks=0,targetHits=0,expectedTarget=null;
function predictTarget(){
    assert.equal(expectedTarget,null,'missing Waterfall hit');
    const s=w(late.flying),x=w(s),y=w(s+2);
    targetChecks++;
    for(let i=0;i<r[late.foeCount];i++){
        const e=late.foe+i*8;
        if(!r[e+5]||[16,17,18].includes(r[e+4]))continue;
        if(Math.abs(w(e)-x)>7||y<w(e+2)-13||y>w(e+2)+1)continue;
        expectedTarget=e;
        return;
    }
    if(!w(late.cam))expectedTarget=0;
}
const jumpSamples=new Map(),damagePoses=new Set(),impacts=new Set();
const clearHolds=new Map(),manualHolds=new Set();
const rollerPictures=new Set(),rockPictures=new Set(),firePictures=new Set();
const metalTargets=new Set(),smallRings=new Set();
let metalPending=null;
function checkMetalAttack(){
    if(metalPending===null)return;
    // Check both notes after mixing, before another trigger can replace
    // the hit. checkAudioOutput already compares the physical registers.
    for(const i of [0,1]){
        const seq=w(first.fx_heads+40+2*i);
        const note=first.fxnotes+2*r[seq+2];
        assert.equal(w(first.fxTracks+16*i+10),w(note),'metal lane '+i);
    }
    assert(w(0x3fc)&&r[0x3fa]<127&&r[0x4fa]<127,'silent metal attack');
    metalTargets.add(metalPending);
    metalPending=null;
}
function checkClearPose(ids){
    const slot=ids.findIndex(id=>id>=80&&id<=88||[8,9,24,25].includes(id));
    assert(slot>=0,'invisible player after clear '+[r[late.stage],r[late.room],r[late.retreat],ids]);
    if(mate)assert(ids.some(id=>id===150||id===151),'missing companion after clear');
    // Compare the visible display, not the shadow buffer. A departing
    // round can overlap the player, so allow partial occlusion.
    const addr=w(late.saved+slot*2)-(name==='stock'?0:128);
    let p=32768+w(w(late.pics)+2*ids[slot])+2,visible=0,total=0;
    while(r[p+2]){
        for(let k=0;k<r[p+2];k++){
            if(r[addr+r[p]+256*r[p+1]+k]===r[p+3+k])visible++;
            total++;
        }
        p+=3+r[p+2];
    }
    assert(total&&visible*2>=total,'cleared room player pixels '+[visible,total,ids]);
}
function waitForUp(level){
    const state={...cpu},before=r.slice();
    r[late.demo]=0;
    let draw=false,held=0,walking=false;
    for(let i=0;i<104200*120;i++){
        cpu.inReg=held>=30?255^8:255;
        cpu.tick();
        if(cpu.pc!==0x307)continue;
        if(w(22)===late.publish)draw=true;
        if(!draw||w(22)!==(late.audio??late.music))continue;
        draw=false;
        const ids=[];
        for(let i=0;i<r[late.sprite_state];i+=2)ids.push(w(late.priorID+i));
        checkClearPose(ids);
        if(r[late.walkTime]){walking=true;break;}
        held++;
    }
    assert(held>=30&&walking,'manual wait and Up '+[level,held]);
    Object.assign(cpu,state);r.set(before);manualHolds.add(level);
}
const approach=new Set(),jumps=new Set(),fans=new Set(),clipped=new Map(),waterArt=new Set();
function checkActors(){
    const level=r[late.stage], room=r[late.room], key=level+'/'+room;
    const ids=[];
    for(let i=0;i<r[late.sprite_state];i+=2)ids.push(w(late.priorID+i));
    if(level===3){
        if(w(late.cam)===1040&&[12,28,38,48,58,68].includes(r[late.ticks]))
            capture('drop'+r[late.ticks]);
        for(const id of ids){
            if([74,56,57,58].includes(id)){rockPictures.add(id);capture('rock'+id);}
            if([121,41,42,43].includes(id)){firePictures.add(id);capture('fire'+id);}
        }
        if(!testedLaser&&r[late.grounded]&&w(late.cam)===1040&&r[late.ticks]>2){
            checkLaser();testedLaser=true;
        }
        for(const id of ids)waterArt.add(id);
        if(ids.some(id=>[101,107,110].includes(id)))capture('gun'+ids.find(id=>[101,107,110].includes(id)));
        return;
    }
    if(level!==2&&level!==4)return;
    const boss=room===(level===2?5:8);
    if(level===2&&boss)for(const id of ids)if(id>=89&&id<=92){
        smallRings.add(id);capture('ring'+id);
    }
    for(const id of ids)if(id>=153&&id<=156){rollerPictures.add(id);capture('roller'+id);}
    if(!r[late.core]&&!r[late.walkTime]&&!r[late.dying]&&r[late.exitTime]<=1){
        checkClearPose(ids);
        clearHolds.set(key,(clearHolds.get(key)||0)+1);
        if(r[late.retreat]===12)capture('hold'+level+'-'+room);
        if(room===0&&!r[late.retreat]&&!manualHolds.has(level))waitForUp(level);
    }
    if(ids.includes(99)){
        assert(boss);
        damagePoses.add(level);
        if(!r[late.burst])capture('wreck'+level+'-'+ids.filter(id=>id===99).length);
    }
    if(!r[late.grounded]&&r[late.core]===1&&!r[late.done]){
        const age=(r[late.frame]-r[late.takeoff])&255;
        const y=w(late.py);
        assert(age<(boss?60:49));
        assert.equal(y,105-r[late.indoorY+(boss?49:0)+age]);
        assert(ids.includes([8,9,24,25][Math.floor(age/5)%4]),'curl pose '+[age,ids]);
        if(!jumpSamples.has(key))jumpSamples.set(key,[]);
        jumpSamples.get(key).push([age,y]);
        if(room===0)capture('arc'+level+'-'+Math.floor(age/6));
    }
    if(ids.includes(87)||ids.includes(88))approach.add(level);
    if(!r[late.grounded]&&w(late.py)<85&&ids.some(id=>[8,9,24,25].includes(id))){
        jumps.add(key);capture('entry'+level);
    }
    const s=late.shots;
    if(ids.filter(id=>id===32).length===2&&r[s+7]===3&&r[s+15]===3&&w(s+8)-w(s)>=8){
        fans.add(level);capture('fan'+level);
    }
    if(!r[late.done])return;
    const j=ids.indexOf(145),y=w(late.py);
    if(j<0||y>=18)return;
    if(!clipped.has(level))clipped.set(level,new Set());
    clipped.get(level).add(y);
    if([17,12,8,4,1].includes(y))capture('lift'+level+'-'+y);
    for(const id of mate?[145,146]:[145]){
        const slot=ids.indexOf(id);
        assert(slot>=0);
        const pos=w(late.saved+slot*2);
        assert.equal(pos>>8,16);
        const x=(pos&255)-(name==='stock'?0:128);
        let a=32768+w(w(late.pics)+2*id)+2;
        while(r[a+2]){
            const row=y-18+r[a+1];
            if(row>=0)for(let k=0;k<r[a+2];k++)
                assert.equal(r[(16+row)*256+x+r[a]+k],r[a+3+k],'elevator crop '+[level,id,y,row,k]);
            a+=3+r[a+2];
        }
    }
}
function logPlay(scan){
    const lv=r[late.stage],t=r[late.ticks];
    if(lastStage===lv&&stepTick===t)return;
    stepTick=t;lastStage=lv;
    const gun=r[late.weapon]+16*r[late.rapid],hp=r[late.lives];
    if(hp!==previousLife||gun!==previousGun)console.log('change',lv,scan,hp,gun,w(late.px),w(late.py));
    previousLife=hp;previousGun=gun;
    if(lv===3&&!r[late.done]){
        const power=r[late.power];
        if(power&&power!==previousPower)capsules.push('RMFSLB'[power-1]);
        if(previousPower&&!power&&Math.abs(w(late.px)-w(late.ix))<9&&
            Math.abs(w(late.py)-w(late.iy))<14)collected.push('RMFSLB'[previousPower-1]);
        previousPower=power;
    }
    if((lv===2||lv===4)&&!r[late.done]){
        for(let i=0;i<r[late.sprite_state];i+=2){
            const id=w(late.priorID+i);
            if(id===30||id>=89&&id<=92||id>=0x64&&id<=0x67||id>=0x6d&&id<=0x72||id>=147&&id<=149)
                ordnance.add(id);
            if(r[late.room]<(lv===2?5:8))
                assert(!(id>=0x64&&id<=0x67||id>=0x6d&&id<=0x72),'Boss shot in corridor');
        }
    }
    const vec=(a,n)=>[...r.subarray(a,a+n)];
    eventsLog.push([lv,scan,t,r[late.room],hp,gun,w(late.px),w(late.py),w(late.cam),
        r[late.wave],r[late.power],r[late.soldier],w(late.points),r[late.grounded],
        vec(late.foe,80),vec(late.rounds,24),vec(late.shots,16),r[late.dying],r[late.done]]);
}
function saveLog(){
    const trace={gt:sha(gt),songs,eventsLog,ordnance:[...ordnance].sort((a,b)=>a-b),
        capsules,collected};
    writeFileSync('build/'+folder+'detail-'+name+(mate?'-mate':'')+'.json',JSON.stringify(trace));
}
if(detail)process.on('exit',saveLog);
const rewardGaps=[],fallGaps=[],rewardY=[0,0];
let maxMove=0,lastScan=0,settled=0;
function measureRewards(scan){
    const gap=scan-lastScan;
    lastScan=scan;
    let moving=false,falling=false;
    for(let i=0;i<2;i++){
        const a=first.drop+i*16,slot=i?6:1;
        if(!r[a+8]||r[a+11]||r[a+14]>1){rewardY[i]=0;continue;}
        const y=r[first.oldY+slot]+4;
        if(rewardY[i])maxMove=Math.max(maxMove,Math.abs(y-rewardY[i]));
        if(r[a+14]===1){
            assert.equal((r[a+9]+4)&7,0,'Item bottom off the tile grid');
            if(y!==r[a+9]){
                assert.equal(y,r[a+9]+3);
                assert(rewardY[i]>y);
                rewardY[i]=y;
            }else{settled++;rewardY[i]=0;}
            continue;
        }
        if(!r[a+13]&&r[a+9]<=116){
            assert.equal(r[first.oldPose+slot],[128,129,126,124,125,127][r[a+10]]);
            assert.equal(y,Math.max(12,r[a+9]));
            if(r[a+8]>=22&&r[a+8]<=138){
                const base=184+12*(r[first.oldPose+slot]-124);
                const x=r[a+8]+w(first.camera)-6;
                for(let j=2;j<=6;j++)for(let k=3;k<=8;k++)
                    assert.equal(r[(y+4+j)*256+((x+k)&255)],r[0x800+256*j+base+k],
                        'reward letter '+logic+' y='+y+' x='+x);
            }
        }
        moving=true;
        if(r[a+7]<128)falling=true;
        rewardY[i]=y;
    }
    if(moving)rewardGaps.push(gap);
    if(falling)fallGaps.push(gap);
}
function reportRewards(){
    assert(settled>0);
    assert(maxMove<=4,'Jump in displayed reward position');
    for(const [what,gaps] of [['air',rewardGaps],['fall',fallGaps]]){
        gaps.sort((a,b)=>a-b);
        const scans=gaps.reduce((a,b)=>a+b,0);
        console.log(what,'draws',gaps.length,'scans',scans,'fps',(gaps.length*cpu.hz/104200/scans).toFixed(2),
            'p95',gaps[Math.floor(.95*gaps.length)],'max',gaps.at(-1),'dy',maxMove);
        assert(gaps.length>20);
    }
}
const exits=new Set(),headers=new Set(),quiet=new Map(),loot=[];
let inventory=-1;
function checkHeader(level){
    // The port labels attract mode explicitly. Manual life tiles stay intact.
    const title='DEMO PLAY';
    for(let y=0;y<8;y++)for(let x=0;x<160;x++){
        const col=x-62,dx=col&3;
        const ink=col>=0&&col<36&&dx<3&&
            (expected[first.font+3*(title.charCodeAt(col>>2)-32)+dx]&(128>>y));
        assert.equal(r[0x800+y*256+x],ink?0x34:0,'HUD '+level+' '+x+','+y);
    }
    headers.add(level);
}
let previousDraw=0,previousLogic=0,logic=0;
function recordDraw(scan){
    const step=r[first.logicFrame];
    logic+=(step-previousLogic)&255;
    previousLogic=step;
    previousDraw=r[first.ticks];
    const camera=w(first.camera);
    if(rewards)measureRewards(scan);
    if(logic===captureLogic){
        writeFileSync('build/'+folder+'logic-'+name+'-'+logic+'.bin',r);
        console.log(name,'Captured Jungle RAM at logic',logic);
        process.exit(0);
    }
    draws.push({scan,logic,camera,x:r[first.heroX],y:r[first.heroY],pose:r[first.heroPose],
        room:r[first.room],lives:r[first.lives],kills:r[first.kills],score:w(first.points),
        goal:r[first.goal],hold:r[first.hold],pixels:sha(playfield(16+camera))});
}
let runChecks=0,runPixels=0;
let placements=0,placed=null;
let painting=null;
function predictRuns(){
    assert.equal(painting,null);
    const address=p=>p&32768?p^cpu.bank:p;
    const base=w(160);
    const before=r.slice(0x800,0x8000);
    let p=address(w(162));
    for(let i=0;r[p+2];i++){
        assert(i<1024,'Unterminated span list');
        const x=(base+r[p])&255,y=(base>>8)+r[p+1],length=r[p+2];
        assert(y>=8&&y<128&&x+length<=256,'Sprite outside a video row');
        before.set(r.subarray(p+3,p+3+length),256*(y-8)+x);
        p+=3+length;
        runPixels+=length;
    }
    painting={before,base,ptr:w(162),bank:cpu.bank,code:w(22)};
}
if(leave||gameOver)assert(reload&&!audit&&!hot&&leave!==gameOver);
const changes=new Map();
function playfield(left){
    const pixels=Buffer.alloc(128*112);
    for(let y=0;y<112;y++){
        const row=r[272+2*y]*256;
        for(let x=0;x<128;x++)pixels[y*128+x]=r[row+((left+x)&255)];
    }
    return pixels;
}
function sample(key,left){
    if(!changes.has(key))changes.set(key,{last:null,frames:0,distinct:0,hash:createHash('sha256')});
    const meter=changes.get(key),pixels=playfield(left);
    if(!meter.last||!pixels.equals(meter.last))meter.distinct++;
    meter.frames++;meter.last=pixels;meter.hash.update(pixels);
}
// Recompose Waterfall and bonus images from the map and raw transparent
// runs. This catches stale underlays, destruction errors and ring errors.
function checkPlayfield(snow=false){
    const cam=w(late.cam),phase=r[late.phase],origin=name==='stock'?16:0;
    const visible=new Uint8Array(128*112);
    for(let y=0;y<112;y++)for(let x=0;x<128;x+=8){
        const tile=65536+32*((snow?14*r[late.room]:0)+((cam+y)>>3))+(x>>2);
        const src=32768+w(tile)+256*((cam+y)&7);
        visible.set(r.subarray(src,src+8),y*128+x);
    }
    if(snow&&!r[late.armor]){
        const room=r[late.room], t=r[late.retreat];
        const left=[80,64,48][room], top=room===2?16:48;
        const width=16*Math.min(room===2?2:3,Math.floor((32-t)/8));
        for(let y=top;y<top+32;y++)visible.fill(0,128*y+left,128*y+left+width);
    }
    const count=r[late.sprite_state];
    assert(count<=32);
    for(let k=0;k<count;k+=2){
        const id=w(late.priorID+k),pos=w(late.saved+k);
        if(snow&&([0x1f,0x20,0x22,0x23,0x79].includes(id)))
            assert((w(late.priorXY+k)>>8)<=80,'round below ice');
        let p=32768+w(w(late.pics)+2*id);
        const x=(pos&255)-(name==='stock'?16:128),y=((pos>>8)-16+112-phase)%112;
        if((pos>>8)+r[p+1]>128)edgeCount++;
        const over=snow&&(w(late.priorXY+k)>>8)===80?Math.max(0,(w(late.priorXY+k)&255)+Math.ceil(r[p]/2)-128):0;
        p+=2;
        while(r[p+2]){
            const n=r[p+2];
            const dx=x+r[p]+over;
            if(dx<128)visible.set(r.subarray(p+3,p+3+Math.min(n,128-dx)),128*(y+r[p+1])+dx);
            p+=3+n;
        }
    }
    for(let y=0;y<112;y++){
        const src=r[272+2*y]*256+origin;
        for(let x=0;x<128;x++)if(visible[y*128+x]!==r[src+x])
            assert.fail(label(r[late.stage])+' pixel '+[checked,x,y,cam,phase,count,visible[y*128+x],r[src+x]]);
    }
    if(snow)snowChecks++;
    else checked++;
}
function count(key,tick){
    if(!rates.has(key))rates.set(key,{scans:0,draws:0,tick});
    const c=rates.get(key);
    if(c.scans){c.draws+=(tick-c.tick)&255;}
    c.tick=tick;c.scans++;
}
function capture(id){
    if(!process.argv.includes('--capture')||captures.has(id))return;
    const data=Buffer.alloc(160*120);
    for(let y=0;y<120;y++)for(let x=0;x<160;x++){
        if(r[11]===251&&y>=8&&(x<16||x>=144))continue;
        data[y*160+x]=r[r[256+2*y]*256+((x+(y>=8?r[273]:0))&255)];
    }
    writeFileSync('build/'+folder+'campaign-'+name+(mate?'-mate':'')+'-'+id+'.bin',data);
    captures.add(id);
}
const match=(offset,bytes)=>assert.equal(sha(r.subarray(offset,offset+bytes.length)),sha(bytes),'memory at '+offset);
function advance(n,buttons=0){
    cpu.inReg=255^buttons;
    for(let i=0;i<n*104200;i++)cpu.tick();
}
function checkPickup(){
    // Snapshot a completed standing pose. Exercise the real item loop
    // with a resting badge, including the old S-over-L demo failure.
    const saved={...cpu},before=r.slice(),x=r[first.heroX],y=r[first.heroY]-4;
    assert.equal(r[first.inAir],0);
    for(const demo of [0,1])for(const [kind,dx,gun,rapid] of
        [[4,0,4,0],[2,0,2,0],[3,0,3,1],[1,0,1,0],[4,20,3,1]]){
        Object.assign(cpu,saved);r.set(before);
        r[first.demo]=demo;r[first.weapon]=3;r[first.rapid]=1;
        const a=first.drop;
        r.set([0,2*(x+dx-16),0,2*y,0,0,0,0,x+dx,y,kind,0,0,0,1,0],a);
        advance(9);
        assert.deepEqual([r[first.weapon],r[first.rapid],!!r[a+8]],[gun,rapid,dx!==0],
            'pickup '+[demo,kind,dx]);
    }
    console.log(name,'10 manual and demo pickup checks passed');
    process.exit(0);
}
function verifyReturn(reason){
    let delay=0;
    while(!replayRequested()&&delay<250){advance(1);delay++;}
    assert(replayRequested(),'Missing replay request after '+reason);
    if(reason==='idle')assert(delay>90);
    cpu.reset();
    let calls=0;
    for(let i=0;i<cpu.hz&&calls<2;i++){
        cpu.tick();
        if(cpu.pc===0xaf||cpu.nextpc===exec)calls++;
    }
    assert.equal(calls,2);
    const next=loadGt1(cpu,binary,{allowReplay:true});
    assert.equal(next.replayRequested(),false);
    // Ignore stale state until the real opening program executes again.
    let entered=false;
    for(let f=0;f<2600;f++){
        for(let i=0;i<104200;i++){
            cpu.tick();
            if(!entered&&cpu.pc===0x307&&w(22)===0x200){
                match(512,expected.slice(512,1792));
                match(32768,expected.slice(32768));
                match(65536,expected.slice(2048,32768));
                entered=true;
            }
        }
        if(entered&&r[first.state]===1&&!r[first.busy]&&r[257]===0){
            assert.equal(r[first.demo],0);
            assert.equal(r[first.partner],0);
            if(reason!=='idle'){advance(4,16);advance(4);}
            for(let i=0;i<1600;i++){
                advance(1);
                if(r[first.state]!==4||r[first.busy])continue;
                assert.equal(r[first.demo],Number(reason==='idle'));
                assert.equal(r[first.lives],3);
                assert.equal(w(first.points),0);
                if(transitions&&reason!=='idle'){
                    // One active player and two reserve medals.
                    for(let y=0;y<8;y++)for(let x=0;x<160;x++){
                        const dx=(x-24)%6;
                        const on=x>=24&&x<34&&dx<4&&(expected[first.hudTiles+dx]&(128>>y));
                        assert.equal(r[0x800+y*256+x],on?48:0,'manual HUD '+x+','+y);
                    }
                }
                console.log(name,reason,'title to Jungle OK, request delay',delay);
                return;
            }
            assert.fail('Jungle did not start');
        }
    }
    assert.fail('Opening did not return');
}
function checkPreparedRuns(art){
    // Independently assemble every installed row, including sprites that the
    // demo never visits. No routine may reach the next page or its raw data.
    const dispatch=Buffer.alloc(160);
    let page=254,partial=0;
    for(let j=art.length-111;art[j];j+=3,page--){
        const id=art[j];
        assert(!dispatch[id]&&id<160&&page*256>=32768+art.length);
        dispatch[id]=page;
        let p=art.readUInt16LE(j+1)-32768;
        const code=[];
        for(let n=0;n<19&&art[p+2];n++){
            code.push(0x11,art[p],art[p+1],0x99,0xa0,0x2b,0x88,0xc6,0x8a,3,0x35,0xcf,art[p+2]);
            p+=3+art[p+2];
        }
        if(art[p+2])partial++;
        code.push(255);
        match(32768+page*256,Buffer.from(code));
    }
    match(0x17f00,dispatch);
    assert(partial>0);
    console.log('Prepared sprites',254-page,'with interpreted tails',partial);
}
let handoffAt=-1,quietScans=0,steadyDAC=-1;
for(let f=0;f<36000;f++){
    if(mate&&starts===1){
        if(wait)wait--;
        else if(step<inputs.length&&r[first.state]===inputs[step][0]&&!r[first.busy]){step++;wait=13;}
        cpu.inReg=wait>9?255^inputs[step-1][1]:255;
    }
    for(let i=0;i<104200;i++){
        cpu.tick();
        if(handoffAt>=0&&f>=handoffAt+2&&starts===1){
            const dac=cpu.outx&240;
            if(steadyDAC<0)steadyDAC=dac;
            if(dac!==steadyDAC)assert.fail('DAC changed during unpack '+[f,i,steadyDAC,dac,r[44]]);
        }
        if(audit&&cpu.pc===0xed00&&starts===2){
            assert(['place','compact'].includes(name),'Unexpected extended ROM call');
            const x=r[162],y=r[163],width=r[174],height=r[175],scroll=r[late.phase];
            assert(x<128&&y>0&&y<=112&&width>0&&width<=16&&height>0&&height<=24);
            placed=128+Math.max(0,Math.min(128-width,x-(width>>1)))+
                256*(16+(Math.max(0,y-height)+scroll)%112);
            placements++;
        }
        if(auditRuns&&cpu.pc===0xfa00)predictRuns();
        if(cpu.pc!==0x307)continue;
        if(transitions&&starts===1&&w(22)===first.next_bank)handoffAt=f;
        if(plus&&detail&&starts===1&&w(22)===first.play_tick&&r[first.fxReq]===11)
            metalPending=r[first.room]===12?'fortress':r[first.enemyKind];
        if(detail&&starts===1&&w(22)===firstMixed){
            checkAudioOutput(f,first,1);
            checkMetalAttack();
        }
        if(detail&&starts===2){
            if(plus&&w(22)===late.fall_target)predictTarget();
            if(plus&&w(22)===hitEntry){
                assert.equal(w(162),expectedTarget,'Waterfall target in R9');
                if(expectedTarget)targetHits++;
                expectedTarget=null;
            }
            if(w(22)===late.play_tick&&r[late.fxReq])impacts.add(r[late.fxReq]);
            if(w(22)===late.play_tick)trackMusic(f);
            if(w(22)===mixer)trackRow(f);
            if(w(22)===mixed)checkAudioOutput(f,late,r[late.stage]);
            if(w(22)===late.publish&&r[late.ready])logPlay(f);
        }
        if((timeline||rewards)&&starts===1&&r[first.ticks]!==previousDraw&&
           r[first.state]===4&&!r[first.busy]&&!w(first.finish))recordDraw(f);
        if(placed!==null){
            assert.equal(w(24),placed,'Native sprite position');
            placed=null;
        }
        // An IRQ can fetch vCPU instructions while SYS_Runs is suspended.
        // Compare only on the return to the instruction after the SYS.
        if(painting&&w(22)===((painting.code&0xff00)|((painting.code+2)&255))){
            const {before,base,ptr,bank,code}=painting;
            if(Buffer.compare(r.subarray(0x800,0x8000),before)){
                const diff=[];
                before.forEach((v,i)=>{if(v!==r[0x800+i])diff.push([i+2048,v,r[i+2048]]);});
                assert.fail(JSON.stringify({f,runChecks,base,ptr,bank,code,pc:w(22),diff:diff.slice(0,6),n:diff.length}));
            }
            painting=null;
            runChecks++;
        }
        if(active)active[w(22)]++;
        if(audit&&starts===2&&r[late.ready]){
            if(w(22)===late.publish)pending=true;
            if(pending&&w(22)===(late.audio??late.music)){
                pending=false;
                if(plus&&transitions)checkActors();
                if(r[late.done])continue;
                if(r[late.stage]===3)checkPlayfield();
                if(r[late.stage]===5)checkPlayfield(true);
                sample(label(r[late.stage]),name==='stock'?16:0);
            }
        }
        if(w(22)!==0x200)continue;
        if(starts===0){
            assert.notDeepEqual([...r.slice(layout.overlayMatch.address,layout.overlayMatch.address+16)],layout.overlayMatch.data);
            match(512,expected.slice(512,1792));
            match(32768,expected.slice(32768));
            match(65536,expected.slice(2048,32768));
            console.log(name,'Jungle unpacked at scan',f);
            if(quick)process.exit(0);
        }else{
            assert.equal(starts,1);
            assert.deepEqual([...r.slice(layout.overlayMatch.address,layout.overlayMatch.address+16)],layout.overlayMatch.data);
            match(512,program.slice(0,1280));match(32768,program.slice(1280));
            console.log(name,'continuation unpacked at scan',f);
            if(plus&&detail){
                console.log('Jungle metal',...metalTargets);
                for(const target of [4,7,'fortress'])assert(metalTargets.has(target));
            }
            if(transitions){
                assert(handoffAt>=0&&quietScans>0&&steadyDAC>0);
                console.log('Silent handoff',quietScans,'scans, DAC',steadyDAC,'timer',r[44]);
            }
            if(rewards)reportRewards();
            if(timeline||rewards){
                assert(!captureLogic,'Requested logic tick had no completed draw');
                assert(draws.length>1000&&stops>0);
                const filename='build/'+folder+'jungle-'+name+(mate?'-mate':'-solo')+'.json';
                writeFileSync(filename,JSON.stringify({rom:name,gt:sha(gt),mate,draws}));
                console.log(name,'Jungle completed draws',draws.length,'logic',logic);
                if(timeline)process.exit(0);
            }
        }
        starts++;
    }
    active=null;
    if(!starts)continue;
    if(starts===1){
        if(handoffAt>=0&&f>=handoffAt+2){
            assert(r[44]>0,'soundTimer expired during unpack');
            for(const p of [0x1fa,0x2fa,0x3fa,0x4fa])assert.equal(r[p],127,'unpack attenuation '+p);
            quietScans++;
        }
        if(!stages.size&&r[257]){
            if(r[257]===112&&!slide)slide=f;
            if(slide)count('Title slide',r[257]);
        }
        if(r[first.state]===1&&!r[first.busy]&&!captures.has('title')){
            const dot=(x,y)=>r[256*r[256+y*2]+16+x];
            // The scroll can expose the entire 256-byte row. Detect spill
            // into its hidden columns as well as the two visible margins.
            if(plus)for(let y=0;y<120;y++){
                const row=256*r[256+y*2];
                assert.equal(r.subarray(row,row+16).some(Boolean),false,'title left margin row '+y);
                assert.equal(r.subarray(row+144,row+256).some(Boolean),false,'title right margin row '+y);
            }
            assert.deepEqual([dot(51,66),dot(52,65),dot(53,66),dot(54,67),dot(55,66)],[63,63,63,63,63]);
            assert.deepEqual([dot(81,69),dot(82,69),dot(93,68),dot(96,68),dot(90,76)],[0,63,0,0,7]);
            if(transitions)for(let y=0;y<5;y++)for(let x=0;x<3;x++)
                assert.equal(dot(57+x,64+y),['101','101','111','001','001'][y][x]==='1'?63:0,'title 4');
            capture('title');captures.add('title');
        }
        if(r[first.state]===4&&!r[first.busy]&&!w(first.finish)){
            if(process.argv.includes('--pickup-check')&&r[first.ticks]===40)checkPickup();
            if(transitions){
                const loadout=r[first.weapon]+16*r[first.rapid];
                if(loadout!==inventory){inventory=loadout;loot.push(loadout);}
                if(!headers.has(1))checkHeader(1);
                if(w(first.camera)===728)capture('reward');
                if(r[first.drop+14]===1&&r[first.drop+10]===2&&r[first.drop+8])
                    assert.equal(r[first.drop+9],36,'F must rest on the 40px ledge');
            }
            if(audit&&rates.get('Jungle')?.tick!==r[first.ticks])sample('Jungle',16+w(first.camera));
            count('Jungle',r[first.ticks]);
            if(hot){
                if(!costs.has(1))costs.set(1,new Uint32Array(65536));
                active=costs.get(1);
            }
        }
        if(r[first.state]===4&&r[first.demo])stages.add(1);
        if(transitions&&r[first.state]===4&&w(first.finish)>250&&!r[first.busy]){
            for(let i=0;i<=(mate?1:0);i++){
                const slot=5-i,width=r[first.oldW+slot];
                const visible=w(first.camera)+128-w(first.oldX+2*slot);
                if(visible>0&&visible<width)edgeColumns[i].add(visible);
            }
        }
        if(transitions&&r[first.state]===4&&w(first.finish)>350&&!r[first.busy]){
            assert.equal(r[first.oldW+5],0);
            if(mate)assert.equal(r[first.oldW+4],0);
            exits.add(1);capture('exit1');
        }
        if(r[first.state]===7){assert.equal(r[first.kills],20);stops++;}
        if(f%1800===0)console.log(f,'state',r[first.state],'camera',w(first.camera));
        continue;
    }
    if(!r[late.ready]||!label(r[late.stage])){
        if(r[356]===96&&r[396]===116&&r[256]===125){
            const id=r[late.stage];cards.add(id);capture('card'+id);
            if(transitions){
                for(const p of [0x1fa,0x2fa,0x3fa,0x4fa])assert.equal(r[p],127,'stage card sound '+id);
                assert(r[44]>0,'soundTimer expired on card '+id);
                if(id===4)for(let y=0;y<5;y++)for(let x=0;x<3;x++)
                    assert.equal(r[(96+y)*256+92+x],['101','101','111','001','001'][y][x]==='1'?63:0,'stage 4');
                quiet.set(id,(quiet.get(id)||0)+1);
            }
        }
        continue;
    }
    if(stage!==r[late.stage]){
        stage=r[late.stage];
        const art=file(folder+'campaign-art'+(stage-2)+'.bin');
        match(65536,art);
        if(plus&&late.measure_poses){
            for(let id=0;id<160;id++){
                const ptr=w(w(late.pics)+2*id);
                if(ptr)assert.equal(w(0xfd00+2*id),art.readUInt16LE(ptr-0x8000),'size '+[stage,id]);
            }
        }
        if(plus&&late.prepare_runs&&!(r[late.romPath]&64))checkPreparedRuns(art);
        assert.equal(r[late.rowsPath],name==='stock'?0:2);
        assert.equal(r[late.demo],1);
        assert.equal(r[late.partner],Number(mate));
        assert(cards.has(stage));
        stages.add(stage);
        if(transitions){
            assert.equal(r[late.weapon]+16*r[late.rapid],inventory,'lost weapon entering '+stage);
            assert(quiet.get(stage)>10);
        }
        if(leave&&stage===2){
            if(auditRuns){
                assert(runChecks>0);
                console.log(name,'Jungle spans checked',runChecks,'pixels',runPixels);
            }
            advance(16);advance(4,128);
            verifyReturn('A');
            process.exit(0);
        }
        if(gameOver&&stage===2){
            r[late.demo]=0;
            const lives=r[late.lives];
            let fallen=false;
            for(let i=0;i<4500&&r[late.lives];i++){
                advance(1);
                if(r[late.dying]){
                    for(let slot=0;slot<r[late.sprite_state];slot+=2)
                        if(w(late.priorID+slot)===86)fallen=true;
                }
            }
            assert(fallen,'indoor death pose was never drawn');
            assert.equal(r[late.lives],0,'Enemy fire did not exhaust lives');
            advance(300);
            assert.equal(r[late.lives],0,'Manual Game Over must wait for Start');
            assert(!replayRequested());
            console.log(name,'Game Over after',lives,'lives');
            advance(4,16);
            verifyReturn('Game Over');
            process.exit(0);
        }
    }
    const room=r[late.room],cam=w(late.cam);
    if(!r[late.done]){
        count(label(stage),r[late.ticks]);
        if(stage===3)count(cam?'Climb':'Summit',r[late.ticks]);
        if(hot){
            if(!costs.has(stage))costs.set(stage,new Uint32Array(65536));
            active=costs.get(stage);
        }
    }
    if(r[late.companion])escort=true;
    if(r[late.ticks]>15&&!r[late.panning]){
        if(stage===5){
            if(r[late.armor]&&r[late.wait]<9&&r[late.sprite_state])capture('snow'+room);
            if(r[late.retreat]===13)capture('blast'+room);
        }else capture(stage===2?'base'+room:stage===4?'second'+room:'falls'+(cam>>7));
        if(stage===3&&!cam&&r[late.dragon]<26)capture('boss');
        if(stage===2&&room===5&&r[late.eye])capture('eye');
    }
    const key=[stage,room,r[late.lives],r[late.done]].join('/');
    if(transitions){
        inventory=r[late.weapon]+16*r[late.rapid];
        if(!headers.has(stage)&&r[late.ticks]>4)checkHeader(stage);
        if(r[late.done]&&r[late.exitTime]===45){checkHeader(stage);capture('exit'+stage);}
        if(stage===3&&r[late.done]&&r[late.walk]&&w(late.py)<70)capture('jump3');
        if(stage===5&&r[late.retreat]===1){
            if(w(late.px)>118)exits.add('snow'+room);
            if(w(late.px)>90)capture('walk'+room);
        }
        if(r[late.done]&&r[late.exitTime]>5&&r[late.exitTime]<74){
            if(stage===3&&r[late.walk]&&w(late.py)<70)exits.add(stage);
            if((stage===2||stage===4)&&w(late.px)<=6&&w(late.py)<82)exits.add(stage);
        }
    }
    if(key!==prev||f%1200===0){
        console.log(f,key,'cam',cam,'dragon',r[late.dragon],'player',w(late.px),w(late.py),'points',w(late.points));
        prev=key;
    }
    if(stage===2)rooms.add(room);
    if(stage===4){
        moreRooms.add(room);
        if(room===8&&r[late.eye]){
            gemini=true;
            let twins=0;
            for(let k=0;k<r[late.sprite_state];k+=2){
                const id=w(late.priorID+k);
                if(id>=0x68&&id<=0x6c)twins++;
            }
            if(twins===2&&r[late.hps]<10){duo=true;capture('gemini');}
        }
        if(plus&&r[late.done])assert.equal(w(late.hps),0);
        if(!plus&&r[late.done]&&r[late.exitTime]===75&&++clearScans===30){
            assert.equal(w(late.hps),0);
            capture('clear4');
            break;
        }
    }
    if(stage===5){
        if(!r[late.done]){
            const n=layout.overlay.find(f=>f.name==='snowEnv').end-late.snowEnv;
            assert.deepEqual(r.subarray(late.envdata+1,late.envdata+1+n),r.subarray(late.snowEnv,late.snowEnv+n));
        }
        if(r[late.armor])snowRooms.add(room);
        if(r[late.done]&&r[late.exitTime]===75&&++clearScans===30){
            assert.equal(r[late.armor],0);
            capture('clear5');
            break;
        }
    }
    if(stage===3){
        if(cam<camera){air++;min=Math.min(min,cam);}
        camera=cam;
        if(!r[late.panning]&&!r[late.done]){
            const phase=(cam-1040+1120)%112;
            assert.equal(r[late.phase],phase);
            for(let y=0;y<8;y++)assert.equal(r[256+2*y],8+y);
            for(let y=0;y<112;y++)assert.equal(r[272+2*y],16+(y+phase)%112);
            frames++;
        }
        if(r[late.done]&&r[late.exitTime]>10){
            assert.equal(r[late.dragon],0);
            assert.equal(r[late.wave],48);
            assert.equal(cam,0);
            if(!extended)break;
        }
    }
}
assert.deepEqual([...stages],plus?[1,2,3,4,5]:extended?[1,2,3,4]:[1,2,3]);
if(detail){
    assert(pulseChecks.every(n=>n>0)&&restores>0);
    console.log('Pulse output checks',pulseChecks,bassChecks,'FX releases',restores);
}
if(transitions){
    if(plus&&audit){
        console.log('Indoor jump samples',...[...jumpSamples].map(([k,v])=>k+'='+v.length));
        console.log('Destroyed wall poses',...damagePoses,'effect requests',...impacts);
        if(detail){
            assert.equal(expectedTarget,null);
            assert(targetChecks>targetHits&&targetHits>=36);
            console.log('Waterfall shot checks',targetChecks,'ordinary hits',targetHits);
        }
        assert(damagePoses.has(2)&&damagePoses.has(4));
        if(detail)assert(impacts.has(11)&&impacts.has(12)&&impacts.has(2));
        assert.equal(jumpSamples.size,15);
        assert.equal(manualHolds.size,2);
        assert.equal(clearHolds.size,15);
        for(const [key,n] of clearHolds)assert(n>=17,'short clear '+key);
        console.log('Visible through clear',Object.fromEntries(clearHolds));
        console.log('Motion',...rollerPictures,'rocks',...rockPictures,'fire',...firePictures,'small ring',...smallRings);
        for(const pictures of [rollerPictures,rockPictures,firePictures])assert.equal(pictures.size,4);
        assert(smallRings.size>0);
        console.log('Base approaches',...approach,'jump entries',...jumps,'spread',...fans,
            'lift rows',...[...clipped.values()].map(s=>s.size),'Waterfall poses',...waterArt);
        assert(testedLaser);
        for(const id of [39,40,65,67,75,76,96,98,101,107,110,113])
            assert(waterArt.has(id),'missing Waterfall pose '+id);
        for(const level of [2,4]){
            assert(approach.has(level)&&fans.has(level));
            for(let n=0;n<(level===2?6:9);n++)assert(jumps.has(level+'/'+n),'missing entry '+[level,n]);
            assert.equal(clipped.get(level)?.size,17,'elevator steps in '+level);
        }
    }
    console.log('Jungle exit columns',edgeColumns.map(s=>[...s]));
    assert(edgeColumns[0].size>=3&&(!mate||edgeColumns[1].size>=3));
    console.log('HUD',...headers,'exits',...exits,'muted scans',Object.fromEntries(quiet),'Jungle guns',loot);
    assert.deepEqual([...headers],[1,2,3,4,5]);
    assert.deepEqual([...exits],[1,2,3,4,'snow0','snow1','snow2']);
    assert.deepEqual(loot,[0,1,17,3,2,3,19]);
}
if(audit&&plus&&['place','compact'].includes(name)){
    assert(placements>1000&&placed===null);
    console.log('Native sprite placements',placements);
}
if(auditRuns){
    assert(runChecks>0);
    console.log(name,'campaign spans checked',runChecks,'pixels',runPixels);
}
if(plus){
    assert.deepEqual([...snowRooms],[0,1,2]);
    if(audit){console.log('Snow pixel checks',snowChecks);assert(snowChecks>150);}
    const n=layout.overlay.find(f=>f.name==='normalEnv').end-late.normalEnv;
    assert.deepEqual(r.subarray(late.envdata+1,late.envdata+1+n),r.subarray(late.normalEnv,late.normalEnv+n));
}
if(extended){
    assert.deepEqual([...moreRooms],[0,1,2,3,4,5,6,7,8]);
    assert(gemini&&duo&&clearScans===30);
}
assert.deepEqual([...rooms],[0,1,2,3,4,5]);
assert(stops>0&&air>100&&frames>100&&min===0);
assert.equal(r[late.done],1);
assert.equal(r[late.dragon],0);
assert.equal(r[late.exitTime]>10,true);
assert.equal(escort,mate);
assert(captures.has('title'));
if(audit){console.log('Waterfall pixel checks',checked,edgeCount);assert(checked>500&&edgeCount>10);}
const [lo,hi]=layout.recycled??[0,0];
const header=Uint8Array.from(gt.subarray(-32768,-32768+lo));
if(reload)header[44]=1;
match(0x18000,header);
match(0x18000+hi,gt.subarray(-32768+hi));
for(const [key,{scans,draws}] of rates)console.log('rate',key,scans,draws,(draws*cpu.hz/104200/scans).toFixed(2));
for(const [key,{frames,distinct}] of changes)console.log('changed',key,distinct,'/',frames,(distinct*cpu.hz/104200/rates.get(key).scans).toFixed(2));
for(const [key,meter] of changes)console.log('playfield',key,meter.hash.digest('hex'));
for(const [level,counters] of costs){
    const buckets=new Map();
    let total=0;
    counters.forEach((n,p)=>{
        const key=labels[level===1?1:2][p];total+=n;
        buckets.set(key,(buckets.get(key)||0)+n);
    });
    console.log('hot',level,total,[...buckets].sort((a,b)=>b[1]-a[1]).slice(0,23).map(([k,n])=>k+' '+(100*n/total).toFixed(1)).join(', '));
}
console.log(name,'campaign clear, lives',r[late.lives],'scroll samples',air,'stable row checks',frames);
if(reload){
    if(mate)advance(5,16);
    verifyReturn(mate?'Start':'idle');
}
if(fallback){
    advance(360);advance(5,128);advance(5);
    assert.equal(r[late.done],1);
    advance(5,16);
    // Wait through decompression and the full backdrop on a portable ROM.
    for(let scan=0;scan<600&&!(r[late.stage]===2&&r[late.ready]&&r[late.ticks]);scan++)advance(1);
    assert(r[late.ready]&&r[late.ticks],'Base 1 restart did not finish loading');
    assert.deepEqual([r[late.stage],r[late.room],r[late.partner],r[late.demo],r[late.lives],
        r[late.weapon],r[late.rapid],w(late.points)],[2,0,Number(mate),0,3,0,0,0]);
    const x=w(late.px);
    advance(20,2);advance(5);
    assert(w(late.px)<x);
    console.log(name,'unassisted Base 1 replay OK');
}
