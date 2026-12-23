"""Hand-set 160 x 120 movie captions. The Apple reference stays untouched."""
# Each number is a row, most significant ink bit on the left.
FONT = {
    'A': (14,17,17,31,17,17,17), 'B': (30,17,17,30,17,17,30),
    'C': (15,16,16,16,16,16,15), 'D': (30,17,17,17,17,17,30),
    'E': (15,8,8,14,8,8,15), 'F': (15,8,8,14,8,8,8),
    'G': (15,16,16,23,17,17,15), 'H': (17,17,17,31,17,17,17),
    'I': (7,2,2,2,2,2,7), 'J': (7,2,2,2,2,18,12),
    'K': (17,18,20,24,20,18,17), 'L': (8,8,8,8,8,8,15),
    'M': (17,27,21,21,17,17,17), 'N': (17,25,25,21,19,19,17),
    'O': (14,17,17,17,17,17,14), 'P': (30,17,17,30,16,16,16),
    'Q': (14,17,17,17,21,18,13), 'R': (30,17,17,30,20,18,17),
    'S': (15,16,16,14,1,1,30), 'T': (31,4,4,4,4,4,4),
    'U': (17,17,17,17,17,17,14), 'V': (17,17,17,17,17,10,4),
    'W': (17,17,17,21,21,21,10), 'X': (17,17,10,4,10,17,17),
    'Y': (17,17,10,4,4,4,4), 'Z': (31,1,2,4,8,16,31),
    '2': (14,17,1,2,4,8,31), '0': (14,17,17,17,17,17,14),
    '6': (7,8,16,30,17,17,14), '&': (12,18,18,12,21,18,13),
    '1': (2,6,2,2,2,2,7), '9': (14,17,17,15,1,1,14),
    '8': (14,17,17,14,17,17,14), '4': (2,6,10,18,31,2,2),
    ',': (0,0,0,0,0,1,1,2), '.': (0,0,0,0,0,1,1),
    ':': (0,1,1,0,0,1,1), '-': (0,0,0,7,0,0,0), ' ': (0,),
}
WIDTH = {c:max(g).bit_length() or 2 for c,g in FONT.items()}
STORY = """HIGH ATOP A CRAGGY CLIFF,
GUARDED BY AN ARMY OF
FIERCE WARRIORS, STANDS THE
FORTRESS OF THE EVIL WARLORD
AKUMA. DEEP IN THE DARKEST
DUNGEON OF THE CASTLE,
AKUMA GLOATS OVER HIS
LOVELY CAPTIVE, THE
PRINCESS MARIKO.

YOU ARE ONE TRAINED IN THE
WAY OF KARATE, A KARATEKA.
ALONE AND UNARMED, YOU
MUST DEFEAT AKUMA AND
RESCUE THE BEAUTIFUL MARIKO.

PUT FEAR AND SELF-CONCERN
BEHIND YOU. FOCUS YOUR
WILL ON YOUR OBJECTIVE,
ACCEPTING DEATH AS A
POSSIBILITY. THIS IS THE
WAY OF THE KARATEKA."""
ENDING = """AND SO THIS ADVENTURE ENDS.
THE EVIL AKUMA LIES
VANQUISHED, THE BEAUTIFUL
MARIKO SAFE IN YOUR ARMS.
FOR THE FIRST TIME IN
MEMORY, THE COUNTRY BASKS
IN THE SUNLIGHT OF PEACE.

BUT BEWARE: FOR THE KARATEKA
THERE IS ALWAYS A
NEXT TIME. . ."""
WHITE, GOLD = 63, 31
SIZE = 160*120

def line(dst, y, text, ink=WHITE, left=None):
    w = sum(WIDTH[c]+1 for c in text)-1
    x = (160-w)//2 if left is None else left
    assert x>=3 and x+w<=157, (text,w)
    for c in text:
        width = WIDTH[c]
        for j,bits in enumerate(FONT[c]):
            for i in range(width):
                if bits & (1 << (width-1-i)):
                    dst[(y+j)*160+x+i] = ink
        x += width+1

def story_strip():
    strip = bytearray(160*260)
    y = 0
    for text in STORY.splitlines():
        if not text:
            y += 7
            continue
        line(strip, y, text, left=6)
        y += 11
    return strip[:(y-4)*160]

def title(raw):
    card = bytearray(SIZE)
    # 64 x 9 Gigatron wordmark from the project title reference.
    for x,glyph in zip((48,57,59,68,77,86,95,104),'gigatron'):
        pattern = {
            'g': (0,0,255,129,129,129,255,1,255),
            'i': (1,0,1,1,1,1,1),
            'a': (0,0,255,1,255,129,255),
            't': (128,128,255,128,128,128,255),
            'r': (0,0,255,128,128,128,128),
            'o': (0,0,255,129,129,129,255),
            'n': (0,0,255,129,129,129,129),
        }[glyph]
        for y,bits in enumerate(pattern):
            for i in range(1 if glyph=='i' else 8):
                if bits & (1 << (0 if glyph=='i' else 7-i)):
                    card[160*(8+y)+x+i] = WHITE
    logo = raw[4*SIZE:5*SIZE]
    rows = [logo[i:i+160] for i in range(0,SIZE,160) if any(logo[i:i+160])]
    assert 26<=len(rows)<=32
    for j,row in enumerate(rows):
        for i,c in enumerate(row):
            if c: card[160*(28+j)+i]=3
    line(card,71,'COPYRIGHT 1984')
    line(card,81,'JORDAN MECHNER')
    line(card,96,'GIGATRON PORT',GOLD)
    line(card,106,'DENJHANG & CODEX 2026',GOLD)
    return card


def story_frame(pos):
    data = bytes(SIZE-160)+story_strip()+bytes(SIZE)
    return data[pos*160:pos*160+SIZE]


def letter(index, raw):
    if index == 6:
        dst = bytearray(SIZE)
        y = 6
        for text in ENDING.splitlines():
            if text:
                line(dst,y,text,GOLD if y>80 else WHITE)
                y += 11
            else:
                y += 3
        return bytes(dst)
    if index != 15:
        return raw
    dst = bytearray(raw)
    # Preserve the source page numbers used by the dual-machine audit.
    # Pages 1..5 are omitted from the SD stream.
    dst[:SIZE*5] = bytes(SIZE*5)
    dst[5*SIZE:6*SIZE] = title(raw)
    for page in range(9,229):
        dst[(page-1)*SIZE:page*SIZE] = story_frame((page-9)*348//219)
    return bytes(dst)
