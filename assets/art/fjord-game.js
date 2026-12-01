// Lanterns of the Fjord: a small, calm tower-defence-ish game drawn like an
// engraved map. Boats come in from the sea, each wanting to get somewhere; at
// forks hidden in fog they guess (and may wend into coves or wrong docks and
// back), but forks inside your lanterns' light send them the right way.
// Nothing is ever lost: every boat gets somewhere if it only wends long enough.
//
// Loaded on demand by the "Play" button in the footer (layouts/partials/footer.html).
// export start(stage) -> plays the footer-to-game transition and runs the game.

const INK = "#111";
const PAPER = "#fff";
const L = { w: 1000, h: 560 }; // logical map, landscape (mouth on the left)
const SPEED = Number(new URLSearchParams(location.search).get("fjordspeed")) ||
  1;
const REDUCED = matchMedia("(prefers-reduced-motion: reduce)").matches;

// ---------------------------------------------------------------- the map
const DEST = {
  falls: { name: "Waterfall landing" },
  village: { name: "The village" },
  farm: { name: "The farm" },
  boathouse: { name: "The boathouse" },
};
const NODES = {
  M: { x: -40, y: 300, kind: "mouth" },
  F1: { x: 150, y: 300, kind: "fork" },
  C1: { x: 215, y: 150, kind: "cove" },
  F2: { x: 320, y: 310, kind: "fork" },
  F3: { x: 470, y: 190, kind: "fork" },
  falls: { x: 560, y: 52, kind: "dock", dest: "falls" },
  F4: { x: 680, y: 230, kind: "fork" },
  village: { x: 955, y: 150, kind: "dock", dest: "village" },
  C2: { x: 860, y: 300, kind: "cove" },
  F5: { x: 480, y: 420, kind: "fork" },
  boathouse: { x: 525, y: 500, kind: "dock", dest: "boathouse" },
  F6: { x: 700, y: 440, kind: "fork" },
  farm: { x: 965, y: 420, kind: "dock", dest: "farm" },
  C3: { x: 800, y: 515, kind: "cove" },
};
// parent, child, a "via" point that makes the channel wend, channel width
const EDGES_DEF = [
  ["M", "F1", [60, 325], 46],
  ["F1", "C1", [205, 235], 28],
  ["F1", "F2", [240, 285], 44],
  ["F2", "F3", [380, 225], 38],
  ["F3", "falls", [530, 125], 32],
  ["F3", "F4", [585, 240], 36],
  ["F4", "village", [820, 165], 34],
  ["F4", "C2", [790, 290], 26],
  ["F2", "F5", [395, 385], 40],
  ["F5", "boathouse", [468, 470], 32],
  ["F5", "F6", [590, 455], 36],
  ["F6", "farm", [840, 395], 34],
  ["F6", "C3", [758, 490], 26],
];
// headlands where lanterns can go
const SPOTS = [
  { x: 135, y: 222 },
  { x: 255, y: 372 },
  { x: 318, y: 228 },
  { x: 452, y: 112 },
  { x: 400, y: 470 },
  { x: 612, y: 312 },
  { x: 640, y: 372 },
  { x: 760, y: 470 },
];
const LANTERN_R = 112;
const LIGHTHOUSE_R = 182;

const EDGES = EDGES_DEF.map(([a, b, via, w]) => {
  const A = NODES[a], B = NODES[b];
  const pts = [];
  for (let i = 0; i <= 40; i++) {
    const t = i / 40, u = 1 - t;
    pts.push([
      u * u * A.x + 2 * u * t * via[0] + t * t * B.x,
      u * u * A.y + 2 * u * t * via[1] + t * t * B.y,
    ]);
  }
  const cum = [0];
  for (let i = 1; i < pts.length; i++) {
    cum.push(
      cum[i - 1] +
        Math.hypot(pts[i][0] - pts[i - 1][0], pts[i][1] - pts[i - 1][1]),
    );
  }
  return { a, b, w, pts, cum, len: cum[cum.length - 1] };
});
// open sea beyond the mouth, so the fjord visibly opens to the edge of the screen
const DRAWN_CHANNELS = [{ pts: [[-900, 300], [-40, 300]], w: 52 }, ...EDGES];
const children = (id) => EDGES.filter((e) => e.a === id);
const parentEdge = (id) => EDGES.find((e) => e.b === id);
const subtreeDests = {};
(function walk(id) {
  const s = new Set();
  if (NODES[id].dest) s.add(NODES[id].dest);
  for (const e of children(id)) for (const d of walk(e.b)) s.add(d);
  subtreeDests[id] = s;
  return s;
})("M");
function pointAt(edge, s) {
  s = Math.max(0, Math.min(edge.len, s));
  let i = 1;
  while (i < edge.cum.length - 1 && edge.cum[i] < s) i++;
  const f = (s - edge.cum[i - 1]) / (edge.cum[i] - edge.cum[i - 1] || 1);
  const [x0, y0] = edge.pts[i - 1], [x1, y1] = edge.pts[i];
  return {
    x: x0 + (x1 - x0) * f,
    y: y0 + (y1 - y0) * f,
    a: Math.atan2(y1 - y0, x1 - x0),
  };
}

// ---------------------------------------------------------------- waves & lines
// Alice and the Cheshire Cat, Alice's Adventures in Wonderland (1865), ch. 6.
const WAVES = [
  {
    n: 5,
    gap: 3.0,
    any: 0,
    cats: 0,
    fog: 0.32,
    line: "“Would you tell me, please, which way I ought to go from here?”",
  },
  {
    n: 7,
    gap: 2.6,
    any: 0,
    cats: 1,
    fog: 0.4,
    line:
      "“That depends a good deal on where you want to get to,” said the Cat.",
  },
  {
    n: 9,
    gap: 2.2,
    any: 3,
    cats: 1,
    fog: 0.48,
    line: "“I don’t much care where—” said Alice.",
  },
  {
    n: 12,
    gap: 1.8,
    any: 3,
    cats: 2,
    fog: 0.55,
    line: "“Then it doesn’t matter which way you go,” said the Cat.",
  },
];
const ENDING = [
  "“—so long as I get somewhere,” Alice added.",
  "“Oh, you’re sure to do that,” said the Cat, “if you only walk long enough.”",
];

// ---------------------------------------------------------------- tiny helpers
const rand = (a, b) => a + Math.random() * (b - a);
const pick = (arr) => arr[Math.floor(Math.random() * arr.length)];
function noise(x, y) {
  const s = Math.sin(x * 12.9898 + y * 78.233) * 43758.5453;
  return s - Math.floor(s);
}
function smoothNoise(x, y) {
  const ix = Math.floor(x), iy = Math.floor(y), fx = x - ix, fy = y - iy;
  const u = fx * fx * (3 - 2 * fx), v = fy * fy * (3 - 2 * fy);
  const a = noise(ix, iy),
    b = noise(ix + 1, iy),
    c = noise(ix, iy + 1),
    d = noise(ix + 1, iy + 1);
  return (a * (1 - u) + b * u) * (1 - v) + (c * (1 - u) + d * u) * v;
}
function el(tag, attrs = {}, ...kids) {
  const n = document.createElement(tag);
  for (const [k, v] of Object.entries(attrs)) {
    if (k === "on") {
      for (const [ev, fn] of Object.entries(v)) n.addEventListener(ev, fn);
    } else if (k === "text") n.textContent = v;
    else n.setAttribute(k, v);
  }
  for (const kid of kids) n.append(kid);
  return n;
}

// Glyphs, drawn upright in screen space at (x, y), size ~ s px.
function glyph(ctx, kind, x, y, s) {
  ctx.save();
  ctx.translate(x, y);
  ctx.scale(s / 20, s / 20);
  ctx.lineWidth = 1.4;
  ctx.strokeStyle = INK;
  ctx.fillStyle = INK;
  ctx.beginPath();
  if (kind === "farm") {
    ctx.rect(-7, -2, 14, 9);
    ctx.moveTo(-9, -1);
    ctx.lineTo(0, -9);
    ctx.lineTo(9, -1);
    ctx.stroke();
    ctx.beginPath();
    ctx.moveTo(-6, -3);
    ctx.lineTo(0, -8);
    ctx.lineTo(6, -3);
    ctx.lineTo(-6, -3);
    ctx.fill();
    ctx.fillRect(1, 1, 3, 6);
  } else if (kind === "boathouse") {
    ctx.moveTo(-7, 7);
    ctx.lineTo(-7, -1);
    ctx.lineTo(0, -10);
    ctx.lineTo(7, -1);
    ctx.lineTo(7, 7);
    ctx.stroke();
    ctx.fillRect(-3, 0, 6, 7);
  } else if (kind === "village") {
    ctx.rect(-6, -1, 12, 8);
    ctx.moveTo(0, -1);
    ctx.lineTo(0, -10);
    ctx.moveTo(-2.5, -7.5);
    ctx.lineTo(2.5, -7.5);
    ctx.moveTo(-8, -1);
    ctx.lineTo(0, -5);
    ctx.lineTo(8, -1);
    ctx.stroke();
    ctx.fillRect(-1.5, 2, 3, 5);
  } else if (kind === "falls") {
    ctx.moveTo(-9, -8);
    ctx.lineTo(-4, -8);
    ctx.moveTo(4, -8);
    ctx.lineTo(9, -8);
    for (const dx of [-3, 0, 3]) {
      ctx.moveTo(dx, -8);
      ctx.bezierCurveTo(dx - 2, -3, dx + 2, 1, dx, 7);
    }
    ctx.stroke();
  } else if (kind === "any") {
    ctx.font = "italic bold 18px Georgia, 'Times New Roman', serif";
    ctx.textAlign = "center";
    ctx.textBaseline = "middle";
    ctx.fillText("?", 0, 0);
  }
  ctx.restore();
}

// The Cheshire Cat, from the site's own drawing.
const CAT_HEAD = new Path2D(
  "M-2 22 C-6 4 -2 -14 8 -24 L3 -48 L26 -33 C44 -39 76 -39 94 -33 L117 -48 L112 -24 C122 -14 126 4 122 22 M-2 22 l-7 3 l6 2 l-7 5 l8 1 l-4 5 l8 -1 C8 50 30 60 60 60 C90 60 112 50 116 37 l8 1 l-4 -5 l8 -1 l-7 -5 l6 -2 l-7 -3 M52 -34 q2.5 8 0.5 17 M60 -36 v19 M68 -34 q-2.5 8 -0.5 17",
);
const CAT_EYES = new Path2D(
  "M27 -1 q10 -9 20 -1 M73 -1 q10 -9 20 -1 M28 0 q9 5 18 0 M74 0 q9 5 18 0",
);
const CAT_PUPILS = new Path2D(
  "M37 -4 q1.4 3 0 6 q-1.4 -3 0 -6 Z M83 -4 q1.4 3 0 6 q-1.4 -3 0 -6 Z",
);
const CAT_MOUTH = new Path2D("M4 16 C24 54 96 54 116 16 C96 30 24 30 4 16 Z");
const CAT_TEETH = new Path2D(
  "M14 19 h6 v5 h-6 Z M24 21.5 h6 v6 h-6 Z M34 23.5 h6 v6.5 h-6 Z M44 24.5 h6 v7 h-6 Z M54 25 h6 v7 h-6 Z M62 25 h6 v7 h-6 Z M72 24.5 h6 v6.5 h-6 Z M82 23.5 h6 v6 h-6 Z M92 21.5 h6 v5 h-6 Z M102 19 h6 v4 h-6 Z M24 35 h5 v4 h-5 Z M35 38 h5 v4 h-5 Z M46 40 h5 v4 h-5 Z M57 40.5 h5 v4 h-5 Z M68 40 h5 v4 h-5 Z M79 38.5 h5 v4 h-5 Z M90 35.5 h5 v4 h-5 Z",
);

// ---------------------------------------------------------------- styles
const CSS = `
.fjord-stage{position:relative;overflow:hidden;transition:height .6s cubic-bezier(.4,0,.2,1)}
.fjord-canvas,.fjord-curtain{position:absolute;inset:0;width:100%;height:100%;display:block}
.fjord-canvas{touch-action:manipulation;-webkit-tap-highlight-color:transparent;cursor:pointer}
.fjord-curtain{pointer-events:none;z-index:3}
.fjord-ui{position:absolute;inset:0;z-index:2;pointer-events:none;font-family:Georgia,'Times New Roman',serif;color:${INK}}
.fjord-hud{position:absolute;left:12px;top:10px;display:flex;gap:14px;align-items:center;background:${PAPER};border:1px solid ${INK};outline:1px solid ${INK};outline-offset:2px;padding:4px 10px;font-size:14px;font-variant:small-caps;letter-spacing:.04em}
.fjord-close{position:absolute;right:12px;top:10px;pointer-events:auto;width:36px;height:36px;border:1px solid ${INK};outline:1px solid ${INK};outline-offset:2px;background:${PAPER};font:20px/1 Georgia,serif;color:${INK};cursor:pointer;-webkit-tap-highlight-color:transparent}
.fjord-hint{position:absolute;left:50%;bottom:10px;transform:translateX(-50%);background:${PAPER};border:1px solid ${INK};padding:4px 10px;font-size:13px;font-style:italic;max-width:calc(100% - 24px);text-align:center;transition:opacity .6s}
.fjord-panel{position:absolute;left:50%;top:50%;transform:translate(-50%,-50%);width:min(440px,calc(100% - 32px));background:${PAPER};border:1.5px solid ${INK};outline:1px solid ${INK};outline-offset:3px;padding:20px 22px 18px;text-align:center;pointer-events:auto;box-sizing:border-box}
.fjord-panel h2{margin:0 0 8px;font-size:21px;font-weight:normal;font-variant:small-caps;letter-spacing:.05em}
.fjord-panel p{margin:8px 0;font-size:15px;line-height:1.45}
.fjord-panel .q{font-style:italic}
.fjord-panel button{margin:10px 6px 0;padding:7px 16px;border:1px solid ${INK};outline:1px solid ${INK};outline-offset:2px;background:${PAPER};color:${INK};font:15px Georgia,serif;font-variant:small-caps;letter-spacing:.06em;cursor:pointer;-webkit-tap-highlight-color:transparent}
.fjord-panel button:hover,.fjord-close:hover{background:#f2f2f2}
.fjord-legend{display:flex;justify-content:center;gap:12px;flex-wrap:wrap;margin-top:8px;font-size:13px}
.fjord-legend span{display:inline-flex;align-items:center;gap:4px}
.fjord-legend canvas{width:18px;height:18px}
`;

// ---------------------------------------------------------------- transition
// An engraver ruling a plate: lines rule across (hiding what's below), then
// draw back to reveal what's next.
function curtain(stage, mode) {
  return new Promise((resolve) => {
    const c = el("canvas", { class: "fjord-curtain", "aria-hidden": "true" });
    stage.append(c);
    const dpr = Math.min(2, devicePixelRatio || 1);
    const w = stage.clientWidth, h = stage.clientHeight;
    c.width = w * dpr;
    c.height = h * dpr;
    const ctx = c.getContext("2d");
    ctx.scale(dpr, dpr);
    const gap = 5, rows = Math.ceil(h / gap) + 1;
    const delays = Array.from(
      { length: rows },
      (_, i) => (1 - i / rows) * 0.45 + Math.random() * 0.12,
    );
    const dur = REDUCED ? 1 : 900;
    const t0 = performance.now();
    function frame(now) {
      const t = Math.min(1, (now - t0) / dur);
      ctx.clearRect(0, 0, w, h);
      for (let i = 0; i < rows; i++) {
        const p = Math.max(0, Math.min(1, (t - delays[i]) / 0.45));
        const e = p * p * (3 - 2 * p);
        const y = i * gap;
        let x0, x1;
        if (mode === "in") {
          x0 = 0;
          x1 = e * (w + 20);
        } else {
          x0 = e * (w + 20);
          x1 = w + 20;
        }
        if (x1 <= x0) continue;
        ctx.fillStyle = PAPER;
        ctx.fillRect(x0, y - gap / 2, x1 - x0, gap + 0.5);
        ctx.strokeStyle = INK;
        ctx.lineWidth = 0.9;
        ctx.beginPath();
        ctx.moveTo(x0, y + Math.sin(i * 1.7) * 0.4);
        ctx.lineTo(x1, y + Math.sin(i * 1.7 + 2) * 0.4);
        ctx.stroke();
        if (mode === "in" && p > 0 && p < 1) { // the burin's tip
          ctx.beginPath();
          ctx.arc(x1, y, 1.2, 0, Math.PI * 2);
          ctx.fillStyle = INK;
          ctx.fill();
        }
      }
      if (t < 1) requestAnimationFrame(frame);
      else {
        if (mode === "out") c.remove();
        resolve(c);
      }
    }
    requestAnimationFrame(frame);
  });
}

// ---------------------------------------------------------------- the game
class Game {
  constructor(stage, onExit) {
    this.stage = stage;
    this.onExit = onExit;
    this.canvas = el("canvas", {
      class: "fjord-canvas",
      role: "img",
      "aria-label":
        "Engraved map of a fjord: boats come in from the sea, and lanterns on the headlands light their way through the fog.",
    });
    this.ui = el("div", { class: "fjord-ui" });
    this.hud = el("div", { class: "fjord-hud", "aria-live": "polite" });
    this.close = el("button", {
      class: "fjord-close",
      "aria-label": "Close the game and return to the page",
      text: "×",
      on: { click: () => this.exit() },
    });
    this.hint = el("div", {
      class: "fjord-hint",
      text:
        "Tap a headland ○ to light a lantern (1 oil). Tap a lantern to make it a lighthouse (2 oil).",
    });
    this.ui.append(this.hud, this.close, this.hint);
    stage.append(this.canvas, this.ui);
    this.ctx = this.canvas.getContext("2d");
    this.fog = document.createElement("canvas");
    this.fctx = this.fog.getContext("2d");
    this.bg = document.createElement("canvas");
    this.onKey = (e) => {
      if (e.key === "Escape") this.exit();
    };
    document.addEventListener("keydown", this.onKey);
    this.canvas.addEventListener("pointerdown", (e) => this.tap(e));
    this.ro = new ResizeObserver(() => this.layout());
    this.ro.observe(stage);
    this.onVis = () => {
      this.last = performance.now();
    };
    document.addEventListener("visibilitychange", this.onVis);
    this.reset();
    this.layout();
    this.running = true;
    this.last = performance.now();
    requestAnimationFrame((t) => this.loop(t));
    this.showIntro();
  }

  reset() {
    this.oil = 2;
    this.lanterns = SPOTS.map(() => 0); // 0 none, 1 lantern, 2 lighthouse
    this.boats = [];
    this.wave = -1;
    this.spawnLeft = 0;
    this.spawnTimer = 0;
    this.catsLeft = 0;
    this.catTimer = 0;
    this.cat = null;
    this.home = 0;
    this.straight = 0;
    this.total = WAVES.reduce((s, w) => s + w.n, 0);
    this.fogA = 0.32;
    this.fogBlobs = Array.from(
      { length: 14 },
      () => ({
        x: rand(0, L.w),
        y: rand(0, L.h),
        r: rand(90, 170),
        vx: rand(4, 12),
      }),
    );
    this.time = 0;
    this.paused = true;
    this.updateHud();
  }

  // ------------------------------------------------ layout & static background
  layout() {
    const w = this.stage.clientWidth, h = this.stage.clientHeight;
    if (!w || !h) return;
    const dpr = Math.min(2, devicePixelRatio || 1);
    this.dpr = dpr;
    this.W = w;
    this.H = h;
    this.portrait = h > w * 1.1;
    const lw = this.portrait ? L.h : L.w, lh = this.portrait ? L.w : L.h;
    const top = 52, bottom = 6; // room for the HUD bar
    const s = Math.min(w / lw, (h - top - bottom) / lh);
    this.s = s;
    this.ox = (w - lw * s) / 2;
    this.oy = top + (h - top - bottom - lh * s) / 2;
    for (const c of [this.canvas, this.fog, this.bg]) {
      c.width = Math.round(w * dpr);
      c.height = Math.round(h * dpr);
    }
    this.drawBackground();
  }
  // logical -> screen
  P(x, y) {
    return this.portrait
      ? [this.ox + y * this.s, this.oy + (L.w - x) * this.s]
      : [this.ox + x * this.s, this.oy + y * this.s];
  }
  // screen -> logical
  Q(px, py) {
    return this.portrait
      ? [L.w - (py - this.oy) / this.s, (px - this.ox) / this.s]
      : [(px - this.ox) / this.s, (py - this.oy) / this.s];
  }
  setLogical(ctx) {
    const d = this.dpr, s = this.s;
    if (this.portrait) {
      ctx.setTransform(
        0,
        -s * d,
        s * d,
        0,
        this.ox * d,
        (this.oy + L.w * s) * d,
      );
    } else ctx.setTransform(s * d, 0, 0, s * d, this.ox * d, this.oy * d);
  }
  setScreen(ctx) {
    ctx.setTransform(this.dpr, 0, 0, this.dpr, 0, 0);
  }

  channelPath(ctx) {
    ctx.beginPath();
    for (const e of EDGES) {
      ctx.moveTo(e.pts[0][0], e.pts[0][1]);
      for (const p of e.pts) ctx.lineTo(p[0], p[1]);
    }
  }
  strokeChannels(ctx, extra, color, minus = 0) {
    ctx.strokeStyle = color;
    ctx.lineCap = "round";
    ctx.lineJoin = "round";
    for (const e of DRAWN_CHANNELS) {
      const w = e.w + extra - minus;
      if (w <= 0) continue;
      ctx.lineWidth = w;
      ctx.beginPath();
      ctx.moveTo(e.pts[0][0], e.pts[0][1]);
      for (const p of e.pts) ctx.lineTo(p[0], p[1]);
      ctx.stroke();
    }
  }
  drawBackground() {
    const ctx = this.bg.getContext("2d");
    const W = this.W, H = this.H;
    this.setScreen(ctx);
    ctx.fillStyle = PAPER;
    ctx.fillRect(0, 0, W, H);
    // land: diagonal hachures, broken by noise, with cross-hatched high ground
    ctx.strokeStyle = INK;
    ctx.lineWidth = 0.5;
    const step = 5;
    ctx.beginPath();
    for (let k = -H; k < W; k += step) {
      let on = false;
      for (let t = 0; t <= H; t += 6) {
        const x = k + t, y = t;
        const n = smoothNoise(x / 60, y / 60);
        const draw = n > 0.28;
        if (draw && !on) {
          ctx.moveTo(x, y);
          on = true;
        } else if (draw) ctx.lineTo(x, y);
        else on = false;
      }
    }
    ctx.stroke();
    ctx.beginPath();
    ctx.lineWidth = 0.4;
    for (let k = 0; k < W + H; k += step * 1.3) {
      let on = false;
      for (let t = 0; t <= H; t += 6) {
        const x = k - t, y = t;
        const n = smoothNoise(x / 90 + 7, y / 90 + 3);
        const draw = n > 0.7;
        if (draw && !on) {
          ctx.moveTo(x, y);
          on = true;
        } else if (draw) ctx.lineTo(x, y);
        else on = false;
      }
    }
    ctx.stroke();
    // water: coast outline, paper, then water-lining ripples following the shore
    this.setLogical(ctx);
    this.strokeChannels(ctx, 4, INK);
    this.strokeChannels(ctx, 1.5, PAPER);
    this.strokeChannels(ctx, 0, INK, 0.2);
    this.strokeChannels(ctx, -1.6, PAPER);
    for (const inset of [7, 12, 16]) {
      this.strokeChannels(ctx, 0, INK, inset);
      this.strokeChannels(ctx, 0, PAPER, inset + 1.1);
    }
    // the sea at the mouth: ruled lines
    ctx.lineWidth = 0.6;
    ctx.strokeStyle = INK;
    // jetties at the docks
    for (const id of ["falls", "village", "farm", "boathouse"]) {
      const n = NODES[id], e = parentEdge(id), p = pointAt(e, e.len - 2);
      ctx.save();
      ctx.translate(n.x, n.y);
      ctx.rotate(p.a);
      ctx.lineWidth = 1.2;
      ctx.strokeRect(-16, -5, 16, 10);
      ctx.lineWidth = 0.6;
      ctx.beginPath();
      for (let x = -14; x < 0; x += 3) {
        ctx.moveTo(x, -5);
        ctx.lineTo(x, 5);
      }
      ctx.stroke();
      ctx.restore();
    }
    // dock glyphs and labels, upright
    this.setScreen(ctx);
    ctx.fillStyle = INK;
    const fs = Math.max(11, Math.min(14, 13 * this.s * 1.6));
    ctx.font = `${fs}px Georgia, 'Times New Roman', serif`;
    for (const id of ["falls", "village", "farm", "boathouse"]) {
      const n = NODES[id];
      const [x, y] = this.P(n.x, n.y);
      const big = Math.max(16, 24 * this.s * 1.2);
      ctx.fillStyle = PAPER;
      ctx.beginPath();
      ctx.arc(x, y, big * 0.75, 0, Math.PI * 2);
      ctx.fill();
      ctx.strokeStyle = INK;
      ctx.lineWidth = 1;
      ctx.stroke();
      glyph(ctx, id, x, y + 1, big);
      ctx.fillStyle = INK;
      const label = DEST[id].name;
      const tw = ctx.measureText(label).width;
      let tx = x - tw / 2, ty = y + big * 0.75 + fs + 2;
      if (ty > H - 6) ty = y - big * 0.75 - 6;
      tx = Math.max(6, Math.min(W - tw - 6, tx));
      ctx.fillStyle = PAPER;
      ctx.fillRect(tx - 3, ty - fs, tw + 6, fs + 5);
      ctx.fillStyle = INK;
      ctx.fillText(label, tx, ty);
    }
    // compass rose & cartouche
    const [cx, cy] = [W - 46, H - 46];
    ctx.save();
    ctx.translate(cx, cy);
    ctx.strokeStyle = INK;
    ctx.lineWidth = 1;
    ctx.beginPath();
    ctx.arc(0, 0, 18, 0, Math.PI * 2);
    ctx.stroke();
    ctx.beginPath();
    ctx.moveTo(0, -26);
    ctx.lineTo(4, 0);
    ctx.lineTo(0, 26);
    ctx.lineTo(-4, 0);
    ctx.closePath();
    ctx.fillStyle = PAPER;
    ctx.fill();
    ctx.stroke();
    ctx.beginPath();
    ctx.moveTo(0, -26);
    ctx.lineTo(4, 0);
    ctx.lineTo(-4, 0);
    ctx.closePath();
    ctx.fillStyle = INK;
    ctx.fill();
    ctx.font = "italic 11px Georgia, serif";
    ctx.textAlign = "center";
    ctx.fillText("N", 0, -30);
    ctx.restore();
  }

  // ------------------------------------------------ flow
  panel(html, buttons) {
    this.closePanel();
    const p = el("div", { class: "fjord-panel", role: "dialog" });
    p.innerHTML = html;
    for (const [label, fn] of buttons) {
      p.append(el("button", { text: label, on: { click: fn } }));
    }
    this.ui.append(p);
    this.panelEl = p;
    p.querySelector("button")?.focus({ preventScroll: true });
  }
  closePanel() {
    this.panelEl?.remove();
    this.panelEl = null;
  }
  showIntro() {
    this.panel(
      `<h2>Where do you want to get to?</h2>
       <p class="q">${WAVES[0].line}</p>
       <p>Boats are coming home through the fog, each to its own landing. At a fork in the fog a boat must guess, and may wend a while.</p>
       <p>Light the way: tap a headland to place a lantern, tap a lantern to make it a lighthouse. Lit forks send every boat the right way.</p>`,
      [["Begin", () => this.nextWave()]],
    );
  }
  // Between waves: a line from the book, while the map is paused.
  waveBreak() {
    const w = WAVES[this.wave + 1];
    this.panel(
      `<h2>Wave ${
        this.wave + 2
      } of ${WAVES.length}</h2><p class="q">${w.line}</p>`,
      [["Continue", () => this.nextWave()]],
    );
    clearTimeout(this.breakTimer);
    this.breakTimer = setTimeout(
      () => this.panelEl && this.nextWave(),
      4500 / SPEED,
    );
  }
  nextWave() {
    clearTimeout(this.breakTimer);
    this.closePanel();
    this.wave++;
    const w = WAVES[this.wave];
    this.spawnLeft = w.n;
    this.anyLeft = w.any;
    this.catsLeft = w.cats;
    this.catTimer = rand(6, 10);
    this.spawnTimer = 1.2;
    this.fogTarget = w.fog;
    this.paused = false;
    this.updateHud();
  }
  waveDone() {
    return this.spawnLeft === 0 && this.boats.every((b) => b.state === "gone");
  }
  finish() {
    this.paused = true;
    const wended = this.total - this.straight;
    this.panel(
      `<h2>Every boat got somewhere</h2>
       <p>${this.straight} came straight home; ${wended} wended a while first.</p>
       <p class="q">${ENDING[0]}</p><p class="q">${ENDING[1]}</p>`,
      [["Play again", () => {
        this.reset();
        this.drawBackground();
        this.showIntro();
      }], ["Back to the page", () => this.exit()]],
    );
  }
  updateHud() {
    const drops = "●".repeat(Math.min(this.oil, 12)) || "—";
    this.hud.textContent = "";
    this.hud.append(
      el("span", { text: `Lamp oil ${drops}` }),
      el("span", { text: `Home ${this.home}/${this.total}` }),
      el("span", {
        text: `Wave ${Math.max(1, this.wave + 1)}/${WAVES.length}`,
      }),
    );
  }

  // ------------------------------------------------ input
  tap(e) {
    if (this.panelEl) return;
    const r = this.canvas.getBoundingClientRect();
    const [x, y] = this.Q(e.clientX - r.left, e.clientY - r.top);
    const reach = 30 / Math.min(1, this.s * 1.5);
    if (
      this.cat && this.cat.state === "on" &&
      Math.hypot(x - this.cat.x, y - this.cat.y) < 55
    ) {
      this.cat.state = "leaving";
      this.cat.t = 0;
      return;
    }
    let best = -1, bd = reach;
    SPOTS.forEach((s, i) => {
      const d = Math.hypot(x - s.x, y - s.y);
      if (d < bd) {
        bd = d;
        best = i;
      }
    });
    if (best < 0) return;
    const lv = this.lanterns[best];
    const cost = lv === 0 ? 1 : lv === 1 ? 2 : Infinity;
    if (this.oil >= cost) {
      this.oil -= cost;
      this.lanterns[best]++;
      this.flash = { i: best, t: 0 };
      if (this.hint) {
        this.hint.style.opacity = "0";
        setTimeout(() => this.hint?.remove(), 700);
        this.hint = null;
      }
    } else {
      this.nope = { i: best, t: 0 };
    }
    this.updateHud();
  }

  // ------------------------------------------------ rules
  lit(id) {
    const n = NODES[id];
    if (this.cat && this.cat.state !== "leaving" && this.cat.fork === id) {
      return false; // bewitched
    }
    return SPOTS.some((s, i) =>
      this.lanterns[i] &&
      Math.hypot(s.x - n.x, s.y - n.y) <=
        (this.lanterns[i] === 2 ? LIGHTHOUSE_R : LANTERN_R)
    );
  }
  spawn() {
    const w = WAVES[this.wave];
    const any = this.anyLeft > 0 &&
      Math.random() < this.anyLeft / Math.max(1, this.spawnLeft);
    if (any) this.anyLeft--;
    const dest = any ? "any" : pick(Object.keys(DEST));
    const e = EDGES[0];
    this.boats.push({
      dest,
      edge: e,
      s: 0,
      dir: 1,
      tried: new Set(),
      wended: false,
      state: "sail",
      wait: 0,
      bubble: null,
      x: e.pts[0][0],
      y: e.pts[0][1],
      a: 0,
      fade: 1,
      speed: rand(48, 58),
    });
    this.spawnLeft--;
    void w;
  }
  arrive(b, id) {
    const n = NODES[id];
    if (n.kind === "dock") {
      if (b.dest === "any" || b.dest === n.dest) {
        b.state = "docked";
        b.wait = 2.2;
        this.home++;
        if (!b.wended) {
          this.straight++;
          this.oil++;
        } else if (b.dest === "any") this.oil++;
        b.bubble = { text: b.wended ? "…at last" : "home", t: 0 };
        this.updateHud();
      } else {
        b.tried.add(id);
        b.wended = true;
        b.state = "turn";
        b.wait = 0.9;
        b.bubble = { text: "?", t: 0 };
      }
      return;
    }
    if (n.kind === "cove") {
      b.tried.add(id);
      b.wended = true;
      b.state = "turn";
      b.wait = 0.7;
      b.bubble = { text: "…", t: 0 };
      return;
    }
    // a fork: choose a way
    const kids = children(id).filter((e) => !b.tried.has(e.b));
    if (!kids.length) {
      b.tried.add(id);
      const up = parentEdge(id);
      b.edge = up;
      b.s = up.len;
      b.dir = -1;
      return;
    }
    const wants = (
      e,
    ) => (b.dest === "any"
      ? subtreeDests[e.b].size > 0
      : subtreeDests[e.b].has(b.dest));
    let next;
    if (this.lit(id)) next = kids.find(wants) || pick(kids);
    else next = pick(kids);
    if (!wants(next)) b.wended = true;
    b.edge = next;
    b.s = 0;
    b.dir = 1;
  }

  // ------------------------------------------------ loop
  loop(now) {
    if (!this.running) return;
    const dt = Math.min(0.05, (now - this.last) / 1000) * SPEED;
    this.last = now;
    if (!document.hidden) {
      this.update(dt);
      this.draw();
    }
    requestAnimationFrame((t) => this.loop(t));
  }
  update(dt) {
    this.time += dt;
    for (const f of this.fogBlobs) {
      f.x += f.vx * dt;
      if (f.x - f.r > L.w + 60) {
        f.x = -f.r - 60;
        f.y = rand(0, L.h);
      }
    }
    if (this.fogTarget != null) {
      this.fogA += (this.fogTarget - this.fogA) * Math.min(1, dt * 0.6);
    }
    if (this.flash) {
      this.flash.t += dt;
      if (this.flash.t > 0.6) this.flash = null;
    }
    if (this.nope) {
      this.nope.t += dt;
      if (this.nope.t > 0.5) this.nope = null;
    }
    if (this.paused) return;
    // spawning
    if (this.spawnLeft > 0) {
      this.spawnTimer -= dt;
      if (this.spawnTimer <= 0) {
        this.spawn();
        this.spawnTimer = WAVES[this.wave].gap * rand(0.8, 1.2);
      }
    }
    // the cat
    if (this.catsLeft > 0 && !this.cat) {
      this.catTimer -= dt;
      if (this.catTimer <= 0) {
        const forks = Object.keys(NODES).filter((k) =>
          NODES[k].kind === "fork" && k !== "F1"
        );
        const fork = pick(forks), n = NODES[fork];
        const ang = rand(0, Math.PI * 2);
        this.cat = {
          fork,
          x: n.x + Math.cos(ang) * 46,
          y: n.y + Math.sin(ang) * 46,
          t: 0,
          state: "on",
          life: 14,
        };
        this.catsLeft--;
        this.catTimer = rand(12, 18);
      }
    }
    if (this.cat) {
      this.cat.t += dt;
      if (this.cat.state === "on" && this.cat.t > this.cat.life) {
        this.cat.state = "leaving";
        this.cat.t = 0;
      }
      if (this.cat.state === "leaving" && this.cat.t > 0.9) this.cat = null;
    }
    // boats
    for (const b of this.boats) {
      if (b.bubble) {
        b.bubble.t += dt;
        if (b.bubble.t > 1.4) b.bubble = null;
      }
      if (b.state === "gone") continue;
      if (b.state === "docked") {
        b.wait -= dt;
        b.fade = Math.max(0, Math.min(1, b.wait / 0.8));
        if (b.wait <= 0) b.state = "gone";
        continue;
      }
      if (b.state === "turn") {
        b.wait -= dt;
        if (b.wait <= 0) {
          b.state = "sail";
          b.dir = -1;
        }
      } else {
        b.s += b.dir * b.speed * dt;
        if (b.dir > 0 && b.s >= b.edge.len) {
          b.s = b.edge.len;
          this.arrive(b, b.edge.b);
        } else if (b.dir < 0 && b.s <= 0) {
          b.s = 0;
          this.arrive(b, b.edge.a);
        }
      }
      const p = pointAt(b.edge, b.s);
      b.x = p.x;
      b.y = p.y;
      b.a = b.dir > 0 ? p.a : p.a + Math.PI;
    }
    // wave over?
    if (this.wave >= 0 && this.waveDone()) {
      this.boats = [];
      if (this.wave >= WAVES.length - 1) this.finish();
      else {
        this.paused = true;
        setTimeout(() => this.waveBreak(), 700 / SPEED);
      }
    }
  }

  // ------------------------------------------------ drawing
  draw() {
    const ctx = this.ctx, d = this.dpr;
    ctx.setTransform(1, 0, 0, 1, 0, 0);
    ctx.drawImage(this.bg, 0, 0);
    // lantern light (logical space)
    this.setLogical(ctx);
    SPOTS.forEach((s, i) => {
      const lv = this.lanterns[i];
      if (!lv) return;
      const r = lv === 2 ? LIGHTHOUSE_R : LANTERN_R;
      ctx.save();
      ctx.strokeStyle = INK;
      ctx.globalAlpha = 0.35;
      ctx.lineWidth = 0.8;
      ctx.setLineDash([2, 5]);
      ctx.beginPath();
      ctx.arc(s.x, s.y, r, 0, Math.PI * 2);
      ctx.stroke();
      ctx.setLineDash([]);
      ctx.globalAlpha = 0.5;
      const rot = this.time * 0.25 * (i % 2 ? 1 : -1);
      ctx.beginPath();
      for (let k = 0; k < 16; k++) {
        const a = rot + (k / 16) * Math.PI * 2;
        ctx.moveTo(s.x + Math.cos(a) * 16, s.y + Math.sin(a) * 16);
        ctx.lineTo(
          s.x + Math.cos(a) * (k % 2 ? 26 : 34),
          s.y + Math.sin(a) * (k % 2 ? 26 : 34),
        );
      }
      ctx.stroke();
      ctx.restore();
    });
    // fog
    const f = this.fctx;
    f.setTransform(1, 0, 0, 1, 0, 0);
    f.clearRect(0, 0, this.fog.width, this.fog.height);
    f.globalCompositeOperation = "source-over";
    for (const b of this.fogBlobs) {
      const [x, y] = this.P(b.x, b.y);
      const r = b.r * this.s;
      const g = f.createRadialGradient(x * d, y * d, 0, x * d, y * d, r * d);
      g.addColorStop(0, `rgba(255,255,255,${this.fogA})`);
      g.addColorStop(1, "rgba(255,255,255,0)");
      f.fillStyle = g;
      f.fillRect((x - r) * d, (y - r) * d, 2 * r * d, 2 * r * d);
    }
    f.fillStyle = `rgba(255,255,255,${this.fogA * 0.55})`;
    f.fillRect(0, 0, this.fog.width, this.fog.height);
    // stipple the fog
    f.globalCompositeOperation = "source-atop";
    if (!this.stipple) {
      const sc = document.createElement("canvas");
      sc.width = sc.height = 24;
      const sx = sc.getContext("2d");
      sx.fillStyle = "rgba(17,17,17,.55)";
      for (let k = 0; k < 7; k++) {
        sx.fillRect(
          Math.floor(noise(k, 1) * 24),
          Math.floor(noise(k, 2) * 24),
          1,
          1,
        );
      }
      this.stipple = f.createPattern(sc, "repeat");
    }
    f.fillStyle = this.stipple;
    f.fillRect(0, 0, this.fog.width, this.fog.height);
    // lantern light clears the fog
    f.globalCompositeOperation = "destination-out";
    SPOTS.forEach((s, i) => {
      const lv = this.lanterns[i];
      if (!lv) return;
      const [x, y] = this.P(s.x, s.y);
      const r = (lv === 2 ? LIGHTHOUSE_R : LANTERN_R) * this.s * 1.08;
      const g = f.createRadialGradient(
        x * d,
        y * d,
        r * d * 0.55,
        x * d,
        y * d,
        r * d,
      );
      g.addColorStop(0, "rgba(0,0,0,1)");
      g.addColorStop(1, "rgba(0,0,0,0)");
      f.fillStyle = g;
      f.fillRect((x - r) * d, (y - r) * d, 2 * r * d, 2 * r * d);
    });
    f.globalCompositeOperation = "source-over";
    ctx.setTransform(1, 0, 0, 1, 0, 0);
    ctx.drawImage(this.fog, 0, 0);
    // forks: a faint "?" where boats must guess
    this.setScreen(ctx);
    ctx.font = `italic ${Math.max(12, 16 * this.s * 1.3)}px Georgia, serif`;
    ctx.textAlign = "center";
    ctx.textBaseline = "middle";
    for (const [id, n] of Object.entries(NODES)) {
      if (n.kind !== "fork") continue;
      if (this.lit(id)) continue;
      const [x, y] = this.P(n.x, n.y);
      ctx.fillStyle = "rgba(17,17,17,.45)";
      ctx.fillText("?", x, y);
    }
    // headland spots & lanterns (upright)
    const unit = Math.max(0.8, Math.min(1.4, this.s * 1.4));
    SPOTS.forEach((s, i) => {
      const [x, y] = this.P(s.x, s.y);
      const lv = this.lanterns[i];
      ctx.save();
      ctx.translate(x, y);
      ctx.scale(unit, unit);
      if (this.nope && this.nope.i === i) {
        ctx.translate(Math.sin(this.nope.t * 40) * 3, 0);
      }
      ctx.strokeStyle = INK;
      ctx.fillStyle = PAPER;
      if (!lv) {
        ctx.setLineDash([2, 3]);
        ctx.lineWidth = 1.1;
        ctx.beginPath();
        ctx.arc(0, 0, 11, 0, Math.PI * 2);
        ctx.fill();
        ctx.stroke();
        ctx.setLineDash([]);
        ctx.beginPath();
        ctx.moveTo(-4, 0);
        ctx.lineTo(4, 0);
        ctx.moveTo(0, -4);
        ctx.lineTo(0, 4);
        ctx.lineWidth = 1;
        ctx.stroke();
      } else if (lv === 1) { // lantern on a post
        ctx.lineWidth = 1.2;
        ctx.beginPath();
        ctx.moveTo(0, 12);
        ctx.lineTo(0, 0);
        ctx.stroke();
        ctx.beginPath();
        ctx.rect(-5, -10, 10, 10);
        ctx.fill();
        ctx.stroke();
        ctx.beginPath();
        ctx.moveTo(-6, -10);
        ctx.lineTo(0, -15);
        ctx.lineTo(6, -10);
        ctx.stroke();
        ctx.beginPath();
        ctx.moveTo(-2, -8);
        ctx.lineTo(-2, -2);
        ctx.moveTo(2, -8);
        ctx.lineTo(2, -2);
        ctx.lineWidth = 0.7;
        ctx.stroke();
      } else { // lighthouse
        ctx.lineWidth = 1.2;
        ctx.beginPath();
        ctx.moveTo(-7, 14);
        ctx.lineTo(-4, -10);
        ctx.lineTo(4, -10);
        ctx.lineTo(7, 14);
        ctx.closePath();
        ctx.fill();
        ctx.stroke();
        ctx.lineWidth = 0.8;
        ctx.beginPath();
        ctx.moveTo(-6.2, 7);
        ctx.lineTo(6.2, 7);
        ctx.moveTo(-5.4, 1);
        ctx.lineTo(5.4, 1);
        ctx.moveTo(-4.7, -5);
        ctx.lineTo(4.7, -5);
        ctx.stroke();
        ctx.beginPath();
        ctx.rect(-4, -17, 8, 7);
        ctx.fill();
        ctx.lineWidth = 1.2;
        ctx.stroke();
        ctx.beginPath();
        ctx.moveTo(-5, -17);
        ctx.lineTo(0, -21);
        ctx.lineTo(5, -17);
        ctx.stroke();
      }
      if (this.flash && this.flash.i === i) {
        ctx.globalAlpha = 1 - this.flash.t / 0.6;
        ctx.beginPath();
        ctx.arc(0, -4, 12 + this.flash.t * 40, 0, Math.PI * 2);
        ctx.lineWidth = 1;
        ctx.stroke();
      }
      ctx.restore();
    });
    // boats (logical space), then their flags & bubbles (upright)
    for (const b of this.boats) {
      if (b.state === "gone") continue;
      this.setLogical(ctx);
      ctx.save();
      ctx.globalAlpha = b.fade;
      ctx.translate(b.x, b.y);
      ctx.rotate(b.a);
      ctx.fillStyle = PAPER;
      ctx.strokeStyle = INK;
      ctx.lineWidth = 1.3;
      ctx.beginPath();
      ctx.moveTo(12, 0);
      ctx.quadraticCurveTo(2, -6.5, -11, -3.5);
      ctx.lineTo(-11, 3.5);
      ctx.quadraticCurveTo(2, 6.5, 12, 0);
      ctx.fill();
      ctx.stroke();
      ctx.lineWidth = 0.6;
      ctx.beginPath();
      ctx.moveTo(-8, -2.5);
      ctx.lineTo(-8, 2.5);
      ctx.moveTo(-3, -3.5);
      ctx.lineTo(-3, 3.5);
      ctx.moveTo(3, -3.4);
      ctx.lineTo(3, 3.4);
      ctx.stroke();
      ctx.beginPath();
      ctx.moveTo(-14, 6);
      ctx.lineTo(-24, 9);
      ctx.moveTo(-14, -6);
      ctx.lineTo(-24, -9);
      ctx.globalAlpha = b.fade * 0.5;
      ctx.stroke(); // wake
      ctx.restore();
      this.setScreen(ctx);
      const [x, y] = this.P(b.x, b.y);
      const fy = y - 17 * unit;
      ctx.save();
      ctx.globalAlpha = b.fade;
      ctx.strokeStyle = INK;
      ctx.lineWidth = 1;
      ctx.beginPath();
      ctx.moveTo(x, y - 4);
      ctx.lineTo(x, fy - 6 * unit);
      ctx.stroke();
      ctx.fillStyle = PAPER;
      ctx.beginPath();
      ctx.rect(x, fy - 14 * unit, 15 * unit, 12 * unit);
      ctx.fill();
      ctx.stroke();
      glyph(ctx, b.dest, x + 7.5 * unit, fy - 7.5 * unit, 11 * unit);
      if (b.bubble) {
        const a = Math.min(1, (1.4 - b.bubble.t) * 2);
        ctx.globalAlpha = a * b.fade;
        ctx.font = `italic ${13 * unit}px Georgia, serif`;
        ctx.textAlign = "left";
        ctx.textBaseline = "middle";
        const bx = x + 18 * unit, by = fy - 18 * unit - b.bubble.t * 6;
        const tw = ctx.measureText(b.bubble.text).width;
        ctx.fillStyle = PAPER;
        ctx.fillRect(bx - 3, by - 8 * unit, tw + 6, 16 * unit);
        ctx.strokeRect(bx - 3, by - 8 * unit, tw + 6, 16 * unit);
        ctx.fillStyle = INK;
        ctx.fillText(b.bubble.text, bx, by);
      }
      ctx.restore();
    }
    // the Cheshire Cat
    if (this.cat) {
      const c = this.cat;
      const [x, y] = this.P(c.x, c.y);
      const appear = Math.min(1, c.t / 0.8);
      const leaving = c.state === "leaving" ? Math.min(1, c.t / 0.9) : 0;
      const sc = 0.42 * unit;
      ctx.save();
      ctx.translate(x, y);
      ctx.scale(sc, sc);
      ctx.translate(-60, -10);
      ctx.strokeStyle = INK;
      ctx.fillStyle = INK;
      ctx.lineCap = "round";
      ctx.lineJoin = "round";
      ctx.globalAlpha = appear * (1 - Math.min(1, leaving * 3)) *
        (c.state === "on" ? 0.9 : 1);
      ctx.fillStyle = "rgba(255,255,255,.75)";
      ctx.fill(CAT_HEAD);
      ctx.lineWidth = 1.8;
      ctx.stroke(CAT_HEAD);
      ctx.globalAlpha = appear * (1 - Math.min(1, leaving * 2));
      ctx.lineWidth = 1.6;
      ctx.stroke(CAT_EYES);
      ctx.fillStyle = INK;
      ctx.fill(CAT_PUPILS);
      ctx.globalAlpha = appear * (1 - leaving);
      ctx.translate(60, 30);
      ctx.scale(1 + leaving * 0.4, 1 + leaving * 0.25);
      ctx.translate(-60, -30 - leaving * 30);
      ctx.fill(CAT_MOUTH);
      ctx.fillStyle = PAPER;
      ctx.fill(CAT_TEETH);
      ctx.restore();
    }
  }

  exit() {
    if (this.exiting) return;
    this.exiting = true;
    this.onExit();
  }
  destroy() {
    this.running = false;
    this.ro.disconnect();
    document.removeEventListener("keydown", this.onKey);
    document.removeEventListener("visibilitychange", this.onVis);
    this.canvas.remove();
    this.ui.remove();
  }
}

// ---------------------------------------------------------------- entry point
let active = null;
export async function start(stage) {
  if (active) return;
  active = true;
  if (!document.getElementById("fjord-game-css")) {
    document.head.append(el("style", { id: "fjord-game-css", text: CSS }));
  }
  const img = stage.querySelector("img");
  const button = stage.querySelector(".site-footer-play");
  stage.classList.add("fjord-stage");
  const from = stage.getBoundingClientRect().height;
  stage.style.height = `${from}px`;
  button && (button.hidden = true);
  // 1. rule the plate over the engraving
  stage.scrollIntoView({ behavior: REDUCED ? "auto" : "smooth", block: "end" });
  await curtain(stage, "in");
  // 2. grow the stage to game size (behind the ruled plate)
  const w = stage.clientWidth;
  const portrait = w < 640;
  const to = portrait
    ? Math.round(Math.min(innerHeight * 0.88, (w * L.w) / L.h))
    : Math.round(
      Math.max(420, Math.min(innerHeight * 0.85, 660, (w * L.h) / L.w)),
    );
  img.style.visibility = "hidden";
  stage.style.height = `${to}px`;
  await new Promise((r) => setTimeout(r, REDUCED ? 0 : 620));
  stage.scrollIntoView({ behavior: REDUCED ? "auto" : "smooth", block: "end" });
  // 3. reveal the map
  const ruled = stage.querySelector(".fjord-curtain");
  const game = new Game(stage, async () => {
    // and back again
    await curtain(stage, "in");
    game.destroy();
    stage.style.height = `${from}px`;
    await new Promise((r) => setTimeout(r, REDUCED ? 0 : 620));
    img.style.visibility = "";
    stage.querySelectorAll(".fjord-curtain").forEach((c) => c.remove());
    await curtain(stage, "out");
    stage.style.height = "";
    stage.classList.remove("fjord-stage");
    button && (button.hidden = false);
    button?.focus({ preventScroll: true });
    active = null;
  });
  if (SPEED !== 1) window.__fjordGame = game; // test hook (?fjordspeed=N)
  ruled?.remove();
  await curtain(stage, "out");
  return game;
}
