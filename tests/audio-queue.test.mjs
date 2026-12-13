import test from 'node:test';
import assert from 'node:assert/strict';

// Exercise the Web Audio scheduler with a deterministic clock, no sound device.
class FakeContext {
    currentTime = 0;
    starts = [];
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

function buffer(audio) {
    for (let i = 0; i < 882; i++) audio.tick();
}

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
