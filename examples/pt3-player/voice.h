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
