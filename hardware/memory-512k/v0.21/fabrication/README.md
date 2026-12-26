# v0.21 R2 manufacturing files

[Gerber.zip](Gerber.zip) is the original archive exported from EasyEDA Standard 6.5.61 on 26 December 2026. R2 replaces the locally plotted archive in the [first v0.21 package](https://github.com/denjhang/Gigatron-Dev/releases/tag/memory-512k-v0.21). The electrical design, board outline, routing and silkscreen are unchanged.

## CAM review

- Check the 80.00 ? 56.98 mm board outline and both copper layers.
- `Drill_PTH_Through.DRL` covers all 204 plated positions. The 19 vias in `Drill_PTH_Through_Via.DRL` also appear in the full file. Avoid duplicating them if importing individual layers.
- Confirm that the fabricator interprets all 32 short G85 slots correctly. Check actual lead sizes and finished-hole tolerances for JP2 and U4. The native drill file specifies 0.701 mm for 28 JP2 holes and 0.712 mm for 20 U4 holes.
- The native ZIP includes documentation and mechanical layers. Use the GKO file for the board outline.

See the [CAM verification results](../verification/gerber.txt). The board remains an untested prototype.
