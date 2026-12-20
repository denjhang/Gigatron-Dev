# Jungle rendering on 128k7s8

The [follow-up drawing audit](contra-render-opportunities.md) compares eight approaches on the unchanged game, including two counterexamples to unconditional background reuse. See the [implementation report](contra-render-implementation.md) for the current renderer.

## Decision for Preview 5

Keep the standard compositor. Copying only the exposed edge of an isolated sprite reduced screen reads in `compose` by 58.4%, but gained just 0.07 completed draws per second in the Mode 2 demo. The experiment also left less stack space. Its GT1 is a local research build.

The baseline is [Preview 5](https://github.com/denjhang/Gigatron-Dev/releases/tag/contra-2026.12.20-preview.5), commit `185b1f5`. All experiments use the same video mode, music, sprite masks, demo input and ROM. All measurements come from the emulator. Rebuilding the default GT1 for Modes 1, 2 and 3 still matches the three release hashes.

## ROM and instruction paths

Rebuilding the project’s verified `Core/dev.asm.py` inputs with the 128K board and 8-bit mix produced a ROM identical to the emulator image. The SHA-256 is `3b3be025f31b1e9158d61b37ef7393e4fcd536f43ce89e707823c307e43c1e59`. The addresses below are native word addresses from that build’s `128k7s8.lst`. They are specific to this ROM.

| Operation | Entry | Native body counted | Source lines in Core/dev.asm.py | Implication |
| --- | --- | --- | --- | --- |
| BLIT | `1748` | `230a–23f3` | 7676–7680, 11383–11668 | vT2 and vT3 supply the destination and source. vAC packs height and width. The routine selects direction and has a six-byte burst path. Every row incurs setup. |
| FILL | `174a` | `224d–22d2` | 7681–7685, 11179–11352 | Width one selects a vertical path that can write four rows per iteration. Retain this for clearing tall scroll margins. |
| COPY, COPYN | `17cb`, `17cf` | `180a–189b` combined | 7852–7874, 7971–8142 | Linear copies advance both pointers across pages. COPYN accepts an immediate count. The source lists 110 cycles for three bytes and 84 for four. Padding a transparent run would overwrite adjacent pixels. |

The [probe](../../tests/contra-render-study.mjs) counts dispatches at the ROM entry and measures executed clocks in each native body. It checks vPC against the vCPU opcode. The instruction at `174a` can execute in the jump delay slot of BLIT, so counting every visit would inflate FILL totals. Body clocks exclude the common dispatcher, time between slices, video scanning, caller code and bank switching. Byte counts describe requested payload, not bus traffic.

The old [ROMvX0 study](128k7-vs-vx0.md) explains the useful ordering rule. A later sprite can save pixels of an earlier sprite, so restoring a batch requires the reverse order and its original physical addresses. The VX0 horizontal scroll instruction adjusts the two ends of a range in the video table. Jungle already publishes an X offset at `0x0111` for its single scrolling region. Incoming terrain, outgoing margins and the player patch still need to reach the display at the right scan phase. This experiment uses only stock vCPU7 instructions.

## What was tested

The original isolated-actor path reads the union of the old and new rectangles, replaces the old rectangle with its saved background and saves the new background. Of 1,190 unions, 68 were completely covered by the old rectangle and 676 exposed only one side. The remaining 446 needed two or more strips. The experiment skips the first read for fully covered patches and copies one strip for single-sided changes. More complex moves retain the full read. X wraps within the video page. The two banked background transfers stay together.

For every composition the probe predicts the entire clean patch from the physical screen and the prior saved background. It compares every byte before the new underlay is saved. All 1,190 baseline patches and 1,195 experimental patches matched. These are separate replays with different draw timing.

| Mode 2 solo, field entry to gate core | Preview 5 | Exposed strips |
| --- | ---: | ---: |
| Logic ticks | 5,002 | 5,002 |
| VGA frames | 5,527 | 5,507 |
| Completed draws | 1,950 | 1,949 |
| Completed draws per second | 21.16 | 21.23 |
| Bridge explosions, draws per second | 15.20 | 15.26 |
| R and L crossing, draws per second | 19.61 | 19.69 |
| Intervals of at least five scans, all | 178 | 173 |
| Intervals of at least five scans, explosions | 43 | 44 |
| Screen bytes read by compose | 203,741 | 84,825 |
| BLIT calls | 31,693 | 31,612 |
| BLIT payload bytes | 1,625,012 | 1,505,914 |
| BLIT body clocks | 25,669,318 | 24,664,836 |
| FILL calls / body clocks | 4,940 / 1,870,427 | 4,944 / 1,871,185 |
| COPY and COPYN calls / combined body clocks | 14,852 + 34,089 / 10,601,325 | 14,892 + 33,997 / 10,614,645 |
| Minimum sampled stack clearance | 158 B | 44 B |

Both runs finished with 20 kills, 3 lives, 950 points and a maximum airborne badge step of four pixels. The experimental solo and companion bridge scans had no missing player frames or edge errors over 900,144 and 1,244,880 edge samples. The stack estimate uses vSP sampled every 32 native clocks in the solo replay. Other input sequences can go deeper.

## Art bank traffic

The smaller patch saved 119,098 BLIT payload bytes overall, but removed only 81 BLIT calls. During explosion scans, 47,304 of the 48,684 bytes moved by `vram_copy` came from `commit`. Only 528 came from `protect`. The screen read in `compose` accounted for 9,960 bytes. Both new variants preserve player protection and the scan deadlines in `edge` and `stream`.

The probe watches actual bank changes inside `sys_ExpanderControl` at native addresses `0d00–0d2f` (Core/dev.asm.py lines 4393–4439). It counts transitions to physical base `0x18000` and excludes temporary scanout changes. It pairs a return to the program bank with the next entry into the art bank if they are less than 12,000 native clocks apart. This threshold identifies candidates. It does not establish that the intervening code can safely run with the art bank selected.

### Batch adjacent transfers

The baseline had 486 short gaps between `rebuild` and the actor's `rect_copy`. Another 150 separated two `move_badge` transfers, including 85 around the R and L crossing. In `--batch`, R13 through R15 pass the saved background destination, source and dimensions to `rebuild`. A four-byte descriptor preserves the source and dimensions while the atlas is read. The item path calls `compose` with a zero union size to restore the old background and save the new one in a single bank visit. The original scan wait and transfer order remain intact.

### Preload bridge backgrounds

The generator for `--decks` applies the terrain changes for four sections on each bridge. It verifies that three center tiles (20, 22 and 23) uniquely identify the resulting 32 × 24 backgrounds. Adjacent top bands share 24 pixels of width. Six 8 × 8 cells cover the three top bands, and 24 cells cover the lower bands. The 30-byte copy list fits in the art padding at `c4e0–c4fd`. At startup 30 BLITs expand it into columns 0–239 of pages `f8–ff` in the art bank. This replaces the single demand-loaded bridge cache. Unrecognized live tiles still use the terrain atlas.

| Mode 2 solo | Preview 5 | Batch | Preload |
| --- | ---: | ---: | ---: |
| Scans / completed draws | 5,527 / 1,950 | 5,536 / 1,953 | 5,527 / 1,942 |
| Draws per second | 21.16 | 21.16 | 21.08 |
| Logic updates per second | 54.28 | 54.20 | 54.28 |
| Art bank visits | 5,031 | 4,404 | 5,015 |
| Minimum sampled stack clearance | 158 B | 102 B | 184 B |
| BLIT calls | 31,693 | 31,784 | 31,412 |
| BLIT payload bytes | 1,625,012 | 1,627,498 | 1,609,684 |
| Intervals of at least five scans | 178 | 181 | 178 |
| Explosions, draws per second | 15.20 | 15.14 | 15.29 |
| Explosions, intervals of at least five scans | 43 | 43 | 42 |
| Explosions, BLIT payload bytes | 197,111 | 196,983 | 184,503 |
| Explosions, BLIT body clocks | 2,725,799 | 2,727,320 | 2,568,802 |
| R and L crossing, art bank visits | 345 | 197 | 345 |
| R and L crossing, draws per second | 19.61 | 19.69 | 19.69 |

Batching cut art bank visits by 12.5% overall and 42.9% at the crossing. The crossing took one fewer scan for the same 86 draws. Preloading cut explosion BLIT payload by 6.4% and BLIT body time by 5.8%. The same 130 draws took 510 scans instead of 513. The savings did not carry through to the full route. Small differences in scheduling change which poses are drawn, so the totals include changes in workload.

### Correctness checks

Both experiments completed 5,002 logic updates with 20 kills, three lives and 950 points. The VGA tests found zero edge errors or missing player frames across 912,240 solo and 1,244,880 companion samples for batching, and 903,168 solo and 1,238,832 companion samples for preloading. Companion demos reached the gate at 15.52 and 15.54 draws per second respectively.

The patch test compared 30 batched actor backups to the rebuilt pixels before painting. It also checked all 6,144 pixels of the eight preloaded bridge states against the live atlas and terrain changes. The replay checked 85 bridge restores and 83 smoke overlays for batching, and 86 restores and 84 overlays for preloading. The preload build passed the black-screen startup test.

## Scroll timing and next target

The probe samples vPC and vSP every 32 native clocks. It matches the two videoY polling loops by instruction sequence and checks their backward branch targets after relocation. Each column below gives a percentage of all samples in that section of the Preview 5 replay. A suspended vCPU instruction retains its address during video output, so the percentages include scanout time. They cannot be interpreted as exclusive CPU cycles or predicted speedups.

| Sampled code | Full route | Explosions | R and L crossing |
| --- | ---: | ---: | ---: |
| `edge` before publishing the scroll offset, polling | 2.19% | 1.92% | 0.54% |
| Other `edge` code | 1.67% | 1.48% | 0.40% |
| `stream` before clearing the water margin, polling | 1.25% | 1.91% | 0.23% |
| Other `stream` code | 8.68% | 7.92% | 1.85% |
| `actor` | 6.23% | 4.24% | 6.28% |
| `rebuild` | 2.95% | 3.23% | 6.73% |

Keep both beam checks. For scrolling, test reuse of the two atlas addresses for each incoming non-sky tile across adjacent columns within the same eight-pixel half. Invalidate them on a terrain change or a half-tile boundary. Compare address setup costs and short BLIT counts separately. For the item crossing, first trace the overlap decisions that force `actor` to rebuild a clean patch. Any change must preserve collectibles behind the player. Continue measuring completed draws, long intervals, stack clearance and actual VGA output on both routes.

## Lessons from other renderers

The [48K Spectrum hardware reference](https://worldofspectrum.org/faq/reference/48kreference.htm) describes a ULA that fetches 6,912 bytes of display data from RAM. The classic machine leaves sprite composition and horizontal scrolling to software. Its bitmap and colour attributes have different granularity. Gigatron also draws actors in software, but spends processor time generating video and sound. Its per-line video table lets the game pan the playfield while the HUD stays fixed.

| Source | Technique | Application to Jungle |
| --- | --- | --- |
| [ZX Spectrum scrolling](https://github.com/ttsiodras/ZX_Spectrum_scrolling) | An m4 macro emits directional Z80 bit-shift routines. | Specialize hot loops at build time. Shifting the whole bitmap would discard the advantage of the GT video table. |
| [z88dk SP1 introduction](https://github.com/z88dk/z88dk/blob/master/doc/target/zx/SP1_01_GettingStarted.md) | Invalidate and redraw character cells occupied by sprites. | Track which actors actually overlap a changed region. Test a small local occupancy mask around the player and drops before committing RAM to a full display list. |
| [CPCtelera hardware scroll example](https://github.com/lronaldo/cpctelera/blob/master/examples/advanced/tilemap_hwscroll/src/main.c) and [CRTC offset routine](https://lronaldo.github.io/cpctelera/files/video/cpct_setVideoMemoryOffset-s.html) | Move the display origin and draw one newly exposed column. | Closest match for the existing scroll path. GT also has to clear the retiring edge and keep scratch pixels outside the visible margins. Its update unit can be narrower than one tile. |
| [Losasso and Hoppe, Geometry Clipmaps, SIGGRAPH 2004](https://hhoppe.com/proj/geomclipmap/) and [GPU Gems 2, chapter 2](https://developer.nvidia.com/gpugems/gpugems2/part-i-geometric-complexity/chapter-2-terrain-rendering-using-gpu-based-geometry) | Refill an incrementally updated window with wraparound addressing. | The transferable idea is the ring and its exposed strips. Jungle already has one level of this structure. The paper's 3D level-of-detail system and GPU timings do not predict GT throughput. |

## Packing vertical tile pairs

The local `--columns` experiment combines build-time specialization with the existing incoming-column renderer. Each 16 × 16 tile normally takes two eight-row BLITs for the current one-to-four-pixel strip. The generator ranks terrain tiles by frequency after the initial 128 pixels. It greedily assigns nonconflicting upper and lower cells to the same X position eight pages apart. A pair already assigned can be reused. The atlas still has 185 unique cells.

The first 19 compatible tiles receive IDs 0 through 18. Sky retains ID 19. Remapping includes the level, change table and restart data. The generator verifies all 368 quadrant references against the original cells. The assembly biases the shape pointer to sky, then uses the sign of the relative tile index to select a single 16-row BLIT or the original two eight-row copies. Actor restoration continues to use the same four quadrant pointers. During replay the probe checks each incoming BLIT against both the live tile map and the destination row, including the lower half of a tall copy.

The original publication window failed the companion VGA test. At camera byte 56, scan 966, the left margin showed two old columns at rows 72–119. The trace showed the second actor copy leaving the lower clear too late. There were 96 mismatched samples. Ending the Mode 2 publication window at videoY 212 instead of 236 for every scroll eliminated these errors in the replay but reduced solo throughput to 21.07 draws per second.

The final Mode 2 experiment checks for a pending companion patch in the last 24 videoY units of the publication window. Only a queued companion forces a retry in this interval. Both original beam checks remain in place. Modes 1 and 3 share more address setup to fit the routine into a single page and retain their original beam windows.

| Mode 2 solo | Preview 5 | Paired columns |
| --- | ---: | ---: |
| Eight-row / sixteen-row terrain BLITs | 12,780 / 0 | 4,802 / 4,062 |
| All BLIT calls | 31,693 | 27,844 |
| All BLIT body clocks | 25,669,318 | 25,693,507 |
| Scans / completed draws | 5,527 / 1,950 | 5,520 / 1,958 |
| Draws per second | 21.16 | 21.28 |
| Intervals of at least five scans | 178 | 173 |
| Explosions, draws per second | 15.20 | 15.08 |
| Explosions, intervals of at least five scans | 43 | 45 |
| R and L crossing, draws per second | 19.61 | 19.69 |
| Minimum sampled stack clearance | 158 B | 122 B |

The final build removed 30.6% of terrain BLIT calls. Each tall copy still processes all 16 rows. Total BLIT body clocks changed by less than 0.1% across the replay. The small overall gain came with two more long intervals during explosions and 36 fewer bytes of sampled stack clearance. Keep this experiment opt-in. For the next comparison, measure the number of actor redraws avoided using local overlap information, especially around a moving pickup.

The solo replay ended with 20 kills, three lives and 950 points. The companion route completed at 15.51 draws per second. The opening, solo bridge and companion bridge scans passed with 264,880, 901,152 and 1,249,920 edge samples respectively. No player frames were missing in those tests. Boot, eight turrets, pickup recovery after retreat, capsule, 84 underlays, 116 rebuilt patches and 84 smoke overlays also passed.

### Other modes and the next performance target

Mode 3 reached 28.30 draws per second overall and 25.63 during explosions. Opening and both bridge VGA checks passed. Mode 2 remains the display standard.

Mode 1 reached 9.93 draws per second overall and 7.21 during explosions. The paired build clears the lower margin after four tile rows instead of five. This reduced edge mismatches in the opening from 56 to zero and on the companion bridge route from 474 to 10. The opening player-colour test still missed one scan. Solo bridge output passed. Running the same tests on unmodified Preview 5 also exposed Mode 1 issues. It had 168 opening edge mismatches, one missing player-colour scan, one solo bridge mismatch and 922 companion bridge mismatches. The Mode 1 experiment remains unsuitable for release.

For context, the paired build averaged about 47 ms per draw. A 40 ms budget would require saving roughly 7 ms per draw while preserving logic rate and visual continuity. The non-polling part of `stream` accounted for only 8.3% of sampled time. Even removing all of that work would fall short of a 14.9% reduction under a fixed workload. The follow-up treats these figures as reference points.

## Reproduction

Run from the Contra worktree with the [local build inputs](../../games/contra/README.md). The ROM rebuild uses the hash-checked source tree in the parent project. The default build names remain unchanged.

```sh
python -I rom/rebuild.py --source ../../../.local/rom/source
cmp build/rom/128k7s8.rom ../../../build/emulator/resources/gigatron.rom
python -I games/contra/opening.py --project ../../.. --modes 2 --preview5
python -I games/contra/opening.py --project ../../.. --modes 2 --strips
node tests/contra-opening.mjs ../../../build --preview5 --idle --demo --profile --render-study
node tests/contra-opening.mjs ../../../build --idle --demo --profile --render-study --strips
node tests/contra-opening.mjs ../../../build --strips --bridge-vga --solo
node tests/contra-opening.mjs ../../../build --strips --bridge-vga
node tests/contra-opening.mjs ../../../build --strips --patches
node tests/contra-opening.mjs ../../../build --strips --reward
node tests/contra-opening.mjs ../../../build --strips --underlay --solo
node tests/contra-opening.mjs ../../../build --strips --capsule
for variant in --batch --decks --columns
do
    python -I games/contra/opening.py --project ../../.. --modes 2 "$variant"
    node tests/contra-opening.mjs ../../../build "$variant" --idle --demo --profile --render-study
    node tests/contra-opening.mjs ../../../build "$variant" --demo --mate --profile
    node tests/contra-opening.mjs ../../../build "$variant" --patches
    node tests/contra-opening.mjs ../../../build "$variant" --bridge-vga --solo
    node tests/contra-opening.mjs ../../../build "$variant" --bridge-vga
done
for check in --raster --boot --reward --turrets --capsule
do
    node tests/contra-opening.mjs ../../../build --columns "$check"
done
node tests/contra-opening.mjs ../../../build --columns --underlay --solo
python -I games/contra/opening.py --project ../../.. --modes 1 3 --columns
for mode in 1 3
do
    node tests/contra-opening.mjs ../../../build --columns --mode="$mode" --demo --profile
    node tests/contra-opening.mjs ../../../build --columns --mode="$mode" --bridge-vga --solo
    # Mode 1 still fails the following two checks.
    node tests/contra-opening.mjs ../../../build --columns --mode="$mode" --raster
    node tests/contra-opening.mjs ../../../build --columns --mode="$mode" --bridge-vga
done
node tests/contra-opening.mjs ../../../build --decks --boot
node tests/contra-opening.mjs ../../../build --batch --reward
node tests/contra-opening.mjs ../../../build --batch --underlay --solo
node tests/contra-opening.mjs ../../../build --batch --capsule
```
