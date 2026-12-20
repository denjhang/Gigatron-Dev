import assert from 'node:assert/strict';

export function checkRuns({r,word,put,reset,run,call}){
    const code=call(0xfa00,36);
    let count=0,clocks=0;
    for(let offset=0;offset<255;offset++)for(const width of [0,1,2,3,4,5,8,15,16,19,31,127,255]){
        reset();
        const src=0x9200+offset,dst=0x2000;
        put(160,dst);put(162,src);
        const expected=new Uint8Array(8192).fill(253);
        r.set(expected,dst);
        let p=src;
        for(let y=0;y<4&&width;y++){
            let n=width;
            if(((p+n+3)&255)===255)n=width===255?254:width+1;
            const x=256-n;
            r[p++]=x;r[p++]=y;r[p++]=n;
            for(let i=0;i<n;i++)r[p++]=expected[256*y+x+i]=(i*37+y+3)&63;
        }
        r[p+2]=0;
        clocks+=run(code);
        assert.equal(word(160),dst);
        assert.equal(word(162),src);
        const actual=r.subarray(dst,dst+expected.length);
        if(Buffer.compare(actual,expected)){
            const index=actual.findIndex((c,i)=>c!==expected[i]);
            assert.fail(JSON.stringify({width,offset,index,value:actual[index],expected:expected[index]}));
        }
        count++;
    }
    console.log(count,'span streams with page crossings and transparent gaps, clocks',clocks);
}
