// The native game keeps all four oscillators at a constant resting sum.
// The low six bits carry the PCM stream. Only adjust its playback gain.
const PLAYING=__PLAYING__, TUNE=__TUNE__;
export function level(id) {
    if (id>=23 && id<=36) return 2;
    if (id>=16 && id<=22) return 0.48;
    return 1;
}
export function sample(cpu) {
    const id=cpu.ram[PLAYING] ? cpu.ram[TUNE] : -1;
    // Both raw (224) and filtered (0) resting levels stay identical across
    // all scene loads. No switching of DC bias when the track changes.
    return id<0?0:(cpu.outx-224)*level(id)/128;
}

// Capture the actual ROM output, even if the browser's audio device has
// not been activated. The replay control never feeds the running game.
export function monitorVoice(cpu,view) {
    let old=0, count=0, id=-1, heard=0, url;
    const pins=new Uint8Array(25000);
    function publish() {
        const data=pins.subarray(0,count);
        if (!data.some(v=>v!==224)) {
            view.label.textContent='GT 语音 '+id+' 没有声音输出';
            return;
        }
        const wav=new ArrayBuffer(44+count*2), w=new DataView(wav);
        function str(p,s){for (let i=0;i<s.length;i++)w.setUint8(p+i,s.charCodeAt(i));}
        str(0,'RIFF');w.setUint32(4,36+count*2,true);str(8,'WAVEfmt ');
        w.setUint32(16,16,true);w.setUint16(20,1,true);w.setUint16(22,1,true);
        w.setUint32(24,31250,true);w.setUint32(28,62500,true);
        w.setUint16(32,2,true);w.setUint16(34,16,true);str(36,'data');w.setUint32(40,count*2,true);
        for(let i=0;i<count;i++)w.setInt16(44+i*2,(data[i]-224)*768,true);
        if (url) URL.revokeObjectURL(url);
        // A direct download link has no media decoder, autoplay or layout change.
        url=URL.createObjectURL(new Blob([wav],{type:'audio/wav'}));
        if('href' in view.player)view.player.href=url;
        else view.player.src=url;
        view.player.hidden=false;
        view.label.textContent='GT 实时录音 · 语音 '+id+' · '+Math.round(count/31.25)+' ms · 第 '+(++heard)+' 次';
    }
    return function tick() {
        const rise=cpu.out & ~old & 64;
        old=cpu.out;
        if(!rise)return;
        if(view.output && cpu.ram[__READY__]===1 && cpu.ram[__SCREEN__]===15) view.loaded=true;
        if(view.output && !view.loaded)return;
        if(view.output?.active){
            const track=cpu.ram[PLAYING]?cpu.ram[TUNE]:-1;
            const v=track<0||view.audio.mute?0:sample(cpu)*view.audio.volume;
            view.output.sample(v,track);
        }
        const k=cpu.ram[PLAYING]===1?cpu.ram[TUNE]:-1;
        if (id!==-1 && id!==k) {
            if(count>1000)publish();
            count=0;id=-1;
        }
        if(k>=23 && k<=36 && count<pins.length){
            id=k;pins[count++]=cpu.outx;
        }
    };
}
