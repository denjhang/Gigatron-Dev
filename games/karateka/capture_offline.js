// Test server only. Offline Web Audio destinations for the stock GT page.
// No AudioContext, speaker, game data, substitute sound or keyboard events.
(() => {
    'use strict';
    // Fail closed if this browser is missing a required offline API.
    window.AudioContext=window.webkitAudioContext=class {
        constructor(){throw Error('No silent offline sink');}
    };
    const id = document.currentScript.dataset.id, pending = {};
    const fast = document.currentScript.dataset.fast==='1';
    // Optional batch capture. A hidden Chromium tab can throttle the
    // two 8ms timers to one callback per minute. Queue their callbacks in
    // registration order on the test clock. The sink still advances by
    // 768 samples per read and applies its normal backpressure.
    const batch=fast && new URLSearchParams(location.search).has("batch");
    let pendingFrames=0;
    if(batch){
        const nativeInterval=window.setInterval.bind(window);
        const nativeClear=window.clearInterval.bind(window);
        const timers=new Map(), channel=new MessageChannel();
        let next=0;
        channel.port1.onmessage=()=>{
            if(!timers.size)return;
            for(const tick of [...timers.values()])tick();
            channel.port2.postMessage(0);
        };
        window.setInterval=(fn,ms,...args)=>{
            if(ms!==8 || typeof fn!=='function')return nativeInterval(fn,ms,...args);
            if(!timers.size)channel.port2.postMessage(0);
            timers.set(--next,()=>fn(...args));
            return next;
        };
        window.clearInterval=n=>{if(!timers.delete(n))nativeClear(n);};
    }
    const post = (kind, meta, body='') => {
        const rawFrame=kind==='frames';
        if(rawFrame)pendingFrames++;
        const run = async () => {
            if(rawFrame)meta.sentMs=performance.now();
            const r = await fetch('/__capture/'+id+'/'+kind, {
                method:'POST', body:await body, headers:{'X-Capture':JSON.stringify(meta)}
            });
            if (!r.ok) throw Error('capture '+r.status);
        };
        pending[kind] = (pending[kind] || Promise.resolve()).then(run).catch(e=>console.error(e));
        if(rawFrame)pending[kind]=pending[kind].finally(()=>{pendingFrames--;});
    };
    const event = (what, fields={}) => {
        const row = {what,ms:performance.now(),...fields};
        console.info('GT capture',id.slice(0,8),JSON.stringify(row));
        post('events',row);
    };
    const consumer=fast || new URLSearchParams(location.search).get('captureClock')==='consumer';
    const clock=fast?'bounded 768-sample consumer':consumer?'bounded audio consumer':'128-frame wall clock';
    event('page',{url:location.pathname+location.search,epoch:performance.timeOrigin,
        sink:'OfflineAudioContext',clock,batch});
    document.addEventListener('visibilitychange',()=>event('visibility',{state:document.visibilityState}));
    // The page sees a continuous device clock. Each source is a real native
    // node. Batch boundaries fall *between* sources, never inside a buffer.
    // Offsets for every source are absolute frame numbers on that clock.
    let active, generation=0;
    const Native = window.OfflineAudioContext || window.webkitOfflineAudioContext;
    // Retire whole graphs at ~2-second intervals. Frequent construction of
    // OfflineAudioContexts is costly during a complete multi-minute playthrough.
    const batchSeconds=2;
    const nativeBuffer = Object.getOwnPropertyDescriptor(AudioBufferSourceNode.prototype,'buffer');
    class Sink {
        constructor() {
            this.sampleRate=48000;
            this.context=++generation;
            this.zero=performance.now();
            this.state='running';
            this.tail=0;
            this.seq=0;
            this.chain=Promise.resolve();
            this.batch=null;
            this.consumed=0;
            this.blockedTicks=0;
            this.unread=false;
            this.frameWaits=0;
            this.readWaits=0;
            if(consumer) {
                // Offline sequencing only. Three or six device quanta per
                // callback, independent of page painting and physical audio.
                // Do not consume a not-yet-submitted buffer during UI stalls.
                // No replay or padding of a gap already in the schedule.
                const step=fast?768:384;
                this.timer=setInterval(()=>{
                    if(fast && this.unread) {this.readWaits++;return;}
                    if(fast && pendingFrames>=6) {this.frameWaits++;return;}
                    if(this.tail>1 && this.consumed+step>=this.tail) {
                        this.blockedTicks++;
                        return;
                    }
                    this.consumed+=step;
                    if(fast)this.unread=true;
                },8);
            }
            active=this;
            event('state',{context:this.context,rate:this.sampleRate,state:this.state,
                sink:'OfflineAudioContext',zero:this.zero,clockMode:clock});
        }
        get frame() {
            if(consumer)return this.consumed;
            return Math.floor((performance.now()-this.zero)*this.sampleRate/128000)*128;
        }
        get currentTime() {
            if(fast)this.unread=false;
            return this.frame/this.sampleRate;
        }
        get destination() {return this.batch.ctx.destination;}
        createBuffer(numberOfChannels,length,sampleRate) {
            return new AudioBuffer({numberOfChannels,length,sampleRate});
        }
        createBufferSource() {
            const rate=this.sampleRate, now=this.frame;
            // A long tab stall can exceed an entire batch. Render any real
            // unfilled clock intervals as silence, recording their positions.
            if(this.batch && now-this.batch.start>rate*batchSeconds) this.flush();
            while(now-this.tail>rate/2) {
                const length=Math.min(rate*batchSeconds,now-this.tail);
                this.enqueue({ctx:new Native(1,length,rate),start:this.tail,length,sources:[]});
                this.tail+=length;
            }
            if(!this.batch)this.batch={ctx:new Native(1,rate*(batchSeconds+1),rate),start:this.tail,sources:[]};
            const batch=this.batch, node=batch.ctx.createBufferSource();
            const start=node.start.bind(node);
            // runjs cycles through a pool of buffers. Preserve its submitted
            // data before the pool wraps while rendering is asynchronous.
            let original;
            Object.defineProperty(node,'buffer',{
                get:()=>original,
                set:b=>{original=b;}
            });
            node.start=(when=0)=>{
                const cursor=this.frame, first=Math.round(when*rate);
                if(!original || original.numberOfChannels!==1 || original.sampleRate!==rate ||
                   first<batch.start || first+original.length>batch.start+batch.ctx.length) {
                    event('invalid-schedule',{first,cursor,epoch:batch.start});
                    throw Error('Unsupported Web Audio source');
                }
                const data=original.getChannelData(0).slice();
                const copy=batch.ctx.createBuffer(1,data.length,rate);
                copy.copyToChannel(data,0);
                nativeBuffer.set.call(node,copy);
                start((first-batch.start)/rate);
                batch.sources.push({first,data,cursor});
                this.tail=Math.max(this.tail,first+data.length);
                if(this.tail-batch.start>=rate*batchSeconds)this.flush();
            };
            return node;
        }
        enqueue({ctx,start,length,sources}) {
            const seq=this.seq++, context=this.context, rate=this.sampleRate;
            const scheduleClock=this.frame, scheduleMs=performance.now(), blockedTicks=this.blockedTicks;
            const waits=fast?{readWaits:this.readWaits,frameWaits:this.frameWaits,pendingFrames}:{};
            this.chain=this.chain.then(async()=>{
                const rendered=await ctx.startRendering();
                const out=rendered.getChannelData(0).slice(0,length);
                const expected=new Float32Array(length);
                const edges=[];
                let previous=start;
                for(const {first,data,cursor} of sources) {
                    edges.push([first,data.length,first-previous,cursor]);
                    previous=first+data.length;
                    for(let i=0;i<data.length;i++) expected[first-start+i]+=data[i];
                }
                let peak=0, maxError=0, different=0;
                for(let i=0;i<out.length;i++) {
                    peak=Math.max(peak,Math.abs(out[i]));
                    const error=Math.abs(out[i]-expected[i]);
                    if(error!==0)different++;
                    maxError=Math.max(maxError,error);
                }
                // Only the rendered native output is transmitted. The independent
                // bookkeeping array above measures loss but never fills holes.
                post('audio',{context,rate,seq,start,ms:performance.now(),peak,
                    clockMode:clock,scheduleClock,scheduleMs,blockedTicks,...waits,
                    backend:'offline',edges,different,maxError},out);
                if(seq===0)event('rendered',{context,rate,length,different,maxError});
            }).catch(error=>event('render-error',{context,seq,error:String(error)}));
        }
        flush() {
            if(!this.batch)return;
            const length=this.tail-this.batch.start;
            if(length)this.enqueue({...this.batch,length});
            this.batch=null;
        }
        async resume() {}
        async close() {
            if(consumer)clearInterval(this.timer);
            this.flush();
            this.state='closed';
            event('state',{context:this.context,state:this.state,clock:this.currentTime,tail:this.tail});
            await this.chain;
        }
    }
    // Even if a required offline API is unavailable, never use a physical device.
    window.AudioContext=Sink;
    window.webkitAudioContext=Sink;
    window.addEventListener('pagehide',()=>{
        active?.flush();
        event('pagehide',{tail:active?.tail});
    });
    const put=CanvasRenderingContext2D.prototype.putImageData;
    let dirty=false, seq=0, last;
    CanvasRenderingContext2D.prototype.putImageData=function(...args) {
        const value=put.apply(this,args);
        if (this.canvas.id==='vga-canvas' && !dirty) {
            dirty=true;
            queueMicrotask(()=>{
                dirty=false;
                const c=this.canvas,width=c.width,height=c.height;
                const words=new Uint32Array(this.getImageData(0,0,width,height).data.buffer);
                if(last && words.length===last.length) {
                    let j=0;
                    while(j<words.length && words[j]===last[j]) j++;
                    if(j===words.length)return;
                }
                last=words;
                const meta={seq:seq++,ms:performance.now(),clock:active?active.frame/active.sampleRate:undefined,
                    context:generation,state:active?.state,width,height};
                // Compress and verify PNG on the recorder, off the page's audio thread.
                post('frames',{...meta,encoding:'rgba8'},words.buffer);
            });
        }
        return value;
    };
})();
