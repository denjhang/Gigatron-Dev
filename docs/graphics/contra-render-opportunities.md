# What can the Jungle renderer avoid drawing?

## Decision at the end of the study

The study kept Preview 5 as the reference and identified three promising changes. The [subsequent implementation](contra-render-implementation.md) measures the effects of tighter smoke copies, selective background reuse and specialized poses in the game. The estimates below describe Preview 5.

The [earlier study](contra-vcpu7-render-study.md) covers the 128k7s8 instruction bodies, ROMvX0 ordering, ZX Spectrum and CPC examples, and the four GT1 variants. This follow-up examines the original Mode 2 path on the same emulator. It adds a [read-only observer](../../tests/contra-render-audit.mjs) and changes no game, ROM or art data.

## Candidate mechanisms

| Direction | Evidence and cost | Assessment |
| --- | --- | --- |
| Bridge smoke bounds | Precompute a rectangle per pose transition. Publish less of the already composited patch. Other sprites can invalidate the rectangle. | Strongest localized lead, subject to overlap checks |
| Local invalidation | An actor can be isolated even when another slot has dirtied the scene. Keep track of which saved backgrounds a terrain edit or overwrite touched. | Strong lead for crowded scenes. A blanket bypass fails |
| Sprite ordering and occlusion | 282 solo rebuilds involve a real rectangular overlap. Repainting only the upper sprite can leave a lower sprite baked into a later backup. | Retain conservative overlap handling. A small set of affected slots is more plausible than a screen-wide list |
| Hot pose specialization | A few poses dominate generic run decoding. Sharing code or replacing an existing compiled pose costs less space than appending whole routines. | Stronger for the companion route |
| General dirty rectangles and scanline runs | Theoretical per-row savings require many more commands. The per-pixel tests below ran on the host. | Prefer build-time bounds for a known animation |
| Incoming terrain and bank changes | Earlier variants reduced terrain calls by 30.6% and bank visits by 12.5% in separate runs. The first still processed every row. The second left whole-route draw rate unchanged. | Keep the ring and existing beam checks. No further timing sweep |
| Hidden scratch and outgoing edge clears | Many hidden bytes are already zero. A one-column FILL has a native vertical path. Recording and testing extents costs time and storage. | Low priority. Keep visible margin retirement separate |
| Full buffers and sprite tables | A 128 × 112 byte-per-pixel playfield needs 14,336 bytes per copy. Two viewport copies need all 28,672 bytes of the 112 pitch-256 rows, leaving no room there for the existing side margins and scratch areas. | Would require a different memory map, synchronization and backing-store design |

## Measurement boundary

The hashes, video mode, input and ROM are unchanged. The probe watches actual opcode fetches at native word address `0307` and the transfer entries described in the [ROM study](contra-vcpu7-render-study.md#rom-and-instruction-paths). It reads original mask runs, registers and the live tile map. It never substitutes a predicted result for a real game write. Here, “missed” and “stale” describe what a proposed shortcut would have done.

| Replay from field entry to gate core | Solo | CPU companion |
| --- | ---: | ---: |
| VGA scans | 5,527 | 7,073 |
| Logic updates | 5,002 | 5,002 |
| Completed draws | 1,950 | 1,831 |
| Completed draws per second | 21.16 | 15.53 |
| Intervals of five scans or longer | 178 | 594 |
| Minimum sampled stack clearance | 158 B | 158 B |

Section counters use the state at the end of each scan. The explosion section uses active clouds and the item crossing uses camera positions 1161–1174. Calls straddling a boundary can contribute to different sections at entry and publication. The full-route totals are the better accounting check.

## Saved background reuse

In [actor](../../games/contra/opening.c), the observer captures the half-open rectangle at `isolated`, tests the other six slot rectangles independently and checks the actual choice of `compose` or `rebuild`. Each call receives the first applicable reason in this table. For example, an overlapping actor with no prior backup counts under overlap.

| Dispatch reason | Solo | Companion |
| --- | ---: | ---: |
| Another occupied rectangle intersects | 282 | 439 |
| No prior rectangle after clipping or reset | 61 | 61 |
| Outside the viewport with no preceding reason | 0 | 0 |
| Only the global dirty flag remains | 143 | 397 |
| Clean patch sent to compose | 1,190 | 1,751 |
| Total actor atlas bytes rebuilt | 84,252 | 177,426 |

For the flag-only cases, the probe reconstructs a hypothetical clean patch after projectile clipping. It reads the old footprint from the actor's saved background and the remaining pixels from the wrapping screen. It compares the entire result to current terrain before painting. Matching patches totalled 25,281 bytes in solo and 80,460 with the companion. Reusing one still requires underlay transfers and sometimes a screen read. These are eligible rebuild areas, not net bytes saved.

| Dirty flag at the isolation test | Solo exact / tested | Companion exact / tested |
| --- | ---: | ---: |
| 1 | 34 / 34 | 143 / 143 |
| 3 | 108 / 109 | 252 / 254 |

At the R/L crossing, all 17 solo flag-only cases matched, while 43 other rebuilds involved overlap and three had no backup. The crossing has a real layering problem as well as unnecessary global invalidation. No replay proves that flag 1 is safe for arbitrary manual play.

### Two counterexamples

* At camera 748 on both routes, slot 5 covered a 13 × 17 patch starting at world X 806 and screen Y 55. Seven wrong pixels all came from the saved background and agreed with the tile immediately before its latest recorded edit. An isolation test alone cannot tell that terrain underneath an actor changed.
* At camera 1536 with the companion, slot 4 covered a 13 × 18 patch at X 1581, Y 62. One saved pixel differed. The previous tile did not explain it. Its exact cause remains unresolved.

The observer logs these as `stale` with the original flag, coordinates and pixel counts. Both replays actually used the safe rebuild path. A low-cost candidate would allow only a clean, wholly visible, isolated slot with a valid backup and no intervening write to its saved area. Preserve the existing fallback for terrain edits, overlap and uncertain ownership. The fixed seven-slot set fits a one-byte mask, although maintaining that mask still costs instructions.

## Bridge smoke

[draw_clouds](../../games/contra/stage.h) already narrows the envelope using the four two-bit poses. The alternative tested here changes only the **last copy to the screen**. It keeps all background reconstruction, painting, projectile clipping, player protection and timing checks. The observer builds the old and new smoke layers from their opaque pixel runs, marking transparent holes with a separate sentinel. It bounds only their differences and intersects the result with the existing copy. It then checks every omitted pixel against the actual source and destination at BLIT entry.

There were 115 smoke publications on each route, covering 46,720 bytes. Twenty initial, relocated or invalidated patches kept their full 15,360 bytes. The remaining 95 covered 31,360 bytes across 15 observed pose transitions. Bounds computed from smoke alone would reduce the latter to 21,077 bytes.

| Whole-route smoke result | Solo | Companion |
| --- | ---: | ---: |
| Unsafe copies using only the two poses | 0 / 95 | 42 / 95 |
| Changed pixels omitted by that shortcut | 0 | 502 |
| Copies eligible after checking the previous companion rectangle | 95 | 42 |
| Changed pixels omitted after that check | 0 | 0 |
| Estimated bytes avoided after that check | 10,283 | 4,393 |
| Share of all smoke publication bytes | 22.0% | 9.4% |

The additional check uses the previous companion footprint in physical video coordinates, including horizontal wrap. When that footprint touches the original copy, the model retains the whole original copy. The 42 companion copies retained for cropping are a subset of the safe cases. The guard also rejects 11 copies that would have happened to match. Restore the original extent for unseen transitions too. Four one-byte bounds per observed transition would take 60 bytes before indexing or lookup code. The measured stack gap is not a free allocation.

This is the most specific lead for bridge slowdown. A real implementation could derive bounds offline and avoid comparing pixels during play. Changes in instruction time could still shift publication across the beam. These tests cannot establish that a new binary would meet the deadline.

## Where pixels actually change

Four paths publish completed patches from scratch RAM. The observer compares each input byte to the prior destination immediately before the transfer, with X wrapping inside the video page. These counters exclude incoming terrain, shots, background backups and other drawing paths. A tight box is the smallest enclosing rectangle of actual changes per call. It is an optimistic bound requiring knowledge of the destination.

| Solo publication path | Calls | Bytes | Tight box bytes | Changed bytes |
| --- | ---: | ---: | ---: | ---: |
| Scroll-time actor and pickup copies | 1,088 | 211,675 | 205,581 | 85,209 |
| Stationary player presentation | 655 | 118,569 | 105,324 | 43,896 |
| Direct actor copies | 386 | 64,284 | 58,846 | 32,265 |
| Clipped commits including smoke, tile edits and erasure | 252 | 73,008 | 41,298 | 23,727 |
| Total | 2,381 | 467,536 | 411,049 | 185,097 |

Only 39.6% of those bytes changed, but one rectangle per call can remove at most 12.1% of their payload. Keeping a single horizontal span per changed row reduces payload to 238,146 bytes at the price of 33,248 spans. Exact runs require 67,384 spans. Without a way to generate or merge those spans cheaply, a host-side pixel diff overstates the opportunity. Scroll-time copies are particularly poor candidates for general bounding boxes.

## Specialized masks and native instructions

The [mask renderer](../../games/contra/mask.s) already emits code for selected poses. The observer identifies the remaining generic mask by its source pointer, parses each run and cross-checks the pixel total against COPY payload. The IDs below are indices into this build's picture table.

| Generic mask work | Solo | Companion |
| --- | ---: | ---: |
| Calls | 751 | 2,218 |
| Opaque runs | 14,852 | 41,948 |
| Pixels copied | 64,873 | 196,302 |
| Three most frequent IDs by run count | 17, 16, 18 | 67, 65, 66 |
| Runs in those three poses | 5,228 (35.2%) | 25,560 (60.9%) |

The companion poses are especially concentrated. A reasonable comparison would replace less productive specialization or share a common body. The generic path accounts for only 2.62% of solo elapsed samples. Profile run decoding separately from copying before trading away stack clearance.

The stock ROM's `SYS_Sprite6_v3_64` at native `0c00` writes contiguous opaque six-pixel chunks down successive rows (Core/dev.asm.py lines 4076–4179). Even splitting every existing run independently into six-pixel chunks covers only 28,098 of 64,873 solo pixels. This ignores vertically aligning the chunks, terminators, residual pixels and conversion costs. It is a poor general replacement for irregular transparent masks. Keep `COPYN` and short literal stores for predictable opaque runs.

## Clearing and timing

* Solo hidden scratch clearing in `edge` issued 1,536 vertical fills for 76,368 bytes. Of those columns, 686 were already zero. Only 10,815 bytes were nonzero. In the 1,050 short clears, all observed nonzero bytes fell in the first 24 rows. Legal actor patches can still be 32 rows high. Hard-coding 24 would risk exposing scratch data.
* With the companion the same 1,536 fills covered 135,168 bytes. The existing broad clearance covers secondary scratch regions. A cheap remembered maximum written row per region is more plausible than scanning for zeroes at runtime.
* The visible outgoing edge in `stream` is different. Its 3,072 fills covered 172,032 bytes, of which 108,780 were nonzero. The two phases protect the upper edge and water. Keep both deadlines.
* All FILL native bodies combined took 1,870,427 clocks in 5,527 solo scans of 104,200 clocks each, about 0.325% of elapsed clocks. That ratio excludes setup and scheduling. It does not justify a full-screen clearing redesign.

## Reproduction and limits

Use the [local build inputs](../../games/contra/README.md) from the research worktree. Select Preview 5 explicitly to reproduce the original Mode 2 results.

```sh
python -I games/contra/opening.py --project ../../.. --modes 2 --preview5
node tests/contra-opening.mjs ../../../build --preview5 --idle --demo --profile --render-audit
node tests/contra-opening.mjs ../../../build --preview5 --mate --demo --profile --render-audit
```

The harness verifies the ROM and GT1 map hashes. The audited GT1 SHA-256 was `1638dfd76f6909e3f26b06dc6c4582b5424a9ab7fb5b03ab0ce2dce88f94bc8c`. The `drawing` records contain the new counters. The `transfers` records retain the original instruction counts and elapsed-time samples. Repeating the two routes reproduced the section timing, draw counts, transfer totals and end state of 20 kills, three lives and 950 points.

These are two deterministic emulator routes. The estimates describe different stages of the same draw and cannot be summed as independent gains. There was no new timing-sensitive game code, hardware test or manual-input coverage. The standard game and the four earlier experimental builds remain unchanged by this audit.
