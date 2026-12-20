import test from 'node:test';
import assert from 'node:assert/strict';
import {Gamepad} from '../emulator/runjs/resources/gamepad.js';

// Model the library search field, which stops propagation at the target.
class KeyDocument extends EventTarget {
    capture = new EventTarget();
    addEventListener(type, fn, capture) {
        if (capture) this.capture.addEventListener(type, fn);
        else super.addEventListener(type, fn);
    }
    removeEventListener(type, fn, capture) {
        if (capture) this.capture.removeEventListener(type, fn);
        else super.removeEventListener(type, fn);
    }
    key(type, key, {sidebar = false, repeat = false} = {}) {
        const event = Object.assign(new Event(type, {cancelable: true}), {key, repeat});
        this.capture.dispatchEvent(event);
        if (!sidebar) this.dispatchEvent(event);
    }
}

function setup(t) {
    globalThis.document = new KeyDocument();
    globalThis.window = new EventTarget();
    const cpu = {inReg: 255};
    const pad = new Gamepad(cpu, {start: ['PageUp'], right: ['ArrowRight']});
    pad.start();
    t.after(() => {
        pad.stop();
        delete globalThis.document;
        delete globalThis.window;
    });
    return {pad, cpu};
}

test('a one-callback tap survives a serial poll and clears on blur', t => {
    const {pad, cpu} = setup(t);
    pad.tapCycles = 104200;
    document.key('keydown', 'PageUp');
    document.key('keyup', 'PageUp');
    assert.equal(cpu.inReg, 0xef);
    pad.tick(104199);
    assert.equal(cpu.inReg, 0xef);
    pad.tick(1);
    assert.equal(cpu.inReg, 255);
    document.key('keydown', 'ArrowRight');
    window.dispatchEvent(new Event('blur'));
    pad.tick(1);
    assert.equal(cpu.inReg, 255);
});

test('Start can be held for ROM reset, then released over the library', t => {
    const {pad, cpu} = setup(t);
    document.key('keydown', 'PageUp');
    for (let i = 0; i < 180; i++) {
        pad.tick();
        assert.equal(cpu.inReg, 0xef);
    }
    document.key('keydown', 'ArrowRight');
    document.key('keyup', 'PageUp', {sidebar: true});
    pad.tick();
    assert.equal(cpu.inReg, 0xfe);
    document.key('keyup', 'ArrowRight');
    document.key('keydown', 'PageUp', {sidebar: true});
    pad.tick();
    assert.equal(cpu.inReg, 255);
});

for (const reason of ['blur', 'pagehide', 'visibilitychange', 'stop']) {
    test('lost Start keyup on ' + reason + ' cannot latch or resume from repeat', t => {
        const {pad, cpu} = setup(t);
        document.key('keydown', 'PageUp');
        pad.tick();
        assert.equal(cpu.inReg, 0xef);
        if (reason === 'stop') {
            pad.stop();
            document.key('keydown', 'PageUp');
            pad.start();
        } else if (reason === 'visibilitychange') {
            document.hidden = true;
            document.dispatchEvent(new Event(reason));
            document.hidden = false;
        } else {
            window.dispatchEvent(new Event(reason));
        }
        assert.equal(cpu.inReg, 255);
        document.key('keydown', 'PageUp', {repeat: true});
        pad.tick();
        assert.equal(cpu.inReg, 255);
        document.key('keydown', 'PageUp');
        pad.tick();
        assert.equal(cpu.inReg, 0xef);
    });
}
