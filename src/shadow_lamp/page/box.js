// The rectangular box: its fields, its answers and its plates. It shares the page's state, picture and job queue (page.js),
// which calls wireBox() once those exist; nothing here runs before that.
var BOX_SHAPE = "box", BOX_NAME = "Rectangular box", BOX_LONG_MM = 152, BOX_SHORT_MM = 102, BOX_SQUARE_MM = 120, BOX_SHORTEST_MM = 60;
var BOX_LONGEST_MM = 200, PHOTO_RATIO = 0.67;
var PHOTO_RATIO_SLACK = 0.03;    // this near a 10 x 15 cm print the box takes exactly that size, and less than the 5% that the crop check allows is cut
var BOX_FIELDS = [
  { id: "box_width", key: "width_mm", name: "Inside width", min: 60, max: 200 },
  { id: "box_height", key: "height_mm", name: "Inside height", min: 60, max: 200 },
  { id: "box_depth", key: "depth_mm", name: "Depth", min: 40, max: 100 }
];
var BOX_CHECKING = "Checking all four walls…", BOX_EMPTY = "Choose a picture to preview the box.";
var BOX_AUTO_OFF = "The LED stays centered. Adjust the box dimensions or shadow size.";
var BOX_STILL_OPENING = "OrcaSlicer is still opening the last plate. Answer its question first.";
var BOX_CHANGED = "The box changed. Wait for its new preview, then try again.";
var BOX_QUESTION_HELP = "Other parts are in this project, so OrcaSlicer may ask how to open the file. If they are printed, choose Open as project: this plate takes their place, and OrcaSlicer may first ask whether to save unsaved changes. To keep them, look which plate is selected. If an empty plate is selected already, choose Import geometry only. If not, press Cancel there and I canceled it here, add an empty plate in Prepare, click on it and add again.";
var BOX_LOOK_HELP = " Before slicing, check that this plate holds only its own parts.";
var BOX_TEST_NOTE = "The test lamp is a reference for the four folding lamps. The box shows its pattern as an ordinary picture.";
var BOX_NO_LONGER = " A box can be 60 to 200 mm wide and high, so a picture this long and narrow never fits whole. A folding lamp shows all of it.";
var BOX_CANCELED = "Nothing was added. Press Add when you are ready.";
var BOX_VIEW_NOTES = { wall: "What the wall shows in a dark room. ", parts: "The four walls laid flat, outer face up, as they print. Light parts are holes where the light gets out.",
  daylight: "The smooth face in its bezel, with the lamp off.", lit: "An estimate of the light that comes through the photo. Check corner brightness with your LED." };
var FRONT_VIEWS = ["daylight", "lit"];
var VIEWS_OF = { box: ["wall", "parts"].concat(FRONT_VIEWS), kit: ["wall", "picture", "difference"] };
var COLOR_LIT_NOTE = "Simulated preview of the light that comes through the color layers. Real filaments differ, so expect the print to differ too.";
var FRONT_NONE = "none", FRONT_CMY = "cmy", FRONT_FILE_TYPES = ["image/png", "image/jpeg"], DARK_MATERIAL = "dark", COLOR_PHOTO_MATERIAL = "color_photo";
var COLOR_SLOTS = [{ key: "white", id: "slot_white" }, { key: "cyan", id: "slot_cyan" }, { key: "magenta", id: "slot_magenta" }, { key: "yellow", id: "slot_yellow" }];
var SLOT_EMPTY = "Choose a slot", SLOTS_MISSING = "Choose a filament slot for White, Cyan, Magenta and Yellow in step 3.";
var SLOTS_SHARED = "White, Cyan, Magenta and Yellow each need their own filament slot. Change them in step 3.";
var SLOTS_READY = "This plate prints in the four slots chosen in step 3.";
var FRONT_EMPTY = "Choose a photo for the front. Your shadow image stays separate.", FRONT_BUILDING = "Building front preview.";
var FRONT_UNREADABLE = "We couldn’t open that photo. Choose a PNG or JPEG.";
var FRONT_SEND_FAILED = "Couldn’t send this plate. Your design is saved in this tab. Try again.";
var FRONT_CHOOSE = "Choose front photo", FRONT_REPLACE = "Replace photo";
var RASTER_CHANNELS = 3;                            // red, green and blue for each pixel of a front photo

var sidesTyped = false;                             // sides someone typed or saved stay with the next picture
var boxProblem = "";                                // why the numbers in the fields cannot be built
var chosenBatch = null;                             // the id of the plate the next Add sends
var doneBatches = {};                               // the plates OrcaSlicer confirmed, by the revision of their exact set of plates
var shownRevision = null;
var shadowRaster = null;                            // the shadow picture in color, for "Use shadow image"; none for a drawing or a saved lamp
var front = { photo: null, image: null, id: 0, loading: false, unreadable: "", failed: "", retry: null };   // `id` changes with every photo, so a late one is not taken

function isBox() { return state.shape === BOX_SHAPE; }
function hasFront() { return isBox() && state.front !== FRONT_NONE; }
function isColorFront() { return isBox() && state.front === FRONT_CMY; }
function boxSize(a, b, digits) { return fmt(a, digits) + " × " + fmt(b, digits); }

// ---- Fields
// The picture's own proportions, so nothing of it is cut off, at a size whose four walls share a 256 mm plate.
function automaticSides(p) {
  var ratio = Math.min(p.width, p.height) / Math.max(p.width, p.height), long = BOX_LONG_MM, short = BOX_SHORT_MM;
  if (ratio > PHOTO_RATIO + PHOTO_RATIO_SLACK) long = Math.round(BOX_SQUARE_MM + (BOX_LONG_MM - BOX_SQUARE_MM) * (1 - ratio) / (1 - PHOTO_RATIO));
  if (Math.abs(ratio - PHOTO_RATIO) > PHOTO_RATIO_SLACK) short = Math.round(long * ratio);
  // A long, narrow picture gets a longer box, not a wider one. Past the longest box, its ends are cut.
  if (short < BOX_SHORTEST_MM) { short = BOX_SHORTEST_MM; long = Math.min(BOX_LONGEST_MM, Math.round(short / ratio)); }
  return p.width > p.height ? { width_mm: long, height_mm: short } : { width_mm: short, height_mm: long };
}
function fitBoxToPicture() { sidesTyped = false; setBox(automaticSides(picture)); changed(); }
function syncBoxFields() {
  BOX_FIELDS.forEach(function (field) { el(field.id).value = String(state.box[field.key]); });
  markOn("wall", state.box.wall_cm); el("box_baffle").checked = state.box.baffle;
  boxProblem = ""; showBoxNote();
}
function setBox(values) { Object.assign(state.box, values); syncBoxFields(); }
function boxFault() {
  var wrong = BOX_FIELDS.filter(function (field) { var value = Number(el(field.id).value); return !(value >= field.min && value <= field.max); })[0];
  return wrong ? wrong.name + " must be between " + wrong.min + " and " + wrong.max + " mm." : "";
}
function readBox() {
  boxProblem = boxFault();
  if (boxProblem) { showBoxNote(); allowAdd(); return; }
  BOX_FIELDS.forEach(function (field) {
    var typed = Number(el(field.id).value);
    if (field.key !== "depth_mm" && typed !== state.box[field.key]) sidesTyped = true;
    state.box[field.key] = typed;
  });
  showBoxNote(); changed();
}
function showBoxNote() {
  var blocked = isBox() && previewIsCurrent() && !preview.print.fits ? preview.print.message : "", problem = boxProblem || blocked;
  el("box_note").className = problem ? "error" : "ol-muted";
  el("box_note").textContent = problem || (picture ? "Inside dimensions. A picture of other proportions is cropped at its edges, never stretched." : BOX_EMPTY);
}

// ---- The front panel: its photo is separate from the shadow picture and never leaves the page without a front
/** The photo's colors without its alpha grid: what is see-through becomes white, as on paper. */
function colorsOf(data) {
  var colors = new Uint8Array(data.length / 4 * 3);
  for (var from = 0, to = 0; from < data.length; from += 4) {
    var alpha = data[from + 3] / 255;
    for (var k = 0; k < 3; k++) colors[to++] = Math.round(data[from + k] * alpha + 255 * (1 - alpha));
  }
  return colors;
}
function rasterOf(data, width, height) { return { width: width, height: height, rgb: toBase64(colorsOf(data)) }; }
/** The raster's colors, or null when they are not three bytes for each of its pixels. A saved lamp can hold anything, and atob() throws on what is not base64. */
function rasterColors(raster) {
  var colors;
  try { colors = bytesOf(raster.rgb); } catch (error) { return null; }
  return raster.width >= 1 && raster.height >= 1 && colors.length === RASTER_CHANNELS * raster.width * raster.height ? colors : null;
}
function rasterCanvas(raster, colors) {
  var canvas = document.createElement("canvas"); canvas.width = raster.width; canvas.height = raster.height;
  var ctx = canvas.getContext("2d"), pixels = ctx.createImageData(raster.width, raster.height);
  for (var from = 0, to = 0; from < colors.length; to += 4) { for (var k = 0; k < RASTER_CHANNELS; k++) pixels.data[to + k] = colors[from++]; pixels.data[to + 3] = 255; }
  ctx.putImageData(pixels, 0, 0);
  return canvas;
}
/** Forgets the photo before the next one is read, so a replacement that fails can never send the old one. */
function dropFrontPhoto() {
  Object.assign(front, { photo: null, image: null, id: front.id + 1, loading: false, unreadable: "", failed: "", retry: null });
  return front.id;
}
/** Takes the photo, or says that it cannot be opened: one that cannot be drawn must not be sent either. */
function setFrontPhoto(photo) {
  dropFrontPhoto(); if (!photo) return;
  var colors = rasterColors(photo);
  if (colors) { front.photo = photo; front.image = rasterCanvas(photo, colors); } else { front.unreadable = FRONT_UNREADABLE; front.retry = chooseFrontFile; }
}
function takeFrontPhoto(photo) { setFrontPhoto(photo); changed(); redraw(); }
function refuseFrontPhoto(retry) { dropFrontPhoto(); front.unreadable = FRONT_UNREADABLE; front.retry = retry; changed(); redraw(); }
function openFrontFile(file) {
  if (FRONT_FILE_TYPES.indexOf(file.type) < 0) { refuseFrontPhoto(chooseFrontFile); return; }
  var ticket = dropFrontPhoto(), reader = new FileReader(), again = function () { openFrontFile(file); };
  var refuse = function () { if (ticket === front.id) refuseFrontPhoto(again); };
  front.loading = true; showWaiting(); redraw();
  reader.onerror = refuse;
  reader.onload = function () {
    var img = new Image();
    img.onerror = refuse;
    img.onload = function () { if (ticket === front.id) takeFrontPhoto(readRaster(img)); };
    img.src = reader.result;
  };
  reader.readAsDataURL(file);
}
function readRaster(img) {
  var grid = gridSize(img, null, false), canvas = document.createElement("canvas"); canvas.width = grid.w; canvas.height = grid.h;
  var ctx = canvas.getContext("2d"); ctx.drawImage(img, 0, 0, grid.w, grid.h);
  return rasterOf(ctx.getImageData(0, 0, grid.w, grid.h).data, grid.w, grid.h);
}
function chooseFrontFile() { el("front_file").click(); }
function retryFront() { if (front.retry) front.retry(); else request(); }
function frontProblem() {
  if (!hasFront()) return "";
  return front.loading ? FRONT_BUILDING : front.unreadable || front.failed || (front.photo ? "" : FRONT_EMPTY);
}
function frontStatus() {
  var problem = frontProblem(); if (problem) return problem;
  if (!previewIsCurrent()) return FRONT_BUILDING;
  if (!preview.print.fits) return "";               // the note under the dimensions already says which part is too big
  return "Front panel ready · " + sizeWords(preview.front.sizes.panel) + " · " + preview.print.batches.length + " plates total.";
}
function sizeWords(size) { return size.map(fmtCm).join(" × ") + " mm"; }
/** Shows the fields of the chosen front and what is known about its photo. */
function showFront() {
  var shown = hasFront(), color = isColorFront(), sizes = shown && previewIsCurrent() && preview.front ? preview.front.sizes : null;
  markOn("front", state.front);
  ["front_white", "shop_front_tape", "next_front"].forEach(function (id) { el(id).hidden = !shown; });
  ["box_baffle_row", "shop_photo_print", "next_open_box"].forEach(function (id) { el(id).hidden = shown; });
  el("front_print").hidden = !shown || color; el("front_print_color").hidden = !color;
  el("front_color").hidden = el("front_color").disabled = !color;
  el("front_choose").textContent = front.photo ? FRONT_REPLACE : FRONT_CHOOSE;
  el("front_use_shadow").hidden = !shadowRaster; el("front_photo").hidden = !front.photo;
  el("front_panel_size").textContent = sizes ? sizeWords(sizes.panel) : "-";
  el("front_visible").textContent = sizes ? sizeWords(sizes.visible) : "-";
  el("front_depth").textContent = sizes ? fmtCm(sizes.assembled_depth) + " mm" : "-";
  el("front_status").textContent = shown ? frontStatus() : "";
  el("front_status").className = front.unreadable || front.failed ? "error" : "ol-muted";
  el("front_retry").hidden = !(front.unreadable || front.failed);
  if (shown && front.image) drawFrontCrop(el("front_thumb").getContext("2d"), front.image, sizes);
}
/** Leaves the views of a front that is gone; with one, the note still has to match its kind. */
function leaveFrontViews() {
  if (FRONT_VIEWS.indexOf(state.view) < 0) return;
  if (hasFront()) el("view_note").innerHTML = viewNote(); else { markOn("view", "wall"); setView("wall"); }
}
function setFront(mode) { state.front = mode; leaveFrontViews(); changed(); }
function restoreFront(saved) { state.front = saved ? saved.mode : FRONT_NONE; setFrontPhoto(saved ? saved.photo : null); leaveFrontViews(); showFront(); }
/** The kind of filament the chosen plate needs: a front adds plates that are not dark. */
function plateMaterial() {
  var batch = hasFront() && preview && preview.print.fits ? preview.print.batches[batchAt(chosenBatch)] : null;
  return batch && batch.material || DARK_MATERIAL;
}
function isColorPlate() { return plateMaterial() === COLOR_PHOTO_MATERIAL; }

// ---- The four filaments of a color photo. None is guessed: a wrong slot would only show in the finished print.
function colorSlots() {
  var slots = {};
  COLOR_SLOTS.forEach(function (slot) { slots[slot.key] = Number(el(slot.id).value) || null; });
  return slots;
}
/** Why the chosen plate cannot print from these slots; empty for a plate in one filament, which needs none of them. */
function slotProblem() {
  if (!isColorPlate()) return "";
  var slots = colorSlots(), chosen = COLOR_SLOTS.map(function (slot) { return slots[slot.key]; });
  if (chosen.indexOf(null) >= 0) return SLOTS_MISSING;
  return chosen.some(function (slot, i) { return chosen.indexOf(slot) !== i; }) ? SLOTS_SHARED : "";
}
function slotOption(value, words) { var option = document.createElement("option"); option.value = value; option.textContent = words; return option; }
/** Offers the project's filaments for each color and keeps a choice whose slot is still there. */
function fillColorSlots(filaments) {
  COLOR_SLOTS.forEach(function (slot) {
    var select = el(slot.id), kept = filaments.filter(function (f) { return String(f.slot) === String(select.value); })[0];
    select.innerHTML = ""; select.appendChild(slotOption("", SLOT_EMPTY));
    filaments.forEach(function (f) { select.appendChild(slotOption(f.slot, f.slot + ": " + f.name)); });
    select.value = kept ? kept.slot : "";
  });
}
/** Add follows the chosen plate and its slots, but stays shut while an add is running or waiting for its turn. */
function refreshAdd() { if (!(waiting && job === "add") && queued !== "add") allowAdd(); }

// ---- Switching between the kit lamps and the box: nothing drawn for one may stay in sight for the other
function viewNote() {
  if (!isBox()) return VIEW_NOTES[state.view];
  if (isColorFront() && state.view === "lit") return COLOR_LIT_NOTE;
  return BOX_VIEW_NOTES[state.view] + (state.view === "wall" && preview ? preview.note : "");
}
function setView(view) {
  state.view = view; el("view_note").innerHTML = viewNote(); el("split").hidden = isBox() || view !== "wall"; redraw();
}
function clearCanvas(id) { var canvas = el(id); canvas.getContext("2d").clearRect(0, 0, canvas.width, canvas.height); }
function switchHardware() {
  var kind = isBox() ? "box" : "kit";
  preview = null; queued = null; state.highlight = null;
  if (isBox()) restCards();
  all("[data-for]").forEach(function (part) { part.hidden = part.dataset["for"] !== kind; });
  ["page_checks", "checks", "auto_changes"].forEach(function (id) { el(id).innerHTML = ""; });
  ["wall", "part", "plate"].forEach(clearCanvas);
  if (state.testLamp) el("picture_notes").textContent = testLampNote();
  el("batch_row").hidden = true; el("plate_note").textContent = ""; el("next").hidden = true; el("add").textContent = "Add to plate"; el("wall").style.cursor = isBox() ? "default" : "";
  if (!placing) status("");
  if (VIEWS_OF[kind].indexOf(state.view) < 0) { state.view = "wall"; markOn("view", "wall"); }
  setView(state.view); syncTestLamp(); showBoxNote(); showFilament(); showWaiting();
}
function setShape(shape) {
  var before = isBox(); state.shape = shape; markOn("shape", shape);
  if (before !== isBox()) switchHardware();
}
// What was drawn no longer matches the settings: say so and keep Add and the guide shut until the answer comes.
function showWaiting() {
  thingsToLook = 0; el("check_summary").textContent = ""; el("bar_check").textContent = jobText("preview"); el("bar_check").className = "";
  el("box_led").textContent = "-"; busy(picture ? jobText("preview") : ""); front.failed = ""; showFront(); allowAdd();
}

// ---- Answers
function showBoxFailed(reason) { front.failed = hasFront() ? reason : ""; showFront(); el("bar_check").textContent = "This box could not be checked"; el("bar_check").className = "look"; }
function showBoxPreview() {
  var p = preview, wide = 2 * p.frame_half[0] / 10, high = 2 * p.frame_half[1] / 10;
  el("box_shadow").textContent = boxSize(wide, high, 0) + " cm";
  el("box_back").textContent = boxSize(2 * p.box_half[0], 2 * p.box_half[1], 1) + " mm";
  el("box_led").textContent = el("box_led_fact").textContent = fmt(p.led_height, 1) + " mm";
  el("box_leads").textContent = p.lead_cm;
  el("box_blur").textContent = fmt(p.penumbra_mm, 1) + " mm";
  el("view_note").innerHTML = viewNote();
  showBoxNote(); showFront(); takePlates(p.print);
}
function drawBox(p) {
  var ctx = el("wall").getContext("2d");
  if (FRONT_VIEWS.indexOf(state.view) >= 0) { if (p.front && (state.view !== "lit" || previewIsCurrent())) drawFrontPanel(ctx, p.front.sizes, state.view, front.photo && p.front.lit); else clearCanvas("wall"); return; }
  if (state.view === "parts") drawBoxParts(ctx, p.part_view, highlightItems()); else drawBoxWall(ctx, p, fmtCm(tenths(2 * p.frame_half[0] / 10)) + " cm", highlightItems());
}
function boxPictureChecks(list) {
  var best = automaticSides(picture), fitted = best.width_mm === state.box.width_mm && best.height_mm === state.box.height_mm;
  return list.map(function (c) {
    if (c.id !== "crop") return c;
    return Object.assign({}, c, fitted ? { text: c.text + BOX_NO_LONGER } : { ask: { label: "Fit the box to the picture", job: "fitbox" } });
  });
}
function boxPlateCheck(plan) {
  if (!plan.fits) return { id: "plate", title: "Too big for this plate", status: "warn", text: plan.message };
  return { id: "plate", title: "Fits your printer", status: "ok", text: plan.batches.length === 1 ? "All parts on one plate." : "All parts on " + plan.batches.length + " plates, added one at a time." };
}

// ---- Plates: one per press, and only the ones OrcaSlicer confirms count as added
function batchAt(id) { return preview.print.batches.map(function (batch) { return batch.id; }).indexOf(id); }
function doneIn(revision) { return doneBatches[revision] || (doneBatches[revision] = {}); }
function firstOpenBatch(plan) { return plan.batches.filter(function (batch) { return !doneIn(plan.revision)[batch.id]; })[0]; }
function plateName(index) { return "plate " + (index + 1) + " of " + preview.print.batches.length; }
function takePlates(plan) {
  if (shownRevision !== plan.revision) { shownRevision = plan.revision; chosenBatch = null; }
  if (plan.fits && batchAt(chosenBatch) < 0) chosenBatch = (firstOpenBatch(plan) || plan.batches[0]).id;
  showPlates();
}
function showPlates() {
  var plan = preview.print;
  el("batch_row").hidden = !plan.fits; el("batch").innerHTML = "";
  if (!plan.fits) { clearCanvas("plate"); el("plate_note").textContent = plan.message; el("add").textContent = "Add to plate"; return; }
  plan.batches.forEach(function (batch, i) {
    var option = document.createElement("option"); option.value = batch.id;
    option.textContent = "Plate " + (i + 1) + ": " + batch.label + (doneIn(plan.revision)[batch.id] ? " (added)" : ""); el("batch").appendChild(option);
  });
  el("batch").value = chosenBatch;
  el("plate_note").textContent = plan.batches.map(function (batch, i) { return "Plate " + (i + 1) + ": " + batch.names.join(", ") + "."; }).join("\n");
  el("add").textContent = "Add " + plateName(batchAt(chosenBatch));
  drawBoxPlate(el("plate").getContext("2d"), plan, plan.batches[batchAt(chosenBatch)]);
  showFilamentNote(); if (previewIsCurrent()) showBar();
  refreshAdd();
}
/** What an Add of the chosen plate sends, kept until OrcaSlicer shows the parts. */
function chosenPlate() {
  var index = batchAt(chosenBatch), batch = preview.print.batches[index];
  return { box: true, id: batch.id, revision: preview.print.revision, plate: plateName(index), names: batch.names.join(", ") };
}
function boxUnseenHelp(sent) { return "Sent to OrcaSlicer, which does not say what is on the plate. If it asks how to open the file, answer that first. Then look at the plate yourself: it should hold " + sent.names + ". Then choose the next plate in step 5."; }
function boxMissingHelp(sent) { return "The parts of " + sent.plate + " did not show up. If OrcaSlicer still asks how to open the file, answer that. If the parts are missing from the plate, press Add " + sent.plate + " to try again."; }
// Plate 1 is still in the project when plate 2 arrives, so other parts there are no sign of trouble.
function boxPlateArrived(sent, answer) {
  var name = sent.plate.charAt(0).toUpperCase() + sent.plate.slice(1), look = answer.stacked ? BOX_LOOK_HELP : "";
  if (answer.on_top) { status("The parts of " + sent.plate + " landed on parts that were already there. Do not slice. Undo it in Prepare with Ctrl+Z, click an empty plate and add " + sent.plate + " again.", true); return; }
  doneIn(sent.revision)[sent.id] = true;
  if (shownRevision !== sent.revision) { status(name + " of the earlier box was added. The box has changed since, so its plates start over."); return; }
  if (!isBox() || !preview) { chosenBatch = null; status(name + " of the box added." + look); return; }
  var open = firstOpenBatch(preview.print);
  if (open) chosenBatch = open.id;
  showPlates();
  status((open ? name + " added. Slice and print it, then come back here and press Add " + plateName(batchAt(open.id)) + "." : name + " added. That was the last one: every part of the box has been added.") + look);
  el("next").hidden = !!open;
}

function wireBox() {
  BOX_FIELDS.forEach(function (field) { el(field.id).addEventListener("change", readBox); });
  segment("wall", function (value) { state.box.wall_cm = Number(value); changed(); });
  el("box_baffle").addEventListener("change", function () { state.box.baffle = el("box_baffle").checked; changed(); });
  el("batch").addEventListener("change", function () { chosenBatch = el("batch").value; showPlates(); });
  segment("front", setFront);
  COLOR_SLOTS.forEach(function (slot) { el(slot.id).addEventListener("change", function () { showFilamentNote(); if (previewIsCurrent()) showBar(); refreshAdd(); }); });
  el("front_choose").addEventListener("click", chooseFrontFile);
  el("front_file").addEventListener("change", function () { var file = el("front_file").files[0]; if (file) openFrontFile(file); el("front_file").value = ""; });
  el("front_use_shadow").addEventListener("click", function () { if (shadowRaster) takeFrontPhoto(shadowRaster); });
  el("front_retry").addEventListener("click", retryFront);
  drawBoxIcon(el("box_icon").getContext("2d"));
  syncBoxFields(); showFront();
}
