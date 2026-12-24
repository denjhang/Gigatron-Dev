# Fly for Gigatron 128K · Technical Preview 2

[Technical Preview 2](https://github.com/denjhang/Gigatron-Dev/releases/tag/fly-2026.12.25-preview.2) · [Build and test guide](games/fly/README.md) · [Source](games/fly/)

Fly is a **3D terrain rendering experiment for the Gigatron 128K**. Take the jet through the channel and bank around a ridge to see which islands come into view. The demo explores how much terrain detail fits into three video refreshes in Mode 2.

**Load both files from Technical Preview 2.** Select [fly3d.rom](https://github.com/denjhang/Gigatron-Dev/releases/download/fly-2026.12.25-preview.2/fly3d.rom) first, then load [fly-world.gt1](https://github.com/denjhang/Gigatron-Dev/releases/download/fly-2026.12.25-preview.2/fly-world.gt1). The GT1 requires the Fly ROM. Preview 2 changed the map format, so mixing files from the two releases gives incorrect colors.

[Watch the 16-second flight (MP4)](https://github.com/denjhang/Gigatron-Dev/releases/download/fly-2026.12.25-preview.2/Fly-World.mp4) · [SHA-256 checksums](https://github.com/denjhang/Gigatron-Dev/releases/download/fly-2026.12.25-preview.2/SHA256SUMS.txt)

| Approaching the islands | Low pass through the channel |
| --- | --- |
| ![The jet heads toward two snowy peaks with the sun on the right](docs/images/fly/preview-2/approach.png) | ![The jet follows the water between a cliff and a wooded shore](docs/images/fly/preview-2/channel.png) |
| **Passing an interceptor** | **Banking under boost** |
| ![A red interceptor crosses on the right above the coast](docs/images/fly/preview-2/intercept.png) | ![The jet banks right over beaches and shallow water](docs/images/fly/preview-2/bank.png) |

## What the experiment shows

The dedicated ROM sustained **19.994 FPS** across ten emulator replays at 6.25 MHz. All 23,840 frames took three refreshes each after startup. A separate, simpler terrain test on standard firmware averaged 2.56 FPS. Physical hardware and controllers remain untested.

The main compromise is visible along the shoreline. The display is 160 × 120, but the terrain uses **64 columns and 56 rows**, with at most ten depth samples per column. Slopes show steps and small islands can appear abruptly. The height field allows one elevation per map point. Ground clearance is automatic, and interceptors do not return fire.

This preview widens the view from about 93° to 104°, separates distant ridges with a cooler palette and shows more of the wings from above. [Compare the same flight in both previews](docs/images/fly/preview-2/comparison.png). Preview 1 is on top.

## Gamepad

The jet flies forward automatically. Hold **Left** or **Right** to turn and release to level the wings. Use **Up** to climb and **Down** to dive. Fire with **A** when the sight turns green. Hold **B** to double your speed.

The screenshots and video come from the emulator’s VGA output. The jet poses were projected from the fighter-fly model credited to [UI8 Forge’s fighter](https://forge.ui8.ai/share/frag_1eb8944c-57b1-42ca-a909-5c2d7e517c24).

[Preview 1](https://github.com/denjhang/Gigatron-Dev/releases/tag/fly-2026.12.25-preview.1) · [Project overview](https://github.com/denjhang/Gigatron-Dev/tree/main)
