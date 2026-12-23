// Presentation only. Game coordinates, collisions and motion always stay in Apple II space.
const clamp=(x,lo,hi)=>Math.min(hi,Math.max(lo,x));
const signed=x=>x>=128?x-256:x;

export function columns(player,guard,width=160) {
    // Nominal centres in seven-dot HGR units. Protect 36 dots on either
    // side of each centre, including the extended kick and the falling pose.
    const left=clamp(signed(player)*7+17,0,279);
    const right=signed(guard)*7-11;
    const centre=right>left && right<280 ? Math.floor((left+right)/2) : left+20;
    const start=clamp(centre-width/2,0,280-width);
    const src=Array.from({length:width},(_,i)=>i+start);
    if(right>=280 || right-left<=width-80) return src;
    const first=Math.max(0,left-40);
    const last=Math.min(280,right+40);
    if(last-first<=width) return src;
    const gapStart=left+36, gapEnd=right-36;
    const leftWidth=gapStart-first, rightWidth=last-gapEnd;
    const span=width-leftWidth-rightWidth;
    for(let i=0;i<width;i++) {
        if(i<leftWidth) src[i]=first+i;
        else if(i>=width-rightWidth) src[i]=last-width+i;
        else src[i]=gapStart+Math.floor((i-leftWidth)*(gapEnd-gapStart)/span);
    }
    return src;
}

function colorAt(rgb,x,y) {
    // Apple2js displays each HGR dot twice. Map both chroma intensities
    // of each artifact color to one solid six-bit Gigatron color.
    const q=4*(y*560+2*x);
    const r=rgb[q],g=rgb[q+1],b=rgb[q+2];
    return r===g && g===b ? (r?63:0) : r>g ? (b>g?0x32:0x07) : (b>g?0x38:0x0d);
}

// Downsample 5 dots to 4. Use exact overlap areas in quarter dots and
// prefer a visible feature to black on a close vote. No interpolated RGB.
function reduce(rgb,src,x,y) {
    const u=x+(x>>2), v=42+y+(y>>2);
    const a=colorAt(rgb,src[u],v), b=colorAt(rgb,src[u+1],v);
    const c=colorAt(rgb,src[u],v+1), d=colorAt(rgb,src[u+1],v+1);
    if(a===b && b===c && c===d) return a;
    const i=1+(x&3),j=1+(y&3);
    const wa=(5-i)*(5-j), wb=i*(5-j), wc=(5-i)*j, wd=i*j;
    const score=q=>(q===a?wa:0)+(q===b?wb:0)+(q===c?wc:0)+(q===d?wd:0)+(q?5:0);
    const ab=score(a)>=score(b)?a:b, cd=score(c)>=score(d)?c:d;
    return score(ab)>=score(cd)?ab:cd;
}

export function layout(rgb,view,player,guard,hp1,hp2) {
    const data=new Uint8ClampedArray(160*120*4);
    const src=columns(player,guard,view==='balanced'?200:160);
    for(let y=0;y<120;y++) {
        for(let x=0;x<160;x++) {
            const p=4*(y*160+x);
            const color=view==='fit' ? colorAt(rgb,Math.floor((x+0.5)*280/160),Math.floor((y+0.5)*192/120)) :
                view==='balanced' ? reduce(rgb,src,x,y) : colorAt(rgb,src[x],y+72);
            data[p]=(color&3)*85;
            data[p+1]=((color>>2)&3)*85;
            data[p+2]=(color>>4)*85;
            data[p+3]=255;
        }
    }
    if(view!=='fit') {
        for(let y=112;y<120;y++) for(let x=0;x<160;x++){
            const p=4*(y*160+x), r=x>=80, u=r?159-x:x;
            // One pip per HP. Keep both bars visible even when off camera.
            const hp=r?hp2:hp1, step=hp>19?3:hp>15?4:5;
            const lit=u>=2 && u<2+step*hp && (u-2)%step<=Math.min(step-2,2-Math.abs(y-116));
            data[p]=lit?(r?0:255):0; data[p+1]=lit?(r?170:85):0; data[p+2]=lit?(r?255:0):0;
        }
    }
    return data;
}
