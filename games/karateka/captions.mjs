// Four by six GT letters for the two captions that cannot survive the
// 280-to-160 reduction. Transcribed from the supplied title and ending pages.
const shapes={
    A:'699f99',B:'e9e99e',C:'698896',D:'e9999e',E:'f8e88f',F:'f8e888',
    G:'698b96',H:'99f999',I:'722227',J:'711196',K:'9acaa9',L:'88888f',
    M:'9ff999',N:'9ddbb9',O:'699996',P:'e99e88',Q:'6999b7',R:'e99ea9',
    S:'78611e',T:'f44444',U:'999996',V:'999966',W:'999ff9',X:'996699',
    Y:'996444',Z:'f1248f','!':'444404','.':'000004',',':'000048',
    1:'262227',9:'699716',8:'696996',4:'399f11',' ':'000000'
};
const lines=[
    'AND SO THIS ADVENTURE ENDS. THE',
    'EVIL AKUMA LIES VANQUISHED, THE',
    'BEAUTIFUL MARIKO SAFE IN YOUR',
    'ARMS. FOR THE FIRST TIME IN',
    'MEMORY, THE COUNTRY BASKS IN',
    'THE SUNLIGHT OF PEACE. BUT',
    'BEWARE! FOR THE KARATEKA THERE',
    'IS ALWAYS A NEXT TIME. . . .'
];
function text(pixels,line,y,color){
    let x=Math.floor((161-line.length*5)/2);
    if(x<0)throw new Error('Caption too wide: '+line);
    for(const letter of line){
        if(!shapes[letter])throw new Error('No glyph: '+letter);
        for(let j=0;j<6;j++){
            const bits=parseInt(shapes[letter][j],16);
            for(let i=0;i<4;i++)if(bits&(8>>i))pixels[160*(y+j)+x+i]=color;
        }
        x+=5;
    }
}
export function credit(pixels){
    pixels.fill(0,108*160);
    text(pixels,'COPYRIGHT 1984 JORDAN MECHNER',110,63);
    return pixels;
}
export function ending(){
    const pixels=Buffer.alloc(19200);
    lines.forEach((line,i)=>text(pixels,line,20+10*i+(i>=4?4:0),i>=6?7:63));
    return pixels;
}
