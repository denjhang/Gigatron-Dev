# Aleste 1 / Power Strike for Gigatron 128K

Fly through three stages and a randomized EX round. The Gigatron version uses the small Nokia sprites, music and effects adapted from the Master System, and a full-width 160 × 112 playfield with a fixed eight-row status bar.

## [Preview 4 · Choose your files](https://github.com/denjhang/Gigatron-Dev/releases/tag/aleste-2026.12.24-preview.4)

| Your system | Downloads | How to start |
| --- | --- | --- |
| Standard 128k7s8 | [Standard GT1](https://github.com/denjhang/Gigatron-Dev/releases/download/aleste-2026.12.24-preview.4/Aleste-1-Standard.gt1) | Keep your existing ROM. Load the GT1 to use the portable renderer. |
| Flight ABI 3 | [Flight ROM](https://github.com/denjhang/Gigatron-Dev/releases/download/aleste-2026.12.24-preview.4/Aleste-1-Flight.rom) and [Flight GT1](https://github.com/denjhang/Gigatron-Dev/releases/download/aleste-2026.12.24-preview.4/Aleste-1-Flight.gt1) | Select the ROM first, then load the GT1. This build also falls back to portable drawing on standard firmware. |

Both game files need **128 KiB RAM and a GTB3-aware loader**. A loader that stops at the conventional GT1 terminator skips the audio bank. Both files contain the same game, sprites and controls. The standard build always uses the portable renderer, even with Flight installed.

| Title | Stage 1 | Stage 2 boss |
| --- | --- | --- |
| ![Aleste flame title and English start menu](docs/images/aleste-1/preview-4/title.png) | ![AI pilot flying through the left edge of the forest](docs/images/aleste-1/preview-4/stage-1.png) | ![A turret explodes while the remaining guns stay active](docs/images/aleste-1/preview-4/boss-2.png) |
| Press **Page Up** to start or wait five seconds for the demo. | The **AI** indicator identifies demo play. The full width is playable. | Target the individual guns. Each destroyed part has its own explosion. |

## Preview 4 performance

Ten enemy movement patterns and both weapon collision checks now run in vCPU7 assembly. Small enemies and main shots spend less time waiting for the display scan on standard firmware. Flight ABI 3 accelerates replacement of moving sprites.

| Stage 1 emulator replay | Standard GT1 on 128k7s8 | Flight GT1 on Flight |
| --- | ---: | ---: |
| Horizontal movement and fire, 960 refreshes | 16.63 FPS | 22.19 FPS |
| Vertical movement, 480 refreshes | 20.88 FPS | 25.50 FPS |

These figures count complete game frames. **The 25 and 30 FPS targets remain unmet.** Shots can flicker during horizontal movement. On standard firmware, the longest gap between draws fell from seven to six refreshes against the preceding development build, but main-shot misses rose from 11 to 30 samples. A shot could disappear for three refreshes. Tests used the emulator. Physical hardware remains unverified.

## Play

Select **START** with **Page Up**. Break a numbered capsule with gunfire and fly into the released pickup to equip one of eight weapons. Press **Insert** to switch between automatic and manual fire. The [Preview 3 browser kits and offline page](https://github.com/denjhang/Gigatron-Dev/releases/tag/aleste-2026.12.23-preview.3) contain the older game.

| Keyboard | Gamepad | In flight | In menus |
| --- | --- | --- | --- |
| Arrows | D-pad | Move, including diagonally | Navigate or adjust a setting |
| Page Up | Start | Pause or resume | Confirm, or stop Sound Test playback |
| Delete / End | A | Fire | Confirm or play |
| Insert / Home | B | Toggle automatic fire | Back |

## Sound and settings

| Settings | Sound Test |
| --- | --- |
| ![Volume set to level 2 on the Settings page](docs/images/aleste-1/preview-2/volume.png) | ![Sound Test playing Bonus Track 4, the last of 14 music tracks](docs/images/aleste-1/preview-2/music.png) |
| On **VOLUME**, use Left or Right to choose 1–4. Level 4 is the default. Press A to mute or restore sound. The emulator has a separate volume control. | Choose **MUSIC** or **SFX** with Up or Down. Left and Right browse 14 tracks or 25 effects. The SMS number identifies the source command. |

## Preview 3 · From the first boss to EX

Leave the title idle for five seconds. The pilot plays all three stages and EX, continues automatically after losing the last life and returns to the title after ALL CLEAR. Demo scores stay off your leaderboard. Press any button to take back control at the menu.

| Stage 2 boss | Turret explosion | After the hit |
| --- | --- | --- |
| ![Intact boss](docs/images/aleste-1/demo/boss-2.png) | ![Lower right turret exploding](docs/images/aleste-1/demo/blast-2.png) | ![Terrain behind the destroyed turret](docs/images/aleste-1/demo/damage-2.png) |
| Follow the cores and guns. | Each destroyed part has its own blast. | The terrain shows through while surviving guns keep firing. |

| Extra stage | All clear |
| --- | --- |
| ![AI flying in EX](docs/images/aleste-1/demo/ex.png) | ![All clear after EX](docs/images/aleste-1/demo/all-clear.png) |

The main gun now advances at 60 Hz even during slow frames. The five supported pitch steps follow the Master System driver. Noise tuning reduces narrow frequency peaks. The same game file detects Flight's accelerated sprite drawing and falls back to the standard path when needed. This build also fixes trails left by overlapping shots across the scrolling seam.

The title, stage 1 and explosion screenshots at the top are from Preview 4. Sound menu images are from Preview 2. The boss sequence and EX screens above are from Preview 3.

[Build and test notes in Chinese](games/aleste-1/README.md) · [Game source](games/aleste-1/) · [Previous release](https://github.com/denjhang/Gigatron-Dev/releases/tag/aleste-2026.12.23-preview.3) · [PT3 player branch](https://github.com/denjhang/Gigatron-Dev/tree/feature/pt3-player)
