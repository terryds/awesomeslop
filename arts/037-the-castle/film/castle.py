# castle.py: the bow of a small rowing boat on a black lake at Christmas, a lantern on its hook, and across the
# water a castle on a crag that lights its windows wing by wing, a cluster to every note of a carol (the clock is
# music.py's). A snowy owl comes over our shoulder and is away to it; at the end paper lanterns go up.
# Not pixel art: a tiny 3D renderer in numpy, the same kind as night train's. The boat is boxes and cylinders in
# metres and never moves in front of the camera, so it is cast once. The castle, its cliff, the pines and the
# viaduct are a few hundred solids across the lake, cast again every frame from wherever the boat now is.
# The lake is a mirror with ripples on it: every water pixel sends its ray back up off a tilted wave and looks up
# what it finds in the picture above. Then every pixel becomes a soft round dot.
import math, os, sys
import numpy as np
from PIL import Image
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import music

K = 2                                      # twice the dots of the first drafts each way, so a needle spire is not thinner than a dot
W, H, CELL, SS = 270 * K, 300 * K, 2, 2
FOV, PITCH = 60.0, 3.67                    # one camera: looking down the boat, a hair above level
EYEH = 1.62                                # the eye above the water
BZ = 0.30                                  # and this far behind the boat's own origin
INF = 1e9
UP = np.array([0.0, 1.0, 0.0])
FOC = (W / 2) / math.tan(math.radians(FOV / 2))
CF = np.array([0.0, math.sin(math.radians(PITCH)), math.cos(math.radians(PITCH))])
CR = np.array([1.0, 0.0, 0.0])
CU = np.cross(CF, CR)
HZ = H / 2 + FOC * math.tan(math.radians(PITCH))      # the row of the horizon
HB = int(HZ) + 9 * K                         # the land is drawn down to this row; below it there is only water and boat
ZC = 262.0                                 # how far off the castle stands
YB = 66.0                                  # how high its crag lifts it over the lake
EYE0 = np.array([0.0, EYEH, -BZ])          # the eye, in the boat's metres
RX0, RS, TREF = 0.0, 600.0 / 1536.0, 14.0  # the painting we work from is 1024 x 1536: its rows are fitted to ours, and it is matched at this second
RSX, RW = W / 1024.0, 1.12                 # our picture is wider than the painting: the castle is spread to fill it, its towers hardly any stouter

WARM = np.array([1.0, 0.47, 0.13])           # lamplight: orange-amber, never white
HOT = np.array([1.0, 0.56, 0.17])            # the very heart of a flame
AMB = np.array([0.009, 0.020, 0.058])
MOONC = np.array([0.14, 0.25, 0.52])
LM = np.array([-0.45, 0.55, -0.70]) / np.linalg.norm([-0.45, 0.55, -0.70])      # where the moonlight comes from
SNOW = (0.80, 0.86, 0.97)
STONE = (0.205, 0.140, 0.088)
SLATE = (0.15, 0.18, 0.25)
FIR = (0.030, 0.085, 0.07)
PIER = (0.25, 0.172, 0.105)                # buttresses and corner piers
TRIM = (0.36, 0.25, 0.14)                  # string courses and corbels: the paler stone that catches the lamps
WOOD = (0.105, 0.060, 0.034)
IRON = (0.05, 0.045, 0.04)
LANT = np.array([-0.045, 0.85, 3.02])        # the flame of the boat's lantern, in the boat's own metres
TALL = 1.06                                # how much taller the castle stands than it was first drawn
ROPE = (-0.17, 2.69)                       # where the coil of rope lies
BOW, GUN = 3.12, 0.62
TH = 0.07                                  # the thwarts sit this much higher than in the first drafts                      # where the stem stands, and how high the gunwale is


def ref(X, Y, z):
    """where on the plane z metres off the pixel X, Y of the painting lies: metres across, metres up"""
    xr, yr = (RX0 + X * RSX - W / 2) / FOC, (Y * RS - H / 2) / FOC
    d = (z - 0.6 * TREF) / (CF[2] + yr * CF[1])
    return xr * d, EYEH + d * (CF[1] - yr * CF[2])


def mpp(z):
    """metres to one pixel of the painting, that far off"""
    return (z - 0.6 * TREF) * RS * RW / FOC


def smooth(a, b, x):
    x = np.clip((np.asarray(x, float) - a) / (b - a), 0, 1)
    return x * x * (3 - 2 * x)


def mix(a, b, k):
    return np.asarray(a, float) * (1 - k) + np.asarray(b, float) * k


def hash01(x):
    return np.modf(np.sin(x * 127.1 + 311.7) * 43758.5453)[0] % 1.0


def frac(v):
    return np.modf(v)[0] % 1.0


def tri(a):
    return 1 - 2 * np.abs(frac(a) - 0.5)


def vnoise(x, y):
    """smooth value noise"""
    xi, yi = np.floor(x), np.floor(y)
    fx, fy = x - xi, y - yi
    fx, fy = fx * fx * (3 - 2 * fx), fy * fy * (3 - 2 * fy)
    h = lambda i, j: hash01(i + j * 57.0)
    return (h(xi, yi) * (1 - fx) + h(xi + 1, yi) * fx) * (1 - fy) + (h(xi, yi + 1) * (1 - fx) + h(xi + 1, yi + 1) * fx) * fy


# ---------------------------------------------------------------- the clock: the music's
LOOP = music.LOOP
NOTES = np.array([n[0] for n in music.MELODY])                 # when each note of the tune falls
RANK = np.array([1.0, 3.0, 5.0, 6.0, 4.0, 2.0, 0.0, 7.6])      # the order the wings light in: from both ends inward and upward,
DEN = RANK.max() + 1.6                                         # the keep last, and the top of the keep after a pause
NK = sum(n[3] == 3 for n in music.MELODY)                      # the notes of the last phrase: they are the keep's top
LEVELS = np.concatenate([[0.0], (0.1 + 7.5 * np.arange(1, len(NOTES) - NK + 1) / (len(NOTES) - NK)) / DEN,
                         (RANK.max() + 0.1 + 1.5 * np.arange(1, NK + 1) / NK) / DEN])
NOW = {"out": 0.0, "dim": 1.0, "swell": 1.0}                   # how far the lights have gone down again, what is left of them, and
                                                               # how they brim over on the last note


def turn(wing, h=0.0):
    """when a thing lights, as a level from 0 to 1: its wing's turn, and h (0..1) its own place in that"""
    return (RANK[wing] + 0.1 + 1.5 * h) / DEN


def lit_at(t, ease=0.05):
    """how much of the castle is lit: a stair with one step to a note of the tune, each taken in two frames (the
    lake, which is slower, takes its steps in a tenth of a second)"""
    t = np.asarray(t, float)
    k = np.searchsorted(NOTES, t, side="right")                # the notes struck so far
    j = np.maximum(k - 1, 0)
    return np.where(k > 0, LEVELS[j] + (LEVELS[k] - LEVELS[j]) * smooth(0, ease, t - NOTES[j]), 0.0)


def out_at(t):
    """how far the lights have gone down again at the end of the loop: 0 not at all, 1 back to the few always lit"""
    return smooth(music.T_SOFT, LOOP - 0.3, t)


def fade(thr, h):
    """what is left of one light as they go down: each in its own time, the highest and the last lit first"""
    return 1 - smooth(0.0, 0.35, NOW["out"] * 1.3 - 0.95 * (0.6 * (1 - np.minimum(thr, 1.0)) + 0.4 * h))


def advance(t):
    """metres the boat has glided by second t: steadily forward, and while the lanterns go up it is let drift back,
    so the loop ends where it began"""
    return 0.4 + 0.30 * t - 0.30 * LOOP * float(smooth(20.5, 29.6, t))


def bob(t):
    """how the boat rides: the far shore a dot or two up and down, and the lantern's flame never steady"""
    w = 2 * math.pi * t / LOOP
    return (1.2 * math.sin(7 * w) + 0.5 * math.sin(5 * w + 1.0), 0.4 * math.sin(7 * w - 1.2),
            1 + 0.05 * math.sin(35 * w) + 0.035 * math.sin(56 * w + 1.0) + 0.03 * math.sin(91 * w + 2.0))


# ---------------------------------------------------------------- geometry
PR = []                                    # every primitive: (kind, a, b, colour, tag, group, meta)


def box(lo, hi, col, tag="", grp="land", meta=None):
    PR.append(("box", np.array(lo, float), np.array(hi, float), np.array(col, float), tag, grp, meta))


def cyl(ax, c, r, hl, col, tag="", grp="land", meta=None):
    PR.append(("cyl", (ax, np.array(c, float)), (r, hl), np.array(col, float), tag, grp, meta))


def ell(c, r, col, tag="", grp="land", meta=None):
    PR.append(("ell", np.array(c, float), np.array(r, float) * np.ones(3), np.array(col, float), tag, grp, meta))


def cone(apex, r, h, col, tag="", grp="land", meta=None):
    """point up, round base of radius r, h below the point"""
    PR.append(("cone", np.array(apex, float), (r, h), np.array(col, float), tag, grp, meta))


def hull(N, d, col, tag, grp, meta, bc, br, bb=None):
    """a convex solid: everything on the inner side of a few planes N.p <= d (bc, br: a ball round it; bb: half a box round it)"""
    PR.append(("hull", np.array(N, float), np.array(d, float), np.array(col, float), tag, grp,
               dict(meta or {}, bc=np.array(bc, float), br=br, bb=np.full(3, br) if bb is None else np.array(bb, float))))


def obox(c, axes, half, col, tag="", grp="boat", meta=None):
    """a box turned any way: centre, three axes, three half sizes"""
    A, c, half = np.array(axes, float), np.array(c, float), np.array(half, float)
    hull(np.vstack([A, -A]), np.concatenate([A @ c + half, -(A @ c) + half]), col, tag, grp, dict(meta or {}, ax=A), c, float(np.linalg.norm(half)), np.abs(A).T @ half)


def bound(pr):
    """a ball round a primitive: centre, radius"""
    kind, a, b = pr[:3]
    if kind == "box":
        return (a + b) / 2, float(np.linalg.norm(b - a)) / 2
    if kind == "hull":
        return pr[6]["bc"], pr[6]["br"]
    if kind == "cyl":
        return a[1], math.hypot(b[0], b[1])
    if kind == "cone":
        return a - UP * b[1] / 2, math.hypot(b[0], b[1] / 2)
    if kind == "slab":
        return a[0] + a[1] * (b[0] + b[1]) / 2 + UP * (b[2] + b[3]) / 2, math.hypot(b[1] - b[0], b[3] - b[2]) / 2
    return a, float(np.max(b))


def box3(pr):
    """a box round a primitive, its sides along the axes: low corner, high corner"""
    kind, a, b = pr[:3]
    if kind == "box":
        return a, b
    if kind == "hull":
        return pr[6]["bc"] - pr[6]["bb"], pr[6]["bc"] + pr[6]["bb"]
    if kind == "cyl":
        h = np.full(3, b[0])
        h[a[0]] = b[1]
        return a[1] - h, a[1] + h
    if kind == "cone":
        return a - (b[0], b[1], b[0]), a + (b[0], 0, b[0])
    if kind == "ell":
        return a - b, a + b
    c, r = bound(pr)
    return c - r, c + r


def fix(D):
    return np.where(np.abs(D) < 1e-7, 1e-7, D)


def hit(pr, O, D):
    """distance along each ray O + t D to one primitive (INF where it misses)"""
    kind, a, b = pr[:3]
    if kind == "box":
        inv = 1.0 / D
        t0, t1 = (a - O) * inv, (b - O) * inv
        tn, tf = np.minimum(t0, t1).max(-1), np.maximum(t0, t1).min(-1)
        return np.where((tf >= tn) & (tn > 1e-4), tn, INF)
    if kind == "hull":
        den = D @ a.T
        den = np.where(np.abs(den) < 1e-9, 1e-9, den)
        t = (b - O @ a.T) / den
        tn, tf = np.where(den < 0, t, -INF).max(-1), np.where(den > 0, t, INF).min(-1)
        return np.where((tf >= tn) & (tn > 1e-4), tn, INF)
    if kind == "slab":
        o, av, nv = a
        den = D @ nv
        t = ((o - O) @ nv) / np.where(np.abs(den) < 1e-9, 1e-9, den)
        x, y = (O + t[..., None] * D - o) @ av, O[..., 1] + t * D[..., 1]
        ok = (t > 1e-4) & (x > b[0]) & (x < b[1]) & (y > b[2]) & (y < b[3])
        return np.where(ok & ~pr[6]["cut"](x, y), t, INF)
    if kind == "cyl":
        (ax, c), (r, hl) = a, b
        i, j = [k for k in range(3) if k != ax]
        oi, oj, di, dj = O[..., i] - c[i], O[..., j] - c[j], D[..., i], D[..., j]
        A, B, C = di * di + dj * dj + 1e-12, oi * di + oj * dj, oi * oi + oj * oj - r * r
        disc = B * B - A * C
        t = (-B - np.sqrt(np.maximum(disc, 0))) / A
        t = np.where((disc > 0) & (t > 1e-4) & (np.abs(O[..., ax] + t * D[..., ax] - c[ax]) <= hl), t, INF)
        for s in (-hl, hl):                                        # the two flat ends
            tc = (c[ax] + s - O[..., ax]) / D[..., ax]
            t = np.minimum(t, np.where((tc > 1e-4) & ((oi + tc * di) ** 2 + (oj + tc * dj) ** 2 <= r * r), tc, INF))
        return t
    if kind == "cone":
        r, h = b
        k2 = (r / h) ** 2
        ox, oy, oz = O[..., 0] - a[0], O[..., 1] - a[1], O[..., 2] - a[2]
        dx, dy, dz = D[..., 0], D[..., 1], D[..., 2]
        A, B, C = dx * dx + dz * dz - k2 * dy * dy, ox * dx + oz * dz - k2 * oy * dy, ox * ox + oz * oz - k2 * oy * oy
        A = np.where(np.abs(A) < 1e-9, 1e-9, A)
        disc = B * B - A * C
        sq = np.sqrt(np.maximum(disc, 0))
        t = np.full(np.shape(dx), INF)
        for s in (-1, 1):
            tt = (-B + s * sq) / A
            yy = oy + tt * dy
            t = np.minimum(t, np.where((disc > 0) & (tt > 1e-4) & (yy < 0) & (yy > -h), tt, INF))
        tc = (-h - oy) / dy                                        # the round base
        return np.minimum(t, np.where((tc > 1e-4) & ((ox + tc * dx) ** 2 + (oz + tc * dz) ** 2 <= r * r), tc, INF))
    o, d = (O - a) / b, D / b                                      # ellipsoid: a unit sphere, squashed
    A, B, C = (d * d).sum(-1) + 0 * o[..., 0], (o * d).sum(-1), (o * o).sum(-1) - 1
    disc = B * B - A * C
    t = (-B - np.sqrt(np.maximum(disc, 0))) / A
    return np.where((disc > 0) & (t > 1e-4), t, INF)


def normal(pr, P):
    kind, a, b = pr[:3]
    N = np.zeros_like(P)
    if kind == "box":
        q = (P - (a + b) / 2) / ((b - a) / 2)
        k = np.abs(q).argmax(1)
        N[np.arange(len(P)), k] = np.sign(q[np.arange(len(P)), k])
    elif kind == "hull":
        return a[(P @ a.T - b).argmax(1)]
    elif kind == "slab":
        return N - a[2]
    elif kind == "cyl":
        (ax, c), (r, hl) = a, b
        N = P - c
        cap = np.abs(N[:, ax]) > hl - 1e-4
        N[:, ax] = np.where(cap, np.sign(N[:, ax]), 0)
        for k in range(3):
            if k != ax:
                N[:, k] = np.where(cap, 0, N[:, k])
    elif kind == "cone":
        r, h = b
        v = P - a
        rad = np.hypot(v[:, 0], v[:, 2]) + 1e-9
        cap = v[:, 1] < -h + 1e-4
        N = np.stack([v[:, 0] / rad, np.full(len(P), r / h), v[:, 2] / rad], 1)
        N[cap] = (0, -1, 0)
    else:
        N = (P - a) / (b * b)
    return N / np.linalg.norm(N, axis=1, keepdims=True)


def grid(y0, y1, ss):
    """rays through rows y0..y1 of the picture, ss x ss to a pixel"""
    ys, xs = np.mgrid[0:(y1 - y0) * ss, 0:W * ss]
    D = CF + ((xs + 0.5) / ss - W / 2)[..., None] / FOC * CR - ((ys + 0.5) / ss + y0 - H / 2)[..., None] / FOC * CU
    return fix(D / np.linalg.norm(D, axis=-1, keepdims=True))


CORNERS = np.array([[i & 1, i & 2, i & 4] for i in range(8)], bool)


def cast(prims, E, D, y0, ss):
    """the nearest thing along every ray of a grid. Each solid is only tried on the patch of picture its ball covers"""
    h, w = D.shape[:2]
    T, ID = np.full((h, w), INF), np.full((h, w), -1)
    for k, pr in enumerate(prims):
        lo, hi = box3(pr)
        v = np.where(CORNERS, hi, lo) - E                              # the eight corners of its box, from the eye
        z = v @ CF
        xa, xb, ya, yb = 0, w, 0, h
        if z.min() > 1.0:
            x, y = (W / 2 + FOC * (v @ CR) / z) * ss, (H / 2 - FOC * (v @ CU) / z - y0) * ss
            xa, xb, ya, yb = max(int(x.min()) - 2, 0), min(int(x.max()) + 3, w), max(int(y.min()) - 2, 0), min(int(y.max()) + 3, h)
            if xa >= xb or ya >= yb:
                continue
        elif z.max() < 0:
            continue
        t = hit(pr, E, D[ya:yb, xa:xb])
        sub = T[ya:yb, xa:xb]
        m = t < sub
        ID[ya:yb, xa:xb][m] = k
        sub[m] = t[m]
    T, ID, D = T.ravel(), ID.ravel(), D.reshape(-1, 3)
    P = E + D * np.minimum(T, 6000.0)[:, None]
    N = np.zeros_like(P)
    order = np.argsort(ID, kind="stable")                              # the rays that hit one solid, together
    for m in np.split(order, np.flatnonzero(np.diff(ID[order])) + 1):
        if ID[m[0]] >= 0:
            N[m] = normal(prims[ID[m[0]]], P[m])
    return T, P, N, ID


def shadowed(O, D, far, things):
    D = fix(D)
    out = np.zeros(len(O), bool)
    for pr in things:
        out |= hit(pr, O, D) < far
    return out


def project(p, E):
    """points -> pixel x, y, distance from the eye, and whether they are in front of it"""
    v = np.atleast_2d(p) - E
    zc = v @ CF
    z = np.maximum(zc, 1e-3)
    return W / 2 + FOC * (v @ CR) / z, H / 2 - FOC * (v @ CU) / z, np.linalg.norm(v, axis=1), zc > 0.05


# ---------------------------------------------------------------- the boat
def half(z):
    """half the boat's width at z metres along it: a V opening toward us from the stem, its sides nearly straight"""
    s = np.clip(BOW - z, 0, 2.2)
    return 0.15 + 0.60 * s - 0.035 * s * s + 0.20 * (1 - np.exp(-s / 0.35))            # a blunt bow: it opens at once, then runs out straight


def sheer(z):
    """the height of the gunwale there: it rises a little to the bow"""
    return GUN - 0.03 * np.clip((BOW - z) / 2.0, 0, 1)


def bench(z0, z1, y0, y1, inset, col, tag):  
    """a board across the boat from side to side, its ends cut to the slant of the planking"""
    a, b = np.array([float(half(z0)), z0]), np.array([float(half(z1)), z1])
    nx, nz = (b[1] - a[1]), -(b[0] - a[0])
    k = math.hypot(nx, nz)
    nx, nz = nx / k, nz / k
    d = nx * a[0] + nz * a[1] - inset
    hull([(nx, 0, nz), (-nx, 0, nz), UP, -UP, (0, 0, 1), (0, 0, -1)], [d, d, y1, -y0, z1, -z0], col, tag, "boat", None,
         (0, (y0 + y1) / 2, (z0 + z1) / 2), math.hypot(a[0], (z1 - z0) / 2) + 0.15)


def boat():
    """what we sit in, seen from inside: a deep blunt bow, its planked sides rising either hand and closing; two
    thwarts across it, a coil of rope on the further one; a breasthook in the very bow, and on it a lantern under
    an iron crook"""
    zs = np.linspace(-0.4, BOW + 0.06, 15)
    for sgn in (-1, 1):
        for z0, z1 in zip(zs[:-1], zs[1:]):
            p0, p1 = np.array([sgn * half(z0), sheer(z0), z0]), np.array([sgn * half(z1), sheer(z1), z1])
            tv = (p1 - p0) / np.linalg.norm(p1 - p0)
            up = np.array([sgn * 0.52, 1.0, 0.0])
            up /= np.linalg.norm(up)
            n = np.cross(tv, up)
            n /= np.linalg.norm(n)
            up = np.cross(n, tv)
            L, mid = np.linalg.norm(p1 - p0) / 2 + 0.012, (p0 + p1) / 2
            obox(mid - up * 0.37, [tv, up, n], (L, 0.37, 0.022), WOOD, "plank", meta=dict(z=(z0 + z1) / 2))
            nf = np.cross(tv, UP)                                                      # the rail lies level along the top of them
            nf /= np.linalg.norm(nf)
            obox(mid + UP * 0.02 - nf * sgn * 0.03, [tv, np.cross(nf, tv), nf], (L, 0.03, 0.085), (0.13, 0.075, 0.04), "gunwale", meta=dict(z=(z0 + z1) / 2))
            if 1.6 < z0 < 2.9 and round(z0 * 4.2) % 2:                                 # ribs up the inside
                obox(p0 - up * 0.45 + n * sgn * 0.045, [tv, up, n], (0.03, 0.30, 0.028), (0.15, 0.085, 0.045), "rib")
    box((-1.4, 0.0, -0.5), (1.4, 0.06, BOW), (0.085, 0.048, 0.027), "floor", "boat")
    bench(1.95, 2.30, 0.05, 0.40 + TH, 0.13, WOOD, "thwart")                           # the near thwart
    bench(2.60, 2.79, 0.24, 0.42 + TH, 0.12, WOOD, "thwart")                           # the further one, where the rope lies
    bench(2.30, 2.60, 0.06, 0.20, 0.22, (0.095, 0.054, 0.03), "floor")                 # bottom boards between them
    bench(2.90, BOW + 0.03, 0.50, 0.60, 0.02, (0.12, 0.07, 0.038), "deck")             # the breasthook
    box((-0.11, 0.05, 2.90), (0.10, 0.50, 2.97), (0.13, 0.075, 0.04), "stem", "boat")  # the apron under it
    box((-0.16, 0.15, BOW - 0.02), (0.16, 0.625, BOW + 0.13), (0.15, 0.085, 0.045), "stem", "boat")
    box((-0.17, 0.625, BOW - 0.03), (0.17, 0.65, BOW + 0.14), SNOW, "cap", "boat")
    cx, cz = ROPE                                                                      # rope, coiled on the thwart
    for i, (r, y) in enumerate(((0.130, 0.42 + TH), (0.108, 0.468 + TH), (0.080, 0.516 + TH))):
        cyl(1, (cx, y + 0.024, cz), r, 0.024, (0.40, 0.31, 0.19), "rope", "boat", dict(c=(cx, cz), i=i))
    pts = np.array([(cx + 0.10, 0.445 + TH, cz - 0.07), (cx + 0.13, 0.445 + TH, 2.60), (cx + 0.13, 0.40 + TH, 2.565), (cx + 0.10, 0.29, 2.55),
                    (cx + 0.05, 0.21, 2.50), (cx - 0.04, 0.215, 2.44)])                # and its end, over the edge and down
    for p0, p1 in zip(pts[:-1], pts[1:]):
        tv = (p1 - p0) / np.linalg.norm(p1 - p0)
        u1 = np.cross(tv, (1.0, 0.0, 0.3))
        u1 /= np.linalg.norm(u1)
        obox((p0 + p1) / 2, [tv, u1, np.cross(tv, u1)], (np.linalg.norm(p1 - p0) / 2 + 0.02, 0.024, 0.024), (0.40, 0.31, 0.19), "rope", meta=dict(c=(cx, cz), i=9))
    x, z = float(LANT[0]), float(LANT[2])
    pts = [(-0.205, 0.55), (-0.215, 0.80), (-0.205, 1.02), (-0.18, 1.17), (-0.125, 1.28), (-0.055, 1.33), (0.005, 1.32), (0.045, 1.27),
           (0.035, 1.21), (0.0, 1.19)]                                                 # the crook: a bar of iron bent over
    for (x0, y0), (x1, y1) in zip(pts[:-1], pts[1:]):
        x0, x1 = x0 + x, x1 + x
        tv = np.array([x1 - x0, y1 - y0, 0.0])
        L = np.linalg.norm(tv)
        tv /= L
        obox(((x0 + x1) / 2, (y0 + y1) / 2, z), [tv, np.cross((0, 0, 1), tv), (0, 0, 1)], (L / 2 + 0.016, 0.036, 0.034), IRON, "iron")
    obox((x - 0.15, 0.66, z), [(0.6, 0.8, 0), (-0.8, 0.6, 0), (0, 0, 1)], (0.10, 0.014, 0.014), IRON, "iron")    # a brace
    cyl(1, (x - 0.205, 0.61, z), 0.05, 0.015, IRON, "iron", "boat")
    g = "lantern"                                                                      # the lantern
    ly = float(LANT[1])
    cyl(1, (x, ly, z), 0.118, 0.17, (1, 1, 1), "glass", g)
    for i in range(6):
        a_ = i * math.pi / 3 + 0.52
        cyl(1, (x + 0.122 * math.sin(a_), ly, z - 0.122 * math.cos(a_)), 0.02, 0.18, IRON, "iron", g)
    cyl(1, (x, ly - 0.185, z), 0.145, 0.022, IRON, "iron", g)
    cyl(1, (x, ly - 0.225, z), 0.10, 0.02, IRON, "iron", g)
    cyl(1, (x, ly + 0.175, z), 0.142, 0.012, IRON, "iron", g)
    cone((x, ly + 0.285, z), 0.155, 0.10, (0.07, 0.06, 0.05), "lcap", g)
    cyl(1, (x, ly + 0.30, z), 0.03, 0.022, IRON, "iron", g)
    ell((x, ly + 0.215, z - 0.02), (0.11, 0.022, 0.10), SNOW, "cap", g)


def paint_boat(P, N, A, TAG, ID, prims):
    """wood with its grain and the gaps between planks, snow lying on whatever faces up, rope, glass"""
    A = A.copy()
    EM = np.zeros_like(A)
    x, y, z = P.T
    for tag, thr in (("gunwale", 0.55), ("deck", 0.62), ("thwart", 0.69), ("step", 0.62), ("plank", 2.0), ("rib", 0.2), ("stem", 2), ("floor", 0.6)):
        m = TAG == tag
        if not m.any():
            continue
        along = np.where(np.abs(N[m, 2]) > 0.7, x[m], z[m]) if tag in ("deck", "step", "thwart") else z[m]
        across = y[m] if tag in ("plank", "rib", "stem") else (x[m] if tag in ("gunwale", "floor") else np.where(np.abs(N[m, 1]) > 0.7, z[m], y[m]))
        if tag in ("deck", "step", "thwart"):
            along, across = x[m], np.where(np.abs(N[m, 1]) > 0.7, z[m], y[m])
        pw = 0.16 if tag == "plank" else 0.115
        pl = np.floor(across / pw)
        c = A[m] * (0.60 + 0.75 * hash01(pl * 3.1 + ID[m] * 0.37))[:, None] * (0.78 + 0.44 * vnoise(along * 5.0 + pl * 9.1, across * 60.0))[:, None]
        if tag != "gunwale":
            c *= (1 - 0.88 * (frac(across / pw) < (0.30 if tag == "plank" else 0.20)))[:, None]                    # the seam between two planks
        c *= (0.55 + 0.9 * vnoise(along * 2.0 + pl * 4.3, across * 140.0))[:, None]
        c *= (1 - 0.35 * (frac(along / 0.9 + hash01(pl) * 3) < 0.012))[:, None]
        sn = vnoise(x[m] * 5.0 + 3, z[m] * 5.0) * 0.40 + vnoise(x[m] * 31.0, z[m] * 31.0) * 0.35 + 0.25 * hash01(np.floor(x[m] * 160) + np.floor(z[m] * 160) * 57.0)
        edge = 0.0
        if tag in ("deck", "step", "thwart"):                                          # trodden bare in the middle, drifted at the sides
            edge = 0.30 * smooth(0.15, 0.60, np.abs(x[m])) - 0.10
        snow = (N[m, 1] > 0.6) & (sn + edge > thr)
        c[snow] = np.array(SNOW) * (0.86 + 0.14 * vnoise(x[m][snow] * 30, z[m][snow] * 30))[:, None]
        A[m] = c
    m = TAG == "rope"
    if m.any():
        cx, cz = ROPE
        ang, rad = np.arctan2(z[m] - cz, x[m] - cx), np.hypot(x[m] - cx, z[m] - cz)
        side = np.abs(N[m, 1]) < 0.5
        tw = frac(np.where(side, ang * 30 / (2 * math.pi) + y[m] * 22, ang * 30 / (2 * math.pi) + rad * 26))      # the lay of the strands
        ring = np.where(side, frac((y[m] - 0.42 - TH) / 0.048), frac(rad / 0.048))                                     # one turn of rope lying on the next
        A[m] *= (0.62 + 0.55 * (tw < 0.55) - 0.50 * ((ring < 0.22) | (ring > 0.90)))[:, None] * (0.55 + 0.45 * smooth(0.03, 0.09, rad))[:, None]
    m = TAG == "cap"
    A[m] *= (0.88 + 0.12 * vnoise(x[m] * 30, z[m] * 30))[:, None]
    m = TAG == "glass"
    if m.any():
        r = np.hypot(x[m] - LANT[0], (y[m] - LANT[1]) * 0.8)
        EM[m] = np.array([1.0, 0.34, 0.05]) * 0.42 + HOT[None] * (2.3 * np.exp(-(r / 0.040) ** 2))[:, None]
        EM[m] *= (1 - 0.55 * (np.abs(y[m] - LANT[1]) < 0.006))[:, None]
        A[m] = 0
    return A, EM


class Boat:
    """what the camera sees of the boat, once: for every pixel how much of it is boat, its colour, and the lantern's light on it"""

    def __init__(self, prims):
        self.y0 = y0 = int(H * 0.52)
        D = grid(y0, H, SS)
        E = EYE0
        T, P, N, ID = cast(prims, E, D, y0, SS)
        hitm = ID >= 0
        TAG = np.array([p[4] for p in prims] + [""], dtype=object)[ID]
        A, EM = paint_boat(P, N, np.array([p[3] for p in prims] + [np.zeros(3)])[ID], TAG, ID, prims)
        solid = [p for p in prims if p[5] != "lantern"]
        L = LANT - P
        d = np.linalg.norm(L, axis=1)
        L /= d[:, None]
        e = np.clip(((N * L).sum(1) + 0.45) / 1.45, 0, 1) / (1.0 + d ** 1.6) * 0.8
        m = hitm & (e > 1e-4) & (TAG != "glass")
        sh = np.zeros(len(P), bool)
        sh[m] = shadowed(P[m] + N[m] * 4e-3, L[m], d[m] - 0.03, solid)
        e_dir = e * ~sh
        e = e_dir + e * 0.25 + 0.16 / (1.0 + d ** 1.6)                                    # a little of it gets everywhere, off the snow
        iron = (TAG == "iron") | (TAG == "lcap")
        e[iron] = (np.clip((N[iron] * L[iron]).sum(1) * 0.5 + 0.5, 0, 1) ** 3 * 1.6 + 0.12) / (0.45 + d[iron] ** 2)
        self.lamp = A * e[:, None] * WARM * 1.25 + EM                                  # the lantern's part
        moon = np.clip(N @ LM, 0, 1)
        self.night = A * (AMB * 1.6 * (0.5 + 0.5 * N[:, 1:2]) + MOONC * 0.26 * moon[:, None])      # the moon's and the sky's
        sh2 = (D.shape[0] // SS, SS, W, SS)
        self.alpha = hitm.reshape(sh2).mean((1, 3))
        self.lamp = (self.lamp * hitm[:, None]).reshape(sh2 + (3,)).mean((1, 3))
        self.night = (self.night * hitm[:, None]).reshape(sh2 + (3,)).mean((1, 3))
        self.T = np.where(hitm, T, INF).reshape(sh2).min((1, 3))


# ---------------------------------------------------------------- the land across the lake
LIGHTS, SPRITES = [], []                   # warm lamps that light the snow (place, strength, wing); bulbs (place, colour, wing)
WING = [0]
NSEED = [0]


def meta(**kw):
    NSEED[0] += 1
    return dict(kw, seed=NSEED[0], wing=WING[0])


def crag(c, r, seed, n=15, col=(0.16, 0.17, 0.22), flat=0.75, extra=()):
    """a piece of cliff: a boulder the size of a hill, cut by a handful of planes"""
    rng = np.random.default_rng(seed)
    c, r = np.array(c, float), np.array(r, float) * (RSX / RS * 0.96, 1.0, 1.0)      # spread like the castle that stands on it
    Ns = rng.normal(size=(n, 3)) * (1.0, flat, 1.0)
    Ns[:, 1] = np.abs(Ns[:, 1]) * rng.choice([1, 1, 1, 0.15], n)
    Ns = np.vstack([Ns / np.linalg.norm(Ns, axis=1, keepdims=True), np.eye(3), -np.eye(3)])
    d = Ns @ c + np.sqrt(((Ns * r) ** 2).sum(1)) * np.concatenate([rng.uniform(0.72, 0.98, n), np.ones(6)])
    for m, pt in extra:                                                                # and by planes given: a way out, a point on it
        m = np.array(m, float) / np.linalg.norm(m)
        Ns, d = np.vstack([Ns, m]), np.append(d, m @ np.array(pt, float))
    hull(Ns, d, col, "rock", "land", None, c, float(np.linalg.norm(r)), r)


def lump(c, r, seed, n=20, lo=0.86, col=(0.16, 0.17, 0.22)):  
    """a rounded mass of rock: an egg cut into many small faces"""
    rng = np.random.default_rng(seed)
    c, r = np.array(c, float), np.array(r, float)
    Ns = rng.normal(size=(n, 3))
    Ns = np.vstack([Ns / np.linalg.norm(Ns, axis=1, keepdims=True), np.eye(3), -np.eye(3)])
    d = Ns @ c + np.sqrt(((Ns * r) ** 2).sum(1)) * np.concatenate([rng.uniform(lo, 1.0, n), np.ones(6)])
    hull(Ns, d, col, "rock", "land", dict(soft=1), c, float(np.linalg.norm(r)), r)


def ground(x, z):
    """how high the land stands at x, z (so far)"""
    O, D = np.array([[x, 400.0, z]]), np.array([[1e-7, -1.0, 1e-7]])
    t = min([float(hit(p, O, D)[0]) for p in PR if p[4] in ("rock", "bank")] + [400.0])
    return 400.0 - t


def pine(c, h, r):
    c = np.array(c, float)
    cyl(1, c + (0, h * 0.08, 0), 0.05 * r + 0.1, h * 0.10, (0.06, 0.045, 0.04), "trunk")
    for i in range(4):
        yb, ya = h * (0.12 + 0.20 * i), h * (0.50 + 0.168 * i)
        cone(c + (0, ya, 0), r * (1 - 0.20 * i), ya - yb, FIR, "pine", "land", dict(h=ya - yb))


def prism(x, z, r, y0, y1, n, rot, col, tag, m=None):  
    """an upright shaft with n flat sides, r from its middle to the middle of a side"""
    ang = rot + np.arange(n) * 2 * math.pi / n
    Ns = np.stack([np.sin(ang), np.zeros(n), -np.cos(ang)], 1)
    c = np.array([x, (y0 + y1) / 2, z])
    rr = r / math.cos(math.pi / n)
    hull(np.vstack([Ns, UP, -UP]), np.concatenate([Ns @ c + r, [y1, -y0]]), col, tag, "land", m, c, math.hypot(rr, (y1 - y0) / 2), (rr, (y1 - y0) / 2, rr))


def pyramid(x, z, r, y1, apex, n, rot):  
    """a spire with n flat sides, standing on y1, its point at apex"""
    h = apex - y1
    ang = rot + np.arange(n) * 2 * math.pi / n
    Ns = np.stack([np.sin(ang) * h, np.full(n, r), -np.cos(ang) * h], 1)
    Ns /= np.linalg.norm(Ns, axis=1, keepdims=True)
    top = np.array([x, apex, z])
    hull(np.vstack([Ns, -UP]), np.concatenate([Ns @ top, [-y1]]), SLATE, "spire", "land", dict(y=y1, rh=h, wing=WING[0]), (x, y1 + h / 2, z),
         math.hypot(r / math.cos(math.pi / n), h / 2), (r / math.cos(math.pi / n), h / 2, r / math.cos(math.pi / n)))


def tower(x, z, r, y0, y1, apex, win=None, belt=1.10, over=1.05, pins=0, pinr=1.25, sill=None, n=8, rot=None, stair=0):
    """a tower with flat sides, eight or four: a shaft with lancets, a string course under the eave, a steep spire.
    A square one has a pier up each corner ending in a pinnacle, and an eight-sided spire; any may have a stair
    turret up one corner, climbing past the eave to a needle of its own"""
    rot = ROT[0] if rot is None else rot
    bh = min(0.9, 0.4 * r)
    m = meta(c=(x, z), r=r, n=n, rot=rot, y0=y0, y1=y1 - 2 * bh - 0.2, win=win or SL)
    if sill is not None:
        m["sill"] = sill
    prism(x, z, r, y0, y1, n, rot, STONE, "tower", m)
    if belt:
        prism(x, z, r * belt, y1 - 2 * bh, y1, n, rot, TRIM, "belt", meta())
    apex += 0.10 * (apex - y1)                                                         # the spires are the tall part of this castle
    h = apex - y1
    if n == 4:
        pyramid(x, z, r * 1.12, y1, apex, 8, rot + math.pi / 8)
        for i in range(4):
            a = rot + (i + 0.5) * math.pi / 2
            px_, pz_ = x + r * 1.36 * math.sin(a), z - r * 1.36 * math.cos(a)
            pr_ = max(0.17 * r, 0.5)
            prism(px_, pz_, pr_, y0, y1 + 0.08 * h, 4, rot, PIER, "belt", meta())
            hp = (0.28 + 0.08 * (i % 2)) * h
            cone((px_, y1 + 0.08 * h + hp, pz_), pr_ * 1.8, hp, SLATE, "spire", "land", dict(h=hp))
    else:
        pyramid(x, z, r * over * 1.14, y1, apex, n, rot)
    ring(x, z, r * 1.2 + 0.3, y1 - bh + 0.4)
    rng = np.random.default_rng(NSEED[0])                                              # and a few small lights of its own, anywhere up it
    for _ in range(int(2 + (y1 - y0) / 9)):
        a, yy = rng.uniform(-1.2, 1.2), rng.uniform(y0 + 4, y1 - 2) if y1 - y0 > 8 else y1 - 1.5
        SPRITES.append((np.array([x + r * 1.04 * math.sin(a), yy, z - r * 1.04 * math.cos(a)]), WARM * rng.uniform(0.16, 0.34), WING[0]))
    if stair:
        a = rot + stair * math.pi / 4
        k = 1.36 if n == 4 else 1.0
        px_, pz_ = x + r * k * math.sin(a), z - r * k * math.cos(a)
        rs = max(0.30 * r, 0.8)
        ys = y1 + 0.20 * h
        prism(px_, pz_, rs, y0, ys, 8, rot, STONE, "tower", meta(c=(px_, pz_), r=rs, n=8, rot=rot, y0=y0, y1=ys - 1.0, win=(1.9, 7.0, 0.6, 2.2, 0.6)))
        pyramid(px_, pz_, rs * 1.1, ys, ys + 0.34 * h, 8, rot)
    k = pinr / 1.25
    for i in range(pins):                                                              # little turrets round the eave
        a = (i + 0.5) * 2 * math.pi / pins
        px_, pz_ = x + r * 0.92 * math.sin(a), z - r * 0.92 * math.cos(a)
        cyl(1, (px_, y1 + 0.5 * k, pz_), pinr, 3.4 * k, STONE, "tower", "land", meta(c=(px_, pz_), r=pinr, y0=y1 - 3.5 * k, y1=y1 + 3.2 * k, win=(1.9, 5.0, 0.7, 1.7, 0.9), sill=1.5))
        cone((px_, y1 + 14.5 * k, pz_), pinr * 1.4, 10.7 * k, SLATE, "spire", "land", dict(h=10.7 * k))


def steeple(x, z, r, y1, apex, kink=0.64, thin=0.44):
    """a spire with hollow sides: a skirt that would close early, and a needle through it"""
    h = apex - y1
    cone((x, y1 + h * kink, z), r, h * kink, SLATE, "spire", "land", dict(h=h * kink))
    cone((x, apex, z), r * thin, h, SLATE, "spire", "land", dict(h=h))


def spirelet(x, z, y0, h=9.0, r=1.0):
    """a pinnacle: every corner of this castle has one"""
    cyl(1, (x, y0 + h * 0.2, z), r * 0.7, h * 0.2, STONE, "belt")
    cone((x, y0 + h * 1.12, z), r * 1.25, h * 0.74, SLATE, "spire", "land", dict(h=h * 0.74))


def ring(x, z, r, y, step=2.4, k=0.26):
    """small lamps round a ledge, here and there"""
    n = max(int(2 * math.pi * r / step), 5)
    for i in range(n):
        a = (i + 0.37 * (NSEED[0] % 3)) * 2 * math.pi / n
        if hash01(i * 7.7 + NSEED[0] * 1.3) < 0.42:
            continue
        SPRITES.append((np.array([x + r * math.sin(a), y, z - r * math.cos(a)]), WARM * k, WING[0]))


def eave(f, y, step=2.6, k=0.26, out=0.5, sides=True):
    """and along the top of a wall, front and ends"""
    o, a, n, L, d = f["o"], f["a"], f["n"], f["L"], f["depth"]
    lamp_line(o - n * out + UP * y, o + a * L - n * out + UP * y, step, k=k)
    if sides:
        lamp_line(o - a * out + UP * y, o - a * out + n * d + UP * y, step, k=k)
        lamp_line(o + a * (L + out) + UP * y, o + a * (L + out) + n * d + UP * y, step, k=k)


def sprinkle(f, y0, y1, n, k=0.26):
    """small lights here and there on the front of a block: a lamp in a slit, a candle on a sill"""
    rng = np.random.default_rng(NSEED[0] + 77)
    for _ in range(n):
        p = f["o"] + f["a"] * rng.uniform(0.5, f["L"] - 0.5) - f["n"] * 0.25 + UP * rng.uniform(y0, y1)
        SPRITES.append((p, WARM * k * rng.uniform(0.6, 1.3), WING[0]))


def lightat(p, k):
    LIGHTS.append((np.array(p, float), k, WING[0]))


SL = (2.7, 7.0, 0.72, 3.8, 0.80)            # windows: spacing along and up, width, height, how many of them exist
LAN = (3.0, 8.4, 0.85, 5.0, 0.82)
ROT = [0.0]                                # which way the flat-sided towers now being built are turned
ROOFS = []                                 # the eaves of the towers: where sky lanterns are let go from
VIA = {}                                   # the viaduct: where it starts, which way it runs, how its deck climbs


def rt(X, hw, Yb, Ye, Ya, z, win=None, **kw):
    """a tower set by the picture: its column, half the width it shows us, the rows of its foot, eave and tip, and how far off it is"""
    x = ref(X, (Yb + Ye) / 2, z)[0]
    r = hw * mpp(z) / (1.33 if kw.get("n") == 4 else 1.04)
    if "sillY" in kw:
        kw["sill"] = ref(X, kw.pop("sillY"), z)[1] - ref(X, Yb, z)[1]
    tower(x, z, r, ref(X, Yb, z)[1], ref(X, Ye, z)[1], ref(X, Ya, z)[1], win or SL, **kw)
    ROOFS.append((x, ref(X, Ye, z)[1], z))
    return x, r


def pin(X, hw, Yb, Ye, Ya, z):
    """a pinnacle set the same way: a thin shaft and a needle"""
    x = ref(X, Ye, z)[0]
    y0, y1, ya = ref(X, Yb, z)[1], ref(X, Ye, z)[1], ref(X, Ya, z)[1]
    cyl(1, (x, (y0 + y1) / 2, z), hw * mpp(z) * 0.8, (y1 - y0) / 2, STONE, "belt")
    ya += 0.15 * (ya - y1)
    cone((x, ya, z), hw * mpp(z) * 1.45, ya - y1, SLATE, "spire", "land", dict(h=ya - y1))


def xz(X, z):
    return np.array([ref(X, 500, z)[0], z])


def frame(P0, P1):
    """a wall from P0 to P1 on the plan: its length, the way it runs, and the way straight into the building"""
    a = (P1 - P0) / np.linalg.norm(P1 - P0)
    n = np.array([-a[1], a[0]])
    n = n if n[1] > 0 else -n
    return float(np.linalg.norm(P1 - P0)), np.array([a[0], 0, a[1]]), np.array([n[0], 0, n[1]])


def owall(P0, P1, depth, y1, win, y0=None, tag="wall", **kw):
    """a block of building standing any way round: its front runs from P0 to P1 and it goes depth back from there"""
    y0 = YB - 10.0 if y0 is None else y0
    L, a, n = frame(P0, P1)
    o = np.array([P0[0], 0.0, P0[1]])
    c = o + a * L / 2 + n * depth / 2 + UP * (y0 + y1) / 2
    obox(c, [a, UP, n], (L / 2, (y1 - y0) / 2, depth / 2), STONE, tag, "land", meta(o=o, a=a, n=n, L=L, depth=depth, y0=y0, y1=y1, win=win, **kw))
    return dict(o=o, a=a, n=n, L=L, depth=depth)


def ogable(f, y, rh, ridge="a", over=0.9):
    """a steep roof on such a block: its ridge along the front (the long slope to us) or running back (the gable end to us)"""
    o, a, n, L, depth = f["o"], f["a"], f["n"], f["L"], f["depth"]
    c = o + a * L / 2 + n * depth / 2
    if ridge == "a":
        hv, s, e, he = depth / 2 + over, n, a, L / 2 + 0.3
    else:
        hv, s, e, he = L / 2 + over, a, n, depth / 2 + 0.3
    n1, n2 = UP * hv - s * rh, UP * hv + s * rh
    n1, n2 = n1 / np.linalg.norm(n1), n2 / np.linalg.norm(n2)
    top = c + UP * (y + rh)
    hull([n1, n2, -UP, e, -e], [n1 @ top, n2 @ top, -y, e @ c + he, -(e @ c) + he], SLATE, "roof", "land",
         meta(y=y, rh=rh, c=c, a=a, n=n, ridge=ridge), c + UP * (y + rh / 2), math.sqrt((L / 2 + 1) ** 2 + (depth / 2 + 1) ** 2 + (rh / 2) ** 2), np.abs(e) * he + np.abs(s) * hv + UP * rh / 2)


def lamp_line(p, q, step, wing=None, k=1.0):
    p, q = np.array(p, float), np.array(q, float)
    n = max(int(np.linalg.norm(q - p) / step), 1)
    for i in range(n + 1):
        SPRITES.append((p + (q - p) * i / n, WARM * k, WING[0] if wing is None else wing))


def oslab(P0, P1, y0, y1, cut, col, tag):
    L, a, n = frame(P0, P1)
    o = np.array([P0[0], 0.0, P0[1]])
    PR.append(("slab", (o, a, n), (0.0, L, y0, y1), np.array(col, float), tag, "land", dict(meta(), cut=cut)))


def crossgable(f, uc, wd, y1, rh, out=1.8, win=(30.0, 60.0, 2.3, 19.0, 1.0), sill=13.0):  
    """a gabled bay standing out of a long front, with one tall window in it and a pinnacle at each shoulder"""
    a2, n2 = f["a"][[0, 2]], f["n"][[0, 2]]
    G0 = f["o"][[0, 2]] + a2 * (uc - wd / 2) - n2 * out
    gb = owall(G0, G0 + a2 * wd, 6.0, y1, win, sill=sill, y0=YB - 8)
    ogable(gb, y1, rh, "n")
    for u in (-0.2, wd + 0.2):
        c = gb["o"] + gb["a"] * u
        spirelet(c[0], c[2], y1 - 2.0, 10.0, 0.8)
    return gb


def castle():
    """our own castle, tall and narrow on its crag, seen from off its corner, and gothic: on the left the long nave
    of the great hall running away from us, tall lancets between its buttresses, gabled bays, slim square towers
    behind its roof; at the corner an eight-sided apse with two tiers of great windows, and over it the keep, a
    slender square tower whose needle is the highest thing in the picture; spires and pinnacles of every height
    stepping down to the right along the side that runs back to a big square tower; and in front of that side a
    viaduct climbing away over the ravine"""
    B = YB
    hy = lambda Y, z: ref(512, Y, z)[1]
    del ROOFS[:]
    first = len(PR), len(SPRITES), len(LIGHTS)
    P0, P1 = xz(150, 288), xz(322, 260)
    R0, R1 = xz(572, 263), xz(800, 312)
    nH, nR = frame(P0, P1)[2], frame(R0, R1)[2]
    RH, RR = math.atan2(-nH[0], nH[2]), math.atan2(-nR[0], nR[2])                     # the two ways its walls face
    # wing 0: the great hall. Its front runs away to the left: one row of tall two-light lancets between buttresses
    WING[0], ROT[0] = 0, RH
    bay = 5.6
    hall = owall(P0, P1, 17.0, B + 33, (bay, 40.0, 1.3, 15.0, 0.78), sill=15.0, y0=B - 8, glow=0.55, wash=0.6)
    ogable(hall, B + 33, 19.0)
    eave(hall, B + 33.4, 5.6, 0.22, sides=False)
    sprinkle(hall, B + 1, B + 31, 26)
    L, a, n = hall["L"], hall["a"], hall["n"]
    a2, n2 = a[[0, 2]], n[[0, 2]]
    for k in range(-9, 9):
        u = L / 2 + (k + 0.5) * bay
        if not 0.3 < u < L - 0.3:
            continue
        c = hall["o"] + a * u - n * 0.8
        obox(c + UP * (B + 11), [a, UP, n], (0.5, 19, 0.8), PIER, "belt", "land", meta(wash=0.4))
        spirelet(c[0], c[2], B + 29, 9.0 + 5.0 * (k % 2), 0.8)
    for k in (-4, -1, 2):                                                              # three gabled bays break its eave
        crossgable(hall, L / 2 + k * bay, 6.8, B + 37, 12.0)
    for u in np.arange(6.0, L - 4, 11.2):                                              # dormers on the roof
        c = hall["o"] + a * u + n * 4.2
        obox(c + UP * (B + 39.9), [a, UP, n], (1.0, 1.6, 1.4), STONE, "wall", "land", meta(o=c - a * 1.0 - n * 1.4, a=a, n=n, L=2.0, depth=2.8, y0=B + 38.3, y1=B + 41.5, win=(30.0, 5.0, 0.9, 2.0, 1.0), sill=0.6))
        cone((c[0], B + 45.1, c[2]), 1.7, 3.6, SLATE, "spire", "land", dict(h=3.6))
    Q0 = P1 - n2 * 5.0 + a2 * 3.0                                                      # the transept at its near end, gable to us, one great window in it
    Q1 = Q0 + a2 * 10.5
    tr = owall(Q0, Q1, 15.0, B + 34.5, (30.0, 60.0, 2.6, 21.0, 1.0), sill=15.0, y0=B - 8)
    ogable(tr, B + 34.5, 12.5, "n")
    c = tr["o"] + a * 5.25 + n * 1.0
    spirelet(c[0], c[2], B + 42.5, 16.5, 1.25)
    for u in (-0.2, 10.7):
        c = tr["o"] + a * u
        prism(c[0], c[2], 1.0, B - 8, B + 36, 8, RH, PIER, "belt", meta())
        cone((c[0], B + 49.0, c[2]), 1.35, 13.0, SLATE, "spire", "land", dict(h=13.0))
    T0 = P0 - n2 * 6.5 - a2 * 9.0                                                      # the terrace along the cliff's edge under it
    T1 = P1 - n2 * 6.5 - a2 * 9.0
    owall(T0, T1, 3.0, B + 2.6, (5.0, 30.0, 1.0, 2.4, 0.0), y0=B - 9)
    lamp_line((T0[0], B + 4.0, T0[1]), (T1[0], B + 4.0, T1[1]), 4.2, k=0.5)
    for u in (8, 22, 36):
        c = hall["o"] + a * u - n * 12
        lightat((c[0], B + 6, c[2]), 600)
    # wing 1: the slim towers at its far end and behind its roof, and needles between them
    WING[0] = 1
    rt(156, 11.5, 545, 433, 383, 290)
    pin(170, 5, 440, 425, 408, 288)
    rt(193, 15, 440, 360, 287, 297, n=4, stair=-1)
    pin(214, 6, 390, 356, 331, 298)
    pin(232, 5, 400, 345, 305, 293)
    rt(257, 16.5, 400, 310, 213, 287, n=4, stair=1)
    pin(283, 5, 380, 332, 290, 286)
    pin(301, 5.5, 370, 318, 276, 284)
    x, _ = rt(113, 9, 575, 520, 478, 284)                                              # a last low turret where the terrace ends
    lightat((x, B + 2, 272), 500)
    # wing 2: the eight-sided apse at the corner, the low range beside it, two turrets
    WING[0] = 2
    zb = 250.0
    x, r = rt(460, 37, 640, 348, 250, zb, win=(5.0, 10.5, 1.9, 8.0, 1.0), over=1.0, belt=1.06, sillY=455)
    prism(x, zb, r * 1.07, hy(457, zb) - 2.0, hy(457, zb) + 1.0, 8, RH, TRIM, "belt", meta())
    ring(x, zb, r * 1.15 + 0.3, hy(457, zb) + 1.6, 2.2)
    cyl(1, (x, hy(247, zb), zb), 0.22, 1.6, (0.5, 0.5, 0.55), "belt")
    for i in range(8):                                                                 # a buttress up each of its corners, a pinnacle on each
        ang = RH + (i + 0.5) * math.pi / 4
        px_, pz_ = x + r * 1.10 * math.sin(ang), zb - r * 1.10 * math.cos(ang)
        prism(px_, pz_, 0.7, hy(640, zb), hy(348, zb) + 1.0, 4, ang, PIER, "belt", meta())
        cone((px_, hy(348, zb) + 9.0 + 3.0 * (i % 2), pz_), 0.95, 8.0 + 3.0 * (i % 2), SLATE, "spire", "land", dict(h=8.0 + 3.0 * (i % 2)))
    lightat((x - 4, B - 4, zb - 22), 1100)
    an = owall(xz(326, 254), xz(420, 250), 9.0, hy(455, 252), (4.2, 30.0, 0.9, 3.4, 0.9), sill=3.2, y0=B - 10)
    sprinkle(an, B + 8, hy(455, 252) - 1, 6)
    lamp_line(an["o"] + UP * (hy(455, 252) + 1.4), an["o"] + an["a"] * an["L"] + UP * (hy(455, 252) + 1.4), 4.0, k=0.5)
    rt(373, 14, 470, 350, 285, 259, n=4, stair=-1)
    pin(338, 5, 440, 380, 338, 262)
    rt(417, 7, 470, 347, 293, 258.5)
    lightat((xz(370, 240)[0], B + 2, 240), 700)
    # wing 3: the keep, square and slender, a belfry stage, an eight-sided needle between four pinnacles
    WING[0] = 3
    zk = 270.0
    xk = ref(408, 300, zk)[0]
    rk = 49 * mpp(zk) / 1.33
    y270, y213 = hy(270, zk), hy(213, zk)
    prism(xk, zk, rk, B - 8, y270, 4, RH, STONE, "tower", meta(c=(xk, zk), r=rk, n=4, rot=RH, y0=B + 16, y1=y270 - 3.0, win=(3.4, 9.0, 0.85, 5.0, 0.62)))
    prism(xk, zk, rk * 1.06, y270 - 1.6, y270, 4, RH, TRIM, "belt", meta())
    hb = y213 - y270
    WING[0] = 7                                                                        # its top lights last of all
    prism(xk, zk, rk * 0.94, y270, y213, 4, RH, STONE, "tower", meta(c=(xk, zk), r=rk * 0.94, n=4, rot=RH, y0=y270, y1=y213 - 0.8, win=(30.0, 40.0, 2.4, hb * 0.70, 1.0), sill=hb * 0.12))
    prism(xk, zk, rk * 1.0, y213 - 1.0, y213, 4, RH, TRIM, "belt", meta())
    ring(xk, zk, rk * 1.5, y213 + 0.3, 2.4, 0.32)
    WING[0] = 3
    ring(xk, zk, rk * 1.5, y270 - 1.0, 2.6)
    xs_ = xk - 3 * mpp(zk)
    pyramid(xs_, zk, rk * 1.10, y213, hy(20, zk), 8, RH + math.pi / 8)                # the needle
    cyl(1, (xs_, hy(14, zk), zk), 0.3, 2.2, (0.5, 0.5, 0.55), "belt")
    for i in range(4):                                                                 # a pier up each corner, a tall pinnacle on each
        ang = RH + (i + 0.5) * math.pi / 2
        px_, pz_ = xk + rk * 1.36 * math.sin(ang), zk - rk * 1.36 * math.cos(ang)
        prism(px_, pz_, 1.05, B - 8, y213 + 2.5, 8, RH, PIER, "belt", meta())
        hp = 15.0 + 4.0 * (i % 2)
        cone((px_, y213 + 2.5 + hp, pz_), 1.45, hp, SLATE, "spire", "land", dict(h=hp))
    WING[0] = 7
    for i in range(4):                                                                 # and a gablet in the foot of the spire on each side
        ang = RH + i * math.pi / 2
        px_, pz_ = xk + rk * 0.86 * math.sin(ang), zk - rk * 0.86 * math.cos(ang)
        prism(px_, pz_, 1.0, y213, y213 + 4.2, 4, RH, STONE, "tower", meta(c=(px_, pz_), r=1.0, n=4, rot=RH, y0=y213, y1=y213 + 4.0, win=(1.9, 6.0, 0.8, 2.6, 1.0), sill=0.8))
        cone((px_, y213 + 9.5, pz_), 1.4, 5.3, SLATE, "spire", "land", dict(h=5.3))
    WING[0] = 3
    ROOFS.append((xk, y213, zk))
    lightat((xk - 12, B + 8, zk - 20), 500)
    pin(352, 4.5, 420, 305, 258, 272)
    pin(447, 4.5, 340, 268, 228, 274)
    # wing 4: the spires to the right of it, stepping down, and the gatehouse with its great window
    WING[0], ROT[0] = 4, RR
    mb = owall(xz(455, 286), xz(612, 290), 12.0, hy(352, 290), SL, sill=3.0)           # the body of the house, behind everything
    ogable(mb, hy(352, 290), 9.0)
    sprinkle(mb, B + 6, hy(352, 290) - 2, 12)
    for u in np.arange(3.0, mb["L"], 7.0):
        c = mb["o"] + mb["a"] * u - mb["n"] * 0.4
        spirelet(c[0], c[2], hy(352, 290) - 1.5, 10.0 + 5.0 * (round(u / 7.0) % 2), 0.9)
    rt(502.5, 20, 480, 277, 157, 284, LAN, n=4, stair=1)
    pin(478, 5, 360, 305, 262, 284)
    pin(525, 5.5, 330, 290, 250, 283)
    pin(540, 5, 400, 330, 285, 272)
    pin(633, 6.5, 440, 348, 310, 291)
    rt(556, 19, 520, 383, 277, 259, LAN, over=1.05, stair=-1)
    pin(580, 5, 390, 305, 258, 292)
    rt(603, 23, 470, 323, 215, 294, LAN, n=4, stair=-1)
    gy = hy(470, 255)
    g = owall(xz(520, 254.5), xz(571, 258.5), 9.0, gy, (40.0, 60.0, 6.0, 13.0, 1.0), sill=gy - 14.3 - (YB - 16), y0=YB - 16)
    ogable(g, gy, 7.5, "n")
    for u in (-0.3, g["L"] + 0.3):
        c = g["o"] + g["a"] * u
        prism(c[0], c[2], 0.9, YB - 16, gy + 2.0, 8, RR, PIER, "belt", meta())
        cone((c[0], gy + 12.0, c[2]), 1.25, 10.0, SLATE, "spire", "land", dict(h=10.0))
    lightat((xz(545, 236)[0], B - 6, 236), 900)
    # wing 5: the side that runs back from the corner: a long range with gabled bays, turrets, far needles, the square tower
    WING[0] = 5
    rg_ = owall(R0, R1, 14.0, B + 23, SL, sill=3.0)
    ogable(rg_, B + 23, 11.0)
    sprinkle(rg_, B + 2, B + 21, 16)
    lamp_line(rg_["o"] - rg_["n"] * 0.6 + UP * (B + 4.5), rg_["o"] + rg_["a"] * rg_["L"] - rg_["n"] * 0.6 + UP * (B + 4.5), 4.6, k=0.45)
    for u in np.arange(4.0, rg_["L"] - 2, 8.5):                                        # pinnacles all along its parapet
        c = rg_["o"] + rg_["a"] * u - rg_["n"] * 0.4
        spirelet(c[0], c[2], B + 21.5, 9.0 + 4.0 * (round(u / 8.5) % 2), 0.85)
    for u in (rg_["L"] * 0.36, rg_["L"] * 0.66):
        crossgable(rg_, u, 7.0, B + 27, 9.0, win=(30.0, 60.0, 2.2, 14.0, 1.0), sill=12.0)
    rt(655, 20, 540, 410, 313, 277, LAN, over=1.05, stair=1)
    pin(625, 5, 420, 352, 312, 280)
    pin(683, 5, 480, 425, 388, 300)
    rt(706, 7.5, 500, 467, 420, 332)
    pin(725, 4.5, 500, 440, 400, 338)
    rt(746, 15, 500, 455, 395, 342, n=4)
    pin(783, 5, 492, 475, 440, 334)
    a5, n5 = rg_["a"][[0, 2]], rg_["n"][[0, 2]]
    zs = 322.0
    cs = xz(850, zs)
    hs = 38 * mpp(zs)
    ye, ya = hy(410, zs), hy(260, zs)
    sq = owall(cs - a5 * hs - n5 * hs, cs + a5 * hs - n5 * hs, 2 * hs, ye, (3.4, 8.0, 0.9, 4.4, 0.70), sill=12.0, y0=B - 12)
    sprinkle(sq, B + 2, ye - 6, 8)
    c3 = np.array([cs[0], 0, cs[1]])
    obox(c3 + UP * (ye - 4.2), [rg_["a"], UP, rg_["n"]], (hs + 0.8, 1.2, hs + 0.8), TRIM, "belt", "land")
    eave(dict(o=c3 - rg_["a"] * (hs + 0.8) - rg_["n"] * (hs + 0.8), a=rg_["a"], n=rg_["n"], L=2 * hs + 1.6, depth=2 * hs + 1.6), ye - 2.7, 3.4, 0.32)
    pyramid(cs[0], zs, hs * 0.96, ye, ya, 8, RR + math.pi / 8)
    cyl(1, (cs[0], ya + 1.5, zs), 0.3, 2.0, (0.5, 0.5, 0.55), "belt")
    for sa in (-1, 1):
        for sn in (-1, 1):
            c = c3 + rg_["a"] * hs * sa + rg_["n"] * hs * sn
            prism(c[0], c[2], 1.5, B - 12, ye + 4, 8, RR, STONE, "tower", meta(c=(c[0], c[2]), r=1.5, n=8, rot=RR, y0=ye - 8, y1=ye + 4, win=(2.4, 6.0, 0.7, 2.4, 0.8), sill=7.5))
            cone((c[0], ye + 17.0 + 2.0 * sa, c[2]), 1.9, 13.0 + 2.0 * sa, SLATE, "spire", "land", dict(h=13.0 + 2.0 * sa))
    ROOFS.append((cs[0], ye, zs))
    lightat((cs[0] - 6, B + 4, zs - 26), 900)
    lightat((xz(660, 262)[0], B, 262), 600)
    part = PR[first[0]:]                                                               # all of it but the viaduct stands taller
    stretch(part, TALL)
    PR[first[0]:] = part
    for lst, i0 in ((SPRITES, first[1]), (LIGHTS, first[2])):
        for p in lst[i0:]:
            p[0][1] = YB + (p[0][1] - YB) * TALL
    ROOFS[:] = [(x, YB + (y - YB) * TALL, z) for x, y, z in ROOFS]
    # wing 6: the viaduct, in front of that side, climbing away to the right over the ravine
    WING[0] = 6
    V0, V1 = xz(543, 249), xz(948, 292)
    L, a, n = frame(V0, V1)
    d0, d1 = ref(543, 552, 249)[1] - 1.2, ref(948, 517, 292)[1] - 1.2
    VIA.update(o=np.array([V0[0], 0.0, V0[1]]), a=a, n=n, L=L, d0=d0, sl=(d1 - d0) / L, sp=L / 8.0, wo=6.4, big=4, wbig=12.0)
    oslab(V0 + n[[0, 2]] * 6.0, V1 + n[[0, 2]] * 6.0, -5, d1 + 2, lambda u, y: y > viadeck(u) + 1.2, (0.42, 0.33, 0.24), "viaback")
    oslab(V0, V1, -5, d1 + 2, viacut, STONE, "via")
    o = VIA["o"]
    for u in np.arange(2.0, L - 1, 6.8):
        SPRITES.append((o + a * u - n * 0.4 + UP * (float(viadeck(u)) + 2.4), WARM * 1.3, 6))
    lamp_line(o - n * 0.4 + UP * (d0 + 1.5), o + a * L - n * 0.4 + UP * (d1 + 1.5), 2.2, wing=6, k=0.28)
    for i in range(8):
        u = (i + 0.5) * VIA["sp"]
        if i != VIA["big"]:
            SPRITES.append((o + a * u + n * 3.0 + UP * (float(viadeck(u)) - 17.0), WARM * 2.0, 6))
        p = o + a * u - n * 9.0
        lightat((p[0], float(viadeck(u)) - 34, p[2]), 420)
        if i:                                                                          # a pinnacle on the parapet over every pier
            p = o + a * (i * VIA["sp"]) - n * 0.3
            cone((p[0], float(viadeck(i * VIA["sp"])) + 7.5, p[2]), 0.8, 6.5, SLATE, "spire", "land", dict(h=6.5))
    rt(953, 12, 560, 487, 430, 294, n=4)
    pin(907, 4.5, 520, 503, 480, 288)
    pin(924, 4.5, 518, 499, 474, 290)
    WING[0] = 0


def stretch(prims, k, y0=YB):
    """the same castle, taller: every solid of it drawn out upward from the level of its foot"""
    f = lambda y: y0 + (y - y0) * k
    for i, (kind, a, b, col, tag, grp, m) in enumerate(prims):
        m = dict(m) if m else m
        for key in ("y0", "y1", "y"):
            if m and key in m:
                m[key] = f(m[key])
        for key in ("rh", "h", "sill"):
            if m and key in m:
                m[key] *= k
        if m and "win" in m:
            du, dy, w, h, dens = m["win"]
            m["win"] = (du, dy * k, w, h * k, dens)
        if kind == "box":
            a, b = a * 1.0, b * 1.0
            a[1], b[1] = f(a[1]), f(b[1])
        elif kind == "hull":
            n = a * (1.0, 1.0 / k, 1.0)
            ln = np.linalg.norm(n, axis=1)
            a, b = n / ln[:, None], (b - a[:, 1] * y0 * (1 - 1 / k)) / ln
            m["bc"], m["bb"], m["br"] = m["bc"] * 1.0, m["bb"] * (1.0, k, 1.0), m["br"] * k
            m["bc"][1] = f(m["bc"][1])
        elif kind == "cyl":
            c = a[1] * 1.0
            c[1] = f(c[1])
            a, b = (a[0], c), (b[0], b[1] * k)
        elif kind == "cone":
            a, b = a * 1.0, (b[0], b[1] * k)
            a[1] = f(a[1])
        prims[i] = (kind, a, b, col, tag, grp, m)


def viadeck(u):
    """the roadway of the viaduct, u metres along it"""
    return VIA["d0"] + VIA["sl"] * np.asarray(u, float)


def viabay(u):
    """which arch we are at, how far from its middle, and how wide it is"""
    i = np.floor(u / VIA["sp"])
    return i, np.abs(frac(u / VIA["sp"]) - 0.5) * VIA["sp"], np.where(i == VIA["big"], VIA["wbig"], VIA["wo"])


def viacut(u, y):
    """the holes in it: tall pointed arches under the deck, one of them wide; and nothing above the parapet"""
    i, uu, wo = viabay(u)
    d = viadeck(u)
    return ((uu < wo / 2) & (y < d - 12.5 + 7.5 * (1 - (uu / (wo / 2)) ** 1.7))) | (y > d + 1.2)


def land():
    """the crag under the castle: not a table but a mound, rising from the shore in rounded shoulders one behind
    another, falling away to the lower left, and on the right running down into the ravine the viaduct strides
    across on its tall piers; broken rock all over it; low snowy banks along the water, and pines"""
    B = YB
    X = lambda Xr, z: ref(Xr, 600, z)[0]
    _, _, nh = frame(xz(150, 288), xz(322, 260))                                       # the plateau, cut to the castle's plan: one cliff under the
    _, _, nr = frame(xz(572, 263), xz(800, 312))                                       # hall's front, one under the side that runs back
    ph, pr_ = xz(322, 260), xz(572, 263)
    ah = np.array([nh[2], 0, -nh[0]])                                                  # the way the hall runs, toward us
    pl = xz(92, 288)
    crag((0, B - 40, 312), (136, 40, 54), 1, 14, flat=0.5, extra=[(-nh + UP * 0.28, np.array([ph[0], B, ph[1]]) - nh * 10.5),
                                                                 (-nr + UP * 0.28, np.array([pr_[0], B, pr_[1]]) - nr * 3.0),
                                                                 (-ah + UP * 0.55, np.array([pl[0], B, pl[1]]))])
    for i, (cx, top, cz, rx, ry, rz) in enumerate((                                    # the shoulders of the mound: where the top of each is, and how far it reaches
            (-80, B, 290, 78, 76, 62), (-50, B, 268, 50, 74, 62), (-34, B + 9, 245, 15, 44, 13), (-8, B - 2, 248, 40, 70, 52),
            (28, B - 12, 241, 42, 62, 40), (-72, B - 20, 234, 50, 56, 40), (-12, B - 30, 222, 44, 46, 32), (-122, B - 30, 252, 42, 44, 42),
            (40, B - 44, 218, 36, 30, 26), (-150, B - 46, 232, 36, 30, 34), (88, 25, 236, 56, 33, 30), (152, B - 8, 262, 42, 66, 44),
            (-100, B - 8, 262, 26, 40, 22), (-30, B - 14, 232, 20, 34, 18), (10, B - 22, 228, 18, 30, 16), (-64, B - 34, 214, 26, 30, 18))):
        lump((cx, top - ry, cz), (rx, ry, rz), 200 + i, 26)
    crag((X(552, 258), B - 60, 260), (15, 46, 12), 12, flat=0.3)                       # the rock the gatehouse stands on
    crag((X(700, 250), 0, 250), (50, 16, 16), 4, flat=0.8)                             # the floor of the ravine
    crag((X(1040, 296), B - 36, 300), (40, 40, 30), 10, flat=0.45)                     # the far crag
    rng = np.random.default_rng(31)
    for i in range(110):                                                               # outcrops here and there, most of each sunk in the slope
        x, zz = rng.uniform(-180, 185), rng.uniform(198, 262)
        g = ground(x, zz)
        r = rng.uniform(4.5, 10.5)
        if g < 4 or g > B + 2 or (60 < x < 120 and zz > 245) or i % 5 > 1:
            continue
        lump((x, g - r * rng.uniform(0.45, 0.75), zz), (r * rng.uniform(1.0, 1.7), r * rng.uniform(0.7, 1.0), r * rng.uniform(0.7, 1.1)), 400 + i, 11, 0.78)
    ell((-82, -6, 132), (48, 11, 30), (0.5, 0.55, 0.66), "bank")                       # the near banks
    ell((88, -7, 138), (48, 11, 26), (0.5, 0.55, 0.66), "bank")
    ell((-74, -4, 98), (30, 6.5, 14), (0.5, 0.55, 0.66), "bank")                       # and a spit of each reaching out toward us
    ell((84, -4, 112), (26, 6.0, 12), (0.5, 0.55, 0.66), "bank")
    ell((-190, -10, 200), (90, 22, 60), SNOW, "bank")
    ell((190, -8, 190), (80, 30, 50), SNOW, "bank")
    box((-50, 0, 420), (50, 0.5, 421), SNOW, "bank")
    for i in range(22):                                                                # drifts along the shore, so the waterline is never straight
        x, zz = rng.uniform(-200, 200), rng.uniform(150, 204)
        ell((x, -1.2, zz), (rng.uniform(9, 24), rng.uniform(2.2, 5.5), rng.uniform(5, 11)), (0.55, 0.60, 0.72), "bank")
    rng = np.random.default_rng(5)
    spots = [(rng.uniform(-128, -38), rng.uniform(108, 154), rng.uniform(19, 35)) for _ in range(34)]
    spots += [(rng.uniform(44, 134), rng.uniform(116, 160), rng.uniform(19, 35)) for _ in range(32)]
    spots += [(rng.uniform(-100, -48), rng.uniform(88, 106), rng.uniform(14, 24)) for _ in range(7)]
    spots += [(rng.uniform(62, 106), rng.uniform(103, 118), rng.uniform(14, 22)) for _ in range(6)]
    spots += [(rng.uniform(-70, 40), rng.uniform(200, 258), rng.uniform(8, 14)) for _ in range(22)]              # a few on the face
    spots += [(rng.uniform(-185, -95), rng.uniform(214, 276), rng.uniform(10, 17)) for _ in range(34)]           # climbing the slope on the left
    spots += [(rng.uniform(30, 125), rng.uniform(214, 246), rng.uniform(9, 16)) for _ in range(26)]              # in the ravine, before the piers
    spots += [(rng.uniform(128, 190), rng.uniform(222, 290), rng.uniform(10, 18)) for _ in range(30)]            # on the far crag
    spots += [(rng.uniform(-240, -120), rng.uniform(160, 240), rng.uniform(14, 24)) for _ in range(20)]
    spots += [(rng.uniform(140, 240), rng.uniform(150, 215), rng.uniform(14, 24)) for _ in range(16)]
    spots += [(rng.uniform(-200, 200), rng.uniform(160, 200), rng.uniform(7, 12)) for _ in range(26)]            # small ones on the drifts at the water's edge
    for x, z, h in spots:
        g = ground(x, z)
        if 0.3 < g < B - 3 or (g >= B - 3 and (x < X(60, z) or x > X(900, z))):
            pine((x, g - 0.5, z), h, h * 0.21)
    for x, z, h in ((-34, 244, 11), (-40, 242, 8), (-28, 241, 9), (-20, 236, 7), (-62, 250, 8), (2, 236, 8), (-112, 272, 8)):      # a few on the knob at the walls' feet
        pine((x, ground(x, z) - 0.5, z), h, h * 0.22)


def build():
    global PR
    PR = []
    boat()
    b, PR = PR, []
    land()
    castle()
    w, PR = PR, []
    SKYL[:] = sky_lanterns()
    return b, w


def windows(u, y, q, lit, sill=3.0):
    """the windows of one wall, by the metre: pointed, in rows; each has its own moment in the order of the wings.
    Returns: is glass, is lit, a number of its own, the warm spill on the stone around it, where we are in it, how
    brightly it is lit, and whether it ever is"""
    du, dy, w, h, dens = q["win"]
    y0 = q["y0"] + q.get("sill", sill)
    ci, ri = np.floor(u / du), np.floor((y - y0) / dy)
    a, b = (frac(u / du) - 0.5) * du, (y - y0) - ri * dy
    arch = np.clip((h - b) / (1.1 * w), 0, 1) ** 0.6
    rows = max(math.floor((q["y1"] - y0 - h) / dy) + 1, 1)
    inside = (b > 0) & (b < h) & (np.abs(a) < w / 2 * arch) & (ri >= 0) & (ri < rows)
    hh = hash01(ci * 1.7 + ri * 5.3 + q["seed"] * 7.13)
    h3 = hash01(hh * 91.7 + 3.0)
    clu = vnoise(ci * 0.33 + q["seed"] * 3.7, ri * 0.50 + q["seed"] * 1.9) + 0.30 * (hash01(hh * 57.3 + 1.0) - 0.5)      # they are lit in clusters, dark wall between
    can = (h3 < 0.97) & (hh < dens) & ((du > 20) | (clu > 0.41))                       # the ones that ever light
    own = 0.45 * hash01(q["seed"] * 3.3) + 0.30 * np.clip(ri / rows, 0, 1) + 0.25 * hash01(np.floor(ci / 3.0) * 9.1 + q["seed"])
    thr = turn(q["wing"], own)                                                         # a tower lights together, from the ground up; a long wall three windows at a time
    glow = np.where(hash01(hh * 13.7 + 0.5) < 0.06, 1.0, (thr < lit) * fade(thr, h3)) * can      # and a few are lit before the music begins
    on = glow > 0
    dist_ = np.maximum(np.maximum(np.abs(a) - w / 2, 0), np.maximum(np.maximum(-b, b - h), 0))
    spill = np.exp(-dist_ / (0.6 + 0.32 * w)) * glow * (ri >= 0) * (ri < rows)
    return inside & (hh < dens), on, hh, spill, a, b, glow, can


def rockh(x, y, z):
    """the relief of the cliff, in metres out of the face: beds of rock lying nearly level, split by cracks running down them"""
    w = vnoise(x / 23.0 + 1.0, z / 23.0 + y / 31.0)
    bed = smooth(0.10, 0.75, tri((y + 22.0 * w + 0.30 * x + 5.0 * vnoise(x / 9.0, z / 9.0 + 4.0)) / 13.0))
    crack = smooth(0.0, 0.13, np.abs(vnoise((x + 0.8 * z) / 6.5 + 2.0 * w, y / 30.0 + 3.0) - 0.5))
    return 1.0 * bed + 2.0 * crack + 1.0 * vnoise((x + z) / 3.4, y / 3.0) + 3.2 * vnoise(x / 13.0 + 7.0, y / 12.0 + z / 13.0)


COUNT = [0, 0]
SPILL = [0.40, 0.30, 0.55, 0.40]              # the lamps' light on: rock and snow below, the stone round a window, the walls, the roofs
COLREF = 0.06                              # how bright the brightest column over the lake is when every window is lit
GOLD = np.array([(1.0, 0.40, 0.08), (1.0, 0.46, 0.11), (1.0, 0.52, 0.15), (1.0, 0.34, 0.05), (1.0, 0.43, 0.09)])


def paint_land(P, N, ID, prims, lit):
    """stone, slate and snow; rock and drifts; pines with snow on every tier; and all the windows"""
    A = np.array([p[3] for p in prims])[ID]
    TAG = np.array([p[4] for p in prims], dtype=object)[ID]
    EM, SP = np.zeros_like(A), np.zeros(len(A))
    COUNT[:2] = 0, 0
    x, y, z = P.T
    m = TAG == "rock"
    if m.any():
        xm, ym, zm, Nm = x[m], y[m], z[m], N[m]
        soft = np.array([bool((p[6] or {}).get("soft")) for p in prims])[ID[m]]         # the shoulders of the mound are round under their facets:
        cen = np.array([p[6]["bc"] if p[4] == "rock" else np.zeros(3) for p in prims])[ID[m]]      # one slope, not a heap of cut stones
        rad = np.array([p[6]["bb"] if p[4] == "rock" else np.ones(3) for p in prims])[ID[m]]
        Ne = (P[m] - cen) / rad ** 2
        Ne = 0.30 * Nm + 0.70 * Ne / np.linalg.norm(Ne, axis=1, keepdims=True)
        Nm = np.where(soft[:, None], Ne / np.linalg.norm(Ne, axis=1, keepdims=True), Nm)
        h0, e = rockh(xm, ym, zm), 0.6
        G = np.stack([rockh(xm + e, ym, zm) - h0, rockh(xm, ym + e, zm) - h0, rockh(xm, ym, zm + e) - h0], 1) / e
        G -= (G * Nm).sum(1, keepdims=True) * Nm
        Nr = Nm - 1.9 * G                                                             # the face as the relief turns it
        Nr /= np.linalg.norm(Nr, axis=1, keepdims=True)
        n = vnoise(xm / 6.0, zm / 6.0 + ym / 4.0) * 0.6 + vnoise(xm / 1.7 + 5, ym / 1.1 + zm / 2.2) * 0.4
        big = vnoise(xm / 21.0 + 3.0, zm / 21.0 + ym / 17.0)
        lie = 0.62 * Nm[:, 1] + 0.38 * Nr[:, 1]                                        # how level the slope is, the small relief counting for less
        chute = smooth(0.50, 0.66, vnoise((xm + 0.7 * zm) / 4.2 + 2.0 * big, ym / 30.0))                         # gullies that hold snow all the way down a face
        sn = (lie + (n - 0.5) * 0.22 + (big - 0.5) * 0.55 + 0.30 * chute > 0.30) & (Nm[:, 1] > -0.1)             # snow lies in wide sheets, wherever it can
        deepk = smooth(-0.9, 0.6, h0 - 2.9)                                            # cracks and the undersides of the beds stay black
        c = np.array([0.135, 0.125, 0.145]) * (0.45 + 0.9 * vnoise(xm / 5.0 + zm / 7.0, ym / 1.6) + 0.4 * vnoise(xm / 1.3 + zm / 1.7, ym / 6.0))[:, None]
        c *= (0.50 + 1.0 * vnoise((xm + 0.7 * zm) / 1.5, ym / 16.0))[:, None]                                    # bare rock is streaked, down the fall of it
        c *= (0.25 + 0.75 * deepk)[:, None] * (0.55 + 0.45 * np.clip(Nr[:, 1] + 0.6, 0, 1))[:, None]
        c[sn] = np.array(SNOW) * (0.80 + 0.20 * n[sn, None])
        A[m] = c * (0.45 + 0.55 * smooth(2.0, 30.0, ym))[:, None] * np.where(sn, 0.74, 0.74)[:, None]              # the foot of it is lost in the dark and the mist
        N[m] = Nr
    m = TAG == "bank"
    A[m] *= ((0.82 + 0.18 * vnoise(x[m] / 5.0, z[m] / 5.0)) * (0.45 + 0.55 * smooth(1.0, 12.0, y[m])))[:, None]
    m = TAG == "pine"
    if m.any():
        hs = np.array([(p[6] or {}).get("h", 1.0) if p[4] == "pine" else 1.0 for p in prims])[ID[m]]
        ap = np.array([p[1][1] if p[4] == "pine" else 0.0 for p in prims])[ID[m]]
        v = (ap - y[m]) / hs
        sn = (vnoise(x[m] * 0.9 + z[m] * 0.7, y[m] * 1.3) * 0.5 + 0.5 * hash01(np.floor(x[m] * 1.5) + np.floor(y[m] * 2.0) * 7.0) + 0.35 * (1 - v)
              - 0.25 * (N[m] @ LM < 0)) > 0.62
        c = A[m] * (0.6 + 0.8 * vnoise(x[m] * 1.1, y[m] * 1.7))[:, None]
        c[sn] = (0.62, 0.70, 0.86)
        A[m] = c
    m = (TAG == "spire") | (TAG == "roof") | (TAG == "dome")
    if m.any():
        n = vnoise(x[m] / 2.2 + z[m] / 3.0, y[m] / 2.6) * 0.65 + 0.35 * vnoise(x[m] / 0.7, y[m] / 0.9 + z[m])
        base = np.array([p[1][1] - p[2][1] if p[0] == "cone" else (p[6] or {}).get("y", 0.0) for p in prims])[ID[m]]
        hgt = np.array([p[2][1] if p[0] == "cone" else (p[6] or {}).get("rh", 1.0) for p in prims])[ID[m]]
        vv = (y[m] - base) / hgt
        k = smooth(0.50, 0.74, n + 0.50 * (N[m] @ LM) - 0.22 * (TAG[m] == "spire") - 0.25 * vv) * np.where(TAG[m] == "spire", 0.50, 0.55)
        k = np.maximum(k, 0.85 * smooth(0.10 + 0.08 * n, 0.03, vv) * (N[m, 1] > 0))                      # a roll of snow along every eave
        c = np.array(SLATE) * (0.70 + 0.6 * hash01(np.floor(y[m] / 0.9) * 3.0 + np.floor((x[m] + z[m]) / 1.1)))[:, None]
        A[m] = mix(c, np.array([0.46, 0.53, 0.68]), k[:, None])
    for k in np.unique(ID[(TAG == "roof")]):                                           # gable ends are wall, not roof
        q, mm = prims[k][6], ID == k
        if q["ridge"] == "p":
            continue
        end = np.abs(N[mm] @ (q["a"] if q["ridge"] == "a" else q["n"])) > 0.7
        i = np.flatnonzero(mm)[end]
        A[i] = np.array(STONE) * (0.85 + 0.25 * hash01(np.floor(y[i] / 1.0) * 17 + np.floor((x[i] + z[i]) / 1.6)))[:, None]
        if q["ridge"] == "n":                                                          # and a lancet in each
            a, b = np.abs((P[i] - q["c"]) @ q["a"]), y[i] - q["y"] - 0.5
            hh = q["rh"] * 0.42
            win = (b > 0) & (b < hh) & (a < 0.75 * np.clip((hh - b) / 1.4, 0, 1) ** 0.6)
            on = float(turn(q["wing"], 0.55) < lit) * float(fade(turn(q["wing"], 0.55), 0.5))
            A[i[win]] = (0.02, 0.03, 0.05)
            if on:
                EM[i[win]] = GOLD[q["seed"] % 5] * 1.8 * on
    for k in np.unique(ID[(TAG == "tower") | (TAG == "wall")]):
        q, mm = prims[k][6], ID == k
        i = np.flatnonzero(mm)
        xi, yi, zi = x[i], y[i], z[i]
        okf = True
        if TAG[i[0]] == "tower" and "n" in q:                                          # flat sides: so many windows to a side, centred on it
            sa = 2 * math.pi / q["n"]
            kf = np.round((np.arctan2(N[i, 0], -N[i, 2]) - q["rot"]) / sa)
            ak = q["rot"] + kf * sa
            along = (xi - q["c"][0]) * np.cos(ak) + (zi - q["c"][1]) * np.sin(ak)
            du = q["win"][0]
            ncol = max(int((2 * q["r"] * math.tan(sa / 2) - 0.6) / du), 1)
            u = along + ncol * du / 2 + (kf % q["n"]) * 64 * du
            uw = along
            okf = np.abs(along) < ncol * du / 2
        elif TAG[i[0]] == "tower":
            ncol = max(round(2 * math.pi * q["r"] / q["win"][0]), 4)
            u = np.arctan2(xi - q["c"][0], -(zi - q["c"][1])) / (2 * math.pi) * ncol * q["win"][0] + q["win"][0] * 0.5 * (q["seed"] % 2)
        else:
            rel = P[i] - q["o"]
            front = np.abs(N[i] @ q["n"]) > 0.5
            uw = rel @ q["a"] - q["L"] / 2
            u = np.where(front, uw, rel @ q["n"] - q["depth"] / 2) + q["win"][0] / 2
        c = np.array(STONE) * (0.78 + 0.40 * hash01(np.floor(u / 1.7 + 0.5 * np.floor(yi / 1.1)) + np.floor(yi / 1.1) * 17.0))[:, None]
        c *= (0.80 + 0.20 * smooth(q["y0"], q["y0"] + 25, yi))[:, None]
        win, on, hh, spill, a, b, glow, can = windows(u, yi, q, lit)
        top = N[i, 1] > 0.5
        win &= ~top & okf
        COUNT[0] += len(np.unique(hh[win & can]))                                      # windows in sight, and how many of them are lit
        COUNT[1] += len(np.unique(hh[win & (glow > 0.5)]))
        spill = spill * okf
        c[win] = (0.015, 0.025, 0.05)
        e = np.zeros_like(c)
        big = q["win"][2] > 1.2
        bars = (np.abs(a) < 0.16) | (frac(b / 3.2) < 0.09) if big else np.zeros(len(a), bool)
        g = win & on & ~bars
        e[g] = GOLD[(hh[g] * 97).astype(int) % 5] * ((0.50 + 0.75 * hash01(hh[g] * 31.0)) * (0.62 + 0.55 * np.clip(1 - b[g] / q["win"][3], 0, 1)))[:, None] * (1.05 if big else 0.85)
        e[g] *= q.get("glow", 1.0) * glow[g, None] * NOW["swell"]
        spill = spill * q.get("glow", 1.0)
        core = np.exp(-(a[g] / (0.26 * q["win"][2])) ** 2)[:, None]                     # amber glass, and only up its middle the yellow of the flame
        e[g] = mix(e[g], HOT * e[g].max(1, keepdims=True), core) * (1 + 0.7 * core)
        if "rose" in q:                                                                # the rose window: a wheel of light
            rx, ry, rr = q["rose"]
            dx, dy = uw - rx, yi - ry
            rad, ang = np.hypot(dx, dy), np.arctan2(dy, dx)
            wheel = (rad < rr) & ~top & front
            lead = (np.abs(frac(ang / (2 * math.pi) * 8) - 0.5) > 0.40) & (rad > rr * 0.30) | (np.abs(rad - rr * 0.30) < 0.25) | (rad > rr - 0.3)
            on_r = turn(q["wing"], 0.5) < lit
            c[wheel] = (0.02, 0.03, 0.05)
            if on_r:
                e[wheel & ~lead] = HOT * 2.2
                spill = np.maximum(spill, np.exp(-np.maximum(rad - rr, 0) / 3.0) * ~wheel)
            for sx in (-3.2, 3.2):                                                     # two lancets under it
                a2, b2 = np.abs(uw - rx - sx), yi - (ry - rr - 13.5)
                lw = (b2 > 0) & (b2 < 11.0) & (a2 < 1.0 * np.clip((11.0 - b2) / 2.0, 0, 1) ** 0.6) & front
                c[lw] = (0.02, 0.03, 0.05)
                if on_r:
                    e[lw & (a2 > 0.12)] = GOLD[1] * 2.2
                    spill = np.maximum(spill, np.exp(-np.maximum(a2 - 1.0, 0) / 1.8) * (b2 > -2) * (b2 < 13) * ~lw)
        c[top] = np.array(SNOW) * 0.9
        A[i], EM[i], SP[i] = c, e, spill * ~top
    m = TAG == "belt"
    A[m & (N[:, 1] > 0.5)] = np.array(SNOW) * 0.9
    for tag in ("via", "viaback"):
        m = TAG == tag
        if not m.any():
            continue
        on = smooth(turn(6), turn(6, 0.35), lit) * NOW["dim"]                          # the arches glow at the very first note
        ua = (P[m] - VIA["o"]) @ VIA["a"]
        bay, u, wo = viabay(ua)
        dk = viadeck(ua)
        A[m] *= (0.78 + 0.40 * hash01(np.floor(ua / 1.8 + 0.5 * np.floor(y[m] / 1.2)) + np.floor(y[m] / 1.2) * 17.0))[:, None]
        if tag == "via":
            SP[m] = on * np.exp(-np.maximum(u - wo / 2, 0) / 0.8) * smooth(-1, -11, y[m] - dk) * smooth(-90, -40, y[m] - dk) * 0.20
            A[np.flatnonzero(m)[y[m] > dk + 0.5]] = np.array(SNOW) * 0.9
            band = (frac((y[m] - dk) / 1.0) < 0.25) & (y[m] - dk > -4.5) & (y[m] - dk < -0.2)      # the corbels under the parapet
            A[np.flatnonzero(m)[band]] *= 0.6
        else:                                                                          # inside the arches: lamplit stone
            SP[m] = on * (1.5 + 6.5 * np.exp(-((y[m] - dk + 22) / 24.0) ** 2)) * (0.45 + 0.55 * smooth(3.2, 1.0, u))
            A[m] *= 0.3
            thru = np.flatnonzero(m)[bay == VIA["big"]]                                # the wide arch: night and mist beyond it
            SP[thru] = 0
            A[thru] = 0
            EM[thru] = np.array([0.016, 0.027, 0.060]) * (0.5 + 1.1 * smooth(0.0, 70.0, y[thru]))[:, None]
    return A, EM, SP, TAG


MOON = CF * FOC + CR * (RX0 + 181 * RSX - W / 2) + CU * (H / 2 - 131 * RS)
MOON /= np.linalg.norm(MOON)
MOONR = 0.034


def azel(X, Y):
    """the way a pixel of the painting looks: round the horizon, and up"""
    D = CF * FOC + CR * (RX0 + X * RSX - W / 2) + CU * (H / 2 - Y * RS)
    D /= np.linalg.norm(D)
    return math.atan2(D[0], D[2]), math.asin(D[1])


RIDGE = np.array([azel(X, Y) for X, Y in ((-400, 330), (-190, 392), (-100, 425), (-30, 468), (0, 486), (26, 463), (51, 446), (77, 440), (128, 436),
                                          (160, 446), (210, 480), (300, 520), (500, 525), (640, 505), (672, 452), (700, 414), (732, 396), (762, 425), (795, 442), (830, 436),
                                          (860, 395), (880, 370), (922, 346), (952, 316), (972, 380), (1000, 345), (1024, 318), (1100, 280), (1210, 250),
                                          (1400, 235))])


def ridgef(a):
    """the line of the mountains round the lake: high on both sides, higher on the right, low behind the castle"""
    return np.interp(a, RIDGE[:, 0], RIDGE[:, 1]) + 0.006 * tri(a * 9.0) + 0.004 * tri(a * 31.0 + 0.3) - 0.004


SKYC = [np.array([0.0008, 0.0092, 0.026]), np.array([0.0001, 0.0025, 0.0085]), np.array([0.0010, 0.0075, 0.018])]      # low sky, high sky, cloud


def sky(D, px, py):
    """a deep dark blue night: a pale full moon up on the left with thin cloud round it, stars, and mountains under
    snow closing the lake in on both sides"""
    el, az = np.arcsin(np.clip(D[:, 1], -1, 1)), np.arctan2(D[:, 0], D[:, 2])
    c = mix(SKYC[0], SKYC[1], np.clip(el / 0.55, 0, 1)[:, None] ** 0.7)
    ang = np.arccos(np.clip(D @ MOON, -1, 1))
    cl = 0.55 * vnoise(az * 3.2 + 3, el * 9.0) + 0.30 * vnoise(az * 8 + 7, el * 22.0) + 0.15 * vnoise(az * 21, el * 50.0)
    cloud = smooth(0.46, 0.80, cl + 0.20 * smooth(0.1, -0.5, az)) * smooth(0.10, 0.30, el)
    cell = np.floor(px) + np.floor(py) * 311.0
    star = (hash01(cell) > 0.984) * (1 - cloud) * (el > 0.04)
    c += star[:, None] * (0.10 + 1.6 * hash01(cell * 3.3) ** 4)[:, None] * np.array([0.66, 0.84, 1.0])
    c += cloud[:, None] * (SKYC[2] + np.array([0.030, 0.066, 0.12]) * np.exp(-ang / 0.22)[:, None])
    c += np.exp(-ang / 0.065)[:, None] * np.array([0.30, 0.40, 0.62]) * 0.15 + np.exp(-ang / 0.26)[:, None] * np.array([0.06, 0.11, 0.24]) * 0.04
    disk = smooth(MOONR * 1.06, MOONR * 0.90, ang)[:, None]
    mare = vnoise(az * 55 + 2, el * 55) * 0.6 + vnoise(az * 130, el * 130) * 0.4
    c = c * (1 - disk) + disk * np.array([0.33, 0.35, 0.35]) * (0.36 + 0.64 * smooth(0.30, 0.62, mare))[:, None]
    ridge = ridgef(az)
    m = el < ridge
    az2 = az + (ridge - el) * 0.25
    litf = smooth(-0.006, 0.006, ridgef(az2 - 0.012) - ridgef(az2 + 0.012))            # the faces that look at the moon
    hgt = ridge - el
    n1 = vnoise((az + el * 0.7) * 85.0, (el - az * 0.35) * 30.0)                      # gullies running down the faces
    n2 = vnoise(az * 170.0 + 3.0, el * 330.0)
    n3 = vnoise((az - el * 0.5) * 30.0 + 7.0, (el + az * 0.3) * 60.0)
    bare = smooth(0.50, 0.70, n1 * 0.55 + n2 * 0.25 + n3 * 0.30 + 0.16 * smooth(0.0, 0.16, hgt) - 0.10 * litf)
    snowc = mix(np.array([0.020, 0.032, 0.072]), np.array([0.075, 0.105, 0.19]), (litf * (0.45 + 0.55 * n3) * (0.7 + 0.3 * n2))[:, None])
    rock = mix(snowc, np.array([0.006, 0.010, 0.028]), (bare * 0.9)[:, None])
    c[m] = rock[m]
    return c


def fog(col, y, T, x, lit, far=0.5):
    """mist lying on the lake: thick near the water and far away, thin up the cliff"""
    dens = np.exp(-np.maximum(y, 0) / (4.5 + 8.0 * vnoise(x * 0.018, 3.0))) * (0.50 + 1.0 * vnoise(x * 0.022 + 4.0, y * 0.07)) * smooth(30, 190, T)
    k = np.clip(dens * 1.0 + (1 - np.exp(-T / 2600.0)) * far, 0, 0.90)[:, None]
    return col * (1 - k) + mistcol(x, lit, y) * k


MISTW = 0.150                              # how much of the castle's light the mist under it holds


def mistcol(x, lit, y=0.0):
    """cool blue mist; under the castle it holds the windows' light, orange-gold, fading out to either side and upward"""
    w = np.exp(-((np.asarray(x) + 15) / 105.0) ** 2) * np.exp(-np.maximum(np.asarray(y, float), 0) / 60.0)
    return np.array([0.034, 0.052, 0.104]) + np.array([1.0, 0.50, 0.15]) * MISTW * lit * w[..., None]


class Land:
    def __init__(self, prims, ss=SS):
        self.prims, self.ss = prims, ss
        self.D = grid(0, HB, ss)
        ys, xs = np.mgrid[0:HB * ss, 0:W * ss]
        self.px, self.py = (xs.ravel() / ss), (ys.ravel() / ss)

    def render(self, E, lit):
        """the picture above the waterline from where the eye is now: colour, how much of each pixel is water, depth"""
        pr = self.prims
        T, P, N, ID = cast(pr, E, self.D, 0, self.ss)
        D = self.D.reshape(-1, 3)
        glowing = lit * NOW["dim"]                                                     # for the mist, which holds the light
        col = np.zeros_like(D)
        tw = np.where(D[:, 1] < 0, -E[1] / np.minimum(D[:, 1], -1e-6), INF)
        waterm = tw < T
        skym = (ID < 0) & ~waterm
        col[skym] = fog(sky(D[skym], self.px[skym], self.py[skym]), D[skym, 1] * 700.0, np.full(skym.sum(), 300.0), D[skym, 0] * 700, glowing, far=0.0)
        g = (ID >= 0) & ~waterm
        Pg, Ng = P[g], N[g]
        A, EM, SP, TAG = paint_land(Pg, Ng, ID[g], pr, lit)
        Eg = AMB * (0.55 + 0.45 * Ng[:, 1:2]) + MOONC * 0.34 * np.clip(Ng @ LM * 0.85 + 0.15, 0, 1)[:, None]
        natural = ~np.isin(TAG, ("tower", "wall", "via", "viaback"))
        for S, k, wing in LIGHTS:                                                      # the windows' light on the snow below them
            lv = float(smooth(turn(wing), turn(wing, 1.0), lit)) * NOW["dim"]
            if lv <= 0:
                continue
            Lv = S - Pg
            d2 = (Lv * Lv).sum(1)
            Eg += (np.clip((Ng * Lv).sum(1) / np.sqrt(d2) * 0.6 + 0.4, 0, 1) / (120.0 + d2) * k * SPILL[0] * lv * natural)[:, None] * WARM
        Eg *= np.where(np.isin(TAG, ("roof", "spire")), 2.1, 1.0)[:, None]               # slate and snow shine in the moon
        Eg += SP[:, None] * WARM * SPILL[1]
        built = np.isin(TAG, ("tower", "wall", "belt", "via")) + SPILL[3] * np.isin(TAG, ("roof", "spire"))       # its own lamps wash the stone, strongest low down
        wg = np.array([(p[6] or {}).get("wing", 3) for p in pr])[ID[g]]
        built = built * np.array([(p[6] or {}).get("wash", 1.0) for p in pr])[ID[g]]
        lv = smooth(turn(wg), turn(wg, 1.0), lit) * NOW["dim"]
        built = built * np.where(TAG == "belt", 2.0, 1.0)                              # and the pale trim catches them: gold edges on brown stone
        Eg += (built * lv * SPILL[2] * (0.007 + 0.024 * np.exp(-np.maximum(Pg[:, 1] - YB, 0) / 22.0)) * (0.6 + 0.4 * np.clip(-Ng[:, 2], 0, 1)))[:, None] * WARM
        c = A * Eg + EM
        col[g] = fog(c, Pg[:, 1], T[g], Pg[:, 0], glowing)
        sh = (HB, self.ss, W, self.ss)
        em = np.zeros_like(col)
        em[g] = EM * (1 - np.clip(np.exp(-np.maximum(Pg[:, 1], 0) / 7.5), 0, 0.9))[:, None]
        return (col.reshape(sh + (3,)).mean((1, 3)), waterm.reshape(sh).mean((1, 3)), np.where(waterm, INF, T).reshape(sh).min((1, 3)),
                em.reshape(sh + (3,)).mean((1, 3)))


def silhouette(t=TREF, ss=1):
    """everything that is not sky, above the far shore: for measuring our skyline against the painting's"""
    world = stage()[2]
    D = grid(0, int(HZ) + 2, ss)
    Dr = D.reshape(-1, 3)
    ID = cast(world, np.array([0.0, EYEH, 0.6 * t]), D, 0, ss)[3]
    m = (ID >= 0) | (np.arcsin(np.clip(Dr[:, 1], -1, 1)) < ridgef(np.arctan2(Dr[:, 0], Dr[:, 2])))
    return m.reshape(int(HZ) + 2, ss, W, ss).mean((1, 3)) > 0.5


# ---------------------------------------------------------------- drawing small things on the picture
def dab(img, x, y, col, ok):
    """add light at fractional pixel places, shared between the four pixels around each"""
    h, w = img.shape[:2]
    x, y = x - 0.5, y - 0.5
    xi, yi = np.floor(x).astype(int), np.floor(y).astype(int)
    fx, fy = x - xi, y - yi
    for dx, dy, wt in ((0, 0, (1 - fx) * (1 - fy)), (1, 0, fx * (1 - fy)), (0, 1, (1 - fx) * fy), (1, 1, fx * fy)):
        xx, yy = xi + dx, yi + dy
        k = ok & (xx >= 0) & (xx < w) & (yy >= 0) & (yy < h)
        np.add.at(img, (yy[k], xx[k]), col[k] * wt[k, None])


def blur(a, r):
    """a soft blur: three passes of a box, each way"""
    a = a.astype(np.float64)
    k = max(int(round(r * 1.1)), 1)
    for ax in (0, 1):
        n = a.shape[ax]
        for _ in range(3):
            c = np.cumsum(np.concatenate([np.repeat(a.take([0], ax), k + 1, ax), a, np.repeat(a.take([n - 1], ax), k, ax)], ax), ax)
            a = (c.take(np.arange(2 * k + 1, n + 2 * k + 1), ax) - c.take(np.arange(0, n), ax)) / (2 * k + 1)
    return a


def glowat(img, x, y, col, s):
    ys, xs = np.mgrid[0:img.shape[0], 0:img.shape[1]]
    r2 = (xs + 0.5 - x) ** 2 + (ys + 0.5 - y) ** 2
    img += np.exp(-r2 / (2 * s * s))[..., None] * col


def bulbs(top, topT, E, lit):
    """the rows of lamps along the terrace and the viaduct: points of light, each with a little halo"""
    P = np.array([s[0] for s in SPRITES])
    C = np.array([s[1] for s in SPRITES])
    wing = np.array([s[2] for s in SPRITES])
    i = np.arange(len(P))
    thr = turn(wing, 0.6 * hash01(np.floor(i / 5.0) * 3.1) + 0.4 * hash01(i * 1.37))   # a few lamps together
    lv = np.where(hash01(i * 7.31) < 0.05, 1.0, (thr < lit) * fade(thr, hash01(i * 1.37)))
    x, y, d, ok = project(P, E)
    ok &= (x > 0) & (x < W) & (y > 0) & (y < HB) & (lv > 0)
    ok &= d < topT[np.clip(y.astype(int), 0, HB - 1), np.clip(x.astype(int), 0, W - 1)] + 3.0
    fogk = 1 - 0.8 * np.exp(-np.maximum(P[:, 1], 0) / 7.5)
    dab(top, x, y, C * (1.35 * fogk * lv * NOW["swell"])[:, None], ok)
    for dx, dy, wt in ((1, 0, .55), (-1, 0, .55), (0, 1, .55), (0, -1, .55), (1, 1, .22), (-1, 1, .22), (1, -1, .22), (-1, -1, .22), (2, 0, .07), (-2, 0, .07), (0, 2, .07), (0, -2, .07)):
        dab(top, x + dx, y + dy, C * (wt * fogk * lv)[:, None], ok)


# ---------------------------------------------------------------- lanterns let go from the battlements
def sky_lanterns(n=96):
    rng = np.random.default_rng(12)
    out = []
    for i in range(n):
        x, y, z = ROOFS[rng.integers(len(ROOFS))]
        early = i < 12                                                                 # a few go up ahead of the rest; the others with the last phrase
        t0 = rng.uniform(music.T_KEEP - 3.6, music.T_KEEP - 0.4) if early else music.T_KEEP - 0.3 + (music.T_LAST + 0.6 - music.T_KEEP) * rng.random() ** 0.8
        near = rng.uniform(0.35, 0.95) if early else rng.random() ** 1.3
        out.append((x + rng.normal() * 5, y + 2, z - near * 150, t0, rng.uniform(3.6, 5.6) if early else rng.uniform(3.2, 6.0),
                    rng.uniform(3.0, 4.4) * (1 + 0.5 * near), rng.uniform(0, 6.3), 45.0 if early else 0.0))
    return out


SKYL = []


def lanterns_up(top, topT, E, t):
    """paper lanterns rising: each a small warm shape, wider at the top, brightest low down where its flame is"""
    count = 0
    for x0, y0, z0, t0, v, size, ph, xoff in SKYL:
        if t < t0:
            continue
        a = t - t0
        rise = v * (a - 1.2 * (1 - math.exp(-a / 1.2)))
        p = np.array([x0 + xoff * (1 - math.exp(-a / 5.0)) + 2.5 * math.sin(a * 0.5 + ph) + 0.8 * a, y0 + rise, z0])
        x, y, d, ok = project(p, E)
        x, y, d = float(x[0]), float(y[0]), float(d[0])
        if not ok[0] or not (-8 < x < W + 8 and -8 < y < HB + 4):
            continue
        if 0 <= x < W and 0 <= y < HB and d > topT[int(y), int(x)] + 4:
            continue
        count += 1
        hpx = size / d * FOC
        fade = float(smooth(0, 0.8, a) * smooth(LOOP - 0.15, LOOP - 2.6, t))           # and they burn out high up, as the loop ends
        colA, colB = HOT * 1.9, np.array([1.0, 0.30, 0.05]) * 1.0
        if hpx < 1.7:
            dab(top, np.array([x]), np.array([y]), (mix(colA, colB, 0.5) * hpx * hpx * 0.62 * fade)[None], np.array([True]))
            dab(top, np.array([x, x]), np.array([y - 1, y + 1]), np.array([colB, colB]) * 0.05 * hpx * fade, np.array([True, True]))
            continue
        r = int(hpx) + 2
        xa, xb, ya, yb = max(int(x) - r, 0), min(int(x) + r + 1, W), max(int(y) - r, 0), min(int(y) + r + 1, top.shape[0])
        if xa >= xb or ya >= yb:
            continue
        ys, xs = np.mgrid[ya * 4:yb * 4, xa * 4:xb * 4]
        u, vv = ((xs + 0.5) / 4 - x) / hpx, (y - (ys + 0.5) / 4) / hpx + 0.5      # vv: 0 at the open bottom, 1 at the crown
        wd = 0.36 * (0.70 + 0.30 * np.clip(vv / 0.7, 0, 1)) * np.sqrt(np.clip(1 - np.clip((vv - 0.72) / 0.28, 0, 1) ** 2, 0, 1))
        ins = (vv > 0) & (vv < 1) & (np.abs(u) < wd)
        c = mix(colA, colB, np.clip(vv * 1.15, 0, 1)[..., None] ** 0.8) * (1 - 0.35 * (np.abs(u) / np.maximum(wd, 1e-3)) ** 2)[..., None]
        c = (c * ins[..., None]).reshape(yb - ya, 4, xb - xa, 4, 3).mean((1, 3))
        al = ins.reshape(yb - ya, 4, xb - xa, 4).mean((1, 3))[..., None]
        top[ya:yb, xa:xb] = top[ya:yb, xa:xb] * (1 - al * fade) + c * fade
        glowat(top, x, y, np.array([1.0, 0.40, 0.09]) * 0.075 * fade, max(hpx * 0.75, 1.5))
    return count


# ---------------------------------------------------------------- the owl
def owl_at(t):
    """where the owl is, in the boat's metres, and how long it has been flying: it comes over our right shoulder, so
    close it fills the sky, stoops toward the water, and is away to the castle, smaller and smaller"""
    a = t - music.T_OWL + 0.35
    if a < 0 or a > 10.4:
        return None
    d = 2.4 + 1.8 * a + 0.55 * a * a
    el = math.radians(15 + 27 * math.exp(-a / 0.55) - 9 * math.exp(-((a - 2.2) / 1.6) ** 2))
    az = math.radians(-6 + 16 * math.exp(-a / 1.8))
    D = CF + math.tan(az) * CR + math.tan(el) * CU
    return EYE0 + D / np.linalg.norm(D) * d, a


def owl_shape(u, v, dih=0.22, back=True):
    """a snowy owl on the wing, seen from behind (or flying at us, with its face): half its span is 1. dih is how
    high the wings are lifted. Returns cover, colour"""
    s = np.abs(u)
    edge_ = lambda q: 0.05 + dih * q ** 1.1 + 0.05 * np.sin(np.clip(q, 0, 1) * math.pi)      # the leading edge: up and out, a little arched
    lead = edge_(s)
    chord = 0.225 * (1 - 0.52 * s ** 1.5)                                              # long narrow wings
    trail = lead - chord + 0.013 * np.cos(s * 46)                                      # the secondaries, scalloped
    wing = (s < 0.78) & (v < lead) & (v > trail)
    feather, bar, edge = np.zeros_like(wing), np.zeros_like(wing), np.zeros_like(wing)
    for i in range(7):                                                                 # the primaries, spread like fingers
        bx = 0.75 - 0.014 * i
        by = float(edge_(bx)) - 0.016 - 0.026 * i
        ang = math.radians(14 + 42 * dih - 11.5 * i)
        dx, dy = math.cos(ang), math.sin(ang)
        L = 0.26 - 0.015 * i
        al, pe = (s - bx) * dx + (v - by) * dy, -(s - bx) * dy + (v - by) * dx
        hw = 0.027 * (1 - 0.55 * np.clip(al / L, 0, 1) ** 3)
        f = (al > -0.05) & (al < L) & (np.abs(pe) < hw)
        feather |= f
        bar |= f & ((frac(al / L * 3.2 + 0.25 * i) < 0.22) & (al > 0.06))
        edge |= f & (np.abs(pe) > hw - 0.008) & (al > 0.08)
    eb = (u / 0.118) ** 2 + ((v + 0.115) / 0.205) ** 2
    eh = (u / 0.120) ** 2 + ((v - 0.080) / 0.110) ** 2
    body, head = eb < 1, eh < 1
    r, ang = np.hypot(u, v + 0.23), np.arctan2(u, -(v + 0.23))
    tail = (r < 0.185 * (1 + 0.05 * np.cos(ang * 16))) & (np.abs(ang) < 0.60) & (v < -0.23)
    feet = ((s - 0.048) / 0.030) ** 2 + ((v + 0.318) / 0.034) ** 2 < 1
    cover = wing | feather | body | head | tail
    col = np.ones(u.shape + (3,)) * np.array([0.93, 0.95, 1.0])
    rows = (lead - v) * 13.0                                                           # spots across the wing, row behind row
    spots = wing & (frac(rows + 0.10 * np.sin(s * 40)) < 0.36) & (frac(s * 12.0 + np.floor(rows) * 0.37) < 0.40) & (rows > 0.55) & (s > 0.15)
    dark = spots | bar
    dark |= tail & ~body & (frac(r * 20.0) < 0.28) & (r > 0.08)
    dark |= body & ~head & (hash01(np.floor(u * 62) + np.floor(v * 62) * 13.0) > 0.80) & (v < -0.04)
    col[dark] = (0.17, 0.14, 0.12)
    col[edge & ~bar] *= 0.74
    shade = 0.66 + 0.34 * np.clip((v - trail) / np.maximum(lead - trail, 1e-3), 0, 1)  # the wing's underside, darker toward its trailing edge
    shade = np.where(feather & ~wing, 0.86, shade)
    shade = np.where(tail, 0.80, shade)
    shade = np.where(body, 1.0 - 0.30 * smooth(0.35, 1.0, eb), shade)
    shade = np.where(head, 1.08 - 0.24 * smooth(0.45, 1.0, eh), shade)
    col *= shade[..., None]
    if back:                                                                           # going away: its barred back, no face
        col[head & (hash01(np.floor(u * 70) + np.floor(v * 70) * 13.0) > 0.84) & (eh > 0.25)] = (0.20, 0.17, 0.15)
        return cover, col
    col[feet & ~body] = (0.55, 0.50, 0.42)
    cover |= feet
    for sx in (-1, 1):                                                                 # its face: two yellow eyes in their hollows, a dark beak
        e = np.hypot(u - sx * 0.047, v - 0.090)
        col[head & (e < 0.043)] *= 0.86
        col[head & (e < 0.028)] = (1.0, 0.66, 0.08)
        col[head & (e < 0.015)] = (0.02, 0.02, 0.02)
    col[head & (np.abs(u) < 0.017 * np.clip((v - 0.022) / 0.04, 0, 1)) & (v > 0.022) & (v < 0.068)] = (0.12, 0.10, 0.08)
    return cover, col


def owl(img, t, lit):
    """draw the owl: white, speckled, lit warm by our lantern while it is close and by the castle as it nears that,
    and cool by the moon between"""
    o = owl_at(t)
    if o is None:
        return None
    p, a = o
    x, y, d, ok = project(p, EYE0)
    x, y, d = float(x[0]), float(y[0]), float(d[0])
    sc = FOC * 1.16 / d
    r = int(sc * 1.15) + 2
    xa, xb, ya, yb = max(int(x) - r, 0), min(int(x) + r + 1, W), max(int(y) - r, 0), min(int(y) + r + 1, H)
    if xa >= xb or ya >= yb or not ok[0]:
        return d
    k = 4 if sc < 60 else 2
    ys, xs = np.mgrid[ya * k:yb * k, xa * k:xb * k]
    beat, _ = music.wing(t)                                                            # its wings keep the time the music gives them
    bank = -0.30 * math.exp(-a / 1.4) + 0.04 * math.sin(a * 1.3)                       # it leans into its turn, then levels
    u0, v0 = ((xs + 0.5) / k - x) / sc, (y - (ys + 0.5) / k) / sc
    u, v = u0 * math.cos(bank) + v0 * math.sin(bank), (-u0 * math.sin(bank) + v0 * math.cos(bank))
    cover, col = owl_shape(u / (1 - 0.22 * abs(beat)), v, 0.15 + 0.40 * beat + 0.03 * math.sin(a * 1.9))
    warm = 0.95 / (1.0 + (float(np.linalg.norm(p - LANT)) / 6.0) ** 2) * 0.56 + 0.5 * lit * NOW["dim"] * float(smooth(25, 90, d))
    light = (np.array([0.15, 0.21, 0.36]) * (0.9 + 0.25 * np.clip(v0 * 3 + 0.5, 0, 1))[..., None]
             + WARM * warm * (0.45 + 0.55 * smooth(0.30, -0.30, v))[..., None])
    fade = float(smooth(10.4, 9.0, a))                                                 # and is lost among the castle's lights
    c = col * light * cover[..., None]
    sh = (yb - ya, k, xb - xa, k)
    al = cover.reshape(sh).mean((1, 3))[..., None] * fade
    img[ya:yb, xa:xb] = img[ya:yb, xa:xb] * (1 - al) + c.reshape(sh + (3,)).mean((1, 3)) * fade
    return d


# ---------------------------------------------------------------- the lake
def blur1(a, r, ax):
    """a box blur one way only, three passes"""
    a = a.astype(np.float64)
    k = max(int(round(r)), 1)
    n = a.shape[ax]
    for _ in range(3):
        c = np.cumsum(np.concatenate([np.repeat(a.take([0], ax), k + 1, ax), a, np.repeat(a.take([n - 1], ax), k, ax)], ax), ax)
        a = (c.take(np.arange(2 * k + 1, n + 2 * k + 1), ax) - c.take(np.arange(0, n), ax)) / (2 * k + 1)
    return a


AMBER = np.array([1.0, 0.42, 0.10])
AMBERL = float(AMBER @ np.array([0.3, 0.5, 0.2]))
COLS = []                                  # the columns of the picture where the lake gives the castle's light back


def standing(top):
    """the warm light standing over each column of water: its colour, and how bright"""
    src = top[:int(HZ)]
    warm = smooth(0.05, 0.40, (src[..., 0] - src[..., 2]) / (src[..., 0] + src[..., 2] + 1e-3)) * smooth(0.02, 0.25, src[..., 0])
    col_ = blur1((src * warm[..., None]).mean(0, keepdims=True), 2.0 * K, 1)[0]
    return col_, col_ @ np.array([0.3, 0.5, 0.2])


TAB, LAG = [], 0.9                         # the light over each column at every step of the stair; seconds a new light takes to reach us


def above(L, E, lit, pulse=0.0):
    """everything over the waterline from where the eye is, with its lamps and their glow in the snowy air"""
    top, wfrac, topT, em = L.render(E, lit)
    top += (blur(em, 1.5 * K) * 0.05 + blur(em, 5.0 * K) * 0.013) * (1 + pulse)
    bulbs(top, topT, E, lit)
    return top, wfrac, topT


def columns(world):
    """the lake gives back only the brightest of the castle's light, as a few thin columns: chosen once, with every
    window lit, and kept, so that they do not jump about. And how bright each stands at every step of the stair is
    worked out once too (a coarse cast will do, from the middle of the glide), so that a column can run out across
    the water toward us after its windows light"""
    L1, E = Land(world, 1), np.array([0.0, EYEH, advance(6.0)])
    del TAB[:]
    for lv in LEVELS:
        col_, cl = standing(above(L1, E, lv)[0])
        TAB.append(cl)
    TAB.append(col_ / (cl[:, None] + 1e-6))                                            # the last entry: their colour
    c2, pk = cl.copy(), []
    while len(pk) < 14 and c2.max() > 0.14 * cl.max():
        i = int(c2.argmax())
        pk.append(i)
        c2[max(i - 11 * K, 0):i + 11 * K] = 0
    COLS[:] = sorted(pk)


def reflected(t, rows):
    """the columns as the water shows them at second t, row by row: the far rows have the light of this moment, the
    near ones the light of a little while ago"""
    tl = (t - LAG * (np.maximum(rows - HZ, 0) / (H - HZ)) ** 0.8) % LOOP
    lv, dim = lit_at(tl, 0.10), 1 - out_at(tl)
    k = np.clip(np.searchsorted(LEVELS, lv, side="right") - 1, 0, len(LEVELS) - 2)
    f = ((lv - LEVELS[k]) / (LEVELS[k + 1] - LEVELS[k]))[:, None]
    tab = np.array(TAB[:-1])[:, COLS]
    amp = tab[0] + (tab[k] * (1 - f) + tab[k + 1] * f - tab[0]) * dim[:, None]
    j = np.arange(len(COLS))
    a = np.clip(amp / max(np.percentile(TAB[-2], 98), COLREF), 0, 1.3) ** 0.8 * (0.80 + 0.75 * hash01(j * 3.7))
    G = np.exp(-((np.arange(W)[None] - np.array(COLS)[:, None]) / ((1.3 + 1.0 * hash01(j * 9.1)) * K)[:, None]) ** 2)
    return np.einsum("rj,jx,jc->rxc", a, G, TAB[-1][COLS])


def water(top, E, t, lit, rng, ns=4):
    """the lake: black, and every warm light above it laid down on it as a column of broken golden dashes, one to
    each ripple that is tilted the right way; wide dashes close to us, fine ones far off. Round the bow the boat's
    own lantern glints, and far out the mist lies on it"""
    y0 = int(HZ) - 1
    hz = int(HZ)
    src = top[:hz]
    warm = smooth(0.05, 0.40, (src[..., 0] - src[..., 2]) / (src[..., 0] + src[..., 2] + 1e-3)) * smooth(0.02, 0.25, src[..., 0])
    glow = src * warm[..., None]
    col_ = reflected(t, np.arange(y0, H))
    near = blur1(blur1(glow, 9 * K, 0), 1.0 * K, 1) * 3.0                              # and what stands right above the shore
    cold = blur1(blur1(src * (1 - warm[..., None]), 4 * K, 0), 2.0 * K, 1)
    out = np.zeros((H - y0, W, 3))
    deep = np.array([0.0030, 0.0065, 0.019])
    Lw = LANT + (0, 0, E[2] + BZ)
    for i in range(ns):
        ys, xs = np.mgrid[y0:H, 0:W] + 0.0
        ys += (i // 2 + 0.5) / 2 if ns > 1 else 0.5
        xs += (i % 2 + 0.5) / 2 if ns > 1 else 0.5
        dy = np.maximum(ys - HZ, 0.05) / K                                             # in the first drafts' dots, which the ripples were tuned in
        D = CF + ((xs - W / 2) / FOC)[..., None] * CR - ((ys - H / 2) / FOC)[..., None] * CU
        D /= np.linalg.norm(D, axis=-1, keepdims=True)
        tw = -E[1] / np.minimum(D[..., 1], -2e-4)
        x, z = E[0] + D[..., 0] * tw, E[2] + D[..., 2] * tw
        dd = dy * K / 1.25                                                             # the ripples themselves are finer now
        wpx, hpx = 2.4 + 0.026 * dd, 1.15 + 0.0045 * dd                                # a dash's size on the picture, by how near it is
        v = np.log(hpx / 1.15) / 0.0045 + t * 0.9
        row = np.floor(v)
        u = (xs - W / 2) / (wpx * 1.25) + hash01(row * 7.3) * 9.0 + 0.35 * np.sin(t * 0.8 + row)
        n1 = vnoise(u, row * 17.31)
        dash = smooth(0.50, 0.60, n1) * smooth(0.0, 0.25, frac(v)) * smooth(1.0, 0.75, frac(v))
        fine = smooth(0.56, 0.70, vnoise(u * 1.1 + 50.0, row * 9.7 + 3.0))
        wob = (vnoise(u * 0.6 + 11.0, row * 3.1) - 0.5) * (1.5 + 0.05 * dy) * K
        wob += 1.6 * K * np.sin(v * 0.33 + 9.0 * vnoise(xs / (24.0 * K), 1.5)) * (0.25 + dy / 90.0)      # the whole column snakes a little
        qx = np.clip((xs + wob).astype(int), 0, W - 1)
        qr = np.clip((hz - (6 + dy * 0.9) * K).astype(int), 0, hz - 1)
        gold = col_[np.clip((ys - y0).astype(int), 0, H - y0 - 1), qx] * 0.46 + near[qr, qx] * 0.05
        gold = mix(gold, AMBER * (gold @ np.array([0.3, 0.5, 0.2]))[..., None] / AMBERL, 0.65)        # whatever lit it, the lake gives it back amber
        gold = gold * (0.35 + 0.65 * smooth(150.0, 10.0, dy))[..., None]
        c = deep + gold * (dash * 1.0 + 0.03)[..., None]
        c += cold[np.clip((hz - (2 + dy * 0.6) * K).astype(int), 0, hz - 1), qx] * (0.06 + 0.3 * fine)[..., None] * 0.22      # the cliff and the sky, dimly
        c += np.array([0.002, 0.0045, 0.012]) * (fine * (0.3 + 0.7 * smooth(0, 60, dy)))[..., None] * 0.6                      # crests that catch the sky
        P = np.stack([x, np.zeros_like(x), z], -1)                                     # the boat lantern on the water round the bow
        Lv = Lw - P
        d2 = (Lv * Lv).sum(-1)
        c += WARM * ((0.30 * dash + 0.10 * fine + 0.02) / (1.0 + d2 / 1.8) ** 1.3)[..., None]
        k = np.clip(smooth(40, 230, tw) ** 1.6 * 0.85 * (0.10 + 1.6 * vnoise(x * 0.016 + 4.0 + t * 0.02, z * 0.010)), 0, 0.85)[..., None]      # mist on the far water
        out += c * (1 - k) + mistcol(x, lit) * k
    return y0, out / ns


def mist_band(img, t, lit):
    """mist lying along the far shore, right on the waterline: banked up high in one place, thin in another, its
    foot trailing out over the water, all of it drifting"""
    ys, xs = np.mgrid[0:H, 0:W] + 0.5
    xk = xs[0] / K
    tall = vnoise(xk / 55.0 + t * 0.03, 7.0 + 0 * xk) * 0.65 + vnoise(xk / 19.0 - t * 0.04, 2.0 + 0 * xk) * 0.35      # by the column: how high it stands
    foot = vnoise(xk / 40.0 + t * 0.02 + 9.0, 11.0 + 0 * xk) * 0.6 + vnoise(xk / 13.0 + t * 0.05, 5.0 + 0 * xk) * 0.4   # and how far it trails
    n = vnoise(xs / (24.0 * K) + t * 0.05, ys / (8.0 * K) + 2.0) * 0.6 + vnoise(xs / (8.0 * K) - t * 0.08, ys / (3.5 * K)) * 0.4
    up = (HZ + (2.0 + 3.0 * foot) * K - ys) / K
    a = np.where(up > 0, np.exp(-(np.abs(up) / (1.5 + 30.0 * smooth(0.30, 0.85, tall) ** 1.5 + 7.0 * n)) ** 1.4),
                 np.exp(-(np.abs(up) / (1.0 + 14.0 * smooth(0.2, 0.9, foot) ** 1.5 + 3.0 * n)) ** 1.1))
    a *= np.clip(0.12 + 0.75 * tall + 0.40 * n, 0, 0.92)
    wx = (xs - W / 2) / FOC * 260.0
    img[:] = img * (1 - a[..., None]) + (mistcol(wx, lit) * (0.9 + 0.5 * n[..., None])) * a[..., None]


def snowfall(img, t, depth, E):
    """snow coming down between us and everything: big soft flakes close to, dust far off; gold where the lantern reaches"""
    rng = np.random.default_rng(17)
    n = 4200
    u = rng.random((n, 3))
    z = 0.5 + 34.0 * u[:, 2] ** 1.8
    fall = 16.0 / LOOP * (1 + rng.integers(1, 3, n))                                         # each comes round again exactly when the loop does
    x = (u[:, 0] * 30.0 + 0.7 * np.sin(2 * math.pi * rng.integers(1, 5, n) * t / LOOP + u[:, 1] * 30)) % 30.0 - 15.0
    y = (u[:, 1] * 16.0 - fall * t) % 16.0 - 1.0
    p = np.stack([x, y, z], 1)
    px, py, d, ok = project(p - (0, 0, BZ), EYE0)
    ok &= (px > -2) & (px < W + 2) & (py > -2) & (py < H + 2) & (y > 0)
    ok &= d < depth[np.clip(py.astype(int), 0, H - 1), np.clip(px.astype(int), 0, W - 1)]
    d2 = ((p - (0, 0, BZ) - LANT) ** 2).sum(1)
    c = np.tile(np.array([0.19, 0.33, 0.60]) * 0.62, (n, 1)) + WARM[None] * (1.5 / (0.6 + d2))[:, None]
    size = np.clip(3.0 / d, 0.22, 1.8)[:, None]
    flat = img.reshape(H, W, 3)
    dab(flat, px, py, c * size * 1.5, ok)
    for dx, dy in ((0.8, 0), (-0.8, 0), (0, 0.8), (0, -0.8)):
        dab(flat, px + dx, py + dy, c * size * 0.6, ok)
    big = ok & (d < 3.2)
    for dx, dy in ((1.5, 0), (-1.5, 0), (0, 1.5), (0, -1.5), (1.1, 1.1), (-1.1, 1.1), (1.1, -1.1), (-1.1, -1.1)):
        dab(flat, px + dx, py + dy, c * size * 0.35, big)
    return int(ok.sum())


# ---------------------------------------------------------------- one frame
def grade(img):
    """light -> picture. A bright lamp keeps its colour as it burns out: mostly it is scaled whole, by its strongest
    channel, and only a little of each channel is let run on toward white, so the heart of a flame goes yellow and no further"""
    m = img.max(1, keepdims=True)
    whole = img * (1 - np.exp(-m * EXPO)) / np.maximum(m, 1e-9)
    img = (whole * (1 - WHITEN) + (1 - np.exp(-img * EXPO)) * WHITEN) ** (1 / 2.2)
    img = img + (img * img * (3 - 2 * img) - img) * 0.55                               # deeper shadows, brighter lights
    return np.clip(img + (img - img.mean(1, keepdims=True)) * SAT, 0, 1)               # a touch more colour


EXPO, WHITEN, SAT = 1.9, 0.28, 0.26


THE = []
INFO = {}


def stage():
    if not THE:
        b, w = build()
        THE.extend([Boat(b), Land(w), w])
        columns(w)
        THE[1].render(np.array([0.0, EYEH, advance(6.0)]), 1.0)                        # and count the windows there are to light
        COUNT[2:] = [COUNT[0]]
    return THE


def shift(a, dy):
    """a picture moved down by dy pixels, or by a part of one: each row made from the four around where it was"""
    n, i = a.shape[0], math.floor(dy)
    u = 1 - (dy - i)
    wts = (-0.5 * u ** 3 + u * u - 0.5 * u, 1.5 * u ** 3 - 2.5 * u * u + 1, -1.5 * u ** 3 + 2 * u * u + 0.5 * u, 0.5 * u ** 3 - 0.5 * u * u)
    return np.maximum(sum(wt * a[np.clip(np.arange(n) - i - 2 + k, 0, n - 1)] for k, wt in enumerate(wts)), 0)


def scene(t):
    """one 540 x 600 frame at film time t (seconds)"""
    B, L, world = stage()
    rng = np.random.default_rng(int(t * 1000) + 5)
    lit = float(lit_at(t))
    a = t - music.T_LAST
    NOW.update(out=float(out_at(t)), dim=1 - float(out_at(t)), swell=1 + 0.25 * math.exp(-a / 0.5) * float(smooth(1.6, 1.0, a)) if a >= 0 else 1.0)
    E = np.array([0.0, EYEH, advance(t)])
    since = t - NOTES[NOTES <= t].max() if t >= NOTES[0] else 9.0
    top, wfrac, topT = above(L, E, lit, 0.9 * math.exp(-since / 0.14) * NOW["dim"])    # the air flushes on every note
    seen, shining = COUNT[0], COUNT[1]
    nl = lanterns_up(top, topT, E, t)
    again = float(smooth(LOOP - 1.5, LOOP, t))                                         # the ripples and the mist never repeat: at the end of
    y0, wat = water(top, E, t, lit * NOW["dim"], rng)                                             # the loop they are faded into what they were at its start
    if again > 0:
        wat = wat * (1 - again) + water(top, E, t - LOOP, lit * NOW["dim"], rng)[1] * again
    img = np.zeros((H, W, 3))
    img[:HB] = top
    wa = np.ones((H - y0, W))
    wa[:HB - y0] = wfrac[y0:]
    img[y0:] += wat * wa[..., None]
    if again > 0:
        alt = img.copy()
        mist_band(alt, t - LOOP, lit * NOW["dim"])
    mist_band(img, t, lit * NOW["dim"])
    if again > 0:
        img = img * (1 - again) + alt * again
    owl_d = owl(img, t, lit)
    far, near, flame = bob(t)
    img = shift(img, far)                                                              # the boat rides the water: the world moves, we do not
    depth = np.full((H, W), 60.0)
    depth[B.y0:] = np.minimum(B.T, 60.0)
    a = np.minimum(shift(B.alpha, near), 1.0)[..., None]
    img[B.y0:] = img[B.y0:] * (1 - a) + shift(B.lamp, near) * flame + shift(B.night, near)
    lx, ly, _, _ = project(LANT, EYE0)                                                 # the lantern's own halo
    for s, k in ((3.0, 0.20), (11.0, 0.075), (40.0, 0.020)):
        glowat(img, float(lx[0]), float(ly[0]) + near, WARM * k * flame, s * K)
    flakes = snowfall(img, t, depth, E)
    img = grade(np.maximum(img, 0).reshape(-1, 3))
    INFO.update(t=t, lit=lit, lanterns=nl, snow=flakes, glide=advance(t), windows=min(round(COUNT[2] * shining / max(seen, 1)), COUNT[2]), of=COUNT[2],
                owl="waiting" if t < music.T_OWL - 0.35 else "away" if owl_d is None else "flapping" if music.wing(t)[1] else "gliding")
    return (img.reshape(H, W, 3) * 255).astype(np.uint8)


# ---------------------------------------------------------------- the dot-matrix finish
DOT = np.array([[1.22, 0.96], [0.96, 0.66]])    # a dot two pixels across: its bright heart, its two shoulders, and the gap
GRAIN = np.random.default_rng(7).normal(0, 4.0, (6, H * CELL, W * CELL)).astype(np.int16)


def dots(img, i=0):
    """every scene pixel becomes one soft round dot with a dark gap; bright parts bloom; a little grain"""
    s = img.astype(np.float32)
    out = np.empty((H * CELL, W * CELL, 3), np.int16)
    mx = np.maximum(s.max(2, keepdims=True), 1.0)
    for dy in range(CELL):
        for dx in range(CELL):
            out[dy::CELL, dx::CELL] = s * np.minimum(DOT[dy, dx], 255.0 / mx)          # a dot's heart is brighter, never paler
    bloom = s / mx * np.clip(mx * 0.9 - 140, 0, 255)                                   # the bloom is the colour of the light it comes off
    glow_ = Image.fromarray(bloom.astype(np.uint8)).resize((W // 4, H // 4), Image.BILINEAR)
    o = out.astype(np.float32) + np.asarray(glow_.resize((W * CELL, H * CELL), Image.BICUBIC), np.float32)
    o *= np.minimum(1.0, 255.0 / np.maximum(o.max(2, keepdims=True), 1.0))             # and where it is too much, it is held, not whitened
    o += GRAIN[i % 6, ::(1 if i % 12 < 6 else -1)][..., None]
    return np.clip(o, 0, 255).astype(np.uint8)


STILLS = (("1-dark", 0.0), ("2-lighting", 8.0), ("3-owl", 12.3), ("4-castle", 19.0), ("5-lanterns", 25.5), ("6-down", 28.6))

if __name__ == "__main__":                 # python castle.py outdir [name ...] -> five stills (or the ones named)
    os.makedirs(sys.argv[1], exist_ok=True)
    for name, t in STILLS:
        if len(sys.argv) > 2 and not any(a in name for a in sys.argv[2:]):
            continue
        Image.fromarray(dots(scene(t))).save(os.path.join(sys.argv[1], name + ".png"))
        print(name, {k: v if isinstance(v, str) else round(float(v), 2) for k, v in INFO.items()}, flush=True)
