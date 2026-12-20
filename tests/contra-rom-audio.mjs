// Compare tracker events with Preview 6. Each capture boots its own machine.
import assert from 'node:assert/strict';
import {execFileSync} from 'node:child_process';
import {fileURLToPath} from 'node:url';

const test=fileURLToPath(new URL('./contra-opening.mjs',import.meta.url));
const base=process.argv[2]??'build';
function capture(mode,options){
    const result=execFileSync(process.execPath,[test,base,'--'+mode+'-test',...options],{
        encoding:'utf8',maxBuffer:4*1024*1024
    });
    const trace=JSON.parse(result.trimEnd().split('\n').at(-1));
    if(mode!=='noise')return trace;
    // CPU cost changes the HSYNC index of the write within a tick.
    // Compare pitch, level, attenuation and key. The rotating XOR mask
    // phase follows IRQ timing and is checked separately in score-test.
    return Object.fromEntries(Object.entries(trace.effects).map(([id,{rows,pcm}])=>{
        assert(Buffer.from(pcm,'base64').length>0);
        return [id,rows.map(([,pitch,gain,attenuation,,key])=>[pitch,gain,attenuation,key])];
    }));
}
for(const mode of ['shot','noise','score']){
    const expected=capture(mode,[]);
    const cases=[['--runs'],['--runs','--rom-lab=runs']];
    for(const variant of ['pairs','place']){
        if(process.argv.includes('--'+variant))cases.push(['--runs','--rom-lab='+variant]);
    }
    for(const args of cases){
        const actual=capture(mode,args);
        assert.deepEqual(Object.keys(actual),Object.keys(expected));
        for(const id of Object.keys(expected)){
            assert.equal(actual[id].length,expected[id].length);
            for(const [i,row] of expected[id].entries())
                assert.deepEqual(actual[id][i],row,[mode,id,i,...args].join(' '));
        }
        console.log(mode,args.join(' '),Object.values(actual).reduce((n,a)=>n+a.length,0),'matching rows');
    }
}
