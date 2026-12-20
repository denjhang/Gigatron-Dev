# Contra on Gigatron 128K

**[Play the expanded Contra Plus build with stages 1–4 and a Snow Field bonus](https://github.com/denjhang/Gigatron-Dev/tree/codex/contra-rom)**
The current [Preview 7 download](https://github.com/denjhang/Gigatron-Dev/releases/tag/contra-2026.12.20-preview.7) shows **STAGE 1~4** on the title. The historical screenshots below show the earlier **PLAY SELECT** menu.

This research branch preserves the standalone Jungle build for comparing rendering techniques on the standard 128k7s8 ROM. The title, demo, weapons, two collapsing bridges and fortress run in the Gigatron emulator.

| Title | Jungle | Fortress |
|:---:|:---:|:---:|
| ![Title screen](docs/screenshots/contra-title.png) | ![Jumping to collect a weapon](docs/screenshots/contra-demo-air-catch.png) | ![At the fortress entrance](docs/screenshots/contra-demo-wall.png) |

These are Mode 2 emulator captures from Preview 6. Each image shows the 160 × 120 framebuffer at four times its native size.

## Run the standalone build

[Download Mode 2](https://github.com/denjhang/Gigatron-Dev/releases/download/contra-2026.12.20-preview.6/contra.gt1) or open [Preview 6](https://github.com/denjhang/Gigatron-Dev/releases/tag/contra-2026.12.20-preview.6) for the alternative video modes and checksums. Load the GT1 in a Gigatron 128K emulator with the standard 128k7s8 ROM.

Select **1 Player** to play solo or **2 Players** for an AI companion. Move and aim with the D-pad, jump with A and fire with B. To watch the demo, wait five seconds after the title explosion. Press A to return to the title.

The Mode 2 demo averaged 21.45 draws per second solo and 16.00 with the companion. Bridge explosions reduced those rates to 15.38 and 10.98. These figures describe emulator runs of this standalone version.

[Controls and build steps](games/contra/README.md) · [Rendering measurements](docs/graphics/contra-render-implementation.md) · [Development history](docs/development-history.md) · [PT3 player guide](README-PT3.md)
