# Karateka for Gigatron 128K

**[Download Preview 1 · offline game and emulator](https://github.com/denjhang/Gigatron-Dev/releases/download/karateka-2026.12.23-preview.1/Karateka-128K7-2026.12.23-preview.1.zip)** · [Release notes and checksums](https://github.com/denjhang/Gigatron-Dev/releases/tag/karateka-2026.12.23-preview.1) · [Controls](#play-locally) · [Development story](#development-story) · [中文开发记录](games/karateka/README.md)

Climb the cliff, fight past the guards and the falcon, then face Akuma. Leave the game untouched to watch the native demo reach Mariko and return to the title in about **18 minutes**.

| The red title | First fight on the cliff |
| --- | --- |
| ![Red Karateka lettering and Gigatron port credits](games/karateka/screenshots/title.png) | ![The hero kicks toward a blue guard with Mount Fuji behind them](games/karateka/screenshots/first-fight.png) |

Jordan Mechner created the original Apple II game, released by Brøderbund in 1984. Denjhang & Codex developed this unofficial 2026 port for the Gigatron vCPU. It runs in **Mode 2** at 160 × 120 logical pixels on a 128 KiB machine.

## Play locally

1. Extract the complete ZIP. Open a terminal in the folder containing `gt` and `README.md`.
2. Run `python -m http.server 8794 --bind 127.0.0.1` with Python 3. On Windows, `py -3 -m http.server 8794 --bind 127.0.0.1` also works.
3. Open [Karateka in your browser](http://127.0.0.1:8794/gt/index_128k.html?gt1=karateka-sd.gt1). Click the display to enable sound if the browser starts muted. Keep the server running while you play.

The game needs **both** `gt/karateka-sd.gt1` and `gt/sd.vhd`. The first contains the native program. The second supplies graphics, scenes and audio through SPI. The included runJS emulator mounts it automatically and uses the standard **128K7S8** ROM. All browser dependencies are local.

**To play the first fight**, hold Right as the climb music ends. Run toward the guard, release Right and press A and B together to take your stance. Keep your distance and try a middle kick. Lower your guard before approaching Mariko.

| Action | Controller | Browser keyboard |
| --- | --- | --- |
| Advance title or story | A, B or Start | Delete, Insert or Page Up |
| Scroll story faster / back | Down / Up | ↓ / ↑ |
| Advance / retreat | Right / Left | → / ← |
| Enter or leave fighting stance | A + B | Delete + Insert |
| Kick / punch in stance | A / B | Delete / Insert |
| Aim high / middle / low | Up / neutral / Down with attack | ↑ / no arrow / ↓ with attack |
| Bow while standing | B | Insert |
| Return to title during play | Start | Page Up |

The tower and the encounter with Akuma always play through. Leave the controls alone for five seconds after the climb music and **DEMO PLAY** takes over. Press a game button to exit the demo. Select is unused.

## Development story

### Reading the original game

We followed the Apple II disk loader to reconstruct six memory layouts. A browser recording kept the two high-resolution graphics pages, CPU state, input and speaker transitions on one cycle clock. The recording yielded 8,929 page flips and 138,174 speaker transitions. The cold-start run ended in defeat against Akuma. An earlier winning trace supplied the separate ending reference.

One detail changed the opening considerably. The Apple II attract sequence moves the hero by itself. In a live game the program reads the keyboard. We heard the same climb tune in both sequences because the original played each sequence once. The port plays the tower scene, the confrontation and a single climb before handing control to the player.

| The moonlit fortress | Akuma and Mariko |
| --- | --- |
| ![The roofs of the tower against a full moon](games/karateka/screenshots/castle.png) | ![Akuma with the falcon in the palace](games/karateka/screenshots/akuma.png) |

### Making the climb playable

A separate movie used to end with a visible change of scale. We redrew the coast and Mount Fuji, used solid six-bit colours for the sea and floor, and moved all eight climb poses onto the battle background. Only a hidden 32 × 44 region changes. The last pose stays on screen for the music and the first playable frame. Fourteen identical health triangles remain in place throughout.

| Crossing the cliff edge | Standing before the first input |
| --- | --- |
| ![The hero climbing above the blue sea](games/karateka/screenshots/climb.png) | ![Standing at the cliff edge under Mount Fuji](games/karateka/screenshots/coast.png) |

### Timing the first shout

The original speaker trace puts the 5.066-second climb theme on page 8. Five footfalls follow before the first stance call on page 31. We used the writable waveform tables to reproduce the recorded speaker signal and kept the game clock running through the quiet transitions. The port suppresses the short scene-change pulse at `$0C4C` while preserving its duration.

On the no-input route the first call starts at **01:40.987** from the title and lasts 353 ms. Its 250–3,400 Hz waveform correlation with the original sample is 0.992. The [66 call measurements](games/karateka/verification/calls.csv) include the falcon.

| Entering the first stance | Facing the falcon |
| --- | --- |
| ![The hero and guard facing one another in fighting stance](games/karateka/screenshots/stance.png) | ![The blue falcon swooping at the hero](games/karateka/screenshots/falcon.png) |

### Getting the demo through the gate

A compact stream of button presses drives the first three areas. Each run stores a three-bit input and a five-bit repeat count. In the last duel the demo chooses attacks according to distance. Both routes use the same hit detection, health, enemy logic and camera as a player holding the controller.

On the way to the palace, kick the mechanism and wait for the gate to rise before you run through. Inside, kick the doors and watch the height of the falcon's dive.

| The gate | A palace door |
| --- | --- |
| ![The hero by the portcullis](games/karateka/screenshots/gate.png) | ![A high kick opens the first palace door](games/karateka/screenshots/palace.png) |

### Checking the result

We ran three routes in the 128K emulator. One used no input, one skipped the story and released the controls, and one supplied the same moves through the serial controller. Each completed 4,412 actions across 18 encounters. The browser comparison checked the changed Canvas frames against the emulator's RGB output and the recorded audio against OUTX.

| Check | Preview 1 result |
| --- | --- |
| Apple II through the falcon | 4,362 pages paired, 4,163 actor states matched, [1,468 sound events in order](games/karateka/verification/cue-pairs.csv) |
| Browser pixels | 5,052 changes matched, no missing or extra pictures |
| Browser audio | 1,559 audible events and four intentionally silent transitions matched the GT output |
| Motion on the emulated clock | 4.58 action updates/s overall, 5.22 in combat. Comparable sections took 2.4–2.9% longer than the Apple II |
| Real-time pacing | **Open issue.** 4,692 of 5,051 browser wall-clock intervals missed the one-refresh tolerance in the offline capture |

The final duel takes a different route from the winning Apple II trace. Scene loading still produces black intervals. The framing, some palace details and the falcon hit effect differ. The music timing in the source material differs from the cold-start trace by up to 0.852 ms. The ending tune plays once and returns to the title.

<details>
<summary>Ending screenshots</summary>

| Last hit | Reunion |
| --- | --- |
| ![The last kick against Akuma](games/karateka/screenshots/final-kick.png) | ![The hero and Mariko reunited](games/karateka/screenshots/reunion.png) |

</details>

All screenshots are unmodified **640 × 480** PNGs captured from the GT browser canvas. The dark rows are part of the Mode 2 output. The [capture index](games/karateka/screenshots/frames.csv) records each sequence number, time from title and file digest.

## Source and verification

- [Native game loop](games/karateka/game.c) · [World and demo logic](games/karateka/world.h) · [Display routines](games/karateka/display.s) · [SD data format](games/karateka/card.py)
- [Porting notes, build prerequisites and test commands in Chinese](games/karateka/README.md) · [Development log](docs/development-history.md) · [Browser measurements](games/karateka/verification/browser.json) · [Timing breakdown](games/karateka/verification/verified-cadence.json)

The source tools require a separately supplied original Apple II disk and intermediate files generated during analysis. To play without rebuilding, use the release ZIP. It includes the port and the local emulator with their dependencies. The original Apple II disk, NES cartridge and development captures are excluded.
