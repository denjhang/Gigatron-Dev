import {machine} from './machine.mjs';
const $=id=>document.getElementById(id),txt=(id,x)=>$(id).textContent=x;
const read=async path=>{const r=await fetch('pair/'+path,{cache:'no-store'});if(!r.ok)throw Error(path);return r;};
const json=async name=>(await read(name+'.json')).json();
const unzip=async name=>new Uint8Array(await new Response((await read(name+'.z')).body.pipeThrough(new DecompressionStream('deflate'))).arrayBuffer());
const vm=machine({context:$('ref').getContext('2d')});
const query=new URLSearchParams(location.search);
let generation=0;
let label,scene,rec,raw,audit,ref,orig,hgr,rows=[],mode=false,index=0;
const names={noGT:'GT 缺配',extra:'原盘缺配',diff:'像素不同',equal:'逐像素相同'};
function draw(id,buf){
    const c=$(id);c.width=160;c.height=120;
    const g=c.getContext('2d');
    if(!buf){g.fillStyle='#a9b3c5';g.textAlign='center';g.fillText('无配对帧',80,62);return;}
    const out=g.createImageData(160,120);
    for(let i=0;i<19200;i++){const b=buf[i];out.data.set([(b&3)*85,((b>>2)&3)*85,((b>>4)&3)*85,255],4*i);}
    g.putImageData(out,0,0);
}
function frame(buf,i){return buf.subarray(i*19200,i*19200+19200);}
function state(z){return z?.length?'\n主角 '+z[0]+'/'+z[1]+' @'+z[2]+'　对手 '+z[4]+'/'+z[5]+' @'+z[6]+'\nHP '+z[8]+' / '+z[9]:'';}
function buttons(mask){
    if(mask==null)return '';
    if(mask===192)return '切架势';
    const bits=['前进','后退','下','上','开始','','拳','腿'];
    return bits.filter((_,i)=>mask&(1<<i)).join('')||'松开';
}
let leftPixels,rightPixels;
function sample(s,x,y){
    if(!s)return '缺配';
    const value=s[y*160+x];
    return '$'+value.toString(16).toUpperCase().padStart(2,'0');
}
for(const key of ['gt','diff','ref']){
    $(key).addEventListener('pointermove',event=>{
        if(key==='ref'&&!mode&&$('hgr').checked)return;
        const box=$(key).getBoundingClientRect();
        const x=Math.floor(160*(event.clientX-box.left)/box.width);
        const y=Math.floor(120*(event.clientY-box.top)/box.height);
        if(x<0||x>=160||y<0||y>=120)return;
        txt('pixel','目标坐标 ('+x+', '+y+')　'+(mode?'扫描前 ':'原盘 ')+sample(leftPixels,x,y)+'　实扫 '+sample(rightPixels,x,y));
    });
}
function cueText(ids){
    return ids.map(n=>(n<16||n>36?'音乐':n<23?'音效':'语音')+' #'+n).join('、')||'无';
}
function poseDiff(r){
    if(!r?.pose)return '';
    const names=['主角下身','主角上身','主角位置','主角架势','对手下身','对手上身','对手位置','对手架势','主角血量','对手血量'];
    return '\n'+names.flatMap((name,i)=>r.appleState[i]===r.gtState[i]?[]:
        [name+' '+r.appleState[i]+' → '+r.gtState[i]]).join('，');
}
function show(i){
    index=Math.min(Math.max(0,Number.isInteger(i)?i:0),rows.length-1);
    const r=rows[index],s=r&&rec.scans[r.v],a=r&&ref[r.id-1],c=r&&rec.commits[r.n-1];
    const x=mode&&s?frame(raw,s.snap):a&&frame(orig,a.id-1),y=s&&frame(raw,s.image);
    leftPixels=x;rightPixels=y;
    txt('pixel','移动指针检查 160×120 坐标和六位色值');
    const cues=!mode&&r?.appleCues;
    $('cues').hidden=!cues;
    if(cues){
        const pre=a?.id===1?audit.beforeFirstFlip.filter(([k])=>k===scene).map(([,n])=>n):[];
        const other=a?.id===1?audit.gtBeforeFirstFlip?.filter(([k])=>k===scene).map(([,n])=>n):[];
        txt('cues',(pre.length?'原盘首帧前 '+cueText(pre)+'　GT 首帧前 '+cueText(other||[])+'　':'')+
            '原盘触发 '+cueText(cues)+'　GT 触发 '+cueText(r.gtCues)+(r.soundDiff?'　触发不同':''));
    }
    $('actual').hidden=mode||!s;
    if(!mode&&s)$('actual').href='?'+new URLSearchParams({build:label,scene,filter:'vga',id:s.v});
    const d=x&&y&&new Uint8Array(19200);
    let count=0;
    if(d)for(let k=0;k<19200;k++){if(x[k]!==y[k]){count++;d[k]=!y[k]?23:!x[k]?61:11;}}
    if(a&&$('hgr').checked){
        const canvas=$('ref');canvas.width=560;canvas.height=192;
        vm.bytes.set(hgr.subarray((a.id-1)*8192,a.id*8192),8192);
        canvas.getContext('2d').putImageData(vm.render(1),0,0);
    }else draw('ref',x);
    draw('gt',y);draw('diff',d);
    $('seek').value=Math.max(0,index);
    $('link').href='?'+new URLSearchParams({build:label,scene,filter:$('filter').value,at:index});
    $('jump').value=(mode?s?.v:a?.id)??'';
    for(const id of ['back','next','go','seek'])$(id).disabled=!rows.length;
    txt('pos',(rows.length?index+1:0)+' / '+rows.length);
    txt('a',mode?'GT　扫描开始时显存':'Apple II　原盘');
    txt('status',!r?'当前条件没有记录':mode?'VGA #'+s.v+'　亮行掩码 '+s.lit.toString(2).padStart(4,'0')+'　重复线异色或暗线亮点 '+s.different:
        names[r.flag]+(r.buttons!=null?'　手柄 '+buttons(r.buttons):'')+
        (r.elapsedApple!=null?'　原盘间隔 '+(r.elapsedApple/1023).toFixed(1)+' ms':'')+
        (r.elapsedGT!=null?'　GT 提交间隔 '+(r.elapsedGT/6250).toFixed(1)+' ms':'')+
        (r.scanDiff?'　实扫与提交不同':'')+(r.unsettled?'　无整轮稳定刷新':''));
    txt('left',mode&&s?'起始图 #'+s.snap+'　结束图 #'+s.end:a?'翻页 #'+a.id+'　HGR '+a.page+'　'+(a.t/1023000).toFixed(3)+' s'+state(a.state)+'\n与前帧不同 '+a.delta+' px':'');
    txt('mid',s?'刷新 #'+s.v+'　'+(s.t/6250000).toFixed(3)+' s　'+(s.play<0?'无播放标志':'音轨 '+s.play)+'\n'+(mode?'提交 '+s.display+' → '+s.n:c?'提交 #'+c.n+'　遭遇 '+(1+c.encounter)+state(c.state):'过场'):'');
    txt('right',d?count+' / 19200 px　'+(count/192).toFixed(2)+'%'+(r.box?'\n差异范围 '+r.box.join(', '):'')+(r.band!=null?'\n战斗区 '+r.band+' px　状态差异 '+r.pose+' / 10'+poseDiff(r):''):'无可比较图像');
}
async function load(){
    const request=++generation;
    const b=$('build').value,filter=$('filter').value;
    if(b==='mixed')$('scene').selectedIndex=2;
    const k=$('scene').selectedIndex;
    txt('status','正在读取帧数据…');
    if(label!==b){
        const captured=await Promise.all([json(b),unzip(b),json(b+'-audit')]);
        if(request!==generation)return;
        [rec,raw,audit]=captured;
        if(rec.hash!==audit.hash||rec.images*19200!==raw.length)throw Error('GT1 版本与检查记录不一致');
        for(const kind of ['audio','scans','movies','scenes']){
            $(kind).hidden=!['verified','input'].includes(b)&&!(b==='mixed'&&['audio','scans'].includes(kind));
            $(kind).href='pair/'+b+'-'+kind+'.csv';
        }
        if((b==='mixed')!==(label==='mixed'))scene=undefined;
        label=b;$('csv').href='pair/'+b+'-audit.csv';
    }
    if(k!==scene){
        const name=b==='mixed'?'mixed-ref':k?'play-'+k:'opening';
        const source=await Promise.all([json(name),unzip(name),unzip(name+'.hgr')]);
        if(request!==generation)return;
        [ref,orig,hgr]=source;scene=k;
    }
    for(const opt of $('filter').options){
        if(opt.value.startsWith('sound'))opt.disabled=!audit.beforeFirstFlip?.length;
    }
    if($('filter').selectedOptions[0].disabled){
        $('filter').value='all';return load();
    }
    mode=['vga','suspect'].includes(filter);
    $('scene').disabled=mode||b==='mixed';$('hgr').disabled=mode;
    const all=audit.rows.filter(r=>r.scene===scene);
    const pair=all.filter(r=>r.pose!=null);
    const totals=['原盘 '+ref.length+' 页','逐像素相同 '+all.filter(r=>r.flag==='equal').length+' 页'];
    if(pair.length)totals.push('动作状态吻合 '+pair.filter(r=>!r.pose).length+' / '+pair.length);
    totals.push('GT 缺配 '+all.filter(r=>r.flag==='noGT').length,'GT 多出 '+all.filter(r=>r.flag==='extra').length);
    if(audit.beforeFirstFlip?.length)totals.push('声音触发不同 '+all.filter(r=>r.soundDiff).length+' 处');
    txt('totals',mode?'':totals.join('　'));
    rows=mode?(filter==='vga'?rec.scans.map(s=>s.v):audit.suspect).map(v=>({v})):
        audit.rows.filter(r=>r.scene===scene&&(filter==='all'||filter===r.flag||r[filter]));
    $('seek').max=Math.max(0,rows.length-1);
    txt('target',mode?'刷新':'翻页');
    txt('info',(label==='mixed'?'手动首战记录，原盘翻页 9 至 63　':'')+rec.commits.length+' 次动作提交　'+rec.scans.length+' 次刷新　GT1 SHA-256 '+rec.hash);
    show(0);
}
for(const id of ['scene','filter','build'])$(id).onchange=()=>load().catch(e=>txt('status',e.message));
$('hgr').onchange=()=>show(index);
$('next').onclick=()=>show(index+1);$('back').onclick=()=>show(index-1);
$('seek').oninput=e=>show(+e.target.value);
$('go').onclick=()=>{const n=rows.findIndex(r=>(mode?r.v:r.id)===+$('jump').value);if(n>=0)show(n);else txt('status','当前范围没有该帧号');};
addEventListener('keydown',e=>{if(e.target.tagName==='SELECT'||e.target.tagName==='INPUT')return;
    if(e.key==='ArrowRight'||e.key==='ArrowLeft'){e.preventDefault();show(index+(e.key==='ArrowRight'?1:-1));}});
for(const id of ['build','filter']){
    if([...$(id).options].some(o=>o.value===query.get(id)))$(id).value=query.get(id);
}
if(/^\d$/.test(query.get('scene'))&&Number(query.get('scene'))<6)$('scene').selectedIndex=+query.get('scene');
await load().then(()=>{
    if(query.has('id')){$('jump').value=query.get('id');$('go').click();}
    else if(query.has('at'))show(Number(query.get('at'))||0);
}).catch(e=>txt('status',e.message));
