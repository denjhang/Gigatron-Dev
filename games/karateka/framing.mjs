import {fileURLToPath} from 'node:url';
import {readFileSync as read,writeFileSync as write} from 'node:fs';
import assert from 'node:assert/strict';
import {machine} from '../../build/karateka/web/machine.mjs';
import {columns,layout} from './viewport.mjs';
process.chdir(fileURLToPath(new URL('../../build/karateka/',import.meta.url)));
const context={createImageData:(w,h)=>({data:new Uint8ClampedArray(w*h*4)})};
const {render,bytes}=machine({context});
const frames=[];
for(const [folder,k] of [['keys-2',44],['scene-3',14],['scene-5',20],['keys-2',95]]) {
    const meta=read(folder+'/trace.txt','utf8').split(/\r?\n/).find(l=>l.startsWith('frame '+k+' '));
    const [,,,,,,player,,,guard,hp1,hp2]=meta.split(' ').slice(1).map(Number);
    const page=read(folder+'/pages.hgr').subarray(k*8192,k*8192+8192);
    bytes.set(page,8192);
    const raw=render(1).data;
    for(const view of ['fit','balanced','focus']) {
        const image=layout(raw,view,player,guard,hp1,hp2);
        assert.ok(image.every(v=>v%85===0));
        frames.push(Buffer.from(image));
    }
}
for(const width of [160,200]) for(let p=0;p<38;p++) for(let g=p;g<49;g++) {
    const src=columns(p,g,width);
    assert.ok(src.every((v,i)=>v>=0 && v<280 && (!i || v>src[i-1])));
    const a=p*7+17,b=g*7-11;
    for(const x of [a,b]){
        if(x<a || x>=280)continue;
        for(let i=Math.max(0,x-36);i<Math.min(280,x+36);i++) assert.ok(src.includes(i),[p,g,x,i]);
    }
}
write('framing.rgba',Buffer.concat(frames));
