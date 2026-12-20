export const BUTTON_A = 0x80;
export const BUTTON_B = 0x40;
export const BUTTON_SELECT = 0x20;
export const BUTTON_START = 0x10;
export const BUTTON_UP = 0x08;
export const BUTTON_DOWN = 0x04;
export const BUTTON_LEFT = 0x02;
export const BUTTON_RIGHT = 0x01;

/** map from controller button name to inReg bit */
const buttonMap = {
    a: BUTTON_A,
    b: BUTTON_B,
    select: BUTTON_SELECT,
    start: BUTTON_START,
    up: BUTTON_UP,
    down: BUTTON_DOWN,
    left: BUTTON_LEFT,
    right: BUTTON_RIGHT,
};

const axisThreshold = 0.5;

/** map from standard gamepad button index to inReg bit */
const gamepadButtonMap = {
    0: buttonMap.a,
    1: buttonMap.b,
    6: buttonMap.b,
    7: buttonMap.a,
    8: buttonMap.select,
    9: buttonMap.start,
    12: buttonMap.up,
    13: buttonMap.down,
    14: buttonMap.left,
    15: buttonMap.right,
};

/** map from standard gamepad axis index to negative and positive inReg bits */
const gamepadAxisMap = {
    0: [buttonMap.left, buttonMap.right],
    1: [buttonMap.up, buttonMap.down],
};

/** Gamepad device */
export class Gamepad {
    /** Create a Gamepad
     * @param {Gigatron} cpu - The cpu to control
     * @param {Object.<string,string[]>} keys - Map from controller button
     *  name to list of keys
     */
    constructor(cpu, keys) {
        this.cpu = cpu;
        this.enabled = false;
        this.pressed = 0;
        this.tapCycles = 0;
        this.taps = new Map();
        this.keyMap = {};

        /* build map from keyboard key to controller button name */
        for (let button of Object.keys(keys)) {
            for (let key of keys[button]) {
                this.keyMap[key] = buttonMap[button];
            }
        }

        /* build map of ASCII codes that the Gigatron understands as well */
        this.asciiMap = {
            'Tab': 9,
            'Enter': 10,
            'Escape': 27,
            'Esc': 27,
            'Delete': 127,
            'Backspace': 127,
        };
        for (let ascii=32; ascii<127; ascii++) {
            this.asciiMap[String.fromCharCode(ascii)] = ascii;
        }
        for (let fnKey=1; fnKey<=12; fnKey++) {
          this.asciiMap['F' + fnKey] = 0xc0 + fnKey;
        }

        this.onDown = event => {
            const bit = this.keyMap[event.key];
            if (bit) {
                // A repeat delivered after focus returns is not a fresh press.
                if (!event.repeat) {
                    this.pressed |= bit;
                    if (this.enabled && this.tapCycles) {
                        // A fast tap can begin and end between two browser
                        // callbacks. Keep it through one ROM input sample.
                        this.cpu.inReg &= ~bit;
                        this.taps.set(bit, this.tapCycles);
                    }
                }
                event.preventDefault();
                return;
            }
            let ascii = this.asciiMap[event.key];
            if (ascii) {
                if (event.ctrlKey) {
                    if (ascii === 63) ascii = 127;
                    else if (ascii === 32) ascii = 0;
                    else ascii &= 31;
                }
                this.pressed = ascii ^ 0xff;
                event.preventDefault();
            }
        };
        this.onUp = event => {
            const bit = this.keyMap[event.key];
            if (bit) this.pressed &= ~bit;
            else this.pressed = 0;
        };
        this.release = () => {
            this.pressed = 0;
            this.taps.clear();
            if (this.enabled) this.cpu.inReg = 0xff;
        };
        this.onVisibility = () => {
            if (document.hidden) this.release();
        };
    }

    /** start handling key events */
    start() {
        if (this.enabled) return;
        // The library may stop key events after focus moves to its search
        // field. Observe releases in capture, but let it consume keydowns.
        document.addEventListener('keydown', this.onDown);
        document.addEventListener('keyup', this.onUp, true);
        document.addEventListener('visibilitychange', this.onVisibility);
        window.addEventListener('blur', this.release);
        window.addEventListener('pagehide', this.release);
        this.enabled = true;
    }

    /** stop handling key events */
    stop() {
        this.release();
        document.removeEventListener('keydown', this.onDown);
        document.removeEventListener('keyup', this.onUp, true);
        document.removeEventListener('visibilitychange', this.onVisibility);
        window.removeEventListener('blur', this.release);
        window.removeEventListener('pagehide', this.release);
        this.enabled = false;
    }

    /** check gamepads */
    tick(elapsedCycles = 0) {
        let pressed = this.pressed;
        if (this.taps.size) {
            for (const [bit, remaining] of this.taps) {
                if (elapsedCycles >= remaining) this.taps.delete(bit);
                else {
                    this.taps.set(bit, remaining - elapsedCycles);
                    pressed |= bit;
                }
            }
        }

        if (navigator.getGamepads) {
            let gamepads = navigator.getGamepads();
            for (let gamepad of gamepads) {
                if (gamepad) {
                    // check the axes
                    for (let axisIndex of Object.keys(gamepadAxisMap)) {
                        let axis = gamepad.axes[axisIndex];
                        let bits = gamepadAxisMap[axisIndex];
                        if (axis < -axisThreshold) {
                            pressed |= bits[0];
                        } else if (axis > axisThreshold) {
                            pressed |= bits[1];
                        }
                    }

                    // check the buttons
                    for (let buttonIndex of Object.keys(gamepadButtonMap)) {
                        let bit = gamepadButtonMap[buttonIndex];
                        if (gamepad.buttons[buttonIndex].pressed) {
                            pressed |= bit;
                        }
                    }
                }
            }
        }

        if (this.enabled) {
            this.cpu.inReg = pressed ^ 0xff; // active low
        }
    }
}
