# Mode 2 rendering on the experimental 128k7s8 ROM

Measured on 2026-12-20 on `codex/contra-rom` in the 128K JavaScript emulator. The reference is the released Preview 6 GT1 on stock 128k7s8 with eight-bit audio. The lab binaries are local and opt-in. The [earlier comparison](contra-rom-compatibility.md) covers the BLIT experiments, the vertical fixture and upstream controls.

## What a player sees

The single-player replay averaged **27.43 completed draws/s** from field entry through destruction of the core. That is 27.9% above the 21.45 baseline. The number of intervals lasting at least five scans fell from 165 to 20. Explosions still take longer than ordinary play. The companion adds another player, saved backgrounds, collision tests and shots. That route averaged 20.92 draws/s.

| Mode 2 measurement | Solo | AI companion |
| --- | ---: | ---: |
| Logic ticks/s through the core | 58.71 | 52.42 |
| Completed draws/s through the core | 27.43 | 20.92 |
| Changed images/s through the core | 27.38 | 20.88 |
| Completed draws/s with bridge smoke active | 23.47 | 13.56 |
| Completed draws/s across both bridge approaches and decks | 24.19 | 14.87 |
| Completed draws/s while a reward falls | 21.82 | 17.73 |
| Completed draws/s with two rewards present | 23.60 | 19.17 |
| Completed draws/s through the exit sequence | 29.94 | 23.43 |
| Changed images/s through the exit sequence | 26.37 | 20.43 |

**The 29.94 figure includes the low-cost ending.** At the end the runner stands still while the clear music continues. The game still calls its draw routine. The active-play result is a better guide to control and scrolling. No 30 FPS minimum is implied.

The emulator runs at 6,250,000 clocks/s. Each VGA scan takes 104,200 clocks. The test samples the wrapping draw counter after completed draws and divides by elapsed emulated time. It separately compares all 15,360 six-bit colors in the centered 128 by 120 image at the exact counter increment, following the scroll offset below the HUD. This second measure ignores unchanged images. Physical OUT sampling independently detects edge errors and empty images. Mid-scan writes can change two consecutive VGA scans during one draw, so a changed VGA scan alone never earns a draw.

| Route and interval | VGA scans | Completed draws | Changed completed images |
| --- | ---: | ---: | ---: |
| Solo through the core | 5,110 | 2,337 | 2,333 |
| Solo through the exit | 5,572 | 2,781 | 2,450 |
| Companion through the core | 5,723 | 1,996 | 1,992 |
| Companion through the exit | 6,173 | 2,411 | 2,103 |

Both runs start from reset. Solo enters automatically 300 scans after the title blast ends. The companion route uses Options and the second menu item. Timing excludes the menus and loading. The first endpoint is the first scan that observes the core destroyed. The second extends through all eight tunnel edits and the exit animation until the result screen starts clearing. Both runs then reach Stage 1 Clear and return to the title.

## Which changes paid off

The following are sequential measurements through the core. Each row builds on the previous work. The individual differences depend on scan timing, link placement and the mix of single and double updates.

| Candidate | Solo | Companion | Solo blast | Companion blast |
| --- | ---: | ---: | ---: | ---: |
| Preview 6 on stock | 21.45 | 16.00 | 15.38 | 10.98 |
| Portable patch and Rows3 | 22.67 | 17.00 | 15.89 | 11.48 |
| Centered Mode 2 schedule, old clears | 24.09 | 18.11 | 16.68 | 12.26 |
| One incoming clear, hidden margins | 25.32 | 18.63 | 19.02 | 12.50 |
| Four-voice output | 26.20 | 19.38 | 20.63 | 12.97 |
| Native tile strips, compact projectile restore | 26.96 | 20.11 | 21.96 | 13.10 |
| Sustain and decay | 27.23 | 20.53 | 22.52 | 13.46 |
| Native span lists | 27.35 | 20.83 | 22.95 | 13.71 |
| Final margin and projectile handling | 27.43 | 20.92 | 23.47 | 13.56 |

The final choice improves both overall rates and solo blast performance. Companion blast performance was 0.15 draws/s higher on the preceding candidate. Large overlapping rectangles still force tile reconstruction during companion play. The most expensive remaining routines on this route include actor composition, simulation, strip delivery and reconstruction. A useful next experiment would compare a general rectangle gather with the existing cell-by-cell rebuild, especially for crossing actors.

### Video and transfer schedule

The centered viewport keeps Mode 2's two bright lines per logical row. The game already uses the central 128 columns. The outer 16 on each side stay black while the game uses hidden RAM for scratch space. The first bright line of the first HUD row follows the stock path and needs black margins in RAM. Moving part of the following oscillator update into the right margin raises each dark-line interpreter slice from 160 to 170 clocks. The 200-clock horizontal period, vertical period and audio latch times remain fixed.

The scan change is enabled only in the field, including pause. Select cannot reveal the hidden ring. Before restoring full width the GT1 clears visible memory, resets the ring offset and waits for the frame boundary if the viewport was active. This avoids exposing old scratch data while returning to the menu. Stock modes retain the standard Select cycle.

The game streams every incoming pixel, including sky. The patch compositor clips projectiles that touch its rectangle. On a protected ring the regular reverse-order restore can retire the remaining shots without an extra pass over the outgoing margin. The fallback keeps the margin checks and clears. The runner, rewards, enemy waves, bullets, music and effects stay active. The original simulation catch-up policy is unchanged.

### Optional native operations

The lookup table at $09F0 contains `GTR`, ABI version 1 and a capability byte. The game probes it with LUP before using any optional entry point. It rejects unknown signatures and ABI versions and masks unknown bits. The full ROM advertises $7F. This GT1 selects $7D because the first stage uses horizontal scrolling.

| Bit | Entry | Contract |
| --- | --- | --- |
| 0 | $F000 SYS_Rim | Copy exposed borders around a saved background. |
| 1 | $F100 SYS_MapRows | Rotate page-pitched rows while preserving horizontal offsets. Kept for vertical clients. |
| 2 | $02FB relay and $F300 schedule | After SYS_SetMode(2), set videoModeC to $FB. Restore $0A for full width. This client requires bits 2 and 4 together. |
| 3 | $F400 SYS_Tones(64) | R8 holds two zero-page bases. R9 points to overlay pitches. R10 through R13 select key and gain tables. Return zero on a duty change for the existing waveform path. |
| 4 | $F600 SYS_Tiles(48) | R8 through R12 supply a tile list, quadrant table, destination, offset and count. vAC selects one or two columns. The caller maps the source bank. |
| 5 | $F800 SYS_Sustain(36) | R8 holds the zero-page base of four 16-byte tracks. R9 and R10 point to envelope and percussion data. Return a mask of lanes needing new rows. |
| 6 | $FA00 SYS_Runs(36) | R8 is the patch origin. R9 points to a list of dx, dy, count and opaque bytes. A zero count ends the list. Each two-byte offset must fit on one page and each run must fit the destination row. |

The ROM handles table operations and short spans. The GT1 owns the score, instrument data, artwork, events and bank switches. The tracker still decodes new rows and effects in real time. The sustain operation walks records in reverse to form a mask. The decoder services the mask in ascending channel order before applying effects. The mixer falls back for mute and waveform changes. There is no per-frame register log.

The builder first reproduces stock 128k7s8 byte for byte and limits the overlay to the listed extension area, BLIT dispatch and implementation, feature marker, Select handling and video relay. All built-in applications remain. Four contiguous pages remain above the last reserved extension at $FC00 through $FFFF, or 1,024 native words. The 65,497-byte GT1 leaves 152 bytes between the linked image and the lowest sampled stack pointer on both demo routes. The earlier sustain prototype left 44. Moving the capsule to the shared span renderer recovered space. A trial that removed the save and restore around the page-spanning projectile clipper hung during field entry. The final build preserves the link register.

## Compatibility and regression results

| GT1 | ROM | Solo through core | Companion through core | Solo blast | Companion blast |
| --- | --- | ---: | ---: | ---: | ---: |
| Preview 6 | Stock | 21.45 | 16.00 | 15.38 | 10.98 |
| Preview 6 | Runs | 22.43 | 16.88 | 15.78 | 11.35 |
| Runs | Stock, automatic fallback | 20.98 | 15.76 | 15.14 | 10.86 |
| Runs | Runs | 27.43 | 20.92 | 23.47 | 13.56 |

A stock-only user still gets slightly better performance with Preview 6. The additional feature checks, compact projectile restore and portable capsule path cost 0.47 draws/s solo and 0.24 with the companion. The released file remains available unchanged. The full-stage solo rates on stock are 24.14 draws/s for Preview 6 and 23.68 for the fallback. Excluding identical images gives 20.91 and 20.48 respectively.

The actual probe returned zero on stock. On Rows3 it selected $01 and completed solo at 22.30 draws/s. On Tones it selected $0D and completed solo at 23.25. The Tones image advertises a centered viewport but lacks tile strips, so this GT1 kept the full-width scan schedule. Replaying the compiled probe in isolated snapshots covered all 256 feature bytes and 1,020 single-byte signature or ABI corruptions. None invoked an extension during detection.

* Both accelerated routes and both stock fallback routes finished with three lives, 20 kills, eight turret sites, 950 points, the MRSSR pickup sequence, 22 waves, three opened boxes and zero gate health. The companion fired its own weapon. The game kept the two projectile slots and the full reward and explosion sequences.
* The accelerated routes each matched 172,032 incoming pixels against the mapped atlas. Native spans matched 55,547 opaque pixels in 687 calls solo and 59,443 in 731 calls with the companion. The underlay audit identified seven pixels from a superseded tile at camera 748. The dirty flag correctly forced reconstruction. Reusing that saved background would have restored the old terrain.
* Physical VGA checks covered 3,736,880 edge samples on Runs and 4,540,704 on stock fallback across the opening, river and bridge routes. No sampled edge errors or empty frames occurred. The separate motion check recorded 77 camera steps with zero backward shifts. Black startup lasted 53 scans and the boot check sampled 22,646,564 pixels. Fast menu return, pause and resume, attract cancellation, extra lives, death, restart and recovery of a missed M passed.
* The art tests verified 17 masks, 139 rebuilt patches, 105 bridge backgrounds and 104 smoke overlays. Independent native tests covered 2,520 BLIT cases, 960 tile strips, five rejected strip requests, 3,315 span streams, 4,096 tracker ticks, 1,024 voice sets and 7,260 row-height and phase combinations. The vertical sprite fixture checked 2,918,400 bright-line samples per ROM.
* Each new audio path matched Preview 6 across 4,048 music rows, 372 pulse effect rows and 379 noise rows. The noise comparison checks pitch, level, attenuation and key. The interrupt-driven XOR phase and exact HSYNC write index can vary. The separate constant-register viewport fixture matched all 6,430 audio samples and checked 844,800 VGA samples per run. This is not a claim of bit-identical live PCM.
* Tide Harbor passed 600 scrolling frames and its input and sound checks on Runs. All 24 Node unit tests and four standard build checks passed. Rebuilding the regular optimized GT1 produced the exact Preview 6 binary.

These checks cover the JavaScript emulator, the scripted routes and specific manual-input scenarios. Physical hardware, all possible input timings and the complete GT1 library remain unverified.

## Local build and replay

Run from this worktree using the [local game inputs](../../games/contra/README.md) and the same GLCC as the [compatibility study](contra-rom-compatibility.md). The ROM builder writes under the worktree. The game builder writes a separate named GT1 and map under the main build directory. The test harness verifies the image hashes before running.

```bash
set -e
for image in scroll rows3 window runs
do
    python -I rom/experiments/column.py --source ../../../.local/rom/source --"$image"
done
python -I games/contra/opening.py --project ../../.. --modes 2 --runs
node rom/experiments/rows-test.mjs --runs --all-phases
node rom/experiments/window-test.mjs
node rom/experiments/vertical-test.mjs ../../../build/emulator/resources/gigatron.rom --runs
node tests/contra-opening.mjs ../../../build --rom-lab=runs --blit-test
node tests/contra-opening.mjs ../../../build --rom-lab=runs --runs --probe-test
node tests/contra-rom-audio.mjs ../../../build
for image in '' --rom-lab=runs
do
    for game in '' --runs
    do
        for route in --idle --mate
        do
            node tests/contra-opening.mjs ../../../build $image $game "$route" --demo --profile --unique
        done
    done
    for route in --idle --mate
    do
        node tests/contra-opening.mjs ../../../build $image --runs "$route" --demo --profile --render-audit
    done
    for check in --raster --river --bridge-vga
    do
        node tests/contra-opening.mjs ../../../build $image --runs "$check" --solo
        node tests/contra-opening.mjs ../../../build $image --runs "$check"
    done
done
for check in --boot --idle --options --quick-back --over --code --reward --motion --capsule --masks --patches --underlay
do
    node tests/contra-opening.mjs ../../../build --rom-lab=runs --runs "$check"
done
node --test tests/*.test.mjs
node tests/harbor-replay.mjs --runs
```

With the local emulator resources assembled, copy the separate GT1 and its map into this worktree's build directory. Start `python -I emulator/runjs/serve.py --port 0 contra-runs.gt1`. Append `&rom=runs.rom` to the printed URL to enable the lab ROM. The printed URL without the extra parameter uses stock.

| Image | SHA-256 |
| --- | --- |
| Stock 128k7s8 | `3b3be025f31b1e9158d61b37ef7393e4fcd536f43ce89e707823c307e43c1e59` |
| Preview 6 | `bb1948e43d13d186b92551a9851b8478d6a490175c812b32789631153f40df46` |
| Runs ROM | `e282404707d94a6df987d5a91564c77fa81dca44bd7a0c470d6404ea027f8314` |
| Runs GT1 | `b65d96aee91f2c00be3152384cc05e3cdeb252f43296b50dfacfc14633404cb8` |
