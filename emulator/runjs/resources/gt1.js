/** Common GT1 loading path for the 128K frontend and deterministic replays. */
export function findSysExec(cpu) {
    const hi = cpu.rom[0x00ad];
    const lo = cpu.rom[0x00ae];
    if ((hi & 0xff00) === 0x1400 && (lo & 0xff00) === 0xe000) {
        return ((hi & 0xff) << 8) | (lo & 0xff);
    }
    return -1;
}

export function loadGt1(cpu, data) {
    let channels = 3;
    let offset = 0;
    let entry = 0x200;
    const segments = [];
    while (offset < data.byteLength) {
        if (data.byteLength - offset < 3) throw new Error('Truncated GT1 header');
        if (offset && !data.getUint8(offset)) {
            entry = data.getUint16(offset + 1);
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
    for (const { start, end, offset } of segments) {
        cpu.ram.set(new Uint8Array(data.buffer, data.byteOffset + offset, end - start), start);
    }
    cpu.ram[0x21] |= channels;
    // vPC and vLR point two bytes before the entry, wrapping within its page.
    for (const reg of [0x16, 0x1a]) {
        cpu.ram[reg] = (entry - 2) & 255;
        cpu.ram[reg + 1] = entry >> 8;
    }
    cpu.nextpc = 0x300;
    cpu.ac = (-18 / 2) & 255;
    return { entry, segments };
}
