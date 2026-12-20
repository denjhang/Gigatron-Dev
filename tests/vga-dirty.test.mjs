import test from 'node:test';
import assert from 'node:assert/strict';
import { Vga } from '../emulator/runjs/resources/vga.js';

function screen() {
    const calls = [];
    const canvas = {getContext: () => ({
        getImageData: () => ({data: new Uint8ClampedArray(32 * 32 * 4)}),
        putImageData: (data, x, y, ...rect) => calls.push(rect),
    })};
    const cpu = {out: 0};
    const options = {visible: 32, pulse: 0, backPorch: 0};
    const vga = new Vga(canvas, cpu, {horizontal: options, vertical: options});
    function dot(x, y, color) {
        vga.col = x;
        vga.row = y;
        cpu.out = color;
        vga.tick();
    }
    assert.deepEqual(calls.pop(), []); // clear the canvas once at power on
    return {vga, calls, dot};
}

test('unchanged dots produce no upload, independent changes stay local', () => {
    const {vga, calls, dot} = screen();
    dot(4, 6, 0x1b);
    dot(20, 17, 0x3f);
    vga.render();
    assert.deepEqual(calls, [[4, 6, 4, 1], [20, 17, 4, 1]]);
    for (let x = 4; x < 8; x++) {
        const pos = (6 * 32 + x) * 4;
        assert.deepEqual([...vga.pixels.slice(pos, pos + 4)], [255, 170, 85, 255]);
    }
    calls.length = 0;
    dot(4, 6, 0x1b);
    vga.render();
    assert.deepEqual(calls, []);
    dot(4, 6, 0);
    vga.render();
    assert.deepEqual(calls, [[4, 6, 4, 1]]);
});

test('a direct load blanks old pixels until the first complete scan', () => {
    const {vga, dot} = screen();
    dot(4, 6, 63);
    vga.beginLoad();
    const dark = () => assert(vga.words.every(value => value === vga.words[0]));
    dark();
    dot(4, 6, 0xbf);
    dot(8, 6, 63);
    dark();
    vga.endLoad();
    dot(12, 6, 0xbf);
    dark();
    dot(16, 6, 0);
    dot(4, 6, 63);
    assert.notEqual(vga.words[6 * 32 + 4], vga.words[0]);
});

test('adjacent changes coalesce across scanline bands', () => {
    const {vga, calls, dot} = screen();
    for (let y = 8; y < 22; y++) {
        dot(8, y, 0x3c);
        dot(12, y, 0x0f);
    }
    vga.render();
    assert.deepEqual(calls, [[8, 8, 8, 14]]);
});
