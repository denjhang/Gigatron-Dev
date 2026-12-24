# GT Kung Fu · Build and test guide

[Preview 7 with both GT1 files and source](https://github.com/denjhang/Gigatron-Dev/releases/download/kungfu-2026.12.24-preview.7/GT-Kung-Fu-128K7-2026.12.24-preview.7.zip) · [Controls](../../README.md#controls) · [Main screenshot gallery](../../README.md#mode-1-screenshots) · [Frame rates](#performance)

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

For Preview 7, [select GLCC 2.7](#glcc-and-the-128k-memory-map) before running the commands below. The shared 2.6.37 installation in the example layout is optional when you set `GLCC_ROOT`.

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

### GLCC and the 128K memory map

Preview 7 was built with [GLCC 2.7 at bc2964fa](https://github.com/lb3361/gigatron-lcc/commit/bc2964fa0c8db2c4ee850400c102c26c059e4e5b). To reproduce these binaries, set `GLCC_ROOT` to the directory that contains `lib/gigatron-lcc/glcc`. The game build sets `LCCDIR` for the compiler process so the Python driver finds the matching tools on Windows.

If `GLCC_ROOT` is unset, the build falls back to GLCC 2.6.37 in the shared toolchain directory. That version reproduces Preview 5. To build Preview 7 with GLCC 2.7 installed under `build/glcc-current`, run these commands in PowerShell from the project root.

```powershell
$env:GLCC_ROOT = (Resolve-Path ./build/glcc-current).Path
python games/kungfu/build.py
python games/kungfu/build.py --mode 1
node tests/kungfu-controls.mjs --stack
node tests/kungfu-controls.mjs --mode1 --stack
```

**The game requires 128K7.** The linker uses `-map=64k` for the address space visible to the CPU. The drawing routines switch the upper 32 KiB explicitly. Bank numbers below refer to the two bank select bits of the expander.

| Memory | Contents |
| --- | --- |
| Common RAM below `$8000` | Startup, bank switching routines, interrupt entry and video memory. The linker leaves `$0800-$7fff` to the game. |
| Bank 1 | Main program, game state and C stack. The stack grows down from `$fffc`. |
| Bank 2 | Title and arena rows, opponent graphics and saved sprite cells. |
| Bank 3 | Poses, reflected sprites, masks and demo inputs. The playable builds also copy the audio code and data at `$c800-$dfff` here for interrupt access. |

### How the loader fills the banks

The GT1 contains the program and a packed set of graphics and demo inputs in the low video pages. Before the title appears, `load_rows` expands the narrow title rows and copies graphics to bank 2. `init_masks` loads masks and inputs into bank 3, builds reflected poses and copies the audio routines and tables. The interrupt entry stays in common RAM. The music code uses the same addresses in banks 1 and 3, so entering an interrupt while reading sprite data does not require a bank switch.

### What changed in Preview 7

Following [LB3361's suggestion](https://forum.gigatron.io/viewtopic.php?p=4897#p4897), [build.py](build.py) generates `build/kungfu/memory.h` for the stock GLCC 2.7 `64k` map. It uses `#pragma glcc segment` to reserve video storage, the boot check and the stack page, and `#pragma glcc initsp(0xfffc)` to set the stack. The compiler registers the pragma handler after it starts reading C declarations, so [game.c](game.c) includes this header after the system headers. Each page below the audio mirror in the main code region has a separate segment to keep GLCC 2.7 from placing a constrained function below its lower bound.

C placement attributes and assembly `PLACE` directives keep the bonus routine and mirrored audio in their original ranges. The build checks the output of `--segments` and saves it in the `segments` field of each GT1 map. The archive includes both linked layouts in `reports/kungfu.gt1.segments.txt` and `reports/kungfu-mode1.gt1.segments.txt`. Segment ends are exclusive. Fragment ends in the text reports are inclusive.

The separate GLCC `128k` map would place the stack at `0x7ffc`, inside this game's video allocation. The routines in [draw.s](draw.s) save the bank selection in R23 and restore it before returning. They do not use the C stack while another bank is active.

The build checks the startup instructions, reserves `$ff00-$ffff` and checks every fragment of the mirrored audio symbols. The two stack tests sample the stack pointer at vCPU instruction boundaries for 650 refreshes from boot. They cover the title, both expansion banks and the start of the demo.

### Source map

| File | Responsibility |
| --- | --- |
| [game.c](game.c) | Combat, controller input, enemy behavior, scoring, stage transitions and demo choreography |
| [choreography.py](choreography.py) | Demo controller sequences grouped by opponent speed and throwing pattern |
| [draw.s](draw.s) | Sprite drawing, background restoration and timed screen transfers |
| [audio.s](audio.s) and [music.py](music.py) | Music data conversion, playback and effects |
| [sample.py](sample.py) and [menu.py](menu.py) | Sampling NES artwork, glyphs and menu graphics |
| [reference.mjs](reference.mjs) | WebNES input playback, frame capture and APU register traces |
| [build.py](build.py) | Asset conversion, compiler invocation, memory layout and GT1 packaging |
| [screenshots.mjs](screenshots.mjs) | Capture of the web emulator's VGA output |

## Performance

Both Preview 7 binaries match Preview 6 byte for byte. The new opening captures matched the previous reports exactly. The ten-minute capture, controller routes and stage wrap reports come from Preview 6 and carry the same GT1 hashes. The target is one fighter animation update every two game ticks, or about 30 updates per second. A VGA refresh takes 104,200 cycles at 6.25 MHz, giving 59.98 Hz. The two short captures cover the first 9,799 refreshes. The long capture follows the same demo for ten minutes. The table includes only active gameplay and excludes introductions, knockouts, results and scene changes.

| Measurement | Mode 2 opening | Mode 1 opening | Mode 1, 10 min |
| --- | ---: | ---: | ---: |
| Active refreshes | 5,287 | 5,337 | 18,765 |
| Logic ticks per second divided by two | 29.92 | 29.65 | 29.77 |
| Arena changes outside hit pauses | 27.82 fps | 18.39 fps | 17.77 fps |
| Arena changes including hit pauses | 20.43 fps | 16.22 fps | 15.37 fps |
| Fights only, including hit pauses | 19.74 fps | 16.54 fps | 15.56 fps |
| Bonus round only | 24.79 fps | 14.20 fps | 14.33 fps |
| Peak backlog in ticks | 14 | 28 | 36 |
| Monitored transfers | 3,619 | 2,012 | 6,755 |
| Continuous music intervals checked | 7,847 | 7,929 | 29,028 |
| Sound effect updates checked | 2,090 | 2,200 | 8,066 |

The [pressure test](../../tests/kungfu-pressure.mjs) compares rows 48 through 95 of the 160 × 120 arena with the previous VGA refresh. A changed pixel counts that refresh once. Dividing by the time spent in each group gives its visible change rate. A moving chain can register changes while Lee holds a pose. Hit pauses reduce the average. Compare the opening columns to isolate the effect of video mode. The longer capture includes faster opponents and different bonus patterns.

The backlog is the difference between the interrupt tick count and the last processed combat tick. It excludes browser and display latency. Mode 2 buffers 32 input samples and Mode 1 buffers 64. A larger queue protects pending inputs, though the player can still feel a delay while the game catches up.

- **Mode 2** combines half steps within a pixel column, reuses the background under a stationary chain and redraws only the affected area when a fireball or throwing star moves. It draws the bonus round every two ticks.
- **Mode 1** keeps sampling input each tick. Under load it combines some consecutive airborne, walking and diving frames while preserving the first rising pose and impact. It also draws fewer bonus frames. The extra lit scanline leaves less time for the CPU to compose and transfer graphics.
- **Mode 3** is used only to load graphics while the screen is blank at startup. The playable modes share the same pixel grid.

Mode 2 remains the smoother build. The ten-minute Mode 1 capture averaged 17.77 visible changes per second outside hit pauses. The peak backlog reached 36 ticks.

None of these three runs detected a monitored transfer split across refreshes, inconsistent lit scanlines, a missed music interrupt or a missed effect update. Music checks exclude intentional silence between tracks. These are emulator checks and cannot rule out every possible overlap or measure physical speaker latency.

### Reproduce the measurements

Build both versions first. Run the commands in a second terminal if the web server is still running.

```sh
node tests/kungfu-pressure.mjs --demo
node tests/kungfu-pressure.mjs --mode1 --demo
node tests/kungfu-pressure.mjs --mode1 --soak
```

The reports are `pressure-demo.json`, `m1-pressure-demo.json`, and `m1-pressure-soak.json` under `build/kungfu/`. The ZIP includes copies in `reports/`. Each records the GT1 hash. In `groups`, compare `play` with `normal` to see the effect of hit pauses. The `fight` and `bonus` groups split the same active period by scene. These two ways of grouping the data overlap.

Run `node tests/kungfu-pressure.mjs` or add `--mode1` for the separate controller stress route. It selects stage 99 through Options and sends real button inputs. The full demo wrap test below starts from a cold boot at stage 01.

### Title and score regressions

| 200 points on frame 854 | 300 points on frame 1078 |
| :---: | :---: |
| ![A complete 200 above Wang](screenshots/score-200.png) | ![A complete 300 above Wang](screenshots/score-300.png) |

The title used to restore five full rows separately. On Mode 1 refresh 339, only the top three rows of LEVEL 1 had reached the display. All three lit scanlines still agreed within each row, so the old check missed the tear. A single timed copy now restores the 28 × 5 label. The [cold-boot test](../../tests/kungfu-text.mjs) checks all five blinks of each difficulty in both modes, including the shape of the R in SCORE and the menu digit columns.

The floating 2 now uses the only source row with the upper left stroke of NES tile $D3. The HUD and menu share the same sampled digits and R. Mode 1 stores each complete score in a 12 × 5 cell. The fighter compositor includes the two overlapping score rows when it redraws a grounded opponent. The jump renderer combines four steps only near the apex to keep the copy inside its 20-row work area. Previously, a 21st row could leak into the left margin and appear four times.

```sh
node tests/kungfu-text.mjs
node tests/kungfu-pressure.mjs --mode1 --soak
```

The second command runs for ten emulated minutes with no controller input. It recorded 35,988 VGA refreshes, 20 consecutive wins and 4 perfect bonus rounds. All five title label restores were complete. The probe checked 849 samples of 100 points, 706 of 200 and 327 of 300. It samples the middle of a grounded popup's lifetime and excludes airborne overlaps. See `m1-pressure-soak.json` for `bonusHits`, `damageAtKO` and `missingDigits`.

The audio check follows the melody interrupt only while enabled. The raw `late` counter also counts long pauses between tracks. All 140 post-jingle refreshes had a constant output on the four audio bits of OUTX.

### Mu and the right wall

When Mu retreats to X = 216, his 30-column cell starts at column 112. The two blank columns at the end used to erase the pillar at columns 140 and 141. The renderer now clips full and partial transfers at column 140. [The wall test](../../tests/kungfu-wall.mjs) selects stage 05 from Options. It walks Lee toward Mu, then repeats the encounter with jumping inputs. It compares all four pillar columns on rows 52 through 95 against the arena and checks the lit passes separately.

```sh
node tests/kungfu-wall.mjs
```

The two modes produced 3,746 complete samples, including 600 while Mu was diving and 273 with Mu at the edge. These counts can overlap.

### Capture the screenshots

```sh
node games/kungfu/screenshots.mjs
```

The script loads the Mode 1 build, leaves the controller idle and saves ten 640 × 480 PNGs to `games/kungfu/screenshots/`. The `frames` table maps VGA frame numbers to filenames. The capture checks the scanline pattern and writes the emulator's original pixels without cropping or retouching.

## Gameplay and regression tests

### Continuous demo

After 300 idle refreshes at the title, the demo starts with music. Holding a direction delays the countdown. The demo uses scripted inputs and repeatable opponent timing. Manual play uses the GT's random byte and timer. Both paths use the same hit detection, recovery, damage and scoring rules.

Lee retreats and ducks against Wang, counters three weapons each from Tao, Chen and Lang in the first five fights and jumps to answer Mu's dive. He uses six attack animations and three timings for flying kicks. Both modes reached 79,000 points on the first five stages. The next stage is 06. The six-digit score wraps at one million, and demo scores never update the player's high score.

The 20 rounds use eight groups of controller recordings. Opponent speed and the order of Lang's throws determine the group. Each group contains one sequence per opponent. The bonus controller reacts to the closest incoming weapon. It steps left during rounds 1 through 7 and right during rounds 8 through 11 to separate close pairs. After stage 00 the demo resets the difficulty cycle and continues at 01. The score and lives carry over. Only a button press returns to the title.

On startup, the loader expands 40 narrow picture rows from paired palette indices. The saved space carries 40 controller sequences of up to 40 bytes each. Bank 3 stores them to the right of the mirrored opponent cells. The game loads only the current sequence when the fight begins.

The short `--cycle` test checks the first six victories. The longer `--wrap` test starts at the title, watches 101 knockouts and 20 bonus results, then presses Start to check that the demo exits. In Preview 6 both modes completed the longer test without damage and scored 10/10 in all 20 bonus rounds per mode. The release includes the per-stage results in `reports/pressure-wrap.json` and `reports/m1-pressure-wrap.json`. Those runs check game state. The shorter pressure and VGA tests inspect actual scanout.

```sh
node tests/kungfu-controls.mjs
node tests/kungfu-controls.mjs --interrupt
node tests/kungfu-controls.mjs --cancel-bonus
node tests/kungfu-controls.mjs --cycle
node tests/kungfu-controls.mjs --wrap
node tests/kungfu-controls.mjs --mode1 --wrap
node tests/kungfu-vga.mjs m2 demo --raster --save
node tests/kungfu-vga.mjs m1 demo --raster
```

### Chen and the overhead chain

In the Japanese Rev 1.4 game, the chain spins over Chen's raised hand. The PPU changes its length or direction every two refreshes and holds the longest position for four. In the recorded close hit, the overhead links disappear on frame 300 and return on frame 346 as Chen steps back. The extended weapon uses a separate length and collision check.

Earlier GT builds sometimes displayed the empty rows between removing the previous chain and drawing the next one. The renderer now shows a copy of rows 78 and 79 until the new hand and chain are ready. It clears the entire overhead chain for a close strike or hit pause. The counter below measures every lit VGA pass, including the return to the swing after recoil.

```sh
node tests/kungfu-chain.mjs --webnes
node tests/kungfu-pressure.mjs --mode1 --chen
node tests/kungfu-pressure.mjs --mode1 --bonus
```

With no movement input, the opening swing remained visible for all 107 sampled refreshes in Mode 1 and all 132 in Mode 2. Each mode also passed four close hits and four restarts. The fixed flying-kick recording peaked at 10 pending ticks in both modes. The separate controller test beat Chen and countered all ten bonus weapons in both modes. Omit `--webnes` to run just the two GT builds.

### Projectiles, chains and bonus weapons

```sh
node tests/kungfu-pressure.mjs --tao
node tests/kungfu-pressure.mjs --lang
node tests/kungfu-pressure.mjs --chen
node tests/kungfu-pressure.mjs --bonus
node tests/kungfu-vga.mjs m2 options 3 bonus --raster
```

- Tao's fireballs and Lang's throwing stars used to leave pixels behind when both fighters stood still. The renderer now restores the old background before deciding whether to skip the fighters. The 600-tick tests retreat for 26 ticks, then stand still. They detect projectiles wider than four columns away from the fighters. The former 20 and 50 failures fell to zero in both builds. The checks exclude pixels hidden by fighters.
- The fixed Chen recording measures chain drawing, input backlog and the 300-point flying-kick popup. All sampled flying scores were complete in both modes. The adaptive controller test plays through Chen and the bonus round. The tests check all eight weapon orientations.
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

Only the reference build uses the NES demo instruction table at `$D70A–$D732`. The release builds use the continuous musical demo. Reference tests compare attack timing, health, scores, projectiles, chain links, selected pixel regions and audio registers. Different enemy decisions can cause the same inputs to diverge. Comparisons after a win align the final hit of each successful replay.

The music test checks 1,792 ticks on each pulse channel, covering 97 and 121 note writes. The noise test compares all 64 starting positions. The generated `noise-ab.wav` alternates WebNES and GT recordings of hits and damage. The clips are normalized separately for timing and timbre comparison. The GT waveform and noise generator still sound different from the NES. Physical audio output remains untested.
