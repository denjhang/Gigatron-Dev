# BLIT experiments on the Preview 6 Jungle build

The [compatibility and scrolling follow-up](contra-rom-compatibility.md) covers the portable GT1, the extended BLIT paths, vertical mapping tests and the upstream review.

## Result

Two experimental 128k7s8 ROMs ran the same [Preview 6](https://github.com/denjhang/Gigatron-Dev/releases/tag/contra-2026.12.20-preview.6) Mode 2 executable at 6.25 MHz. Both changed the native implementation of vCPU7 BLIT. The GT1, audio, input script and JavaScript CPU implementation stayed fixed. No experimental ROM is part of the release.

| Mode 2 replay | Stock | Narrow columns | Columns and wide patches |
| --- | ---: | ---: | ---: |
| Solo completed draws/s | 21.45 | 22.06 | 22.39 |
| Solo logic updates/s | 54.66 | 55.12 | 55.44 |
| Solo VGA scans / completed draws | 5,489 / 1,963 | 5,443 / 2,002 | 5,412 / 2,020 |
| Solo draws/s during explosions | 15.38 | 15.53 | 15.54 |
| Solo intervals of at least five scans | 165 | 166 | 153 |
| Solo maximum consecutive scans without a draw | 6 | 7 | 7 |
| Companion completed draws/s | 16.00 | 16.36 | 16.73 |
| Companion logic updates/s | 43.67 | 44.65 | 45.57 |
| Companion VGA scans / completed draws | 6,870 / 1,833 | 6,719 / 1,833 | 6,584 / 1,836 |
| Companion draws/s during explosions | 10.98 | 11.19 | 11.32 |
| Companion intervals of at least five scans | 532 | 501 | 446 |
| Companion maximum consecutive scans without a draw | 9 | 9 | 9 |

The combined version raised average throughput by 4.4% solo and 4.6% with the companion. The companion route finished 286 scans earlier, about 4.77 seconds, and had 16.2% fewer long intervals. The solo peak stall grew by one scan. Solo long intervals during explosions went from 41 to 42. The combined version helps overall pacing but leaves a substantial slowdown at the bridge.

## Why these widths

The [transfer probe](../../tests/contra-render-study.mjs) groups native BLIT body clocks by the low byte of vAC at opcode entry. On the stock ROM the counted region is $230A?$23F3. The lab builds also include the extra dispatch and copy states on pages $EA and $EB. The common interpreter, scheduler prefix, video output and time between slices are outside these counts.

| Stock route | Widths | Calls | Payload bytes | Native body clocks | Share of all BLIT body clocks |
| --- | --- | ---: | ---: | ---: | ---: |
| Solo | 1?2 | 10,722 | 177,992 | 7,657,201 | 29.8% |
| Solo | 13?15 | 2,283 | 517,346 | 6,160,349 | 24.0% |
| Solo | All | 27,729 | 1,630,335 | 25,688,711 | 100% |
| Companion | 1?2 | 10,537 | 197,705 | 7,698,131 | 19.9% |
| Companion | 13?15 | 6,527 | 1,534,765 | 18,264,156 | 47.2% |
| Companion | All | 33,177 | 2,724,623 | 38,706,944 | 100% |

On the solo route, one- and two-byte columns account for only 10.9% of the payload. The stock six-byte burst setup is expensive on a short row. Larger rectangles become more important when both runners need background restoration and publication.

With both changes enabled, measured BLIT body clocks fell to 19,961,786 solo and 29,930,913 with the companion, reductions of 22.3% and 22.7%. The workload changed slightly because the faster renderer completed more draws. The combined build copied 1,653,109 and 2,727,501 bytes respectively. Other game work and the scan schedule limit the gain in completed draws.

## Native changes

[The experiment builder](../../rom/experiments/column.py) stages verified inputs in a temporary directory. It rebuilds and authenticates the original ROM first. It then redirects the BLIT entry at native word $1748 to an added state machine after the embedded applications. The original BLIT body remains available. The opcode is still $35 $48. vT2 and vT3 supply destination and source, and vAC supplies height and width. No new game instructions or compiler support are required.

- The column handler keeps separate Y values, picks a vertical direction and reads the whole one- or two-byte row before writing it. X wraps in the same page. A nonfinal row costs 22 or 28 clocks including the three-clock state dispatch.
- The combined handler also takes widths 12 through 15 when forward row order is safe under the stock signed Y comparison. It precomputes the X coordinates at offsets 4 and 8. It copies a suffix of zero to three bytes followed by three groups of four. Same-row copies and potential downward overlaps in this class use the original code.
- Both handlers yield at native state boundaries under the stock 30-clock limit. Every branch delay slot counts. A one-clock mismatch in an early prototype caused a 201-clock scanline in the differential test. The tested builds pass the 200-clock check. The extra dispatch costs time for rectangles that take the original path.

## Correctness and scope

[The differential test](../../rom/experiments/blit-test.mjs) snapshots a real BLIT entry. Each ROM runs 2,016 cases across 12 widths, six heights, four starting X values and seven source/destination offsets. The test checks a 16 KiB RAM region, vAC, vT2, vT3 and the distance between successive horizontal sync edges seen within the instruction. It includes same-row overlap, vertical overlap and wrap at X = 255. Widths 1 and 2 also have an independent expected image.

Across that case mix, one-byte copies took 59.9% fewer elapsed clocks and two-byte copies took 57.0% fewer. Widths 13 through 15 saved 5.2?5.5% in the combined build. Several other widths were slower. For example, the eight-byte cases took 987,104 clocks combined versus 980,000 stock. These costs include scheduling and depend on the initial scan phase.

Each experimental configuration completed 5,002 logic updates, the M, R, S, S, R pickup sequence, 20 kills and 950 points. Both combined runs reproduced their timing on a second pass. The audit checked background reuse and omitted smoke pixels. Opening, bridge and water VGA checks passed solo and with a companion on both images. Boot blackout, patches, masks, rewards, capsules, underlays and motion also passed. These routes do not establish general ROM compatibility. The experiments cover ordinary RAM rectangles in this workload. Arbitrary ROM clients, extreme dimensions, other video modes and physical hardware remain unverified.

## Reproduction

Run from the Contra worktree with the [standard local inputs](../../games/contra/README.md) and verified ROM sources in the main project. Output goes to the worktree's ignored `build/rom-lab` directory. The harness checks the stock ROM hash even during lab runs. Only the explicit flag selects a pinned candidate.

```sh
python -I rom/experiments/column.py --source ../../../.local/rom/source
python -I rom/experiments/column.py --source ../../../.local/rom/source --wide
for route in --idle --mate
do
    node tests/contra-opening.mjs ../../../build "$route" --demo --profile --render-audit
done
for variant in column wide
do
    node tests/contra-opening.mjs ../../../build --rom-lab="$variant" --blit-test
    for route in --idle --mate
    do
        node tests/contra-opening.mjs ../../../build --rom-lab="$variant" "$route" --demo --profile --render-audit
    done
    for check in --raster --bridge-vga --river --underlay
    do
        node tests/contra-opening.mjs ../../../build --rom-lab="$variant" "$check" --solo
        node tests/contra-opening.mjs ../../../build --rom-lab="$variant" "$check"
    done
    for check in --boot --patches --masks --reward --capsule --motion
    do
        node tests/contra-opening.mjs ../../../build --rom-lab="$variant" "$check"
    done
done
```

| Input | SHA-256 |
| --- | --- |
| Preview 6 Mode 2 | `bb1948e43d13d186b92551a9851b8478d6a490175c812b32789631153f40df46` |
| Standard 128k7s8 | `3b3be025f31b1e9158d61b37ef7393e4fcd536f43ce89e707823c307e43c1e59` |
| column.rom | `d29cd8dd22eb68d55760520f43c55af2501347017c6ea163e0f290c59425b56c` |
| wide.rom | `e7d44b341e868d241dc0b146af0d67db3fed4327ae12a97506b7b7e7619366e1` |
