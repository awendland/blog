"""Engraving-style fjord footer, generated as SVG pen lines (stdlib only).

View: on the water, looking down a fjord between towering walls; a turf-roofed
farmstead on a meadow ledge. Light from the upper right: the left walls catch
it, the right walls are in shadow. Tone = hatch density + cross-hatch layers,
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

# ------------------------------------------------------------------ scene geometry
LEFT_SHORE = [(-10, 524), (200, 455), (380, 405), (520, 372), (620, 352), (690, 343)]
RIGHT_SHORE = [(1610, 532), (1400, 460), (1220, 410), (1080, 375), (980, 352), (910, 343)]

FAR_RIDGE = roughen([(540, 336), (575, 316), (610, 294), (650, 262), (690, 284), (730, 250), (760, 226), (800, 248),
                     (845, 210), (880, 238), (915, 254), (950, 242), (990, 274), (1030, 298), (1070, 336)], 5, 1)
FAR = FAR_RIDGE + [(1070, 342), (540, 342)]

L3_RIDGE = roughen([(540, 300), (575, 262), (612, 236), (650, 266), (700, 300), (722, 342)], 5, 2)
L3 = L3_RIDGE + [(690, 343), (620, 352), (540, 364)]
L2_RIDGE = roughen([(290, 172), (340, 148), (395, 132), (430, 160), (470, 150), (520, 196), (565, 228), (600, 270),
                    (632, 312), (640, 350)], 7, 3)
L2 = L2_RIDGE + [(620, 352), (520, 372), (380, 405), (290, 428)]
L1_RIDGE = roughen([(-10, 30), (50, 16), (110, 44), (165, 28), (215, 64), (262, 86), (300, 112), (318, 142), (326, 188), (346, 214),
                    (352, 266), (372, 296), (380, 352), (396, 372), (400, 404)], 7, 4)
L1 = L1_RIDGE + [(380, 405), (200, 455), (-10, 524)]

R3_RIDGE = roughen([(880, 342), (905, 300), (945, 262), (990, 240), (1030, 252), (1070, 286), (1090, 330), (1092, 380)], 5, 5)
R3 = R3_RIDGE + [(1080, 375), (980, 352), (910, 343)]
R2_RIDGE = roughen([(1000, 352), (1018, 300), (1050, 236), (1100, 186), (1150, 170), (1200, 140), (1262, 130), (1320, 150),
                    (1340, 250), (1336, 440)], 7, 6)
R2 = R2_RIDGE + [(1220, 410), (1080, 375)]
R1_RIDGE = roughen([(1186, 406), (1196, 372), (1200, 318), (1222, 290), (1228, 236), (1250, 206), (1258, 160), (1282, 134), (1322, 96), (1386, 62), (1446, 36),
                    (1520, 18), (1610, 8)], 9, 7)
R1 = R1_RIDGE + [(1610, 532), (1400, 460), (1220, 410)]

FALLS = [(1350, 98), (1356, 98), (1354, 150), (1349, 200), (1348, 240), (1341, 300), (1337, 360), (1335, 448),
         (1327, 448), (1329, 360), (1333, 300), (1340, 240), (1342, 200), (1347, 150)]
MEADOW = roughen([(430, 352), (452, 336), (486, 326), (522, 324), (556, 336)], 2, 9) + [(540, 356), (470, 368)]

WALLS = [("L1", L1), ("L2", L2), ("L3", L3), ("R1", R1), ("R2", R2), ("R3", R3), ("FAR", FAR)]
# ------------------------------------------------------------------ paths (wending)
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
PATHS = []  # (smoothed centreline, per-point widths, bbox, occluders)
def add_path(pts, w0, w1, occluders=()):
    sm = chaikin(pts)
    n = len(sm)
    ws = [w0 + (w1 - w0) * i / max(1, n - 1) for i in range(n)]
    xs = [x for x, _ in sm]; ys = [y for _, y in sm]; wm = max(w0, w1)
    PATHS.append((sm, ws, (min(xs) - wm, min(ys) - wm, max(xs) + wm, max(ys) + wm), list(occluders)))
def on_path(x, y, pad=0.0):
    for pts, ws, (x0, y0, x1, y1), _ in PATHS:
        if x0 <= x <= x1 and y0 <= y <= y1:
            for i, (a, b) in enumerate(zip(pts, pts[1:])):
                if dist_seg((x, y), a, b) <= ws[i] / 2 + pad: return True
    return False

# along the shore at the foot of the near cliff, past the farm, toward the far end
add_path([(0, 500), (60, 488), (110, 468), (160, 460), (210, 438), (262, 430), (310, 412), (352, 404), (392, 393),
          (420, 378), (446, 364), (490, 366), (540, 360), (584, 352), (624, 345), (660, 341), (690, 339)], 8, 1.2)
# from the farm, winding up to the ridge
add_path([(512, 330), (482, 314), (470, 292), (498, 268), (520, 242), (502, 216), (472, 198), (462, 174), (470, 154)], 4.2, 2.0, [L1])
# switchbacks traversing the shadowed cliff, right of the waterfall
add_path([(1452, 466), (1420, 440), (1384, 410), (1392, 396), (1440, 380), (1488, 360), (1494, 346), (1450, 322),
          (1404, 296), (1410, 282), (1460, 262), (1512, 236), (1516, 222), (1472, 196), (1440, 170), (1450, 158),
          (1500, 136), (1540, 108), (1536, 92), (1508, 64), (1500, 40)], 6, 2.2)
# through the spruces on the right shore
add_path([(1088, 372), (1128, 362), (1112, 340), (1146, 322), (1132, 300), (1160, 280), (1150, 262)], 2.6, 1.5, [R1])

NEARER = {"SKY": [L1, R1, L2, R2, L3, R3, FAR], "FAR": [L1, R1, L2, R2, L3, R3], "L3": [L1, L2], "R3": [R1, R2],
          "L2": [L1], "R2": [R1], "L1": [], "R1": []}
def occ(level, tone):
    def t(x, y):
        if on_path(x, y): return -9
        for p in NEARER[level]:
            if inside((x, y), p): return -9
        return tone(x, y)
    return t

# ------------------------------------------------------------------ sky
CLOUD = [(560, 230), (600, 206), (640, 200), (668, 180), (706, 172), (740, 186), (780, 176), (820, 186), (856, 182),
         (900, 200), (940, 214), (1000, 236), (900, 236), (760, 228), (640, 236)]
def sky_tone(x, y):
    fade = 1.0 - y / 210
    cloud = fbm(x * 0.004 + 3, y * 0.018)
    return fade + (cloud - 0.5) * 0.9
SKY = [(-10, -10), (1610, -10), (1610, 345), (-10, 345)]
hatch([SKY, CLOUD], 0, 4.8, occ("SKY", sky_tone), 0.32, 0.4, step=10, wobble=0.2, seed=1, minlen=10)

# ------------------------------------------------------------------ far range: snow on lit faces
def far_tone(x, y):
    below = y - interp_y(FAR_RIDGE, x)
    slope = ridge_shadow_side(FAR_RIDGE, x)  # >0: ridge descends to the right -> faces the right-hand sun
    shade = 0.75 if slope < 0 else 0.42
    snowline = 1 if below > 26 + fbm(x * 0.05, 1) * 30 else 0
    return shade * (0.5 + snowline * 0.5) + (fbm(x * .03, y * .03) - .5) * .3
hatch([FAR], 68, 3.6, occ("FAR", far_tone), 0.38, 0.4, step=6, seed=2)
clipline(0.7, FAR_RIDGE, [L1, R1, L2, R2, L3, R3])

# ------------------------------------------------------------------ walls
def make_tone(base, top, bottom, streak_amt=0.7, ledge_amt=0.25, seed=0):
    def t(x, y):
        v = (y - top) / max(1, bottom - top)            # 0 at ridge -> 1 at water
        n = fbm(x * 0.011 + seed, y * 0.011)
        streak = fbm(x * 0.07 + seed, y * 0.0045)       # vertical crevices
        ledge = math.sin(y * 0.09 + fbm(x * 0.01, y * 0.01) * 6)
        return base + v * 0.22 + max(0, v - 0.72) * 1.4 + (n - 0.5) * 0.55 + (streak - 0.5) * streak_amt + ledge * ledge_amt * 0.4
    return t

# lit left walls (lighter), shadowed right walls (darker)
L3t = occ("L3", make_tone(0.40, 230, 360, seed=1)); R3t = occ("R3", make_tone(0.62, 240, 380, seed=2))
hatch([L3], 60, 3.9, L3t, 0.34, 0.45, seed=3)
hatch([L3], 140, 4.6, L3t, 0.74, 0.4, seed=4)
hatch([R3], 118, 3.6, R3t, 0.25, 0.45, seed=5)
hatch([R3], 40, 4.2, R3t, 0.62, 0.4, seed=6)
clipline(0.8, L3_RIDGE, [L1, L2]); clipline(0.8, R3_RIDGE, [R1, R2])

L2t = occ("L2", make_tone(0.44, 130, 420, seed=3)); R2t = occ("R2", make_tone(0.66, 130, 440, seed=4))
hatch([L2, MEADOW], 58, 3.4, L2t, 0.3, 0.55, seed=7)
hatch([L2, MEADOW], 130, 4.0, L2t, 0.66, 0.48, seed=8)
hatch([R2], 122, 3.2, R2t, 0.2, 0.55, seed=9)
hatch([R2], 52, 3.7, R2t, 0.55, 0.48, seed=10)
hatch([R2], 160, 4.4, R2t, 0.84, 0.42, seed=11)
clipline(1.0, L2_RIDGE, [L1]); clipline(1.0, R2_RIDGE, [R1])
hatch([MEADOW], 0, 3.0, lambda x, y: 0.45 + (fbm(x * .06, y * .06) - .5) * .9, 0.45, 0.38, step=5, seed=12)
polyline(0.6, MEADOW[:-2])

L1t = occ("L1", make_tone(0.52, 20, 520, streak_amt=0.8, seed=5)); R1t = occ("R1", make_tone(0.74, 10, 530, streak_amt=0.8, seed=6))
hatch([L1], 66, 3.0, L1t, 0.26, 0.7, seed=13)
hatch([L1], 138, 3.5, L1t, 0.62, 0.55, seed=14)
hatch([L1], 100, 4.0, L1t, 0.86, 0.45, seed=15)
hatch([R1, FALLS], 114, 2.8, R1t, 0.14, 0.75, seed=16)
hatch([R1, FALLS], 44, 3.2, R1t, 0.48, 0.6, seed=17)
hatch([R1, FALLS], 160, 3.8, R1t, 0.78, 0.5, seed=18)
polyline(1.6, L1_RIDGE); polyline(1.6, R1_RIDGE)

def fissures(poly, ridge, n, x0, x1, seed, width=0.8):
    rnd = random.Random(seed)
    for _ in range(n):
        x = rnd.uniform(x0, x1)
        y = interp_y(ridge, x) + rnd.uniform(4, 60)
        pts = []
        length = rnd.uniform(60, 260)
        y_end = y + length
        while y < y_end:
            if inside((x, y), poly) and not on_path(x, y, 2): pts.append((x, y))
            elif pts: break
            y += 7; x += rnd.uniform(-3, 3) + (fbm(x * .1, y * .1) - .5) * 3
        if len(pts) > 5: polyline(width, pts)
fissures(L1, L1_RIDGE, 22, 0, 380, 21)
fissures(R1, R1_RIDGE, 22, 1215, 1600, 22, width=0.9)
fissures(L2, L2_RIDGE, 10, 410, 600, 23, width=0.6)
fissures(R2, R2_RIDGE, 10, 1030, 1190, 24, width=0.6)

# path edges: two fine lines, with a few stones along the tread
rnd = random.Random(55)
for pts, ws, _, occl in PATHS:
    left, right = [], []
    for i, (x, y) in enumerate(pts):
        w = ws[i]
        (ax, ay) = pts[max(0, i - 1)]; (bx, by) = pts[min(len(pts) - 1, i + 1)]
        dx, dy = bx - ax, by - ay; L = math.hypot(dx, dy) or 1
        nx, ny = -dy / L, dx / L
        left.append((x + nx * w / 2, y + ny * w / 2)); right.append((x - nx * w / 2, y - ny * w / 2))
    ew = 0.45 + max(ws) * 0.05
    clipline(ew, left, occl, step=2); clipline(ew * 0.8, right, occl, step=2)
    for i, (x, y) in list(enumerate(pts))[::5]:
        w = ws[i]
        if w > 3.5 and rnd.random() < 0.5 and not any(inside((x, y), o) for o in occl):
            ox, oy = rnd.uniform(-w / 4, w / 4), rnd.uniform(-w / 4, w / 4)
            polyline(0.5, [(x + ox - 0.8, y + oy), (x + ox + 0.8, y + oy)])

# ------------------------------------------------------------------ waterfall (white ribbon with spray)
half = len(FALLS) // 2
clipline(0.55, FALLS[:half], []); clipline(0.55, FALLS[half:] + [FALLS[0]], [])
rnd = random.Random(40)
for yy in range(104, 448, 7):  # falling water: short broken strokes inside the ribbon
    xl = interp_y([(y, x) for x, y in FALLS[half:]], yy); xr = interp_y([(y, x) for x, y in FALLS[:half]], yy)
    for xx in (xl + (xr - xl) * 0.33, xl + (xr - xl) * 0.66):
        if rnd.random() < 0.55: polyline(0.3, [(xx + rnd.uniform(-1, 1), yy), (xx + rnd.uniform(-1, 1), yy + 5)])
for ly in (200, 240, 300):  # ledges where the fall breaks
    xl = interp_y([(y, x) for x, y in FALLS[half:]], ly); xr = interp_y([(y, x) for x, y in FALLS[:half]], ly)
    polyline(0.5, [(xl - 3, ly), (xl + 2, ly - 3), (xr - 2, ly - 3), (xr + 3, ly)])
for k in range(14):
    cx = 1322 + rnd.uniform(-18, 18); cy = 452 + rnd.uniform(-8, 3)
    polyline(0.4, [(cx - 5, cy), (cx - 2, cy - 3 - rnd.random() * 2), (cx + 3, cy - 3), (cx + 6, cy)])

# ------------------------------------------------------------------ gulls
for gx, gy, gs in ((560, 120, 1.0), (590, 104, 0.8), (930, 140, 0.9), (1010, 96, 0.7)):
    polyline(0.7, [(gx - 7 * gs, gy + 1), (gx - 3 * gs, gy - 2.5 * gs), (gx, gy), (gx + 3 * gs, gy - 2.5 * gs), (gx + 7 * gs, gy + 1)])

# ------------------------------------------------------------------ farmstead (turf roofs)
def house(x, y, w, h):
    polyline(0.7, [(x, y), (x, y - h), (x + w, y - h), (x + w, y)])
    for i in range(int(w / 2.2)):                       # timber walls
        xx = x + 1.2 + i * 2.2
        polyline(0.35, [(xx, y - h + 0.8), (xx, y - 0.5)])
    peak = (x + w / 2, y - h - h * 0.85)
    polyline(0.9, [(x - 2.5, y - h + 0.5), peak, (x + w + 2.5, y - h + 0.5)])
    for i in range(1, 6):                                # grass on the roof
        f = i / 6
        a = (x - 2.5 + (peak[0] - x + 2.5) * f, y - h + 0.5 + (peak[1] - y + h - 0.5) * f)
        b = (x + w + 2.5 - (x + w + 2.5 - peak[0]) * f, y - h + 0.5 + (peak[1] - y + h - 0.5) * f)
        polyline(0.35, [a, b])
    polyline(1.3, [(x + w * 0.62, y), (x + w * 0.62, y - h * 0.6)])  # door
    polyline(0.6, [(x + w * 0.2, y - h * 0.65), (x + w * 0.35, y - h * 0.65)])  # window
house(468, 341, 19, 8); house(496, 336, 14, 6.5); house(452, 347, 10, 5); house(526, 334, 8, 4.5)
polyline(0.45, [(444, 352), (470, 345), (500, 342), (548, 336)])
for i in range(16):  # fence posts
    x = 446 + i * 7; y = interp_y([(444, 354), (548, 339)], x)
    polyline(0.4, [(x, y), (x, y - 3)])

# ------------------------------------------------------------------ spruces
def spruce(x, y, s):
    polyline(0.5, [(x, y), (x, y - 11 * s)])
    for i in range(6):
        yy = y - 1.5 * s - i * 1.65 * s; half = (6 - i) * 0.95 * s
        polyline(0.5, [(x - half, yy + 1.4 * s), (x, yy), (x + half, yy + 1.4 * s)])
def forest(shore, x0, x1, count, seed, depth):
    rnd = random.Random(seed)
    for _ in range(count):
        x = rnd.uniform(x0, x1); y0 = interp_y(shore, x)
        y = y0 - rnd.uniform(2, depth) * (y0 - HORIZON + 30) / 160
        s = 0.35 + (y0 - HORIZON) / 170
        if on_path(x, y, 4) or on_path(x, y - 8 * s, 4): continue
        spruce(x, y, s * rnd.uniform(0.8, 1.25))
forest(LEFT_SHORE, 250, 430, 30, 31, 40)
forest(LEFT_SHORE, 560, 640, 18, 34, 30)
forest(RIGHT_SHORE, 1020, 1185, 26, 32, 40)
forest(RIGHT_SHORE, 1400, 1590, 16, 33, 30)

polyline(0.9, LEFT_SHORE); polyline(0.9, RIGHT_SHORE)

# ------------------------------------------------------------------ water
def shore_at(x):
    if x < 690: return interp_y(LEFT_SHORE, x)
    if x > 910: return interp_y(RIGHT_SHORE, x)
    return HORIZON + 2
WATER = [(-10, 524), (200, 455), (380, 405), (520, 372), (620, 352), (690, 343), (910, 343), (980, 352), (1080, 375),
         (1220, 410), (1400, 460), (1610, 532), (1610, 610), (-10, 610)]
REFL = {"L1": .55, "R1": .8, "L2": .45, "R2": .65, "L3": .35, "R3": .45, "FAR": .2}
def reflection(x, y):
    ys = shore_at(x)
    my = ys - (y - ys) * 1.0
    for name, p in WALLS:
        if inside((x, my), p): return REFL[name]
    return 0.0
def water_pass(start_gap, threshold_fn, width_fn, seed):
    y = HORIZON + 2.0; gap = start_gap; k = 0
    while y < H + 5:
        wob = 0.4
        for xa, xb in spans([WATER], 0, y):
            cur = []; x = xa
            while x <= xb:
                yy = y + (vnoise(x * 0.04 + seed, k * 0.5) - 0.5) * wob
                if threshold_fn(x, y, k): cur.append((x, yy))
                else:
                    if len(cur) >= 2: polyline(width_fn(y), cur)
                    cur = []
                x += 6
            if len(cur) >= 2: polyline(width_fn(y), cur)
        y += gap; gap = min(gap * 1.05, 10); k += 1
# base ripples everywhere, broken
water_pass(1.7, lambda x, y, k: fbm(x * 0.015 + k * 0.37, y * 0.3) > 0.42 - reflection(x, y) * 0.5,
           lambda y: 0.4 + (y - HORIZON) / 650, 1)
# extra lines in reflections (darker)
water_pass(2.4, lambda x, y, k: reflection(x, y) > 0.3 and fbm(x * 0.02, y * 0.2 + 9) < reflection(x, y) + 0.15,
           lambda y: 0.45 + (y - HORIZON) / 700, 2)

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
