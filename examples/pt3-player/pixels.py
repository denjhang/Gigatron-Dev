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
    array('pitch_hi', [note(i + 32) for i in range(0, 32768, 64)], 'byte')
    # Packed x + key type; white keys highlight their foot, black their head.
    pitch_x = (0, 2, 3, 5, 6, 9, 11, 12, 14, 15, 17, 18)
    array('key_xy', [0] + [7 + 21 * (i // 12) + pitch_x[i % 12] +
                          (256 if i % 12 in (1, 3, 6, 8, 10) else 0) for i in range(84)])
    # Five shades, darkest to brightest, for each voice in BBGGRR.
    for name, colors in [('a', [0x14, 0x24, 0x28, 0x2c, 0x3c]),
                         ('b', [0x02, 0x03, 0x07, 0x0b, 0x0f]),
                         ('c', [0x21, 0x22, 0x23, 0x33, 0x37])]:
        array('shades_' + name, [colors[sum(g >= n for n in (4, 10, 21, 39))]
                                 for g in range(64)], 'byte')
