# Gigatron 512K RAM + I/O · V0.2

This two-layer board plugs into the Gigatron's 28-pin SRAM socket. Three GAL22V10s select one of sixteen 32 KiB banks and control two SD interfaces, AUX and SPI. The Gigatron still generates the video signal. The PCB measures **80.00 × 56.98 mm**.

**Prototype for review. No board has been built or powered on yet.** Check the socket leads, unused inputs and the fabrication plots before placing an order. The 3D views below are renders.

[English design package](https://github.com/denjhang/Gigatron-Dev/releases/download/memory-512k-v0.2/Gigatron-512K-V0.2-EN.zip) · [Release notes](https://github.com/denjhang/Gigatron-Dev/releases/tag/memory-512k-v0.2) · [Assembly guide](hardware/memory-512k/v0.2/README.md) · [Schematic PDF](hardware/memory-512k/v0.2/Schematic.pdf) · [GAL equations and JEDEC files](hardware/memory-512k/r3/README.md)

![V0.2 viewed from above the SD and AUX connectors](hardware/memory-512k/v0.2/3d-oblique.png)

## How banking works

The CPU always sees bank 0 at `$0000–$7FFF`. A single ordinary CTRL byte selects the bank at `$8000–$FFFF`. Selecting bank 0 mirrors the lower half into the upper half. With both SD cards deselected, `$7C` selects bank 1, `$0C` selects bank 12 and `$CC` selects bank 15.

CTRL bits 6 and 7 drive B0 and B1. Inverted bits 4 and 5 drive B2 and B3. This uses the two bits that Retro v7 assigned to SPI clock polarity and zero-page banking. SPI clock polarity is fixed and zero page stays in bank 0. Save the whole control byte in software. The input port reports only B0 and B1.

### GLCC 2.7

For a first test, use ROM v6 with `-map=32k`. Keep the program, stack and data needed during switching below `$8000`. Change banks with `SYS_ExpanderControl` between SPI transactions and restore the saved `ctrlBits_v5` on exit. The [R3 helper](https://github.com/denjhang/Gigatron-Dev/blob/codex/memory-expansion/hardware/memory-512k/r3/bank.h) encodes and decodes the byte.

The stock [GLCC 2.7 map512k](https://github.com/lb3361/gigatron-lcc/blob/GLCC_RELEASE_2.7/gigatron/map512k/README.md) relies on the Crazy board's video hardware. Choosing that map or skipping its ROM check cannot provide those features here. Existing bank and extended-copy routines need changes to reach all 16 banks. No replacement ROM or compiler is included.

## 3D assembly views

| Component side | Underside |
|---|---|
| ![Five top-side IC sockets](hardware/memory-512k/v0.2/3d-front.png) | ![JP2 and the bottom-side passives](hardware/memory-512k/v0.2/3d-back.png) |

![Underside at an angle showing the motherboard connector](hardware/memory-512k/v0.2/3d-side.png)

The EasyEDA renders omit the JP3 flying lead, motherboard, inserted ICs, SD modules and enclosure. Check insertion depth, pin shoulders and clearance on the physical assembly.

## Schematics

![Sheet 1. SRAM and GAL logic](hardware/memory-512k/v0.2/schematic-1.png)

![Sheet 2. Motherboard socket, SD modules and expansion ports](hardware/memory-512k/v0.2/schematic-2.png)

## PCB

![Top copper, pads and silkscreen](hardware/memory-512k/v0.2/top.png)

![Bottom copper and silkscreen as seen from below](hardware/memory-512k/v0.2/bottom.png)

## What has been checked

- EasyEDA reported 57 of 57 nets connected and zero DRC errors. The design has 20 components, 203 pads, 310 track objects and 18 vias. The PCB JSON retains 19 model bindings.
- The two schematic sheets were checked against the PCB by physical pin. All 72 GAL pins were compared with the PLD declarations. The three JEDEC files rebuilt byte for byte. Simulation covered 16 delay combinations and all 524,288 physical addresses. Timing and bus turnaround still require oscilloscope measurements.
- An initial GLCC 2.7 program running under ROM v6 in a modified simulator distinguished the 16 banks at `$8800` and detected a deliberately restricted four-bank model. This tests the control-byte convention at one address per bank. It does not establish physical RAM reliability or general software compatibility.

### Fabrication notes

The schematic JSON and PDF came from EasyEDA Standard. The PCB JSON captures the saved board. **The Gerber set was assembled locally.** It reuses verified unchanged routing, other pads, outline, top silkscreen and paste layers from an earlier EasyEDA export. Both ground pours, JP2 pads and mask openings were regenerated. The bottom connector outline and obsolete JP4 marking were updated. Use only the supplied drill file, which already includes the 18 vias.

Gerbonara parsed nine layers and 203 plated drill positions. A geometric connectivity check removed the drill areas and joined both sides at plated holes. It found 57 connected nets and seven isolated unused pads. It approximates rectangular SMD pads by their bounding boxes. Review the CAM preview with the board house before fabrication.

## Credits

Thanks to [LB3361 for the 128K Retro v7 design](https://github.com/lb3361/gigatron-lb/tree/4751acbb537b345e9453b3c3ca3998adabd8c42b/extension-retro) and for the [single-byte banking suggestion](https://forum.gigatron.io/viewtopic.php?t=670&start=10#p4902). Upstream designs, library parts, logos and signatures remain the property of their respective owners.


## Branch resources

[Rev 0.1 archive](hardware/memory-512k/README.md#rev-01-archive) · [Original Gigatron-Dev overview in Chinese](README.zh-CN.md) · [Build guide in Chinese](docs/build-guide.md)
