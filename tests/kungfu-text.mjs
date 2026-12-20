// Exercise both manual title selections from a cold boot. A torn label
// can consist entirely of internally consistent scanlines.
import assert from 'node:assert/strict';
import {readFileSync as read} from 'node:fs';
import {Gigatron} from '../emulator/runjs/resources/gigatron.js';
import {findSysExec,loadGt1} from '../emulator/runjs/resources/gt1.js';
import {probe} from './kungfu-raster.mjs';

const rom=read('../../../build/emulator/resources/gigatron.rom');
const title=read('build/kungfu/title.gtpixels');
const cell=(pic,x,y,w)=>Buffer.concat(Array.from({length:5},(_,i)=>
 pic.subarray((y+i)*160+x,(y+i)*160+x+w)));
const mask=rows=>Buffer.from([...rows.join('')].map(c=>c==='#'?63:0));
const two=mask(['###.','..#.','###.','#...','###.']);
const letterR=mask(['###.','#.#.','###.','##..','#.#.']);
assert.deepEqual(cell(title,96,82,4),two,'LEVEL 2 digit');
for(const mode of [1,2])for(const selection of [0,1]){
 const binary='build/kungfu-m'+mode+'.gt1';
 const gt=read(binary);
 const vars=Object.fromEntries(JSON.parse(read(binary+'.map.json')).fragments.map(v=>[v.name,v.start]));
 const cpu=new Gigatron({ramAddressWidth:17});
 cpu.ram.fill(0);
 for(let i=0;i<cpu.rom.length;i++)cpu.rom[i]=rom.readUInt16BE(i*2);
 const exec=findSysExec(cpu);
 let boots=0;
 for(let i=0;i<cpu.hz&&boots<2;i++){
  cpu.tick();
  if(cpu.pc===0xaf||cpu.nextpc===exec)boots++;
 }
 assert.equal(boots,2);
 loadGt1(cpu,new DataView(gt.buffer,gt.byteOffset,gt.byteLength));
 const y=72+selection*10,expected=cell(title,72,y,28);
 let blank=false,restores=0,hud=0;
 probe(cpu,vars,mode,{
  diff(f){if(f>2)assert.fail('inconsistent lit lines at '+f);},
  show(f,pic){
   if(pic.subarray(13*160,22*160).equals(title.subarray(13*160,22*160))){
    const text=cell(pic,72,y,28);
    if(!text.some(Boolean))blank=true;
    else{
     assert(text.equals(expected),'partial LEVEL '+(selection+1)+' at refresh '+f);
     if(blank)restores++;
     blank=false;
    }
   }
   if(pic[96*160+16]){
    assert.deepEqual(cell(pic,40,17,4),letterR,'R in SCORE at '+f);
    hud++;
   }
  }
 });
 for(let f=0;f<310;f++){
  const key=selection&&f>=40&&f<44?4:f>=56&&f<60?16:0;
  cpu.inReg=255^key;
  for(let tick=0;tick<104200;tick++)cpu.tick();
 }
 // The bonus panel uses a column font, while the HUD blits a tiled
 // digit atlas. Both must agree after the GT1 has actually loaded.
 for(const c of '0123456789R'){
  const offset=vars.menuFont+3*(c.charCodeAt(0)-32);
  for(let row=0;row<5;row++)for(let col=0;col<3;col++){
   const expected=c==='R'?letterR[row*4+col]:cpu.ram[0x08fa+256*(5*Number(c)+row)+col];
   const ink=cpu.ram[offset+col]&(128>>row);
   assert.equal(ink?63:0,expected,'menu glyph '+c+' at '+col+','+row);
  }
 }
 assert.equal(restores,5);
 assert(hud>=12,'missing arena');
 console.log('Mode',mode,'LEVEL',selection+1,restores,'complete restores,',hud,'HUD frames');
}
