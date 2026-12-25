# R3 · Single-byte banking with three GAL22V10s

This is the logic used on [V0.2](../v0.2/README.md). It also works as an assembly option in the Rev 0.1 design model. The two PCBs route B2 differently. **The jumper below applies only to Rev 0.1.** Neither configuration has been verified on physical hardware.

| Socket | JEDEC file | Fuse sum | Function |
|---|---|---|---|
| U2 | [U2_CTRL.jed](U2_CTRL.jed) | 9F51 | RAM and port enables, dual SD, fixed clock polarity |
| U3 | [U3_BANK.jed](U3_BANK.jed) | 5862 | Four bank bits, MOSI and port decoding |
| U6 | [U6_FAST.jed](U6_FAST.jed) | 2F43 | Four parallel address gates |

Use all three R3 files together. Do not mix R2 and R3 chips. Check the part number on each device, select the appropriate programming algorithm and run Verify after programming.

## Wiring

V0.2 connects U3.18 to U6.14 on the PCB. There is no U5. The legacy PLD comments about a jumper refer only to the older board.

**Rev 0.1 retrofit only.** Disconnect power, remove U5 and leave its socket empty. Fit one insulated link between U5 pins 7 and 14 (12.7 mm between centers). Never install U5 while that link is present. C5 may remain in place. Use the [retrofit parts list](assembly.csv) and [jumper drawing](link.svg). With power off, check continuity from U3.18 through the link to U6.14 and from U3.17 to U6.10. The latter reuses the former /ZPBANK trace.

| Bank bit | Ordinary CTRL input | U3 output | U6 input → output | SRAM pin |
|---|---|---|---|---|
| B0 | A6 | 21 | 11 → 17 | 31 |
| B1 | A7 | 20 | 13 → 18 | 2 |
| B2 | Inverted A4 | 18 | 14 → 19 | 30 |
| B3 | Inverted A5 | 17 | 10 → 20 | 1 |

## CTRL values

The low 32 KiB always maps to bank 0. The upper window selects one of 16 banks. With bank 0 selected, both windows access the same physical bytes. Each row below lists the hexadecimal CTRL values in bank order with both cards deselected.

| Banks | First | Second | Third | Fourth |
|---|---|---|---|---|
| 0–3 | 3C | 7C | BC | FC |
| 4–7 | 2C | 6C | AC | EC |
| 8–11 | 1C | 5C | 9C | DC |
| 12–15 | 0C | 4C | 8C | CC |

Native initialization uses `$007F` followed by `$007C`. Ordinary CTRL `$0C` maps CPU address `$8800` to physical address `$60800`. Use `$7C` to return to bank 1. The old R2 sequence `$C0F0, $003C` selects bank 0 here. AUX does not change the bank.

A2 and A3 are the active-low selects for SD0 and SD1. Do not assert both. Change banks between transactions. A4 and A5 no longer set clock polarity or exchange zero page. Follow a native CTRL with a RAM read or another CTRL. The H3 connector carries A8 before A9.

[bank.h](bank.h) only encodes and decodes bytes. Keep switching code, stack and working data in the fixed region. Save and restore the complete software control byte through the ROM routines. U4 only returns B0 and B1. The existing [extended copy routine](https://github.com/lb3361/gigatron-rom/blob/86d763cb9671b9e6f1b9aa247cd48bb36b1d1a73/Core/dev.asm.py#L6274-L6285) forces bits 4 and 5 high. It cannot address all 16 banks. See the [V0.2 GLCC notes](../v0.2/README.md#glcc-27).

## Verification

Run `python -I test.py r3` from the parent directory with GALasm 2.1 and Icarus Verilog 13 on PATH. This checks the **Rev 0.1 retrofit** wiring model, rebuilds all three JEDEC files, checks 229,376 truth vectors and simulates 16 delay combinations. Each case covers 524,288 address selections, 64 writes and 129 reads. It also exercises SPI, AUX, fixed zero page and negative timing controls. [test_bank.c](test_bank.c) checks 4,096 encoder inputs.

For GAL22V10D-15LP and 55 ns SRAM, the modeled high-address path takes up to 70 ns with a stable bank. The modeled delay from motherboard /WE release to valid data after switching is up to 93 ns. There is no allowance for PCB delay in the 70 ns read check. Verify write hold time, address hold time, bus contention and supply stability on the assembled board.
