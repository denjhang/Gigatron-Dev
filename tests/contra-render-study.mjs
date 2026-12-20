// Read-only probe for 128k7s8 and its pinned lab variants. Attach after the
// stage initializes and detach at the gate. No writes to simulated RAM.
import assert from 'node:assert/strict';

export function traceTransfers(cpu,names,audit,artCode){
    const r=cpu.ram,word=p=>r[p]+256*r[p+1],tick=cpu.tick;
    // Core/dev.asm.py lines 7676-7685 and 7852-7874, 128k7s8.lst.
    const op={0x48:'BLIT',0x4a:'FILL',0xcb:'COPY',0xcf:'COPYN'};
    const sections=new Map();
    const programEnd=names.findLastIndex(name=>name!==undefined)+1;
    const samples=new Map();
    // Match the two videoY polling loops after relocation. Thresholds
    // vary by video mode. Verify the branch back to the LD videoY.
    const owners=names.slice();
    const leafNames=[];
    for(const [id,{start,end}] of Object.entries(artCode??{})){
        leafNames.length=Math.max(leafNames.length,end);
        leafNames.fill('art'+id,start,end);
    }
    function polling(owner,pattern){
        const p=names.findIndex((n,i)=>n===owner&&pattern.every((b,k)=>b===null||r[i+k]===b));
        assert(p>=0,owner+' polling loop missing');
        assert.equal(r[p+pattern.length-1],(p-2)&255);
        owners.fill(owner+'.poll',p,p+pattern.length);
    }
    polling('edge',[0x1a,9,0xe6,null,0x35,0x50,null,0xe6,null,0x35,0x53,null]);
    polling('stream',[0x1a,9,0x82,1,0x35,0x72,null,0x1a,9,0xe6,null,0x35,0x50,null,0xe6,null,0x35,0x50,null]);
    let minSP=65536;
    // Count native PCs inside each transfer body. These exclude the
    // vCPU dispatcher, scheduling between slices and VGA scanout.
    const bodies=['copy','fill','blit'],clocks=new Uint32Array(3);
    // Count actual bank changes at ExpanderControl, excluding the
    // controller's temporary writes during scanout.
    let scan=[],patch=null,banks=[],lastVisit=null;
    let time=0;
    function switched(){
        const owner=names[word(22)],caller=names[word(26)];
        const key=owner==='rect_copy'?owner+'/'+caller:owner;
        const bank=cpu.bank;
        if(bank===0x18000){
            banks.push({key,prev:lastVisit?.key,gap:time-(lastVisit?.end??0)});
        }else if(bank===0)lastVisit={key,end:time};
    }
    const widthCounts=new Map();
    // The pinned upstream application set extends two pages further.
    // A stock image jumps to page $23 and has no extension states.
    const labPage=cpu.rom[0x1748]&255;
    const labStart=labPage<<8;
    const labEnd=labStart+(labPage===0xea||labPage===0xec?0x300:0);
    let strip=null,stripPixels=0;
    function checkStrip(pc){
        if(pc===0xf600){
            assert.equal(strip,null);
            assert.equal(cpu.bank,0x18000);
            const from=word(160)-0xc200,base=word(164),rows=16*r[168],width=r[24];
            const world=((base&255)-16)&255;
            assert(from>=0&&from<728&&from%7===0&&rows===112);
            assert.equal(((from/7)*16)&255,world&240);
            assert((width===1||width===2)&&(world&7)+width<=8);
            const expected=[];
            for(let y=0;y<rows;y++){
                const id=r[0x14200+from+(y>>4)];
                const q=0x14500+8*id+((world&8)>>2)+((y&8)>>1);
                const p=32768+word(q)+256*(y&7)+(world&7);
                for(let x=0;x<width;x++)
                    expected.push([(base&0xff00)+y*256+((base+x)&255),r[p+x]]);
            }
            strip=expected;
        }else if(strip&&pc===0x307){
            // vIRQ may run between tile states while the strip is incomplete.
            if(names[word(22)]==='music_irq')return;
            assert.equal(r[168],0);
            for(const [p,v] of strip)if(r[p]!==v)
                assert.fail(JSON.stringify({p,actual:r[p],expected:v,vpc:word(22),owner:names[word(22)],remaining:r[168],ac:word(24),regs:[...r.slice(160,170)]}));
            stripPixels+=strip.length;
            strip=null;
        }
    }
    let spans;
    function checkRuns(pc){
        if(pc===0xfa00){
            assert.equal(cpu.bank,0x18000);
            assert(!spans);
            const dst=word(160);
            spans=[];
            for(let p=32768+word(162);r[p+2];p+=3+r[p+2]){
                assert((p&255)!==255&&spans.length<1024);
                const start=dst+word(p);
                for(let i=0;i<r[p+2];i++)spans.push([start+i,r[p+3+i]]);
            }
        }else if(names[word(22)]!=='music_irq'){
            for(const [addr,color] of spans)assert.equal(r[addr],color,'native span '+addr);
            audit?.nativeRuns(spans.length);
            spans=null;
        }
    }
    let activeBlit;
    function transfer(code){
        const pc=word(22),n=word(24);
        const owner=pc>=32768&&cpu.bank===0x18000?leafNames[pc]:names[pc];
        assert.equal(cpu.readMem(pc),0x35);
        assert.equal(cpu.readMem(pc+1),code);
        const wh=code===0x48||code===0x4a;
        const bytes=wh?(n&255)*(n>>8):code===0xcf?cpu.readMem(pc+2):Math.min(n,256);
        const caller=names[word(26)];
        const event={owner,code,bytes,caller};
        if(code===0x48){
            const w=n&255;
            if(!widthCounts.has(w))widthCounts.set(w,{calls:0,bytes:0,clocks:0});
            activeBlit=widthCounts.get(w);
            activeBlit.calls++;activeBlit.bytes+=bytes;
        }
        audit?.transfer(event,n);
        scan.push(event);
        if(owner==='stream'&&code===0x48&&word(0x8a)>=0xba18){
            // Player and pickup publication reads scratch below $8000.
            // For incoming scenery R8 has advanced past the current tile.
            const index=word(160)-0xc201,tile=r[0x14200+index];
            const x=(r[0x88]-16)&15,y=r[0x89]-16-(index%7)*16;
            assert(index>=0&&index<728&&x%8+(n&255)<=8);
            assert((y===0||y===8)&&((n>>8)===8||(y===0&&(n>>8)===16)));
            for(let j=0;j<(n>>8);j+=8){
                const q=0x14500+tile*8+((x&8)>>2)+((y+j)>>1);
                assert.equal(word(0x8a)+j*256,word(q)+(x&7),'scroll source disagrees with atlas');
            }
            event.rows=n>>8;
        }
        if((owner!=='compose'&&owner!=='compose_tail')||code!==0x48)return;
        if(!word(164)){
            assert.equal(caller,'move_badge'); // Only the item exchange omits the union.
            return;
        }
        const dst=word(0x88),src=word(0x8a);
        // R8..R15 describe three transfers: copy a screen union,
        // restore the old sprite's underlay, save the new underlay.
        // Both builds restore from the banked underlay here. A fully
        // covered patch skips the screen read in the strip experiment.
        if(src===word(170)){
            assert.equal(patch,null);
            assert.equal(dst,word(166));
            const w=r[164],h=r[165],dx=r[166]-r[160],dy=r[167]-r[161];
            const ow=r[172],oh=r[173];
            assert(dx>=0&&dy>=0&&dx+ow<=w&&dy+oh<=h);
            const predicted=new Uint8Array(w*h);
            const screen=word(162);
            const row=(x,y)=>((screen&0xff00)+y*256)|((screen+x)&255);
            // Model only copying exposed strips, retaining the same
            // saved background. The screen wraps at x=255.
            for(let y=0;y<h;y++)for(let x=0;x<w;x++){
                const saved=x>=dx&&x<dx+ow&&y>=dy&&y<dy+oh;
                predicted[y*w+x]=saved?cpu.readMem(word(170)+(y-dy)*256+x-dx):r[row(x,y)];
            }
            event.strips=Number(dx>0)+Number(dy>0)+Number(dx+ow<w)+Number(dy+oh<h);
            event.covered=ow*oh;
            event.union=w*h;
            patch={dst:word(160),w,h,predicted};
        }else if(dst===word(170)){
            assert(patch);
            assert.equal(src,word(168));
            const {dst:base,w,h,predicted}=patch;
            for(let y=0;y<h;y++)for(let x=0;x<w;x++)
                assert.equal(r[base+y*256+x],predicted[y*w+x],'exposed strip mismatch');
            patch=null;
        }else{
            assert.equal(patch,null);
            event.screenRead=true;
        }
    }
    cpu.tick=function(){
        // A JMP at $1749 executes $174a in its delay slot. Count FILL
        // only on sequential entry, never as a side effect of BLIT.
        const pc=this.pc;
        if(pc===0xf600||strip&&pc===0x307)checkStrip(pc);
        if(pc===0xfa00||spans&&pc===0x307)checkRuns(pc);
        // vPC can briefly equal a function address during a page change.
        // Observe the ROM's actual opcode fetch (Core/dev.asm.py:2036).
        if(audit&&pc===0x307&&(word(22)<32768||this.bank===0))audit.observe(word(22));
        // Sample elapsed time, including the video time charged to a
        // suspended instruction. These are not exclusive CPU cycle counts.
        if(!(time&31)){
            minSP=Math.min(minSP,word(28));
            const at=word(22);
            const name=(at>=32768&&names[word(26)]==='masked'?leafNames[at]:owners[at])??'unmapped';
            samples.set(name,(samples.get(name)??0)+1);
        }
        if((pc>>>8)===0x17&&this.nextpc===pc+1&&op[pc&255])transfer(pc&255);
        // Include the experimental pages, excluding the scheduler
        // prefix on each. Count fallback dispatch in the calling width.
        const labBody=pc>=labStart&&pc<labEnd&&(pc&255)>=10&&(pc&255)<255;
        if((pc>=0x230a&&pc<=0x23f3)||labBody){
            clocks[2]++;
            activeBlit.clocks++;
        }
        else if(pc>=0x224d&&pc<=0x22d2)clocks[1]++;
        else if(pc>=0x180a&&pc<=0x189b)clocks[0]++;
        time++;
        const bank=this.bank;
        tick.call(this);
        if(bank!==this.bank&&pc>=0x0d00&&pc<0x0d30)switched();
    };
    function record(name){
        if(!sections.has(name))sections.set(name,{ops:{},banks:{},adjacent:{},callers:{},bodyClocks:{},blits:{},small:{},screenBytes:0,covered:0,area:0,strips:[0,0,0,0,0]});
        const s=sections.get(name);
        s.stackBytes=Math.min(s.stackBytes??65536,minSP-programEnd);
        s.samples??={};
        for(const [key,n] of samples)s.samples[key]=(s.samples[key]??0)+n;
        for(const {key,prev,gap} of banks){
            s.banks[key]=(s.banks[key]||0)+1;
            if(prev&&gap<12000){
                const pair=prev+'>'+key;
                s.adjacent[pair]=(s.adjacent[pair]||0)+1;
            }
        }
        for(const [i,key] of bodies.entries())s.bodyClocks[key]=(s.bodyClocks[key]||0)+clocks[i];
        for(const {owner,code,bytes,strips,covered,union,screenRead,caller,rows} of scan){
            if(rows){
                s.columns??={8:0,16:0};
                s.columns[rows]++;
            }
            if(owner==='vram_copy'||owner==='rect_copy'){
                const key=owner+'/'+caller;
                const c=s.callers[key]??={calls:0,bytes:0};
                c.calls++;c.bytes+=bytes;
            }
            if(screenRead)s.screenBytes+=bytes;
            const a=s.ops[op[code]]??={calls:0,bytes:0};
            a.calls++;a.bytes+=bytes;
            if(code===0x48)s.blits[owner]=(s.blits[owner]||0)+bytes;
            if(code===0xcf&&bytes<=8)s.small[bytes]=(s.small[bytes]||0)+1;
            if(strips!==undefined){
                s.strips[strips]++;s.covered+=covered;s.area+=union;
            }
        }
    }
    // The gate flag can change midway through an actor update. Keep
    // watching the real CPU until that draw returns, without injecting
    // ticks or extending the timed interval used by the game profiler.
    function endScan(camera,clouds,finish,drawCounter){
        if(finish&&drawCounter!==undefined&&(patch||audit?.pending())){
            const before=r[drawCounter],probe=cpu.tick;
            let remaining=104200*32;
            console.log('Finishing pending draw after timing boundary',names[word(22)]);
            cpu.tick=function(){
                assert(--remaining>0,'unfinished gate draw');
                probe.call(this);
                if(r[drawCounter]!==before)endScan(camera,clouds,true);
            };
            return;
        }
        audit?.endScan(camera,clouds,finish);
        record('all');
        if(clouds)record('blast');
        if(camera>=1161&&camera<1175)record('crossing');
        scan=[];banks=[];clocks.fill(0);samples.clear();minSP=65536;
        if(finish){
            cpu.tick=tick;
            assert.equal(patch,null);
            assert.equal(strip,null);
            if(stripPixels){
                assert.equal(stripPixels,1536*112);
                console.log('Verified native strip pixels',stripPixels);
            }
            assert(sections.get('all').area>0);
            const all=sections.get('all'),widths=[...widthCounts.values()];
            assert.equal(widths.reduce((s,x)=>s+x.clocks,0),all.bodyClocks.blit);
            assert.equal(widths.reduce((s,x)=>s+x.bytes,0),all.ops.BLIT.bytes);
            console.log('BLIT widths',JSON.stringify(Object.fromEntries(widthCounts)));
            for(const [name,s] of sections)console.log('transfers',name,JSON.stringify(s));
        }
    }
    return endScan;
}
