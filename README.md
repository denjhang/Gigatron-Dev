# Aleste 1 / Power Strike for Gigatron 128K

**[Download Preview 3](https://github.com/denjhang/Gigatron-Dev/releases/tag/aleste-2026.12.23-preview.3)** · [Offline HTML](https://github.com/denjhang/Gigatron-Dev/releases/download/aleste-2026.12.23-preview.3/Aleste-1.html) · [Standard 128k7s8 kit](https://github.com/denjhang/Gigatron-Dev/releases/download/aleste-2026.12.23-preview.3/Aleste-1-128k7s8.zip) · [Flight kit](https://github.com/denjhang/Gigatron-Dev/releases/download/aleste-2026.12.23-preview.3/Aleste-1-Flight.zip) · [Standalone GT1](https://github.com/denjhang/Gigatron-Dev/releases/download/aleste-2026.12.23-preview.3/aleste-1.gt1) · [Checksums](https://github.com/denjhang/Gigatron-Dev/releases/download/aleste-2026.12.23-preview.3/SHA256SUMS.txt)

Fly through three stages and a randomized EX round. The Gigatron version uses the small Nokia sprites, music and effects adapted from the Master System, and a full-width 160 × 112 playfield with a fixed eight-row status bar.

| Title screen | Stage 1 in demo mode |
| --- | --- |
| ![Gigatron wordmark above the flame-colored ALESTE title and English menu](docs/images/aleste-1/preview-2/title.png) | ![Stage 1 AI pilot banking over the road with an enemy on the left and a side shot on the right](docs/images/aleste-1/preview-2/flight.png) |
| The fire cycles through four palettes. Press **Page Up** to start, or leave the menu idle for five seconds to watch the demo. | **AI** marks the automatic pilot. Both side strips are playable. The nose points forward as the wings bank into a turn. Press any button to return. |

## Play

**Quick start** — Download `Aleste-1.html`, open it locally, choose **Flight** or **Standard** and click **Enable sound**. Switching ROMs restarts the game. No server or installation is needed.

For the browser kits with the full emulator controls, follow these steps.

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

## Preview 3 performance

| Stage 1 replay | Standard 128k7s8 | Flight |
| --- | ---: | ---: |
| Horizontal movement and fire, 960 refreshes | 15.81 FPS | 18.75 FPS |
| Vertical movement, 480 refreshes | 18.63 FPS | 22.50 FPS |

The figures count complete game frames. Both builds still miss their 25 and 30 FPS targets. Some projectiles disappear for one or two refreshes. Standard showed more missed main-shot samples than the preceding development build. Tests ran in the emulator. Hardware and speaker output remain unverified.

Title, flight and sound menu images are from Preview 2. Boss and EX images were captured during Preview 3 development.

[Build and test notes in Chinese](games/aleste-1/README.md) · [Game source](games/aleste-1/) · [Previous release](https://github.com/denjhang/Gigatron-Dev/releases/tag/aleste-2026.12.23-preview.2) · [PT3 player branch](https://github.com/denjhang/Gigatron-Dev/tree/feature/pt3-player)
