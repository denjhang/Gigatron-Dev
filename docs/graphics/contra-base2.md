# Four stages in one 128K GT1

The [Snow Field bonus build](contra-plus.md) adds two tanks and a carrier encounter to this route in a separate GT1.

On 2026-12-20 the Mode 2 build on `codex/contra-rom` completed Jungle, Base 1, Waterfall and Base 2 on both the standard 128k7s8 ROM and the experimental Unpack ROM. The fourth memory bank has 639 bytes left. The smallest Snow Field terrain tested needs 2,808 bytes. The fifth stage is absent from this build.

## Playing the local build

Open [Unpack](http://127.0.0.1:8769/?gt1=contra-base2.gt1&rom=unpack.rom&watch=1) or [standard 128k7s8](http://127.0.0.1:8769/?gt1=contra-base2.gt1&rom=gigatron.rom&watch=1) in the local 128K emulator. Both load `contra-base2.gt1` (72,545 bytes, SHA-256 `a00b54cbdfde1d892c0c567b020016d1af7f88ce8db44a8a64c2a84d0add5595`). The loader must install the GTB3 trailer in bank 3. There is no SD card, subsequent fetch or ROM change. The [three-stage build](contra-campaign.md) remains available and rebuilds byte for byte.

The title reads `STAGE 1~4`. Use the same controls as in the three-stage version. Base 2 follows the summit fight and carries over lives, score, weapon, rapid fire and companion state. Destroy the marked targets in each of eight barrier rooms. Hold Up to advance when the barrier drops. Break the three defenses and defeat both Gemini targets in the last room. Each has ten hit points. Enemy timing, shots and the stationary twin attack pattern are simplified. The adaptation uses the existing base and boss music. After victory, Start restarts at Base 1. Reload to see the title again.

## Bank 3 allocation

| Content | Packed bytes |
|---|---:|
| Header and bootstrap area | 768 |
| Continuation program | 13,487 |
| Base 1 map, shared sprites and tile data | 1,162 + 3,320 + 2,761 |
| Waterfall map, sprites and tile data | 1,090 + 3,630 + 2,227 |
| Base 2 map and tile data | 1,121 + 2,563 |
| Used | 32,129 |
| Free | 639 |

The continuation expands to 22,016 bytes. Its independent compressed size is 15,868 bytes. Reusing 4 KiB of the outgoing Jungle program as LZ history saves 2,381 bytes. With interrupts disabled and the screen black, the bootstrap copies bank 1 pages $D0–$D7, $E8 and $F3–$F9 to $0800–$17FF, switches back to bank 3 and expands the program from $1800. The packer excludes mutable BSS locations. The independent decoder reproduces the same program after inverting every BSS byte in the dictionary.

Each stage has three pointers to compressed blocks. Both bases share one sprite block, including the Gemini poses. Each room builds its own 240-byte hit mask at $F800. To make space, the four-stage build uses the general sprite span routine on the standard ROM in place of duplicate compiled pose routines. Unpack retains accelerated sprite drawing. The three-stage build keeps its compiled routines.

## Emulator measurements

These are full attract runs, including the menu-driven companion route. Rates count completed draw loops during active play at 6,250,000 clocks per second and 104,200 clocks per video sample. The combined rate divides total draws by total active seconds. It excludes title movement, transitions and the victory card.

| ROM and route | Jungle | Base 1 | Waterfall | Base 2 | Combined FPS |
|---|---:|---:|---:|---:|---:|
| Unpack solo | 27.27 | 21.06 | 20.20 | 22.18 | 23.55 |
| Standard solo | 20.88 | 20.45 | 18.86 | 21.33 | 20.67 |
| Unpack companion | 20.90 | 18.73 | 16.85 | 18.95 | 19.31 |
| Standard companion | 15.71 | 17.88 | 15.80 | 17.78 | 16.76 |

Both solo runs drew Base 2 1,620 times, over 4,380 Unpack samples and 4,555 standard samples. The title advanced at 31.19 steps per second. Each route passed the Waterfall pixel checks (626 solo or 594 companion), reached both Gemini targets and cleared Base 2. No route averaged 30 FPS. These results cover the emulator only. Manual input combinations, NES parity and physical hardware remain unverified.

## Snow Field capacity test

The initial terrain has 21 sections, 16 distinct layouts and 149 distinct 8×8 cells. The test round-trips each compressed candidate.

| Terrain encoding | Bytes |
|---|---:|
| Palette-independent shapes | 3,362 |
| Shapes with reflection | 3,346 |
| 4×4 atlas with 16-bit pointers | 3,189 |
| 4×4 atlas with byte indices | 2,872 |
| Byte indices with repeated layouts stored once | 2,808 |

The best candidate exceeds the free space by 2,169 bytes. The event stream adds 147 bytes. A separate score packing pass estimates another 399 bytes, bringing the estimated deficit to 2,715 bytes before new enemy art, changed terrain, code, envelope data or tables. The experimental envelope pool grows from 230 to 276 bytes and exceeds the current 8-bit offset range. A fifth stage would need more space and an updated envelope representation. These trials measure the current design and do not establish a hardware limit.

## Eight-stage capacity estimate

The existing four-stage layout cannot hold the full campaign. The capacity test reads the US level headers, screen lists, initial background palettes and enemy data. It tries word pointers, byte indices and deduplicated layouts for each 4×4 atlas. The following sizes use the smallest of these three encodings per stage.

| Stage | Sections | Terrain bytes | Event bytes |
|---|---:|---:|---:|
| Snow Field | 21 | 2,808 | 147 |
| Energy Zone | 13 | 2,483 | 122 |
| Hangar | 15 | 3,298 | 215 |
| Alien's Lair | 11 | 2,949 | 124 |
| Independent streams | 60 | 11,538 | 608 |
| Joint streams | 60 | 11,299 | 602 |

Joining the terrain streams saves 239 bytes. The test verifies the bytes with an independent decoder. This is an optimistic storage experiment. A real loader would also need to preserve history across stage boundaries or reconstruct it in the available scratch space. The test uses provisional GT colors for six additional NES colors. It omits alternate patterns loaded during play, animated terrain and collision tables.

The initial sprite pattern tables for the last four stages contain 338 distinct nonblank 8×8 NES patterns. Of these, 216 also occur in the initial tables for the first four stages. Their presence in the cartridge does not guarantee residency in the GT sprite cache. The other 122 patterns, masks, pose descriptions and animation still need a storage plan.

Assuming Hangar can reuse the Jungle score for free, adding the other three level themes and ending raises the separately compressed score from 1,912 to 3,691 bytes. The experimental envelope pool grows from 230 to 312 bytes. The current handoff overwrites Jungle, so retaining its song would itself require a change.

Terrain, events and the score delta total 13,680 bytes. After the 639 free bytes, the estimated gap is **13,041 bytes** before sprites, enemy and boss code, envelopes, ending graphics, tables and loader changes. This estimate is specific to the encodings tested. It does not establish a theoretical minimum.

The critical point is live memory during Jungle. A single-load build has to retain everything needed later while the first stage is still running. Reclaiming Jungle at the stage card helps with decompression but cannot recover data that was never stored. A useful next test would keep one horizontal engine, player and score player resident, stream narrow terrain strips from compact maps, and measure actual peak RAM across each handoff. Even reclaiming the entire 13,487-byte continuation program would leave only 446 bytes under this estimate, before replacing its behavior. External stage packs would avoid this storage constraint at the cost of requiring a loader after startup.

## Reproduction

Use the original local cartridge and assembly archive with the toolchain and ROMs described in the [three-stage notes](contra-campaign.md). Run from the research worktree. Keep the binaries and extracted data in ignored build directories.

```
python -I games/contra/opening.py --project ../../.. --modes 2 --runs --base2
python -I games/contra/campaign.py --project ../../.. --base2 --preview
python -I tests/contra-capacity.py --project ../../..
node tests/contra-campaign.mjs stock --base2 --capture --pixels
node tests/contra-campaign.mjs unpack --base2 --capture --pixels
node tests/contra-campaign.mjs stock --base2 --capture --pixels --mate
node tests/contra-campaign.mjs unpack --base2 --capture --pixels --mate
node --test tests/*.test.mjs
```
