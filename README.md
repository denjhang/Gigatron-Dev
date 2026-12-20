# GT 功夫 · Gigatron 128K7

`codex/kung-fu` 分支将 NES 日版《Yie Ar Kung-Fu》Rev 1.4 移植到 Gigatron 128K7。默认使用 Mode 2。五位对手依次登场，第三战后有武器奖励关，击败 Mu 后主角会跳起踢锣，再进入下一轮。标题停留约 5 秒可观看带音乐的自动演示，按手柄键退出演示。

[打开本机网页模拟器](http://127.0.0.1:8767/?gt1=kungfu.gt1&watch=1&sd=0) · [下载本分支 GT1](games/kungfu/kungfu.gt1?raw=1) · [构建与实测记录](games/kungfu/README.md) · [开发历史](docs/development-history.md)

**自动演示已支持五关无伤通关。** 主角会退步、下蹲、跳过俯冲，主动用拳脚抵消火球、锁链和飞镖。第二至第四关各抵消三次，奖励关十件武器全中。演示每轮采用同一套编排，手动游玩的对手仍按正常随机节奏出招。

## 运行与操作

已有支持 128K7 的机器或模拟器时，直接载入 [kungfu.gt1](games/kungfu/kungfu.gt1)。本机网页链接需要下文的 Python 服务正在运行。若浏览器暂停声音，点击页面上的音频启用按钮。

| 键盘 | 手柄 | 操作 |
| --- | --- | --- |
| PageUp | START | 从标题开始或确认选项 |
| PageDown | SELECT | 切换菜单项 |
| ← / → | 方向键 | 行走、调整选项 |
| ↑ / ↓ | 方向键 | 跳跃、下蹲。在菜单中上下移动 |
| Delete | A | 出拳、试听或设置 |
| Insert | B | 踢腿、在空中飞踢、从设置返回 |

在标题选择 **OPTIONS** 可试听音乐和音效、开关演示或选择起始关卡。想看踢锣，可把 **STAGE** 调到 05 或 10，返回标题后按 START。击倒 Mu 后等体力结算结束，主角会自动走到锣的左侧起跳。

## 本地开发

以下命令在本分支工作树根目录执行。构建脚本按主仓库下的 `build/worktrees/kung-fu` 布局寻找依赖。请在主仓库准备本地游戏 ZIP、WebNES、128K7 模拟器 ROM 和 GLCC，并安装 Python 3、Pillow 和 Node.js。具体路径见[功夫构建说明](games/kungfu/README.md)。运行已构建的 GT1 无需原版游戏 ZIP。

```sh
python games/kungfu/build.py
python -I games/kungfu/serve.py
```

在第二个终端执行以下检查。第五、十关测试从菜单选关，用手柄击败 Mu，检查踢锣、声音包络和下一关。第三关固定输入和实时手柄分别验证负载与过关能力。

```sh
node tests/kungfu-vga.mjs m2 options 5 win --raster
node tests/kungfu-vga.mjs m2 options 10 win --raster
node tests/kungfu-pressure.mjs --tao
node tests/kungfu-pressure.mjs --lang
node tests/kungfu-pressure.mjs --chen
node tests/kungfu-pressure.mjs --bonus
node tests/kungfu-pressure.mjs --demo
node tests/kungfu-pressure.mjs
node tests/kungfu-audio.mjs
```

**Mode 1 仍为实验版本。** 运行 `python games/kungfu/build.py --mode 1` 后，用 `node tests/kungfu-pressure.mjs --mode1 --demo` 测试。它会生成独立的 `build/kungfu-m1.gt1`，不会覆盖网页监视的 Mode 2 程序。战斗逻辑约 60 Hz，目标是每秒 30 次动作更新。命中定格、站立和特效会改变实际画面更新率，详见[分项数据](games/kungfu/README.md)。

---

## 实测表现

Mode 2 连续两轮自动演示均为 79,000 分。五关演示中，擂台画面含命中定格每秒变化 21.79 次，去掉定格后为 29.68 次。

另用手柄仿真十分钟，从第 99 关回环后打完第 07 关。按每两个逻辑步计一次，活动段实测每秒 29.97 次，擂台画面每秒变化 31.25 次。该计数包含锁链和武器移动。检测到的 21,451 次画面传输均在同一次刷新内显示，启用音乐时的 25,123 个中断间隔均为 104,200 个时钟周期。以上测试覆盖模拟器输出，尚未验证实机。

<details>
<summary>展开仓库原有的 PT3 播放器说明及发行链接</summary>

# Gigatron PT3 Player

Play ZX Spectrum tracker music on a Gigatron 128K7. A build produces a standalone **GT1 program** with the player, a playlist of up to 11 tracks, and a live piano display. The Gigatron decodes the music and generates the sound on the standard **128k7s8** ROM. Playback needs no SD card or host audio stream.

[Latest release](https://github.com/denjhang/Gigatron-Dev/releases/latest) · [All releases](https://github.com/denjhang/Gigatron-Dev/releases) · [Current player branch](https://github.com/denjhang/Gigatron-Dev/tree/feature/pt3-player)

[Downloads](#downloads) · [Controls](#controls) · [Settings](#settings) · [Display](#display) · [Sound engine](#sound-engine) · [Build](#build) · [Music libraries](#music-libraries) · [Emulator](#emulator) · [Tests](#tests) · [Other projects](#other-projects) · [Credits](#source-and-credits)

## Downloads

**To listen on Windows x64, download only the [Windows emulator with three songs][windows].** Extract the entire ZIP, keep `resources.neu` next to `Gigatron-128K.exe`, and run the EXE. Click the audio enable button. This package includes the ROM and offline web resources. It requires Microsoft Edge WebView2.

Already using a 128K7 or a compatible emulator? Extract the [GT1 demo][demo] and load `music-demo.gt1`. Both packages play the same three tracks.

| Track | Artist | Listen for |
| --- | --- | --- |
| MF18 Realtime MuSic... (2018) | MmcM | Channel B's moving envelope at 0:20–0:32 |
| Spleen (2002) | NQ | Envelope bass and the square-wave attack in the noise snare |
| She Stole My Cat (2025) | Pator | How the melody and percussion share three voices |

These downloads are pinned to [pt3-2026.12.15-scope][release] (commit `339a3cc`). Also available are the [full project source][source], [offline emulator source][frontend] and [SHA-256 checksums][sums].

**Version note.** The rest of this README describes `feature/pt3-player`. Build this branch for per-channel waveform selection, NEXTSID PWM, 60 Hz playback, the *Day of Victory* preset and the latest loop and rendering changes. The pinned demo has an earlier settings menu.

## Controls

Load a `.gt1` file to start its first track. To play a raw `.pt3` module, [build it into a GT1](#build) first. In the emulator, use the keyboard, the on-screen pad or a standard gamepad.

| Gigatron | Keyboard | Playlist | Settings |
| --- | --- | --- | --- |
| Start | Page Up | Open settings | Return to the playlist |
| Up / Down | ↑ / ↓ | Move the cursor | Scroll through options |
| Left / Right | ← / → | Play the previous or next track, wrapping at the ends | Change the value or select the NEXTSID channel |
| A | Delete, Backspace or End | Play the selection or restart the current track | Advance the value or toggle NEXTSID |
| B | Insert or Home | Pause or resume | Pause or resume |
| Select | Page Down | Cycle ROM display modes | Same |

Tap **Start** briefly. Holding it alone for about two seconds triggers the ROM's soft reset. The cyan cursor marks the selection and the gold triangle marks the playing track. Moving the cursor leaves playback running.

## Settings

The full player shows four rows at a time. Press **Up** on the first row to reach **PLAY RATE**. Changes take effect immediately. Closing the menu and changing tracks retain them within the loaded GT1. Reloading the program restores its defaults.

| Menu item | Default | Function |
| --- | --- | --- |
| TONE1 WAVE | SQUARE | Channel A, red. Choose SQUARE, SAW or TRI. |
| TONE2 WAVE | SQUARE | Channel B, yellow. Same choices, independent setting. |
| TONE3 WAVE | SQUARE | Channel C, green. Same choices, independent setting. |
| NEXTSID | OFF, A selected | Press A to toggle pulse-width modulation (PWM). Left and Right move it between A, B and C. Only one channel uses PWM at a time. |
| BUZZ | WAVETABLE | Choose dynamic wavetables, SAW, WAVA, WAVX or WAVA+WAVX for envelope synthesis. |
| OCT | AUTO | Select automatic, 1× or 2× envelope frequency scaling. |
| NOISE GAIN | 150% | Adjust the shared noise mix from 0% to 200%. |
| HIHAT GAIN | 250% | Adjust very high square waves from 0% to 400%. This also affects sound effects with AY tone periods below 40. |
| REPEAT | 1X | In ORDER, advance after the first pass. At 2X, play the loop section once more before advancing. |
| MODE | ORDER | Play the volume in order and wrap to its first track. LOOP ONE repeats the current loop section indefinitely and ignores REPEAT. |
| SID GAIN | 150% | Adjust the replacement waveform and PWM level from 0% to 400%. |
| PLAY RATE | 50HZ | Choose 50 or 60 music ticks per second. This changes tempo while keeping the pitch tables unchanged. |

All three gains move in 25% steps. At 100% the original mix level is retained. The mixer caps each output level at 63. A space-constrained `PT_SMALL_KEYS` build keeps BUZZ, OCT, NOISE GAIN, HIHAT GAIN, REPEAT, MODE and PLAY RATE.

**Try PWM.** Leave BUZZ on WAVETABLE. Choose a channel with sustained square notes, select it under NEXTSID, then press A. Switch its TONE setting to SAW or TRI to hear the moving pulse gate applied to that curve. Toggle NEXTSID off to hear the full curve. The other two channels keep their own waveforms. Envelope notes, noise percussion and extreme high tones take priority over these effects. NEXTSID models a PWM effect and does not load SID files.

**Loops and timing.** A single-track PT3 volume resumes directly at the module's loop point in either mode. An introduction before that point plays once. The progress bar and elapsed / total time use the song's original 50 Hz timeline, even at 60 Hz. The clock returns to the loop position on repeat. Pausing changes PLAY to HOLD and freezes the clock.

**Track preset.** The full build recognizes NQ's original *Day of Victory* by its module hash. It starts at 60 Hz with SAW / SQUARE / SAW and NEXTSID on B. The player remembers edits to these settings separately for this song and restores the volume settings when you leave it. Gains remain shared.

## Display

Each of the three rows combines a level bar, a piano keyboard and the AY mixer state. A single AY has three tone generators, one shared noise generator and one shared envelope generator. Each channel can use the shared generators independently.

| Indicator | Meaning |
| --- | --- |
| Red A, yellow B, green C | The tone key and left bar follow channel level. Louder notes fill the key with a stronger channel color. Quiet notes fade toward the original key color. |
| T / N / E | Lit letters indicate tone enabled, noise enabled and envelope volume selected. Gray letters indicate inactive functions. |
| Gray noise key and N value | The 32 noise settings are spaced evenly across the keyboard. The key shows the noise setting, so it does not represent a tuned note. |
| Purple key, ENV WAV and PERIOD | The key shows envelope pitch. The miniature waveform highlights changes in the active envelope, including scanning and gated variants. PERIOD shows the shared register value. |
| Gray waveform and digits | Inactive rows retain a reference envelope and the last shared period values. This keeps short events readable between triggers. |
| M and a miniature waveform | Replaces MODE on a channel with waveform replacement or PWM selected. The icon follows the shape or pulse width and turns gray during rests or bypass. |

**Display modes.** The player starts in mode 2. Select cycles through modes 0–3. Mode 1 draws three out of four scanlines, mode 2 draws two and mode 3 draws one. Fewer visible lines give the vCPU more time for decoding, mixing and drawing. Mode 0 draws all four and generally cannot sustain real-time PT3 playback. The player leaves the selected brightness unchanged during playback.

## Sound engine

- **Native PT3 playback.** The player reads song positions, three pattern streams, samples (instrument steps), ornaments, note and envelope slides, vibrato, speed changes and loop points. The packer selects compatible note tables and volume rules for each volume.
- **Four Gigatron oscillators.** Three carry the AY voices. The fourth normally supplies shared noise and can carry selected glide effects when available. The mixer combines noise contributions from the enabled voices and uses a nonlinear AY volume table based on ZXTune.
- **Envelope and buzz.** Slow envelopes change level over time. Fast envelopes can become audible bass. The wavetable path combines the envelope with the tone gate, tracks relative phase, handles retriggers and supports multiple voices using the same envelope. The alternative WAVA and WAVX modes vary attenuation and waveform addressing.
- **Percussion and effects.** Noise period mapping limits metallic ringing from the repeating noise table. Separate high-tone compensation, tone-plus-noise mixing and selected high-pitch sweeps preserve hi-hats, snare attacks and sliding effects within the available bandwidth.
- **Performance.** The player uses C compiled with GLCC and hand-written vCPU assembly for pattern decoding, oscillator writes, waveform changes and partial screen updates. The build can omit unused code and tables, cache frequent bass steps and reuse repeated phrases in a recognized single-track build.

The output is an approximation of a single AY-3-8910. The Gigatron's oscillator update rate, finite wave tables and shared CPU budget limit high frequencies and dense effects. **60 Hz is a target.** In mode 2, *Day of Victory* reached 59.98 ticks/s in its optimized single-track build and averaged 56.88 ticks/s in a multi-track volume. See the [performance measurements](docs/audio/ay-performance.md).

## Build

These instructions use **Windows, Git Bash and Python 3.10+**. Run commands from the repository root. The tested compiler is **GLCC 2.6.37**. Its Windows linker uses the `py -3` launcher. The repository does not include the compiler, ROM images or a music collection.

### 1. Get the current source and configure GLCC

```bash
git clone --branch feature/pt3-player https://github.com/denjhang/Gigatron-Dev.git
cd Gigatron-Dev
export GLCC_ROOT='C:/Tools/glcc-20251127-2.6.37'
python --version
py -3 --version
python -I scripts/build.py music
```

Replace the example path with your installation root. It must contain `lib/gigatron-lcc/glcc`. The default location is `toolchain/glcc-20251127-2.6.37/`. The last command checks the toolchain by compiling the included chord demo to `build/music-chord.gt1`. You can already drag this file into the emulator without adding any music.

If you have the original development archive, `python -I scripts/restore.py 'X:/path/to/Reference_Project/Gigatron'` restores the allowlisted inputs. Run `python -I scripts/restore.py` without arguments to check their hashes. See [build and restore instructions](docs/build-guide.md).

### 2. Build a single PT3

Put your copy of NQ's *Spleen* at `songs/nq/2002/Spleen.pt3`. For this example, keep it as the only track under `songs/`. The catalog builder takes the directory **above** the artist names. Back up any existing `build/nq-2002-01.gt1` and its map before rebuilding that volume.

```bash
python -X utf8 -I scripts/catalog.py nq --root songs --kind native --jobs 1
```

Check for `total 1 failed volumes 0`. The build produces two files.

| Output | Purpose |
| --- | --- |
| `build/nq-2002-01.gt1` | Load this program on the Gigatron or drag it into the emulator. |
| `build/nq-2002-01.gt1.map.json` | Optional track names, address ranges and symbols for the development emulator. Keep it beside the matching GT1. |

To try a different compatible single-AY PT3, place it alone in `input/2024/`, using its actual year in place of `2024`. Run `python -X utf8 -I scripts/build.py mmcm --library input`. This packer accepts years from 1998 onward and always uses the `mmcm-YYYY-NN.gt1` naming convention. Use the catalog builder below for artist-specific names.

The compiler uses `-rom=dev7 -map=128k` for the player. A 128 KiB board still has a 16-bit logical address space. Code, tables and the embedded tracks must fit together. A failed link may leave an earlier file in `build/`, so check the build report before loading it.

### 3. Optional ZXTune analysis

A normal PT3 build works with GLCC and Python alone. For content-specific envelope and glide analysis, [build the register dumper](tools/pt3/build_reference.py) against an existing compatible MinGW build of the libzxtune `win32_player` wrapper. It needs the wrapper source, CMake build files and compiled objects.

```bash
export LIBZXTUNE='C:/src/libzxtune'
export MINGW_BIN='C:/msys64/mingw64/bin'
python -I tools/pt3/build_reference.py --converter
```

Run this after creating `build/`, then rebuild the desired volumes. The packer calls `build/ay-converter/ref.exe` on the host, checks tick counts and register traces, and selects the required gate shapes and optional phase, bass and glide data. `PT3_TRACE_CACHE` can point to matching cached traces. When analysis is unavailable or fails validation, the packer uses the full gate bank. Trace-dependent refinements and some optimizations may be absent. ZXTune is never required on the Gigatron.

## Music libraries

Organize local files as `<root>/<artist>/<year>/<track>`. For the catalog command, the year can also be `unknown`. Each GT1 is one volume. Loading another volume starts a new player session.

```bash
python -X utf8 -I scripts/build.py mmcm --library 'X:/Music/mmcm'
python -X utf8 -I scripts/build.py pt3 --library 'X:/Music/mmcm'
python -X utf8 -I scripts/build.py pator --library 'X:/Music/pator'
python -X utf8 -I scripts/catalog.py nq pator oisee --root 'X:/Music' --kind all --jobs 4
```

| Builder | Selection |
| --- | --- |
| `build.py mmcm` | Year-by-year volumes from 1998 onward. Also recognizes embedded Vortex Tracker modules in supported Spectrum CODE exports. |
| `build.py pt3` | Cross-year MmcM selection from 2017–2019 plus *Fret* from 2000. Outputs `pt3.gt1`, `pt3-02.gt1` and so on. |
| `build.py pator` | Pator's cross-year PT3 and PSG collection. Requires both input types. Prioritizes *She Stole My Cat* and packs at most one PSG stream per volume. |
| `catalog.py` | Year-by-year volumes for `nq`, `oisee`, `jaan`, `fatalsnipe`, `kuvo`, `scalesmann`, `yerzmyey`, `pator` and `sergey-bulba`. |

`PT3_ROOT` or a one-line `.local/pt3-library.txt` can supply the MmcM folder. The default is `.local/mmcm`. `PATOR_ROOT` can supply the Pator folder. Without `--root`, the catalog script uses the parent of the MmcM path in that text file.

### Supported inputs

| Catalog filter | Formats and handling |
| --- | --- |
| `--kind native` | Single-chip PT3, including compatible PT3 data in MT3 and TS files. The player decodes tracker data on the Gigatron. |
| `--kind tracker` | Supported PT2 and STC modules. The host converts patterns and instruments to the player representation and retains format-specific playback rules. |
| `--kind logs` | PSG register logs. The host compresses timed writes, including repeated envelope triggers and idle frames. The player restores them during playback. |
| `--kind all` | Default. Compatible imports can share a PT3-majority volume when space permits. Pure PT2, STC and remaining PSG inputs get separate volumes. |

The builders skip detected dual-AY / TurboSound modules. Unsupported tracker variants and oversized files may fail validation or linking. Check skipped files and the final failed-volume count. Executable ZXAY files, FM and SAA1099 music are outside this catalog.

Use `--resume` only for interrupted builds with unchanged inputs and code. It skips existing filenames. To refresh the player, rebuild without it. With the local library file configured, `python -X utf8 -I scripts/pt3_complete.py` checks existing GT1 maps and adds missing PT3 entries in supplementary volumes numbered from 701.

## Emulator

### Browser development server

To run the player without a disk image, copy your `128k7s8.rom` to the development server's resource directory. Substitute your ROM path below.

```bash
mkdir -p build/emulator/resources
cp 'X:/ROMs/128k7s8.rom' build/emulator/resources/gigatron.rom
python -I emulator/runjs/serve.py nq-2002-01.gt1
```

Open [Spleen on localhost with SD disabled](http://127.0.0.1:8765/?gt1=nq-2002-01.gt1&watch=1&sd=0) after the single-track build above. Append `&sd=0` to the URL printed by the server when using only the ROM. Click the page to enable sound if the browser blocks autoplay. The development page loads some web dependencies from CDNs.

- **Library.** Start `python -I emulator/runjs/serve.py` without a filename and open the [program library](http://127.0.0.1:8765/?sd=0). It lists top-level GT1 files in `build/`. Browse by artist and year. A year with one volume opens directly. Multiple volumes expand into a list.
- **Search.** Filter by artist, filename or track title. Enter loads the first matching volume, Esc exits search. Select the desired song inside the player. Clicking the current volume restarts it.
- **Live reload.** `?gt1=filename.gt1&watch=1` watches a local filename and restarts it after a rebuild. Use `--port 8766` if 8765 is busy. Ctrl+C stops the server. Dragging in a program or ROM ends automatic watching.
- **Diagnostics.** The monitor shows emulation speed, VGA refreshes, changed frames, audio queue and underruns, four oscillator registers, memory pages and bank usage. With the recognized ROM it can sample vCPU instruction fetches and transfers. A matching SHA-256 map adds symbol names. Pause, clear or export the sample data as JSON.
- **Audio and input.** The emulator uses the audio device clock, buffers playback, updates changed display regions and releases held inputs on focus loss. It supports keyboard, virtual pad, gamepad, drag and drop, and ROM and virtual disk loading.

If the browser reports **Failed to fetch**, check that the server is running on the same port, that the GT1 exists under `build/` and that `gigatron.rom` is present. Use the library URL to confirm the filename.

### Rebuild or stage the emulator

With the [reference inputs](docs/hardware/rom128k7.md) restored, use the following commands as needed.

| Command | Result |
| --- | --- |
| `python -I rom/rebuild.py` | Rebuild and verify the 4-bit `dev128k7` and 8-bit `128k7s8` ROMs from local inputs. |
| `python -I emulator/runjs/assemble.py --web-only` | Stage the verified ROM and unpack `.local/emulator/sd.vhd.gz`. Back up changes to the generated disk first. |
| `python -I emulator/runjs/assemble.py` | Also stage the Neutralino runtime and desktop configuration. From `build/emulator/`, run `./neutralino-win_x64.exe --load-dir-res --path=.` |
| `simulate.cmd` | Launch the separately restored legacy Windows package under `.local/`. This uses its own bundled frontend. |

The packaged [Windows release][windows] operates offline and requires none of these staging steps.

## Tests

Use the tested GLCC snapshot for binary comparisons. Node.js 24 runs the emulator tests and headless replays. The player tests need the staged ROM. The last command also needs the GT1 and map built above.

```bash
python -I tests/verify.py
node --test tests/*.test.mjs
python -X utf8 -I tests/pt3-settings.py
node tests/pt3-replay.mjs --gt1 build/nq-2002-01.gt1 --mode 2 --frames 600 --visual --summary
```

- `verify.py` checks the game, scrolling, harbor and chord builds. Add `--archive` for the restored legacy music and MIDI converter.
- `pt3-settings.py` exercises the player through simulated button presses, including loop behavior, gains and full versus compact builds.
- [Headless replay](tests/pt3-replay.mjs) supports rate and mode comparisons, rapid navigation, waveform combinations, loop checks, register traces, visual metrics and audio/frame dumps. The [PT3 tools](tools/pt3) also inspect module structure, audit AY behavior and compare register traces.

## Other projects

| Component | How to run or build |
| --- | --- |
| [Block Shooter 214](games/block-shooter/README.md) | `python -I scripts/build.py game` produces `build/Block-Shooter.gt1`. Move with the D-pad, fire horizontally with A and vertically with B. Start toggles the demo. |
| [Tide Harbor](examples/tide-harbor/README.md) | `python -I scripts/build.py harbor` builds a scrolling panorama with parallax, water reflections and an original four-channel score. |
| [Scrolling test](examples/scrolling-test) | `python -I scripts/build.py scrolling` produces `build/scrolling.gt1`. |
| [Four-channel music player](examples/music-player) | `python -I scripts/build.py music` builds the chord demo. Add `--song` for trusted GBAS, generated GBAS C or MIDI inputs. MIDI requires the [converter](tools/midi-converter). |
| [Legacy GT1 library](emulator/runjs/import_music.py) | `python -I emulator/runjs/import_music.py 'X:/archive/bin/music'` imports existing programs, including Bach collections, into the local library. |
| [Buzz lab](examples/buzz-lab/README.md) | `python -I examples/buzz-lab/build.py` builds six oscillator experiments. `node examples/buzz-lab/render.mjs` captures comparison audio. |
| [DST player](examples/dst-player) | `python -I scripts/build_dst.py` builds selected fixed-tempo digital modules with three sample voices, keyboard displays and a black-screen test. Requires the specific local tracks named in the [script](scripts/build_dst.py). |
| [ZX digital audio lab](examples/pcm-lab/README.md) | Host-side Z80 port capture and short looping PCM demos for *Comet Day* and *Adventura Bipatoris*. These experiments cover AY DAC writes and Spectrum beeper output. |
| [Tracker](tools/tracker) and [sprite editor](tools/sprite-editor) | Windows tools for auditioning instrument data and editing graphics. See the [desktop build commands](docs/build-guide.md). |

## Source and credits

The main entry points are the [volume packer](examples/pt3-player/pack.py), [player](examples/pt3-player/player.c), [vCPU decoder and mixer](examples/pt3-player/pt3.s), [display logic](examples/pt3-player/display.c), [video assembly](examples/pt3-player/video.s), [sound driver](sdk/audio/sound.s) and [emulator frontend](emulator/runjs/resources). See the [development history](docs/development-history.md) for changes and test results. Many supporting documents are in Chinese.

Music credits belong to the respective composers. The public demo contains the three credited examples above. Supply your own modules for other builds. Each resulting GT1 embeds the music, so check redistribution permissions before sharing it. See [third-party sources](third_party/README.md), the [emulator license](emulator/runjs/LICENSE) and the [ROM license](rom/LICENSE).

[release]: https://github.com/denjhang/Gigatron-Dev/releases/tag/pt3-2026.12.15-scope
[windows]: https://github.com/denjhang/Gigatron-Dev/releases/download/pt3-2026.12.15-scope/Gigatron-128K-Emulator-Win-x64-339a3cc.zip
[demo]: https://github.com/denjhang/Gigatron-Dev/releases/download/pt3-2026.12.15-scope/Gigatron-PT3-Player-GT1-339a3cc.zip
[source]: https://github.com/denjhang/Gigatron-Dev/releases/download/pt3-2026.12.15-scope/Gigatron-PT3-Source-339a3cc.zip
[frontend]: https://github.com/denjhang/Gigatron-Dev/releases/download/pt3-2026.12.15-scope/Gigatron-128K-Emulator-Source-339a3cc.zip
[sums]: https://github.com/denjhang/Gigatron-Dev/releases/download/pt3-2026.12.15-scope/SHA256SUMS.txt

</details>
