/* This version of the loader resets the Gigatron,
   intercepts the SYS_Exec that starts the main menu,
   and patches the memory with the Gt1 file instead.  */

import { findSysExec, loadGt1 } from './gt1.js';

const {Observable, Subject, concat, defer, EMPTY, forkJoin, of} = rxjs;
const {concatMap} = rxjs.operators;
const {fromFetch} = rxjs.fetch;


/** Loader */
export class Loader {
    /** Create a new Loader
     * @param {Gigatron} cpu
     */
    constructor(cpu) {
        this.cpu = cpu;
        this.sysexec = new Subject();
        this.sysexecaddr = -1;
    }

    readImage(source, kind) {
        if (!source) return of(null);
        if (typeof source !== 'string') return this.readFile(source);
        return fromFetch(source, {
            cache: 'no-store',
            selector: response => {
                if (!response.ok) throw new Error(`${source} (HTTP ${response.status})`);
                if (kind === 'GT1') this.gt1Tag = response.headers.get('ETag');
                return response.arrayBuffer();
            },
        });
    }

    // Fetch both images before changing CPU state. Unsubscribing cancels
    // an obsolete selection. The current ROM is reused on GT1-only loads.
    start(rom, program, replay = false) {
        const cached = replay ? this.replayImage : null;
        this.replayImage = this.replayRequested = null;
        if (!cached) this.gt1Tag = null;
        return forkJoin([this.readImage(rom, 'ROM'), cached ? of(cached) : this.readImage(program, 'GT1')]).pipe(
            concatMap(([image, binary]) => {
                if (image) {
                    const data = new DataView(image);
                    if (data.byteLength !== this.cpu.rom.byteLength)
                        throw new Error('Expected a 128 KiB ROM');
                    const name = typeof rom === 'string' ?
                        new URL(rom, document.baseURI).pathname.split('/').pop() : rom.name;
                    for (let i = 0; i < this.cpu.rom.length; i++)
                        this.cpu.rom[i] = data.getUint16(i * 2);
                    this.onRom?.(data, name);
                }
                this.sysexecaddr = findSysExec(this.cpu);
                this.cpu.reset();
                return concat(
                    this.atSysExec(), // Reset
                    this.atSysExec(), // Main
                    defer(() => {
                        if (binary) this.loadGt1(new DataView(binary));
                        return EMPTY;
                    }),
                );
            }),
        );
    }

    /** read a file
     * @param {File} file
     * @return {Observable}
     */
    readFile(file) {
        return Observable.create((observer) => {
            let reader = new FileReader();
            reader.onload = (event) => {
                observer.next(reader.result);
                observer.complete();
            };
            reader.onerror = (event) => {
                observer.error(new Error('FileReader error'));
            };
            reader.readAsArrayBuffer(file);
            return () => { if (reader.readyState === FileReader.LOADING) reader.abort(); };
        });
    }

    /** load gt1 file in memory
     * @param (DataView) data
     */

    loadGt1(data) {
        const layout = loadGt1(this.cpu, data, {allowReplay: true});
        this.replayRequested = layout.replayRequested;
        this.replayImage = layout.replayRequested ? data.buffer : null;
        this.onProgram?.(layout, data);
    }

    /** wait for call to SYS_Exec or sys_Exec */
    atSysExec() {
        return Observable.create((observer) => {
            return this.sysexec.subscribe(() => observer.complete());
        });
    }

    /** advance one tick */
    tick() {
        if (this.cpu.pc == 0xaf || this.cpu.nextpc == this.sysexecaddr) {
            this.sysexec.next(this.cpu.pc);
        }
    }
}
