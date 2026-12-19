"""Shared branding from the GT Contra title (graphics.py, intro)."""
def lettering(rows,x,y,text):
    for c in text:
        if c=='&':
            for j,mask in enumerate((12,18,12,21,18,13)):
                for i in range(5):
                    if mask & (16>>i):rows[y+j][x+i]=63
            x+=6
        else:
            for i in range(3):
                bits=font[3*(ord(c)-32)+i]
                for j in range(5):
                    if bits&(128>>j):rows[y+j][x+i]=63
            x+=4

def title(rows):
    r=[bytearray(160) for _ in rows]
    for y,line in enumerate(wordmark,13):
        r[y][48:112]=bytes(63 if c=='#' else 0 for c in line)
    for y in (*range(40,48),*range(56,61)):r[y-3][:]=rows[y]
    for j in range(5):
        r[72+j][:]=rows[92+j]
        r[82+j][:]=rows[100+j]
    lettering(r,72,92,'OPTIONS')
    lettering(r,37,110,'DENJHANG & CODEX 2026')
    return list(map(bytes,r))

# Native 64x9 grid of the white Gigatron wordmark, without the
# small tagline. https://gigatronttl.eu/uploads/2018/02/cropped-logo2.png
wordmark=(
    '........ # ........ ........ #....... ........ ........ ........',
    '........ . ........ ........ #....... ........ ........ ........',
    '######## # ######## ######## ######## ######## ######## ########',
    '#......# # #......# .......# #....... #....... #......# #......#',
    '#......# # #......# ######## #....... #....... #......# #......#',
    '#......# # #......# #......# #....... #....... #......# #......#',
    '######## # ######## ######## ######## #....... ######## #......#',
    '.......# . .......# ........ ........ ........ ........ ........',
    '######## . ######## ........ ........ ........ ........ ........',
)

# Three vertical columns per glyph, MSB at the top.
font=bytes.fromhex(
    "00000068b8f8f8f8f8f0e8f0c0a0c0c0c0c0a0c0f0f8f8f8f8f8f8e83080"
    "e060f868e818f8f8f8f0f0f0f808f8180000f888f888f808d8a8e8a8e8b8"
    "10f8f8e8a8b8f8a8b898f8c0f8a8f8e8a8f80000e0c0c0e0e0c0c0e00000"
    "000040c0c040001000f8a0f8f8a8f8f888d8f888f8f8a8a8f8a0a0f888b0"
    "f840f888f8880888f0f860d8f80808f860f8f860f8f898f8f8a0e0f8a8f0"
    "f8b0e8e8a8b880f880f808f8e018e0186018d860d8c038c098f8d8"
)
