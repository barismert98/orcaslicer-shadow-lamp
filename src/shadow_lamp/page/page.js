var el = function (id) { return document.getElementById(id); };
var all = function (selector) { return [].slice.call(document.querySelectorAll(selector)); };
var send = function (m) { window.orca.postMessage(m); };
var DEBOUNCE_MS = 350, MAX_SIDE = 880, FALLBACK_COLOR = "#808080", CM_PER_INCH = 2.54, SHOWN_SHIFT_MM = 2;
var COMPARE_IDLE_MS = 1200;                         // the other shapes wait until the reader pauses
var PLACED_ASK_MS = 1500, PLACED_ASKS = 120;      // three minutes for OrcaSlicer's question to be answered
var QUESTION_HELP = "A lamp fills the whole plate and other parts are on it, so OrcaSlicer may ask how to open the lamp. Choose Open as project if you no longer need them: the lamp takes their place, and OrcaSlicer may first ask whether to save unsaved changes. Import geometry only keeps them, but unless an empty plate is selected the lamp lands on top of them.";
var STACKED_HELP = "The lamp is on the plate, but the parts that were there before are still there and may sit under it. Do not slice yet: delete the parts you do not want, or move one set to another plate.";
var UNSEEN_HELP = "Sent to OrcaSlicer, which does not say what is on the plate. If it asks how to open the file, answer that first. Then look at the plate yourself: the base, the cap and the strip should be there before you slice.";
var BEFORE_ADD_SAVE = "To keep what is open, press Not now and save it first (Ctrl+S in Prepare). When you add, OrcaSlicer may ask how to open the lamp:";
var BEFORE_ADD_SAVE_OWN = "If you changed anything there that you want to keep, press Not now and save it first (Ctrl+S in Prepare). When you add, OrcaSlicer may ask how to open the new parts:";
var BEFORE_ADD_SAVED = "OrcaSlicer reports no unsaved changes. If you have never saved this project yourself and want to keep it, press Not now and save it first (Ctrl+S in Prepare). When you add, OrcaSlicer may ask how to open the lamp:";
var BEFORE_ADD_CHANGED = "The open project changed after you pressed Add, so nothing was sent. ";
var BEFORE_ADD_OPEN = "Open as project closes what is open and shows the lamp alone. If there are unsaved changes, OrcaSlicer may first ask whether to save them.";
var BEFORE_ADD_OPEN_OWN = "Open as project closes what is open and shows the new parts alone. Choose it when the earlier parts are printed. If there are unsaved changes, OrcaSlicer may first ask whether to save them.";
var BEFORE_ADD_KEEPS = "Import geometry only keeps what is open.";
var BEFORE_ADD_EMPTY_PLATE = " If an empty plate is selected already, press Add now. If not, press Not now, add an empty plate in Prepare, click on it and add again.";
var BEFORE_ADD_IMPORT = BEFORE_ADD_KEEPS + " The lamp needs a plate of its own." + BEFORE_ADD_EMPTY_PLATE;
var BEFORE_ADD_IMPORT_OWN = BEFORE_ADD_KEEPS + " The new parts need a plate of their own." + BEFORE_ADD_EMPTY_PLATE;
var BEFORE_ADD_SILENT = "If your OrcaSlicer is set to open every 3MF as a project, it closes what is open without this question, and unsaved changes can be lost.";
var COMPARING = "Comparing...";
var TEST_LINES_LOST = "The test lamp's narrowest lines need walls too thin to print at this width, so they are left out. That is part of the test: a wider shadow keeps more of them.";
var CHANGED_BEFORE_ADD = "Nothing was added, because you changed the lamp meanwhile. Press Add when you are ready.";
var PICTURE_OPENING = "The new picture is still opening. Press Add to plate once it shows.";
var PICTURE_UNREADABLE = "This picture could not be opened. Try a PNG, JPG or SVG.";
var STORAGE_ERROR = "storage";                    // Python's mark on an error about a file it could not read or write
var askedAbout = null, toldBeforeAdd = null;      // the open project the panel speaks of, and the one the reader pressed Add now for
var adding = null;                                // what the last Add sent, in the words its confirmation needs
var placing = null, placedTimer = 0;              // the lamp that was sent and has not reached the plate yet
var SAMPLE = "/*SAMPLE*/", SAMPLES = /*SAMPLES*/, TEST_LAMP = "/*TEST_LAMP*/", TEST_WIDTHS = [4, 8, 16, 32], TEST_SPAN = 1000;
var EXAMPLE = /*EXAMPLE*/;                       // the simulated wall of the first sample, for the empty tab
var CLOSE_FIT = 0.85, FAIR_FIT = 0.65;           // the words next to the score
var MIN_DARK = 0.10, MAX_DARK = 0.90;            // outside this the wall is almost all light or almost all shadow
var SEE_THROUGH_LUMA = 110;                      // a lighter filament lets the LED glow through the walls
var WHITE_LUMA = 200;                            // a darker one is not white enough for the reflector and the photo
var DARK_TONE = 90, DARK_EDGE = 0.6;             // a picture whose outer edge is mostly this dark has a dark background
var TONE_BINS = 32, FLAT_TONES = 4, PHOTO_SHARE = 0.3; // a drawing lives in a few flat tones; a photo spreads far past them
var RING_PX = 16, SPLIT_STEP = 5;
var VIEW_NOTES = {
  wall: "What the wall shows in a dark room. Pull the handle in from the left to lay your picture over it.",
  picture: "The dark parts of your picture, inside the lit area.",
  difference: "<span class='key' style='background:rgb(217,130,43)'></span>should be dark, but gets light <span class='key' style='background:rgb(74,127,208)'></span>shadow your picture does not have"
};
var WEAK_CONTRAST = 90, TAIL_SHARE = 0.05;         // the darkest and lightest twentieth of a picture this close look alike
var WEAK_CONTRAST_NOTE = "This picture has little contrast, so the plugin has to guess what is dark. Set it yourself with the slider below, or use a picture with a darker subject.";
var AUTO_DROPPED = "You changed something while Auto setup was working, so its answer was not used. Press Auto setup again.";
var EXAMPLE_NOTE = "An example: the first sample as the simulation shows it on a wall. Pick a picture and yours appears here.";
var DARK_BACKGROUND_NOTE = "Your picture has a dark background, so light and shadow are swapped: its light part becomes the shadow. Uncheck the box below to undo that.";
var JOB_TEXT = { preview: "Working out the shadow...", auto: "Trying positions, distances and shapes...", guide: "Drawing the assembly guide...", add: "Building the parts..." };
var SHAPE_NAMES = { square: "Square", hexagon: "Hexagon", octagon: "Octagon", round: "Round" };
var state = { widthCm: 50, unit: "cm", lightHeight: 60, windowMm: 8, shape: "octagon", frame: "circle", offset: null, nozzle: 0.4, fixes: {}, view: "wall", highlight: null, split: 0,
  box: { width_mm: BOX_SHORT_MM, height_mm: BOX_LONG_MM, depth_mm: 65, wall_cm: 70, baffle: true }, front: FRONT_NONE };
var lastSample = null, sentSample = null, shownSample = null, picture = null, pictureId = 0, sentPictureId = 0, preview = null, codes = null, light = null, wallCache = null, gallery = null, comparing = null;
var limits = null;                                 // the widths this lamp can have, from the last preview that worked
var widthProblem = "";                             // why the width in the box cannot be built; Add to plate stays shut meanwhile
var sentKey = "", sentBox = false, shownKey = "";  // the settings of the running job, and those of the preview on screen
var sentPictureLoad = 0;                           // the newest picked picture when the running job was asked
var sentChoice = "";                               // the filament and the plate that the running add was asked with
var statusStays = false;                           // the next preview must not wipe the reason why nothing was added
var waiting = false, pending = false, job = null, queued = null, timer = null, compareTimer = null, thingsToLook = 0, drag = null, svgText = null, filamentChosen = false;

// ---- Messages to the reader
function status(text, error) { el("status").textContent = text; el("status").className = error ? "ol-muted error" : "ol-muted"; }
function busy(text) { el("busy").textContent = text; el("busy").hidden = !text; }
function showWarnings(list, error) {
  el("warnings").innerHTML = "";
  (list || []).forEach(function (w) { var p = document.createElement("p"); p.textContent = w; if (error) p.className = "error"; el("warnings").appendChild(p); });
}
function fmt(value, digits) { return Number(value).toFixed(digits === undefined ? 0 : digits); }
function fmtCm(cm) { return fmt(cm, cm % 1 ? 1 : 0); }
function inUnit(cm) { return state.unit === "in" ? fmt(cm / CM_PER_INCH, 1) + " in" : fmtCm(cm) + " cm"; }
function showSteps() {
  ["step_place", "step_shape", "step_check", "step_print", "picture_settings", "bar"].forEach(function (id) { el(id).hidden = false; });
  el("intro").hidden = true; el("next").hidden = true;
  if (el("stage").classList.contains("example")) { el("stage").classList.remove("example"); el("view_note").innerHTML = viewNote(); }
}

// ---- Bringing a picture in
function toBase64(bytes) {
  var text = "", CHUNK = 0x8000;
  for (var i = 0; i < bytes.length; i += CHUNK) text += String.fromCharCode.apply(null, bytes.subarray(i, i + CHUNK));
  return btoa(text);
}
// The grid a picture is drawn on: an SVG always at full size, since it has no pixels to run out of.
function gridSize(img, aspect, isSvg) {
  var ratio = aspect || img.naturalWidth / img.naturalHeight || 1;
  var long = aspect || isSvg ? MAX_SIDE : Math.min(MAX_SIDE, Math.max(img.naturalWidth, img.naturalHeight));
  return { w: Math.max(2, Math.round(ratio >= 1 ? long : long * ratio)), h: Math.max(2, Math.round(ratio >= 1 ? long / ratio : long)) };
}
// Light on dark would throw a lit block with a hard edge: light goes on past the picture, its background would not.
function hasDarkBackground(gray, w, h) {
  var dark = 0, count = 2 * (w + h);
  for (var x = 0; x < w; x++) dark += (gray[x] < DARK_TONE) + (gray[(h - 1) * w + x] < DARK_TONE);
  for (var y = 0; y < h; y++) dark += (gray[y * w] < DARK_TONE) + (gray[y * w + w - 1] < DARK_TONE);
  return dark / count >= DARK_EDGE;
}
function looksLikePhoto(gray) {
  var bins = []; for (var i = 0; i < TONE_BINS; i++) bins.push(0);
  for (i = 0; i < gray.length; i++) bins[gray[i] * TONE_BINS >> 8]++;
  bins.sort(function (a, b) { return b - a; });
  return 1 - bins.slice(0, FLAT_TONES).reduce(function (sum, n) { return sum + n; }, 0) / gray.length > PHOTO_SHARE;
}
function hasWeakContrast(gray) {
  var sorted = Uint8Array.from(gray).sort(), tail = Math.floor(gray.length * TAIL_SHARE);
  return sorted[sorted.length - 1 - tail] - sorted[tail] < WEAK_CONTRAST;
}
// Whatever the shape cards show belongs to the picture before this one. Box sides nobody typed turn with the picture.
function usePicture(next) {
  picture = next; pictureId++; gallery = null; shadowRaster = null; plainCards();
  if (!sidesTyped) setBox(automaticSides(next));
}
// A picture is read and drawn in steps that take their time, so each one picked gets the next number. A step that
// finishes for an older number is dropped: the slow first file must not replace the quick second one.
// From the moment one is picked the lamp on screen is on its way out: Add to plate stays shut until the new one shows or
// fails, and a file built for the old picture meanwhile is not sent (see addLampIsCurrent).
var pictureLoad = 0, pictureOpening = false;
function beginPictureLoad() { pictureLoad += 1; pictureOpening = true; allowAdd(); return pictureLoad; }
function pictureOpened() { pictureOpening = false; allowAdd(); }
// The browser draws any format it knows; only a gray and an alpha grid leave the page.
// `offset` pins the lamp in the new picture (mm from its middle); without it the build picks a dark spot.
// `load` is the number of a file that is already being read; without it this picture is the newest one.
function loadImage(src, aspect, offset, load) {
  var img = new Image(), ticket = load || beginPictureLoad();
  img.onload = function () {
    if (ticket !== pictureLoad) return;
    pictureOpened();
    var isSvg = src.indexOf("data:image/svg") === 0, grid = gridSize(img, aspect, isSvg), w = grid.w, h = grid.h;
    var canvas = document.createElement("canvas"); canvas.width = w; canvas.height = h;
    var ctx = canvas.getContext("2d"); ctx.drawImage(img, 0, 0, w, h);
    var data = ctx.getImageData(0, 0, w, h).data, gray = new Uint8Array(w * h), alpha = new Uint8Array(w * h), seeThrough = false;
    for (var i = 0, j = 0; i < gray.length; i++, j += 4) {
      gray[i] = Math.round(0.299 * data[j] + 0.587 * data[j + 1] + 0.114 * data[j + 2]);
      alpha[i] = data[j + 3]; if (data[j + 3] < 128) seeThrough = true;
    }
    usePicture({ width: w, height: h, gray: toBase64(gray), alpha: seeThrough ? toBase64(alpha) : null });
    if (!isSvg) shadowRaster = rasterOf(data, w, h);
    showFront();
    if (!offset) {
      state.photo = !seeThrough && looksLikePhoto(gray);
      el("invert").checked = !state.testLamp && !seeThrough && hasDarkBackground(gray, w, h);
      if (el("invert").checked) el("picture_notes").textContent = DARK_BACKGROUND_NOTE;
      else if (!seeThrough && hasWeakContrast(gray)) el("picture_notes").textContent = WEAK_CONTRAST_NOTE;
    }
    state.offset = offset || null; state.highlight = null; syncTestLamp(); showSteps(); showWarnings([]);
    el("auto_changes").innerHTML = "";
    request();
  };
  img.onerror = function () { pictureFailed(ticket); };
  img.src = src;
}
// The picture before it stays on screen, so it can be added again.
function pictureFailed(load) {
  if (load !== pictureLoad) return;
  pictureOpened(); keepPicture(); showWarnings([PICTURE_UNREADABLE], true);
}
function svgDataUrl(text) { return "data:image/svg+xml;base64," + btoa(unescape(encodeURIComponent(text))); }
// What the page says about the picture on screen, kept while the next one opens: if that fails, this one is still there.
var toldOfPicture = null;
function startPicture(name) {
  if (!pictureOpening) toldOfPicture = { photo: state.photo, testLamp: state.testLamp, testLampMoved: state.testLampMoved, notes: el("picture_notes").textContent, sample: lastSample };
  state.photo = false; state.testLamp = name === "test"; state.testLampMoved = false; el("picture_notes").textContent = ""; lastSample = name; markSample(name);
}
function keepPicture() {
  state.photo = toldOfPicture.photo; state.testLamp = toldOfPicture.testLamp; state.testLampMoved = toldOfPicture.testLampMoved;
  el("picture_notes").textContent = toldOfPicture.notes; lastSample = toldOfPicture.sample; markSample(lastSample);
}
function markSample(name) { all("[data-sample]").forEach(function (b) { b.classList.toggle("on", b.dataset.sample === name); }); }
function openFile(f) {
  startPicture("file");
  var reader = new FileReader(), isSvg = /svg/i.test(f.type) || /\.svg$/i.test(f.name), load = beginPictureLoad();
  var isNewest = function () { return load === pictureLoad; };
  reader.onerror = function () { pictureFailed(load); };
  if (isSvg) { reader.onload = function () { if (!isNewest()) return; svgText = reader.result; send({ cmd: "svg", text: svgText, load: load }); }; reader.readAsText(f); }
  else { reader.onload = function () { if (isNewest()) loadImage(reader.result, null, null, load); }; reader.readAsDataURL(f); }
}
function sampleSource(name) { return name === "figure" ? SAMPLE : SAMPLES[name]; }
el("file").addEventListener("change", function () { var f = el("file").files[0]; if (f) openFile(f); el("file").value = ""; });
document.querySelector("label[for=file]").addEventListener("keydown", function (e) { if (e.key === "Enter" || e.key === " ") { e.preventDefault(); el("file").click(); } });
all("[data-sample]").forEach(function (b) {
  b.querySelector("img").src = sampleSource(b.dataset.sample);
  b.addEventListener("click", function () { startPicture(b.dataset.sample); loadImage(sampleSource(b.dataset.sample)); });
});
document.addEventListener("paste", function (e) {
  var item = [].filter.call(e.clipboardData ? e.clipboardData.items : [], function (i) { return i.kind === "file" && /^image\//.test(i.type); })[0];
  if (item) { e.preventDefault(); openFile(item.getAsFile()); }
});
document.addEventListener("dragover", function (e) { e.preventDefault(); el("drop_hint").hidden = false; });
document.addEventListener("dragleave", function (e) { if (!e.relatedTarget) el("drop_hint").hidden = true; });
document.addEventListener("drop", function (e) {
  e.preventDefault(); el("drop_hint").hidden = true;
  var f = e.dataTransfer.files[0]; if (!f) return;
  if (/^image\//.test(f.type) || /\.svg$/i.test(f.name)) openFile(f); else showWarnings([f.name + " is not a picture. Use a PNG, JPG or SVG."], true);
});
el("copy_prompt").addEventListener("click", function () {
  var done = function () { el("copy_prompt").textContent = "Copied"; };
  var select = function () { var range = document.createRange(); range.selectNodeContents(el("prompt_text")); getSelection().removeAllRanges(); getSelection().addRange(range); if (document.execCommand("copy")) done(); };
  if (navigator.clipboard) navigator.clipboard.writeText(el("prompt_text").textContent).then(done, select); else select();
});

// ---- Asking Python: one job at a time; what is asked meanwhile runs after it
function message(cmd) {
  var m = {
    cmd: cmd, circle_cm: state.widthCm, window_mm: state.windowMm, light_height_mm: state.lightHeight, nozzle_mm: state.nozzle, shape: state.shape, frame: state.frame,
    width: picture.width, height: picture.height, gray: picture.gray, alpha: picture.alpha,
    threshold: el("auto_cutoff").checked ? null : Number(el("cutoff").value), invert: el("invert").checked,
    offset: state.offset, filament: Number(el("filament").value || 1)
  };
  if (isBox()) m.box = Object.assign({}, state.box);
  if (hasFront()) m.front = { mode: state.front, photo: front.photo };
  if (!isBox()) Object.keys(state.fixes).forEach(function (k) { m[k] = state.fixes[k]; });
  return m;
}
// Two messages with the same key ask for the same lamp. A picture's number stands for its long grids, and the front photo's too.
function keyWithout(names) {
  var m = message("key"); ["cmd", "gray", "alpha", "filament"].concat(names).forEach(function (k) { delete m[k]; });
  if (m.front) m.front = { mode: m.front.mode, photo: front.photo && front.id };
  return pictureId + JSON.stringify(m);
}
function currentKey() { return keyWithout([]); }
// A preview is the same in any filament, so the key leaves it out. The file of an add is not: every part in it is
// assigned to one filament (a color photo's bodies to four), and a box's file holds one plate of one plan. This is what the
// page shows of those now.
function addChoice() {
  var choice = { filament: Number(el("filament").value || 1) };
  if (isBox()) { choice.batch_id = chosenBatch; choice.revision = shownRevision; }
  return Object.assign(choice, slotChoice());
}
function slotChoice() { return isColorPlate() ? { slots: colorSlots() } : {}; }
function choiceOf(asked) { return JSON.stringify(isBox() ? [asked.filament, asked.batch_id, asked.revision, asked.slots] : [asked.filament]); }
/** Whether the lamp the running add was asked for is still the one on screen. A picture picked since then makes it another
 *  lamp at once: its number in the key only changes when it has opened, which a slow file does after the build is back. */
function addLampIsCurrent() { return sentKey === currentKey() && sentPictureLoad === pictureLoad; }
/** Whether the file that was just built is still the one the page asks for: the same lamp, filament and plate. */
function addIsCurrent() { return addLampIsCurrent() && sentChoice === choiceOf(addChoice()); }
function previewIsCurrent() { return !!preview && (!isBox() || shownKey === currentKey()); }
// An answer that comes after a change is for a lamp nobody sees any more. Only a folding lamp's preview may still be shown for
// the same picture: the next one is on its way, and the wall should follow quick changes.
function outdated() { return (job !== "preview" || sentBox || isBox()) && sentKey !== currentKey(); }
function jobText(name) { return isBox() && name === "preview" ? BOX_CHECKING : JOB_TEXT[name] || ""; }
var JOBS = {
  preview: function () { sentSample = lastSample; sentPictureId = pictureId; send(message("preview")); },
  gallery: function () { comparing = { shape: missingShapes()[0], gallery: gallery }; send(Object.assign(message("gallery"), { only: comparing.shape })); },
  auto: function () { el("auto").disabled = true; el("auto").textContent = "Trying settings..."; send(message("auto")); },
  guide: function () { el("guide_button").disabled = true; send(message("guide")); },
  add: function () {
    el("add").disabled = true; status(JOB_TEXT.add); if (!isBox()) adding = { done: "Added to the plate: the base, the cap and " + stripWords() + "." };
    var asked = Object.assign(message("add"), { ask_first: true, told: toldBeforeAdd }, isBox() ? { batch_id: adding.id, revision: adding.revision } : {}, slotChoice());
    sentChoice = choiceOf(asked); send(asked);
    toldBeforeAdd = null;
  }
};
function stripWords() { var pieces = preview.print.pieces.length; return pieces === 1 ? "the folding strip" : "the strip in " + pieces + " pieces"; }
function runJob(name) { sentKey = currentKey(); sentPictureLoad = pictureLoad; sentBox = isBox(); JOBS[name](); }
function canStart(name) {
  if (name === "add" && pictureOpening) return false;
  if (name === "gallery") return !isBox() && !!gallery;   // without one, another picture came in meanwhile
  if (name === "auto") return !isBox();
  if (name === "preview") return true;
  if (isBox()) return previewIsCurrent() && !boxProblem && preview.print.fits && !(name === "add" && (placing || frontProblem() || slotProblem()));
  if (name === "add" && placing && placing.box) return false;
  return name === "guide" || !widthProblem;
}
function addProblem() { return pictureOpening ? PICTURE_OPENING : !isBox() ? widthProblem || (placing && placing.box ? BOX_STILL_OPENING : "") : boxProblem || (placing ? BOX_STILL_OPENING : "") || (previewIsCurrent() && !preview.print.fits ? preview.print.message : "") || frontProblem() || slotProblem(); }
function allowAdd() {
  el("add").disabled = !preview || !canStart("add"); el("add").title = addProblem();
  showAddReason();
  el("stop_waiting").hidden = !(placing && (placing.box || isBox()));   // the way out of that wait
  if (isBox() || !preview) el("guide_button").disabled = !preview || !canStart("guide");
}
/** A button that is off says why where the reader looks for it; the status line goes first when it has said so already. */
function showAddReason() {
  var busyAdding = job === "add" || queued === "add" || placing, reason = el("add").disabled && preview && !busyAdding ? addProblem() : "";
  el("add_reason").textContent = el("status").textContent.indexOf(reason) >= 0 ? "" : reason;
}
function drop(name) {
  if (name === "add") toldBeforeAdd = null;
  if (name === "add") status("Nothing was added. " + (addProblem() || BOX_CHANGED), true);
  if (name === "auto") autoDone();
  allowAdd();
}
function start(name) {
  if (!canStart(name)) { drop(name); return; }
  if (name !== "gallery") el("before_add").hidden = true;
  waiting = true; job = name; busy(jobText(name)); runJob(name);
}
function request() {
  if (!picture) return;
  if (isBox()) showWaiting();
  if (waiting) { pending = true; busy(jobText("preview")); return; }
  pending = false; start("preview");
}
function changed() { clearTimeout(timer); clearTimeout(compareTimer); if (isBox()) showWaiting(); timer = setTimeout(request, DEBOUNCE_MS); }
function sendAgain() {
  if (!job) return;
  if (canStart(job)) runJob(job); else { drop(job); answered(); }
}
function ask(name) {
  if (!picture) return;
  if (name === "add" && isBox()) adding = chosenPlate();   // the plate on the button now, however long the add has to wait
  if (waiting || pending) { queued = name; busy(JOB_TEXT[name]); if (name === "add") { el("add").disabled = true; status("One moment, then adding..."); } return; }
  start(name);
}
function answered() {
  var finished = job;
  waiting = false; job = null; busy("");
  if (pending) request(); else if (queued) { var next = queued; queued = null; start(next); } else compareLater(finished === "gallery" ? 0 : COMPARE_IDLE_MS);
}
el("auto").addEventListener("click", function () { ask("auto"); });
el("guide_button").addEventListener("click", function () { ask("guide"); });
el("add").addEventListener("click", function () { toldBeforeAdd = null; ask("add"); });

// Something in OrcaSlicer could be lost. Nothing has been sent yet: first the reader learns what an add does to it.
// `objects` is null when OrcaSlicer does not name them, and `unsaved` when it does not know; then the open project counts as the reader's.
function beforeAddTitle(m) {
  if (m.objects === null) return "OrcaSlicer does not say what is open, so your own work may be on the plate.";
  if (!m.objects) return m.unsaved ? "The plate is empty, but your project has unsaved changes." : "The plate is empty, but OrcaSlicer does not say whether your project is saved.";
  if (m.own) return "The parts you added before are still open in OrcaSlicer" + (m.unsaved ? ", and the project has unsaved changes." : ".");
  return "Your project already holds " + (m.objects === 1 ? "1 object" : m.objects + " objects") + (m.unsaved ? " and has unsaved changes." : ".");
}
function showBeforeAdd(m) {
  var sentences = m.own ? [BEFORE_ADD_OPEN_OWN, BEFORE_ADD_IMPORT_OWN, BEFORE_ADD_SILENT] : [BEFORE_ADD_OPEN, m.objects === 0 ? BEFORE_ADD_KEEPS : BEFORE_ADD_IMPORT, BEFORE_ADD_SILENT];
  var box = el("before_add_text"), first = document.createElement("div"), list = document.createElement("ul");
  el("before_add_title").textContent = (m.changed ? BEFORE_ADD_CHANGED : "") + beforeAddTitle(m); askedAbout = m.project;
  first.textContent = m.own ? BEFORE_ADD_SAVE_OWN : m.unsaved === false ? BEFORE_ADD_SAVED : BEFORE_ADD_SAVE;
  sentences.forEach(function (sentence) { var item = document.createElement("li"); item.textContent = sentence; list.appendChild(item); });
  box.innerHTML = ""; box.appendChild(first); box.appendChild(list); el("before_add").hidden = false; status("Nothing has been sent yet.");
}
el("add_anyway").addEventListener("click", function () { el("before_add").hidden = true; toldBeforeAdd = askedAbout; ask("add"); });
el("add_not_now").addEventListener("click", function () { el("before_add").hidden = true; status("Nothing was added."); });

// ---- The wall
function wallScale(p) { return el("wall").width / (VIEW_SPAN * p.view_radius); }
function highlightItems() {
  if (!preview || !state.highlight) return [];
  var check = preview.checks.filter(function (c) { return c.id === state.highlight; })[0];
  return check ? check.items : [];
}
// One painted wall per view, kept until the next preview: moving the split must not paint a million pixels again.
function layerOf(mode) {
  var fit = preview.fit, layers = wallCache.layers;
  if (!wallCache.fields) wallCache.fields = wallFields(bytesOf(fit.picture), light.bytes, fit.cells, el("wall").width);
  if (!layers[mode]) layers[mode] = wallLayer(wallCache.fields, fit.cells, mode);
  return layers[mode];
}
function drawLayer(ctx, p, mode) { ctx.save(); litPath(ctx, p, wallScale(p), ctx.canvas.width / 2, ctx.canvas.width / 2); ctx.clip(); ctx.drawImage(layerOf(mode), 0, 0); ctx.restore(); }
function drawWall(p) {
  var canvas = el("wall"), ctx = canvas.getContext("2d"), size = canvas.width, s = wallScale(p), c = size / 2;
  ctx.fillStyle = rgb(WALL_DARK); ctx.fillRect(0, 0, size, size);
  if (state.view === "wall") {
    drawLight(ctx, light);
    if (state.split) { ctx.save(); ctx.beginPath(); ctx.rect(0, 0, size * state.split / 100, size); ctx.clip(); ctx.fillRect(0, 0, size, size); drawLayer(ctx, p, "picture"); ctx.restore(); }
  } else drawLayer(ctx, p, state.view);
  drawLitEdge(ctx, p, s, c, c); drawLamp(ctx, p.shape || state.shape, c, c, p.base_radius * s);
  // A rectangle need not be centered on the lamp, and an upright one is narrower than the longer side that the size sets.
  var diameter = p.size.circle_cm * 10, lit = p.frame.kind === "rectangle" ? p.frame.rect : [-diameter / 2, -p.frame_radius, diameter / 2];
  var left = lit[0], bottom = lit[1], width = lit[2] - left;
  drawWidth(ctx, inUnit(tenths(width / 10)), width / 2 * s, c + (left + width / 2) * s, Math.min(size - 20, c - bottom * s + 32));
  drawRings(ctx, highlightItems().map(function (it) { return [c + it.wall[0] * s, c - it.wall[1] * s]; }), RING_PX);
}
function redraw() { if (!preview) return; (isBox() ? drawBox : drawWall)(preview); drawPart(el("part"), preview.part_view, highlightItems()); }
function drawExample() {
  var img = new Image();
  img.onload = function () {
    if (preview) return;
    var n = img.naturalWidth, grid = document.createElement("canvas"); grid.width = grid.height = n;
    var g = grid.getContext("2d"); g.drawImage(img, 0, 0);
    var data = g.getImageData(0, 0, n, n).data, bytes = new Uint8Array(n * n); for (var i = 0; i < bytes.length; i++) bytes[i] = data[4 * i];
    var ctx = el("wall").getContext("2d"), size = ctx.canvas.width;
    drawLight(ctx, { bytes: bytes, cells: n, half_mm: EXAMPLE.half_mm, base_radius: EXAMPLE.base_radius, led_height: EXAMPLE.led_height });
    drawLamp(ctx, "octagon", size / 2, size / 2, EXAMPLE.base_radius * size / (2 * EXAMPLE.half_mm));
  };
  img.src = EXAMPLE.light;
  el("view_note").textContent = EXAMPLE_NOTE;
}
function setSplit(percent) {
  state.split = Math.max(0, Math.min(100, Math.round(percent)));
  el("split").style.left = state.split + "%"; el("split").setAttribute("aria-valuenow", state.split); redraw();
}
el("split").addEventListener("pointerdown", function (e) { e.preventDefault(); el("split").setPointerCapture(e.pointerId); el("split").focus(); });
el("split").addEventListener("pointermove", function (e) {
  if (!el("split").hasPointerCapture(e.pointerId)) return;
  var box = el("wall").getBoundingClientRect(); setSplit((e.clientX - box.left) / box.width * 100);
});
el("split").addEventListener("keydown", function (e) {
  var step = { ArrowRight: SPLIT_STEP, ArrowUp: SPLIT_STEP, ArrowLeft: -SPLIT_STEP, ArrowDown: -SPLIT_STEP }[e.key];
  if (step) { e.preventDefault(); setSplit(state.split + step); }
});

// Drag the picture under the lamp: the lamp and the lit area stay, the picture's dark parts move.
el("wall").addEventListener("pointerdown", function (e) {
  if (!preview || isBox()) return;                 // a box always hangs at the picture's middle
  drag = { x: e.clientX, y: e.clientY, center: preview.center.slice(), layer: layerOf("drag"), moved: false, ratio: el("wall").width / el("wall").getBoundingClientRect().width };
  el("wall").setPointerCapture(e.pointerId); el("wall").classList.add("dragging");
});
el("wall").addEventListener("pointermove", function (e) {
  if (!drag) return;
  var dx = (e.clientX - drag.x) * drag.ratio, dy = (e.clientY - drag.y) * drag.ratio, s = wallScale(preview), ctx = el("wall").getContext("2d"), size = el("wall").width;
  if (!dx && !dy) return;
  drag.moved = true;
  ctx.fillStyle = "rgb(176,160,132)"; ctx.fillRect(0, 0, size, size); ctx.drawImage(drag.layer, dx, dy);
  drawLitEdge(ctx, preview, s, size / 2, size / 2); drawLamp(ctx, state.shape, size / 2, size / 2, preview.base_radius * s);
  state.offset = [Math.round(drag.center[0] - dx / s), Math.round(drag.center[1] + dy / s)];
  if (state.testLamp && (state.offset[0] || state.offset[1])) { state.testLampMoved = true; el("picture_notes").textContent = testLampNote(); }
  showLampPlace(state.offset);
});
function endDrag() { if (!drag) return; var moved = drag.moved; drag = null; el("wall").classList.remove("dragging"); if (moved) request(); }
el("wall").addEventListener("pointerup", endDrag); el("wall").addEventListener("pointercancel", endDrag);
function findDarkSpot() { if (state.testLamp) return; state.offset = null; request(); }
el("auto_place").addEventListener("click", findDarkSpot);

// ---- Numbers and checks
// One direction in words, or nothing when the lamp is within a couple of millimeters of the middle.
function shiftWords(mm, positive, negative) {
  if (Math.abs(mm) < SHOWN_SHIFT_MM) return "";
  var size = Math.abs(mm) / 10;
  return (state.unit === "in" ? fmt(size / CM_PER_INCH, 1) + " in " : fmt(size, 1) + " cm ") + (mm > 0 ? positive : negative);
}
function showLampPlace(mm) {
  var parts = [shiftWords(mm[0], "right of", "left of"), shiftWords(mm[1], "above", "below")].filter(Boolean);
  el("lamp_mm").textContent = parts.length ? "Lamp " + parts.join(" and ") + " the picture's middle" : "Lamp at the picture's middle";
}
// How dark the room must be for the rim to show: our own guess from the simulated light, not a measurement.
function roomWord(rimLight) { return rimLight <= 120 ? "Dim is enough" : rimLight <= 450 ? "Lights off" : "Fully dark"; }
function fitWord(score) { return score >= CLOSE_FIT ? "Very close to your picture" : score >= FAIR_FIT ? "Recognizable, small details soften" : "Much of the picture is lost"; }
function showNumbers(p) {
  var fit = p.fit, size = p.size;
  el("fit_score").textContent = Math.round(fit.score * 100) + "%"; el("fit_score").className = state.photo ? "doubt" : ""; el("fit_word").textContent = state.photo ? "Of its dark and light areas, not of the photo" : fitWord(fit.score);
  el("edge_length").textContent = fit.edge_word; el("edge_length").title = "Outline length: " + fmt(fit.edge_length, 1) + " picture widths";
  el("edge_advice").textContent = state.photo ? "" : fit.edge_advice;
  var widthCm = p.frame && p.frame.kind === "rectangle" ? tenths((p.frame.rect[2] - p.frame.rect[0]) / 10) : size.circle_cm;
  el("shadow_width").textContent = inUnit(widthCm);
  el("lamp_width").textContent = state.unit === "in" ? fmt(size.lamp_mm / 10 / CM_PER_INCH, 1) + " in" : fmt(size.lamp_mm / 10, 1) + " cm";
  el("reach").textContent = fmt(size.reach, 1) + " x the lamp";
  el("edge_light").textContent = roomWord(size.edge_light);
  el("edge_light").title = "At the rim the wall gets 1/" + size.edge_light + " of the light next to the lamp.";
  showSizeNote(widthProblem);
  showLampPlace(p.center);
}
function checkRow(c) {
  var row = document.createElement("div"); row.className = "check-row" + (state.highlight === c.id ? " on" : ""); row.dataset.check = c.id;
  var mark = document.createElement("div"); mark.className = "mark " + c.status; mark.textContent = c.status === "warn" ? "!" : "\u2713"; mark.title = c.status === "warn" ? "Worth a look" : "Fine";
  var body = document.createElement("div"), title = document.createElement("strong"), text = document.createElement("div");
  title.textContent = c.title; text.className = "ol-muted"; text.textContent = c.text; body.appendChild(title); body.appendChild(text);
  var acts = document.createElement("div"); acts.className = "acts";
  var button = function (label, key, value, quiet) { var b = document.createElement("button"); b.type = "button"; b.className = quiet ? "ol-button quiet" : "ol-button"; b.textContent = label; b.dataset[key] = value; acts.appendChild(b); };
  if (c.items && c.items.length) button(state.highlight === c.id ? "Hide" : "Show me", "show", c.id, true);
  if (c.fix && c.status === "warn") button(c.fix.label, "fix", JSON.stringify(c.fix.set), false);
  if (c.ask) button(c.ask.label, "ask", c.ask.job, false);
  row.appendChild(mark); row.appendChild(body); row.appendChild(acts); return row;
}
function darkShare() {
  var dark = 0, inside = 0;
  for (var i = 0; i < codes.length; i++) if (!(codes[i] & 4)) { inside++; if ((codes[i] & 3) === 1 || (codes[i] & 3) === 2) dark++; }
  return inside ? dark / inside : 0;
}
// What the page can judge from numbers it already has; the three checks of the panels come from Python.
function pageChecks(p) {
  var list = [];
  if (state.photo) list.push({ id: "photo", title: "This looks like a photo", status: "warn", text: "A lamp knows only light and dark, so shades and faces are lost. Trust your eyes on the wall view" + (isBox() ? "" : ", not the score") + ". A silhouette of the same subject works far better.", ask: { label: "How to get one", job: "tips" } });
  if (isBox()) return list.concat(boxPictureChecks(p.picture_checks), boxPlateCheck(p.print));
  p.picture_checks.forEach(function (c) {
    // The test lamp's place is fixed on purpose. A button only where it can help.
    if (c.id === "covered" && state.testLamp) return;
    var button = c.clear ? { label: "Move the lamp aside", job: "clear", offset: c.clear } : c.id === "lamp_spot" && state.offset && !state.testLamp ? { label: "Find a dark spot", job: "spot" } : null;
    list.push(button ? Object.assign({ ask: button }, c) : c);
  });
  var dark = darkShare(), percent = Math.round(dark * 100) + "% of the lit area is shadow.", plan = p.print;
  if (dark < MIN_DARK) list.push({ id: "dark", title: "Hardly any shadow", status: "warn", text: percent + " Use a bolder picture, or swap light and shadow in step 1." });
  if (dark > MAX_DARK) list.push({ id: "dark", title: "Hardly any light", status: "warn", text: percent + " Swap light and shadow in step 1, or pick a picture with more white around the subject." });
  if (p.fit.score < FAIR_FIT && !state.testLamp) list.push({ id: "match", title: "Match with your picture", status: "warn", text: "Only " + Math.round(p.fit.score * 100) + "% survives. A better lamp position or shape often helps; a simpler picture always does.", ask: { label: "Auto setup", job: "auto" } });
  if (!plan.fits) list.push({ id: "plate", title: "Too big for this plate", status: "warn", text: tooBigText(plan) });
  else list.push({ id: "plate", title: "Fits your printer", status: "ok", text: plateText(plan) });
  return list;
}
var PART_WORDS = { base: "the base", cap: "the cap", strip: "the folding strip" };
function tooBigText(plan) {
  var words = plan.too_big.map(function (part) { return PART_WORDS[part]; }), last = words.pop(), names = words.length ? words.join(", ") + " and " + last : last;
  var advice = plan.too_big.indexOf("strip") < 0 ? "Another shape may have a smaller base and cap." : plan.too_big.length > 1 ? "This lamp needs a larger printer." : "Pick a shape with shorter panels or the 30 mm distance.";
  return names.charAt(0).toUpperCase() + names.slice(1) + (plan.too_big.length > 1 ? " do" : " does") + " not fit this printer's plate. " + advice;
}
function plateText(plan) {
  if (!plan.fits) return tooBigText(plan);
  var pieces = plan.pieces.length, parts = pieces === 1 ? "Base, cap and one folding strip" : "Base, cap and the strip in " + pieces + " pieces, joined with a drop of glue";
  return parts + (plan.one_plate ? ", all on one plate." : ", on two plates.");
}
// The test lamp draws lines too thin to print on purpose, so losing them is no fault of the picture.
function testLampCheck(c) { return state.testLamp && !isBox() && c.id === "lost" ? Object.assign({}, c, { status: "ok", text: TEST_LINES_LOST }) : c; }
function fillRows(box, list) { box.innerHTML = ""; list.forEach(function (c) { box.appendChild(checkRow(c)); }); }
function showChecks(p) {
  var own = pageChecks(p), panels = p.checks.map(testLampCheck), look = panels.concat(own).filter(function (c) { return c.status === "warn"; }).length;
  el("check_summary").textContent = look === 0 ? isBox() ? "The checks found nothing to fix." : "Nothing to fix. This lamp is ready to print." : look === 1 ? "One thing is worth a look before you print." : look + " things are worth a look before you print.";
  el("check_summary").className = look ? "look" : "ready";
  fillRows(el("page_checks"), own); fillRows(el("checks"), panels);
  thingsToLook = look; showBar();
}
function filamentWarning() {
  if (isColorPlate()) return "Choose the photo’s four filaments";
  return plateMaterial() === DARK_MATERIAL ? "Filament color is too pale" : "This plate needs white filament";
}
// The bar stays in sight, so it says what steps 4 and 5 would say further down.
function showBar() {
  var wrong = el("filament_note").className === "warn", target = thingsToLook || !wrong ? "step_check" : "step_print";
  el("bar_check").textContent = thingsToLook === 1 ? "1 thing to look at" : thingsToLook ? thingsToLook + " things to look at" : wrong ? filamentWarning() : isBox() ? "Checks passed" : "Ready to print";
  el("bar_check").className = thingsToLook || wrong ? "look" : "ready"; el("bar_check").dataset.target = target;
}
el("bar_check").addEventListener("click", function () { el(el("bar_check").dataset.target).scrollIntoView({ block: "start", behavior: "smooth" }); });
// The flat walls hold only what prints, and the front none of it. A detail that is not there can be shown on the room wall alone.
function showWhereItIs() {
  var inFront = FRONT_VIEWS.indexOf(state.view) >= 0;
  if (highlightItems().some(function (item) { return inFront || state.view === "parts" && !item.part; })) { markOn("view", "wall"); setView("wall"); }
}
el("step_check").addEventListener("click", function (e) {
  var b = e.target.closest("button"); if (!b) return;
  if (b.dataset.show) { state.highlight = state.highlight === b.dataset.show ? null : b.dataset.show; showWhereItIs(); showChecks(preview); redraw(); }
  else if (b.dataset.ask === "tips") { el("tips").open = true; el("tips").scrollIntoView({ block: "center" }); }
  else if (b.dataset.ask === "fitbox") { b.disabled = true; fitBoxToPicture(); }
  else if (b.dataset.ask === "spot") { b.disabled = true; findDarkSpot(); }
  else if (b.dataset.ask === "clear") { b.disabled = true; state.offset = preview.picture_checks.filter(function (c) { return c.clear; })[0].clear; request(); }
  else if (b.dataset.ask) { b.disabled = true; ask(b.dataset.ask); }
  else if (b.dataset.fix) { Object.assign(isBox() ? state.box : state.fixes, JSON.parse(b.dataset.fix)); b.disabled = true; b.textContent = "Applying..."; request(); }
});

// ---- Filament: the walls are 2 mm, so only a dark, opaque one keeps the light in
function luma(hex) { var n = parseInt(String(hex).replace("#", "").slice(0, 6), 16); return isNaN(n) ? 0 : 0.299 * (n >> 16) + 0.587 * (n >> 8 & 255) + 0.114 * (n & 255); }
function fillFilaments(list) {
  var keep = filamentChosen && list.some(function (f) { return String(f.slot) === String(el("filament").value); }) ? el("filament").value : null, darkest = null;
  filamentChosen = !!keep;                            // a filament that left the project is no choice any more
  el("filament").innerHTML = "";
  list.forEach(function (f) {
    var o = document.createElement("option"); o.value = f.slot; o.textContent = f.slot + ": " + f.name; o.dataset.color = f.color; el("filament").appendChild(o);
    if (!darkest || luma(f.color) < luma(darkest.color)) darkest = f;
  });
  if (keep) el("filament").value = keep; else if (darkest) el("filament").value = darkest.slot;
  fillColorSlots(list); showFilamentNote(); if (previewIsCurrent()) showBar(); refreshAdd();   // a slot the project no longer has is empty again
}

// ---- The open project: the reader adds filaments or picks another printer in Prepare while this tab stays open
var PROJECT_ASK_MS = 500;                          // one return is reported up to three times; they make one question
var projectAsked = false, shownFilaments = "", shownPrinter = "";
/** Takes what OrcaSlicer holds now. What did not change is not touched, so an open list stays open. */
function takeProject(m) {
  var filaments = JSON.stringify(m.filaments), printer = JSON.stringify([m.nozzle_mm, m.bed]), another = shownPrinter && shownPrinter !== printer;
  if (filaments !== shownFilaments) fillFilaments(m.filaments);
  shownFilaments = filaments; shownPrinter = printer; state.nozzle = m.nozzle_mm;
  el("nozzle_note").textContent = "Nozzle " + m.nozzle_mm + " mm, from the printer profile. Thin lines are judged against two of its lines.";
  if (another && picture) changed();
}
function askProject() {
  if (projectAsked || document.visibilityState === "hidden") return;
  projectAsked = true; setTimeout(function () { projectAsked = false; }, PROJECT_ASK_MS);
  send({ cmd: "project" });
}
// Which of these OrcaSlicer's tab reports depends on how the reader comes back; the pointer always has to come in to press Add.
document.addEventListener("visibilitychange", askProject);
window.addEventListener("focus", askProject);
document.documentElement.addEventListener("pointerenter", askProject);
/** Why a filament this bright does not suit the chosen plate; empty if it does. */
function filamentFault(brightness) {
  if (isColorPlate()) return slotProblem();
  if (plateMaterial() !== DARK_MATERIAL) return brightness < WHITE_LUMA ? "This plate needs white filament. Load it, purge until clean, then choose it here." : "";
  return brightness > SEE_THROUGH_LUMA ? "This color lets light through the walls, which washes the shadow out. Load black, or the darkest matte filament you have." : "";
}
function filamentPraise() {
  if (isColorPlate()) return SLOTS_READY;
  return plateMaterial() === DARK_MATERIAL ? "Dark and opaque is right: the walls must stop the light." : "White is right for this plate.";
}
function showFilamentNote() {
  el("filament_field").hidden = isColorPlate();   // that plate takes its filaments from the four slots
  var chosen = el("filament").selectedOptions[0], color = chosen ? chosen.dataset.color : FALLBACK_COLOR, fault = filamentFault(luma(color));
  el("swatch").style.background = color; el("filament_note").className = fault ? "warn" : "ol-muted";
  el("filament_note").textContent = fault || filamentPraise();
}
function showFilament() { showFilamentNote(); showBar(); }
el("filament").addEventListener("change", function () { filamentChosen = true; showFilament(); });

// ---- Size: typed in the chosen unit, kept in cm; the presets are cm values
function syncSizeInput() {
  el("width").value = state.unit === "in" ? fmt(state.widthCm / CM_PER_INCH, 1) : fmtCm(state.widthCm);
  el("width").step = state.unit === "in" ? "0.5" : "1";
  all("[data-cm]").forEach(function (b) { b.classList.toggle("on", Number(b.dataset.cm) === state.widthCm); b.textContent = inUnit(Number(b.dataset.cm)); });
  widthProblem = ""; showSizeNote(""); allowAdd();   // the box shows the size that is built again
}
// Inches are rounded inward, so that both ends can be typed as they are shown.
function limitWords() {
  if (state.unit !== "in") return inUnit(limits.min_cm) + " to " + inUnit(limits.max_cm);
  return fmt(Math.ceil(limits.min_cm / CM_PER_INCH * 10) / 10, 1) + " in to " + fmt(Math.floor(limits.max_cm / CM_PER_INCH * 10) / 10, 1) + " in";
}
function showSizeNote(problem) {
  el("size_note").className = problem ? "error" : "ol-muted";
  el("size_note").textContent = problem || (limits ? "From " + limitWords() + ". " : "") + "Smaller is sharper and brighter.";
}
function widthFault(cm) {
  if (limits) return cm >= limits.min_cm && cm <= limits.max_cm ? "" : "Pick a width from " + limitWords() + ".";
  return cm > 0 ? "" : "Pick a width above zero.";
}
function takeWidth(cm) { state.widthCm = cm; syncSizeInput(); changed(); }
function tenths(cm) { return Math.round(cm * 10) / 10; }
function readWidth() {
  var typed = Number(el("width").value), cm = tenths(state.unit === "in" ? typed * CM_PER_INCH : typed);
  widthProblem = widthFault(cm);
  if (widthProblem) { showSizeNote(widthProblem); allowAdd(); } else takeWidth(cm);
}
// A preset that does not fit changes nothing: the box keeps what it shows.
function pickPreset(cm) { var fault = widthFault(cm); if (fault) showSizeNote(fault); else takeWidth(cm); }
el("width").addEventListener("change", readWidth);
el("unit").addEventListener("change", function () { state.unit = el("unit").value; syncSizeInput(); if (preview && !isBox()) { showNumbers(preview); redraw(); } });
all("[data-cm]").forEach(function (b) { b.addEventListener("click", function () { pickPreset(Number(b.dataset.cm)); }); });

function markOn(attr, value) { all("[data-" + attr + "]").forEach(function (b) { b.classList.toggle("on", b.dataset[attr] === String(value)); }); }
function segment(attr, apply) { all("[data-" + attr + "]").forEach(function (b) { b.addEventListener("click", function () { markOn(attr, b.dataset[attr]); apply(b.dataset[attr]); }); }); }
segment("height", function (v) { state.lightHeight = Number(v); changed(); });
segment("window", function (v) { state.windowMm = Number(v); changed(); });
segment("shape", function (v) { setShape(v); changed(); });
segment("frame", function (v) { state.frame = v; changed(); });
segment("view", setView);

// ---- The four shapes: the simulated wall of each, for exactly the settings on screen. They are worked out one by one
// while the page is idle, so a change never waits for more than one of them.
function settingsKey() { return keyWithout(["shape"]); }
function card(shape) { return document.querySelector("[data-shape=" + shape + "]"); }
function paintCard(shape, glow, words) {
  var ctx = card(shape).querySelector("canvas").getContext("2d"), size = ctx.canvas.width;
  if (glow) { drawLight(ctx, glow); drawLamp(ctx, shape, size / 2, size / 2, glow.base_radius * size / (2 * glow.half_mm)); } else drawShapeIcon(ctx, shape);
  card(shape).querySelector("span").textContent = words;
}
function plainCards() {
  Object.keys(SHAPE_NAMES).forEach(function (shape) { paintCard(shape, null, SHAPE_SIDES[shape] + " panels"); card(shape).classList.remove("best"); });
  el("gallery_note").textContent = "";
}
// With the box chosen nothing is compared, so a tile without its answer goes back to its plain drawing.
function restCards() { Object.keys(SHAPE_NAMES).forEach(function (shape) { if (!gallery || !gallery.shapes[shape]) paintCard(shape, null, SHAPE_SIDES[shape] + " panels"); }); }
function percentFit(score) { return Math.round(score * 100) + "% fit"; }
function glowOf(source, base64) { return { bytes: bytesOf(base64), cells: source.cells, half_mm: source.half_mm, base_radius: source.base_radius, led_height: source.led_height }; }
function missingShapes() { return Object.keys(SHAPE_NAMES).filter(function (shape) { return !gallery.shapes[shape]; }); }
function compareLater(delay) { clearTimeout(compareTimer); compareTimer = setTimeout(compareNext, delay); }
function compareNext() {
  if (isBox() || waiting || pending || queued || !gallery || gallery.key !== settingsKey() || !missingShapes().length) return;
  start("gallery");
}
function keepShape(shape, found) { if (comparing.gallery === gallery) { gallery.shapes[shape] = found; if (!isBox()) paintShapes(); } }
function bestShape() {
  var percent = function (shape) { var g = gallery.shapes[shape]; return g && g.usable ? Math.round(g.score * 100) : -1; };
  return Object.keys(SHAPE_NAMES).reduce(function (best, shape) { return percent(shape) > percent(best) ? shape : best; }, state.shape);
}
function shapeWords(g, best) { return g.score === null ? g.words : percentFit(g.score) + (g.usable ? best ? ", best" : "" : ", too big"); }
function paintShapes() {
  var left = missingShapes().length, best = left ? null : bestShape();
  Object.keys(SHAPE_NAMES).forEach(function (shape) {
    var g = gallery.shapes[shape];
    if (g) paintCard(shape, g.glow, shapeWords(g, shape === best)); else card(shape).querySelector("span").textContent = COMPARING;
    card(shape).classList.toggle("best", shape === best);
  });
  el("gallery_note").textContent = left ? "Trying your picture on every shape..." : !gallery.shapes[best].usable ? "None of the shapes works at this size."
    : "Best fit here: " + SHAPE_NAMES[best] + (best === state.shape ? ", the one you have." : ". Click it to use it.");
}
function showGallery(shapes) {
  shapes.forEach(function (g) {
    var glow = g.thumb ? glowOf(g.thumb, g.thumb.light) : null;
    keepShape(g.shape, { score: g.score, glow: glow, usable: g.score !== null && g.fits_bed, words: "not at this size" });
  });
}
function syncCards(p) {
  var key = settingsKey();
  if (!gallery || gallery.key !== key) gallery = { key: key, shapes: {} }; // the last walls stay until the new ones are ready
  gallery.shapes[state.shape] = { score: p.fit.score, glow: light, usable: p.print.fits };
  paintShapes();
}

// Saved lamps: the picture's grid and every setting that changes the lamp.
function currentSettings() {
  var m = message("preview"), keep = {};
  ["circle_cm", "window_mm", "light_height_mm", "shape", "frame", "threshold", "invert", "offset", "bar_mm", "min_line_mm", "drop_faint", "box"].forEach(function (k) { if (m[k] !== undefined) keep[k] = m[k]; });
  keep.unit = state.unit; keep.test_lamp = !!state.testLamp; keep.test_lamp_moved = !!state.testLampMoved; return keep;
}
function showLamps(list) {
  el("library").hidden = !list.length; el("saved").innerHTML = "";
  list.forEach(function (lamp) { var o = document.createElement("option"); o.value = lamp.id; o.textContent = lamp.name + " (" + (lamp.shape === BOX_SHAPE ? BOX_NAME : SHAPE_NAMES[lamp.shape || "octagon"]) + ", " + new Date(lamp.saved * 1000).toLocaleDateString() + ")"; el("saved").appendChild(o); });
}
function restoreLamp(lamp) {
  var set = lamp.settings;
  el("auto_changes").innerHTML = "";      // the list belonged to the picture before this one
  beginPictureLoad(); pictureOpened();    // and a file that is still being read is not this lamp's picture, which is here already
  sidesTyped = sidesTyped && !set.box; usePicture(lamp.picture); state.photo = !picture.alpha && looksLikePhoto(bytesOf(picture.gray)); state.testLamp = !!set.test_lamp; state.testLampMoved = !!set.test_lamp_moved;
  state.widthCm = set.circle_cm; state.unit = set.unit || "cm"; el("unit").value = state.unit;
  state.windowMm = set.window_mm; state.lightHeight = set.light_height_mm; state.frame = set.frame; state.offset = set.offset;
  if (set.box) { sidesTyped = true; setBox(Object.assign({ min_line_mm: null }, set.box)); }
  restoreFront(lamp.front); setShape(set.shape);
  state.fixes = {}; ["bar_mm", "min_line_mm", "drop_faint"].forEach(function (k) { if (set[k] !== undefined && set[k] !== null && set[k] !== false) state.fixes[k] = set[k]; });
  el("auto_cutoff").checked = set.threshold === null; if (set.threshold !== null) el("cutoff").value = set.threshold; el("invert").checked = !!set.invert;
  markOn("window", set.window_mm); markOn("height", set.light_height_mm); markOn("frame", set.frame);
  el("lamp_name").value = lamp.name; el("picture_notes").textContent = "Opened " + lamp.name + "." + (state.testLamp ? " " + testLampNote() : "");
  syncTestLamp();
  lastSample = null; markSample(null); showSteps();
  syncSizeInput(); request();
}
var libraryDid = "";                                // what the click that changed the list of saved lamps did
// The last size that worked is not the one on screen, so it must not be saved in its place.
el("save_lamp").addEventListener("click", function () {
  var problem = isBox() ? boxProblem || (hasFront() && front.loading ? "The front photo is still opening." : "") : widthProblem;
  if (problem) { el("save_note").textContent = "Not saved. " + problem; return; }
  libraryDid = "Saved. Open it again from step 1.";
  if (picture) send(Object.assign({ cmd: "save", name: el("lamp_name").value, settings: currentSettings(), picture: picture }, hasFront() ? { front: message("save").front } : {}));
});
el("open_saved").addEventListener("click", function () { if (el("saved").value) send({ cmd: "open", id: el("saved").value }); });
el("delete_saved").addEventListener("click", function () { libraryDid = "Deleted."; if (el("saved").value) send({ cmd: "delete", id: el("saved").value }); });
function describeChange(c) {
  return c.fix ? c.what + ": " + c.from + ". Fixed with \"" + c.to + "\" for " + c.why + "." : c.what + ": " + c.from + " to " + c.to + ". Why: " + c.why + ".";
}
function applyAuto(m) {
  var set = m.set;
  setShape(set.shape); state.lightHeight = set.light_height_mm; state.offset = set.offset;
  ["bar_mm", "min_line_mm", "drop_faint"].forEach(function (k) { if (set[k] !== null && set[k] !== false) state.fixes[k] = set[k]; });
  markOn("height", set.light_height_mm);
  var list = el("auto_changes"); list.innerHTML = "";
  if (!m.changes.length) { var none = document.createElement("li"); none.textContent = "Nothing to change: no tried setting raised the fit."; list.appendChild(none); }
  m.changes.forEach(function (c) { var li = document.createElement("li"); li.textContent = describeChange(c); list.appendChild(li); });
  autoDone();
}
function autoDone() { el("auto").textContent = "Auto setup"; syncTestLamp(); }

// ---- The test lamp is a fixed reference: its lamp stays at the picture's middle, so nothing may move it for you
var AUTO_NOTE = el("auto_note").textContent, TEST_LAMP_OFF = "Off for the test lamp: it is a fixed reference, with the lamp at the picture's middle.";
function syncTestLamp() {
  el("auto_place").disabled = !!state.testLamp; el("auto").disabled = isBox() || !!state.testLamp;
  el("auto_place").title = state.testLamp ? TEST_LAMP_OFF : ""; el("auto_note").textContent = isBox() ? BOX_AUTO_OFF : state.testLamp ? TEST_LAMP_OFF : AUTO_NOTE;
}
// Its lines are fixed shares of the shadow width, so their wall widths follow the size.
function testLampNote() {
  if (isBox()) return BOX_TEST_NOTE;
  var mm = TEST_WIDTHS.map(function (w) { return fmt(w * state.widthCm * 10 / TEST_SPAN, 1); }).join(", ");
  if (state.testLampMoved) return "Moved off the middle: this is no longer the standard test lamp, so the wall will not match the description below. Load the Test lamp again to put the lamp back at the middle.";
  return "Test lamp: print it, light it in a dark room and compare the wall with the \"On the wall\" view. Upper left, lines running outward; upper right, arcs running around the lamp: " + mm + " mm wide at this shadow width. Lower left, a straight edge for sharpness; lower right, floating dots held by bars. The narrowest of each you can still see on the wall shows how far the simulation holds for your printer, light and wall.";
}
var TEST_LAMP_OFFSET = [0, 0];  // the pattern is drawn around the picture's middle
el("test_lamp").addEventListener("click", function () { if (isBox()) setShape("octagon"); startPicture("test"); el("picture_notes").textContent = testLampNote(); loadImage(TEST_LAMP, 1, TEST_LAMP_OFFSET); });
el("cutoff").addEventListener("input", function () { el("auto_cutoff").checked = false; changed(); });
["auto_cutoff", "invert"].forEach(function (id) { el(id).addEventListener("change", changed); });
el("guide_print").addEventListener("click", function () { window.print(); });
function showGuide(open) { el("guide").hidden = !open; document.body.style.overflow = open ? "hidden" : ""; } // one scroll bar at a time
el("guide_close").addEventListener("click", function () { showGuide(false); });
document.addEventListener("keydown", function (e) { if (e.key === "Escape") showGuide(false); });

// ---- Answers
function showPreview(m) {
  preview = m.preview; shownKey = sentKey;
  if (isBox()) showBoxPreview(); else showKitPreview();
  showChecks(preview); showWarnings(m.warnings); redraw();
  if (!placing && !statusStays) { status(""); el("next").hidden = true; }
  statusStays = false;
  ["guide_button", "save_lamp"].forEach(function (id) { el(id).disabled = false; });
  allowAdd(); if (!isBox() && widthProblem) readWidth();     // the new settings may allow the width in the box
}
function showKitPreview() {
  limits = preview.size; codes = bytesOf(preview.fit.codes); wallCache = { fields: null, layers: {} }; shownSample = sentSample; state.offset = state.offset && preview.center;
  light = { bytes: bytesOf(preview.fit.light), cells: preview.fit.cells, half_mm: preview.fit.half_mm, base_radius: preview.base_radius, led_height: preview.led_height };
  if (state.testLamp) el("picture_notes").textContent = testLampNote();
  showNumbers(preview); syncCards(preview);
  drawPlate(el("plate").getContext("2d"), preview.print); el("plate_note").textContent = plateText(preview.print);
}
// The file is only sent: OrcaSlicer loads it, or first asks how to open it, so "on the plate" waits for the parts.
function showAdded(m) {
  showWarnings(m.warnings); el("next").hidden = true;
  if (m.plate !== "sent") { status("Saved to " + m.path + ". Open it with File > Import" + (adding.box ? " on an empty plate, then choose the next plate in step 5." : ".")); return; }
  setPlacing(Object.assign({ asksLeft: PLACED_ASKS }, adding));
  status(hasFront() ? "Sent " + placing.plate + " to OrcaSlicer. Check the plate before slicing." + (m.plate_in_use ? " " + BOX_QUESTION_HELP : "")
    : m.plate_in_use ? "Sent to OrcaSlicer. " + (placing.box ? BOX_QUESTION_HELP : QUESTION_HELP) : "Sent to OrcaSlicer, waiting for the parts...");
  askPlaced();
}
// A box's next plate waits for this one: two files under OrcaSlicer's one question would get mixed up.
function setPlacing(sent) { placing = sent; allowAdd(); }
el("stop_waiting").addEventListener("click", function () { clearTimeout(placedTimer); setPlacing(null); status(BOX_CANCELED); });
function askPlaced() { clearTimeout(placedTimer); placedTimer = setTimeout(function () { send({ cmd: "placed" }); }, PLACED_ASK_MS); }
function showPlaced(m) {
  if (!placing) return;
  var sent = placing;
  if (m.arrived === null) { setPlacing(null); status(sent.box ? boxUnseenHelp(sent) : UNSEEN_HELP); return; }
  if (m.arrived && sent.box) { setPlacing(null); boxPlateArrived(sent, m); return; }
  if (m.arrived) {
    status(m.stacked ? STACKED_HELP : placing.done, m.stacked); el("next").hidden = m.stacked; setPlacing(null);
    if (!m.stacked) el("next").scrollIntoView({ block: "center", behavior: "smooth" });
    return;
  }
  placing.asksLeft -= 1;
  if (placing.asksLeft > 0) { askPlaced(); return; }
  setPlacing(null); status(sent.box ? boxMissingHelp(sent) : "The lamp's parts did not show up on the plate. Look there first; if they are missing, press Add to plate to try again.", true);
}
// A file that could not be written comes with its own whole sentence (kind "storage"), so nothing is put in front of it.
function addErrorText(m) { return hasFront() && m.kind !== STORAGE_ERROR ? FRONT_SEND_FAILED + " " + m.message : m.message; }
function showError(m) {
  if (m.cmd === "svg") { if (m.load !== pictureLoad) return; pictureOpened(); keepPicture(); }   // about a file picked before the newest one, or the end of this one
  if (m.cmd === job && m.cmd !== "add" && outdated()) { dropAnswer(); return; }
  if (m.cmd === "svg" || m.cmd === "preview") showWarnings([m.message], true); else status(m.cmd === "add" ? addErrorText(m) : m.message, true);
  if (m.cmd === "preview") {
    if (queued === "add") status("Nothing was added. " + m.message, true); else if (statusStays) status("");
    statusStays = false; queued = null; if (isBox()) showBoxFailed(m.message); else { limits = null; if (preview) showChecks(preview); } }
  if (m.cmd === "add" && isBox()) { statusStays = true; pending = true; }   // the printer may have changed: work the plates out again
  if (m.cmd === "gallery") { keepShape(comparing.shape, { score: null, glow: null, usable: false, words: "could not be tried" }); answered(); return; }
  if (m.cmd === "auto") { autoDone(); el("auto_note").textContent = m.message; }
  if (m.cmd === "guide") el("guide_button").disabled = false;
  allowAdd();
  if (m.cmd === job) answered();
}
/** Ends a job whose answer is for other settings than the ones on screen. */
function dropAnswer() {
  if (job === "preview") statusStays = false;
  if (job === "auto") { autoDone(); if (!isBox() && !state.testLamp) el("auto_note").textContent = AUTO_DROPPED; }
  if (job === "guide") el("guide_button").disabled = !preview;
  allowAdd(); answered();
}
window.orca.onMessage(function (m) {
  if (m.type === "init") {
    takeProject(m); showLamps(m.lamps || []);
  } else if (m.type === "project") { takeProject(m);
  } else if (m.type === "svg") { if (m.load === pictureLoad) { el("picture_notes").textContent = m.notes.join(" "); loadImage(svgDataUrl(svgText), m.aspect); }   // else: about a file picked before the newest one
  } else if (["preview", "auto", "guide"].indexOf(m.type) >= 0 && outdated()) { dropAnswer();
  } else if (m.type === "preview") { if (sentPictureId === pictureId) showPreview(m); answered(); // an answer for the picture before this one is dropped
  } else if (m.type === "lamps") { showLamps(m.lamps); el("save_note").textContent = libraryDid;
  } else if (m.type === "lamp") { restoreLamp(m.lamp);
  } else if (m.type === "auto") { applyAuto(m); pending = true; answered();
  } else if (m.type === "guide") { el("guide_body").innerHTML = m.html; showGuide(true); el("guide").scrollTop = 0; el("guide_button").disabled = false; allowAdd(); answered();
  } else if (m.type === "gallery") { showGallery(m.shapes); answered();
  } else if (m.type === "busy") { setTimeout(sendAgain, DEBOUNCE_MS);
  } else if (m.type === "occupied") { allowAdd(); if (addLampIsCurrent()) showBeforeAdd(m); else status(CHANGED_BEFORE_ADD); answered();
  } else if (m.type === "built") {   // never hand over a build whose design, filament or plate changed in flight; Python checks what is sent once more
    if (addIsCurrent()) send(Object.assign({ cmd: "send" }, addChoice())); else { send({ cmd: "discard" }); status(CHANGED_BEFORE_ADD); dropAnswer(); }
  } else if (m.type === "added") { allowAdd(); showAdded(m); answered();
  } else if (m.type === "placed") { showPlaced(m);
  } else if (m.type === "error") showError(m);
});
wireBox(); syncSizeInput(); plainCards(); drawExample();
send({ cmd: "init" });
