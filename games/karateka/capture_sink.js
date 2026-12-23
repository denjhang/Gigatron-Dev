// External test fixture served only on :8789. No controller or game-state access.
(() => {
    'use strict';
    const id = document.currentScript.dataset.id;
    const pending = {};
    function send(kind, meta, body='') {
        const post = async () => {
            const response = await fetch('/__capture/'+id+'/'+kind, {
                method:'POST', body:await body, headers:{'X-Capture':JSON.stringify(meta)}
            });
            if (!response.ok) throw Error('capture '+response.status);
        };
        pending[kind] = (pending[kind] || Promise.resolve()).then(post).catch(e=>console.error(e));
    }
    const event = (what, fields={}) => {
        const row = {what, ms:performance.now(), ...fields};
        console.info('GT capture',id.slice(0,8),JSON.stringify(row));
        send('events', row);
    };
    event('page',{url:location.pathname+location.search, epoch:performance.timeOrigin});
    document.addEventListener('visibilitychange',()=>event('visibility',{state:document.visibilityState}));
    window.addEventListener('pagehide',()=>event('pagehide'));
    const Native = window.AudioContext || window.webkitAudioContext;
    const routes = new WeakMap();
    const connect = AudioNode.prototype.connect;
    // All page nodes headed for the hardware endpoint terminate at the tap.
    // The tap's output is silence, with an additional zero-gain guard.
    AudioNode.prototype.connect = function(dest,...args) {
        if (dest === this.context.destination) {
            dest = routes.get(this.context);
            if (!dest) throw Error('No silent test sink');
        }
        return connect.call(this,dest,...args);
    };
    const worklet = URL.createObjectURL(new Blob([[
        'class Capture extends AudioWorkletProcessor {',
        'constructor() { super();this.a=new Float32Array(4096);this.n=0; }',
        'process(inputs,outputs) {',
        'const b=outputs[0][0]; b.fill(0);',
        'if(!this.n)this.start=currentFrame;',
        'this.a.set(inputs[0]?.[0] || b,this.n);this.n+=b.length;',
        'if(this.n===4096){this.port.postMessage({a:this.a,start:this.start},[this.a.buffer]);',
        'this.a=new Float32Array(4096);this.n=0;}return true;}',
        '} registerProcessor("silent-render-tap",Capture);'
    ].join('\n')], {type:'text/javascript'}));
    let generation=0, active=null;
    function arm(ctx) {
        const context=++generation, rate=ctx.sampleRate;
        active=ctx;
        const input=ctx.createGain(), guard=ctx.createGain();
        input.channelCount=1;
        input.channelCountMode='explicit';
        guard.gain.value=0;
        routes.set(ctx,input);
        connect.call(guard,ctx.destination);
        const state=()=>event('state',{context,rate,state:ctx.state,clock:ctx.currentTime,
            sink:ctx.sinkId?.type==='none'?'none':'double silence guard'});
        ctx.addEventListener('statechange',state);
        state();
        let seq=0;
        function packet({a,start}) {
            let peak=0;
            for(const v of a)peak=Math.max(peak,Math.abs(v));
            send('audio',{context,rate,seq:seq++,start,ms:performance.now(),peak},a);
        }
        function fallback() {
            const node=ctx.createScriptProcessor(4096,1,1);
            node.onaudioprocess=e=>{
                e.outputBuffer.getChannelData(0).fill(0);
                packet({a:e.inputBuffer.getChannelData(0).slice(),start:Math.round(e.playbackTime*rate)});
            };
            input.connect(node);node.connect(guard);
            event('processor',{context,type:'ScriptProcessor'});
        }
        if (!ctx.audioWorklet) return fallback();
        ctx.audioWorklet.addModule(worklet).then(()=>{
            const node=new AudioWorkletNode(ctx,'silent-render-tap',{outputChannelCount:[1]});
            node.port.onmessage=e=>packet(e.data);
            input.connect(node);node.connect(guard);
            event('processor',{context,type:'AudioWorklet'});
        }).catch(fallback);
    }
    class TestContext extends Native {
        constructor(options={}) {
            try { super({...options,sinkId:{type:'none'}}); }
            catch { super(options); }
            arm(this);
        }
    }
    window.AudioContext = TestContext;
    if (window.webkitAudioContext) window.webkitAudioContext = TestContext;
    // Capture the actual canvas once per paint task, after dirty-band writes.
    const put=CanvasRenderingContext2D.prototype.putImageData;
    let dirty=false, seq=0, last;
    CanvasRenderingContext2D.prototype.putImageData=function(...args) {
        const value=put.apply(this,args);
        if (this.canvas.id==='vga-canvas' && !dirty) {
            dirty=true;
            queueMicrotask(()=>{
                dirty=false;
                const c=this.canvas, width=c.width, height=c.height;
                const words=new Uint32Array(this.getImageData(0,0,width,height).data.buffer);
                if(last && words.length===last.length) {
                    let j=0;
                    while(j<words.length && words[j]===last[j]) j++;
                    if(j===words.length)return;
                }
                last=words;
                const meta={seq:seq++,ms:performance.now(),clock:active?.currentTime,
                    context:generation,state:active?.state,width,height};
                send('frames',meta,new Promise(resolve=>c.toBlob(resolve,'image/png')));
            });
        }
        return value;
    };
})();
