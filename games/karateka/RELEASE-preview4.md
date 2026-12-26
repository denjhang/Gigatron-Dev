## Karateka for Gigatron 128K · Preview 4

**[Download the standard GT1](https://github.com/denjhang/Gigatron-Dev/releases/download/karateka-2026.12.27-preview.4/karateka.gt1)** · [Offline game and emulator](https://github.com/denjhang/Gigatron-Dev/releases/download/karateka-2026.12.27-preview.4/Karateka-128K7-2026.12.27-preview.4.zip) · [SHA-256](https://github.com/denjhang/Gigatron-Dev/releases/download/karateka-2026.12.27-preview.4/SHA256SUMS.txt) · [Controls](https://github.com/denjhang/Gigatron-Dev/tree/karateka-2026.12.27-preview.4#play-locally) · [中文开发记录](https://github.com/denjhang/Gigatron-Dev/blob/karateka-2026.12.27-preview.4/games/karateka/README.md)

The standard ROM Loader can now load the single **63,638-byte GT1**. You need a 128 KiB Gigatron and the 128K7S8 ROM. Three embedded GT1Z streams unpack in RAM. Allow about 5.7 seconds after transfer for the title to appear. No GTB3 support, SD card or VHD is needed.

### Playing and taking over the demo

Hold Right after the climb to run. Release to stop at the end of a stride, or keep holding Right to enter a fighting stance near a guard. Use Left to retreat, A to kick and B to punch. Aim with Up or Down. A+B switches stance.

After five seconds without input, DEMO PLAY starts. Hold a direction, A or B until the next playable action to take over in place. Start returns to the title.

| Manual kick on the cliff | A guard enters the corridor |
| --- | --- |
| ![Player kick](https://raw.githubusercontent.com/denjhang/Gigatron-Dev/karateka-2026.12.27-preview.4/games/karateka/verification/preview4/frame003646.png) | ![Guard entrance](https://raw.githubusercontent.com/denjhang/Gigatron-Dev/karateka-2026.12.27-preview.4/games/karateka/verification/preview4/frame001602.png) |

### Offline browser

Extract the ZIP and run `python -m http.server 8794 --bind 127.0.0.1` in the directory containing `gt`. Open [the local player](http://127.0.0.1:8794/gt/). Delete kicks, Insert punches and Page Up returns to the title.

### Verification

- The first fight stays on screen while the courtyard loads. Exit checks prevent early room changes. The rules tests covered 21 release timings and all 16 guard approaches.
- The browser demo returned to the title without damage. All 2,450 actions and 113 guard poses matched the emulator trace. Two extra refreshes affected only the HUD. Offline audio checks detected 40 shouts, 10 other calls and 123 footsteps.
- Tests used the 128K7S8 emulator. Physical hardware remains untested.

[Measurements and original screenshots](https://github.com/denjhang/Gigatron-Dev/tree/karateka-2026.12.27-preview.4/games/karateka/verification/preview4)

Original Apple II game by Jordan Mechner, released by Brøderbund in 1984. Unofficial Gigatron port by Denjhang & Codex, 2026.
