// Decode only this cartridge's Screen 2 layout. Compare coherent VRAM snapshots
// against the actual WebMSX scanout, including the two coincident ball layers.
export function decode(vram) {
    const pixels = new Uint8Array(256 * 192);
    for (let cell = 0; cell < 768; cell++) {
        const tile = ((cell & 768) + vram[0x1800 + cell]) * 8;
        const pos = (cell >> 5) * 2048 + (cell & 31) * 8;
        for (let y = 0; y < 8; y++) {
            const pattern = vram[tile + y], colors = vram[0x2000 + tile + y];
            for (let x = 0; x < 8; x++)
                pixels[pos + y * 256 + x] = pattern & (128 >> x) ? colors >> 4 : colors & 15;
        }
    }
    // Entries 0..3 take priority in ascending order. Reject unexpected visible slots.
    const active = [];
    for (let i = 0x1b00; i < 0x1b80; i += 4) {
        const sy = vram[i];
        if (sy === 208) break;
        if (sy >= 191 && sy < 248) continue;
        if (i >= 0x1b10) throw Error('Unexpected visible SAT slot');
        active.push(i);
    }
    for (const i of active.reverse()) {
        const x = vram[i+1] - (vram[i+3] & 128 ? 32 : 0);
        const color = vram[i+3] & 15;
        if (!color) continue;
        for (let dy = 0; dy < 8; dy++) {
            const y = (vram[i] + 1 + dy) & 255;
            if (y >= 192) continue;
            const row = vram[0x3800 + vram[i+2] * 8 + dy];
            for (let dx = 0; dx < 8; dx++)
                if (x+dx >= 0 && x+dx < 256 && (row & (128 >> dx))) pixels[y*256+x+dx] = color;
        }
    }
    return pixels;
}

// This runs at the VDP's mid-scanline event, before any later VRAM updates.
export function decodeLine(mem, y, dest) {
    const start = y * 256;
    for (let col = 0; col < 32; col++) {
        const addr = tileBase(mem, (y >> 3)*32+col) + y%8;
        const pair = mem[0x2000+addr];
        for (let bit = 0; bit < 8; bit++)
            dest[start + col*8 + bit] = mem[addr] & (128 >> bit) ? pair >> 4 : pair & 15;
    }
    for (let i = 0x1b0c; i >= 0x1b00; i -= 4) {
        const row = (y-mem[i]-1) & 255;
        const color = mem[i+3] & 15;
        if (row > 7 || !color) continue;
        const bits = mem[0x3800 + 8*mem[i+2]+row];
        const left = mem[i+1] - (mem[i+3] & 128 ? 32 : 0);
        for (let dx = 0; dx < 8; dx++)
            if ((bits & (128 >> dx)) && left+dx >= 0 && left+dx < 256)
                dest[start+left+dx] = color;
    }
}

// Host-side prototype: one Screen 2 cell maps to 5x5 on a 160x120 GT display.
// These nearest-neighbour samples also define the full-frame comparison oracle.
const sample = [0, 2, 4, 5, 7];
export function sampleAt(x) { return (x / 5 | 0) * 8 + sample[x % 5]; }

function tileBase(mem, cell) {
    return (cell & 0x300) * 8 + mem[0x1800 + cell] * 8;
}

// Covers the entire old/new sprite, including wrapped negative Y positions.
function damage(mem, dirty) {
    for (let i = 0x1b00; i < 0x1b10; i += 4) {
        if (mem[i] === 208) break;
        if (!(mem[i+3] & 15) || !mem.readBigUInt64LE(0x3800 + mem[i+2]*8)) continue;
        const x = mem[i+1] - (mem[i+3] & 128 ? 32 : 0);
        for (let dy = 0; dy < 8; dy++) {
            const y = (mem[i]+1+dy) & 255;
            if (y >= 192) continue;
            for (let col = x >> 3; col <= (x+7) >> 3; col++)
                if (col >= 0 && col < 32) dirty.add((y >> 3)*32 + col);
        }
    }
}

export class TileCache {
    pixels = new Uint8Array(160*120);
    tiles = new Map();
    sameNameUpdates = 0;

    update(mem, prev) {
        const dirty = new Set();
        for (let cell = 0; cell < 768; cell++) {
            const base = tileBase(mem, cell);
            if (!prev || base !== tileBase(prev, cell)) {
                dirty.add(cell);
            } else if (mem.readBigUInt64LE(base) !== prev.readBigUInt64LE(base)
                || mem.readBigUInt64LE(base+8192) !== prev.readBigUInt64LE(base+8192)) {
                this.sameNameUpdates++;
                dirty.add(cell);
            }
        }
        // Slot 0 moves, but pattern 0 is empty in this ROM.
        if (!prev || !mem.subarray(0x1b04,0x1b10).equals(prev.subarray(0x1b04,0x1b10))
            || !mem.subarray(0x3800,0x3820).equals(prev.subarray(0x3800,0x3820))) {
            if (prev) damage(prev, dirty);
            damage(mem, dirty);
        }
        if (!dirty.size) return 0;
        for (const cell of dirty) {
            const base = tileBase(mem, cell);
            const key = mem.subarray(base,base+8).toString('hex') + mem.subarray(base+8192,base+8200).toString('hex');
            let tile = this.tiles.get(key);
            if (!tile) {
                tile = new Uint8Array(25);
                for (const [y, row] of sample.entries()) {
                    const bits = mem[base+row], pair = mem[base+8192+row];
                    for (const [x, col] of sample.entries())
                        tile[5*y+x] = bits & (128 >> col) ? pair >> 4 : pair & 15;
                }
                this.tiles.set(key, tile);
            }
            const left = (cell % 32)*5, top = (cell >> 5)*5;
            for (let y = 0; y < 5; y++)
                this.pixels.set(tile.subarray(y*5,y*5+5), (top+y)*160+left);
        }
        // Restore occluded players and apply the two ball layers and shadow
        // only inside dirty cells. Slot 0 has a verified all-zero mask.
        for (let i = 0x1b0c; i >= 0x1b04; i -= 4) {
            const color = mem[i+3] & 15;
            if (!color) continue;
            const x0 = mem[i+1] - (mem[i+3] & 128 ? 32 : 0);
            const y0 = mem[i] < 248 ? mem[i]+1 : mem[i]-255;
            const addr = 0x3800 + mem[i+2]*8;
            for (let y = Math.max(0, y0*5 >> 3); y < 120 && sampleAt(y) < y0+8; y++) {
                const dy = sampleAt(y)-y0;
                if (dy < 0) continue;
                for (let x = Math.max(0, x0*5 >> 3); x < 160 && sampleAt(x) < x0+8; x++) {
                    if (!dirty.has((y / 5 | 0)*32 + (x / 5 | 0))) continue;
                    const dx = sampleAt(x)-x0;
                    if (dx >= 0 && (mem[addr+dy] & (128 >> dx))) this.pixels[y*160+x] = color;
                }
            }
        }
        return dirty.size;
    }
}
