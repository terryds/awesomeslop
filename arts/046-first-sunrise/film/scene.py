"""The village, built stitch by stitch. Coordinates are in the 1080x1920 frame."""
import numpy as np
import stitch
from stitch import S, C, mix, fill, satin, band, stem, running, fishbone, lump, inpoly, vn, hashf, Curve, chaikin

rng = stitch.rng
from village import (SNOW, SNOW_SH, SNOW_DK, PX, PINE_TOP, PINE_BOT, CAT, SUN, WIN, LIGHTS, RIVER, pine_R, window, spiral, fairy_lights,
                     drift, cat_face, river, dawn_sky, sun, calm, rim, near_cat, crane)
EYE = set()
PATHS = [[(448, 906), (440, 950), (452, 1000), (440, 1052), (426, 1110), (452, 1170), (500, 1215), (540, 1262)],
         [(452, 1030), (500, 1022), (545, 1014), (590, 1010)],
         [(842, 846), (850, 890), (880, 930), (930, 960), (1000, 985)],
         [(632, 854), (625, 900), (560, 950), (470, 985)]]
_PP = None; _GM = None
GROUND = [[(0, 915), (330, 892), (600, 876), (600, 1012), (690, 1040), (640, 1110), (590, 1200), (565, 1262), (0, 1262)],
          [(925, 1014), (1085, 1014), (1085, 1200), (1030, 1160), (965, 1095), (935, 1060)],
          [(575, 874), (1085, 852), (1085, 1001), (575, 1001)]]
TRAIN_LEN = 276.0
Y0 = 230.0                      # top of the 1080x1200 picture in scene coordinates

def snowfn(cx, cy, rx, ry, lx=-0.55, ly=-0.85, bias=0.0):
    def f(x, y, a=None, b=None):
        t = 0.5 + 0.5 * ((x - cx) / rx * lx + (y - cy) / ry * ly) + bias
        t = np.clip(t + rng.normal(0, 0.08, np.shape(x)), 0, 1)
        return np.where(t[..., None] > 0.5, mix(SNOW_SH, SNOW, (t - 0.5) * 2), mix(SNOW_DK, SNOW_SH, t * 2))
    return f

# ------------------------------------------------------------------ far things
def fuji(s):
    px, py, yb = 668.0, 404.0, 684.0
    def hwf(y): return 32 + 470 * np.clip((y - py) / (yb - py), 0, 1) ** 1.38
    Wb = hwf(yb)
    def M(a, b): return px + a / Wb * hwf(b) + 6 * (vn(b * 0.02, 8) - 0.5) * np.clip((b - py) / 120, 0, 1), b
    def mk(X, Y, A, B):
        top = py + 4 * vn(A * 0.021, 3) + 3 * (np.abs(A / Wb) > 0.6)
        f = (B - py) / (yb - py)
        thin_ = hashf(np.floor(A / 3.2) * 0.37 + np.floor(B / 14.0) * 1.71) > np.clip((f - 0.74) / 0.26, 0, 1) ** 1.2 * 0.95
        return (B > top) & (B < yb) & thin_ & (X > -20) & (X < 1100)
    def col(x, y, a, b):
        u = a / Wb; f = (b - py) / (yb - py)
        # ragged snowline with long tongues running down the gullies
        tongue = vn(a * 0.085, 4) ** 1.6
        sl = 0.20 + 0.50 * tongue + 0.10 * (vn(a * 0.33, 6) - 0.5) + 0.10 * np.clip(-u, 0, 1)
        lit = np.clip(0.62 - u * 1.9 + 0.35 * (vn(a * 0.12, 2) - 0.5), 0, 1)
        snow = mix(C(112, 132, 190), C(250, 248, 240), lit)
        rock = mix(C(40, 58, 122), C(14, 20, 52), np.clip(f * 1.15 + 0.25 * u, 0, 1) ** 0.8)
        rock = mix(rock, C(70, 92, 160), 0.7 * (hashf(a * 3.3 + np.floor(b / 20)) > 0.86))
        k = np.clip((sl - f) / 0.07 + 0.5, 0, 1)
        return np.where((k > rng.random(len(b)))[:, None], snow, rock)
    fill(s, M, (-Wb, Wb), (py - 6, yb), 3.1, 20, 3.3, 0.9, col, mask=mk, thin=True, lay=1, cv=0.06)

def conifer(s, x, yb, h, wd, lay, dark, snow=0.6, w=2.9, z=1.3):
    n = max(3, int(h / 12)); th = h / n; lean = rng.normal(0, 0.03)
    for i in range(n):
        f = (i + 1) / n; yt = yb - h + i * th; hw_ = wd * 0.5 * (0.20 + 0.80 * f) * rng.uniform(0.82, 1.15)
        xc = x + lean * (yb - yt)
        m = int(5 + hw_ * 0.75); t = np.linspace(-1, 1, m) + rng.normal(0, 0.05, m)
        ex = xc + t * hw_; ey = yt + th * (1.45 - 0.35 * np.abs(t) ** 1.5) + rng.normal(0, 1.6, m)
        ax_ = xc + t * 1.5; ay_ = yt - 1 + rng.normal(0, .8, m)
        s.add(ax_, ay_, ex, ey, w, z + 0.1 * i, dark * (0.7 + 0.6 * rng.random()), lay=lay + i * 0.01, cv=0.16)
        k = rng.random(m) < snow * (0.85 - 0.7 * t)
        fr = rng.uniform(0.3, 0.65, m)
        c = mix(SNOW_SH, SNOW, np.clip(0.6 - 0.6 * t + rng.normal(0, .12, m), 0, 1))
        s.add(ax_[k], ay_[k] - 1, (ax_ + (ex - ax_) * fr)[k], (ay_ + (ey - ay_) * fr)[k] - 1, w * 1.08, z + 0.5 + 0.1 * i, c[k],
              lay=lay + i * 0.01 + 0.005, cv=0.04)
    s.add(x, yb - 2, x, yb + 7, 3.2, z, C(48, 32, 24), lay=lay - 0.01)

def forest(s):
    spec = []
    x = 250.0
    while x < 1100: spec.append((x, 596 + 46 * vn(x * 0.008, 2) + rng.uniform(-12, 12), rng.uniform(34, 78), 0)); x += rng.uniform(14, 44)
    x = -10.0
    while x < 1100: spec.append((x, 668 + 40 * vn(x * 0.010, 4) + rng.uniform(-16, 16), rng.uniform(50, 112), 1)); x += rng.uniform(18, 56)
    x = -10.0
    while x < 1100: spec.append((x, 748 + 40 * vn(x * 0.009, 6) + rng.uniform(-18, 18), rng.uniform(64, 140), 2)); x += rng.uniform(22, 64)
    for x in np.arange(-10, 330, 50): spec.append((x + rng.uniform(-16, 16), 850 + rng.uniform(-24, 24), rng.uniform(80, 146), 3))
    for x in np.arange(0, 300, 60): spec.append((x + rng.uniform(-16, 16), 960 + rng.uniform(-24, 24), rng.uniform(84, 140), 3))
    for (x, y, h) in [(700, 880, 96), (745, 872, 70), (668, 866, 60), (935, 842, 110), (1068, 850, 126), (1010, 838, 84), (590, 872, 78), (318, 892, 70)]:
        spec.append((x, y, h, 3))
    spec.sort(key=lambda q: q[1])
    for i, (x, yb, h, row) in enumerate(spec):
        dark = [C(12, 26, 46), C(12, 34, 42), C(14, 44, 36), C(18, 54, 36)][row] * rng.uniform(0.7, 1.3)
        conifer(s, x, yb, h, h * (0.50 + 0.26 * rng.random()), 2 + i * 0.01, dark, snow=[0.14, 0.24, 0.36, 0.5][row] * rng.uniform(0.3, 1.5))

# ------------------------------------------------------------------ houses
def house(s, ax, ay, gw, gh, wh, D, lay, wins, z=2.0):
    A = np.array([ax, ay], float); EL = A + (-gw, gh); ER = A + (gw, gh); D = np.array(D, float)
    R = EL if D[0] < 0 else ER
    rn = R - A; Lr = np.linalg.norm(rn); rn = rn / Lr; Ld = np.linalg.norm(D); Dn = D / Ld
    Mr = lambda a, b: (A[0] + a * Dn[0] + b * rn[0], A[1] + a * Dn[1] + b * rn[1])
    wood = C(54, 33, 22)
    # side wall under the roof plane
    sw = [R + (0, -3), R + D + (0, -3), R + D + (0, wh), R + (0, wh)]
    satin(s, sw, np.pi / 2, 3.2, z, lambda x, y, a, b: wood * 0.62 * (0.8 + 0.4 * hashf(np.floor(a / 6)))[:, None], L=16, lay=lay)
    # gable front
    gp = [A + (0, 6), EL + (6, 2), EL + (gw * 0.10, wh), ER + (-gw * 0.10, wh), ER + (-6, 2)]
    satin(s, gp, np.pi / 2, 3.3, z, lambda x, y, a, b: wood * (0.72 + 0.5 * hashf(np.floor(a / 7) + ax))[:, None], L=17, lay=lay + 0.2)
    for fy, ins in ((0.42, 8), (0.72, 8), (1.0, 6)):
        y = ay + gh * fy; hx = gw * fy - ins
        stem(s, Curve([(ax - hx, y), (ax + hx, y)], 0), 3.6, z + 0.6, C(104, 70, 44), L=10, lay=lay + 0.3)
    for (ox, oy, w_, h_, nc, nr) in wins:
        window(s, ax + ox - w_ / 2, ay + oy, w_, h_, nc, nr, lay + 0.4, z + 0.5)
    # thatch eave on the roof plane + its snow
    fill(s, Mr, (0, Ld), (Lr - 15, Lr + 4), 3.0, None, 3.3, z + 0.8,
         lambda x, y, a, b: mix(C(84, 58, 38), C(150, 112, 68), rng.random(len(a))), lay=lay + 0.5, cv=0.1)
    sc = snowfn(A[0] + D[0] / 2 + rn[0] * Lr / 2, A[1] + D[1] / 2 + rn[1] * Lr / 2, Ld * 0.9, Lr * 0.9, bias=0.22 if D[0] < 0 else 0.02)
    fill(s, Mr, (-2, Ld + 4), (-5, Lr - 4), 3.2, 19, 3.6,
         lambda x, y, a, b: z + 1.6 + 1.0 * np.sin(np.pi * np.clip(b / Lr, 0, 1)) ** 0.5, sc,
         mask=lambda X, Y, A_, B: B < Lr - 9 + 5 * vn(A_ * 0.13, ax), lay=lay + 0.6, cv=0.04)
    # rakes: thatch edge then thick snow rim
    for E, sg in ((EL, 1.0), (ER, -1.0)):
        cv = Curve([A + (0, -4), E + (E - A) / np.linalg.norm(E - A) * 9], 0)
        band(s, cv, 13, 3.2, z + 0.9, lambda x, y, a, b: mix(C(80, 56, 36), C(156, 118, 72), rng.random(len(a))),
             along=False, off=-sg * 5.5, lay=lay + 0.7, cv=0.1)
        lit = 0.2 if sg > 0 else -0.12
        sd = rng.random() * 50
        wf = lambda b: 16 + 5 * (vn(b * 0.07, sd) - 0.5) * 2 + 5 * np.exp(-((b - cv.len) / 9.0) ** 2) + 3 * np.exp(-(b / 10.0) ** 2)
        def rc(x, y, a, b, sg=sg, lit=lit):
            t = np.clip(0.62 + lit + sg * a / 22.0 + rng.normal(0, .07, len(a)), 0, 1)
            return np.where(t[:, None] > 0.5, mix(SNOW_SH, SNOW, (t - .5) * 2), mix(SNOW_DK, SNOW_SH, t * 2))
        band(s, cv, wf, 3.6, lambda x, y, a, b, sg=sg: z + 2.2 + 1.2 * np.clip(1 - ((a - sg * 4) / 9.0) ** 2, 0, 1), rc,
             along=True, L=13, off=sg * 4.0, lay=lay + 0.8, cv=0.04)

def houses(s):
    n = len(s.ch)
    house(s, 448, 655, 122, 190, 58, (-118, -14), 5, [(0, 84, 34, 26, 2, 2), (0, 132, 84, 34, 4, 2), (-52, 200, 44, 34, 2, 2), (50, 200, 52, 34, 3, 2)])
    n = tag(s, n, 4)
    house(s, 632, 728, 60, 92, 32, (-58, -7), 4, [(0, 42, 26, 20, 2, 2), (0, 70, 50, 22, 3, 1)])
    n = tag(s, n, 5)
    house(s, 842, 648, 98, 150, 46, (84, -9), 5, [(0, 66, 30, 24, 2, 2), (0, 106, 70, 28, 4, 2), (-42, 160, 38, 26, 2, 2), (40, 160, 46, 26, 3, 2)])
    tag(s, n, 6)

# which thing a stitch belongs to (column 19), so that each can be unpicked on its own thread
THING = {1: 'fuji', 2: 'forest', 3: 'snow', 4: 'house 1', 5: 'house 2', 6: 'house 3', 7: 'torii', 8: 'bridge', 9: 'train', 10: 'pine',
         11: 'wall', 12: 'wall', 13: 'cat', 14: 'river', 15: 'snow', 16: 'sky', 17: 'sun', 18: 'river'}
def tag(s, n, k):
    for ch in s.ch[n:]:
        ch[:, 19] = np.where(ch[:, 19] == 0, k, ch[:, 19])
    return len(s.ch)

# ------------------------------------------------------------------ shrubs, ground
def shrub(s, cx, cy, r, lay, z=2.0, n=None, green=None, asp=0.6):
    g = C(18, 50, 36) if green is None else green
    lump(s, cx, cy + 0.26 * r, r * 1.0, r * asp, z, lambda x, y, a, b: g * (0.6 + 0.8 * rng.random(len(a)))[:, None],
         w=2.9, L=9, bulge=0.6, lay=lay, cv=0.12, rough=0.25)
    for k in range(n if n is not None else int(2 + r / 9)):
        ang = rng.uniform(-np.pi, 0); rr = rng.uniform(0.0, 0.75) * r
        x = cx + np.cos(ang) * rr; y = cy - 0.05 * r + np.sin(ang) * rr * asp; q = rng.uniform(0.30, 0.62) * r
        drift(s, x, y, q * 1.25, q * 0.7, z + 0.9, lay + 0.1 + 0.02 * k, L=8, bulge=1.2, lean=rng.uniform(-.3, .3))

def on_ground(x, y):
    ok = np.zeros(np.shape(x), bool)
    for p in GROUND: ok |= inpoly(x, y, p)
    return ok & (y > 884 + 14 * vn(x * 0.03, 12) - 0.02 * (x - 500))

def ground(s):
    """Snow-covered ground: overlapping mounds whose stitches fan down each slope (no rows). First the shadowed
    snow between the mounds, then the lit ones on top; trodden paths stay low and dark."""
    r = np.random.default_rng(12)
    for j, y in enumerate(np.arange(874, 1290, 23.0)):
        for x in np.arange(-30 + (34 if j % 2 else 0), 1120, 68.0):
            cx = x + r.uniform(-20, 20); cy = y + r.uniform(-8, 8); rx = r.uniform(46, 84)
            pd = float(np.exp(-(pathd(np.array([cx]), np.array([cy]))[0] / 16.0) ** 2))
            drift(s, cx, cy, rx, rx * r.uniform(0.30, 0.46), 1.0, 3.0 + 0.0006 * cy, lean=r.uniform(-.4, .4), flat=r.uniform(0.5, 0.9), L=12, bulge=0.9,
                  tone=0.62 + 0.3 * pd + r.uniform(-0.12, 0.12), clip=on_ground, under=False)
    # footprints along the main path: little dark seed stitches
    c = Curve(PATHS[0], 3); b = np.arange(10, c.len - 6, 17.0); x, y = c.at(b); tx, ty = c.tan(b); sg = np.where(np.arange(len(b)) % 2, 1, -1) * 4.0
    s.add(x - ty * sg - tx * 3, y + tx * sg - ty * 3, x - ty * sg + tx * 3, y + tx * sg + ty * 3, 3.0, 1.3, C(30, 30, 58), lay=3.6, cv=0.1)

def free_spot(x, y, rx):
    """Room for a clump here? On the ground, off the paths, clear of the torii, the cat and the rails."""
    xs = np.array([x - rx, x, x + rx]); ys = np.full(3, y + 5.0)
    if not on_ground(xs, ys).all(): return False
    if pathd(np.array([x]), np.array([y]))[0] < 16 + rx * 0.45: return False
    if 200 < x + rx and x - rx < 440 and y > 1040: return False              # the cat sits here
    if 120 < x < 270 and y > 960: return False                               # pine trunk
    if x + rx > 574 and 896 < y < 1034: return False                         # train and bridge
    if 372 < x + rx and x - rx < 508 and 930 < y < 1062: return False        # torii
    return True

def midground(s):
    """Pack the ground between the houses and the wall: snow clumps, snowy shrubs, bare twiggy bushes, small firs.
    Nearer ones are larger and are sewn later, so they overlap the ones behind."""
    r = np.random.default_rng(31); spots = []
    for _ in range(4000):
        if len(spots) >= 150: break
        x = r.uniform(0, 1080); y = r.uniform(900, 1262); near = (y - 880) / 380
        rx = r.uniform(16, 40) * (0.75 + 0.6 * near)
        if free_spot(x, y, rx) and all(abs(x - a) > 0.62 * (rx + c) or abs(y - b) > 10 for a, b, c in spots):
            spots.append((x, y, rx))
    for x, y, rx in sorted(spots, key=lambda q: q[1]):
        lay = 6.0 + 0.0074 * (y - 880); kind = r.random()
        if kind < 0.50:
            drift(s, x, y, rx * 1.25, rx * r.uniform(0.30, 0.52), 1.9, lay, flat=r.uniform(0.35, 0.75), L=10, bulge=1.5, lean=r.uniform(-.35, .35))
        elif kind < 0.80:
            shrub(s, x, y - 0.3 * rx, rx * 0.8, lay, asp=r.uniform(0.55, 0.8))
        elif kind < 0.92:
            twigbush(s, x, y, rx * 0.8, lay)
        else:
            conifer(s, x, y, rx * r.uniform(2.0, 3.0), rx * 1.5, lay, C(20, 58, 42), snow=0.8, w=3.0, z=2.0)

def shrubs(s):
    for (x, y, r, lay, asp) in [(352, 1012, 34, 8, 0.6), (530, 1132, 22, 8.1, 0.7), (118, 1206, 44, 8.5, 0.5), (40, 1150, 26, 8.3, 0.7),
                                (715, 902, 20, 6.2, 0.6), (1040, 915, 30, 6.3, 0.5), (300, 908, 24, 6, 0.7), (1052, 1124, 34, 8.2, 0.55),
                                (800, 880, 16, 6.1, 0.6)]:
        shrub(s, x, y, r, lay, asp=asp)
    for (x, y, r, lay) in [(400, 1126, 26, 8.2), (566, 1200, 30, 8.5), (965, 930, 26, 6.4), (668, 930, 22, 6.3), (1000, 1076, 24, 8.0), (158, 1150, 22, 8.2)]:
        twigbush(s, x, y, r, lay)
    for (x, y, rx, ry) in [(470, 1178, 46, 13), (610, 960, 40, 11), (770, 950, 56, 13), (900, 905, 44, 11), (1040, 990, 40, 10), (330, 960, 50, 12),
                           (520, 1068, 30, 9), (250, 1130, 38, 11)]:
        drift(s, x, y, rx, ry, 1.9, 7.5, flat=0.6, L=10, bulge=1.3, lean=rng.uniform(-.3, .3))
    midground(s)
    for (x, y, r) in [(262, 1182, 44), (350, 1176, 50), (306, 1150, 40), (404, 1200, 30), (228, 1215, 30)]:   # dark evergreens behind the cat
        shrub(s, x, y, r, 8.8 + 0.01 * r, n=0, green=C(14, 44, 34))
    drift(s, 240, 1168, 22, 9, 3.0, 9.6, L=8); drift(s, 372, 1150, 26, 10, 3.0, 9.6, L=8); drift(s, 300, 1124, 18, 8, 3.0, 9.6, L=8)
    for (x, yb, h, wd) in [(1046, 876, 140, 84), (990, 902, 88, 56), (748, 940, 64, 44), (96, 1128, 76, 50)]:
        conifer(s, x, yb, h, wd, 6.5 + 0.001 * yb, C(22, 62, 44), snow=0.8, w=3.0, z=2.0)
    conifer(s, 546, 1010, 96, 62, 12, C(20, 58, 42), snow=0.8, w=3.0, z=2.6); shrub(s, 566, 1006, 20, 12.5, z=2.6)       # by the stop at the end of the bridge

# ------------------------------------------------------------------ torii
def torii(s, cx=440.0, yb=1052.0, lay=10, z=2.6, k=1.2):
    red, red2 = C(226, 62, 36), C(178, 44, 30)
    rc = lambda x, y, a, b: mix(red2, red, np.clip(0.55 - a / 12.0 + rng.normal(0, .12, len(a)), 0, 1))
    for sg in (-1, 1):
        cv = Curve([(cx + sg * 41 * k, yb), (cx + sg * 35 * k, yb - 120 * k)], 0)
        band(s, cv, 13.5, 3.4, z, rc, along=True, L=18, lay=lay)
        band(s, Curve([(cx + sg * 41 * k - 10, yb - 3), (cx + sg * 41 * k + 10, yb - 3)], 0), 10, 3.1, z + 0.5, C(44, 38, 42), along=False, lay=lay + 0.1)
    band(s, Curve([(cx - 58 * k, yb - 88 * k), (cx + 58 * k, yb - 88 * k)], 0), 10, 3.3, z + 0.5, rc, along=True, L=18, lay=lay + 0.2)   # nuki
    band(s, Curve([(cx, yb - 93 * k), (cx, yb - 113 * k)], 0), 10, 3.1, z + 0.3, rc, along=True, L=None, lay=lay + 0.15)           # gakuzuka
    xs = np.linspace(-63, 63, 9) * k
    shim = Curve([(cx + x, yb - 117 * k - 8 * k * abs(x / (63 * k)) ** 2) for x in xs], 2)
    band(s, shim, 8.5, 3.2, z + 0.6, lambda x, y, a, b: red2 * (0.8 + 0.3 * rng.random(len(a)))[:, None], along=True, L=16, lay=lay + 0.3)
    xs = np.linspace(-76, 76, 9) * k
    kas = Curve([(cx + x, yb - 128 * k - 12 * k * abs(x / (76 * k)) ** 2.2) for x in xs], 2)
    band(s, kas, 13, 3.5, z + 0.9, rc, along=True, L=18, lay=lay + 0.4)
    sn = Curve([(cx + x, yb - 137 * k - 12 * k * abs(x / (76 * k)) ** 2.2) for x in np.linspace(-72, 72, 9) * k], 2)
    sd = rng.random() * 9
    band(s, sn, lambda b: 9 + 4 * (vn(b * 0.09, sd) - 0.3), 3.5, z + 1.8, snowfn(cx, yb - 137 * k, 90, 8), along=True, L=11, lay=lay + 0.5, cv=0.04)

# ------------------------------------------------------------------ bridge + train
def stone_col(n=1):
    base = [C(46, 46, 56), C(60, 50, 42), C(32, 36, 50), C(80, 76, 74), C(40, 34, 32), C(52, 56, 70)][rng.integers(6)]
    return base * rng.uniform(0.7, 1.15)

def stone(s, cx, cy, hw_, hh, lay, z=2.0, w=3.3):
    th = np.linspace(0, 2 * np.pi, 14, endpoint=False)
    sx = np.sign(np.cos(th)) * np.abs(np.cos(th)) ** 0.6; sy = np.sign(np.sin(th)) * np.abs(np.sin(th)) ** 0.6
    poly = np.c_[cx + hw_ * sx + rng.normal(0, 1.8, 14), cy + hh * sy + rng.normal(0, 1.6, 14)]
    base = stone_col()
    def col(x, y, a, b):
        c = base * (1.25 - 0.45 * np.clip((y - cy) / hh, -1, 1) - 0.25 * np.clip((x - cx) / hw_, -1, 1))[:, None]
        fl = rng.random(len(x))
        c = np.where((fl > 0.86)[:, None], c * 1.5 + 0.03, c); c = np.where((fl < 0.12)[:, None], c * 0.55, c)
        return c
    zf = lambda x, y, a, b: z + 1.7 * np.clip(1 - ((x - cx) / hw_) ** 2, 0, 1) ** 0.6 * np.clip(1 - ((y - cy) / hh) ** 2, 0, 1) ** 0.6
    satin(s, poly, rng.choice([0, 0.5, -0.5, 1.0, -1.0, 1.57]) + rng.normal(0, .15), w, zf, col, L=11, lay=lay, cv=0.1)

def bridge(s, lay=9, z=2.4):
    wood = C(84, 60, 42)
    wc = lambda x, y, a, b: wood * (0.7 + 0.6 * hashf(np.floor(x / 23) + np.floor(a / 5) * 7))[:, None]
    satin(s, [(574, 1001), (1085, 1001), (1085, 1016), (574, 1016)], 0.0, 3.4, z, wc, L=22, lay=lay)
    satin(s, [(588, 1017), (1085, 1017), (1085, 1025), (588, 1025)], 0.0, 3.2, z - 0.4, lambda x, y, a, b: wc(x, y, a, b) * 0.5, L=22, lay=lay - 0.1)
    for x in np.arange(604, 690, 29):
        for y in np.arange(1040, 1100, 23): stone(s, x + rng.uniform(-3, 3) + (11 if (int(y) // 23) % 2 else 0), y, 14, 10.5, lay - 0.3)
    for x in np.arange(940, 1000, 29):
        for y in np.arange(1040, 1085, 23): stone(s, x + rng.uniform(-3, 3) + (11 if (int(y) // 23) % 2 else 0), y, 14, 10.5, lay - 0.3)
    th = np.linspace(np.pi, 2 * np.pi, 13)
    arch = Curve([(808 + 124 * np.cos(t), 1100 + 62 * np.sin(t)) for t in th], 2)
    band(s, arch, 17, 3.3, z, lambda x, y, a, b: C(78, 76, 80) * (0.6 + 0.8 * hashf(np.floor(a / 15)))[:, None], along=False, lay=lay - 0.2, cv=0.1)
    for x, y in [(700, 1036), (725, 1034), (890, 1034), (916, 1036), (700, 1058), (918, 1058)]: stone(s, x, y, 13, 10, lay - 0.35)
    # railing in front of the train: posts, one rail, snow caps
    stem(s, Curve([(584, 994.5), (1088, 994.5)], 0), 2.8, z + 1.0, wood * 0.9, L=12, lay=lay + 3.1)
    for x in np.arange(586, 1084, 31):
        s.add(x, 1004, x + rng.normal(0, .5), 986, 3.6, z + 1.3, wood * 0.75, lay=lay + 3.2, cv=0.1)
        s.add(x - 3.2, 985.5, x + 3.2, 985, 3.9, z + 2.0, SNOW, lay=lay + 3.4, cv=0.03)
    xr = np.arange(592, 1080, 31.0) + 4
    s.add(xr, 991.6 + rng.normal(0, .3, len(xr)), xr + rng.uniform(12, 22, len(xr)), 991.6, 2.6, z + 1.7, SNOW_SH, lay=lay + 3.3, cv=0.04)

TRAIN_X0 = 700.0
def train(s, x0=TRAIN_X0, lay=10.5, z=2.6):
    """One-car local railcar, front cab at the left end (it is mirrored when it runs the other way)."""
    red, red2, cream, dk = C(192, 26, 34), C(116, 14, 26), C(240, 218, 170), C(70, 8, 18)
    lit1, lit2 = C(232, 122, 34), C(255, 200, 88)
    F = 44.0; Lt = TRAIN_LEN - F; yt, yb = 908.0, 989.0; xs = x0 + F
    G = dict(grp=2)
    def stripe(c, y):
        return np.where(((y > 960) & (y < 968))[:, None], cream, c)
    side = [(xs, yt + 3), (xs + Lt - 12, yt + 3), (xs + Lt - 3, yt + 8), (xs + Lt, yt + 18), (xs + Lt, yb), (xs, yb)]
    satin(s, side, 0.0, 3.2, z, lambda x, y, a, b: stripe(mix(red, red2, np.clip((y - yt) / (yb - yt) * 0.9 + rng.normal(0, .08, len(x)), 0, 1)), y),
          L=19, lay=lay, cv=0.05, **G)
    front = [(x0 + 3, yt + 20), (x0 + 9, yt + 9), (x0 + 20, yt + 4), (xs, yt + 3), (xs, yb), (x0, yb - 3), (x0, yt + 34)]
    satin(s, front, np.pi / 2, 3.2, z + 0.2, lambda x, y, a, b: stripe(mix(C(222, 44, 42), red, np.clip((y - yt) / (yb - yt) + rng.normal(0, .08, len(x)), 0, 1)), y + 0.07 * (xs - x)),
          L=19, lay=lay + 0.02, cv=0.05, **G)
    def box(x0_, y0_, x1_, y1_, wl=2.2, c=dk, zz=1.0, ly=0.5):
        for (a, b, c_, d) in [(x0_ - 1, y0_, x1_ + 1, y0_), (x0_ - 1, y1_, x1_ + 1, y1_), (x0_, y0_ - 1, x0_, y1_ + 1), (x1_, y0_ - 1, x1_, y1_ + 1)]:
            s.add(a, b, c_, d, wl, z + zz, c, lay=lay + ly, **G)
    def glass(x0_, y0_, x1_, y1_, e=0.85, sk=0.0):
        poly = [(x0_, y0_ + sk), (x1_, y0_), (x1_, y1_), (x0_, y1_ + sk)]
        satin(s, poly, np.pi / 2, 2.9, z + 0.5, lambda x, y, a, b: mix(lit1, lit2, rng.random(len(x))), L=None, lay=lay + 0.4, emis=e, cv=0.05, **G)
        box(x0_, y0_ + sk * 0.5, x1_, y1_)
    s.add(xs, yt + 3, xs, yb, 2.6, z + 1.0, dk, lay=lay + 0.5, **G)                      # corner between cab front and side
    # cab front: two windscreen panes, destination sign, headlights, coupler
    glass(x0 + 6, 925, x0 + 21, 953, sk=2.0); glass(x0 + 25, 925, x0 + 39, 953, sk=0.5)
    satin(s, [(x0 + 14, yt + 10), (x0 + 37, yt + 8), (x0 + 37, yt + 14), (x0 + 14, yt + 16)], 0.0, 2.6, z + 0.6, C(250, 240, 210), L=None, lay=lay + 0.4, emis=0.5, cv=0.03, **G)
    for xx in (x0 + 9, x0 + 34):
        s.knot(xx, 977, 10.5, z + 1.3, C(255, 232, 160), lay=lay + 0.6, emis=3.2, cv=0, **G)
    satin(s, [(x0 - 5, 984), (x0 + 12, 984), (x0 + 12, 994), (x0 - 5, 994)], 0.0, 2.8, z - 0.1, C(38, 38, 48), L=None, lay=lay - 0.05, **G)
    # side: door, five windows, door
    for dx0 in (10.0, Lt - 40.0):
        xd = xs + dx0
        glass(xd + 3, 926, xd + 12.5, 952); glass(xd + 15.5, 926, xd + 25, 952)
        box(xd, 919, xd + 28, yb - 2, wl=2.3, zz=1.1, ly=0.55)
        s.add(xd + 14, 920, xd + 14, yb - 3, 1.9, z + 1.1, dk, lay=lay + 0.55, **G)
    for k in range(5):
        xw = xs + 47 + k * 28.6; glass(xw, 926, xw + 22, 952)
    # roof, snow, pantograph
    satin(s, [(x0 + 12, yt - 5), (xs + Lt - 10, yt - 5), (xs + Lt - 4, yt + 4), (x0 + 8, yt + 5)], 0.0, 3.1, z + 0.3, C(74, 78, 92), L=18, lay=lay + 0.1, **G)
    sd = rng.random() * 9
    band(s, Curve([(x0 + 18, yt - 9), (xs + Lt - 14, yt - 9)], 0), lambda b: 8 + 3 * (vn(b * 0.06, sd) - .4), 3.3, z + 1.2,
         snowfn(x0 + TRAIN_LEN / 2, yt - 9, TRAIN_LEN / 2, 6), along=True, L=12, lay=lay + 0.2, cv=0.04, **G)
    xc = x0 + TRAIN_LEN * 0.56; pc = C(120, 124, 140)
    for (a, b, c, d) in [(xc - 17, yt - 12, xc - 2, yt - 28), (xc - 2, yt - 28, xc + 14, yt - 12), (xc - 14, yt - 29, xc + 12, yt - 29)]:
        s.add(a, b, c, d, 2.3, z + 1.6, pc, lay=lay + 0.3, **G)
    # underframe and two bogies
    satin(s, [(x0 + 14, 990), (xs + Lt - 8, 990), (xs + Lt - 12, 999), (x0 + 18, 999)], 0.0, 3.0, z - 0.2, C(26, 26, 34), L=18, lay=lay - 0.1, **G)
    for xx in (xs + 22, xs + 50, xs + Lt - 50, xs + Lt - 22):
        s.knot(xx, 996, 15, z + 0.4, C(92, 96, 110), lay=lay + 0.05, **G)

# ------------------------------------------------------------------ the tall pine
def bough(s, bx, by, ang, Lb, Wb, lay, z):
    """One snow-laden bough: a spray of green needle stitches with padded long-and-short snow lying on top."""
    cur = (np.pi / 2 - ang) * 0.25
    n = 12; th = ang + cur * np.linspace(0, 1, n)
    sp = Curve(np.c_[np.r_[bx, bx + np.cumsum(np.cos(th)) * Lb / n], np.r_[by, by + np.cumsum(np.sin(th)) * Lb / n]], 1)
    prof = lambda b: Wb * np.sin(np.pi * np.clip(b / sp.len, 0.02, 1) ** 0.55) ** 0.7
    g1, g2 = C(8, 32, 28), C(34, 92, 50)
    m = int(sp.len / 0.9)
    b = rng.uniform(0.1, 1.0, m) ** 0.8 * sp.len; side = rng.choice([-1.0, 1.0], m)
    x, y = sp.at(b); tx, ty = sp.tan(b); hw_ = prof(b)
    ox = x - side * ty * hw_ * 0.5; oy = y + side * tx * hw_ * 0.5 + 2
    sw = rng.uniform(0.45, 1.1, m)
    dx = tx - side * ty * sw; dy = ty + side * tx * sw; dn = np.hypot(dx, dy)
    ln = hw_ * 0.5 + rng.uniform(9, 17, m)
    s.add(ox, oy, ox + dx / dn * ln, oy + dy / dn * ln, 2.8, z, mix(g1, g2, rng.random(m) ** 1.5), lay=lay, cv=0.1, grp=10)
    cx_, cy_ = sp.at(sp.len * 0.5); sf = snowfn(cx_, cy_, Lb * 0.55, Lb * 0.55, bias=0.08)
    def M(a, b_):
        x, y = sp.at(b_); tx, ty = sp.tan(b_); k = a * prof(b_) / Wb
        return x - k * ty, y + k * tx - 3.0
    A = Wb * 0.62
    fill(s, M, (-A, A), (1.5, sp.len * 0.84), 3.2, 12, 3.7,
         lambda x, y, a, b_: z + 1.0 + 1.5 * (1 - (a / A) ** 2) * np.sin(np.pi * np.clip(b_ / sp.len, 0, 1)) ** 0.5,
         lambda x, y, a, b_: sf(x, y), thin=True, lay=lay + 0.05, grp=10, cv=0.04)

def pine(s, lay0=14):
    wood = C(66, 43, 30)
    satin(s, [(PX - 16, 990), (PX + 15, 990), (PX + 19, 1215), (PX - 21, 1215)], np.pi / 2, 3.4, 2.4,
          lambda x, y, a, b: wood * (0.6 + 0.7 * vn(a * 0.45 + 3 * vn(b * 0.05)))[:, None], L=20, lay=lay0 - 1, cv=0.1, grp=10)
    # dark inner foliage so no cloth shows between boughs
    core_ = [(PX, PINE_TOP + 16)] + [(PX + 0.72 * float(pine_R(y)), y) for y in np.linspace(PINE_TOP + 60, PINE_BOT - 10, 8)] + \
            [(PX - 0.72 * float(pine_R(y)), y) for y in np.linspace(PINE_BOT - 10, PINE_TOP + 60, 8)]
    satin(s, core_, np.pi / 2, 3.2, 2.2, lambda x, y, a, b: mix(C(6, 20, 20), C(16, 44, 32), rng.random(len(a))), L=15, lay=lay0 - 0.5, cv=0.1, grp=10)
    N = 12
    for i in range(N - 1, -1, -1):
        f = i / (N - 1); y = PINE_TOP + 34 + (PINE_BOT - PINE_TOP - 64) * f ** 0.95; R = float(pine_R(y))
        m = 3 + int(round(5 * f)); phis = np.linspace(-82, 82, m) + rng.normal(0, 5, m)
        order = np.argsort(-np.abs(phis))
        for j, q in enumerate(order):
            phi = np.radians(phis[q]); ang = np.pi / 2 - phi
            Lb = R * (0.62 + 0.42 * abs(np.sin(phi))) * rng.uniform(0.9, 1.08)
            bough(s, PX + 5 * np.sin(phi), y - 0.32 * R + rng.normal(0, 3), ang, Lb, Lb * 0.27 + 8,
                  lay0 + (N - 1 - i) * 1.0 + j * 0.1, 3.0 + (1 - f) * 0.8)
    bough(s, PX, PINE_TOP + 40, -np.pi / 2 + 0.05, 38, 12, lay0 + N + 1, 3.6)

# ------------------------------------------------------------------ wall + cat
def wall(s, lay=20):
    xe = [548, 528, 506, 474]
    # mortar: dark earth-brown seed stitches behind the stones
    satin(s, [(-10, 1280), (550, 1280), (530, 1340), (512, 1376), (-10, 1376)], 0.3, 3.2, 1.6,
          lambda x, y, a, b: mix(C(30, 22, 18), C(70, 48, 30), rng.random(len(x))), L=9, lay=lay - 0.5, cv=0.15)
    for r in range(2):
        y = 1296 + r * 41; x = -30 + rng.uniform(0, 30)
        while x < xe[r]:
            w_ = rng.uniform(40, 80); hh = rng.uniform(16, 20)
            stone(s, x + w_ / 2, y + rng.normal(0, 2.5), w_ / 2 - 2.5, hh, lay + 0.1 * r + 0.01 * rng.random(), z=2.6, w=3.4)
            x += w_
    for (x, y, a, b) in [(566, 1310, 26, 20), (548, 1372, 28, 19)]:
        stone(s, x, y, a, b, lay + 0.6, z=2.6, w=3.4)
        drift(s, x - 2, y - b * 0.8, a * 1.05, b * 0.6, 4.0, lay + 1.2, L=9, flat=0.5)
    # thick snow along the top: long overlapping drifts of different sizes
    x = -40.0; k = 0
    while x < 560:
        rx = rng.uniform(46, 120); ry = rng.uniform(17, 27); cy = 1272 + rng.normal(0, 4)
        drift(s, x + rx * 0.7, cy, rx, ry, 3.8, lay + 2 + 0.01 * k, lean=rng.uniform(-.4, .4), flat=0.5, bulge=2.2, bias=0.08)
        x += rx * rng.uniform(0.75, 1.15); k += 1

def foreground(s, dy=-84.0):
    """The drifts, berries and grass in front of the wall (built lower down, then moved up into the picture)."""
    t = S(); _foreground(t)
    for ch in t.ch: ch[:, 1] += dy; ch[:, 3] += dy
    s.ch += t.ch

def _foreground(s, lay=26):
    r = np.random.default_rng(8)
    # dark stones half buried in the drifts
    for (x, y, a, b) in [(96, 1500, 40, 20), (410, 1520, 44, 20), (300, 1600, 40, 18), (180, 1570, 30, 15), (470, 1590, 26, 13)]:
        stone(s, x, y, a, b, lay - 0.5, z=2.4, w=3.4)
    spec = [(60, 1474, 96, 30), (250, 1462, 130, 34), (438, 1486, 84, 27), (150, 1510, 62, 22), (350, 1516, 58, 20), (500, 1530, 40, 15),
            (40, 1552, 70, 26), (205, 1560, 118, 34), (392, 1568, 96, 30), (300, 1540, 36, 14), (110, 1606, 104, 30), (268, 1616, 60, 22),
            (430, 1622, 78, 24), (30, 1640, 50, 18), (180, 1660, 110, 28), (352, 1668, 92, 26), (70, 1700, 80, 22), (260, 1712, 70, 20),
            (480, 1660, 34, 12), (420, 1716, 46, 13), (150, 1740, 50, 13)]
    for (x, y, rx, ry) in sorted([q for q in spec if q[1] < 1610], key=lambda q: q[1]):
        fd = float(np.clip((y - 1560) / 170, 0, 1)) * 0.9 + float(np.clip((x - 380) / 160, 0, 1)) * 0.4
        drift(s, x + r.uniform(-8, 8), y, rx * 0.92, ry * 1.45, 3.0, lay + (y - 1460) * 0.01, lean=r.uniform(-.28, .28), fade=min(fd, 0.95), flat=r.uniform(0.25, 0.5),
              bulge=2.6, bias=0.04)
    # stray seed stitches where the snow thins out into bare cloth
    n = 90; x = r.uniform(0, 560, n); y = 1690 + r.uniform(0, 1, n) ** 1.5 * 120; a = r.uniform(0.3, 2.8, n); L_ = r.uniform(6, 11, n)
    s.add(x, y, x + np.cos(a) * L_, y + np.sin(a) * L_, 3.3, 2.0, mix(SNOW_SH, SNOW, r.random(n)), lay=lay + 3, cv=0.04)
    # nandina: green leaves, red berries, a little snow
    for k in range(13):
        ang = np.radians(rng.uniform(-165, -15)); fishbone(s, (128 + rng.normal(0, 16), 1470 + rng.normal(0, 5)), ang, rng.uniform(26, 46), 8, 2.8, 4.2,
                                                           mix(C(26, 70, 40), C(60, 120, 60), rng.random()), lay=lay + 3, cv=0.12)
    bx = 128 + rng.normal(0, 26, 34); by_ = 1440 + rng.normal(0, 15, 34)
    s.knot(bx, by_, rng.uniform(8, 11.5, 34), 5.0, C(206, 26, 34), lay=lay + 4, cv=0.1, gloss=1.5)
    s.knot(128 + rng.normal(0, 30, 7), 1436 + rng.normal(0, 14, 7), rng.uniform(8, 11, 7), 5.2, SNOW, lay=lay + 4.1, cv=0.03)
    drift(s, 128, 1486, 50, 14, 4.2, lay + 4.5, L=9, flat=0.6)
    # second, smaller berry sprig
    for k in range(6):
        ang = np.radians(rng.uniform(-150, -30)); fishbone(s, (456 + rng.normal(0, 8), 1562), ang, rng.uniform(18, 30), 6, 2.6, 4.2, C(40, 92, 52), lay=lay + 3, cv=0.12)
    s.knot(456 + rng.normal(0, 13, 12), 1540 + rng.normal(0, 9, 12), rng.uniform(7, 9.5, 12), 5.0, C(206, 26, 34), lay=lay + 4, cv=0.1, gloss=1.5)
    # dry susuki grass: arching stems with seed heads
    for k in range(40):
        x0 = 322 + rng.normal(0, 15); a = np.radians(-90 + rng.normal(0, 30)); L_ = rng.uniform(50, 112)
        bend = rng.normal(0, 22)
        cv = Curve([(x0, 1552), (x0 + np.cos(a) * L_ * .5, 1552 + np.sin(a) * L_ * .5), (x0 + np.cos(a) * L_ + bend, 1552 + np.sin(a) * L_ * 0.9 + abs(bend) * 0.5)], 2)
        c = mix(C(120, 88, 48), C(214, 180, 112), rng.random())
        stem(s, cv, 2.4, 4.4, c, L=13, lay=lay + 5, cv=0.08)
        if rng.random() < 0.55:
            ex, ey = cv.at(cv.len); tx, ty = cv.tan(cv.len - 2)
            fishbone(s, (ex - tx * 16, ey - ty * 16), np.arctan2(ty, tx), 20, 4.5, 2.2, 4.8, C(226, 200, 140), lay=lay + 5.2, cv=0.08)
    drift(s, 322, 1562, 56, 17, 4.2, lay + 6, L=9, flat=0.6)

def cat(s, lay=30, z=4.4):
    n0 = len(s.ch)
    cx, by = CAT['cx'], CAT['by']; hy = by - 111
    W1, W2 = C(255, 253, 246), C(206, 196, 196)
    def shade(u):  # u: -1 left .. 1 right
        t = np.clip(0.42 + 0.62 * u + rng.normal(0, .05, np.shape(u)), 0, 1)
        return mix(W1, W2, t ** 1.4)
    # body
    def hwb(y):
        f = np.clip((y - (by - 86)) / 86.0, 0, 1)
        return 25 + 24 * np.sin(f * np.pi * 0.62) ** 0.85
    Mb = lambda a, b: (cx + a / 49.0 * hwb(b), b)
    fill(s, Mb, (-49, 49), (by - 88, by + 2), 3.3, 13, 3.6, lambda x, y, a, b: z + 1.2 * (1 - (a / 49.0) ** 2), lambda x, y, a, b: shade(a / 49.0),
         thin=True, lay=lay, cv=0.03)
    # haunches
    for sg in (-1, 1):
        hx, hy_ = cx + sg * 31, by - 23
        lump(s, hx, hy_, 21, 25, z + 1.0, lambda x, y, a, b, sg=sg: shade(0.35 * sg + (x - cx - sg * 31) / 40.0 + (y - (by - 23)) / 90.0),
             w=3.5, L=11, root=(-0.55 * sg, 0.7), fan=(-200, 20) if sg > 0 else (-200, 20), bulge=1.3, rough=0.04, lay=lay + 0.2, cv=0.03)
    # front legs + paws
    for sg in (-1, 1):
        band(s, Curve([(cx + sg * 9, by - 56), (cx + sg * 10.5, by - 2)], 0), 14, 3.5, lambda x, y, a, b: z + 1.6 + 0.8 * (1 - (a / 7.0) ** 2),
             lambda x, y, a, b, sg=sg: shade(0.12 * sg - 0.1 + a * (-0.04)), along=True, L=13, lay=lay + 0.4, cv=0.03)
        lump(s, cx + sg * 11.5, by - 1, 10.5, 7.5, z + 2.2, lambda x, y, a, b, sg=sg: shade(0.1 * sg + (y - by) / 30.0), w=3.2, L=7,
             bulge=1.0, rough=0.03, lay=lay + 0.5, cv=0.03)
    fishbone(s, (cx, by - 84), np.pi / 2, 30, 13, 3.3, z + 2.2, lambda x, y, t, sd: shade(-0.4 + 0 * t), lay=lay + 0.6, cv=0.03)
    n_head = len(s.ch)
    # ears (under the head)
    for sg in (-1, 1):
        ear = [(cx + sg * 38, hy - 6), (cx + sg * 31, hy - 54), (cx + sg * 3, hy - 24)]
        satin(s, ear, np.arctan2(-42, sg * -4), 3.4, z + 1.6, shade(0.3 * sg), L=None, lay=lay + 0.9, cv=0.03)
        inner = [(cx + sg * 31, hy - 17), (cx + sg * 29, hy - 43), (cx + sg * 12, hy - 25)]
        satin(s, inner, np.arctan2(-42, sg * -4), 2.9, z + 2.2, C(246, 170, 176), L=None, lay=lay + 0.95, cv=0.04)
    # collar
    col_cv = Curve([(cx - 27, by - 85), (cx - 12, by - 77), (cx, by - 75), (cx + 12, by - 77), (cx + 27, by - 85)], 2)
    band(s, col_cv, 9, 3.2, z + 3.2, C(220, 36, 44), along=False, lay=lay + 1.1, cv=0.06)
    # head: fur radiates from the nose
    rx, ry = 40.0, 33.0; nx_, ny_ = cx, hy + 8
    Rref = 34.0
    Mh = lambda a, b: (nx_ + b * np.cos(a / Rref), ny_ + b * np.sin(a / Rref))
    fill(s, Mh, (0, 2 * np.pi * Rref), (2.5, 46), 3.2, 11, 3.5,
         lambda x, y, a, b: z + 2.6 + 1.5 * np.clip(1 - ((x - cx) / rx) ** 2 - ((y - hy) / ry) ** 2, 0, 1) ** 0.6,
         lambda x, y, a, b: shade((x - cx) / rx * 0.75 + (y - hy) / ry * 0.25 - 0.1),
         mask=lambda X, Y, A, B: ((X - cx) / rx) ** 2 + ((Y - hy) / ry) ** 2 < 1, thin=True, lay=lay + 1.0, cv=0.03)
    for sg in (-1, 1):   # cheek tufts
        for k, dy in enumerate((2, 9, 16)):
            s.add(cx + sg * 31, hy + dy, cx + sg * (41 - 2 * k), hy + dy + 4 + 2 * k, 3.0, z + 3.0, shade(0.5 * sg), lay=lay + 1.05, cv=0.03)
    EYE.update(cat_face(s, cx, hy, lay, z))
    s.knot(cx, by - 68, 9.5, z + 4.0, C(255, 196, 64), lay=lay + 1.3, emis=0.3, gloss=1.6, cv=0)
    for k in range(n0, len(s.ch)):            # tag: 13 = cat; sub 1 = head (it can nod), 2 = eyes (they can blink)
        ch = s.ch[k]; ch[:, 16] = 13; ch[:, 17] = 2 if k in EYE else (1 if k >= n_head else 0)

def tail(s, q=0.0, lay=29.5, z=4.6):
    """Cat's tail lying along the wall and curling up; q in [-1,1] flicks the tip."""
    cx, by = CAT['cx'], CAT['by']
    pts = [(cx + 34, by - 14), (cx + 62, by - 5), (cx + 90, by - 9), (cx + 110 + 3 * q, by - 30 - 2 * q), (cx + 112 + 13 * q, by - 58 - 4 * abs(q)),
           (cx + 100 + 24 * q, by - 76 + 2 * abs(q))]
    cv = Curve(pts, 3)
    wf = lambda b: 19 - 4 * (b / cv.len) - 11 * np.clip((b - cv.len + 8) / 8, 0, 1) ** 2
    W1, W2 = C(250, 248, 243), C(204, 204, 220)
    loc = np.random.default_rng(5)
    old = stitch.rng; stitch.rng = loc      # same stitches every frame; only the spine moves
    try:
        band(s, cv, wf, 3.5, lambda x, y, a, b: z + 1.6 * (1 - (a / 10.0) ** 2),
             lambda x, y, a, b: mix(W1, W2, np.clip(0.35 - a / 14.0 + 0.15 * b / cv.len, 0, 1)), along=True, L=12, lay=lay, cv=0.03, grp=4)
    finally:
        stitch.rng = old

# ------------------------------------------------------------------ river
def river_rocks(s, lay=22):
    for (x, y, a, b) in [(650, 1236, 26, 15), (900, 1300, 34, 18), (760, 1452, 36, 19), (1000, 1520, 34, 18), (640, 1600, 34, 17), (860, 1640, 28, 14)]:
        stone(s, x, y, a, b, lay, z=2.2, w=3.4)
        drift(s, x - 2, y - b * 0.7, a * 1.05, b * 0.7, 3.6, lay + 1, L=9, flat=0.5)

# ------------------------------------------------------------------ sky
def night_knots(s, n=96):
    x = rng.uniform(0, 1080, n); y = rng.uniform(0, 1000, n)
    s.knot(x, y, rng.uniform(9, 15.5, n), 1.2, C(250, 250, 246), lay=60, grp=1, cv=0.03)

# ------------------------------------------------------------------ gold thread path
def gold_path():
    """Returns x, y, visibility code, cumulative length, and (S1, S2): where the crossing ends and the spiral ends."""
    cross = Curve([(1160, 1335), (1010, 1372), (860, 1425), (722, 1408), (656, 1330), (720, 1240), (860, 1190), (958, 1142), (966, 1088), (890, 1056),
                   (760, 1050), (640, 1056), (540, 1056), (450, 1058), (400, 1052)], 4)
    b = np.arange(0, cross.len, 3.0); cx, cy = cross.at(b)
    sx, sy, sf = spiral()
    j = Curve([(cx[-1], cy[-1]), (sx[0] + 6, sy[0] + 4), (sx[0], sy[0])], 2); jb = np.arange(3, j.len, 3.0); jx, jy = j.at(jb)
    ex = Curve([(sx[-1], sy[-1]), (sx[-1] - 12, sy[-1] - 26), (118, 318), (40, 286), (-90, 240), (-300, 170)], 3)
    eb = np.arange(3, ex.len, 3.0); exx, exy = ex.at(eb)
    x = np.concatenate([cx, jx, sx, exx]); y = np.concatenate([cy, jy, sy, exy])
    fr = np.concatenate([np.full(len(cx) + len(jx), 2.0), sf, np.full(len(exx), 2.0)])
    acc = np.concatenate([[0], np.cumsum(np.hypot(np.diff(x), np.diff(y)))])
    S1 = acc[len(cx) + len(jx) - 1]; S2 = acc[len(cx) + len(jx) + len(sx) - 1]
    return x, y, fr, acc, S1, S2

def hairs(st, frac=0.6):
    """Fine stray fibres standing off the threads."""
    idx = np.nonzero((st[:, 11] == 0) & (st[:, 4] > 2.6) & (st[:, 15] >= 1))[0]
    idx = idx[rng.random(len(idx)) < 0.10]; b = st[idx].copy(); n = len(b)
    dx = b[:, 2] - b[:, 0]; dy = b[:, 3] - b[:, 1]; L = np.hypot(dx, dy) + 1e-6; ux, uy = dx / L, dy / L
    u = rng.uniform(0.1, 0.9, n) * L; side = rng.choice([-1.0, 1.0], n)
    sx = b[:, 0] + ux * u - side * uy * 0.3 * b[:, 4]; sy = b[:, 1] + uy * u + side * ux * 0.3 * b[:, 4]
    ang = side * rng.uniform(0.25, 1.1, n); ca, sa = np.cos(ang), np.sin(ang)
    hx = ux * ca - uy * sa; hy = ux * sa + uy * ca; ln = rng.uniform(1.8, 4.6, n)
    b[:, 0] = sx; b[:, 1] = sy; b[:, 2] = sx + hx * ln; b[:, 3] = sy + hy * ln; b[:, 4] = rng.uniform(0.34, 0.55, n); b[:, 5] += 0.5
    b[:, 6:9] = np.clip(b[:, 6:9] * 1.25 + 0.04, 0, 1); b[:, 11] = 1; b[:, 14] = 0; b[:, 10] = 0.7; b[:, 15] += 0.002; b[:, 9] *= 0.5
    return np.concatenate([st, b])

def pathd(x, y):
    global _PP
    if _PP is None:
        pts = []
        for p in PATHS:
            c = Curve(p, 3); b = np.arange(0, c.len, 6.0); pts.append(np.c_[c.at(b)])
        _PP = np.concatenate(pts)
    x = np.asarray(x, float); y = np.asarray(y, float); sh = x.shape; x = x.ravel(); y = y.ravel(); d = np.empty(len(x))
    for i in range(0, len(x), 30000):
        d[i:i + 30000] = np.hypot(x[i:i + 30000, None] - _PP[None, :, 0], y[i:i + 30000, None] - _PP[None, :, 1]).min(1)
    return d.reshape(sh)

def terrain(x, y):
    global _GM
    if _GM is None:
        r = np.random.default_rng(21); n = 60
        _GM = (r.uniform(-20, 1100, n), r.uniform(870, 1280, n), r.uniform(26, 100, n), r.uniform(0.32, 0.6, n), r.uniform(5, 15, n))
    mx, my, mr, asp, mh = _GM
    T = np.zeros(np.shape(x))
    for i in range(len(mx)):
        T = T + mh[i] * np.exp(-(((x - mx[i]) / mr[i]) ** 2 + ((y - my[i]) / (mr[i] * asp[i])) ** 2))
    return T - 10 * np.exp(-(pathd(x, y) / 12.0) ** 2)

def twigbush(s, cx, cy, r, lay, z=2.2):
    for k in range(int(7 + r / 3)):
        a = np.radians(-90 + rng.normal(0, 36)); L_ = r * rng.uniform(0.6, 1.2)
        cv = Curve([(cx + rng.normal(0, r * 0.1), cy), (cx + np.cos(a) * L_ * 0.55 + rng.normal(0, 3), cy + np.sin(a) * L_ * 0.55),
                    (cx + np.cos(a) * L_ + rng.normal(0, 5), cy + np.sin(a) * L_)], 2)
        stem(s, cv, 2.3, z, mix(C(60, 38, 26), C(124, 86, 54), rng.random()), L=9, lay=lay, cv=0.1)
        ex, ey = cv.at(cv.len)
        if rng.random() < 0.8: s.knot(ex, ey - 2, rng.uniform(7, 11), z + 1, SNOW, lay=lay + 0.2, cv=0.03)
        if rng.random() < 0.5:
            mx_, my_ = cv.at(cv.len * 0.6); s.knot(mx_, my_ - 2, rng.uniform(6, 9), z + 1, SNOW_SH, lay=lay + 0.2, cv=0.03)
    drift(s, cx, cy + 3, r * 0.7, r * 0.22, z + 0.4, lay + 0.3, flat=0.7, L=8)

def cat_edge(st, m):
    """How near each stitch of the cat is to its outline (0..1), and which way the outline faces there."""
    from PIL import Image, ImageDraw, ImageFilter
    x0, y0 = CAT['cx'] - 90, CAT['by'] - 190; W_, H_ = 180, 210; k = 2
    im = Image.new('L', (W_ * k, H_ * k), 0); d = ImageDraw.Draw(im)
    for r in st[m]:
        d.line(((r[0] - x0) * k, (r[1] - y0) * k, (r[2] - x0) * k, (r[3] - y0) * k), fill=255, width=int(max(r[4], 2.5) * k * 1.2))
    f = np.asarray(im.filter(ImageFilter.GaussianBlur(7 * k)), float) / 255.0
    gy, gx = np.gradient(f)
    xm = (st[m, 0] + st[m, 2]) / 2; ym = (st[m, 1] + st[m, 3]) / 2
    ix = np.clip(((xm - x0) * k).astype(int), 0, W_ * k - 1); iy = np.clip(((ym - y0) * k).astype(int), 0, H_ * k - 1)
    edge = np.clip((0.86 - f[iy, ix]) / 0.34, 0, 1)
    nx, ny = -gx[iy, ix], -gy[iy, ix]; nn = np.hypot(nx, ny) + 1e-9
    return edge, nx / nn, ny / nn

def build():
    s = S(); n = 0
    fuji(s); n = tag(s, n, 1); forest(s); n = tag(s, n, 2); ground(s); n = tag(s, n, 3); houses(s); n = len(s.ch); shrubs(s); n = tag(s, n, 3)
    torii(s); n = tag(s, n, 7); bridge(s); n = tag(s, n, 8); train(s); n = tag(s, n, 9); pine(s); fairy_lights(s); n = tag(s, n, 10)
    wall(s); n = tag(s, n, 11); foreground(s); n = tag(s, n, 12); cat(s); n = tag(s, n, 13); river_rocks(s); n = tag(s, n, 14)
    night_knots(s); n = tag(s, n, 15); dawn_sky(s); n = tag(s, n, 16); sun(s); n = tag(s, n, 17)
    st = s.arr()
    # the snow round the cat is sewn quieter and bluer; the cat itself gets a warm rim from the lights
    r, g, b = st[:, 6], st[:, 7], st[:, 8]
    mx = np.maximum(np.maximum(r, g), b); mn = np.minimum(np.minimum(r, g), b)
    obj = st[:, 19]
    grey = (mx - mn < 0.20) & (st[:, 9] == 0)
    snowy = ((obj == 3) & ((grey & (mn > 0.42)) | ((b > r + 0.03) & (mx > 0.30) & (st[:, 9] == 0)))) | (((obj == 11) | (obj == 12)) & grey & (mn > 0.50))
    calm(st, snowy)
    m = st[:, 16] == 13
    edge, nx, ny = cat_edge(st, m)
    rim(st, m, edge, nx, ny)
    st = hairs(st)
    r, g, b = st[:, 6], st[:, 7], st[:, 8]
    mx = np.maximum(np.maximum(r, g), b); mn = np.minimum(np.minimum(r, g), b)
    st[:, 18] = ((((mn > 0.42) & (mx - mn < 0.24)) | ((st[:, 15] > 2.9) & (st[:, 15] < 3.1))) & (st[:, 16] != 7) & (st[:, 16] != 8) & (st[:, 9] == 0)).astype(np.float32)
    st[:, 18] = np.where((near_cat((st[:, 0] + st[:, 2]) / 2, (st[:, 1] + st[:, 3]) / 2) > 0.15) & np.isin(st[:, 19], (3, 11, 12)) & (b > r) & (mn > 0.25), 1, st[:, 18])
    return st, np.array(WIN), np.array(LIGHTS)

if __name__ == '__main__':
    import time; t = time.time(); st, w, l = build(); print(len(st), 'stitches', time.time() - t, 's', len(w), 'windows', len(l), 'lights')
    np.savez('scene.npz', st=st, win=w, lights=l)
