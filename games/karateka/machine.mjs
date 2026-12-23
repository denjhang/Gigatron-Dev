import {CPU6502} from './cpu/cpu6502.mjs';
import Apple2IO from './apple/apple2io.mjs';
import DiskII from './apple/cards/disk2.mjs';
import RAM from './apple/ram.mjs';
import ROM from './apple/roms/system/fpbasic.mjs';
import createDOS from './apple/formats/do.mjs';
import {HiresPage2D} from './apple/canvas.mjs';

export function machine({disk,context,onPage=()=>{},onEdge=()=>{}}={}) {
    const cpu=new CPU6502({flavor:'6502'});
    const ram=new RAM(0,0xbf);
    const bytes=ram.getBuffer(0,0xc0);
    bytes.fill(0);
    let active=1;
    const vm={context,hiresMode:true,an3State:true,
        text(){},mixed(){},hires(){},reset(){},setHiresPage(){},
        page(n){ active=n; onPage(n,bytes.subarray(n*8192,n*8192+8192),cpu.getCycles()); }};
    const io=new Apple2IO(cpu,vm);
    const read=io.read.bind(io);
    io.read=(p,i)=>{
        if(p===0xc0 && i===0x30) onEdge(cpu.getCycles());
        return read(p,i);
    };
    for(const device of [ram,io,new ROM()]) cpu.addPageHandler(device);
    if(disk) {
        class LocalDisk extends DiskII { initWorker() {} }
        const drive=new LocalDisk(io,{driveLight(){},label(){},dirty(){}},16);
        io.setSlot(6,drive);
        drive.insertDisk(1,createDOS({name:'Karateka',rawData:disk,volume:254,readOnly:true}));
        cpu.reset();
    }
    const pages=context?[null,1,2].map(n=>n && new HiresPage2D(vm,n,[ram])):null;
    function render(n=active) {
        pages[n].refresh();
        return pages[n].imageData;
    }
    return {cpu,bytes,io,render,get page(){return active;}};
}
