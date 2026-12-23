// Run the deployed 128K mixer through a finite, entirely in-memory sink.
// Align by hardware HSync, not preferred playback duration. Never open an
// AudioContext, a system endpoint, or a network connection.
import assert from 'node:assert/strict';
import {readFileSync as read,writeFileSync as write} from 'node:fs';
const web=new URL('../../build/karateka/web/',import.meta.url);
const {DesktopOutput}=await import(new URL('desktop-audio.mjs',web));
const {monitorVoice}=await import(new URL('gt/cartridge-audio.mjs',web));
const map=JSON.parse(read(new URL('pair/sd.gt1.map.json',web)));
const vars=Object.fromEntries(map.fragments.map(f=>[f.name,f.start]));
const cpu={ram:new Uint8Array(131072),out:0,outx:224};
const r=cpu.ram;
async function check(name){
    const path=new URL('pair/'+name,web);
    const log=JSON.parse(read(new URL(path.href+'.json')));
    const raw=read(new URL(path.href+'.outx'));
    assert.equal(log.hash,map.sha256);
    assert.equal(log.sdHash,map.sd_sha256);
    const output=new DesktopOutput(), view={output,audio:{volume:0.33},label:{},player:{}};
    let count=0,offset=0,mark=0,bias=0,hits=0,voiced=0;
    let bad=0,high=0,first=-1;
    const tick=monitorVoice(cpu,view);
    output.active=true;
    output.stats={queued:0};
    output.fallback=e=>{throw e;};
    const streamed=new Int16Array(raw.length+10000);
    output.post=async(block,id)=>{
        streamed.set(block,count);
        count+=block.length;
        if(id)voiced+=block.length;
        return {queued:0,frames:count};
    };
    const expected=new Int16Array(raw.length);
    r.fill(0);
    r[vars.ready]=1;r[vars.screen]=15;
    for(let i=0;i<raw.length;i++){
        const c=log.audio[offset];
        if(c&&i===c.firstPin){
            r[vars.playing]=c.short?2:1;
            r[vars.tune]=c.id;
            mark=i+c.lines;
            if(c.id>=23&&c.id<=36)hits++;
        }
        const active=i<mark;
        const id=active?c.id:-1;
        cpu.outx=raw[i];
        cpu.out=0;tick();cpu.out=64;tick();
        const v=id<0?0:(raw[i]-224)*(id>=23&&id<=36?2:id>=16&&id<=22?0.48:1)*.33/128;
        bias+=.01127*(v-bias);
        const sample=Math.round((v-bias)*32767);
        expected[i]=sample;
        if(sample&&first<0)first=i;
        high=Math.max(high,Math.abs(sample));
        if(active&&i+1===mark){r[vars.playing]=0;offset++;}
        if(output.queued>=4)await output.pending;
    }
    output.flush();await output.pending;
    assert.equal(offset,log.audio.length);
    const lead=streamed.findIndex(x=>x!==0)-first;
    for(let i=0;i<raw.length;i++)if((streamed[lead+i]||0)!==expected[i])bad++;
    assert.equal(bad,0);
    assert.equal(count,lead+raw.length);
    const voices=log.audio.filter(c=>c.id>=23&&c.id<=36);
    assert.equal(hits,voices.length);
    for(const cue of voices){
        const voice=streamed.subarray(lead+cue.firstPin,lead+cue.firstPin+cue.lines);
        assert(voice.some(x=>Math.abs(x)>1024));
    }
    const result={name,gt1:map.sha256,sd:map.sd_sha256,voices:hits,voiced,
        scanlines:raw.length,events:offset,peak:high,mismatches:bad};
    console.log(result);
    write(new URL(path.href+'-mixer.json'),JSON.stringify(result,null,2));
}
for(const route of process.argv.slice(2))await check(route);
