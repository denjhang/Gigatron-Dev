# Gigatron 512K RAM + I/O · V0.2

This two-layer board plugs into the Gigatron's 28-pin SRAM socket. Three GAL22V10s select one of sixteen 32 KiB banks and control two SD interfaces, AUX and SPI. The Gigatron still generates the video signal. The PCB measures **80.00 × 56.98 mm**.

**Prototype for review. No board has been built or powered on yet.** Check the socket leads, unused inputs and the fabrication plots before placing an order. The 3D views below are renders.

![V0.2 viewed from above the SD and AUX connectors](3d-oblique.png)

## Design files

| Purpose | Files |
|---|---|
| Edit in EasyEDA Standard 6.5.61 | [Two-sheet schematic](Schematic.json) · [PCB](PCB.json) |
| Review connections | [Schematic PDF](Schematic.pdf) · [203-pin netlist](pins.csv) |
| Assemble the board | [BOM](BOM.csv) · [Interactive BOM](InteractiveBOM.html) |
| Review manufacturing data | [Gerbers and plated drills](Gerber.zip) · [Checksums](SHA256SUMS) |

Download the interactive BOM and open it locally. Use the fitted values below when they differ from library defaults. The full archive includes three PLD sources and three JEDEC programming files in `GAL/`.

## How banking works

The CPU always sees bank 0 at `$0000–$7FFF`. A single ordinary CTRL byte selects the bank at `$8000–$FFFF`. Selecting bank 0 mirrors the lower half into the upper half. With both SD cards deselected, `$7C` selects bank 1, `$0C` selects bank 12 and `$CC` selects bank 15.

CTRL bits 6 and 7 drive B0 and B1. Inverted bits 4 and 5 drive B2 and B3. This uses the two bits that Retro v7 assigned to SPI clock polarity and zero-page banking. SPI clock polarity is fixed and zero page stays in bank 0. Save the whole control byte in software. The input port reports only B0 and B1.

### GLCC 2.7

For a first test, use ROM v6 with `-map=32k`. Keep the program, stack and data needed during switching below `$8000`. Change banks with `SYS_ExpanderControl` between SPI transactions and restore the saved `ctrlBits_v5` on exit. The [R3 helper](https://github.com/denjhang/Gigatron-Dev/blob/codex/memory-expansion/hardware/memory-512k/r3/bank.h) encodes and decodes the byte.

The stock [GLCC 2.7 map512k](https://github.com/lb3361/gigatron-lcc/blob/GLCC_RELEASE_2.7/gigatron/map512k/README.md) relies on the Crazy board's video hardware. Choosing that map or skipping its ROM check cannot provide those features here. Existing bank and extended-copy routines need changes to reach all 16 banks. No replacement ROM or compiler is included.

## Assembly checklist

1. **Fit JP2 underneath.** Use an XKB X5621WV-2x14-C1524D1196-1196 (C2883612), 2.54 mm pitch and 15.24 mm row spacing. The long pins face the motherboard socket. Check pin 1 (A14), pin 14 (GND) and pin 28 (+5 V) before applying power. Wire JP3 separately to motherboard A15.
2. **Check the finished holes against your actual parts.** The drill file specifies 0.70 mm for JP2, 0.711 mm for U4, 0.803 mm for U1 and 0.965 mm for the GAL sockets. Allow for plating and tolerances. For rectangular leads, check the diagonal. JP2 has very little spare clearance if the solder tail measures 0.60 mm.
3. **Fit five dual-wipe DIP sockets on top.** Use silver-colored contacts with rectangular openings. U1 takes a Hitachi HM628512BLP-5 (55 ns) and U4 a 74HCT244N. Program U2 with CTRL, U3 with BANK and U6 with FAST from the same R3 set. Select the exact GAL on the programmer, then verify each chip. V0.2 connects U3 pin 18 directly to U6 pin 14. There is no U5 or jumper.
4. **Point the right-angle female headers outward.** H1 is SD0, H2 is SD1 and H3 is AUX. H3 uses a straight footprint name but takes a right-angle connector. H3 pins 5 and 6 carry A8 and A9, in that order. Check older accessories against this pinout. H4 takes a straight female header. Use SD modules with appropriate 5 V level shifting.
5. **Give the two H4 inputs a defined idle state.** On this revision H4 pins 1 and 2 connect directly to U4 pins 6 and 4. If unused, fit a removable plug with one 10 kΩ resistor per input to H4 pin 7 (GND), or provide equivalent bias. Check the required idle state before attaching a peripheral. The board has no onboard bias resistors for these inputs. See [TI's 74HCT244 input guidance](https://www.ti.com/lit/ds/symlink/sn74hct244.pdf).
6. **Fit passives on the underside and both 0603 LEDs on top.** Use **3.3 kΩ** for R1 and R2 despite the 1 kΩ library default. Fit 100 nF at C1, C2, C3, C4 and C6.

## 3D assembly views

| Component side | Underside |
|---|---|
| ![Five top-side IC sockets](3d-front.png) | ![JP2 and the bottom-side passives](3d-back.png) |

![Underside at an angle showing the motherboard connector](3d-side.png)

The EasyEDA renders omit the JP3 flying lead, motherboard, inserted ICs, SD modules and enclosure. Check insertion depth, pin shoulders and clearance on the physical assembly.

## Schematics

![Sheet 1. SRAM and GAL logic](schematic-1.png)

![Sheet 2. Motherboard socket, SD modules and expansion ports](schematic-2.png)

## PCB

![Top copper, pads and silkscreen](top.png)

![Bottom copper and silkscreen as seen from below](bottom.png)

## What has been checked

- EasyEDA reported 57 of 57 nets connected and zero DRC errors. The design has 20 components, 203 pads, 310 track objects and 18 vias. The PCB JSON retains 19 model bindings.
- The two schematic sheets were checked against the PCB by physical pin. All 72 GAL pins were compared with the PLD declarations. The three JEDEC files rebuilt byte for byte. Simulation covered 16 delay combinations and all 524,288 physical addresses. Timing and bus turnaround still require oscilloscope measurements.
- An initial GLCC 2.7 program running under ROM v6 in a modified simulator distinguished the 16 banks at `$8800` and detected a deliberately restricted four-bank model. This tests the control-byte convention at one address per bank. It does not establish physical RAM reliability or general software compatibility.

### Fabrication notes

The schematic JSON and PDF came from EasyEDA Standard. The PCB JSON captures the saved board. **The Gerber set was assembled locally.** It reuses verified unchanged routing, other pads, outline, top silkscreen and paste layers from an earlier EasyEDA export. Both ground pours, JP2 pads and mask openings were regenerated. The bottom connector outline and obsolete JP4 marking were updated. Use only the supplied drill file, which already includes the 18 vias.

Gerbonara parsed nine layers and 203 plated drill positions. A geometric connectivity check removed the drill areas and joined both sides at plated holes. It found 57 connected nets and seven isolated unused pads. It approximates rectangular SMD pads by their bounding boxes. Review the CAM preview with the board house before fabrication.

## Credits

Thanks to [LB3361 for the 128K Retro v7 design](https://github.com/lb3361/gigatron-lb/tree/4751acbb537b345e9453b3c3ca3998adabd8c42b/extension-retro) and for the [single-byte banking suggestion](https://forum.gigatron.io/viewtopic.php?t=670&start=10#p4902). Upstream designs, library parts, logos and signatures remain the property of their respective owners.
