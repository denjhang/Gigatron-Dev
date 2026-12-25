# Gigatron 512K RAM + I/O · V0.2

This two-layer board plugs into the Gigatron's 28-pin SRAM socket. Three GAL22V10s select one of sixteen 32 KiB banks and control two SD interfaces, AUX and SPI. The Gigatron still generates the video signal. The PCB measures **80.00 × 56.98 mm**.

**Prototype for review. No board has been built or powered on yet.** Check the socket leads, unused inputs and the fabrication plots before placing an order. The 3D views below are renders.

[English design package](https://github.com/denjhang/Gigatron-Dev/releases/download/memory-512k-v0.2/Gigatron-512K-V0.2-EN.zip) · [Release notes](https://github.com/denjhang/Gigatron-Dev/releases/tag/memory-512k-v0.2) · [Assembly guide](v0.2/README.md) · [Schematic PDF](v0.2/Schematic.pdf) · [GAL equations and JEDEC files](r3/README.md)

![V0.2 viewed from above the SD and AUX connectors](v0.2/3d-oblique.png)

## How banking works

The CPU always sees bank 0 at `$0000–$7FFF`. A single ordinary CTRL byte selects the bank at `$8000–$FFFF`. Selecting bank 0 mirrors the lower half into the upper half. With both SD cards deselected, `$7C` selects bank 1, `$0C` selects bank 12 and `$CC` selects bank 15.

CTRL bits 6 and 7 drive B0 and B1. Inverted bits 4 and 5 drive B2 and B3. This uses the two bits that Retro v7 assigned to SPI clock polarity and zero-page banking. SPI clock polarity is fixed and zero page stays in bank 0. Save the whole control byte in software. The input port reports only B0 and B1.

### GLCC 2.7

For a first test, use ROM v6 with `-map=32k`. Keep the program, stack and data needed during switching below `$8000`. Change banks with `SYS_ExpanderControl` between SPI transactions and restore the saved `ctrlBits_v5` on exit. The [R3 helper](https://github.com/denjhang/Gigatron-Dev/blob/codex/memory-expansion/hardware/memory-512k/r3/bank.h) encodes and decodes the byte.

The stock [GLCC 2.7 map512k](https://github.com/lb3361/gigatron-lcc/blob/GLCC_RELEASE_2.7/gigatron/map512k/README.md) relies on the Crazy board's video hardware. Choosing that map or skipping its ROM check cannot provide those features here. Existing bank and extended-copy routines need changes to reach all 16 banks. No replacement ROM or compiler is included.

## 3D assembly views

| Component side | Underside |
|---|---|
| ![Five top-side IC sockets](v0.2/3d-front.png) | ![JP2 and the bottom-side passives](v0.2/3d-back.png) |

![Underside at an angle showing the motherboard connector](v0.2/3d-side.png)

The EasyEDA renders omit the JP3 flying lead, motherboard, inserted ICs, SD modules and enclosure. Check insertion depth, pin shoulders and clearance on the physical assembly.

## Schematics

![Sheet 1. SRAM and GAL logic](v0.2/schematic-1.png)

![Sheet 2. Motherboard socket, SD modules and expansion ports](v0.2/schematic-2.png)

## PCB

![Top copper, pads and silkscreen](v0.2/top.png)

![Bottom copper and silkscreen as seen from below](v0.2/bottom.png)

## What has been checked

- EasyEDA reported 57 of 57 nets connected and zero DRC errors. The design has 20 components, 203 pads, 310 track objects and 18 vias. The PCB JSON retains 19 model bindings.
- The two schematic sheets were checked against the PCB by physical pin. All 72 GAL pins were compared with the PLD declarations. The three JEDEC files rebuilt byte for byte. Simulation covered 16 delay combinations and all 524,288 physical addresses. Timing and bus turnaround still require oscilloscope measurements.
- An initial GLCC 2.7 program running under ROM v6 in a modified simulator distinguished the 16 banks at `$8800` and detected a deliberately restricted four-bank model. This tests the control-byte convention at one address per bank. It does not establish physical RAM reliability or general software compatibility.

### Fabrication notes

The schematic JSON and PDF came from EasyEDA Standard. The PCB JSON captures the saved board. **The Gerber set was assembled locally.** It reuses verified unchanged routing, other pads, outline, top silkscreen and paste layers from an earlier EasyEDA export. Both ground pours, JP2 pads and mask openings were regenerated. The bottom connector outline and obsolete JP4 marking were updated. Use only the supplied drill file, which already includes the 18 vias.

Gerbonara parsed nine layers and 203 plated drill positions. A geometric connectivity check removed the drill areas and joined both sides at plated holes. It found 57 connected nets and seven isolated unused pads. It approximates rectangular SMD pads by their bounding boxes. Review the CAM preview with the board house before fabrication.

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
