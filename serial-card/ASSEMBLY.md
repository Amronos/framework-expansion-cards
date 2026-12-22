# Assembly

## Order the board

1. Open `hardware/serial-card.kicad_pro` in KiCad. Export the Gerbers, drill files and component placement file from the PCB, and the BOM from the schematic. Include the `LCSC Part #` field in the BOM.
2. Upload the zipped Gerbers and drill files to JLCPCB. Set 2 layers and 0.8 mm thickness.
3. Turn on PCB assembly for the top side, with the Economic type. If JLCPCB rejects a part for Economic, use Standard, which costs more.
4. Upload the BOM and placement file. Leave H1, H2 and J4 unplaced, because they are only holes.
5. In the placement preview, set U1's rotation to 90°. KiCad exports 180°, but JLCPCB's library rotates this part differently.
6. Check that pin 1 of U1 and U2 matches the board, that J1 points off the board, and that J2 and J3 open toward the opposite edge.

## Print the case

Print `enclosure/base.stl` with its flat outer face down and `enclosure/lid.stl` with its flat face down. The lid is 0.8 mm thick, so use a 0.2 mm layer or finer.

The rails and latch pockets follow Framework's [ExpansionCard.scad](https://github.com/FrameworkComputer/ExpansionCards), licensed under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). The rest of the case is changed to fit this board.

## Flash the firmware

Do this before closing the case. You need [PlatformIO](https://platformio.org).

1. Push a short wire through both BOOT holes to join them. Keep it clear of other parts.
2. Plug the card in. It starts in its USB bootloader.
3. Remove the wire.
4. Run `pio run -t upload` in `firmware/`.
5. Unplug the card and plug it in again.

Later updates don't need the wire. Send `b` to the card's serial port to start the bootloader, then upload.

## Close the case

1. Lower the board into the base with its USB plug in the slot.
2. Fit the lid.
3. Drive the two screws through the lid and board into the base. Stop when the lid is snug, because the plastic threads strip easily.

The lid's window sits over the BOOT holes, so you can still reach them.

## Test

Connect an I2C sensor to the Qwiic connector, then open the card's serial port with `pio device monitor`. Every second, the card prints the I2C addresses it finds:

```
0 found
0x76 1 found
```

This firmware doesn't use the 7-pin socket yet.

Both ports supply 3.3 V only. Don't connect a sensor that drives its signals at 5 V. Keep the total draw under about 150 mA, because the regulator overheats above that.
