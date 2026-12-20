import assert from 'node:assert/strict';

export function checkPlace({r,word,put,reset,run,call}){
    const op=call(0xed00,60);
    let count=0;
    function check(x,y,width,height,left,top,cols,rows,phase){
        reset();
        put(0xa2,x+256*y);
        put(0xa6,left+256*top);
        put(0xa8,cols+256*rows);
        put(0xae,width+256*height);
        const regs=r.slice(0xa0,0xc0);
        const dx=left+Math.max(0,Math.min(cols-width,x-(width>>1)));
        const dy=top+(Math.max(0,y-height)+phase)%rows;
        run([0x59,phase,...op]);
        if(word(24)!==dx+256*dy)assert.fail(JSON.stringify({
            x,y,width,height,left,top,cols,rows,phase,dx,dy,actual:word(24)}));
        assert.deepEqual(r.subarray(0xa0,0xc0),regs);
        count++;
    }
    for(let w=1;w<=63;w++)for(let x=0;x<128;x++){
        check(x,112,w,24,128,16,128,112,0);
        check(x,1,w,1,16,8,128,120,119);
    }
    for(let y=1;y<=112;y++)for(let phase=0;phase<112;phase++)
        check(124,y,8,1+(phase%24),128,16,128,112,phase);
    for(let n=1;n<=128;n++){
        check(n-1,n,Math.min(n,63),n,0,0,n,n,n-1);
        check(0,n,1,1,0,0,n,n,n-1);
    }
    console.log(count,'sprite placements with clip and ring checks');
}
