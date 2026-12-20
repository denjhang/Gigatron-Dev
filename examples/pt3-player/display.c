#include <gigatron/sys.h>
#include <string.h>
#include "voice.h"

/* map128k owns the video table. Its first page differs between GLCC builds. */
extern void pt_strip(unsigned dst, unsigned src, unsigned size);
extern void pt_box(unsigned pos, int ink, unsigned size);
extern void pt_column(int colors, int bits, unsigned pos);
extern void pt_text4(unsigned dst, int colors, const char *s);
extern void pt_title(unsigned dst, const byte *next);
extern const byte small_font[], stretch[], shades_a[], shades_b[], shades_c[];
extern const char *titles[], *credits[], *lengths[];
extern const byte *songs[];
extern byte song_index, cursor, paused, high, ready, classic, settings;
extern int poll_song(void);
#define AT(x,y) makew(videoTable[0] + (y), (x))
#define BOX(x,y,w,h,c) pt_box(AT(x,y), c, makew(h,w))
#define TYPE(x,y,fg,bg,s,n) small(AT(x,y), makew(fg,bg), s, n)

enum { INK = 0x10, PANEL = 0x20, SKY = 0x39, WHITE = 0x3f,
       CYAN = 0x3c, GOLD = 0x0f, RED = 0x03, GREEN = 0x0c, KEY = 0x3f };
extern const byte env_gray[], wave_tiles[], shades_e[];
byte wave_cache[3][8];
const byte *palettes[] = {shades_a, shades_b, shades_c};
const byte lane_colors[] = {RED, GOLD, GREEN};
/* T key, E/T inks, E key, flags and level, icon and page, ink and scan. */
unsigned lanes[3][6], raw_seen;
byte e_seen, n_seen;
byte n_last[3];
static int total;

static void small(unsigned dst, int colors, const char *s, int limit)
{
    int ch, j;
    const byte *glyph;
    while (limit-- && (ch = *s++) != 0) {
        if (ch >= 'a' && ch <= 'z') ch -= 32;
        if (ch < 32 || ch > 95) ch = '?';
        glyph = small_font + 4 * (ch - 32);
        for (j = 0; j < 4; j++) pt_column(colors, *glyph++, dst++);
        if (!ready && !(limit & 3)) poll_song();
    }
}

/* 10x14 for short titles, 5x14 for medium, two 5x7 lines for long titles. */
static void heading(const char *s)
{
#ifdef PT_TITLE_ON_STACK
    /* Only live during title drawing, before playback begins. */
    byte next[288];
#else
    static byte next[288];
#endif
    int n, i, j, ch, addr, bits, x, wide;
    for (n = 0; n < 48 && s[n]; n++);
    wide = n <= 12;
    memset(next, 0, sizeof(next));
    x = 0;
    for (i = 0; i < n; i++) {
        if (!(i & 1) && poll_song()) return;
        ch = s[i];
        if (ch < 32 || ch > 126) ch = '?';
        addr = ch < 82 ? font32up + (ch - 32) * 5 : font82up + (ch - 82) * 5;
        for (j = 0; j < 5; j++) {
            bits = SYS_Lup(addr++);
            if (n > 24) next[x++] = bits;
            else {
                next[x] = stretch[bits >> 4];
                next[x+144] = stretch[bits & 15];
                if (wide) {
                    next[x+1] = next[x];
                    next[x+145] = next[x+144];
                    x++;
                }
                x++;
            }
        }
        x += wide ? 2 : 1;
    }
    /* Poll navigation between 12-column batches. */
    for (i = 0; i < 288; i += 12) {
        if (poll_song()) return;
        pt_title(i < 144 ? AT(7+i,1) : AT(i-137,9), next+i);
    }
}

static void number(int x, int y, int colors, int value)
{
    char buf[3];
    buf[0] = '0';
    while (value >= 10) { value -= 10; buf[0]++; }
    buf[1] = '0' + value;
    buf[2] = 0;
    small(AT(x,y), colors, buf, 2);
}

/* Use the cached digits, so a clock update never redraws the font. */
extern byte clock_pending;
static void clock_pair(int x, int v)
{
    int tens = 0;
    while (v >= 10) { v -= 10; tens++; }
    if (!v || clock_pending != 1) pt_strip(AT(x,80), AT(160+4*tens,115), 0x0504);
    pt_strip(AT(x+4,80), AT(160+4*v,115), 0x0504);
}

void clock_paint(unsigned seconds, unsigned duration)
{
    static byte fill;
    unsigned minutes = seconds / 60;
    unsigned width;
    unsigned within = seconds - minutes*60;
    /* Only a sequential second can reuse the preceding digits.
       Initial paint and loop jumps always rebuild both pairs. */
    if (!within || clock_pending != 1) clock_pair(110, minutes);
    clock_pair(122, within);
    while (duration > 800) { duration >>= 1; seconds >>= 1; }
    width = seconds >= duration ? 76 : seconds*76 / duration;
    if (width < fill) BOX(26+width,81,fill-width,3,0x15);
    if (width > fill) BOX(26+fill,81,width-fill,3,CYAN);
    fill = width;
}

/* Four visible rows form a ring. Cache each line as two 72x5 strips in
   bank 1's invisible columns. Scrolling rotates the video table, not pixels. */
static byte first, top, selected, playing, slot, part, rebuild;
static const char *options[] = {
    "BUZZ  WAVETABLE ", "BUZZ  SAW       ", "BUZZ  WAVA      ", "BUZZ  WAVX      ",
    "BUZZ  WAVA+WAVX ", "OCT   1X        ", "OCT   2X        ", "OCT   AUTO      ",
    "REPEAT  1X      ", "REPEAT  2X      ", "MODE    ORDER   ", "MODE    LOOP ONE"
};
extern void pt_window(int first_row);
byte list_dirty, last_paint;

static void cache_list(void)
{
    int i, j, y;
    char text[28];
    for (i = 0, y = 0; i < total; i++, y += 10) {
        BOX(160,y,72,10,INK);
        number(160,y,makew(CYAN,INK),i+1);
        for (j = 0; j < 27 && titles[i][j]; j++) text[j] = titles[i][j];
        text[j] = 0;
        TYPE(172,y,WHITE,INK,text,15);
        if (j > 15) TYPE(160,y+5,WHITE,INK,text+15,12);
        TYPE(212,y+5,GOLD,INK,lengths[i],5);
    }
}

static void marker(int row, int on)
{
    int y = 89 + 8 * row;
    if (on) {
        BOX(5,y,1,5,GOLD); BOX(6,y+1,1,3,GOLD); BOX(7,y+2,1,1,GOLD);
    } else BOX(5,y,3,5,INK);
}

static int locate(int index)
{
    int n = index - first;
    if (n < 0) n += total;
    return n < 4 ? (top + n) & 3 : 255;
}

void show_mode(void)
{
    TYPE(5,80,GOLD,PANEL,paused ? "HOLD" : "PLAY",4);
    BOX(5,86,16,2,INK);
}

static byte incoming;
extern byte mix_gain[], repeat_extra, loop_one;
#ifndef PT_SMALL_KEYS
extern byte sid[], sid_gain, tone_cache[];
const byte option_order[] = {8,9,10,6,0,1,2,3,4,5,7,RATE_OPTION};
extern unsigned last_p;
extern void pt_pwm(void);

/* The selected lane survives bypass, pause and song changes. */
byte sid_lane = 1;
/* Six ten-column contours per active waveform. The last row of each
   family is also the dim, full-width reference during a rest. */
const byte sid_icons[] = {
    4,4,4,4,4,4,4,4,4,4, 4,3,2,1,0,0,0,0,0,0,
    4,3,2,2,1,0,0,0,0,0, 4,3,3,2,1,1,0,0,0,0,
    4,4,3,2,2,1,1,0,0,0, 4,4,3,3,2,2,1,1,0,0,
    4,4,4,4,4,4,4,4,4,4, 4,3,2,1,2,3,4,4,4,4,
    4,3,2,1,2,3,4,4,4,4, 4,3,2,1,0,1,2,3,4,4,
    4,3,2,1,0,1,2,3,4,4, 4,3,2,1,0,0,1,2,3,4,
};
void tone_reset_label(int lane)
{
    int y = 26 + 18*lane;
    if (tone_cache[lane] != 255) {
        /* M stays in place. Borrow E and : from ENV WAV: on this row.
           Drawing eight-row font cells here would erase two keyboard rows. */
        pt_strip(AT(17,y),AT(248,85),0x0508);
        pt_strip(AT(25,y),AT(55,y),0x0504);
        pt_strip(AT(29,y),AT(83,y),0x0504);
    }
    tone_cache[lane] = 255;
}
void sid_edit(byte pressed)
{
    byte lane;
    if (sid[0]) tone_cache[sid[0]-1] = 254;
    if (pressed & buttonA) lane = sid[0] ? 0 : sid_lane;
    else {
        if (pressed & buttonLeft) sid_lane = sid_lane == 1 ? 3 : sid_lane - 1;
        else sid_lane = sid_lane == 3 ? 1 : sid_lane + 1;
        lane = sid[0] ? sid_lane : 0;
    }
    if (!sid[0] && !lane) return;
    sid[0] = lane;
    sid[2] = sid[3] = 0;
    /* An incoming SAW/TRI graph already has the right source and prefix.
       Its lit and dim states match PWM steps 5 and 6. Let pt_pwm draw
       the next live width directly, without flashing a gray frame. */
    tone_select();
}
#endif
byte option_value(byte item)
{
    if (item == RATE_OPTION) return rate60;
#ifndef PT_SMALL_KEYS
    if (item == SID_OPTION) return sid[0];
    if (item == SID_GAIN_OPTION) return sid_gain;
    if (item >= WAVE_OPTION) return tone_wave[item-WAVE_OPTION];
#endif
    if (item < 2) return item ? high : classic;
    if (item >= 4) return item == 4 ? repeat_extra : loop_one;
    return mix_gain[item-2];
}
static const char gain_text[] =
    "  0% 25% 50% 75%100%125%150%175%200%225%250%275%300%325%350%375%400%";
/* One pending bit per logical setting. Finish the current strip before
   touching the ring. A second press never restarts a full-page rebuild. */
unsigned changes;
static byte patch_end;
void show_choice(void)
{
    changes |= 1 << cursor;
    list_dirty = 1;
}

/* Keep the song list's logical window independent of the settings cursor.
   Repaint one strip at a time, even if Start interrupts another scroll. */
#ifndef PT_SMALL_KEYS
/* Five strips in unused title storage for volumes of up to eight songs.
   Each wave name includes the trailing blank cells it must erase. */
static byte menu_cached;
byte pwm_page;
static const char wave_names[] = "SQUARE  SAW     TRI     ";
static const char tone_names[] = "TONE1 WAVE  TONE2 WAVE  TONE3 WAVE  ";
static const char sid_names[] = "<A> <B> <C> ";
static void cache_menu(void)
{
    int i;
    if (total > 8) return;
    if (total <= 7) pwm_page = videoTable[0] + 75;
    for (i = 0; i < 4; ++i) {
        int y = 80 + 5*i;
        if (i < 3) TYPE(160,y,SKY,INK,tone_names + 12*i,12);
        else {
            TYPE(160,y,SKY,INK,"NEXTSID ",8);
            TYPE(192,y,GREEN,INK,"ON  ",4);
        }
        if (i < 3) TYPE(208,y,WHITE,INK,wave_names + 8*i,6);
    }
    TYPE(160,100,0x2a,INK,"OFF ",4);
    for (i = 0; i < 3; ++i) TYPE(176 + 16*i,100,lane_colors[i],INK,sid_names + 4*i,4);
    menu_cached = 1;
}
#endif
static byte song_cursor;
void switch_list(int count)
{
    static byte song_first, option_cursor;
#ifdef PT_SMALL_KEYS
    static byte option_first;
#endif
    if (!settings) {
        song_first = first; song_cursor = cursor;
#ifdef PT_SMALL_KEYS
        first = option_first; cursor = option_cursor;
#else
        /* Reopen on the four synthesis controls without losing edits. */
        first = 0;
        cursor = option_cursor < 4 ? option_cursor : 0;
#endif
        total = LAST_OPTION + 1;
    } else {
#ifdef PT_SMALL_KEYS
        option_first = first;
#endif
        option_cursor = cursor;
        first = song_first; cursor = song_cursor;
        total = count;
    }
    settings ^= 1;
    changes = patch_end = part = top = 0;
    selected = 255;
    rebuild = 4;
    list_dirty = 1;
}

static void piece(int row, int item, int n)
{
    int x = (n & 1) ? 36 : 0;
#ifndef PT_SMALL_KEYS
    if (settings) item = option_order[item];
    if (settings && item == SID_OPTION) {
        const char *text;
        byte color = SKY;
        if (n < 2) text = "NEXTSID " + 4*n;
        else if (n == 2) {
            text = sid[0] ? "ON  " : "OFF ";
            color = sid[0] ? GREEN : 0x2a;
        } else {
            text = sid_names + 4*(sid_lane-1);
            color = lane_colors[sid_lane-1];
        }
        pt_text4(AT(11 + 16*n,89 + 8*row),makew(color,INK),text);
        return;
    }
#endif
    if (settings) {
        int value = option_value(item);
        const char *text;
        if (item == RATE_OPTION) {
            text = n == 3 ? (value ? "60HZ" : "50HZ") : "PLAY RATE   " + 4*n;
        } else
#ifndef PT_SMALL_KEYS
        if (item >= WAVE_OPTION) {
            if (n == 3) {
                /* Replace both halves so a shorter name cannot leave RE. */
                text = wave_names + 8*value;
                pt_text4(AT(59,89 + 8*row),makew(WHITE,INK),text);
                pt_text4(AT(75,89 + 8*row),makew(WHITE,INK),text+4);
                return;
            }
            text = tone_names + 12*(item-WAVE_OPTION) + 4*n;
        }
        else if (item == SID_GAIN_OPTION)
            text = n == 3 ? gain_text + 4*value : "SID GAIN    " + 4*n;
        else
#endif
        if (item < 2) text = options[value + (item ? 5 : 0)] + 4*n;
        else if (item >= 4) text = options[2*item + value] + 4*n;
        else if (n == 3) text = gain_text + 4*value;
        else text = (item == 2 ? "NOISE GAIN  " : "HIHAT GAIN  ") + 4*n;
        pt_text4(AT(11 + n*16,89 + 8*row),
                 makew(n < (item < 2 ? 1 : item < 4 || item >= 7 || item == RATE_OPTION ? 3 : 2) ? SKY : WHITE, INK), text);
        return;
    }
    pt_strip(AT(11 + 36*n,89 + 8*row), AT(160 + x,10*item + (n >= 2 ? 5 : 0)), 0x0524);
}

/* One operation per call. Rapid key presses are
   coalesced: complete the exposed row, then catch up to the latest cursor. */

void list_step(void)
{
    int next;
    if (part) {
        if (part <= 4) {
#ifndef PT_SMALL_KEYS
            if (menu_cached && settings && incoming < 4) {
                int y = 89 + 8*slot;
                if (incoming == 3) {
                    if (part == 1) pt_strip(AT(11,y),AT(160,95),0x0520);
                    pt_strip(AT(43,y),sid[0] ? AT(192,95) : AT(160,100),0x0510);
                    pt_strip(AT(59,y),AT(160+16*sid_lane,100),0x0510);
                } else {
                    if (part == 1) pt_strip(AT(11,y),AT(160,80+5*incoming),0x0530);
                    pt_strip(AT(59,y),AT(208,80+5*tone_wave[incoming]),0x0518);
                }
                if (!patch_end && !rebuild) pt_window(top);
                patch_end = part = 0;
                return;
            }
            /* Start opens at TONE1. Reuse its painted prefix on rows 2/3.
               Never clone a value if the source has an outstanding edit. */
            if (rebuild && settings && part == 1 && slot) {
                int y = 89 + 8*slot;
                int same = !(changes & 1) && tone_wave[0] == tone_wave[slot];
                pt_strip(AT(11,y),AT(11,89),same ? 0x0550 : 0x0530);
                pt_text4(AT(27,y),makew(SKY,INK),slot == 1 ? "2 WA" : "3 WA");
                part = same ? 0 : 4;
                return;
            }
#endif
            if (settings) piece(slot, incoming, part++ - 1);
            else {
                pt_strip(AT(part == 1 ? 11 : 83,89+8*slot),
                         AT(160,10*incoming+(part == 1 ? 0 : 5)),0x0548);
                part += 2;
            }
            if (patch_end) {
                if (part == patch_end) patch_end = part = 0;
                return;
            }
            if (part == 5) {
                if (!settings && incoming == song_index) marker(slot, 1);
                if (settings && !rebuild) pt_window(top);
                /* An intermediate row does not change the video window. */
                if (rebuild || settings) part = 0;
            }
        } else {
            pt_window(top);
            part = 0;
        }
        return;
    }
    if (rebuild) {
        slot = 4 - rebuild--;
        /* A playlist row overwrites all 144 text columns. Only erase
           its cursor and marker. Settings and unused rows are shorter. */
        BOX(0,88+8*slot,!settings && slot < total ? 10 : 155,7,INK);
        if (slot < total) {
            incoming = first + slot;
            if (incoming >= total) incoming -= total;
            part = 1;
        } else if (!rebuild) pt_window(0);
        return;
    }
    next = locate(cursor);
    if (next == 255) {
        if ((cursor + 1 == first) || (!first && cursor == total - 1)) {
            first = first ? first - 1 : total - 1;
            top = (top + 3) & 3;
            slot = top;
            incoming = first;
        } else {
            first = first + 1 == total ? 0 : first + 1;
            slot = top;
            top = (top + 1) & 3;
            incoming = first + 3;
            if (incoming >= total) incoming -= total;
        }
        marker(slot, 0);
        /* SQUARE extends two characters past the 16-column rows. */
        if (settings) BOX(75,89+8*slot,8,5,INK);
        part = 1;
        return;
    }
    if (selected != next) {
        if (selected != 255) BOX(0,88 + 8*selected,2,7,INK);
        BOX(0,88 + 8*next,2,7,CYAN);
        selected = next;
    }
    if (settings && changes) {
        /* Only value columns can change. BUZZ spans chunks 1..3,
           OCT 1..2, gains and WAVE 3, REPEAT 2, MODE and NEXTSID 2..3. */
        unsigned mask = 1;
        incoming = 0;
        while (!(changes & mask)) { mask <<= 1; ++incoming; }
        changes ^= mask;
        next = locate(incoming);
        if (next != 255) {
            slot = next;
            next = incoming;
#ifndef PT_SMALL_KEYS
            next = option_order[next];
#endif
            part = next < 2 ? 2 : next < 4 || next >= 7 || next == RATE_OPTION ? 4 : 3;
            patch_end = next == 1 || next == 4 ? 4 : 5;
        }
        return;
    }
    list_dirty = 0;
}

static void backdrop(void)
{
    int lane, y, x, k, color;
    BOX(0,0,160,120,INK);
    BOX(2,2,2,13,CYAN);
    TYPE(141,18,SKY,INK,"/",1);
    number(146,18,makew(WHITE,INK),total);
    for (lane = 0, y = 32; lane < 3; lane++, y += 18) {
        wave_cache[lane][0] = 255;
        color = lane_colors[lane];
        lanes[lane][4] = makew(videoTable[0]+y, 90);
        lanes[lane][5] = color;
        TYPE(7,y-6,color,INK,"ABC" + lane,1);
        TYPE(13,y-6,SKY,INK,"MODE:",5);
        TYPE(55,y-6,SKY,INK,"ENV WAV:",8);
        TYPE(104,y-6,SKY,INK,"PERIOD:",7);
        /* VDrawBits writes eight rows, including two rows of key faces. */
        TYPE(33,y-6,0x15,INK,"TN00E",5);
        BOX(1,y,3,10,PANEL);
        /* Seven octaves. Two lit columns per white key, one dark separator. */
        for (x = 7, k = 0; k < 49; k++, x += 3) BOX(x,y,2,10,KEY);
        for (x = 7; x < 154; x += 21) {
            BOX(x+2,y,2,6,0); BOX(x+5,y,2,6,0);
            BOX(x+11,y,2,6,0); BOX(x+14,y,2,6,0); BOX(x+17,y,2,6,0);
        }
    }
    cache_list();
#ifndef PT_SMALL_KEYS
    cache_menu();
#endif
    /* Two cached Nxx strips per line in the hidden right margin. */
    for (k = 0; k < 32; k++) {
        x = (k & 1) ? 244 : 232;
        y = 5*(k >> 1);
        TYPE(x,y,0x2a,INK,"N",1);
        number(x+4,y,0x2a10,k);
    }
    TYPE(232,80,0x15,INK,"N00000",6);
    for (k = 0; k < 80; k++)
        pt_column(0x1510,env_gray[k],AT(232+k%16,85+5*(k/16)));
    /* The last eight hidden columns hold the four distinct purple
       half-waves. The gate update adds vertical resets as needed. */
    for (k = 0; k < 32; k++)
        pt_column(0x3310,env_gray[16+2*(k&24)+(k&7)+
                  (k>=8 && k<24 ? 8 : 0)],AT(248+(k&7),90+5*(k>>3)));
    TYPE(160,110,0x3b,INK,"0123456789",10);
    TYPE(200,110,0x15,INK,"0123456789TE",12);
    TYPE(248,110,CYAN,INK,"T",1);
    TYPE(252,110,0x33,INK,"E",1);
    for (y=32;y<80;y+=18) {
        pt_strip(AT(87,y-6),AT(232,85),0x0508);
        pt_strip(AT(95,y-6),AT(232,90),0x0508);
    }
    /* Stage eight-row glyphs here, then keep just the five useful
       rows beside the clock. A VDrawBits on the panel hits the keys. */
    for (k = 0; k < 50; ++k) pt_column(0x3310,wave_tiles[k],AT(k,80));
    pt_strip(AT(200,115),AT(0,80),0x0532);
    /* Stage on the empty panel. Eight-row glyphs cannot start at y=115. */
    TYPE(0,80,0x3b,PANEL,"0123456789",10);
    pt_strip(AT(160,115),AT(0,80),0x0528);
#ifndef PT_SMALL_KEYS
    /* Preserve OD in the unused eight columns next to the gray wave. */
    pt_strip(AT(248,85),AT(17,26),0x0508);
#endif
    BOX(0,79,160,7,PANEL);
    BOX(0,86,50,2,INK);
    BOX(26,81,76,3,0x15);
    TYPE(118,80,WHITE,PANEL,":",1);
    TYPE(130,80,SKY,PANEL,"/",1);
    selected = playing = 255;
    for (y = 0; y < 4 && y < total; y++)
        for (k = 0; k < 4; k++) piece(y, y, k);
}

void show_song(int count)
{
    static int previous = -1;
    int old;
    if (!total) {
        total = count;
        backdrop();
    }
    raw_seen = e_seen = n_seen = 0;
    /* History is per song. Five-row copies cannot touch the key faces. */
    for (old=26; old<=62; old+=18) {
        pt_strip(AT(37,old),AT(232,80),0x050b);
        pt_strip(AT(134,old),AT(236,80),0x0514);
    }
    show_mode();
    TYPE(134,80,WHITE,PANEL,lengths[song_index],5);
    BOX(106,86,54,2,INK);
    if (settings) {
        /* Auto-advance while adjusting a setting keeps the editor open. */
        song_cursor = song_index;
        playing = song_index;
    } else {
        old = locate(playing);
        if (playing != 255 && old != 255) marker(old, 0);
        list_dirty = 1;
        while (list_dirty) {
            list_step();
            poll_song();
        }
        playing = song_index;
        marker(locate(playing), 1);
    }
    if (previous != song_index) {
        if (previous < 0 || strcmp(credits[previous], credits[song_index])) {
            int end = 7 + 4 * strlen(credits[song_index]);
            if (previous >= 0 && end < 107) {
                int old_end = 7 + 4 * strlen(credits[previous]);
                if (old_end > end) BOX(end,18,old_end-end,5,INK);
            }
            TYPE(7,18,CYAN,INK,credits[song_index],25);
        }
        if (previous < 0 || !songs[previous] != !songs[song_index])
            TYPE(109,18,SKY,INK,songs[song_index] ? "PT3" : "PSG",3);
        number(132,18,makew(WHITE,INK),song_index + 1);
        previous = song_index;
        heading(titles[song_index]);
    }
}

/* ceil(5 * gain / 32), indexed by six-bit gain. */
/* Read with the video bank selected. Keep the lookup in common RAM. */
const byte meter_height[] __attribute__((place(0x0800,0x7fff))) = {
    0, 1, 1, 1, 1, 1, 1, 2, 2, 2, 2, 2, 2, 3, 3, 3,
    3, 3, 3, 3, 4, 4, 4, 4, 4, 4, 5, 5, 5, 5, 5, 5,
    5, 6, 6, 6, 6, 6, 6, 7, 7, 7, 7, 7, 7, 8, 8, 8,
    8, 8, 8, 8, 9, 9, 9, 9, 9, 9, 10, 10, 10, 10, 10, 10,
};

/* High byte: quotient. Low byte: units glyph offset on sprite row 110. */
const unsigned decimal_pair[] __attribute__((place(0x0800,0x7fff))) = {
    200, 204, 208, 212, 216, 220, 224, 228, 232, 236,
    456, 460, 464, 468, 472, 476, 480, 484, 488, 492,
    712, 716, 720, 724, 728, 732, 736, 740, 744, 748,
    968, 972, 976, 980, 984, 988, 992, 996, 1000, 1004,
    1224, 1228, 1232, 1236, 1240, 1244, 1248, 1252, 1256, 1260,
    1480, 1484, 1488, 1492, 1496, 1500, 1504, 1508, 1512, 1516,
    1736, 1740, 1744, 1748, 1752, 1756, 1760, 1764, 1768, 1772,
    1992, 1996, 2000, 2004, 2008, 2012, 2016, 2020, 2024, 2028,
    2248, 2252, 2256, 2260, 2264, 2268, 2272, 2276, 2280, 2284,
    2504, 2508, 2512, 2516, 2520, 2524, 2528, 2532, 2536, 2540,
};

unsigned chop; /* High byte: sole tone driver page. Low byte: unmuted wavA. */
