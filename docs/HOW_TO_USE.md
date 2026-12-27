# How to Use Shadow Lamp — v1.0.0

## What You Need

Use OrcaSlicer 2.5.0+, a printer with a 0.4 mm nozzle, opaque black filament, two mounting screws, glue, and a PNG, JPG, SVG, or built-in sample.

- **Folding lamps** use a Bambu Lab LED Lamp Kit 001 and a 5 V USB supply.
- **Box** uses a single bare 0603 or 0805 chip LED, thin insulated leads, and a low-voltage supply with a resistor or driver matched to the LED.

## Install from OrcaCloud or GitHub Release

- **OrcaCloud** — Find Shadow Lamp in the [plugin hub](https://cloud.orcaslicer.com/app/plugins/plugin-hub), press **Subscribe**, sign in to OrcaSlicer with the same account, and activate it on the **Plugins** tab.
- **GitHub** — Download the 1.0.0 `.whl` file from [Releases](https://github.com/barismert98/orcaslicer-shadow-lamp/releases). Use OrcaSlicer's **Plugins** menu to install the local file, then activate Shadow Lamp.

## Step-by-Step Quick Start

1. Open **Shadow Lamp**. Select **Cat** or **Choose a picture**. A bold dark silhouette on a light background works best. Dark areas cast shadows.
2. For a folding lamp, leave **Octagon** selected, set **Shadow width on the wall**, and drag the picture under the lamp in **On the wall**. For a box, select **Rectangular box** and set **Shadow long side (cm)**.
3. Review **Check**. Look for loose pieces, weak lines, and lost detail. Use **Show me** where available, apply a suggested fix, and review the new preview.
4. Save your current project and select **Filament**. For folding lamps, press **Add to plate**. For a box, choose **Plate to add** and press the numbered button, for example **Add plate 1 of 2**. Outside Windows, use **File** > **Import** to load the file shown in the tab.
5. Slice and print the parts flat without supports or a brim. Repeat for every listed plate. **Open as project** replaces the current project. To keep earlier plates, select a new empty plate in Prepare first and choose **Import geometry only**.
6. Open **Assembly guide** for drawings and measurements specific to your lamp. Use **Print or save as PDF** to keep a copy.

### Assemble a folding lamp

Join any split strips as shown. Fold the panels into a ring, screw the base to the wall, seat the ring in its groove, and glue the open corner. Fit the light kit into the cap and press the cap onto the ring.

### Assemble a box

Test the LED before fixing it in place. Disconnect power for assembly. Dry-fit the L-shaped LED handle in the grooved back panel. The LED faces the wall from under the hook. Check its height against the guide and route the leads through the hole and down the rear channel. If selected, glue the baffle behind the LED on the room side.

Stand the four separate walls in the groove with **OUT** facing outward. Viewed from the room, the dots mark bottom (1), right (2), top (3), and left (4). Check the projected corners before gluing. Disconnect power again before adjusting or gluing the parts.

## Controls, Modes & Options

| Control | What it changes |
| --- | --- |
| **What counts as dark** | Adjust the cutoff or choose **Auto**. **Swap light and shadow** reverses the image. |
| **Square**, **Hexagon**, **Octagon**, **Round** | Fold 4, 6, 8, or 24 panels. Set shadow width in **cm** or **in**. **Auto setup** compares all four shapes, positions, and light distances. It may change your shape. |
| **Edge of the light** | Choose **Circle** or **Picture's rectangle**. |
| **Light distance from the wall** | **60 mm** gives more even light. **30 mm** makes a flatter lamp. |
| **Window in front of the LED** | **8 mm** is brighter. **5 mm** gives sharper edges with about 40% of the light. |
| **Rectangular box** | Set **Inside width (mm)** and **Inside height (mm)** from 60 to 200, **Depth (mm)** from 40 to 100, and the shadow's long side to 50, 70, or 100 cm. LED distance follows automatically. **Add LED baffle** reduces glare and starts off. |
| Preview | Compare **Your picture** and **Difference** for folding lamps. Use **Parts** to inspect box walls. Both offer **On the wall**. |
| **Saved lamps** | **Save this lamp** keeps a local copy. Use **Open** or **Delete** to manage it. |
| **Test lamp** | Print a folding reference pattern to check fine detail. In box mode the pattern acts as an ordinary picture. |

## Safety & Limitations

Never connect a bare LED directly to USB power. Disconnect power before touching wiring. Get help if you are unsure how to match the driver or resistor.

The wall preview is a simulation. Only folding shapes have a fit score and **Auto setup**. The box has no recorded physical print, and projection accuracy has yet to be measured on a wall.

## Troubleshooting

- **Small details disappear.** Simplify the artwork or enlarge thin features. A thickening suggestion helps weak printable lines. It cannot restore missing detail.
- **A wall has disconnected pieces.** Join isolated shapes in the artwork and reload it. The plugin blocks a box wall that would come apart.
- **The lamp hides the subject.** For folding shapes, drag the picture until a plain or dark area sits behind the lamp.
- **Box corners do not line up.** Disconnect power, check the dot order and outward faces, and seat each wall fully before retesting.

## License

[GPL-3.0-or-later](../LICENSE).

## Screenshots

![Shadow Lamp tab (folding lamp)](images/tab.png)

![Box shape mode](images/tab-box.png)

![Octagon cat shadow lamp sliced](images/pair-1-octagon-cat-sliced.png)
