# Attack Four Volleyball for Gigatron 128K7

**4v4 Women's VolleyBall** brings the Japanese MSX1 game to the standard `128k7s8` ROM. Play the left team against the computer on a 160 × 120 court in **Mode 1**, with a target of **30 FPS**. The game runs from a single GT1.

[中文说明与对拍记录](games/volleyball/README.md) · [Build](#build-the-gt1) · [Play](#play) · [WebMSX comparison](#webmsx-comparison) · [Development log](docs/development-history.md)

## Play

Load `build/volleyball.gt1` in a compatible 128K7 emulator or [start the included web emulator](#run-in-a-browser). Tap **Page Up** to start. Wait about five seconds at the title to see the original game's demo rally.

| Gamepad | Keyboard | Action |
| --- | --- | --- |
| Start | Page Up | Start a match, pause, resume or play again |
| D-pad | Arrow keys | Move the player under the yellow arrow. When hitting, use Up/Down to aim across the court and Left/Right for a short/deep shot. |
| A | Delete | Serve or pass to a teammate. The third touch sends the ball over the net. |
| B | Insert | Serve, return directly or spike after a teammate's pass |

**Try a spike.** Move toward the yellow landing marker and hold A as the ball comes down. Control switches to the next receiver. Move under the ball again and hold B to attack.

The yellow dot on the scoreboard marks the serving team. Only that team can score. Winning a rally as the receiver earns the serve. Reach 15 points with a two-point lead to win a set. The first team to win three sets takes the match.

## Build the GT1

This branch contains source code. Supply your own 32 KiB Japanese MSX cartridge dump, GLCC 2.6.37 and a trusted local WebMSX 6.0.8 source tree. The build was tested with Python 3.15 and Node.js 24. The cartridge SHA-1 must match `c5f1897c416f62cd58cd6257282e3428155cd698`.

Run these PowerShell commands from the repository root. Adjust the example paths to your installation. `GLCC_ROOT` is the directory containing `lib/gigatron-lcc/glcc`. `WEBMSX_ROOT` contains `src`.

```powershell
$env:GLCC_ROOT = 'C:/tools/glcc-20251127-2.6.37'
$env:WEBMSX_ROOT = 'C:/tools/WebMSX'
python -I games/volleyball/build.py --rom 'C:/games/Attack Four Volleyball (Japan).rom'
```

In a standalone checkout, omit `--rom` if the cartridge is at `games/Attack Four Volleyball (Japan).rom`. The first build captures graphics and sound in WebMSX. Subsequent builds reuse the capture under `build/volleyball/webmsx/`. The cartridge, captures and generated GT1 stay local.

### Run in a browser

The emulator needs a **Gigatron system ROM** in addition to the built GT1. If you already have `build/emulator/resources/gigatron.rom`, skip the first two commands. Otherwise, use your standard `128k7s8.rom` or follow the [ROM build guide](docs/hardware/rom128k7.md) to produce it.

```powershell
New-Item -ItemType Directory -Force build/emulator/resources | Out-Null
Copy-Item -LiteralPath 'build/rom/128k7s8.rom' -Destination 'build/emulator/resources/gigatron.rom'
python -I games/volleyball/serve.py
```

With the server running, [open the game on localhost](http://127.0.0.1:8768/?gt1=volleyball.gt1&watch=1&sd=0). Enable audio when prompted. The page reloads the GT1 after a rebuild. This launch URL disables the SD card.

## WebMSX comparison

The title demo replays motion and sound captured from frames 1550–2399 of the same cartridge in WebMSX. During a match, the Gigatron calculates movement, ball flight, hits, scoring and computer decisions. Serves, passes, spikes and referee calls trigger sampled effects. There is no added background music.

The port redraws the net, court lines, ball and 24 player poses after scaling. The title uses the Gigatron logo from the Kung Fu port, English lettering based on the cartridge font and a `DENJHANG & CODEX 2026` credit.

| Emulator check | Result |
| --- | --- |
| Demo speed | 425 completed frames at 30.02 FPS. All 425 matched the enhanced render in the top 95 rows. |
| Court against WebMSX | 95.263% pixel agreement over 850 VGA refreshes, rows 25–94, after scaling and palette conversion. This includes the static background. |
| Ball position | All 21 pixels matched on 434 of 518 eligible refreshes, rising to 516 within two updates of the expected position. |
| Audio | Gigatron OUTX and WebMSX mono waveform correlation was 0.9715 after one global timing adjustment. |
| Live play | 29.96 game updates per second during active rallies. The largest backlog was 12 ticks. |

These measurements cover the emulator. Sprite changes can briefly flicker, and audio timing and quantization affect the sound. Hardware testing, two-player support and the original option menus remain open.

### Reproduce the checks

After building the GT1 and preparing the system ROM, run the following from the repository root. The comparison script requires NumPy and Pillow.

```powershell
node tests/volleyball-sprites.mjs
node tests/volleyball-replay.mjs
python -I tests/volleyball-compare.py
node tests/volleyball-controls.mjs
```

Open `build/volleyball/comparison.png` and listen to `WebMSX.wav` and `Gigatron.wav` in the same directory. Each recording is peak-normalized separately. The [Chinese test notes](games/volleyball/README.md) cover the full match, deuce and interrupting the demo.

## Source guide

- [Game logic](games/volleyball/game.c) handles player selection, rallies, the opponent and scoring.
- [Drawing](games/volleyball/draw.s) and [sound](games/volleyball/audio.s) implement the vCPU7 routines.
- [WebMSX capture](games/volleyball/reference.mjs) and [GT1 builder](games/volleyball/build.py) prepare the local assets and executable.

For the music player, see the [PT3 player README](https://github.com/denjhang/Gigatron-Dev/blob/7f60f878934d4bb49d4daa3592fc909144b5ce92/README.md).
