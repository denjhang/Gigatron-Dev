// Cold boot through the jsSMS web emulator's interpreter. Pin the source
// tree before running it and record every actual sprite pattern, not just SAT IDs.
import {createHash} from 'node:crypto';
import assert from 'node:assert/strict';
import {readFileSync, writeFileSync} from 'node:fs';
import {execFileSync} from 'node:child_process';
import vm from 'node:vm';
import {fileURLToPath} from 'node:url';

const dir=fileURLToPath(new URL('../../build/aleste-sms/',import.meta.url));
const git=(...a)=>execFileSync('git',['-C',dir+'jsSMS',...a],{encoding:'utf8'}).trim();
assert.equal(git('rev-parse','HEAD'),'5a85c08296ae404ef472158d43a5be5a421b95c0');
assert.equal(git('status','--porcelain','--','src'),'');
const context=vm.createContext(vm.constants.DONT_CONTEXTIFY);
context.window=context;context.console=console;context.navigator={userAgent:'Node.js'};
for(const f of ['setup','sms','utils','vdp','psg','ports','keyboard','z80','node/ui']){
    vm.runInContext(readFileSync(dir+'jsSMS/src/'+f+'.js','utf8'),context,{filename:f+'.js'});
}
const {JSSMS}=context;
JSSMS.prototype.soundEnabled=false;
const cart=execFileSync('python',['-I','-c',"import sys;sys.path.insert(0,'games/aleste-1');import sms;sys.stdout.buffer.write(sms.cartridge())"]);
const sms = new JSSMS({ui:JSSMS.NodeUI, ENABLE_COMPILER:false});
sms.readRomDirectly(cart.toString('latin1'),'PowerStrike.sms');
sms.reset();

const rows=[],flames=[];
const {vdp}=sms;
for(let f=0;f<=689;++f){
    const key=(f%90<6 ? 16 : 0) | (f>=550 && f<580 ? 4 : f>=594 && f<650 ? 8 : 0);
    sms.keyboard.controller1=255^key;
    sms.cpu.frame();
    const v=vdp.VRAM, sat=vdp.sat, sprites=[];
    for(let i=0;i<64 && v[sat+i]!==208;i++){
        const a=sat+128+2*i;
        sprites.push([v[a],v[sat+i]+1,v[a+1]+((vdp.vdpreg[6]&4)<<6)]);
    }
    if(f>=131 && f<=179){
        const digest=bytes=>createHash('sha256').update(bytes).digest('hex');
        flames.push([digest(v),digest(Buffer.from(vdp.display).subarray(24*1024,56*1024))]);
    }
    const pilot=sprites.filter(([x,y,id])=>y===153 && (id===20 || id===22));
    let digest;
    if(f>=545){
        assert.equal(pilot.length,2,'player SAT pair at '+f);
        assert.equal(pilot[1][0],pilot[0][0]+8);
        digest=createHash('sha256').update(v.subarray(20*32,24*32)).update(vdp.CRAM.subarray(48)).digest('hex');
    }
    rows.push({f,key,sprites,digest});
    if([149,449,545,555,561,579,585,593,599,605,629,650,661].includes(f)){
        writeFileSync(dir+'frame'+f+'.rgba',Buffer.from(vdp.display));
        writeFileSync(dir+'frame'+f+'.vram',Buffer.from(v));
        writeFileSync(dir+'frame'+f+'.pal',Buffer.from(vdp.CRAM));

    }
}
// The title is palette animation, with six steps and four distinct images.
assert.equal(new Set(flames.map(([v])=>v)).size,1);
const cycle=flames.map(([,img])=>img);
assert.equal(new Set(cycle).size,4);
for(let i=0;i<cycle.length;i++)assert.equal(cycle[i],cycle[[0,8,0,24,32,24,0][i>>3]]);
const pilotX=f=>rows[f].sprites.find(([,y,id])=>y===153 && id===20)[0];
for(const [start,stop,sign] of [[550,580,-1],[594,650,1]]){
    for(let f=start;f<stop;f++)assert.ok([2,3].includes(sign*(pilotX(f+1)-pilotX(f))));
}
console.log('SMS flame palette: 8 frames per step, 48 frames per cycle. Pilot: 86 consecutive 2/3px steps.');
assert.equal(new Set(rows.slice(545).map(r=>r.digest)).size,1);
console.log('145 frames: left, neutral, right. SAT 20/22, same sprite bytes and palette.');
writeFileSync(dir+'poses.json', JSON.stringify(rows));
