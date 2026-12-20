# Jungle renderer on 128k7s8

The local build now uses the integrated renderer in all three modes. Mode 2 remains the default. The largest measured improvement was in companion play, where the full route took 203 fewer VGA scans and the number of intervals lasting at least five scans fell from 594 to 532. Bridge explosions still slow the game considerably.

## Mode 2 results

The reference is Preview 5 at `185b1f5`. Both versions run with the same ROM, art, game rules, music and demo inputs. One draw is a completed game draw. A single draw can span multiple VGA scans and partially change the picture on each scan. The visual test's changed-image count therefore uses a different unit.

| Field entry through the gate | Solo reference | Solo current | Companion reference | Companion current |
| --- | ---: | ---: | ---: | ---: |
| VGA scans | 5,527 | 5,489 | 7,073 | 6,870 |
| Completed draws | 1,950 | 1,963 | 1,831 | 1,833 |
| Draws per second | 21.16 | 21.45 | 15.53 | 16.00 |
| Logic updates per second | 54.28 | 54.66 | 42.42 | 43.67 |
| Draw intervals of at least five scans | 178 | 165 | 594 | 532 |
| Longest interval in scans | 7 | 6 | 9 | 9 |
| Explosion draws per second | 15.20 | 15.38 | 10.52 | 10.98 |
| Long intervals during explosions | 43 | 41 | 107 | 103 |
| R and L crossing draws per second | 19.61 | 20.07 | 15.36 | 15.87 |
| Minimum sampled stack clearance in bytes | 158 | 282 | 158 | 282 |

The two current routes each completed 5,002 logic ticks with 20 kills, 950 points, three lives and the M, R, S, S, R pickup sequence. Both recorded 175 airborne badge moves with a maximum step of four pixels. A second run using the default files reproduced both full audit logs exactly. Explosion sections count scans with active clouds. The crossing covers camera positions 1161 through 1174. The [study](contra-render-opportunities.md) describes the baseline counters.

## Practical limits of Mode 2

The current renderer appears close to the point where further local changes yield little benefit. This judgment applies to the 128k7s8 ROM, Mode 2, the 128 × 112 playfield, the current art and audio, and the two tested Jungle routes. The measurements establish no upper bound for the Gigatron or for a different renderer.

The clearest evidence comes from companion play. Moving frequent poses into assembly cut the number of runs handled by the generic decoder by 73.3%. The complete set of changes raised the average draw rate by 3.0%. The more useful gain was a 10.4% drop in long intervals, from 594 to 532. The worst interval still lasted nine scans. During explosions, the companion frequently overlaps the smoke, so safe cropping removed only 1.9% of smoke writes on that route.

| Mode 2 route | Mean time per draw | During explosions | Time reduction for 25 draws/s | Time reduction for 30 draws/s |
| --- | ---: | ---: | ---: | ---: |
| Solo | 46.6 ms | 65.0 ms | 14.2% | 28.5% |
| CPU companion | 62.5 ms | 91.1 ms | 36.0% | 46.7% |

These are elapsed intervals derived from the reported draw rates. They include game logic, music, scanout and waits for safe display updates. A retained vCPU program counter during scanout can make one routine appear expensive in a sample. Only an end-to-end replay establishes how much time a change saves. The last two columns use the whole-route mean and assume unchanged work per draw. They give scale for comparison, with no required frame rate.

The solo improvement over Preview 5 was about 0.6 ms per draw. Reaching a 40 ms mean would take another 6.6 ms. Mode 3 reached 28.37 draws/s under a different video schedule and produces a darker picture. It cannot establish what Mode 2 can sustain.

Stop broad instruction tuning here. A worthwhile next experiment would have to remove work across several steps, for example by combining background restoration and overlapping sprite composition into a single pass for a crowded patch. Compare it first on the companion bridge route, where the remaining stalls are most visible. Check the longest gaps, logic rate, overlaps and VGA edges alongside average draw rate before considering a wider change.

## What changed

### Bridge smoke

[The packer](../../games/contra/artcode.py) draws the four overlapping bursts in their real order against a transparent background. For each change of pose it stores the bounds of all changed pixels, including pixels that turn transparent. A 60-byte age index selects one of 18 six-byte records, including the fallback. Each record holds the pose XOR, origin and size. Alignment keeps a word from starting at offset 255.

[The stage code](../../games/contra/stage.h) still rebuilds and paints the ordinary patch. Only the last copy shrinks. [The assembly routine](../../games/contra/fast.s) checks the current transition, full visibility, other active slots and both runners' prior rectangles. The regular path handles dirty backgrounds, skipped transitions with a different XOR, clipping and overlap. Horizontal wrap never increments the destination row.

| Observed work | Solo | Companion |
| --- | ---: | ---: |
| Trimmed publications | 57 | 8 |
| Smoke bytes before | 46,720 | 46,720 |
| Smoke bytes after | 40,393 | 45,842 |
| Omitted bytes checked against the live screen | 6,327 | 878 |

The actual reductions of 13.5% and 1.9% fall below the earlier estimates. The companion often intersects the smoke. Keeping the original protection order in these cases avoids stale pixels. Each omission passed the emulator's comparison between scratch and the pre-copy screen.

### Background reuse and overlap

[The actor compositor](../../games/contra/opening.c) can reuse the old background when only bit 0 of the dirty flags is set, the union of old and new bounds is visible and isolated, and a previous patch exists. Bit 1 still forces a rebuild for terrain edits or player protection. The new path handled 34 solo patches covering 5,593 pixels and 143 companion patches covering 26,299 pixels. The observer checked each candidate against the live tile atlas.

The audit still reports hypothetical stale pixels at camera 748 and, with a companion, 1536. Both cases had dirty flags of 3 and took the safe rebuild path. Those cases rule out ignoring the global flags for every isolated rectangle. Actual overlaps retain the existing draw order.

### Sprite routines and memory

The build generates vCPU7 routines for poses 16–18 and 65–67. Four existing roll routines for poses 8, 9, 24 and 25 move into the art bank as well. Seven fast paths stay in program memory. The ten banked routines use page-local code and separate pixel literals. Short spans use POKEQ or DOKEI and longer spans use COPYN. [The dispatcher](../../games/contra/mask.s) saves the return address before entering the art bank and restores it after the program bank returns. The generated routines never touch the banked stack.

The packer fits code, literals and remaining masks between the title and the blank page at $B900 and in columns 96–255 of pages $F8–$FF. The bridge cache retains columns 0–95. At boot, four 40 × 8 blocks in unused atlas backup slots supply the page tails before gameplay uses the slots. The packer reports 297 free bytes across the remaining gaps. Space for a new routine depends on page boundaries.

| Calls or runs | Solo | Companion |
| --- | ---: | ---: |
| Banked calls | 708 | 2,051 |
| Generic runs before | 14,852 | 41,948 |
| Generic runs after | 9,736 | 11,206 |

The mask test executes all 17 specialized poses over a nonuniform 32 × 32 patch and checks transparent holes. The ten banked reference digests were also cross-checked against the original run data in the Preview 5 binary.

### Scrolling and hidden rows

The atlas places frequently adjacent upper and lower terrain cells together. One 16-row BLIT can then replace two eight-row transfers. The circular buffer and the beam checks remain. Mode 2 reserves the last 24 units of the commit window when a companion patch is pending. Mode 1 moves its window to videoY 130–149 and retires the lower margin earlier. In Modes 1 and 3 a single safe forward round can be published before the next scan while the companion patch is still queued on the left. This fixed a missing volley at camera 36 during an enemy flash.

Hidden columns use a one-pixel-wide FILL for 32 rows in solo play or 64 with a companion. A deep pickup or water patch temporarily raises this to 96. The observer verified that skipped rows were zero. The companion route cleared 113,920 bytes, down from 135,168. Solo clears rose from 76,368 to 80,320 bytes because the deepest patch now gets all 96 rows.

The [separate experiments](contra-vcpu7-render-study.md) remain available. Exposed-strip copying yielded little benefit and reduced stack clearance. Grouping bank visits did not improve the whole route. The alternate deck cache competes with the banked routines. General scanline lists would add commands to every draw. Two full viewport copies would occupy all 28,672 bytes of the pitch-256 playfield, leaving no horizontal space for margins or composition.

## Verification and limits

| Mode | Solo demo draws/s | Solo explosions | Opening edge samples, solo / companion | Bridge edge samples, solo / companion |
| --- | ---: | ---: | ---: | ---: |
| 1 | 9.99 | 7.14 | 437,360 / 542,080 | 1,864,800 / 2,527,056 |
| 2 | 21.45 | 15.38 | 226,688 / 259,952 | 898,128 / 1,215,648 |
| 3 | 28.37 | 26.12 | 239,008 / 226,688 | 769,104 / 845,712 |

All twelve VGA checks recorded zero edge mismatches and zero empty scans in their monitored regions. The opening check looks for the volley. The bridge and water checks look for the runner or spray. The Mode 2 water route also passed on 778,176 solo and 1,090,656 companion samples. Mode 2 checks covered boot blackout, options, return, regular play, motion, underlays, bridge backgrounds, weapons, drops, turret retirement, muzzle position, repeated fire, the life code and game over.

Only Mode 2 received full-route audits in both configurations. These checks sample deterministic emulator routes. Manual input can change overlap and scan timing. Hardware timing, every possible pixel and every route remain unverified.

## Reproduce

Use the [local inputs](../../games/contra/README.md) and run from the game worktree. The optional `--optimized` switch writes an identical integrated build under a separate suffix. The `--preview5` switch rebuilds the reference without replacing the active game.

```sh
python -I games/contra/opening.py --project ../../.. --modes 2 1 3
python -I games/contra/opening.py --project ../../.. --modes 2 1 3 --preview5
for route in --idle --mate
do
    node tests/contra-opening.mjs ../../../build --preview5 "$route" --demo --profile
    node tests/contra-opening.mjs ../../../build "$route" --demo --profile --render-audit
done
for mode in 1 2 3
do
    for check in --raster --bridge-vga
    do
        node tests/contra-opening.mjs ../../../build --mode="$mode" "$check" --solo
        node tests/contra-opening.mjs ../../../build --mode="$mode" "$check"
    done
done
for check in --river --underlay --long
do
    node tests/contra-opening.mjs ../../../build "$check" --solo
    node tests/contra-opening.mjs ../../../build "$check"
done
for check in --boot --masks --patches --capsule --reward --motion --turrets --weapons --muzzle --shots --options --quick-back --code --over
do
    node tests/contra-opening.mjs ../../../build "$check"
done
```

| File | SHA-256 |
| --- | --- |
| 128k7s8 ROM | `3b3be025f31b1e9158d61b37ef7393e4fcd536f43ce89e707823c307e43c1e59` |
| Mode 2 Preview 5 | `1638dfd76f6909e3f26b06dc6c4582b5424a9ab7fb5b03ab0ce2dce88f94bc8c` |
| Mode 2 | `bb1948e43d13d186b92551a9851b8478d6a490175c812b32789631153f40df46` |
| Mode 1 | `725e1570a908c08ae6a943b28f63d7dfe739f77888ae7af7e2c9d724bf9cb0fe` |
| Mode 3 | `ac1ac7f90ab7ea77b2b65d1961324b46f751129f28d64defa51729fa232d08cc` |
