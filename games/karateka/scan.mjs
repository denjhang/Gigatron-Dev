// Capture actual RGB pins on every visible line. A memory snapshot alone
// cannot tell whether the scanout mixed old and new character rows.
import {cpu,r,addr,frame,map} from './test_machine.mjs';
import {readFileSync as read,writeFileSync as write,openSync,writeSync,closeSync,mkdirSync} from 'node:fs';
import {createHash} from 'node:crypto';
const id=process.argv.includes('--card')?'sd':process.argv.includes('--candidate')?'m2':process.argv.includes('--baseline')?'baseline':'native';
const chordProbe=process.argv.includes('--chord-probe');
const fullCapture=process.argv.includes('--capture-pins');
const edges=fullCapture||process.argv.includes('--edges')||chordProbe;
const idleDemo=process.argv.includes('--idle-demo');
const scrollTest=process.argv.includes('--scroll');
const mixedKeys=process.argv.includes('--mixed');
function heldMode(){return mixedKeys||process.argv.includes('--serial')||process.argv.includes('--quick');}
const stopAt=Number(process.argv.find(s=>s.startsWith('--actions='))?.slice(10)||0);
const limit=Number(process.argv[2]||40000);
const folder=process.argv.includes('--trial')?'karateka/trial/':'karateka/web/pair/';
mkdirSync(folder,{recursive:true});
const stem=folder+(process.argv.includes('--lesson')?'lesson':idleDemo?'idle-demo':!fullCapture&&edges&&!mixedKeys?(heldMode()?'route-pins':'intro-pins'):chordProbe?'chord-test':edges&&!fullCapture?'edges':scrollTest?'scroll':mixedKeys?'mixed':process.argv.includes('--verify')?(heldMode()?'input':'verified'):process.argv.includes('--final')?(heldMode()?'pad':'final'):process.argv.includes('--serial')?'serial':process.argv.includes('--run')?'run':process.argv.includes('--quick')?'quick':process.argv.includes('--film')?'film':id),fd=openSync(stem+'.bin','w');
const [shown,screen,zp,stage,ready,playing,tune,demo,encounter,state]=
    ['shown','screen','zp','stage','ready','playing','tune','demo','encounter','state'].map(addr);
const sy=map.fragments.find(f=>f.name==='scrollY')?.start;
const op=id==='sd'?addr('opening'):0;
const held=mixedKeys?read('karateka/manual-pad.bin'):heldMode()?(await import('node:fs')).readFileSync(process.argv.includes('--lesson')?'karateka/lesson-pad.bin':'karateka/native-inputs.bin'):null;
const entry=addr('tick'),late=addr('late'),unknown=addr('unknown');let inputs=0;
const dac=JSON.parse(read('karateka/gt-audio.json')).tracks.map(track=>{
    const values=read('karateka/'+track.name+(id==='sd'?'/cartridge.pcm':'/gt.pcm')),lines=[];
    for(let i=0;i<values.length;i++){
        if(i%521===195)continue;
        const width=lines.length%521===256?5:4;
        for(let j=0;j<width;j++)lines.push(192+values[i]);
    }
    return Buffer.from(lines);
});
const audio=[];
const capture=process.argv.includes('--capture-voice');
let pins;
function saveVoice(){
    if(!pins)return;
    if(part.bad||part.lines!==pins.length)throw Error('voice output mismatch');
    const wav=Buffer.alloc(44+2*pins.length);
    wav.write('RIFF');wav.writeUInt32LE(wav.length-8,4);wav.write('WAVEfmt ',8);
    wav.writeUInt32LE(16,16);wav.writeUInt16LE(1,20);wav.writeUInt16LE(1,22);
    wav.writeUInt32LE(31250,24);wav.writeUInt32LE(62500,28);
    wav.writeUInt16LE(2,32);wav.writeUInt16LE(16,34);
    wav.write('data',36);wav.writeUInt32LE(wav.length-44,40);
    pins.forEach((v,i)=>wav.writeInt16LE((v-224)*1024,44+2*i));
    write(stem+'-voice-'+part.screen+'-'+part.n+'-'+part.id+'.wav',wav);
    pins=null;
}
const quick=map.fragments.find(f=>f.name==='quick')?.start;
let pcm=null,slot=-1,count=0,take=false,part=null;
function sound(rise){
    if(r[playing]&&r[0x1fd]===4){
        if(!pcm){
            part={n,t:ticks,v:scans.length,id:r[tune],screen:r[screen],short:r[playing]===2,lines:0,bad:0};
            if(quick!==undefined)part.beforeCommit=part.short&&r[quick]===part.id;
            pcm=dac[part.id];part.target=pcm.length;
            if(capture && (part.id===23||part.id===30) && (part.screen===15||part.n<=50))
                pins=Buffer.alloc(pcm.length);
            slot=-1;count=0;take=false;audio.push(part);
        }
        const k=r[0x1ff]>>2;
        if(k!==slot){count++;slot=k;}
        if(count===(r[playing]===2?2:65)&&(cpu.pc===0x2d8||cpu.pc===0x19b))take=true;
        if(take&&rise&&part.lines<pcm.length){
            if(edges&&!part.lines)part.firstPin=pinCount-1;
            if(pins)pins[part.lines]=cpu.outx;
            if(cpu.outx!==pcm[part.lines++])part.bad++;
        }
    }else if(pcm){part.end=ticks;saveVoice();pcm=null;}
}
const scans=[],images=new Map(),commits=[];
const sha=buf=>createHash('sha256').update(buf).digest('hex');
function index(buf){
    const hash=sha(buf);
    if(!images.has(hash)){
        images.set(hash,images.size);
        writeSync(fd,buf);
    }
    return images.get(hash);
}
const mode2=id==='sd'||id==='m2';
const pinsAll=edges?Buffer.alloc(limit*522):null;
let pinCount=0,lastRise=0,lineErrors=0;
let ticks=0,prev=-1,row=-1,x=0,old=0,n=0,ending=false,first=-1;
let snap=0,lit=0,different=0,display=0,scanning=false,scanned=0;
const pixels=Buffer.alloc(19200);
function pose(){
    return [96,97,98,111,112,113,114,127,182,183,62,68,77,144,145,167].map(k=>r[zp+k]);
}
function summary(){
    return {hash:map.sha256,sdHash:map.sd_sha256,audio,images:images.size,scans,commits,first,limit};
}
for(;ticks<limit*104200;ticks++){
    if(scrollTest&&ticks%104200===0){
        const v=ticks/104200;
        const pad=v>=120&&v<145?128:v>=260&&v<332?4:v>=350&&v<445?8:v>=500&&v<512?128:0;
        cpu.inReg=255-pad;
    }
    if((held||idleDemo)&&ticks<=104200*246&&ticks%104200===0){
        const v=(ticks)/104200;
        if(v===100||v===240)cpu.inReg=127;
        if(v===106||v===246)cpu.inReg=255;
    }
    // Hammer A, B, Start and both scroll directions throughout the
    // mandatory intro, including its PCM playback. Release before combat.
    if(chordProbe && !n && r[screen]>4 && ticks>260*104200 && ticks%104200===0)
        cpu.inReg=[127,191,239,247,251,63,255][ticks/104200%7];
    if(chordProbe&&n===23&&r[playing]===1&&r[tune]===23){
        const age=ticks-commits[22].t;
        cpu.inReg=(age>3*104200&&age<7*104200)?63:255;
    }
    cpu.tick();
    const out=cpu.out,fall=old&~out;
    if(edges && ((out&~old)&64)){
        if(lastRise && ticks-lastRise!==200)lineErrors++;
        lastRise=ticks;
        pinsAll[pinCount++]=cpu.outx;
    }
    if(pcm||r[playing]===1||r[playing]===2)sound((out&~old)&64);
    old=out;
    if(fall&128)row=-1;
    if(fall&64){
        row++;x=0;
        if(row===35){
            scanning=true;lit=0;different=0;
            snap=index(frame());display=n;
        }
        if(row===515&&scanning){
            const image=index(pixels),end=index(frame());
            const v=scans.length;
            scans.push({v,t:ticks,image,snap,end,lit,different,display,n,screen:r[screen],
                scroll:sy?r[sy]+256*r[sy+1]:0,opening:op?r[op]+256*r[op+1]:0,ready:r[ready],stage:r[stage],play:r[playing]?r[tune]:-1,demo:r[demo]});
            if(v%750===0)console.log(id,v,n,images.size,lit,r[screen],op?r[op]+256*r[op+1]:0,r[tune],r[playing]);
            if(stopAt&&display===stopAt&&!pcm&&!r[playing])break;
            if(mixedKeys&&display===held.length&&!pcm&&!r[playing])break;
            if(r[ready]===1&&r[screen]===6)ending=true;
            if(ending&&r[ready]===1&&(!r[screen]||r[screen]===15))break;
            scanning=false;
        }
    }
    if(scanning&&x>=36&&x<196){
        const l=row-35,k=(l>>2)*160+x-36,c=out&63;
        if(c)lit|=1<<(l&3);
        if(!(l&3))pixels[k]=c;
        else if((mode2&&(l&3)===2)?pixels[k]!==c:c!==0)different++;
    }
    x++;
    if(held&&r[screen]>=1&&r[screen]<=4&&inputs===n&&r[23]*256+r[22]===entry)cpu.inReg=255-(held[++inputs]||0);
    if(prev!==r[shown]&&r[ready]===1){
        if(prev===-1){prev=r[shown];first=scans.length;continue;}
        prev=r[shown];n++;
        commits.push({n,t:ticks,v:scans.length,image:index(frame()),screen:r[screen],stage:r[stage],
            late:r[late],unknown:r[unknown],encounter:r[encounter],action:r[state],state:pose(),keys:r[demo]?r[addr('padMove')]:255-cpu.inReg,
            hurt:r[zp+64],strike:r[zp+107],scroll:r[zp+82]*7+r[zp+80],style:r[addr('style')]});
    }
}
closeSync(fd);
if(edges){
    if(lineErrors)throw Error('HSync drift: '+lineErrors);
    write(stem+'.outx',pinsAll.subarray(0,pinCount));
    console.log('OUTX',pinCount,'horizontal sync errors',lineErrors);
}
const masks={},stable=new Set(commits.map(a=>a.image));
let mixed=0,incomplete=0,changes=0;
for(const s of scans){
    if(s.v<first||!s.ready)continue;
    masks[s.lit]=(masks[s.lit]||0)+1;
    if(s.image!==s.snap&&s.image!==s.end)mixed++;
    if(s.screen>=1&&s.screen<=4&&!stable.has(s.image)&&s.n)incomplete++;
    if(scans[s.v-1]?.image!==s.image)changes++;
}
const stats={lines:audio.reduce((x,a)=>x+a.lines,0),dacErrors:audio.reduce((x,a)=>x+a.bad+a.target-a.lines,0),masks,mixed,incomplete,changes,frames:n,refreshes:scans.length};
write(stem+'.json',JSON.stringify({...summary(),stats}));
console.log(id,stats);
