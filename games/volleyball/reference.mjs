// Offline MSX1 reference harness. Use only a trusted local WebMSX source tree.
import { readFileSync, mkdirSync, writeFileSync } from 'node:fs';
import { decode, decodeLine, TileCache, sampleAt } from './screen.mjs';
import { join } from 'node:path';
import { createHash } from 'node:crypto';
import { inflateRawSync } from 'node:zlib';
import { fileURLToPath } from 'node:url';
import { runInNewContext } from 'node:vm';

const root = fileURLToPath(new URL('../../', import.meta.url));
const webmsx = process.argv[2] || process.env.WEBMSX_ROOT;
if (!webmsx) throw Error('Pass the local WebMSX source directory or set WEBMSX_ROOT');
const src = join(webmsx, 'src');
const cart = readFileSync(process.argv[3] || join(root, 'games/Attack Four Volleyball (Japan).rom'));
const sha1 = data => createHash('sha1').update(data).digest('hex');
if (sha1(cart) !== 'c5f1897c416f62cd58cd6257282e3428155cd698') throw Error('Unexpected cartridge');
const out = join(root, 'build/volleyball/webmsx');
mkdirSync(out, {recursive: true});

let screen;
const canvas = {
    createImageData: (w, h) => ({data: new Uint8ClampedArray(w * h * 4)}),
    putImageData(image) {screen = new Uint32Array(image.data.buffer);}
};
const env = { console, window: {}, document: {createElement: () => ({getContext: () => canvas})} };
for (const file of [
    'WMSX', 'util/Util', 'msx/machine/Machine', 'msx/machine/DeviceMissing',
    'msx/cpu/CPU', 'msx/video/VideoStandard', 'msx/video/VideoSignal', 'msx/video/ColorCache',
    'msx/video/VDPCommandProcessor', 'msx/video/VDP', 'msx/ppi/PPI',
    'msx/audio/AudioTables', 'msx/audio/AudioSignal', 'msx/audio/PSGAudio', 'msx/audio/PSG'
]) {
    const filename = join(src, 'main', file + '.js');
    runInNewContext(readFileSync(filename, 'utf8'), env, {filename});
}
const {WMSX, wmsx} = env;
WMSX.MACHINE = 'MSX1J';
const files = readFileSync(join(src, 'runtime/sysfiles/CompressedSystemFiles.js'), 'utf8');
const bios = inflateRawSync(Buffer.from(files.match(/"MSX1_JAP\.bios":\s*"([^"]+)"/)[1], 'base64'));
if (bios.length !== 32768 || sha1(bios) !== 'df48902f5f12af8867ae1a87f255145f0e5e0774')
    throw Error('Expected WebMSX 6.0.8 MSX1_JAP BIOS');

const cpu = new wmsx.CPU();
// Use the emulator's own PSG and native clock. Hash samples at the chip output
// before monitor buffering. Keep the local port inputs under the ignored build directory.
WMSX.PSG_PAN = '8';
WMSX.PSG_VOL = 'f';
const psg = new wmsx.PSG(null, null, false);
const events = [], snapshots = [], pcm = [];
let current = -1;
let signal, samples, cursor = 0, chipWrites = 0, selected = 0;
const audio = {
    connectAudioSignal(s) {
        signal = s;
        signal.setFps(60);
        signal.setAudioMonitorBufferSize(4096);
        samples = new Float32Array(Math.floor(signal.getSampleRate() / 60));
        signal.audioFinishFrame();
    },
    getBUSCycles: () => cpu.getBUSCycles(),
    audioClockPulse32: () => signal.audioClockPulse()
};
psg.setAudioSocket(audio);
const channel = psg.getAudioChannel();
const nextSample = channel.nextSample;
channel.nextSample = () => {
    const value = nextSample.call(channel);
    if (!Number.isFinite(value)) throw Error('Invalid PSG sample');
    samples[cursor++] = value;
    return value;
};
const machine = {
    getAudioSocket: () => audio,
    getVideoClockSocket: () => ({getVSynchNativeFrequency: () => 60})
};
const vdp = new wmsx.VDP(machine, cpu, {vSyncPulse() {}});
let writes = 0;
const ppi = new wmsx.PPI(channel,
    {readKeyboardPort: () => 0xff}, {ledStateChanged() {}});
const ram = new Uint8Array(65536);
const inputs = [], outputs = [];
let slots = 0;
const slot = addr => (slots >> ((addr >>> 14) * 2)) & 3;
const bus = {
    getPrimarySlotConfig: () => slots,
    setPrimarySlotConfig: v => { slots = v; },
    read(addr) {
        switch (slot(addr)) {
        case 0: return bios[addr] ?? 255;
        case 1: return cart[addr - 0x4000] ?? 255;
        case 3: return ram[addr];
        default: return 255;
        }
    },
    write(addr, value) { if (slot(addr) === 3) ram[addr] = value; },
    connectInputDevice(port, fn) { inputs[port] = fn; },
    connectOutputDevice(port, fn) { outputs[port] = fn; },
    input(port) { return inputs[port & 255]?.(port) ?? 255; },
    output(port, value) {
        if ((port & 255) === 0x98) writes++;
        if ((port & 255) === 0xa0) selected = value > 15 ? 0 : value;
        if ((port & 255) === 0xa1 && selected < 14) { chipWrites++; events.push([current, cursor, selected, value]); }
        outputs[port & 255]?.(value, port);
    }
};
for (const device of [cpu, vdp, ppi, psg]) device.connectBus(bus);
cpu.setMachineType(1);
// WebMSX 6.0.8 samples each video line after 130 of its 228 Z80 clocks.
// A secondary VDP would change the MSX1 border timing, so observe the CPU clock.
const pulse = cpu.busClockPulses;
let clocks = 0, observe = false;
cpu.busClockPulses = count => {
    pulse(count);
    clocks = (clocks + count) % 228;
    if (observe && clocks === 130) {
        const y = lineY();
        if (y >= 0 && y < 192) {
            decodeLine(vdp.vram, y, raster);
            lines++;
        }
    }
};
vdp.setMachineType(1);
vdp.setVideoStandard(wmsx.VideoStandard.NTSC);
vdp.getVideoSignal().connectMonitor({newFrame() {}, setDisplayMetrics() {}, setDebugMode() {}});
vdp.videoSignalDisplayStateUpdate(true, false);
for (const device of [ppi, psg, vdp, cpu]) device.powerOn();

const trace = [], cache = new TileCache(), costs = [], poses = new Set();
const variations = new Map();
let prev, compared = 0, flights = 0, ballChecks = 0;
const differences = [], mixed = [];
const palette = vdp.eval('colorPalette');
const registers = vdp.eval('register');
const first = 1550, end = 2400;
const sound = [];
const lineY = vdp.eval('() => currentScanline - frameStartingActiveScanline');
const raster = new Uint8Array(256 * 192);
let lines = 0;
for (let frame = 0; frame < end; frame++) {
    current = frame;
    if (frame === first) observe = true;
    lines = writes = cursor = chipWrites = 0;
    vdp.videoClockPulse();
    signal.audioFinishFrame();
    signal.flush();
    if (cursor !== samples.length || !cursor) throw Error('Audio clock mismatch at ' + frame);
    pcm.push(Buffer.from(new Uint8Array(samples.buffer)));
    sound.push({frame, chipWrites, changes: samples.some(v => v !== samples[0]),
        digest:sha1(new Uint8Array(samples.buffer))});
    if (frame === 300 || frame === first)
        writeFileSync(join(out, frame === 300 ? 'title.vram' : 'court.vram'), vdp.vram.subarray(0,0x4000));
    if (frame < first) continue;
    if (lines !== 192) throw Error('Missing scanlines ' + lines);
    const mem = Buffer.from(vdp.vram.subarray(0, 0x4000));
    snapshots.push(mem);
    const sat = mem.subarray(0x1b00, 0x1b10);
    if (Buffer.from(registers.slice(0,8)).toString('hex') !== '02e006ff03360702')
        throw Error('Unexpected video configuration at ' + frame);
    if (!mem.subarray(0x3800,0x3820).equals(cart.subarray(0x36b0,0x36d0)))
        throw Error('Sprite table mismatch at ' + frame);
    const players = Array.from({length:8}, (_, n) => {
        const addr = 0x1800 + ram[0xee21+2*n] + 256*ram[0xee22+2*n];
        const tiles = [0,1,32,33,64,65].map(off => mem[addr+off]);
        if (tiles.every((id, i) => id === tiles[0]+i)) {
            poses.add(tiles[0]);
            const bytes = [];
            for (const off of [0,1,32,33,64,65]) {
                const base = ((addr+off)&0x300)*8 + mem[addr+off]*8;
                bytes.push(mem.subarray(base,base+8), mem.subarray(base+8192,base+8200));
            }
            const id = sha1(Buffer.concat(bytes));
            if (!variations.has(id)) variations.set(id, {firstFrame:frame, name:tiles[0], id});
        }
        return [addr-0x1800, tiles[0], ram[0xee11+n]];
    });
    const dirty = cache.update(mem, prev);
    if (prev) costs.push(dirty);
    const decoded = decode(mem);
    let diff = 0, scanDiff = 0;
    for (let y = 0; y < 192; y++) {
        for (let x = 0; x < 256; x++) {
            const pixel = screen[(y+8)*544+x+8];
            if (pixel !== palette[decoded[y*256+x]]) diff++;
            if (pixel !== palette[raster[y*256+x]]) scanDiff++;
        }
    }
    if (scanDiff) throw Error('WebMSX scanline mismatch at ' + [frame,scanDiff]);
    for (let y = 0; y < 120; y++)
        for (let x = 0; x < 160; x++)
            if (cache.pixels[y*160+x] !== decoded[sampleAt(y)*256+sampleAt(x)])
                throw Error('Dirty draw mismatch at ' + [frame,x,y]);
    if (diff) (writes ? mixed : differences).push([frame,diff]);
    const [x,y,z] = ram.subarray(0xee7b,0xee7e);
    if (!writes) {
        compared++;
        if (ram[0xee7a]) {
            flights++;
            if (sat[4] === ((y-z)&255) && sat[8] === sat[4] && sat[12] === y
                && sat[5] === x && sat[9] === x && sat[13] === x) ballChecks++;
        }
    }
    trace.push({frame, writes, diff, dirty, scene:ram[0xee4f], players, x, y, z,
        active:ram[0xee7a], sat:sat.toString('hex'), image:sha1(decoded), raster:sha1(raster)});
    if (frame === 1799) {
        writeFileSync(join(out,'sample.vram'),mem);
        writeFileSync(join(out,'sample.gt-index'),cache.pixels);
    }
    prev = mem;
}
costs.sort((a,b)=>a-b);
const info = {bios:sha1(bios),first,end,compared,flights,ballChecks, mixed:mixed.length,
    sameNameUpdates:cache.sameNameUpdates, poseVariants:variations.size, idleFrames:costs.filter(n => !n).length,
    differences, cachedTiles:cache.tiles.size, poses:[...poses].sort((a,b)=>a-b),
    meanCells:costs.reduce((a,b)=>a+b,0)/costs.length,
    p95Cells:costs[Math.floor(costs.length*0.95)], maxCells:costs.at(-1),
    digest:sha1(JSON.stringify(trace))};
writeFileSync(join(out,'trace.json'),JSON.stringify({info,variants:[...variations.values()],trace}));
console.log(info);
const soundInfo = {frames:sound.length, sampleRate:signal.getSampleRate(),
    samplesPerFrame:samples.length, active:sound.filter(s => s.changes).length,
    writes:sound.reduce((n,s) => n+s.chipWrites,0),
    digest:sha1(JSON.stringify(sound))};
console.log(soundInfo);
writeFileSync(join(out,'audio.json'), JSON.stringify({info:soundInfo,sound}));
if (soundInfo.digest !== 'd5f9a96da46009e10fd6cc7b61b9a988d177cc5f')
    throw Error('WebMSX PSG reference changed. Inspect audio.json and emulator version.');
if (!compared || !flights || differences.length || ballChecks !== flights
    || info.digest !== 'e440e3fff3546346838adf47e09590239dfa2117')
    throw Error('Reference check failed. Inspect the local trace and WebMSX version.');

writeFileSync(join(out,'events.json'),JSON.stringify(events));
writeFileSync(join(out,'demo.vram'),Buffer.concat(snapshots));
writeFileSync(join(out,'mono.f32'),Buffer.concat(pcm));
