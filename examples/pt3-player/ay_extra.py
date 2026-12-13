"""Lossless PSG frame packing for the single-AY Pator player (50 Hz)."""
from collections import Counter, defaultdict
from pathlib import Path
from struct import pack


def _frames(data):
    # These logs use FF to start each frame, even empty ones. Do not collapse
    # unchanged registers: writing R13 again restarts the envelope.
    if data[:16] != b'PSG\x1a' + bytes(12):
        raise ValueError('expected a default-rate PSG register log')
    i = 16
    while i < len(data):
        if data[i] == 0xfd and not any(data[i + 1:]):
            break
        if data[i] != 0xff:
            raise ValueError(f'expected FF frame marker at {i}')
        i += 1
        mask = 0
        values = bytearray()
        while i < len(data) and data[i] < 14:
            reg = data[i]
            if i + 1 == len(data) or (1 << reg) <= mask:
                raise ValueError(f'truncated or unordered PSG write at {i}')
            if reg == 13 and data[i + 1] > 15:
                raise ValueError(f'unsupported PSG envelope at {i}')
            mask |= 1 << reg
            values.append(data[i + 1])
            i += 2
        yield mask, bytes(values)


def encode(path, *, min_match=9):
    """Return one contiguous image for the embedded PSG track."""
    path = Path(path)
    if path.suffix.lower() != '.psg':
        raise ValueError(f'{path.name}: only PSG logs supported; BTP needs a tracker replay engine')
    frames = list(_frames(path.read_bytes()))
    if not 0 < len(frames) <= 65535:
        raise ValueError(f'{path.name}: invalid PSG frame count')
    counts = Counter(mask for mask, _ in frames)
    codes = {mask: i for i, (mask, _) in enumerate(counts.most_common(128))}
    # LE count, 128 LE masks, then one command per literal or back-reference.
    # 00..7F: mask index; 80..BF: high 6 mask bits, followed by low 8 bits.
    # C0..FF: 1..64 literal frames at a 16-bit absolute offset in this image.
    out = bytearray(pack('<H128H', len(frames), *codes, *([0] * (128 - len(codes)))))
    literals = [((bytes([codes[m]]) if m in codes else pack('>H', 0x8000 | m)) + v)
                for m, v in frames]
    starts = defaultdict(list)
    offsets = {}
    i = 0
    while i < len(frames):
        # Only reference contiguous literals. One saved cursor suffices on GT;
        # a match can never recurse or need a sliding-window buffer.
        best = 0
        limit = min(64, len(frames) - i)
        for j in reversed(starts[literals[i]]):
            n = 1
            while n < limit and j + n in offsets and literals[j + n] == literals[i + n]:
                n += 1
            if n > best:
                best, offset = n, offsets[j]
                if best == limit:
                    break
        # A short reference breaks the literal run for later matches.
        # Keep up to nine bytes inline to improve long phrase reuse.
        if sum(map(len, literals[i:i + best])) > min_match:
            out.extend(pack('<BH', 0xbf + best, offset))
            i += best
        else:
            starts[literals[i]].append(i)
            offsets[i] = len(out)
            out.extend(literals[i])
            i += 1
        if len(out) > 25000:
            raise ValueError(f'{path.name}: compressed PSG exceeds 25000 bytes')
    return bytes(out)


def emit(work, path):
    data = encode(path)
    with (Path(work) / 'extra.h').open('w', encoding='ascii') as out:
        # Reserve a contiguous lower-bank block before the linker scatters code.
        print('static const byte extra_data[] __attribute__((place(0x0800,0x7fff))) = {', file=out)
        for i in range(0, len(data), 32):
            print(','.join(map(str, data[i:i + 32])) + ',', file=out)
        print('};', file=out)
