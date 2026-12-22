// Optional GT host services. Standalone GT1s keep their records in RAM.
// The program owns the first three bytes of $ec00. The server only
// receives a record when the player explicitly selects UPLOAD SCORE.
export function alesteHost(cpu, data) {
    const tag = 'ALESTE01';
    if (data.byteLength < 32772 || ![...tag].every((c,i) =>
        data.getUint8(data.byteLength-tag.length+i)===c.charCodeAt(0))) return;
    const mem = cpu.ram, ctl = 0xec00, save = 0xed00, size = 233;
    const key = 'gigatron.aleste.v1';
    const valid = (name, score) => /^[A-Z ]{1,11}$/.test(name) && /^[0-9]{6}$/.test(score);
    const field = (src, offset, n) => String.fromCharCode(...src.slice(offset,offset+n)).split('\0')[0];
    mem.fill(0, ctl, save+size);
    try {
        const bytes = JSON.parse(localStorage.getItem(key));
        if (Array.isArray(bytes) && (bytes.length===232 || (bytes.length===size && bytes[232]<=3)) && bytes[0]===161 &&
            bytes.every(v=>Number.isInteger(v) && v>=0 && v<=255) &&
            bytes.slice(1,4).every(v=>v===0 || v===1) &&
            Array.from({length:12},(_,i)=>4+19*i).every(p=>
                bytes[p+11]===0 && bytes[p+18]===0 &&
                (p>=194 || valid(field(bytes,p,11),field(bytes,p+12,6)))))
        {
            mem.set(bytes,save);
            mem.set([65,76],save+240);
        }
    } catch { /* Storage may be disabled. */ }
    let vibration=0, revision=0, busy=false, disposed=false;
    async function scores(cmd) {
        busy=true;
        mem[ctl]=11;
        try {
            if (!['127.0.0.1','localhost'].includes(location.hostname)) throw Error();
            const p=save+213, name=field(mem,p,11), score=field(mem,p+12,6);
            if (cmd===10 && !valid(name,score)) throw Error();
            const response=await fetch('./aleste-scores.json', {
                mode:'same-origin', redirect:'error', cache:'no-store',
                ...cmd===10 ? {method:'POST',headers:{'Content-Type':'application/json'},
                    body:JSON.stringify({name,score})} : {}
            });
            if (!response.ok) throw Error();
            const rows=await response.json();
            if (!Array.isArray(rows) || rows.length>10 ||
                !rows.every(r=>valid(r.name,r.score))) throw Error();
            if (disposed || mem[ctl]!==11) return;
            mem.fill(0,ctl+16,ctl+206);
            rows.forEach(({name,score},i)=>{
                const p=ctl+16+19*i;
                for(let j=0;j<name.length;j++)mem[p+j]=name.charCodeAt(j);
                for(let j=0;j<6;j++)mem[p+12+j]=score.charCodeAt(j);
            });
            mem[ctl]=1;
        } catch {
            if(!disposed && mem[ctl]===11)mem[ctl]=0;
        } finally {busy=false;}
    }
    function update() {
        if (mem[save]!==161) return;
        if (mem[ctl+2]!==revision) {
            revision=mem[ctl+2];
            try {localStorage.setItem(key,JSON.stringify(Array.from(mem.slice(save,save+size))));}
            catch { /* RAM records remain available for this session. */ }
        }
        if (mem[ctl+1]!==vibration) {
            vibration=mem[ctl+1];
            if (!mem[save+2]) navigator.vibrate?.(100);
        }
        if (!busy && (mem[ctl]===9 || mem[ctl]===10)) scores(mem[ctl]);
    }
    update.dispose = () => { disposed=true; };
    return update;
}
