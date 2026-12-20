// An autonomous Mode 2 GT1. The host only samples the machine after load.
// The unrolled movement script keeps both ROMs on identical input.
import assert from 'node:assert/strict';
import {readFileSync,writeFileSync} from 'node:fs';
import {createHash} from 'node:crypto';
import {Gigatron} from '../../emulator/runjs/resources/gigatron.js';
import {findSysExec,loadGt1} from '../../emulator/runjs/resources/gt1.js';
import {ROM_128K7S8} from '../../emulator/runjs/resources/profile.js';
import {loadExperiment} from './blit-test.mjs';

const width=160,height=112,hud=8,first=16,top=36,sw=12,sh=8;
const camera=[0];
for(let i=0;i<76;i++)camera.push(camera.at(-1)+(i<56?2:-1));
const mod=(n,k)=>(n%k+k)%k;
const tile=(x,y)=>1+((x*7+(y&31)*5+(x^(y&31)))%47);
const actor=(n,x,y)=>48+((x+y*3+n*7)&15);
const xs=(i,n)=>n?141-2*Math.abs(i-8):7+2*Math.abs(i-8);
const flag=0x40,step=0x41,stage=0x42;
const mov=(d,x)=>[0xb1,d,x>>8,x&255];
const sys=(addr,clocks)=>[...mov(0x22,addr),0xb4,(15-clocks/2)&255];
const blit=(d,s,w,h)=>[...mov(0x88,d),...mov(0x8a,s),0x11,w,h,0x35,0x48];
const mark=n=>[0x59,n,0x5e,stage];
const jump=page=>[0x85,0,page];

function makeGt1(){
    const bytes=[];
    function segment(addr,data){
        assert(data.length&&(addr&255)+data.length<=256);
        bytes.push(addr>>8,addr&255,data.length&255,...data);
    }
    const row=fn=>Array.from({length:width},(_,x)=>fn(x));
    segment(0x100,Array.from({length:240},(_,i)=>i&1?0:8+i/2));
    for(let y=0;y<hud;y++)segment((8+y)*256,row(x=>1+((x+y)&7)));
    for(let y=0;y<height;y++)segment((first+y)*256,row(x=>tile(x,y)));
    // Duplicate the atlas tail for contiguous background repairs.
    for(let y=0;y<40;y++)segment(0x8000+256*y,row(x=>tile(x,y)));
    for(let y=0;y<sh;y++)segment(0xa800+256*y,Array.from({length:2*sw},
        (_,x)=>actor(Number(x>=sw),x%sw,y)));
    // Leave oscillator phases to the ROM. Claiming the last byte of a
    // sound page tells the GT1 loader to disable multichannel playback.
    for(let ch=1;ch<=4;ch++)segment(ch*256+250,[0,ch-1,33+ch*8,2+ch]);

    // Probe the original lookup page. Only ABI 1 bit 1 permits MapRows.
    const boot=[0x59,0,0x5e,flag,0x5e,step,0x5e,stage,0x59,2,...sys(0xb00,80),0x59,255,0x5e,0x2c];
    const misses=[];
    for(const [i,b] of [71,84,82,1].entries()){
        boot.push(0x11,0xf0+i,9,0x7f,0,0x8c,b,0x35,0x72,0);
        misses.push(boot.length-1);
    }
    boot.push(0x11,0xf4,9,0x7f,0,0x82,2,0x5e,flag);
    for(const p of misses)boot[p]=boot.length-2;
    boot.push(...jump(0xb0));
    segment(0x600,boot);
    for(let i=1;i<camera.length;i++){
        const c=camera[i],old=camera[i-1],phase=mod(c,height),delta=c-old;
        const code=[];
        // Wait for a particular visible row using LD videoY, XORI, BNE.
        function wait(y){code.push(0x1a,9,0x8c,y*2,0x35,0x72,(code.length-2)&255);}
        wait(64);
        code.push(...mark(3));
        function draw(at,n,restore){
            const world=camera[at]+top,x=xs(at,n);
            for(let j=0;j<sh;){
                const offset=mod(world+j,height),h=Math.min(sh-j,height-offset);
                const src=restore?0x8000+256*((world+j)&31)+x:0xa800+j*256+n*sw;
                code.push(...blit((first+offset)*256+x,src,sw,h));
                j+=h;
            }
        }
        if(i>1)for(let n=0;n<2;n++)draw(i-1,n,true);
        for(let n=0;n<2;n++)draw(i,n,false);
        code.push(...mark(4));
        // A reverse step recycles the bottom line only after both visible copies.
        if(delta<0){
            // The first vCPU slice at Y=119 precedes the second bright
            // scanline. Wait for odd videoY (vertical blank) before BLIT.
            code.push(0x1a,9,0x82,1,0x35,0x3f,code.length-2);
        }
        const world=delta<0?c:old+height;
        const dest=(first+mod(world,height))*256,src=0x8000+256*(world&31);
        code.push(...mark(5));
        if(process.argv.includes('--copy')){
            // Each source and destination row starts at X=0. COPYN is
            // linear and would need splitting for a wrapped X origin.
            for(let j=0;j<Math.abs(delta);j++)
                code.push(...mov(0x88,dest+256*j),...mov(0x8a,src+256*j),0x35,0xcf,width);
        }else code.push(...blit(dest,src,width,Math.abs(delta)));
        code.push(...mark(6));
        if(delta>0)wait(119);
        code.push(...mark(1),0x1a,flag,0x35,0x3f,0);
        const fallback=code.length-1;
        code.push(...mov(0x88,height*256+hud),...mov(0x8a,phase*256+first),
            ...sys(0xf100,64),0x90,0);
        const done=code.length-1;
        code[fallback]=code.length-2;
        code.push(...mov(0xa0,256+2*hud));
        for(const [page,count] of [[first+phase,height-phase],[first,phase]]){
            if(!count)continue;
            code.push(...mov(0xa2,page),...mov(0xa4,count));
            const loop=code.length;
            code.push(0x1a,0xa2,0xf0,0xa0,0x93,0xa2,0xc6,0xa0,2,0x7a,0xa4,loop-2);
        }
        code[done]=code.length-2;
        code.push(...mark(2));
        // Change one voice per step. Hardware oscillators continue during BLIT.
        code.push(...mov(0xa0,0x1fc+256*(i%4)),0x59,32+i,0xf0,0xa0,0x59,i,0x5e,step);
        if(i===camera.length-1)code.push(0x90,code.length-2);
        else code.push(...jump(0xb0+i));
        segment((0xaf+i)*256,code);
    }
    bytes.push(0,6,0);
    return new DataView(Uint8Array.from(bytes).buffer);
}

function reference(i){
    const pixels=new Uint8Array(120*width);
    for(let y=0;y<120;y++)for(let x=0;x<width;x++)
        pixels[y*width+x]=y<hud?1+((x+y)&7):tile(x,y-hud+camera[i]);
    if(i)for(let n=0;n<2;n++)for(let y=0;y<sh;y++)for(let x=0;x<sw;x++)
        pixels[(hud+top+y)*width+xs(i,n)+x]=actor(n,x,y);
    return pixels;
}

const program=makeGt1();
function replay(name,rom,expected){
    const cpu=new Gigatron({ramAddressWidth:17}),r=cpu.ram;
    r.fill(0);
    for(let i=0;i<cpu.rom.length;i++)cpu.rom[i]=rom.readUInt16BE(i*2);
    const exec=findSysExec(cpu);
    let boots=0;
    for(let i=0;i<cpu.hz&&boots<2;i++){
        cpu.tick();
        if(cpu.pc===0xaf||cpu.nextpc===exec)boots++;
    }
    assert.equal(boots,2);
    loadGt1(cpu,program);
    const costs=[[],[],[]],starts=[],frameClocks=104200;
    let lastH=-1,lastV=-1,line=-1,col=0,frame=0,errors=0,checked=0,samples=0;
    let want,firstError,priorStage=0,audio=new Set();
    const phase=[0,0,0,0];
    for(let t=0;t<frameClocks*(camera.length+8);t++){
        const prev=cpu.out;
        cpu.tick();
        const pins=cpu.out,fall=prev&~pins;
        if(priorStage!==r[stage]){
            priorStage=r[stage];
            if(priorStage&1)starts[priorStage]=t;
            else costs[(priorStage>>1)-1].push(t-starts[priorStage-1]);
        }
        if(fall&128){
            if(lastV>=0)assert.equal(t-lastV,frameClocks);
            lastV=t;line=-1;
            if(frame||r[stage]){
                if(frame){
                    assert.equal(samples,width*120*2);
                    assert(audio.size>4,'silent frame '+frame);
                    for(let ch=0;ch<4;ch++){
                        const base=0x1fe+256*ch,value=r[base]+256*r[base+1];
                        assert.notEqual(value,phase[ch],'stopped oscillator '+[ch,frame,r[0x21]]);
                        phase[ch]=value;
                    }
                    if(frame===camera.length-1)break;
                }
                frame++;
                assert.equal(r[flag],expected);
                assert.deepEqual([...r.slice(10,13)],[246,10,246]);
                want=reference(frame);
                samples=0;audio.clear();
            }
        }
        if(fall&64){
            if(lastH>=0)assert.equal(t-lastH,200);
            lastH=t;line++;col=0;
            // Check the whole job before the next sprite update. The table
            // can finish during scanout as long as it stays ahead of the beam.
            if(frame&&line===35+4*62)
                assert.equal(r[step],frame,JSON.stringify({name,frame,pc:r[23]*256+r[22],stage:r[stage],step:r[step],flag:r[flag]}));
        }
        if(frame){
            if(~prev&pins&64)audio.add(cpu.outx);
            if(line>=35&&line<515&&col>=36&&col<196&&!((line-35)&1)){
                const x=col-36,y=(line-35)>>2,color=want[y*width+x];
                if((pins&63)!==color){
                    firstError??={frame,x,y,line,color,actual:pins&63};
                    errors++;
                }
                samples++;checked++;
            }
        }
        col++;
    }
    assert.equal(frame,camera.length-1);
    assert.equal(checked,frame*width*120*2);
    for(const list of costs)assert.equal(list.length,frame);
    const means=costs.map(list=>Math.round(list.reduce((a,b)=>a+b,0)/list.length));
    console.log(name,{frame,checked,errors,firstError,map:means[0],actors:means[1],refill:means[2]});
    assert.equal(errors,0);
}
const stockPath=process.argv.slice(2).find(arg=>!arg.startsWith('--'));
const stock=readFileSync(stockPath??new URL('../../build/emulator/resources/gigatron.rom',import.meta.url));
assert.equal(createHash('sha256').update(stock).digest('hex'),ROM_128K7S8);
replay('stock',stock,0);
if(process.argv.includes('--rim'))replay('rim',loadExperiment('rim'),0);
replay('scroll',loadExperiment('scroll'),2);
replay('rows3',loadExperiment('rows3'),2);
if(process.argv.includes('--runs'))replay('runs',loadExperiment('runs'),2);
if(process.argv.includes('--write')){
    const filename=process.argv.includes('--copy')?'vertical-copy.gt1':'vertical-blit.gt1';
    writeFileSync(new URL('../../build/'+filename,import.meta.url),program);
}
