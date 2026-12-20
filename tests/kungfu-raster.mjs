// Read-only 128K7 probe. Classify a transfer by the refresh on which
// each changed pixel will first reach OUT, including all three passes.
export function probe(cpu,vars,mode=1,capture=null){
 const screen=capture?Buffer.alloc(19200):null;
 const r=cpu.ram,word=p=>r[p]+256*r[p+1];
 const store=cpu.storeOp,step=cpu.tick;
 let chainWrites=0,flightSaves=0;
 let fxDue=false,fxTicks=0,fxMiss=0,fxStarts=0,fxBusy=0;
 let time=0,sync=0,frame=0,transfer,tail=0,lastPulse=0;
 const events=[],music=[],irqGaps=[],row=new Uint8Array(160);
 let irqPulse=0,line=-1,col=0,mismatch=0,mixed=0,worst=0,irqs=0,irqMiss=0,enabled=false;
 cpu.storeOp=function(mode,bus,d){
  if(transfer && this.pc>=0x230a && this.pc<=0x23f4 && bus!==1){
   // addr(7) increments X. Read the effective address without touching X.
   const addr=mode===7?(this.y<<8)|this.x:this.addr(mode,d),old=r[addr];
   store.call(this,mode,bus,d);
   if(addr<0x4000||addr>=0x6800||(addr&255)>=160||old===r[addr])return;
   // VSYNC to line 35, four physical passes per logical row, 200
   // clocks per line. A write between the first and third bright
   // passes affects two refreshes even when the other rows are intact.
   const t=time-sync-200*(35+4*((addr>>8)-8))-36-(addr&255);
   const a=frame+Math.floor((t-400)/104200),b=frame+Math.floor(t/104200);
   if(!transfer.n++){
    events.push(transfer);
    transfer.first=[addr,(time-sync)/400,r[9]];
   }
   transfer.last=[addr,(time-sync)/400];
   transfer.lo=Math.min(a,transfer.lo);
   transfer.hi=Math.max(b,transfer.hi);
   transfer.end=r[9];
   return;
  }
  store.call(this,mode,bus,d);
 };
 cpu.tick=function(){
  const pc=this.pc;
  if(pc===0x307){
   const ip=word(22);
   if(ip===vars.effects){
    if(r[vars.ticks+23]===1){fxTicks++;fxDue=false;}
    if(r[vars.ticks+23]===2)fxStarts++;
   }
   if(ip===vars.audio_irq){
    // At interrupt entry the two stream pointers are the words at
    // audioZ+12 and +14. Mode 2 of musicIRQ means the foreground is
    // starting a new sound, so the IRQ leaves those pointers alone.
    if(fxDue)fxMiss++;
    if(r[vars.ticks+23]===2)fxBusy++;
    fxDue=r[vars.ticks+23]===1 && !!(word(vars.ticks+14)||word(vars.ticks+16));
    // The IRQ owns the melody in fights and during victory. Explicitly
    // exclude the silent KO lead-in and the unrelated stage-load clock.
    if(enabled && !irqs)irqMiss++;
    // audio.s allocates musicIRQ just after ticks, effect, audioZ[20], irqTmp.
    enabled=r[vars.ticks+23]!==0;
    if(!enabled)irqPulse=0;
    irqs=0;
   }
   if(ip===vars.pulse0 && time-lastPulse>200){
    if(enabled && !irqs){
     irqs=1;
     if(irqPulse)irqGaps.push(time-irqPulse);
     irqPulse=time;
    }
    music.push({frame,time,gap:time-lastPulse});
    lastPulse=time;
   }
   if(ip===vars.blit || ip===vars.present || ip===vars.walk_copy || ip===vars.fan_copy || ip===vars.chain_copy){
    transfer=null;
    tail=ip;
   }
  }
  if(pc===0x1748 && this.nextpc===pc+1 && !tail && transfer && word(22)!==transfer.pc)transfer=null;
  if(pc===0x1748 && this.nextpc===pc+1 && tail){
   const dst=word(0x88),size=word(24);
   // Exclude five-row digits and the two-row opponent restore at
   // $5400. BLIT has the actual destination and size in T2 and AC.
   if(tail===vars.chain_copy&&dst>=0x5600&&(size>>8)===2)chainWrites++;
   // The airborne compositor saves its background at UNDER. Count
   // both the old 22x15 box and the trimmed 20x14 box for comparisons.
   if(tail===vars.blit&&dst===0x71a0&&(size===0x0f16||size===0x0e14))flightSaves++;
   transfer={pc:word(22),frame,dst,w:size&255,h:size>>8,start:r[9],n:0,lo:Infinity,hi:-Infinity};
   tail=0;
  }
  const prev=this.out;
  step.call(this);
  const fall=prev&~this.out;
  if(fall&128){sync=time;frame++;line=-1;}
  if(fall&64){line++;col=0;}
  if(capture && line>=35 && line<=514 && col>=36 && col<196){
   const pass=(line-35)&3,idx=((line-35)>>2)*160+col-36;
   if(!pass) screen[idx]=this.out&63;
   else if((pass===2 || (mode===1 && pass===1)) && screen[idx]!== (this.out&63))
    capture.diff(frame,idx,screen[idx],this.out&63);
  }
  if(capture && line===514 && col===196)capture.show(frame,screen,time);
  if(line>=259 && line<=418 && col>=36 && col<196){
   const pass=(line-35)&3;
   if(!pass)row[col-36]=this.out&63;
   else if((pass===2 || (mode===1 && pass===1)) && row[col-36]!== (this.out&63)){
    if(!mismatch && process.argv.includes('--log'))console.log('mixed',frame,col-36,(line-35)>>2,...['level','loss','damage','life','state','out','leeX','enemy'].map(n=>r[vars[n]]),word(22).toString(16));
    mismatch++;
   }
  }
  if(line===418 && col===196 && mismatch){
   mixed++;worst=Math.max(worst,mismatch);mismatch=0;
  }
  col++;
  time++;
 };
 return ()=>{
  const splits=events.filter(e=>e.hi!==e.lo);
  const gaps=music.slice(1).map(m=>m.gap);
  return {chainWrites,flightSaves,fxTicks,fxMiss,fxStarts,fxBusy,mixed,worst,irqMiss,intervals:irqGaps.length,uneven:irqGaps.filter(g=>g!==104200).length,
   transfers:events.length,splits:splits.length,examples:splits.slice(0,6),
   pulses:music.length,late:gaps.filter(g=>g>156300).length,max:Math.max(0,...gaps)};
 };
}
