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
extern void show_choice(void);
byte repeat_extra, loop_one;
/* The menu and mixer share the same quarter-scale gain settings. */
byte mix_gain[2] = {6,10};
extern byte option_value(byte item);
extern void switch_list(int count);
extern void clock_paint(unsigned elapsed, unsigned duration);
byte settings, clock_pending;
static byte transport_age;
unsigned elapsed;
static byte subsecond, time_loop;
extern void list_step(void);
extern byte list_dirty;
extern int pt_spare(int frame, int line);
extern int pt_refresh(int frame, int line, int bar);
/* ROM scanline dispatch entries B/C/D at $0a..$0c. */
#define RASTER_B (*(volatile byte *)0x0a)
#define RASTER_C (*(volatile byte *)0x0b)
extern void pt_lane(int lane);
extern void pt_noise(void);
extern void pt_panel(void);
unsigned panel_dirty;
byte e_next, panel_age;
#ifdef HAS_PSG
extern void extra_begin(void);
extern void extra_tick(void);
#endif

/* Raw PT3 words may start at $xxFF. vCPU DEEK wraps X within that page. */
#define LE(p) makew((p)[1], (p)[0])
#define OBJECT(i) (song + (LE(song + ((i) - PT_TRIM)) - PT_TRIM))

extern unsigned chop;
unsigned int ticks, packet[8], preview[8], live[8], draw_regs[12];
byte draw_stage;
static void clear_lanes(void)
{
    /* Pause dims the shared register values, song setup resets them. */
    unsigned p = live[0], n = live[1];
    memset(live, 0, sizeof(live));
    live[0] = p;
    live[1] = n;
    pt_noise();
    if (panel_dirty) pt_panel();
    draw_stage = 3;
    pt_lane(0); pt_lane(1); pt_lane(2);
    draw_stage = 0;
}
/* Keep the legacy symbol for replay maps: WT, SAW, WA, WX, AX. */
byte ready, song_index, cursor, paused, high, loops, classic;
unsigned buzz_period, buzz_word;
byte env_noise, slow_gain, slow_sample, slow_half, slow_live;
const byte *gate_load;
byte retrigger, wt_mask, wt_stride, restart_lane;
const byte *wt_curve;

const unsigned *periods;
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
byte pure_n, stc_cursor, noise_base, noise_gain, slow_level;

#include "voice.h"
/* pt3.s uses even word offsets and paired byte loads. */
typedef char check_layout[sizeof(Voice) == 38 && offsetof(Voice, enabled) == 8 &&
    offsetof(Voice, offset) == 14 && offsetof(Voice, counter) == 29 &&
    offsetof(Voice, tone_wraps) == 31 && offsetof(Voice, period) == 32 && offsetof(Voice, buzz) == 34 ? 1 : -1];
Voice voices[3];
extern void pt_instrument(Voice *v);
extern void pt_cell(Voice *v);
extern int pt_steps(unsigned period);
extern unsigned pt_buzz(void);
static const byte empty[] = {0,1, 1,0x90,0,0};

static void pattern(void)
{
    const byte *p = OBJECT(103) + 2 * song[201 - PT_TRIM + position];
    Voice *v;
    for (v = voices; v < voices + 3; v++, p += 2) {
        v->stream = song + (LE(p) - PT_TRIM);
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
        /* pt_voice handles past-end positions on the first active tick. */
        if (op == 3) { v->sp = d; continue; }
        if (op == 4) { v->op = d; continue; }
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
                /* A D0 terminator leaves the Vortex target at note zero. */
                v->target = v->stream[-1] == 0xd0 ? 0 : v->note;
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
        if (++position >= song[101 - PT_TRIM]) {
            position = song[102 - PT_TRIM];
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
    slow_live = classic != 1;
    slow_sample = slow_level; /* emit the trigger level before advancing */
    if (classic != 1 && attack == 2) return 0; /* B/D hold maximum */
    if (p < 70 && classic == 1) slow_level = 0;
    else {
        /* Fold a complete slow-envelope span in constant time. Avoid two
           long divisions and up to 63 individual volume steps per tick. */
        unsigned steps = pt_steps(p), pos;
        if (shape == 10 || shape == 14) {
            pos = ((attack ? slow_level : 63 - slow_level) + steps) & 63;
            attack = pos < 32 ? 4 : 0;
            slow_level = attack ? pos : 63 - pos;
        } else if (shape == 8 || shape == 12) {
            slow_level = (slow_level + (attack ? steps : -(int)steps)) & 31;
        } else if (steps > (attack ? 31 - slow_level : slow_level)) {
            if (shape == 11 || shape == 13) {
                slow_level = 31;
                attack = 2;
            } else slow_level = attack = 0;
        } else slow_level += attack ? steps : -(int)steps;
    }
    return 0;
}

/* Slot 3 is the plain envelope. Slot 1 holds one composite oscillator.
   An N:1 envelope/tone ratio puts N envelopes in a single tone cycle.
   Only the two moving gate edges change after the initial scatter. */
static const byte ramp[64] = {
    0,1,2,3,4,5,6,7,8,9,10,11,12,13,14,15,
    16,17,18,19,20,21,22,23,24,25,26,27,28,29,30,31,
    32,33,34,35,36,37,38,39,40,41,42,43,44,45,46,47,
    48,49,50,51,52,53,54,55,56,57,58,59,60,61,62,63
};
extern void scatter(const byte *curve, unsigned stride, unsigned dst, unsigned count);
byte loaded;
extern unsigned pt_fast(unsigned t, unsigned unit);
byte edge, scan_level;
unsigned last_p, last_t, cached_key, cached_word;
unsigned pair_lanes, mirror_lanes;
unsigned pair_signature, pair_anchor, pair_key;
byte pair_dirty;

/* One to eight envelope cycles span one bass square and two octave squares.
   Both oscillators use the same phase step. Only the gate masks differ. */
unsigned pt_pair(unsigned lanes, unsigned period, unsigned cycles)
{
    /* pair_dirty also identifies the upper voice gate bit. A change
       between 2:1 and 4:1 must reload even at the same envelope stride. */
    byte upper_mask = (cycles & 16) ? 8 : 16;
    cycles &= 15;
    pair_lanes = lanes;
    if (retrigger) restart_lane = (byte)lanes;
    retrigger = slow_live = 0;
    last_p = 0;
    buzz_word = makew(shape == 8 ? 253 : 1,64);
    if (loaded != 128 + shape || pair_dirty != upper_mask || wt_stride != cycles) {
        loaded = 128 + shape;
        edge = 0;
        wt_stride = cycles;
        wt_mask = 32;
        wt_curve = shape == 10 ? ay_down : shape == 14 ? ay_triangle : ay_saw;
        gate_load = wt_curve;
        pair_dirty = upper_mask;
    }
    return pair_key = buzz_keys[period];
}
int drift, fraction;
unsigned anchor;
extern int pt_gate(int offset);
int gate_tail;

/* Advance half while decoding, the rest immediately after the 50 Hz
   packet commit. Preserve odd and negative displacements exactly. */
int pt_split(int step)
{
    gate_tail = step / 2;
    return pt_gate(fraction + (step - gate_tail));
}

static void reset_buzz(void)
{
    gate_load = 0;
    last_p = loaded = restart_lane = slow_live = 0;
    retrigger = 1;
    pair_signature = pair_lanes = pair_dirty = 0;
    scatter(classic ? ramp : ay_saw, 1, 0x703, 64);
}

static unsigned modulated_key(unsigned key, byte reverse)
{
    unsigned k;
    fraction = (fraction + drift) & 4095;
    k = fraction >> 6;
    if (k > 31) k = 63 - k;
    /* Keep the two byte expressions separate for GLCC's makew idiom. */
    buzz_word = makew(3 ^ reverse, 64);
    if (classic != 2) buzz_word ^= k << 10;
    buzz_word += classic == 3 ? 8 : k;
    return key;
}

/* Keep the ratio search and table switch off the steady-note path. */
static unsigned tune_buzz(unsigned key, unsigned t, byte reverse)
{
    unsigned p = buzz_period, unit, n;
    int delta;
    byte id;
    if (retrigger || !t) fraction = 0;
    /* A sliding square can leave the lock window while its envelope
       stays fixed. Keep the existing WT ratio across that continuous slide. */
    if (!classic && !retrigger && p == last_p && anchor &&
        t >= 1024 && t < 4096 && t - last_t + 32 <= 64) {
        delta = t - anchor;
        if (delta >= -320 && delta <= 320) {
            /* Midpoint reciprocal-square with two extra fractional bits. */
            drift = delta * slope[(t + anchor) >> 6] / 4;
            if (!high) drift /= 2;
            if (reverse) drift = -drift;
            if (drift >= -1280 && drift <= 1280) {
                last_t = t;
                if (drift >= 192 || drift <= -192) fraction = pt_split(drift);
                else fraction = pt_gate(fraction + drift);
                buzz_word = cached_word;
                return cached_key;
            }
        }
    }
    anchor = 0;
    last_p = p;
    last_t = t;
    drift = 0;
    unit = p << 4;
    n = 1;
    /* Minimum triangle = 3464 Hz. Fold a minimum saw (6927 Hz)
       down one octave into the same band. Keep the square's own
       divisor for the saw so its pitch survives the folded SFX. */
    if (!classic && high && t < 400 &&
        ((p == 2 && (shape & 2) && t >= 144) || (p == 1 && t >= 128))) {
        n = (t + 16) >> 5;
        id = (p == 1 ? 176 : shape == 14 ? 144 : 160) + n;
        if (id != loaded) {
            loaded = id;
            wt_stride = n;
            wt_mask = 32;
            edge = 0;
            gate_load = wt_curve = p == 1 ? ay_saw : shape == 14 ? ay_triangle : ay_down;
        }
        /* The origin table only covers ratios up to eight. */
        restart_lane = retrigger = 0;
        cached_word = buzz_word = makew(1 ^ reverse, 64);
        if (p == 1) return cached_key = 0x8000 | t;
        return cached_key = buzz_keys[2*n];
    }
    /* A faster square can carry several cycles per saw. Pitch the
       whole table from the tone so the upper partial follows portamento.
       A negative packet key encodes the divisor for pt_output. */
    if (!classic && high && (shape == 8 || shape == 12) &&
        t >= 29 && t < 512 && unit >= 2*t + (t >> 1) &&
        (unit <= 8*t + (t >> 1) || p == t))
        return pt_fast(t, unit);
    /* 0 and 9 denote two gates per table with one or three ramps.
       Three ramps must still fit in the 346-entry pitch table. */
    if (t >= 64 && t < 4096) {
        if (!classic && high && p <= 115 &&
            t - unit - (unit >> 1) + 24 <= 48) {
            n = 9;
            delta = t - unit - (unit >> 1);
        } else if (t < unit - (unit >> 2)) {
            n = 0;
            delta = t - (unit >> 1);
        } else {
            delta = t - unit;
            while (delta > (int)(unit >> 1) && n < 8) {
                delta -= unit;
                n++;
            }
        }
        /* A small relative detune in the bass can exceed 24 timer
           counts. Use the slide path's finer slope at the midpoint. */
        if (!classic && n >= 2 && n != 9 && t >= 1024 &&
            delta >= -(int)(t >> 5) && delta <= (int)(t >> 5)) {
            drift = delta * slope[(2*t - delta) >> 6] / 4;
            if (!high) drift /= 2;
        } else if (delta > 24 || delta < -24) t = 0;
        else if (delta) {
            /* d = (fEnv/N - fTone)*4096/50. Linearize around the
               locked period. Two gates per cycle move half as far. */
            drift = delta * slope[t >> 4];
            if ((!n || n == 9) && !classic) drift /= 2;
            if (!high) drift /= 2;
            /* Two gates need up to three bins on a slightly detuned
               octave. Stay below the 192-unit split threshold. */
            if (!classic && (drift > 128 || drift < -128) &&
                (n || drift >= 192 || drift <= -192)) { drift = 0; t = 0; }
        }
    } else t = 0;
    if (reverse) drift = -drift;
    if (classic > 1) {
        /* Use the same relative detune as WT. Outside the lock window
           approximate the beat from the two independent periods. */
        if (!t && last_t)
            drift = (int)(((35468u / last_t) << 8) - ((8867u / p) << 6));
        retrigger = 0;
        return modulated_key(key, reverse);
    }
    cached_key = key;
    buzz_word = makew(3 ^ reverse, 64);
    if (t || (shape & 2)) {
        if (!t) n = 1;
        if (n && n != 9 && t >= 1024) anchor = t - delta;
        id = n + 1;
        if (shape == 10) id += 64;
        if (shape == 14) id += 16;
        if (!t) id += 32;
        if (id != loaded) {
            loaded = id;
            edge = fraction = 0;
            wt_mask = !t ? 0 : (!n || n == 9) ? 16 : 32;
            wt_stride = n == 9 ? 3 : n ? n : 1;
            wt_curve = ay_saw;
            if (shape == 10) wt_curve = ay_down;
            if (shape == 14) wt_curve = ay_triangle;
            /* A short gate can end before a background fill would finish.
               pt_output prepares a free slot, pt_commit handles a live one. */
            gate_load = wt_curve;
        }
        buzz_word = makew(1 ^ reverse, 64);
        if (n > 1) {
            unsigned div = p * wt_stride;
            cached_key = buzz_keys[div];
            if (!high) cached_key = ((cached_key >> 1) & 0x7f3f) | ((cached_key & 256) >> 2);
        }
    }
    retrigger = 0;
    cached_word = buzz_word;
    return cached_key;
}

unsigned resolve_buzz(unsigned key)
{
    unsigned t = 0;
    byte reverse = 0;
    Voice *v = voices;
    slow_live = 0;
    /* Shapes 8, A, C and E repeat. */
    if (classic == 1 || (shape & 0xf9) != 8) goto plain;
    if (!v->buzz) v++;
    if (!v->buzz) v++;
    if (!v->buzz) goto plain; /* effect 08 without an envelope channel */
    if (v->buzz == 1) t = v->period;
    if (shape == 8) reverse = 252;
    if (retrigger) {
        restart_lane = 1;
        if (v != voices) restart_lane++;
        if (v == voices + 2) restart_lane++;
    }
    if (classic > 1 && !retrigger && buzz_period == last_p && t == last_t)
        return modulated_key(key, reverse);
    return tune_buzz(key, t, reverse);
plain:
    buzz_word = 0x0348;
    return key;
}

/* Decode ahead; commit all four voices together at the next music deadline. */
extern void pt_frame(void);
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
    pt_frame();
    if (!--countdown) {
        row_tick = ticks + 1;
        next_row();
    }
}

static void init_module(void)
{
    int i;
#ifdef STC_CURSOR
    stc_cursor = stc_cursor_map[song_index];
#endif
    periods = song[99 - PT_TRIM] == 3 ? real_periods : asm_periods;
#ifdef MIX_STC
    if (use_stc[song_index]) periods = stc_periods;
#endif
#ifdef MIX_PT2
    {
        /* Swap only when switching formats. The assembly hot path keeps
           its direct table address and pure albums pay no extra cost. */
        static byte pt2_active = 0;
        if (use_pt2[song_index]) periods = pt2_periods;
        if (pt2_active != use_pt2[song_index]) {
            for (i = 0; i < 256; ++i) {
                byte old = volume_table[i];
                volume_table[i] = volume_alt[i];
                volume_alt[i] = old;
            }
            pt2_active = use_pt2[song_index];
        }
    }
#endif
#ifdef ALBUM_VERSION
    version = ALBUM_VERSION;
#else
    version = song[13] >= '1' && song[13] <= '8' ? song[13] - '0' : 6;
#endif
    speed = song[100 - PT_TRIM];
    position = countdown = 0;
    shape = attack = sync_interval = slow_level = env_count = env_delay = 0;
    slow_half = 0;
    slow_phase = env_slide = env_base = env_step = 0;
    last_trigger = 0xff9c;
    /* Resolve the module's unaligned pointers once, not on every note. */
    for (i = 0; i < 32; i++) samples[i] = OBJECT(105 + 2 * i);
    /* A one-step zero ornament has no pitch or cursor state, including
       out-of-range effect 04 (silent stub, then loop to zero). */
    for (i = 0; i < 16; i++) {
        unsigned offset = LE(song + (169 + 2 * i - PT_TRIM));
        const byte *p = offset ? song + (offset - PT_TRIM) : NULL;
        ornaments[i] = p && p[1] == 1 && !p[2] ? NULL : p;
    }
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
    else if (pressed & buttonA) requested = cursor;
}

int poll_song(void)
{
    byte keys = ~buttonState & (buttonLeft | buttonRight);
    byte pressed = keys & ~held;
    held = (held & ~(buttonLeft | buttonRight)) | keys;
    if (pressed && !settings) navigate(pressed);
    return requested != song_index;
}

static void begin(void)
{
    chop = 0; sound_all_off();
    if (ready) { live[0] = live[1] = 0; clear_lanes(); }
    ready = 0;
    gate_tail = ticks = loops = paused = 0;
    for (;;) {
        pair_signature = pair_lanes = 0;
        gate_load = 0;
        last_p = loaded = restart_lane = slow_live = 0;
        preview[0] = noise_period = panel_age = 0;
        song_index = requested;
        if (!settings) cursor = song_index;
        elapsed = subsecond = time_loop = clock_pending = transport_age = 0;
        show_song(SONG_COUNT);
        clock_paint(0, durations[song_index]);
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
    high = 2;
    sound_enable_all_channels();
    sound_reset(2);
    /* Slot 0 only. AY noise gates are binary. Preserve the ROM shuffle. */
    {
        volatile byte *src = (volatile byte *)0x700;
        byte n = 64;
        do {
            *src = *src < 32 ? 0 : 63;
            src += 4;
        } while (--n);
    }
    SYS_SetMode(2);
    reset_buzz();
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
            if (++subsecond == 50) {
                subsecond = 0;
                ++elapsed;
                if (!clock_pending) clock_pending = 1;
                else clock_pending = 2;
            }
            soundTimer = 255;
            if (gate_tail) {
                fraction = pt_gate(fraction + gate_tail);
                gate_tail = 0;
            }
            scan_level = edge;
            if (classic) scan_level = (unsigned)fraction >> 6;
            pt_noise();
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
            if (pressed & buttonStart) {
                /* Leave sustained Start to the ROM soft-reset timer. */
                switch_list(SONG_COUNT);
                pressed = 0;
            }
            if (pressed & buttonB) {
                /* Mode 1 can spend the entire release in clear_lanes.
                   Accept a new press even if we missed the idle frame. */
                buttonState |= buttonB;
                last &= ~buttonB;
                paused ^= 1;
                if (paused) {
                    chop = 0; sound_all_off();
                    clear_lanes();
                }
                show_mode();
                frame = frameCount + 1;
                line = 104;
                continue;
            }
            if (settings) {
                if (pressed & (buttonUp | buttonDown)) {
                    if (pressed & buttonDown) cursor = cursor == 5 ? 0 : cursor + 1;
                    else cursor = cursor ? cursor - 1 : 5;
                    list_dirty = 1;
                } else if (pressed & (buttonLeft | buttonRight | buttonA)) {
                    /* A steps forward like Right. Only Start changes pages. */
                    byte value = option_value(cursor);
                    /* A waveform reset can span the idle frame between taps.
                       Acknowledge only the edit keys in the ROM latch. */
                    byte edits = pressed & (buttonA | buttonLeft | buttonRight);
                    buttonState |= edits;
                    last &= ~edits;
                    if (cursor < 2) {
                        byte limit = cursor ? 3 : 5;
                        if (pressed & buttonLeft) value = value ? value - 1 : limit - 1;
                        else value = value + 1 == limit ? 0 : value + 1;
                        if (cursor) {
                            high = value;
                            last_p = 0;
                        } else {
                            classic = value;
                            reset_buzz();
                        }
                    } else if (cursor < 4) {
                        if (pressed & buttonLeft) {
                            if (value) --value;
                        } else if (value < (cursor == 2 ? 8 : 16)) ++value;
                        mix_gain[cursor-2] = value;
                    } else if (cursor == 4) repeat_extra ^= 1;
                    else loop_one ^= 1;
                    show_choice();
                }
            } else if (pressed & (buttonRight | buttonLeft | buttonA)) {
                navigate(pressed);
change_song:
                held = keys;
                begin();
                last = held;
                bar = 0;
                frame = frameCount + 1;
                line = 104;
                continue;
            } else if (pressed & (buttonUp | buttonDown)) {
                if (pressed & buttonDown) cursor = cursor + 1 == SONG_COUNT ? 0 : cursor + 1;
                else cursor = cursor ? cursor - 1 : SONG_COUNT - 1;
                list_dirty = 1;
            }
        }
        if (paused) {
            if (list_dirty) list_step();
            continue;
        }
        advance();
        if (loops != time_loop) {
            /* The final packet has played. Native repeats retain the PT3
               loop point. Starting a new track replays its introduction. */
            if (!loop_one && loops > repeat_extra) {
                navigate(buttonRight);
                goto change_song;
            }
            time_loop = loops;
            elapsed = loop_seconds[song_index];
            subsecond = loop_fraction[song_index];
            clock_pending = 2;
        }
        /* In ABC- a busy song can consume the whole frame. Reserve a
           bounded turn for pending work instead of waiting indefinitely
           for a free scanline. */
        if (RASTER_B == 10 && (signed char)(frameCount-frame) >= 0 &&
            (frameCount != frame || !pt_spare(frame, line))) {
            if (ticks & 1) {
                /* Start one lane per four ticks. Finish pending key and
                   scope stages on the next available odd ticks. */
                if ((ticks & 3) == 1 || draw_stage) {
                    pt_lane(bar);
                    if (!draw_stage && ++bar == 3) bar = 0;
                }
            } else if (clock_pending) {
                clock_paint(elapsed, durations[song_index]);
                clock_pending = 0;
            } else if (list_dirty) list_step();
            else if (panel_dirty && !(ticks & 6)) pt_panel();
            continue;
        }
        /* Require 148 lines for a strip. Allow at most three deferrals
           so a sustained slide cannot leave the page half-drawn.
           A--- can fit a second strip after another measurement. */
        if ((clock_pending || list_dirty) &&
            (pt_spare(frame, line + 36) || ++transport_age >= 4)) {
            transport_age = 0;
            if (clock_pending) {
                clock_paint(elapsed, durations[song_index]);
                clock_pending = 0;
            } else {
                list_step();
                if (list_dirty && RASTER_B != 10 && pt_spare(frame, line + 32)) list_step();
            }
        }
        /* A strip resets transport_age. Avoid forcing the decimal panel
           into the same busy tick, but still use available raster time. */
        if (!panel_dirty) panel_age = 0;
        else if (pt_spare(frame, line) || (panel_age >= 5 && (!list_dirty || transport_age))) {
            pt_panel();
            panel_age = 0;
        } else panel_age++;
        /* An occupied slot still needs its fill at pt_commit. */
        bar = pt_refresh(frame, gate_load ? line - 84 : line, bar);
    }
}
