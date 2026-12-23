import {sound} from './pair-audio.mjs';
import {machine} from './machine.mjs';
import {Spi} from './pair/spi.js';
import {Gigatron} from './pair/gigatron.js';
import {loadGt1,findSysExec} from './pair/gt1.js';
const $=id=>document.getElementById(id), ctx=$('left').getContext('2d');
const bytes=async url=>{const a=await fetch(url,{cache:'no-store'});if(!a.ok)throw Error(url);return new Uint8Array(await a.arrayBuffer());};
const rom=await bytes('pair/gigatron.rom');
let a,g,r,map,ap,af,canPlay,old,row,x,pix,scans,flips,prev,t,live=false,held=0,key=0,lastKey=0,lit,ready=false;
let spi,firstGT,firstA,preview=false;
let checkpoint,scanningCopy=false,generation=0;
$('audio').onclick=()=>{
    sound.enabled=!(sound.enabled&&(sound.desktop.active||sound.ctx?.state==='running'));
    if(sound.enabled)sound.resume();else sound.reset();
    sound.status();
};
// GT inputs always go through the serial pad, including chapter changes.
const [openingHgr,towerRam,cliffRam]=await Promise.all([
    bytes('pair/opening.hgr'),bytes('1.ram'),bytes('2.ram')]);
const still=machine({context:ctx});
const pageNo=()=>r[map.opening]+256*r[map.opening+1];
const scrollPos=()=>r[map.scrollY]+256*r[map.scrollY+1];
const inIntro=()=>spi&&map.scrollY&&r[map.screen]===15;
const reading=()=>inIntro()&&pageNo()>=9&&pageNo()<=228;
let atEntrance=false, pauseAtFight=false, scrolling=0, repeatAt=0;
function chapter(){
    const from=pageNo(), target=from<9?73:0, end=t+6250000*9;
    checkpoint=null;
    setGT(128);
    for(let i=0;i<3;i++)nextGT(true);
    setGT(0);
    while(t<end&&(!r[map.ready]||(target?(!inIntro()||pageNo()!==target):r[map.screen]!==14)))nextGT(true);
    if(t>=end)throw Error('片头切换超时 · 起始页 '+from+' · 当前 '+r[map.screen]+'/'+pageNo());
    nextGT(true);
}
function nextChapter(){
    if(!ready||!inIntro()||!r[map.ready]||pageNo()>228)return;
    sound.resume();release();chapter();show();last=performance.now();
}
function moveStory(mask){
    if(!reading())return;
    const before=scrollPos(),end=t+6250000*2;
    const sign=mask===8?-1:1;
    setGT(mask);
    do{nextGT(true);}while(reading()&&(scrollPos()-before)*sign<=0&&t<end&&!(mask===8&&!before));
    if(!live)setGT(0);
}
function arrow(mask){
    if(!ready||!reading())return;
    scrolling=mask;
    if(live)setGT(mask);
    else{moveStory(mask);repeatAt=performance.now()+140;}
    show();
}
function alignIntro(){
    if(!spi||!map.scrollY)return null;
    const k=r[map.screen];
    if(k===15&&r[map.ready]&&pageNo()>=6){
        const n=pageNo();
        still.bytes.set(openingHgr.subarray((n-1)*8192,n*8192),8192);
        return ['片头原盘翻页 '+n,still.render(1)];
    }
    if(k===14){
        still.bytes.set(towerRam.subarray(16384,24576),8192);
        return ['原盘 · 月下塔楼',still.render(1)];
    }
    if(k===11&&!flips&&r[map.ready]){
        if(!atEntrance){
            a.bytes.set(cliffRam.subarray(0,49152));a.bytes[196]=1;
            a.cpu.setState({pc:0x2b4,s:32,a:0,x:0,y:0,sp:255,cycles:0});
            af=0;ap=1;atEntrance=true;
        }
        while(af<pageNo())nextApple();
    }
    if(atEntrance&&flips&&af<9)while(af<9)nextApple();
    return null;
}
function saveEntry(){
    const copy=Object.assign(Object.create(Object.getPrototypeOf(g)),g,{ram:r.slice()});
    const card=spi&&Object.assign(Object.create(Object.getPrototypeOf(spi)),spi,{cpu:copy,buffer:spi.buffer.slice()});
    checkpoint={g:copy,spi:card,r:copy.ram,old,row,x,scans,flips,prev,t};
}
function stepInput(mask){
    // Serial sampling precedes the vCPU's next call. Re-run the current
    // input-latched tick with the next pad value on the wire.
    if(checkpoint&&checkpoint.flips+1===flips){
        ({g,spi,r,old,row,x,scans,flips,prev,t}=checkpoint);
        checkpoint=null;
        setGT(mask);
        nextGT();
    }
    nextGT();previewScan();
}
function previewScan(){
    // Scan a copy of the just-committed CPU. Advancing the live CPU here
    // would consume the controller input for the following tick.
    scanningCopy=true;
    const hold={g,spi,r,old,row,x,scans,flips,prev,t};
    g=Object.assign(Object.create(Object.getPrototypeOf(g)),g,{ram:r.slice()});r=g.ram;
    if(spi)spi=Object.assign(Object.create(Object.getPrototypeOf(spi)),spi,{cpu:g,buffer:spi.buffer.slice()});
    try{
        nextGT(true);
        if(hold.row>=35&&hold.row<515)nextGT(true);
    }finally{
        ({g,spi,r,old,row,x,scans,flips,prev,t}=hold);
    }
    preview=true;scanningCopy=false;
}
function stop(){sound.flush();sound.desktop.flush();live=false;$('run').textContent='连续运行';}
function setGT(mask){g.inReg=(~mask)&255;}
// Keep the last fully scanned raster while the SD decoder owns screen RAM.
// The 480-row view preserves the physical scanline pattern.
const displayed=new Uint8Array(160*480);
let complete=false;
function tickGT(){
    preview=false;g.tick();if(spi&&g.prevctrl>=0)spi.tick();t++;
    if((!live||pauseAtFight)&&!scanningCopy&&checkpoint?.flips!==flips&&r[23]*256+r[22]===map.tick&&r[map.ready]===1)saveEntry();
    const fall=old&~g.out;
    if((g.out&~old&64)&&ready&&!scanningCopy&&sound.enabled&&sound.ctx)
        sound.sample(t,g.outx,r[map.playing]?r[map.tune]:-1);
    old=g.out;
    if(fall&128)row=-1;
    if(fall&64){
        x=0;row++;
        if(row===35){
            lit=0;
            complete=r[map.ready]===1&&!(inIntro()&&pageNo()>=229&&pageNo()<=232);
        }
        if(row===515){
            scans++;
            if(complete&&r[map.ready]===1)displayed.set(pix);
        }
    }
    if(row>=35&&row<515&&x>=36&&x<196){
        const c=g.out&63;
        pix[160*(row-35)+x-36]=c;
        if(c)lit|=1<<((row-35)&3);
    }
    x++;
    if(r[map.ready]===1&&prev!==r[map.shown]){
        if(prev!==-1)flips++;
        prev=r[map.shown];
    }
}
function nextGT(vga=false){
    const page=()=>map.opening&&r[map.screen]>=5&&r[map.ready]===1?r[map.screen]*65536+r[map.opening]+256*r[map.opening+1]:0;
    const op=page(),n=vga?scans:flips,end=t+(vga?208400:6250000*16);
    while((vga?scans:flips)===n&&t<end&&(vga||page()===op))tickGT();
}
function nextApple(){
    const n=af,end=a.cpu.getCycles()+12000000;
    while(n===af&&a.cpu.getCycles()<end)a.cpu.step();
    a.io.tick();
}
function show(){
    if(!live)sound.flush();
    sound.status();
    const aligned=alignIntro();
    ctx.putImageData(aligned?aligned[1]:a.render(ap),0,0);
    $('chapter').disabled=!inIntro()||!r[map.ready]||pageNo()>228;
    $('chapter').textContent=!inIntro()?'片头跳转':pageNo()>228?'剧情播放中':pageNo()<9?'进入故事概要':'进入月下塔楼';
    $('up').disabled=$('down').disabled=!reading();
    if(!reading()&&scrolling)release();
    const real=$('raw').checked, h=real?480:120;
    if($('right').height!==h)$('right').height=h;
    const gc=$('right').getContext('2d'),out=gc.createImageData(160,h);
    for(let i=0;i<160*h;i++){
        const c=displayed[real?i:640*Math.floor(i/160)+i%160];
        out.data.set([(c&3)*85,((c>>2)&3)*85,(c>>4)*85,255],4*i);
    }
    gc.putImageData(out,0,0);
    function state(z,p){return '主角 '+z[p+96]+'/'+z[p+97]+' @'+z[p+98]+'　对手 '+z[p+112]+'/'+z[p+113]+' @'+z[p+114]+'　HP '+z[p+182]+' / '+z[p+183];}
    const gateState=(m,j)=>m[j+208]===2?'\n鹰 '+(m[j+144]?'等待 '+m[j+144]:'@'+m[j+145])+'　闸门高度 '+m[j+167]:'';
    $('as').innerText=aligned?aligned[0]+' · HGR 快照':'翻页 '+af+'　'+(a.cpu.getCycles()/1023000).toFixed(3)+' s\n'+state(a.bytes,0)+gateState(a.bytes,0);
    $('gs').innerText=(inIntro()?'片头 '+pageNo()+(reading()?' · 卷轴 '+scrollPos():'')+'　':spi&&r[map.screen]===14?'月下塔楼　':'')+'提交 '+flips+'　刷新 '+scans+'　'+(t/6250000).toFixed(3)+' s　亮行 '+lit.toString(2).padStart(4,'0')+'\n'+state(r,map.zp)+gateState(r,map.zp);
    $('log').textContent=live?(r[map.demo]&&flips?'DEMO PLAY':'运行中'):preview?'暂停 · 预览下一次完整扫描':'暂停';
}
async function digest(data){
    return Array.from(new Uint8Array(await crypto.subtle.digest('SHA-256',data)),x=>x.toString(16).padStart(2,'0')).join('');
}
async function boot(combat=false,gate=0){
    const token=++generation;
    stop();sound.reset();atEntrance=pauseAtFight=false;scrolling=0;checkpoint=null;ready=false;$('log').textContent='启动两台机器…';
    const dir='pair/'+$('version').value;
    const [mem,gt,meta]=await Promise.all([bytes(combat?'2.ram':'0.ram'),bytes(dir+'.gt1'),bytes(dir+'.gt1.map.json')]);
    const sd=$('version').value==='sd'?await bytes('gt/sd.vhd'):null;
    if(token!==generation)return;
    map=Object.fromEntries(JSON.parse(new TextDecoder().decode(meta)).fragments.reverse().map(f=>[f.name,f.start]));
    af=0;ap=combat?1:2;
    a=machine({context:ctx,onPage:p=>{ap=p;af++;}});
    a.bytes.set(mem.subarray(0,49152));a.bytes[196]=1;
    a.cpu.setState({pc:combat?0x2b4:0xb77c,s:32,a:0,x:0,y:0,sp:255,cycles:0});
    g=new Gigatron({ramAddressWidth:17});r=g.ram;r.fill(0);
    for(let i=0;i<65536;i++)g.rom[i]=rom[2*i]<<8|rom[2*i+1];
    spi=null;
    if(sd){
        spi=new Spi(g,0);spi.vhd=sd;spi.vhdlen=spi.vhd.length;
    }
    const exec=findSysExec(g);
    let boots=0;for(let i=0;boots<2&&i<6250000;i++){g.tick();if(g.pc===175||g.nextpc===exec)boots++;}
    if(boots!==2)throw Error("ROM boot timeout");
    loadGt1(g,new DataView(gt.buffer));
    displayed.fill(0);complete=false;pix=new Uint8Array(160*480);t=scans=flips=old=lit=x=held=key=0;prev=row=-1;setGT(0);
    if(gate){
        const path='pair/gate-'+gate;
        const [info,data]=await Promise.all([bytes(path+'.json'),bytes(path+'.bin')]);
        const m=JSON.parse(new TextDecoder().decode(info));
        const ids=await Promise.all([gt,sd,rom,data].map(digest));
        if(token!==generation)return;
        if(m.page!==gate||ids.join()!==[m.hash,m.sd,m.rom,m.digest].join())
            throw Error('双机存档与当前 ROM、GT1 或 SD 版本不一致');
        a.bytes.set(data.subarray(0,49152));a.cpu.setState(m.apple);
        ap=m.ap;af=gate;
        Object.assign(g,m.gt);Object.assign(spi,m.spi);
        r.set(data.subarray(49152,49152+r.length));
        spi.buffer.set(data.subarray(49152+r.length));
        ({old,row,x,scans,flips,prev,t}=m);
        if(r[map.demo])throw Error('手柄回放存档错误');
        setGT(0);saveEntry();nextGT();previewScan();
        if(flips!==m.flips+1||r[map.stage]!==2)throw Error('GT 未恢复闸门现场');
    }else if(combat&&spi&&map.scrollY){
        // Use the same two released presses as the manual serial test.
        while(scans<100)nextGT(true);
        chapter();
        while(scans<240)nextGT(true);
        chapter();
        pauseAtFight=true;
    }else if(combat){
        for(let i=0;i<9;i++)nextApple();
        while(!r[map.ready]&&t<6250000)tickGT();
        setGT(128);for(let j=0;j<5;j++)nextGT(true);setGT(0);
        while(!flips&&t<6250000*24)tickGT();previewScan();
    }else{
        nextApple();
        while(!r[map.ready]&&t<6250000*4)tickGT();
        nextGT(true);nextGT(true);
    }
    if(combat&&!flips&&!pauseAtFight){$('log').textContent='开局超时，请检查 SD 镜像和 GT1 是否配套';return;}
    firstA=af;firstGT=flips;ready=true;show();
    if(pauseAtFight)$('run').click();
}
const moves={ArrowLeft:['后退',8,2],ArrowRight:['前进',21,1],Space:['切架势',32,192],
    KeyQ:['上拳',81,72],KeyA:['中拳',65,64],KeyZ:['下拳',90,68],KeyW:['上腿',87,136],KeyS:['中腿',83,128],KeyX:['下腿',88,132]};
function input(code){
    if(!ready||!moves[code])return;
    sound.resume();
    if(inIntro()&&pageNo()<=228){nextChapter();return;}
    if(spi&&!flips&&r[map.screen]>=11){if(!live)$('run').click();return;}
    const [_,k,m]=moves[code];
    a.io.keyDown(k);setGT(m);held=m;key=k;lastKey=performance.now();
    if(!live){
        nextApple();stepInput(m);release();
        show();
    }
}
function release(){scrolling=0;if(a){a.io.keyUp();setGT(0);}held=key=0;}
for(const [k,[label]] of Object.entries(moves)){
    const b=document.createElement('button');b.textContent=label;
    b.onpointerdown=e=>{b.setPointerCapture(e.pointerId);input(k);};
    b.onpointerup=b.onpointercancel=release;$('pad').append(b);
}
$('chapter').onclick=nextChapter;
for(const [name,mask] of [['up',8],['down',4]]){
    const b=$(name);
    b.onpointerdown=e=>{b.setPointerCapture(e.pointerId);arrow(mask);};
    b.onpointerup=b.onpointercancel=release;
}
addEventListener('keydown',e=>{
    if(ready&&reading()&&['ArrowUp','ArrowDown'].includes(e.code)){
        e.preventDefault();if(!e.repeat)arrow(e.code==='ArrowUp'?8:4);return;
    }
    if(ready&&inIntro()&&['Enter','Delete','Insert'].includes(e.code)){
        e.preventDefault();if(!e.repeat)nextChapter();return;
    }
    if(moves[e.code]){e.preventDefault();if(!e.repeat)input(e.code);}});
addEventListener('keyup',e=>{if(moves[e.code]||e.code==='ArrowUp'||e.code==='ArrowDown')release();});
addEventListener('blur',release);
function stepGT(){stepInput(0);}
const appleStep=()=>{if(!inIntro()&&(!spi||flips))nextApple();};
for(const [id,fn] of Object.entries({both(){appleStep();stepGT();},astep:nextApple,gstep:stepGT,vga:()=>{checkpoint=null;nextGT(true);}}))
    $(id).onclick=()=>{if(!ready)return;if(id!=='astep')sound.resume();stop();fn();show();};
$('raw').onchange=show;$('boot').onclick=$('version').onchange=()=>boot();$('fight').onclick=()=>{sound.resume();boot(true).catch(e=>$('log').textContent=e.message);};
$('resume').onclick=()=>{
    $('version').value='sd';
    boot(false,+$('gate').value).catch(e=>$('log').textContent='无法恢复双机存档 · '+e.message);
};
let last;
$('run').onclick=()=>{if(!ready)return;if(live){stop();return;}sound.resume();checkpoint=null;live=true;last=performance.now();$('run').textContent='暂停';};
function loop(now){
    if(live&&ready){
        const elapsed=Math.min(65,Math.max(0,now-last));last=now;
        if(sound.desktop.queued>4)return;
        if(key&&now-lastKey>135&&key!==32){a.io.keyDown(key);lastKey=now;}
        if(!spi||flips){a.cpu.stepCycles(Math.round(elapsed*1023));a.io.tick();}
        for(let i=Math.round(elapsed*6250);i>0;i--){
            tickGT();
            if(pauseAtFight&&flips){
                pauseAtFight=false;stop();previewScan();break;
            }
        }
        show();
    }else if(ready&&scrolling&&reading()&&now>=repeatAt){
        moveStory(scrolling);show();
    }
    requestAnimationFrame(loop);
}
await boot();
requestAnimationFrame(loop);
