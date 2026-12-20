# GT Kung Fu · Build and test guide

[Download both builds and the source](https://github.com/denjhang/Gigatron-Dev/releases/download/kungfu-2026.12.20-preview.3/GT-Kung-Fu-128K7-2026.12.20-preview.3.zip) · [Controls](../../README.md#controls) · [Main screenshot gallery](../../README.md#mode-1-screenshots) · [Frame rates](#performance)

| Stage 1 · Wang | Stage 3 · Chen |
| :---: | :---: |
| ![Lee attacks Wang with a flying kick in Mode 1](screenshots/wang.png) | ![Lee counters Chen's chain in Mode 1](screenshots/chen.png) |

**Mode 2 is the main optimization target.** Start with `kungfu.gt1` for regular play. The experimental `kungfu-mode1.gt1` lights three of every four scanlines, giving the brighter image above. Both files run on 128K7. Neither requires the original NES game at runtime.

## Setup

Run all commands from the top of the worktree or the extracted release, two directories above this file. The scripts find shared dependencies by walking **three levels up from that directory**. Use the layout below. The final directory name can vary.

```text
Gigatron-Dev/
  games/
    Yie Ar Kung-Fu (Japan) (En) (Rev 1.4).zip
  toolchain/
    glcc-20251127-2.6.37/
  build/
    WebNES/project/index_app.html
    emulator/resources/gigatron.rom
    worktrees/kungfu-release/
      README.md
      games/kungfu/
      games/block-shooter/game.ovl
      scripts/build.py
      emulator/runjs/
      tests/
```

Use Python 3 with Pillow and Node.js 24. Keep the complete WebNES project next to its HTML entry point. The original game ZIP, GLCC, WebNES and the 128K7 emulator ROM are external dependencies. The release includes the web frontend and the game's build and test scripts.

### Build and run

```sh
python games/kungfu/build.py
python games/kungfu/build.py --mode 1
python -I games/kungfu/serve.py
```

The first build uses WebNES to capture source frames, audio events and character poses. Allow extra time and disk space for this pass. Later builds reuse captures under `build/kungfu/`. Keep the server running and open [Mode 2](http://127.0.0.1:8767/?gt1=kungfu.gt1&watch=1&sd=0) or [Mode 1](http://127.0.0.1:8767/?gt1=kungfu-m1.gt1&watch=1&sd=0). The emulator watches the selected GT1 for changes.

| Build option | Output under `build/` | Purpose |
| --- | --- | --- |
| Default | `kungfu-m2.gt1` and `kungfu.gt1` | Identical files for testing and the default web link |
| `--mode 1` | `kungfu-m1.gt1` | The archive calls this file `kungfu-mode1.gt1` |
| `--trial` | `kungfu-m2.gt1` | Test changes without replacing the watched `kungfu.gt1` |
| `--reference` | `kungfu-ref.gt1` | Mode 2 comparison build with the original 40 demo instructions and audio lead-in |

### Source map

| File | Responsibility |
| --- | --- |
| [game.c](game.c) | Combat, controller input, enemy behavior, scoring, stage transitions and demo choreography |
| [draw.s](draw.s) | Sprite drawing, background restoration and timed screen transfers |
| [audio.s](audio.s) and [music.py](music.py) | Music data conversion, playback and effects |
| [sample.py](sample.py) and [menu.py](menu.py) | Sampling NES artwork, glyphs and menu graphics |
| [reference.mjs](reference.mjs) | WebNES input playback, frame capture and APU register traces |
| [build.py](build.py) | Asset conversion, compiler invocation, memory layout and GT1 packaging |
| [screenshots.mjs](screenshots.mjs) | Capture of the web emulator's VGA output |

## Performance

The target is one fighter animation update every two game ticks, or about 30 updates per second. A VGA refresh takes 104,200 cycles at 6.25 MHz, giving 59.98 Hz. Each demo run covers 9,799 refreshes. The table includes only active gameplay and excludes introductions, knockouts, results and scene changes.

| Measurement | Mode 2 demo | Mode 1 demo | Mode 2 controller, 10 min | Mode 1 controller, 10 min |
| --- | ---: | ---: | ---: | ---: |
| Active refreshes | 5,052 | 5,069 | 24,737 | 20,538 |
| Logic ticks per second divided by two | 29.93 | 29.70 | 29.96 | 29.80 |
| Arena changes outside hit pauses | 29.68 fps | 20.86 fps | 36.06 fps | 19.19 fps |
| Arena changes including hit pauses | 21.79 fps | 18.03 fps | 28.53 fps | 17.42 fps |
| Fights only, including hit pauses | 21.30 fps | 18.58 fps | 28.76 fps | 17.39 fps |
| Bonus round only | 24.70 fps | 14.79 fps | 24.21 fps | 18.12 fps |
| Peak backlog in ticks | 13 | 27 | 15 | 54 |
| Monitored transfers | 3,553 | 2,103 | 21,955 | 10,961 |
| Continuous music intervals checked | 7,583 | 7,659 | 31,433 | 24,742 |
| Sound effect updates checked | 1,997 | 2,118 | 9,206 | 7,395 |

The [pressure test](../../tests/kungfu-pressure.mjs) compares rows 48 through 95 of the 160 × 120 arena with the previous VGA refresh. A changed pixel counts that refresh once. Dividing by the time spent in each group gives its visible change rate. A moving chain can register changes while Lee holds a pose. Hit pauses reduce the average. Compare the two demo columns to isolate the effect of video mode. The controller tests use adaptive inputs and can reach different stages.

The backlog is the difference between the interrupt tick count and the last processed combat tick. It excludes browser and display latency. Mode 2 buffers 32 input samples and Mode 1 buffers 64. A larger queue protects pending inputs, though the player can still feel a delay while the game catches up.

- **Mode 2** combines half steps within a pixel column, reuses the background under a stationary chain and redraws only the affected area when a fireball or throwing star moves. It draws the bonus round every two ticks.
- **Mode 1** keeps sampling input each tick. Under load it combines some consecutive airborne, walking and diving frames while preserving takeoff and impact. It also draws fewer bonus frames. The extra lit scanline leaves less time for the CPU to compose and transfer graphics.
- **Mode 3** is used only to load graphics while the screen is blank at startup. The playable modes share the same pixel grid.

Compared with Preview 2 on the same demo, Mode 1 reduced its peak backlog from 46 to 27 ticks. The trade-off is visible during jumps and dives. The arena changed 20.86 times per second outside hit pauses, down from 23.43. Mode 2 remains the smoother build.

None of these four runs detected a monitored transfer split across refreshes, inconsistent lit scanlines, a missed music interrupt or a missed effect update. Music checks exclude intentional silence between tracks. These are emulator checks and cannot rule out every possible overlap or measure physical speaker latency.

### Reproduce the measurements

Build both versions first. Run the commands in a second terminal if the web server is still running.

```sh
node tests/kungfu-pressure.mjs --demo
node tests/kungfu-pressure.mjs --mode1 --demo
node tests/kungfu-pressure.mjs
node tests/kungfu-pressure.mjs --mode1
```

The reports are `pressure-demo.json`, `m1-pressure-demo.json`, `pressure-pad.json` and `m1-pressure-pad.json` under `build/kungfu/`. The ZIP includes copies in `reports/`. Each records the GT1 hash. In `groups`, compare `play` with `normal` to see the effect of hit pauses. The `fight` and `bonus` groups split the same active period by scene. These two ways of grouping the data overlap.

The Mode 2 controller run starts at stage 99 through Options, wraps to 00 and clears stages 01 through 12. It tests the wrap directly. A complete uninterrupted run from stage 01 through 99 remains unverified.

The Mode 1 controller test also started at 99. It cleared 99, 00 and stages 01 through 07. The test controller uses high kicks against Chen and moves left between throws in the bonus round. Its first bonus scored 10/10. Controller tests use the normal game rules and are separate from the unattended title demo.

### Title and score regressions

| 200 points on frame 842 | 300 points on frame 1066 |
| :---: | :---: |
| ![A complete 200 above Wang](screenshots/score-200.png) | ![A complete 300 above Wang](screenshots/score-300.png) |

The title used to restore five full rows separately. On Mode 1 refresh 339, only the top three rows of LEVEL 1 had reached the display. All three lit scanlines still agreed within each row, so the old check missed the tear. A single timed copy now restores the 28 × 5 label. The [cold-boot test](../../tests/kungfu-text.mjs) checks all five blinks of each difficulty in both modes, including the shape of the R in SCORE and the menu digit columns.

The floating 2 now uses the only source row with the upper left stroke of NES tile $D3. The HUD and menu share the same sampled digits and R. Mode 1 stores each complete score in a 12 × 5 cell. The fighter compositor includes the two overlapping score rows when it redraws a grounded opponent. The jump renderer combines four steps only near the apex to keep the copy inside its 20-row work area. Previously, a 21st row could leak into the left margin and appear four times.

```sh
node tests/kungfu-text.mjs
node tests/kungfu-pressure.mjs --mode1 --soak
```

The second command runs for ten emulated minutes from a cold boot without controller input. The test recorded 35,988 VGA refreshes, 25 complete title label restores and four full circuits. Lee took no damage in 20 fights and hit all ten targets in each of the four bonus rounds. The test requires a full clear and a perfect bonus each time. It records damage at the knockout before the game converts health to points. It checked 1,136 samples of 100 points, 608 of 200 and 316 of 300 during the middle of each grounded popup's lifetime. No sampled score lost a stroke. No margin residue, mismatched lit scanlines, split transfers, music interrupt gaps or missed effect ticks were detected. The test excludes airborne score overlap and the first and last ticks of each popup. The report is `m1-pressure-soak.json`. It includes the targets hit in each bonus round under `bonusHits` and health lost before each victory under `damageAtKO`.

In that ten-minute run, the probe checked 7,954 transfers, 29,100 continuous music intervals and 8,196 effect updates. The audio check follows the melody interrupt only while enabled. The raw `late` counter also counts long pauses between tracks, including transitions. The four 35-refresh samples after PERFECT had no variation in the four audio bits at OUTX.

### Capture the screenshots

```sh
node games/kungfu/screenshots.mjs
```

The script loads the Mode 1 build, leaves the controller idle and saves ten 640 × 480 PNGs to `games/kungfu/screenshots/`. The `frames` table maps VGA frame numbers to filenames. The capture checks the scanline pattern and writes the emulator's original pixels without cropping or retouching.

## Gameplay and regression tests

### Five-stage demo

After 300 idle refreshes at the title, the demo starts with music. Holding a direction delays the countdown. The demo uses scripted inputs and repeatable opponent timing. Manual play uses the GT's random byte and timer. Both paths use the same hit detection, recovery, damage and scoring rules.

Lee retreats and ducks against Wang, counters three weapons each from Tao, Chen and Lang and jumps to answer Mu's dive. The routine uses six attack animations and three timings for flying kicks. Lee finished the Mode 1 demo with 79,000 points. The VGA test also checks the current no-damage choreography. The checks distinguish combat damage from remaining health converted to bonus points after victory.

```sh
node tests/kungfu-controls.mjs
node tests/kungfu-controls.mjs --interrupt
node tests/kungfu-controls.mjs --cancel-bonus
node tests/kungfu-controls.mjs --cycle
node tests/kungfu-vga.mjs m2 demo --raster --save
node tests/kungfu-vga.mjs m1 demo --raster
```

### Projectiles, chains and bonus weapons

```sh
node tests/kungfu-pressure.mjs --tao
node tests/kungfu-pressure.mjs --lang
node tests/kungfu-pressure.mjs --chen
node tests/kungfu-pressure.mjs --bonus
node tests/kungfu-vga.mjs m2 options 3 bonus --raster
```

- Tao's fireballs and Lang's throwing stars used to leave pixels behind when both fighters stood still. The renderer now restores the old background before deciding whether to skip the fighters. The 600-tick tests retreat for 26 ticks, then stand still. They detect projectiles wider than four columns away from the fighters. The former 20 and 50 failures fell to zero in both builds. The checks exclude pixels hidden by fighters.
- The fixed Chen recording measures chain drawing, input backlog and the 300-point flying-kick popup. All seven sampled flying scores were complete in Mode 2. The adaptive controller test plays through Chen and the bonus round. The tests check all eight weapon orientations.
- The PERFECT jingle used to advance a stopped melody by one tick, leaving a pulse channel active. Starting effect 10 alone eliminated the 90 unwanted pulse observations. Both builds showed 65 silent four-channel samples after the jingle and no change in the upper four OUTX bits over the last 35 monitored refreshes.

### Later stages and the gong

```sh
node tests/kungfu-vga.mjs m2 options 4 special --raster
node tests/kungfu-vga.mjs m2 options 4 retry --raster
node tests/kungfu-vga.mjs m2 options 5 win --raster --save
node tests/kungfu-vga.mjs m2 options 5 fly --raster
node tests/kungfu-vga.mjs m2 options 10 win --raster --save
node tests/kungfu-vga.mjs m2 options 16
```

Every five stages, the background palette changes and Lee keeps his score and lives. The four palettes repeat after twenty stages. Stage 00 represents stage 100. Opponents move faster in later rounds. Lang throws one star at a time, and Mu's dive height and decisions are simplified. Full identical-input WebNES comparisons for Lang and Mu remain open.

After defeating Mu, Lee walks to X = 64 and jumps for 25 steps. He strikes the gong on step 14 at NES coordinates (120, 147) and lands at X = 164. Both pulse channels play for 92 ticks and noise for 93. To avoid overwriting the airborne sprite, the GT starts moving the gong after landing, about 24 ticks later than the NES. Tests at stages 05 and 10 detected 57 changes at the gong's edge and verified entry into stages 06 and 11.

### Sprite and controller checks

```sh
python tests/kungfu-sprites.py
node tests/kungfu-vga.mjs m2 hit --save --raster
node tests/kungfu-vga.mjs m2 match --save --raster
node tests/kungfu-loops.mjs m2 50
node --test tests/gamepad.test.mjs tests/audio-queue.test.mjs
```

The sprite test covers 71 cells and 26 mirrored pairs. The batch test cold-boots each round, drives only the controller and runs one unattended demo. Four workers save actual inputs and any suspect frames under `build/kungfu/loops/` by GT1 hash. The checks cover knockdown poses, six leg lifts, stale score pixels, missing fighter colors, sync timing and sprite data integrity.

## NES reference and audio

The reference is the Japanese **Rev 1.4** release. The 16,384-byte PRG and 8,192-byte CHR match the [disassembly at df2c8e55](https://github.com/cyneprepou4uk/NES-Games-Disassembly/tree/df2c8e55e7f13e5792482527db9e7c9e4a84c6e1/Yie%20Ar%20Kung-Fu). The headerless CRC32 is `86CEFC12`. The local NES 2.0 file has CRC32 `41088D5E`, while the disassembly's iNES header gives `0D526208`.

```sh
node games/kungfu/reference.mjs 360
node games/kungfu/reference.mjs 420 wang build/kungfu/match
```

The second command presses Start on frames 30 through 33 and holds Right from frame 285. Replace `wang` with a JSON array of controller bytes for a custom replay. From least to most significant bit the buttons are A, B, Select, Start, Up, Down, Left and Right. An output directory enables 256 × 240 RGBA captures, 2,048 bytes of RAM per frame and a trace of inputs and audio writes.

The converter samples original glyph strokes, tile patterns and sprite outlines. It preserves a blank column in each four-pixel letter and digit. Each character on the arena sign uses an 8 × 8 grid sampled from a 16 × 16 source. Warm yellow highlights and gold edges approximate skin tones within the GT palette. The screenshot and collision tests use the same emulator ROM as regular play.

```sh
node tests/kungfu-audio.mjs
python games/kungfu/build.py --reference
node tests/kungfu-vga.mjs ref demo
node tests/kungfu-replay.mjs
node tests/kungfu-replay.mjs --noise
node tests/kungfu-replay.mjs --round
node tests/kungfu-replay.mjs --win
node tests/kungfu-replay.mjs --tao
node tests/kungfu-replay.mjs --parry
node tests/kungfu-replay.mjs --dodge
node tests/kungfu-replay.mjs --chen
node tests/kungfu-replay.mjs --demo
node tests/kungfu-replay.mjs --pictures
python tests/kungfu-pictures.py
```

Only the reference build uses the NES demo instruction table at `$D70A–$D732`. The release builds use the five-fight musical demo. Reference tests compare attack timing, health, scores, projectiles, chain links, selected pixel regions and audio registers. Different enemy decisions can cause the same inputs to diverge. Comparisons after a win align the final hit of each successful replay.

The music test checks 1,792 ticks on each pulse channel, covering 97 and 121 note writes. The noise test compares all 64 starting positions. The generated `noise-ab.wav` alternates WebNES and GT recordings of hits and damage. The clips are normalized separately for timing and timbre comparison. The GT waveform and noise generator still sound different from the NES. Physical audio output remains untested.
