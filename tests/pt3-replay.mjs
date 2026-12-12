// Node 24: node tests/pt3-replay.mjs [--gt1 build/pt3-02.gt1] [--song 2] [--high]
//   [--frames N] [--loop] [--dump DIR] [--controls]
// --frames counts complete VSYNC periods after setup (600; with --loop, a 36000-frame cap).
import assert from 'node:assert/strict';
import { createHash } from 'node:crypto';
import { closeSync, mkdirSync, openSync, readFileSync, writeFileSync, writeSync } from 'node:fs';
import { join } from 'node:path';
import { fileURLToPath } from 'node:url';
import { parseArgs } from 'node:util';
import { Gigatron } from '../emulator/runjs/resources/gigatron.js';
import { Vga, HSYNC, VSYNC } from '../emulator/runjs/resources/vga.js';
import { findSysExec, loadGt1 } from '../emulator/runjs/resources/gt1.js';
import { ROM_128K7S8, validMap } from '../emulator/runjs/resources/profile.js';

const { values } = parseArgs({ options: {
    gt1: { type: 'string' }, frames: { type: 'string' }, song: { type: 'string' },
    high: { type: 'boolean' }, dump: { type: 'string' }, controls: { type: 'boolean' },
    loop: { type: 'boolean' }, summary: { type: 'boolean' },
} });
const lines = 521, lineCycles = 200, frameCycles = lines * lineCycles;
const budget = Number(values.frames ?? (values.loop ? 36000 : 600));
const song = Number(values.song ?? 1);
assert(Number.isSafeInteger(budget) && budget > 0, '--frames must be a positive integer');
assert(Number.isInteger(song) && song >= 1 && song <= 256, '--song must be 1-based (1..256)');
assert(!values.dump || budget * lines + 37 <= 0xffffffff, 'Capture would exceed RIFF size limit');

const build = fileURLToPath(new URL('../build/', import.meta.url));
const path = values.gt1 ?? join(build, 'pt3.gt1');
const gt1 = readFileSync(path);
const map = JSON.parse(readFileSync(path + '.map.json', 'utf8'));
const sha256 = data => createHash('sha256').update(data).digest('hex');
const hash = sha256(gt1);
assert(validMap(map, hash), `Invalid or stale ${path}.map.json`);
function address(name, size = 1) {
    const matches = map.fragments.filter(f => f.kind !== 'CODE' && f.name.replace(/^_+|_+$/g, '') === name);
    assert(matches.length === 1 && matches[0].end - matches[0].start >= size,
        `Expected one ${size}-byte ${name} in ${path}.map.json`);
    return matches[0].start;
}
const ticks = address('ticks', 2), index = address('song_index'), paused = address('paused');
const high = address('high'), ready = address('ready'), loops = values.loop ? address('loops') : null;
const rom = readFileSync(join(build, 'emulator/resources/gigatron.rom'));
assert.equal(sha256(rom), ROM_128K7S8, 'Expected 128k7s8 ROM');
const cpu = new Gigatron({ ramAddressWidth: 17 });
const { ram } = cpu;
ram.fill(0);
for (let i = 0; i < cpu.rom.length; i++) cpu.rom[i] = rom.readUInt16BE(i * 2);
const canvas = { getContext: () => ({
    getImageData: () => ({ data: new Uint8ClampedArray(640 * 480 * 4) }),
    putImageData() {},
}) };
const vga = new Vga(canvas, cpu, {
    horizontal: { visible: 640, pulse: 96, backPorch: 48 },
    vertical: { visible: 480, pulse: 8, backPorch: 27 },
});
const sampleRate = cpu.hz / lineCycles;
const samples = Buffer.alloc(lines);

// Replace Main, not Reset, as in loader_d.js and harbor-replay.mjs.
const exec = findSysExec(cpu);
let boots = 0;
for (let i = 0; i < cpu.hz && boots < 2; i++) {
    cpu.tick();
    vga.tick();
    if (cpu.pc === 0xaf || cpu.nextpc === exec) boots++;
}
assert.equal(boots, 2, 'ROM did not reach Main');
loadGt1(cpu, new DataView(gt1.buffer, gt1.byteOffset, gt1.byteLength));

// Measure from advance() entry to the first vCPU fetch back in main. This
// includes the ROM's interleaved video time but excludes the scheduling wait.
const entry = map.fragments.find(f => f.name === 'advance' && f.kind === 'CODE').start;
const mainCode = new Uint8Array(65536);
for (const f of map.fragments) {
    if (f.kind === 'CODE' && f.name === 'main') mainCode.fill(1, f.start, f.end);
}
const decodeCycles = [], gaps = [];
let decodeStart = 0;
function scan(measure = false, partial = false) {
    let line = 0, low = ram[ticks];
    for (let cycle = 1; cycle <= frameCycles; cycle++) {
        if (measure && cpu.pc === 0x307) {
            const pc = cpu.y * 256 + cpu.x;
            if (pc === entry) decodeStart = frames * frameCycles + cycle;
            else if (decodeStart && mainCode[pc]) {
                decodeCycles.push(frames * frameCycles + cycle - decodeStart);
                decodeStart = 0;
            }
        }
        cpu.tick();
        // A word store can straddle VSYNC. Observe only the low-byte write of
        // each ++ticks, including ff -> 00, never a torn or repeated word.
        if (measure && low !== ram[ticks]) {
            const next = ram[ticks];
            if (next === ((low + 1) & 255)) recordTick(frames * frameCycles + cycle);
            else anomaly(`tick counter jumped ${low} -> ${next}`);
            low = next;
        }
        if (~vga.out & cpu.out & HSYNC) samples[line++] = cpu.outx;
        const sync = vga.out & ~cpu.out & VSYNC;
        vga.tick();
        if (sync) {
            if (!partial) {
                assert.equal(cycle, frameCycles, 'Unexpected VSYNC period');
                assert.equal(line, lines, 'Unexpected HSYNC count');
            }
            return;
        }
    }
    assert.fail(`Missing VSYNC: tick=${ram[ticks]+256*ram[ticks+1]}, lines=${line}, rom=${cpu.pc.toString(16)}, vPC=${(ram[0x16]+256*ram[0x17]).toString(16)}, videoY=${ram[9]}`);
}

const RIGHT = 1, LEFT = 2, START = 16, A = 128;
const tickWord = () => ram[ticks] | (ram[ticks + 1] << 8);
function waitFor(test, limit, reason) {
    for (let n = 0; n <= limit; n++) {
        if (test()) return n;
        if (n < limit) scan();
    }
    assert.fail(`${reason} after ${limit} frames (song=${ram[index] + 1}, ready=${ram[ready]}, ticks=${tickWord()})`);
}
function tap(button, field, label, captureStart = false) {
    const old = ram[field];
    cpu.inReg = 255 ^ button;
    for (let n = 0; n < 8 && ram[field] === old; n++) scan();
    cpu.inReg = 255;
    for (let n = 0; n < 3; n++) scan();
    waitFor(() => ram[field] !== old && ram[ready] === 1, 600, `${label} not acknowledged`);
    // Allow release between successive key presses, but capture the selected
    // song before its very first tick so the leading percussion is included.
    if (field === index && !captureStart) {
        const low = ram[ticks];
        waitFor(() => ram[ticks] !== low && ram[ticks] !== 0, 600, `${label}: no new song ticks`);
    }
}
scan(false, true); // Discard the partial load frame.
const warmup = waitFor(() => ram[ready] === 1, 1200, 'PT3 not ready');
assert.equal(ram[index], 0, 'Expected to start on song 1');
for (let i = 1; i < song; i++) {
    tap(RIGHT, index, 'Right', i === song - 1 && !values.high);
    assert.equal(ram[index], i, `Cannot select song ${i + 1}`);
}
if (values.high) tap(A, high, 'A');
assert.equal(ram[high], Number(!!values.high), 'Unexpected octave');
assert.equal(ram[paused], 0, 'Playback paused at startup');
// Take a fresh baseline after the last song reset / control, not at boot.
const initialTicks = tickWord(), initialLoops = values.loop ? ram[loops] : 0;
console.log('GT1', path, hash, { warmup, song, high: ram[high], initialTicks, budget });

function picture() {
    // One byte per 4x4 VGA cell: 160x120, 00BBGGRR, row-major.
    const frame = Buffer.alloc(160 * 120), p = vga.pixels;
    for (let y = 0; y < 120; y++) {
        for (let x = 0, i = y * 4 * 640 * 4; x < 160; x++, i += 16) {
            frame[y * 160 + x] = (p[i] + 4 * p[i + 1] + 16 * p[i + 2]) / 85;
        }
    }
    return frame;
}
function wavHeader(size) {
    // PCM8 mono, one unfiltered OUTX latch per scanline. Pad odd RIFF chunks.
    const h = Buffer.alloc(44);
    h.write('RIFF'); h.writeUInt32LE(36 + size + (size & 1), 4);
    h.write('WAVEfmt ', 8); h.writeUInt32LE(16, 16);
    h.writeUInt16LE(1, 20); h.writeUInt16LE(1, 22);
    h.writeUInt32LE(sampleRate, 24); h.writeUInt32LE(sampleRate, 28);
    h.writeUInt16LE(1, 32); h.writeUInt16LE(8, 34);
    h.write('data', 36); h.writeUInt32LE(size, 40);
    return h;
}

const key = base => (ram[base + 2] & 127) + 128 * ram[base + 3]; // base = channel.wavA
const noiseOn = () => ram[0x2c] && (ram[0x21] & 3) === 3 && key(0x4fa) &&
    (ram[0x4fb] & 3) === 0 && ram[0x4fa] < 127;
let frames = 0, count = 0, noiseTicks = 0, noiseFrames = 0, audioFrames = 0;
let lastCycle = 0, maxGap = 0, anomalies = 0;
const bySecond = Array(10).fill(0), examples = [];
function anomaly(reason, frame = frames + 1) {
    anomalies++;
    if (examples.length < 8) examples.push(`frame ${frame}: ${reason}`);
}
const pitches = createHash('sha256');
const chord = Buffer.alloc(6);
let buzzTicks = 0;
function recordTick(cycle) {
    count++;
    let saw = false;
    for (let i = 0; i < 3; ++i) {
        const addr = 0x1fa + i * 256;
        const k = key(addr);
        chord.writeUInt16LE(k, i * 2);
        if (k && ram[addr + 1] === 3) saw = true;
    }
    pitches.update(chord);
    if (saw) buzzTicks++;
    const second = Math.floor((cycle - 1) / cpu.hz);
    if (second < bySecond.length) bySecond[second]++;
    if (noiseOn()) noiseTicks++;
    if (lastCycle) {
        const gap = cycle - lastCycle;
        gaps.push(gap);
        maxGap = Math.max(maxGap, gap);
        // A 50 Hz tick can straddle two 60 Hz refreshes. Allow four scanlines
        // for polling and the final register writes; report the exact maximum too.
        if (gap > 2 * frameCycles + 4 * lineCycles) anomaly(`tick gap ${(gap / frameCycles).toFixed(3)} frames`);
    }
    lastCycle = cycle;
    if (count <= 12) {
        const tones = [0x1fa, 0x2fa, 0x3fa].map(base => {
            const k = key(base), hz = k * sampleRate / 4 / 32768;
            return `${k}/${hz.toFixed(2)}/${ram[base + 1]}/${ram[base]}`;
        });
        console.log(`tick ${count} frame ${frames + 1} GT1-3 key/Hz/wavX/wavA: ${tones.join('  ')}  noise=${+!!noiseOn()}`);
    }
}

let wav, looped = false;
const opening = [];
if (values.dump) {
    mkdirSync(values.dump, { recursive: true });
    wav = openSync(join(values.dump, 'outx.wav'), 'w');
}
try {
    if (values.dump) writeFileSync(wav, wavHeader(0));
    while (frames < budget) {
        const before = count;
        scan(true);
        if (count - before > 1) anomaly(`${count - before} ticks in one VSYNC period`);
        assert.equal(ram[index], song - 1, 'Unexpected song change during measurement');
        assert.equal(ram[paused], 0, 'Unexpected pause during measurement');
        if (noiseOn()) noiseFrames++;
        if (samples.some(v => v !== samples[0])) audioFrames++;
        if (values.dump) {
            writeFileSync(wav, samples);
            if (frames < 120) opening.push(picture());
        }
        frames++;
        if (values.loop && ram[loops] !== initialLoops) {
            looped = true;
            break;
        }
    }
} finally {
    if (values.dump) {
        const size = frames * lines;
        if (size & 1) writeFileSync(wav, Buffer.alloc(1));
        writeSync(wav, wavHeader(size), 0, 44, 0);
        closeSync(wav);
    }
}
if (values.dump) {
    writeFileSync(join(values.dump, 'frames.raw'), Buffer.concat(opening));
    writeFileSync(join(values.dump, 'last.raw'), picture());
}
const seconds = frames * frameCycles / cpu.hz;
const tail = frames - lastCycle / frameCycles;
if (tail > 2 + 4 / lines) anomaly(`no tick for final ${tail.toFixed(3)} frames`, frames);
function timings(samples) {
    const ms = samples.map(n => n * 1000 / cpu.hz).sort((a, b) => a - b);
    const pct = p => +(ms[Math.floor((ms.length - 1) * p)] ?? 0).toFixed(3);
    return {min: pct(0), median: pct(.5), p99: pct(.99), max: pct(1)};
}
const gapMs = timings(gaps), decodeMs = timings(decodeCycles);
const late = gaps.filter(n => Math.abs(n - cpu.hz / 50) > cpu.hz / 1000).length;
console.log('Timing (ms)', {gapMs, decodeMs, outside1ms: late});
console.log('Playback', {
    frames, seconds, ticks: count, ticksPerSecond: +(count / seconds).toFixed(4),
    firstFullSeconds: bySecond.slice(0, Math.floor(seconds)),
    maxGapFrames: +(maxGap / frameCycles).toFixed(4), maxGapMs: +(maxGap * 1000 / cpu.hz).toFixed(3),
    noiseTicks, noiseFrames, audioFrames, anomalies, examples, ...(values.loop && { looped }),
});
if (values.summary) console.log(JSON.stringify({song, initialTicks, count, frames, audioFrames,
    buzzTicks, gapMs, decodeMs, late, maxGapMs: maxGap * 1000 / cpu.hz, pitchHash: pitches.digest('hex')}));
assert(count || frames < 3, 'No music ticks');
if (values.loop) assert(looped, `No loop within ${budget} frames; increase --frames`);

if (values.controls) {
    tap(START, paused, 'Start (pause)');
    assert.equal(ram[paused], 1);
    const frozen = tickWord();
    for (let n = 0; n < 30; n++) {
        scan();
        assert.equal(tickWord(), frozen, 'Ticks advanced while paused');
    }
    tap(START, paused, 'Start (resume)');
    assert.equal(ram[paused], 0);
    waitFor(() => tickWord() !== frozen, 60, 'Playback did not resume');
    tap(RIGHT, index, 'Right');
    const next = ram[index] + 1;
    assert(next === song + 1 || next === 1, 'Right did not select next song');
    tap(LEFT, index, 'Left');
    assert.equal(ram[index], song - 1, 'Left did not return to selected song');
    const restored = tickWord();
    waitFor(() => tickWord() !== restored, 60, 'Playback stopped after switching songs');
    console.log('Controls OK', { pausedTicks: frozen, resumed: true, songs: [song, next, song] });
}
