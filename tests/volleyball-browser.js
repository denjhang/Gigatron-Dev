// Loaded only by volleyball-browser.py. Keep the normal CPU, VGA, Web Audio,
// monitoring and timer loop. The test supplies controller input at VSYNC.
function measure(cpu, vga, gamepad, audio, vars, ball, sha256) {
    const demo = new URLSearchParams(location.search).get('demo') === '1';
    const v = (n, i=0) => cpu.ram[vars[n]+i];
    let scene = 0, priorAge = 0, hits = 0, points = 0, frame = 0;
    let set = 0, restart = 0, lastServe = 0, hidden = 0, silent = 0;
    const history = [], groups = [], raf = [];
    const banner = document.createElement('output');
    banner.style.cssText = 'position:fixed;bottom:0;left:0;background:#112;color:white;padding:6px;z-index:9999';
    document.body.append(banner);
    const start = performance.now();
    let prev = 0, lastReport = 0, stamp, previousPixels, lastBall, lastChange, lastMove;
    document.addEventListener('visibilitychange', () => { if (document.hidden) hidden++; });
    function input() {
        if (demo) return 0;
        if (scene === 1 && frame >= 42 || scene === 6) return 16;
        if (scene === 3 && !v('server') && v('clock30') >= 5) return 133;
        if (scene !== 4 || v('side') || hits >= 3) return 0;
        const i = v('receiver'), x = v('tx')-v('px',i), y = v('ty')-v('py',i);
        if (points%3 === 1) return (x>0?1:2)|(y>0?4:8)|64;
        if (points%3 === 2) return 73;
        return (x>1?1:x<-1?2:0)|(y>0?4:y<0?8:0)|(v('touches')?64:128);
    }
    const render = vga.render.bind(vga);
    vga.render = () => {
        render();
        frame++;
        const old = scene;
        scene = v('scene');
        if (scene === 4 && v('age') < priorAge) hits++;
        priorAge = v('age');
        if (scene === 5 && old !== 5) points++;
        if (scene === 3 && old !== 3) {
            hits = 0;
            lastServe++;
            if (demo) set = Math.floor(points/3);
            else if (old === 6) {
                restart = frame;
                set++;
            } else if (!restart) set = v('sets') + v('sets',1);
        }
        if (scene === 4) {
            history.unshift([v('bx')-2, v('by')-2-Math.floor(v('bz')*5/8)]);
            if (history.length > 5) history.pop();
        } else history.length = 0;
        gamepad.pressed = input();
        cpu.inReg = gamepad.pressed ^ 255;
    };
    // Sample the browser's canvas, including frames repeated between VSYNCs.
    // Read the first lit scanline of each Mode 1 row, once per paint opportunity.
    const palette = new Uint32Array(64);
    for (let i=0; i<64; i++) palette[i] = (255<<24)|(85*(i>>4)<<16)|(85*((i>>2)&3)<<8)|(85*(i&3));
    function ballAt(pixels) {
        for (const [x,y] of history) {
            let n = 0;
            for (let j=0; j<5; j++) for (let i=0; i<5; i++)
                if (ball[j][i] !== 24 && pixels[(y+j)*160+x+i] === palette[ball[j][i]]) n++;
            if (n === 21) return y*160+x;
        }
        return null;
    }
    const rounded = n => +n.toFixed(3);
    function timing(a) {
        const b = a.slice().sort((x,y)=>x-y);
        return {n:b.length, p95:rounded(b[Math.floor(.95*b.length)]||0),
            p99:rounded(b[Math.floor(.99*b.length)]||0), max:rounded(b.at(-1)||0),
            over51:b.filter(x=>x>51).length};
    }
    function report(done, now) {
        const seconds = (now-start)/1000;
        const result = {sha256, demo, done, seconds:rounded(seconds), frame, points, lastServe, restart,
            hidden, visibility:document.visibilityState, silent, audio:audio.context.state,
            rate:audio.rate, underruns:audio.underruns, droppedSamples:audio.droppedSamples,
            browser:navigator.userAgent, rafHz:rounded(1000*raf.length/raf.reduce((a,b)=>a+b,0)),
            raf:timing(raf), sets:groups.map(g=>({
                seconds:rounded(g.ms/1000), changes:rounded(g.changes*1000/g.ms),
                steps:rounded(g.steps*1000/g.ms), moves:rounded(g.moves*1000/g.ms),
                missed:g.missed, samples:g.samples, canvas:timing(g.gaps), ball:timing(g.ball)}))};
        banner.textContent = (done?'Finished':'Playing')+' · '+Math.round(seconds)+' s · '+
            result.rafHz+' Hz · '+(demo?'Loops':'Sets')+' (updates/s) · '+
            result.sets.map(s=>s.steps).join(' / ');
        fetch('/result',{method:'POST',body:JSON.stringify(result)});
    }
    function sample() {
        const now = performance.now();
        if (prev) raf.push(now-prev);
        if (!audio.running) silent++;
        if (scene === 4) {
            const g = groups[set] ??= {ms:0,steps:0,changes:0,moves:0,samples:0,missed:0,gaps:[],ball:[]};
            const rgba = vga.ctx.getImageData(0,0,640,380).data;
            const words = new Uint32Array(rgba.buffer,rgba.byteOffset,rgba.length/4);
            const pixels = new Uint32Array(160*95);
            let changed = false;
            for (let y=25;y<95;y++) for (let x=0;x<160;x++) {
                const i = y*160+x;
                pixels[i] = words[4*(y*640+x)];
                if (previousPixels && pixels[i] !== previousPixels[i]) changed = true;
            }
            const pos = ballAt(pixels);
            g.samples++;
            if (pos === null) g.missed++;
            if (previousPixels) {
                g.ms += now-prev;
                if (v('stamp') !== stamp) g.steps++;
                if (changed) {
                    g.changes++;
                    if (lastChange) g.gaps.push(now-lastChange);
                    lastChange = now;
                }
                if (pos !== null && lastBall != null && pos !== lastBall) {
                    g.moves++;
                    if (lastMove) g.ball.push(now-lastMove);
                    lastMove = now;
                }
            }
            if (pos !== null) lastBall = pos;
            previousPixels = pixels;
            stamp = v('stamp');
        } else previousPixels = lastBall = lastChange = lastMove = null;
        prev = now;
        const done = demo ? points >= 15 : restart && frame > restart+800;
        if (done || (raf.length && now-lastReport>15000)) {
            lastReport = now;
            report(!!done,now);
        }
        if (!done) requestAnimationFrame(sample);
        else {
            vga.render = render;
            gamepad.pressed = 0;
        }
    }
    requestAnimationFrame(sample);
}
