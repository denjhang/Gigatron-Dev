## Karateka for Gigatron 128K · Preview 3

**[Offline game and emulator](https://github.com/denjhang/Gigatron-Dev/releases/download/karateka-2026.12.25-preview.3/Karateka-128K7-2026.12.25-preview.3.zip)** · [GT1 only](https://github.com/denjhang/Gigatron-Dev/releases/download/karateka-2026.12.25-preview.3/karateka.gt1) · [SHA-256](https://github.com/denjhang/Gigatron-Dev/releases/download/karateka-2026.12.25-preview.3/SHA256SUMS.txt) · [Controls](https://github.com/denjhang/Gigatron-Dev/tree/karateka-2026.12.25-preview.3#play-locally) · [中文开发记录](https://github.com/denjhang/Gigatron-Dev/blob/karateka-2026.12.25-preview.3/games/karateka/README.md)

**No SD card required.** The 92,376-byte GT1 contains the game, compressed artwork and audio. Use a 128 KiB Gigatron with the standard 128K7S8 ROM and a GTB3-compatible loader, or use the bundled browser emulator.

### Play offline

Extract the ZIP and run `python -m http.server 8794 --bind 127.0.0.1` in the directory containing `gt`. Open [the local player](http://127.0.0.1:8794/gt/). Press Delete and Insert together to enter a fighting stance. Delete kicks and Insert punches. Use Up or Down to aim.

| Cliff fight | Castle gate |
| --- | --- |
| ![Outdoor fight](https://raw.githubusercontent.com/denjhang/Gigatron-Dev/karateka-2026.12.25-preview.3/games/karateka/verification/preview3/frame000525.png) | ![Guard entering the corridor](https://raw.githubusercontent.com/denjhang/Gigatron-Dev/karateka-2026.12.25-preview.3/games/karateka/verification/preview3/frame001605.png) |

### Changes and verification

- The new route closes out the first indoor duel without waiting for the guard to recover. Close attacks take priority over forward movement.
- Window posts, the portcullis and its threshold now move together. The fighter buffers and demo label clear their margins.
- The 128K browser run matched 2,450 gameplay actions and 113 guard poses. Two additional refreshes changed only HUD elements. The demo returned to the title with no damage and one missed kick against the falcon.
- Offline Web Audio checks detected 40 shouts and 10 falcon calls. A separate input test defeated all five corridor guards with Right held during 93 attack inputs.

[Verification data and original screenshots](https://github.com/denjhang/Gigatron-Dev/tree/karateka-2026.12.25-preview.3/games/karateka/verification/preview3)

Original Apple II game by Jordan Mechner, released by Brøderbund in 1984. Unofficial Gigatron port by Denjhang & Codex, 2026.
