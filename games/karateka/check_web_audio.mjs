// Verify both playback paths against the actual first-fight DAC capture.
// A deterministic device clock checks the submitted data, not the speakers.
import assert from 'node:assert/strict';
import {readFileSync,writeFileSync} from 'node:fs';
import {sound} from './pair-audio.mjs';
const web=new URL('../../build/karateka/web/',import.meta.url);
const wav=readFileSync(new URL('pair/mixed-voice-1-23-23.wav',web));
const log=JSON.parse(readFileSync(new URL('pair/edges.json',web)));
const cue=log.audio.find(c=>c.id===23);
const pins=readFileSync(new URL('pair/edges.outx',web)).subarray(cue.firstPin,cue.firstPin+cue.lines);
const map=Object.fromEntries(JSON.parse(readFileSync(new URL('pair/sd.gt1.map.json',web))).fragments.map(f=>[f.name,f.start]));
assert.equal(wav.readUInt32LE(24),31250);
assert.equal(wav.length,44+2*pins.length);
for(let i=0;i<pins.length;i++)assert.equal(wav.readInt16LE(44+i*2),(pins[i]-224)*1024);
let deviceRate=48000;
class Device{
    state='running';currentTime=0;sampleRate=deviceRate;out=[];
    createBuffer(ch,n,rate){
        assert.equal(ch,1);
        const data=new Float32Array(n);
        return {duration:n/rate,copyToChannel:v=>data.set(v),getChannelData:()=>data};
    }
    createBufferSource(){
        const output=this.out;
        return {connect(){},stop(){},start(t){
            const prev=output.at(-1);
            if(prev)assert.ok(Math.abs(prev.end-t)<1e-8,'playback gap or duplicate');
            output.push({end:t+this.buffer.duration,data:this.buffer.getChannelData().slice()});
        }};
    }
    peak(){
        return this.out.reduce((p,b)=>Math.max(p,...b.data.map(Math.abs)),0);
    }
}
sound.ctx=new Device();
for(let i=0;i<pins.length;i++){
    sound.sample(i*200,pins[i],23);
    if(i===3000){
        sound.flush();
        for(let j=0;j<=i;j++)sound.sample(j*200,pins[j],23);
    }
}
sound.flush();
const data=sound.ctx.out.flatMap(b=>[...b.data]);
assert.equal(data.length,pins.length);
let bias=0;
for(let i=0;i<pins.length;i++){
    const v=(pins[i]-224)*2*0.33/128;
    bias+=0.01127*(v-bias);
    assert.equal(Math.fround(v-bias),data[i]);
}
assert.equal(sound.voice.id,23);
console.log('pair',data.length,'peak',sound.ctx.peak());
assert.ok(sound.ctx.peak()>0.18&&sound.ctx.peak()<1);
sound.reset();sound.ctx.state='suspended';
sound.sample(0,255,23);sound.flush();
assert.equal(sound.tail,0);
assert.equal(sound.sources.size,0);

globalThis.window={AudioContext:Device};
const {Audio}=await import(new URL('gt/audio.js',web));
const cpu={hz:6250000,outx:224,ram:new Uint8Array(131072)},player=new Audio(cpu,8);
cpu.ram[map.playing]=1;cpu.ram[map.tune]=23;
player.elapsed(0,true);
for(let i=0;i<12500;i++){
    cpu.outx=pins[i]??224;
    player.context.currentTime=i/31250;
    for(let j=0;j<200;j++)player.tick();
}
const peak=player.context.peak();
console.log('standalone',player.rate,'Hz peak',peak,'dropped',player.droppedSamples,'underruns',player.underruns);
assert.ok(peak>0.18&&peak<1);
assert.equal(player.droppedSamples+player.underruns,0);

// Feed every captured scan line from loader through combat through the real
// runjs device-rate mixer. Quantize simulated callback times to 8 ms.
const raw=readFileSync(new URL('pair/edges.outx',web));
const voice=log.audio.find(c=>c.id===23);
const rec={player:{},label:{}};
const {monitorVoice}=await import(new URL('gt/cartridge-audio.mjs',web));
const poll=monitorVoice(cpu,rec);
for(const hz of [44100,48000]){
    deviceRate=hz;
    const mix=new Audio(cpu,8);
    cpu.outx=raw[0];cpu.ram[map.playing]=0;
    assert.equal(mix.volume,0.33);
    mix.elapsed(0,true);
    let k=0;
    for(let i=0;i<raw.length;i++){
        while(k<log.audio.length && log.audio[k].end<200*i)k++;
        const cue=log.audio[k];
        cpu.ram[map.playing]=cue && cue.t<=200*i ? (cue.short?2:1):0;
        cpu.ram[map.tune]=cue?.id??0;
        cpu.outx=raw[i];
        if(hz===48000){cpu.out=0;poll();cpu.out=64;poll();}
        if(i%250===0){mix.context.currentTime=i/31250;mix.elapsed(i/31250,true);}
        for(let j=0;j<200;j++)mix.tick();
    }
    const out=Float32Array.from(mix.context.out.flatMap(b=>[...b.data]));
    assert.equal(mix.droppedSamples+mix.underruns,0);
    assert.ok(mix.context.peak()<1);
    function range(c){
        return out.slice(Math.round(c.firstPin*hz/31250),Math.round((c.firstPin+c.lines)*hz/31250));
    }
    function rms(x){return Math.sqrt(x.reduce((u,v)=>u+v*v,0)/x.length);}
    const m=rms(range(log.audio[0])), v=rms(range(voice));
    assert.equal(mix.rate,hz);
    assert.ok(v>0.08 && v>m);
    console.log(hz,'Hz','kiai RMS',v.toFixed(4),'music RMS',m.toFixed(4),'peak',mix.context.peak().toFixed(4),'no gaps');
    if(hz===48000){
        const main=out.slice(Math.round((voice.firstPin-3500)*hz/31250),Math.round((voice.firstPin+voice.lines+2800)*hz/31250));
        const file=Buffer.alloc(44+main.length*2);wav.copy(file,0,0,44);
        file.writeUInt32LE(file.length-8,4);file.writeUInt32LE(hz,24);file.writeUInt32LE(hz*2,28);file.writeUInt32LE(main.length*2,40);
        main.forEach((v,i)=>file.writeInt16LE(Math.round(v*32767),44+2*i));
        writeFileSync(new URL('pair/device-kiai.wav',web),file);
    }
}
assert.ok(rec.player.src?.startsWith('blob:'));
assert.match(rec.label.textContent,/23/);
console.log(rec.label.textContent);
