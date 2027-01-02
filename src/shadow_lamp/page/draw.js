// Drawing only: every function gets a canvas context and the numbers Python sent, and keeps no state.
var WALL_DARK = [26, 23, 21], WARM_LIGHT = [255, 212, 148], PAPER = [236, 228, 214], INK = [30, 26, 24], LOST = [217, 130, 43], EXTRA = [74, 127, 208], BOTH_DARK = [58, 53, 50], DRAG_LIGHT = [176, 160, 132];
var VIEW_SPAN = 2.3;             // the view is this many lit radii wide
var DISPLAY_CURVE = 0.25;        // an eye used to the dark sees the falling brightness much flatter than it is
var EDGE_FADE = 0.12;
var SHAPE_SIDES = { square: 4, hexagon: 6, octagon: 8, round: 24 };

function rgb(color, alpha) { return alpha === undefined ? "rgb(" + color.join(",") + ")" : "rgba(" + color.join(",") + "," + alpha + ")"; }
function bytesOf(base64) { var raw = atob(base64), out = new Uint8Array(raw.length); for (var i = 0; i < raw.length; i++) out[i] = raw.charCodeAt(i); return out; }
function brightness(r, h) { var c = h / Math.hypot(h, r); return Math.pow(c, 4); }

// Fills the whole canvas from a cells x cells grid; colorAt(index, x, y) returns [r, g, b].
function drawGrid(ctx, cells, colorAt, smooth) {
  var img = ctx.createImageData(cells, cells), grid = document.createElement("canvas");
  for (var i = 0; i < cells * cells; i++) {
    var color = colorAt(i, i % cells, Math.floor(i / cells));
    img.data[4 * i] = color[0]; img.data[4 * i + 1] = color[1]; img.data[4 * i + 2] = color[2]; img.data[4 * i + 3] = 255;
  }
  grid.width = grid.height = cells; grid.getContext("2d").putImageData(img, 0, 0);
  ctx.imageSmoothingEnabled = smooth; ctx.imageSmoothingQuality = "high";
  ctx.drawImage(grid, 0, 0, ctx.canvas.width, ctx.canvas.height);
}
// `glow`: {bytes, cells, half_mm, base_radius, led_height}: the simulated light, 255 where the LED is fully in sight.
function drawLight(ctx, glow) {
  var n = glow.cells, near = brightness(glow.base_radius, glow.led_height), mm = 2 * glow.half_mm / n;
  drawGrid(ctx, n, function (i, x, y) {
    var r = Math.max(glow.base_radius, Math.hypot(x + 0.5 - n / 2, y + 0.5 - n / 2) * mm);
    var level = glow.bytes[i] / 255 * Math.pow(brightness(r, glow.led_height) / near, DISPLAY_CURVE);
    return WALL_DARK.map(function (dark, k) { return dark + (WARM_LIGHT[k] - dark) * level; });
  }, true);
  fadeEdges(ctx);
}
// The wall goes on past the drawing: let it sink into the dark instead of ending at a hard edge.
function fadeEdges(ctx) {
  var w = ctx.canvas.width, h = ctx.canvas.height, wide = w * EDGE_FADE;
  [[0, 0, wide, 0], [w, 0, w - wide, 0], [0, 0, 0, wide], [0, h, 0, h - wide]].forEach(function (line) {
    var fade = ctx.createLinearGradient(line[0], line[1], line[2], line[3]);
    fade.addColorStop(0, rgb(WALL_DARK, 1)); fade.addColorStop(1, rgb(WALL_DARK, 0));
    ctx.fillStyle = fade; ctx.fillRect(0, 0, w, h);
  });
}
// The picture and the simulated shadow at the canvas's own resolution. Python sends how much of each cell is covered, so
// a smooth enlargement cut at the halfway level follows the outline instead of the cells.
// Colors in the order [light in both, dark in both, dark only in the picture, dark only on the wall].
var WALL_PAINTS = { picture: [PAPER, INK, INK, PAPER], difference: [PAPER, BOTH_DARK, LOST, EXTRA], drag: [DRAG_LIGHT, WALL_DARK, WALL_DARK, DRAG_LIGHT] };
function squareCanvas(size) { var canvas = document.createElement("canvas"); canvas.width = canvas.height = size; return canvas; }
function wallFields(pictureBytes, lightBytes, cells, size) {
  var ctx = squareCanvas(size).getContext("2d", { willReadFrequently: true });
  drawGrid(ctx, cells, function (i) { return [pictureBytes[i], 255 - lightBytes[i], 0]; }, true);
  return ctx.getImageData(0, 0, size, size);
}
function wallLayer(fields, cells, mode) {
  var size = fields.width, gain = size / cells, paint = WALL_PAINTS[mode], from = fields.data, layer = squareCanvas(size), ctx = layer.getContext("2d");
  var img = ctx.createImageData(size, size), to = img.data;
  var sharp = function (byte) { return Math.max(0, Math.min(1, (byte / 255 - 0.5) * gain + 0.5)); };
  for (var i = 0; i < from.length; i += 4) {
    var dark = sharp(from[i]), shadow = sharp(from[i + 1]);
    for (var k = 0; k < 3; k++) to[i + k] = (1 - dark) * ((1 - shadow) * paint[0][k] + shadow * paint[3][k]) + dark * (shadow * paint[1][k] + (1 - shadow) * paint[2][k]);
    to[i + 3] = 255;
  }
  ctx.putImageData(img, 0, 0);
  return layer;
}

// The lit area: the circle, or the picture's rectangle around the lamp (y up on the wall).
function litPath(ctx, p, s, cx, cy) {
  ctx.beginPath();
  if (p.frame.kind === "rectangle") { var r = p.frame.rect; ctx.rect(cx + r[0] * s, cy - r[3] * s, (r[2] - r[0]) * s, (r[3] - r[1]) * s); }
  else ctx.arc(cx, cy, p.frame_radius * s, 0, 2 * Math.PI);
}
function drawLitEdge(ctx, p, s, cx, cy) {
  ctx.save(); ctx.strokeStyle = rgb(PAPER, 0.28); ctx.lineWidth = 1.5; ctx.setLineDash([5, 9]); litPath(ctx, p, s, cx, cy); ctx.stroke(); ctx.restore();
}
// A flat side faces down, as panel 1 does at the notch.
function polygon(ctx, sides, cx, cy, r) {
  ctx.beginPath();
  for (var k = 0; k < sides; k++) { var a = Math.PI / 2 + Math.PI / sides + 2 * Math.PI * k / sides; ctx.lineTo(cx + r * Math.cos(a), cy + r * Math.sin(a)); }
  ctx.closePath();
}
function drawLamp(ctx, shape, cx, cy, r) {
  ctx.fillStyle = "#57504a"; ctx.beginPath(); ctx.arc(cx, cy, r, 0, 2 * Math.PI); ctx.fill();
  ctx.fillStyle = "#37322e"; polygon(ctx, SHAPE_SIDES[shape], cx, cy, r * 0.84); ctx.fill();
}
// "50 cm" between two ticks, under the lit area.
function drawWidth(ctx, text, half, cx, y) {
  ctx.save(); ctx.font = "600 24px " + getComputedStyle(document.body).fontFamily; ctx.textAlign = "center"; ctx.textBaseline = "middle";
  var gap = ctx.measureText(text).width / 2 + 14;
  ctx.strokeStyle = ctx.fillStyle = rgb(PAPER, 0.6); ctx.lineWidth = 1.5; ctx.beginPath();
  [-1, 1].forEach(function (side) { ctx.moveTo(cx + side * gap, y); ctx.lineTo(cx + side * half, y); ctx.moveTo(cx + side * half, y - 9); ctx.lineTo(cx + side * half, y + 9); });
  ctx.stroke(); ctx.fillText(text, cx, y); ctx.restore();
}
/** A line that was left out before the walls were traced is on no wall: only the room wall can show it. */
function onParts(items) { return items.filter(function (it) { return it.part; }); }
function drawRings(ctx, points, r) {
  ctx.save(); ctx.strokeStyle = "rgb(255,86,64)"; ctx.lineWidth = r / 5;
  points.forEach(function (pt) { ctx.beginPath(); ctx.arc(pt[0], pt[1], r, 0, 2 * Math.PI); ctx.stroke(); }); ctx.restore();
}

// The panels laid flat; holes show as light paper.
var FOLD_FILL = "#8d857b"; // the one-layer folds between the panels: closed, but not wall
var PART_PAPER = "#f7ecd6", PART_FILL = "#26221f";
var LABEL_BAND = 34, LABEL_FONT_PX = 20;  // room under the parts of a view that names them
function loopsPath(loops, at) {
  var path = new Path2D();
  loops.forEach(function (loop) { loop.forEach(function (pt, i) { var q = at(pt); if (i) path.lineTo(q[0], q[1]); else path.moveTo(q[0], q[1]); }); path.closePath(); });
  return path;
}
function labelParts(ctx, labels, xAt, y, color) {
  ctx.save(); ctx.font = "600 " + LABEL_FONT_PX + "px " + getComputedStyle(document.body).fontFamily; ctx.fillStyle = color; ctx.textAlign = "center"; ctx.textBaseline = "middle";
  labels.forEach(function (label) { ctx.fillText(label.text, xAt(label.x), y); }); ctx.restore();
}
function drawPart(canvas, view, items) {
  var ctx = canvas.getContext("2d"), w = canvas.width, margin = 6, s = (w - 2 * margin) / (view.right - view.left), h = Math.round((view.top - view.bottom) * s + 2 * margin);
  var at = function (pt) { return [margin + (pt[0] - view.left) * s, h - margin - (pt[1] - view.bottom) * s]; }, band = view.labels ? LABEL_BAND : 0;
  canvas.height = h + band; ctx.fillStyle = PART_PAPER; ctx.fillRect(0, 0, w, h + band);
  ctx.fillStyle = PART_FILL; ctx.fill(loopsPath(view.loops, at), "evenodd");
  ctx.fillStyle = FOLD_FILL; view.folds.forEach(function (fold) { ctx.fillRect(at([fold[0], 0])[0], margin, (fold[1] - fold[0]) * s, h - 2 * margin); });
  if (band) labelParts(ctx, view.labels, function (x) { return at([x, 0])[0]; }, h + band / 2 - margin / 2, PART_FILL);
  drawRings(ctx, onParts(items).map(function (it) { return at(it.part); }), 9);
}

// ---- The rectangular box
var BOX_VIEW_SPAN = 1.3;         // the view reaches this many half frames from its middle
var BOX_PARTS_MARGIN = 40, GLOW_STOPS = 8, BOX_RING_PX = 16;
var BOX_BACK = "#57504a", BOX_INSIDE = "#37322e", BOX_INSIDE_SHARE = 0.86;
// A bare LED lights the wall in every direction, past the frame too; it only fades with the distance.
function boxGlow(ctx, center, ledHeight, scale) {
  var reach = center * Math.SQRT2, glow = ctx.createRadialGradient(center, center, 0, center, center, reach);
  for (var i = 0; i <= GLOW_STOPS; i++) {
    var level = Math.pow(brightness(reach * i / GLOW_STOPS / scale, ledHeight), DISPLAY_CURVE);
    glow.addColorStop(i / GLOW_STOPS, rgb(WALL_DARK.map(function (dark, k) { return Math.round(dark + (WARM_LIGHT[k] - dark) * level); })));
  }
  return glow;
}
function centeredRect(half, share, center, scale) {
  var x = half[0] * share * scale, y = half[1] * share * scale; return [center - x, center - y, 2 * x, 2 * y];
}
function drawBoxWall(ctx, p, widthText, items) {
  var size = ctx.canvas.width, c = size / 2, s = c / (BOX_VIEW_SPAN * Math.max(p.frame_half[0], p.frame_half[1]));
  var at = function (pt) { return [c + pt[0] * s, c - pt[1] * s]; }, lowest = -p.frame_half[1];
  ctx.fillStyle = boxGlow(ctx, c, p.led_height, s); ctx.fillRect(0, 0, size, size); fadeEdges(ctx);
  ctx.fillStyle = rgb(WALL_DARK); ctx.fill(loopsPath(p.loops, at), "evenodd");
  p.loops.forEach(function (loop) { loop.forEach(function (pt) { lowest = Math.min(lowest, pt[1]); }); });
  [[BOX_BACK, 1], [BOX_INSIDE, BOX_INSIDE_SHARE]].forEach(function (layer) { var r = centeredRect(p.box_half, layer[1], c, s); ctx.fillStyle = layer[0]; ctx.fillRect(r[0], r[1], r[2], r[3]); });
  var frame = centeredRect(p.frame_half, 1, c, s);
  ctx.save(); ctx.strokeStyle = rgb(PAPER, 0.28); ctx.lineWidth = 1.5; ctx.setLineDash([5, 9]); ctx.strokeRect(frame[0], frame[1], frame[2], frame[3]); ctx.restore();
  drawWidth(ctx, widthText, p.frame_half[0] * s, c, Math.min(size - 20, at([0, lowest])[1] + 32));
  drawRings(ctx, items.map(function (it) { return at(it.wall); }), BOX_RING_PX);
}
function drawBoxParts(ctx, view, items) {
  var size = ctx.canvas.width, s = (size - 2 * BOX_PARTS_MARGIN) / (view.right - view.left), foot = size / 2 + (view.top - view.bottom) * s / 2;
  var at = function (pt) { return [BOX_PARTS_MARGIN + (pt[0] - view.left) * s, foot - (pt[1] - view.bottom) * s]; };
  ctx.fillStyle = PART_PAPER; ctx.fillRect(0, 0, size, size);
  ctx.fillStyle = PART_FILL; ctx.fill(loopsPath(view.loops, at), "evenodd");
  labelParts(ctx, view.labels, function (x) { return at([x, 0])[0]; }, foot + LABEL_BAND, PART_FILL);
  drawRings(ctx, onParts(items).map(function (it) { return at(it.part); }), BOX_RING_PX);
}
function drawBoxIcon(ctx) {
  var size = ctx.canvas.width, c = size / 2, glow = ctx.createRadialGradient(c, c, 0, c, c, c);
  glow.addColorStop(0, rgb(WARM_LIGHT, 0.95)); glow.addColorStop(1, rgb(WARM_LIGHT, 0.12));
  ctx.fillStyle = rgb(WALL_DARK); ctx.fillRect(0, 0, size, size);
  ctx.fillStyle = glow; ctx.fillRect(size * 0.06, size * 0.2, size * 0.88, size * 0.6);
  ctx.fillStyle = BOX_BACK; ctx.fillRect(size * 0.3, size * 0.36, size * 0.4, size * 0.28);
  ctx.fillStyle = BOX_INSIDE; ctx.fillRect(size * 0.34, size * 0.4, size * 0.32, size * 0.2);
}
// ---- The front panel
var FRONT_SHARE = 0.86;          // of the drawing, taken by the longer side of the bezel
var DAYLIGHT_WALL = "#cfc8bd", FRONT_BEZEL = "#2b2724", FRONT_FACE = "#f6f3ec", FRONT_OFF = "#3a3532", CROPPED_AWAY = "rgba(20,17,15,.68)";
/** The simulated light behind the photo as a picture. A white panel comes as brightness (255 is the brightest) and gets its
 *  warm color here; a color panel comes from Python as finished colors, three bytes for each pixel. */
function litCanvas(lit) {
  var grid = document.createElement("canvas"), colored = !!lit.rgb, bytes = bytesOf(colored ? lit.rgb : lit.lit); grid.width = lit.width; grid.height = lit.height;
  var ctx = grid.getContext("2d"), img = ctx.createImageData(lit.width, lit.height);
  for (var i = 0; i < lit.width * lit.height; i++) {
    for (var k = 0; k < 3; k++) img.data[4 * i + k] = colored ? bytes[3 * i + k] : Math.round(WARM_LIGHT[k] * bytes[i] / 255);
    img.data[4 * i + 3] = 255;
  }
  ctx.putImageData(img, 0, 0);
  return grid;
}
/** The lamp seen from the room. `lit` is missing without a photo; then the panel stays dark. */
function drawFrontPanel(ctx, sizes, view, lit) {
  var size = ctx.canvas.width, c = size / 2, s = size * FRONT_SHARE / Math.max(sizes.cover[0], sizes.cover[1]), daylight = view === "daylight";
  var bezel = centeredRect(sizes.cover, 1, c, s / 2), seen = centeredRect(sizes.visible, 1, c, s / 2), photo = centeredRect(sizes.art, 1, c, s / 2);
  ctx.fillStyle = daylight ? DAYLIGHT_WALL : rgb(WALL_DARK); ctx.fillRect(0, 0, size, size);
  ctx.fillStyle = FRONT_BEZEL; ctx.fillRect(bezel[0], bezel[1], bezel[2], bezel[3]);
  ctx.fillStyle = daylight ? FRONT_FACE : FRONT_OFF; ctx.fillRect(seen[0], seen[1], seen[2], seen[3]);
  if (daylight || !lit) return;
  ctx.save(); ctx.beginPath(); ctx.rect(seen[0], seen[1], seen[2], seen[3]); ctx.clip();
  ctx.imageSmoothingEnabled = true; ctx.imageSmoothingQuality = "high"; ctx.drawImage(litCanvas(lit), photo[0], photo[1], photo[2], photo[3]);
  ctx.restore();
}
/** The whole photo with what the panel leaves out darkened, and a dashed line around what the bezel leaves in sight. */
function drawFrontCrop(ctx, image, sizes) {
  var size = ctx.canvas.width, c = size / 2, s = size / Math.max(image.width, image.height), wide = image.width * s, high = image.height * s;
  ctx.clearRect(0, 0, size, size); ctx.drawImage(image, c - wide / 2, c - high / 2, wide, high);
  if (!sizes) return;
  var mm = Math.min(wide / sizes.art[0], high / sizes.art[1]), kept = centeredRect(sizes.art, 1, c, mm / 2), seen = centeredRect(sizes.visible, 1, c, mm / 2);
  ctx.save(); ctx.beginPath(); ctx.rect(c - wide / 2, c - high / 2, wide, high); ctx.rect(kept[0], kept[1], kept[2], kept[3]);
  ctx.fillStyle = CROPPED_AWAY; ctx.fill("evenodd");
  ctx.strokeStyle = rgb(LOST); ctx.lineWidth = 2; ctx.setLineDash([6, 5]); ctx.strokeRect(seen[0], seen[1], seen[2], seen[3]); ctx.restore();
}
// The parts of one plate where they will lie. Python packs them around the bed's middle, so their own middle is the bed's.
function drawBoxPlate(ctx, plan, batch) {
  var size = ctx.canvas.width, pad = 14, css = getComputedStyle(document.documentElement), s = (size - 2 * pad) / Math.max(plan.bed_mm[0], plan.bed_mm[1]);
  var wide = plan.bed_mm[0] * s, high = plan.bed_mm[1] * s, middle = plan.center;
  ctx.clearRect(0, 0, size, size);
  ctx.fillStyle = "rgba(128,128,128,.10)"; ctx.fillRect((size - wide) / 2, (size - high) / 2, wide, high);
  ctx.strokeStyle = css.getPropertyValue("--ol-line") || "#ccc"; ctx.lineWidth = 1; ctx.strokeRect((size - wide) / 2, (size - high) / 2, wide, high);
  ctx.font = "600 14px " + css.getPropertyValue("--orca-font"); ctx.textAlign = "center"; ctx.textBaseline = "middle";
  if (batch.tower_room) drawTowerRoom(ctx, size / 2, batch.tower_room.map(function (edge, i) { return (edge - middle[i % 2]) * s; }), css);
  var white = !!batch.material && batch.material !== "dark", fill = white ? FRONT_FACE : "#2b2724", ink = white ? "#2b2724" : "#f4ead8";
  batch.placements.forEach(function (at, i) {
    var w = batch.sizes_mm[i][0] * s, h = batch.sizes_mm[i][1] * s, x = size / 2 + (at[0] - middle[0]) * s, y = size / 2 - (at[1] - middle[1]) * s, turned = h > w;
    ctx.fillStyle = fill; ctx.fillRect(x - w / 2, y - h / 2, w, h);
    ctx.save(); ctx.translate(x, y); if (turned) ctx.rotate(-Math.PI / 2); ctx.fillStyle = ink; ctx.fillText(batch.names[i], 0, 0, Math.max(w, h) - 6); ctx.restore();
  });
}

/** The strip kept free for OrcaSlicer's prime tower; `room` is its left, near, right and far edge, in pixels from the plate's middle. */
function drawTowerRoom(ctx, c, room, css) {
  ctx.save(); ctx.setLineDash([6, 5]); ctx.strokeStyle = ctx.fillStyle = css.getPropertyValue("--orca-muted") || "#888";
  ctx.strokeRect(c + room[0], c - room[3], room[2] - room[0], room[3] - room[1]);
  ctx.fillText("Room for the prime tower", c, c - (room[1] + room[3]) / 2); ctx.restore();
}

// A shape before any comparison: the lamp from the front with its light going out through each panel.
function drawShapeIcon(ctx, shape) {
  var size = ctx.canvas.width, c = size / 2, sides = SHAPE_SIDES[shape], inner = size * 0.2, outer = size * 0.44;
  ctx.fillStyle = rgb(WALL_DARK); ctx.fillRect(0, 0, size, size);
  for (var k = 0; k < sides; k++) {
    var middle = Math.PI / 2 + 2 * Math.PI * k / sides, half = Math.PI / sides * 0.78;
    var glow = ctx.createRadialGradient(c, c, inner, c, c, outer); glow.addColorStop(0, rgb(WARM_LIGHT, 0.95)); glow.addColorStop(1, rgb(WARM_LIGHT, 0.12));
    ctx.fillStyle = glow; ctx.beginPath(); ctx.moveTo(c, c); ctx.arc(c, c, outer, middle - half, middle + half); ctx.closePath(); ctx.fill();
  }
  drawLamp(ctx, shape, c, c, inner * 1.25);
}

// A sketch of the plate as the parts are laid out: an uncut strip lies corner to corner, cut pieces lie along the edge.
function drawPlate(ctx, plan) {
  var size = ctx.canvas.width, pad = 14, css = getComputedStyle(document.documentElement), line = css.getPropertyValue("--ol-line") || "#ccc";
  ctx.clearRect(0, 0, size, size);
  var part = { fill: "#2b2724", hole: "#f0cf93", text: "#f4ead8" };
  function bed(x, y, side) {
    ctx.fillStyle = "rgba(128,128,128,.10)"; ctx.fillRect(x, y, side, side); ctx.strokeStyle = line; ctx.lineWidth = 1; ctx.beginPath();
    for (var k = 0; k <= 8; k++) { var g = side * k / 8; ctx.moveTo(x + g, y); ctx.lineTo(x + g, y + side); ctx.moveTo(x, y + g); ctx.lineTo(x + side, y + g); }
    ctx.stroke();
  }
  function label(text, x, y) { ctx.fillStyle = part.text; ctx.font = "600 15px " + css.getPropertyValue("--orca-font"); ctx.textAlign = "center"; ctx.textBaseline = "middle"; ctx.fillText(text, x, y); }
  function round(text, x, y, r) { ctx.fillStyle = part.fill; ctx.beginPath(); ctx.arc(x, y, r, 0, 2 * Math.PI); ctx.fill(); label(text, x, y); }
  function strip(x, y, w, h, range) {
    var count = range[1] - range[0] + 1, step = w / count;
    for (var k = 0; k < count; k++) { ctx.fillStyle = part.fill; ctx.fillRect(x + k * step + 1, y, step - 2, h); ctx.fillStyle = part.hole; ctx.fillRect(x + k * step + step * 0.3, y + h * 0.4, step * 0.4, h * 0.3); }
  }
  var side = size - 2 * pad, s = side / plan.bed_mm[0], rounds = plan.round_mm.map(function (d) { return d * s / 2; }), long = plan.strip_mm[0] * s, high = plan.strip_mm[1] * s;
  if (plan.one_plate && plan.pieces.length === 1) {
    bed(pad, pad, side); ctx.save(); ctx.translate(size / 2, size / 2); ctx.rotate(-Math.PI / 4); strip(-long / 2, -high / 2, long, high, plan.pieces[0]); ctx.restore();
    round("Base", pad + rounds[0] + 6, pad + rounds[0] + 6, rounds[0]); round("Cap", size - pad - rounds[1] - 6, size - pad - rounds[1] - 6, rounds[1]);
    return;
  }
  var shrink = plan.one_plate ? 1 : 0.47, second = plan.one_plate ? null : size - pad - side * shrink, y0 = plan.one_plate ? pad : (size - side * shrink) / 2;
  rounds = rounds.map(function (r) { return r * shrink; });
  bed(pad, y0, side * shrink); if (second !== null) bed(second, y0, side * shrink);
  plan.pieces.forEach(function (range, k) { var w = long * shrink * (range[1] - range[0] + 1) / plan.pieces[plan.pieces.length - 1][1]; strip(pad + 6, y0 + side * shrink - (k + 1) * (high * shrink + 6), w, high * shrink, range); });
  var x0 = (second === null ? pad : second) + 6; round("Base", x0 + rounds[0], y0 + 6 + rounds[0], rounds[0]);
  if (second === null) round("Cap", x0 + 2 * rounds[0] + 6 + rounds[1], y0 + 6 + rounds[1], rounds[1]); else round("Cap", second + side * shrink - 6 - rounds[1], y0 + side * shrink - 6 - rounds[1], rounds[1]);
}
