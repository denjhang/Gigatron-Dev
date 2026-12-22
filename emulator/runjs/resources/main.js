import { alesteHost } from './aleste.js';
import { attachLibrary } from './library.js';
import { attachMonitor } from './monitor.js';
import {
    Vga,
} from './vga.js';
import {
    BlinkenLights,
} from './blinkenlights.js';
import {
    Gigatron,
} from './gigatron.js';
import {
    Gamepad,
} from './gamepad.js';
import {
    Audio,
} from './audio.js';
import {
    Loader,
} from './loader_d.js';
import {
    Spi,
} from './spi.js';

const {
    finalize,
} = rxjs.operators;

const HZ = 6250000;
const romUrl = 'gigatron.rom';

$(function() {
    $('[data-toggle="tooltip"]').tooltip();

    let muteButton = $('#mute');
    let unmuteButton = $('#unmute');
    let volumeSlider = $('#volume-slider');
    let vgaCanvas = $('#vga-canvas');
    let loadFileInput = $('#load-file-input');
    let vhdLabel = $('#vhd-label');
    let mountButton = $('#mount');
    let unmountButton = $('#unmount');    

    /** Trigger a keydown/keyup event in response to a mousedown/mouseup event
     * @param {JQuery} $button
     * @param {string} key
     */
    function bindKeyToButton($button, key) {
        $button
            .on('mousedown', (event) => {
                event.preventDefault();
                document.dispatchEvent(new KeyboardEvent('keydown', {
                    'key': key,
                }));
                $button.addClass('pressed');
            })
            .on('mouseenter', (event) => {
                event.preventDefault();
                if (event.originalEvent.buttons & 1) {
                    document.dispatchEvent(new KeyboardEvent('keydown', {
                        'key': key,
                    }));
                    $button.addClass('pressed');
                }
            })
            .on('mouseup mouseleave', (event) => {
                event.preventDefault();
                document.dispatchEvent(new KeyboardEvent('keyup', {
                    'key': key,
                }));
                $button.removeClass('pressed');
            });
    }

    bindKeyToButton($('.gamepad-btn-a'), 'Delete');
    bindKeyToButton($('.gamepad-btn-b'), 'Insert');
    bindKeyToButton($('.gamepad-btn-start'), 'PageUp');
    bindKeyToButton($('.gamepad-btn-select'), 'PageDown');
    bindKeyToButton($('.gamepad-btn-up'), 'ArrowUp');
    bindKeyToButton($('.gamepad-btn-down'), 'ArrowDown');
    bindKeyToButton($('.gamepad-btn-left'), 'ArrowLeft');
    bindKeyToButton($('.gamepad-btn-right'), 'ArrowRight');

    // jQuery targets of current touches indexed by touch identifier
    let $touchTargets = {};

    // Mouseup can land outside the SVG, or the window can lose focus
    // before the operating system sends a release. Clear the visual state
    // and forward releases through the same path as a normal mouseup.
    function releaseButtons() {
        $('.gamepad-btn.pressed').trigger('mouseup');
        $touchTargets = {};
    }
    window.addEventListener('blur', releaseButtons);
    window.addEventListener('pagehide', releaseButtons);
    document.addEventListener('visibilitychange', () => {
        if (document.hidden) releaseButtons();
    });
    window.addEventListener('mouseup', event => {
        if (event.button === 0 && !Object.keys($touchTargets).length) releaseButtons();
    });

    // track touches within the fc30 and map them to mouse events
    $('.gamepad')
        .on('touchstart', (event) => {
            event.preventDefault();
            for (let touch of event.changedTouches) {
                let $currTarget = $(document.elementFromPoint(
                        touch.clientX, touch.clientY))
                    .filter('.gamepad-btn');
                $touchTargets[touch.identifier] = $currTarget;
                $currTarget.trigger('mousedown');
                if ($currTarget.length > 0 && navigator.vibrate) {
                    navigator.vibrate(20);
                }
            }
        })
        .on('touchmove', (event) => {
            event.preventDefault();
            for (let touch of event.changedTouches) {
                let $prevTarget = $touchTargets[touch.identifier];
                let $currTarget = $(document.elementFromPoint(
                        touch.clientX, touch.clientY))
                    .filter('.gamepad-btn');
                if ($prevTarget && $prevTarget.get(0) != $currTarget.get(0)) {
                    $prevTarget.trigger('mouseup');
                    $touchTargets[touch.identifier] = $currTarget;
                    $currTarget.trigger('mousedown');
                    if ($currTarget.length > 0 && navigator.vibrate) {
                        navigator.vibrate(20);
                    }
                }
            }
        })
        .on('touchend touchcancel', (event) => {
            event.preventDefault();
            for (let touch of event.changedTouches) {
                let $prevTarget = $touchTargets[touch.identifier];
                $prevTarget?.trigger('mouseup');
                delete $touchTargets[touch.identifier];
            }
        });

    /** display the error modal with the given message
     * @param {JQuery} body
     */
    function showError(body) {
        $('#error-modal-body')
            .empty()
            .append(body);
        $('#error-modal').modal();
    }

    /** parameters */

    const params = new URLSearchParams(window.location.search);
    let audiobits = params && (params.get('audiobits')|0);
    let arg_rom = params && params.get('rom');
    let gt1 = params.get('gt1');
    let watch = gt1 && params.get('watch') === '1';
    audiobits=8
    /** construct */

    let cpu = new Gigatron({
        hz: HZ,
        romAddressWidth: 16,
        ramAddressWidth: 17,
    });

    let vga = new Vga(vgaCanvas.get(0), cpu, {
        horizontal: {
            frontPorch: 16,
            pulse: 96,
            backPorch: 48,
            visible: 640,
        },
        vertical: {
            frontPorch: 6,
            pulse: 8,
            backPorch: 27,
            visible: 480,
        },
    });

    let blinkenLights = new BlinkenLights(cpu);

    const isMusic = name => /^(?:(?:pt3|pator|comet|adventura)(?:-[0-9]+)?|[a-z]+-(?:[0-9]{4}|unknown)-[0-9]+|listen-[\w.-]+|music[\w.-]*|bwv[\w.-]+)[.]gt1$/i.test(name);
    const audio = new Audio(cpu, audiobits, isMusic(gt1));

    let gamepad = new Gamepad(cpu, {
        up: ['ArrowUp'],
        down: ['ArrowDown'],
        left: ['ArrowLeft'],
        right: ['ArrowRight'],
        select: ['PageDown'],
        start: ['PageUp'],
        a: ['Delete', 'Backspace', 'End'],
        b: ['Insert', 'Home'],
    });

    let loader = new Loader(cpu);
    let programName = gt1;
    const monitor = attachMonitor(cpu, vga, loader, () => programName, audio);

    const onProgram = loader.onProgram;
    let cartridge;
    loader.onProgram = (layout, data) => {
        cartridge?.dispose();
        cartridge = alesteHost(cpu, data);
        return onProgram(layout, data);
    };
    let spi = new Spi(cpu, 0);
    if (params.get('sd') === '0') {
        spi.vhdmounted = false;
        spi.setvhdlabel();
    } else {
        spi.loadvhdurl('./sd.vhd');
    }

    muteButton.click(function() {
        audio.mute = true;
        $([muteButton, unmuteButton]).toggleClass('d-none');
    });

    unmuteButton.click(function() {
        audio.mute = false;
        $([muteButton, unmuteButton]).toggleClass('d-none');
    });

    mountButton.click(function() {
        spi.vhdmounted = true;
        spi.setvhdlabel();
    });

    unmountButton.click(function() {
        spi.vhdmounted = false;
        spi.setvhdlabel();
    });

    
    volumeSlider.val(100 * audio.volume);
    volumeSlider.on('input', function(event) {
        let target = event.target;
        target.labels[0].textContent = target.value + '%';
        audio.volume = target.value / 100;
    });
    volumeSlider.trigger('input');

    /** load a GT1 file
     * @param {File} file
     */
    function loadGt1(file) {
        stopProgramLoad();
        watch = false;
        highlight(null);
        programName = file.name;
        audio.music = isMusic(file.name);
        document.title = `${file.name} · Gigatron 128K`;
        gamepad.stop();
        spi.stop();
        loading = loader.load(file)
            .pipe(finalize(() => {
                gamepad.start();
                spi.start();
            }))
            .subscribe({
                error: (error) => showError($(`\
                <p>\
                    Could not load GT1 from <code>${file.name}</code>\
                </p>\
                <hr>\
                <p class="alert alert-danger">\
                    <span class="oi oi-warning"></span> ${error.message}\
                </p>`)),
            });
    }

    function loadRom(file) {
        stopProgramLoad();
        watch = false;
        highlight(null);
        cartridge?.dispose();
        cartridge = null;
        programName = null;
        document.title = 'Gigatron 128K';
        gamepad.stop();
        spi.stop();
        loading = loader.loadRom(file)
            .pipe(finalize(() => {
                gamepad.start();
                spi.start();
            }))
            .subscribe({
                error: (error) => showError($(`\
                <p>\
                    Could not load ROM from <code>${file.name}</code>\
                </p>\
                <hr>\
                <p class="alert alert-danger">\
                    <span class="oi oi-warning"></span> ${error.message}\
                </p>`)),
            });
    }        
    
    function setVhdLabel() {
        if (spi.vhdmounted) {
            vhdLabel.text(spi.vhdname);
            mountButton.addClass('d-none');
            unmountButton.removeClass('d-none');
        } else {
            vhdLabel.text('no disk');
            mountButton.removeClass('d-none');
            unmountButton.addClass('d-none');
        }
    }

    loadFileInput
        .on('click', (event) => {
            loadFileInput.closest('form').get(0).reset();
        })
        .on('change', (event) => {
            let target = event.target;
            if (target.files.length != 0) {
                let file = target.files[0];
                let name = file.name.toLowerCase()
                if (name.endsWith('.rom')) {
                    loadRom(file)
                } else if (name.endsWith('.vhd')) {
                    spi.loadvhdfile(file);
                    setVhdLabel();
                } else {
                    loadGt1(file);
                }
            }
        });
    
    $(document)
        .on('dragenter', (event) => {
            event.preventDefault();
            event.stopPropagation();
            let dataTransfer = event.originalEvent.dataTransfer;
            dataTransfer.dropEffect = 'link';
        })
        .on('dragover', (event) => {
            event.preventDefault();
            event.stopPropagation();
        })
        .on('drop', (event) => {
            let dataTransfer = event.originalEvent.dataTransfer;
            if (dataTransfer) {
                let files = dataTransfer.files;
                if (files.length != 0) {
                    event.preventDefault();
                    event.stopPropagation();
                    let file = files[0];
                    let name = file.name.toLowerCase()
                    if (name.endsWith('.rom')) {
                        loadRom(file);
                    } else if (name.endsWith('.vhd')) {
                        spi.loadvhdfile(file);
                        setVhdLabel();
                    } else {
                        loadGt1(file);
                    }
                }
            }
        });

    let timer = 0;
    let cycles = 0.0;

    /** stop the simulation loop */
    function stopRunLoop() { // eslint-disable-line
        clearTimeout(timer);
        gamepad.stop();
    }

    const restart = document.getElementById('audio-restart');
    const status = document.getElementById('audio-status');
    let audioError = '', attempts = 0, activated = false;
    function showAudio() {
        const ctx = audio.context;
        const live = ctx.state === 'running';
        restart.textContent = live ? '重启音频' : '启用声音';
        const level = audio.peak ? Math.round(20 * Math.log10(audio.peak)) + ' dBFS' : '静音';
        status.textContent = audioError || (live ?
            `${audio.rate} Hz · ${audio.mute ? '已静音' : level} · 缓冲 ${Math.max(0, Math.round((audio.tailTime - ctx.currentTime) * 1000))} ms` :
            `${ctx.state} · ${activated ? '等待音频设备' : '请手动点击启用声音'}`);
    }
    async function resumeAudio(event) {
        const reset = event.target === restart && event.type === 'click';
        if (!reset && (event.target === restart || audio.context.state === 'running')) return;
        if (!gt1) vga.ctx.putImageData(vga.imageData, 0, 0);
        const id = ++attempts;
        activated = !!navigator.userActivation?.isActive;
        audioError = '';
        try {
            if (reset) await audio.restart();
            else await audio.context.resume();
        } catch (error) {
            if (id === attempts) audioError = error.message;
        }
        showAudio();
    }
    document.addEventListener('click', resumeAudio, true);
    document.addEventListener('keydown', resumeAudio, true);
    setInterval(showAudio, 500);
    showAudio();

    /** start the simulation loop */
    function startRunLoop() {
        gamepad.start();
        audio.elapsed(performance.now() / 1000, !!gt1);
        timer = setInterval(() => {
            cycles += cpu.hz * audio.elapsed(performance.now() / 1000, !!gt1);
            const playAudio = audio.running;
            const sample = monitor.active();
            let executed = 0;
            while (cycles >= 1) {
                cycles--;
                if (sample && cpu.pc === 0x307) monitor.profile.fetch(cpu);
                executed++;
                cpu.tick();
                vga.tick();
                if (playAudio) audio.tick();
                spi.tick();
                loader.tick();
            }
            cartridge?.();
            monitor.update(executed);
            blinkenLights.tick(); // don't need realtime update
            gamepad.tick();
        }, gt1 ? 8 : 20); // Keep GT1 render batches shorter than a 60 Hz refresh.
 
        // Chrome suspends the AudioContext on reload
        // and doesn't allow it to be resumed unless there
        // is user interaction
        if (audio.context.state === 'suspended') {
            vga.ctx.fillStyle = 'white';
            vga.ctx.textAlign = 'center';
            vga.ctx.textBaseline = 'middle';
            vga.ctx.font = '4em sans-serif';
            if (!gt1) vga.ctx.fillText('Click to start', 320, 240);
        }
    }

    // Only poll after a completed load. A manual GT1/ROM takes precedence.
    let revision = 0, generation = 0, poll, loading, romReady = false;
    function stopProgramLoad() {
        generation++;
        clearTimeout(poll);
        loading?.unsubscribe();
    }
    async function checkBuild(id) {
        if (!watch || id !== generation) return;
        let changed = false;
        try {
            const res = await fetch('./' + gt1, { method: 'HEAD', cache: 'no-store' });
            const tag = res.headers.get('ETag');
            changed = res.ok && tag && tag !== loader.gt1Tag;
        } catch {
            // The local server may be restarting. Keep the current program running.
        }
        if (!watch || id !== generation) return;
        if (changed) startProgram();
        else poll = setTimeout(checkBuild, 1000, id);
    }

    /** Only the initial load needs the ROM; rebuilds just restart the GT1. */
    function startProgram(url) {
        if (gt1 && !/^[a-z0-9_][a-z0-9_.-]*\.gt1$/i.test(gt1)) {
            showError($('<p>').text('Expected a local .gt1 filename.'));
            return;
        }
        stopProgramLoad();
        gamepad.stop();
        gamepad.pressed = 0;
        spi.stop();
        // A quick selection can cancel the very first ROM request. In that
        // case finish booting before asking the loader to intercept Main.
        const boot = romReady ? rxjs.EMPTY : loader.loadRomUrl(url || arg_rom || romUrl)
            .pipe(rxjs.operators.tap({complete: () => { romReady = true; }}));
        const startup = gt1 ? rxjs.concat(boot, loader.loadUrl('./' + gt1)) : boot;
        loading = startup.pipe(finalize(() => {
            gamepad.start();
            spi.start();
        })).subscribe({
            complete: () => {
                if (!gt1) return;
                const watching = watch && loader.gt1Tag;
                document.title = `${gt1} · Gigatron 128K` + (watching ? ` · #${++revision}` : '');
                highlight(gt1);
                if (watching) poll = setTimeout(checkBuild, 1000, generation);
            },
            error: error => showError($('<p>').text(`Could not start ${gt1 || url}: ${error.message}`)),
        });
    }

    const highlight = attachLibrary(gt1, name => {
        if (!/^[a-z0-9_][a-z0-9_.-]*[.]gt1$/i.test(name)) return;
        gt1 = programName = name;
        watch = params.get('watch') === '1';
        revision = 0;
        audio.music = isMusic(name);
        audio.debt = 0;
        params.set('gt1', name);
        history.replaceState(null, '', '?' + params);
        startProgram();
    });
    startRunLoop();
    startProgram(arg_rom || romUrl);
});
