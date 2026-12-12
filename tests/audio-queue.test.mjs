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
