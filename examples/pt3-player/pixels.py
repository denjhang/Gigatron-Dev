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

    # Normalize AY divider to 128..255; octaves are adjusted in video.s.
    # The upper half also serves normalized 16-bit divisors. Extend
    # to 0..127 with identical octave offsets (AY period 0 means 1).
    notes = [round(69+12*log2(1773400/(16*(i+.5)*440)))-23
             for i in range(128,256)]
    def short_note(divisor):
        divisor = max(1, divisor)
        shift = 8 - divisor.bit_length()
        return notes[(divisor << shift)-128] + shift*12
    array('ay_note', [short_note(i) for i in range(128)] + notes, 'byte')
    # A falling/rising ramp followed by silence, hold, reset or reflection.
    down = [4, 3, 2, 1, 0]
    up = down[::-1]
    reset = [5]
    icons = [down+[0]*5, up+reset+[0]*4, down+reset+down[1:], down+up,
             down+reset+[4]*4, up+reset+up[1:], up+[4]*5, up+down]
    shapes = [0]*4+[1]*4+[2,0,3,4,5,6,7,1]
    array('env_icons', sum(icons, []), 'byte')
    array('env_row', [85+5*(i//2)+128*(i%2) for i in shapes], 'byte')
    array('env_offset', [10*i for i in shapes], 'byte')
    # A 1x5 tile joins the preceding point to this point. Adjacent
    # heights need one pixel. A reset column (5) spans all five rows.
    def column(a, b):
        if b >= 5:
            return 0xf8
        if a >= 5 or abs(a-b) <= 1:
            return 8 << b
        return sum(8 << n for n in range(min(a,b),max(a,b)+1))
    array('wave_tiles', [column(a,b) for a in range(6) for b in range(8)], 'byte')
    # The five levels compress the AY DAC's exponential curve. Include
    # wavA offsets 0..31, saturating with the ROM's seventh-bit clamp.
    array('wave_bins', [4*x for x in (0,7,14,20,28,34,42,49,55,63)], 'byte')
    array('wave_height', [sum(i >= t for t in (3, 10, 22, 45))
                          for i in range(96)], 'byte')
    # High byte: narrow white stem, full white (C/F), or black palette offset.
    pitch_x = (0, 2, 3, 5, 6, 9, 11, 12, 14, 15, 17, 18)
    shape = (1, 64, 0, 64, 0, 1, 64, 0, 64, 0, 64, 0)
    array('noise_xy', [7+21*(k//12)+pitch_x[k%12]+256*shape[k%12] for k in
                      (83-round(83*i/31) for i in range(32))]+[0])
    array('key_xy', [0] + [7 + 21 * (i // 12) + pitch_x[i % 12] +
                          256 * shape[i % 12] for i in range(84)])
    # BBGGRR. Quantize offline, preserving a visible first step at low gain.
    array('key_level', [min(3,1+(i>=3)+(i>=10)) if i else 0 for i in range(17)], 'byte')
    for name, ink in zip('abce', (0x03, 0x0f, 0x0c, 0x33)):
        shades = []
        for base in (63, 0):
            for level in range(4):
                shades.append(sum((((base >> b & 3) * (3 - level) +
                                    (ink >> b & 3) * level + 1) // 3) << b
                                  for b in (0, 2, 4)))
        array('shades_' + name, shades, 'byte')
