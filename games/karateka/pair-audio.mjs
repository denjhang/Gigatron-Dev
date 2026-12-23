import {DesktopOutput} from './desktop-audio.mjs';
const $=id=>document.getElementById(id);
// Each horizontal sync latches OUTX. Rewinding a controller checkpoint
// must never send the same samples twice or play speculative scans.
export const sound={
    desktop:new DesktopOutput(),enabled:true, ctx:null, sources:new Set(), data:new Float32Array(625), fault:'',
    pos:0, tail:0, last:-1, bias:0, peak:0, previous:-1, voice:null,
    reset(){
        for(const s of this.sources)s.stop();
        this.sources.clear();
        if(!this.enabled)this.desktop.stop();else this.desktop.reset();
        this.pos=this.tail=this.bias=this.peak=0;
        this.previous=this.last=-1;this.voice=null;
    },
    resume(){
        if(!this.enabled)return;
        try{
            if(this.desktop.active||this.desktop.probing)return;
            this.desktop.start(e=>{if(this.ctx?.state!=='running')this.error(e);});
            if(this.ctx?.state==='running')return;
            this.fault='';
            if(!this.ctx||this.ctx.state==='closed'){
                this.ctx=new AudioContext();
                this.ctx.onstatechange=()=>this.status();
            }
            const c=this.ctx;
            const s=c.createBufferSource();
            s.buffer=c.createBuffer(1,1,c.sampleRate);
            s.connect(c.destination);s.start();
            c.resume().then(()=>this.status()).catch(e=>this.error(e));
        }catch(e){this.error(e);}
    },
    error(e){this.fault=e.message;this.status();},
    status(){
        $('audio').textContent=this.enabled&&(this.desktop.active||this.ctx?.state==='running')?'静音':'开启 GT 声音';
        const label=!this.enabled?'已静音':this.desktop.active?this.desktop.label:this.fault?'声音未开启 · '+this.fault:
            !this.ctx?'点击运行或单步启用声音':this.ctx.state==='running'?'GT · 31,250 Hz':
            '设备未启动 · '+this.ctx.state+' · 请手动点击开启';
        $('level').textContent=label+(this.voice?.peak?' · GT 语音 '+this.voice.id+' · '+Math.round(20*Math.log10(this.voice.peak))+' dBFS':'');
    },
    sample(tick,pin,id){
        if(tick<=this.last)return;
        this.last=tick;
        // Only the six DAC bits carry sound. DC rejection is for playback only.
        const gain=id>=23&&id<=36?2:id>=16&&id<=22?0.48:1;
        const value=id<0?0:((pin&63)-32)*gain*0.33/128;
        if(this.desktop.active)this.desktop.sample(value,id);
        this.bias+=(value-this.bias)*0.01127;
        const v=value-this.bias;
        if(id>=23&&id<=36){
            if(this.previous!==id)this.voice={id,peak:0};
            this.voice.peak=Math.max(this.voice.peak,Math.abs(v));
        }
        this.previous=id;
        this.data[this.pos++]=v;
        this.peak=Math.max(this.peak,Math.abs(v));
        if(this.pos===this.data.length)this.flush();
    },
    flush(){
        if(!this.pos)return;
        const c=this.ctx;
        // Do not accumulate minutes of stale sound on a locked device.
        if(this.desktop.record||this.desktop.active||this.desktop.probing||c.state!=='running'){this.pos=this.peak=this.tail=0;return;}
        if(this.peak>0.00001){
            const buf=c.createBuffer(1,this.pos,31250),s=c.createBufferSource();
            buf.copyToChannel(this.data.subarray(0,this.pos),0);
            s.buffer=buf;s.connect(c.destination);
            this.sources.add(s);
            s.onended=()=>this.sources.delete(s);
            if(this.tail<c.currentTime+0.003)this.tail=c.currentTime+0.055;
            s.start(this.tail);
        }
        if(this.tail>c.currentTime)this.tail+=this.pos/31250;
        this.pos=this.peak=0;
    }
};
