# A compatible 128k7s8 graphics extension

The [Mode 2 follow-up](contra-rom-mode2.md) measures the centered scan schedule, tracker, tile and sprite operations together, including the complete exit sequence and automatic fallback.

Measured on 2026-12-20 in the 128K JavaScript emulator at 6.25 MHz, Mode 2, eight-bit audio. These are experiments on the Contra ROM branch. The [Preview 6 release](https://github.com/denjhang/Gigatron-Dev/releases/tag/contra-2026.12.20-preview.6), default ROM and built-in applications remain unchanged.

## What the first stage measures

The Jungle replay to the gate exercises horizontal streaming, underlay recovery, actors, audio and logic together. A companion adds a second moving player and more projectiles. The explosions are the most useful stress sample here. Counting completed draws avoids counting an unchanged VGA scan or a partially updated frame as a new draw.

| GT1 | ROM | Solo draws/s | Companion draws/s | Solo during explosions | Companion during explosions |
| --- | --- | ---: | ---: | ---: | ---: |
| Preview 6 | Stock 128k7s8 | 21.45 | 16.00 | 15.38 | 10.98 |
| Preview 6 | Upstream control, eight-bit audio | 21.45 | 16.00 | | |
| Preview 6 | Columns and widths 12-15 | 22.39 | 16.73 | 15.54 | 11.32 |
| Preview 6 | Scroll, including widths 8-11 | 22.43 | 16.88 | 15.78 | 11.35 |
| Portable | Stock 128k7s8 | 21.34 | 15.95 | 15.38 | 10.91 |
| Portable | Upstream control, eight-bit audio | 21.34 | 15.95 | | |
| Portable | Scroll | **22.67** | **17.00** | **15.89** | **11.48** |

Blank cells have no reported measurement. The combined gain over Preview 6 on stock is 5.7% solo and 6.3% with a companion. The portable fallback costs 0.11 and 0.05 draws/s respectively. Most of the benefit comes from accelerating existing BLIT calls. The exposed-edge operation adds 0.24 and 0.12 draws/s on the same experimental ROM. That modest return is a reason to keep the ABI experimental.

The portable run on Scroll completed 2,028 draws over 5,366 scans solo and 1,835 over 6,476 scans with a companion. Logic rates were 55.91 and 46.33 Hz. Both reached 5,002 logic updates, 950 points and 20 kills. Draw intervals of at least five scans fell from 165 to 143 solo and from 532 to 438 with a companion. Long gaps remain visible risks. The gate can fall inside a draw. The audit follows that draw to completion separately from the timed interval.

Extra dispatch costs time on other widths. Across the differential test, widths 3, 4, 6, 16 and 32 took roughly 1-3.4% more clocks than stock. A renderer dominated by those widths could regress. Keep the accelerated image opt-in until other workloads have been measured.

## Compatibility contract

* Existing vCPU7 BLIT keeps its opcode, register contract and slow paths. The native dispatcher specializes widths 1, 2 and 8 through 15. Unsafe wide overlap uses the existing implementation. The [earlier study](contra-rom-blit.md) describes the column and wide loops.
* The portable GT1 reads the existing LUP table at $09F0 through $09F4 once before starting gameplay. The five bytes are G, T, R, ABI version 1 and a feature mask. This image supplies mask 3. A missing signature, different ABI or clear bit 0 selects ordinary BLIT. The probe never executes a speculative SYS. The ROM type byte is unchanged. The target still requires the original 128K vCPU7 platform.
* Bit 0 enables SYS_Rim at native word $F000, invoked with SYS(54). R8 is the scratch destination, R9 the physical screen source, R10 the union height and width, R11 the old rectangle origin inside scratch and R14 its height and width. Heights occupy the high byte. For a valid, isolated patch it returns vT2, vT3 and vAC for the remaining read. Fully covered patches return zero. A single exposed edge uses a strip. Multiple exposed sides use a full read. The caller keeps the restore, save and paint order.
* Bit 1 enables SYS_MapRows at $F100 with continuation states on $F200. SYS(64) starts an interruptible operation. Pass count and start row in vT2, phase and base page in vT3, high byte first in each pair. Require start + count <= 120, count > 0, base >= 8, base + count <= 128 and phase < count. Invalid requests return zero without changing the table. Success returns one and maps row i of the window to base + ((phase + i) mod count). Horizontal deltas and rows outside the window survive. The caller must schedule the change to avoid a visible partial update. A future vertical renderer must check bit 1 separately and keep a vCPU loop for older ROMs.
* The lab builder verifies a byte-exact stock rebuild and restricts the overlay to the dispatch words, lookup padding and extension space. Stock application packing ends at the $E900 boundary. Thirteen complete pages remain at $F300 through $FFFF, or 3,328 native words (6.5 KiB). This count excludes internal gaps. SpiCard and the other built-ins still fit.

## What vertical scrolling adds

A separate Mode 2 fixture compares two ascending vCPU spans with SYS_MapRows at the same initial scan phase. For 112 rows, the mean elapsed cost fell from 36,578 to 7,904 clocks over all phases, a **4.63x speedup for mapping alone**. The tests cover 363 rotations, ten invalid inputs and 2,856 patch shapes. They also check 200-clock horizontal sync intervals within calls.

A second fixture scrolls a 128 by 112 window in both directions by one to four lines per step. The host stages 40,960 incoming bytes. Real BLIT and SYS instructions cross the horizontal seam at X = 225 and rotate the row table. All 1,835,008 pixel comparisons passed across 128 steps. This checks video RAM. It excludes terrain production, physical scanout during remapping and concurrent actors.

The first stage never calls SYS_MapRows. A later vertical scene should combine newly exposed rows, crossing sprites, explosions and sound while holding the HUD fixed. Compare actual scanout, long draw intervals and logic timing on both ROMs. That test would reveal whether scheduling or terrain production dominates once row mapping is cheap. No later stage or physical board was tested.

## Vertical scanout with moving objects and audio

The [vertical regression](../../rom/experiments/vertical-test.mjs) builds one autonomous GT1 in memory. After loading, the host only observes the machine. A 160 by 112 playfield moves up by two rows for 56 frames and down by one for 20. An eight-row HUD stays fixed. Two opaque 12 by 8 test sprites cross each other and the row ring boundary. The program restores their backgrounds from an atlas, copies incoming terrain and updates one of four oscillator pitches per frame. The movement script is unrolled. This measures a synthetic rendering load without level decoding, enemy logic, the game music interpreter or explosions.

The first attempt started mapping at visible row 14. On stock ROM the scan already showed next-frame pixels at row 20. After rescheduling, the faster Scroll ROM still exposed six wrong pixels on the second bright scanline of the bottom row when direction changed. The final schedule is common to all images.

1. Wait for row 64 before restoring and redrawing the sprites. Their previous positions are already behind the scan.
2. When scrolling up, refill the recycled top pages and begin remapping at row 119. The old bottom page is already latched.
3. When scrolling down, wait for odd videoY (vertical blank) before recycling the bottom page for the new top row. Remap immediately afterwards. The ascending fallback can finish during visible scanout as long as it stays ahead of the beam.

For each replay, the harness checks both bright scanlines of every logical row, 2,918,400 color samples in total. It also checks a 200-clock horizontal period, a 104,200-clock vertical period, advancing phase on each channel, changing audio samples and the expected step each frame. All four ROMs passed with both transfer methods. A fixed scan schedule leaves spare time idle, so the useful comparison is elapsed native clocks per operation.

| ROM | Mapping with BLIT refill | Sprite work | BLIT refill | COPYN refill in separate run |
| --- | ---: | ---: | ---: | ---: |
| Stock, no marker | 33,451 | 14,375 | 7,732 | 10,871 |
| Rim, ABI 1 with bit 1 clear | 33,443 | 12,343 | 7,675 | 10,913 |
| Scroll, single row | 4,688 | 12,357 | 7,779 | 10,897 |
| Rows3, three rows | 2,672 | 12,358 | 7,736 | 10,901 |

The test includes dispatch, parameter setup and video time inside the measurement markers. It excludes deliberate waits between operations. COPYN costs 41% more than BLIT for the Rows3 refill. Keep BLIT here. Sprite restoration and painting now consume more time than mapping and refill together.

### Three-row implementation

The [new loop](../../rom/experiments/rows.py) splits at the ring seam once. A full native slice writes three even table bytes in 28 clocks, within the 30-clock state budget. Separate tails handle zero, one and two remaining rows. The first timing draft produced a 203-clock scanline. Correcting the branch and return accounting restored 200 clocks. The image differs from Scroll only on pages $F1 and $F2. The feature bit, call interface and remaining free pages stay the same.

The fixed-phase 112-row benchmark now costs **3,532 clocks** compared with 7,904 on Scroll and 36,578 for the vCPU loop. These timings start at a different scan phase from the autonomous program. The explicit height and phase sweep passes all 7,260 pairs. Very short windows cost more on Rows3 than on Scroll, rising from 360 to 386 clocks for one row and 383 to 549 for two. Keep both experimental images for comparison.

Jungle replay on Rows3 exactly matched Scroll for Preview 6 and Portable in the table above, including explosion rates. The portable game took the normal path on stock and the optional patch path on Rows3. The four Rows3 bridge checks covering both GT1s with and without a companion had zero sampled edge errors and zero empty frames. No change in Jungle draw rate was expected from the vertical operation.

### Reproduce the vertical comparison

Run the Scroll build below first. The optional `--rim` check requires the Rim image. The `--write` flag saves the verified test in the worktree build directory. It plays for 76 scans and then holds the last image.

```bash
python -I rom/experiments/column.py --source ../../../.local/rom/source --rim
python -I rom/experiments/column.py --source ../../../.local/rom/source --rows3
node rom/experiments/rows-test.mjs --rows3 --all-phases
node rom/experiments/vertical-test.mjs ../../../build/emulator/resources/gigatron.rom --rim --write
node rom/experiments/vertical-test.mjs ../../../build/emulator/resources/gigatron.rom --rim --copy
```

For the game tests below, select `--rom-lab=rows3` to replay the new image. The default emulator still serves stock. A local preview can select `?gt1=vertical-blit.gt1&rom=rows3.rom` explicitly.

## Upstream review

The [dev128k7 snapshot from December 19](https://github.com/lb3361/gigatron-rom/commit/86d763cb9671b9e6f1b9aa247cd48bb36b1d1a73) rebuilt to the official four-bit image. The lab reuses verified source inputs and pins nine changed files by SHA-256. An eight-bit control kept the local audio configuration. Its BLIT, COPY and FILL bodies matched the local ones byte for byte. Extending its BLIT gave the same 22.43 and 16.88 draws/s as the local extension. Its built-ins extend to $EB00, so the test relocates the code. No upstream image replaced the local base.

The [SpiCard button reset](https://github.com/lb3361/gigatron-rom/commit/b7ce26c207d78659118ab1d395cfdfe1608b1753) is useful. The [zero-page initialization](https://github.com/lb3361/gigatron-rom/commit/558a3d39e84b8adca9ad5914f60745425a6ac1b1) needs a separate SD boot check. In C, the literal 030 in `0x100-030` is octal. At $8030 that length reaches $8117 inclusive. This is a source-level concern. SD corruption has not been demonstrated. No SpiCard binary was imported into Scroll.

The latest tagged [GLCC 2.7](https://github.com/lb3361/gigatron-lcc/tree/GLCC_RELEASE_2.7) and [December 11 master](https://github.com/lb3361/gigatron-lcc/commit/bc2964fa0c8db2c4ee850400c102c26c059e4e5b) warrant an isolated compiler comparison. The [change log](https://github.com/lb3361/gigatron-lcc/blob/bc2964fa0c8db2c4ee850400c102c26c059e4e5b/LOG.glcc) describes placement, segment pragmas, quickcall and register aliases. The [128K console fix](https://github.com/lb3361/gigatron-lcc/commit/d17fcd5a) is outside this renderer. Keep GLCC 2.6-37-g5e36b1c fixed for the ROM comparison.

From the [October 20 emulator snapshot](https://github.com/lb3361/gigatron-128k-emulator/tree/a73652f5bd17815e1c47174dc5292994d965385c), the local emulator adopts [SPI edge tracking](https://github.com/lb3361/gigatron-128k-emulator/commit/1e2cab2bb8) in the device and [HALT for a zero entry address](https://github.com/lb3361/gigatron-128k-emulator/commit/70c4786f3e). Direct dev7 loading initializes user bytes $36 through $FF after validation and before segment writes, preserves the vIRQ area, restores the carry byte and releases buttons. These are emulator changes. No host speedup was measured. The local audio, controls, VGA updates and profiler remain in place.

## Reproduction

Run in the Contra worktree with the [local build inputs](../../games/contra/README.md), stock emulator resources, Preview 6 GT1 and its map in the main project. The ROM builder writes only under the worktree's ignored `build/rom-lab`. The portable build writes a separate file in the main build directory.

```bash
python -I rom/experiments/column.py --source ../../../.local/rom/source --scroll
python -I games/contra/opening.py --project ../../.. --modes 2 --portable
node rom/experiments/rows-test.mjs
node tests/contra-opening.mjs ../../../build --rom-lab=scroll --blit-test
for image in '' --rom-lab=scroll
do
    for game in '' --portable
    do
        for route in --idle --mate
        do
            node tests/contra-opening.mjs ../../../build $image $game "$route" --demo --profile --render-audit
        done
        for check in --raster --bridge-vga
        do
            node tests/contra-opening.mjs ../../../build $image $game "$check" --solo
            node tests/contra-opening.mjs ../../../build $image $game "$check"
        done
    done
done
node --test tests/*.test.mjs
node tests/harbor-replay.mjs --scroll
```

The BLIT comparison exercises 2,520 cases per candidate for mid, lbmid and scroll. The portable demo asserts the actual selection byte. Solo and companion VGA samples at the opening and bridges detected no edge errors or empty images in the cross-version runs. Tide Harbor also completed 600 scrolling frames with audio and passed the control checks. These samples do not establish compatibility with every GT1.

For the upstream controls run `python -I rom/experiments/upstream.py --source ../../../.local/rom/source --fetch` once. Subsequent builds use the verified cache. Select `--rom-lab=lb8` or `--rom-lab=lbmid` in the game harness.

| Local artifact | SHA-256 |
| --- | --- |
| Stock 128k7s8 | `3b3be025f31b1e9158d61b37ef7393e4fcd536f43ce89e707823c307e43c1e59` |
| scroll.rom | `ee24448a3a4b0761d27a2a3df23386d2f460e43a93b0a39713189bf94a8b2ceb` |
| rows3.rom | `7ae171cba8261cffddc3fd872b5b6e3c1f29295f72f92ce7a36ffe2182e2d20b` |
| vertical-blit.gt1 | `87f88dd474cc5df8851be62c017c8c488eecb85c76463239e90afd280e7114a8` |
| contra-portable.gt1 | `bc3916535aa6b9d170cf89feacd27876ecb4c8af7fda31dc50b4638641d91365` |
