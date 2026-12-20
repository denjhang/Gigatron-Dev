import test from 'node:test';
import assert from 'node:assert/strict';

// Exercise the Web Audio scheduler with a deterministic clock, no sound device.
class FakeContext {
    currentTime = 0;
    starts = [];
    async close() { this.state = 'closed'; }
    async resume() { this.state = 'running'; }
    createBuffer(channels, length, rate) {
        const data = new Float32Array(length);
        return {duration: length / rate, getChannelData: () => data};
    }
    createBufferSource() {
        return {connect() {}, start: t => this.starts.push(t)};
    }
}

globalThis.window = {AudioContext: FakeContext};
const {Audio} = await import('../emulator/runjs/resources/audio.js');
delete globalThis.window;

function output() {
    return new Audio({hz: 44100, outx: 128}, 8);
}

test('interactive GT1 keeps a 40 ms lead across short callback stalls and restart', async () => {
    for (const rate of [44100, 48000]) {
        FakeContext.prototype.sampleRate = rate;
        const a = new Audio({hz: rate, outx: 128}, 8, false, true);
        a.context.state = 'running';
        a.elapsed(0, true);
        let samples = 0;
        for (let i = 0; i < 600; i++) {
            a.context.currentTime += i % 29 ? .008 : .024;
            samples += rate * a.elapsed(a.context.currentTime, true);
            while (samples >= 1) { a.tick(); samples--; }
        }
        assert.equal(a.context.starts[0], .04);
        assert.equal(a.underruns, 0);
        assert.equal(a.droppedSamples, 0);
        await a.restart();
        assert.equal(a.tailTime, .04);
        delete FakeContext.prototype.sampleRate;
    }
});

function buffer(audio) {
    for (let i = 0; i < 882; i++) audio.tick();
}

test('switching GT1 program restores the music queue on the same device', () => {
    const a = output(), device = a.context;
    a.configure(false, true);
    assert.equal(a.channelData.length, 441);
    a.configure(true);
    assert.equal(a.context, device);
    assert.equal(a.channelData.length, 882);
    assert.equal(a.buffers.length, 20);
    assert.equal(a.tailTime, .2);
    assert.equal(a.lowLatency, false);
});

test('steady output schedules every 20 ms with no samples dropped', () => {
    const a = output();
    for (let i = 0; i < 100; i++) {
        a.context.currentTime = i * 0.02;
        a.drain();
        buffer(a);
        assert(Math.abs(a.context.starts[i] - (i + 4) * 0.02) < 1e-9);
    }
    assert.equal(a.underruns, 0);
    assert.equal(a.droppedSamples, 0);
});

test('an interrupted context rebases the next buffer and counts the gap once', () => {
    const a = output();
    buffer(a);
    a.context.currentTime = 1;
    buffer(a);
    buffer(a);
    assert.equal(a.underruns, 1);
    assert.equal(a.context.starts[1], 1.06);
    assert.equal(a.droppedSamples, 0);
});

test('GT1 starts silently, then tracks a slower or faster audio device without skipping samples', () => {
    for (const rate of [44100, 48000]) {
        FakeContext.prototype.sampleRate = rate;
        const a = new Audio({hz: rate, outx: 128}, 8);
        delete FakeContext.prototype.sampleRate;
        assert.equal(a.elapsed(300, true), 0);
        assert(Math.abs(a.elapsed(300.01, true) - .01) < 1e-10);
        a.context.state = 'running';
        assert.equal(a.elapsed(300.02, true), 0);
        let samples = 0;
        for (let i = 1; i <= 2000; i++) {
            a.context.currentTime = i * .01;
            samples += Math.round(rate * a.elapsed(300.02 + i * (rate === 48000 ? .011 : .009), true));
            while (samples > 0) { a.tick(); samples--; }
        }
        assert.equal(a.context.starts.length, 1000);
        assert.equal(a.underruns, 0);
        assert.equal(a.droppedSamples, 0);
        assert(Math.abs(a.tailTime - a.context.currentTime - .08) < 1e-9);
        a.context.state = 'suspended';
        assert.equal(a.elapsed(330, true), 0);
        assert(Math.abs(a.elapsed(330.02, true) - .02) < 1e-10);
    }
});

test('music keeps up through repeated 150 ms renderer gaps without a burst or dropped samples', () => {
    const a = new Audio({hz: 44100, outx: 128}, 8, true);
    a.context.state = 'running';
    a.elapsed(0, true);
    for (let block = 0; block < 12; ++block) {
        for (const delay of [.15, ...Array(25).fill(.01)]) {
            a.context.currentTime += delay;
            const seconds = a.elapsed(a.context.currentTime, true);
            assert(seconds <= .04);
            for (let i = Math.round(44100 * seconds); i > 0; --i) a.tick();
        }
    }
    assert.equal(a.context.starts.length, 240);
    assert.equal(a.underruns, 0);
    assert.equal(a.droppedSamples, 0);
    assert(Math.abs(a.maxInterval - .15) < 1e-9);
    assert(Math.abs(a.tailTime - a.context.currentTime - .2) < 1e-9);
});

test('after a music underrun the new queue replaces, not adds to, catch-up time', () => {
    const a = new Audio({hz: 44100, outx: 128}, 8, true);
    a.context.state = 'running';
    a.elapsed(0, true);
    function step(delta) {
        a.context.currentTime += delta;
        const seconds = a.elapsed(a.context.currentTime, true);
        for (let n = Math.round(a.rate * seconds); n > 0; n--) a.tick();
        return seconds;
    }
    for (let i = 0; i < 100; i++) step(.008);
    for (const stall of [.55, 60]) {
        step(stall);
        for (let i = 0; i < 62; i++) assert(Math.abs(step(.008) - .008) < 1e-9);
        const lead = a.tailTime - a.context.currentTime;
        assert(lead >= .18 && lead <= .22, `unexpected queue lead: ${lead}`);
    }
    assert.equal(a.underruns, 2);
    assert.equal(a.droppedSamples, 0);
});

test('a full queue drops only the excess samples, not the next buffer', () => {
    const a = output();
    for (let i = 0; i < 8; i++) buffer(a);
    for (let i = 0; i < 6; i++) a.tick();
    assert.equal(a.droppedSamples, 6);
    a.context.currentTime = 0.11;
    a.drain();
    buffer(a);
    assert.equal(a.droppedSamples, 6);
    assert.equal(a.context.starts.length, 9);
});

test('late first device callback still has the full music lead', () => {
    const a = new Audio({hz: 44100, outx: 128}, 8, true);
    a.elapsed(0, true);
    a.context.state = 'running';
    a.context.currentTime = .18;
    assert.equal(a.elapsed(3, true), 0);
    a.context.currentTime += .02;
    a.elapsed(3.02, true);
    buffer(a);
    assert(Math.abs(a.tailTime - a.context.currentTime - .2) < 1e-9);
    assert.equal(a.underruns, 0);
});

test('resuming with queued audio preserves its timeline', () => {
    const a = output();
    a.context.state = 'running';
    a.elapsed(0, true);
    buffer(a);
    a.context.state = 'suspended';
    a.elapsed(1, true);
    a.context.state = 'running';
    a.elapsed(2, true);
    buffer(a);
    assert.deepEqual(a.context.starts, [.08, .1]);
});

test('restart replaces a suspended device without resetting the running GT1', async () => {
    const cpu = {hz: 44100, outx: 128};
    const a = new Audio(cpu, 8, true);
    const previous = a.context;
    previous.state = 'suspended';
    a.volume = .5;
    buffer(a);
    a.tick();
    await a.restart();
    assert.equal(previous.state, 'closed');
    assert.equal(a.context.state, 'running');
    assert.equal(a.cpu, cpu);
    assert.equal(a.volume, .5);
    assert.equal(a.music, true);
    assert.equal(a.sampleIndex, 0);
    assert.equal(a.scheduled, 0);
    a.elapsed(10, true);
    cpu.outx = 192;
    buffer(a);
    assert(a.peak > .2);
    assert.deepEqual(a.context.starts, [0, .2]);
});

test('ten minutes of fighting audio with 8 ms callbacks and periodic 28 ms stalls', () => {
    for (const rate of [44100, 48000]) {
        FakeContext.prototype.sampleRate = rate;
        const audio = new Audio({hz: rate, outx: 128}, 8, false, true);
        audio.context.state = 'running';
        audio.elapsed(0, true);
        let samples = 0;
        for (let i = 0, ms = 0; ms < 600000; i++) {
            ms = Math.min(600000, ms + (i % 31 === 0 ? 28 : 8));
            audio.context.currentTime = ms / 1000;
            samples += rate * audio.elapsed(ms / 1000, true);
            while (samples >= 1) { audio.tick(); samples--; }
        }
        assert.equal(audio.underruns, 0);
        assert.equal(audio.droppedSamples, 0);
        const starts = audio.context.starts;
        assert(starts.length >= 59999);
        for (let i = 1; i < starts.length; i++)
            assert(Math.abs(starts[i] - starts[i - 1] - .01) < 1e-9);
        delete FakeContext.prototype.sampleRate;
    }
});
