### What it does

Shadow Lamp cuts your design into folding panels that surround an LED. The openings follow the light rays to project a larger image onto the wall. The plugin builds the base, cap, and panels and provides an assembly guide for your design.

Pick **Box** to build a rectangular lamp instead: four separate walls stand in a grooved back panel around one small LED.

### Quick Start

1. Open a PNG, JPG, or SVG. Start with a bold silhouette on a light background. Dark areas become shadow.
2. Set the shadow width. Drag the picture to position it or try **Auto setup**.
3. Compare shapes in **On the wall**. Switch to **Difference** to spot details that disappear.
4. Review thin lines and disconnected pieces. Apply the suggested fixes and check the updated preview.
5. Pick a filament, select **Add to plate**, and slice the parts. Open **Assembly guide** for folding and mounting instructions.

See [How to Use](docs/HOW_TO_USE.md) for a step-by-step guide, settings reference, and troubleshooting.

### Settings and modes

- **Shape** — Square, hexagon, octagon, round, or box. Check how the panels fit your bed.
- **Box** — Set the inside width and height (60 to 200 mm), the depth (40 to 100 mm), and a shadow 50, 70, or 100 cm long. The LED baffle is optional. Large boxes take several plates; add and print them one at a time. Auto setup and the fit score cover the folding shapes only.
- **Light** — Choose 30 or 60 mm from the wall. The 5 mm window gives a sharper, dimmer image than the 8 mm window.
- **Test lamp** — Print a pattern of lines, arcs, and dots to see what your setup can resolve.

### Requirements and limitations

Use OrcaSlicer 2.5.0 or later and Windows for one-click plate loading. The folding design uses Bambu Lab LED Lamp Kit 001, a 5 V supply, and two mounting screws. The box uses one bare 0603 or 0805 chip LED with a matching resistor or driver on a low-voltage supply, and two mounting screws.

The preview and fit score are simulations. Real-wall performance is unverified. Try the test lamp before committing to fine detail.

### License

GPL-3.0-or-later.
