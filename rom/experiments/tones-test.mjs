import assert from 'node:assert/strict';

export function checkVoices({r,word,put,reset,run,call}){
    const tracks=54,cache=192,fx=0xaeaa,keys=0x8476,alt=0x8cf8,pulse=0x8311,gain=0x83f0;
    const code=call(0xf400,64);
    let clocks=0;
    for(let test=0;test<1024;test++){
        reset();
        for(const [i,value] of [tracks+cache*256,fx,keys,alt,pulse,gain].entries())put(160+2*i,value);
        for(let i=0;i<256;i++){
            put(keys+i*2,i*59);
            put(alt+i*2,i*49);
        }
        for(let i=0;i<16;i++){
            r[pulse+i]=127-2*i;r[gain+i]=127-3*i;
        }
        r[fx]=test&1?(test*37)&255:0;
        r[fx+1]=(test*19)&255;
        r[fx+16]=test&2?(test*21)&255:0;
        r[fx+17]=test&15;
        const want=[];
        for(let n=0;n<4;n++){
            const src=tracks+16*n;
            r[src+7]=test*13+n*17;
            r[src+10]=test*29+n*97;
            r[src+11]=(test+9*n)&15;
            const overlay=n===0?fx:n===3?fx+16:0;
            const active=overlay&&r[overlay],p=active?overlay:src+10;
            const tag=active&&n===0;
            const key=word((tag?alt:keys)+2*r[p]);
            const v=tag?r[p+1]|16:r[p+1];
            if(n<2)r[cache+8+n]=(tag?v:r[src+7])&192;
            want.push([r[p],v,key,r[(!tag&&n<2?pulse:gain)+(n===0&&!key?0:v&15)]]);
        }
        const reject=test%11;
        if(reject<2)r[cache+8+reject]^=64;
        const saved=r.slice(cache,cache+10);
        const regs=want.map((_,i)=>r.slice(0x1fa+i*256,0x1fe+i*256));
        clocks+=run(code);
        assert.equal(word(24),Number(reject>=2),'duty '+test);
        if(reject<2)assert.deepEqual(r.slice(cache,cache+10),saved);
        for(const [i,w] of want.entries()){
            const dst=0x1fa+i*256;
            if(reject<2)assert.deepEqual(r.slice(dst,dst+4),regs[i]);
            else assert.deepEqual([r[cache+2*i],r[cache+2*i+1],word(dst+2),r[dst]],w,'voice '+[test,i]);
        }
    }
    console.log('1024 voice sets',clocks,'clocks');
}
