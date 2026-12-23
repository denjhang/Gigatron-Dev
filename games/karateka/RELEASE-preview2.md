## Karateka for Gigatron 128K · Preview 2

**[Download the offline game and emulator](https://github.com/denjhang/Gigatron-Dev/releases/download/karateka-2026.12.23-preview.2/Karateka-128K7-2026.12.23-preview.2.zip)** · [Controls and development story](https://github.com/denjhang/Gigatron-Dev/tree/karateka-2026.12.23-preview.2) · [中文开发记录](https://github.com/denjhang/Gigatron-Dev/blob/karateka-2026.12.23-preview.2/games/karateka/README.md)

The final cliff guard now falls through all seven poses and the victory theme plays before the hero enters the gate. The game keeps the previous scene on screen while it prepares the next one. The climb starts with a 19-refresh hold, matching the Apple II recording.

| Moonlit fortress | Teaching demo on the cliff |
| --- | --- |
| ![Moonlit fortress](https://raw.githubusercontent.com/denjhang/Gigatron-Dev/karateka-2026.12.23-preview.2/games/karateka/verification/route-a6322308/frame000368.png) | ![Cliff fight with controls visible](https://raw.githubusercontent.com/denjhang/Gigatron-Dev/karateka-2026.12.23-preview.2/games/karateka/verification/route-a6322308/frame000531.png) |
| Last cliff guard | Facing Akuma |
| ![The guard has fallen](https://raw.githubusercontent.com/denjhang/Gigatron-Dev/karateka-2026.12.23-preview.2/games/karateka/verification/route-a6322308/frame001605.png) | ![Final duel](https://raw.githubusercontent.com/denjhang/Gigatron-Dev/karateka-2026.12.23-preview.2/games/karateka/verification/route-a6322308/frame003350.png) |

These screenshots come directly from the stock 128K7S8 browser emulator in Mode 2. Leave the controls alone for five seconds after the climb music to see the no-damage demo. The top-left guide shows directions and A/B. The demo returns to the title in about 14 minutes.

### Play offline

Extract the archive, open a terminal in the folder containing `gt` and run `python -m http.server 8794 --bind 127.0.0.1`. Open [the game](http://127.0.0.1:8794/gt/index_128k.html?gt1=karateka-1984-128.gt1). Click the display to enable sound. Keep the matching SD image with the game. The recommended filename selects the player's longer audio buffer, which can add about 120 ms of audio latency. The original `karateka-sd.gt1` filename is included for shorter latency.

### Verification and limits

Both controller replay and the teaching demo displayed all 2,929 actions. All 3,484 changed browser images matched the GT scanout. All 36 music cues played in order and all 48 voice calls passed the waveform checks. The recommended entry recorded zero audio gaps. Three black intervals remain in the opening, with none from the last prison shot through the return to the title.

**Preview status** — 9 of 3,483 frame intervals exceeded the one-refresh tolerance. The largest Canvas error was 24.316 ms. Mariko's narrow-pulse cue still differs at high frequencies. [Measurements and original screenshots](https://github.com/denjhang/Gigatron-Dev/blob/karateka-2026.12.23-preview.2/games/karateka/verification/route-a6322308/README.md)

Original game by Jordan Mechner, published by Brøderbund in 1984. Unofficial Gigatron port by Denjhang & Codex, 2026.
