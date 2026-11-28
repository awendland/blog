"""Engraving-style fjord footer, generated as SVG pen lines (stdlib only).

View: from a meadow sloping down to the fjord, framed by wooded knolls. Paths
wend everywhere: a trail forks at a cairn (to a boathouse and jetty, along the
hillside, up into the trees), a path follows the shore, and across the water
paths run along the far shore, past two turf-roofed farms, up to the ridge and
beside a waterfall. Tone = hatch density + cross-hatch layers, lighter with
distance.

Usage: mise run footer:generate  (or: python3 scripts/fjord-footer.py assets/art/footer-fjord.svg)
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

# ------------------------------------------------------------------ scene: a meadow above the fjord
# You stand on a hillside meadow that slopes down to the water. A trail forks at
# a cairn: down to a boathouse (naust) and jetty, along the hillside, and up
# out of the frame; a path follows the shore. Across the water, a great slope
# with two turf-roofed farms, a waterfall, and paths along the far shore and
# up to the ridge; snowy ranges recede behind.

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
    for pts, ws, (x0, y0, x1, y1), occl in PATHS:
        if x0 <= x <= x1 and y0 <= y <= y1 and not any(inside((x, y), o) for o in occl):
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
FAR_SHORE = roughen([(-10, 416), (150, 410), (300, 404), (450, 398), (560, 396), (640, 392), (720, 398), (800, 408),
                     (880, 412), (960, 404), (1040, 410), (1120, 420), (1200, 428), (1300, 432), (1400, 440), (1500, 448),
                     (1610, 452)], 3, 11)
MIDL_RIDGE = roughen([(-10, 300), (60, 276), (140, 288), (220, 250), (300, 270), (380, 234), (460, 262), (540, 244),
                      (620, 282), (690, 330), (730, 398)], 6, 2)
MIDL = MIDL_RIDGE + list(reversed([p for p in FAR_SHORE if p[0] <= 730]))
OPP_RIDGE = roughen([(600, 332), (660, 302), (720, 268), (780, 226), (850, 188), (910, 160), (980, 140), (1050, 120),
                     (1120, 104), (1180, 116), (1240, 100), (1310, 124), (1380, 140), (1450, 130), (1530, 160),
                     (1610, 176)], 7, 3)
OPP = OPP_RIDGE + list(reversed([p for p in FAR_SHORE if p[0] >= 590]))
NEAR_SHORE = roughen([(-10, 474), (120, 470), (260, 478), (380, 490), (440, 494), (480, 494), (540, 486), (640, 482),
                      (760, 488), (880, 500), (1000, 506), (1120, 500), (1240, 510), (1380, 522), (1500, 530),
                      (1610, 534)], 3, 12)
WATER = FAR_SHORE + list(reversed(NEAR_SHORE))
FG = NEAR_SHORE + [(1610, 610), (-10, 610)]
KL_TOP = roughen([(-10, 418), (28, 404), (58, 412), (92, 432), (118, 428), (148, 452), (168, 478), (196, 490), (214, 516),
                  (236, 556), (244, 612)], 8, 13)
KL = KL_TOP + [(-10, 612)]
KR_TOP = roughen([(1612, 438), (1576, 430), (1548, 442), (1520, 440), (1494, 466), (1470, 476), (1448, 508), (1430, 530),
                  (1420, 570), (1416, 612)], 8, 14)
KR = KR_TOP + [(1612, 612)]

FARM_A = roughen([(958, 314), (986, 298), (1036, 294), (1062, 306)], 2, 8) + [(1034, 320), (976, 322)]
FARM_B = roughen([(1222, 386), (1248, 372), (1290, 371), (1304, 384)], 2, 9) + [(1272, 393)]
FALLS = [(1444, 134), (1450, 134), (1446, 220), (1438, 300), (1430, 380), (1428, 440), (1420, 440), (1422, 380),
         (1430, 300), (1438, 220)]

# ---- paths (wending)
add_path([(740, 614), (716, 596), (726, 574), (690, 560), (650, 552)], 28, 16)            # the trail at your feet...
add_path([(650, 552), (612, 544), (590, 528), (548, 522), (528, 510), (500, 502), (482, 497)], 15, 6)  # ...to the boathouse
add_path([(650, 552), (720, 546), (790, 532), (860, 540), (940, 552), (1020, 546), (1100, 552), (1180, 566),
          (1260, 562), (1340, 574), (1430, 590), (1520, 604)], 13, 18, [KR])                # ...along the hillside
add_path([(650, 552), (580, 562), (500, 576), (420, 570), (350, 552), (290, 540), (240, 526), (190, 520)], 13, 11, [KL])  # ...up left
add_path([(468, 499), (420, 503), (360, 498), (300, 492), (240, 490), (180, 486), (120, 482)], 5, 6, [KL])  # along the shore
add_path([(640, 386), (820, 398), (1000, 404), (1236, 422)], 1.4, 2.4)                    # along the far shore
add_path([(1236, 422), (1210, 410), (1262, 396), (1252, 382), (1200, 366), (1140, 350), (1100, 334), (1060, 318),
          (1032, 306), (1062, 288), (1110, 272), (1072, 252), (1122, 234), (1082, 212), (1132, 192), (1096, 172),
          (1136, 152), (1110, 130), (1120, 108)], 3.8, 1.8)                                # past both farms to the ridge
add_path([(1290, 378), (1340, 352), (1320, 322), (1380, 292), (1352, 262), (1402, 232), (1380, 202), (1416, 172),
          (1408, 146)], 3, 1.6)                                                            # up beside the waterfall
add_path([(40, 412), (110, 384), (92, 356), (156, 326), (138, 300), (198, 274), (226, 256)], 2.2, 1.2)  # over the saddle

NEARER = {"SKY": [KL, KR, FG, WATER, OPP, MIDL, FAR], "FAR": [KL, KR, FG, WATER, OPP, MIDL], "MIDL": [KL, KR, FG, WATER, OPP],
          "OPP": [KL, KR, FG, WATER], "WATER": [KL, KR, FG], "FG": [KL, KR], "K": []}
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
clipline(0.6, FAR_RIDGE, [FG, WATER, OPP, MIDL])

# ---- left middle range, across the water
MIDLt = occ("MIDL", make_tone(0.42, 240, 440, seed=3))
hatch([MIDL], 60, 3.6, MIDLt, 0.3, 0.45, seed=3)
hatch([MIDL], 135, 4.4, MIDLt, 0.7, 0.4, seed=4)
clipline(0.9, MIDL_RIDGE, [FG, WATER, OPP])

# ---- the opposite slope: gullies, two farms, waterfall
OPPt = occ("OPP", make_tone(0.5, 110, 450, streak_amt=0.85, seed=5, streak_scale=(0.05, 0.006)))
holes = [FARM_A, FARM_B, FALLS]
hatch([OPP] + holes, 116, 3.3, OPPt, 0.26, 0.55, seed=5)
hatch([OPP] + holes, 46, 3.9, OPPt, 0.6, 0.48, seed=6)
hatch([OPP] + holes, 160, 4.5, OPPt, 0.84, 0.42, seed=7)
clipline(1.1, OPP_RIDGE, [FG])
def gullies(n, seed):
    rnd = random.Random(seed)
    for _ in range(n):
        x = rnd.uniform(640, 1600); y = interp_y(OPP_RIDGE, x) + rnd.uniform(4, 30)
        pts = []; y_end = y + rnd.uniform(60, 220)
        while y < y_end:
            if inside((x, y), OPP) and not on_path(x, y, 2) and not any(inside((x, y), o) for o in (FG, WATER, FALLS)):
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
    if inside((x, y), OPP) and not on_path(x, y, 3) and not any(inside((x, y), o) for o in (FARM_A, FARM_B, FALLS, FG, WATER)):
        spruce(x, y, rnd.uniform(0.35, 0.55), 0.4)

# ---- the fjord, close below: reflections of the far slopes, ripples
def shore_y(x): return interp_y(FAR_SHORE, x)
def water_tone(x, y):
    fs = shore_y(x)
    my = fs - (y - fs) * 1.3
    refl = 0.0
    for name, p, v in (("OPP", OPP, 0.55), ("MIDL", MIDL, 0.45), ("FAR", FAR, 0.2)):
        if inside((x, my), p): refl = v; break
    return 0.18 + refl + (fbm(x * 0.018, y * 0.28) - 0.5) * 0.9
hatch([WATER], 0, 2.4, occ("WATER", water_tone), 0.34, 0.45, step=6, wobble=0.35, seed=9, minlen=4)
hatch([WATER], 0, 3.1, occ("WATER", lambda x, y: water_tone(x, y) - 0.25), 0.4, 0.4, step=6, wobble=0.35, seed=20, minlen=4)
clipline(0.8, FAR_SHORE, [FG])
for gx, gy, gs in ((700, 440, 0.8), (742, 452, 0.6), (1100, 430, 0.7)):  # gulls over the water
    polyline(0.55, [(gx - 7 * gs, gy + 1), (gx - 3 * gs, gy - 2.5 * gs), (gx, gy), (gx + 3 * gs, gy - 2.5 * gs), (gx + 7 * gs, gy + 1)])

# rowboat moored off the jetty, with its reflection
def rowboat(x, y, s):
    polyline(0.9, [(x - 16 * s, y - 3 * s), (x - 12 * s, y), (x + 12 * s, y), (x + 17 * s, y - 4 * s)])
    polyline(0.7, [(x - 16 * s, y - 3 * s), (x + 17 * s, y - 4 * s)])
    for k in range(-2, 3): polyline(0.35, [(x + k * 5 * s, y - 3 * s), (x + k * 5 * s, y - 0.5 * s)])
    polyline(0.45, [(x - 14 * s, y + 3 * s), (x + 14 * s, y + 3 * s)]); polyline(0.4, [(x - 9 * s, y + 6 * s), (x + 10 * s, y + 6 * s)])
rowboat(560, 476, 0.9)
polyline(0.4, [(548, 474), (530, 486)])  # mooring line
# jetty
for xx in range(500, 548, 6): polyline(0.5, [(xx, 492 - (xx - 500) * 0.2), (xx + 3, 482 - (xx - 500) * 0.2)])
polyline(0.7, [(498, 493), (548, 482)]); polyline(0.6, [(500, 484), (546, 474)])
for xx in (506, 526, 544): polyline(0.6, [(xx, 490 - (xx - 500) * 0.2), (xx, 498 - (xx - 500) * 0.2)])

# ---- the meadow you stand on, sloping to the water
def fg_tone(x, y):
    v = (y - interp_y(NEAR_SHORE, x)) / 110
    return 0.36 + v * 0.3 + (fbm(x * 0.015, y * 0.04) - 0.5) * 0.9
FGt = occ("FG", fg_tone)
hatch([FG], 6, 3.0, FGt, 0.26, 0.5, step=6, wobble=0.9, seed=12, minlen=4)
hatch([FG], 150, 3.8, FGt, 0.62, 0.42, step=7, seed=13)
clipline(1.2, NEAR_SHORE, [KL, KR])
rnd = random.Random(60)
for _ in range(150):  # tufts of grass, larger nearer
    x = rnd.uniform(-10, 1610); y = interp_y(NEAR_SHORE, x) + rnd.uniform(6, 116)
    if y < 606 and not on_path(x, y, 3) and not inside((x, y), KL) and not inside((x, y), KR):
        s = 0.5 + (y - 480) / 90
        for dx in (-2, 0, 2):
            polyline(0.35 + s * 0.12, [(x + dx * s, y), (x + dx * 1.8 * s + rnd.uniform(-1, 1), y - rnd.uniform(4, 8) * s)])
def boulder(x, y, r):
    pts = [(x + math.cos(a) * r * (1 + (fbm(a, r) - .5) * .5), y - abs(math.sin(a)) * r * 0.7) for a in [k * math.pi / 10 for k in range(11)]]
    polyline(0.9, pts)
    for k in range(5):  # shade the right side
        xx = x + r * 0.15 + k * r * 0.17
        polyline(0.45, [(xx, y - r * 0.5 * (1 - k / 6)), (xx - r * 0.15, y)])
for bx, by, br in ((300, 596, 14), (330, 602, 8), (1120, 590, 13), (1370, 600, 10), (860, 604, 8), (420, 530, 6)):
    if not on_path(bx, by, br): boulder(bx, by, br)
for x, y, s in ((372, 520, 0.9), (398, 524, 0.8), (1380, 548, 1.1)):
    spruce(x, y, s, 0.5 + s * 0.15)
def cairn(x, y):
    sizes = ((12, 5.5), (9.5, 4.5), (7, 4), (4.5, 3))
    for i, (w, h) in enumerate(sizes):
        cy = y - sum(hh for _, hh in sizes[:i]) - h / 2
        polyline(0.8, [(x + math.cos(a) * w / 2, cy + math.sin(a) * h / 2) for a in [k * math.pi / 8 for k in range(17)]])
cairn(676, 544)
def naust(x, y):  # boathouse: gable to the water, tall door
    w, h = 26, 11
    polyline(0.8, [(x, y), (x, y - h), (x + w, y - h), (x + w, y)])
    for i in range(int(w / 2.4)): polyline(0.35, [(x + 1.2 + i * 2.4, y - h + 0.6), (x + 1.2 + i * 2.4, y - 0.4)])
    peak = (x + w / 2, y - h - 12)
    polyline(1.0, [(x - 3, y - h + 0.5), peak, (x + w + 3, y - h + 0.5)])
    for i in range(1, 6):
        f = i / 6
        polyline(0.35, [(x - 3 + (peak[0] - x + 3) * f, y - h + 0.5 + (peak[1] - y + h - 0.5) * f),
                        (x + w + 3 - (x + w + 3 - peak[0]) * f, y - h + 0.5 + (peak[1] - y + h - 0.5) * f)])
    polyline(2.2, [(x + w / 2 - 4, y), (x + w / 2 - 4, y - h + 2)]); polyline(2.2, [(x + w / 2 + 4, y), (x + w / 2 + 4, y - h + 2)])
    polyline(0.6, [(x + w / 2 - 6, y - h + 1.5), (x + w / 2 + 6, y - h + 1.5)])
naust(452, 497)

# ---- dark wooded knolls framing the view
Kt = occ("K", lambda x, y: 0.66 + (fbm(x * 0.02, y * 0.02) - 0.5) * 0.8 + (fbm(x * 0.06, y * 0.006) - 0.5) * 0.5)
for poly in (KL, KR):
    hatch([poly], 120 if poly is KL else 60, 2.6, Kt, 0.2, 0.7, seed=30)
    hatch([poly], 30 if poly is KL else 150, 3.0, Kt, 0.55, 0.55, seed=31)
    hatch([poly], 90, 3.6, Kt, 0.85, 0.45, seed=32)
polyline(1.6, KL_TOP); polyline(1.6, KR_TOP)
def tall_spruce(x, y, s):
    """A big foreground spruce: a dense hatched silhouette of drooping tiers, darker on the shadow side."""
    h = 34 * s; tiers = 9
    right, left = [], []
    for i in range(tiers):
        f = i / tiers
        yy = y - h * 0.1 - f * h * 0.9; half = (1 - f) * 10 * s + 1.2; droop = 3.0 * s * (1 - f * 0.5)
        right += [(x + half * 0.35, yy - 1.0 * s), (x + half, yy + droop)]
        left += [(x - half * 0.35, yy - 1.0 * s), (x - half, yy + droop)]
    sil = [(x + 1.2 * s, y)] + right + [(x, y - h)] + list(reversed(left)) + [(x - 1.2 * s, y)]
    hatch([sil], 62, 1.5 + 0.12 * s, lambda px, py: 1, 0, 0.45 + s * 0.05, step=3, wobble=0.3, seed=int(x), minlen=1)
    hatch([sil], 150, 1.9 + 0.12 * s, lambda px, py: 1 if px > x - 1 else 0, 0.5, 0.4 + s * 0.04, step=3, wobble=0.3, seed=int(y), minlen=1)
    polyline(0.6 + s * 0.12, sil)
    polyline(0.8 + s * 0.2, [(x, y), (x, y - h * 0.15)])
rnd = random.Random(70)
for x, y, s in ((24, 470, 3.6), (64, 470, 4.8), (106, 488, 3.2), (150, 512, 2.6), (40, 560, 2.2), (190, 560, 1.8)):
    tall_spruce(x, y, s * rnd.uniform(0.95, 1.05))
for x, y, s in ((1590, 500, 4.6), (1548, 490, 3.4), (1508, 512, 2.8), (1470, 540, 2.0), (1572, 590, 2.4)):
    tall_spruce(x, y, s * rnd.uniform(0.95, 1.05))
for bx, by, br in ((214, 600, 18), (1440, 606, 14)):
    boulder(bx, by, br)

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
# Keep the file small: simplify each stroke (Ramer-Douglas-Peucker, below what
# the eye can see), round to whole pixels, and write relative coordinates with
# minimal separators.
SIMPLIFY_TOLERANCE = 0.25
SMALL = 16  # strokes smaller than this (px) keep every point at 0.1px precision

def simplify(pts, tol=SIMPLIFY_TOLERANCE):
    if len(pts) < 3: return pts
    keep = [False] * len(pts); keep[0] = keep[-1] = True
    stack = [(0, len(pts) - 1)]
    while stack:
        i, j = stack.pop()
        (ax, ay), (bx, by) = pts[i], pts[j]
        dx, dy = bx - ax, by - ay; L = math.hypot(dx, dy) or 1e-9
        far, far_d = None, tol
        for k in range(i + 1, j):
            px, py = pts[k]
            d = abs(dy * (px - ax) - dx * (py - ay)) / L
            if d > far_d: far, far_d = k, d
        if far is not None:
            keep[far] = True; stack += [(i, far), (far, j)]
    return [p for p, k in zip(pts, keep) if k]

def num(v):
    t = f"{v:.1f}".rstrip("0").rstrip(".") if isinstance(v, float) else str(v)
    if t.startswith("0."): t = t[1:]
    elif t.startswith("-0."): t = "-" + t[2:]
    return "0" if t in ("-0", "") else t

def nums(values):
    """Join numbers for path data, letting a minus sign stand in for a space."""
    out, last = "", ""
    for v in values:
        t = num(v)
        # a "-" always starts a new number; a leading "." does too, but only if the
        # previous number already has its own decimal point
        joinable = t.startswith("-") or (t.startswith(".") and "." in last)
        out += t if (not out or joinable) else " " + t
        last = t
    return out

def encode(pl):
    xs = [x for x, _ in pl]; ys = [y for _, y in pl]
    if max(max(xs) - min(xs), max(ys) - min(ys)) < SMALL:  # stones, cairn, roofs: keep the detail
        pts = [(round(x, 1), round(y, 1)) for x, y in pl]
        pts = [pts[0]] + [p for a, p in zip(pts, pts[1:]) if p != a]
        if len(pts) < 2: return None
        rel = []
        for (x1, y1), (x2, y2) in zip(pts, pts[1:]): rel += [round(x2 - x1, 1), round(y2 - y1, 1)]
        return "M" + nums(pts[0]) + "l" + nums(rel)
    pts = [(int(round(x)), int(round(y))) for x, y in simplify(pl)]
    pts = [pts[0]] + [p for a, p in zip(pts, pts[1:]) if p != a]
    if len(pts) < 2: return None
    rel = []
    for (x1, y1), (x2, y2) in zip(pts, pts[1:]): rel += [x2 - x1, y2 - y1]
    return "M" + nums(pts[0]) + "l" + nums(rel)

out = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" preserveAspectRatio="xMidYMax slice" fill="none" stroke="#111" stroke-linecap="round" stroke-linejoin="round">']
for wdt in sorted(STROKES):
    d = "".join(filter(None, (encode(pl) for pl in STROKES[wdt])))
    if d: out.append(f'<path stroke-width="{wdt:g}" d="{d}"/>')
out.append("</svg>")
svg = "\n".join(out) + "\n"
open(sys.argv[1], "w").write(svg)
print(f"{len(svg)/1024:.0f} KB, {sum(len(v) for v in STROKES.values())} strokes")
