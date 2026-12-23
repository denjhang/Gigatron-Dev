// Regenerate the reference from the actual 8 KiB Apple II HGR page at
// every flip. Do not select a nearest GT pose or deduplicate repeated pages.
import {readFileSync as read,writeFileSync as write,mkdirSync} from 'node:fs';
import {fileURLToPath} from 'node:url';
import {createHash} from 'node:crypto';
import {deflateRawSync} from 'node:zlib';
import {machine} from '../../build/karateka/web/machine.mjs';
import {layout} from './viewport.mjs';
import assert from 'node:assert/strict';
globalThis.window=globalThis;
process.chdir(fileURLToPath(new URL('../../build/karateka/',import.meta.url)));
const context={createImageData:(w,h)=>({data:new Uint8ClampedArray(w*h*4)})};
const vm=machine({context});
mkdirSync('web/pair',{recursive:true});
const hash=data=>createHash('sha256').update(data).digest('hex');
const arrivals=JSON.parse(read(new URL('./entrances.json',import.meta.url)));
const mixed=process.argv.includes('--mixed');
const names=mixed?[null,null,'mixed-ref']:['opening','play-1','play-2','play-3','play-4','play-5'];
for(const [n,folder] of names.entries()){
    if(!folder)continue;
    if(process.argv.includes('--opening')&&n>0)break;
    const run=mixed?{times:JSON.parse(read('mixed-times.json'))}:JSON.parse(read(folder+'/run.json')),source=mixed?read('mixed-ref.hgr'):n===1?read('1.ram').subarray(16384,24576):read(folder+'/pages.hgr');
    const records=n===0?run.frames:n===1?[{t:0,page:2}]:run.times.map(([t,page])=>({t,page}));
    const states=mixed?read('mixed-ref.bin'):n>1?read(folder+'/actors.bin'):null;
    assert.equal(source.length,8192*records.length);
    const data=Buffer.alloc(19200*records.length);
    let previous=null;
    for(const [i,record] of records.entries()){
        const page=source.subarray(8192*i,8192*(i+1));
        vm.bytes.set(page,8192);
        const meta=states?.subarray(256*i,256*(i+1));
        const full=arrivals.some(([,s,start,end])=>s===n&&i+1>=start&&i+1<=end)||n<2||(n===2&&(i<8||i>=179&&i<=213))||(n===3&&(i<2||i>=148&&i<=182))||
                   (n===4&&i<6)||(n===5&&i>=1096);
        const view=full?'fit':'balanced';
        const image=layout(vm.render(1).data,view,meta?.[98],meta?.[114],meta?.[182],n===2&&i<16?0:meta?.[183]);
        const pixels=data.subarray(i*19200,(i+1)*19200);
        let delta=0;
        for(let j=0;j<19200;j++){
            pixels[j]=(image[4*j]+4*image[4*j+1]+16*image[4*j+2])/85;
            if(pixels[j]!==previous?.[j])delta++;
        }
        const state=meta?[96,97,98,111,112,113,114,127,182,183,62,68,77,144,145,167].map(k=>meta[k]):[];
        Object.assign(record,{id:i+1,delta,view,state,hgr:hash(page),sha:hash(pixels)});
        previous=pixels;
    }
    const unique=new Set(records.map(p=>p.sha)).size;
    console.log(folder,records.length,unique,deflateRawSync(data,{level:6}).length);
    write('web/pair/'+folder+'.bin',data);
    write('web/pair/'+folder+'.json',JSON.stringify(records));
    write('web/pair/'+folder+'.hgr',source);
}
