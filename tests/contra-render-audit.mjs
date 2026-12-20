// Read-only counterfactuals for the local 128k7s8 emulator. Attach only
// during gameplay. Never write a predicted pixel back to the machine.
import assert from 'node:assert/strict';

export function auditDrawing(cpu,names,ptr,artCode){
    const r=cpu.ram,word=p=>r[p]+256*r[p+1],signed=p=>(word(p)<<16)>>16;
    const [iso,rebuild,compose,mask,paint,pics,under,ox,oy,ow,oh,dirty,cam]=
        ['isolated','rebuild','compose','masked','paint','pics','under',
         'oldX','oldY','oldW','oldH','dirtyActors','camera'].map(ptr);
    const image=new Map();
    for(let i=0;i<146;i++){
        const src=word(pics+i*2);
        if(src>=32768&&!image.has(src))image.set(src,i);
    }
    // Bucket events by the same scan-end markers as the demo profiler.
    const totals={all:{},blast:{},crossing:{}};
    let events=[],prev=-1,query=null;
    let atlasDue=0,maskDue=0;
    function count(key,n=1){
        // An observed rebuild or mask can still be transferring at the
        // gate. The final assertions need the entire in-flight draw.
        if(key.startsWith('area.'))atlasDue+=n;
        if(key==='actor.atlasBytes')atlasDue-=n;
        if(key==='generic.pixels')maskDue+=n;
        if(key==='generic.copyBytes')maskDue-=n;
        events.push([key,n]);
    }
    const drawClouds=ptr('draw_clouds'),smoke=ptr('paint_smoke'),origin=ptr('origin');
    const plume=ptr('plume'),offsets=ptr('cloudOffset'),start=ptr('started'),logic=ptr('logicFrame');
    const commit=ptr('commit'),layers=new Map(),transitions=new Set();
    const writeTile=ptr('write_tile'),edits=new Map();
    const bridgeBase=ptr('bridge_base');
    let previousMask=0,cloud,publication,commitOwner;
    // A transparent sentinel distinguishes holes from opaque black.
    // Derive hypothetical copy bounds from the original run lists only.
    function layer(mask){
        if(layers.has(mask))return layers.get(mask);
        const pixels=new Uint8Array(32*24).fill(255);
        for(let i=0;i<4;i++){
            const cel=(mask>>(2*i))&3;
            if(!cel)continue;
            const at=word(offsets+2*(4*i+cel));
            for(let p=32768+word(pics+2*[0,108,120,107][cel]);r[p+2];p+=3+r[p+2]){
                const q=at+word(p),x=q&255,y=q>>8,n=r[p+2];
                assert(x+n<=32&&y<24);
                pixels.set(r.subarray(p+3,p+3+n),32*y+x);
            }
        }
        layers.set(mask,pixels);
        return pixels;
    }
    function predictSmoke(src,dst,w,h){
        const {from,to,base,cold}=publication;
        const area=w*h;
        count('smoke.bytes',area);
        if(cold){count('smoke.full');count('smoke.fullBytes',area);return;}
        transitions.add(from*256+to);
        const a=layer(from),b=layer(to),x0=(src-base)&255,y0=(src-base)>>8;
        assert(x0+w<=32&&y0>=0&&y0+h<=24);
        let l=w,t=h,right=0,bottom=0;
        for(let y=0;y<h;y++)for(let x=0;x<w;x++){
            const i=(y+y0)*32+x+x0;
            if(a[i]===b[i])continue;
            l=Math.min(l,x);t=Math.min(t,y);
            right=Math.max(right,x+1);bottom=Math.max(bottom,y+1);
        }
        // Simulate a conservative fallback when the old companion could
        // have covered part of the rectangle. Wrap in the physical page.
        const mx=(16+word(ox+8))&255,my=r[oy+4]+8;
        const xHit=(((dst&255)-mx)&255)<r[ow+4]||((mx-(dst&255))&255)<w;
        const mateHit=r[ow+4]&&xHit&&my<(dst>>8)+h&&my+r[oh+4]>(dst>>8);
        let missed=0;
        for(let y=0;y<h;y++)for(let x=0;x<w;x++)
            if((x<l||x>=right||y<t||y>=bottom)&&r[ring(src,x,y)]!==r[ring(dst,x,y)])missed++;
        count('smoke.tested');count('smoke.testedBytes',area);
        count('smoke.predictedBytes',right?(right-l)*(bottom-t):0);
        count('smoke.missed',missed);
        count('smoke.failed',+!!missed);
        if(!mateHit){
            count('smoke.guarded',1);
            count('smoke.guardedSaved',area-(right?(right-l)*(bottom-t):0));
            count('smoke.guardedMissed',missed);
        }
    }
    const ring=(p,x,y)=>((p&0xff00)+256*y)|((p+x)&255);
    function atlas(x,y,tile=r[0x14200+(x>>4)*7+(y>>4)]){
        const q=0x14500+8*tile+((x&8)>>2)+((y&8)>>1);
        return r[32768+word(q)+(x&7)+(y&7)*256];
    }
    // Test a more precise replacement for the global dirty flag.
    // The comparison happens after clip_shots and before rebuild.
    function checkActor(pc){
        assert(query,'no isolation test for actor');
        const {l,t,b,right,k,dirtyBefore,overlap}=query;
        query=null;
        const w=right-l,h=b-t;
        const cold=!r[ow+k],clipped=l<word(cam)||right>word(cam)+128;
        const why=overlap?'overlap':cold?'cold':clipped?'clipped':dirtyBefore?'dirtyOnly':'clean';
        const local=!!artCode&&why==='dirtyOnly'&&dirtyBefore===1;
        assert.equal(pc===compose,why==='clean'||local,'actor dispatch '+JSON.stringify({why,k,l,t,right,b}));
        count('actor.'+why);
        if(pc===compose&&!local)return;
        if(!local){
            assert.deepEqual([signed(160),signed(162),word(164),word(166)],[l,t-8,w,h]);
            count('rebuilt.slot'+k);
            count('area.'+why,w*h);
        }
        if(why!=='dirtyOnly')return;
        const x0=signed(ox+k*2),y0=r[oy+k],backup=32768+word(under+k*2);
        assert(t>=8&&b<=120&&l>=0&&right<=1664);
        let stale=0,savedBad=0,priorTile=0;
        for(let y=t;y<b;y++)for(let x=l;x<right;x++){
            const dx=x-x0,dy=y-y0;
            const saved=dx>=0&&dy>=0&&dx<r[ow+k]&&dy<r[oh+k];
            const predicted=saved?r[backup+dy*256+dx]:r[ring(16,x,y+8)];
            if(predicted!==atlas(x,y-8)){
                stale++;if(saved)savedBad++;
                const old=edits.get((x>>4)*7+((y-8)>>4));
                if(old!==undefined&&atlas(x,y-8,old)===predicted)priorTile++;
            }
        }
        if(local){
            assert.equal(stale,0,'stale optimized underlay '+JSON.stringify({k,l,t,w,h,camera:word(cam)}));
            count('reuse.actual');count('reuse.actualArea',w*h);
        }
        count(stale?'reuse.unsafe':'reuse.match');
        count(stale?'reuse.unsafeArea':'reuse.matchArea',w*h);
        count('reuse.badPixels',stale);
        count('reuse.flag'+dirtyBefore+(stale?'.fail':'.match'));
        count('reuse.slot'+k+(stale?'.fail':'.match'));
        if(stale)console.log('stale',JSON.stringify({camera:word(cam),k,l,t,w,h,dirtyBefore,stale,savedBad,priorTile}));
    }
    function observe(pc){
        if(prev===pc)return;
        prev=pc;
        if(pc===writeTile){
            const index=word(160);
            edits.set(index,r[0x14200+index]);
        }else if(pc===drawClouds){
            const age=(r[logic]-r[start])&255;
            publication=null;
            cloud={from:previousMask,to:age<60?r[plume+age]:0,
                cold:!!r[dirty]||!r[ow+2]||signed(ox+4)!==word(origin)-8};
        }else if(pc===bridgeBase&&names[word(26)]==='draw_clouds'){
            cloud.old={x:signed(160),left:r[164],skip:r[165],w:word(166)};
        }else if(pc===smoke){
            publication={...cloud,base:word(160)};
            previousMask=cloud.to;
        }else if(pc===commit){
            commitOwner=names[word(26)];
        }else if(pc===iso&&names[word(26)]==='actor'){
            const l=signed(160),t=signed(162),right=signed(164),b=signed(166),k=word(168);
            assert(!query&&k<7&&right>l&&b>t);
            let overlap=false;
            for(let i=0;i<7;i++)if(i!==k&&r[ow+i]){
                const x=signed(ox+i*2),y=r[oy+i];
                if(x<right&&x+r[ow+i]>l&&y<b&&y+r[oh+i]>t){
                    count('overlap.'+k+'x'+i);
                    overlap=true;
                }
            }
            query={l,t,right,b,k,overlap,dirtyBefore:r[dirty]};
        }else if((pc===rebuild||pc===compose)&&names[word(26)]==='actor'){
            checkActor(pc);
        }else if(pc===paint){
            count('paint.calls');
        }else if(pc===mask){
            const src=word(162),id=image.get(src);
            assert(id!==undefined);
            if(artCode?.[id]){count('banked.calls');count('banked.'+id);return;}
            count('generic.calls');
            count('pose.'+id);
            // Count maximal opaque runs. A six-wide strip must fit the
            // mask completely. Single-row coverage is an upper bound.
            let runs=0,pixels=0,six=0;
            for(let p=32768+src;r[p+2];p+=3+r[p+2]){
                const n=r[p+2];
                runs++;pixels+=n;six+=n-n%6;
                assert(runs<512);
            }
            count('generic.runs',runs);
            count('generic.pixels',pixels);
            count('generic.six',six);
            count('runs.'+id,runs);
        }
    }
    // Compare the source and destination of a publication BLIT before
    // dispatch. Count a single bounding box, one span per changed row,
    // and the theoretical exact set of changed pixels independently.
    function measure(key,src,dst,w,h){
        let l=w,t=h,right=0,b=0,changed=0,spans=0,rows=0,runs=0;
        for(let y=0;y<h;y++){
            let start=w,end=0,last=false;
            for(let x=0;x<w;x++){
                const diff=r[ring(src,x,y)]!==r[ring(dst,x,y)];
                if(diff){
                    if(!last)runs++;
                    start=Math.min(start,x);end=x+1;changed++;
                }
                last=diff;
            }
            if(end){
                rows++;spans+=end-start;t=Math.min(t,y);b=y+1;
                l=Math.min(l,start);right=Math.max(right,end);
            }
        }
        const box=changed?(b-t)*(right-l):0;
        assert(changed<=spans&&spans<=box&&box<=w*h);
        for(const [field,value] of Object.entries({calls:1,bytes:w*h,box,spans,rows,runs,changed,empty:+!changed}))
            count(key+'.'+field,value);
    }
    function transfer({owner,caller,code,bytes},n){
        const src=word(0x8a),dst=word(0x88),w=n&255,h=n>>8;
        if(code===0x4a&&(owner==='edge'||owner==='stream')){
            assert.equal(w,1);
            assert.equal(src&255,0);
            let first=h,last=0,nonzero=0;
            for(let j=0;j<h;j++)if(r[dst+j*256]){
                first=Math.min(first,j);last=j+1;nonzero++;
            }
            count(owner+'.clears');count(owner+'.cleared',h);
            count(owner+'.nonzero',nonzero);
            count(owner+'.extent',last?last-first:0);
            count(owner+'.zero',+!nonzero);
            if(owner==='edge'){
                if(h===52&&r[11]===10){
                    assert.equal(dst>>8,16);
                    assert.equal(((dst-r[0x111]-16)&255)>=254,true);
                    count('legacy.top');
                    return;
                }
                if(h===112&&r[11]===251){
                    count('incoming.clears');
                    assert.equal(dst>>8,16);
                    assert(((dst-16-r[0x111])&255)>=128);
                    return;
                }
                if(artCode){
                    assert([32,64,96].includes(h));
                    for(let y=h;y<96;y++)
                        assert.equal(r[dst+256*y],0,'exposed scratch column '+[word(cam),dst,h,y]);
                }
                count('scratch.rows'+h);
                count('scratch.bottom'+h,last);
                count('scratch.short'+h,+(last<=24));
            }
        }
        if(code===0xcb&&owner==='masked'){
            count('generic.copyCalls');count('generic.copyBytes',bytes);
        }
        if(code!==0x48)return;
        if(owner==='publish_plume'){
            // Check the complete uncropped rectangle against the pre-BLIT
            // screen. The assembler must avoid both actors, including P2.
            const {base,old:{x,left,skip,w:width}}=publication;
            const dx=(src-base)&255,dy=(src-base)>>8;
            assert(dx>=left&&dy>=skip&&dx+w<=left+width&&dy+h<=24);
            assert.equal(dst,ring(16,x+dx,56+dy));
            assert(x>=word(cam)&&x+32<=word(cam)+128);
            for(const k of [4,5])if(r[ow+k]){
                const xx=signed(ox+2*k),yy=r[oy+k];
                assert(xx>=x+32||xx+r[ow+k]<=x||yy>=72||yy+r[oh+k]<=48);
            }
            let omitted=0;
            for(let j=skip;j<24;j++)for(let i=left;i<left+width;i++){
                if(i>=dx&&i<dx+w&&j>=dy&&j<dy+h)continue;
                assert.equal(r[base+j*256+i],r[ring(16,x+i,56+j)],'smoke pixel '+[word(cam),x,i,j]);
                omitted++;
            }
            count('crop.actual');count('crop.omitted',omitted);
            count('smoke.bytes',bytes);
            measure('commit',src,dst,w,h);
        }
        if(owner==='rebuild'&&caller==='actor')count('actor.atlasBytes',bytes);
        let key;
        if((owner==='stream'||owner==='edge')&&src<32768)key='scroll';
        else if(owner==='present')key='stationary';
        else if(owner==='vram_copy'&&caller==='commit')key='commit';
        else if(owner==='vram_copy'&&caller==='actor')key='direct';
        if(key){
            assert(w&&h&&dst<32768&&src<32768);
            measure(key,src,dst,w,h);
            if(key==='commit'){
                count('commit.by.'+commitOwner,bytes);
                if(commitOwner==='draw_clouds'&&publication)predictSmoke(src,dst,w,h);
            }
        }
    }
    function endScan(camera,clouds,finish){
        function record(s){for(const [k,v] of events)s[k]=(s[k]??0)+v;}
        record(totals.all);
        if(clouds)record(totals.blast);
        if(camera>=1161&&camera<1175)record(totals.crossing);
        events=[];
        if(finish){
            const a=totals.all;
            a['smoke.transitions']=transitions.size;
            assert(!query&&a['actor.clean']>0);
            if(artCode){
                assert(a['banked.calls']>0,'no banked poses reached');
                assert(a['reuse.actual']>0,'no local underlay reuse checked');
                assert(a['crop.actual']>0&&a['crop.omitted']>0,'no smoke omissions checked');
            }
            assert.equal(a['generic.pixels'],a['generic.copyBytes']);
            assert.equal(a['actor.atlasBytes'],Object.keys(a).filter(k=>k.startsWith('area.')).reduce((sum,k)=>sum+a[k],0));
            for(const [name,s] of Object.entries(totals))console.log('drawing',name,JSON.stringify(s));
        }
    }
    function nativeRuns(bytes){
        count('generic.nativeCalls');
        count('generic.copyBytes',bytes);
    }
    return {observe,transfer,nativeRuns,endScan,pending:()=>!!query||atlasDue!==0||maskDue!==0};
}
