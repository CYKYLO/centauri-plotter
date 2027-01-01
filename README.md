# Centauri Plotter: pen drawing on the Elegoo Centauri Carbon

[Česká verze](NAVOD.md)

A toolhead cover that holds a pen, a servo that lifts it, printer macros and an OrcaSlicer plugin. The pen can stay in the holder while you print. It draws text, images, photos and SVG files.

## Before you start

- **The printer must run [COSMOS](https://github.com/OpenCentauri/cosmos) (Klipper) from OpenCentauri.** It does not work with the original Elegoo firmware.
- The cover is for the Centauri Carbon 1 with the CANVAS unit. Do not use these files on another printer.
- **This is a hobby project tried on a single printer**, which has non-original motors. Most dimensions come from a computer model. Have the parts checked by someone qualified before you use them. You use them at your own risk.
- **In the front corners the model leaves only about 0.2 mm between the cover and the frame.** With the cover on, never home or print without `domu.cfg`.
- The cover has no part for the original front cover sensor. After power-up the printer reports "Front cover has fallen off!".

| Tried on one printer | Not tried |
|---|---|
| assembly of v4e, servo, cable inside the cover | pause, resume and cancel while drawing (simulation only) |
| homing with the cover on | colour changes |
| a 30 × 30 mm square and a short text | filament printing, cooling and cutting with this cover and a pen |
| | Parker refill insert, Arduino box |

The plugin is in Czech and English. File names, printer messages and the macro files are mostly Czech. `TUZKA_NAHORU` means pen up, `TUZKA_DOLU` pen down.

## What is where

| Folder | Content |
|---|---|
| `Tiskarna povely` | printer macros: `domu.cfg` (safe homing) and `tuzka.cfg` (servo) |
| `Arduino` | bench test sketch, Klipper firmware for the Uno, a box |
| `Orca plugin` | the Plotter plugin and its source files |
| `Kontrola po aktualizaci.command` | read-only printer check after an update |

**The printed holder parts are on MakerWorld only, as "Pen Plotter Cover for Elegoo Centauri Carbon 1".** It was submitted on 1 January 2027 and is waiting for MakerWorld's review; the link will be added here. The cover is a remix of [Elegoo Centauri Carbon 1 CANVAS Toolhead Cover](https://makerworld.com/en/models/3334469-elegoo-centauri-carbon-1-canvas-toolhead-cover) by Timmy, and its license does not allow the files anywhere else.

## Shopping list

| Item | Count |
|---|---|
| Arduino Uno (ATmega328P) and a USB cable | 1 |
| MG90S servo with its horn screw and 2 self-tapping screws (about 2 × 8 mm, 10 mm at most) | 1 |
| 5 V supply, at least 2 A, and an adapter with + and − screw terminals | 1 |
| 3-wire servo extension cable, long enough for the cable chain | 1 |
| electrolytic capacitor across + and − of the supply (usually 470 to 1000 µF, at least 10 V), recommended | 1 |
| M3 × 6 countersunk screw: 4 for the cover, 2 for the rail | 6 |
| M3 × 8 countersunk screw for the pen clamp plate, not longer | 2 |
| short M3 brass insert, 4.2 mm diameter, 3 mm long at most | 4 |
| screw for plastic, about 2.6 mm, 10 to 16 mm long, for the fan retainer (the original ones fit) | 2 |
| ballpoint pen spring, up to 4.8 mm diameter, about 25 mm long | 1 |
| pen or pencil, 7 to 8.6 mm diameter, **up to 80 mm long** | 1 |
| nylon (PA) filament, about 80 g | |

You reuse the original 5020 fan. You also need a soldering iron for the inserts and a thin Phillips screwdriver (shaft up to 4 mm, at least 7 cm long).

## 1. Printing

Print from the 3MF projects; they are set to 98.5 % nylon shrinkage. Change it for another material.

1. **Plate 1, test piece.** Try the servo, its screws and the connector in it. If they do not fit, do not print the cover.
2. **Plate 2, cover. Supports are off in the project and the cover needs them: turn them on or paint them.** They belong outside: under the rail plate, in front of the duct, between the servo blocks, in the pocket and the side groove, under the left end of the top bar and under the thin wall at the upper left. **There must be none inside the air duct.** The "Support blocker" part takes care of that, do not delete it.
3. **Plate 3, small parts.** No supports. Levers and rails come in three fits; you use one of each.

## 2. Wiring

Only wire with the supply unplugged and USB disconnected.

![Wiring](obrazky/zapojeni.png)

| From | To |
|---|---|
| servo signal (orange or yellow) | Arduino pin 9 |
| servo plus (red) | + terminal of the 5 V supply, **never the Arduino** |
| servo minus (brown or black) | Arduino GND next to pin 13 |
| − terminal of the supply | the other Arduino GND, next to 5V |
| capacitor | longer leg to +, striped side to − |

The servo connector also fits the wrong way round. The servo then does not move, so watch the colours.

## 3. Setting up the servo on the bench

Every servo is different. **The numbers in `tuzka.cfg` belong to one particular servo, so measure yours.**

1. In the Arduino IDE upload `Arduino/tuzka_servo/tuzka_servo.ino` and open the Serial Monitor at 115200. Then plug in the supply. The servo goes to its centre.
2. Hold the servo upright with the shaft at the bottom. Looking straight at the shaft, the lever must point horizontally to the left (`obrazky/packa_na_servu.png`). Press on the tightest lever that fits and screw it down. Fine-tune with `+` and `-`.
3. Type `s`. The lever must move **up**. If it goes down, flip the sign of `SMER` in the sketch, upload it and start again.
4. Type `h`. The sketch prints three numbers: `variable_stred`, `variable_smer` and `initial_angle`. **Write them down.**
5. Type `t`; the lever goes down and up three times. Finish with `v`, which leaves it horizontal.

## 4. Assembly

The printer is off and cold, the cover is off the head.

1. Melt in the inserts: 2 into the slider, 2 into the cover plate. They must sit flush or slightly below.
2. Slide the slider onto the rail **from the top**; the foot of the rail points down. Choose the tightest rail on which the slider still drops under its own weight.
3. Screw the rail to the plate with two M3 × 6. The heads must be fully below the surface and the slider must move freely.
4. Put the spring into the shaft in the slider and hook its top onto the peg.
5. Pull the servo cable through the pocket and the hole in its right wall. Lift the slider about 6 to 9 mm, insert the servo from the front with the lever horizontal, then release the slider. The lever pin must sit in the slider pocket.
6. Fix the servo from the left with the two self-tapping screws, only lightly: the lower one with the lever horizontal, the upper one with the lever down (`d`).
7. Disconnect the supply and USB. Push the fan from the back onto its two pegs and hold it with the retainer, two screws from the top. No screw goes through the fan itself.
8. Press the cable into the groove in the right side, back inside through the small window, up behind the fan and out through the roof. **It must not stick out of the side anywhere.**
9. Fit the cover **without force** and tighten four M3 × 6 screws crosswise. If it does not sit, find what is in the way. No cable may be pinched.
10. Insert the pen only after the first homing. It goes in from below and the clamp plate holds it. With the slider down, the tip should be about 4 mm **below** the nozzle.

**Then, with the printer off, move the head by hand along the whole edge with the door closed.** Check both front corners, the filament cutter position and the cables. If anything touches, do not run the motors.

## 5. Klipper on the Arduino

Replace the test sketch with the Klipper firmware. The servo must have no power.

- **Mac:** install `avrdude` (`brew install avrdude`) and in Terminal, in the project folder, run `bash "Arduino/klipper_uno/Nahrat do Arduina.command"`. Confirm with `ano` (yes).
- **Elsewhere:** `avrdude -c arduino -p atmega328p -P PORT -b 115200 -D -U flash:w:klipper_uno.hex:i`, with the port of your Arduino instead of `PORT`.

The firmware is built from [Kalico](https://github.com/KalicoCrew/kalico) commit `122c70c8c04bed1c97f316b76650bdfdc192b7ab`, the version in COSMOS `d7c8da0df1`. For another version build it again: get that source, copy `klipper_uno.config` into it as `.config`, then run `make olddefconfig` and `make`.

## 6. Macros on the printer

Only do this when the printer is idle and the servo supply is unplugged.

1. Back up `printer.cfg`.
2. Plug the Arduino into the printer's USB and find its path: `ls /dev/serial/by-id/`.
3. In `tuzka.cfg` edit the three places marked `ZMEN / CHANGE`: the path, `initial_angle`, and the pair `variable_stred` and `variable_smer`.
4. Upload `domu.cfg` and `tuzka.cfg` next to `printer.cfg`.
5. Add this to `printer.cfg`, below the other `[include ...]` lines and above the `SAVE_CONFIG` block, in this order:
   ```
   [include domu.cfg]
   [include tuzka.cfg]
   ```
6. Restart Klipper. Keep your fingers away and plug in the 5 V supply. **The servo jumps up at once.**
7. Raise the head well above the bed and run `TUZKA_TEST`. The servo goes down and up twice.

**First homing:** without a pen. Move the head to the middle by hand; it must not stand at the far left or right. Keep a hand on the power switch. The head must go to the front, 6 cm back, only then right, to the centre, to the front again, and finally Z.

If homing stops too early, look for friction or an obstacle first. The stall sensitivity (`driver_SGTHRS`) differs for every printer and motor, so none is given here.

## 7. Plugin

1. In OrcaSlicer open **File > Plugins**, install a local plugin, choose `Orca plugin/centauri_plotter_any.py` and activate it. Tried in Orca 2.5.5.
2. Allow it to write to the Downloads folder. A **Plotter** tab appears at the top.
3. Enter the printer address shown on the printer's screen.

The tip position is preset from the model: 22.4 mm to the left and 32.8 mm in front of the nozzle. Drawing happens with the nozzle 2 mm above the paper. The pen reaches an area of about 233 × 223 mm.

## 8. First drawing

1. Lay the paper flat where the preview shows it. The head must not stand at the edge.
2. Choose **Test** (a 30 × 30 mm square) and send it to the printer.
3. Confirm on the printer's screen that the paper is in place. The printer homes and draws right away. **Stay with it.**
4. Measure where the square landed and enter the difference in the plugin's test correction section.

The servo lowers the pen at the start and lifts it at the end. Between lines the Z axis does the lifting.

## Watch out

- **Without power or signal the spring pushes the pen about 4 mm below the nozzle.** Before you switch off the printer, the servo or the Arduino, take the pen out or raise the head.
- While printing filament the pen may stay in the holder only when it is lifted. Take it out when printing objects one after another ("by object"). This is not tried on a printer, so stay with the first print.
- Do not unplug the Arduino while drawing.
- File names must start with `plotter_`; that is how the printer recognises a drawing. Do not rename them.
- **After every update** of the printer or Orca run `python3 "Kontrola po aktualizaci.command"` in the project folder before homing. It changes nothing on the printer and only saves a backup of `printer.cfg` next to itself. Do not share that backup; it belongs to your printer only.

## Removing it

Take the cover off. Delete the two added `[include ...]` lines from `printer.cfg` and restart Klipper.

## License and sources

Author: Automatic Centauri Plotter.

This folder is under [GPL-3.0](LICENSE). The printed cover is not part of it and has its own license on MakerWorld.

- The cover is a remix of a model by Timmy (MakerWorld, Standard Digital File License – Community Use).
- The simplified outlines of the head and frame in the plugin's simulation follow the [OpenCentauri CAD](https://github.com/OpenCentauri/cad) (GPL-3.0).
- The firmware is Kalico (GPL-3.0); the macros build on COSMOS (GPL-3.0).
