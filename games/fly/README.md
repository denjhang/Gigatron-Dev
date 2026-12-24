# Fly · Technical Preview 2 for Gigatron 128K

[Technical Preview 2](https://github.com/denjhang/Gigatron-Dev/releases/tag/fly-2026.12.25-preview.2) · [Preview 1](https://github.com/denjhang/Gigatron-Dev/releases/tag/fly-2026.12.25-preview.1)

Fly is a **3D terrain rendering experiment for the Gigatron 128K**. Take the jet through the channel and bank around a ridge to see which islands come into view. The demo explores how much terrain detail fits into three video refreshes in Mode 2.

**Load both files from Technical Preview 2.** Select [fly3d.rom](https://github.com/denjhang/Gigatron-Dev/releases/download/fly-2026.12.25-preview.2/fly3d.rom) first, then load [fly-world.gt1](https://github.com/denjhang/Gigatron-Dev/releases/download/fly-2026.12.25-preview.2/fly-world.gt1). The GT1 requires the Fly ROM. Preview 2 changed the map format, so mixing files from the two releases gives incorrect colors.

[Watch the 16-second flight (MP4)](https://github.com/denjhang/Gigatron-Dev/releases/download/fly-2026.12.25-preview.2/Fly-World.mp4) · [SHA-256 checksums](https://github.com/denjhang/Gigatron-Dev/releases/download/fly-2026.12.25-preview.2/SHA256SUMS.txt)

| Approaching the islands | Low pass through the channel |
| --- | --- |
| ![The jet heads toward two snowy peaks with the sun on the right](../../docs/images/fly/preview-2/approach.png) | ![The jet follows the water between a cliff and a wooded shore](../../docs/images/fly/preview-2/channel.png) |
| **Passing an interceptor** | **Banking under boost** |
| ![A red interceptor crosses on the right above the coast](../../docs/images/fly/preview-2/intercept.png) | ![The jet banks right over beaches and shallow water](../../docs/images/fly/preview-2/bank.png) |

These frames come from the Technical Preview 2 VGA replay. [Compare the same flight in both versions](../../docs/images/fly/preview-2/comparison.png). Preview 1 is on top.

## First flight

You start facing north at (64.5, 118.5), altitude 18. Fly straight over the low island, descend briefly to follow the water between the peaks, then bank left at the pass. Climb to see the islands behind the ridge. The yellow N on the compass indicates north.

| Gamepad | Action |
| --- | --- |
| Left and Right | Bank and turn. Release to level the wings on the new heading. |
| Up and Down | Climb or dive between heights 7 and 46. The camera and jet automatically clear the ground. |
| A | Fire when the reticle turns green. Yellow hit markers cycle every eight hits. |
| B | Double speed from 0.5625 to 1.125 map cells per frame. You can fire while boosting. |

## How the renderer works

- [world.py](world.py) assembles the vCPU7 loop. It reads six gamepad bits, updates the flight state, draws into a hidden buffer and swaps the line table on the third refresh. Mode 2 displays 160 × 120 pixels. The top eight rows hold instruments. Each of the 56 scene rows appears twice. Buffers start on pages 16 and 72. The remaining 96 bytes per page hold tables, code and sprite runs.
- [jet.py](jet.py) projects the 34 × 46 × 13 fighter-fly voxel model into seven poses, sampling 3 × 4 rays per pixel. Bank reaches 48 degrees. The supplied archive credits [UI8 Forge’s fighter](https://forge.ui8.ai/share/frag_1eb8944c-57b1-42ca-a909-5c2d7e517c24). The original archive is a local build input.
- [archipelago.py](archipelago.py) generates a wrapping 128 × 128 height field. Each page from $8000 through $FFFF stores 128 heights followed by 128 material indices in the accelerated build or 128 six-bit colors in the stock build. Water depth, canopy height and sunlight distinguish beaches, forest, grass, rock and snow.
- [The terrain ROM](../../rom/fly3d_native.py) casts 64 rays at $6400. The middle 32 cover two pixels each. Each side has 16 three-pixel columns. The renderer uses 256 headings, half-cell camera coordinates and three projection scales. It paints only the visible part of each successive surface. The sky uses azimuth-dependent strips. The sprite routine at $6410 copies runs of pixels.
- At low altitude, each ray samples distances 5, 8, 11, 15, 20, 26, 33, 41, 51 and 63. At altitudes 22, 27, 33 and 39, the renderer trades the nearest four samples for distances 46, 37, 30 and 57 respectively. This improves distant coastlines while keeping the same ten-sample budget.
- [Flight routines](../../rom/fly3d_fast.py) handle 8.8 fixed-point motion and ground clearance at $6430, instruments and page swaps at $6440, exhaust and guns at $6450, targeting at $6460 and wingtip trails at $6470. The projection uses quarter squares, five sprite sizes from [intercept.py](intercept.py) and 15 line-of-sight samples. The standalone sight check remains at $6420.

The height field cannot represent caves or overhangs. Banking tilts the horizon across columns. You cannot fly inverted. Nearby cliffs can look stepped and distant islands can pop into view. An interceptor disappears if its center is occluded. Interceptors do not return fire.

## Changes since Preview 1

Build both files from the same checkout. The new GT1 encodes material indices in the upper half of each map row. The new ROM uses them to select highlights, surface detail and a cooler palette for samples at least 41 cells away. Mixing a Preview 1 file with a Preview 2 file will give incorrect colors.

The horizontal field of view increased from about 93 to 104 degrees. Terrain and interceptors use the same new horizontal focal length. Raised forest canopies, narrower beaches, a visible sea horizon and clouds of different heights help distinguish overlapping islands. The jet uses a 23-degree view of the original model. The terrain still has 64 columns and 56 rows, so nearby shorelines show steps.

## Build

Run these commands from the Fly worktree root. They assume a worktree at `build/worktrees/fly` and a main checkout with `games/fighter-fly-master.zip` and verified ROM sources in `.local/rom/source`. Adjust `../../..` to point to that checkout. Follow the [emulator setup](../../emulator/README.md) to prepare the stock ROM and SD resources.

```sh
python -I rom/fly3d.py --source ../../../.local/rom/source
python -I scripts/build.py fly-world --project ../../..
python -I scripts/build.py fly-stock --project ../../..
python -I emulator/runjs/serve.py fly-world.gt1 --port 8788 --compact-rom build/rom-lab/fly3d.rom
```

Open the [local emulator](http://127.0.0.1:8788/?gt1=fly-world.gt1&rom=compact.rom&watch=1). The server maps the custom ROM to `compact.rom`. Refresh after rebuilding the ROM. A GT1 rebuild reloads automatically. The build leaves the standard 128k7s8 ROM intact.

The [stock comparison](http://127.0.0.1:8788/?gt1=fly-stock.gt1&rom=gigatron.rom&watch=1) uses [stock.py](stock.py) for 28 depth samples per ray. It shares the map, controls, tracers and boost. It omits interceptors, trails and clouds.

## Test Technical Preview 2

Point MAPSIM at the GLCC directory containing gtsim.c. The replay reads the actual simulated VGA signal including blank scanlines.

```sh
MAPSIM='/path/to/glcc/gigatron/mapsim'
gcc -O3 -I "$MAPSIM" tests/fly-world.c -o build/worldcheck.exe
gcc -O3 -I "$MAPSIM" tests/fly-native.c -o build/nativecheck.exe
gcc -O3 -I "$MAPSIM" tests/fly-stock.c -o build/stockcheck.exe
./build/nativecheck.exe
./build/stockcheck.exe
./build/worldcheck.exe 2400 0 320
./build/worldcheck.exe 1440 0 0 1
for n in 2 3 4 5 6 7 8 9
do
    ./build/worldcheck.exe 2500 0 0 "$n" || exit 1
done
./build/worldcheck.exe 120 1 0
```

| Replay | Result |
| --- | --- |
| Normal flight | 2,400 frames, 7,200 refreshes, four hits and ten frames with the target behind terrain |
| Continuous A+B with turns, climbs and dives | 1,440 frames, 4,320 refreshes and eight hits |
| Repeated pitch sweeps, cases 2–4 | 7,500 frames, 22,500 refreshes. No missed deadlines. |
| Low passes, level flight, short turns and further pitch sweeps, cases 5–9 | 12,500 frames, 37,500 refreshes, no misses |
| Standard firmware | 120 draws, 107 changed frames, 2.56 FPS |
| Pixel checks per renderer | 256 headings and 2,293,760 terrain pixels including seams and extreme poses |

[The replay test](../../tests/fly-world.c) independently checks motion, projection, visibility and VGA output. The ten accelerated routes totaled 23,840 frames and 71,520 refreshes. Every measured interval after startup was three refreshes. At 6.25 MHz and 104,200 clocks per refresh this gives 19.9936 FPS. The replay video uses the first 320 frames with repeated refreshes removed. Physical hardware and controllers remain untested.

The [native](../../tests/fly-native.c) and [stock](../../tests/fly-stock.c) checks render the reference from far to near. The longest native terrain pass in this test took 278,319 clocks including VGA. The Preview 2 GT1 is 45,797 bytes with SHA-256 prefix `d81b47f5`. The matching 128 KiB ROM has prefix `82b63c44`. The stock comparison GT1 is 45,122 bytes with prefix `4d502d8c`. Stock firmware retains prefix `3b3be025`.

## Earlier experiments

Both prototypes use the stock firmware and the same local model archive. Run one server at a time on port 8787.

### Fixed-route chase

[Chase flight](http://127.0.0.1:8787/?gt1=fly-3d.gt1&rom=gigatron.rom&watch=1) uses [chase.py](chase.py) and [scene.py](scene.py) to move a five-pose jet over a layered horizon. Steer to slide, use A to shoot and B to boost. Four approach paths and five enemy sizes exercise perspective and lock-on. The [replay](../../tests/fly-3d.c) verified 1,200 frames in 3,600 refreshes with nine hits.

```sh
python -I scripts/build.py fly-3d --project ../../..
gcc -O3 -I "$MAPSIM" tests/fly-3d.c -o build/flightcheck.exe
./build/flightcheck.exe 1200
python -I emulator/runjs/serve.py fly-3d.gt1 --port 8787
```

### Overhead flight

[Overhead flight](http://127.0.0.1:8787/?gt1=fly.gt1&rom=gigatron.rom&watch=1) uses [art.py](art.py), [engine.py](engine.py) and [v7.py](v7.py). Turn with Left and Right, change altitude with Up and Down, speed up with A and slow down with B. Fly through four beacons in any order. Press A+B after CLEAR to reset the beacons.

The 256 × 128 map scrolls beneath a fixed eight-line panel. Two central 34-row buffers alternate. The [controller replay](../../tests/fly.mjs) requires Node.js with zlib.crc32. It covered all 16 headings, three speeds and five altitudes over 1,200 frames and 3,600 refreshes.

```sh
python -I scripts/build.py fly --project ../../..
node tests/fly.mjs 1200
python -I emulator/runjs/serve.py fly.gt1 --port 8787
```
