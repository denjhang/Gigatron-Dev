// Run the reference capture first. Translate the same ball through all 8x8
// alignments over a player, then clear it and check background restoration.
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { decode, sampleAt, TileCache } from '../games/volleyball/screen.mjs';

const mem = readFileSync(new URL('../build/volleyball/webmsx/sample.vram', import.meta.url));
const cache = new TileCache();
let prev;
function compare() {
    const count = cache.update(mem, prev);
    const full = decode(mem);
    for (let y = 0; y < 120; y++)
        for (let x = 0; x < 160; x++)
            assert.equal(cache.pixels[y*160+x], full[sampleAt(y)*256+sampleAt(x)]);
    prev = Buffer.from(mem);
    return count;
}

function place(x, y, height) {
    for (const i of [0x1b04, 0x1b08, 0x1b0c]) {
        mem[i] = (i === 0x1b0c ? y : y-height)-1;
        mem[i+1] = x;
    }
    mem[0x1b0f] = 14;
}

function hide() {
    for (const i of [0x1b04, 0x1b08, 0x1b0c]) mem[i] = 191;
}

hide();
assert.equal(compare(), 768);
const background = cache.pixels.slice();
mem[0x1b01]++;
assert.equal(compare(), 0);  // Pattern 0 is empty.
const coverage = [[], [], []];
for (let y = 0; y < 8; y++) {
    for (let x = 0; x < 8; x++) {
        place(104+x, 104+y, 16);
        compare();
        const count = [0,0,0];
        for (let j = 0; j < 120; j++) {
            const row = sampleAt(j)-88-y;
            for (let i = 0; i < 160; i++) {
                const col = sampleAt(i)-104-x;
                if (col < 0 || col >= 8) continue;
                const bit = 128 >> col;
                if (row >= 0 && row < 8) {
                    if (mem[0x3808+row] & bit) count[0]++;
                    else if (mem[0x3810+row] & bit) count[1]++;
                }
                if (row >= 16 && row < 24 && (mem[0x3818+row-16] & bit)) count[2]++;
            }
        }
        count.forEach((n, i) => coverage[i].push(n));
    }
}
assert.deepEqual(coverage.map(values => [Math.min(...values),Math.max(...values)]),
                 [[3,7], [6,10], [4,8]]);
for (const args of [[110,90,0], [253,190,6], [0,3,5]]) {
    place(...args);
    compare();
}
hide();
compare();
assert.deepEqual(cache.pixels, background);

// Change only the pattern and then only its colors. The name table stays fixed.
const tile = mem[0x1800]*8;
mem[tile] ^= 0xff;
assert.ok(compare() > 0);
mem[tile+0x2000] ^= 0xff;
assert.ok(compare() > 0);
console.log('OK: 64 alignments, overlap, clipping, restore and same-name tile updates');
