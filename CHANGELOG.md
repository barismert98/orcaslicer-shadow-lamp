# Changelog

## 1.0.1 (2027-01-02)
### New for the box: a photo front
- The box can carry a photo on its front, lit from behind: **White Lithophane** in one white filament, or **Color (CMY + AMS)** in white, cyan, magenta and yellow. The tab shows the photo with the lamp off and on, plans its plates, and the assembly guide has steps for it. Nobody has printed a photo front yet; how bright it looks, and its colors, are our estimates.
- A color photo's plate keeps room for OrcaSlicer's prime tower. A photo that leaves no room for it is refused, with the sizes that matter.

### Fixed
- Filaments you add in Prepare now show up when you come back to the tab. Before, the tab had to be opened again. It also notices another printer or nozzle and works the lamp out again.
- In a window that is narrow for its height, the wall no longer covers the settings. A very narrow window no longer cuts off step 5.
- A button that is off now looks off, and the bar at the bottom says why Add is.
- The assembly guide's Close button can be read in a dark OrcaSlicer, and stays in sight while you scroll.
- If a picture cannot be opened, the notes about the one still on screen stay. Deleting a saved lamp no longer answers "Saved".
- The assembly guide's text no longer shows above its buttons while you scroll.
- A filament's name gets the free width of its row. Before, it was cut off although there was room.
- With a rectangular lit area, the size line under the shadow spans that rectangle and gives its width. Before, it was centered on the lamp, and under an upright picture it gave the height.
- For the box, "Show me" rings the added bars where they cross the light. Before, most rings sat beside the bars, inside the picture's own shadow.
- The test lamp's note calls the "On the wall" view by the name on its button.

## 1.0.0 (2026-12-27)
### New: a rectangular box
- A fifth shape: four flat walls stand in the groove of a back panel around one tiny LED, and throw a rectangular shadow 50, 70 or 100 cm long. **New, not yet printed.** Nobody has checked yet whether the 1 mm walls stand firmly in the groove, whether the handle holds the LED, or how the light looks on a wall.
- The box follows your picture's proportions, up to about three times as long as wide. If you type sizes that cut off 5 percent or more of the picture, the tab says how much is lost, and offers to fit the box again where that helps.
- An LED shade, on by default, to hide the LED from people in front of the lamp.
- The box's light is a small soldering job: an LED, a resistor and a USB cable. The tab lists what to buy. The assembly guide has the circuit, what the printed parts ask of the wires, the rules that keep it safe, and a test before the handle is glued into the box. It does not teach soldering, and nobody has built the circuit with this box yet. If you have never soldered, the folding lamps need none.
- Checks for the box: what floats and how it is held, thin lines that would snap, with a button that thickens them, details too fine to print, and parts of the picture that are cut off, hidden by the box, or without enough light or shadow. "Show me" marks the spot, and goes to the wall view when the spot is on no printed part.
- The parts are added one plate at a time. The tab says which plate is next, and warns when parts landed on top of others.

### Better for every shape
- If an add could take anything of your project away, the tab says so before it sends anything, and what to choose if OrcaSlicer asks. That includes changes to parts the tab added earlier, and a project that OrcaSlicer does not describe. It looks again when the parts are built: if the project changed meanwhile, nothing is sent and the tab asks again.
- Details too fine to print, dark lines that disappear and narrow light gaps that close, are reported and can be shown on the wall when they are long enough to be missed. Before, they were lost without a word, and the check said that there was no thin line.
- An answer from Auto setup or the assembly guide that belongs to an earlier picture or setting is no longer applied. Before, Auto setup could change the lamp of a picture you had just opened.
- A lamp whose size cannot be built is no longer saved with the last size that worked.
- A picture with little contrast gets a hint in step 1, and errors about a picture name the controls that help.
- Each add writes its own file, so a second add cannot replace one that OrcaSlicer is still asking about.
- What to buy for the folding shapes now includes the glue that two of their steps need, and their guide has the list too.
- The folding shapes themselves are unchanged: they gave the same result as 0.16.1 in the 88 lamps we compared.

## 0.16.1 (built 2026-12-25, installed 2026-12-26)
- When no place keeps the whole picture lit, the lamp goes where the least is lost. Before, it could jump to the picture's corner, and Auto setup listed that as a result. Now the check and Auto setup both say how much stays outside the light.
- Add to plate builds the width the box shows, to the tenth. While the box holds a width that cannot be built, the page says why and Add to plate is off. Before, it built the last good width.
- Opening a saved lamp or another picture clears the shape tiles. Before, they kept the first picture's drawings, scores and "best" mark.
- "Added to the plate" now means this lamp's own parts are there. Another model added meanwhile no longer counts, and when OrcaSlicer does not list its objects the page asks you to look instead of claiming success.
- "Fits your printer" now covers the base and the cap too, not only the strip. The page names the part that is too big, and shapes that do not fit are not offered.

## 0.16.0 (built 2026-12-24, installed 2026-12-25)
- "Your picture", "Difference" and the wall while you drag it draw smooth edges. Before, they were drawn cell by cell and outlines had steps at full size.
- Every shape tile shows your picture on the wall with its fit, filled in by itself after each change; the best one is marked. The "Show all four on the wall" button is gone.
- A bar at the bottom always shows whether the lamp is ready to print, with Assembly guide and Add to plate. The state is a button that jumps to what needs a look.
- New check: the lamp's body covering part of the picture's outline, such as a letter in the middle of a word. "Move the lamp aside" puts it where it hides the least while the picture stays lit.
- Auto setup makes that move by itself and no longer undoes it.
- In a narrow window a jump to a step no longer lands behind the wall.
- The printed guide has margins and keeps each drawing and table on one page. Before, it ran to the paper's edge and split the table of numbers.

## 0.15.0 (built 2026-12-24, not installed)
- The tab is rebuilt around one large wall. The wall stays in sight on every step, shows the simulated light, and carries the fit, the shadow's width and how dark the room must be. An example lamp lights it before any picture is loaded.
- Picture step: drop, paste, choose, or start from seven samples shown as drawings. A picture on a dark background is turned around by itself, with a note. A photo is recognized, the page says that a lamp shows only its dark and light areas, and it shows which pictures work.
- A split handle on the wall compares the picture with the light. Drag the wall to move the lamp; its place is given in words.
- The lamp stays close to the picture's subject: cutting off part of the picture now costs more than a darker spot for the lamp gains.
- Small plates: a strip too long for the bed is cut between two panels and spread over as many plates as it needs. Before, the page only warned.
- Print step: a drawing of the plate, the filament's color with a warning when it is too pale, what happens next, and what else to buy.
- Assembly guide: a drawing for every step, from folding to switching on, with the folds marked. It prints or saves as PDF as before.
- Checks speak in plain words, singular where there is one, and say so when nothing floats. A small picture and a lamp on a light part now count there too: before, the step could say that nothing needed a look while a warning stood in step 1.
- Add to plate tells the truth: the page says "Added to the plate" only once the new parts are there. With other parts on the plate it explains OrcaSlicer's own question first and what to choose: Open as project, so the lamp has the plate to itself. If the lamp lands on top of parts that were there before, the page warns instead of claiming success. Before, it said "Added" even when that question was canceled.
- Auto setup keeps your setting unless the fit rises by at least 1 point. Before, it could list "from 70% to 70%" as a gain.

## 0.14.2 (built 2026-12-24, not installed)
- A dark piece at a panel's corner no longer comes off the printed strip. Its holding bar could land past the panel's inner face, where the corner bevel cuts it away: at the strip's closing corner the piece fell off, at a hinge corner it hung only on the one-layer hinge. The built-in test lamp, as the page draws it, had two such line ends. Each panel's picture is now cut to the panel's true face before it is joined, and every bar starts inside it.
- A sliver at a panel's edge that no bar can reach is left out and counted with the faint pieces.
- Floating parts now says how many pieces would still come off the printed strip (loose, or held only by the hinge), with Show; Add to plate warns about them too. Nothing of 1 mm³ or more goes on the plate unreported.
- The fit score rises a little for pictures with dark areas at the panel corners (the test lamp on the page: 59 to 63 percent): the preview no longer draws the shadow of material the bevel cuts away.

## 0.14.1 (built 2026-12-22, not installed)
- The test lamp keeps the lamp at the middle of its picture, as its pattern is drawn. Before, the page sent no lamp position, so the build moved the lamp to the darkest spot, about 100 mm off the middle (to -72, -69 mm), and a printed test lamp would not have shown what the page describes. Now it loads pinned at 0, 0 and stays there through size and unit changes, Add to plate, the guide and a saved lamp made from it. Auto setup and Find a dark spot are off for it, with a one-line reason. Dragging still moves it; the page then says it is no longer the standard test lamp.

## 0.14.0 (built 2026-12-22, not installed)
- Auto setup: tries the lamp's position, the light's distance and the shapes, keeps what raises the fit, applies the checks' fixes, and lists every change with its reason and numbers. Shadow width and kit window stay yours.
- Assembly guide: the numbers, the settings used, the hole sizes and the strip at true size, printable or saved as PDF from the page.
- Saved lamps: save a lamp with a name, reopen or delete it later (up to 12, kept in the plugin's own folder).
- Six new samples (cat, tree, moon, bird, house, rocket); each fits at 85 percent or more in our simulation.
- Test lamp: a built-in picture of lines, arcs, an edge and dots of known widths. Print it to see what your printer, light and wall resolve against the Wall view.
- The 3MF now asks for 100% infill on every part and Arachne walls on the panels.

## 0.13.0 (built 2026-12-22, not installed)
- Four lamp shapes, each one flat folding strip: square, hexagon, octagon and round (24 narrow panels). "Compare the shapes" shows each one's fit for the current picture and whether it fits the printer's bed.
- Panels are 2 mm thick, and every opening leans along the light's rays, so the thicker wall shades none of its own openings.
- Bars are one nozzle line wide by default; the fix offers two-line bars. The thin-line check leaves bars out.
- A framed lamp: the lit area can follow the picture's rectangle instead of a circle.
- Panel 1 keeps its alignment hole; the other panels' number holes are gone. On the round lamp's narrow panels IN, UP and DOWN take turns.

## 0.12.0 (built 2026-12-22, not installed)
Cleanup after an audit (reasons in DECISIONS.md, 2026-12-22):
- Removed the upright tube (supports looked bad in print), the rolled tube (never printed; same simulated picture as the octagon), the single-LED cap (needs soldering), the 12 mm kit window (worst simulated fit) and the 45 mm light height. The octagon folding strip is the one shape.
- The light now sits 60 mm from the wall by default (30 mm stays a choice): better simulated fit and about 15 times more of the light at the circle's edge.
- The preview no longer builds the solids, so it answers sooner.

New:
- SVG pictures next to PNG and JPG, drawn at full resolution, with a note on what will not show.
- A fit score with a Picture and a Difference view, and the picture's edge length with one line of advice. Bands come from our own probe (`tests/probe_fit.py`). Labeled as our simulation: no wall test yet.
- A checks panel: floating parts and bars, thin lines against two nozzle lines (nozzle from the printer profile), faint pieces. Each can be shown on the flat panels and on the wall, and each has a one-click fix (wider bars, thicken, leave out).
- Any shadow width in cm or inches between limits that come from the lamp's geometry, with the 35/50/65 cm presets, the reach and the light at the edge.
- Drag the picture under the lamp.
- The page is five steps: picture, place and size, lamp, check, print.
- The family logo (the cat) as the tab icon.

## 0.11.0 (built 2026-12-02, installed)
- The page has a Light height choice: 30 mm (as before), 45 or 60 mm from the wall. A higher light lights the circle far more evenly (at 60 mm the edge of a 50 cm circle gets about 15 times more of the light than at 30 mm, relative to the middle) and dims the middle; the walls grow by the same amount and cast the same shadow. The caps do not change.

## 0.10.1 (built 2026-12-01)
- The kit cap's three ribs stand 0.3 mm clear of the kit instead of 0.05 mm. The owner's printed 0.10.0 cap squeezed the kit hard: printed holes come out a little small, so the old fit became a press fit.

## 0.10.0 (built 2026-12-01, approved for install)
- A cap for Bambu's LED Lamp Kit 001, now the default light. The kit drops in from the room side, lit face toward the wall, and rests on a ledge behind a round window of 5, 8 or 12 mm (8 by default). Three ribs hold it (kits 8 to 18 mm thick), its cable leaves through a slot at the bottom, and the cap prints as it sits, without supports.
- The page has a Light choice (Bambu LED kit / Single LED) and, for the kit, the window size. The parts list and the assembly steps follow the light; the preview's blur follows the window.
- The single LED keeps its old cap and stays the sharper, brighter choice.
- The page, the README and the package description say the picture is 35 to 65 cm across (they still said about 50 cm).
- Tests for the base and the cap: keyholes, bottom notch, groove rim, LED and board pockets, the wires' way out, the cap's print pose.
- An in-app scenario (`tests/inapp/shadow-lamp.json`) for the factory's check: tab, sample, preview, Add to plate, slice.
- No change in what the plugin builds.

## 0.9.0 (installed 2026-11-23)
- The folding and rolled strips also say UP (beside IN or OUT, in the top band) and DOWN (small, in the foot strip that sits in the base's groove). DOWN keeps clear of the octagon's number holes and the cylinder's notch.

## 0.8.0 (installed 2026-11-23, replaced by 0.9.0)
- The octagon's hinges are one layer (0.2 mm) instead of two, so they fold more easily.
- The folding strips say which side goes where: IN on every octagon panel, OUT three times along the rolled strip. The letters are engraved 0.4 mm into the top band, whose shadow falls outside the lit circle.

## 0.7.0 (installed 2026-11-23, replaced by 0.8.0)
- The octagon prints as one strip: the eight panels lie on their outer faces, joined by thin hinges (0.4 mm), across the plate's diagonal. Fold it inward at each hinge and the beveled edges meet, so the corners line up by themselves. Three parts instead of ten.
- A hinge only spans heights where both panels have material at the edge, so it never bridges a hole.

## 0.6.0 (installed 2026-11-23, replaced by 0.7.0)
- The upright tube is back as a third choice, **Cylinder, upright**, for anyone who would rather not roll the strip. It prints standing with tree supports (turned on for it only) and uses the slim base and cap.
- The rolled strip is now **Cylinder, rolled** and stays the default.

## 0.5.0 (installed 2026-11-23, replaced by 0.6.0)
- The cylinder prints flat: one pierced strip, no supports, laid across the plate's diagonal (it is about 257 mm long). Roll it into a tube, the plate side inward, and press the tab at one end into the slot at the other; the grooves in the base and the cap keep it round.
- The strip's ends meet on the picture's darkest line, inside a solid seam, so the joint adds no line of its own. The dovetail sits in the top band, whose shadow falls outside the lit circle.
- Slimmer base and cap: 86 mm across for the cylinder (was 95), the base 2.4 mm thick (was 3), with a beveled room-side edge.

## 0.4.0 (installed 2026-11-23, replaced by 0.5.0)
- Wall size: the lit circle can be 35, 50 or 65 cm across (50 by default). A smaller circle is brighter and sharper; a larger one fades more at its edge.

## 0.3.0 (installed 2026-11-23, replaced by 0.4.0)
- New default shape: a cylinder. One pierced tube around the LED, printed upright in one piece; the 3MF turns tree supports on for the tube only. Three parts: base, cap, tube.
- The octagon of eight flat panels stays as an option (Lamp shape: Cylinder / Octagon).
- On the cylinder only one bar joins the tube's foot to its top, so a light-background picture shows one radial line instead of eight.

## 0.2.0 (installed 2026-11-23, replaced by 0.3.0)
- New design: the LED sits 3 cm from the wall inside a cage of eight upright panels; the picture lands on the wall in a lit circle about 50 cm across. Ten parts on one plate: base, cap, panels 1-8.
- The cap holds the LED and the USB-C board; the cable hangs in front of the lamp and casts no shadow.
- Floating parts are held by vertical bars that show as thin radial lines.

## 0.1.0 (installed, replaced by 0.2.0)
- One picture becomes a wall shadow lamp: a conical shadow panel, an LED box and an LED cap, added to the plate in one click.
- Transparent PNGs use their subject as the shadow; other pictures use a darkness cutoff (automatic or manual) with Invert.
- Floating dark parts are bridged automatically; specks and pinholes too small to show are removed.
- The box goes on the darkest part of the picture automatically and can be moved; the pillars are placed where their wedges hide best.
- A simulated wall preview shows the shadow, the box's dark disc, the pillar wedges and the light falloff.
- A parts list and assembly steps on the page.
- 2026-11-21: project created by the factory.
