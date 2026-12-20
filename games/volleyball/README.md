# Attack 4 Volleyball · Engineering notes

The Gigatron game **Attack 4 Volleyball** is based on the Japanese **MSX1** cartridge **Attack Four Volleyball**. We used the same cartridge dump in WebMSX to capture the original graphics and sound and to check the port against the [MSX reference](#msx-reference).

[Player guide and screenshots](../../README.md) · [Build instructions](../../README.md#build-and-run) · [Test commands](#reproduce-the-checks) · [MSX reference](#msx-reference)

The acceptance target for this branch is **Mode 1 at 30 updates per second** on the unmodified Gigatron **128k7s8** ROM. The game uses Mode 3 briefly during initialization and switches to Mode 1 for the title and play. The 160 × 120 display has three lit scanlines in every group of four.

[Preview 1](https://github.com/denjhang/Gigatron-Dev/releases/tag/volleyball-2026.12.21-preview.1) ships the **51,302-byte** playable `volleyball.gt1`. Its SHA-256 is `e5cf80ff46e47ac86b8aa1e6baea30232ed96a6bb439232ccc4eeefc524d7a51`. The cartridge, reference GT1, maps, WebMSX captures and sound recordings stay local.

## A rally from the inside

| Receiving a return | Setting up a spike |
| --- | --- |
| ![Incoming ball, shadow, receiver arrow and floor target](screenshots/receive.png) | ![A pass transfers the arrow to the player near the net](screenshots/pass.png) |

[game.c](game.c) runs the match as a sequence of service, rally, point and match-result states. Start can pause a serve or a rally. Returning from pause resets the timing reference so the game never tries to simulate the time spent paused.

1. **Service.** The back player steps out of formation to serve. A or B starts a human serve. The CPU waits 32 updates, about one second.
2. **Selection.** For an incoming shot, the team member with the smallest sum of horizontal and vertical distances to the target becomes the receiver. The first player in lineup order wins a tie. A manual pass targets the front player's home position, or the upper teammate's home position if the front player just made contact.
3. **Movement.** The human receiver moves two horizontal pixels and one depth pixel per update. Diagonal movement applies both. The arrow follows the player, the brackets mark the target and the shadow follows the ball's ground coordinates.
4. **Flight.** The engine interpolates horizontal position and depth with six fractional bits. It tracks height in MSX units and scales it by 5/8 for display. The change from ascent to descent follows the cartridge routine at `5ED1`.
5. **Contact.** Once the receiving window opens, the player must be within nine horizontal pixels and six depth pixels of the ball. The ball must still be at least five height units high. A shot button stays buffered for five updates including the press. A low crossing within three pixels of the net center fails below 23 height units.
6. **Return.** A passes on the first two contacts. B attacks after a pass. On a first touch B returns immediately. The CPU can pass or return on its first contact, then spikes after a pass. Its reaction delay rises from three updates on an ordinary return to six through nine on a spike.

| Shot | Earliest contact | Time at 30 Hz | Base height | Initial rise parameter |
| --- | ---: | ---: | ---: | ---: |
| Serve or normal return | 20 updates | 0.67 s | 24 | 10 |
| Pass | 18 updates | 0.60 s | 24 | 9 |
| Spike | 12 updates | 0.40 s | 42 | 4 |

A shot's horizontal distance plus its change in depth determines its power. The game raises the launch height by three times the extra downward speed and applies that speed on the last three steps before contact. This keeps the scheduled contact height and time unchanged. The extra speed ranges from 0 to 1 for a pass, 0 to 2 for a serve or return and 3 to 5 for a spike. A late receiver has less time to recover on a hard shot.

The scoreboard tracks points and sets separately. Only the serving team earns a point for winning a rally. Winning as the receiver transfers the serve. A two-point lead at 15 or higher closes a set. Winning three sets ends the match. In the deuce test, 14–15 keeps play going and 14–16 starts the next set.

### Match, exhibition and replay

The live game calculates movement, shots, CPU decisions and scoring on the Gigatron. The three exhibition rallies feed planned shot targets into the same engine. The front player can jump to challenge a spike in the exhibition, but the jump does not alter the ball's path. The third rally leaves the score tied at 1–1.

The exhibition highlights the red receiver and her target. Four white lights represent movement or aim. A yellow light means A and a cyan light means B. The game previews the planned button just before a hit and holds it for about five updates after contact. The movement and aim lights illustrate the nearest equivalent controls for the planned shots. In manual play the same lights track the controller. The lower right shows both set counts in team colors. The panel stays in place between points, when the third rally loops back to the opening serve and when the player takes over. Keyboard shortcuts belong to the emulator.

The build also creates `build/volleyball/reference.gt1` for the WebMSX comparison test. That image plays frames 1550–2399 after the title using 425 motion updates and 850 audio updates. The playable `build/volleyball.gt1` omits the replay stream and loops the live exhibition until Start, A or B begins a match. Two-player support, the original option menus and the original pause sequence remain unimplemented.

## Graphics and audio

[build.py](build.py) samples the cartridge artwork at 5/8 scale and adjusts the court, stands, referee, substitutes, player faces, shoes, net tape, lines and ball at the target resolution. The title uses the 64 × 9 Gigatron wordmark from the Kung Fu port. The English lettering combines the cartridge's V and lowercase strokes with new glyphs on the same ten-row grid. The bottom credit includes a new 6 × 7 ampersand.

| Asset | Dimensions | Use |
| --- | --- | --- |
| 24 player poses | 10 × 15 each | Two frames per team for returns, serves, footwork, celebrations, passes and spikes |
| Ball | 5 × 5 | Fixed white and gray silhouette with 21 opaque pixels |
| Shadow | 5 × 3 | Ground position independent of height |
| Receiver arrow and target | 5 × 3 each | Active player and expected contact point during manual play |

![Player sprites in two rows with two frames of each action per team](screenshots/poses.png)

The sprite sheet shows the red team above the white team. Read the pairs from left to right for service, movement, a direct return, a pass, a spike and a celebration. The screenshot test exports this sheet from the build's pose data alongside the nine VGA captures.

[draw.s](draw.s) keeps a redraw bit for each player. Movement and contact in the same update share one redraw. It checks overlap within each team, restores backgrounds in reverse order and draws the changed layers. The ball, shadow and markers have separate backups. Only the comparison build prepares the 188 replay patches during the title.

| Net challenge | Celebration |
| --- | --- |
| ![The two front players jump at the net during the opening exhibition](screenshots/block.png) | ![Four players facing the crowd with hands raised and faces visible](screenshots/cheer.png) |

Both celebration poses are prepared in hidden framebuffer columns with overlapping teammates already composited. The renderer swaps the whole group after the scan passes it. Eyes, cheeks, mouth and chin stay aligned. Restoring the court uses its saved background and keeps all 120 display rows independently mapped through scene changes.

[audio.s](audio.s) plays four channels in phase. The builder integrates WebMSX mono output into 64 samples per refresh. The interrupt preserves in-flight BLIT and COPYN operations and changes wavetables at a consistent scan position. The captured excerpt keeps its original audio timeline. Matches and exhibitions trigger sampled effects on serves, digs, spikes, referee calls and celebrations. There is no added music.

The playable GT1 uses 15 contact sounds derived from the cartridge. Serves have three levels. Passes, direct returns and spikes each have four. The builder changes playback speed and peak level before packing the wavetables. A fast incoming ball adds one level to the next hit at a downward speed of 10 height units per update, or 9 for a spike off a pass. The interrupt still plays 64 samples per refresh. Referee calls and cheers use their original waveforms.

The impact test samples Gigatron OUTX once per horizontal sync and measures the first two refreshes of each contact after removing the mean. Across the 36 exhibition hits, the RMS values for passes ranged from 13.27 to 21.42 in output units. Spikes ranged from 39.84 to 49.45. Listen to `build/volleyball/impacts.wav` for examples in order of serve, pass, return and spike. One common gain preserves the differences between hits.

## Measurements

### Browser playback

The current build (`e5cf80ff`) ran for 144.442 seconds in a visible Chromium 149 tab. With the controller idle, the game played 15 rallies across five exhibition loops. Web Audio stayed suspended. The measurements below cover active rallies and use the browser clock. The [impact test](#reproduce-the-checks) measures the audio separately from the Gigatron output.

| Loop | Game updates/s observed | Complete ball moves/s | 95th percentile court interval | Longest court interval |
| --- | ---: | ---: | ---: | ---: |
| 1 | 29.950 | 28.929 | 38.7 ms | 83.1 ms |
| 2 | 29.960 | 28.990 | 38.3 ms | 73.3 ms |
| 3 | 29.946 | 28.875 | 38.6 ms | 64.0 ms |
| 4 | 29.848 | 28.930 | 38.5 ms | 65.9 ms |
| 5 | 29.953 | 28.983 | 39.0 ms | 70.3 ms |

The final loop matched the first within 0.01 updates/s. The canvas had 18 gaps longer than 51 ms across the five loops. Only complete ball images count toward the motion column, so a partially drawn or obscured ball can extend the interval between detections.

#### Earlier match test

The 303-second browser run below used the earlier build with SHA-256 starting with `31e83fda`, before the new title and tutorial lights. The current build's controller, guide and replay measurements appear under [visual and sound checks](#visual-and-sound-checks).

A visible Chromium 149 tab on Windows ran the regular web emulator for **303.372 seconds**. The controller played three sets, restarted the match and continued for another 800 refreshes. The tab stayed visible throughout. Web Audio stayed suspended, so this run used the frontend's wall clock. It measures silent playback. The audio comparisons below use the emulator's OUTX samples.

| Segment | Active rally time | Game updates/s observed | Court changes/s | Complete ball moves/s | 95th percentile court interval | Longest court interval |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Set 1 | 38.300 s | 29.504 | 46.658 | 26.945 | 38.0 ms | 114.4 ms |
| Set 2 | 34.661 s | 29.659 | 47.691 | 27.120 | 37.0 ms | 315.5 ms |
| Set 3 | 34.511 s | 29.875 | 49.405 | 27.151 | 35.8 ms | 58.5 ms |
| After restart | 5.495 s | 29.847 | 44.770 | 28.391 | 36.1 ms | 50.1 ms |

The test reads the canvas at each `requestAnimationFrame` callback, with intervals measured by `performance.now()`. It counts changes between consecutive rally samples and excludes pauses between rallies. The full run had 38,617 callback intervals, averaging 127.51 callbacks/s, with a 5.99-second gap during startup. Callbacks are opportunities to paint. They cannot certify individual physical monitor refreshes.

- **Game updates** count changes in the game's completion counter visible at those callbacks. Several completions between samples count once.
- **Court changes** count a change to any sampled pixel in rows 25–94. The players, markers and ball can change on different scans during a single game update, so this rate can exceed 30.
- **Complete ball moves** count distinct positions where all 21 ball pixels match at one of the five most recent positions. Incomplete images and repeated positions do not count. The test could not identify the complete ball in 1,235 of 14,261 samples. That makes this a conservative motion measure.

This run showed no progressive decline across sets. The second set still had a 315.5 ms gap between court changes. The restart sample is shorter than a full set. Canvas readback and other work on the host may affect timing.

### Game clock and pacing

The Node tests use the browser emulator's CPU and GT1 loader with the standard ROM. A refresh takes 521 scanlines of 200 clocks each, about 60 Hz. The pacing test samples the completion counter every scanline. It excludes service waits, dead balls and menus, then compares the sprite layers against the expected court every eighth update and whenever an interval exceeds 50 ms.

The long-run comparison below predates the tutorial lights.

| Controller test | Before | After the pacing update |
| --- | ---: | ---: |
| Sustained pursuit over 20,500 refreshes | 28.852 updates/s | 30.000 updates/s |
| Pursuit intervals over 50 ms | 1,147 / 9,741 | 34 / 10,129 |
| Pursuit 99th percentile | 71.4 ms | 44.9 ms |
| Peak backlog in refreshes | 14 | 2 |
| Clock resets | 57 | 0 |
| Intervals over 50 ms across three sets and restart | 222 / 3,308 | 27 / 3,310 |

Three consecutive sets averaged **29.923, 29.908 and 29.907** rally updates/s. The first segment after restart averaged **29.894**. The earlier build also held its average on short rallies. Repeated reversals, overlaps and contacts during long rallies caused the largest backlog. The optimized renderer waits for the second refresh before publishing a new ball position on light frames. If it has already lifted the ball to repair an overlap, it restores it immediately.

### Visual and sound checks

| Check | Observed result |
| --- | --- |
| Idle title and transitions | The title appeared on refresh 6. Transition began on refresh 305, or 300 refreshes after directional input ended. Starting during a later loop retained the panel. |
| Exhibition | 585 steps over 1,172 active refreshes, about 29.95 updates/s. All eight players participated in 17, 7 and 12 contacts with 12 spikes and 11 block attempts. The loop returned to service on refresh 2,025. |
| Tutorial | Five consecutive loops averaged 29.98 updates/s each between completed rally steps. Across 2,950 updates, 1,480 tracked the red receiver. All six input lights worked in every loop and after switching to manual control. |
| Celebration | 354 refreshes across three rallies, 21 team pose changes, no incomplete poses or disagreements between the three lit scanlines. |
| Replay renderer | All 425 completed updates matched the enhanced offline composite in the top 95 rows. The first and last were 847.40 refreshes apart, about 30.02 updates/s. Maximum lateness was about 1.1 refreshes. |
| VGA vs. WebMSX | Across 850 scans, rows 25–94 matched 95.035% of the scaled, palette-mapped MSX end-of-frame pixels. The static background contributes to this figure. All three lit scanlines agreed. |
| Ball in replay | Against the first sprite attribute table of each pair, 433 of 518 eligible scans matched all 21 ball pixels at the expected position. Another 83 matched within two updates. Two remained unmatched. |
| Audio | All 850 wavetable indices and all 64 entries in each of 133 non-default tables matched. OUTX sampled at HSYNC correlated at 0.9704 with WebMSX mono after a single 301-sample alignment. At 2.5% of each track's peak-to-peak range, 81 windows were active in both recordings, 83 in WebMSX and 91 on Gigatron. |
| Manual controls | In 4,200 refreshes the controller produced 25 passes and 25 spikes. The 1,587 active updates over 3,182 refreshes averaged 29.92 updates/s. All 1,483 sampled in-flight ball images in memory were correct. The raster matched at least 20 of 21 pixels at a recent position on 3,120 of 3,188 scans. |
| Rules and restart | Start interrupted a spike and an active sound effect during the third rally. The deuce test verified the two-point lead. In the serve-only test the CPU won three sets after a side out, then Start began a new match. |

Fast motion can still produce partial images during a scan. Audio quantization and timing affect the tone. These tests cover the specified input routes and excerpt. Physical hardware and loudspeaker output have yet to be measured.

## Reproduce the checks

Follow the [build instructions](../../README.md#build-and-run) first. Run from the repository root. The comparison script needs NumPy and Pillow and reads the replay test's output.

```sh
node tests/volleyball-sprites.mjs
node tests/volleyball-replay.mjs
python -I tests/volleyball-compare.py
node tests/volleyball-controls.mjs
node tests/volleyball-controls.mjs --idle
node tests/volleyball-controls.mjs --exhibition
node tests/volleyball-guide.mjs --long
node tests/volleyball-impact.mjs
node tests/volleyball-controls.mjs --interrupt
node tests/volleyball-controls.mjs --deuce
node tests/volleyball-controls.mjs --whole
node tests/volleyball-transitions.mjs --quick
node tests/volleyball-transitions.mjs
node tests/volleyball-cheer.mjs
node tests/volleyball-pacing.mjs --long
node tests/volleyball-pacing.mjs --sets
node tests/volleyball-screens.mjs
```

Open `build/volleyball/comparison.png` and compare `WebMSX.wav` with `Gigatron.wav` in the same directory. The script removes the DC offset and scales each recording independently by its peak-to-peak range. Use the files to compare timing and tone. The scaling removes absolute loudness differences. The screenshot test writes nine screenshots and a sprite sheet to `build/volleyball/screens/`. It captures one lit scanline per Mode 1 row from the emulated VGA signal and enlarges each logical pixel to a 4 × 4 square.

### Running the browser test

Run `python -I tests/volleyball-browser.py` and open [the timing page](http://127.0.0.1:18768/?gt1=volleyball.gt1&watch=1&sd=0). Keep the page visible, leave the controls alone and avoid rebuilding during the match. The test server adds a controller and measurement code to the normal web frontend in memory. It leaves the regular game server and GT1 unchanged. The test finishes 800 refreshes after restart and saves `build/volleyball/browser.json`. Stop the test server with Ctrl+C.

For a hands-off test, use [the exhibition timing page](http://127.0.0.1:18768/?gt1=volleyball.gt1&watch=1&sd=0&demo=1) on the same test server. The controller stays idle through the title and 15 rallies. Each entry in the `sets` array of `build/volleyball/browser-demo.json` covers one three-rally loop.

## MSX reference

The original Japanese cartridge is identified by the [MAME attack4 entry](https://github.com/mamedev/mame/blob/master/hash/msx1_cart.xml). The [MSX BIOS call table](https://map.grauw.nl/resources/msxbios.php) helps identify system calls. The tools below are optional for playing the port.

```powershell
$env:GHIDRA_HOME = 'C:/tools/ghidra_12.1_PUBLIC'
$env:WEBMSX_ROOT = 'C:/tools/WebMSX'
$cart = 'C:/games/Attack Four Volleyball (Japan).rom'
python -I games/volleyball/analyze.py --rom $cart
node games/volleyball/reference.mjs $env:WEBMSX_ROOT $cart
node tests/volleyball-sprites.mjs
```

The Ghidra 12.1 analysis uses a compatible JDK, tested with Temurin 26. The independent WebMSX 6.0.8 capture runs under Node.js 24 with the Japanese MSX1 BIOS bundled in that source tree. Both tools write to `build/volleyball/`.

| Local output | Contents |
| --- | --- |
| `attack4.lst`, `attack4.c`, `functions.tsv` | Addressed instructions, pseudocode, entry points and analysis status |
| `trace.csv`, `score.csv` | Ghidra probes of the original flight and scoring instructions |
| `webmsx/trace.json` | Eight players, sprite attribute table (SAT), ball coordinates, writes, frame fingerprints and update counts |
| `webmsx/audio.json` | Sound register writes, sample activity and mono fingerprints from cold boot |
| `webmsx/sample.vram`, `webmsx/sample.gt-index` | Frame 1799 as 16 KiB VRAM and 160 × 120 palette indices |
| `webmsx/title.vram`, `court.vram`, `demo.vram`, `events.json`, `mono.f32` | Capture inputs for artwork, animation and audio |

### Cartridge routines

The cartridge maps to `4000–BFFF`. Subtract `4000` from a CPU address to obtain its file offset. Addresses and tile numbers below are hexadecimal. Starting from the AB header's entry at `4010`, analysis identified 8,668 instructions and 473 function entries including jump stubs. Function names are manual annotations. Indirect calls may remain unresolved. Check the assembly around `67B6` because the decompiler combines neighboring bytes and can omit branches.

| Address | Observed behavior |
| --- | --- |
| `4010 → 41A3 → B000 → 9BE0` | Sets the stack, copies primary slot bits, configures the VDP and loads title data. Three 18-entry tables at B083 specify sources, VRAM destinations and sizes. |
| `8CB2` | Calls 8EB4 and 8E68. EE4F selects demo (1) or match (2). A trigger leads to two selection rounds at 8CE1. |
| `8000 → 8032` | Schedules rallies. Other updates at 545F, 8216 and 8219 mean several calls can fall in the same video frame. |
| `4915`, `522E` | Initialize service. EE6A reaching 4 ends the adjustment. 5264 reads keyboard direction and joystick 1. 52E5 handles the other side. |
| `5ED1`, `5F8B` | EE7A holds activity. EE7B–7D hold X, floor Y and height. EE89 selects right (1) or left (2). EE8A–8D control horizontal motion, initial rise, gravity and depth. 607D advances depth every third move. |
| `601A`, `608A` | Both ball planes share coordinates. SAT Y equals floor Y minus height. The shadow uses floor Y. Display adds one with 8-bit wrap. EE5D controls shadow color. |
| `8815`, `8882` | Scoring requires EEA1 = 2 and EE8F = 0. EE94 values 2/4 award the rally to team one and 1/3 to team two. The serving winner increments EEAE or EEAF. Otherwise EE50 switches service. EE59/5A count sets. |

With initial coordinates (128, 100, 6), horizontal step 4, rise 3, gravity 1 and depth step 2, nine calls in either direction produced heights `6, 8, 9, 9, 8, 7, 5, 2, 0`. EE85 controls ascent and descent and EE88 counts steps within the phase. The first borrow already applies a negative increment. A borrow on landing sets EE9B. The probe intercepts only the video effects of WRTVRM and LDIRVM. Six scoring cases cover service changes, 15–14, the required lead and either team winning the deciding set.

### Sprite and tile layout

At `7086` the cartridge copies 32 bytes from `76B0` to VRAM `3800`. The SAT starts at `1B00`. The four monochrome 8 × 8 patterns are an empty slot, gray ball detail, the white ball and its shadow. Slot 1 takes priority over slot 2. Routine `5FC7` hides the ball by setting Y to BF.

The players occupy the Screen 2 name table at `1800`. EE21–EE30 hold eight little-endian offsets and EE11–EE18 hold player states. Routine 6B27 initializes the lineup, 67B6 converts cells to pixels, 722B writes six tiles at offsets 0, 1, 32, 33, 64 and 65, and 6B70 clears them. Each original pose is 16 × 24 pixels.

| First tiles of the pair | Pattern source | Color source | Loader |
| --- | --- | --- | --- |
| 00 / 06 | 7650 | 7D88 | 6E6F |
| 14 / 1A | 73B0 | 7AE8 | 6E6F |
| 20 / 26 | 75F0 | 7D28 | 6EB5 |
| 34 / 3A | 7350 | 7A88 | 6EB5 |
| 40 / 46 | 7590 | 7CC8 | 6EFB |
| 54 / 5A | 72F0 | 7A28 | 6EFB |
| 60 / 66 | Pointer EE39 | Pointer EE3D | 6F87 |
| 74 / 7A | Pointer EE3B | Pointer EE3F | 6FF0 |

The last two pairs change across the three screen regions. Routine 45FD can recolor them. The cache must account for both pattern and color data. In the excerpt, 16 first-tile IDs produced 27 six-tile combinations. Eleven cells changed pattern or color without changing tile ID. Some snapshots may represent writes in progress.

### Reference capture and rendering budget

[reference.mjs](reference.mjs) runs the WebMSX Z80, VDP, PPI and PSG from a cold BIOS boot with no input, a simplified slot bus and an offscreen canvas. Frames are zero-based. Two runs over frames 1550–2399 produced the same video digest, `e440e3fff3546346838adf47e09590239dfa2117`.

The sound trace covers frames 0–2399. At 112,005 Hz WebMSX processes 1,866 mono samples per frame after truncation. Float fingerprints precede volume scaling and browser resampling. The trace recorded 288 audio register writes and 248 frames with changing sample values. Constant levels count as inactive.

- Reading VRAM after clock 130 of each 228-clock line reproduced all 163,200 active lines across 850 frames. End-of-frame VRAM differed on 299 frames, each with VRAM writes.
- Of 422 frames without data-port writes, 302 had an active ball. Both ball planes and the shadow agreed with RAM in every one.
- Early work drew on the Contra renderer at `adef843` and Kung Fu at `8b7768b`. Scaling 256 × 192 to 160 × 120 gives 5 × 5 tiles and 10 × 15 players. Restoring changed tiles and the old and new sprite bounds before drawing the shadow, ball and detail reproduced all 850 full-frame reference snapshots.
- Of 849 subsequent updates, 460 needed no changes. The mean was 11.29 tiles, the 95th percentile was 48 and the maximum was 69. That maximum covers 1,725 bytes before addressing, compositing and transfer overhead. The 282 decoded tiles used 7,050 bytes before indexing.
- The sprite tests cover 64 alignments, overlap, edge clipping and background restoration. Sampling the original ball directly gives 3–7 gray and 6–10 white pixels depending on alignment. The port uses a fixed silhouette to stabilize brightness.
