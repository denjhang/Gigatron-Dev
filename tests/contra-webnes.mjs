// Offline WebNES APU, no browser, mixer or external network required.
import {readFileSync} from 'node:fs';
import {join} from 'node:path';
import vm from 'node:vm';
const base=join(process.argv[2],'build/WebNES/project/js/nes/apulib');
const ctx=vm.createContext({console:{log:()=>{}}});
for(const f of ['Blip_Buffer','Blip_Synth','Nes_Oscs','Nes_Apu']){
    vm.runInContext(readFileSync(join(base,f+'.js'),'utf8'),ctx,{filename:f});
}
function render(events){
    const apu=new ctx.Nes.Nes_Apu(),buf=new ctx.Nes.Blip_Buffer();
    buf.clock_rate(1789773);
    buf.sample_rate(31250);
    const pulse=process.argv.includes('--pulse');
    apu.osc_output(pulse?0:3,buf);
    apu.write_register(0,0x4015,pulse?1:8);
    const records=[];
    for(const writes of events){
        for(const [port,value] of writes)apu.write_register(0,port,value);
        const clocks=29781;
        const timers=[];
        if(pulse){
            const osc=apu._square1,clock=osc.clock_sweep;
            osc.clock_sweep=function(adj){timers.push([this.period(),this.volume()]);clock.call(this,adj);};
            apu.end_frame(clocks);
            osc.clock_sweep=clock;
            // One GT pitch per video tick, sampled before the last sweep clock.
            records.push([osc.regs[0],osc.regs[1],...timers.at(-1)]);
        }else apu.end_frame(clocks);
        buf.end_frame(clocks);
        const pcm=new Float32Array(buf.samples_avail());
        buf.read_samples(pcm,pcm.length);
        if(!pulse)records.push(Buffer.from(pcm.buffer).toString('base64'));
    }
    return records;
}
const data=JSON.parse(readFileSync(0,'utf8'));
const output={};
for(const [key,events] of Object.entries(data))output[key]=render(events);
console.log(JSON.stringify(output));
