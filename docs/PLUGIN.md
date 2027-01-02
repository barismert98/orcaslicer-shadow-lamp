# Shadow Lamp

Turn a picture into a wall lamp: a small printed lamp that throws your picture onto the wall as a large shadow.
Pick a picture and one of five shapes, see the shadow before you print, and send the parts to the plate.

### How to install
On [Shadow Lamp's Orca Cloud page](https://cloud.orcaslicer.com/app/plugins/shared-plugins/30ea1633-52bd-438b-82a2-9fc95b628760), press **Subscribe**, sign in to OrcaSlicer 2.5.0 or later with the same account, then activate the plugin on the Plugins tab. The **Shadow Lamp** tab then appears.

### Your first lamp: the octagon
Start with the octagon. It is the shape the tab opens with, and the only one with a print on record (see "What has been printed").
1. Get the light: Bambu Lab's LED Lamp Kit 001, a 5 V USB charger, two screws and a little superglue. Nothing has to be wired.
2. Open the Shadow Lamp tab and click the **Cat** sample, or choose, drop or paste your own picture. Best is one dark, bold shape on a plain, light background: dark parts become shadow.
3. Set how wide the shadow should be, and leave **Octagon** chosen in step 3. **Auto setup** tries lamp positions, light distances and shapes and keeps the best fit, so it may pick another shape. Click Octagon to go back.
4. Look at **Check**. It names floating pieces, thin lines, and parts of the picture that would be lost. **Show me** marks the spot, and where a setting helps there is a button for it.
5. Load black, opaque filament and press **Add to plate**. If other things are open in OrcaSlicer, the tab first says what will happen to them (see below). Slice and print: no supports, no brim.
6. Open the **Assembly guide** and follow its six drawings: fold the strip, screw the base to the wall, stand the ring in its groove with a drop of glue at its open corner, drop the kit into the cap, press the cap on. It can be printed or saved as PDF.

### If something is already open in OrcaSlicer
Save your project first if you want to keep it. Whenever something could be lost, the tab says so before it sends anything: when objects are on the plate, the lamp's own earlier parts included, when the project has unsaved changes, and when OrcaSlicer does not say. It looks once more when the parts are built: if the project has changed by then, nothing is sent and the tab asks again. OrcaSlicer may then ask how to open the file:
- **Open as project** closes what is open and shows the lamp alone. If there are unsaved changes, OrcaSlicer may first ask whether to save them.
- **Import geometry only** keeps what is open. The lamp needs a plate of its own, so before you add it, select an empty plate in Prepare; add one if there is none.
- An OrcaSlicer set to open every 3MF as a project closes what is open without this question, and unsaved changes can be lost.

### What to buy
**For the square, hexagon, octagon and round lamps**
- Bambu Lab LED Lamp Kit 001: the round light, 59 mm across, with its cable
- A 5 V USB charger
- Two screws with heads 5 to 7.5 mm wide
- Superglue: a drop for the ring's open corner, and for a strip that is printed in pieces

**For the box**
- One pre-wired 0805 chip LED: warm white, 3 V, 20 mA, with a wide beam (120 degrees or more), no lens and no built-in resistor. Its two leads are insulated, the plus lead is marked (usually red), and they are at most 0.8 mm thick each, insulation included, and at least 30 cm long. Shops for model railways and dollhouses sell such LEDs.
- One 150 ohm resistor, 1/4 W
- One USB power cable with a USB-A plug and just two wires inside, red and black
- A 5 V USB charger with a USB-A socket
- Solder, and heat-shrink tube to cover every joint
- Strong tape and superglue
- Two screws for a 4 mm hole, with heads up to 8 mm wide

A large or deep box needs longer LED leads. Step 5 of the tab says how long yours must be.

### The light of the box
The box's light is a small soldering job, and the assembly guide does not teach soldering. Never soldered? Ask someone who has, or print one of the folding lamps, which need none. Nobody has built the light's circuit with this box yet.

These are the steps of the assembly guide that have to do with the light, in the same words; the guide has a drawing for each and gives the lead length of your box as a number. Before them, in step 3, the LED is glued to its handle and its leads go through the back panel.

**Step 4: Wire the light, cable unplugged**

**Is this for you?**
- A small soldering job: three joints. This guide does not teach soldering.
- Never soldered? Ask someone who has, or print one of the folding lamps, which need none.

**The circuit**
- USB red to the 150 ohm resistor, the resistor to the LED's plus lead; the LED's minus lead to USB black.

**What the printed parts ask for**
- The back panel has one 2 mm hole for both leads. They go through it in step 3, before you solder, because no joint fits through.
- Leads of the length that step 5 of the tab shows reach from the LED to well below this box. The resistor and every joint go there, below the box: the channel behind it has room for the leads only.
- The LED sits under the tip of the handle's hook, its lit face toward the back panel. Step 3 gives its height.

**To keep it safe**
- Use 5 V USB power only, and never connect the LED without the resistor.
- The cable is unplugged whenever you touch anything. It stays out until the test in step 5.
- Every joint is soldered and covered, with no bare metal left.
- The red side and the black side are joined at different places along the cable, so that they cannot touch.
- Keep hot tools away from the printed parts, which melt easily.

**Step 5: Test the light, then unplug**
- The cable is still out. Look first: every joint covered, no bare metal, nothing loose.
- Plug the cable into the 5 V USB charger and see whether the LED lights. Touch nothing while the cable is in, and pull the plug at once if anything smells.
- Whether the LED lights or stays dark: unplug the cable now, before you touch anything else.
- Did something smell, or does anything feel warm, even if the LED lit? Do not go on, and plug nothing in, until you have found the cause and put it right. Look for bare metal that touches, and for a wrong or missing resistor. Then begin this step again from the top.
- Did the LED stay dark? Check the charger with another device, that the plus lead goes to the resistor and the minus lead to USB black, that the resistor is 150 ohm, and that every joint holds. Put right what is wrong, then begin this step again from the top.
- All of that is right and it is still dark? The LED is probably broken. Go back to step 3 with a new one; print the handle again if the old LED does not come off.
- Go on only after a test in which the LED lit and nothing smelled or got warm, and with the cable out. Press the stem all the way into its socket, check the LED's height from step 3 once more, and glue the stem.
- Lay both leads in the channel in the rear face, down to the lower edge, and tape them there. Every joint stays below the box. Coil the cable loosely and tape the coil to the lower edge of the back panel, so that it never hangs from the thin leads. It stays unplugged until the last step.

**The last two steps: hang the box, then light it**
- The cable is still unplugged. Hold the coil, take it off the box, and tape the cable to the wall below the box with two strips over its jacket. The thin wires above them hang loose, so the cable's weight never pulls on the joints.
- Plug the cable into the charger, turn the room light off and look: the picture's lines should meet at the four corners.
- They do not meet: unplug the cable first, press the wall down into its groove, then plug in and look again.
- They meet: unplug the cable, then glue the four corners with small drops of superglue, so that no light leaks. When the glue is dry, plug the cable in: your lamp is ready.
- Later, too, unplug the cable before you touch a wire or take the lamp down.

### The folding shapes
- A base on the wall, a flat strip of 2 mm panels that folds into a ring, and a cap that holds the light. The openings lean along the light's rays.
- The shadow can be 19 to 144 cm wide, depending on shape and light distance. Type it in cm or inches.
- The lit area is a circle or your picture's rectangle.
- The light sits 60 mm from the wall, or 30 mm for a flatter lamp. The 5 mm window is sharper than the 8 mm one, with about 40 percent of the light.
- A strip that is too long for your printer is cut between two panels.

### The box
**New, not yet printed.** Nobody has checked yet whether the 1 mm walls stand firmly in the groove, whether the handle holds the LED, or how the light looks on a wall. Try how the printed parts fit before you glue anything.

- Four separate walls, a back panel and a handle that holds the LED in front of the box. The shadow is a rectangle, 50, 70 or 100 cm on its long side.
- Its sides follow your picture. At most 5 percent of it is cut off, unless it is more than about three times as long as wide. You can type your own sides: 60 to 200 mm wide and high, 40 to 100 mm deep. If your sides cut off 5 percent or more of the picture, the check says how much, and offers to fit the box again where a box can show all of it.
- **LED shade**, on by default: a 12 mm square on the room side of the LED, designed to hide the LED from people in front of the lamp without blocking light on its way to the wall. You see a small dark square in front of the box.
- The handle throws a shadow of its own: a dark wedge straight below the box. The tab says how wide it gets, but does not draw it.
- A box takes two plates on a 256 mm printer, three when it is large. Add one, slice and print it, save the project if you changed anything you want to keep, then add the next and choose **Open as project**: the new plate takes the printed one's place. To keep all plates in one project, add an empty plate in Prepare, click on it, and choose **Import geometry only**. The tab warns when parts land on others.
- Without a photo front, a photo print fits inside the box, on the back panel: 10 × 15 cm for an inside of 102 × 152 mm. Trim a 4 × 6 in print a little.
- Auto setup and the fit score are for the folding shapes only.

### A photo on the front of the box
Nobody has printed a photo front yet. How bright the photo looks, and its colors, are our estimates.

- Choose **Front panel** in step 3, then a photo. It is separate from the picture of the shadow.
- **White Lithophane** prints the photo in one white filament. **Color (CMY + AMS)** needs four filaments in the project: white, cyan, magenta and yellow. Add them in Prepare and come back to the tab; its lists update by themselves. Then choose a slot for each color.
- The front adds a collar, a bezel and the photo panel. Dark parts, the white back panel and the photo get separate plates, so a front needs more plates: usually five on a 256 mm printer.
- The color photo lies toward the front of its plate, because OrcaSlicer puts the prime tower at the back. Keep the tower on. If the two touch in Prepare, drag them apart before you slice.
- Set the first layer to 0.20 mm yourself. The other layers, 0.10 mm for white and 0.08 mm for color, are stored on the photo.
- The LED shade is left out with a front, and the back panel is printed in matte white.

### What has been printed
- **Octagon**: its folding strip was printed in an early version (0.7.0) and liked. The cap for the kit was printed once (0.10.0); it held the kit too tightly and has been widened since. The hinge, the walls and the light's distance have also changed since those prints.
- **Square, hexagon and round**: no print on record.
- **Box**: New, not yet printed. The same goes for its photo fronts.
- No Shadow Lamp has been measured on a real wall yet.

### What has been checked, and what is still an estimate
- Version 1.0.1 was tested with OrcaSlicer 2.5.5 on Windows, with a Bambu Lab X1 Carbon profile: folding lamps and boxes were added to the plate and sliced. The photo fronts were tested outside OrcaSlicer, by automatic tests and in a browser. Version 1.0.0 was tested with OrcaSlicer 2.5.3. The plugin uses only functions that OrcaSlicer 2.5.0 has, but was not run in other versions.
- The folding shapes gave the same result as version 0.16.1 in the 88 lamps we compared, and two pairs of lamps sliced the same inside OrcaSlicer.
- Every build is checked for loose pieces. The tab warns when one would come off, and does not send a box wall that is not one piece.
- The wall view and the fit score come from our own simulation. The **test lamp** in step 5 prints lines and dots of known widths, so you can compare your wall with the simulation. It is a folding lamp.

### Notes
- The shadow needs a dark room. The larger it is, the darker the room has to be.
- The lamp hides what is right behind it, so a picture with a plain or dark middle works best.
- Floating pieces are held by thin bars, which show as thin lines pointing away from the lamp.
- Made for a 0.4 mm nozzle. Thin lines are judged against your printer's own nozzle. Finer details are missing from the shadow: a dark line that would need a wall under 0.5 mm disappears, and a light gap as narrow closes. The check reports the longer ones and shows where. Its button "Thicken" is for another case: lines that do print, but are weak.
- Infill of 100 percent is stored on the parts, and Arachne walls on the panels, so your own presets stay as they are.
- Adding to the plate automatically is Windows only. Elsewhere, the tab shows the file to import.
- Installs numpy and manifold3d. OrcaSlicer asks once for permission to run a background thread, so the slicer stays usable while a lamp is built.
- Everything runs on your computer and nothing is uploaded. A picture is kept only when you save a lamp.
- Free and open source, GPL-3.0-or-later.
