# GT Kung Fu · Yie Ar Kung-Fu for Gigatron 128K7

**[Preview 7 with both GT1 files and source](https://github.com/denjhang/Gigatron-Dev/releases/download/kungfu-2026.12.24-preview.7/GT-Kung-Fu-128K7-2026.12.24-preview.7.zip)** · [Browse the source](games/kungfu/) · [Compare frame rates](#video-modes-and-frame-rates) · [Controls](#controls)

Take on Wang's staff, punch through Tao's fireballs and dodge Mu's diving attack. After the third fight, try to knock down all ten weapons in the bonus round. Beat all five opponents and Lee leaps up to kick the gong before the next round begins.

This port is based on the Japanese NES release of *Yie Ar Kung-Fu*, revision 1.4. **Mode 2 is the default and the main target for 30 fps movement.** Mode 1 gives a brighter picture at the cost of slower animation in busy scenes.

## Mode 1 screenshots

These eight frames come directly from the web emulator's 640 × 480 VGA output during the unattended demo. Each image retains the original scanlines. Open an image to see it at full size.

| Title screen | Stage 1 · Flying kick against Wang |
| :---: | :---: |
| ![Gigatron title screen with the level and options menu](games/kungfu/screenshots/title.png) | ![Lee flies over Wang's staff](games/kungfu/screenshots/wang.png) |
| **Stage 2 · Tao's fireball** | **Stage 3 · A low kick against Chen's chain** |
| ![A fireball crosses the arena toward Lee](games/kungfu/screenshots/tao.png) | ![Lee extends a leg as Chen swings his chain](games/kungfu/screenshots/chen.png) |
| **Bonus round · High kick** | **Stage 4 · Lang's throwing star** |
| ![Lee aims a high kick at an incoming weapon](games/kungfu/screenshots/bonus.png) | ![A throwing star spins between Lang and Lee](games/kungfu/screenshots/lang.png) |
| **Stage 5 · Facing Mu** | **Victory · Kicking the gong** |
| ![Lee jumps as Mu approaches](games/kungfu/screenshots/mu.png) | ![Lee reaches the gong above the defeated Mu](games/kungfu/screenshots/gong.png) |

[See the 200- and 300-point popups and the ten-minute Mode 1 test](games/kungfu/README.md#title-and-score-regressions)

## Play

**Preview 7 is a source update.** It uses [GLCC 2.7 segment pragmas](games/kungfu/README.md#glcc-and-the-128k-memory-map). Both GT1 files are byte-for-byte identical to Preview 6. If you already play Preview 6, you can keep your existing files. Load one GT1 file on a Gigatron or emulator with 128K7 support. The video mode is fixed when you load the file. You can play without the NES game archive.

| Build | Best for | Local web emulator |
| --- | --- | --- |
| [kungfu.gt1](https://github.com/denjhang/Gigatron-Dev/releases/download/kungfu-2026.12.24-preview.7/kungfu.gt1) · Mode 2 | Smoother movement and faster responses | [Play Mode 2](http://127.0.0.1:8767/?gt1=kungfu.gt1&watch=1&sd=0) |
| [kungfu-mode1.gt1](https://github.com/denjhang/Gigatron-Dev/releases/download/kungfu-2026.12.24-preview.7/kungfu-mode1.gt1) · Mode 1 | The brighter picture shown above | [Play Mode 1](http://127.0.0.1:8767/?gt1=kungfu-m1.gt1&watch=1&sd=0) |

The local links require the [web server](#run-the-local-web-emulator) on your computer. If the browser pauses audio, click the audio button in the emulator.

**Leave the title screen idle for five seconds** to start a continuous demo with music. Lee fights through stage 99, beats Mu on stage 00 and enters 01 again. He kicks the gong every five stages and keeps playing until you press a controller button. The demo keeps its own score and leaves your high score alone.

The opponents change pace as the rounds advance. Watch Lee duck under Wang's staff, intercept incoming weapons and switch between diagonal, vertical and descending kicks. He shifts position in the bonus round to counter all ten throws. Manual play uses variable opponent timing.

## Controls

| Keyboard | Controller | Action |
| --- | --- | --- |
| Page Up | START | Start the game or confirm a selection |
| Page Down | SELECT | Move to the next menu item |
| Left / Right | D-pad left / right | Walk or change a setting |
| Up / Down | D-pad up / down | Jump, crouch or move through the menu |
| Delete | A | Punch, preview audio or advance the stage setting by five |
| Insert | B | Kick, perform a flying kick in midair or leave Options |

Hold left or right and press B for a high kick. Use **OPTIONS** to try music and sound effects, toggle the demo or select a starting stage. Settings last until you reload the game. To see the gong sequence, start at stage 05 or 10, defeat Mu and wait for the health bonus to finish.

## Video modes and frame rates

The opening samples from both Preview 7 builds cover 9,799 VGA refreshes each. Both include the first five opponents, the bonus round and stage 06. The demo keeps playing after this sample. The gameplay measurements exclude the title, introductions, results and transitions.

| Measurement | Mode 2 · Default | Mode 1 · Experimental |
| :--- | ---: | ---: |
| Lit scanlines per group of four | 2 | 3 |
| VGA refresh rate | 59.98 Hz | 59.98 Hz |
| Game logic, two ticks per update | 29.92 updates/s | 29.65 updates/s |
| **Arena changes outside hit pauses** | **27.82 fps** | **18.39 fps** |
| All active play, including hit pauses | 20.43 fps | 16.22 fps |
| Fights only, including hit pauses | 19.74 fps | 16.54 fps |
| Bonus round only | 24.79 fps | 14.20 fps |
| Largest backlog of unprocessed ticks | 14 ticks | 28 ticks |

**What counts as a frame?** The game samples controls and advances combat at about 60 ticks per second. Fighters normally move every two ticks. The fps rows count refreshes where at least one arena pixel changed since the previous refresh. A pause on impact or a held stance lowers this number. The old chain flicker also counted as movement, so keeping the links visible can lower this measurement. A chain, spark or score moving independently can push it above 30. Neither build delivers 30 distinct pictures every second.

**Why does Mode 1 slow down?** Both builds use the same pixel grid. Lighting a third scanline leaves less CPU time to draw fighters and copy pixels. Mode 1 combines some consecutive frames during jumps and dives to keep up. The difference is easiest to see in the bonus round. Mode 3 only runs while the screen is blank at startup to load graphics.

Both Preview 6 builds passed a full run from 01 through 99, 00 and back to 01 in the emulator. Each run covered 101 wins without damage and 20 perfect bonus rounds.

In ten minutes of Mode 1 video capture, the emulator checked 1,882 grounded score samples. A separate wall test monitored Mu's dives and retreats in both video modes. All 3,746 samples preserved the right pillar. Physical hardware remains untested.

## Run the local web emulator

Follow the [setup guide](games/kungfu/README.md#setup) to prepare the directory layout and dependencies. To reproduce Preview 7, set `GLCC_ROOT` to the installation prefix of GLCC 2.7 at `bc2964fa`. Run these commands from the directory containing this README.

```sh
python games/kungfu/build.py
python games/kungfu/build.py --mode 1
python -I games/kungfu/serve.py
```

The [release ZIP](https://github.com/denjhang/Gigatron-Dev/releases/download/kungfu-2026.12.24-preview.7/GT-Kung-Fu-128K7-2026.12.24-preview.7.zip) includes both GT1 files at the top level, [game logic](games/kungfu/game.c), [graphics](games/kungfu/draw.s), [audio](games/kungfu/audio.s), build scripts, the emulator frontend, tests, two linker reports and nine JSON reports in `reports/`. Rebuilding requires a local copy of the NES game, WebNES, GLCC and the other dependencies listed in the guide. The archive excludes the original game, emulator ROM and external tools.

[Build and test guide](games/kungfu/README.md) · [GLCC and the 128K memory map](games/kungfu/README.md#glcc-and-the-128k-memory-map) · [Preview 7 checksums](https://github.com/denjhang/Gigatron-Dev/releases/download/kungfu-2026.12.24-preview.7/SHA256SUMS.txt) · [PT3 player documentation](https://github.com/denjhang/Gigatron-Dev/blob/codex/kung-fu/README-PT3.md)
