// A local alternative to WebAudio. Every submitted sample comes from a
// horizontal sync of this running machine. No file or event-driven dubbing.
export class DesktopOutput {
    record=typeof location!=='undefined'&&new URLSearchParams(location.search).get('audit')==='1';
    active=false;
    probing=false;
    stats=null;
    packet=new Int16Array(1875);
    used=0;
    bias=0;
    signal=false;
    voice=0;
    pending=Promise.resolve();
    generation=0;
    queued=0;
    async post(body,voice) {
        const r=await fetch(this.record?'/_gt/record':'/_gt/pcm',{method:'POST',cache:'no-store',
            headers:{'Content-Type':'application/octet-stream','X-GT-Player':this.owner,
                     'X-GT-Voice':String(voice)},body,signal:AbortSignal.timeout(15000)});
        if(!r.ok)throw new Error('Windows PCM '+r.status);
        return r.json();
    }
    start(fallback) {
        if(this.active||this.probing)return;
        this.owner??=crypto.randomUUID().replaceAll('-','');
        this.fallback=fallback;
        this.probing=true;
        const gen=++this.generation;
        this.post(new Int16Array(),0).then(s=>{
            if(gen!==this.generation)return;
            this.stats=s;
            this.active=true;
            this.probing=false;
        }).catch(e=>this.fail(gen,e));
    }
    fail(gen,e){
        if(gen!==this.generation)return;
        this.stop();
        this.fallback(e);
    }
    stop(){
        this.generation++;
        this.active=this.probing=false;
        clearTimeout(this.poll);
        this.reset();
    }
    reset(){
        this.used=this.voice=this.bias=0;
        this.signal=this.streaming=false;
    }
    get label(){
        const s=this.stats;
        if(!s)return 'Windows 正在连接';
        return (this.record?'静默采集 ':'Windows 已播 ')+(s.frames/31250).toFixed(2)+' 秒'+
            (s.voice?' · 喊声 '+s.voice+' · '+s.voiceSamples+' 点':'')+(s.queued?' · 缓冲 '+Math.round(s.queued/31.25)+' ms':'');
    }
    send(data,voice=0){
        const gen=this.generation;
        clearTimeout(this.poll);

        this.queued++;
        this.pending=this.pending.then(async()=>{
            if(gen!==this.generation)return;
            // Backpressure, never discard a block when the device lags.
            let s=this.stats;
            while(s.queued>9400 && data.length){
                await new Promise(resolve=>setTimeout(resolve,35));
                if(gen!==this.generation)return;
                s=await this.post(new Int16Array(),0);
            }
            s=await this.post(data,voice);
            if(gen!==this.generation)return;
            this.stats=s;
            if(s.queued&&this.queued===1)
                this.poll=setTimeout(()=>this.send(new Int16Array()),80+s.queued/31.25);
        }).catch(e=>this.fail(gen,e)).finally(()=>this.queued--);
    }
    sample(value,id){
        // Keep voice buffers separate so completion identifies only the
        // voice, never an adjacent sound effect or the silence before it.
        const voice=id>=23&&id<=36?id:0;
        if(voice!==this.voice)this.flush();
        this.voice=voice;
        this.bias+=(value-this.bias)*0.01127;
        const pcm=Math.round(Math.max(-.75,Math.min(.75,value-this.bias))*32767);
        this.packet[this.used++]=pcm;
        if(pcm)this.signal=true;
        if(this.used===this.packet.length)this.flush();
    }
    flush(){
        if(!this.used)return;
        if(this.signal||this.voice||this.streaming){
            // Prime once per stream, keeping subsequent blocks gapless.
            if(!this.streaming)this.send(new Int16Array(3750));
            this.send(this.packet.slice(0,this.used),this.signal?this.voice:0);
            this.streaming=true;
        }
        this.used=0;
        this.signal=false;
    }
}
