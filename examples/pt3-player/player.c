/* PT3.5-3.7, table 2. Read the original module in RAM, not a frame dump.
   pack.py has already checked every reachable pointer, command and loop. */
#include <string.h>
#include <gigatron/sys.h>
#include <gigatron/sound.h>
#include "album.h"

extern int pt_pitch(const byte *step, const byte *orn, int note, int *accum);
extern void pt_wait(int frame, int half_lines);
extern void pt_commit(const unsigned *packet);
extern void show_song(const char *title, int index, int total);
extern void show_mode(int paused, int high);

/* Raw PT3 words may start at $xxFF. vCPU DEEK wraps X within that page. */
#define LE(p) makew((p)[1], (p)[0])
#define OBJECT(i) (song + LE(song + (i)))
#define SAW 3
#define PULSE 2
#define NOISE 0

unsigned int ticks;
byte ready, song_index, paused, high, loops;
static const byte *song;
static byte position, speed, countdown, version, noise_base, shape;
static int env_base, env_step, env_slide, env_add, noise_period;
static byte env_delay, env_count, noise_gain;
static unsigned last_trigger;
static byte sync_interval, slow_level, attack;
static unsigned slow_phase;

typedef struct {
    const byte *stream, *sample, *orn;
    byte skip, distance, enabled, envelope, note, volume, sp, op;
    int offsets[2], sliding, step, limit, env_offset, noise_offset;
    byte delay, counter, target;
    int gain_slide;
    unsigned period;
    byte buzz, gain, tone_on;
} Voice;
static Voice voices[3];
static const byte empty[] = {0,1, 1,0x90,0,0};

static void pattern(void)
{
    const byte *p = OBJECT(103) + 2 * song[201 + position];
    int i;
    for (i = 0; i < 3; i++, p += 2) {
        voices[i].stream = song + LE(p);
        voices[i].skip = 0;
        voices[i].distance = 1;
    }
    noise_base = 0;
}

static void envelope(int type, const byte *p)
{
    unsigned dt = ticks - last_trigger;
    shape = type;
    env_base = makew(p[0], p[1]);
    env_slide = env_count = 0;
    slow_phase = 0;
    attack = shape & 4;
    slow_level = attack ? 0 : 31;
    /* A repeated one-shot is pitched by retrigger timing, not by its period. */
    sync_interval = type < 8 && dt && dt <= 2 ? dt : 0;
    last_trigger = ticks;
}

static void cell(Voice *v)
{
    const byte *p = v->stream;
    byte fx[4];
    int count = 0, op, d, delta;
    int old_note = v->note, old_slide = v->sliding;
    for (;;) {
        op = *p++;
        if (op < 16) fx[count++] = op;
        else if (op < 32 || (op >= 0xb2 && op < 0xc0) || op >= 0xf0) {
            v->op = 0;
            if (op == 16 || op >= 0xf0) v->envelope = 0;
            else {
                v->envelope = 1;
                envelope(op < 32 ? op - 16 : op - 0xb1, p);
                p += 2;
            }
            if (op >= 0xf0) v->orn = OBJECT(169 + 2 * (op & 15));
            if (op < 32 || op >= 0xf0) {
                v->sample = OBJECT(105 + *p);
                p++;
            }
        } else if (op < 64) noise_base = op - 32;
        else if (op < 80) {
            v->orn = OBJECT(169 + 2 * (op - 64));
            v->op = 0;
        } else if (op < 0xb0 || op == 0xc0) {
            v->enabled = op != 0xc0;
            if (v->enabled) v->note = op - 80;
            v->sp = v->op = v->counter = 0;
            v->offsets[0] = v->sliding = v->gain_slide = 0;
            v->env_offset = v->noise_offset = 0;
            break;
        } else if (op == 0xb0) v->envelope = v->op = 0;
        else if (op == 0xb1) v->distance = *p++;
        else if (op < 0xd0) v->volume = op & 15;
        else if (op == 0xd0) break;
        else v->sample = OBJECT(105 + 2 * (op - 0xd0));
    }
    /* Effects precede the note; their parameters follow it in reverse order. */
    while (count) {
        op = fx[--count];
        d = *p++;
        if (op == 9) { speed = d; continue; }
        if (op == 2) p += 2;
        delta = LE(p);
        p += 2;
        if (op == 8) {
            env_delay = env_count = d;
            env_step = delta;
        } else {
            v->delay = v->counter = d;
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
    v->skip = v->distance - 1;
}

static void row(void)
{
    int i;
    if (!voices[0].skip && !*voices[0].stream) {
        if (++position >= song[101]) {
            position = song[102];
            loops++;
        }
        pattern();
    }
    for (i = 0; i < 3; i++) {
        Voice *v = voices + i;
        if (v->skip) v->skip--;
        else cell(v);
    }
    countdown = speed;
}

static void instrument(Voice *v)
{
    const byte *s;
    int a, b, add, level, tone, remaining;
    if (!v->enabled) { v->buzz = v->gain = 0; return; }
    s = v->sample + 2 + 4 * v->sp;
    a = *s; b = s[1];
    tone = pt_pitch(s, v->orn + 2 + v->op, v->note, v->offsets) + v->sliding;
    v->period = tone & 4095;
    if (v->counter && !--v->counter) {
        v->sliding += v->step;
        v->counter = v->delay;
        if (v->target != 255) {
            remaining = v->limit - (v->offsets[1] + v->sliding - v->step);
            if ((v->step > 0 && remaining < v->step) || (v->step < 0 && remaining > v->step)) {
                v->note = v->target;
                v->sliding = v->counter = 0;
            }
        }
    }
    if (a & 128) {
        if (a & 64) { if (v->gain_slide < 15) v->gain_slide++; }
        else if (v->gain_slide > -15) v->gain_slide--;
    }
    level = (b & 15) + v->gain_slide;
    if (level > 15) level = 15;
    if (level < 0) level = 0;
    level = volume_table[16 * v->volume + level];
    v->buzz = v->envelope && !(a & 1);
    add = 0;
    if (a & 62) add = (((unsigned)(a & 62) >> 1) ^ 16) - 16;
    if (b & 128) {
        add += v->env_offset;
        if (b & 32) v->env_offset = add;
        env_add += add;
    } else {
        add += v->noise_offset;
        if (b & 32) v->noise_offset = add;
        noise_period = (noise_base + add) & 31;
        if (v->buzz) level = 38;
        if (level > noise_gain) noise_gain = level;
    }
    v->tone_on = (b & 16) ^ 16;
    if (b & 16) level = 0;
    v->gain = level;
    if (++v->sp >= v->sample[1]) v->sp = v->sample[0];
    if (++v->op >= v->orn[1]) v->op = v->orn[0];
}

static unsigned lookup(const unsigned **pages, unsigned index)
{
    unsigned block = index >> 4;
    return pages[block][index & 15];
}

static unsigned buzz_key(void)
{
    unsigned p = env_base + env_slide + env_add;
    if (env_count && !--env_count) {
        env_slide += env_step;
        env_count = env_delay;
    }
    if (!p) p = 1;
    if (shape < 8) {
        if (sync_interval && ticks - last_trigger <= 5)
            return sync_interval == 1 ? sync_keys[high] : sync_keys[high + 2];
    } else {
        if (shape == 10 || shape == 14) {
            if (p > 32767) return 0;
            p += p;
        }
        if (p <= 173) return lookup(buzz_keys, high ? p : p * 2);
        if (p <= 288) { slow_level = 24; return 0; }
        if (shape == 10 || shape == 14) p >>= 1;
    }
    /* Slow envelopes only: tick-rate amplitude, no high-rate AM. */
    if (p < 70) slow_level = 0;
    else {
        /* Fold a complete slow-envelope span in constant time. Avoid two
           long divisions and up to 63 individual volume steps per tick. */
        unsigned time = slow_phase + 4433;
        int steps, pos;
        if (time < slow_phase) {
            time -= p;
            steps = 1 + time / p;
        } else steps = time / p;
        slow_phase += 4433 - steps * p;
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

static unsigned packet[8];
static void mix(void)
{
    Voice *v;
    unsigned *dst = packet;
    int gain, wave;
    unsigned key, buzz = 0, p;
    byte used = 0;
    noise_gain = env_add = 0;
    instrument(voices);
    instrument(voices + 1);
    instrument(voices + 2);
    if (voices[0].buzz || voices[1].buzz || voices[2].buzz || env_count) buzz = buzz_key();
    for (v = voices; v < voices + 3; v++) {
        gain = v->gain;
        if (v->buzz && buzz) {
            /* One shared envelope source, even when the tone gate is open. */
            gain = used ? 0 : 55;
            used = 1;
            wave = SAW;
            key = gain ? buzz : 0;
        } else {
            if (v->buzz && v->tone_on) gain = slow_level * 2;
            wave = PULSE;
            p = v->period;
            key = gain ? lookup(tone_keys, p < 1024 ? p : 1024 + ((p - 1024) >> 2)) : 0;
        }
        *dst++ = makew(wave, 127 - gain);
        *dst++ = key;
    }
    packet[6] = makew(NOISE, 127 - noise_gain);
    packet[7] = noise_gain ? noise_keys[noise_period] : 0;
}

/* Decode ahead; commit all four voices together at the next music deadline. */
static void advance(void)
{
    if (!countdown) row();
    countdown--;
    mix();
}

/* Update a single changed strip on a light tick, never all 1440 pixels. */
static byte widths[3];
static void meter(int bar)
{
    int gain = 127 - (packet[2 * bar] & 255);
    int width = gain + (gain >> 1);
    int old = widths[bar];
    unsigned dst = makew(51 + 11 * bar, 52);
    if (width > old)
        SYS_Fill(dst + old, bar == 0 ? 0x3c : bar == 1 ? 0x3e : 0x0f, makew(5, width - old));
    else if (width < old)
        SYS_Fill(dst + width, 0x10, makew(5, old - width));
    widths[bar] = width;
}

static void begin(void)
{
    int i;
    ready = 0;
    sound_all_off();
    song = songs[song_index];
    version = song[13] >= '5' && song[13] <= '7' ? song[13] - '0' : 6;
    speed = song[100];
    position = ticks = loops = countdown = paused = 0;
    shape = env_count = env_slide = env_base = sync_interval = slow_level = 0;
    last_trigger = 0xff9c;
    memset(voices, 0, sizeof(voices));
    for (i = 0; i < 3; i++) {
        voices[i].sample = empty;
        voices[i].orn = OBJECT(169);
        voices[i].volume = 15;
    }
    pattern();
    widths[0] = widths[1] = widths[2] = 0;
    show_song(titles[song_index], song_index, SONG_COUNT);
    show_mode(0, high);
    advance();
    ready = 1;
}

int main(void)
{
    byte last = 0, keys, pressed, frame, bar = 0;
    unsigned line;
    SYS_SetMode(3);
    sound_enable_all_channels();
    sound_reset(2);
    begin();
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
        frame++;
        line += 104;
        if (line >= 521) { line -= 521; frame++; }
        keys = ~buttonState;
        pressed = keys & ~last;
        last = keys;
        if (pressed & (buttonRight | buttonLeft)) {
            if (pressed & buttonRight) song_index = song_index + 1 == SONG_COUNT ? 0 : song_index + 1;
            else song_index = song_index ? song_index - 1 : SONG_COUNT - 1;
            begin();
            frame = frameCount + 1;
            line = 104;
            continue;
        }
        if (pressed & (buttonStart | buttonA)) {
            byte was_playing = !paused;
            if (pressed & buttonA) high ^= 1;
            if (pressed & buttonStart) {
                paused ^= 1;
                if (paused) sound_all_off();
            }
            show_mode(paused, high);
            /* Drawing text can take longer than a tick. Re-anchor instead of
               rushing through overdue notes, and prepare exactly one new tick. */
            if (was_playing) advance();
            frame = frameCount + 1;
            line = 104;
            continue;
        }
        if (paused) continue;
        if (countdown) {
            meter(bar);
            if (++bar == 3) bar = 0;
        }
        advance();
    }
}
