"""Strict single-chip PT3 inspector. Parse module data only; no register dump or conversion."""

import argparse
from collections import Counter
from dataclasses import dataclass, field
from pathlib import Path
from struct import iter_unpack, unpack_from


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


def _stream(data, start, end, samples, ornaments):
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
            if fx in (8, 9):
                _check(delay, f'zero speed/delay for effect {fx}')
            if fx == 2:
                distance = take(2)
                # A hold with no encoded distance can target the current
                # sounding note. Its presence is checked on the order walk.
                _check(cell.note != -1 and (cell.note is not None or not distance),
                       'missing portamento target')
            if fx in (3, 4):
                _check(delay < (64 if fx == 3 else 128), 'instrument offset out of range')
            if fx == 5:
                step = take()  # on/off durations; zero stops the countdown
                _check(delay or not step, 'gate with no on duration')
            else:
                step = take(2, signed=True) if fx in (1, 2, 8) else 0
            cell.effects.append((fx, delay, step))
        _check(len(rows) + gap <= 128, f'overlong stream at {start}')
        rows.append(cell)
        rows.extend([None] * (gap - 1))
    _check(rows and offset == end, f'bad stream terminator at {offset - 1}')
    return rows


def validate(data: bytes) -> Song:
    """Return parsed, bounded PT3 data or raise ValueError for unsupported input."""
    _check(203 <= len(data) <= 0xc000, 'invalid PT3 size')
    if data.startswith(b'Vortex Tracker II 1.0 module:'):
        version = 6
    else:
        _check(data.startswith(b'ProTracker 3.') and data[13] in b'567', 'unsupported PT3 version')
        version = data[13] - 48
    mode, table, speed, count, loop, base = unpack_from('<5BH', data, 98)
    _check(mode == 32 and not data.endswith(b'02TS') and table in (2, 3),
           'expected single-chip PT3, ASM or REAL table')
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
        _check(loop_at < size <= (64 if i < 32 else 128) and (end == boundary or padded),
               f'invalid instrument loop/size at {offset}')
        payload = data[offset + 2:end]
        if i < 32:
            samples[i] = (loop_at, tuple(iter_unpack('<BBh', payload)))
        else:
            ornaments[i - 32] = (loop_at, unpack_from(f'{size}b', payload))
        boundary = offset
    _check(samples and 0 in ornaments, 'missing sample bank or default ornament')

    triples = {n: unpack_from('<3H', data, base + 6 * n) for n in set(positions)}
    starts = sorted({p for triple in triples.values() for p in triple})
    _check(starts[0] == first and starts[-1] < boundary, 'invalid pattern column offset')
    streams = {p: _stream(data, p, end, samples, ornaments)
               for p, end in zip(starts, starts[1:] + [boundary])}
    patterns = {}
    for n, triple in triples.items():
        a, b, c = (streams[p] for p in triple)
        _check(len(a) == len(b) == len(c), f'inconsistent column lengths in pattern {n}')
        patterns[n] = tuple(zip(a, b, c))
    song = Song(version, table, speed, loop, positions, patterns, samples, ornaments)
    # A sample change on a hold does NOT rewind the sample. Walk the same
    # cursor and gate state as playback, including the first loop seam.
    player = Player(song)
    for _, row, ticks, cells in song.rows(repeat=True):
        player.begin_row(row, cells)
        for voice in player.voices:
            if voice.active or voice.gate_count:
                _check(voice.sample in samples, 'note without a sample')
                back, lines = samples[voice.sample]
                _check(voice.sample_pos < len(lines), 'sample switch past end')
                steps = voice.gated_ticks(ticks)
                voice.sample_pos = _advance(voice.sample_pos, back, len(lines), steps)
                back, offsets = ornaments[voice.ornament]
                voice.orn_pos = _advance(voice.orn_pos, back, len(offsets), steps)
    return song


def _advance(index, loop, size, steps=1):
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
            if self.envelope:
                player.shape, player.env_base = cell.envelope
                player.env_slide = Slide()
        for fx, delay, step in cell.effects:
            if fx == 1:
                self.gate_count = 0
                self.target = None
                self.slide.set(delay, step)
                if not delay and player.song.version >= 7:
                    self.slide.remaining = 1  # first step only, reload zero
            elif fx == 2:
                _check(self.active, 'portamento without an active note')
                self.gate_count = 0
                self.target = self.note if cell.note is None else cell.note
                if player.song.version >= 6:
                    self.slide.value = prev
                self.slide.set(delay, -abs(step) if self.note < self.target else abs(step))
            elif fx == 3:
                _check(self.sample in player.song.samples, 'offset without a sample')
                loop, lines = player.song.samples[self.sample]
                self.sample_pos = delay if delay < len(lines) else loop
            elif fx == 4:
                loop, offsets = player.song.ornaments[self.ornament]
                self.orn_pos = delay if delay < len(offsets) else loop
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
        flags, mix, offset = lines[self.sample_pos]
        note = max(0, min(95, self.note + offsets[self.orn_pos]))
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
        self.amplitude = (self.volume * level + 7) // 15  # PT3.5+ rounding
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
        self.periods = REAL if song.table == 3 else ASM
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
