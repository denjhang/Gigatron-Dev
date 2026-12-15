// Node 24: node tests/pt3-replay.mjs [--gt1 build/pt3-02.gt1] [--song 2] [--high | --low] [--classic | --buzz wt|saw|wa|wx|ax] [--trace FILE] [--edges FILE] [--gate-times FILE]
//   [--frames N] [--mode 0..3] [--loop] [--dump DIR] [--controls] [--scroll] [--rapid] [--visual]
//   [--start-every N] [--tick-cycles FILE]   N in frames, first press after N frames.
// --frames counts complete VSYNC periods after setup (600; --loop caps at 36000, or 120000 in mode 0).
import assert from 'node:assert/strict';
import { createHash } from 'node:crypto';
import { closeSync, mkdirSync, openSync, readFileSync, writeFileSync, writeSync } from 'node:fs';
import { join } from 'node:path';
import { fileURLToPath } from 'node:url';
import { parseArgs } from 'node:util';
import { Gigatron } from '../emulator/runjs/resources/gigatron.js';
import { Vga, HSYNC, VSYNC } from '../emulator/runjs/resources/vga.js';
import { findSysExec, loadGt1 } from '../emulator/runjs/resources/gt1.js';
import { FrameMeter, ROM_128K7S8, validMap } from '../emulator/runjs/resources/profile.js';

const { values } = parseArgs({ options: {
    gt1: { type: 'string' }, frames: { type: 'string' }, song: { type: 'string' },
    'gate-times': { type: 'string' }, edges: { type: 'string' }, buzz: { type: 'string' }, trace: { type: 'string' }, live: { type: 'string' }, profile: { type: 'string' }, classic: { type: 'boolean' }, high: { type: 'boolean' }, low: { type: 'boolean' }, dump: { type: 'string' }, controls: { type: 'boolean' },
    'settings-test': { type: 'string' }, // synthetic inputs from pt3-settings.py
    scroll: { type: 'boolean' }, rapid: { type: 'boolean' }, loop: { type: 'boolean' },
    'start-every': { type: 'string' }, 'tick-cycles': { type: 'string' },
    visual: { type: 'boolean' }, summary: { type: 'boolean' }, mode: { type: 'string' },
} });
const lines = 521, lineCycles = 200, frameCycles = lines * lineCycles;
const loopBudget = values.mode === '0' ? 120000 : 36000;
const budget = Number(values.frames ?? (values.loop ? loopBudget : 600));
const startEvery = Number(values['start-every'] ?? 0);
if (values['start-every'] !== undefined) {
    assert(Number.isInteger(startEvery) && startEvery >= 8 && startEvery + 8 <= budget,
        '--start-every needs an interval of at least 8 frames and room for one press');
    assert(!values.scroll && !values.controls, 'Measure Start separately from cursor and control tests');
}
assert(values.mode === undefined || /^[0-3]$/.test(values.mode), '--mode must be 0..3');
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
function address(name, size = 1, module) {
    const matches = map.fragments.filter(f => (!module || f.module === module) &&
        f.kind !== 'CODE' && f.name.replace(/^_+|_+$/g, '') === name);
    assert(matches.length === 1 && matches[0].end - matches[0].start >= size,
        `Expected one ${size}-byte ${name} in ${path}.map.json`);
    const start = matches[0].start;
    // _map128ksetup relocates the CPU high window into physical bank 2.
    return start >= 0x8000 && map.fragments.some(f => f.name === '_map128ksetup') ? start + 0x8000 : start;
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
const profile = values.profile ? [] : null;
const starts = new Map();
if (profile) for (const f of map.fragments) {
    if (f.kind === 'CODE' && !starts.has(f.name)) starts.set(f.name, f.start);
}
const functionsAt = new Map([...starts].map(([name, addr]) => [addr, name]));
const laneEntry = map.fragments.find(f => f.name === 'pt_lane')?.start;
const restartAddr = values.visual && map.fragments.some(f=>f.name==='wt_origins') ? address('restart_lane') : 0;
const gateTimes = values['gate-times'] ? [] : null;
const gateEntry = gateTimes && map.fragments.find(f => f.name === 'pt_gate')?.start;
const commitEntry = map.fragments.find(f=>f.name==='pt_commit')?.start;
let triggerLane=0, restartCount=0, nonzeroOrigin=0;
const waitEntry = map.fragments.find(f => f.name === 'pt_wait')?.start;
let laneCalls = 0, pendingLanes = 0, laneBudget = 3, startsThisTick = 0;
// Current player splits preparation, painting and digits across raster slots.
// Charge scheduler overhead up to the next slot or wait, including blanking.
const stageAddr = values.visual && map.fragments.some(f => f.name === 'draw_stage') ? address('draw_stage') : 0;
// pt_scope starts with PUSH; LDW(R8). Capture the actual table before
// a subsequent tick can move a gate or switch to another wave slot.
const scopePC = map.fragments.find(f=>f.name==='pt_scope')?.start;
const wideWave = map.fragments.some(f=>f.name==='env_gray');
const taps = wideWave ? [0,10,17,27,36,46,53,63] : [0,7,14,20,28,34,42,49,55,63];
const waveCache = scopePC ? address('wave_cache',3*taps.length) : 0;
const expectedWave = [null, null, null];
const scopePlot = map.fragments.find(f=>f.name==='pt_scope_pixels')?.start;
let scopeChecks = 0, pendingWave;
// Count completed waveforms separately from sampled or deferred work.
const waveStats = Array.from({length:3},()=>({active:0, visible:0, plots:0, longestMiss:0, changes:0}));
const missingWave = [0,0,0];
const previousWave = [null,null,null];
function sampleScope() {
    const i = ram[ram[scopePC+2]];
    assert(i < 3);
    if (!(ram[liveBase+6+4*i]&4)) return;
    const base = 0x1fa + 256*i, x = ram[base+1], a = ram[base];
    let samples;
    if (x&1) {
        samples = taps.map(n=>{
            const value = Math.min(63,ram[0x700+((4*n)^x)]+a-64);
            return [3,10,22,45].filter(t=>value>=t).length;
        });
    } else {
        const offset = ram[address('env_offset') + ram[liveBase+3]];
        const src = address('env_icons')+offset;
        samples = Array.from(ram.slice(src,src+taps.length));
    }
    pendingWave = [i,samples];
    scopeChecks++;
}
// pt_refresh starts with PUSH, MOVW(R8,R22). Read the GLCC register
// operand only for this layout. Measure render starts, even on retained keys.
const refreshPC = map.fragments.find(f => f.name === 'pt_refresh')?.start;
const refreshEntry = refreshPC >= 0x8000 && map.fragments.some(f => f.name === '_map128ksetup')
    ? refreshPC + 0x8000 : refreshPC;
const visitGaps = [[], [], []], lastVisit = [null, null, null];
const renderGaps = [[], [], []], lastRender = [null, null, null];
const stageCosts = [[], [], []], paintLag = [];
let stage = -1, stageStart = 0, preparedAt = null;

let decodeStart = 0;
function scan(measure = false, partial = false) {
    let line = 0, low = ram[ticks];
    for (let cycle = 1; cycle <= frameCycles; cycle++) {
        if (measure && cpu.pc === 0x307) {
            const pc = cpu.y * 256 + cpu.x;
            if (values.visual && pc===scopePC) sampleScope();
            if (values.visual && pc===scopePlot) {
                expectedWave[pendingWave[0]]=pendingWave[1];
                waveStats[pendingWave[0]].plots++;
            }
            if (profile && functionsAt.has(pc))
                profile.push([count, (frames * frameCycles + cycle) * 1000 / cpu.hz, functionsAt.get(pc)]);
            if (pc === gateEntry) gateTimes.push([count, (frames * frameCycles + cycle) * 1000 / cpu.hz]);
            if (restartAddr && pc===commitEntry) triggerLane=ram[restartAddr];
            if (triggerLane && !ram[restartAddr]) {
                const phase=ram[triggerLane*256+255];
                restartCount++;
                if (phase>=64) nonzeroOrigin++;
                triggerLane=0;
            }
            if (stageAddr && (pc === laneEntry || pc === waitEntry)) {
                const stamp = frames * frameCycles + cycle;
                if (stage >= 0) stageCosts[stage].push(stamp - stageStart);
                stage = pc === laneEntry ? ram[stageAddr] : -1;
                if (stage===4) stage=2;
                if ((stage === 0 || stage === 1) && refreshEntry && ram[refreshEntry] === 0x75 &&
                    ram[refreshEntry+1] === 0xbb && ram[refreshEntry+2] - ram[refreshEntry+3] === 28) {
                    const lane = ram[ram[refreshEntry+3]];
                    assert(lane < 3, 'Invalid render channel');
                    const gaps = stage ? renderGaps : visitGaps;
                    const last = stage ? lastRender : lastVisit;
                    if (last[lane] !== null) gaps[lane].push(stamp - last[lane]);
                    last[lane] = stamp;
                }
                if (stage === 0) preparedAt = stamp;
                if (stage === 1 && preparedAt !== null) paintLag.push(stamp - preparedAt);
                if (stage >= stageCosts.length) stage = -1; // synchronous clear during pause
                stageStart = stamp;
            }
            if (values.visual && pc === laneEntry) {
                laneCalls++;
                // A lane has at most four stages, each gated by raster time.
                if (!pendingLanes) {
                    startsThisTick = 0;
                    laneBudget = repeatExtra ? 12 : ram[11] === 246 && stageAddr && ram[stageAddr] ? 4 : 3;
                }
                if (repeatExtra && stageAddr && !ram[stageAddr])
                    assert(++startsThisTick <= 3, 'Repeated a keyboard lane within one tick');
                assert(++pendingLanes <= laneBudget, 'Exceeded the raster lane budget');
            }
            if (liveBase && pc === waitEntry && count && count!==sampledTick) sampleNoise();
            if (values.visual && pc === waitEntry && (pendingLanes || (noiseFace && count && count!==checkedTick))) {
                checkedTick=count;
                if (laneData) checkLanes();
                pendingLanes = 0;
            }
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

const RIGHT = 1, LEFT = 2, DOWN = 4, UP = 8, START = 16, SELECT = 32, B = 64, A = 128;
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
    tap(RIGHT, index, 'Right', i === song - 1 && !values.low);
    assert.equal(ram[index], i, `Cannot select song ${i + 1}`);
}
assert(!(values.high && values.low), 'Use --high or --low, not both');
const hasTables = map.fragments.some(f => f.name === 'classic');
const settings = map.fragments.some(f=>f.name==='settings') ? address('settings') : 0;
const menuCursor = settings ? address('cursor',1,'player.c') : 0;
function menuToggle() {
    tap(START, settings, 'Start (settings)');
}
const mixGain = map.fragments.some(f=>f.name==='mix_gain') ? address('mix_gain',2) : 0;
const choice = settings && map.fragments.some(f=>f.name==='choice') ? address('choice') : 0;
const repeatExtra = map.fragments.some(f=>f.name==='repeat_extra') ? address('repeat_extra') : 0;
const loopOne = repeatExtra ? address('loop_one') : 0;
const instantSettings = mixGain && !choice;
const localUpdates = map.fragments.some(f=>f.name==='patch_end');
const initialGains = localUpdates ? [6,10] : [4,4];
const editedGains = [initialGains[0]+1,initialGains[1]+2];
function applyOption(row,target,field) {
    for (let j=0; j<6 && ram[menuCursor] !== row; j++) tap(DOWN,menuCursor,'Next setting');
    assert.equal(ram[menuCursor],row);
    if (instantSettings) {
        for (let i=0; i<5 && ram[field]!==target; i++) tap(A,field,'Next value');
        assert.equal(ram[field],target);
        assert.equal(ram[settings],1);
        assert.equal(ram[menuCursor],row);
        return;
    }
    const old = ram[field];
    for (let i=0;i<5 && ram[choice]!==target;i++) tap(RIGHT,choice,'Preview');
    assert.equal(ram[choice],target);
    assert.equal(ram[field],old);
    tap(A,field,'Confirm setting');
    assert.equal(ram[field],target);
}
function chooseBuzz(target) {
    if (choice || instantSettings) return applyOption(0,target,classic);
    if (!settings) return tap(START, classic, 'Start (Buzz)');
    while (ram[menuCursor] !== target) tap(DOWN,menuCursor,'Next setting');
    tap(A,classic,'Select Buzz');
}
const classic = hasTables ? address('classic') : 0;
const schemes = ['wt', 'saw', 'wa', 'wx', 'ax'];
const schemeCount = map.fragments.some(f => f.name === 'slow_sample') ? 5 : hasTables ? 2 : 1;
const scheme = values.buzz ?? (values.classic || !hasTables ? 'saw' : 'wt');
assert(schemes.includes(scheme) && (!hasTables ? scheme === 'saw' : schemes.indexOf(scheme) < schemeCount));
if (hasTables) {
    if (settings && scheme !== 'wt') menuToggle();
    for (let i=0; i<schemes.indexOf(scheme); i++) chooseBuzz(i+1);
    if (settings && scheme !== 'wt') menuToggle();
    assert.equal(schemes[ram[classic]], scheme);
}
const octaveTarget = values.low ? 0 : values.high || !hasTables ? 1 : 2;
function nextOctave() {
    if (!settings) return tap(A,high,'A');
    menuToggle();
    if (choice || instantSettings) {
        applyOption(1,(ram[high]+1)%3,high);
        return menuToggle();
    }
    const target = 5 + (ram[high]+1)%3;
    while (ram[menuCursor] !== target) tap(DOWN,menuCursor,'Next option');
    tap(A,high,'Set octave');
    menuToggle();
}
for (let j=0; j<2 && ram[high] !== octaveTarget; j++) nextOctave();
assert.equal(ram[high], octaveTarget, 'Unexpected octave');
assert.equal(ram[paused], 0, 'Playback paused at startup');
// Take a fresh baseline after the last song reset / control, not at boot.
// 128k7s8 SYS_SetMode selects pixels ($0a) or nopixels ($f6) for B/C/D.
// Switch only after setup at VSYNC, so every mode starts at the same note.
const rasters = [[10, 10, 10], [10, 10, 246], [246, 10, 246], [246, 246, 246]];
const raster = () => rasters.findIndex(r => r.every((v, i) => ram[10 + i] === v));
if (values.mode !== undefined) ram.set(rasters[values.mode], 10);
const mode = raster();
assert.notEqual(mode, -1, 'Unknown raster');
if (values['settings-test']) {
    // Run through the same ROM and button path as a normal listening test.
    const test = values['settings-test'];
    const turn = n => { while (n-- > 0) scan(); };
    turn(8);
    if (test === 'gain') {
        const levels = () => [0x1fa,0x2fa,0x3fa,0x4fa].map(p=>127-ram[p]);
        const initial = levels();
        assert.deepEqual(Array.from(ram.slice(mixGain,mixGain+2)),initialGains);
        menuToggle();
        tap(DOWN,menuCursor,'Octave');
        for (let i=0; i<2; i++) {
            tap(DOWN,menuCursor,'Gain');
            for (let n=4; n<initialGains[i]; n++) tap(LEFT,mixGain+i,'Unity');
        }
        turn(6);
        const base = levels();
        assert(base.every(v=>v>0));
        const scale = [4,initialGains[1],initialGains[1],initialGains[0]];
        assert.deepEqual(initial,base.map((v,k)=>Math.min(63,(v*scale[k]+2)>>2)));
        tap(UP,menuCursor,'Noise');
        tap(UP,menuCursor,'Octave');
        for (let i=0; i<2; i++) {
            tap(DOWN,menuCursor,'Gain');
            const field = mixGain+i;
            for (let n=0; n<4; n++) tap(LEFT,field,'Decrease');
            for (let j=0; j<=(i ? 16 : 8); j++) {
                if (j) tap(j%2 ? RIGHT : A,field,'Increase');
                assert.equal(ram[field],j);
                assert.equal(ram[settings],1);
                turn(6);
                // Period 40 stays untouched. 29 and 13 are high squares.
                const expected = base.map((v,k) => (i ? k===1 || k===2 : k===3)
                    ? Math.min(63,(v*j+2)>>2) : v);
                assert.deepEqual(levels(),expected);
            }
            while (ram[field] > 4) tap(LEFT,field,'Restore unity gain');
        }
        tap(A,mixGain+1,'Raise hi-hat');
        tap(UP,menuCursor,'Noise row');
        tap(LEFT,mixGain,'Noise 75%');
        menuToggle();
        turn(6);
        const adjusted = levels();
        assert.deepEqual(adjusted,base.map((v,k)=>Math.min(63,(v*[4,5,5,3][k]+2)>>2)));
        menuToggle();
        turn(6);
        assert.deepEqual(levels(),adjusted);
        assert.deepEqual(Array.from(ram.slice(mixGain,mixGain+2)),[3,5]);
    } else {
        assert.equal(test,'order');
        const it = address('loops'), sec = address('elapsed',2);
        function boundary(loop) {
            let last = tickWord();
            waitFor(() => {
                if (!ram[ready] || ram[it] !== loop) return true;
                last = tickWord();
                return false;
            },500,'No track boundary');
            // The last tick and counter reset can share a single VSYNC.
            const end = 200 + 100*loop;
            assert(last === end-1 || last === end);
            turn(3);
        }
        function loaded(track) {
            waitFor(()=>ram[ready] && tickWord()>=1,800,'New track');
            assert.equal(ram[index],track);
            assert.equal(ram[it],0);
            assert.equal(ram[sec],0);
        }
        function repeat(loop,track) {
            boundary(loop);
            assert.equal(ram[it],loop+1);
            assert.equal(ram[sec],2);
            assert.equal(ram[index],track);
        }
        boundary(0);
        loaded(1);
        menuToggle();
        tap(DOWN,menuCursor,'Octave');
        tap(DOWN,menuCursor,'Noise');
        tap(RIGHT,mixGain,'Raise noise');
        tap(DOWN,menuCursor,'Hi-hat');
        tap(LEFT,mixGain+1,'Lower hi-hat');
        applyOption(4,1,repeatExtra);
        repeat(0,1);
        boundary(1);
        loaded(0);
        assert.equal(ram[settings],1);
        assert.equal(ram[menuCursor],4);
        assert.deepEqual(Array.from(ram.slice(mixGain,mixGain+2)),[initialGains[0]+1,initialGains[1]-1]);
        applyOption(5,1,loopOne);
        menuToggle();
        for (let j=0; j<3; j++) repeat(j,0);
        menuToggle();
        applyOption(5,0,loopOne);
        menuToggle();
        boundary(3);
        loaded(1);
    }
    console.log('Settings OK',test);
    process.exit(0);
}
if (values.rapid) {
    // Unlike tap(), never wait for setup between presses. A missed pair can
    // land on the right song, so check every edge as well as the final title.
    assert(map.tracks?.length > 1, '--rapid needs a multi-song album');
    const header = () => picture().subarray(0, 24 * 160);
    for (let n = 0; n < 10; n++) scan();
    const original = header();
    const steps = [7, 12, 9, 6, 15, 20, 30];
    for (const period of steps) {
        for (let i = 0; i < 12; i++) {
            const direction = i % 2 ? RIGHT : LEFT;
            const expected = i % 2 ? song - 1 : (song - 2 + map.tracks.length) % map.tracks.length;
            for (let j = 0; j < period; j++) {
                cpu.inReg = j < 4 ? 255 ^ direction : 255;
                scan();
            }
            assert.equal(ram[index], expected, `Lost press ${i+1} at ${period}-frame spacing`);
        }
        waitFor(() => ram[ready] && tickWord() > 1, 100, 'No sound after rapid switches');
        assert.deepEqual(header(), original, 'Stale header after rapid switches');
    }
    // End on an interrupted switch, before tick 1, for registerHash comparisons.
    cpu.inReg = 255 ^ LEFT;
    for (let n = 0; n < 9; n++) { if (n === 4) cpu.inReg = 255; scan(); }
    tap(RIGHT, index, 'Return after rapid switches', true);
    assert.equal(ram[index], song - 1);
    assert.equal(tickWord(), 0);
    console.log('Rapid switches OK', steps.length * 12 + 2);
}
const initialTicks = tickWord(), initialLoops = values.loop ? ram[loops] : 0;
console.log('GT1', path, hash, { warmup, mode, song, high: ram[high], initialTicks, budget });

// Count real VGA changes only in the three rows, excluding titles and
// list scrolling. The original player has no packed cache; it can still
// serve as a reference for rates and audio hashes.
const periodsBase = map.fragments.some(f => f.name === 'shown_period') && address('shown_period',6);
const tne = map.fragments.some(f => f.name === 'live');
const laneData = values.visual && map.fragments.some(f => f.name === 'lanes') ? address('lanes', tne ? 36 : 30) : 0;
const meter = values.visual && new FrameMeter(0);
const rawSeen = values.visual && map.fragments.some(f=>f.name==='raw_seen') ? address('raw_seen',2) : 0;
const eSeen = rawSeen && address('e_seen');
const lampBits = map.fragments.some(f => f.name === 'pt_badge') ? address('e_next') : eSeen;
let rawMissed=0, rawLag=0, rawLongest=0, caught=true;
let rawMax=0, rawTicks=0, rawLate=0, rawFullFrames=0, previousRaw=-1;
const nVisible = [false,false,false];
const noiseFace = map.fragments.some(f => f.name === 'noise_xy');
const noiseKeys = Array.from({length:32}, (_,n) => {
    const k = 83-Math.round(n*83/31);
    const x = 7+21*Math.floor(k/12)+[0,2,3,5,6,9,11,12,14,15,17,18][k%12];
    return {x, shape:[1,64,0,64,0,1,64,0,64,0,64,0][k%12]};
});
let visibleHits = 0, gateHits = 0;
if (meter) {
    assert(laneEntry && waitEntry, 'Need a keyboard player map');
    const stride = 640 * 4 * 4;
    // Check the scanned image too. A glyph drawn after the keyboard can
    // wipe the top two rows even if the cached lane state looks correct.
    const borders = [], gaps = [], faces = [];
    if (map.fragments.some(f => f.name === 'n_last')) {
        for (const y of [32,50,68]) for (let r=0;r<10;r++) for (let x=7;x<153;x++) {
            const dx=(x-7)%21, pos=(y+r)*stride+x*16;
            if (r<6 && [2,3,5,6,11,12,14,15,17,18].includes(dx)) {
                if (r===0 || r===5) borders.push(pos);
            } else (dx%3===2 ? gaps : faces).push(pos);
        }
    }
    function checkScan(pixels, points, expected) {
        for (const p of points) {
            const color = (pixels[p]+4*pixels[p+1]+16*pixels[p+2])/85;
            if (expected === null ? color===0 || color===16 : color!==expected)
                assert.fail(`VGA keyboard x=${(p%stride)/16} y=${Math.floor(p/stride)} color=${color}`);
        }
    }
    vga.onFrame = pixels => {
        if (rawSeen && ram[rawSeen]===255 && ram[rawSeen+1]===255) {
            // Count complete scanned 65535 glyphs, not the software cache.
            let full=true;
            for (let i=0;i<3;i++) for (let c=0;c<5;c++) for (let r=0;r<5;r++) for (let x=0;x<3;x++) {
                const at=(26+18*i+r)*stride+(134+4*c+x)*16;
                const ref=ram[((ram[0x100]+110+r)<<8)+(ram[eSeen]&(1<<i) ? 160 : 200)+4*Number('65535'[c])+x];
                if (pixels[at]+4*pixels[at+1]+16*pixels[at+2] !== 85*ref) full=false;
            }
            if (full) {
                if (values.dump && !rawFullFrames) writeFileSync(join(values.dump,'65535.raw'),picture());
                rawFullFrames++;
            }
        }
        checkScan(pixels,borders,0);
        checkScan(pixels,gaps,16);
        checkScan(pixels,faces,null);
        meter.frame(pixels.subarray(26 * stride, 78 * stride));
        if (tne) for (let i=0;i<3;i++) {
            const pos = (26+18*i)*stride + 37*16;
            // Count the actual gray key face, not the N glyph.
            const lit = noiseFace ? noiseKeys.some(({x,shape}) => {
                const at = (34+18*i)*stride+(x+1)*16;
                const gray = shape===64 ? 170 : 85;
                return pixels[at]===gray && pixels[at+1]===gray && pixels[at+2]===gray;
            }) : pixels[pos]===170 && pixels[pos+1]===170 && pixels[pos+2]===170;
            if (lit && !nVisible[i]) visibleHits++;
            nVisible[i] = lit;
        }
    };
    vga.onFrame(vga.pixels);
}
const lastN = [0,0,0], lastP = [0,0,0];
let dimN = 0, dimP = 0;
function checkLanes() {
    // Read physical video bank 1 after drawing, before the next commit.
    for (let i = 0; i < 3; i++) {
        if (tne) {
            const p = laneData + i * 12, y = ram[p+9], gain = ram[p+7], flags = ram[p+6];
            assert.equal(y, ram[0x100]+32+18*i);
            assert(gain <= 63 && !(flags & ~13));
            if (rawSeen) assert.equal(ram[p+10],[3,15,12][i]);
            for (let j=0; j<10; j++) for (let x=1;x<=3;x++)
                assert.equal(ram[((y+j)<<8)+x], j >= 10-Math.ceil(gain*5/32) ? ram[p+10] : 32);
            for (const [j,mask] of [1,8,4].entries()) {
                if (fastNoise && j===1) continue;
                assert.equal(!!ram[p+2*j],!!(flags&mask));
                assert([0,1,64].includes(ram[p+2*j+1]));
                assert.equal(ram[((y-6)<<8)+33+[0,4,16][j]], (rawSeen && j===2 ? ram[lampBits] & (1<<i) : flags&mask) ? [60,42,51][j] : 21);
            }
            const overlay = noiseFace && (ram[liveBase+6+4*i]&128) ? noiseKeys[ram[liveBase+2]] : null;
            if (fastNoise) for (let row=0; row<10; row++) {
                for (let x=7; x<153; x++) {
                    const dx=(x-7)%21;
                    const black=row<6 && [2,3,5,6,11,12,14,15,17,18].includes(dx);
                    let expected=black ? 0 : dx%3===2 ? 16 : 63;
                    for (const j of [0,4]) {
                        const offset=x-ram[p+j];
                        if (offset<0 || offset>1) continue;
                        const shape=ram[p+j+1];
                        if (shape===64 ? row<1 || row>4 : !shape && !offset && row<6) continue;
                        let level=gain===0 ? 0 : gain<=8 ? 1 : gain<=36 ? 2 : 3;
                        if (j && level===3 && ram[p+11]) level--;
                        const ink=j ? 51 : ram[p+10];
                        expected=0;
                        for (const b of [0,2,4])
                            expected |= Math.floor(((black ? 0 : 3)*(3-level)+((ink>>b)&3)*level+1)/3)<<b;
                    }
                    if (overlay && (x===overlay.x || x===overlay.x+1)) {
                        if (overlay.shape===64) {
                            if (row>=1 && row<=4) expected=42;
                        } else if (overlay.shape || x!==overlay.x || row>=6) expected=21;
                    }
                    const actual=ram[((y+row)<<8)+x];
                    if (actual!==expected) assert.fail(`lane ${i} x ${x} row ${row}: ${actual} expected ${expected}, data ${ram.slice(p,p+12).join(',')}`);
                }
            }
            const n = ram[p+11] >> 1;
            if (flags & 8) {
                const k = 83-Math.round(n*83/31);
                assert.equal(ram[p+2],7+21*Math.floor(k/12)+[0,2,3,5,6,9,11,12,14,15,17,18][k%12]);
            }
            if (!fastNoise) for (let c=0;c<2;c++) for (let r=0;r<5;r++) for (let j=0;j<3;j++) {
                const digit = c ? n%10 : Math.floor(n/10);
                const src = flags&8 ? 100+5*(digit>=5) : 95;
                assert.equal(ram[((y-6+r)<<8)+41+4*c+j],ram[((ram[0x100]+src+r)<<8)+232+4*(digit%5)+j]);
            }
            const a = rawSeen || periodsBase+2*i, value = ram[a]+256*ram[a+1];
            const period=rawSeen && !(ram[eSeen]&(1<<i)) ? 0 : value;
            if (rawSeen) lastP[i]=value;
            if (period) lastP[i] = period;
            else if (lastP[i]) dimP++;
            const digits = String(period || lastP[i]).padStart(5);
            for (let c=0;c<5;c++) for (let r=0;r<5;r++) for (let j=0;j<3;j++) {
                const digit = digits[c];
                const pixel = fastNoise ? ram[((ram[0x100]+110)<<8)+256*r+(digit===' '?200:(period?160:200)+4*Number(digit))+j] : digit===' ' ? ram[((ram[0x100]+95+r)<<8)+232+j] : ram[((ram[0x100]+85+5*(digit>=5)+r)<<8)+232+4*(digit%5)+j];
                assert.equal(ram[((y-6+r)<<8)+134+4*c+j],pixel,'period '+period+' row '+i);
            }
            if (lampBits !== eSeen) {
                // Inspect VRAM even before a sampled waveform has been cached.
                const ink = ram[lampBits] & (1<<i) ? 51 : 21;
                for (let x=87; x<103; x++) {
                    let hits = 0;
                    for (let h=0; h<5; h++) {
                        const pixel=ram[((y-6+h)<<8)+x];
                        if (pixel === ink) hits++;
                        else assert.equal(pixel,16,'ENV tint at tick '+count+' lane '+i+' x '+x);
                    }
                    assert(hits,'Missing ENV column at tick '+count+' lane '+i+' x '+x);
                }
            }
            if (waveCache && ram[waveCache+taps.length*i]!==255 && expectedWave[i]) {
                const wave = expectedWave[i];
                for (let x=0;x<taps.length;x++) {
                    const a=wave[x?x-1:0], b=wave[x];
                    assert.equal(ram[waveCache+taps.length*i+x],b,'WT sample '+count);
                    for (let h=0;h<5;h++) {
                        if (wideWave) {
                            const jump = Math.abs(a-b);
                            const left = jump>2 ? a : jump===2 ? (a+b)/2 : b;
                            const right = jump>2 ? h>=Math.min(a,b) && h<=Math.max(a,b) : h===b;
                            const dst = ((y-2-h)<<8)+87+2*x;
                            assert.equal(ram[dst],h===left?51:16,'ENV left '+i+' '+x+' '+count);
                            assert.equal(ram[dst+1],right?51:16,'ENV right '+i+' '+x+' '+count);
                            continue;
                        }
                        const lit = b===5 || h===b || (a<5 && Math.abs(a-b)>1 && h>=Math.min(a,b) && h<=Math.max(a,b));
                        assert.equal(ram[((y-2-h)<<8)+87+x],lit?51:16,'ENV pixel '+i+' '+x+' '+count);
                    }
                }
            } else if (!waveCache || (lampBits !== eSeen ? !(ram[lampBits] & (1<<i)) : !(flags&4))) {
                const icon = ram[p+8];
                for (let r=0;r<5;r++) for (let j=0;j<(wideWave?16:10);j++) {
                    const pixel = ram[((y-6+r)<<8)+87+j];
                    const row = wideWave && j<8 ? 85 : icon&127;
                    const src = wideWave ? (icon>>7)*8+(j&7) : (ram[p+8]>>7)*10+j;
                    assert.equal(pixel,ram[((ram[0x100]+row+r)<<8)+232+src]);
                    if (waveCache) assert(pixel===16 || pixel===21,'Inactive envelope tint');
                }
            }
            continue;
        }
        const p = laneData + i * 10;
        const x = ram[p + 2], shape = ram[p + 3], gain = ram[p + 4];
        const y = ram[p + 7];
        assert.equal(y, ram[0x100] + 32 + 18 * i);
        assert(gain <= 63 && [0, 1, 64].includes(shape));
        const bar = ((y - 5) << 8) + 43;
        for (let j = 0; j < 63; j++) assert.equal(ram[bar + j], j < gain ? ram[p + 6] : 0x20);
        if (x) {
            const black = shape === 64;
            const shade = ram[p + 5];
            if (!gain || gain >= (black ? 60 : 40)) assert.equal(shade, gain ? ram[p + 6] : black ? 0 : 63);
            else if (black) assert(shade > 0 && shade !== ram[p + 6]);
            for (let row = 0; row < (black ? 6 : 10); row++) {
                const key = ((y + row) << 8) + x;
                const face = black && (row === 0 || row === 5) ? 0 : shade;
                assert.equal(ram[key], !shape && row < 6 ? 0 : face);
                assert.equal(ram[key + 1], face);
            }
        }
    }
}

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
const fastNoise = map.fragments.some(f => f.name === 'n_last');
const packetBase = values.live || map.fragments.some(f => f.name === 'pair_dirty') ? address('live',16) : 0;
const liveBase = tne && values.visual ? address('live',16) : 0;
let checkedTick = 0, sampledTick = 0, noiseSamples = 0, noiseMiss = 0, noiseFalse = 0, noiseShort = 0, noiseShortMiss = 0;
const pulses = [0,0,0], seen = [false,false,false];
function sampleNoise() {
    if (sampledTick === count) return;
    sampledTick = count;
    if (rawSeen) {
        const raw = ram[liveBase]+256*ram[liveBase+1], shown=ram[rawSeen]+256*ram[rawSeen+1];
        rawMax=Math.max(rawMax,raw);
        if (raw!==previousRaw) {
            if (!caught) rawMissed++;
            rawTicks++;
            caught=false;
        }
        if (raw!==shown) {
            rawLate++;
            rawLongest=Math.max(rawLongest,++rawLag);
        } else {
            caught=true;
            rawLag=0;
        }
        previousRaw=raw;
    }
    for (let i=0;i<3;i++) {
        if (waveCache && (ram[liveBase+6+4*i]&4) && (ram[0x1fb+256*i]&1)) {
            const stats = waveStats[i];
            stats.active++;
            // Ignore lamp flashes. Compare only the actual purple pixels
            // on successive active WT ticks, including the gate preview.
            const top = ((ram[0x100]+26+18*i)<<8)+87;
            let image = 0n;
            for (let row=0;row<5;row++) for (let x=0;x<16;x++)
                image = (image<<1n) | BigInt(ram[top+256*row+x]===51);
            if (previousWave[i]!==null && image!==previousWave[i]) stats.changes++;
            previousWave[i]=image;
            if (ram[waveCache+i*taps.length]!==255) {
                stats.visible++;
                missingWave[i]=0;
            } else {
                stats.longestMiss=Math.max(stats.longestMiss,++missingWave[i]);
            }
        }
        if (lampBits !== eSeen) {
            const color = ram[liveBase+6+4*i] & 4 ? 51 : 21;
            assert.equal(ram[((ram[0x100]+26+18*i)<<8)+49],color,'Stale E gate at tick '+count);
        }
        const gate = ram[liveBase+6+4*i] & (fastNoise ? 128 : 8);
        const on = ram[((ram[0x100]+26+i*18)<<8)+37] === 42;
        if (fastNoise) {
            assert.equal(on, !!gate, 'stale noise gate');
            const n = gate ? ram[liveBase+2] : 32;
            const y = ram[0x100]+26+i*18;
            if (rawSeen) lastN[i]=ram[liveBase+2];
            if (gate) lastN[i] = n;
            else if (lastN[i]) dimN++;
            const remembered = lastN[i];
            for (let row=0; row<5; row++) for (let x=0;x<11;x++) {
                const lit = ram[((ram[0x100]+5*(remembered>>1)+row)<<8)+232+12*(remembered&1)+x];
                assert.equal(ram[((y+row)<<8)+37+x],!gate && lit===42 ? 21 : lit,
                    'noise history '+remembered+' lane '+i+' tick '+count);
            }
            const k = 83-Math.round(n*83/31);
            const pos = gate && !noiseFace ? 7+21*Math.floor(k/12)+[0,2,3,5,6,9,11,12,14,15,17,18][k%12] : -3;
            for (let x=7;x<154;x++) assert.equal(ram[((y+16)<<8)+x], x===pos||x===pos+1 ? 42 : 16);
        }
        if (gate) {
            if (!pulses[i]) gateHits++;
            noiseSamples++;
            if (!on) noiseMiss++;
            pulses[i]++;
            seen[i] ||= on;
        } else {
            if (on) noiseFalse++;
            if (pulses[i]===1) {
                noiseShort++;
                if (!seen[i]) noiseShortMiss++;
            }
            pulses[i] = 0;
            seen[i] = false;
        }
    }
}
let lastCycle = 0, maxGap = 0, anomalies = 0;
const bySecond = Array(10).fill(0), examples = [];
function anomaly(reason, frame = frames + 1) {
    anomalies++;
    if (examples.length < 8) examples.push(`frame ${frame}: ${reason}`);
}
const pitches = createHash('sha256'), registers = createHash('sha256');
const chord = Buffer.alloc(6);
let buzzTicks = 0, tableTicks = 0, gateTicks = 0, gateChanges = 0, oldEdge = 0;
const [mask, stride, edge, table] = hasTables ?
    ['wt_mask', 'wt_stride', 'edge', 'wt_curve'].map(name => address(name)) : [];
// Released players can still have a background fill in progress.
const left = hasTables && map.fragments.some(f => f.name === 'wt_left') ? address('wt_left') : 0;
const loadAddr = hasTables && map.fragments.some(f => f.name === 'gate_load') ? address('gate_load') : 0;
const pairDirty = hasTables && map.fragments.some(f => f.name === 'pair_dirty')
    ? address('pair_dirty') : 0;
function checkWave() {
    const base = ram[table] + 256 * ram[table+1];
    const offset = base >= 32768 ? 32768 : 0;
    const e = ram[edge], m = ram[mask];
    if (m) gateTicks++;
    if (edges) edges.push([count-1,m,e]);
    if (e && e !== oldEdge) gateChanges++;
    oldEdge = e;
    for (let x=0; x<64; x++) {
        const on = !m || ((x-e) & m);
        const target = on ? ram[offset+base+((x*ram[stride])&63)] : 0;
        assert.equal(ram[0x701+4*x], target, 'Incorrect gate at tick '+count+' bin '+x);
    }
}
const edges = values.edges ? [] : null;
const trace = values.trace ? [] : null;
const livePackets = values.live ? [] : null;
const tickCycles = values['tick-cycles'] ? [] : null;
function recordTick(cycle) {
    tickCycles?.push(cycle);
    if (livePackets) livePackets.push(Buffer.from(ram.subarray(packetBase, packetBase+16)));
    if (trace) trace.push([0x1fa,0x2fa,0x3fa,0x4fa].map(b => Array.from(ram.slice(b,b+4))));
    count++;
    let saw = false;
    for (let i = 0; i < 3; ++i) {
        const addr = 0x1fa + i * 256;
        const k = key(addr);
        chord.writeUInt16LE(k, i * 2);
        if (k && (ram[addr + 1] & 1)) saw = true;
        if (k && (ram[addr+1] & 1) && scheme !== 'wt') {
            assert.equal(ram[addr+1] & 3, 3, 'Unexpected wave slot in '+scheme);
            if (scheme === 'wa') assert([3,255].includes(ram[addr+1]));
            if (scheme === 'wx') assert.equal(ram[addr],72);
        }
        if (hasTables && k && (ram[addr+1] & 3) === 1) {
            tableTicks++;
            if (left) assert.equal(ram[left], 0, 'Selected unfinished wave');
            if (loadAddr) assert.equal(ram[loadAddr] | ram[loadAddr+1], 0, 'Selected uncommitted wave');
            checkWave();
        }
    }
    if (pairDirty && ram[pairDirty] && ram[mask] === 32) {
        const lanes = [0x1fa,0x2fa,0x3fa].filter(a => key(a) && (ram[a+1]&1));
        const bass = lanes.find(a => (ram[a+1]&3) === 1);
        const octave = lanes.find(a => (ram[a+1]&3) === 3);
        if (bass && octave) {
            assert.equal(key(bass),key(octave),'Shared step at '+count);
            const divisor = a => {
                const pos = packetBase + 4 + 4*((a-0x1fa) >> 8);
                return ram[pos] + 256*ram[pos+1];
            };
            const upperMask = divisor(bass) > 3*divisor(octave) ? 8 : 16;
            assert.equal(ram[pairDirty] === 8 ? 8 : 16, upperMask, 'Gate ratio at '+count);
            const src = ram[table] + 256*ram[table+1];
            for (let x=0;x<64;x++) {
                const value = ram[src+(src>=32768?32768:0)+((ram[stride]*x)&63)];
                assert.equal(ram[0x703+4*x],x&upperMask ? value : 0,'Octave gate at '+count+' bin '+x);
            }
        }
    }
    pitches.update(chord);
    // Compare mixer changes across builds, excluding free-running oscillator phases.
    for (let base = 0x1fa; base <= 0x4fa; base += 256) registers.update(ram.subarray(base, base + 4));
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

const cursor = values.scroll || values.controls ? address('cursor', 1, 'player.c') : 0;
const dirty = values.scroll || values.controls || startEvery ? address('list_dirty') : 0;
if (startEvery) assert(settings, 'This player does not support a settings page');
const startPresses = [], pageChanges = [], pageReady = [], menuGaps = [], pageCosts = [];
let paintingPage = false;
let moves = 0;
let wav, looped = false;
const opening = [];
if (values.dump) {
    mkdirSync(values.dump, { recursive: true });
    wav = openSync(join(values.dump, 'outx.wav'), 'w');
}
try {
    if (values.dump) writeFileSync(wav, wavHeader(0));
    while (frames < budget) {
        const before = count, oldCursor = ram[cursor];
        if (values.scroll) cpu.inReg = frames % 30 < 3 ? 255 ^ (frames % 720 < 360 ? DOWN : UP) : 255;
        const oldSettings = startEvery && ram[settings];
        if (startEvery && frames && !(frames % startEvery) && frames + 8 <= budget)
            startPresses.push(frames);
        if (startEvery) cpu.inReg = startPresses.length && frames - startPresses.at(-1) < 4 ? 255 ^ START : 255;
        scan(true);
        if (startEvery && ram[settings] !== oldSettings) {
            pageChanges.push(frames + 1);
            paintingPage = true;
        }
        // Measure gaps ending in a frame during the page change, including
        // the frame that first shows list_dirty cleared.
        if (paintingPage && count > before) menuGaps.push(...gaps.slice(Math.max(0, before - 1)));
        if (paintingPage && !ram[dirty]) {
            pageReady.push(frames + 1);
            pageCosts.push((frames + 1 - pageChanges.at(-1)) * frameCycles);
            paintingPage = false;
        }
        if (values.scroll && ram[cursor] !== oldCursor) moves++;
        if (count - before > 1) anomaly(`${count - before} ticks in one VSYNC period`);
        const ended = values.loop && (ram[loops] !== initialLoops || !ram[ready]);
        if (!ended) assert.equal(ram[index], song - 1, 'Unexpected song change during measurement');
        assert.equal(raster(), mode, 'Display mode changed during playback');
        assert.equal(ram[paused], 0, 'Unexpected pause during measurement');
        if (noiseOn()) noiseFrames++;
        if (samples.some(v => v !== samples[0])) audioFrames++;
        if (values.dump) {
            writeFileSync(wav, samples);
            if (frames < 120) opening.push(picture());
        }
        frames++;
        if (ended) {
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
if (values.scroll) {
    cpu.inReg = 255;
    console.log('List cursor moves', moves);
    assert(moves >= Math.floor(frames / 30), 'Lost cursor presses');
}
const seconds = frames * frameCycles / cpu.hz;
if (startEvery) cpu.inReg = 255;
if (tickCycles) writeFileSync(values['tick-cycles'], JSON.stringify({
    hz: cpu.hz, frameCycles, frames, startPresses, pageChanges, pageReady, tickCycles,
}));
if (meter) {
    console.log('Keyboard', {changedFrames: meter.changes, changeFps: +(meter.changes / seconds).toFixed(2),
        laneCalls, checksPerLaneHz: +((stageAddr ? stageCosts[0].length : laneCalls) / (3 * seconds)).toFixed(2)});
    vga.onFrame = null;
}
const tail = frames - lastCycle / frameCycles;
if (tail > 2 + 4 / lines) anomaly(`no tick for final ${tail.toFixed(3)} frames`, frames);
function timings(samples) {
    const ms = samples.map(n => n * 1000 / cpu.hz).sort((a, b) => a - b);
    const pct = p => +(ms[Math.floor((ms.length - 1) * p)] ?? 0).toFixed(3);
    return {min: pct(0), median: pct(.5), p99: pct(.99), max: pct(1)};
}
const gapMs = timings(gaps), decodeMs = timings(decodeCycles);
const period = cpu.hz / 50;
let skew = 0, minSkew = 0, maxSkew = 0;
for (const gap of gaps) {
    skew += gap - period;
    minSkew = Math.min(minSkew, skew);
    maxSkew = Math.max(maxSkew, skew);
}
const cadence = {hz: +(count / seconds).toFixed(4), anomalies,
    driftMs: +(skew * 1000 / cpu.hz).toFixed(3),
    spanMs: +((maxSkew - minSkew) * 1000 / cpu.hz).toFixed(3),
    ...(startEvery && {presses: startPresses.length, toggles: pageChanges.length, painted: pageReady.length,
        pageMs: timings(pageCosts), menuGapMs: timings(menuGaps)})};
const late = gaps.filter(n => Math.abs(n - cpu.hz / 50) > cpu.hz / 1000).length;
console.log('Timing (ms)', {gapMs, decodeMs, outside1ms: late});
console.log('Playback', {
    frames, seconds, ticks: count, ticksPerSecond: +(count / seconds).toFixed(4),
    firstFullSeconds: bySecond.slice(0, Math.floor(seconds)),
    maxGapFrames: +(maxGap / frameCycles).toFixed(4), maxGapMs: +(maxGap * 1000 / cpu.hz).toFixed(3),
    noiseTicks, noiseFrames, audioFrames, anomalies, examples, ...(values.loop && { looped }),
});
if (gateTimes) writeFileSync(values['gate-times'], JSON.stringify(gateTimes));
if (edges) writeFileSync(values.edges, JSON.stringify(edges));
if (profile) writeFileSync(values.profile, JSON.stringify(profile));
if (livePackets) writeFileSync(values.live, Buffer.concat(livePackets));
if (trace) writeFileSync(values.trace, JSON.stringify(trace));
if (values.summary) console.log(JSON.stringify({song, mode, scheme, high: ram[high], initialTicks, count, frames, audioFrames,
    cadence,
    buzzTicks, tableTicks, gateTicks, gateChanges, gapMs, decodeMs, late, maxGapMs: maxGap * 1000 / cpu.hz,
    ...(stageAddr && {visual: {scopeChecks,waveStats,restartCount,nonzeroOrigin,rawMissed,rawLongest,rawMax,rawTicks,rawLate,rawFullFrames,dimN, dimP, gateHits, visibleHits, noiseSamples, noiseMiss, noiseFalse, noiseShort, noiseShortMiss, changes: meter.changes, stageCalls: stageCosts.map(a => a.length),
        visitGaps: visitGaps.map(g => ({count:g.length,...timings(g)})), renderGaps: renderGaps.map(g => ({count:g.length,...timings(g)})), stageMs: stageCosts.map(timings), paintLagMs: timings(paintLag)}}),
    pitchHash: pitches.digest('hex'), registerHash: registers.digest('hex')}));
assert(count || frames < 3, 'No music ticks');
if (startEvery) assert.equal(pageChanges.length, startPresses.length, 'Lost Start presses');
if (values.loop) assert(looped, `No loop within ${budget} frames; increase --frames`);

if (repeatExtra && values.loop && !ram[loopOne] && !ram[repeatExtra]) {
    waitFor(() => !ram[ready], 30, 'Missed track end');
    waitFor(() => ram[ready], 1200, 'Next track never started');
    assert.equal(ram[index], song % map.tracks.length, 'Wrong track after end');
    assert.equal(ram[loops], 0);
    assert.equal(ram[address('elapsed',2)], 0);
    if (values.controls && map.tracks.length > 1) {
        if (ram[settings]) menuToggle();
        tap(LEFT,index,'Return to measured track');
        assert.equal(ram[index],song-1);
    }
} else if (settings && values.loop) {
    const ptr = address('loop_seconds')+2*(song-1), elapsed = address('elapsed',2);
    scan(); scan();
    const delta = (ram[elapsed]+256*ram[elapsed+1])-(ram[ptr]+256*ram[ptr+1]);
    assert(delta === 0 || delta === 1,'Clock missed loop point');
}
if (values.controls) {
    if (hasTables) {
        const clock = settings ? address('elapsed',2) : 0;
        if (clock && !values.loop) assert.equal(ram[clock]+256*ram[clock+1],Math.floor(tickWord()/50));
        const original = ram[classic], saved = ram[cursor], track = ram[index];
        let beforeMenu;
        function settle(name) {
            waitFor(() => !ram[dirty], 110, name+' did not settle');
            scan(); scan();
            if (values.dump) writeFileSync(join(values.dump,name+'.raw'),picture());
        }
        if (settings) {
            settle('playlist');
            beforeMenu = picture().subarray(88*160);
            menuToggle();
            settle('settings');
            if (map.fragments.some(f=>f.name==='pt_text4')) {
                // Check the staged columns across all four 16-pixel pieces.
                const image = picture(), font = address('small_font',256);
                const labels = ['BUZZ  '+['WAVETABLE','SAW','WAVA','WAVX','WAVA+WAVX'][original],
                                'OCT   '+['1X','2X','AUTO'][ram[high]]];
                if (mixGain) labels.push('NOISE GAIN  '+25*initialGains[0]+'%',
                                         'HIHAT GAIN  '+25*initialGains[1]+'%');
                for (const [row, label] of labels.entries()) {
                    for (let x=0; x<64; x++) {
                        const ch = label.padEnd(16).charCodeAt(x>>2);
                        const bits = ram[font+4*(ch-32)+(x&3)];
                        for (let y=0; y<5; y++) {
                            const expected = (bits & (128>>y)) ? (x<(row < 2 ? 16 : 48) ? 57 : 63) : 16;
                            assert.equal(image[(89+row*8+y)*160+11+x], expected,
                                'Menu glyph at row '+row+', x '+x+', y '+y);
                        }
                    }
                }
            }
            if (localUpdates && ram[cursor]===0) {
                const stable = picture().subarray(88*160);
                const rebuild = address('rebuild',1,'display.c');
                const startTick = tickWord();
                let changes = 0;
                // A real hold must still count down the stock soft reset timer.
                menuToggle();
                settle('holding');
                for (let n=0; n<60; n++) {
                    cpu.inReg = 255 ^ START;
                    scan();
                    if (n>=8) assert.equal(ram[settings],1,'Repeated Start while held');
                }
                assert(ram[0x12]>0 && ram[0x12]<90,'Stock long-press reset was disabled');
                cpu.inReg=255;
                settle('held');
                assert(tickWord()>startTick+25,'Held Start stopped playback');
                assert.equal(ram[0x12],128,'ROM reset timer still armed');
                // Force overlapping edits without waiting for the row to finish.
                for (let n=0; n<240; n++) {
                    cpu.inReg = 255 ^ (n%4<2 ? [A,LEFT,RIGHT][Math.floor(n/4)%3] : 0);
                    const old = ram[classic];
                    scan();
                    if (ram[classic]!==old) changes++;
                    assert.equal(ram[rebuild],0,'Choice restarted menu rebuild');
                    assert(ram[ready] && ram[settings] && ram[index]===track && !ram[paused]);
                    const current = picture().subarray(88*160);
                    assert(current.subarray(8*160).equals(stable.subarray(8*160)), 'Another row flickered');
                    for (let y=0; y<8; y++)
                        assert(current.subarray(y*160,y*160+35).equals(stable.subarray(y*160,y*160+35)),
                            'Choice erased the row label');
                }
                cpu.inReg=255;
                scan(); scan(); scan();
                assert(changes>20);
                applyOption(0,original,classic);
                settle('afterBurst');
                assert(stable.equals(picture().subarray(88*160)),'Stale value after rapid edits');
            }
            const option = ram[cursor];
            tap(B,paused,'Pause from settings');
            const stopped = tickWord();
            for (let j=0; j<12; j++) scan();
            assert.equal(tickWord(), stopped);
            assert.equal(ram[cursor],option);
            assert.equal(ram[settings],1);
            tap(B,paused,'Resume from settings');
        }
        for (let i=1; i<=schemeCount; i++) {
            chooseBuzz((original+i)%schemeCount);
            assert.equal(ram[classic], (original+i)%schemeCount);
        }
        assert.equal(ram[classic], original);
        if (settings) {
            if (instantSettings) {
                tap(LEFT,classic,'Previous Buzz');
                tap(RIGHT,classic,'Restore Buzz');
                assert.equal(ram[classic],original);
                applyOption(1,(octaveTarget+1)%3,high);
                tap(LEFT,high,'Restore octave');
                assert.equal(ram[high],octaveTarget);
                tap(DOWN,cursor,'Noise gain');
                settle('noise');
                tap(RIGHT,mixGain,'Raise noise');
                settle('raisedNoise');
                tap(DOWN,cursor,'Hi-hat gain');
                tap(A,mixGain+1,'Raise hi-hat');
                tap(RIGHT,mixGain+1,'Raise hi-hat again');
                settle('gains');
                const gainPage = picture().subarray(88*160);
                menuToggle();
                settle('listAfterGain');
                menuToggle();
                settle('savedGains');
                assert.equal(ram[cursor],3);
                assert.deepEqual(Array.from(ram.slice(mixGain,mixGain+2)),editedGains);
                assert(gainPage.equals(picture().subarray(88*160)), 'Gain display changed on re-entry');
                applyOption(4,1,repeatExtra);
                applyOption(5,1,loopOne);
                settle('playmode');
                tap(DOWN,cursor,'Wrap settings');
                assert.equal(ram[cursor],0);
                tap(UP,cursor,'Wrap backwards');
                tap(RIGHT,loopOne,'Restore order');
                tap(UP,cursor,'Repeat count');
                tap(LEFT,repeatExtra,'Restore single pass');
                assert.equal(ram[loopOne] | ram[repeatExtra],0);
                settle('order');
            } else if (choice) {
                tap(LEFT,choice,'Preview previous');
                assert.equal(ram[classic],original);
                tap(DOWN,cursor,'Discard preview');
                settle('octaves');
                assert.equal(ram[choice],octaveTarget);
                if (!mixGain) assert(picture().subarray(104*160).every(x=>x===0x10),'Repeated settings rows');
                applyOption(1,(octaveTarget+1)%3,high);
                applyOption(1,octaveTarget,high);
                if (mixGain) {
                    const saved = address('saved_gain',2);
                    for (let i=0; i<2; i++) {
                        tap(DOWN,cursor,'Gain row');
                        assert.equal(ram[cursor],2+i);
                        assert.equal(ram[choice],4);
                        tap(RIGHT,choice,'Gain preview');
                        assert.equal(ram[mixGain+i],5);
                        assert.equal(ram[saved+i],4);
                        tap(A,saved+i,'Confirm gain');
                        assert.equal(ram[saved+i],5);
                        tap(LEFT,choice,'Restore 100%');
                        tap(A,saved+i,'Confirm 100%');
                        tap(LEFT,choice,'Preview 75%');
                        assert.equal(ram[mixGain+i],3);
                        assert.equal(ram[mixGain+1-i],4);
                    }
                    if (repeatExtra) {
                        assert.equal(ram[repeatExtra] | ram[loopOne], 0);
                        applyOption(4,1,repeatExtra);
                        assert.equal(ram[mixGain+1],4);
                        applyOption(5,1,loopOne);
                        settle('playmode');
                        assert.equal(ram[repeatExtra],1);
                        tap(DOWN,cursor,'Wrap settings');
                        assert.equal(ram[cursor],0);
                        tap(UP,cursor,'Wrap backwards');
                        assert.equal(ram[cursor],5);
                        applyOption(5,0,loopOne);
                        tap(UP,cursor,'Repeat count');
                        applyOption(4,0,repeatExtra);
                        settle('order');
                    }
                }
            } else {
                while (ram[cursor] !== 7) tap(DOWN,cursor,'Scroll options');
                settle('octaves');
                for (const value of [(octaveTarget+1)%3,octaveTarget]) {
                    while (ram[cursor] !== value+5) tap(UP,cursor,'Select pitch');
                    tap(A,high,'Apply pitch');
                    assert.equal(ram[high],value);
                }
            }
            menuToggle();
            settle('restored');
            if (mixGain) assert.deepEqual(Array.from(ram.slice(mixGain,mixGain+2)),instantSettings ? editedGains : [4,4]);
            assert(beforeMenu.equals(picture().subarray(88*160)), 'Playlist pixels changed across settings');
            assert.equal(ram[cursor],saved);
            assert.equal(ram[index],track);
            assert.equal(ram[paused],0);
        }
    }
    // Older players use B to confirm when browsing another track.
    if (hasTables && !settings && values.scroll) {
        for (let i=0; ram[cursor] !== ram[index] && i<map.tracks.length; i++)
            tap(DOWN, cursor, 'Return to current track');
        assert.equal(ram[cursor],ram[index]);
        waitFor(() => !ram[dirty], 150, 'List failed to settle');
    }
    tap(hasTables ? B : START, paused, 'Pause');
    assert.equal(ram[paused], 1);
    const frozen = tickWord();
    const elapsed = settings ? address('elapsed',2) : 0;
    const seconds = () => ram[elapsed] + 256*ram[elapsed+1];
    const stoppedAt = seconds();
    for (let n = 0; n < 30; n++) {
        scan();
        assert.equal(tickWord(), frozen, 'Ticks advanced while paused');
        if (settings) assert.equal(seconds(),stoppedAt,'Clock advanced while paused');
    }
    tap(hasTables ? B : START, paused, 'Resume');
    assert.equal(ram[paused], 0);
    waitFor(() => tickWord() !== frozen, 60, 'Playback did not resume');
    let next = song;
    if (map.tracks.length > 1) {
        tap(RIGHT, index, 'Right');
        next = ram[index] + 1;
        assert(next === song + 1 || next === 1, 'Right did not select next song');
        tap(LEFT, index, 'Left');
        assert.equal(ram[index], song - 1, 'Left did not return to selected song');
        const restored = tickWord();
        waitFor(() => tickWord() !== restored, 60, 'Playback stopped after switching songs');
        nextOctave();
        const octave = ram[high];
        tap(ram[cursor] + 1 === song ? DOWN : UP, cursor, 'Browse');
        waitFor(() => !ram[dirty], 150, 'List failed to settle');
        const selected = ram[cursor];
        assert.equal(ram[index], song - 1, 'Browsing changed the song');
        if (settings) {
            tap(B, paused, 'Pause while browsing');
            assert.equal(ram[index],song-1);
            assert.equal(ram[cursor],selected);
            tap(B, paused, 'Resume while browsing');
        }
        tap(settings ? A : B, index, 'Confirm track');
        assert.equal(ram[index], selected, 'List confirm played a different song');
        assert.equal(ram[high], octave, 'Song change reset the manual Buzz octave');
        nextOctave();
        if (hasTables) {
            nextOctave();
            assert.equal(ram[high], octaveTarget);
        }
    } else if (settings) {
        cpu.inReg = 255 ^ A;
        waitFor(() => !ram[ready], 30, 'Single track restart ignored');
        cpu.inReg = 255;
        waitFor(() => ram[ready], 600, 'Single track restart failed');
        assert.equal(seconds(),0);
    }
    // Exercise the actual ROM Select path, including recovery from mode 0.
    const modes = [raster()];
    assert.equal(modes[0], mode, 'Song change reset the display mode');
    for (let i = 1; i <= 4; ++i) {
        const expected = (mode + i) % 4;
        cpu.inReg = 255 ^ SELECT;
        waitFor(() => raster() === expected, 4, 'Select did not rotate the raster');
        cpu.inReg = 255;
        const before = tickWord();
        for (let j = 0; j < 12; ++j) scan();
        assert.equal(raster(), expected);
        assert.notEqual(tickWord(), before, `No playback in mode ${expected}`);
        modes.push(expected);
    }
    if (instantSettings) assert.deepEqual(Array.from(ram.slice(mixGain,mixGain+2)),editedGains);
    console.log('Controls OK', { pausedTicks: frozen, resumed: true, songs: [song, next, song], modes });
}
