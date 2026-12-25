# v0.21 manufacturing plots

The local plotter generated Gerber.zip directly from the saved v0.21 EasyEDA Standard PCB. The editor download could not be retrieved. No previous Gerber files were reused.

The archive contains two copper layers, two solder masks, two paste layers, two silkscreens, one closed outline and a single plated drill file including vias. All coordinates are in mm. The 32 header contacts use the library's short G85 slots. If a fabricator reports slot errors, review the drill file with them before production.

Check the [plot verification results](../verification/gerber.txt) and the manufacturer's CAM preview. Confirm the 28 JP2 holes at 0.700 mm and the 20 U4 holes at 0.711 mm against the actual leads and finished-hole tolerance. The design has not been tested on hardware.
