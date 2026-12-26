"""Plain GT1 bootstrap for the 128K7S8 resident build.

Only bank 0 and bank 1 are writable by the loader. Start in common RAM,
unpack sprites into bank 3, stage art in bank 2, then replace bank 1 with
the linked program. Replay the original low RAM preload before entering it.
"""
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile


def gt1z_tool():
    override = os.environ.get('GT1Z')
    if override:
        return override
    installed = shutil.which('gt1z')
    if installed:
        return installed
    # Local read-only Gigatron reference checkout on the development machine.
    local = Path('E:/working/vscode-projects/Reference_Project/Gigatron/'
                 'gigatron-rom-master-7e50019/Utils/gt1z/gt1z.exe')
    if local.is_file():
        return local
    raise FileNotFoundError('Set GT1Z to the gt1z executable from gigatron-rom/Utils/gt1z')


def pack(src):
    """Encode a complete bank as a relocatable, full-page GT1Z stream."""
    assert len(src) % 256 == 0 and 0 < len(src) <= 32768
    tool = gt1z_tool()
    with tempfile.TemporaryDirectory() as tmp:
        gt = Path(tmp) / 'bank.gt1'
        z = gt.with_suffix('.gt1z')
        check = gt.with_name('decoded.gt1')
        gt.write_bytes(pages(0x8000, src) + b'\x00\x80\x00')
        subprocess.run([tool, '-c', gt, z], check=True)
        subprocess.run([tool, '-d', z, check], check=True)
        if check.read_bytes() != gt.read_bytes():
            raise ValueError('GT1Z round trip changed the data or segment layout')
        data = z.read_bytes()
    if not data.startswith(b'\x00\xff\x80\x00') or not data.endswith(b'\x00\x80\x00'):
        raise ValueError('Expected a GT1Z stream for $8000')
    return data


def segment(addr, data):
    assert data and (addr & 255) + len(data) <= 256 and 256 <= addr < 65536
    return addr.to_bytes(2, 'big') + bytes([len(data) & 255]) + data


def pages(addr, data):
    return b''.join(segment(addr+i, data[i:i+256]) for i in range(0, len(data), 256))


class Page:
    """Emit one page of vCPU7 code using the same opcode definitions as GLCC."""
    def __init__(self, interface):
        self.interface = interface
        self.code = bytearray()
        self.labels = {}
        self.fixups = {}

    def __call__(self, *args):
        for a in args:
            if isinstance(a, str):
                if a.startswith('.'):
                    self.fixups[len(self.code)] = a
                    a = 0
                else:
                    op = int(self.interface[a], 0)
                    assert op >> 8 in (3, 0x35)
                    if op >> 8 == 0x35:
                        self.code.append(0x35)
                    a = op & 255
            self.code.append(a)

    def label(self, name):
        assert name not in self.labels
        self.labels[name] = len(self.code)

    def mov(self, dst, value):
        self('MOVIW_v7', dst, value >> 8, value & 255)

    def call(self, addr):
        self('CALLI_v5', addr & 255, addr >> 8)

    def finish(self, origin=0):
        for pos, name in self.fixups.items():
            self.code[pos] = (origin + self.labels[name] - 2) & 255
        assert (origin & 255) + len(self.code) <= 254
        return bytes(self.code)


# vCPU7 ABI. $90..$9b are scratch registers until the GLCC entry point.
T2, T3, SYSFN = 0x88, 0x8a, 0x22
SRC, TOKEN, COUNT, LENGTH, DX, DY, TEMP = 0x90, 0x92, 0x94, 0x95, 0x96, 0x98, 0x9a
START, DECODE, FINISH = 0x7d00, 0x7e00, 0x7f60


def decoder(interface):
    """GT1Z decoder for contiguous whole pages at $8000, not a general loader.

    The standard GT1 footer controls execution. The embedded files keep
    their own headers and footers so each can be checked with gt1z -v.
    T3 reads the stream except during back-references. T2 advances linearly
    because every segment here ends exactly at the next page boundary.
    """
    d = Page(interface)

    def read(dst):
        d('PEEKV_v7', T3, 'ST', dst, 'INCV_v7', T3)

    d.mov(T3, 0x0804)
    d.mov(T2, 0x8000)
    d.mov(DX, 1)
    d.mov(DY, 0)
    d.label('.token')
    read(TOKEN)
    # DLLLMMMM: copy L literals first. A zero overflow byte means 256.
    d('LD', TOKEN, 'ANDI', 0x70, 'BCC', 'EQ', '.match')
    d('XORI', 0x70, 'BCC', 'EQ', '.extlit')
    d('XORI', 0x70, 'LSLW', 'LSLW', 'LSLW', 'LSLW', 'STW', TEMP)
    d('LD', TEMP+1, 'BRA', '.literal')
    d.label('.extlit')
    read(COUNT)
    d('LD', COUNT, 'BCC', 'NE', '.literal')
    d('COPYN_v7', 128, 'COPYN_v7', 128, 'BRA', '.match')
    d.label('.literal')
    d('COPY_v7')
    d.label('.match')
    d('LD', TOKEN, 'ANDI', 15, 'BCC', 'NE', '.length')
    # M=0, D=1 starts the next page. D=0 ends this contiguous stream.
    d('LD', TOKEN, 'ANDI', 128, 'BCC', 'NE', '.token', 'RET')
    d.label('.length')
    d('ADDI', 1, 'ST', LENGTH, 'XORI', 16, 'BCC', 'NE', '.offset')
    read(LENGTH)
    d.label('.offset')
    # D=0 reuses the previous pair, including across page boundaries.
    d('LD', TOKEN, 'ANDI', 128, 'BCC', 'EQ', '.copy')
    read(TEMP)
    d('LD', TEMP, 'SUBI', 128, 'BCC', 'GE', '.short')
    d('LD', TEMP, 'ST', DY)
    read(DX)
    d('BRA', '.copy')
    d.label('.short')
    # One-byte offset: choose this page or the previous page from
    # the number of bytes already written. $ff always means (-1,0).
    d('STW', TEMP, 'XORI', 127, 'BCC', 'EQ', '.prev')
    d('LD', T2, 'SUBW', TEMP, 'BCC', 'LE', '.prev')
    d('LD', TEMP, 'ADDI', 1, 'ST', DX, 'MOVQB_v7', DY, 0, 'BRA', '.copy')
    d.label('.prev')
    d('LD', TEMP, 'ADDI', 129, 'ST', DX, 'MOVQB_v7', DY, 1)
    d.label('.copy')
    # Page and byte displacement are independent, with no borrow.
    d('MOVW_v7', SRC, T3)
    d('LD', T2+1, 'SUBW', DY, 'ST', T3+1)
    d('LD', T2, 'SUBW', DX, 'ST', T3)
    # COPY may prefetch groups. Propagate short repeats one byte at
    # a time, also handling length 256 through the DBNE wraparound.
    d('LDW', T2, 'SUBW', T3, 'SUBI', 8, 'BCC', 'LT', '.repeat')
    d('LD', LENGTH, 'BCC', 'EQ', '.page', 'COPY_v7', 'BRA', '.next')
    d.label('.page')
    d('COPYN_v7', 128, 'COPYN_v7', 128, 'BRA', '.next')
    d.label('.repeat')
    d('PEEKV_v7', T3, 'POKE', T2, 'INCV_v7', T3, 'INCV_v7', T2)
    d('DBNE_v7', LENGTH, '.repeat')
    d.label('.next')
    d('MOVW_v7', T3, SRC, 'BRA', '.token')
    return segment(DECODE, d.finish())


def bank(p, number):
    p('LDI', 0x3c | (number << 6), 'SYS', 0xfb)  # SYS_ExpanderControl_v4_40


def transfer(p, src, dst, size, name):
    p.mov(T3, src)
    p.mov(T2, dst)
    if size >= 256:
        p('MOVQB_v7', COUNT, size >> 8)
        p.label(name)
        p('COPYN_v7', 128, 'COPYN_v7', 128, 'DBNE_v7', COUNT, name)
    if size & 255:
        p('COPYN_v7', size & 255)


def build(game, sprites, lib):
    interface = {}
    for file in ('interface.json', 'interface-dev.json'):
        interface.update(json.loads((lib/file).read_text()))
    ram = bytearray(65536)
    common = bytearray()
    i = 0
    art_end = 0
    while not i or game[i]:
        a = int.from_bytes(game[i:i+2], 'big')
        n = game[i+2] or 256
        data = game[i+3:i+3+n]
        ram[a:a+n] = data
        if a < 256:
            assert a == 0x36 and n <= 0x4a and not any(data)
            zp_size = n
        elif 0x200 <= a < 0x700:
            common += segment(a, data)
        elif 0x800 <= a < 0x8000:
            art_end = max(art_end, a+n)
        else:
            assert a >= 0x8000 or a == 0x100
        i += n + 3
    assert game[i:] == b'\0\x02\0' and art_end <= FINISH
    assert not any(ram[0x7c00:0x7ca0]) and len(sprites) == 32768
    actors = pack(bytes(sprites))
    art = pack(bytes(ram[0x0800:0x8000]))
    program = pack(bytes(ram[0x8000:]))
    # Leave the displayed scanline at $7c00 black. Both staging copies
    # run with bank 1 selected; no compressed input is read through a
    # bank switch. The final routine lives above the last art byte.
    split = 0x7400 - len(actors)
    assert 0 < split <= 0x3a00 and split < len(art) <= 0x7400 and len(program) <= 0x7400
    low = actors + art[:split]
    high = art[split:] + program
    assert len(high) <= 32768, 'packed data exceeds normal GT1 address space'
    print('GT1Z packed sprites/art/code', len(actors), len(art), len(program),
          'free high RAM', 32768 - len(high))
    p = Page(interface)
    p.mov(SYSFN, 0x0b00)
    p('LDI', 3, 'SYS', 0xe7)  # SYS_SetMode_v2_80 during black boot
    p.mov(SYSFN, 0x0b09)
    bank(p, 3)
    p.call(DECODE)
    bank(p, 1)
    transfer(p, 0x7c00-split, 0x800, split, '.prefix')
    transfer(p, 0x8000, 0x800+split, len(art)-split, '.suffix')
    bank(p, 2)
    p.call(DECODE)
    bank(p, 1)
    transfer(p, 0x8000+len(art)-split, 0x800, len(program), '.program')
    p.call(DECODE)
    p.call(FINISH)

    f = Page(interface)
    # Restore the GLCC zero-page BSS without a page-zero GT1 segment.
    transfer(f, 0x7c00, 0x36, zp_size, '.clear')
    bank(f, 2)
    transfer(f, 0x8000, 0x0800, art_end-0x800, '.art')
    bank(f, 1)
    f.call(0x0200)
    blank = segment(0x7c00, bytes(160)) + segment(0x0100, bytes([124, 0])*120)
    # Keep the verification digests in the host-side map only.
    def digest(start, data):
        return dict(start=start, end=start+len(data), sha256=hashlib.sha256(data).hexdigest())

    unpacked = [digest(0x800, ram[0x800:art_end]), digest(0x8000, ram[0x8000:]),
                digest(0x10000, ram[0x800:0x8000]), digest(0x18000, sprites)]
    streams = [dict(name=name, size=len(data), sha256=hashlib.sha256(data).hexdigest())
               for name, data in [('sprites', actors), ('art', art), ('program', program)]]
    return (blank + common + pages(0x800, low) + pages(0x8000, high)
            + segment(START, p.finish()) + decoder(interface) + segment(FINISH, f.finish(FINISH))
            + bytes([0, START >> 8, START & 255])), unpacked, streams
