import assert from 'node:assert/strict';

export function checkTiles({r,word,put,reset,run,call}){
    const list=0x8ffe,atlas=0x9800,code=call(0xf600,48);
    let cases=0;
    for(const w of [1,2])for(const side of [0,2])for(const x of [0,127,254,255])
    for(let offset=0;offset+w<=8;offset++)for(const seed of [0,1,31,32,87,127,187,250]){
        reset();
        const dest=0x1000+x;
        put(160,list);put(162,atlas+side);put(164,dest);put(166,offset);put(168,7);put(24,w);
        for(let j=0;j<7;j++){
            const id=(seed+37*j)&255;
            r[list+j]=id;
            for(let i=0;i<4;i++){
                const src=0xa000+j*8+8*256*i;
                put(atlas+8*id+2*i,src);
                for(let a=0;a<8;a++)for(let b=0;b<8;b++)r[src+a*256+b]=id+a*9+b+13*i;
            }
        }
        const expected=r.slice(0x1000,0x8000);
        for(let y=0;y<112;y++){
            const id=r[list+(y>>4)],src=word(atlas+8*id+side+((y&8)>>1));
            for(let j=0;j<w;j++)expected[256*y+((x+j)&255)]=r[src+offset+j+(y&7)*256];
        }
        run(code);
        assert.equal(word(24),1);
        assert.equal(word(160),list+7);
        assert.equal(word(164),dest+112*256);
        const actual=r.subarray(0x1000,0x8000);
        if(Buffer.compare(expected,actual)){
            const k=expected.findIndex((v,i)=>v!==actual[i]);
            assert.fail(JSON.stringify({w,offset,seed,side,x,k,expected:expected[k],actual:actual[k]}));
        }
        cases++;
    }
    for(const [width,off,n] of [[0,0,1],[3,0,1],[1,0,0],[2,7,1],[2,255,1]]){
        reset();
        put(160,list);put(162,atlas);put(164,0x1000);put(166,off);put(168,n);put(24,width);
        const before=r.slice(0x1000,0x8000);
        run(code);
        assert.equal(word(24),0);
        assert.deepEqual(r.slice(0x1000,0x8000),before);
    }
    console.log(cases,'tile strips, 5 rejected requests');
}
