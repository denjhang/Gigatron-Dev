// The development server publishes only GT1 filenames and optional track names.
// A standalone copy of the emulator still works without the directory endpoint.
export function attachLibrary(current, load) {
    const panel = document.getElementById('library');
    const search = document.getElementById('gt-search');
    const files = document.getElementById('gt-files');
    const status = document.getElementById('gt-status');
    const refresh = document.getElementById('gt-refresh');
    const groups = ['Pator', 'MmcM', '旧引擎 · 128K 合集', '旧引擎 · 巴赫 Bach', '旧引擎 · 其他音乐', '其他程序'];
    const artists = {mmcm:'MmcM', pator:'Pator', nq:'NQ', oisee:'Oisee', jaan:'Jaan',
        fatalsnipe:'Fatal Snipe', kuvo:'Kuvo', scalesmann:'Scalesmann', yerzmyey:'Yerzmyey', 'sergey-bulba':'Sergey Bulba', ironman:'Ironman', ea:'EA'};
    const folders = new Map();
    let entries = [];
    let active = current;

    function render() {
        const term = search.value.trim().toLowerCase();
        const matches = entries.filter(f => f.search.includes(term));
        document.getElementById('gt-count').textContent = matches.length;
        const content = document.createDocumentFragment();
        function folder(parent, key, label, items, counter) {
            const section = document.createElement('details');
            const header = document.createElement('summary');
            const total = document.createElement('small');
            total.textContent = counter;
            header.append(label, total);
            section.append(header);
            section.open = !!term || (folders.get(key) ?? items.some(f => f.name === active));
            section.ontoggle = () => {
                if (!term && section.isConnected) folders.set(key, section.open);
            };
            parent.append(section);
            return section;
        }
        function button(parent, item, labelText) {
            const row = document.createElement('button');
            row.type = 'button';
            row.dataset.name = item.name;
            row.setAttribute('aria-label', item.name);
            row.setAttribute('aria-current', String(item.name === active));
            row.title = [item.name, ...item.tracks].join('\n');
            const label = document.createElement('span');
            label.textContent = labelText;
            const size = document.createElement('small');
            size.textContent = item.tracks.length ? `${item.tracks.length} 首` : `${(item.bytes / 1024).toFixed(1)} K`;
            row.append(label, size);
            if (item.tracks.length && item.tracks[0] !== labelText) {
                const preview = document.createElement('em');
                const hit = term && item.tracks.find(t => t.toLowerCase().includes(term));
                preview.textContent = hit || item.tracks.join(' · ');
                row.append(preview);
            }
            parent.append(row);
        }
        for (const group of [...Object.values(artists), ...groups.slice(2)]) {
            const items = matches.filter(f => f.group === group);
            if (!items.length) continue;
            const artist = folder(content, group, group, items, items.length + ' 个文件');
            if (groups.slice(2).includes(group)) {
                for (const item of items) button(artist, item, item.display);
                continue;
            }
            for (const year of new Set(items.map(f => f.year))) {
                const volumes = items.filter(f => f.year === year);
                const title = year === 'unknown' ? '年份不详' : year || '跨年精选';
                if (volumes.length === 1) {
                    button(artist, volumes[0], title);
                } else {
                    const count = volumes.reduce((n,f) => n + f.tracks.length, 0);
                    const section = folder(artist, group + '/' + year, title, volumes,
                        volumes.length + ' 卷 · ' + count + ' 首');
                    volumes.forEach((item, index) => button(section, item,
                        year && item.tracks.length > 1 ? '第 ' + (index + 1) + ' 卷' : item.display));
                }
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
                const demos = {'comet.gt1': ['yerzmyey','2010'], 'adventura.gt1': ['nq','2025']};
                const demo = Object.hasOwn(demos, f.name) && demos[f.name];
                const yearly = demo ? [f.name, ...demo, '0'] : /^([a-z]+(?:-[a-z]+)*)-(\d{4}|unknown)-(\d+)\.gt1$/i.exec(f.name);
                const album = /^(pator|pt3)(?:-(\d+))?\.gt1$/i.exec(f.name);
                const title = f.name.replace(/\.gt1$/i, '').replace(/^music-/i, '')
                    .replace(/_/g, ' ').replace(/^bvwv/i, 'bwv').replace(/^(?=84[67]f|883f)/i, 'bwv')
                    .replace(/^bwv/i, 'BWV ');
                const bach = /^(?:BWV |Variation\d|Quodlibet|Aria da)/i.test(title);
                const group = yearly ? artists[yearly[1].toLowerCase()] || groups[5] : album ? groups[album[1].toLowerCase() === 'pator' ? 0 : 1] :
                    /^music_128k\.gt1$/i.test(f.name) ? groups[2] :
                    bach ? groups[3] : /^music/i.test(f.name) ? groups[4] : groups[5];
                const display = yearly ? (f.tracks.length === 1 ? f.tracks[0] : '第 ' + yearly[3] + ' 卷') : group === groups[2] ? 'music_128k.gt1' :
                    group === groups[3] || group === groups[4] ? title : f.name;
                // Split albums keep the original URL. The builder reserves
                // 8000 + 5 * original volume + part (1..4) for continuations.
                const number = Number(yearly?.[3] || album?.[2] || 1);
                const volume = number >= 8006 && number < 9000 && number % 5
                    ? (number - 8000) / 5 : number;
                return {...f, display, group, year: yearly?.[2] || '', volume,
                    search: [group, display, f.name, ...f.tracks].join(' ').toLowerCase()};
            }).sort((a, b) => (Number(b.year) || 0) - (Number(a.year) || 0) || a.volume - b.volume || a.display.localeCompare(b.display, 'en', {numeric: true}));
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
