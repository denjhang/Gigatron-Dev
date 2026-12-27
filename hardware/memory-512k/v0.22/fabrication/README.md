# Fabrication notes for v0.22

[Gerber.zip](Gerber.zip) is the unmodified EasyEDA Standard export from 27 December 2026. The project title still says V0.2. Identify this revision by the **V0.22** legend and the 14-pin U6 footprint.

Use the GKO outline for the 80.00 × 56.98 mm board. The complete plated drill file covers 199 positions. Its 24 vias also appear in the separate via file. Count them once when importing layers manually.

Before ordering, check the fabricator's rendering of the 32 short G85 slots. Confirm finished-hole tolerances against the actual JP2 adapter pins and U4 socket tails. Nominal drill diameters are 0.701 mm for JP2 and 0.712 mm for U4. U6 has 14 holes with a nominal 1.000 mm drill.

[CAM verification](../verification/gerber.txt)
