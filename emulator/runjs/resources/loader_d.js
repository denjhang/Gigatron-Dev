/* This version of the loader resets the Gigatron,
   intercepts the SYS_Exec that starts the main menu,
   and patches the memory with the Gt1 file instead.  */

import { findSysExec, loadGt1 } from './gt1.js';

const {
    Observable,
    Subject,
    concat,
    defer,
    range,
    EMPTY,
} = rxjs;

const {
    concatMap,
    concatAll,
} = rxjs.operators;

const {
    fromFetch
} = rxjs.fetch;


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

    /** Find alternate exec address (sys_Exec vs SYS_Exec_88)
     */

    findsysexec() {
        this.sysexecaddr = findSysExec(this.cpu);
    }
    
    /* loading gt1 files */
    loadSub(obs) {
        this.findsysexec();
        return obs.pipe(
            concatMap((buffer) => {
                let data = new DataView(buffer);
                return concat(
                    defer(() => {
                        this.cpu.reset();
                        return this.atSysExec()  /* exec Reset */
                    }),
                    this.atSysExec(),            /* exec Main  */
                    defer(() => {
                        this.loadGt1(data);
                        return EMPTY;
                    }) );
            }) );
    }
    /** load a gt1 file
     * @param {File} file
     * @return {Observable}
     */
    load(file) {
        return this.loadSub(this.readFile(file));
    }
    /** load a gt1 url
     * @param {String} url
     * @return {Observable}
     */
    loadUrl(url) {
        return this.loadSub(fromFetch(url, {
            cache: 'no-store',
            selector: response => {
                if (!response.ok) throw new Error(`GT1: HTTP ${response.status}`);
                this.gt1Tag = response.headers.get('ETag');
                return response.arrayBuffer();
            },
        }));
    }

    /* loading rom files */
    loadRomSub(obs) {
        return obs.pipe(
            concatMap((buffer) => {
                let data = new DataView(buffer);
                for(let i = 0; i < 65536; i++) {
                    this.cpu.rom[i] = data.getUint16(i * 2);
                }
                this.onRom?.(data);
                this.findsysexec();
                return concat(
                    defer(() => {
                        this.cpu.reset();
                        return this.atSysExec()  /* exec Reset */
                    }),
                    this.atSysExec(),            /* exec Main  */
                    EMPTY ) })
        );
    }
    /** load a rom file
     * @paran {File} file
     * @return {Observable}
     */
    loadRom(file) {
        return this.loadRomSub(this.readFile(file));
    }
    /** load a rom url
     * @paran {String} url
     * @return {Observable}
     */
    loadRomUrl(url) {
        return this.loadRomSub(fromFetch(url, {
            selector: response => response.arrayBuffer()
        }));
    }

    
    /** read a file returning a Promise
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
        });
    }

    /** load gt1 file in memory
     * @param (DataView) data
     */

    loadGt1(data) {
        const layout = loadGt1(this.cpu, data);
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
