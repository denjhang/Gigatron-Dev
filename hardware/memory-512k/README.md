# Gigatron 512K RAM + I/O · v0.21

This two-layer board plugs into the Gigatron's 28-pin SRAM socket. Three GAL22V10s select one of sixteen 32 KiB banks and control two SD interfaces, AUX and SPI. The Gigatron still generates the video signal. The PCB measures **80.00 × 56.98 mm**.

**Package R2** includes the native EasyEDA Standard Gerber and drill archive. The board, schematic, BOM and GAL programs are unchanged from v0.21.

**Prototype for review.** This revision adds two 10 kΩ pull-downs to H4 so INP0 and INP1 stay low when the header is unplugged. No physical board has been tested.

[Full design package](https://github.com/denjhang/Gigatron-Dev/releases/download/memory-512k-v0.21-r2/Gigatron-512K-Dual-SD-GAL-v0.21-r2.zip) · [Schematic PDF](https://github.com/denjhang/Gigatron-Dev/releases/download/memory-512k-v0.21-r2/Schematic.pdf) · [English BOM](https://github.com/denjhang/Gigatron-Dev/releases/download/memory-512k-v0.21-r2/BOM-EN.csv) · [Interactive BOM](https://github.com/denjhang/Gigatron-Dev/releases/download/memory-512k-v0.21-r2/InteractiveBOM.html) · [Gerber and drills](https://github.com/denjhang/Gigatron-Dev/releases/download/memory-512k-v0.21-r2/Gerber.zip) · [Checksums](https://github.com/denjhang/Gigatron-Dev/releases/download/memory-512k-v0.21-r2/SHA256SUMS.txt)

![Component side with SD and AUX headers](v0.21/images/3d/front-oblique.png)

## Changes since v0.2

- Fit R3 and R4 on the underside by H4. R3 connects H4 pin 1 to ground through 10 kΩ. R4 does the same for pin 2, using a new ground via.
- Fit JP3 underneath with the right-angle pin pointing toward the SD connectors. Wire it to motherboard A15. The updated 3D model shows the orientation.
- The outline and the three GAL programs are unchanged. The board silkscreen reads **v0.21**. The native iBOM still shows the V0.2 editor project name. Its 22 references, 207 pad positions and nets, 314 traces and 19 vias match the new board.

[Assembly guide](v0.21/README.md) · [Schematic JSON](https://github.com/denjhang/Gigatron-Dev/releases/download/memory-512k-v0.21-r2/Schematic.json) · [PCB JSON](https://github.com/denjhang/Gigatron-Dev/releases/download/memory-512k-v0.21-r2/PCB.json) · [GAL equations and JEDEC files](v0.21/GAL/) · [Previous release](https://github.com/denjhang/Gigatron-Dev/releases/tag/memory-512k-v0.21)

## Before ordering

EasyEDA reported zero DRC errors. An independent check of nine Gerber layers and 204 plated drill positions found all 57 nets connected and seven unused pads isolated after drilling. The full plated drill file already includes all 19 vias. Count them only once. Check that the CAM preview shows all 32 short G85 slots.

Check the fabricator's CAM preview and finished-hole tolerances, especially the 0.701 mm JP2 holes and 0.712 mm U4 holes. Install JP2 underneath with the long pins facing the motherboard. Use 3.3 kΩ for R1 and R2. The library default is 1 kΩ.

## 3D assembly views

| Component side | Underside |
|---|---|
| ![Front](v0.21/images/3d/front.png) | ![Back](v0.21/images/3d/back.png) |
| ![Angled front view](v0.21/images/3d/front-oblique.png) | ![Angled rear view](v0.21/images/3d/back-oblique.png) |

![Underside showing the adapter pins and JP3](v0.21/images/3d/back-side.png)

[Closer view of JP3 and the socket pins](v0.21/images/3d/user-angle.png)

## Schematics

![Sheet 1. SRAM and GAL logic](v0.21/schematic/sheet-1.png)

![Sheet 2. Adapter, dual SD, AUX, H4 pull-downs and bypass capacitors](v0.21/schematic/sheet-2.png)

## PCB

![Component side copper and silkscreen](v0.21/images/pcb/top.png)

![Underside copper and silkscreen](v0.21/images/pcb/bottom.png)

## How banking works

The CPU always sees bank 0 at `$0000–$7FFF`. A single ordinary CTRL byte selects the bank at `$8000–$FFFF`. Selecting bank 0 mirrors the lower half into the upper half. With both SD cards deselected, `$7C` selects bank 1, `$0C` selects bank 12 and `$CC` selects bank 15.

CTRL bits 6 and 7 drive B0 and B1. Inverted bits 4 and 5 drive B2 and B3. This uses the two bits that Retro v7 assigned to SPI clock polarity and zero-page banking. SPI clock polarity is fixed and zero page stays in bank 0. Save the whole control byte in software. The input port reports only B0 and B1.

### GLCC 2.7

For a first test, use ROM v6 with `-map=32k`. Keep the program, stack and data needed during switching below `$8000`. Change banks with `SYS_ExpanderControl` between SPI transactions and restore the saved `ctrlBits_v5` on exit. The [R3 helper](https://github.com/denjhang/Gigatron-Dev/blob/codex/memory-expansion/hardware/memory-512k/r3/bank.h) encodes and decodes the byte.

The stock [GLCC 2.7 map512k](https://github.com/lb3361/gigatron-lcc/blob/GLCC_RELEASE_2.7/gigatron/map512k/README.md) relies on the Crazy board's video hardware. Choosing that map or skipping its ROM check cannot provide those features here. Existing bank and extended-copy routines need changes to reach all 16 banks. No replacement ROM or compiler is included.

## Credits

Thanks to [LB3361 for the 128K Retro v7 design](https://github.com/lb3361/gigatron-lb/tree/4751acbb537b345e9453b3c3ca3998adabd8c42b/extension-retro) and for the [single-byte banking suggestion](https://forum.gigatron.io/viewtopic.php?t=670&start=10#p4902). Upstream designs, library parts, logos and signatures remain the property of their respective owners.

## Rev 0.1 archive

The original [two-sheet schematic](board/Schematic.json) and [PCB](board/PCB.json) support two assembly options. The PCB is marked REV 0.1. The historical project name mentions R1, but these files show R2 wiring. Do not use the early R1 SRAM pinout.

| Logic | GAL count | U5 position | Selection |
|---|---|---|---|
| [R2](r2/) | 4 | Fit EXT, no jumper | Two-step selection, including SPI polarity and zero-page exchange |
| [R3 retrofit](r3/README.md) | 3 | Remove U5, link pins 7 and 14 | One CTRL byte, fixed polarity and fixed zero page |

Use one complete set. The [original parts list](board/assembly.csv) and [pin table](board/pins.csv) describe R2. For R3 use the [retrofit list](r3/assembly.csv), [link drawing](r3/link.svg) and all three R3 JEDEC files. V0.2 has a direct connection in place of the link.

[Memory and logic](board/sheet-1.svg) · [Ports and power](board/sheet-2.svg) · [Top](board/top.png) · [Bottom](board/bottom.png)

The 80.00 × 56.98 mm Rev 0.1 layout has 23 parts, 229 pads, 397 tracks and 37 vias. Routing combined direct connections, headless FreeRouting 1.9 and local adjustments. EasyEDA reported 62 connected nets and zero DRC errors. The geometric check found approximately 0.156 mm minimum clearance against a 0.1524 mm rule. This earlier board has no copper pours or production Gerber release. Cloud associations after reimport remain unverified.

### R2 wiring and operation

- Connect JP3 to motherboard A15. H3 pins 5 and 6 carry A8 and A9, reversed from the original Retro board. D0 and D1 are device selects. Use 5 V compatible SD modules and fit 3.3 kΩ at R1 and R2.
- U2.14 has no external connection. U3.17 feeds U6.10. U5 pins 14–17 feed U6 pins 14, 15, 16 and 21 respectively. Leave U5 pins 18–23 disconnected. Only U6 pins 17–20 drive SRAM pins 31, 2, 30 and 1.
- Ordinary CTRL bits 7–6 select banks 1–3 directly. A value of zero in those two bits selects the extended bank register N. AUX code `$F0` latches the high nibble of the control word into N. An ordinary CTRL with both low bits set clears N. Initialize with `$007F, $007C`. The R2 sequence `$C0F0, $003C` maps `$8800` to `$60800`. Returning to bank 1 with `$007C` retains N. Follow native CTRL with a read or another CTRL.

Run `python -I test.py r2` from this directory with Python 3.10+, GALasm 2.1 and Icarus Verilog 13 on PATH. The tests check the JEDEC rebuild, pins, equations and timing under 16 combinations, including deliberately bad input timing. These checks do not establish reliability on physical hardware.
