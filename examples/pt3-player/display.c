#include <gigatron/sys.h>

/* DEV7: the 96 bytes after the visible part of each row may hold code. */
#define AT(x,y) ((unsigned int)&screenMemory[y][x])
#define BOX(x,y,w,h,c) SYS_Fill(AT(x,y), c, makew(h,w))

enum { SEA = 0x10, BLUE = 0x24, TEAL = 0x28, ICE = 0x3d,
       GOLD = 0x0f, AMBER = 0x0b, WHITE = 0x3f };

/* A pair of gold notes above the surf. Five bytes per solid rectangle. */
static const byte sleeve[][5] = {
    { 8,41,28,30,SEA}, { 8,64,28, 7,TEAL}, { 8,68,28, 3,BLUE},
    { 8,64, 7, 1,ICE}, {18,64, 5, 1,ICE},  {26,64,10, 1,ICE},
    {12,67, 6, 1,ICE}, {23,66, 6, 1,GOLD}, {20,68, 5, 1,AMBER},
    {29,69, 4, 1,TEAL}, { 9,70, 6,1,TEAL},
    {18,49, 2,11,AMBER}, {28,46, 2,11,AMBER},
    {18,48, 4, 4,GOLD}, {22,47, 4, 4,GOLD}, {26,46, 4, 4,GOLD},
    {13,58, 6, 4,GOLD}, {12,59, 8, 2,GOLD}, {14,58, 3, 1,WHITE},
    {23,55, 6, 4,GOLD}, {22,56, 8, 2,GOLD}, {24,55, 3, 1,WHITE},
    {11,47, 5, 1,ICE}, {13,45, 1, 5,ICE}, {32,60, 1, 1,WHITE},
    {21,43, 1, 1,WHITE}, {10,54, 1, 1,TEAL}, {33,50, 1, 1,TEAL}
};

/* ROM glyphs are five columns wide, split across two LUP pages. */
static void text(unsigned int pos, int ink, const char *s, int count)
{
    int ch, addr, n;
    while (count-- && (ch = *s++) != 0) {
        if (ch < 32 || ch > 126) ch = '?';
        addr = ch < 82 ? font32up + (ch - 32) * 5 : font82up + (ch - 82) * 5;
        for (n = 5; n; --n)
            SYS_VDrawBits(ink, SYS_Lup(addr++), (char *)pos++);
        ++pos;
    }
}

#define LABEL(x,y,fg,bg,s) text(AT(x,y), makew(fg,bg), s, 24)

/* Two digits minimum; avoid pulling in printf or division. */
static char *number(char *out, int value)
{
    static const int place[] = {10000, 1000, 100, 10, 1};
    int i, d, started = 0;
    for (i = 0; i < 5; ++i) {
        d = '0';
        while (value >= place[i]) {
            value -= place[i];
            ++d;
            started = 1;
        }
        if (started || i >= 3) *out++ = d;
    }
    return out;
}

void show_song(const char *title, int index, int total)
{
    char track[12], *p;
    int i, n;
    const byte *r;

    BOX(0, 0, 160, 120, SEA);
    BOX(0, 0, 160, 2, TEAL);
    BOX(0, 0, 36, 2, GOLD);
    BOX(8, 8, 3, 5, ICE);
    BOX(13, 5, 3, 8, GOLD);
    BOX(18, 10, 3, 3, ICE);
    LABEL(25, 5, GOLD, SEA, "PT3 PLAYER");
    p = number(track, index + 1);
    *p++ = '/';
    p = number(p, total);
    n = p - track;
    text(AT(153 - n * 6, 5), makew(ICE, SEA), track, n);

    BOX(4, 16, 152, 59, BLUE);
    BOX(8, 37, 144, 1, TEAL);
    for (n = 0; n < 49 && title[n]; ++n) ;
    if (n <= 24) {
        text(AT(80 - n * 3, 23), makew(WHITE, BLUE), title, n);
    } else if (n > 48) {
        text(AT(8, 18), makew(WHITE, BLUE), title, 24);
        text(AT(8, 27), makew(WHITE, BLUE), title + 24, 21);
        LABEL(134, 27, ICE, BLUE, "...");
    } else {
        /* Prefer the space nearest the middle that keeps both lines in bounds. */
        int split = 0, next;
        for (i = n - 25; i <= 24; ++i)
            if (title[i] == ' ' && i + split < n - 1) split = i;
        if (split) next = split + 1;
        else next = split = n >> 1;
        text(AT(80 - split * 3, 18), makew(WHITE, BLUE), title, split);
        text(AT(80 - (n - next) * 3, 27), makew(WHITE, BLUE), title + next, n - next);
    }

    for (i = 0; i < sizeof(sleeve) / sizeof(sleeve[0]); ++i) {
        r = sleeve[i];
        BOX(r[0], r[1], r[2], r[3], r[4]);
    }
    /* Meter interiors: x=52..147, y=43/54/65, each 96 by 5. */
    for (i = 0; i < 3; ++i) {
        int y = 43 + i * 11;
        text(AT(41, y - 1), makew(ICE, BLUE), "ABC" + i, 1);
        BOX(51, y - 1, 98, 7, TEAL);
        BOX(52, y, 96, 5, SEA);
    }

    BOX(4, 90, 152, 1, TEAL);
    BOX(6, 94, 22, 10, GOLD);
    BOX(76, 94, 35, 10, GOLD);
    BOX(6, 107, 22, 10, GOLD);
    LABEL(9, 95, SEA, GOLD, "< >");
    LABEL(32, 95, WHITE, SEA, "Track");
    LABEL(79, 95, SEA, GOLD, "START");
    LABEL(115, 95, WHITE, SEA, "Pause");
    LABEL(14, 108, SEA, GOLD, "A");
    LABEL(32, 108, WHITE, SEA, "Buzz octave: LOW/HI");
    LABEL(99, 79, ICE, SEA, "BUZZ");
}

/* Call once after show_song, then only on pause or octave changes. */
void show_mode(int paused, int high)
{
    static const byte icon[] = {0xfe,0x7c,0x7c,0x38,0x38,0x10,
                                0xfe,0xfe,0x00,0x00,0xfe,0xfe};
    int i, ink = paused ? makew(GOLD, SEA) : makew(ICE, SEA);
    for (i = 0; i < 6; ++i)
        SYS_VDrawBits(ink, icon[i + (paused ? 6 : 0)], (char *)AT(12 + i, 79));
    text(AT(23, 79), ink, paused ? "PAUSED " : "PLAYING", 7);
    LABEL(130, 79, GOLD, SEA, high ? "2x" : "1x");
}
