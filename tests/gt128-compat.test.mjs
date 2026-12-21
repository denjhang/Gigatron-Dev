import test from 'node:test';
import assert from 'node:assert/strict';
import {Gigatron} from '../emulator/runjs/resources/gigatron.js';
import {Spi} from '../emulator/runjs/resources/spi.js';
import {loadGt1} from '../emulator/runjs/resources/gt1.js';
import {canProfile,romVersion,ROM_SCROLL,ROM_ROWS3,ROM_RUNS,ROM_UNPACK,ROM_PAIRS,ROM_PLACE,ROM_COMPACT,ROM_128K7S8} from '../emulator/runjs/resources/profile.js';
import {category} from '../emulator/runjs/resources/library.js';

test('the library preserves music collections and separates games and ROMs',()=>{
    for(const name of ['pator-02.gt1','sergey-bulba-2024-01.gt1','comet.gt1','music-chord.gt1','pt3.gt1'])
        assert.equal(category({name}), '音乐');
    assert.equal(category({name:'album.gt1',tracks:['First']}),'音乐');
    assert.equal(category({name:'contra-runs.gt1',tracks:[]}), '游戏');
    assert.equal(category({name:'RUNS.ROM'}), 'ROM');
});

test('GTB3 stages only the fourth bank and validates size before writing RAM',()=>{
    const ordinary=[2,0,1,42,0,2,0];
    const file=Uint8Array.from([...ordinary,71,84,66,51,...new Uint8Array(32768).fill(37)]);
    const cpu=new Gigatron({ramAddressWidth:17});
    cpu.ram.fill(17);
    for(const [size,ram] of [[file.length-1,cpu.ram],[file.length,new Uint8Array(65536)]]){
        const before=ram.slice();
        assert.throws(()=>loadGt1({ram},new DataView(file.buffer,0,size)),/GTB3/);
        assert.deepEqual(ram,before);
    }
    loadGt1(cpu,new DataView(file.buffer,0,ordinary.length));
    assert.equal(cpu.ram[0x18000],17);
    assert.equal(loadGt1(cpu,new DataView(file.buffer)).entry,512);
    assert.equal(cpu.ram[512],42);
    assert(cpu.ram.subarray(0x8000,0x18000).every(v=>v===17));
    assert(cpu.ram.subarray(0x18000).every(v=>v===37));
});

test('GTB3 replay requires both opt-ins and reuses the unmodified input',()=>{
    const cpu=new Gigatron({ramAddressWidth:17});
    const data=new Uint8Array(11+32768);
    data.set([2,0,1,42,0,2,0,71,84,66,51]);
    const boot=(allowReplay)=>loadGt1(cpu,new DataView(data.buffer),{allowReplay});
    assert.equal(boot(true).replayRequested,undefined);
    data.set([82,76,68,49],11+40);
    const status=0x18000+44;
    assert.equal(boot(false).replayRequested,undefined);
    assert.equal(cpu.ram[status],0);
    const {replayRequested}=boot(true);
    assert.equal(cpu.ram[status],1);
    assert.equal(replayRequested(),false);
    cpu.ram[status]=2;
    assert(replayRequested());
    cpu.ram[512]=0;
    cpu.ram[0x18300]=1;
    assert.equal(data[11+44],0);
    assert.equal(boot(true).replayRequested(),false);
    assert.equal(cpu.ram[512],42);
    assert.equal(cpu.ram[0x18300],0);
    data[11+44]=2;
    assert.equal(boot(true).replayRequested,undefined);
});

test('loaded ROM versions are derived from content hashes',()=>{
    assert.match(romVersion(ROM_COMPACT),/Compact.*ABI 1/);
    assert(canProfile(ROM_COMPACT));
    assert.match(romVersion(ROM_PLACE),/Place.*ABI 1/);
    assert(canProfile(ROM_PLACE));
    assert.match(romVersion(ROM_PAIRS),/Pairs.*ABI 1/);
    assert(canProfile(ROM_PAIRS));
    assert.match(romVersion(ROM_UNPACK),/Unpack.*ABI 1/);
    assert(canProfile(ROM_UNPACK));
    assert.equal(romVersion(ROM_128K7S8),'128k7s8 · 标准版');
    assert.match(romVersion(ROM_RUNS),/Runs.*ABI 1/);
    assert.match(romVersion(ROM_ROWS3),/Rows3/);
    assert.match(romVersion(ROM_SCROLL),/Scroll/);
    assert.match(romVersion('abcd1234'.repeat(8)),/未知版本.*abcd1234/);
});

test('the monitor accepts only the pinned fetch layouts',()=>{
    assert(canProfile(ROM_ROWS3));
    assert(canProfile(ROM_RUNS));
    assert(canProfile(ROM_SCROLL));
    assert(canProfile(ROM_128K7S8));
    assert(!canProfile(''));
    assert(!canProfile('0'.repeat(64)));
});

const gt1 = (...bytes) => new DataView(Uint8Array.from(bytes).buffer);

test('dev7 initializes user RAM only after validation and before explicit segments', () => {
    const ram = new Uint8Array(131072).fill(0x99);
    ram[0x21] = 0xf8;
    const cpu = {ram};
    const before = ram.slice();
    assert.throws(() => loadGt1(cpu, gt1(2, 0, 2, 1)));
    assert.deepEqual(ram, before);
    loadGt1(cpu, gt1(0, 0x36, 1, 42, 0, 2, 0));
    assert.equal(ram[0x11], 255);
    assert.equal(ram[0x21], 0xfb);
    assert.equal(ram[0x35], 0x99);
    assert.equal(ram[0x36], 42);
    assert.equal(ram[0x37], 0);
    assert.equal(ram[0x80], 1);
    assert.equal(ram[0xff], 0);
    assert.equal(ram[0x100], 0x99);
    assert.equal(ram[0x8100], 0x99);
});

test('zero exec uses a HALT stub and leaves older ROM user RAM alone', () => {
    const cpu = {ram:new Uint8Array(65536).fill(0x48)};
    const loaded = loadGt1(cpu, gt1(2, 0, 1, 42, 0, 0, 0));
    assert.equal(loaded.entry, 0x22);
    assert.deepEqual([...cpu.ram.slice(0x22,0x24)], [0xb4,0x80]);
    for(const reg of [0x16,0x1a])assert.deepEqual([...cpu.ram.slice(reg,reg+2)], [0x20,0]);
    assert.equal(cpu.ram[0x36], 0x48);
});

test('SPI sees one clock edge per transition, including after a CPU reset', () => {
    const cpu = new Gigatron({ramAddressWidth:17});
    const sd = new Spi(cpu,0);
    const received = [];
    let selected = 0;
    sd.spiselect = () => {selected++;return 0xa5;};
    sd.spibyte = byte => {received.push(byte);return 0xff;};
    function drive(ctrl){
        cpu.ctrl = ctrl;
        sd.tick();
        sd.tick();
    }
    for (const byte of [0x83,0x7e]){
        drive(0x78);
        let reply = 0;
        for(let bit=7;bit>=0;bit--){
            const pins = 0x78 | ((byte>>bit)&1)<<15;
            drive(pins|1);
            reply = (reply<<1) | (cpu.miso&1);
            drive(pins);
        }
        assert.equal(reply,0xa5);
        cpu.reset();
        sd.tick();
    }
    assert.deepEqual(received,[0x83,0x7e]);
    assert.equal(selected,2);
});
