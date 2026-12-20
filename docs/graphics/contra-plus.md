# Snow Field bonus on a 128K Gigatron

Mode 2, 2026-12-21, branch `codex/contra-rom`. The single-file build keeps the [four-stage campaign](contra-base2.md) and adds three playable encounters after Base 2. The title still advertises stages 1–4. A separate BONUS card introduces Snow Field.

## Pulse output and bass sharing

The 2026-12-21 local GT1 occupies 73,845 bytes and leaves 119 bytes free in bank 3. SHA-256 is `97625cb7628757cd0dc7d4464ddf3bd13fca1421e2cb3cf1cc34cace2804b5b2`. It runs on both existing ROM images. The measurements in the next section document earlier builds.

### Silent first notes

The transition from Jungle to Base 1 initializes both pulse tables. The invalid cache value `$ff` had the same two high bits as the first 75% duty instrument. The mixer skipped the waveform write, leaving all 64 cells at zero despite correct pitch and gain registers. In a controlled Base 1 run, pulse 2 stayed flat for 814 display refreshes (13.57 seconds). A later duty change finally filled the table. Releasing fire had no effect on that cache.

The score packer clears bit 5 of the pulse instrument byte because the tracker already handles length. The mixer includes that bit in the comparison against the cache. This distinguishes every duty from the invalid value without growing the hot comparison. Both oscillators now start Base 1 with 48 high cells out of 64.

### Routing on the cartridge and on GT

The US reference test runs the bank 1 driver with and without each of the normal, machine and spread shots. It compares 90 ticks of APU register state after a 150-tick lead-in for Jungle and Base 1. Only pulse 1 and noise differ. The register choice is fixed regardless of which part carries the melody.

In the GT campaign both pulses keep playing their music. Oscillator 3 temporarily plays the tonal effect at its original pulse duty, volume and sweep pitch. Oscillator 4 retains the noise part. The bass track advances throughout the takeover. On release, a silent sweep or a zero envelope, the mixer restores the mirrored 64-cell triangle and the current bass pitch and gain. ABI 1 SYS_Tones has a fixed pulse 1 overlay, so the GT1 uses its portable mixer for effects and the handoff back to bass. It resumes the native path on eligible music ticks.

Sustained fire can hide much of the bass. In a Place Jungle demo, effects occupied 3,798 of 5,734 tracker ticks, including 1,970 of 3,022 ticks with nonzero bass volume. Returning silent effect ticks to music freed 448 ticks. In a separate Base 1 fixture with 150 idle refreshes and a 40-refresh burst, 39 of 450 nonzero bass ticks overlapped effects. These counts describe the particular inputs and include other game sounds.

The `--detail` replay checks all 64 cells of each of the first three oscillator tables, waveform selectors, frequencies and gains at the return from every mixer tick. The separate cartridge check verifies the music before mixing. All checks use emulation. Physical audio output remains unmeasured.

| December 21 route | Mixer ticks | Returns to bass | Weighted draw FPS |
|---|---:|---:|---:|
| Place solo | 24,771 | 584 | 26.60 |
| Stock solo | 25,676 | 638 | 24.72 |
| Place with companion | 26,843 | 686 | 22.51 |
| Stock with companion | 28,287 | 736 | 20.84 |

All four routes retained three lives through Snow and returned to Jungle. The solo averages fell by 0.29 FPS on Place and 0.23 FPS on stock compared with the display fix. The two local Base 1 recordings use the emulated four-bit OUTX signal. The mono file contains the normal mix. The diagnostic stereo file puts separate runs with only pulse 1 and only pulse 2 on the left and right. It does not represent stereo hardware.

## Cartridge comparison

The local 2026-12-20 build follows the US cartridge through four adapted stages and three Snow Field encounters. Preview 7 is still the published build. The port uses a 128 × 112 playfield beneath an eight-row status strip. The blue DEMO PLAY label is a deliberate change requested for this version.

### What was compared

* **Jungle** follows the outgoing player's trailing edge. A partial rectangle goes through the same clipped copy as other actors. The companion keeps walking after the player has cleared the screen. Snow Field shifts each outgoing mask within a saved rectangle and copies only the visible run lengths. A one-column remainder is valid.
* **Base 1 and Base 2** use the room records in bank 2. Bank 0 delays the first soldier by 64 odd frames and selects a 240-tick initial core delay. The roller generator belongs to the fourth room of Base 1 and the sixth room of Base 2. The three running frames are $93–$95. Corridor bullets use $1e. The eye rotates $64 through four mirror states. Gemini uses the six frames $6d–$72. The port still simplifies soldier types, spawn sequences, perspective and boss attacks.
* **Waterfall** retains 48 map entries, including the three boss entries. Ten simultaneous slots cover the opening group. Empty trailing slots leave the inner loops. The vertical capsules start at NES Y $e0 with an X offset of $20. Two steps of the bank 7 velocity recurrence produce each horizontal sample. The 36-sample loop closes a fractional drift at the seam. The world-space rise alternates two and one GT pixels per action.
* **Jump timing** starts at the US launch velocity of −1040. Gravity is 24 in the GT projection because the fixed ledges at rows 41 and 36 are 40 pixels apart. The cartridge uses 35. The game integrates two steps per draw. The summit pan uses elapsed video ticks. Slower draws can still slow movement. The demonstration table stores ledge, takeoff, steering, aim and firing cues. It uses regular damage, bullet, ammunition and pickup logic.
* **Sound** is checked before effects take over a pulse or noise channel. The bank 1 driver runs on a 6502 interpreter using the supplied cartridge. The test compares four command countdowns and two pulse envelopes and duties on every active tick. The initial decay and the resumed decay have two distinct transition ticks. The port bounds the resume threshold before handing the note to either decoder. Indoor rapid fire leaves gaps between sound effects so the first pulse is audible. These checks do not establish identical analog output or DMC reproduction.
* **Stage exits** use the bank 3 timing sequence. The initial pause lasts 32 video ticks. After the walk or jump the minimum wait is 160 ticks, or 224 for Waterfall. The next card also waits for all four music streams to finish. The test requires the full 232 calls for $46 at every continuation exit.

### Mode 2 measurements since Preview 7

Each row covers one input-driven run from the title through the carrier. Rates count completed gameplay draws per second of emulated time. The combined columns use all five sections weighted by their elapsed scans. They exclude cards and exit delays. The final column counts only frames where the sampled playfield changed.

| ROM and party | Jungle | Base 1 | Waterfall | Base 2 | Snow | Combined | Changed |
|---|---:|---:|---:|---:|---:|---:|---:|
| Place solo | 27.55 | 27.55 | 23.05 | 28.08 | 29.54 | 26.89 | 26.57 |
| 128k7s8 solo | 21.16 | 26.70 | 22.92 | 27.43 | 29.60 | 24.94 | 24.65 |
| Place with companion | 21.26 | 24.46 | 19.41 | 25.11 | 28.73 | 23.12 | 22.84 |
| 128k7s8 with companion | 15.77 | 23.07 | 19.41 | 23.87 | 28.35 | 20.98 | 20.77 |

All four recorded demos retained three lives. On the climb the replay checks slot reuse, removals and score changes on each draw. It accounts for 45 entries before the three boss records. They include 29 combat enemies, six supply targets, five cave rocks, three platforms and two flames. All 29 combat enemies and all six supply targets were destroyed. One rock also scored a hit. The remaining rocks, platforms and flames left the viewport. The route opened F, L, B, R, S and M in order and took the first five, keeping spread fire over M. The log records releases separately from catches. This coverage applies to the adapted climb. The indoor generators, summit hands and every original NES encounter have no equivalent exhaustive kill check.

At 2,035 shared solo ticks and 1,856 shared companion ticks, all Jungle playfield pixels agreed across the two ROMs. During a solo Jungle drop, Place averaged 23.76 FPS and stock averaged 18.16 FPS. The maximum displayed vertical displacement was four pixels on each. A four-tick simulation budget limits catch-up after a pickup. Frame pacing still varies under load. The Waterfall and Snow checks reconstruct the terrain and sprite layers independently of the display buffer. Indoor timing and picture identity across ROMs remain open.

On each route all four active music command counters matched the reference. Both pulse volumes and duty settings matched before mixing. In this earlier build, shooting and other effects claimed pulse 1 on 1,095 of 2,695 corridor ticks in Base 1 on Place.

### Storage and replay

The first 96 title columns use LZ compression. The remaining title space holds the first part of the continuation stream. The final 32 columns still stream during the slide. Tile references expand in place before the atlas is installed. The active terrain renderer continues to read the original two-byte pointers. One page ring supplies both the suffix and prefix on the portable scrolling path. The updated GT1 uses the existing ROM capability probes. Both ROM images remain unchanged.

The timing table above describes the earlier 73,848-byte build (`cad278fb9622cd4961e72aef07815dbf09b50617ca48712954679df41316fe8a`). The local display fix occupies 73,862 bytes and leaves 118 bytes free in bank 3. Its SHA-256 is `b6770f3631a2851fd8e3889876df340867523c2ed70a847177c5384d8f38b3ee`. Physical hardware remains untested.

#### Startup and stage borders

The continuation previously started at offset `0x754`, overwriting the title stream's zero terminator. The decoder wrote 13,452 pixels into an 11,520-pixel region. The excess appeared as a multicolored stripe during the slide and as stray dots in the margins of the settled title. The packer now walks the stream, checks the expanded size and emits the first free offset (`0x755` for this build) to both the assembler and the layout map. An independent decoder checks the packaged bytes. The replay also checks all 128 unused bytes of each title row.

During direct GT1 loading the web emulator clears the canvas, keeps tracking sync and resumes drawing at the next vertical sync after the load finishes. This prevents a glimpse of uninitialized video memory during ROM startup. Booting the ROM alone remains unchanged.

On Place the stage renderer put the first terrain bands on screen before enabling its 128-dot window. During the first 13 scans of Base 1 and Waterfall, the raster included part of the second copy of the terrain. The renderer now enables the window before the first band. To check for leakage, run `node tests/contra-video.mjs place` and `node tests/contra-video.mjs stock`. The test reads the RGB and sync pins of the emulated processor, including the side columns outside the cropped gameplay captures. It checks every visible playfield line after the title settles until the replay request.

With deterministic power-on RAM (seed 17), Place reached the replay request at VGA frame 25,692 and stock at 26,763. From the settled title onward neither run exposed a lit pixel in the two 16-dot playfield margins. In a separate Jungle test, controller inputs for Start, right, jump and fire exercised six solo runs and five Game Over returns. Active play lasted 18,100 refresh intervals (301.76 seconds), excluding menus and stage cards. This input test covered the opening stage. The full route used the built-in demo. Scan counts measure display time, not game draw rates.

Both solo replays finished with three lives and entered Jungle again after returning to the title. The display fix averaged 26.89 draws per second on Place and 24.95 on stock across the five playable sections. Both runs passed 1,880 Waterfall and 1,145 Snow pixel checks. Music command lengths and both pulse envelopes and duties matched the reference before mixing. No physical audio measurements were made.

Run the following commands after building the four-stage and Plus targets. Append `--mate` to each replay command for the companion logs. Use `--fallback` in place of `--reload` to test a loader without replay support.

```sh
python -I tests/contra-plus.py --project ../../..
node tests/contra-campaign.mjs place --plus --detail --pixels --transitions --rewards --reload
node tests/contra-campaign.mjs stock --plus --detail --pixels --transitions --rewards --reload
python -I tests/contra-compare-jungle.py stock place
python -I tests/contra-check-continuation.py --project ../../.. place stock place-mate stock-mate
```

## Play

Choose [standard 128k7s8](http://127.0.0.1:8769/?gt1=contra-plus.gt1&rom=gigatron.rom&watch=1) or [Unpack](http://127.0.0.1:8769/?gt1=contra-plus.gt1&rom=unpack.rom&watch=1). The local emulator installs the GTB3 trailer once. All later loads run on the vCPU. No SD card or subsequent requests for game data are required.

Jump over the first tank's shots and shoot to the right. The second tank fires pairs of shells. Move sideways to dodge the carrier's falling shots and hold Up while firing to hit its underside. A small flying saucer can intercept shots. The player carries lives, score, weapon, rapid fire and the optional companion between stages. Losing a life resets the weapon and rapid fire.

These are fixed-screen adaptations of the two tank encounters and the carrier battle. The original cartridge supplies the tile and sprite graphics, the carrier tile order and the Snow Field music. The combat timing, health, positions and AI are specific to this version. The 21-section approach, scrolling terrain, remaining enemy waves and stages 6–8 are absent.

### After the carrier battle

With the updated frontend, **Start / Title** returns the player to the title after victory or Game Over. Demo cards automatically return after approximately three seconds. During active play, the interrupt counts A presses so that a short tap can leave the demo between draws. An idle title starts a fresh solo demo. Starting from the menu instead gives the player control. A new game resets score, lives, weapons and companion selection. There is no ending sequence, credits roll or second loop.

The continuation overwrites the opening program and Jungle graphics. A return to the title therefore needs the original GT1 again. The frontend keeps its input buffer and reinstalls it after a normal CPU reset and two SYS_Exec entries. It does no drawing, decompression or game simulation on behalf of the vCPU. There is no network fetch of the GT1 on this path. Watch mode still polls for a new build.

The optional replay handshake uses the five bytes at offset 40 in the GTB3 trailer bank. The file supplies ASCII `RLD1` followed by zero. A loader that can service a reboot writes one to the last byte in RAM. A common-memory vCPU routine selects bank 3, checks this byte and only then stops the music interrupt and writes two to request a reboot. The frontend checks once per simulation batch. Ordinary GT1s and older trailers receive no mailbox. A physical loader needs the same capability to support automatic replay. This has only been tested in emulation.

Without this service the card reads **Start / Base 1**. Start gives control to the player in the first room of stage 2 with three lives, zero points, the default gun and no rapid fire. The companion setting survives. Game Over retries the current stage. A during play leaves the demo for manual Base 1. Reload the GT1 manually to see the title again.

### Before loader-assisted replay

On 2026-12-20 a one-off emulator check extended the campaign replay at `5991de8` beyond its usual stop at `BONUS CLEAR`. Both Unpack solo and standard companion stayed on the card for 360 idle video samples and another 12 samples with A held for the first six. After five samples of Start and 220 released, both were in stage 2, room 0, with demo control off. Holding Left for 20 samples and releasing for five moved the player from x = 64 to x = 44 on both ROMs. Only controller input changed during the extension.

## Memory lifetime in the first bonus build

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

## Replay and envelope regression

The first replay build moved the 46-byte normal instrument envelope to $D0D6. A one-row BLIT wrapped the final four bytes to $D000. Both ROMs failed the restoration check after the carrier. The game now copies these linear tables with memcpy when entering a stage, finishing Snow Field or losing the last life there. The test still compares all 46 bytes at both transitions.

The initial fix took up to 0.02 FPS off the combined averages. The renderer now avoids the split test for patches starting on page 104 or earlier, since the asset builder enforces a maximum height of 24. An unrotated playfield also avoids the vertical modulo calculation. Taller offsets on the rotating ring retain the full split handling.

The replay build uses 32,571 bytes in bank 3, leaving 197. GT1 SHA-256 is `dab5653830fc7dff5a6b101678e699e266cd27d740f012340847537aff39d429`. Compared with 5991de8, all 20 stage and route combinations matched their prior playfield hashes and draw counts. No stage needed more scans. Overall FPS rose from 22.51 to 22.58 on standard solo, 18.74 to 18.82 on standard companion, 24.54 to 24.60 on Unpack solo and 20.50 to 20.57 on Unpack companion.

The headless test services the request by resetting the CPU and reloading the input through the shared GT1 parser. It verifies the unpacked Jungle code and graphics before checking the menu and the subsequent start. Standard solo tested the unassisted fallback. Both companion runs used Start and Unpack solo waited for the next demo. Another standard run left Base 1 with A. A separate Unpack fixture cleared only the demo flag in Base 1 and let enemies take all three lives. The Game Over card waited 300 video samples before Start returned to the title. The fixture contributes no benchmark samples. These cases do not exercise the browser's full event loop.

## Pairs ROM experiment

[Run Pairs locally](http://127.0.0.1:8769/?gt1=contra-plus.gt1&rom=pairs.rom&watch=1) with the same GT1 as the replay build. The ROM SHA-256 is `d165022367fcf32cb313633a31d43f416e69c4d926e66eb8d72463546c4e1579`. The only changed words relative to Unpack lie between $FB15 and $FBDA. ABI 1, the feature mask, all SYS addresses and the GT1 stay unchanged. The build leaves the standard and Unpack images available separately.

The old SYS_Runs copied two pixels and advanced the pointers in separate slices. Pairs does both in one 30-clock slice. The header selects a one-byte prologue for odd lengths. A pair starting at source offset $FE or $FF takes two single-byte steps so that the page carry remains correct. The 3,315 synthetic streams took 24,960,798 clocks, down from 38,952,366 on Unpack. They include transparent gaps, widths up to 255 and source page crossings. The harness also checks horizontal sync intervals.

| Mode 2 | Jungle | Base 1 | Waterfall | Base 2 | Snow | Unpack overall | Pairs overall |
|---|---:|---:|---:|---:|---:|---:|---:|
| Solo | 27.31 | 22.01 | 21.20 | 23.05 | 29.33 | 24.60 | 24.86 |
| Companion | 21.01 | 19.79 | 17.81 | 19.98 | 27.76 | 20.57 | 20.95 |

Both routes cleared the bonus and restarted. All eight stage and route comparisons after Jungle matched Unpack's frame hashes and draw counts. **The strict Jungle comparison fails.** Solo drew 2,334 times on both images. Companion drew 2,003 times on Pairs and 1,998 on Unpack. Both sampled hashes changed. Jungle can combine simulation steps when drawing falls behind, and its sampling point is a video boundary. Those effects make timing relevant. The precise cause of every different frame remains unverified.

An independent check snapshots the 120 framebuffer pages at entry to SYS_Runs, applies the live transparent spans in JavaScript and compares every byte when the vCPU resumes after the call. It ignores intervening IRQ fetches. All 1,086 solo calls (83,200 written pixels) and 1,131 companion calls (86,672 pixels) in Jungle matched. This check establishes individual call correctness on those routes. It does not replace the full frame comparison.

```sh
python -I rom/experiments/column.py --source ../../../.local/rom/source --pairs
node rom/experiments/rows-test.mjs --unpack
node rom/experiments/rows-test.mjs --pairs
node tests/contra-campaign.mjs pairs --plus --reload --exit-demo --check-spans
node tests/contra-campaign.mjs pairs --plus --reload --exit-demo --check-spans --mate
node tests/contra-campaign.mjs pairs --plus --reload --pixels >build/plus/pairsolopairs.log
node tests/contra-campaign.mjs pairs --plus --reload --pixels --mate >build/plus/pairmatepairs.log
python -I tests/contra-compare-routes.py build/plus/clip build/plus/pair --pairs
```

The last command needs matching Unpack logs with the prefix `build/plus/clip`. It intentionally retains the same strict gates and reports the Jungle differences above.

The full solo run with `--check-spans --pixels` checked 10,417 calls writing 925,789 pixels. The independent Waterfall and Snow compositors checked 626 and 1,001 images. The older standalone `contra.gt1` replay completed Jungle on Pairs with 950 points. With both standalone builds present, `node tests/contra-rom-audio.mjs build --pairs` compared 372 shot rows, 379 noise rows and 4,048 score rows successfully against the reference player. These are event checks, not waveform identity or a listening test.

## Place and the shared base border

[Play with Place](http://127.0.0.1:8769/?gt1=contra-plus.gt1&rom=place.rom&watch=1). The ROM SHA-256 is `44a34be5ec0cd4335fe55904d1e6aaa6bc4111ce82a1fcd2c4bec96b0b46f0cb`. The 72,568-byte GT1 SHA-256 is `de2981b1999c6b42347c49d50b319862ed8b5eae4224cd1c1439a53227014db3`.

### Native sprite coordinates

SYS_Place at $ED00 consumes 60 native clocks including SYS entry and return. It takes a bottom-centre anchor in R9, viewport origin in R11, viewport dimensions in R12, sprite dimensions in R15 and vertical phase in the low byte of vAC. Each packed pair holds x or width in the low byte. The caller checks the anchor before entry. The window can measure up to 128 by 128, the sprite must fit it and the width is limited to 63. The vertical phase must be below the row count. The result is the page-pitched top-left address in vAC. The call clamps the left edge to the interval from zero through window width minus sprite width, clamps the top edge at zero, then rotates the top row. The renderer still splits a sprite crossing the last physical row.

Only $09F5–$09F6 and $ED00–$EDFF differ from Pairs. The GT1 requires the existing GTR signature, ABI 1 and the full first capability byte before reading the extension tag $A6 at $09F5. Bit zero at $09F6 then enables Place. A test build checked just one bit at $09F5 and mistook an old ROM's NOP slot for a capability. The explicit tag fixes that failure. The startup probe installs a 23-byte sequence into RAM once. The portable placement code remains untouched on other ROMs.

The native test covers 28,928 placements including every Waterfall phase. The campaign test calculates the expected address independently at each native call and checks the returned vAC. It rejects a new call on an older image.

### Memory and room transitions

The Plus compressor looks back through up to 2,048 matching candidates. A precomputed boundary prevents dictionary copies from including mutable bytes. Stage loading expands the map and sprite data into adjacent RAM before decoding the atlas. The compressor can now refer to both blocks when encoding the atlas. Unchanged sprites still share a stream between stages. No new runtime decoder is required.

Compression alone recovered 268 bytes in bank 3. With the new code installed, 32,522 bytes are occupied and **246 bytes remain free**. The independent decoder reconstructs every two-bit row and compares all four atlases to their live byte layouts.

Both bases have a two-cell border that is identical across the first six backgrounds. The build checks all those cells. The first room and boss still draw all 224 cells. Intermediate changes restore the old moving layers, draw the central 120 cells and publish the remaining dirty rectangles with the regular frame. Each transition retains the original animation steps.

### Comparing Jungle at the same simulation time

The previous comparison sampled the playfield on video boundaries. Jungle can advance two simulation steps before one draw, so two different ROMs can finish at the same logic tick after different numbers of draws. The additional test records each completed draw at the next vCPU fetch. It compares the whole 128×112 playfield, player state, camera, score, kills and demo position at every common tick. It reports how many draws only occurred on one route. The original scan-based comparison remains available.

Before the fixes, two shared ticks differed. At solo tick 1,478 the camera had moved before a direction reversal. Reusing the old sprite position placed the player one pixel too far right. At companion tick 3,440 the AI took a previous simulation step's scroll as current movement. The fast slide now requires the lead player to be at the scroll anchor, and the companion checks the scroll delta for its own step.

On the updated GT1, both previously failing ticks matched. Unpack and Pairs agreed on all 2,315 shared solo draws and all 1,954 shared companion draws. Solo had 18 Unpack-only and 20 Pairs-only draws. Companion had 41 and 44 respectively. The complete sampled sequences therefore still differ. Place matched all 1,942 solo and 1,831 companion draws also made by the standard ROM and completed an additional 393 and 167 draws respectively.

### Measured impact

| ROM | Solo before | Solo after | Companion before | Companion after |
|---|---:|---:|---:|---:|
| Standard | 22.58 | 22.89 | 18.82 | 19.04 |
| Unpack | 24.60 | 24.96 | 20.57 | 20.84 |
| Pairs | 24.86 | 25.27 | 20.95 | 21.22 |
| Place | — | 25.42 | — | 21.42 |

The previous GT1 is the replay build at 9703409. The [stage table](../../README.md#performance-and-tests) gives the new measured rates. Relative to the previous build, the first-stage fixes cost up to 0.08 FPS in Jungle. Strict comparisons against that build flag the changed Jungle frames and timing. The remaining four sections kept their playfield hashes and draw counts on all three existing images.

With the new GT1 held constant, Place and Pairs matched on all ten playfield sequences and draw counts. No section needed additional video scans. The two Place runs checked 16,005 solo and 19,651 companion placement calls. The other ROMs made zero calls. The overall rate is still below 30 FPS. Waterfall is the slowest solo section at 21.55 draws per second, with 19.97 distinct sampled playfield images per second.

```sh
python -I rom/experiments/column.py --source ../../../.local/rom/source --place
node rom/experiments/rows-test.mjs --place
for image in stock unpack pairs place
do
  node tests/contra-campaign.mjs "$image" --plus --jungle-timeline
  node tests/contra-campaign.mjs "$image" --plus --jungle-timeline --mate
done
python -I tests/contra-compare-jungle.py unpack pairs
python -I tests/contra-compare-jungle.py stock place
python -I tests/contra-compare-jungle.py pairs place
for image in pairs place
do
  node tests/contra-campaign.mjs "$image" --plus --pixels --reload >"build/plus/anchorsolo$image.log"
  node tests/contra-campaign.mjs "$image" --plus --pixels --reload --mate >"build/plus/anchormate$image.log"
done
python -I tests/contra-compare-routes.py build/plus/anchor build/plus/anchor --place
```

To inspect one completed draw, add `--logic=1478` to the solo timeline command. It saves a local RAM snapshot in the build directory and stops there.

### Replay and compatibility checks on Place

The older standalone Jungle GT1 finished its solo demo on Place with 950 points and returned to the title. The Plus test for Game Over clears the demo flag in Base 1 so enemy fire can take all three lives. After 300 video frames on the card, Start returned to the title and a new manual game began in Jungle. Separate runs checked leaving the demo with A on Unpack solo and standard companion. The standard solo run with the older loader returned to Base 1 after victory.

The standalone audio test on Place matched the Preview 6 reference on 372 gunshot rows, 379 noise rows and 4,048 score events. The noise comparison checks pitch, gain, attenuation and key. It allows the write position within a tick to vary. This test does not establish identical audio waveforms across the campaign.

These checks use the emulator core and the loader test harness. HTTP checks verified the locally served files. Physical hardware and a full browser session remain unverified.

```sh
node tests/contra-opening.mjs build --demo --profile --rom-lab=place --solo
node tests/contra-campaign.mjs place --plus --reload --game-over
node tests/contra-campaign.mjs unpack --plus --reload --exit-demo
node tests/contra-campaign.mjs stock --plus --mate --reload --exit-demo
node tests/contra-rom-audio.mjs build --place
```

## Gameplay corrections after Place

### HUD, pickups and weapons

Bank 1 uses `draw_hud_sprites` for every stage. The two programs now include the same `hud.h`. Both read the US tile pairs $02/$03 through $0A/$0B, scale them to four by eight pixels and use the cartridge's horizontal offsets. A manual game shows one medal per reserve life up to four. The demo shows the two GAME OVER legends even when the second character is absent. The companion still shares the lead player's life counter in this port. The custom gun, score, room, armor and stage-clear labels no longer occupy the top row. The title and stage card sample the same digit 4 from the original pattern.

The field test found an F at world x = 804 with its centre at y = 45 inside a platform whose top is y = 40. Bank 0 probes eight NES pixels below the item. The old projection aligned the centre to its own tile even when the probe and centre were in the same solid row. The GT now anchors the bottom of the 12×8 badge to the surface actually hit. The final visual correction rises by at most two rows per draw. Collision and pickup timing use the physical position throughout.

The previous demo also rejected L while carrying S, even with both centres at x = 75. The rank filter is gone. Bank 7's posture boxes now apply to both controller paths. A changed gun clears rapid fire, while a duplicate preserves it. The revised demo moves one two-tick input from running to firing before the fortress. The observed inventory is normal, M, M with rapid fire, S, F, S, S with rapid fire. All 20 enemies, both cannons and the gate still count. The additional F raises the score from 950 to 960.

### Transitions

* Jungle follows bank 3 $BE92. At NES x = $F8 the sprite retires instead of standing at the boundary. The remaining clear music and the timer continue.
* The bases use the elevator sequence at $BEC4. The US $91 poses carry the lead player up the left side and the companion up the right.
* Waterfall follows $BF13. The player approaches the centre, jumps and disappears during descent. The port uses the current GT scene and simplified timing.
* The Snow Field encounters use the rightward exit from $BF4C after the explosion sequence. These are still three fixed scenes.

The IRQ keeps the oscillators active while the tracker waits for stage decompression. The loader now clears pending effects, writes attenuation 127 to all four voices and invalidates the tone and duty caches. The test reads all four attenuation registers throughout the visible loading cards. This does not measure the analog output or rule out a click at the exact boundary.

The continuation dictionary grew from 16 to 19 pages. It samples $CF00–$D7FF, $E800–$E8FF, $F300–$FAFF and $8000–$80FF of the opening program, excluding mutable bytes. The decoder derives the program address from the dictionary size. The two elevator poses use two pages previously available to prepare stock sprite routines. The remaining poses use the ordinary renderer when no prepared routine fits.

### Preview 7 measurements

The 72,588-byte build has SHA-256 `7f2f0cdd0c2b5117b6ab578b3aa3e7f5b6c8a2bcd8442ff389b94cf27d467db6`. Bank 3 holds 32,610 bytes with 158 free. The last opening fragment ends at $FEE8. A larger experiment linked successfully but crashed on startup. The campaign builder now reserves the last page for the stack.

| Mode 2 route | Jungle | Base 1 | Waterfall | Base 2 | Snow | Overall | Airborne | Falling |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Place solo | 27.52 | 23.54 | 20.91 | 23.98 | 29.47 | 25.42 | 23.26 | 24.38 |
| Standard solo | 20.98 | 23.33 | 20.70 | 23.60 | 29.54 | 23.08 | 17.97 | 19.34 |
| Place companion | 21.03 | 20.72 | 17.43 | 21.34 | 28.54 | 21.47 | 18.46 | 19.63 |
| Standard companion | 15.75 | 20.36 | 17.56 | 20.74 | 28.27 | 19.34 | 14.41 | 15.56 |

Rates count completed draws per emulated second. Overall divides the sum of all stage draws by total active time. The last two columns cover the same 204 airborne and 89 descending pickup updates in Jungle. The vCPU7 code rejects empty ground cells before calling the dynamic surface check. The renderer also reuses backgrounds while scrolling when the badge is clear of the runner. Place solo took 526 video samples for airborne updates and 219 for descent, down from 547 and 227 before these optimizations. The largest observed vertical step fell from seven pixels to four. The companion run still takes up to five samples per descending update.

Standard and Place matched all 128 × 112 playfield pixels at 1,927 shared solo ticks and 1,827 shared companion ticks in Jungle. Later stage draw counts matched. The two bases have different sampled screen hashes across ROMs, so these tests establish neither identical presentation timing nor full visual equivalence. Both routes checked exits, card silence and the HUD in all five areas. Each ROM passed ten controlled pickup cases, demo cancellation and a Game Over return to Jungle. The old loader fallback was tested on standard solo. All figures come from emulation.

```sh
for rom in stock place; do
    node tests/contra-campaign.mjs "$rom" --plus --pickup-check
    node tests/contra-campaign.mjs "$rom" --plus --pixels --rewards --transitions --capture --reload
    node tests/contra-campaign.mjs "$rom" --plus --pixels --rewards --transitions --mate --reload
    node tests/contra-campaign.mjs "$rom" --plus --reload --exit-demo
    node tests/contra-campaign.mjs "$rom" --plus --reload --game-over
done
python -I tests/contra-compare-jungle.py stock place
```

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
node tests/contra-campaign.mjs stock --plus --fallback
node tests/contra-campaign.mjs unpack --plus --reload
node tests/contra-campaign.mjs unpack --plus --reload --mate
node tests/contra-campaign.mjs stock --plus --reload --exit-demo
node tests/contra-campaign.mjs unpack --plus --reload --game-over
node tests/contra-campaign.mjs unpack --plus --pixels --mate
node --test tests/*.test.mjs
```

For performance comparisons, use the current replay harness on both binaries, with each binary's matching map and raw art files. Save the output of each `--pixels` run under a prefix followed by `solostock.log`, `matestock.log`, `solounpack.log` or `mateunpack.log`. Add `--hot` to print instruction fetch shares. For the measurements above the prefixes were `build/plus/before` and `build/plus/cache`.

```sh
python -I tests/contra-compare-routes.py build/plus/before build/plus/cache
```
