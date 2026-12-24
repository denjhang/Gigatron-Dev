// node tests/aleste-rom.mjs [legacy Compact ROM] [Flight ABI 2 ROM]
import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import {createHash} from 'node:crypto';
import {Gigatron} from '../emulator/runjs/resources/gigatron.js';
import {findSysExec,loadGt1} from '../emulator/runjs/resources/gt1.js';
import {VSYNC,HSYNC} from '../emulator/runjs/resources/vga.js';

const root = new URL('../build/',import.meta.url);
const gt = readFileSync(new URL('aleste-1.gt1',root));
const map = JSON.parse(readFileSync(new URL('aleste-1.gt1.map.json',root)));
assert.equal(createHash('sha256').update(gt).digest('hex'),map.sha256);
const symbols = Object.fromEntries(map.fragments.map(f=>[f.name,f.start]));
const stock=readFileSync(new URL('emulator/resources/gigatron.rom',root));
const flight=readFileSync(new URL('rom-lab/flight.rom',root));

// Predict a SYS_Flight paint from the cartridge span list, including
// transparent pixels, before the first native store takes place.
function reference(ram){
    const x=ram[0xa0], y=ram[0xa1], p=ram[0xa2]+256*ram[0xa3];
    const w=ram[p-2],h=ram[p-1];
    const slot=ram[symbols.soundZp+12]-2;
    const a=symbols.patches+slot;
    const backup=ram[a]+256*ram[a+1];
    const rows=Array.from({length:h},(_,j)=>{
        const start=256*(16+(y-16+j)%112)+x;
        return {start,data:ram.slice(start,start+w),original:ram.slice(start,start+w),save:backup+j*256};
    });
    for(let a=p;ram[a+2];a+=3+ram[a+2])
        rows[ram[a+1]].data.set(ram.subarray(a+3,a+3+ram[a+2]),ram[a]);
    return rows;
}

// Enter each generated vCPU painter on a live standard ROM. Check
// every field pixel, including transparent gaps and runs across page 127.
function portablePixels(cpu){
    const {ram}=cpu;
    const word=(at,value)=>{ram[at]=value;ram[at+1]=value>>8;};
    let budget=200000;
    while(cpu.pc!==0x300 || cpu.bank!==0){
        cpu.tick();
        assert.ok(--budget,'waiting for the standard interpreter');
    }
    word(0x1f6,0); // No music IRQ while borrowing the game registers.
    function invoke(entry){
        word(22,(entry&0xff00)|((entry-2)&255));
        word(26,0xec42);
        cpu.y=entry>>8;
        budget=90000;
        do{
            cpu.tick();
            assert.ok(--budget,'vCPU timeout '+entry);
        }while(ram[22]!==0x40 || ram[23]!==0xec || (cpu.pc!==0x300 && cpu.pc!==0x301));
        return ram[24]+256*ram[25];
    }
    const expected=new Uint8Array(112*160);
    let checks=0;
    for(let page=131;page<=157;page++){
        const entry=map.fragments.find(f=>f.name==='leaf'+page)?.start;
        if(!entry)continue;
        for(const offset of [140,157].includes(page)?[0,160]:[0]){
            const p=page*256+offset, w=ram[p], h=ram[p+1];
            const wraps=[131,140,141,155,156,157].includes(page);
            for(const x of [0,160-w])for(let y=wraps?128-h:16;y<=(wraps?127:16);y++){
                expected.fill(0x80);
                for(let row=16;row<128;row++)ram.fill(0x80,row*256,row*256+160);
                for(let a=p+2;ram[a+2];a+=3+ram[a+2]){
                    expected.set(ram.subarray(a+3,a+3+ram[a+2]),((y-16+ram[a+1])%112)*160+x+ram[a]);
                }
                word(0xa0,x+256*y);word(0xa2,p+2);
                invoke(entry);
                for(let row=0;row<112;row++){
                    const pos=256*(row+16);
                    assert.deepEqual(ram.subarray(pos,pos+160),expected.subarray(row*160,row*160+160),
                        'leaf '+[page,offset,x,y,row].join(','));
                }
                ++checks;
            }
        }
    }
    assert.equal(checks,242);
    console.log(checks+' portable sprite paints matched');

    // Exercise the same record layout as the gameplay loop, including
    // unsigned dive velocity and signed horizontal velocity.
    let seed=23,moves=0;
    const next=()=>((seed=Math.imul(seed,1664525)+1013904223)>>>8);
    for(let k=1;k<=10;k++)for(let trial=0;trial<320;trial++){
        let x=[0,1,2,142,143,144,next()%145][trial%7], y=next()%91;
        let age=1+next()%(k===2?80:k===4?7:93);
        let dx=k===1?next()%247:next()%2?1:-1;
        const px=next()%145;
        ram[symbols.px]=px;
        ram.set([x,y,k,age,0,3,8,dx],symbols.foe);
        word(0xa0,symbols.foe);
        const result=invoke(symbols.move_foe);
        if(k!==1)age++;
        switch(k){
        case 1:{
            const delta=dx+(age&31);
            y+=delta>>5;age=32|(delta&31);break;
        }
        case 2:{
            age+=10;
            const step=age>80?2:1;
            if(step===2)age-=80;
            x+=dx*step;y+=step;break;
        }
        case 3:case 5:case 9:
            if(age<17)y+=3;
            else if(age>26)y-=2;
            if(k===5)x+=px>x?1:-1;
            break;
        case 4:
            if(age===8)age=1;
            x+=dx*[2,2,1,2,2,1,2][age-1];
            if(x>=144){x=144;dx=-1;}
            else if(x<=0){x=0;dx=1;}
            if(age===1||age===4)y++;
            break;
        case 7:y++;break;
        default:y+=2;
        }
        x&=255;y&=255;
        if(x>144 || y>([2,6,10].includes(k)?85:90))age=0;
        assert.deepEqual(ram.slice(symbols.foe,symbols.foe+8),Uint8Array.of(x,y,k,age,0,3,8,dx),'foe '+k+' case '+trial);
        assert.equal(result,age?k:0);
        moves++;
    }
    console.log(moves+' enemy steps matched');

    // Compare the live vCPU with the original unsigned shot window and
    // strict secondary radii. Enemy bullets do not consume primary shots.
    let doubleHits=0;
    for(let trial=0;trial<640;trial++){
        const x=next()%145,y=next()%94,primary=trial%3!==0,r=primary?8:3;
        const slots=1+next()%4,rx=1+next()%12,ry=1+next()%16;
        const fire=new Uint8Array(6),orb=new Uint8Array(20);
        const consumable=trial%5!==0;
        for(let i=0;i<6;i+=2){
            fire[i]=x+next()%25-6;
            fire[i+1]=next()%4?y+next()%32-14:0;
        }
        for(let i=0;i<20;i+=5){
            orb[i]=x+next()%(2*rx+2*r+3)-rx-r-1;
            orb[i+1]=next()%4?y+next()%(2*ry+2*r+3)-ry-r-1:0;
        }
        ram.set(fire,symbols.fire);ram.set(orb,symbols.orb);
        ram[symbols.slots]=slots;ram[symbols.rx]=rx;ram[symbols.ry]=ry;
        ram[symbols.rank]=1;ram[symbols.weapon]=consumable?1:3;
        let damage=0;
        if(primary)for(let i=0;i<6;i+=2){
            if(fire[i+1] && ((fire[i+1]-y+12)&255)<27 && ((fire[i]-x+3)&255)<18){
                fire[i+1]=0;damage++;break;
            }
        }
        for(let i=0;i<slots*5;i+=5){
            if(orb[i+1] && Math.abs(orb[i]-x)<rx+r && Math.abs(orb[i+1]-y)<ry+r){
                if(consumable)orb[i+1]=0;
                damage++;break;
            }
        }
        if(damage===2)doubleHits++;
        word(0xa0,x);word(0xa2,y);word(0xa4,r);
        assert.equal(invoke(primary?symbols.hit:symbols.arm_hit),damage,'damage '+trial);
        assert.deepEqual(ram.slice(symbols.fire,symbols.fire+6),fire,'fire '+trial);
        assert.deepEqual(ram.slice(symbols.orb,symbols.orb+20),orb,'orb '+trial);
    }
    assert.ok(doubleHits>0);
    console.log('640 collision cases matched, including '+doubleHits+' double hits');

}

function run(name,rom,expected,cartridge=gt){
    const cpu=new Gigatron({ramAddressWidth:17});
    const {ram}=cpu;
    ram.fill(0xa5);
    for(let i=0;i<cpu.rom.length;i++)cpu.rom[i]=rom.readUInt16BE(2*i);
    const exec=findSysExec(cpu);
    let boots=0;
    for(let i=0;i<cpu.hz&&boots<2;i++){
        cpu.tick();
        if(cpu.pc===0xaf||cpu.nextpc===exec)boots++;
    }
    assert.equal(boots,2);
    loadGt1(cpu,new DataView(cartridge.buffer,cartridge.byteOffset,cartridge.length));
    let pending,caller,verified=0;
    let moves=0,paints=0,covers=0,rows=0,vsync=0,hsync=0;
    for(let n=-200;n<32;n++){
        cpu.inReg=255^(n===-105?16:n>=0?1:0);
        for(let k=0;k<104201;k++){
            const before=cpu.out;
            cpu.tick();
            if(cpu.pc===0xfa00 && expected!==255)moves++;
            if(cpu.pc===0x6400){
                paints++;
                assert.ok(!pending);
                pending=reference(ram);
                caller=ram[22]+256*ram[23];
            }
            // vIRQ can enter the vCPU before the suspended paint finishes.
            if(pending&&cpu.pc===0x300&&caller===ram[22]+256*ram[23]){
                if(ram[24]){
                    for(const {start,data,original,save} of pending){
                        assert.deepEqual(ram.subarray(start,start+data.length),data,'native pixels');
                        assert.deepEqual(ram.subarray(save,save+data.length),original,'native backup');
                    }
                    verified++;
                }
                pending=null;
            }
            if(cpu.pc===0xee00 && ram[0x22]+256*ram[0x23]===0xee00)covers++;
            if(cpu.pc===0xf100)rows++;
            ++hsync;
            ++vsync;
            if(before&~cpu.out&HSYNC){
                if(n>-200)assert.equal(hsync,200,name+' line');
                hsync=0;
            }
            if(before&~cpu.out&VSYNC){
                if(n>-200)assert.equal(vsync,104200,name+' refresh');
                vsync=0;
                break;
            }
        }
        assert.equal(vsync,0,'missing VSYNC');
    }
    const z=symbols.soundZp;
    assert.equal(ram[z+13],expected,name+' ROM path');
    assert.equal(ram[z+14],expected&4,name+' pacing');
    assert.ok(ram[symbols.draws]>0&&ram[symbols.px]>72,name+' gameplay');
    assert.equal(paints>0,expected===6,name+' paint');
    assert.equal(covers>0,expected===6,name+' cover');
    assert.equal(rows>0,!!(expected&2),name+' map');
    assert.equal(verified>0,expected===6,name+' native results');
    assert.equal(moves>0,name==='flight',name+' native replacement');
    if(name==='stock')portablePixels(cpu);
    console.log(name, {paints,verified,covers,rows,moves});
}
run('stock',stock,0);
run('flight',flight,6);
for(const [name,addr] of [['revision',0x9f6],['different art',0x9f9]]){
    const incompatible=Buffer.from(flight);
    incompatible[2*addr+1]^=4;
    run(name,incompatible,0);
}
if(process.argv[2])run('Compact',readFileSync(process.argv[2]),255);
// An ABI 2 ROM still provides native paint, never SYS_FlightMove.
const previous=process.argv[3]?readFileSync(process.argv[3]):Buffer.from(flight);
if(!process.argv[3])previous[2*0x9f6+1]=2;
assert.equal(previous[2*0x9f6+1],2);
run('previous',previous,6);

// The standard build keeps the same layout, even on a Flight board.
const portable=readFileSync(new URL('aleste-1-standard.gt1',root));
const portableMap=JSON.parse(readFileSync(new URL('aleste-1-standard.gt1.map.json',root)));
assert.equal(createHash('sha256').update(portable).digest('hex'),portableMap.sha256);
assert.notEqual(portableMap.sha256,map.sha256);
assert.deepEqual(portableMap.fragments,map.fragments);
run('standard on stock',stock,0,portable);
run('standard on Flight',flight,0,portable);
