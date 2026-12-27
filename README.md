# Gigatron 512K RAM + I/O · v0.22

The Gigatron gets 512 KiB of banked RAM, two SD interfaces, AUX and SPI on an **80.00 × 56.98 mm** two-layer board. The adapter plugs into the motherboard's 28-pin SRAM socket. The Gigatron still generates video.

**Rev 0.22 replaces the third GAL with a 14-pin SN74AHCT08N at U6.** Four AND gates combine A15 with the four bank bits. Only U2 and U3 need programming. Their JEDEC files are identical to v0.21. The smaller U6 needs the new PCB and a DIP-14 socket.

**Prototype status** · The files passed design checks. Bench testing, including RAM timing and SD operation, is pending.

[Complete v0.22 kit](https://github.com/denjhang/Gigatron-Dev/releases/download/memory-512k-v0.22/Gigatron-512K-Dual-SD-GAL-v0.22.zip) · [A3 PDF](https://github.com/denjhang/Gigatron-Dev/releases/download/memory-512k-v0.22/Schematic.pdf) · [Gerber and drills](https://github.com/denjhang/Gigatron-Dev/releases/download/memory-512k-v0.22/Gerber.zip) · [Interactive BOM](https://github.com/denjhang/Gigatron-Dev/releases/download/memory-512k-v0.22/InteractiveBOM.html) · [English BOM](https://github.com/denjhang/Gigatron-Dev/releases/download/memory-512k-v0.22/BOM-EN.csv) · [Checksums](https://github.com/denjhang/Gigatron-Dev/releases/download/memory-512k-v0.22/SHA256SUMS.txt)

[Assembly guide](hardware/memory-512k/v0.22/README.md) · [Schematic JSON](https://github.com/denjhang/Gigatron-Dev/releases/download/memory-512k-v0.22/Schematic.json) · [PCB JSON](https://github.com/denjhang/Gigatron-Dev/releases/download/memory-512k-v0.22/PCB.json) · [GAL files](hardware/memory-512k/v0.22/GAL/) · [Previous release, v0.21 R2](https://github.com/denjhang/Gigatron-Dev/releases/tag/memory-512k-v0.21-r2)

## 3D assembly views

| Component side | Underside |
|---|---|
| ![Front](hardware/memory-512k/v0.22/images/3d/front.png) | ![Back](hardware/memory-512k/v0.22/images/3d/back.png) |
| ![Front at an angle](hardware/memory-512k/v0.22/images/3d/front-oblique.png) | ![Adapter pins and JP3 at an angle](hardware/memory-512k/v0.22/images/3d/back-oblique.png) |

## Schematics

![Sheet 1. SRAM, two GALs and quad AND gates](hardware/memory-512k/v0.22/schematic/sheet-1.png)

![Sheet 2. Host socket, dual SD, AUX and power](hardware/memory-512k/v0.22/schematic/sheet-2.png)

## PCB

![Top copper and legend](hardware/memory-512k/v0.22/images/pcb/top.png)

![Bottom copper and legend, viewed from below](hardware/memory-512k/v0.22/images/pcb/bottom.png)

## Assembly

- Fit an HM628512BLP-5 at U1, GAL22V10-15LPs at U2 and U3, a 74HCT244N at U4 and an SN74AHCT08N at U6. Use silver-contact, square-hole IC sockets. The 3D views show the sockets before IC insertion.
- Solder JP2 underneath with the long pins facing the motherboard. The CAD footprint is on the top side for pin numbering. Mount JP3 underneath with its right-angle pin pointing toward the SD connectors. Wire it to A15 on the motherboard.
- H1, H2 and H3 are right-angle female headers facing out. H4 is straight. H3 pins 5 and 6 carry A8 and A9 respectively. Check the pinout before connecting a Retro accessory.
- Fit **3.3 kΩ** at R1 and R2, overriding the 1 kΩ library default. R3 and R4 pull INP0 and INP1 down through 10 kΩ each. All resistors and bypass capacitors go on the underside.

## Before ordering

EasyEDA Standard reported **57/57 nets connected and zero DRC errors**. A separate check of the native Gerber and drill files found 57 connected nets and two isolated NC pads after drilling. The 199 plated positions include all 24 vias.

Check the manufacturer's CAM preview for the 32 short G85 slots. Compare the actual JP2 and U4 leads with the finished holes. The nominal drill diameters are 0.701 mm and 0.712 mm respectively.

## How banking works

The CPU always sees bank 0 at `$0000–$7FFF`. A single ordinary CTRL byte selects the bank at `$8000–$FFFF`. Selecting bank 0 mirrors the lower half into the upper half. With both SD cards deselected, `$7C` selects bank 1, `$0C` selects bank 12 and `$CC` selects bank 15.

CTRL bits 6 and 7 drive B0 and B1. Inverted bits 4 and 5 drive B2 and B3. This uses the two bits that Retro v7 assigned to SPI clock polarity and zero-page banking. SPI clock polarity is fixed and zero page stays in bank 0. Save the whole control byte in software. The input port reports only B0 and B1.

### GLCC 2.7

For a first test, use ROM v6 with `-map=32k`. Keep the program, stack and data needed during switching below `$8000`. Change banks with `SYS_ExpanderControl` between SPI transactions and restore the saved `ctrlBits_v5` on exit. The [R3 helper](https://github.com/denjhang/Gigatron-Dev/blob/codex/memory-expansion/hardware/memory-512k/r3/bank.h) encodes and decodes the byte.

The stock [GLCC 2.7 map512k](https://github.com/lb3361/gigatron-lcc/blob/GLCC_RELEASE_2.7/gigatron/map512k/README.md) relies on the Crazy board's video hardware. Choosing that map or skipping its ROM check cannot provide those features here. Existing bank and extended-copy routines need changes to reach all 16 banks. No replacement ROM or compiler is included.

## Credits

Thanks to [LB3361 for the 128K Retro v7 design](https://github.com/lb3361/gigatron-lb/tree/4751acbb537b345e9453b3c3ca3998adabd8c42b/extension-retro) and for the [single-byte banking suggestion](https://forum.gigatron.io/viewtopic.php?t=670&start=10#p4902). His [follow-up on using four AND gates](https://forum.gigatron.io/viewtopic.php?t=675#p4908) led to the change at U6. Upstream designs, library parts, logos and signatures remain the property of their respective owners.

## Branch resources

[Rev 0.1 archive](hardware/memory-512k/README.md#rev-01-archive) · [Original Gigatron-Dev overview in Chinese](README.zh-CN.md) · [Build guide in Chinese](docs/build-guide.md)
