# Fly for Gigatron 128K

[Preview 1](https://github.com/denjhang/Gigatron-Dev/releases/tag/fly-2026.12.25-preview.1) · [Build and test guide](games/fly/README.md) · [Source](games/fly/)

Fly a twin-engine jet through a chain of islands on the Gigatron. Follow the channel between the snow peaks, climb above the ridge and watch the coastline turn beneath you. A ridge can hide the target and break your lock.

**Use the matching pair on a Gigatron 128K setup.** Select [fly3d.rom](https://github.com/denjhang/Gigatron-Dev/releases/download/fly-2026.12.25-preview.1/fly3d.rom) first, then load [fly-world.gt1](https://github.com/denjhang/Gigatron-Dev/releases/download/fly-2026.12.25-preview.1/fly-world.gt1). The GT1 calls dedicated instructions that the standard ROM lacks.

[Watch the 16-second flight (MP4)](https://github.com/denjhang/Gigatron-Dev/releases/download/fly-2026.12.25-preview.1/Fly-World.mp4) · [SHA-256 checksums](https://github.com/denjhang/Gigatron-Dev/releases/download/fly-2026.12.25-preview.1/SHA256SUMS.txt)

| Approach the islands | Follow the channel |
| --- | --- |
| ![A green reticle locks on to the aircraft between two snow peaks](docs/images/fly/preview-1/approach.png) | ![Low flight over blue water between steep cliffs](docs/images/fly/preview-1/channel.png) |
| **Pass an interceptor** | **Bank left under boost** |
| ![A red interceptor passes on the right above the shoreline](docs/images/fly/preview-1/intercept.png) | ![Wingtip trails behind a steeply banked jet over the strait](docs/images/fly/preview-1/bank.png) |

## Fly with the gamepad

The jet moves forward automatically. Hold **Left** or **Right** to bank and turn. Release to level the wings and keep your new heading. Use **Up** to climb and **Down** to dive. Press **A** to fire when the reticle turns green. Hold **B** for double speed. Both buttons work together.

## What to expect in Preview 1

The Fly ROM projects a 128 × 128 height field in Mode 2. The center of the view uses two-pixel columns and the outer edges use three. The renderer shifts samples toward the distant coast as you climb.

Ten emulator replays produced **23,840 frames in 71,520 refreshes**. All measured frame intervals after startup were three refreshes, or **19.994 FPS** at 6.25 MHz. The screenshots and video come from that VGA output with repeated scanlines removed for display. Physical hardware and gamepads remain untested.

Terrain clearance is automatic. Interceptors do not fire back yet. Steep slopes can look stepped, and small distant islands can pop into view.

The seven bank poses were projected from the fighter-fly model credited to [UI8 Forge’s fighter](https://forge.ui8.ai/share/frag_1eb8944c-57b1-42ca-a909-5c2d7e517c24).

[Aleste Preview 4](https://github.com/denjhang/Gigatron-Dev/releases/tag/aleste-2026.12.24-preview.4) · [Project overview](https://github.com/denjhang/Gigatron-Dev/tree/main)
