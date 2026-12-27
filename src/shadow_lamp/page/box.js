// The rectangular box: its fields, its answers and its plates. It shares the page's state, picture and job queue (page.js),
// which calls wireBox() once those exist; nothing here runs before that.
var BOX_SHAPE = "box", BOX_NAME = "Rectangular box", BOX_LONG_MM = 152, BOX_SHORT_MM = 102;
var BOX_FIELDS = [
  { id: "box_width", key: "width_mm", name: "Inside width", min: 60, max: 200 },
  { id: "box_height", key: "height_mm", name: "Inside height", min: 60, max: 200 },
  { id: "box_depth", key: "depth_mm", name: "Depth", min: 40, max: 100 }
];
var BOX_CHECKING = "Checking all four walls…", BOX_EMPTY = "Choose a picture to preview the box.";
var BOX_AUTO_OFF = "The LED stays centered. Adjust the box dimensions or shadow size.";
var BOX_CHANGED = "The box changed. Wait for its new preview, then try again.";
var BOX_QUESTION_HELP = "Other parts are in this project, so OrcaSlicer may ask how to open the file. Choose Import geometry only: Open as project would replace the parts you already added.";
var BOX_LOOK_HELP = " Before slicing, check that this plate holds only its own parts.";
var BOX_TEST_NOTE = "The test lamp is a reference for the four kit lamps. The box shows its pattern as an ordinary picture.";
var BOX_VIEW_NOTES = { wall: "What the wall shows in a dark room. ", parts: "The four walls laid flat, outer face up, as they print. Light parts are holes where the light gets out." };
var VIEWS_OF = { box: ["wall", "parts"], kit: ["wall", "picture", "difference"] };

var boxProblem = "";                                // why the numbers in the fields cannot be built
var chosenBatch = null;                             // the id of the plate the next Add sends
var doneBatches = { revision: null, ids: {} };      // the plates OrcaSlicer confirmed, for one exact set of plates

function isBox() { return state.shape === BOX_SHAPE; }
function boxSize(a, b, digits) { return fmt(a, digits) + " × " + fmt(b, digits); }

// ---- Fields
function automaticSides(p) { return p.width > p.height ? { width_mm: BOX_LONG_MM, height_mm: BOX_SHORT_MM } : { width_mm: BOX_SHORT_MM, height_mm: BOX_LONG_MM }; }
function sidesFollowPicture() {
  if (!picture) return true;
  var sides = automaticSides(picture); return state.box.width_mm === sides.width_mm && state.box.height_mm === sides.height_mm;
}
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
  BOX_FIELDS.forEach(function (field) { state.box[field.key] = Number(el(field.id).value); });
  showBoxNote(); changed();
}
function showBoxNote() {
  var blocked = isBox() && previewIsCurrent() && !preview.print.fits ? preview.print.message : "", problem = boxProblem || blocked;
  el("box_note").className = problem ? "error" : "ol-muted";
  el("box_note").textContent = problem || (picture ? "Inside dimensions. A picture of other proportions is cropped at its edges, never stretched." : BOX_EMPTY);
}

// ---- Switching between the kit lamps and the box: nothing drawn for one may stay in sight for the other
function viewNote() { return isBox() ? BOX_VIEW_NOTES[state.view] + (state.view === "wall" && preview ? preview.note : "") : VIEW_NOTES[state.view]; }
function setView(view) {
  state.view = view; el("view_note").innerHTML = viewNote(); el("split").hidden = isBox() || view !== "wall"; redraw();
}
function clearCanvas(id) { var canvas = el(id); canvas.getContext("2d").clearRect(0, 0, canvas.width, canvas.height); }
function switchHardware() {
  var kind = isBox() ? "box" : "kit";
  preview = null; queued = null; state.highlight = null;
  all("[data-for]").forEach(function (part) { part.hidden = part.dataset["for"] !== kind; });
  ["page_checks", "checks", "auto_changes"].forEach(function (id) { el(id).innerHTML = ""; });
  ["wall", "part", "plate"].forEach(clearCanvas);
  if (state.testLamp) el("picture_notes").textContent = testLampNote();
  el("batch_row").hidden = true; el("plate_note").textContent = ""; el("next").hidden = true; el("add").textContent = "Add to plate"; el("wall").style.cursor = isBox() ? "default" : "";
  if (!placing) status("");
  if (VIEWS_OF[kind].indexOf(state.view) < 0) { state.view = "wall"; markOn("view", "wall"); }
  setView(state.view); syncTestLamp(); showBoxNote(); showWaiting();
}
function setShape(shape) {
  var before = isBox(); state.shape = shape; markOn("shape", shape);
  if (before !== isBox()) switchHardware();
}
// What was drawn no longer matches the settings: say so and keep Add and the guide shut until the answer comes.
function showWaiting() {
  thingsToLook = 0; el("check_summary").textContent = ""; el("bar_check").textContent = jobText("preview"); el("bar_check").className = "";
  el("box_led").textContent = "-"; busy(picture ? jobText("preview") : ""); allowAdd();
}

// ---- Answers
function showBoxFailed() { el("bar_check").textContent = "This box could not be checked"; el("bar_check").className = "look"; }
function showBoxPreview() {
  var p = preview, wide = 2 * p.frame_half[0] / 10, high = 2 * p.frame_half[1] / 10;
  el("box_shadow").textContent = boxSize(wide, high, 0) + " cm";
  el("box_back").textContent = boxSize(2 * p.box_half[0], 2 * p.box_half[1], 1) + " mm";
  el("box_led").textContent = el("box_led_fact").textContent = fmt(p.led_height, 1) + " mm";
  el("box_blur").textContent = fmt(p.penumbra_mm, 1) + " mm";
  el("view_note").innerHTML = viewNote();
  showBoxNote(); takePlates(p.print);
}
function drawBox(p) {
  var ctx = el("wall").getContext("2d");
  if (state.view === "parts") drawBoxParts(ctx, p.part_view); else drawBoxWall(ctx, p, fmtCm(tenths(2 * p.frame_half[0] / 10)) + " cm");
}
function boxPlateCheck(plan) {
  if (!plan.fits) return { id: "plate", title: "Too big for this plate", status: "warn", text: plan.message };
  return { id: "plate", title: "Fits your printer", status: "ok", text: plan.batches.length === 1 ? "All parts on one plate." : "All parts on " + plan.batches.length + " plates, added one at a time." };
}

// ---- Plates: one per press, and only the ones OrcaSlicer confirms count as added
function batchAt(id) { return preview.print.batches.map(function (batch) { return batch.id; }).indexOf(id); }
function firstOpenBatch(plan) { return plan.batches.filter(function (batch) { return !doneBatches.ids[batch.id]; })[0]; }
function plateName(index) { return "plate " + (index + 1) + " of " + preview.print.batches.length; }
function takePlates(plan) {
  if (doneBatches.revision !== plan.revision) { doneBatches = { revision: plan.revision, ids: {} }; chosenBatch = null; }
  if (plan.fits && batchAt(chosenBatch) < 0) chosenBatch = (firstOpenBatch(plan) || plan.batches[0]).id;
  showPlates();
}
function showPlates() {
  var plan = preview.print;
  el("batch_row").hidden = !plan.fits; el("batch").innerHTML = "";
  if (!plan.fits) { clearCanvas("plate"); el("plate_note").textContent = plan.message; el("add").textContent = "Add to plate"; return; }
  plan.batches.forEach(function (batch, i) {
    var option = document.createElement("option"); option.value = batch.id;
    option.textContent = "Plate " + (i + 1) + ": " + batch.label + (doneBatches.ids[batch.id] ? " (added)" : ""); el("batch").appendChild(option);
  });
  el("batch").value = chosenBatch;
  el("plate_note").textContent = plan.batches.map(function (batch, i) { return "Plate " + (i + 1) + ": " + batch.names.join(", ") + "."; }).join("\n");
  el("add").textContent = "Add " + plateName(batchAt(chosenBatch));
  drawBoxPlate(el("plate").getContext("2d"), plan, plan.batches[batchAt(chosenBatch)]);
}
/** What an Add of the chosen plate sends, kept until OrcaSlicer shows the parts. */
function chosenPlate() {
  var index = batchAt(chosenBatch), batch = preview.print.batches[index];
  return { box: true, id: batch.id, revision: preview.print.revision, plate: plateName(index), names: batch.names.join(", ") };
}
function boxUnseenHelp(sent) { return "Sent to OrcaSlicer, which does not say what is on the plate. Please look at the plate yourself: it should hold " + sent.names + ". Then choose the next plate in step 5."; }
function boxMissingHelp(sent) { return "The parts of " + sent.plate + " did not show up. Look at the plate first; if they are missing, press Add " + sent.plate + " to try again."; }
// Plate 1 is still in the project when plate 2 arrives, so other parts there are no sign of trouble.
function boxPlateArrived(sent, othersThere) {
  var name = sent.plate.charAt(0).toUpperCase() + sent.plate.slice(1), look = othersThere ? BOX_LOOK_HELP : "";
  if (doneBatches.revision !== sent.revision) { status(name + " of the earlier box was added. The box has changed since, so its plates start over."); return; }
  doneBatches.ids[sent.id] = true;
  if (!isBox() || !preview) { chosenBatch = null; status(name + " of the box added." + look); return; }
  var open = firstOpenBatch(preview.print);
  if (open) chosenBatch = open.id;
  showPlates();
  status((open ? name + " added. Select an empty plate for the next batch." : "All box parts added.") + look);
  el("next").hidden = !!open;
}

function wireBox() {
  BOX_FIELDS.forEach(function (field) { el(field.id).addEventListener("change", readBox); });
  segment("wall", function (value) { state.box.wall_cm = Number(value); changed(); });
  el("box_baffle").addEventListener("change", function () { state.box.baffle = el("box_baffle").checked; changed(); });
  el("batch").addEventListener("change", function () { chosenBatch = el("batch").value; showPlates(); });
  drawBoxIcon(el("box_icon").getContext("2d"));
  syncBoxFields();
}
