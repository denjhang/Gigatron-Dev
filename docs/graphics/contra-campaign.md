# Three stages on the 128K Gigatron

The [four-stage experiment](contra-base2.md) adds Base 2 in a separate GT1 and measures the cost of adding Snow Field.

Local Mode 2 experiment, 2026-12-20, branch `codex/contra-rom`. This uses the locally supplied US cartridge and assembly data. Keep generated ROMs, GT1s, extractions and maps in the ignored build directory. The standard ROM and the release GT1 are unchanged.

## Playing and scope

Select `contra-campaign.gt1` in the updated 128K frontend. Both `gigatron.rom` and `unpack.rom` run the same file. The title starts the automatic demonstration after its final explosion and idle period. For the companion route, enable the demo in Options, return and choose 2 Player. In manual play A jumps, B fires and Start pauses. In the base, destroy the core, then hold Up to advance. Duck under fire and jump over rollers. In Waterfall, climb the ledges and fire upwards.

The Jungle route hands off lives, score, weapon, rapid fire, demo and partner flags. Base 1 has five barrier rooms and the eye encounter. Waterfall has nine screen sections, 48 event records, moving hazards and the summit fight. The demo plans jumps from the collision map. The escort follows the player and uses a spare friendly bullet slot. There are at most two friendly bullets.

The later stages are playable adaptations. Enemy scheduling, collision rules, movement, boss animation, pickup handling and the companion differ from the NES. The later stages use a smaller set of poses and attacks. A maximum of five regular Waterfall actors can be active. The replays do not establish frame or audio parity, sustained 30 FPS, or correct behavior for every manual input. In the continuation, A during the demo starts manual play at Base 1. After Waterfall, Start also replays from Base 1. Reload the GT1 to return to the title because the original program and graphics have been replaced.

## Memory and loader in the first integrated build

The byte counts and scan milestones in this section describe the build before the rendering pass. The current measurements follow below. The loader format is unchanged.

The CPU sees 64 KiB at one time. The bottom 32 KiB remains common. The other 32 KiB window selects a physical RAM bank. The common area hosts the loader, audio interrupt, screen and temporary unpack buffer. Bank 1 holds the running program, bank 2 the current art, and bank 3 the packed continuation. All game execution, decompression and page rotation take place on the simulated hardware.

The 72,497-byte local file ends a conventional GT1 stream with entry `$7e00`, followed by the four bytes `GTB3` and exactly 32,768 bytes for physical RAM `$18000..$1ffff`. This is a local loader extension. A conventional GT1 uploader may ignore or reject the trailer. ROM fallback alone cannot fix that. Use the updated frontend for the campaign. `contra-runs.gt1` remains an ordinary single-stage GT1. The loader validates capacity and trailer length before writing. The stage handoff checks a marker in bank 3. The profiler resets samples and selects the second symbol map when its executable signature appears.

| Bank 3 content | Bytes |
| --- | ---: |
| Header, entry and decoder pages | 768 |
| Base 1 and Waterfall executable with score and tables | 14,844 |
| Base 1 map, atlas and sprites | 6,828 |
| Waterfall map, atlas and sprites | 6,909 |
| **Used** | **29,349** |
| **Free** | **3,419** |

Three stages fit. Another art set of similar size would exceed the free space even before additional code and music. The 3,419 bytes are spare capacity in this layout only. The file has a fixed-size trailer, so reducing bank use does not reduce its download size. The opening art and high program compress separately to 12,018 and 24,954 bytes.

## Color variants

The renderer consumes 8×8 GT cells with a 256-byte pitch. Exact duplicate cells share atlas addresses. For storage the builder splits the atlas into 4×4 cells and assigns each color an index in order of first use. Each record contains a four-byte palette and four bytes of two-bit pixel indices. Renaming colors preserves the index sequence. LZ can reuse these sequences and repeated complete records without a separate dictionary pointer per cell. The builder checks the four-color limit. Maps and sprite spans remain byte-exact.

| Art set | Distinct colored cells | Distinct shapes | Direct LZ | Indexed LZ | Saved |
| --- | ---: | ---: | ---: | ---: | ---: |
| Base 1 | 305 | 267 | 7,554 | 6,828 | 726 |
| Waterfall | 290 | 268 | 7,321 | 6,909 | 412 |

The two stored art streams together save 1,138 bytes. In the first integration, the packed executable grew by 94 bytes and the bank fell from 30,195 to 29,151 bytes. The final card, guard and escort changes consume another 198 bytes. The final bank is 846 bytes smaller than the original build. The savings include rearrangement and two-bit packing as well as pattern reuse.

The stage card stays visible at pages 96 through 116 above the common scratch buffer. Stage setup expands colors once on the vCPU. The live 29,600-byte and 22,077-byte images are checked in full against the original GT-format buffers. No per-pixel palette lookup occurs during play. Waterfall rotates 112 display pages with eight HUD rows fixed. Only the entering strip needs new terrain. On supporting ROMs, object updates use the hidden half of each row and dirty rectangles. The standard ROM uses direct drawing and a portable video table update.

## ROM and regression checks

`SYS_Unpack` at `$fc00` uses ABI 1 feature bit 7 after a `GTR` signature and version check. The two new ROM pages contain the decoder and its state machine. The stream and destination use vT3 and vT2. A zero token ends a block. Tokens 1 through 63 carry literals. A near copy uses two bytes for distances 1 through 2,048 and lengths 3 through 18. A far copy uses three bytes for lengths 4 through 67. The builder uses nonoverlapping references. Use only trusted, length-checked build data. The decoder has no untrusted-stream bounds checker. Without bit 7 the GT1 executes its vCPU decoder. The row and display features are checked independently.

| ROM and route | Jungle image ready, scan | Base ready, scan | Waterfall ready, scan | Boss down, scan | Stable row checks |
| --- | ---: | ---: | ---: | ---: | ---: |
| Unpack, solo | 79 | 7,038 | 13,585 | 16,816 | 2,363 |
| Standard 128k7s8, solo | 192 | 7,683 | 13,718 | 16,874 | 2,276 |
| Runs, companion via menu | 192 | 7,371 | 15,226 | 18,973 | 2,708 |

Scans are zero-based samples of 104,200 CPU clocks from GT1 launch. The first image was ready after roughly 1.3 seconds with native unpacking and 3.2 seconds with the portable path. These are load times. The other milestones include input, gameplay and transitions. All routes destroyed the Jungle core, visited rooms 0 through 5, consumed the 48 event records and moved the camera from 1,040 to zero with one life left at the end. Tests compare the loaded images, verify the row mapping between changes and check that bank 3 stays intact. These are emulator results. Physical hardware remains untested.

## Rendering pass on 2026-12-20

The campaign title uses the existing PLAY SELECT line for STAGE 1~3. The game font supplies the letters and digits. A five-column tilde fills the missing character. The two portraits are composed from the background and the original OAM overlay before reduction. The single-pixel irises on source line 137 need separate samples. Small edits at GT resolution strengthen the brows, nose and mouth edges and make the cigarette tip visible. The standalone title is unchanged.

The first trace showed that the Waterfall terrain strip accounted for 1.4% of vCPU fetches on Unpack, compared with 22.2% in the transparent sprite routine alone. Fetch counts do not measure native SYS execution time. The following changes were tested with complete CPU replays.

* The renderer keeps the common prefix of the ordered sprite stack. The first difference restores the remaining saved rectangles in reverse order. A camera change drains the stack before reusing a row. Each rectangle crossing page 127 splits into a bottom and top piece. The same code handles clipping on both ROMs.
* Each climb inserts just the exposed pixels. The strip ends at the next tile boundary or at the page wrap. The eight status rows stay fixed. Unpack and Runs use SYS_MapRows. On the standard ROM, two COPYN operations copy a 224-byte slice of a doubled page list instead of stepping through 112 rows in a loop.
* Sprite offsets are aligned so the two-byte header never starts in column 255. On supported ROMs SYS_Runs draws ordinary spans and the mixer uses SYS_Tones and SYS_Sustain. The standard ROM executes page-local vCPU7 drawing routines for nine common Base poses and fourteen Waterfall poses. Wrapped sprites keep the portable drawing path. A build check ensures both sound effects remain in the same mixer page.
* The base wall is retained through ordinary movement. Damage, flashing and deaths invalidate the cache. A target mask per coordinate projects the original seven hit boxes onto X and Y. Their intersection preserves the first live target. Both shot groups use the same signed vCPU movement routine with separate clipping bounds.
* A common vCPU routine checks whether the IRQ frame counter has advanced before saving the link register for music. Unchanged controller samples skip the edge tests. Music and effects still advance by every elapsed IRQ tick.

The new file is 72,543 bytes. Bank 3 uses 31,996 bytes, including 768 bytes of bootstrap, 15,689 bytes of compressed program and tables, and art streams of 7,601 and 7,938 bytes. It has 772 bytes left. The precompiled sprite routines trade storage for speed on the standard ROM. The indexed art still saves 1,136 bytes over compressing these same expanded resources directly.

### Measured solo performance

All figures use the same Mode 2 campaign and the same full attract route. The GT1 SHA-256 is `a850e48e12f172a1af9ddfe34a45eeab3dd68ad8073137a68dbe50930f81d68d`. The clock is 6,250,000 Hz with 104,200 clocks per sample. A gameplay draw is an increment of the game's render loop counter. The title measures actual horizontal offset steps. The 30 FPS target remains open on both ROMs.

| Segment | Unpack before | Unpack now | Stock before | Stock now |
| --- | ---: | ---: | ---: | ---: |
| Title slide | 31.19 | 31.19 | 31.08 | 31.19 |
| Jungle through core | 27.06 | 27.27 | 20.57 | 20.88 |
| Base 1 with transitions | 9.35 | 21.31 | 10.21 | 21.07 |
| Waterfall with boss | 11.62 | 20.08 | 11.90 | 19.65 |
| Climb only | 12.43 | 19.99 | 12.52 | 19.49 |
| Summit only | 9.34 | 20.40 | 10.01 | 20.09 |
| **Three stages combined** | **16.08** | **24.22** | **14.59** | **20.70** |

The combined rate divides the sum of gameplay draws by the sum of gameplay seconds. It excludes ROM boot, loading, the title, idle menus, stage cards and post-victory sequences. Climb and summit are subdivisions of Waterfall. The final solo counts were 3,935 draws in 9,747 scans on Unpack and 3,546 draws in 10,273 scans on stock. From launch through the summit kill, including waits, the two runs took 11,934 and 12,656 scan intervals.

| Changed playfield images per second | Jungle | Base 1 | Waterfall | Combined |
| --- | ---: | ---: | ---: | ---: |
| Unpack | 27.02 | 21.07 | 18.60 | 23.73 |
| Standard | 20.75 | 20.83 | 18.20 | 20.30 |

The image counter compares consecutive 128×112 playfields and excludes the HUD. Jungle is sampled on observed counter changes once per video scan, so more than one update in a scan can count as only one image. The continuation is sampled after publication. Identical poses during deaths and short pauses count once. These measurements describe emulated RAM. They cannot exclude every scanout tear on physical hardware.

The pixel test reconstructs the Waterfall terrain from the map and overlays the raw span lists in stack order. It checks every playfield pixel against published video RAM, including the wrap. The two solo routes each matched all 626 checked images (8,974,336 pixels), with 252 wrapped sprite instances each. The Runs companion test matched 594 images with 276 wrapped instances. The test checks the compositor using the game's own actor positions. Separate assertions cover the title glyphs, both portrait eyes, the cigarette tip, the row ring, live art, all rooms, progression, boss completion and the integrity of bank 3.

### Companion route

| ROM | Jungle | Base 1 | Waterfall | Combined draw FPS |
| --- | ---: | ---: | ---: | ---: |
| Unpack | 20.90 | 18.94 | 16.80 | 19.54 |
| Runs | 20.90 | 18.94 | 16.80 | 19.54 |
| Standard | 15.71 | 18.84 | 16.82 | 16.74 |

All three companion routes used the menu and controller input. Each completed the summit fight and passed 594 Waterfall image checks. The stock and Unpack solo routes also cleared all three stages. The campaign leaves little room for new code. Further optimization should target actor and projectile overlap in Jungle and the number of bytes saved, restored and published per moving actor in the continuation. The campaign does not reach a sustained 30 FPS.

## Reproduction

Run in the research worktree with the local project at `../../..`, its pinned GLCC installation, the supplied archives under `games` in that project and the pinned ROM source in `.local/rom/source`. The prefix is an intermediate image.

```sh
python -I rom/experiments/column.py --source ../../../.local/rom/source --unpack
python -I games/contra/opening.py --project ../../.. --modes 2 --runs --campaign
python -I games/contra/campaign.py --project ../../.. --preview
node --test tests/*.test.mjs
node tests/contra-campaign.mjs unpack --capture --pixels
node tests/contra-campaign.mjs stock --pixels
node tests/contra-campaign.mjs unpack --mate --pixels
node tests/contra-campaign.mjs stock --mate --pixels
node tests/contra-campaign.mjs runs --mate --pixels
python -I emulator/runjs/serve.py --port 8769 contra-campaign.gt1
```

For the standalone Jungle build omit `--campaign` from the opening build command. Copy `contra-runs.gt1` and `contra-runs.gt1.map.json` from the parent project's build directory into the worktree build directory. Use `node tests/contra-opening.mjs build --runs --demo --profile --badge-faces --rom-lab=unpack`. The badge regression samples the six-by-five face after drawing. It includes both item slots and the formerly clipped high R drops. The correction clamps only the visual position and restores the letter after drawing overlapping actors. It leaves collision coordinates unchanged.
