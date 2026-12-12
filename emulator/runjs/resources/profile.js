// Counts dispatches, not retired instructions or elapsed time. A retried SYS counts again.
export const ROM_128K7S8 = '3b3be025f31b1e9158d61b37ef7393e4fcd536f43ce89e707823c307e43c1e59';
export const hex = value => '$' + value.toString(16).toUpperCase().padStart(4, '0');

export async function digest(data) {
    const hash = await crypto.subtle.digest('SHA-256', data);
    return Array.from(new Uint8Array(hash), b => b.toString(16).padStart(2, '0')).join('');
}

export function memoryLayout(segments, fragments) {
    const loaded = new Uint8Array(65536);
    for (const { start, end } of segments) loaded.fill(1, start, end);
    const pages = Array.from({length: 256}, (_, page) => ({
        page, loaded: 0, CODE: 0, DATA: 0, BSS: 0, fragments: [],
    }));
    for (let addr = 0; addr < loaded.length; addr++) pages[addr >> 8].loaded += loaded[addr];
    for (const f of fragments) {
        for (let page = f.start >> 8; page * 256 < f.end; page++) {
            const bytes = Math.min(f.end, (page + 1) * 256) - Math.max(f.start, page * 256);
            pages[page][f.kind] += bytes;
            pages[page].fragments.push(f);
        }
    }
    return pages;
}

export function validMap(map, hash) {
    return map && map.sha256 === hash && Array.isArray(map.fragments) &&
        map.fragments.every(f => f && Number.isInteger(f.start) && Number.isInteger(f.end) &&
            f.start >= 0 && f.start < f.end && f.end <= 65536 &&
            ['CODE', 'DATA', 'BSS'].includes(f.kind) && typeof f.name === 'string' &&
            typeof f.module === 'string');
}

export class Profile {
    constructor() {
        this.enabled = true;
        this.setLayout([]);
    }

    setLayout(fragments) {
        this.fragments = fragments;
        this.names = [];
        this.lookup = new Int32Array(65536).fill(-1);
        const ids = new Map();
        for (const f of fragments) {
            if (f.kind !== 'CODE') continue;
            const key = f.module + ':' + f.name;
            if (!ids.has(key)) {
                ids.set(key, this.names.length);
                this.names.push({name: f.name, module: f.module, address: f.start});
            }
            this.lookup.fill(ids.get(key), f.start, f.end);
        }
        this.reset();
    }

    reset() {
        this.total = 0;
        this.last = -1;
        this.counts = new Map();
        this.edges = new Map();
        this.bankHits = [0, 0, 0, 0];
        this.truncated = false;
    }

    // Called immediately before the native ld [y,x] at $0307 on 128k7s8.
    fetch(cpu) {
        const addr = (cpu.y << 8) | cpu.x;
        const physical = addr & 0x8000 ? addr ^ cpu.bank : addr;
        this.bankHits[physical >> 15]++;
        // The linker map describes the original loaded banks, not swapped-in overlays.
        let id = physical === addr ? this.lookup[addr] : -1;
        if (id < 0) id = physical + 65536;
        this.total++;
        this.counts.set(id, (this.counts.get(id) || 0) + 1);
        if (this.last !== id && this.last >= 0) {
            const pair = this.last * 262144 + id;
            const old = this.edges.get(pair);
            if (old || this.edges.size < 16384) this.edges.set(pair, (old || 0) + 1);
            else this.truncated = true;
        }
        this.last = id;
    }

    symbol(id) {
        if (id < 65536) return this.names[id];
        const address = id - 65536;
        return {name: hex(address), module: 'RAM', address};
    }

    report(limit = Infinity) {
        const top = map => Array.from(map).sort((a, b) => b[1] - a[1]).slice(0, limit);
        return {
            total: this.total, bankHits: this.bankHits.slice(), truncated: this.truncated,
            hot: top(this.counts).map(([id, count]) => ({...this.symbol(id), count})),
            paths: top(this.edges).map(([pair, count]) => ({
                from: this.symbol(Math.floor(pair / 262144)), to: this.symbol(pair % 262144), count,
            })),
        };
    }
}

// VGA emits each physical pixel four times horizontally. Compare all 480 lines,
// including scanline mode changes, once per emulated VSYNC (not browser rAF).
export class FrameMeter {
    constructor(now) {
        this.start = now;
        this.frames = this.changes = this.cycles = 0;
        this.previous = null;
    }

    frame(pixels) {
        const words = new Uint32Array(pixels.buffer, pixels.byteOffset, pixels.byteLength / 4);
        this.frames++;
        if (!this.previous) {
            this.previous = words.slice();
            return;
        }
        for (let i = 0; i < words.length; i += 4) {
            if (words[i] !== this.previous[i]) {
                this.changes++;
                this.previous.set(words);
                break;
            }
        }
    }

    read(now, hz) {
        const seconds = (now - this.start) / 1000;
        const result = {
            refresh: this.frames / seconds, changes: this.changes / seconds,
            speed: 100 * this.cycles / (seconds * hz),
        };
        this.start = now;
        this.frames = this.changes = this.cycles = 0;
        return result;
    }
}
