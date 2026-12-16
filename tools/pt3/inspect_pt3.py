"""Strict single-chip PT3 inspector. Parse module data only; no register dump or conversion."""

import argparse
from collections import Counter
from dataclasses import dataclass, field
from pathlib import Path
from struct import iter_unpack, unpack_from


# PT3.3 standard and SoundTracker periods from local libzxtune.
OLD_PT = (
    0x0c21, 0x0b73, 0x0ace, 0x0a33, 0x09a0, 0x0916, 0x0893, 0x0818, 0x07a4, 0x0736, 0x06ce, 0x066d,
    0x0610, 0x05b9, 0x0567, 0x0519, 0x04d0, 0x048b, 0x0449, 0x040c, 0x03d2, 0x039b, 0x0367, 0x0336,
    0x0308, 0x02dc, 0x02b3, 0x028c, 0x0268, 0x0245, 0x0224, 0x0206, 0x01e9, 0x01cd, 0x01b3, 0x019b,
    0x0184, 0x016e, 0x0159, 0x0146, 0x0134, 0x0122, 0x0112, 0x0103, 0x00f4, 0x00e6, 0x00d9, 0x00cd,
    0x00c2, 0x00b7, 0x00ac, 0x00a3, 0x009a, 0x0091, 0x0089, 0x0081, 0x007a, 0x0073, 0x006c, 0x0066,
    0x0061, 0x005b, 0x0056, 0x0051, 0x004d, 0x0048, 0x0044, 0x0040, 0x003d, 0x0039, 0x0036, 0x0033,
    0x0030, 0x002d, 0x002b, 0x0028, 0x0026, 0x0024, 0x0022, 0x0020, 0x001e, 0x001c, 0x001b, 0x0019,
    0x0018, 0x0016, 0x0015, 0x0014, 0x0013, 0x0012, 0x0011, 0x0010, 0x000f, 0x000e, 0x000d, 0x000c,
)
NEW_PT = (
    3106, 2931, 2767, 2611, 2465, 2327, 2196, 2073, 1956, 1847, 1743, 1645,
    1553, 1466, 1383, 1306, 1232, 1163, 1098, 1036, 978, 923, 871, 823,
    776, 733, 692, 653, 616, 582, 549, 518, 489, 462, 436, 411,
    388, 366, 346, 326, 308, 291, 274, 259, 245, 231, 218, 206,
    194, 183, 173, 163, 154, 145, 137, 130, 122, 115, 109, 103,
    97, 92, 86, 82, 77, 73, 69, 65, 61, 58, 54, 51,
    49, 46, 43, 41, 39, 36, 34, 32, 31, 29, 27, 26,
    24, 23, 22, 20, 19, 18, 17, 16, 15, 14, 13, 12,
)
NATURAL = (
    2880, 2700, 2560, 2400, 2304, 2160, 2025, 1920, 1800, 1728, 1620, 1536,
    1440, 1350, 1280, 1200, 1152, 1080, 1013, 960, 900, 864, 810, 768,
    720, 675, 640, 600, 576, 540, 506, 480, 450, 432, 405, 384,
    360, 338, 320, 300, 288, 270, 253, 240, 225, 216, 203, 192,
    180, 169, 160, 150, 144, 135, 127, 120, 113, 108, 101, 96,
    90, 84, 80, 75, 72, 68, 63, 60, 56, 54, 51, 48,
    45, 42, 40, 38, 36, 34, 32, 30, 28, 27, 25, 24,
    23, 21, 20, 19, 18, 17, 16, 15, 14, 14, 13, 12,
)
ST = (
    0x0EF8, 0x0E10, 0x0D60, 0x0C80, 0x0BD8, 0x0B28, 0x0A88, 0x09F0, 0x0960, 0x08E0, 0x0858, 0x07E0,
    0x077C, 0x0708, 0x06B0, 0x0640, 0x05EC, 0x0594, 0x0544, 0x04F8, 0x04B0, 0x0470, 0x042C, 0x03FD,
    0x03BE, 0x0384, 0x0358, 0x0320, 0x02F6, 0x02CA, 0x02A2, 0x027C, 0x0258, 0x0238, 0x0216, 0x01F8,
    0x01DF, 0x01C2, 0x01AC, 0x0190, 0x017B, 0x0165, 0x0151, 0x013E, 0x012C, 0x011C, 0x010A, 0x00FC,
    0x00EF, 0x00E1, 0x00D6, 0x00C8, 0x00BD, 0x00B2, 0x00A8, 0x009F, 0x0096, 0x008E, 0x0085, 0x007E,
    0x0077, 0x0070, 0x006B, 0x0064, 0x005E, 0x0059, 0x0054, 0x004F, 0x004B, 0x0047, 0x0042, 0x003F,
    0x003B, 0x0038, 0x0035, 0x0032, 0x002F, 0x002C, 0x002A, 0x0027, 0x0025, 0x0023, 0x0021, 0x001F,
    0x001D, 0x001C, 0x001A, 0x0019, 0x0017, 0x0016, 0x0015, 0x0013, 0x0012, 0x0011, 0x0010, 0x000F,
)

OLD_ASM = (
    0x0d3e, 0x0c80, 0x0bcc, 0x0b22, 0x0a82, 0x09ec, 0x095c, 0x08d6, 0x0858, 0x07e0, 0x076e, 0x0704,
    0x069f, 0x0640, 0x05e6, 0x0591, 0x0541, 0x04f6, 0x04ae, 0x046b, 0x042c, 0x03f0, 0x03b7, 0x0382,
    0x034f, 0x0320, 0x02f3, 0x02c8, 0x02a1, 0x027b, 0x0257, 0x0236, 0x0216, 0x01f8, 0x01dc, 0x01c1,
    0x01a8, 0x0190, 0x0179, 0x0164, 0x0150, 0x013d, 0x012c, 0x011b, 0x010b, 0x00fc, 0x00ee, 0x00e0,
    0x00d4, 0x00c8, 0x00bd, 0x00b2, 0x00a8, 0x009f, 0x0096, 0x008d, 0x0085, 0x007e, 0x0077, 0x0070,
    0x006a, 0x0064, 0x005e, 0x0059, 0x0054, 0x0050, 0x004b, 0x0047, 0x0043, 0x003f, 0x003c, 0x0038,
    0x0035, 0x0032, 0x002f, 0x002d, 0x002a, 0x0028, 0x0026, 0x0024, 0x0022, 0x0020, 0x001e, 0x001d,
    0x001b, 0x001a, 0x0019, 0x0018, 0x0015, 0x0014, 0x0013, 0x0012, 0x0011, 0x0010, 0x000f, 0x000e,
)

OLD_REAL = (
    0x0cda, 0x0c22, 0x0b73, 0x0acf, 0x0a33, 0x09a1, 0x0917, 0x0894, 0x0819, 0x07a4, 0x0737, 0x06cf,
    0x066d, 0x0611, 0x05ba, 0x0567, 0x051a, 0x04d0, 0x048b, 0x044a, 0x040c, 0x03d2, 0x039b, 0x0367,
    0x0337, 0x0308, 0x02dd, 0x02b4, 0x028d, 0x0268, 0x0246, 0x0225, 0x0206, 0x01e9, 0x01ce, 0x01b4,
    0x019b, 0x0184, 0x016e, 0x015a, 0x0146, 0x0134, 0x0123, 0x0113, 0x0103, 0x00f5, 0x00e7, 0x00da,
    0x00ce, 0x00c2, 0x00b7, 0x00ad, 0x00a3, 0x009a, 0x0091, 0x0089, 0x0082, 0x007a, 0x0073, 0x006d,
    0x0067, 0x0061, 0x005c, 0x0056, 0x0052, 0x004d, 0x0049, 0x0045, 0x0041, 0x003d, 0x003a, 0x0036,
    0x0033, 0x0031, 0x002e, 0x002b, 0x0029, 0x0027, 0x0024, 0x0022, 0x0020, 0x001f, 0x001d, 0x001b,
    0x001a, 0x0018, 0x0017, 0x0016, 0x0014, 0x0013, 0x0012, 0x0011, 0x0010, 0x000f, 0x000e, 0x000d,
)

# PT3 table 2 (ASM, v3.4+): periods in chromatic order, C through B.
ASM = (
    3344, 3157, 2980, 2812, 2655, 2506, 2365, 2232, 2107, 1989, 1877, 1772,
    1672, 1578, 1490, 1406, 1327, 1253, 1182, 1116, 1053, 994, 939, 886,
    836, 789, 745, 703, 664, 626, 591, 558, 527, 497, 469, 443,
    418, 395, 372, 352, 332, 313, 296, 279, 263, 249, 235, 221,
    209, 197, 186, 176, 166, 157, 148, 140, 132, 124, 117, 111,
    105, 99, 93, 88, 83, 78, 74, 70, 66, 62, 59, 55,
    52, 49, 47, 44, 41, 39, 37, 35, 33, 31, 29, 28,
    26, 25, 23, 22, 21, 20, 18, 17, 16, 15, 14, 13,
)

# PT3 table 3, zxtune TABLE_PROTRACKER3_4_REAL.
REAL = tuple(int(x, 16) for x in '''
    CDA C22 B73 ACF A33 9A1 917 894 819 7A4 737 6CF
    66D 611 5BA 567 51A 4D0 48B 44A 40C 3D2 39B 367
    337 308 2DD 2B4 28D 268 246 225 206 1E9 1CE 1B4
    19B 184 16E 15A 146 134 123 112 103  F5  E7  DA
     CE  C2  B7  AD  A3  9A  91  89  82  7A  73  6D
     67  61  5C  56  52  4D  49  45  41  3D  3A  36
     33  31  2E  2B  29  27  24  22  20  1F  1D  1B
     1A  18  17  16  14  13  12  11  10   F   E   D
'''.split())


@dataclass
class Cell:
    note: int = None  # None = hold, -1 = rest
    sample: int = None
    ornament: int = None
    volume: int = None
    noise: int = None
    envelope: tuple = None  # shape, period; shape 0 disables only this channel
    effects: list = field(default_factory=list)
    env_write: tuple = None  # R13 survives a later gate-off in this cell


@dataclass
class Song:
    version: int
    table: int
    speed: int
    loop: int
    positions: tuple
    patterns: dict
    samples: dict
    ornaments: dict
    stc_loops: tuple = ()

    def rows(self, repeat=False):
        speed = self.speed
        order = self.positions + (self.positions[self.loop:] if repeat else ())
        for pos, pattern in enumerate(order):
            for row, cells in enumerate(self.patterns[pattern]):
                for cell in cells:
                    if cell:
                        for fx, delay, _ in cell.effects:
                            if fx == 9:
                                speed = delay  # applies to this row, persists across positions
                yield pos, row, speed, cells


def _check(ok, reason):
    if not ok:
        raise ValueError(reason)


def _stream(data, start, end, samples, ornaments, archive=False):
    """Decode a shared pattern column; B1 gives the distance to the next cell."""
    offset = start
    gap = 1
    rows = []

    def take(size=1, order='little', signed=False):
        nonlocal offset
        offset += size
        _check(offset <= end, f'truncated stream at {start}')
        return int.from_bytes(data[offset - size:offset], order, signed=signed)

    while (cmd := take()) != 0:
        cell = Cell()
        pending = []
        while True:
            if cmd < 0x10:
                _check(cmd in (1, 2, 3, 4, 5, 8, 9), f'unsupported effect {cmd} at {offset - 1}')
                _check(len(pending) < 4, 'more than four effects in one cell')
                pending.append(cmd)
            elif cmd < 0x20 or 0xb2 <= cmd <= 0xbf or cmd >= 0xf0:
                if cmd == 0x10 or cmd >= 0xf0:
                    cell.envelope = (0, 0)
                else:
                    cell.envelope = (cmd - (0x10 if cmd < 0x20 else 0xb1), take(2, 'big'))
                    cell.env_write = cell.envelope
                if cmd >= 0xf0:
                    cell.ornament = cmd & 15
                if not 0xb2 <= cmd <= 0xbf:
                    index = take()
                    _check(index < 64 and not index % 2, 'invalid doubled sample index')
                    cell.sample = index // 2
            elif cmd < 0x40:
                cell.noise = cmd & 31
            elif cmd < 0x50:
                cell.ornament = cmd & 15
            elif cmd < 0xb0:
                cell.note = cmd - 0x50
                break
            elif cmd == 0xb0:
                cell.envelope = (0, 0)
            elif cmd == 0xb1:
                gap = take()
                if archive and not gap:
                    gap = 256  # byte countdown reloads as 255
                _check(gap, 'zero row distance')
            elif cmd == 0xc0:
                cell.note = -1
                break
            elif cmd < 0xd0:
                cell.volume = cmd & 15
            elif cmd == 0xd0:
                break
            else:
                cell.sample = cmd - 0xd0
            _check(cell.sample is None or cell.sample in samples, f'missing sample {cell.sample}')
            _check(cell.ornament is None or cell.ornament in ornaments, f'missing ornament {cell.ornament}')
            cmd = take()

        # Payloads follow the terminator, last opcode first. The encoded
        # portamento distance is redundant: the target is the cell's note.
        for fx in reversed(pending):
            delay = take()
            if fx == 9 or (fx == 8 and not archive):
                _check(delay, f'zero speed/delay for effect {fx}')
            if fx == 2:
                distance = take(2)
                # A hold with no encoded distance can target the current
                # sounding note. Its presence is checked on the order walk.
                _check(cell.note != -1 and (archive or cell.note is not None or not distance),
                       'missing portamento target')
            if fx in (3, 4):
                _check(archive or delay < (64 if fx == 3 else 128), 'instrument offset out of range')
            if fx == 5:
                step = take()  # on/off durations; zero stops the countdown
                _check(archive or delay or not step, 'gate with no on duration')
            else:
                step = take(2, signed=True) if fx in (1, 2, 8) else 0
            cell.effects.append((fx, delay, step))
        _check(len(rows) + gap <= (256 if archive else 128), f'overlong stream at {start}')
        rows.append(cell)
        rows.extend([None] * (gap - 1))
    _check(rows and (archive or offset == end), f'bad stream terminator at {offset - 1}')
    return rows


def validate(data: bytes, *, archive=False) -> Song:
    """Return parsed, bounded PT3 data or raise ValueError for unsupported input."""
    _check(203 <= len(data) <= 0xc000, 'invalid PT3 size')
    if data.startswith((b'Vortex Tracker II 1.0 module:', b'Vortex Tracker II 1.0a module:')):
        version = 6
    else:
        _check(data.startswith(b'ProTracker 3.') and data[13] in (b'12345678' if archive else b'567'), 'unsupported PT3 version')
        version = data[13] - 48
    mode, table, speed, count, loop, base = unpack_from('<5BH', data, 98)
    _check(mode == 32 and not data.endswith(b'02TS') and (table in (2, 3) or archive and table in (0, 1, 4)),
           'unsupported PT3 chip mode or frequency table')
    _check(speed and loop < count, 'invalid speed, length or loop')
    _check(base == 202 + count and base < len(data) and data[base - 1] == 255, 'bad positions boundary')
    order = data[201:base - 1]
    _check(all(n < 255 and n % 3 == 0 for n in order), 'bad pattern index')
    positions = tuple(n // 3 for n in order)
    first = base + 6 * (max(positions) + 1)
    _check(first < len(data), 'truncated pattern table')

    # This player supports contiguous columns followed by complete instruments.
    samples, ornaments = {}, {}
    boundary = len(data)
    pointers = unpack_from('<48H', data, 105)
    for offset, i in sorted(((p, i) for i, p in enumerate(pointers) if p), reverse=True):
        _check(first <= offset <= boundary - 2, f'invalid instrument offset {offset}')
        loop_at, size = data[offset:offset + 2]
        width = 4 if i < 32 else 1
        end = offset + 2 + size * width
        # Some exporters append one silent, uncounted line to samples.
        # Keep it out of the loop and reject all other gaps and overlaps.
        padded = i < 32 and end + 4 == boundary and data[end:boundary] == b'\x01\x90\0\0'
        _check(loop_at < size <= (255 if archive else (64 if i < 32 else 128)) and (end == boundary or padded or (archive and end < boundary)),
               f'invalid instrument loop/size at {offset}')
        payload = data[offset + 2:end]
        if i < 32:
            samples[i] = (loop_at, tuple(iter_unpack('<BBh', payload)))
        else:
            ornaments[i - 32] = (loop_at, unpack_from(f'{size}b', payload))
        boundary = offset
    _check(samples and 0 in ornaments, 'missing sample bank or default ornament')

    if archive:
        # init_module starts each lane on a one-step silent instrument.
        samples[None] = (0, ((1, 0x90, 0),))
    triples = {n: unpack_from('<3H', data, base + 6 * n) for n in set(positions)}
    starts = sorted({p for triple in triples.values() for p in triple})
    _check((starts[0] >= first if archive else starts[0] == first) and starts[-1] < boundary, 'invalid pattern column offset')
    streams = {p: _stream(data, p, end, samples, ornaments, archive)
               for p, end in zip(starts, starts[1:] + [boundary])}
    patterns = {}
    for n, triple in triples.items():
        a, b, c = (streams[p] for p in triple)
        # Only A terminates the pattern. B/C may share longer columns.
        _check((archive and len(a) <= min(len(b),len(c))) or len(a) == len(b) == len(c), f'inconsistent column lengths in pattern {n}')
        patterns[n] = tuple(zip(a, b, c))
    song = Song(version, table, speed, loop, positions, patterns, samples, ornaments)
    if archive and data[30:37] == b'STCCUR1':
        song.stc_loops = tuple(data[pos-1] if pos else 0 for pos in unpack_from('<32H', data, 105))
    # A sample change on a hold does NOT rewind the sample. Walk the same
    # cursor and gate state as playback, including the first loop seam.
    player = Player(song)
    for _, row, ticks, cells in song.rows(repeat=True):
        player.begin_row(row, cells)
        for voice in player.voices:
            if voice.active or voice.gate_count:
                _check(voice.sample in samples, 'note without a sample')
                back, lines = samples[voice.sample]
                # A past-end offset emits one default line, then loops.
                steps = voice.gated_ticks(ticks)
                voice.sample_pos = _advance(voice.sample_pos, back, len(lines), steps)
                back, offsets = ornaments[voice.ornament]
                voice.orn_pos = _advance(voice.orn_pos, back, len(offsets), steps)
    return song


def _advance(index, loop, size, steps=1):
    if index >= size and steps:
        index, steps = loop, steps - 1
    index += steps
    return index if index < size else loop + (index - size) % (size - loop)


def buzz_hz(amplitude, shape, period, clock=1_773_400):
    """J2ME Ay2Midi: envelope bit outranks level and mixer, even at level 0."""
    if not amplitude & 16 or shape < 8:
        return 0
    divisor = 1024 if shape in (10, 14) else 512
    hz = clock // (divisor * max(period, 1))
    return hz if hz >= 20 else 0


@dataclass
class Slide:
    value: int = 0
    delay: int = 0
    remaining: int = 0
    step: int = 0

    def set(self, delay, step):
        self.delay = self.remaining = delay
        self.step = step

    def advance(self):
        if self.remaining:
            self.remaining -= 1
            if not self.remaining:
                self.remaining = self.delay
                self.value += self.step
                return True
        return False


@dataclass
class Voice:
    active: bool = False
    note: int = 0
    sample: int = None
    ornament: int = 0
    gate_count: int = 0
    gate_on: int = 0
    gate_off: int = 0
    volume: int = 15
    envelope: bool = False
    sample_pos: int = 0
    orn_pos: int = 0
    vol_add: int = 0
    tone_add: int = 0
    noise_add: int = 0
    env_add: int = 0
    slide: Slide = field(default_factory=Slide)
    target: int = None
    period: int = 0
    amplitude: int = 0
    tone: bool = False
    noise: bool = False

    def apply(self, cell, player):
        prev = self.slide.value
        if cell.note is not None:
            self.active = cell.note >= 0
            self.gate_count = 0
            self.sample_pos = self.orn_pos = 0
            self.vol_add = self.tone_add = self.noise_add = self.env_add = 0
            self.slide = Slide()
            self.target = None
            if self.active and not any(fx == 2 for fx, _, _ in cell.effects):
                self.note = cell.note
        if cell.sample is not None:
            self.sample = cell.sample
        if cell.ornament is not None:
            self.ornament = cell.ornament
            self.orn_pos = 0
        if cell.volume is not None:
            self.volume = cell.volume
        if cell.noise is not None:
            player.noise_base = cell.noise
        if cell.envelope is not None:
            self.orn_pos = 0
            self.envelope = bool(cell.envelope[0])
            if cell.env_write or self.envelope:
                player.shape, player.env_base = cell.env_write or cell.envelope
                player.env_slide = Slide()
        for fx, delay, step in cell.effects:
            if fx == 1:
                self.gate_count = 0
                self.target = None
                self.slide.set(delay, step)
                if not delay and player.song.version >= 7:
                    self.slide.remaining = 1  # first step only, reload zero
            elif fx == 2:
                _check(self.active or (None in player.song.samples and cell.note is None), 'portamento without an active note')
                self.gate_count = 0
                self.target = 0 if cell.note is None else cell.note
                if player.song.version >= 6:
                    self.slide.value = prev
                self.slide.set(delay, -abs(step) if self.note < self.target else abs(step))
            elif fx == 3:
                _check(self.sample in player.song.samples, 'offset without a sample')
                loop, lines = player.song.samples[self.sample]
                self.sample_pos = min(delay, len(lines))
            elif fx == 4:
                loop, offsets = player.song.ornaments[self.ornament]
                self.orn_pos = min(delay, len(offsets))
            elif fx == 5:
                self.slide = Slide()
                self.target = None
                self.gate_count = self.gate_on = delay
                self.gate_off = step
            elif fx == 8:
                player.env_slide.set(delay, step)

    def gated_ticks(self, ticks):
        """Count playing ticks. Toggle after the last tick of each phase."""
        playing = 0
        while ticks and self.gate_count:
            span = min(ticks, self.gate_count)
            if self.active:
                playing += span
            ticks -= span
            self.gate_count -= span
            if not self.gate_count:
                self.active = not self.active
                self.gate_count = self.gate_on if self.active else self.gate_off
        return playing + (ticks if self.active else 0)

    def tick(self, player):
        if not (self.gated_ticks(1) if self.gate_count else self.active):
            self.amplitude = 0
            self.tone = self.noise = False
            return 0
        loop, lines = player.song.samples[self.sample]
        back, offsets = player.song.ornaments[self.ornament]
        flags, mix, offset = lines[self.sample_pos & 63] if self.sample_pos < len(lines) else (1, 0x90, 0)
        index = self.orn_pos
        if player.song.stc_loops and 31 <= self.sample_pos < 255 and len(offsets) == 32:
            index = (self.sample_pos + player.song.stc_loops[self.sample]) & 31
        note = max(0, min(95, self.note + (offsets[index] if index < len(offsets) else 0)))
        offset += self.tone_add
        if mix & 64:
            self.tone_add = offset
        offset += self.slide.value
        self.period = (player.periods[note] + offset) & 4095
        self.tone = not mix & 16
        self.noise = not mix & 128
        if flags & 128:
            self.vol_add = max(-15, min(15, self.vol_add + (1 if flags & 64 else -1)))
        level = max(0, min(15, (mix & 15) + self.vol_add))
        self.amplitude = ((self.volume + 1) * level // 16 if player.song.version <= 4 else (self.volume * level + 7) // 15)
        if self.envelope and not flags & 1:
            self.amplitude |= 16

        delta = ((flags >> 1) & 15) - (flags & 32) // 2  # signed five bits
        env = 0
        if self.noise:
            noise = delta + self.noise_add
            if mix & 32:
                self.noise_add = noise
            player.noise_period = (player.noise_base + noise) & 31
        else:
            env = delta + self.env_add
            if mix & 32:
                self.env_add = env

        # Slides affect the next tick. Vortex tests for overshoot against the
        # current unornamented note plus sample and slide offsets.
        if self.slide.advance() and self.target is not None:
            distance = player.periods[self.target] - player.periods[self.note] - offset
            step = self.slide.step
            if (step > 0 and distance < step) or (step < 0 and distance > step):
                self.note, self.target = self.target, None
                self.slide = Slide()
        self.sample_pos = _advance(self.sample_pos, loop, len(lines))
        self.orn_pos = _advance(self.orn_pos, back, len(offsets))
        return env


class Player:
    """One mutable musical state, following libzxtune's Vortex update order."""

    def __init__(self, song):
        self.song = song
        self.periods = ((OLD_PT, ST, OLD_ASM, OLD_REAL, NATURAL) if song.version <= 3 else
                        (NEW_PT, ST, ASM, REAL, NATURAL))[song.table]
        if song.stc_loops:
            self.periods = list(self.periods)
            self.periods[23], self.periods[46] = 0x3f0, 0x10b
        self.voices = [Voice() for _ in range(3)]
        self.noise_base = self.noise_period = 0
        self.env_base = self.env_period = self.shape = 0
        self.env_slide = Slide()
        self.buzz = 0

    def begin_row(self, row, cells):
        if row == 0:
            self.noise_base = 0
        for voice, cell in zip(self.voices, cells):
            if cell:
                voice.apply(cell, self)

    def tick(self):
        delta = sum(v.tick(self) for v in self.voices)
        self.env_period = (self.env_base + self.env_slide.value + delta) & 65535
        self.env_slide.advance()
        a, b, c = self.voices
        self.buzz = buzz_hz(a.amplitude | b.amplitude | c.amplitude, self.shape, self.env_period)


def analyse(song):
    """One pass to the loop boundary. Count effects once per distinct pattern."""
    fx = Counter(f for pattern in song.patterns.values() for row in pattern
                 for cell in row if cell for f, _, _ in cell.effects)
    speeds = {song.speed}
    player = Player(song)
    buzz = Counter()
    ticks = rows = loop_tick = 0
    for pos, row, speed, cells in song.rows():
        if pos == song.loop and row == 0:
            loop_tick = ticks
        player.begin_row(row, cells)
        speeds.add(speed)
        rows += 1
        ticks += speed
        for _ in range(speed):
            player.tick()
            if player.buzz:
                buzz[player.buzz] += 1
    return dict(version=f'3.{song.version}', table=song.table, samples=len(song.samples), ornaments=len(song.ornaments),
                positions=len(song.positions), patterns=len(song.patterns), loop=song.loop, loop_tick=loop_tick,
                lengths=sorted({len(p) for p in song.patterns.values()}), rows=rows, ticks=ticks,
                initial=song.speed, speeds=sorted(speeds), effects=dict(sorted(fx.items())),
                buzz_ticks=sum(buzz.values()), buzz_hz=[min(buzz), max(buzz)] if buzz else [])


def corpus(root):
    return sorted(root.glob('201[789]/*.pt3')) + sorted(root.glob('2000/*_Fret_*.pt3'))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('paths', nargs='+', type=Path, help='PT3 files or MmcM collection root')
    errors = 0
    for path in parser.parse_args().paths:
        paths = corpus(path) if path.is_dir() else [path]
        if not paths:
            parser.error(f'no matching PT3 modules under {path}')
        for module in paths:
            try:
                print(module.name, analyse(validate(module.read_bytes())))
            except (OSError, ValueError) as exc:
                print(module.name, 'ERROR:', exc)
                errors += 1
    return int(errors != 0)


if __name__ == '__main__':
    raise SystemExit(main())
