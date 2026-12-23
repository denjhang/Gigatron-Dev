// Render complete original fighter cells with the source game's own
// mask, palette phase, head selection, anchors and mirror logic.
import assert from 'node:assert/strict';
import {fileURLToPath} from 'node:url';
import {readFileSync as read,writeFileSync as write} from 'node:fs';
import {machine} from '../../build/karateka/web/machine.mjs';
import {layout} from './viewport.mjs';
import {credit,ending} from './captions.mjs';
globalThis.window=globalThis;
process.chdir(fileURLToPath(new URL('../../build/karateka/',import.meta.url)));
const context={createImageData:(w,h)=>({data:new Uint8ClampedArray(w*h*4)})};
const {render,bytes:m,cpu}=machine({context});
function view(mode='balanced',p=17,g=22){
    const a=layout(render(1).data,mode,p,g,0,0),data=Buffer.alloc(19200);
    for(let i=0;i<data.length;i++)data[i]=(a[4*i]+4*a[4*i+1]+16*a[4*i+2])/85;
    return data;
}
const poses=JSON.parse(read('motions.json')).examples.filter(f=>!f[2]).map(f=>f.slice(0,2)).filter(([l,h],i,a)=>a.findIndex(([x,y])=>x===l&&y===h)===i);
for(const n of [2,3,4,5]){
    for(const e of JSON.parse(read('play-'+n+'/run.json')).events){
        if(e[2]===0x6811&&!poses.some(([l,h])=>l===e[7]&&h===e[8]))poses.push(e.slice(7,9));
    }
}
const frames=[],meta=[];
const akuma=JSON.parse(read('play-5/run.json')).events.filter(e=>e[2]===0x6811&&e[10]===255);
for(let kind=0;kind<=8;kind++){
    const ref=read(kind===8?'5.ram':'2.ram').subarray(0,49152);
    const variants=poses.slice();
    if(!kind){
        for(const lo of [6,...Array.from({length:11},(_,j)=>j+23)])
            for(const hi of [25,26,27,28,29])
                if(!poses.some(p=>p[0]===lo&&p[1]===hi))variants.push([lo,hi]);
    }
    for(const [lo,hi] of variants){
        // The cliff guards run across the camera before taking a stance.
        if((kind===1||kind>=7)&&lo>=34)continue;
        if(kind===8&&hi>=27)continue;
        if(kind===8 && !akuma.some(e=>e[7]===lo&&e[8]===hi) &&
           !(lo<=6||lo>=14&&lo<=33&&hi<=27))continue;
        m.set(ref);m.fill(128,8192,16384);
        m[7]=32;m[0x50]=0;m[0x4d]=kind===8?1:0;
        m[0x20]=lo;m[0x21]=hi;m[0x22]=kind?22:17;m[0x2c]=kind?255:1;
        m[0x3e]=kind?kind-1:0;
        m[0x1ff]=255;m[0x1fe]=254;
        cpu.setState({pc:0x6811,a:0,x:0,y:0,sp:253,s:32,cycles:0});
        while(cpu.getPC()!==65535&&cpu.getCycles()<500000)cpu.step();
        assert.equal(cpu.getPC(),65535,[kind,lo,hi].join(","));
        const pixels=view();
        // An odd HGR dot changes the artifact phase. Lock the role colors
        // seen on the cliff instead of letting heads change color mid-step.
        if(kind<2){
            let orange=0,blue=0;
            for(const c of pixels){if(c===7)orange++;if(c===56)blue++;}
            if(kind?orange>blue:blue>orange)
                for(let j=0;j<pixels.length;j++)if(pixels[j]===7||pixels[j]===56)pixels[j]^=63;
        }
        frames.push(pixels);
        meta.push([kind,lo,hi]);
    }
}
// $BE88/$BEA3 and $BEF4/$BF0F each contain only 27 entries.
// A rare interrupted low follow-through has no original boss pointer.
// Retain his body and take the extended forearm from the guard's low punch.
function cell(kind,l,h){
    return frames[meta.findIndex(([k,a,b])=>k===kind&&l===a&&h===b)];
}
const low=Buffer.from(cell(8,22,26));
const arm=cell(1,22,27);
for(let y=71;y<=77;y++)for(let x=60;x<76;x++)low[160*y+x]=arm[160*y+x];
frames.push(low);meta.push([8,22,27]);
// Other characters are drawn by different overlay entry points. Use the
// game's own blitter, with the same register and addressing conventions.
function init(n){
    m.set(read(n+'.ram').subarray(0,49152));m.fill(128,8192,16384);
    m[7]=32;m[0x50]=0;
}
function call(pc,x=0){
    m[0x1ff]=255;m[0x1fe]=254;
    cpu.setState({pc,a:0,x,y:0,sp:253,s:32,cycles:0});
    while(cpu.getPC()!==65535&&cpu.getCycles()<300000)cpu.step();
    assert.equal(cpu.getPC(),65535);
}
function blit(ptr,x,y,phase=0,op=1){
    m[3]=ptr;m[4]=ptr>>8;m[5]=x;m[6]=y;m[0x10]=phase;m[15]=op;
    call(0x1903);
}
function add(slot){
    frames.push(view());meta.push([9,slot,slot]);
}
for(let i=0;i<15;i++){
    if(i>=6&&i<12)continue;
    for(const reverse of [0,1]){
        init(4);
        m[0x90]=0;m[0x91]=19;m[0x93]=120;m[0x94]=reverse?4:254;
        m[0x95]=i;m[0x05]=19;
        if(i<6)call(0xaa0f,i);
        else call(0xaa51,i);
        add(i+15*reverse);
    }
}
init(3);
for(let y=115;y<=159;y++)blit(0xa0fc,19,y,0,0);
blit(0xa0b4,19,160,0,0);
add(30);
init(4);blit(0x9980,19,91,0,0);add(31);
// $1E7D paints the room first, then combines the princess overlays.
for(const id of [32,33,36]){
    init(5);
    m[0x50]=6;m[0x39]=id;
    call(0x1eb9,id);call(0x1ea3,id);add(id);
}
// $74C0 uses the attacker's position, attack height and facing.
// Capture both masked contact sprites at the same anchor, HGR (19,124).
for(const [slot,mask,ink] of [[40,0x9490,0x94e6],[41,0x93ab,0x942a]]){
    for(const phase of [1,0]){
        init(2);
        blit(mask,19,124,phase,255);
        blit(ink,19,127,phase,0);
        add(slot+(phase?0:2));
    }
}
init(5);m[0x50]=6;call(0x7806);
write('chamber.bin',view());
write('native-poses.json',JSON.stringify({poses,meta}));
write('native-poses.bin',Buffer.concat(frames));
function page(name,i){
    const pages=read(name);
    m.set(pages.subarray(i*8192,i*8192+8192),8192);
}
page('web/title.hgr',0);
write('title-fit.bin',view('fit'));
write('native-title.bin',credit(view('fit')));
for(const name of ['cliff','gate','hawk','boss','reunion','ending']){
    page('play-'+name+'.hgr',0);
    if(name==='ending'){
        write('ending-fit.bin',view('fit'));
        write('native-ending.bin',ending());
    }else write('native-'+name+'.bin',view(name==='reunion'?'fit':'balanced'));
}
console.log(poses.length,'pose pairs,',frames.length,'fighter cells');

for(const [n,idx] of [[2,8],[2,90],[3,310],[4,400],[5,200],[5,1075],[5,1090],[2,400],[3,1200],[4,200]]){
    page('play-'+n+'/scenery.hgr',idx);
    write('scene-'+n+'-'+idx+'.bin',idx===8?view('balanced',11,48):view());
}

function range(a,b){return Array.from({length:b-a+1},(_,j)=>j+a);}
for(const [n,frames] of [[2,[7,...range(178,193)]],[3,[0,1,...range(147,162)]],[4,range(0,5)],[5,range(1090,1116)]]){
    for(const idx of frames){
        page('play-'+n+'/pages.hgr',idx);
        write('cut-'+n+'-'+idx+'.bin',view('fit'));
    }
}
