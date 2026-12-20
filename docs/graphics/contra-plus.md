# Snow Field bonus on a 128K Gigatron

Mode 2, 2026-12-20, branch `codex/contra-rom`. The single-file build keeps the [four-stage campaign](contra-base2.md) and adds three playable encounters after Base 2. The title still advertises stages 1–4. A separate BONUS card introduces Snow Field.

## Play

Choose [standard 128k7s8](http://127.0.0.1:8769/?gt1=contra-plus.gt1&rom=gigatron.rom&watch=1) or [Unpack](http://127.0.0.1:8769/?gt1=contra-plus.gt1&rom=unpack.rom&watch=1). The local emulator installs the GTB3 trailer once. All later loads run on the vCPU. No SD card or subsequent requests for game data are required.

Jump over the first tank's shots and shoot to the right. The second tank fires pairs of shells. Move sideways to dodge the carrier's falling shots and hold Up while firing to hit its underside. A small flying saucer can intercept shots. The gold line below the score shows remaining armor. The player keeps lives, score, weapon, rapid fire and the optional companion. Start after the last clear returns to Base 1 as in the earlier build.

These are fixed-screen adaptations of the two tank encounters and the carrier battle. The original cartridge supplies the tile and sprite graphics, the carrier tile order and the Snow Field music. The combat timing, health, positions and AI are specific to this version. The 21-section approach, scrolling terrain, remaining enemy waves and stages 6–8 are absent.

## Memory lifetime

1. Jungle runs from the same prefix as the four-stage version. It owns the art window until the handoff.
2. With interrupts stopped and the display black, the continuation uses the previous 4 KiB program dictionary. The bootstrap copies a short routine from bank 3 at $8040 to common RAM at $7D00. The decoded program is installed in bank 1 before the scratch space changes owners.
3. The routine reads 58 pages from the outgoing Jungle art window into $0800–$41FF. These bytes seed an LZ stream for both sprite sets. It expands 13,312 bytes starting at $4200, below the handoff record at $7CF0.
4. The old compressed program is now expendable. The routine overwrites part of that storage with 13,526 bytes of literal streams starting at $8300. This lets either existing decoder load sprites, including on replay. Both bases share one set. Waterfall and Snow Field share the other. Gameplay continues to read the same transparent span format.

| Bank 3 at initial load | Bytes |
|---|---:|
| Directory and loader | 768 |
| Packed continuation | 15,320 |
| Packed pair of sprite sets | 3,884 |
| Base 1 map and atlas | 3,923 |
| Waterfall map and atlas | 3,317 |
| Base 2 map and atlas | 3,684 |
| Snow Field map and atlas | 1,558 |
| **Used** | **32,454** |
| **Free** | **314** |

The cache occupies reclaimed space within this budget. Its size is not added to the initial load. The executable file remains 72,545 bytes. The music compiler gives Snow Field its own 46-byte envelope region. The card replaces inactive envelopes, then game over, clearance or a return to Base 1 restores the original bytes. The 8-bit envelope cursor and the real-time player stay unchanged.

## Checks

The test compares the common prefix and the terrain bytes of stages 2–4 against the four-stage binary. It checks every retained pose, including all transparent runs. The bonus build omits ten unused base entries and one unused waterfall entry. The test also reconstructs the cache from both dictionaries, checks the block boundaries and verifies the remaining zero padding.

The emulator boots the same GT1 on both ROMs. The solo route uses the idle demo and the companion route enters through Options. The test checks the installed program and each live art bank, the Snow Field envelope swap and restoration, the two tank rooms, the carrier, and the victory card. A separate compositor rebuilds Waterfall and Snow Field frames from tiles and sprite runs. It accounts for the destroyed columns in the Snow Field background and checks projectile positions against the ice.

The existing stages keep their number of draw iterations. Moving frequently used variables into zero page shortens access to player coordinates, camera, input and room state. No game actors or draw passes were removed to make space. ROMs and published artifacts are unchanged. Physical hardware and exhaustive manual controls remain untested.

## First bonus build at e4b6e2a

The SHA-256 of the tested GT1 is `e360f57c2343bae1c680ed001a535fca33f7d738a298ddf40e78ff9bc25cf684`. Each row compares the same route on the same ROM. Combined rates divide completed draws by active time at 6,250,000 clocks per second and 104,200 clocks per video sample. The first two columns isolate changes to the existing gameplay. Cards, menus and loading are excluded.

| Route | Previous 1–4 FPS | New 1–4 FPS | Snow FPS | All active play FPS |
|---|---:|---:|---:|---:|
| Unpack solo | 23.55 | 23.74 | 29.27 | 24.45 |
| Standard solo | 20.67 | 20.83 | 28.92 | 21.82 |
| Unpack companion | 19.31 | 19.52 | 26.99 | 20.40 |
| Standard companion | 16.76 | 16.90 | 25.76 | 17.89 |

Jungle stayed at 27.27 and 20.88 solo FPS on Unpack and standard respectively. Each of stages 2–4 improved on every route. The initial handoff took 27 additional video samples on Unpack and 46 on standard, about 0.45 and 0.77 seconds. This cost occurs once after Jungle.

All four routes reached BONUS CLEAR. Each solo replay checked 626 Waterfall and 1,001 Snow frames. Each companion replay checked 594 and 977. After removing identical images, Snow Field reached 28.22 and 27.88 distinct solo images per second on Unpack and standard respectively. The corresponding companion results were 26.05 and 24.86. The campaign still falls short of 30 FPS. All 27 emulator tests passed. The original three-stage and four-stage GT1s rebuilt byte for byte.

## Preparing sprites during the stage card

The new Mode 2 GT1 has SHA-256 `331001e084b16bf1256d66e8ba60cd7762c8e89624b5e79f620ff28840379939`. On the standard ROM the transparent drawing routine accounted for 24.0%, 21.1% and 24.3% of measured vCPU fetches in Base 1, Waterfall and Base 2 during companion play. The same routine accounted for 4.6%, 8.3% and 4.8% on Unpack. These are instruction fetch shares. They exclude time spent executing native instructions inside a SYS.

The standard ROM now prepares 11 frequently used poses on each base card and 35 on the Waterfall and Snow cards. The last 111 bytes of each padded sprite block hold a list of pose IDs and span addresses. The vCPU builds one short routine per pose in unused art pages below $FF00. Each 13-byte instruction sequence places one opaque run, skips its three metadata bytes and copies its pixels. A maximum of 19 runs plus RET fits in a page. Longer poses resume at the next raw span. The renderer uses the original path for sprites crossing the row wrap, and ROMs offering SYS_Runs keep their native drawing path. The original art remains intact.

Both ROMs draw the two common 3×3 bullets directly from program RAM when they fit before the row wrap. The builder derives opaque pixels from the original spans and requires identical masks across all four art images. The pose and size table pointers now live in zero page. Background restoration keeps its stop index in a register. Live projectiles update their lifetime and adjacent weapon byte in one word operation. The positive lifetime prevents a borrow into the weapon byte.

| ROM and route | Jungle | Base 1 | Waterfall | Base 2 | Snow | Previous average | New average |
|---|---:|---:|---:|---:|---:|---:|---:|
| Standard solo | 20.88 | 21.93 | 20.46 | 22.61 | 29.32 | 21.82 | 22.51 |
| Standard companion | 15.71 | 19.50 | 17.34 | 19.35 | 27.36 | 17.89 | 18.74 |
| Unpack solo | 27.27 | 21.43 | 20.76 | 22.58 | 29.29 | 24.45 | 24.54 |
| Unpack companion | 20.90 | 19.13 | 17.37 | 19.34 | 27.22 | 20.40 | 20.50 |

All four runs reached the victory card. Each of the 20 stage and route comparisons matched its previous draw count and SHA-256 digest of consecutive sampled 128×112 playfields. The measurements exclude the HUD. The Jungle test samples when the tick changes at a video boundary. The continuation test samples after publication. No stage took more gameplay samples. Counts of distinct Snow images per second were 28.26 and 28.23 for standard and Unpack solo. Including transitions, the standard solo and companion demos reached the last victory 499 and 897 video samples earlier. The two Unpack routes saved 59 and 88 samples. The experiment costs 345 bytes of bank 3. Jungle remains unchanged, and sustained 30 FPS remains open.

## Reproduction

Use the same local cartridge, assembly archive and ROMs as the four-stage build. The artwork test requires a baseline build in `build/base2`. Run these commands from the research worktree.

```sh
python -I games/contra/opening.py --project ../../.. --modes 2 --runs --base2
python -I games/contra/campaign.py --project ../../.. --base2
python -I games/contra/campaign.py --project ../../.. --plus
python -I tests/contra-plus.py --project ../../..
node tests/contra-campaign.mjs stock --plus --pixels --capture
node tests/contra-campaign.mjs unpack --plus --pixels --capture
node tests/contra-campaign.mjs stock --plus --pixels --mate
node tests/contra-campaign.mjs unpack --plus --pixels --mate
node --test tests/*.test.mjs
```

For performance comparisons, use the current replay harness on both binaries, with each binary's matching map and raw art files. Save the output of each `--pixels` run under a prefix followed by `solostock.log`, `matestock.log`, `solounpack.log` or `mateunpack.log`. Add `--hot` to print instruction fetch shares. For the measurements above the prefixes were `build/plus/before` and `build/plus/cache`.

```sh
python -I tests/contra-compare-routes.py build/plus/before build/plus/cache
```
