export const VSYNC = 0x80;
export const HSYNC = 0x40;

// Use native RGBA words on either byte order. Each Gigatron dot spans four
// identical canvas pixels, but each physical scanline is independent.
const rgba = new Uint8ClampedArray(64 * 4);
for (let c = 0; c < 64; c++) {
    rgba.set([85 * (c & 3), 85 * ((c >> 2) & 3), 85 * (c >> 4), 255], c * 4);
}
const palette = new Uint32Array(rgba.buffer);
const bandHeight = 16;

/** Vga */
export class Vga {
    /** Create a new Vga
     * @param {HTMLCanvasElement} canvas
     * @param {Gigatron} cpu
     * @param {Object} options
     */
    constructor(canvas, cpu, options) {
        this.canvas = canvas;
        this.width = this.canvas.width = options.horizontal.visible;
        this.canvas.height = options.vertical.visible;
        this.ctx = canvas.getContext('2d', {
            alpha: false,
        });
        this.imageData = this.ctx.getImageData(
            0, 0,
            canvas.width, canvas.height);
        this.pixels = this.imageData.data;
        this.words = new Uint32Array(this.pixels.buffer, this.pixels.byteOffset, this.pixels.length / 4);
        this.words.fill(palette[0]);
        this.left = new Uint16Array(Math.ceil(canvas.height / bandHeight)).fill(this.width);
        this.right = new Uint16Array(this.left.length);
        this.first = new Uint16Array(this.left.length).fill(canvas.height);
        this.last = new Uint16Array(this.left.length);
        this.cpu = cpu;
        this.row = 0;
        this.minRow = options.vertical.backPorch + options.vertical.pulse;
        this.maxRow = this.minRow + options.vertical.visible;
        this.col = 0;
        this.minCol = options.horizontal.backPorch + options.horizontal.pulse;
        this.maxCol = this.minCol + options.horizontal.visible;
        this.out = 0;
        this.loading = false;
        this.resumeAtSync = false;
        this.ctx.putImageData(this.imageData, 0, 0);
    }

    // Keep sync tracking active during a direct load. Reset executes the
    // ROM menu before SYS_Exec, when video pages may still contain random
    // power-on data or pixels left by the previous program.
    beginLoad() {
        this.loading = true;
        this.resumeAtSync = false;
        this.words.fill(palette[0]);
        this.ctx.putImageData(this.imageData, 0, 0);
    }

    endLoad() {
        this.resumeAtSync = this.loading;
    }

    // Only upload changed rectangles. Coalesce adjacent bands for games
    // scrolling the whole screen, but don't join unrelated keyboard lanes.
    render() {
        for (let i = 0; i < this.left.length; i++) {
            if (!this.right[i]) continue;
            const x = this.left[i], y = this.first[i], right = this.right[i];
            let end = i;
            while (this.left[end + 1] === x && this.right[end + 1] === right &&
                   this.first[end + 1] === this.last[end]) end++;
            this.ctx.putImageData(this.imageData, 0, 0, x, y, right - x, this.last[end] - y);
            for (; i <= end; i++) {
                this.left[i] = this.width;
                this.first[i] = this.maxRow;
                this.right[i] = this.last[i] = 0;
            }
            i--;
        }
    }

    /** advance simulation by one tick */
    tick() {
        const out = this.cpu.out;
        const falling = this.out & ~out;
        if (falling & VSYNC) {
            this.row = -1; // After 4 more CPU cycles HSYNC increments row to 0
            this.onFrame?.(this.pixels);
            this.render();
            if (this.resumeAtSync) this.loading = this.resumeAtSync = false;
        }
        if (falling & HSYNC) {
            this.col = 0;
            this.row++;
        }
        this.out = out;
        if (this.row >= this.minRow && this.row < this.maxRow &&
            this.col >= this.minCol && this.col < this.maxCol && !this.loading) {
            const x = this.col - this.minCol, y = this.row - this.minRow;
            const p = y * this.width + x, color = palette[out & 63];
            const words = this.words;
            if (words[p] !== color) {
                words[p] = words[p + 1] = words[p + 2] = words[p + 3] = color;
                const band = Math.floor(y / bandHeight);
                if (x < this.left[band]) this.left[band] = x;
                if (x + 4 > this.right[band]) this.right[band] = x + 4;
                if (y < this.first[band]) this.first[band] = y;
                this.last[band] = y + 1;
            }
        }
        this.col += 4;
    }
}
