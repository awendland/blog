"""Engraving-style fjord footer, generated as SVG pen lines (stdlib only).

View: high on a cliff edge. A path wends across the bare rock ledge you stand
on to a cairn at the drop; far below, the fjord winds away; across it, a great
slope with two turf-roofed farms, a waterfall, and a path along the far shore
that switchbacks up to the ridge. Tone = hatch density + cross-hatch layers,
lighter with distance.

Usage: mise run footer:generate  (or: python3 scripts/fjord-footer.py static/footer-fjord.svg)
Standard library only; output is deterministic (fixed seeds).
"""
import math, random, sys

W, H = 1600, 600
HORIZON = 340
random.seed(7)

# ------------------------------------------------------------------ noise
_P = list(range(256)); random.shuffle(_P); _P += _P
def _h(ix, iy): return _P[(_P[ix & 255] + iy) & 255] / 255.0
def _s(t): return t * t * (3 - 2 * t)
def vnoise(x, y):
    ix, iy = math.floor(x), math.floor(y); fx, fy = x - ix, y - iy
    a, b, c, d = _h(ix, iy), _h(ix + 1, iy), _h(ix, iy + 1), _h(ix + 1, iy + 1)
    u, v = _s(fx), _s(fy)
    return (a * (1 - u) + b * u) * (1 - v) + (c * (1 - u) + d * u) * v
def fbm(x, y, oct=4):
    s, amp, f, norm = 0, 1, 1, 0
    for _ in range(oct):
        s += amp * vnoise(x * f, y * f); norm += amp; amp *= 0.5; f *= 2
    return s / norm

# ------------------------------------------------------------------ geometry
def inside(pt, poly):
    x, y = pt; c = False; n = len(poly)
    for i in range(n):
        x1, y1 = poly[i]; x2, y2 = poly[(i + 1) % n]
        if (y1 > y) != (y2 > y) and x < (x2 - x1) * (y - y1) / (y2 - y1) + x1: c = not c
    return c

def interp_y(line, x):
    pts = sorted(line)
    if x <= pts[0][0]: return pts[0][1]
    for (x1, y1), (x2, y2) in zip(pts, pts[1:]):
        if x1 <= x <= x2: return y1 + (y2 - y1) * (x - x1) / max(1e-9, (x2 - x1))
    return pts[-1][1]

def spans(polys, angle, y_rot):
    ca, sa = math.cos(-angle), math.sin(-angle)
    xs = []
    for poly in polys:
        rp = [(x * ca - y * sa, x * sa + y * ca) for x, y in poly]
        n = len(rp)
        for i in range(n):
            (x1, y1), (x2, y2) = rp[i], rp[(i + 1) % n]
            if (y1 > y_rot) != (y2 > y_rot):
                xs.append(x1 + (x2 - x1) * (y_rot - y1) / (y2 - y1))
    xs.sort()
    return list(zip(xs[0::2], xs[1::2]))

def bbox_rot(polys, angle):
    ca, sa = math.cos(-angle), math.sin(-angle)
    ys = [x * sa + y * ca for p in polys for x, y in p]
    return min(ys), max(ys)

STROKES = {}
def emit(width, pts):
    if len(pts) >= 2: STROKES.setdefault(round(width, 2), []).append(pts)
polyline = emit
def clipline(width, pts, occluders, step=3):
    """Draw a polyline, hiding the parts behind nearer shapes."""
    dense = []
    for (x1, y1), (x2, y2) in zip(pts, pts[1:]):
        n = max(1, int(math.dist((x1, y1), (x2, y2)) / step))
        dense += [(x1 + (x2 - x1) * i / n, y1 + (y2 - y1) * i / n) for i in range(n)]
    dense.append(pts[-1])
    cur = []
    for p in dense:
        if any(inside(p, o) for o in occluders):
            if len(cur) > 1: emit(width, cur)
            cur = []
        else: cur.append(p)
    if len(cur) > 1: emit(width, cur)

def hatch(polys, angle_deg, spacing, tone, threshold, width, step=9, wobble=0.5, seed=0, minlen=5):
    ang = math.radians(angle_deg)
    ca, sa = math.cos(ang), math.sin(ang)
    lo, hi = bbox_rot(polys, ang)
    y = lo + spacing * (0.3 + (seed % 5) / 7)
    k = 0
    while y < hi:
        for xa, xb in spans(polys, ang, y):
            cur = []
            x = xa
            while True:
                xx = min(x, xb)
                yy = y + (vnoise(xx * 0.025 + seed * 3.1, k * 0.61) - 0.5) * 2 * wobble
                px, py = xx * ca - yy * sa, xx * sa + yy * ca
                mid_ok = True
                if cur:
                    mx, my = (cur[-1][0] + px) / 2, (cur[-1][1] + py) / 2
                    mid_ok = tone(mx, my) > threshold
                if tone(px, py) > threshold and mid_ok:
                    cur.append((px, py))
                else:
                    if len(cur) >= 2 and math.dist(cur[0], cur[-1]) >= minlen: emit(width, cur)
                    cur = []
                if xx >= xb: break
                x += step
            if len(cur) >= 2 and math.dist(cur[0], cur[-1]) >= minlen: emit(width, cur)
        y += spacing; k += 1

def roughen(pts, amp, seed, seg=8):
    out = []
    for (x1, y1), (x2, y2) in zip(pts, pts[1:]):
        n = max(1, int(math.dist((x1, y1), (x2, y2)) / seg))
        for i in range(n):
            f = i / n
            x, y = x1 + (x2 - x1) * f, y1 + (y2 - y1) * f
            d = (fbm(x * 0.045 + seed, y * 0.045 + seed) - 0.5) * 2 * amp if i else 0
            out.append((x, y + d))
    out.append(pts[-1])
    return out

def ridge_shadow_side(ridge, x, dx=6):
    """+1 where the ridge falls away to the right (face turned from a right-hand sun)... used for snow/shade."""
    return interp_y(ridge, x + dx) - interp_y(ridge, x - dx)

# ------------------------------------------------------------------ scene: high on a cliff edge
# You stand on a bare rock ledge (bottom left); a path wends from your feet to
# the edge. Far below, the fjord is a ribbon of water; across it a great slope
# with two turf-roofed farms, a waterfall, and a path that follows the far
# shore and switchbacks up to the ridge. Snowy ranges recede behind.

# ---- helpers: paths, houses, spruces
def chaikin(pts, n=3):
    for _ in range(n):
        out = [pts[0]]
        for (x1, y1), (x2, y2) in zip(pts, pts[1:]):
            out += [(0.75 * x1 + 0.25 * x2, 0.75 * y1 + 0.25 * y2), (0.25 * x1 + 0.75 * x2, 0.25 * y1 + 0.75 * y2)]
        out.append(pts[-1]); pts = out
    return pts
def dist_seg(p, a, b):
    (px, py), (ax, ay), (bx, by) = p, a, b
    dx, dy = bx - ax, by - ay; L = dx * dx + dy * dy
    t = 0 if L == 0 else max(0, min(1, ((px - ax) * dx + (py - ay) * dy) / L))
    return math.hypot(px - (ax + t * dx), py - (ay + t * dy))
PATHS = []
def add_path(pts, w0, w1, occluders=()):
    sm = chaikin(pts); n = len(sm)
    ws = [w0 + (w1 - w0) * i / max(1, n - 1) for i in range(n)]
    xs = [x for x, _ in sm]; ys = [y for _, y in sm]; wm = max(w0, w1)
    PATHS.append((sm, ws, (min(xs) - wm, min(ys) - wm, max(xs) + wm, max(ys) + wm), list(occluders)))
def on_path(x, y, pad=0.0):
    for pts, ws, (x0, y0, x1, y1), _ in PATHS:
        if x0 <= x <= x1 and y0 <= y <= y1:
            for i, (a, b) in enumerate(zip(pts, pts[1:])):
                if dist_seg((x, y), a, b) <= ws[i] / 2 + pad: return True
    return False

def house(x, y, w, h):
    polyline(0.6, [(x, y), (x, y - h), (x + w, y - h), (x + w, y)])
    for i in range(int(w / 2.2)):
        xx = x + 1.1 + i * 2.2
        polyline(0.3, [(xx, y - h + 0.6), (xx, y - 0.4)])
    peak = (x + w / 2, y - h - h * 0.85)
    polyline(0.8, [(x - 2, y - h + 0.4), peak, (x + w + 2, y - h + 0.4)])
    for i in range(1, 5):
        f = i / 5
        a = (x - 2 + (peak[0] - x + 2) * f, y - h + 0.4 + (peak[1] - y + h - 0.4) * f)
        b = (x + w + 2 - (x + w + 2 - peak[0]) * f, y - h + 0.4 + (peak[1] - y + h - 0.4) * f)
        polyline(0.3, [a, b])
    polyline(1.1, [(x + w * 0.62, y), (x + w * 0.62, y - h * 0.6)])

def spruce(x, y, s, width=0.5):
    polyline(width, [(x, y), (x, y - 11 * s)])
    for i in range(6):
        yy = y - 1.5 * s - i * 1.65 * s; half = (6 - i) * 0.95 * s
        polyline(width, [(x - half, yy + 1.4 * s), (x, yy), (x + half, yy + 1.4 * s)])

# ---- geometry (back to front)
FAR_RIDGE = roughen([(-10, 240), (80, 222), (160, 236), (250, 196), (330, 214), (420, 180), (500, 206), (580, 170),
                     (660, 198), (740, 176), (820, 204), (900, 186), (990, 214), (1080, 196), (1160, 222), (1260, 200),
                     (1350, 226), (1450, 204), (1540, 230), (1610, 216)], 5, 1)
FAR = FAR_RIDGE + [(1610, 380), (-10, 380)]
MIDL_RIDGE = roughen([(-10, 300), (60, 276), (140, 288), (220, 250), (300, 270), (380, 234), (460, 262), (540, 244),
                      (620, 282), (690, 330), (720, 400)], 6, 2)
MIDL = MIDL_RIDGE + [(560, 402), (-10, 450)]
OPP_RIDGE = roughen([(600, 332), (660, 302), (720, 268), (780, 226), (850, 188), (910, 160), (980, 140), (1050, 120),
                     (1120, 104), (1180, 116), (1240, 100), (1310, 124), (1380, 140), (1450, 130), (1530, 160),
                     (1610, 176)], 7, 3)
FAR_SHORE = roughen([(560, 396), (640, 392), (720, 398), (800, 410), (880, 414), (960, 406), (1040, 412), (1120, 426),
                     (1200, 434), (1300, 438), (1400, 446), (1500, 456), (1610, 462)], 3, 11)
OPP = OPP_RIDGE + list(reversed(FAR_SHORE))
NEAR_SHORE = roughen([(600, 404), (700, 424), (780, 446), (860, 452), (940, 444), (1020, 456), (1100, 478), (1180, 488),
                      (1260, 484), (1340, 496), (1440, 516), (1530, 526), (1610, 530)], 4, 12)
WATER = FAR_SHORE + list(reversed(NEAR_SHORE))
NEAR_R = NEAR_SHORE + [(1610, 610), (-10, 610), (-10, 470), (300, 440), (560, 404)]
LEDGE_TOP = roughen([(-10, 430), (120, 437), (260, 449), (400, 467), (520, 489), (600, 516)], 4, 4)
LEDGE = LEDGE_TOP + [(612, 540), (606, 610), (-10, 610)]
LEDGE_FACE = [(600, 516), (640, 530), (668, 562), (680, 610), (606, 610), (612, 540)]

FARM_A = roughen([(958, 314), (986, 298), (1036, 294), (1062, 306)], 2, 8) + [(1034, 320), (976, 322)]
FARM_B = roughen([(1222, 386), (1248, 372), (1290, 371), (1304, 384)], 2, 9) + [(1272, 393)]
FALLS = [(1444, 134), (1450, 134), (1446, 220), (1438, 300), (1430, 380), (1428, 448), (1420, 448), (1422, 380),
         (1430, 300), (1438, 220)]

# ---- paths (wending)
add_path([(24, 610), (60, 584), (140, 566), (196, 546), (172, 520), (226, 502), (318, 492), (380, 482), (440, 478),
          (506, 488)], 22, 7)                                                  # your path, to the edge
add_path([(640, 386), (820, 398), (1000, 410), (1236, 424)], 1.4, 2.6)          # along the far shore
add_path([(1236, 424), (1210, 410), (1262, 396), (1252, 382), (1200, 366), (1140, 350), (1100, 334), (1060, 318),
          (1032, 306), (1062, 288), (1110, 272), (1072, 252), (1122, 234), (1082, 212), (1132, 192), (1096, 172),
          (1136, 152), (1110, 130), (1120, 108)], 3.8, 1.8)                       # up past both farms to the ridge

NEARER = {"SKY": [LEDGE, LEDGE_FACE, NEAR_R, WATER, OPP, MIDL, FAR], "FAR": [LEDGE, LEDGE_FACE, NEAR_R, WATER, OPP, MIDL],
          "MIDL": [LEDGE, LEDGE_FACE, NEAR_R, WATER, OPP], "OPP": [LEDGE, LEDGE_FACE, NEAR_R, WATER],
          "WATER": [LEDGE, LEDGE_FACE, NEAR_R], "NEAR_R": [LEDGE, LEDGE_FACE], "LEDGE": [], "FACE": [LEDGE]}
def occ(level, tone):
    def t(x, y):
        if on_path(x, y): return -9
        for p in NEARER[level]:
            if inside((x, y), p): return -9
        return tone(x, y)
    return t

def make_tone(base, top, bottom, streak_amt=0.7, seed=0, streak_scale=(0.07, 0.0045)):
    def t(x, y):
        v = (y - top) / max(1, bottom - top)
        n = fbm(x * 0.011 + seed, y * 0.011)
        streak = fbm(x * streak_scale[0] + seed, y * streak_scale[1])
        return base + v * 0.25 + (n - 0.5) * 0.55 + (streak - 0.5) * streak_amt
    return t

# ---- sky
def sky_tone(x, y):
    return 1.0 - y / 200 + (fbm(x * 0.004 + 3, y * 0.018) - 0.5) * 0.9
hatch([[(-10, -10), (1610, -10), (1610, 380), (-10, 380)]], 0, 4.8, occ("SKY", sky_tone), 0.34, 0.4, step=10, wobble=0.2, seed=1, minlen=10)
for gx, gy, gs in ((380, 120, 0.9), (412, 104, 0.7), (1180, 64, 0.8)):
    polyline(0.6, [(gx - 7 * gs, gy + 1), (gx - 3 * gs, gy - 2.5 * gs), (gx, gy), (gx + 3 * gs, gy - 2.5 * gs), (gx + 7 * gs, gy + 1)])

# ---- far snowy ranges
def far_tone(x, y):
    below = y - interp_y(FAR_RIDGE, x)
    slope = interp_y(FAR_RIDGE, x + 6) - interp_y(FAR_RIDGE, x - 6)
    shade = 0.75 if slope < 0 else 0.4
    snow = 1 if below > 22 + fbm(x * 0.05, 1) * 26 else 0
    return shade * (0.5 + snow * 0.5) + (fbm(x * .03, y * .03) - .5) * .3
hatch([FAR], 68, 3.8, occ("FAR", far_tone), 0.4, 0.38, step=6, seed=2)
clipline(0.6, FAR_RIDGE, [LEDGE, NEAR_R, WATER, OPP, MIDL])

# ---- left middle range (behind the ledge)
MIDLt = occ("MIDL", make_tone(0.42, 240, 440, seed=3))
hatch([MIDL], 60, 3.6, MIDLt, 0.3, 0.45, seed=3)
hatch([MIDL], 135, 4.4, MIDLt, 0.7, 0.4, seed=4)
clipline(0.9, MIDL_RIDGE, [LEDGE, NEAR_R, WATER, OPP])

# ---- the opposite slope: gullies, two farms, waterfall
OPPt = occ("OPP", make_tone(0.5, 110, 450, streak_amt=0.85, seed=5, streak_scale=(0.05, 0.006)))
holes = [FARM_A, FARM_B, FALLS]
hatch([OPP] + holes, 116, 3.3, OPPt, 0.26, 0.55, seed=5)
hatch([OPP] + holes, 46, 3.9, OPPt, 0.6, 0.48, seed=6)
hatch([OPP] + holes, 160, 4.5, OPPt, 0.84, 0.42, seed=7)
clipline(1.1, OPP_RIDGE, [LEDGE, LEDGE_FACE, NEAR_R])
def gullies(n, seed):
    rnd = random.Random(seed)
    for _ in range(n):
        x = rnd.uniform(640, 1600); y = interp_y(OPP_RIDGE, x) + rnd.uniform(4, 30)
        pts = []; y_end = y + rnd.uniform(60, 220)
        while y < y_end:
            if inside((x, y), OPP) and not on_path(x, y, 2) and not any(inside((x, y), o) for o in (LEDGE, LEDGE_FACE, NEAR_R, WATER, FALLS)):
                pts.append((x, y))
            elif pts: break
            y += 6; x += rnd.uniform(-2.5, 2.5) + (fbm(x * .1, y * .1) - .5) * 2.5
        if len(pts) > 5: polyline(0.6, pts)
gullies(34, 21)
for meadow in (FARM_A, FARM_B):
    hatch([meadow], 0, 2.8, lambda x, y: 0.45 + (fbm(x * .07, y * .07) - .5) * .9, 0.46, 0.32, step=4, seed=8)
    polyline(0.45, meadow[:-2] if meadow is FARM_A else meadow[:-1])
house(990, 306, 13, 5.5); house(1012, 302, 9, 4.5); house(1036, 305, 7, 3.5)
house(1256, 382, 11, 4.5); house(1276, 379, 8, 3.8)
half = len(FALLS) // 2
polyline(0.5, FALLS[:half]); polyline(0.5, FALLS[half:] + [FALLS[0]])
rnd = random.Random(40)
for yy in range(140, 446, 6):
    xl = interp_y([(y, x) for x, y in FALLS[half:]], yy); xr = interp_y([(y, x) for x, y in FALLS[:half]], yy)
    if rnd.random() < 0.5: polyline(0.28, [((xl + xr) / 2 + rnd.uniform(-1, 1), yy), ((xl + xr) / 2 + rnd.uniform(-1, 1), yy + 4)])
rnd = random.Random(31)
for _ in range(70):  # spruces on the lower opposite slope
    x = rnd.uniform(650, 1600); y0 = interp_y(FAR_SHORE, x); y = y0 - rnd.uniform(4, 60)
    if inside((x, y), OPP) and not on_path(x, y, 3) and not any(inside((x, y), o) for o in (FARM_A, FARM_B, FALLS, LEDGE, LEDGE_FACE)):
        spruce(x, y, rnd.uniform(0.35, 0.55), 0.4)

# ---- the fjord far below: pale, shimmering, darker under the far shore
def water_tone(x, y):
    fs = interp_y(FAR_SHORE, x)
    near_far_shore = max(0, 1 - (y - fs) / 22)
    return 0.32 + near_far_shore * 0.5 + (fbm(x * 0.02, y * 0.3) - 0.5) * 0.9
hatch([WATER], 0, 3.0, occ("WATER", water_tone), 0.36, 0.4, step=6, wobble=0.3, seed=9, minlen=4)
clipline(0.8, FAR_SHORE, [LEDGE, LEDGE_FACE]); clipline(0.8, NEAR_SHORE, [LEDGE, LEDGE_FACE])
for gx, gy, gs in ((820, 432, 0.7), (858, 446, 0.55), (1310, 486, 0.6)):  # gulls below you
    polyline(0.55, [(gx - 7 * gs, gy + 1), (gx - 3 * gs, gy - 2.5 * gs), (gx, gy), (gx + 3 * gs, gy - 2.5 * gs), (gx + 7 * gs, gy + 1)])

# ---- the near slope falling away beneath you: dark spruce forest
NEARt = occ("NEAR_R", make_tone(0.42, 420, 600, streak_amt=0.5, seed=10))
hatch([NEAR_R], 150, 3.0, NEARt, 0.22, 0.6, seed=10)
hatch([NEAR_R], 70, 3.5, NEARt, 0.55, 0.5, seed=11)
hatch([NEAR_R], 110, 4.0, NEARt, 0.8, 0.45, seed=19)
rnd = random.Random(33)
for _ in range(120):
    x = rnd.uniform(620, 1610); y0 = interp_y(NEAR_SHORE, x); y = y0 + rnd.uniform(12, 140)
    if y < 606 and not inside((x, y), LEDGE) and not inside((x, y), LEDGE_FACE):
        s = 0.6 + (y - y0) / 60
        spruce(x, y, s * rnd.uniform(0.8, 1.2), 0.5 + s * 0.12)

# ---- the ledge you stand on
LEDGEt = occ("LEDGE", lambda x, y: 0.3 + (fbm(x * 0.012, y * 0.03) - 0.5) * 0.9 + max(0, (x - 420) / 400))
hatch([LEDGE], 8, 3.6, LEDGEt, 0.34, 0.55, step=8, wobble=0.8, seed=12)
hatch([LEDGE], 160, 4.4, LEDGEt, 0.7, 0.45, step=8, seed=13)
FACEt = occ("FACE", lambda x, y: 0.9)
hatch([LEDGE_FACE], 96, 2.4, FACEt, 0.2, 0.8, seed=14)
hatch([LEDGE_FACE], 30, 2.8, FACEt, 0.2, 0.6, seed=15)
polyline(2.2, LEDGE_TOP); polyline(1.8, [(600, 516), (612, 540), (606, 610)])
polyline(1.2, [(600, 516), (640, 530), (668, 562), (680, 610)])
rnd = random.Random(60)
for _ in range(16):  # cracks in the slab
    x = rnd.uniform(20, 560); y = interp_y(LEDGE_TOP, x) + rnd.uniform(14, 120)
    pts = [(x, y)]
    for _ in range(rnd.randint(4, 9)):
        x += rnd.uniform(6, 14); y += rnd.uniform(-3, 4)
        if not inside((x, y), LEDGE) or on_path(x, y, 2): break
        pts.append((x, y))
    if len(pts) > 2: polyline(0.8, pts)
for _ in range(40):  # tufts of grass
    x = rnd.uniform(10, 560); y = interp_y(LEDGE_TOP, x) + rnd.uniform(6, 140)
    if inside((x, y), LEDGE) and not on_path(x, y, 3):
        for dx in (-2, 0, 2):
            polyline(0.5, [(x + dx, y), (x + dx * 1.8 + rnd.uniform(-1, 1), y - rnd.uniform(4, 8))])
def cairn(x, y):  # stacked stones near the edge
    for i, (w, h) in enumerate(((14, 6), (11, 5), (8, 4.5), (5, 3.5))):
        cy = y - sum(hh for _, hh in ((14, 6), (11, 5), (8, 4.5), (5, 3.5))[:i]) - h / 2
        pts = [(x + math.cos(a) * w / 2, cy + math.sin(a) * h / 2) for a in [k * math.pi / 8 for k in range(17)]]
        polyline(0.8, pts)
        polyline(0.4, [(x - w / 4, cy + h / 4), (x + w / 4, cy + h / 4)])
cairn(470, 470)

# ---- path edges
rnd = random.Random(55)
for pts, ws, _, occl in PATHS:
    left, right = [], []
    for i, (x, y) in enumerate(pts):
        w = ws[i]
        (ax, ay) = pts[max(0, i - 1)]; (bx, by) = pts[min(len(pts) - 1, i + 1)]
        dx, dy = bx - ax, by - ay; L = math.hypot(dx, dy) or 1
        nx, ny = -dy / L, dx / L
        left.append((x + nx * w / 2, y + ny * w / 2)); right.append((x - nx * w / 2, y - ny * w / 2))
    ew = 0.4 + max(ws) * 0.04
    clipline(ew, left, occl, step=2); clipline(ew * 0.8, right, occl, step=2)
    for i, (x, y) in list(enumerate(pts))[::4]:
        w = ws[i]
        if w > 5 and rnd.random() < 0.6:  # stones on the tread
            ox, oy = rnd.uniform(-w / 3, w / 3), rnd.uniform(-w / 4, w / 4); r = 0.6 + w * 0.06
            polyline(0.5, [(x + ox - r, y + oy), (x + ox, y + oy - r * 0.6), (x + ox + r, y + oy), (x + ox, y + oy + r * 0.5), (x + ox - r, y + oy)])

# ------------------------------------------------------------------ output
def fmt(v): return str(int(round(v)))
out = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" preserveAspectRatio="xMidYMax slice" fill="none" stroke="#111" stroke-linecap="round" stroke-linejoin="round">']
for wdt in sorted(STROKES):
    parts = []
    for pl in STROKES[wdt]:
        pts = [(fmt(x), fmt(y)) for x, y in pl]
        dedup = [pts[0]] + [p for a, p in zip(pts, pts[1:]) if p != a]
        if len(dedup) < 2: continue
        parts.append("M" + " ".join(f"{x} {y}" for x, y in dedup))
    out.append(f'<path stroke-width="{wdt:g}" d="{" ".join(parts)}"/>')
out.append("</svg>")
svg = "\n".join(out)
open(sys.argv[1], "w").write(svg)
print(f"{len(svg)/1024:.0f} KB, {sum(len(v) for v in STROKES.values())} strokes")
