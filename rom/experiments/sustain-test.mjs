import assert from 'node:assert/strict';

// Reference the four sustain branches in score.s, including counter
// wrap, envelope terminators, the triangle gate and packed drum bytes.
export function checkSustain({r,word,put,reset,run,call}){
    const code=call(0xf800,36),env=0xa9ee,kit=0xb3fd;
    let seed=345;
    function random(){seed=(Math.imul(seed,1664525)+1013904223)>>>0;return seed>>>24;}
    let total=0;
    for(let t=0;t<4096;t++){
        reset();
        const base=54+(t%10);
        put(160,base);put(162,env);put(164,kit);
        for(let i=0;i<256;i++){
            r[env+i]=i%5?i&15:255;
            r[kit+i]=i%11?i:0;
        }
        for(let i=0;i<4;i++){
            const p=base+16*i;
            for(let j=0;j<16;j++)r[p+j]=random();
            if(!(random()&7))put(p,0);
            if(!(random()&3))r[p+2]=1;
            if(!(random()&3))r[p+12]=0;
            r[p+11]&=15;
        }
        const expect=r.slice(base,base+64);
        let mask=0;
        for(let i=0;i<4;i++){
            const a=expect.subarray(i*16);
            if(!(a[0]|a[1]))continue;
            a[2]--;
            if(!a[2]){mask|=1<<i;continue;}
            if(i===3){
                const v=r[kit+a[9]];
                if(v)a[9]++;
                a[10]=v?96+(v>>4):0;a[11]=v&15;
            }else if(i===2){
                if(a[12]<128){
                    if(a[12]<=4)a[11]=0;
                    else a[12]-=4;
                }
            }else if(a[10]){
                const v=r[env+a[9]];
                if(a[8]<128&&v!==255){a[11]=v;a[9]++;continue;}
                if(a[8]>=128&&a[12])a[12]--;
                else if(a[2]+1>=a[13])continue;
                if(a[11]>1)a[11]--;
            }
        }
        total+=run(code);
        assert.equal(word(24),mask,'row mask '+t);
        assert.deepEqual(r.slice(base,base+64),expect,'sustain '+t);
    }
    console.log(4096,'tracker ticks, mean clocks',Math.round(total/4096));
}
