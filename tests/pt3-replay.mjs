// Node 24: node tests/pt3-replay.mjs [--gt1 build/pt3-02.gt1] [--song 2] [--high | --low] [--classic | --buzz wt|saw|wa|wx|ax] [--trace FILE] [--osc FILE] [--edges FILE] [--gate-times FILE]
//   [--frames N] [--mode 0..3] [--rate 50|60] [--loop] [--dump DIR] [--controls] [--scroll] [--rapid] [--visual]
//   [--key-preset 1012] set A/B/C wave and PWM using the menu, leave it open for --visual
//   [--switch-waves] time 21 live edits, moving PWM between SAW lanes and cycling C
//   [--matrix FIRST_TICK,INTERVALS [--cases 0000,1211,2223] [--max-span MS]]
//   [--sid A|B|C] [--all-saw | --all-tri] [--sid-gain 0..400] [--start-every N] [--tick-cycles FILE]   N in frames, first press after N frames.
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
    'key-preset': { type: 'string' }, matrix: { type: 'string' }, cases: { type: 'string' }, 'max-span': { type: 'string' },
    'switch-waves': { type: 'boolean' },
    'all-saw': { type: 'boolean' }, 'all-tri': { type: 'boolean' },
    gt1: { type: 'string' }, sid: { type: 'string' }, 'sid-gain': { type: 'string' }, frames: { type: 'string' }, song: { type: 'string' },
    'gate-times': { type: 'string' }, edges: { type: 'string' }, buzz: { type: 'string' }, trace: { type: 'string' }, osc: { type: 'string' }, live: { type: 'string' }, profile: { type: 'string' }, classic: { type: 'boolean' }, high: { type: 'boolean' }, low: { type: 'boolean' }, dump: { type: 'string' }, controls: { type: 'boolean' },
    'settings-test': { type: 'string' }, // synthetic inputs from pt3-settings.py
    scroll: { type: 'boolean' }, rapid: { type: 'boolean' }, loop: { type: 'boolean' },
    'start-every': { type: 'string' }, 'tick-cycles': { type: 'string' },
    'noise-sweep': { type: 'boolean' }, rate: { type: 'string' },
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
// A routine switching to the display bank must not page out its own code.
for (const f of map.fragments) {
    if (['pt_icon','pt_wave_icon','pt_recolor'].includes(f.name))
        assert(f.end<=0x8000, f.name+' needs unbanked code');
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
const tne = map.fragments.some(f => f.name === 'live');
const liveBase = tne && values.visual ? address('live',16) : 0;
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
// operand only for this layout. Stage 1 only counts deferred renders.
// In the current GLCC layout both paths commit the 12-byte lane cache
// through COPYN(12). Probe that instruction before the bank relocation,
// leaving the metric absent for builds without a unique match.
const keyStores = [];
if (values.visual) for (const f of map.fragments) {
    if (f.kind !== 'CODE' || f.name !== 'pt_lane') continue;
    for (let pc=f.start; pc+2<f.end; pc++)
        if (ram[pc]===0x35 && ram[pc+1]===0xcf && ram[pc+2]===12) keyStores.push(pc);
}
const keyStorePC = keyStores.length===1 ? keyStores[0] : -1;
const keyCommitLag = [];
let immediateKeys = 0, deferredKeys = 0;
const refreshPC = map.fragments.find(f => f.name === 'pt_refresh')?.start;
const refreshEntry = refreshPC >= 0x8000 && map.fragments.some(f => f.name === '_map128ksetup')
    ? refreshPC + 0x8000 : refreshPC;
const visitGaps = [[], [], []], lastVisit = [null, null, null];
const renderGaps = [[], [], []], lastRender = [null, null, null];
const stageCosts = [[], [], []], paintLag = [];
let stage = -1, stageStart = 0, preparedAt = null;

let decodeStart = 0;
let switchTimes = null, switchCycles = 0;
function scan(measure = false, partial = false) {
    let line = 0, low = ram[ticks];
    for (let cycle = 1; cycle <= frameCycles; cycle++) {
        // A scope sample can be taken during menu settling and plotted
        // after timing starts. Carry that pending sample into the first frame.
        if (!measure && liveBase && cpu.pc === 0x307 && cpu.y * 256 + cpu.x === scopePC)
            sampleScope();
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
            if (pc===keyStorePC && (stage===0 || stage===1)) {
                if (stage===0) immediateKeys++;
                else deferredKeys++;
                if (preparedAt!==null) keyCommitLag.push(frames*frameCycles+cycle-preparedAt);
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
        if (switchTimes && low !== ram[ticks]) {
            assert.equal(ram[ticks],low=(low+1)&255,'Restart during wave edit');
            switchTimes.push(switchCycles+cycle);
        }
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
            if (switchTimes) switchCycles+=cycle;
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
const sid = map.fragments.some(f=>f.name==='sid') ? address('sid',4) : 0;
const sidLane = map.fragments.some(f=>f.name==='sid_lane') ? address('sid_lane') : 0;
const sidShape = map.fragments.some(f=>f.name==='sid_shape') ? address('sid_shape') : 0;
const toneWave = map.fragments.some(f=>f.name==='tone_wave') ? address('tone_wave',3) : 0;
const nativeWaves = map.fragments.some(f=>f.name==='native_seen');
const slot3Kind = nativeWaves && address('slot3_kind');
const toneCache = toneWave && address('tone_cache',3);
const rate60 = map.fragments.some(f=>f.name==='rate60') ? address('rate60') : 0;
const rateRow = toneWave ? 11 : 6;
const optionRow = id => toneWave ? [4,5,6,7,8,9,3,10,0,1,2,11][id] : id;
function selectRow(id) {
    const row=optionRow(id);
    for(let i=0;i<11 && ram[menuCursor]!==row;i++) tap(DOWN,menuCursor,'Setting '+id);
    assert.equal(ram[menuCursor],row);
}
const sidGain = map.fragments.some(f=>f.name==='sid_gain') ? address('sid_gain') : 0;
const instantSettings = mixGain && !choice;
const localUpdates = map.fragments.some(f=>f.name==='patch_end');
const initialGains = localUpdates ? [5,4] : [4,4];
const editedGains = [initialGains[0]+1,initialGains[1]+2];
function applyOption(row,target,field) {
    selectRow(row);
    row=optionRow(row);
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
const victory = map.fragments.some(f=>f.name==='victory_track') &&
    ram[address('victory_track')] === ram[index];
if (victory) assert.equal(map.tracks[song-1],'Day of Victory');
function checkDefaults(preset) {
    if (toneWave) assert.deepEqual([...ram.slice(toneWave,toneWave+3)],preset ? [1,0,1] : [0,0,0]);
    if (sidShape) {
        assert.equal(ram[sid],preset ? 2 : 0);
        assert.equal(ram[sidShape],0);
        if (preset) assert.equal(ram[sidLane],2);
    }
    if (rate60) assert.equal(ram[rate60],+preset);
}
checkDefaults(victory);
// Explicit diagnostic overrides start from neutral settings, just like
// a normal volume. Leave the actual power-up state untouched otherwise.
if (victory && (values.matrix || values['all-saw'] || values['all-tri'] || values.sid)) {
    menuToggle();
    selectRow(6);
    tap(A,sid,'Bypass default PWM');
    for (const lane of [0,2]) applyOption(8+lane,0,toneWave+lane);
    menuToggle();
}
// Select without advancing the song for aligned A/B runs. The controls
// test below uses real button presses and visits the seventh menu row.
if (values.sid !== undefined) {
    assert(sid && /^[ABC]$/.test(values.sid) && scheme === 'wt', 'Need a NextSID build, WT and A, B or C');
    ram[sid] = ' ABC'.indexOf(values.sid);
    if (sidLane) ram[sidLane] = ram[sid];
    if (toneWave) ram[address("sid_voice")] = ram[sid];
}
if (values['sid-gain'] !== undefined) {
    const level = Number(values['sid-gain']) / 25;
    assert(sidGain && Number.isInteger(level) && level>=0 && level<=16);
    ram[sidGain] = level;
}
const pulseWidths = new Set();
let pulseTicks = 0;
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
if (values.rate !== undefined) {
    assert(rate60 && ['50','60'].includes(values.rate), 'Expected rate-capable GT1 and --rate 50 or 60');
    const requestedRate = +(values.rate === '60');
    if (ram[rate60] !== requestedRate) {
        menuToggle();
        if (!ram[menuCursor]) tap(UP, menuCursor, 'Wrap to PLAY RATE');
        applyOption(rateRow,requestedRate,rate60);
        menuToggle();
        assert.equal(ram[rate60],requestedRate);
    }
}
const key = base => (ram[base + 2] & 127) + 128 * ram[base + 3]; // base = channel.wavA
if (values['settings-test']) {
    // Run through the same ROM and button path as a normal listening test.
    const test = values['settings-test'];
    const turn = n => { while (n-- > 0) scan(); };
    turn(8);
    if (test === 'victory') {
        assert(victory && map.tracks.length>1);
        const dirty=address('list_dirty');
        const arrive = () => waitFor(()=>ram[ready] && tickWord()>0 && !ram[dirty],400,'Preset switch');
        menuToggle();
        applyOption(8,2,toneWave);
        selectRow(6);
        tap(A,sid,'Bypass preset PWM');
        applyOption(rateRow,0,rate60);
        menuToggle();
        tap(RIGHT,index,'Leave preset');
        arrive();
        checkDefaults(false);
        assert.equal(ram[sidLane],1);
        menuToggle();
        applyOption(9,1,toneWave+1);
        menuToggle();
        tap(LEFT,index,'Return to preset');
        arrive();
        assert.deepEqual([...ram.slice(toneWave,toneWave+3)],[2,0,1]);
        assert.equal(ram[sidLane],2);
        assert.equal(ram[sid],0);
        assert.equal(ram[rate60],0);
        tap(RIGHT,index,'Restore regular settings');
        arrive();
        assert.deepEqual([...ram.slice(toneWave,toneWave+3)],[0,1,0]);
        assert.equal(ram[sidLane],1);
    } else if (test === 'rate') {
        assert(rate60 && !ram[rate60]);
        const dirty = address('list_dirty'), font = address('small_font',256);
        const checkRate = value => {
            waitFor(()=>!ram[dirty],240,'Rate menu repaint');
            turn(3);
            const label = 'PLAY RATE   '+value+'HZ', image = picture();
            assert.equal(ram[menuCursor],rateRow);
            for(let x=0;x<64;x++) {
                const bits=ram[font+4*(label.charCodeAt(x>>2)-32)+(x&3)];
                for(let y=0;y<5;y++)
                    assert.equal(image[(89+y)*160+11+x],bits&(128>>y)?(x<48?57:63):16,'Rate glyph '+x+','+y);
            }
        };
        tap(B,paused,'Pause to edit');
        const frozen=tickWord(), track=ram[index];
        menuToggle();
        tap(UP,menuCursor,'Last setting');
        checkRate(50);
        for (const btn of [A,LEFT,RIGHT,A,RIGHT]) {
            tap(btn,rate60,'Rate change');
            checkRate(ram[rate60]?60:50);
        }
        assert.equal(ram[rate60],1);
        menuToggle();
        assert.equal(tickWord(),frozen);
        tap(B,paused,'Resume');
        const start=tickWord();
        turn(60);
        assert(Math.abs(tickWord()-start-60)<=1,'60 Hz cadence');
        tap(RIGHT,index,'Next track');
        assert.notEqual(ram[index],track);
        assert.equal(ram[rate60],1,'Rate survived song change');
        menuToggle();
        if(!ram[menuCursor]) tap(UP,menuCursor,'Last setting');
        assert.equal(ram[menuCursor],rateRow);
        tap(LEFT,rate60,'Restore 50 Hz');
        menuToggle();
        turn(10);
        const normal=tickWord();
        turn(60);
        assert(Math.abs(tickWord()-normal-50)<=1,'50 Hz cadence');
    } else if (test === 'wave') {
        // Validate the linked LUTs in the CPU bank, including the zero
        // crossing, the mixer knee, and a three-channel full-scale sum.
        const widths = address('sid_width', 128);
        for (let phase=0; phase<64; phase++) {
            assert.equal(ram[widths+2*phase], Math.abs(32-phase), 'PWM width at '+phase);
            assert.equal(ram[widths+2*phase+1], phase<32 ? 127 : 3, 'PWM wavX at '+phase);
        }
        const gain125 = address('noise_125', 190);
        for (let sum=0; sum<=3*63; sum++) {
            const knee = Math.min(40,sum) + Math.floor(Math.max(0,sum-40)/4);
            const expected = Math.round(Math.ceil(knee/2)*1.25);
            assert.equal(ram[gain125+sum], expected, 'T+N gain at '+sum);
        }
        const sq = key(0x1fa);
        const other = Array.from(ram.slice(0x2fa,0x2fe));
        const normal = Array.from({length:64},(_,i)=>ram[0x703+4*i]);
        menuToggle();
        selectRow(8);
        function verifyWave(shape,pwm) {
            turn(6);
            assert.equal(ram[sidShape],shape);
            assert.equal(ram[sid],pwm ? 1 : 0);
            for (let f=0;f<24;f++) {
                // A VSYNC can land between writing the phase and painting
                // the edge. Sample after the packet commit instead.
                const oldTick = ram[ticks];
                for (let n=0; n<4*frameCycles && ram[ticks]===oldTick; n++) {
                    cpu.tick();
                    vga.tick();
                }
                assert.notEqual(ram[ticks],oldTick);
                if (!shape && !pwm) {
                    assert.equal(ram[0x1fb],2);
                    assert.deepEqual(Array.from({length:64},(_,i)=>ram[0x703+4*i]),normal);
                    continue;
                }
                const nativeTri = nativeWaves && !pwm && shape===2;
                assert.equal(ram[0x1fb]&3,nativeTri ? 1 : 3);
                assert.equal(key(0x1fa),sq);
                assert.deepEqual(Array.from(ram.slice(0x2fa,0x2fe)),other);
                const width = pwm ? Math.abs((ram[sid+3]>>2)-32) : 64;
                if (nativeTri) {
                    for (let x=0;x<64;x++) assert.equal(ram[0x701+4*x],x<32 ? 2*x : 127-2*x,'ROM triangle '+x);
                    continue;
                }
                assert.equal(ram[sid+1],pwm ? width+1 : 0);
                for (let x=0;x<64;x++) {
                    const i = pwm ? 2*x : x;
                    const y = shape===2 ? (i<32 ? 2*i : 127-2*i) : shape===1 ? i : 0;
                    assert.equal(ram[0x703+4*x],x<width ? y : 63,'slot 3 at '+x);
                }
            }
            scan(false,true);
        }
        function toggleWavePWM() {
            selectRow(6);
            tap(A,sid,'Toggle PWM');
            selectRow(8);
        }
        verifyWave(0,false);
        tap(RIGHT,sidShape,'Saw'); verifyWave(1,false);
        toggleWavePWM(); verifyWave(1,true);
        tap(A,sidShape,'Triangle'); verifyWave(2,true);
        toggleWavePWM(); verifyWave(2,false);
        tap(RIGHT,sidShape,'Restore square'); verifyWave(0,false);
        toggleWavePWM(); verifyWave(0,true);
        tap(LEFT,sidShape,'Reverse wrap'); verifyWave(2,true);
        tap(RIGHT,sidShape,'PWM alone'); verifyWave(0,true);
        toggleWavePWM(); verifyWave(0,false);
        if (toneWave) {
            const square=Array.from({length:64},(_,i)=>ram[0x702+4*i]);
            applyOption(8,1,toneWave);
            applyOption(9,2,toneWave+1);
            applyOption(10,1,toneWave+2);
            function three(pwm) {
                turn(12);
                const start=ram[ticks];
                for(let n=0;n<5*frameCycles && ram[ticks]===start;n++) {
                    cpu.tick(); vga.tick();
                }
                assert.notEqual(ram[ticks],start);
                const widths = [0,1,2].map(i=>ram[0x1fb+256*i]&3);
                // Check the samples as well as the selector. PWM owns 3,
                // the other saw can move to 2 alongside TRI on 1.
                if (pwm>=0) assert.equal(widths[pwm],3);
                for(let lane=0;lane<3;lane++) {
                    if (lane===pwm) continue;
                    for(let i=0;i<64;i++) {
                        const sample=lane===1 ? (i<32 ? 2*i : 127-2*i) : i;
                        assert.equal(ram[0x700+widths[lane]+4*i],sample,'independent wave '+lane+' bin '+i);
                    }
                }
                scan(false,true);
            }
            three(-1);
            selectRow(6);
            tap(A,sid,'Overlay A'); three(0);
            tap(RIGHT,sidLane,'Overlay B'); three(1);
            tap(RIGHT,sidLane,'Overlay C'); three(2);
            tap(A,sid,'Remove PWM'); three(-1);
            const before = [0x1fa,0x2fa,0x3fa].map(p=>[ram[p],ram[p+2],ram[p+3]]);
            // A single static ramp serves three different oscillator keys.
            for (const i of [1,2]) applyOption(8+i,1,toneWave+i);
            turn(12);
            assert.deepEqual([0x1fb,0x2fb,0x3fb].map(p=>ram[p]),[3,3,3]);
            assert.equal(ram[sid+1],0,'Static saw must not run PWM');
            assert.deepEqual([0x1fa,0x2fa,0x3fa].map(p=>[ram[p],ram[p+2],ram[p+3]]),before);
            assert.deepEqual(Array.from({length:64},(_,i)=>ram[0x703+4*i]),Array.from({length:64},(_,i)=>i));
            assert.deepEqual(Array.from({length:64},(_,i)=>ram[0x702+4*i]),square);
            for (let i=0;i<3;i++) applyOption(8+i,0,toneWave+i);
            turn(10);
            assert.deepEqual(Array.from({length:64},(_,i)=>ram[0x702+4*i]),square);
            assert.deepEqual([ram[0x1fb],ram[0x2fb],ram[0x3fb]],[2,2,2]);
        }
    } else if (test === 'pair-release') {
        menuToggle();
        applyOption(9,1,toneWave+1);
        const mask=address('pair_dirty');
        const curve=address('ay_saw',64);
        let releases=0;
        for (let i=0; i<96; i++) {
            const old=ram[ticks];
            for (let n=0; n<6*frameCycles && ram[ticks]===old; n++) { cpu.tick(); vga.tick(); }
            assert.notEqual(ram[ticks],old);
            const phase=(tickWord()-1)%32;
            if (phase<16) {
                assert.equal(ram[mask],16);
                assert.equal(ram[0x2fb]&3,2,'B must yield to the paired envelope');
                for (let x=0; x<64; x++) {
                    const sample=ram[curve+((2*x)&63)];
                    assert.equal(ram[0x701+4*x],x&32 ? sample : 0,'Lower octave bin '+x);
                    assert.equal(ram[0x703+4*x],x&16 ? sample : 0,'Upper octave bin '+x);
                }
            } else {
                if (phase===16) releases++;
                assert.equal(ram[mask],0,'Stale octave owner');
                const slot=ram[0x2fb]&3;
                for (let x=0; x<64; x++) assert.equal(ram[0x700+4*x+slot],x,'B saw bin '+x);
            }
        }
        assert.equal(releases,3);
    } else if (test === 'overlay') {
        const square=Array.from({length:64},(_,i)=>ram[0x702+4*i]);
        const down=address('ay_down',64), edgeAddr=address('edge');
        const wt=address('wt_mask');
        menuToggle();
        for (let lane=0;lane<3;lane++) applyOption(8+lane,lane===1 ? 2 : 1,toneWave+lane);
        selectRow(6);
        tap(A,sid,'Apply PWM on A');
        const seen=new Set();
        const start=tickWord();
        for (let i=0;i<180;i++) {
            const old=ram[ticks];
            for(let n=0;n<6*frameCycles && ram[ticks]===old;n++) { cpu.tick(); vga.tick(); }
            assert.notEqual(ram[ticks],old);
            const section=Math.floor((tickWord()-1)/24)%3;
            seen.add(section);
            assert.equal(ram[0x1fb]&3,3);
            if (section===1) {
                assert.equal(ram[0x3fb],1);
                assert.equal(ram[wt],3);
                assert.equal(ram[0x2fb],2);
                for (let k=0;k<64;k++) assert.equal(ram[0x702+4*k],k<32 ? 2*k : 127-2*k,'TRI alongside AY and PWM');
                for(let k=0;k<64;k++) {
                    const on=(3*(k-ram[edgeAddr]))&32;
                    assert.equal(ram[0x701+4*k],on ? ram[down+k] : 0,'AY reclaimed WT');
                }
            } else if (section===2) {
                assert.deepEqual(Array.from({length:64},(_,k)=>ram[0x702+4*k]),square,'Drum needs square RAM');
                assert.equal(ram[0x2fb],2);
                assert.equal(ram[0x3fb],1);
                for(let k=0;k<64;k++) assert.equal(ram[0x701+4*k],k,'Saw alongside drum and PWM');
            } else {
                assert.equal(ram[0x2fb],1,'TRI slot at tick '+tickWord());
                assert.equal(ram[0x3fb],2);
                for(let k=0;k<64;k++) assert.equal(ram[0x702+4*k],k,'Second saw alongside TRI and PWM');
                for(let k=0;k<64;k++) assert.equal(ram[0x701+4*k],k<32 ? k*2 : 127-2*k,'TRI reclaimed after AY');
            }
        }
        assert.equal(seen.size,3);
        assert.equal(tickWord()-start,180);
    } else if (test === 'gain') {
        const levels = () => [0x1fa,0x2fa,0x3fa,0x4fa].map(p=>127-ram[p]);
        const initial = levels();
        assert.deepEqual(Array.from(ram.slice(mixGain,mixGain+2)),initialGains);
        menuToggle();
        selectRow(1);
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
        selectRow(1);
        tap(DOWN,menuCursor,'Noise');
        tap(RIGHT,mixGain,'Raise noise');
        tap(DOWN,menuCursor,'Hi-hat');
        tap(LEFT,mixGain+1,'Lower hi-hat');
        applyOption(4,1,repeatExtra);
        repeat(0,1);
        boundary(1);
        loaded(0);
        assert.equal(ram[settings],1);
        assert.equal(ram[menuCursor],optionRow(4));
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
if (values['all-saw'] || values['all-tri']) {
    assert(!(values['all-saw'] && values['all-tri']), 'Select one static wave');
    assert(toneWave && sid && !ram[sid] && scheme==='wt', 'Use static waves with WT and PWM off');
    const choice = values['all-tri'] ? 2 : 1;
    menuToggle();
    for (let i=0;i<3;i++) applyOption(8+i,choice,toneWave+i);
    menuToggle();
    for (let i=0;i<30;i++) scan();
    assert.deepEqual(Array.from(ram.slice(toneWave,toneWave+3)),[choice,choice,choice]);
}
// Use real ROM inputs to install every preset. Restore from the same
// VSYNC, including the bank controller and the in-flight instruction.
// VGA pixel history is write-only here. No song state is synthesized.
function runMatrix(begin, length) {
    assert(Number.isInteger(begin) && begin >= 78 && Number.isInteger(length) && length > 0);
    const live = address('live',16), pair = address('pair_dirty');
    const snapshot = () => {
        const regs = obj => Object.fromEntries(Object.entries(obj).filter(([,v])=>typeof v==='number'));
        const memory=ram.slice(), c=regs(cpu), v=regs(vga);
        return () => {ram.set(memory);Object.assign(cpu,c);Object.assign(vga,v);};
    };
    const wave=(kind,x)=>kind===0 ? (x<32 ? 0 : 63) : kind===1 ? x : x<32 ? 2*x : 127-2*x;
    const result=[];
    const until = n => waitFor(()=>tickWord()>=n,3*n+200,'matrix seek');
    const interval = rate60 && ram[rate60] ? frameCycles*1000/cpu.hz : 20;
    until(Math.max(0,begin-(interval<20 ? 116 : 78)));
    menuToggle();
    const root=snapshot();
    const filter=values.cases?.split(',');
    if (filter) for (const name of filter) assert.match(name,/^[012]{3}[0123]$/);
    const noise=Array.from({length:64},(_,i)=>ram[0x700+4*i]);
    const reference=[], carriers=[];
    for (let combo=0;combo<27;combo++) {
        const shapes=combo.toString(3).padStart(3,'0').split('').map(Number);
        if (combo && filter && !filter.some(x=>x.startsWith(shapes.join('')))) continue;
        root();
        for(let i=0;i<3;i++) applyOption(8+i,shapes[i],toneWave+i);
        selectRow(6);
        const preset=snapshot();
        for (let pwm=0;pwm<=3;pwm++) {
            const name=shapes.join('')+pwm;
            if (name!=="0000" && filter && !filter.includes(name)) continue;
            preset();
            if (pwm) {
                while (ram[sidLane]!==pwm) tap(RIGHT,sidLane,'PWM select');
                tap(A,sid,'Enable PWM');
            }
            menuToggle();
            assert.equal(ram[sid],pwm);
            assert.deepEqual([...ram.slice(toneWave,toneWave+3)],shapes);
            assert(tickWord()<begin,'Set a later window start');
            // A busy frame can finish two ticks. Stop at the same packet
            // in every preset, even when the catch-up tick precedes VSYNC.
            for (let n=0;tickWord()<begin-1;n++) {
                if ((n&0xffff)===0) assert(n<cpu.hz*(begin/15+2),'matrix seek stalled');
                cpu.tick();
            }
            let low=ram[ticks], times=[], eligible=[0,0,0,0], bad=[0,0,0,0], first;
            for (let n=0;times.length<=length;n++) {
                cpu.tick();
                if ((n&0xffff)===0) assert(n<cpu.hz*(length/15+2),'playback stalled');
                if (low===ram[ticks]) continue;

                assert.equal(ram[ticks],low=(low+1)&255);
                const tick=times.length;
                times.push(n);
                assert.equal(raster(),mode);
                const regs=ram.slice(live,live+16);
                if (name==='0000') reference.push(regs);
                else assert.deepEqual(regs,reference[tick],name+' tracker drift at '+(begin+tick));
                const step=[0x1fc,0x2fc,0x3fc,0x4fc].map(a=>ram[a]+256*ram[a+1]);
                step.push(ram[0x4fa]);
                if (name==='0000') carriers.push(step);
                else assert.deepEqual(step,carriers[tick],name+' pitch or OSC4 gain at '+(begin+tick));
                if (ram[0x4fa]<127 && !(ram[0x4fb]&3)) {
                    for(let x=0;x<64;x++) assert.equal(ram[0x700+4*x],noise[x],'Noise changed at '+(begin+tick));
                }
                for (let i=0;i<3;i++) {
                    const a=0x1fa+i*256,slot=ram[a+1]&3,off=live+4+4*i;
                    if (!step[i]) continue;
                    assert.notEqual(ram[a],127,name+' muted tone '+i+' at '+(begin+tick));
                    const pure=(ram[off+2]&148)===16 && ram[a+3]<54;
                    if (!pure && slot!==2) continue;
                    const pulse = pure && pwm===i+1 && !ram[pair];
                    const kind = pure && !ram[pair] ? shapes[i] : 0;
                    const type=pulse ? 3 : kind;
                    eligible[type]++;
                    const width=Math.abs((ram[sid+3]>>2)-32);
                    for(let x=0;x<64;x++){
                        const expected=pulse ? (x>=width ? 63 : kind ? wave(kind,x*2) : 0) : wave(kind,x);
                        if (ram[0x700+4*x+slot]!==expected || (pulse && slot!==3)) {
                            bad[type]++;
                            first??=[begin+times.length-1,i,type,slot,x,expected,ram[0x700+4*x+slot]];
                            break;
                        }
                    }
                }
            }
            const ms=times.map(n=>n*1000/cpu.hz);
            const gaps=ms.slice(1).map((t,i)=>t-ms[i]);
            const round=n=>+n.toFixed(2);
            const offsets=ms.map((t,i)=>t-ms[0]-interval*i);
            const entry={name,span:round(Math.max(...offsets)-Math.min(...offsets)),drift:round(ms.at(-1)-ms[0]-interval*length),max:round(Math.max(...gaps)),eligible,bad,first};
            result.push(entry);
            console.log(JSON.stringify(entry));
        }
    }
    assert.equal(result.length,filter ? new Set(['0000',...filter]).size : 108);
    if (result.some(r=>r.first)) process.exitCode=1;
    if (values['max-span']!==undefined) {
        const bound=Number(values['max-span']);
        assert(Number.isFinite(bound) && bound>0);
        for (const r of result) assert(r.span<=bound,r.name+' timing span '+r.span+' ms exceeds '+bound);
    }
}
if (values['switch-waves']) {
    // Run without snapshots: every edit must retain the other voices and
    // keep accepting keys while the previous menu paint is in flight.
    assert(nativeWaves && toneWave && sid && scheme==='wt' && !victory);
    menuToggle();
    const keys=address('native_keys',6);
    const mask=address('native_mode');
    const voice=address('sid_voice');
    const durations=[];
    switchTimes=[];
    const edit=(button,field,value)=>{
        const before=switchTimes.length;
        tap(button,field,'Wave edit');
        assert.equal(ram[field],value);
        waitFor(()=>switchTimes.length>before && ram[ready],12,'Wave edit commit');
        // The button can be sampled just after a tick. Wait for the next
        // commit before inspecting the packed request table.
        const changed=switchTimes.length;
        waitFor(()=>switchTimes.length>changed,12,'Wave edit settle');
        const window=switchTimes.slice(Math.max(0,before-1));
        durations.push(Math.max(...window.slice(1).map((t,i)=>t-window[i])));
        assert.equal(ram[settings],1);
        const owner=ram[sid], waves=[...ram.slice(toneWave,toneWave+3)];
        const primary=owner||waves.findIndex(Boolean)+1;
        assert.equal(ram[voice],primary);
        assert.equal(ram[sidShape],primary ? waves[primary-1] : 0);
        const mixed=waves.some((w,i)=>w && i+1!==owner);
        let expected=0;
        for (const [i,w] of waves.entries()) {
            const bit=i+1===owner ? (mixed?4:0) : w ? 3-w : 0;
            expected |= bit;
            assert.equal(ram[keys+4-2*i],bit);
            assert.equal(ram[keys+5-2*i],bit===1||bit===2 ? 1<<i : 0);
            assert.equal(ram[toneCache+i]===255,!w && i+1!==owner,'MODE label '+i);
        }
        assert.equal(ram[mask],expected);
    };
    for(let i=0;i<3;i++) {
        selectRow(8+i);
        edit(RIGHT,toneWave+i,1);
    }
    selectRow(6);
    edit(A,sid,1);
    for(let i=0;i<2;i++) {
        for(const lane of [2,3,1]) edit(RIGHT,sidLane,lane);
        edit(A,sid,0);
        edit(A,sid,1);
        tap(UP,menuCursor,'Wave C');
        edit(RIGHT,toneWave+2,2);
        edit(RIGHT,toneWave+2,0);
        edit(A,toneWave+2,1);
        selectRow(6);
    }
    edit(A,sid,0);
    const intervals=switchTimes.slice(1).map((t,i)=>t-switchTimes[i]);
    console.log(JSON.stringify({edits:durations.length,ticks:switchTimes.length,
        gaps:timings(intervals),afterEdit:timings(durations)}));
    process.exit(0);
}
if (values.matrix) {
    assert(/^\d+,\d+$/.test(values.matrix),'--matrix FIRST_TICK,INTERVALS');
    assert(toneWave && nativeWaves && !ram[sid] && scheme==='wt');
    runMatrix(...values.matrix.split(',').map(Number));
    process.exit(process.exitCode ?? 0);
}
if (values['key-preset'] !== undefined) {
    const preset = values['key-preset'];
    assert.match(preset,/^[012]{3}[0123]$/);
    assert(values.visual && toneWave && sidLane && scheme==='wt' &&
        !values['all-saw'] && !values['all-tri'] && !startEvery && !values.controls);
    const [a,b,c,pwm] = [...preset].map(Number);
    menuToggle();
    for (const [i,shape] of [a,b,c].entries())
        if (shape!==ram[toneWave+i]) applyOption(8+i,shape,toneWave+i);
    selectRow(6);
    if (ram[sid] && !pwm) tap(A,sid,'Disable PWM');
    if (pwm) {
        for (let n=0;n<3 && ram[sidLane]!==pwm;n++) tap(RIGHT,sidLane,'PWM select');
        if (!ram[sid]) tap(A,sid,'Enable PWM');
    }
    assert.equal(ram[sid],pwm);
    assert.deepEqual([...ram.slice(toneWave,toneWave+3)],[a,b,c]);
}
const initialTicks = tickWord(), initialLoops = values.loop ? ram[loops] : 0;
console.log('GT1', path, hash, { warmup, mode, song, high: ram[high], initialTicks, budget });

// Count real VGA changes only in the three rows, excluding titles and
// list scrolling. The original player has no packed cache; it can still
// serve as a reference for rates and audio hashes.
const periodsBase = map.fragments.some(f => f.name === 'shown_period') && address('shown_period',6);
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
const pwmFont = sidLane ? address('small_font',256) : 0;
const pwmIcons = new Set();
function checkPwmIcon() {
    const shape = sidShape && ram[sidShape];
    const lane = ram[sid] || (shape && (toneWave ? ram[address("sid_voice")] : ram[sidLane]));
    const icon = shape && address('sid_icons',nativeWaves ? 120 : 180);
    const cache = toneWave ? toneCache+lane-1 : sid+5;
    if (!lane || ram[cache]===255) return;
    const hw = 0x1fa+256*(lane-1);
    const width = nativeWaves && !ram[sid]
        ? ((ram[hw+1]&1) && ram[hw]!==127 && key(hw) && (ram[packetBase+6+4*(lane-1)]&148)===16 ? 33 : 0) : ram[sid+4];
    const step = width ? Math.ceil((width-1)*5/32) : 5;
    assert.equal(ram[cache],width ? step : 6,'PWM display cache');
    const ink = width ? [0,3,15,12][lane] : 21;
    const page = ram[0x100]+8+18*lane;
    for (let y=0;y<5;y++) for (let x=13;x<=32;x++) {
        if (sidLane && x<21) {
            const col = x-13;
            const bits = ram[pwmFont+4*('M:'.charCodeAt(col>>2)-32)+(col&3)];
            assert.equal(ram[((page+y)<<8)+x],bits&(128>>y) ? 57 : 16,'PWM prefix '+lane);
            continue;
        }
        const dx = sidLane ? x-22 : (x-14)%9;
        if (shape) {
            const lit = dx>=0 && dx<10 && (ram[icon+60*(shape-1)+10*step+dx]===y ||
                (shape===1 && step>0 && dx===9));
            assert.equal(ram[((page+y)<<8)+x],lit ? ink : 16,'Wave icon '+shape+' at '+x+','+y);
            continue;
        }
        const lit = (sidLane ? x>=22 && x<=30 : x>13 && x<32) && ((y===4 && (dx<=1 || dx>=step+1)) ||
            (step>0 && (dx===1 || dx===step+1 || (y===0 && dx>=1 && dx<=step+1))));
        assert.equal(ram[((page+y)<<8)+x],lit ? ink : 16,'PWM icon '+lane+' at '+x+','+y);
    }
    if (width) pwmIcons.add(step);
}
function checkLanes() {
    if (sidGain) checkPwmIcon();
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
            const overlay = noiseFace && (ram[liveBase+6+4*i]&128) ? noiseKeys[visualNoise()] : null;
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

const noiseOn = () => ram[0x2c] && (ram[0x21] & 3) === 3 && key(0x4fa) &&
    (ram[0x4fb] & 3) === 0 && ram[0x4fa] < 127;
let frames = 0, count = 0, noiseTicks = 0, noiseFrames = 0, audioFrames = 0;
const fastNoise = map.fragments.some(f => f.name === 'n_last');
// Strict per-tick R6 remains the default. For budgeted sweeps check
// the gate against live AY and the complete overlay against the last
// accepted R6. No other stale period is valid, even for a single tick.
const sweepSeen = values['noise-sweep'] ? address('n_seen') : 0;
if (sweepSeen) assert(values.visual && fastNoise, '--noise-sweep requires --visual and N overlays');
const visualNoise = () => sweepSeen ? ram[sweepSeen] : ram[liveBase+2];
let previousNoise, previousGate = false, deferredNoise = 0, noiseLag = 0, longestNoiseLag = 0;
if (sweepSeen && initialTicks) {
    // Menu operations may leave a sweep in progress before measurement.
    previousNoise = ram[sweepSeen];
    const last = address('n_last',3);
    previousGate = ram.slice(last,last+3).some(Boolean);
}
const packetBase = values.live || map.fragments.some(f => f.name === 'pair_dirty') ? address('live',16) : 0;
let checkedTick = 0, sampledTick = 0, noiseSamples = 0, noiseMiss = 0, noiseFalse = 0, noiseShort = 0, noiseShortMiss = 0;
const pulses = [0,0,0], seen = [false,false,false];
// Once per packet at pt_wait, after drawing. Count actual visible tone
// changes separately from lane visits. E and N can hide a correct key.
// checkLanes independently verifies the face pixels against this cache.
const keyStats = liveBase && laneData && fastNoise && noiseFace &&
    ['ay_note','key_xy','n_last'].every(name=>map.fragments.some(f=>f.name===name)) ?
    Array.from({length:3},()=>({changes:0,active:0,matched:0})) : null;
const toneNotes = keyStats && address('ay_note',256);
const keyXY = keyStats && address('key_xy',170);
const noiseOverlay = keyStats && address('n_last',3);
const lastTone = [];
function sampleKeys() {
    const key = (x,g) => x && g ? x*4+(g<=8 ? 1 : g<=36 ? 2 : 3) : 0;
    for (let i=0;i<3;i++) {
        const p = laneData+12*i, src = liveBase+4+4*i, stats = keyStats[i];
        const x = ram[p], noise = noiseKeys[ram[noiseOverlay+i]-1];
        const shown = x===ram[p+4] || x===noise?.x ? 0 : key(x,ram[p+7]);
        if (lastTone[i]!==undefined && shown!==lastTone[i]) stats.changes++;
        lastTone[i] = shown;
        if (!(ram[src+2]&17) || !ram[src+3]) continue;
        let period = ram[src]+256*ram[src+1], offset = 0;
        while (period>=256) { period>>=1; offset+=12; }
        let note = ram[toneNotes+period]-offset;
        while (note<=0) note+=12;
        while (note>84) note-=12;
        const target = ram[keyXY+2*note];
        if (target===ram[p+4] || target===noise?.x) continue;
        stats.active++;
        if (shown===key(target,ram[src+3])) stats.matched++;
    }
}
function sampleNoise() {
    if (sampledTick === count) return;
    sampledTick = count;
    if (keyStats) sampleKeys();
    if (sweepSeen) {
        const pitch=visualNoise(), livePitch=ram[liveBase+2];
        if (pitch!==livePitch) {
            assert(previousGate && (ram[ticks]&7), 'R6 must refresh after silence and every eighth tick');
            assert.equal(pitch,previousNoise,'unrelated R6');
            deferredNoise++;
            longestNoiseLag=Math.max(longestNoiseLag,++noiseLag);
            assert(noiseLag<=7,'R6 starvation');
        } else noiseLag=0;
        previousNoise=pitch;
        previousGate=[6,10,14].some(off=>ram[liveBase+off]&128);
    }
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
            const n = gate ? visualNoise() : 32;
            const y = ram[0x100]+26+i*18;
            if (rawSeen) lastN[i]=visualNoise();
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
const scanBank = map.fragments.find(f=>f.name==='scan_tables');
const upperBank = map.fragments.some(f=>f.name==='ac_gates') ? address('ac_gates',18) : 0;
function checkWave() {
    const base = ram[table] + 256 * ram[table+1];
    const offset = base >= 32768 ? 32768 : 0;
    if (scanBank && base>=scanBank.start && base<scanBank.end) {
        assert.equal(ram[pairDirty],32);
        for(let x=0;x<128;x++)
            assert.equal(ram[0x701+2*x],ram[offset+base+x],'Composite pair at '+count+' bin '+x);
        return;
    }
    const e = ram[edge], m = ram[mask];
    if (m) gateTicks++;
    if (edges) edges.push([count-1,m,e]);
    if (e && e !== oldEdge) gateChanges++;
    oldEdge = e;
    for (let x=0; x<64; x++) {
        const on = m>=6 && m<=10 ? ((m*x-e)&32) : m===3 ? (3*(x-e) & 32) : !m || ((x-e) & m);
        const target = on ? ram[offset+base+((x*ram[stride])&63)] : 0;
        assert.equal(ram[0x701+4*x], target, 'Incorrect gate at tick '+count+' bin '+x);
    }
}
const edges = values.edges ? [] : null;
const trace = values.trace ? [] : null;
const oscillators = values.osc ? [] : null;
const livePackets = values.live ? [] : null;
const tickCycles = values['tick-cycles'] ? [] : null;
function recordTick(cycle) {
    tickCycles?.push(cycle);
    // OSC has a seven-bit low byte and an eight-bit high byte.
    if (oscillators) oscillators.push([0x1fe,0x2fe,0x3fe,0x4fe].map(
        b => (ram[b] & 127) + (ram[b+1] << 7)));
    if (livePackets) livePackets.push(Buffer.from(ram.subarray(packetBase, packetBase+16)));
    if (trace) trace.push([0x1fa,0x2fa,0x3fa,0x4fa].map(b => Array.from(ram.slice(b,b+4))));
    if (nativeWaves && ram[slot3Kind]===3) {
        for (let x=0;x<64;x++) assert.equal(ram[0x703+4*x],x<32 ? 2*x : 127-2*x,'Spare triangle '+x);
        for (let i=0;i<3;i++) if ((ram[0x1fb+256*i]&3)===3) {
            assert.equal(ram[toneWave+i],2);
            assert.equal(ram[packetBase+6+4*i]&148,16,'TRI over noise or envelope');
        }
    } else if (values['all-saw'] && (ram[sid+1]===65 || (nativeWaves && ram[slot3Kind]===1))) {
        assert(!ram[pairDirty], 'Static saw over paired envelope');
        for (let x=0;x<64;x++) assert.equal(ram[0x703+4*x],x,'Static ramp bin '+x);
        for (let i=0;i<4;i++) {
            if ((ram[0x1fb+256*i]&3)!==3) continue;
            assert(i<3 && (ram[packetBase+6+4*i]&148)===16, 'Saw over noise or envelope');
        }
    } else if (sid && ram[sid+1]) {
        const width = ram[sid+1]-1;
        assert(width <= 32 && !ram[pairDirty], 'Invalid PWM ownership');
        // The open portion of a pulse samples every other bin of the
        // selected source. Only SQUARE has a constant low half.
        const shape = sidShape && ram[sidShape];
        for (let x=0;x<64;x++) {
            const level = shape===1 ? 2*x : shape===2 ? (x<16 ? 4*x : 127-4*x) : 0;
            assert.equal(ram[0x703+4*x], x<width ? level : 63, 'PWM edge '+x+' at tick '+count);
        }
        for (let i=0;i<4;i++) {
            const base = 0x1fa+256*i, slot = ram[base+1];
            if ((slot&3)!==3) continue;
            assert(i<3 && i+1===ram[sid], 'PWM leaked to another oscillator');
            assert.equal(ram[packetBase+6+4*i]&148,16,'PWM over noise or envelope');
            const phase = ram[sid+3]>>2;
            assert.equal(width,Math.abs(phase-32));
            assert.equal(slot,phase<32 ? 127 : 3);
            pulseWidths.add(width);
            pulseTicks++;
        }
    }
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
            if (nativeWaves && ram[toneWave+i] && (ram[packetBase+6+i*4]&148)===16) {
                const saw = ram[toneWave+i]===1;
                for(let x=0;x<64;x++) assert.equal(ram[0x701+4*x],saw ? x : x<32 ? 2*x : 127-2*x,'Static slot 1 bin '+x);
                continue;
            }
            tableTicks++;
            if (left) assert.equal(ram[left], 0, 'Selected unfinished wave');
            if (loadAddr) assert.equal(ram[loadAddr] | ram[loadAddr+1], 0, 'Selected uncommitted wave');
            checkWave();
        }
    }
    if (upperBank && (ram[pairDirty]&64) && ram[0x3fb]===3 && key(0x3fa)) {
        const n = ram[pairDirty]-64;
        assert(n<=8 && ram[0x1fb]===1);
        const ptr = upperBank+2*n;
        const curve = ram[ptr] + 256*ram[ptr+1];
        assert(curve);
        for (let x=0;x<64;x++)
            assert.equal(ram[0x703+4*x],ram[curve+(curve>=32768?32768:0)+x],
                         'Secondary gate at '+count+' bin '+x);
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
const period = rate60 && ram[rate60] ? frameCycles : cpu.hz / 50;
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
const late = gaps.filter(n => Math.abs(n - period) > cpu.hz / 1000).length;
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
if (oscillators) writeFileSync(values.osc, JSON.stringify(oscillators));
if (values.summary) console.log(JSON.stringify({song, mode, scheme, high: ram[high], initialTicks, count, frames, audioFrames,
    cadence,
    ...(sid && {pulseTicks, pulseWidths: pulseWidths.size}),
    ...(sidGain && {pwmIcons: pwmIcons.size}),
    buzzTicks, tableTicks, gateTicks, gateChanges, gapMs, decodeMs, late, maxGapMs: maxGap * 1000 / cpu.hz,
    ...(sweepSeen && {deferredNoise, longestNoiseLag}),
    ...(stageAddr && {visual: {scopeChecks,waveStats,restartCount,nonzeroOrigin,rawMissed,rawLongest,rawMax,rawTicks,rawLate,rawFullFrames,dimN, dimP, gateHits, visibleHits, noiseSamples, noiseMiss, noiseFalse, noiseShort, noiseShortMiss, changes: meter.changes, stageCalls: stageCosts.map(a => a.length),
        ...(keyStats && {toneKeys:keyStats}),
        ...(keyStorePC>=0 && {keyCommits:{immediate:immediateKeys, deferred:deferredKeys, lagMs:timings(keyCommitLag)}}),
        visitGaps: visitGaps.map(g => ({count:g.length,...timings(g)})), renderGaps: renderGaps.map(g => ({count:g.length,...timings(g)})), stageMs: stageCosts.map(timings), paintLagMs: timings(paintLag)}}),
    pitchHash: pitches.digest('hex'), registerHash: registers.digest('hex')}));
assert(count || frames < 3, 'No music ticks');
if (startEvery) assert.equal(pageChanges.length, startPresses.length, 'Lost Start presses');
if (values.loop) assert(looped, `No loop within ${budget} frames; increase --frames`);

if (repeatExtra && values.loop && map.tracks.length > 1 && !ram[loopOne] && !ram[repeatExtra]) {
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
    // A single-song ORDER volume stays in the live decoder at the
    // module loop point. A restart clears ready and resets both counters.
    const boundary = tickWord();
    scan(); scan();
    if (map.tracks.length === 1) {
        assert(ram[ready] && ram[loops] !== initialLoops, 'Single song restarted at EOF');
        assert(((tickWord()-boundary)&65535) < 6, 'Single song reset its tick counter');
    }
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
            if (sidLane && map.tracks.length === 1)
                assert(beforeMenu.subarray(8*160).every(c=>c===16),'Settings leaked into solo playlist');
            menuToggle();
            settle('settings');
            if (map.fragments.some(f=>f.name==='pt_text4')) {
                // Check the staged columns across all four 16-pixel pieces.
                const image = picture(), font = address('small_font',256);
                const labels = ['BUZZ  '+['WAVETABLE','SAW','WAVA','WAVX','WAVA+WAVX'][original],
                                'OCT   '+['1X','2X','AUTO'][ram[high]]];
                if (mixGain) labels.push('NOISE GAIN  '+25*initialGains[0]+'%',
                                         'HIHAT GAIN  '+25*initialGains[1]+'%');
                const pwmLane = sidLane ? ram[sidLane] : 1;
                const pwmOn = sid && ram[sid];
                if (toneWave) labels.splice(0,4,...[0,1,2].map(i=>
                    'TONE'+(i+1)+' WAVE  '+['SQUARE','SAW','TRI'][ram[toneWave+i]]),
                    'NEXTSID '+(pwmOn ? 'ON  ' : 'OFF ')+'<'+'ABC'[pwmLane-1]+'>');
                for (const [row, label] of labels.entries()) {
                    const chars = toneWave && row<3 ? 20 : 16;
                    for (let x=0; x<4*chars; x++) {
                        const ch = label.padEnd(chars).charCodeAt(x>>2);
                        const bits = ram[font+4*(ch-32)+(x&3)];
                        for (let y=0; y<5; y++) {
                            const ink = toneWave && row===3 ? (x<32 ? 57 : x<48 ? (pwmOn ? 12 : 42) : [0,3,15,12][pwmLane]) :
                                x<(!toneWave && row < 2 ? 16 : 48) ? 57 : 63;
                            const expected = (bits & (128>>y)) ? ink : 16;
                            assert.equal(image[(89+row*8+y)*160+11+x], expected,
                                'Menu glyph at row '+row+', x '+x+', y '+y);
                        }
                    }
                }
            }
            // The rapid-edit and ownership tests start on an unmodified
            // preset. Undo the measured preset through the actual menu.
            if (victory || values['all-saw'] || values['all-tri']) {
                if (victory) {
                    selectRow(6);
                    if (ram[sid]) tap(A,sid,'Bypass preset for controls');
                    while (ram[sidLane]!==1) tap(LEFT,sidLane,'Restore lane A');
                }
                for (let i=2;i>=0;i--) applyOption(8+i,0,toneWave+i);
                menuToggle();
                settle('wavePlaylist');
                menuToggle();
                settle('restoredSquare');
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
                    const old = ram[toneWave || classic];
                    scan();
                    if (ram[toneWave || classic]!==old) changes++;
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
                if (toneWave) applyOption(8,0,toneWave);
                else applyOption(0,original,classic);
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
                if (toneWave) {
                    assert.equal(ram[cursor],0);
                    selectRow(3); settle('gainPage');
                }
                assert.equal(ram[cursor],optionRow(3));
                assert.deepEqual(Array.from(ram.slice(mixGain,mixGain+2)),editedGains);
                assert(gainPage.equals(picture().subarray(88*160)), 'Gain display changed on re-entry');
                applyOption(4,1,repeatExtra);
                applyOption(5,1,loopOne);
                settle('playmode');
                // Changing the selector must restore the other
                // two labels without copying into the keys.
                function checkLabels(selected) {
                    const image = picture(), font = address('small_font',256);
                    for (let lane=1;lane<=3;lane++) {
                        if (lane===selected) continue;
                        for (let dx=0;dx<20;dx++) {
                            // An eight-row redraw leaks INK into the first two key rows.
                            // Only test key faces. INK is correct in the separators.
                            if (dx%3!==2) for (let y=0;y<2;y++) assert.notEqual(
                                image[(14+18*lane+y)*160+13+dx],16,'MODE: overwrote keyboard '+lane);
                            const bits = ram[font+4*('MODE:'.charCodeAt(dx>>2)-32)+(dx&3)];
                            for (let y=0;y<5;y++) assert.equal(
                                image[(8+18*lane+y)*160+13+dx],
                                bits & (128>>y) ? 57 : 16, 'Restored MODE: '+lane);
                        }
                    }
                }
                if (sid) {
                    const initial = ram[sid], selected = sidLane && ram[sidLane];
                    function setPwm(lane, target = lane || 1) {
                        if (!sidLane) return applyOption(6,lane,sid);
                        selectRow(6);
                        assert.equal(ram[cursor],optionRow(6));
                        for (let i=0; i<2 && ram[sidLane]!==target; i++)
                            tap(RIGHT,sidLane,'Select PWM channel');
                        if (!!ram[sid] !== !!lane) tap(A,sid,'Toggle PWM');
                        assert.equal(ram[sidLane],target);
                        assert.equal(ram[sid],lane);
                    }
                    setPwm(2);
                    settle('nextsid');
                    menuToggle(); settle('afterSid'); menuToggle(); settle('savedSid');
                    assert.equal(ram[cursor],optionRow(6));
                    assert.equal(ram[sid],2);
                    tap(LEFT,sid,'PWM A'); assert.equal(ram[sid],1);
                    tap(RIGHT,sid,'PWM B'); assert.equal(ram[sid],2);
                    if (sidGain) {
                        checkLabels(2);
                        if (sidLane) {
                            // Repeated toggles must update both the text and the lane.
                            const startTick = tickWord();
                            function checkSwitch(on, lane) {
                                settle(on ? 'pwmOn' : 'pwmOff');
                                assert.equal(ram[sidLane],lane);
                                assert.equal(ram[sid],on ? lane : 0);
                                checkLabels(ram[sid]);
                                const image = picture();
                                const text = 'NEXTSID '+(on?'ON  ':'OFF ')+'<'+' ABC'[lane]+'> ';
                                for (let x=0; x<64; x++) {
                                    const bits = ram[pwmFont+4*(text.charCodeAt(x>>2)-32)+(x&3)];
                                    const ink = x<32 ? 57 : x<48 ? (on?12:42) : [0,3,15,12][lane];
                                    for (let y=0; y<5; y++)
                                        assert.equal(image[(113+y)*160+11+x],bits&(128>>y)?ink:16,'PWM menu '+x+','+y);
                                }
                            }
                            for (let i=0; i<6; i++) {
                                tap(A,sid,'Bypass PWM');
                                checkSwitch(false,ram[sidLane]);
                                const lane = ram[sidLane]%3+1;
                                tap(RIGHT,sidLane,'Preselect while off');
                                checkSwitch(false,lane);
                                cpu.inReg = 255 ^ A;
                                for (let f=0; f<8; f++) scan();
                                cpu.inReg = 255;
                                scan(); scan(); scan();
                                checkSwitch(true,lane);
                            }
                            assert(tickWord()>startTick,'PWM edit restarted or stalled playback');
                        }
                        const gain = ram[sidGain];
                        selectRow(7);
                        assert.equal(ram[cursor],optionRow(7));
                        settle('sidGain');
                        const before = picture().subarray(88*160);
                        tap(gain ? LEFT : RIGHT,sidGain,'Change SID gain');
                        settle('lowerSid');
                        assert.equal(ram[sidGain],gain ? gain-1 : 1);
                        const after = picture().subarray(88*160);
                        assert(!before.equals(after));
                        for (let p=0;p<before.length;p++) {
                            if (before[p]!==after[p]) assert(p%160>=59 && p%160<75 &&
                                Math.floor(p/160)>=25 && Math.floor(p/160)<30,'SID gain repainted other pixels');
                        }
                        tap(gain ? A : LEFT,sidGain,'Restore SID gain');
                        menuToggle(); settle('sidReturn'); menuToggle(); settle('sidSaved');
                        if (toneWave) {
                            assert.equal(ram[cursor],0);
                            selectRow(7); settle('sidGainPage');
                        }
                        assert.equal(ram[sidGain],gain);
                        assert.equal(ram[cursor],optionRow(7));
                        assert(before.equals(picture().subarray(88*160)));
                        selectRow(6);
                        setPwm(0);
                        settle('sidOff');
                        checkLabels(0);
                    }
                    setPwm(initial,selected);
                    if (sidGain) selectRow(7);
                }
                if (sidShape) {
                    selectRow(8);
                    for (const [button,shape] of [[RIGHT,1],[A,2],[A,0],[LEFT,2],[LEFT,1],[LEFT,0]]) {
                        tap(button,sidShape,'Wave selection');
                        settle('wave'+shape);
                        assert.equal(ram[sidShape],shape);
                        checkLabels(shape || ram[sid] ? ram[sidLane] : 0);
                        // VSYNC may occur between packet commit and drawing.
                        // Check the completed icon upon entering the next wait.
                        for (let n=0; n<5*frameCycles; n++) {
                            if (cpu.pc===0x307 && cpu.y*256+cpu.x===waitEntry) break;
                            cpu.tick(); vga.tick();
                        }
                        assert.equal(cpu.y*256+cpu.x,waitEntry);
                        checkPwmIcon();
                        scan(false,true);
                        const image=picture(), text=(toneWave ? ['SQUARE  ','SAW     ','TRI     '] : ['OFF ','SAW ','TRI '])[shape];
                        if (toneWave) for (const y of [89,97,105]) for (let row=0;row<5;row++)
                            assert(image.subarray((y+row)*160+75,(y+row)*160+83).every(c=>c===16),
                                'SQUARE suffix leaked into a shorter setting');
                        for (let x=0;x<4*text.length;x++) {
                            const bits=ram[pwmFont+4*(text.charCodeAt(x>>2)-32)+(x&3)];
                            for (let y=0;y<5;y++)
                                assert.equal(image[(113+y)*160+59+x],bits&(128>>y)?63:16,'Wave setting');
                        }
                    }
                }
                if (toneWave) selectRow(7);
                if (rate60) tap(DOWN,cursor,'Playback rate');
                tap(DOWN,cursor,'Wrap settings');
                assert.equal(ram[cursor],0);
                tap(UP,cursor,'Wrap backwards');
                if (rate60) {
                    assert.equal(ram[cursor],rateRow);
                    tap(UP,cursor,'Previous setting');
                }
                if (sidShape && !toneWave) {
                    assert.equal(ram[cursor],8);
                    tap(UP,cursor,'SID gain');
                }
                if (sidGain) {
                    assert.equal(ram[cursor],optionRow(7));
                    if (!toneWave) tap(UP,cursor,'PWM channel');
                }
                if (toneWave) tap(UP,cursor,'Play mode');
                else if (sid) {
                    assert.equal(ram[cursor],optionRow(6));
                    tap(UP,cursor,'Play mode');
                }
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
