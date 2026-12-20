const SAMPLES_PER_SECOND = 44100;

var AudioContext = window.AudioContext || window.webkitAudioContext;

/** Audio output */
export class Audio {
    /**
     * Create an Audio.
     * @param {Gigatron} cpu - The CPU
     */
    constructor(cpu, audiobits, music = false, lowLatency = false) {
        this.cpu = cpu;
        this.lowLatency = lowLatency && !music;
        let context = this.context = this.lowLatency ?
            new AudioContext({latencyHint: 'interactive'}) : new AudioContext();

        this.peak = 0;
        this.mute = false;
        this.volume = 0.33;
        this.cycle = 0;
        this.bias = 0;
        this.alpha = 0.99;
        this.underruns = 0;
        this.droppedSamples = 0;
        this.maxInterval = 0;
        this.debt = 0;
        this.audiobits = audiobits;

        // Schedule at the device rate so adjacent chunks need no independent
        // 44.1 -> 48 kHz resampling at their boundaries.
        this.rate = context.sampleRate || SAMPLES_PER_SECOND;
        this.lastTime = null;
        this.running = false;
        this.configure(music, lowLatency);
    }

    // Library selection can switch between games and music without a
    // page reload. Keep the active device and its user-granted playback.
    configure(music, lowLatency = false) {
        lowLatency = lowLatency && !music;
        if (this.music === music && this.lowLatency === lowLatency) return;
        this.music = music;
        this.lowLatency = lowLatency;
        this.debt = 0;
        this.scheduled = 0;
        this.full = false;
        // The GT1 loop feeds us every 8 ms. Short chunks leave a 40 ms
        // lead for fighting games without changing the music player.
        let numSamples = Math.round(this.rate / (this.lowLatency ? 100 : 50));
        this.buffers = [];
        for (let i = 0; i < (music ? 20 : 8); i++) {
            let buffer = this.context.createBuffer(1,
                numSamples,
                this.rate);
            this.buffers.push(buffer);
        }
        const duration = this.buffers[0].duration;
        this.headBufferIndex = 0;
        this.tailBufferIndex = 0;
        const start = this.context.currentTime + (music ? 10 : 4) * duration;
        this.headTime = this.tailTime = Math.max(this.tailTime || 0, start);
        this.channelData = this.buffers[0].getChannelData(0);
        this.sampleIndex = 0;
    }

    // Keep the same object for the monitor and CPU loop. A new device can
    // have a different sample rate, so recreate the entire buffer pool.
    restart() {
        const previous = this.context;
        const next = new Audio(this.cpu, this.audiobits, this.music, this.lowLatency);
        next.volume = this.volume;
        next.mute = this.mute;
        Object.assign(this, next);
        if (previous.state !== 'closed') previous.close().catch(console.warn);
        const source = this.context.createBufferSource();
        source.buffer = this.context.createBuffer(1, 1, this.rate);
        source.connect(this.context.destination);
        source.start(0);
        return this.context.resume();
    }

    /** drain completed head buffers */
    drain() {
        let currentTime = this.context.currentTime;
        let headTime = this.headTime;
        let headBufferIndex = this.headBufferIndex;
        let scheduled = this.scheduled;
        let numBuffers = this.buffers.length;
        while (scheduled > 0 && headTime < currentTime) {
            headBufferIndex = headBufferIndex + 1;
	    if (headBufferIndex >= numBuffers)
		headBufferIndex = 0;
            headTime += this.buffers[headBufferIndex].duration;
            scheduled--;
        }
        this.headTime = headTime;
	this.headBufferIndex = headBufferIndex;
        this.scheduled = scheduled;
        this.full = scheduled == numBuffers;
	return currentTime;
    }

    // Advance the producer from the clock that actually consumes its samples.
    // Before the first gesture a GT1 can still run silently on the wall clock.
    elapsed(wallTime, runSilent) {
        const deviceTime = this.drain();
        const running = this.context.state === 'running';
        // The context clock can already be well into its first 200 ms
        // when the renderer first observes it running. Anchor an empty
        // queue here, but leave scheduled sources alone on a short resume.
        if (running && !this.running && !this.scheduled) {
            this.headTime = this.tailTime = deviceTime +
                (this.music ? 10 : 4) * this.buffers[0].duration;
            this.headBufferIndex = this.tailBufferIndex;
            this.sampleIndex = 0;
            this.bias = this.cpu.outx / 128;
        }
        const now = running || !runSilent ? deviceTime : wallTime;
        const delta = this.lastTime === null || running !== this.running ? 0 : now - this.lastTime;
        this.lastTime = now;
        this.running = running;
        let seconds = Math.min(Math.max(delta, 0), 0.1);
        if (running) {
            this.maxInterval = Math.max(this.maxInterval, delta);
            const free = (this.buffers.length - this.scheduled) * this.channelData.length - this.sampleIndex;
            if (this.music) {
                // Recover a delayed callback over several short batches. Truncating
                // every gap to 100 ms slowly drains even a full queue. Never try
                // to simulate an entire extended tab suspension on resume.
                this.debt = Math.min(0.3, this.debt + Math.max(0, delta));
                seconds = Math.min(this.debt, 0.04, free / this.rate);
                this.debt -= seconds;
            } else seconds = Math.min(seconds, free / this.rate);
        } else this.debt = 0;
        return seconds;
    }

    /** flush current tail buffer */
    _flushChannelData() {
        let currentTime = this.drain();
        let context = this.context;
        let tailBufferIndex = this.tailBufferIndex;
        let buffer = this.buffers[tailBufferIndex];
        let scheduled = this.scheduled;
        let numBuffers = this.buffers.length;

        /* if the tail can't keep ahead of realtime, jump it to now */
        if (this.tailTime < currentTime) {
            this.underruns++;
            // The new lead replaces the lost queue. Replaying the old time
            // debt as well would run the CPU ahead and double input latency.
            this.debt = 0;
            this.headTime = this.tailTime = currentTime + (this.music ? 8 : this.lowLatency ? 5 : 3) * buffer.duration;
            this.headBufferIndex = tailBufferIndex;
            scheduled = 0;
        }
        this.peak = 0;
        if (!this.mute) {
            for (const value of this.channelData) this.peak = Math.max(this.peak, Math.abs(value));
            let source = context.createBufferSource();
            source.buffer = buffer;
            source.connect(context.destination);
            source.start(this.tailTime);
        }
        scheduled++;
        this.tailTime += buffer.duration;
        tailBufferIndex = tailBufferIndex + 1;
	if (tailBufferIndex >= numBuffers)
            tailBufferIndex = 0;
        this.channelData = this.buffers[tailBufferIndex].getChannelData(0);
        this.tailBufferIndex = tailBufferIndex;
        this.scheduled = scheduled;
        this.full = scheduled == numBuffers;
	/* if (this.full) console.log('full'); */
        this.sampleIndex = 0;
    }

    /** advance simulation by one tick */
    tick() {
        this.cycle += this.rate;
        if (this.cycle >= this.cpu.hz) {
            this.cycle -= this.cpu.hz;
            if (this.full) {
                this.droppedSamples++;
                return;
            }
            const shift = this.audiobits >= 8 ? 0 : this.audiobits >= 6 ? 2 : 4;
            const sample = (this.cpu.outx >> shift) / (128 >> shift);
            this.bias = this.alpha * this.bias + (1 - this.alpha) * sample;
            this.channelData[this.sampleIndex++] = (sample - this.bias) * this.volume;
            if (this.sampleIndex === this.channelData.length) this._flushChannelData();
        }
    }
}
