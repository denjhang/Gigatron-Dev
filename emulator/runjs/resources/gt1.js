/** Common GT1 loading path for the 128K frontend and deterministic replays. */
export function findSysExec(cpu) {
    const hi = cpu.rom[0x00ad];
    const lo = cpu.rom[0x00ae];
    if ((hi & 0xff00) === 0x1400 && (lo & 0xff00) === 0xe000) {
        return ((hi & 0xff) << 8) | (lo & 0xff);
    }
    return -1;
}

export function loadGt1(cpu, data, {allowReplay = false} = {}) {
    let channels = 3;
    let offset = 0;
    let entry = 0x200;
    const segments = [];
    let bank3 = null;
    while (offset < data.byteLength) {
        if (data.byteLength - offset < 3) throw new Error('Truncated GT1 header');
        if (offset && !data.getUint8(offset)) {
            entry = data.getUint16(offset + 1);
            // Optional local GT1 extension. Only stage the fourth physical
            // RAM bank. Execution and bank selection stay on the vCPU.
            const tail = offset + 3;
            if (data.byteLength >= tail + 4 && data.getUint32(tail) === 0x47544233) {
                if (cpu.ram.length < 131072 || data.byteLength !== tail + 4 + 32768)
                    throw new Error('GTB3 requires 128 KiB RAM and one complete 32 KiB bank');
                bank3 = new Uint8Array(data.buffer, data.byteOffset + tail + 4, 32768);
            }
            break;
        }
        const start = data.getUint16(offset);
        const size = data.getUint8(offset + 2) || 256;
        offset += 3;
        if (offset + size > data.byteLength || start + size > 65536) {
            throw new Error('Invalid GT1 segment');
        }
        if (!(((start >> 8) - 1) & 0xfc) && !(((start & 255) + size + 1) & 0xfe)) channels = 0;
        segments.push({ start, end: start + size, offset });
        offset += size;
    }
    if (!segments.length) throw new Error('Empty GT1');
    // Direct dev7 loads follow a reset. Clear only user variables, before
    // the GT1's explicit data, preserving vIRQ context and the carry byte.
    if ((cpu.ram[0x21] & 0xf8) === 0xf8) {
        cpu.ram.fill(0, 0x36, 0x100);
        cpu.ram[0x80] = 1;
        cpu.ram[0x11] = 0xff;
    }
    for (const { start, end, offset } of segments) {
        cpu.ram.set(new Uint8Array(data.buffer, data.byteOffset + offset, end - start), start);
    }
    let replayRequested;
    if (bank3) {
        cpu.ram.set(bank3, 0x18000);
        // Optional GTB3 restart mailbox. Never touch unrelated trailers or
        // advertise a loader that cannot reinstall the original image.
        const marker = 0x18000 + 40;
        if (allowReplay && bank3[44] === 0 &&
            new DataView(bank3.buffer, bank3.byteOffset).getUint32(40) === 0x524c4431) {
            cpu.ram[marker + 4] = 1;
            replayRequested = () => cpu.ram[marker + 4] === 2;
        }
    }
    cpu.ram[0x21] |= channels;
    // A zero execution address requests a halt, not a jump into page zero.
    if (entry === 0) {
        entry = 0x22;
        cpu.ram[entry] = 0xb4;
        cpu.ram[entry + 1] = 0x80;
    }
    // vPC and vLR point two bytes before the entry, wrapping within its page.
    for (const reg of [0x16, 0x1a]) {
        cpu.ram[reg] = (entry - 2) & 255;
        cpu.ram[reg + 1] = entry >> 8;
    }
    cpu.nextpc = 0x300;
    cpu.ac = (-18 / 2) & 255;
    return { entry, segments, replayRequested };
}
