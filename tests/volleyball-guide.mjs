// Read the actual score lights and verify the guide layers at every completed
// exhibition update. Let it loop untouched, then take over and press real keys.
import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import {cpu,v,vars,r,dir,screen} from './volleyball-boot.mjs';

const shapes=JSON.parse(readFileSync(dir+'shapes.json'));
const background=readFileSync(dir+'court.pixels');
const lamps=[[1,14,110,63],[2,8,110,63],[4,11,113,63],[8,11,107,63],
             [128,23,109,31],[64,33,109,61]];
const word=(name,i=0)=>v(name,i*2)+v(name,i*2+1)*256;
const at=(x,y)=>x+256*(y+8);
function lights(){
    let keys=0;
    for(const [bit,x,y,on] of lamps){
        const c=r[at(x,y)], size=bit>=64?3:2;
        assert(c===21||c===on,'invalid light '+bit+' color '+c);
        if(c===on)keys|=bit;
        for(let j=0;j<size;j++)for(let i=0;i<size;i++)
            assert.equal(r[at(x+i,y+j)],c);
    }
    return keys;
}
function checkLayers(){
    const expected=Buffer.from(background);
    function draw(pos,id){
        if(!pos)return;
        const base=(pos>>8)-8;
        shapes[id].forEach((row,y)=>row.forEach((c,x)=>{
            if(c!==24)expected[(base+y)*160+(pos&255)+x]=c;
        }));
    }
    for(let i=0;i<8;i++)draw(word('old',i),v('pose',i));
    for(let i=0;i<4;i++)draw(word('small',i),19-i);
    assert(screen().subarray(25*160,95*160).equals(expected.subarray(25*160,95*160)),
        'guide or sprite trail at step '+steps);
}

let stamp=0,steps=0,selected=0,bits=0,passes=0,spikes=0,serves=0,previous=0;
let lastScene=0,round=0,loops=0,started=0,frame=0,active=0,cycleSteps=0;
const cycles=process.argv.includes('--long')?5:2;
for(let scan=0;scan<(400+cycles*1950)*521;scan++){
    for(let i=0;i<200;i++)cpu.tick();
    if(steps && scan%521===0){
        assert.notEqual(v('scene'),2,'recorded replay replaced the guide');
        assert(v('exhibition'),'unexpected end of the live loop');
        lights();
    }
    if(r[vars.stamp]===stamp)continue;
    stamp=r[vars.stamp];
    const scene=v('scene');
    if(!v('exhibition'))continue;
    if(scene===3 && lastScene!==3){
        if(round===3){
            assert.equal(v('exhibition'),1);
            assert.equal(v('points')+v('points',1)+v('server'),0);
            const fps=cycleSteps*60*521/active;
            console.log({cycle:loops+1,fps,refreshes:(scan-started)/521});
            assert(fps>29.5);
            assert.equal(bits,207);
            if(++loops===cycles)break;
            active=cycleSteps=bits=0;
        }
        round=v('exhibition');
        if(round===1)started=scan;
    }
    const keys=lights();
    assert.equal(keys,v('shownKeys'));
    assert.notEqual(keys&192,192);
    assert.notEqual(keys&3,3);
    assert.notEqual(keys&12,12);
    bits|=keys;
    if(scene===5)assert.equal(keys,0);
    if(scene===4){
        if(lastScene===4){active+=scan-frame;cycleSteps++;}
        frame=scan;
        steps++;
        const left=!v('side'),age=v('age');
        if(left)selected++;
        assert.equal(word('small',0),left?at(v('tx')-2,v('ty')-1):0);
        assert.equal(word('small',1),left?word('old',v('receiver'))-1021:0);
        if(age===0 && v('hitter')<4){
            const key=lastScene===3||v('touches')?128:64;
            assert.equal(previous&192,key,'missing preview before contact');
            assert.equal(keys&192,key,'wrong light at contact');
            if(lastScene===3)serves++;
            else if(v('touches'))passes++;
            else if(v('flight')===12)spikes++;
        }
        if(age===0 && v('hitter')>=4)assert.equal(keys,0,'CPU lit a player key');
        if(!left && (v('hitter')>=4 || age>5))assert.equal(keys,0);
        checkLayers();
    }
    previous=keys;
    lastScene=scene;
}
console.log({steps,selected,serves,passes,spikes,bits});
assert(loops===cycles && steps>550*cycles && selected>200*cycles);
assert.equal(bits,207);
assert.equal(serves,2*cycles);
assert(passes>0 && spikes>0);

// After Start, only the score and the lights may change in the scoreboard.
function panel(){
    const pixels=[];
    for(let y=100;y<=114;y++)for(let x=5;x<=154;x++){
        if(x>40&&x<119)continue;
        if(lamps.some(([bit,l,t])=>x>=l&&y>=t&&x<l+(bit>=64?3:2)&&y<t+(bit>=64?3:2)))continue;
        pixels.push(r[at(x,y)]);
    }
    return pixels;
}
const initial=panel();
function hold(mask,frames){
    cpu.inReg=255^mask;
    for(let n=0;n<frames*104200;n++)cpu.tick();
}
hold(16,2);
hold(0,55);
assert.equal(v('exhibition'),0);
assert.equal(v('scene'),3);
assert.deepEqual(panel(),initial);
for(const key of [1,2,4,8,0,128,0,64,0]){
    hold(key,8);
    assert.equal(lights(),key);
    assert.deepEqual(panel(),initial);
}
console.log('Unchanged panel and six live inputs verified');
