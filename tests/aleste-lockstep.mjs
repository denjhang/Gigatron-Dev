// node tests/aleste-lockstep.mjs [comparison.gt1 comparison.rom] [--axes] [--pixels]
// Same 320 movement steps on both ROMs. The real-time VGA tests remain
// mandatory because this measures complete game updates, not flicker.
import {createHash} from 'node:crypto';
import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import {Gigatron} from '../emulator/runjs/resources/gigatron.js';
import {findSysExec,loadGt1} from '../emulator/runjs/resources/gt1.js';
const build=new URL('../build/',import.meta.url);
const game=new URL('aleste-1.gt1',build);
const stock=new URL('emulator/resources/gigatron.rom',build);
const flight=new URL('rom-lab/flight.rom',build);
const axes=process.argv.includes('--axes');
const pixels=process.argv.includes('--pixels');
const args=process.argv.slice(2).filter(a=>a!=='--axes' && a!=='--pixels');
const steps=axes?160:320;
function direction(frame){
    // Travel diagonally through both limits before testing each pad
    // combination, including opposed directions and button release.
    if(axes)return frame<40?9:frame<100?6:(frame-100)&15;
    const k=frame%100;
    return k<15?1:k<45?2:k<60?1:0;
}
function replay(gtPath,romPath){
    const gt=readFileSync(gtPath);
    const map=JSON.parse(readFileSync(gtPath instanceof URL?new URL(gtPath.href+'.map.json'):gtPath+'.map.json'));
    assert.equal(createHash('sha256').update(gt).digest('hex'),map.sha256);
    const s=Object.fromEntries(map.fragments.map(f=>[f.name,f.start]));
    const ranges=Object.entries({px:1,py:1,turn:1,lives:1,hits:1,phase:1,top:1,number:1,
        item:2,foe:32,fire:6,orb:20,balls:6,weapon:1,power:1,sequence:1,rng:1});
    if(axes)ranges.push(['shipX',2],['shipY',2],['shotFraction',1]);
    for(const [name] of ranges)assert.ok(s[name],name);
    const cpu=new Gigatron({ramAddressWidth:17});
    const {ram}=cpu,rom=readFileSync(romPath);
    ram.fill(0xa5);
    for(let i=0;i<cpu.rom.length;i++)cpu.rom[i]=rom.readUInt16BE(i*2);
    const exec=findSysExec(cpu);
    let boots=0;
    for(let i=0;i<cpu.hz && boots<2;i++){
        cpu.tick();
        if(cpu.pc===0xaf || cpu.nextpc===exec)++boots;
    }
    assert.equal(boots,2);
    loadGt1(cpu,new DataView(gt.buffer,gt.byteOffset,gt.length));
    for(let n=-200;n<=-105;n++){
        cpu.inReg=n===-105?239:255;
        for(let i=0;i<104200;i++)cpu.tick();
    }
    cpu.inReg=255;
    const states=[],durations=[],fields=[];
    let prev=0,last=0,key=0;
    const pad=s.soundZp+9;
    for(let clock=0;states.length<=steps;clock++){
        assert.ok(clock<104200*2400,'game stopped advancing');
        cpu.tick();
        // Override the latched direction only in this benchmark. The
        // two ROMs can sample the same physical key a refresh apart.
        ram[pad]=key;
        if(ram[s.draws]===prev)continue;
        prev=ram[s.draws];
        // The item number otherwise depends on how long title startup took.
        if(states.length===0)ram[s.drawSeed]=17;
        else durations.push(clock-last);
        last=clock;
        key=direction(states.length);
        assert.ok(ram[s.lives] && !ram[s.title]);
        // Hash the 160 visible columns in video-table order at each
        // completed draw. This complements the live VGA coverage test.
        if(pixels){
            const field=createHash('sha256');
            for(let y=8;y<120;y++){
                const row=ram[256+y*2]<<8;
                field.update(ram.subarray(row,row+160));
            }
            fields.push(field.digest('hex'));
        }
        states.push(ranges.flatMap(([name,len])=>Array.from(ram.subarray(s[name],s[name]+len))));
    }
    const fps=steps*60*104200/durations.reduce((a,b)=>a+b);
    const hash=createHash('sha256').update(Buffer.from(states.flat())).digest('hex');
    console.log(map.sha256.slice(0,8),String(romPath).split('/').at(-1),
        fps.toFixed(3)+' FPS',hash.slice(0,12));
    return {states,fields};
}
const gt=game;
const expected=replay(gt,stock);
function compare({states,fields}){
    assert.equal(states.length,expected.states.length);
    for(let i=0;i<states.length;i++)assert.deepEqual(states[i],expected.states[i],'state at frame '+i);
    if(pixels){
        assert.equal(fields.length,states.length);
        for(let i=0;i<fields.length;i++)assert.equal(fields[i],expected.fields[i],'field at frame '+i);
        console.log(fields.length+' playfields matched');
    }
}
compare(replay(gt,flight));
if(args[0]){
    compare(replay(args[0],stock));
    compare(replay(args[0],args[1]||flight));
}
