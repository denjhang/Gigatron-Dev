// All controller events go through the original keyboard latch. Neither
// manual play nor the demonstration writes RAM or chooses a scene.
export const HZ=1023000;
export const IDLE=5000;

export class TitleClock {
    held=new Set();
    constructor(now){this.reset(now);}
    reset(now){this.deadline=now+IDLE;}
    input(code,down,now){
        if(down)this.held.add(code);
        else this.held.delete(code);
        this.reset(now);
    }
    clear(now){this.held.clear();this.reset(now);}
    remaining(now){return this.held.size?IDLE:Math.max(0,this.deadline-now);}
}

// Runs at five key events per second of emulated time. i counts tenths
// of a second after the cliff load, independent of requestAnimationFrame.
const RIGHT=21, LEFT=8, STANCE=32, KICK=83, HIGH_PUNCH=81;
function demoKey(m,i){
    const stage=m[0xd0],x=m[0x62],y=m[0x72],guard=m[0xb7];
    if(stage===2 && m[0x3e]===5 && !guard){
        // Approach the portcullis, trigger it at x=29, step back, then
        // stand up and sprint while it is retracting ($A8 = -1).
        if(i<6150)return RIGHT;
        const seq='rrrrrsrrrrrrrrl';
        const key=seq[(i-6150)/2];
        if(key)return key==='r'?RIGHT:key==='l'?LEFT:KICK;
        if(m[0x6f])return RIGHT;
        if(m[0xa8]===255 && m[0xa7]<=135)return STANCE;
        return KICK;
    }
    // Face the diving hawk with a high punch. Break the palace doors
    // with a kick while in stance, before trying to run through.
    if(stage===3 && m[0xb1]===5 && guard && i>8600)return HIGH_PUNCH;
    if(stage===3 && !guard && m[0x84] && x>=25 && x<60){
        if(m[0x6f])return STANCE;
        return x<29?RIGHT:KICK;
    }
    if(stage===3 && guard && m[0x3e]===6 && !m[0x6f])return y-x>10?RIGHT:KICK;
    if(stage===4 && guard && !m[0x6f])return y-x>11?RIGHT:KICK;
    if(m[0x6f])return !guard || (guard===14 && y>34) ? RIGHT : STANCE;
    if(!guard)return STANCE;
    if(stage===1)return y-x>11 ? RIGHT : KICK;
    if(stage===2 && m[0x3e]===5){
        if((i>6000 && x>=24) || (x>=27 && y>=39))return LEFT;
        return y-x>9 ? RIGHT : 'WWSS'.charCodeAt(Math.floor(i/10)%4);
    }
    if(stage===2 && m[0x3e]>=3)return y-x>10?RIGHT:KICK;
    if(y-x>9)return RIGHT;
    return 'SWXWSWSS'.charCodeAt(Math.floor(i/18)%8);
}

export class Campaign {
    constructor(vm){
        this.vm=vm;
        this.start=26400000;
        this.at=0;
        this.tick=0;
        this.endingAt=null;
        this.bootStep=0;
    }
    get finished(){return this.endingAt!==null && this.at-this.endingAt>=20*HZ;}
    tap(key){this.vm.io.keyDown(key);this.vm.io.keyUp();}
    until(cycle){
        const delta=cycle-this.vm.cpu.getCycles();
        if(delta>0)this.vm.cpu.stepCycles(delta);
    }
    // Read the actual Disk II from reset. Ctrl-Q skips the long credit roll.
    // Yield to the browser between slices while the title is visible.
    prepare(){
        const target=[10230000,17200000,this.start][this.bootStep];
        if(!target)return true;
        this.until(Math.min(target,this.vm.cpu.getCycles()+240000));
        if(this.vm.cpu.getCycles()<target)return false;
        this.vm.io.tick();
        if(this.bootStep===0)this.tap(17);
        if(this.bootStep===1)this.tap(75);
        return ++this.bootStep===3;
    }
    advance(cycles,demo){
        this.at+=cycles;
        const period=HZ/10;
        while(this.tick*period<=this.at){
            const i=this.tick++;
            this.until(this.start+i*period);
            if(i<62 || i%2)continue;
            const m=this.vm.bytes;
            // The reunion counter finishes at 20. Let the complete ending
            // theme play before the unattended cabinet returns to its title.
            if(m[0xd0]===4 && m[0x9a]===2 && m[0x3b]===20 && m[0xf7]+256*m[0xf8]===0x110a){
                this.endingAt??=i*period;
                continue;
            }
            if(!m[0xc4])this.tap(75);
            else if(demo)this.tap(demoKey(m,i));
        }
        this.until(this.start+this.at);
        this.vm.io.tick();
    }
}
