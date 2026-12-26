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
function drawRings(ctx, points, r) {
  ctx.save(); ctx.strokeStyle = "rgb(255,86,64)"; ctx.lineWidth = r / 5;
  points.forEach(function (pt) { ctx.beginPath(); ctx.arc(pt[0], pt[1], r, 0, 2 * Math.PI); ctx.stroke(); }); ctx.restore();
}

// The panels laid flat; holes show as light paper.
var FOLD_FILL = "#8d857b"; // the one-layer folds between the panels: closed, but not wall
function drawPart(canvas, view, items) {
  var ctx = canvas.getContext("2d"), w = canvas.width, margin = 6, s = (w - 2 * margin) / (view.right - view.left), h = Math.round((view.top - view.bottom) * s + 2 * margin);
  var at = function (pt) { return [margin + (pt[0] - view.left) * s, h - margin - (pt[1] - view.bottom) * s]; };
  canvas.height = h; ctx.fillStyle = "#f7ecd6"; ctx.fillRect(0, 0, w, h);
  var path = new Path2D();
  view.loops.forEach(function (loop) { loop.forEach(function (pt, i) { var q = at(pt); if (i) path.lineTo(q[0], q[1]); else path.moveTo(q[0], q[1]); }); path.closePath(); });
  ctx.fillStyle = "#26221f"; ctx.fill(path, "evenodd");
  ctx.fillStyle = FOLD_FILL; view.folds.forEach(function (fold) { ctx.fillRect(at([fold[0], 0])[0], margin, (fold[1] - fold[0]) * s, h - 2 * margin); });
  drawRings(ctx, items.map(function (it) { return at(it.part); }), 9);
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
