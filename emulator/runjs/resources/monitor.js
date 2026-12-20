import { Profile, FrameMeter, canProfile, digest, hex, memoryLayout, validMap, ROM_128K7S8, romVersion } from './profile.js';

const number = n => n.toLocaleString('en-US');
const byId = id => document.getElementById(id);
const text = (id, value) => { byId(id).textContent = value; };
const describe = f => `${f.module} · ${hex(f.address)} · ${f.name}`;

export function attachMonitor(cpu, vga, loader, programName, audio) {
    const profile = new Profile();
    const meter = new FrameMeter(performance.now());
    const panel = byId('scope');
    let selected = 2;
    let pendingRom = 0;
    let romHash = '', programHash = '', layout = {segments: []};
    let pages, source, generation = 0, tab = 'hot';
    let overlay;
    let metrics = {}, history = [];
    const pageButtons = Array.from({length: 256}, (_, i) => {
        const button = document.createElement('button');
        button.type = 'button';
        button.onclick = () => { selected = i; showPage(); };
        byId('pages').append(button);
        return button;
    });

    function showPage() {
        const page = pages[selected];
        for (const btn of pageButtons) btn.classList.remove('chosen');
        pageButtons[selected].classList.add('chosen');
        const base = selected * 256;
        const contents = page.fragments.map(f => `${hex(f.start)}–${hex(f.end - 1)}  ${f.kind}  ${f.name}`);
        text('page-info', `${hex(base)}–${hex(base + 255)} · 已载 ${page.loaded}/256 B\n` +
            (contents.join('\n') || '无链接片段记录（不代表可用）'));
    }

    function memory() {
        pages = memoryLayout(layout.segments, profile.fragments);
        const sum = k => number(pages.reduce((n, p) => n + p[k], 0));
        text('map-size', `载入 ${sum('loaded')} B` + (profile.fragments.length ?
            `  ·  代码 ${sum('CODE')}  数据 ${sum('DATA')}  BSS ${sum('BSS')}` : ''));
        for (const p of pages) {
            const button = pageButtons[p.page];
            button.title = `${hex(p.page * 256)} · ${p.loaded} B · ` + p.fragments.map(f => f.name).join(', ');
            button.className = p.CODE ? 'code' : p.DATA ? 'data' : p.BSS ? 'bss' : p.loaded ? 'loaded' : '';
            if (p.page >= 8 && p.page < 128) button.classList.add('video');
        }
        showPage();
    }

    function bars(id, items) {
        const rows = items.map(({name, title, ratio, value}) => {
            const row = document.createElement('div');
            row.className = 'rank';
            row.style.setProperty('--share', `${100 * ratio}%`);
            row.title = title;
            const label = document.createElement('span');
            label.textContent = name;
            const amount = document.createElement('b');
            amount.textContent = value;
            row.append(label, amount);
            return row;
        });
        byId(id).replaceChildren(...rows);
    }

    function render() {
        if (!panel.open) return;
        const supported = canProfile(romHash);
        text('map-state', supported ? source : romHash ? '其他 ROM · 仅显示视频与内存' :
            globalThis.crypto?.subtle ? '等待 ROM' : '无法校验 ROM · 取指关闭');
        text('fetch-count', `${number(profile.total)} 次取指`);
        if (tab === 'hot') {
            const {hot, paths} = profile.report(7);
            bars('hotspots', hot.map(f => ({name: f.name, title: describe(f) + ` · ${number(f.count)} 次`,
                value: (100 * f.count / profile.total).toFixed(1) + '%', ratio: f.count / profile.total})));
            bars('paths', paths.slice(0, 5).map(e => ({name: `${e.from.name} → ${e.to.name}`,
                title: `${describe(e.from)} → ${describe(e.to)}`, value: number(e.count), ratio: e.count / paths[0].count})));
            text('paths-caption', profile.truncated ? '跨区转移 · 已达记录上限' : '跨区转移 · 次数');
        } else if (tab === 'ram') {
            const bank = (cpu.bank ^ 0x8000) >> 15;
            text('banks', `高窗 B${bank}  ·  物理取指 ` + profile.bankHits.map((n, i) =>
                `B${i} ${profile.total ? (100 * n / profile.total).toFixed(1) : '0'}%`).join('  '));
        } else {
            for (let i = 1; i <= 4; i++) {
                const base = (i << 8) + 250;
                const key = cpu.ram[base + 2] + 256 * cpu.ram[base + 3];
                const row = byId('voice' + i);
                row.classList.toggle('active', !!(key && cpu.ram[0x2c]));
                row.textContent = `CH${i}   ${hex(key)}      ${String(cpu.ram[base]).padStart(3)}      ${cpu.ram[base + 1]}`;
            }
            text('timer', `soundTimer  ${cpu.ram[0x2c]}  ·  vIRQ  ${hex(cpu.ram[0x1f6] + 256 * cpu.ram[0x1f7])}`);
            const ahead = Math.max(0, Math.round((audio.tailTime - audio.context.currentTime) * 1000));
            text('audio-queue', audio.context.state !== 'running' ? '网页音频未启动 · 点击画面启用' :
                `网页缓冲 ${ahead} ms · 欠载 ${audio.underruns} 次 · 丢弃 ${audio.droppedSamples} 样本 · 最长间隔 ${Math.round(audio.maxInterval * 1000)} ms`);
        }
    }

    function clear() {
        generation++;
        overlay = undefined;
        layout = {segments: []};
        programHash = '';
        source = '地址模式';
        profile.setLayout([]);
        history = [];
        memory();
        render();
    }
    clear();
    loader.onRom = async (data, name) => {
        romHash = '';
        const id = ++pendingRom;
        const bar = byId('rom-bar');
        bar.dataset.kind = 'unknown';
        bar.title = name;
        text('rom-file', name);
        text('rom-version', romVersion(''));
        clear();
        if (!globalThis.crypto?.subtle) return;
        const hash = await digest(data);
        if (id !== pendingRom) return;
        romHash = hash;
        bar.dataset.kind = hash === ROM_128K7S8 ? 'stock' : canProfile(hash) ? 'lab' : 'unknown';
        bar.title = name + ' · SHA-256 ' + hash;
        text('rom-version', romVersion(hash));
        render();
    };
    loader.onProgram = async (info, data) => {
        clear();
        layout = info;
        memory();
        const id = generation;
        if (!globalThis.crypto?.subtle) return;
        const name = programName();
        const hash = await digest(data);
        if (generation !== id) return;
        programHash = hash;
        if (!name || !/^[a-z0-9_][a-z0-9_.-]*\.gt1$/i.test(name)) return;
        try {
            const response = await fetch(`./${name}.map.json`, {cache: 'no-store'});
            if (!response.ok) return;
            const map = await response.json();
            if (generation !== id) return;
            if (validMap(map, hash)) {
                profile.setLayout(map.fragments);
                source = 'GLCC · 指纹匹配';
                const match = map.overlayMatch;
                if (match && Number.isInteger(match.address) && match.address >= 0 &&
                    Array.isArray(match.data) && match.data.length >= 16 &&
                    match.address + match.data.length <= 65536 &&
                    validMap({sha256: hash, fragments: map.overlay}, hash)) {
                    overlay = { ...match, fragments: map.overlay };
                }
                memory();
            } else source = '映射不匹配 · 地址模式';
        } catch {
            // A GT1 can run without any debug files.
        }
        render();
    };

    for (const button of panel.querySelectorAll('[data-pane]')) {
        button.onclick = () => {
            tab = button.dataset.pane;
            for (const other of panel.querySelectorAll('[data-pane]')) {
                other.setAttribute('aria-pressed', other === button);
                byId('pane-' + other.dataset.pane).hidden = other !== button;
            }
            render();
        };
    }
    byId('freeze').onclick = () => {
        profile.enabled = !profile.enabled;
        profile.last = -1;
        text('freeze', profile.enabled ? '暂停采样' : '继续采样');
        render();
    };
    byId('clear-profile').onclick = () => { profile.reset(); render(); };
    byId('save-profile').onclick = () => {
        const report = {romHash, programHash, program: programName(), layout, metrics, history,
            fragments: profile.fragments, ...profile.report()};
        const link = document.createElement('a');
        link.href = URL.createObjectURL(new Blob([JSON.stringify(report)], {type: 'application/json'}));
        link.download = 'gigatron-profile.json';
        link.click();
        setTimeout(() => URL.revokeObjectURL(link.href), 1000);
    };
    panel.ontoggle = () => { profile.last = -1; render(); };
    vga.onFrame = pixels => meter.frame(pixels);
    return {
        active: () => panel.open && profile.enabled && canProfile(romHash),
        profile,
        update(cycles) {
            meter.cycles += cycles;
            const now = performance.now();
            if (now - meter.start < 500) return;
            // A banked program can replace its executable once after boot.
            // Drop the old samples when the replacement signature appears.
            if (overlay && overlay.data.every((v, i) => v === cpu.ram[overlay.address + i])) {
                profile.setLayout(overlay.fragments);
                source = 'GLCC · 已切换程序段';
                overlay = undefined;
                memory();
            }
            metrics = meter.read(now, cpu.hz);
            history.push(metrics);
            if (history.length > 60) history.shift();
            text('refresh-fps', metrics.refresh.toFixed(1));
            text('change-fps', metrics.changes.toFixed(1));
            text('sim-speed', Math.round(metrics.speed) + '%');
            const ctx = byId('pace').getContext('2d');
            ctx.clearRect(0, 0, 360, 38);
            for (const [key, color] of [['refresh', '#76e5c8'], ['changes', '#ffad72']]) {
                ctx.strokeStyle = color;
                ctx.lineWidth = 2;
                ctx.beginPath();
                history.forEach((sample, i) => ctx.lineTo((60 - history.length + i) * 6, 36 - Math.min(68, sample[key]) / 2));
                ctx.stroke();
            }
            render();
        },
    };
}
