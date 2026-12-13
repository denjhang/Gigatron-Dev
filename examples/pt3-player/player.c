/* PT3.5-3.7, ASM and REAL tables. Read the original module in RAM, not a frame dump.
   pack.py has already checked every reachable pointer, command and loop. */
#include <stddef.h>
#include <string.h>
#include <gigatron/sys.h>
#include <gigatron/sound.h>
#include "album.h"

extern void pt_output(unsigned buzz);
extern void pt_wait(int frame, int half_lines);
extern void pt_commit(const unsigned *packet);
extern void show_song(int count);
extern void show_mode(void);
extern void list_step(void);
extern byte list_dirty;
extern int pt_spare(int frame, int line);
extern int pt_refresh(int frame, int line, int bar);
extern void pt_lane(int lane);
#ifdef HAS_PSG
extern void extra_begin(void);
extern void extra_tick(void);
#endif

/* Raw PT3 words may start at $xxFF. vCPU DEEK wraps X within that page. */
#define LE(p) makew((p)[1], (p)[0])
#define OBJECT(i) (song + LE(song + (i)))

unsigned int ticks, packet[8];
byte ready, song_index, cursor, paused, high, loops;
unsigned periods[96];
static const byte *song;
const byte *samples[32], *ornaments[16];
static byte position, countdown, version, wrapped, read_b;
byte speed, shape, fx[4];
int env_base, env_step, env_slide;
byte env_delay, env_count;
unsigned last_trigger, row_tick;
byte sync_interval, attack;
unsigned slow_phase;
int env_add, noise_period;
byte noise_base, noise_gain, slow_level;

#include "voice.h"
/* pt3.s uses even word offsets and paired byte loads. */
typedef char check_layout[sizeof(Voice) == 36 && offsetof(Voice, enabled) == 8 &&
    offsetof(Voice, offset) == 14 && offsetof(Voice, counter) == 29 &&
    offsetof(Voice, period) == 32 && offsetof(Voice, buzz) == 34 ? 1 : -1];
Voice voices[3];
extern void pt_instrument(Voice *v);
extern void pt_cell(Voice *v);
extern int pt_steps(unsigned period);
extern unsigned pt_buzz(void);
static const byte empty[] = {0,1, 1,0x90,0,0};

static void pattern(void)
{
    const byte *p = OBJECT(103) + 2 * song[201 + position];
    Voice *v;
    for (v = voices; v < voices + 3; v++, p += 2) {
        v->stream = song + LE(p);
        v->skip = 0;
        v->distance = 1;
    }
    noise_base = 0;
}

/* Only cells with effects need the old pitch and reverse parameter walk. */
void pt_effects(Voice *v, int count, int old_note, int old_slide)
{
    const byte *p = v->stream;
    int op, d, delta;
    /* Effects precede the note; their parameters follow it in reverse order. */
    while (count) {
        op = fx[--count];
        d = *p++;
        if (op == 9) { speed = d; continue; }
        /* Some modules reuse offsets with shorter instruments. Never read
           beyond the selected object: take its loop point instead. */
        if (op == 3) { v->sp = d < v->sample[1] ? d : v->sample[0]; continue; }
        if (op == 4) { v->op = d < v->orn[1] ? d : v->orn[0]; continue; }
        if (op == 5) {
            /* Gate and pitch slide cancel one another. Reuse the idle slide
               fields: target 254, limit countdown, step low/on, high/off. */
            v->sliding = v->counter = 0;
            v->target = 254;
            v->limit = d;
            v->step = makew(*p, d);
            p++;
            continue;
        }
        if (op == 2) p += 2;
        delta = LE(p);
        p += 2;
        if (op == 8) {
            env_delay = env_count = d;
            env_step = delta;
        } else {
            v->delay = v->counter = d;
            /* PT3.7 starts a zero-delay gliss once, then reloads zero. */
            if (op == 1 && !d && version >= 7) v->counter = 1;
            v->target = 255;
            if (op == 2) {
                v->target = v->note;
                v->limit = periods[v->target] - periods[old_note];
                v->note = old_note;
                if (version >= 6) v->sliding = old_slide;
                if ((v->limit < 0) != (delta < 0)) delta = -delta;
            }
            v->step = delta;
        }
    }
    v->stream = p;
}

/* The previous tick is fully mixed. Read A early; finish after commit.
   Only publish a loop when the last old packet has been heard. */
static void next_row(void)
{
    if (!voices[0].skip && !*voices[0].stream) {
        if (++position >= song[101]) {
            position = song[102];
            wrapped = 1;
        }
        pattern();
    }
    /* Put B in the lighter half if A only holds. */
    read_b = voices[0].skip;
    pt_cell(voices);
    if (read_b) pt_cell(voices + 1);
}

unsigned pt_slow(unsigned p)
{
    /* Slow envelopes only: tick-rate amplitude, no high-rate AM. */
    if (p < 70) slow_level = 0;
    else {
        /* Fold a complete slow-envelope span in constant time. Avoid two
           long divisions and up to 63 individual volume steps per tick. */
        int steps = pt_steps(p), pos;
        if (shape == 10 || shape == 14) {
            pos = ((attack ? slow_level : 63 - slow_level) + steps) & 63;
            attack = pos < 32 ? 4 : 0;
            slow_level = attack ? pos : 63 - pos;
        } else if (shape == 8 || shape == 12) {
            slow_level = (slow_level + (attack ? steps : -steps)) & 31;
        } else if (steps > (attack ? 31 - slow_level : slow_level)) {
            slow_level = attack = 0;
        } else slow_level += attack ? steps : -steps;
    }
    return 0;
}

static void mix(void)
{
    unsigned buzz = 0;
    noise_gain = env_add = 0;
    pt_instrument(voices);
    pt_instrument(voices + 1);
    pt_instrument(voices + 2);
    if (voices[0].buzz || voices[1].buzz || voices[2].buzz || env_count) buzz = pt_buzz();
    pt_output(buzz);
}

/* Decode ahead; commit all four voices together at the next music deadline. */
static void advance(void)
{
#ifdef HAS_PSG
    if (!song) { extra_tick(); return; }
#endif
    if (!countdown) {
        if (wrapped) { loops++; wrapped = 0; }
        if (!read_b) pt_cell(voices + 1);
        pt_cell(voices + 2);
        countdown = speed;
    }
    mix();
    if (!--countdown) {
        row_tick = ticks + 1;
        next_row();
    }
}

static void init_module(void)
{
    int i;
    memcpy(periods, song[99] == 3 ? real_periods : asm_periods, sizeof(periods));
    version = song[13] >= '5' && song[13] <= '7' ? song[13] - '0' : 6;
    speed = song[100];
    position = countdown = 0;
    shape = attack = sync_interval = slow_level = env_count = env_delay = 0;
    slow_phase = env_slide = env_base = env_step = 0;
    last_trigger = 0xff9c;
    /* Resolve the module's unaligned pointers once, not on every note. */
    for (i = 0; i < 32; i++) samples[i] = OBJECT(105 + 2 * i);
    for (i = 0; i < 16; i++) ornaments[i] = OBJECT(169 + 2 * i);
    memset(voices, 0, sizeof(voices));
    for (i = 0; i < 3; i++) {
        voices[i].sample = empty;
        voices[i].orn = ornaments[0];
        voices[i].volume = 15 << 4;
    }
    pattern();
    row_tick = wrapped = read_b = 0;
    pt_cell(voices);
}

/* Keep the requested track separate from the one being painted. Never
   restart the decoder recursively or let a held key count as another tap. */
static byte held, requested;

static void navigate(byte pressed)
{
    if (pressed & buttonRight) requested = requested + 1 == SONG_COUNT ? 0 : requested + 1;
    else if (pressed & buttonLeft) requested = requested ? requested - 1 : SONG_COUNT - 1;
    else if (pressed & buttonB) requested = cursor;
}

int poll_song(void)
{
    byte keys = ~buttonState & (buttonLeft | buttonRight);
    byte pressed = keys & ~held;
    held = (held & ~(buttonLeft | buttonRight)) | keys;
    if (pressed) navigate(pressed);
    return requested != song_index;
}

static void begin(void)
{
    sound_all_off();
    if (ready) { pt_lane(0); pt_lane(1); pt_lane(2); }
    ready = 0;
    ticks = loops = paused = 0;
    for (;;) {
        cursor = song_index = requested;
        show_song(SONG_COUNT);
        if (requested != song_index) continue;
        song = songs[song_index];
#ifdef HAS_PSG
        if (!song) extra_begin();
        else
#endif
            init_module();
        if (poll_song()) continue;
        advance();
        if (!poll_song()) break;
    }
    ready = 1;
}

int main(void)
{
    byte last, keys, pressed, frame, bar = 0;
    unsigned line;
    high = 1;
    sound_enable_all_channels();
    sound_reset(2);
    SYS_SetMode(1);
    begin();
    last = held;
    /* 625 scanlines per tick = one 521-line frame plus 104 lines. */
    frame = frameCount + 1;
    line = 104;
    for (;;) {
        pt_wait(frame, line * 2);
        if (!paused) {
            pt_commit(packet);
            ticks++;
            soundTimer = 255;
        }
        /* Do not let sustained overload wrap a late deadline into the future. */
        if ((byte)(frameCount - frame) > 2) frame = frameCount - 1;
        frame++;
        line += 104;
        if (line >= 521) { line -= 521; frame++; }
        keys = ~buttonState;
        if (keys != last) {
            pressed = keys & ~last;
            last = keys;
            if (pressed & (buttonRight | buttonLeft | buttonB)) {
                navigate(pressed);
                held = keys;
                begin();
                last = held;
                bar = 0;
                frame = frameCount + 1;
                line = 104;
                continue;
            }
            if (pressed & (buttonUp | buttonDown)) {
                if (pressed & buttonDown) cursor = cursor + 1 == SONG_COUNT ? 0 : cursor + 1;
                else cursor = cursor ? cursor - 1 : SONG_COUNT - 1;
                list_dirty = 1;
            }
            if (pressed & buttonA) high ^= 1;
            if (pressed & buttonStart) {
                paused ^= 1;
                if (paused) {
                    sound_all_off();
                    pt_lane(0); pt_lane(1); pt_lane(2);
                    advance();
                }
                show_mode();
                frame = frameCount + 1;
                line = 104;
                continue;
            }
            if (pressed & buttonA) {
                show_mode();
            }
        }
        if (paused) {
            if (list_dirty) list_step();
            continue;
        }
        advance();
        if (list_dirty) {
            if (pt_spare(frame, line)) list_step();
        } else bar = pt_refresh(frame, line, bar);
    }
}
