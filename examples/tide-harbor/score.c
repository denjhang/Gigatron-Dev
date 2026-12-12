/* Evening Tide, a Letter Home. 6/8, two 48-frame pulses per bar.
   The vIRQ reader increments only pointer low bytes, including the playlist. */
#include <gigatron/sound.h>
#include "ornaments.h"
#pragma glcc option("MIDI_WV")

#define nohop __attribute__((nohop))
#define W(c,n,v,w) 175+(c), (n), (v), (w)
#define X(c) 127+(c)
#define D(t) (t)

/* Sine melody, broken triads, bass, kick/brush. wavA is attenuation. */
#define SING(n)  W(1,n,74,2)
#define SOFT(n)  W(1,n,89,2)
#define HARP(n)  W(2,n,94,1)
#define FADE(n)  W(2,n,109,1)
#define ROOT(n)  W(3,n,80,1), W(4,47,88,2), D(2), W(4,34,93,2)
#define STEP(n)  W(3,n,90,1), W(4,76,100,0), D(2), W(4,76,112,0)
#define AIR(n)   W(3,n,95,1), D(2)

/* Each half-bar starts with the bass & percussion (2+3 frames).
   Lift the melody for a breath, answer it, or play a three-note turn. */
#define BEAT(x)       D(3), X(4), FADE(x), D(11)
#define PICK(x)       HARP(x), D(5), FADE(x), D(11)
#define END(x)        HARP(x), D(5), FADE(x), D(6), X(3), X(2), D(5)
#define LONG(b,x,y,z,n)     SING(n), HARP(x), b, BEAT(x), PICK(y), VIB_##n(z)
#define LIFT(b,x,y,z,n,m)   SING(n), HARP(x), b, BEAT(x), SOFT(n), PICK(y), GLIDE_##m(z)
#define FALL(b,x,y,z,n,m)   SING(n), HARP(x), b, BEAT(x), SING(m), PICK(y), VIB_##m(z)
#define RUN(b,x,y,z,n,m,l)  SING(n), HARP(x), b, BEAT(x), SING(m), PICK(y), SING(l), END(z)
#define REST(b,x,y,z,n)     SING(n), HARP(x), b, BEAT(x), SOFT(n), PICK(y), X(1), END(z)
#define ECHO(b,x,y,z,n)     X(1), HARP(x), b, BEAT(x), PICK(y), SOFT(n), END(z)

/* Keep each bar in a single page even when it contains several WV events. */
/* A: an ascending sixth over Dmaj9, answered a third lower. */
nohop static const byte sails[] = {
    LIFT(ROOT(38),54,61,64,69,78), RUN(STEP(45),66,64,61,76,74,73), 0
};
nohop static const byte sails2[] = {
    LONG(ROOT(35),54,59,62,74),    LIFT(AIR(42),66,62,59,71,69), 0
};
nohop static const byte islands[] = {
    LIFT(ROOT(31),50,59,62,66,74), RUN(STEP(38),66,62,59,73,71,69), 0
};
nohop static const byte islands2[] = {
    FALL(ROOT(33),52,57,62,71,69), ECHO(STEP(40),64,61,57,64), 0
};
nohop static const byte return_path[] = {
    LIFT(ROOT(30),49,57,61,69,78), RUN(STEP(37),64,61,57,81,78,76), 0
};
nohop static const byte return_path2[] = {
    LIFT(ROOT(35),54,59,62,74,73), FALL(AIR(42),66,62,59,74,71), 0
};
nohop static const byte harbour[] = {
    RUN(ROOT(40),55,59,62,67,69,71), LIFT(STEP(47),64,62,59,74,76), 0
};
nohop static const byte harbour2[] = {
    LONG(ROOT(33),52,57,62,73),      REST(STEP(40),64,61,57,69), 0
};

/* B: rise above the answering voice, then let the harp take a beat. */
nohop static const byte moon[] = {
    LONG(ROOT(31),50,59,62,71),     LIFT(AIR(38),66,62,59,74,78), 0
};
nohop static const byte moon2[] = {
    LIFT(ROOT(33),52,57,61,76,73),  RUN(STEP(40),64,61,57,76,78,81), 0
};
nohop static const byte crest[] = {
    LIFT(ROOT(35),54,59,62,83,81), FALL(STEP(42),66,62,59,78,74), 0
};
nohop static const byte crest2[] = {
    REST(ROOT(30),52,57,61,73),    ECHO(AIR(37),64,69,64,69), 0
};
nohop static const byte tide[] = {
    RUN(ROOT(31),50,59,62,71,74,78), LIFT(STEP(38),66,62,59,81,78), 0
};
nohop static const byte tide2[] = {
    LONG(ROOT(30),50,57,62,76),      FALL(AIR(38),66,62,57,74,69), 0
};
nohop static const byte turn[] = {
    LIFT(ROOT(40),55,59,62,71,74), RUN(STEP(47),64,61,57,76,74,71), 0
};
nohop static const byte turn2[] = {
    FALL(ROOT(33),52,57,62,69,64), ECHO(STEP(40),64,61,57,66), 0
};

/* A': settle on D, with a short E-F# pickup into the opening A. */
nohop static const byte sunset[] = {
    RUN(ROOT(31),50,59,62,67,69,71), LIFT(STEP(38),66,62,59,74,78), 0
};
nohop static const byte sunset2[] = {
    LIFT(ROOT(33),52,57,62,76,74),   LONG(STEP(40),64,61,57,73), 0
};
nohop static const byte letter[] = {
    LONG(ROOT(38),54,57,62,74),   REST(AIR(45),66,62,59,69), 0
};
nohop static const byte letter2[] = {
    REST(AIR(38),54,61,64,66),    X(1), HARP(62), AIR(45), BEAT(62), SOFT(64), PICK(57), SOFT(66), END(54), 0
};

nohop const byte *evening_tide[] = {
    sails, sails2, islands, islands2, return_path, return_path2, harbour, harbour2,
    moon, moon2, crest, crest2, tide, tide2, turn, turn2,
    sails, sails2, islands, islands2, sunset, sunset2, letter, letter2, 0
};
