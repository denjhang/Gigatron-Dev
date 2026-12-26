# Karateka for Gigatron 128K

**[Download Preview 4 · offline game and emulator](https://github.com/denjhang/Gigatron-Dev/releases/download/karateka-2026.12.27-preview.4/Karateka-128K7-2026.12.27-preview.4.zip)** · [GT1 only](https://github.com/denjhang/Gigatron-Dev/releases/download/karateka-2026.12.27-preview.4/karateka.gt1) · [Checksums](https://github.com/denjhang/Gigatron-Dev/releases/download/karateka-2026.12.27-preview.4/SHA256SUMS.txt) · [Controls](#play-locally) · [Development story](#development-story) · [中文开发记录](games/karateka/README.md)

Climb the cliff, fight past the guards and the falcon, then face Akuma. Leave the game untouched to watch the native demo reach Mariko and return to the title in about **12 minutes**.

| The red title | First fight on the cliff |
| --- | --- |
| ![Red Karateka lettering and Gigatron port credits](games/karateka/verification/preview4/frame000019.png) | ![The hero faces a guard with Mount Fuji behind them](games/karateka/verification/preview4/frame000522.png) |

Jordan Mechner created the original Apple II game, released by Brøderbund in 1984. Denjhang & Codex developed this unofficial 2026 port for the Gigatron vCPU. It runs in **Mode 2** at 160 × 120 logical pixels on a 128 KiB machine.

## Play locally

1. Extract the complete ZIP. Open a terminal in the folder containing `gt` and `README.md`.
2. Run `python -m http.server 8794 --bind 127.0.0.1` with Python 3. On Windows, `py -3 -m http.server 8794 --bind 127.0.0.1` also works.
3. Open [Karateka in your browser](http://127.0.0.1:8794/gt/). Click the display to enable sound if the browser starts muted. Keep the server running while you play.

**Preview 4 works with the standard ROM Loader.** Load the 63,638-byte `karateka.gt1` on a 128 KiB Gigatron with the 128K7S8 ROM. The program unpacks three embedded GT1Z streams into RAM. Allow about 5.7 seconds after transfer for the title to appear. No GTB3 support, SD card or VHD is required.

**To play the first fight**, hold Right as the climb music ends. Keep holding Right to slow into a fighting stance near the guard. Release earlier to stop at the end of a stride. Tap Right again to step closer, or press Left to retreat. Try a middle kick with A. Lower your guard before approaching Mariko.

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

The tower and the encounter with Akuma always play through. Advancing the title and story alone will still let the demo start. When the hero stands up on the cliff, hold **Right** within five seconds to play. Once you start playing, pausing your input won't trigger the demo again.

In Preview 4, hold a direction, A or B during **DEMO PLAY** until the next playable action to take over the same fight. Start returns to the title. Select is unused. In the older Preview 3 download, interrupting the demo returns to the title.

## Preview 4 results

The hero now stops at the end of a stride when you release Right. Running toward a guard brings up your fighting stance before contact. Attacks and retreats stay under your control. The coast stays visible as the courtyard loads, and walking right cannot bypass the last guard.

| Manual kick on the cliff | The gate enters the first fight |
| --- | --- |
| ![A player lands a kick](games/karateka/verification/preview4/frame003646.png) | ![First fight at the torii](games/karateka/verification/preview4/frame000488.png) |

The controller test defeated all five corridor guards with Right held during 93 attack inputs. The demo uses all six punches and kicks.

| Inside the red doors | Guard leaving the portcullis |
| --- | --- |
| ![The hero inside the castle](games/karateka/verification/preview4/frame001440.png) | ![Guard running out from under the raised gate](games/karateka/verification/preview4/frame001602.png) |

The doorway, grille and floor now track the window posts while Mount Fuji stays fixed. The game clears both edges of the fighter buffer after each fall. The Apple II sequence cuts to Mariko before showing the hero inside the closed red doors. The four breakable doors come later in the palace.

The [browser run](games/karateka/verification/preview4/summary.json) matched all 2,450 gameplay actions and 113 guard poses, then returned to the title. Two additional refreshes changed only the HUD. The demo took no damage. One kick missed the falcon. See the [strike log](games/karateka/verification/preview4/strikes.csv) and [original capture timestamps](games/karateka/verification/preview4/frames.csv).

## Preview 2 results (archived SD build)

The final cliff guard now completes his fall, the victory theme plays and the last step into the gate reaches the screen. The game holds the previous image while loading the next scene. The climb begins with the original 19-refresh hold.

| Moonlit fortress | Last guard on the cliff |
| --- | --- |
| ![Moonlit fortress](games/karateka/verification/route-a6322308/frame000368.png) | ![The guard falls beside the gate](games/karateka/verification/route-a6322308/frame001605.png) |

Both the no-damage demo and controller replay displayed all **2,929 actions**. All 3,484 changed browser images matched GT scanout. The browser played 36 music cues and 48 voice calls without an audio gap. Three black intervals remain in the opening. The final prison shot, climb, fights and reunion run through the return to the title without a black frame.

**Known limits.** Nine of 3,483 browser frame intervals exceeded one refresh of timing error. The maximum Canvas error was 24.316 ms. Mariko’s narrow-pulse cue still differs at high frequencies. [Full test record and screenshots](games/karateka/verification/route-a6322308/README.md)

### Akuma and the palace doorway

| Akuma’s robe | Mariko crosses the threshold |
| --- | --- |
| ![Akuma extends his arm while holding the falcon](games/karateka/screenshots/sleeves/gesture.gif) | ![Mariko keeps walking to the right as the camera cuts to the room](games/karateka/screenshots/sleeves/passage.gif) |

The four-pixel white crest fits between the original six-pixel shoulders. The waist and the two white arcs at the hem follow the [earlier silhouette](games/karateka/screenshots/proportions/old-akuma.png). One sleeve joins the robe just below the falcon’s tail. The other follows the shoulder through the [lift](games/karateka/screenshots/sleeves/lifting.png) and [extended pose](games/karateka/screenshots/sleeves/raised.png). Both joints are checked on every page, including the [reverse angle](games/karateka/screenshots/sleeves/guard7.png). Mariko walks behind Akuma and in front of the far doorpost. The cut to the room catches her inside the opening on both sides. The walk uses four unobstructed poses from the original recording, aligned at the hairline.

[Silent palace sequence](games/karateka/screenshots/sleeves/palace.gif) · [Browser frames and checksums](games/karateka/screenshots/sleeves/frames.csv) · [Scanout checks](games/karateka/verification/sleeves.json)

### Smoothing the skyline and the gates

| Previous build | Current development build |
| --- | --- |
| ![Earlier slopes of Mount Fuji](games/karateka/screenshots/architecture/torii.png) | ![The same kick against Mount Fuji with the fork in the snow restored](games/karateka/screenshots/sleeves/torii.png) |
| ![Earlier red gate](games/karateka/screenshots/architecture/entry.png) | ![Red gate with a finer bevel and warm corner plates](games/karateka/screenshots/edges/entry.png) |

Mount Fuji keeps the early ridge and snow channels. A narrow blue transition follows the outer edge. Where two scanlines share a row, the renderer keeps the fork in the snow that [averaging had obscured](games/karateka/screenshots/edges/torii.png). Both columns show unfiltered Mode 2 browser captures at the same action. [Mountain frames](games/karateka/screenshots/sleeves/frames.csv) · [Gate frames](games/karateka/screenshots/edges/frames.csv) · [Measurements](games/karateka/verification/sleeves.json)

### Architecture

| The cliff gate | Red castle doors |
| --- | --- |
| ![Two sloping roof beams and timber posts](games/karateka/screenshots/architecture/torii.png) | ![Red doors with white corner plates](games/karateka/screenshots/architecture/entry.png) |
| Before impact | Breaking through |
| ![The blue panel in its frame](games/karateka/screenshots/architecture/closed.png) | ![The kick removes the panel and leaves the jambs in place](games/karateka/screenshots/architecture/breach.png) |

The gate on the cliff uses five extra rows of artwork borrowed from the space below the fighters. The same beams and posts appear in the guard cutaways. At the palace, the kick clears the top and bottom of the door during one vertical blank. The [capture index](games/karateka/screenshots/architecture/frames.csv) and [test results](games/karateka/verification/architecture.json) identify the local build.

### Teaching demo

| Bow and return bow | Guard cutaway |
| --- | --- |
| ![Bowing before the first fight](games/karateka/screenshots/teaching/bow.png) | ![The incoming guard with full health markers](games/karateka/screenshots/teaching/guard.png) |

The top-left pad shows directions and A/B. The gold **DEMO PLAY** heading is centred. To try the first exchange, run right, tap left to stop while there is still room, then hold B while standing. The first guard can bow back. Wait for him to rise before pressing A+B to fight.

The demonstration uses a sequence of controller inputs planned offline with the native combat code. Every action still goes through the player controls, including the gate and the final approach. The [Preview 1 release](https://github.com/denjhang/Gigatron-Dev/releases/tag/karateka-2026.12.23-preview.1) predates this sequence. See the [development notes](games/karateka/README.md) for the original replay and teaching routes.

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

### Preview 1 measurements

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

- [Native game loop](games/karateka/game.c) · [World and demo logic](games/karateka/world.h) · [Display routines](games/karateka/display.s) · [Resident asset packer](games/karateka/resident.py)
- [Porting notes, build prerequisites and test commands in Chinese](games/karateka/README.md) · [Development log](docs/development-history.md) · [Preview 4 measurements](games/karateka/verification/preview4/summary.json) · [Run timing](games/karateka/verification/preview4/runs.csv)

The source tools require a separately supplied original Apple II disk and intermediate files generated during analysis. To play without rebuilding, use the release ZIP. It includes the port and the local emulator with their dependencies. The original Apple II disk, NES cartridge and development captures are excluded.
