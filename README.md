# Aleste 1 / Power Strike for Gigatron 128K

**[Download Preview 2](https://github.com/denjhang/Gigatron-Dev/releases/tag/aleste-2026.12.23-preview.2)** · [Standard 128k7s8 kit](https://github.com/denjhang/Gigatron-Dev/releases/download/aleste-2026.12.23-preview.2/Aleste-1-128k7s8.zip) · [Compact kit](https://github.com/denjhang/Gigatron-Dev/releases/download/aleste-2026.12.23-preview.2/Aleste-1-Compact.zip) · [Standalone GT1](https://github.com/denjhang/Gigatron-Dev/releases/download/aleste-2026.12.23-preview.2/aleste-1.gt1) · [Checksums](https://github.com/denjhang/Gigatron-Dev/releases/download/aleste-2026.12.23-preview.2/SHA256SUMS.txt)

Fly through three stages and a randomized EX round. The Gigatron version uses the small Nokia sprites, music and effects adapted from the Master System, and a full-width 160 × 112 playfield with a fixed eight-row status bar.

| Title screen | Stage 1 in demo mode |
| --- | --- |
| ![Gigatron wordmark above the flame-colored ALESTE title and English menu](docs/images/aleste-1/preview-2/title.png) | ![Stage 1 AI pilot banking over the road with an enemy on the left and a side shot on the right](docs/images/aleste-1/preview-2/flight.png) |
| The fire cycles through four palettes. Press **Page Up** to start, or leave the menu idle for five seconds to watch the demo. | **AI** marks the automatic pilot. Both side strips are playable. The nose points forward as the wings bank into a turn. Press any button to return. |

## Play

1. Extract either browser kit **in full**. With Python 3.10 or newer, run `python -I play.py` in the extracted folder. Windows also accepts `py -3 -I play.py`.
2. Keep the terminal open. The launcher starts a local server and opens your browser. The frontend needs internet access for its libraries. Enable audio in the emulator.
3. Choose **START**. Break a numbered capsule with gunfire and fly into the released pickup to equip one of eight weapons. Use **Insert** to switch between automatic and manual fire.

Both kits run the same GT1. The standalone file needs a 128K loader that reads the **GTB3** extension. A conventional loader that stops at the GT1 terminator will skip the audio bank.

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

## Branch update after Preview 2

The branch fixes a trail left by overlapping shots as they crossed the scrolling seam. The new replay reproduces the same bad pixel on both Preview 2 kits and passes on the patched branch. The downloads, screenshots and table below refer to the tagged Preview 2 build.

## Preview 2 performance

Every completed frame now advances the camera and game logic together. Preview 1 sometimes scrolled the map while reusing enemy or projectile positions. Removing those skipped updates costs more drawing time, so the background refreshes less often in this preview.

| Stage 1 replay | Standard 128k7s8 | Compact |
| --- | ---: | ---: |
| Horizontal movement and fire, 960 refreshes | 15.13 FPS | 16.00 FPS |
| Vertical movement, 480 refreshes | 18.38 FPS | 19.00 FPS |

These are complete game frames per second. The 25 and 30 FPS targets remain open. Some projectiles briefly disappear during redraws. These tests ran in the emulator. Physical hardware is untested.

The screenshots come from the Preview 2 GT1 on standard 128k7s8. The capture tool repeats each active scanline to make the 640 × 480 images easier to read. The game itself runs in Mode 2.

[Build and test notes in Chinese](games/aleste-1/README.md) · [Game source](games/aleste-1/) · [Previous release](https://github.com/denjhang/Gigatron-Dev/releases/tag/aleste-2026.12.22-preview.1) · [PT3 player branch](https://github.com/denjhang/Gigatron-Dev/tree/feature/pt3-player)
