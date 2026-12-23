    // The user gesture always enables one live sink. Chrome can resolve
    // resume late. Keep WebAudio off the mixer while waveOut owns playback.
    let audioError='', started=false;
    function showAudio() {
        const live=desktop.active||audio.context.state==='running';
        restart.textContent=live?'重新连接声音':'启用声音';
        status.textContent=audio.mute?'静音':desktop.active?desktop.label:
            desktop.probing?(desktop.record?'静默测试正在连接':'正在连接 Windows'):audio.context.state==='running'?'WebAudio · '+audio.rate+' Hz':
            audioError||'点击或按游戏键开启声音';
    }
    function resumeAudio(event){
        const reset=event.target===restart&&event.type==='click';
        if(event.type==='keydown'&&event.repeat)return;
        if(started&&!reset&&(desktop.active||desktop.probing||audio.context.state==='running'))return;
        if(reset){desktop.stop();audio.mute=false;}
        started=true;
        audioError='';
        desktop.start(e=>{audioError=e.message;showAudio();});
        if(!desktop.record&&audio.context.state!=='running')audio.context.resume().catch(e=>{audioError=e.message;});
        showAudio();
    }
    document.addEventListener('click',resumeAudio,true);
    document.addEventListener('keydown',resumeAudio,true);
    window.addEventListener('pagehide',()=>desktop.stop());
    if(desktop.record)resumeAudio({type:'record'});
    setInterval(showAudio,300);
    showAudio();
