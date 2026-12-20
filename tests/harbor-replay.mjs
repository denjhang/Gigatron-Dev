// Node 24: node tests/harbor-replay.mjs [--gt1 FILE] [--rom FILE | --scroll] [--dump DIR] [--full]
import assert from 'node:assert/strict';
import { createHash } from 'node:crypto';
import { mkdirSync, readFileSync, writeFileSync } from 'node:fs';
import { join } from 'node:path';
import { parseArgs } from 'node:util';
import { Gigatron } from '../emulator/runjs/resources/gigatron.js';
import { Vga, HSYNC, VSYNC } from '../emulator/runjs/resources/vga.js';
import { findSysExec, loadGt1 } from '../emulator/runjs/resources/gt1.js';
import { ROM_128K7S8, ROM_SCROLL, ROM_RUNS } from '../emulator/runjs/resources/profile.js';

const { values } = parseArgs({ options: {
    full: { type: 'boolean' },
    scroll: { type: 'boolean' },
    runs: { type: 'boolean' },
    rom: { type: 'string' }, gt1: { type: 'string' }, dump: { type: 'string' },
} });
const build = new URL('../build/', import.meta.url);
assert([values.rom,values.scroll,values.runs].filter(Boolean).length<=1, 'Choose one ROM');
const variant = values.runs ? 'runs' : values.scroll ? 'scroll' : null;
const rom = readFileSync(values.rom ?? new URL(variant ? 'rom-lab/'+variant+'.rom' : 'emulator/resources/gigatron.rom', build));
const gt1 = readFileSync(values.gt1 ?? new URL('tide-harbor.gt1', build));
const sha256 = data => createHash('sha256').update(data).digest('hex');
assert.equal(sha256(rom), values.runs ? ROM_RUNS : values.scroll ? ROM_SCROLL : ROM_128K7S8,
    'Expected pinned '+(variant??'128k7s8')+' ROM');
const cpu = new Gigatron({ ramAddressWidth: 17 });
const { ram } = cpu;
ram.fill(0); // Override the core's randomized power-on memory.
for (let i = 0; i < cpu.rom.length; i++) cpu.rom[i] = rom.readUInt16BE(i * 2);
const canvas = { getContext: () => ({
    getImageData: () => ({ data: new Uint8ClampedArray(640 * 480 * 4) }),
    putImageData() {},
}) };
const vga = new Vga(canvas, cpu, {
    horizontal: { visible: 640, pulse: 96, backPorch: 48 },
    vertical: { visible: 480, pulse: 8, backPorch: 27 },
});

// As in loader_d.js, let Reset run and replace the second SYS_Exec (Main).
const exec = findSysExec(cpu);
let boots = 0;
for (let i = 0; i < cpu.hz && boots < 2; i++) {
    cpu.tick();
    vga.tick();
    if (cpu.pc === 0xaf || cpu.nextpc === exec) boots++;
}
assert.equal(boots, 2, 'ROM did not reach Main');
loadGt1(cpu, new DataView(gt1.buffer, gt1.byteOffset, gt1.byteLength));

const lines = 521, lineCycles = 200, cruise = values.full ? 24 * 96 : 600;
const samples = Buffer.alloc(lines);
let inIrq = false;
function scan(stats = { vIRQs: 0, notes: 0 }, partial = false) {
    let line = 0;
    for (let cycles = 1; cycles <= lines * lineCycles; cycles++) {
        cpu.tick();
        // Native 128k7s8 ROM PCs: both vIRQ vector reads, vRTI and the low
        // byte lookup in notesTable (one per note, including repeated pitches).
        const pc = cpu.pc;
        if (pc === 0x121e || pc === 0x2169) {
            inIrq = true;
            stats.vIRQs++;
        } else if (pc === 0x04fb) inIrq = false;
        else if (inIrq && pc >= 0x902 && pc < 0x9fb && !(pc & 1)) stats.notes++;

        if (~vga.out & cpu.out & HSYNC) samples[line++] = cpu.outx;
        const sync = vga.out & ~cpu.out & VSYNC;
        vga.tick();
        if (sync) {
            if (!partial) {
                assert.equal(cycles, lines * lineCycles, 'Unexpected VSYNC period');
                assert.equal(line, lines, 'Unexpected HSYNC count');
            }
            return;
        }
    }
    assert.fail('Missing VSYNC');
}

// ROM videoTable: X is the sum of dX up to the pier, Y is the center row page.
function pier() {
    let x = 0;
    for (let y = 0; y <= 118; y++) x += ram[0x101 + 2 * y];
    return x & 255;
}
const page = () => ram[0x100 + 2 * 60];
scan(undefined, true); // Drop the partial frame containing the load.
let warmup = 0;
while (!pier()) {
    assert(++warmup <= 360, 'No foreground scroll after GT1 load');
    scan();
}

function picture() {
    // Top-left sample of each 4x4 VGA cell, packed as 00BBGGRR.
    const frame = Buffer.alloc(160 * 120), p = vga.pixels;
    for (let y = 0; y < 120; y++) {
        for (let x = 0, i = y * 4 * 640 * 4; x < 160; x++, i += 16) {
            frame[y * 160 + x] = (p[i] + 4 * p[i + 1] + 16 * p[i + 2]) / 85;
        }
    }
    return frame;
}

const video = [], audio = [], lead = [];
const leadKey = () => ram[0x1fc] + 128 * ram[0x1fd];
let previous = picture();
function run(count, buttons = 0, capture = false) {
    cpu.inReg = 255 ^ buttons;
    const s = { frames: count, changed: 0, dx: 0, vIRQs: 0, notes: 0,
        activeFrames: [0, 0, 0, 0], audioFrames: 0 };
    for (let n = 0; n < count; n++) {
        const x = pier();
        scan(s);
        if (lead.length < cruise) lead.push(leadKey());
        s.dx += ((pier() - x + 128) & 255) - 128;
        const frame = picture();
        if (!previous.equals(frame)) s.changed++;
        previous = frame;
        if (samples.some(v => v !== samples[0])) s.audioFrames++;
        for (let c = 0; c < 4; c++) {
            const key = (c + 1) * 256 + 0xfc;
            if (ram[0x2c] && (ram[0x21] & 3) === 3 && (ram[key] || ram[key + 1])) s.activeFrames[c]++;
        }
        if (capture) {
            if (values.full || n % 3 === 0) video.push(frame);
            audio.push(Buffer.from(samples));
        }
    }
    return s;
}

function dump(dir) {
    // Unsigned PCM8, one unfiltered outx latch per line (31250 Hz).
    const pcm = Buffer.concat(audio), rate = cpu.hz / lineCycles;
    const header = Buffer.alloc(44);
    header.write('RIFF'); header.writeUInt32LE(pcm.length + 36, 4);
    header.write('WAVEfmt ', 8); header.writeUInt32LE(16, 16);
    header.writeUInt16LE(1, 20); header.writeUInt16LE(1, 22);
    header.writeUInt32LE(rate, 24); header.writeUInt32LE(rate, 28);
    header.writeUInt16LE(1, 32); header.writeUInt16LE(8, 34);
    header.write('data', 36); header.writeUInt32LE(pcm.length, 40);
    mkdirSync(dir, { recursive: true });
    writeFileSync(join(dir, 'frames.raw'), Buffer.concat(video));
    writeFileSync(join(dir, 'outx.wav'), Buffer.concat([header, pcm]));
}

const auto = run(cruise, 0, !!values.dump);
console.log('GT1 SHA256', sha256(gt1), 'warmup frames', warmup);
console.log('Cruise', auto, 'px/frame', auto.dx / cruise);
if (values.dump) dump(values.dump);

// The first F# scoops up to pitch; the following D oscillates on both sides.
function checkGesture(note, cents) {
    const keys = cents.map(c => Math.round(440 * 32768 / 7812.5 * 2 ** ((note - 69 + c / 100) / 12)));
    const start = lead.indexOf(keys[1]);
    assert(start >= 2, `Missing WV gesture on note ${note}`);
    assert.deepEqual(keys.map((_, i) => lead[start - 2 + 2 * i]), keys);
}
checkGesture(78, [-85, -58, -34, -16, -6, 0]);
checkGesture(74, [0, 12, 21, 10, -10, -21, -12, 0]);
if (values.full) {
    for (let i = 0; i < cruise; i++) {
        scan();
        assert.equal(leadKey(), lead[i], `Lead pitch changed on loop at frame ${i}`);
    }
    previous = picture();
}

// Measure after release to distinguish persistent direction and edge-triggered toggles.
function tap(button, count = 48) {
    run(8, button);
    run(4);
    return run(count);
}
const RIGHT = 1, LEFT = 2, DOWN = 4, UP = 8, START = 16, A = 128;
const left = tap(LEFT), right = tap(RIGHT);
const center = page();
run(64, UP);
const up = page();
run(112, DOWN);
const down = page();
run(56, UP);
const paused = tap(START), resumed = tap(START);
const off = tap(A), on = tap(A, 120);
console.log('Controls', { left: left.dx, right: right.dx, pages: [center, up, down],
    paused: paused.changed, resumed: resumed.changed, off: off.audioFrames, on: on.audioFrames });
assert.equal(auto.changed, cruise, 'Cruise should change on every physical refresh');
assert.equal(auto.dx, cruise, 'Expected one foreground pixel per physical refresh');
assert(left.dx < 0 && right.dx > 0, 'Left/right should persist after release');
assert(up < center && center < down, 'Up/down should pan across center');
assert(paused.changed === 0 && paused.dx === 0, 'Start should freeze the scene');
assert(resumed.changed > 0 && resumed.dx > 0, 'Start should resume scrolling');
assert(auto.vIRQs > 1 && auto.notes > 4 && auto.activeFrames.every(Boolean) && auto.audioFrames > 0,
    'Expected vIRQ notes, activity on all four channels and varying outx');
assert(resumed.audioFrames && !off.notes && !off.audioFrames && off.dx > 0,
    'A should silence music without stopping cruise');
assert(on.notes && on.audioFrames && on.dx > 0, 'A should restart music without stopping cruise');
