# Contra Plus on Gigatron 128K

**[Download Compact](https://github.com/denjhang/Gigatron-Dev/releases/download/contra-2026.12.21-preview.9/Contra-Plus-Compact.zip)** · **[Download Place](https://github.com/denjhang/Gigatron-Dev/releases/download/contra-2026.12.21-preview.9/Contra-Plus-Place.zip)** · **[Download standard 128k7s8](https://github.com/denjhang/Gigatron-Dev/releases/download/contra-2026.12.21-preview.9/Contra-Plus-128k7s8.zip)** · [GT1 only](https://github.com/denjhang/Gigatron-Dev/releases/download/contra-2026.12.21-preview.9/contra-plus.gt1) · [Preview 9 release notes](https://github.com/denjhang/Gigatron-Dev/releases/tag/contra-2026.12.21-preview.9)

Preview 9 adds the Compact ROM, restores repeatable falling rocks and turret impacts, and fixes indoor rollers, boss projectiles and the player disappearing during room clears. [See the cartridge checks and timings](docs/graphics/contra-plus.md#turret-impacts-moving-projectiles-and-waterfall-caves).

Play **stages 1–4 and a Snow Field bonus** in one Mode 2 game. Each ZIP includes the same GT1, the selected Gigatron ROM and the 128K web emulator. Extract one ZIP and run `python -I play.py` from its directory with Python 3.10 or later. Keep the terminal open. The browser fetches interface libraries from the internet. The title reads **STAGE 1~4**.

| Title | Stage 1 · Jungle | Stage 2 · Base 1 |
|:---:|:---:|:---:|
| ![Title with STAGE 1~4 above 1 PLAYER](docs/screenshots/title.png) | ![Flame pickup above a ledge](docs/screenshots/reward.png) | ![Base 1 boss firing at the player](docs/screenshots/eye.png) |
| **Stage 3 · Waterfall** | **Stage 4 · Base 2** | **Bonus · Snow Field** |
| ![Waterfall summit battle](docs/screenshots/boss.png) | ![Gemini battle at the end of Base 2](docs/screenshots/gemini.png) | ![Snow Field tank](docs/screenshots/snow1.png) |

The screenshots show Preview 7 running on Place at four times the native 160 × 120 resolution. That release shows GAME OVER in both corners during the demo. Previews 8 and 9 display **DEMO PLAY** in blue. Manual play still shows reserve lives. See the [cartridge comparison](docs/graphics/contra-plus.md#cartridge-comparison) and the [audio report](docs/graphics/contra-plus.md#pulse-output-and-bass-sharing) for the changes since Preview 7.

This branch, `codex/contra-rom`, explores how far a Gigatron can take a scrolling action game in **Mode 2**. The same GT1 runs on the standard **128k7s8** ROM and the experimental **Unpack**, **Pairs**, **Place** and **Compact** ROMs. The vCPU handles gameplay, scrolling, sprite composition, music and stage decompression. The loader supplies the initial image and can reload it when the game asks to return to the title.

[Play locally](#play-locally) · [Build from source](#build-from-source) · [Performance and tests](#performance-and-tests) · [Technical report](docs/graphics/contra-plus.md) · [PT3 player and downloads](README-PT3.md)

## What you can play

The title leads into **Jungle → Base 1 → Waterfall → Base 2 → Snow Field bonus**. Jungle scrolls sideways, Waterfall scrolls vertically and the two bases use room-by-room movement. The bonus includes two tanks and a carrier fight on fixed screens. The full fifth stage, stages 6–8, original ending and second loop remain outside this build. Enemy patterns and boss behavior differ from the NES game.

| Control | Action |
|---|---|
| D-pad | Move, aim and duck. Hold Up after destroying a base core to advance. |
| A | Jump, or leave the automatic demo. |
| B | Fire, or leave Options. |
| Start | Confirm a selection, pause or resume. Tap briefly to avoid a system reset. |

The keyboard uses the arrow keys for movement, Page Up for Start, Delete for A and Insert for B.

Choose **2 Players** for an AI companion. In **Options**, Demo Mode lets the AI control the lead player too. Leave the title idle for five seconds after the explosion ends to start the solo demo.

## Play locally

After building the game and staging the ROMs, run this from the repository root.

```sh
python -I emulator/runjs/serve.py --port 8770 contra-plus.gt1
```

Open [Compact](http://127.0.0.1:8770/?gt1=contra-plus.gt1&rom=compact.rom&watch=1) for the latest experiment. Compare [Place](http://127.0.0.1:8770/?gt1=contra-plus.gt1&rom=place.rom&watch=1), [standard 128k7s8](http://127.0.0.1:8770/?gt1=contra-plus.gt1&rom=gigatron.rom&watch=1), [Unpack](http://127.0.0.1:8770/?gt1=contra-plus.gt1&rom=unpack.rom&watch=1) and [Pairs](http://127.0.0.1:8770/?gt1=contra-plus.gt1&rom=pairs.rom&watch=1) using the same game file. Check the ROM name and version above the display. The links require a local server. Refresh the page after changing the frontend code.

**Loader requirement.** The GT1 carries a `GTB3` trailer for the fourth 32 KiB RAM bank. Use this branch's 128K frontend. A conventional uploader may discard the trailer. ROM feature detection selects compatible drawing and decompression routines, but cannot recover a missing bank.

The campaign reuses the opening program's memory. With replay support, Start on the final or Game Over card returns to the title. A finished demo returns automatically. The loader resets the CPU and reinstalls the same cached file without fetching another game image. Older GTB3 loaders can replay from Base 1 after the bonus and retry the current stage after Game Over. Returning to Jungle on those loaders requires a manual reload. Physical hardware remains unverified.

## Build from source

Use Git Bash, Python with Pillow, Node.js 24 and the [GLCC 2.6.37 toolchain](toolchain/README.md). Set `PROJECT` to the local checkout that holds the toolchain and inputs. Use `PROJECT=.` when they are in this checkout. The examples below use the original research worktree layout.

* Keep your own US cartridge archive in `$PROJECT/games/Contra (USA).zip`. The extractor checks its program data against the assembly manifest.
* Place the matching `nes-contra-us-main.zip` and `x16-contra-main.zip` source archives in the same directory. The extractor checks that their asset manifests agree.
* Stage a standard 128k7s8 image at `build/emulator/resources/gigatron.rom`. To build Unpack, provide the [pinned ROM sources](rom/inputs.sha256) under `$PROJECT/.local/rom/source`.

```sh
PROJECT=../../..
export GLCC_ROOT="$(cygpath -am "$PROJECT/toolchain/glcc-20251127-2.6.37")"
python -I rom/experiments/column.py --source "$PROJECT/.local/rom/source" --unpack
python -I rom/experiments/column.py --source "$PROJECT/.local/rom/source" --pairs
python -I rom/experiments/column.py --source "$PROJECT/.local/rom/source" --place
python -I rom/experiments/column.py --source "$PROJECT/.local/rom/source" --compact
python -I games/contra/opening.py --project "$PROJECT" --modes 2 --runs --base2
python -I games/contra/campaign.py --project "$PROJECT" --base2
python -I games/contra/campaign.py --project "$PROJECT" --plus
```

The first game command builds the shared prefix, the second creates the four-stage comparison build, and the third produces `build/contra-plus.gt1` and its profiler map. Run `python -I games/contra/package.py` to assemble all three download kits in `build/contra-release`. Keep the cartridge, extraction files and build outputs out of Git.

## Performance and tests

The goal is to approach **30 actual draws per second** without dropping actors or skipping render passes. Measure completed draws over active emulated time, excluding menus, stage cards and loading. The [benchmark report](docs/graphics/contra-plus.md) separates solo and companion results, stage costs and distinct playfield images.

| Preview 9 | Jungle | Base 1 | Waterfall | Base 2 | Snow bonus | Overall FPS |
|---|---:|---:|---:|---:|---:|---:|
| Compact solo | 26.77 | 28.10 | 23.30 | 28.45 | 29.55 | **26.92** |
| Place solo | 26.79 | 27.69 | 22.43 | 28.26 | 29.55 | **26.58** |
| Standard solo | 20.39 | 27.31 | 22.08 | 27.98 | 29.58 | **24.67** |
| Compact escort | 20.14 | 25.66 | 19.90 | 25.76 | 29.16 | **23.34** |
| Place escort | 20.11 | 25.05 | 18.99 | 25.25 | 28.86 | **22.85** |
| Standard escort | 15.00 | 23.74 | 18.81 | 24.03 | 28.83 | **20.76** |

All six emulator runs cleared the campaign with three lives and restarted Jungle. [Preview 9 measurements](docs/graphics/contra-plus.md#turret-impacts-moving-projectiles-and-waterfall-caves) include the cost of the restored effects.

<details>
<summary>Earlier experiments at 9e73664</summary>

| Mode 2 replay | Jungle | Base 1 | Waterfall | Base 2 | Snow bonus | Overall FPS |
|---|---:|---:|---:|---:|---:|---:|
| Standard solo | 20.85 | 22.80 | 20.54 | 23.56 | 29.33 | **22.89** |
| Unpack solo | 27.24 | 22.31 | 20.79 | 23.48 | 29.30 | **24.96** |
| Pairs solo | 27.31 | 22.84 | 21.20 | 23.95 | 29.33 | **25.27** |
| Place solo | 27.31 | 23.08 | 21.55 | 24.15 | 29.36 | **25.42** |
| Standard companion | 15.69 | 20.17 | 17.41 | 20.08 | 27.56 | **19.04** |
| Unpack companion | 20.84 | 19.80 | 17.41 | 20.08 | 27.36 | **20.84** |
| Pairs companion | 20.93 | 20.38 | 17.81 | 20.63 | 27.76 | **21.22** |
| Place companion | 20.93 | 20.68 | 18.18 | 20.91 | 28.05 | **21.42** |

**Experimental result.** Place accelerates sprite positioning in the bases, Waterfall and Snow Field. Pairs and Place have identical draw counts and sampled playfield sequences across all ten stage and route comparisons. In Jungle, ROM timing affects which simulation ticks reach the screen. The [Place report](docs/graphics/contra-plus.md#place-and-the-shared-base-border) explains how the comparison caught a one-pixel alignment error and an incorrect companion pose.

</details>

```sh
python -I tests/verify.py
node --test tests/*.test.mjs
python -I tests/contra-plus.py --project "$PROJECT"
node tests/contra-campaign.mjs stock --plus --pixels --fallback
node tests/contra-campaign.mjs stock --plus --pixels --mate --reload
node tests/contra-campaign.mjs unpack --plus --pixels --reload
node tests/contra-campaign.mjs unpack --plus --pixels --mate --reload
node tests/contra-campaign.mjs unpack --plus --reload --exit-demo
node tests/contra-campaign.mjs unpack --plus --reload --game-over
node rom/experiments/rows-test.mjs --pairs
node rom/experiments/rows-test.mjs --place
node rom/experiments/rows-test.mjs --compact
node tests/contra-campaign.mjs compact --plus --reload --pixels --transitions --detail --rewards
node tests/contra-campaign.mjs compact --plus --reload --pixels --transitions --detail --rewards --mate
node tests/contra-campaign.mjs place --plus --reload --pixels
node tests/contra-campaign.mjs place --plus --reload --pixels --mate
node tests/contra-campaign.mjs pairs --plus --reload --pixels --check-spans
```

The [campaign replay](tests/contra-campaign.mjs) drives controller inputs and checks memory, stage transitions, playfield composition and the restart path. The separate Game Over test clears the demo flag at Base 1 and waits for enemy fire to exhaust the player's lives. The [route comparator](tests/contra-compare-routes.py) checks screen sequences, draw counts and per-stage timing across builds.

## Implementation notes

* [ROM acceleration and compatibility](docs/graphics/contra-rom-mode2.md) covers feature detection and the portable path.
* [Three-stage architecture](docs/graphics/contra-campaign.md) describes the RAM banks, color compression and vertical scrolling.
* [Base 2](docs/graphics/contra-base2.md) and [Contra Plus](docs/graphics/contra-plus.md) document how later builds reuse memory.
* [Development history](docs/development-history.md) records experiments and remaining limits.
