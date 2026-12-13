// The development server publishes only GT1 filenames and optional track names.
// A standalone copy of the emulator still works without the directory endpoint.
export function attachLibrary(current, load) {
    const panel = document.getElementById('library');
    const search = document.getElementById('gt-search');
    const files = document.getElementById('gt-files');
    const status = document.getElementById('gt-status');
    const refresh = document.getElementById('gt-refresh');
    const groups = ['Pator', 'MmcM', '旧引擎 · 128K 合集', '旧引擎 · 巴赫 Bach', '旧引擎 · 其他音乐', '其他程序'];
    const folders = new Map();
    let entries = [];
    let active = current;

    function render() {
        const term = search.value.trim().toLowerCase();
        const matches = entries.filter(f => f.search.includes(term));
        document.getElementById('gt-count').textContent = matches.length;
        const content = document.createDocumentFragment();
        for (const group of [groups[1], groups[0], ...groups.slice(2)]) {
            const items = matches.filter(f => f.group === group);
            if (!items.length) continue;
            const heading = document.createElement('h3');
            heading.textContent = group;
            content.append(heading);
            const sections = new Map();
            for (const item of items) {
                let parent = content;
                if (group === 'MmcM') {
                    const key = item.year || '跨年精选';
                    if (!sections.has(key)) {
                        const section = document.createElement('details');
                        const header = document.createElement('summary');
                        const total = document.createElement('small');
                        const volumes = items.filter(f => f.year === item.year);
                        total.textContent = volumes.length + ' 卷 · ' +
                            volumes.reduce((n, f) => n + f.tracks.length, 0) + ' 首';
                        header.append(key, total);
                        section.append(header);
                        section.open = !!term || (folders.get(key) ?? volumes.some(f => f.name === active));
                        section.ontoggle = () => {
                            if (!term && section.isConnected) folders.set(key, section.open);
                        };
                        sections.set(key, section);
                        content.append(section);
                    }
                    parent = sections.get(key);
                }
                const row = document.createElement('button');
                row.type = 'button';
                row.dataset.name = item.name;
                row.setAttribute('aria-label', item.name);
                row.setAttribute('aria-current', String(item.name === active));
                row.title = [item.name, ...item.tracks].join('\n');
                const label = document.createElement('span');
                label.textContent = item.display;
                const size = document.createElement('small');
                size.textContent = item.tracks.length ? `${item.tracks.length} 首` : `${(item.bytes / 1024).toFixed(1)} K`;
                row.append(label, size);
                if (item.tracks.length) {
                    const preview = document.createElement('em');
                    const hit = term && item.tracks.find(t => t.toLowerCase().includes(term));
                    preview.textContent = hit || item.tracks.join(' · ');
                    row.append(preview);
                }
                parent.append(row);
            }
        }
        files.replaceChildren(content);
        status.textContent = matches.length ? '点击载入 · 再点重新启动' : '没有匹配的 GT1';
    }

    function choose(row) {
        search.blur();
        row.blur();
        status.textContent = `正在载入 ${row.dataset.name}`;
        load(row.dataset.name);
    }
    files.onclick = e => {
        const row = e.target.closest('button[data-name]');
        if (row) choose(row);
    };
    // Do not send search text (including Delete, Home and arrows) to the pad.
    for (const type of ['keydown', 'keyup']) panel.addEventListener(type, e => {
        e.stopPropagation();
        if (type !== 'keydown' || e.target !== search) return;
        if (e.key === 'Enter') {
            const row = files.querySelector('button');
            if (row) choose(row);
        } else if (e.key === 'Escape') {
            search.value = '';
            search.blur();
            render();
        }
    });
    search.oninput = render;
    async function update() {
        refresh.disabled = true;
        try {
            const response = await fetch('./programs.json', {cache: 'no-store'});
            if (!response.ok) throw new Error('No local catalog');
            const data = await response.json();
            entries = data.map(f => {
                const yearly = /^mmcm-(\d{4})-(\d+)\.gt1$/i.exec(f.name);
                const album = /^(pator|pt3)(?:-(\d+))?\.gt1$/i.exec(f.name);
                const title = f.name.replace(/\.gt1$/i, '').replace(/^music-/i, '')
                    .replace(/_/g, ' ').replace(/^bvwv/i, 'bwv').replace(/^(?=84[67]f|883f)/i, 'bwv')
                    .replace(/^bwv/i, 'BWV ');
                const bach = /^(?:BWV |Variation\d|Quodlibet|Aria da)/i.test(title);
                const group = yearly ? groups[1] : album ? groups[album[1].toLowerCase() === 'pator' ? 0 : 1] :
                    /^music_128k\.gt1$/i.test(f.name) ? groups[2] :
                    bach ? groups[3] : /^music/i.test(f.name) ? groups[4] : groups[5];
                const display = yearly ? '第 ' + yearly[2] + ' 卷' : group === groups[2] ? 'music_128k.gt1' :
                    group === groups[3] || group === groups[4] ? title : f.name;
                return {...f, display, group, year: yearly?.[1] || '', volume: Number(yearly?.[2] || album?.[2] || 1),
                    search: [group, display, f.name, ...f.tracks].join(' ').toLowerCase()};
            }).sort((a, b) => b.year.localeCompare(a.year) || a.volume - b.volume || a.display.localeCompare(b.display, 'en', {numeric: true}));
            panel.hidden = false;
            document.body.classList.add('with-library');
            render();
        } catch {
            status.textContent = '目录暂不可用，请刷新';
        } finally {
            refresh.disabled = false;
        }
    }
    refresh.onclick = update;
    update();
    return name => {
        active = name;
        status.textContent = name ? `当前 · ${name}` : '已载入外部文件';
        for (const row of files.querySelectorAll('button')) {
            row.setAttribute('aria-current', String(row.dataset.name === name));
        }
    };
}
