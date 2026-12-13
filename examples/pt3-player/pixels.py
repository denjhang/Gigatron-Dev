"""Small capitals for the transport/list and pitch geometry for the live keyboard."""
from math import log2

# Three columns per glyph, bit 7 at the top (SYS_VDrawBits). One blank column
# separates adjacent glyphs. Slashes and accidentals are not ROM glyphs.
GLYPHS = {
    ' ': '000000', '!': '00e800', '"': 'c000c0', '#': 'f850f8', '&': '70a858',
    "'": '00c000', '(': '708800', ')': '008870', '*': '507050', '+': '207020',
    ',': '081800', '-': '202020', '.': '000800', '/': '186080', ':': '005000',
    '<': '205088', '=': '505050', '>': '885020', '?': '80a840', '_': '080808',
    '0': 'f888f8', '1': '48f808', '2': 'b8a8e8', '3': '88a8f8', '4': 'e020f8',
    '5': 'e8a8b8', '6': 'f8a8b8', '7': '8098e0', '8': 'f8a8f8', '9': 'e8a8f8',
    'A': '78a078', 'B': 'f8a850', 'C': '708888', 'D': 'f88870', 'E': 'f8a888',
    'F': 'f8a080', 'G': '7088b8', 'H': 'f820f8', 'I': '88f888', 'J': '1088f0',
    'K': 'f820d8', 'L': 'f80808', 'M': 'f840f8', 'N': 'f88078', 'O': '708870',
    'P': 'f8a040', 'Q': '708878', 'R': 'f8a058', 'S': '48a890', 'T': '80f880',
    'U': 'f008f8', 'V': 'f008f0', 'W': 'f810f8', 'X': 'd820d8', 'Y': 'c038c0',
    'Z': '98a8c8', '[': 'f88800', ']': '0088f8', '^': '408040',
}


def emit(array):
    small = b''.join(bytes.fromhex(GLYPHS.get(chr(i), GLYPHS['?'])) + b'\0' for i in range(32, 96))
    array('small_font', small, 'byte')
    array('stretch', [sum(3 << (2 * b) for b in range(4) if n & (1 << b)) for n in range(16)], 'byte')

    # Actual oscillator step, not a tracker note: reflects ornament, glide,
    # folded high frequencies and the user's choice of Buzz octave.
    def note(step):
        if not step:
            return 0
        midi = round(69 + 12 * log2(step * 7812.5 / (32768 * 440)))
        while midi < 24:
            midi += 12
        while midi > 107:
            midi -= 12
        return midi - 23

    # 1, 8 and 64 step buckets. Keep the whole low register exact.
    array('pitch_lo', [note(i) for i in range(512)], 'byte')
    array('pitch_mid', [note(i + 4) for i in range(0, 4096, 8)], 'byte')
    # The high bucket has the same mantissa, three octaves higher.
    for i in range(64, 512):
        k = note(i * 8 + 4) + 36
        assert note(i * 64 + 32) == (k - 12 if k > 84 else k)
    # High byte: narrow white stem, full white (C/F), or black palette offset.
    pitch_x = (0, 2, 3, 5, 6, 9, 11, 12, 14, 15, 17, 18)
    shape = (1, 64, 0, 64, 0, 1, 64, 0, 64, 0, 64, 0)
    array('key_xy', [0] + [7 + 21 * (i // 12) + pitch_x[i % 12] +
                          256 * shape[i % 12] for i in range(84)])
    # BBGGRR. Quantize offline, preserving a visible first step at low gain.
    for name, ink in zip('abc', (0x3c, 0x0f, 0x37)):
        shades = []
        for base in (63, 0):
            peak = 40 if base else 60
            for gain in range(64):
                level = 0 if not gain else 1 + (gain >= 12) + (gain >= peak)
                shades.append(sum((((base >> b & 3) * (3 - level) +
                                    (ink >> b & 3) * level + 1) // 3) << b
                                  for b in (0, 2, 4)))
        array('shades_' + name, shades, 'byte')
