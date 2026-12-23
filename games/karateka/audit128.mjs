// Silent regression uses the controller port only. Never write game RAM.
// Replay the same two intro taps and serial bytes as the pin-level scanner.
export function audit128(cpu,vga,desktop,map,keys) {
    const pad=new URLSearchParams(location.search).get('pad')==='manual';
    const r=cpu.ram;
    const label=document.createElement('small');
    document.getElementById('voice-playback').parentElement.appendChild(label);
    let count=0, title=-1, inputs=0, held=255;
    let lastVoice=0, changes=0, frames=0, blanks=0, prior;
    const show=()=>{
        label.textContent=' 实扫 '+count+' · 动作 '+inputs+' · 空帧 '+blanks+' · 语音帧 '+frames+' · 变化 '+changes;
    };
    const draw=vga.render.bind(vga);
    vga.render=()=>{
        draw();
        if(!vga.gameLoaded)return;
        if(title<0)title=count;
        const voice=r[map.playing]===1 && r[map.tune]>=23 && r[map.tune]<=36?r[map.tune]:0;
        let any=false;
        // Inspect RGB values on all physical rows, including scanline gaps.
        for(let i=0;i<vga.words.length;i+=4){
            if(vga.words[i]!==0xff000000){any=true;break;}
        }
        if(!any&&r[map.screen]!==15)blanks++;
        if(voice){
            if(voice!==lastVoice){prior=vga.words.slice();}
            else{
                frames++;
                for(let i=0;i<prior.length;i+=4)if(vga.words[i]!==prior[i]){changes++;break;}
            }
        }
        lastVoice=voice;
        count++;
        if(count%10===0)show();
    };
    return ()=>{
        if(!pad || title<0)return;
        if(r[map.screen]>4){
            const n=count-title;
            cpu.inReg=(n>=36&&n<42||n>=176&&n<182)?127:255;
        }else if(inputs<keys.length&&r[map.ready]===1&&r[map.screen]&&
                 r[map.shown]===inputs&&(r[23]<<8|r[22])===map.tick){
            cpu.inReg=held=255-keys[inputs++];
        }else cpu.inReg=inputs===keys.length?255:held;
    };
}
