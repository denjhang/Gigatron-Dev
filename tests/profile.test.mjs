// node --test tests/profile.test.mjs
import test from 'node:test';
import assert from 'node:assert/strict';
import {loadGt1} from '../emulator/runjs/resources/gt1.js';
import {FrameMeter, Profile, memoryLayout, validMap} from '../emulator/runjs/resources/profile.js';

const fragments = [
    {start: 0x2fe, end: 0x302, kind: 'CODE', name: 'draw', module: 'demo.c'},
    {start: 0x400, end: 0x402, kind: 'CODE', name: 'draw', module: 'demo.c'},
    {start: 0x8000, end: 0x8010, kind: 'CODE', name: 'draw', module: 'other.c'},
    {start: 0x302, end: 0x306, kind: 'BSS', name: 'state', module: 'demo.c'},
];

test('GT1 loading respects a zero-page first segment and zero size = 256', () => {
    const cpu = {ram: new Uint8Array(131072)};
    const bytes = Uint8Array.of(0, 0x36, 1, 42, 0x80, 0, 0, ...new Uint8Array(256).fill(99), 0, 2, 0);
    const result = loadGt1(cpu, new DataView(bytes.buffer));
    assert.equal(cpu.ram[0x36], 42);
    assert.equal(cpu.ram[0x80ff], 99);
    assert.equal(cpu.ram[0x16], 254);
    assert.equal(cpu.ram[0x17], 2);
    assert.equal(result.entry, 512);
    assert.equal(result.segments[1].end, 0x8100);
    const before = cpu.ram.slice();
    assert.throws(() => loadGt1(cpu, new DataView(Uint8Array.of(2, 0, 1, 9, 3, 0, 5).buffer)));
    assert.deepEqual(cpu.ram, before);
});

test('map validation and mixed pages use exclusive segment ends', () => {
    const map = {sha256: 'abc', fragments};
    assert(validMap(map, 'abc'));
    assert(!validMap(map, 'stale'));
    assert(!validMap({...map, fragments: [{...fragments[0], end: 65537}]}, 'abc'));
    const pages = memoryLayout([{start: 0x2ff, end: 0x304}, {start: 0x300, end: 0x301}], fragments);
    assert.equal(pages[2].loaded, 1);
    assert.equal(pages[3].loaded, 4);
    assert.equal(pages[3].CODE, 2);
    assert.equal(pages[3].BSS, 4);
});

test('split functions coalesce; same name in other modules and banked code do not', () => {
    const p = new Profile();
    p.setLayout(fragments);
    for (const [addr, bank] of [[0x2ff,0], [0x400,0], [0x8000,0], [0x8000,0x18000], [0x302,0]]) {
        p.fetch({x: addr & 255, y: addr >>> 8, bank});
    }
    const r = p.report();
    assert.equal(r.total, 5);
    assert.deepEqual(r.bankHits, [3,1,1,0]);
    assert.equal(r.hot[0].count, 2);
    assert.equal(r.hot.length, 4);
    assert.equal(r.paths.length, 3);
    assert.equal(r.paths[0].to.module, 'other.c');
    assert.equal(r.paths[1].to.address, 0x10000);
    assert.equal(r.paths[2].to.module, 'RAM');
    p.reset();
    assert.equal(p.report().total, 0);
    assert.equal(p.report().paths.length, 0);
});

test('identical frames count as refreshes, not changes; scanline changes count', () => {
    const meter = new FrameMeter(0);
    const pixels = new Uint8ClampedArray(640 * 480 * 4);
    meter.frame(pixels);
    meter.frame(pixels);
    pixels[640 * 4] = 85;
    meter.frame(pixels);
    meter.cycles = 100;
    assert.deepEqual(meter.read(500, 200), {refresh: 6, changes: 2, speed: 100});
    meter.frame(pixels);
    assert.equal(meter.read(1000, 200).changes, 0);
});
