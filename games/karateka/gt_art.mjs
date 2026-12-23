// Convert the original HGR compositor output with the same 4:5 filter as the viewer.
import {fileURLToPath} from 'node:url';
import {readFileSync as read,writeFileSync as write} from 'node:fs';
import assert from 'node:assert/strict';
import {machine} from '../../build/karateka/web/machine.mjs';
import {layout} from './viewport.mjs';
process.chdir(fileURLToPath(new URL('../../build/karateka/',import.meta.url)));
const context={createImageData:(w,h)=>({data:new Uint8ClampedArray(w*h*4)})};
const {render,bytes}=machine({context});
function frame(file,i,p,g) {
    bytes.set(file.subarray(i*8192,(i+1)*8192),8192);
    const img=layout(render(1).data,'balanced',p,g,13,13);
    return Buffer.from(Array.from({length:19200},(_,j)=>
        (img[j*4]+img[j*4+1]*4+img[j*4+2]*16)/85));
}
const bg=frame(read('keys-2/pages.hgr'),44,15,26);
for(let y=62;y<103;y++) {
    // The floor is horizontally striped. Extend its left edge through the
    // old fighter positions. Keep the gate, mountain, health and horizon.
    bg.fill(bg[y*160+6],y*160+10,y*160+124);
}
const file=read('poses/pages.hgr');
const poses=JSON.parse(read('motions.json')).examples;
const tiles=[];
for(const left of [0,1]) {
    for(const [lo,hi] of [[6,6],[5,5],[1,1],[2,2],[3,3],[4,4],[22,22],[22,23],[22,24]]) {
        const k=poses.findIndex(([a,b,c])=>a===lo && b===hi && c===left);
        assert(k>=0);
        const pixels=frame(file,k,17,22);
        const tile=Buffer.alloc(48*34);
        for(let y=0;y<112;y++)for(let x=0;x<160;x++){
            const color=pixels[y*160+x];
            if(color)assert(x>=60 && x<=101 && y>=62 && y<=95);
            if(y>=62 && y<=95 && x>=57 && x<=104)
                tile[(y-62)*48+x-57]=color||bg[y*160+6];
        }
        tiles.push(tile);
    }
}
write('gt-art.bin',Buffer.concat([bg,...tiles]));
