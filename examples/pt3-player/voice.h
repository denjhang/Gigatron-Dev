typedef struct {
    const byte *stream, *sample, *orn;
    byte skip, distance, enabled, envelope, note, volume, sp, op; /* volume << 4 */
    int offset, gain_slide, sliding, step, limit, env_offset, noise_offset;
    byte delay, counter, target;
    signed char tone_wraps; /* signed high part of the accumulated tone offset */
    unsigned period;
    byte buzz, gain, gates, level;
} Voice;
extern Voice voices[3];

extern byte rate60;
#define LAST_OPTION RATE_OPTION

/* Compact albums reserve the remaining RAM for track data. */
#ifdef PT_SMALL_KEYS
#define RATE_OPTION 6
#else
#define SID_OPTION 6
#define SID_GAIN_OPTION 7
#define WAVE_OPTION 8
#define RATE_OPTION 11
extern const byte option_order[];
extern byte tone_wave[3], sid_voice;
extern void tone_select(void);
extern void tone_reset_label(int lane);
#endif
