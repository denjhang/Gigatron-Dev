import { attachLibrary, category } from './library.js';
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
    let rom = params.get('rom') || romUrl;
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

    const fileName = source => typeof source === 'string' ? source : source?.name;
    const localName = source => typeof source === 'string' ? source : null;
    const audio = new Audio(cpu, audiobits, category({name: gt1}) === '音乐');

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
    const monitor = attachMonitor(cpu, vga, loader, () => fileName(gt1), audio);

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

    function loadGt1(file) {
        gt1 = file;
        selectProgram(category(file));
    }

    function loadRom(file) {
        rom = file;
        selectProgram();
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
        if (!runSilent()) vga.ctx.putImageData(vga.imageData, 0, 0);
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

    // Run an explicitly selected ROM even if the browser suspends audio.
    const runSilent = () => !!gt1 || params.has('rom') || typeof rom !== 'string';

    /** start the simulation loop */
    function startRunLoop() {
        gamepad.start();
        audio.elapsed(performance.now() / 1000, runSilent());
        timer = setInterval(() => {
            cycles += cpu.hz * audio.elapsed(performance.now() / 1000, runSilent());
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
            monitor.update(executed);
            if (loader.replayRequested?.()) startProgram(false, true);
            blinkenLights.tick(); // don't need realtime update
            gamepad.tick();
        }, 8); // Keep GT1 render batches shorter than a 60 Hz refresh.
 
        // Chrome suspends the AudioContext on reload
        // and doesn't allow it to be resumed unless there
        // is user interaction
        if (audio.context.state === 'suspended') {
            vga.ctx.fillStyle = 'white';
            vga.ctx.textAlign = 'center';
            vga.ctx.textBaseline = 'middle';
            vga.ctx.font = '4em sans-serif';
            if (!runSilent()) vga.ctx.fillText('Click to start', 320, 240);
        }
    }

    // Only poll after a completed load. A manual GT1/ROM takes precedence.
    let revision = 0, generation = 0, poll, loading, readyRom = null;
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

    // Switching ROMs boots the same program from reset so it probes this image.
    function startProgram(reboot = false, replay = false) {
        if (localName(gt1) && !/^[a-z0-9_][a-z0-9_.-]*\.gt1$/i.test(gt1)) {
            showError($('<p>').text('Expected a local .gt1 filename.'));
            return;
        }
        stopProgramLoad();
        gamepad.stop();
        gamepad.pressed = 0;
        spi.stop();
        const target = rom;
        const name = fileName(gt1);
        const booting = reboot || readyRom !== target;
        if (booting) readyRom = null;
        if (gt1) vga.beginLoad();
        const startup = loader.start(booting ? target : null, localName(gt1) ? './' + gt1 : gt1, replay);
        loading = startup.pipe(finalize(() => {
            vga.endLoad();
            gamepad.start();
            spi.start();
        })).subscribe({
            complete: () => {
                readyRom = target;
                const watching = watch && loader.gt1Tag;
                const title = [name, fileName(target), 'Gigatron 128K'].filter(Boolean);
                if (watching) title.push('#' + (++revision));
                document.title = title.join(' · ');
                highlight(localName(gt1), localName(target));
                if (watching) poll = setTimeout(checkBuild, 1000, generation);
            },
            error: error => {
                const failed = [fileName(target), name].filter(Boolean).join(' + ');
                const message = `Could not load ${failed} (${error.message})`;
                highlight(null, localName(readyRom), message);
                showError($('<p>').text(message));
            },
        });
    }

    function selectProgram(kind) {
        revision = 0;
        watch = !!localName(gt1) && params.get('watch') === '1';
        if (kind) audio.music = kind === '音乐';
        audio.debt = 0;
        for (const [key, source] of [['rom', rom], ['gt1', gt1]]) {
            if (localName(source)) params.set(key, source);
            else params.delete(key);
        }
        history.replaceState(null, '', location.pathname + (params.size ? '?' + params : '') + location.hash);
        startProgram(!kind);
    }

    const highlight = attachLibrary(gt1, rom, item => {
        const bar = document.getElementById('rom-bar');
        if (bar.getBoundingClientRect().top < 0) bar.scrollIntoView({block: 'start'});
        if (item.kind === 'ROM') loadRom(item.name);
        else {
            gt1 = item.name;
            selectProgram(item.kind);
        }
    });
    startRunLoop();
    startProgram();
});
