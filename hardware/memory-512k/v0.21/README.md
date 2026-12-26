# Gigatron 512K RAM + Dual SD · v0.21

This 80.00 × 56.98 mm, two-layer prototype uses three GAL22V10s. Two new 10 kΩ pull-downs keep INP0 and INP1 low when H4 is unplugged. The board is ready for design review. It has not been built or powered on.

![Front oblique view](images/3d/front-oblique.png)

## Files

| Use | Files |
|---|---|
| Edit in EasyEDA Standard | [Two-sheet schematic](schematic/Schematic.json) · [PCB](pcb/PCB.json) |
| Review the circuit | [A3 PDF](schematic/Schematic.pdf) · [Sheet 1 SVG](schematic/sheet-1.svg) · [Sheet 2 SVG](schematic/sheet-2.svg) |
| Assemble | [Interactive BOM](assembly/InteractiveBOM.html) · [BOM CSV](assembly/BOM.csv) · [Assembly values](assembly/assembly.csv) |
| Fabricate | [Gerber and plated drill files](fabrication/Gerber.zip) · [CAM notes](fabrication/README.md) |
| Program the GALs | [U2 CTRL](GAL/U2_CTRL.jed) · [U3 BANK](GAL/U3_BANK.jed) · [U6 FAST](GAL/U6_FAST.jed) · [Equations](GAL/) |
| Verify | [Pin map](verification/pins.csv) · [PCB](verification/connectivity.txt) · [Gerber](verification/gerber.txt) · [GALs](verification/GAL.txt) · [File hashes](SHA256SUMS) |

The original offline interactive BOM retains the V0.2 project title. Its 22 references, 207 pad positions and nets, 314 traces and 19 vias match the v0.21 PCB. Use the fitted values in the CSV for assembly.

- Fit R1 and R2 as 3.3 kΩ. R3 and R4 are 10 kΩ 0603 resistors on the underside. R4 connects to the front ground trace through a new via.
- Install the JP2 adapter pins underneath, even though the footprint is defined on the front. Face the long pins toward the motherboard socket. Check the actual solder tails against the finished holes, particularly JP2 and U4.
- Fit the single JP3 right-angle male pin on the underside, pointing toward the SD connectors. Wire it to motherboard A15. H1, H2 and H3 take right-angle female headers. H4 takes a straight female header.
- Use silver-contact, square-hole IC sockets for U1, U2, U3, U4 and U6. The existing three GAL equations are unchanged.
- Package R2 includes the native EasyEDA Standard Gerber ZIP for this same v0.21 board. Check the manufacturer's CAM preview before ordering.

## Schematic

![RAM and GAL logic](schematic/sheet-1.png)
![Host adapter, dual SD, AUX, H4 and bypass capacitors](schematic/sheet-2.png)

## PCB artwork

| Front | Back, viewed from below |
|---|---|
| ![Front PCB](images/pcb/top.png) | ![Back PCB](images/pcb/bottom.png) |

## Assembly views

| Front | Back |
|---|---|
| ![Front](images/3d/front.png) | ![Back](images/3d/back.png) |
| ![Front oblique](images/3d/front-oblique.png) | ![Back oblique](images/3d/back-oblique.png) |

The [original viewing angle](images/3d/user-angle.png) shows the underside pins in profile. The lower right corner falls outside the original viewport. See the [full-board view](images/3d/back-side.png) for the entire board.
