# snowglobe.py: a snow globe on a windowsill at night. Somebody gives it a shake; the snow
# goes up, the key in its music-box base turns, and the village inside lights a window a note.
# Not pixel art: a tiny 3D renderer in numpy. Boxes, cylinders, ellipsoids, cones and planed
# solids in world metres, one fixed camera, a ball of water that really bends its rays, every
# lamp a light, then every pixel becomes a soft round dot.
import math, os, sys
import numpy as np
from PIL import Image, ImageDraw, ImageFont
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import music                               # the score: the picture takes its clock from it

W, H, CELL = 270, 300, 4
EYE = np.array([0.010, 0.232, -0.62])      # a little above the sill, close
LOOK = np.array([-0.002, 0.104, 0.0])
FOV = 26.5
INF = 1e9

GX = 0.016                                 # the globe's axis stands here on the sill (z = 0)
CG = np.array([GX, 0.125, 0.0])            # the middle of the glass ball
RG = 0.085                                 # and its radius
BASE_H = 0.062                             # the music-box base, sill to collar
N_WATER = 1.33                             # what light does on its way in
N_BACK = 1.10                              # and, gentler, on its way out the back (a real ball would turn the window upside down)
ZW = 0.30                                  # the window pane
RAIL = 0.030                               # top of the window's bottom rail
MULL = (-0.172, 0.196)                     # two glazing bars
CAND = (-0.103, -0.040)                    # the candle
FLAME = np.array([CAND[0], 0.0745, CAND[1]])
KEY = np.array([GX + 0.070, 0.029, -0.016])    # where the winding key's shaft leaves the base

WOOD, WALNUT, BRASS = (0.46, 0.25, 0.11), (0.33, 0.15, 0.07), (0.86, 0.62, 0.24)
SNOW, PINE = (0.86, 0.90, 0.98), (0.06, 0.27, 0.14)
CANDC = np.array([1.0, 0.60, 0.27])        # candle light
NIGHT = np.array([0.20, 0.31, 0.62])       # what comes in from outside
WARM = np.array([1.0, 0.70, 0.34])         # the village's windows
ROOMC = np.array([0.050, 0.030, 0.018])    # the dark room behind the camera

# ---------------------------------------------------------------- geometry
PR = []                                    # the list being built: (kind, a, b, colour, tag, extra)


def box(lo, hi, col, tag="", ex=None):
    PR.append(("box", np.array(lo, float), np.array(hi, float), np.array(col, float), tag, ex))
    return len(PR) - 1


def cyl(ax, c, r, hl, col, tag="", ex=None):
    PR.append(("cyl", (ax, np.array(c, float)), (r, hl), np.array(col, float), tag, ex))
    return len(PR) - 1


def ell(c, r, col, tag="", ex=None):
    PR.append(("ell", np.array(c, float), np.array(r, float) * np.ones(3), np.array(col, float), tag, ex))
    return len(PR) - 1


def cone(apex, r, h, col, tag="", ex=None):
    """point up, round base of radius r, h below the point"""
    PR.append(("cone", np.array(apex, float), (r, h), np.array(col, float), tag, ex))
    return len(PR) - 1


def ring(c, n, R, r, h, col, tag="", ex=None):
    """a flat ring: a disc of radius R and thickness 2h around the axis n, with a hole of radius r through it"""
    PR.append(("ring", (np.array(c, float), unit(n)), (R, r, h), np.array(col, float), tag, ex))
    return len(PR) - 1


def poly(planes, col, tag="", ex=None):
    """any solid with flat sides: the points p with n . p <= d for every (nx, ny, nz, d)"""
    n = np.array([p[:3] for p in planes], float)
    d = np.array([p[3] for p in planes], float)
    ln = np.linalg.norm(n, axis=1)
    PR.append(("poly", n / ln[:, None], d / ln, np.array(col, float), tag, ex))
    return len(PR) - 1


def camera():
    f = LOOK - EYE
    f = f / np.linalg.norm(f)
    r = np.cross([0, 1.0, 0], f)
    r /= np.linalg.norm(r)
    u = np.cross(f, r)
    return f, r, u, (W / 2) / math.tan(math.radians(FOV / 2))


CF, CR, CU, FOC = camera()


def hit(pr, O, D):
    """distance along each ray O + t D to one primitive (INF where it misses)"""
    kind, a, b = pr[:3]
    if kind == "box":
        inv = 1.0 / D
        t0, t1 = (a - O) * inv, (b - O) * inv
        tn, tf = np.minimum(t0, t1).max(-1), np.maximum(t0, t1).min(-1)
        return np.where((tf >= tn) & (tn > 1e-5), tn, INF)
    if kind == "poly":
        den = D @ a.T
        den = np.where(np.abs(den) < 1e-12, 1e-12, den)
        t = (b - O @ a.T) / den
        tn, tf = np.where(den < 0, t, -INF).max(-1), np.where(den > 0, t, INF).min(-1)
        return np.where((tf >= tn) & (tn > 1e-5), tn, INF)
    if kind == "cyl":
        (ax, c), (r, hl) = a, b
        i, j = [k for k in range(3) if k != ax]
        oi, oj, di, dj = O[..., i] - c[i], O[..., j] - c[j], D[..., i], D[..., j]
        A, B, C = di * di + dj * dj + 1e-14, oi * di + oj * dj, oi * oi + oj * oj - r * r
        disc = B * B - A * C
        t = (-B - np.sqrt(np.maximum(disc, 0))) / A
        t = np.where((disc > 0) & (t > 1e-5) & (np.abs(O[..., ax] + t * D[..., ax] - c[ax]) <= hl), t, INF)
        for s in (-hl, hl):                                        # the two flat ends
            tc = (c[ax] + s - O[..., ax]) / D[..., ax]
            t = np.minimum(t, np.where((tc > 1e-5) & ((oi + tc * di) ** 2 + (oj + tc * dj) ** 2 <= r * r), tc, INF))
        return t
    if kind == "ring":
        (c, n), (R, r, h) = a, b
        oc = O - c
        on, dn = oc @ n, D @ n
        op, dp = oc - np.multiply.outer(on, n), D - dn[:, None] * n
        A, B, C = (dp * dp).sum(-1) + 1e-14, (op * dp).sum(-1), (op * op).sum(-1)
        t = np.full(len(D), INF)
        for rad, s in ((R, -1), (r, 1)):                           # the rim from outside, the hole from inside
            disc = B * B - A * (C - rad * rad)
            tt = (-B + s * np.sqrt(np.maximum(disc, 0))) / A
            t = np.minimum(t, np.where((disc > 0) & (tt > 1e-5) & (np.abs(on + tt * dn) <= h), tt, INF))
        for s in (-h, h):                                          # the two faces
            tc = (s - on) / np.where(np.abs(dn) < 1e-12, 1e-12, dn)
            q = C + 2 * B * tc + A * tc * tc
            t = np.minimum(t, np.where((tc > 1e-5) & (q <= R * R) & (q >= r * r), tc, INF))
        return t
    if kind == "cone":
        r, h = b
        k2 = (r / h) ** 2
        ox, oy, oz = O[..., 0] - a[0], O[..., 1] - a[1], O[..., 2] - a[2]
        dx, dy, dz = D[..., 0], D[..., 1], D[..., 2]
        A, B, C = dx * dx + dz * dz - k2 * dy * dy, ox * dx + oz * dz - k2 * oy * dy, ox * ox + oz * oz - k2 * oy * oy
        A = np.where(np.abs(A) < 1e-12, 1e-12, A)
        disc = B * B - A * C
        sq = np.sqrt(np.maximum(disc, 0))
        t = np.full(np.shape(dx), INF)
        for s in (-1, 1):
            tt = (-B + s * sq) / A
            yy = oy + tt * dy
            t = np.minimum(t, np.where((disc > 0) & (tt > 1e-5) & (yy < 0) & (yy > -h), tt, INF))
        tc = (-h - oy) / dy                                        # the round base
        return np.minimum(t, np.where((tc > 1e-5) & ((ox + tc * dx) ** 2 + (oz + tc * dz) ** 2 <= r * r), tc, INF))
    o, d = (O - a) / b, D / b                                      # ellipsoid: a unit sphere, squashed
    A, B, C = (d * d).sum(-1) + 0 * o[..., 0], (o * d).sum(-1), (o * o).sum(-1) - 1
    disc = B * B - A * C
    t = (-B - np.sqrt(np.maximum(disc, 0))) / A
    return np.where((disc > 0) & (t > 1e-5), t, INF)


def normal(pr, P):
    kind, a, b = pr[:3]
    N = np.zeros_like(P)
    if kind == "box":
        q = (P - (a + b) / 2) / ((b - a) / 2)
        k = np.abs(q).argmax(1)
        N[np.arange(len(P)), k] = np.sign(q[np.arange(len(P)), k])
    elif kind == "poly":
        N = a[(P @ a.T - b).argmax(1)]
    elif kind == "cyl":
        (ax, c), (r, hl) = a, b
        N = P - c
        cap = np.abs(N[:, ax]) > hl - 1e-6
        N[:, ax] = np.where(cap, np.sign(N[:, ax]), 0)
        for k in range(3):
            if k != ax:
                N[:, k] = np.where(cap, 0, N[:, k])
    elif kind == "ring":
        (c, n), (R, r, h) = a, b
        v = P - c
        ax = v @ n
        perp = v - ax[:, None] * n
        rad = np.linalg.norm(perp, axis=1, keepdims=True) + 1e-12
        N = np.where(rad < (R + r) / 2, -1.0, 1.0) * perp / rad
        face = np.abs(ax) > h - 2e-6
        N[face] = np.sign(ax[face])[:, None] * n
    elif kind == "cone":
        r, h = b
        v = P - a
        rad = np.hypot(v[:, 0], v[:, 2]) + 1e-12
        cap = v[:, 1] < -h + 1e-6
        N = np.stack([v[:, 0] / rad, np.full(len(P), r / h), v[:, 2] / rad], 1)
        N[cap] = (0, -1, 0)
    else:
        N = (P - a) / (b * b)
    return N / np.linalg.norm(N, axis=1, keepdims=True)


def fix(D):
    return np.where(np.abs(D) < 1e-9, 1e-9, D)


def unit(v):
    v = np.asarray(v, float)
    return v / np.linalg.norm(v, axis=-1, keepdims=True)


def trace(O, D, prims):
    """the nearest primitive along each ray: how far, and which"""
    T, ID = np.full(len(D), INF), np.full(len(D), -1)
    for k, pr in enumerate(prims):
        t = hit(pr, O, D)
        ID = np.where(t < T, k, ID)
        T = np.minimum(T, t)
    return T, ID


def normals(prims, ID, P):
    N = np.zeros_like(P)
    for k in np.unique(ID[ID >= 0]):
        m = ID == k
        N[m] = normal(prims[k], P[m])
    return N


def shadowed(O, D, far, things):
    """is there something between each point O and the light in direction D?"""
    out = np.zeros(len(O), bool)
    for pr in things:
        out |= hit(pr, O, D) < far
    return out


def hash01(x):
    return np.modf(np.sin(x * 127.1 + 311.7) * 43758.5453)[0] % 1.0


def frac(v):
    return np.modf(v)[0] % 1.0


def vnoise(x, y):
    """smooth value noise"""
    xi, yi = np.floor(x), np.floor(y)
    fx, fy = x - xi, y - yi
    fx, fy = fx * fx * (3 - 2 * fx), fy * fy * (3 - 2 * fy)
    h = lambda i, j: hash01(i + j * 57.0)
    return (h(xi, yi) * (1 - fx) + h(xi + 1, yi) * fx) * (1 - fy) + (h(xi, yi + 1) * (1 - fx) + h(xi + 1, yi + 1) * fx) * fy


def smooth(a, b, x):
    x = np.clip((x - a) / (b - a), 0, 1)
    return x * x * (3 - 2 * x)


def mix(a, b, k):
    return np.asarray(a, float) * (1 - k) + np.asarray(b, float) * k


def project(p):
    """world points -> pixel x, y and distance from the eye"""
    v = np.atleast_2d(p) - EYE
    zc = np.maximum(v @ CF, 1e-4)
    return W / 2 + FOC * (v @ CR) / zc, H / 2 - FOC * (v @ CU) / zc, np.linalg.norm(v, axis=1)


def refract(I, n, eta):
    """Snell: a ray I meeting a surface whose normal n faces it, going into something eta times slower... or faster"""
    c = -(I * n).sum(1)
    k = np.maximum(1 - eta * eta * (1 - c * c), 0)
    return unit(eta * I + (eta * c - np.sqrt(k))[:, None] * n)


# ---------------------------------------------------------------- the sill, the window, the candle
def sill():
    """the windowsill and what stands on it beside the globe"""
    box((-2, -0.05, -0.30), (2, 0, ZW), WOOD, "sill")
    box((-2, 0, ZW - 0.034), (2, RAIL, ZW + 0.01), (0.78, 0.72, 0.60), "rail")             # the sash's bottom rail
    box((-2, RAIL, ZW - 0.026), (2, RAIL + 0.004, ZW), (0.70, 0.64, 0.53), "rail")         # and its bead
    for x in MULL:                                                                          # glazing bars
        box((x - 0.011, RAIL, ZW - 0.022), (x + 0.011, 2, ZW + 0.01), (0.78, 0.72, 0.60), "rail")
        box((x - 0.004, RAIL, ZW - 0.030), (x + 0.004, 2, ZW), (0.74, 0.68, 0.56), "rail")
    box((-3, -1, ZW), (3, 3, ZW + 0.01), (0, 0, 0), "pane")
    # the candle: a brass saucer with a ring to carry it by, a stub of wax
    cx, cz = CAND
    cyl(1, (cx, 0.0025, cz), 0.031, 0.0025, BRASS, "brass")
    cyl(1, (cx, 0.0065, cz), 0.0335, 0.0015, BRASS, "brass")
    cyl(1, (cx, 0.014, cz), 0.0150, 0.008, BRASS, "brass")
    cyl(2, (cx - 0.037, 0.011, cz), 0.0085, 0.0018, BRASS, "ring")
    cyl(1, (cx, 0.040, cz), 0.0118, 0.022, (0.95, 0.90, 0.78), "wax")
    for dx, dz, y, h in ((0.0105, -0.005, 0.047, 0.012), (-0.004, -0.011, 0.052, 0.008), (0.006, -0.0105, 0.040, 0.006)):   # drips
        ell((cx + dx, y, cz + dz), (0.0026, h, 0.0026), (0.95, 0.90, 0.78), "wax")
    # three holly berries at the foot of a sprig of fir (the sprig itself is drawn needle by needle: see sprig)
    for x, y, z in ((0.050, 0.0052, -0.094), (0.0585, 0.0050, -0.106), (0.0555, 0.0118, -0.0995)):
        ell((x, y, z), 0.0052, (0.80, 0.07, 0.06), "berry")


# ---------------------------------------------------------------- the globe: base, key, and the village in the water
def base():
    """a turned walnut base with the music box in it; a brass collar holds the glass"""
    x = GX
    ell((x, 0.006, 0), (0.0775, 0.0075, 0.0775), WALNUT, "wood")       # foot
    cyl(1, (x, 0.012, 0), 0.0685, 0.004, WALNUT, "wood")
    cyl(1, (x, 0.030, 0), 0.0700, 0.015, WALNUT, "drum")               # the drum the comb and cylinder are in
    ell((x, 0.047, 0), (0.0750, 0.0050, 0.0750), WALNUT, "wood")       # a bead
    cyl(1, (x, 0.054, 0), 0.0655, 0.004, WALNUT, "wood")
    ell((x, 0.059, 0), (0.0640, 0.0032, 0.0640), BRASS, "brass")       # the collar
    cyl(1, (x, 0.061, 0), 0.0605, 0.0025, BRASS, "brass")
    box((x - 0.016, 0.0235, -0.0712), (x + 0.016, 0.0365, -0.068), BRASS, "plaque")


def key(q):
    """the winding key on the side of the base, turned q radians: a shaft, a shoulder, and a flat brass bow with a
    hole through it, which shows its face and then its edge as it turns"""
    global PR
    keep, PR = PR, []
    cyl(0, KEY + (0.006, 0, 0), 0.0023, 0.0075, BRASS, "brass")
    cyl(0, KEY + (0.0006, 0, 0), 0.0056, 0.0013, BRASS, "brass")        # the plate it comes out of
    ell(KEY + (0.0140, 0, 0), (0.0034, 0.0036, 0.0036), BRASS, "brass")
    ring(KEY + (0.0140 + KEY_R, 0, 0), (0, -math.sin(q), math.cos(q)), KEY_R, KEY_R * 0.50, 0.0017, BRASS, "bow")
    out, PR = PR, keep
    return out


KEY_R = 0.0130                             # the bow of the key

MOUNDS = [((0.0, 0.055, 0.0), (0.084, 0.045, 0.084)), ((0.0, 0.076, 0.026), (0.062, 0.040, 0.040))]


def ground(x, z):
    """how high the snow is at x, z (measured from the globe's axis)"""
    x, z = np.asarray(x, float), np.asarray(z, float)
    y = np.full(np.broadcast(x, z).shape, 0.04)
    for (cx, cy, cz), (rx, ry, rz) in MOUNDS:
        y = np.maximum(y, cy + ry * np.sqrt(np.maximum(1 - ((x - cx) / rx) ** 2 - ((z - cz) / rz) ** 2, 0)))
    return y


def path_x(z):
    """the path from the church door down past the lamp"""
    return 0.004 + 0.0075 * np.sin((z + 0.012) * 62.0)


LIGHTS = []                                # every light in the village, in the order they come on: (place, kind, primitive)


def light(p, kind, prim, glow=1.0):
    LIGHTS.append(dict(p=np.array(p, float), kind=kind, prim=prim, glow=glow))


def house(x, z, w, dp, hw, hr, ridge, col, roofc, wins, door=None, chim=None, snow=True):
    """a house on the hill: one solid for walls and gables, two slabs of roof, two of snow on them,
    a chimney, a door, and windows that are lights"""
    y0 = float(ground(x, z)) - 0.0025
    a, r = (0, 2) if ridge == "z" else (2, 0)
    c, half = np.array([GX + x, y0, z]), np.array([w / 2, 0, dp / 2])
    top = c + (0, hw + hr, 0)
    pl = [(0, -1, 0, -(y0 - 0.014))]
    for ax in (0, 2):
        for s in (-1, 1):
            n = np.zeros(3)
            n[ax] = s
            pl.append((*n, s * c[ax] + half[ax]))
    slopes = []
    for s in (-1, 1):
        n = np.zeros(3)
        n[a], n[1] = s * hr, half[a]
        n /= np.linalg.norm(n)
        slopes.append((n, n @ top, s))
        pl.append((*n, n @ top))
    poly(pl, col, "wall", dict(y0=y0))
    ov = 0.0026
    for i, (n, d, s) in enumerate(slopes):
        n2, d2, _ = slopes[1 - i]
        for lo, hi, inset, colr, tag in ((0, 0.0011, 0, roofc, "roof"), (0.0011, 0.0043, 0.0019, SNOW, "snow")):
            if tag == "snow" and not snow:
                continue
            e, f = np.zeros(3), np.zeros(3)
            e[r], f[a] = 1, s
            poly([(*n, d + hi), (*(-n), -(d + lo) + 1e-5), (*n2, d2 + hi), (*e, c[r] + half[r] + ov), (*(-e), -(c[r] - half[r] - ov)),
                  (*f, s * c[a] + half[a] + ov - inset)], colr, tag)
    zf = z - dp / 2
    if chim:
        hx, hz = chim
        box((GX + x + hx - 0.0022, y0 + hw, z + hz - 0.0022), (GX + x + hx + 0.0022, y0 + hw + hr + 0.0045, z + hz + 0.0022), (0.40, 0.20, 0.14), "wall")
        box((GX + x + hx - 0.0029, y0 + hw + hr + 0.0045, z + hz - 0.0029), (GX + x + hx + 0.0029, y0 + hw + hr + 0.0068, z + hz + 0.0029), SNOW, "snow")
    if door is not None:
        box((GX + x + door - 0.0021, y0 - 0.004, zf - 0.0004), (GX + x + door + 0.0021, y0 + 0.0085, zf + 0.0002), (0.20, 0.10, 0.05), "door")
    for wx, wy, ww, wh in wins:
        k = box((GX + x + wx - ww / 2, y0 + wy - wh / 2, zf - 0.0005), (GX + x + wx + ww / 2, y0 + wy + wh / 2, zf + 0.0002), (0.05, 0.06, 0.10), "win")
        light((GX + x + wx, y0 + wy, zf - 0.003), "win", k)
    return y0


def pine(x, z, h, r):
    """a little fir: three tiers and a trunk, snow on the upper side of each"""
    y0 = float(ground(x, z)) - 0.001
    cyl(1, (GX + x, y0 + 0.15 * h, z), r * 0.16, 0.15 * h, (0.20, 0.11, 0.06), "trunk")
    for yb, rb, ya in ((0.18, 1.0, 0.60), (0.42, 0.76, 0.82), (0.66, 0.52, 1.0)):
        cone((GX + x, y0 + ya * h, z), rb * r, (ya - yb) * h, PINE, "pine", dict(apex=y0 + ya * h, h=(ya - yb) * h, x=GX + x, z=z))


def village():
    """inside the glass: a hill of snow, six houses, a church with a clock, firs, one lamp post, a path"""
    for c, r in MOUNDS:
        ell(np.array(c) + (GX, 0, 0), r, SNOW, "hill")
    W2, WH = 0.0048, 0.0060
    # the houses, in the order their windows light: front left and round
    house(-0.061, -0.014, 0.018, 0.016, 0.013, 0.008, "x", (0.20, 0.36, 0.56), (0.24, 0.12, 0.10), [(0.0035, 0.0075, W2, WH)], door=-0.0045)
    house(-0.025, -0.037, 0.021, 0.018, 0.015, 0.011, "z", (0.64, 0.15, 0.11), (0.22, 0.10, 0.08),
          [(-0.0052, 0.0080, W2, WH), (0.0052, 0.0080, W2, WH), (0, 0.0178, 0.0040, 0.0042)], chim=(0.0058, 0.004))
    house(-0.041, 0.022, 0.024, 0.018, 0.016, 0.010, "x", (0.80, 0.60, 0.26), (0.26, 0.12, 0.09),
          [(-0.0074, 0.0085, W2, WH), (0.0074, 0.0085, W2, WH)], door=0.0, chim=(-0.007, 0.0))
    house(0.029, -0.038, 0.025, 0.018, 0.015, 0.010, "x", (0.82, 0.76, 0.62), (0.30, 0.13, 0.10),
          [(-0.0076, 0.0080, W2, WH), (0.0076, 0.0080, W2, WH)], door=0.0, chim=(0.0075, 0.0))
    house(0.047, 0.024, 0.021, 0.018, 0.016, 0.011, "z", (0.20, 0.44, 0.40), (0.22, 0.10, 0.08),
          [(-0.0052, 0.0085, W2, WH), (0.0052, 0.0085, W2, WH), (0, 0.0185, 0.0040, 0.0042)], chim=(-0.0058, 0.004))
    house(0.063, -0.012, 0.017, 0.016, 0.013, 0.008, "x", (0.58, 0.30, 0.16), (0.24, 0.12, 0.10), [(-0.0035, 0.0075, W2, WH)], door=0.0045)
    # the lamp post where the path turns
    lx, lz = float(path_x(-0.052)) + 0.0065, -0.052
    ly = float(ground(lx, lz))
    cyl(1, (GX + lx, ly + 0.0095, lz), 0.00085, 0.0105, (0.07, 0.07, 0.08), "iron")
    k = box((GX + lx - 0.0023, ly + 0.0195, lz - 0.0023), (GX + lx + 0.0023, ly + 0.0250, lz + 0.0023), (0.16, 0.15, 0.13), "lamp")
    box((GX + lx - 0.0031, ly + 0.0250, lz - 0.0031), (GX + lx + 0.0031, ly + 0.0266, lz + 0.0031), SNOW, "snow")
    light((GX + lx, ly + 0.0222, lz), "lamp", k, 1.6)
    # the church on top of the hill: a nave, a tower with a clock, a spire
    x, z = 0.003, 0.034
    stone = (0.62, 0.57, 0.50)
    y0 = house(x, z, 0.023, 0.028, 0.021, 0.013, "z", stone, (0.20, 0.13, 0.12), [(-0.0074, 0.0105, 0.0034, 0.0085), (0.0074, 0.0105, 0.0034, 0.0085)])
    tz, th, tb = z - 0.017, 0.047, 0.0066
    box((GX + x - tb, y0 - 0.01, tz - tb), (GX + x + tb, y0 + th, tz + tb), stone, "wall", dict(y0=y0))
    box((GX + x - tb - 0.0012, y0 + th, tz - tb - 0.0012), (GX + x + tb + 0.0012, y0 + th + 0.0016, tz + tb + 0.0012), SNOW, "snow")
    hs, bs = 0.026, tb + 0.0004
    apex = np.array([GX + x, y0 + th + 0.0016 + hs, tz])
    pl = [(0, -1, 0, -(y0 + th + 0.0016))]
    for n in ((hs, bs, 0), (-hs, bs, 0), (0, bs, hs), (0, bs, -hs)):
        n = np.array(n, float)
        pl.append((*n, n @ apex))
    poly(pl, (0.16, 0.28, 0.32), "spire", dict(apex=apex[1], h=hs, x=apex[0], z=apex[2]))
    k = box((GX + x - 0.0024, y0 - 0.004, tz - tb - 0.0005), (GX + x + 0.0024, y0 + 0.0100, tz - tb + 0.0002), (0.05, 0.06, 0.10), "win")
    light((GX + x, y0 + 0.004, tz - tb - 0.003), "church", k)
    k = cyl(2, (GX + x, y0 + 0.0365, tz - tb - 0.0002), 0.0043, 0.0005, (0.30, 0.28, 0.24), "clock", dict(c=(GX + x, y0 + 0.0365)))
    light((GX + x, y0 + 0.0365, tz - tb - 0.003), "church", k, 0.7)
    k = ell(apex + (0, 0.0022, 0), 0.0021, (0.5, 0.4, 0.2), "star")
    light(apex + (0, 0.0022, -0.002), "church", k, 1.3)
    # firs
    for x, z, h, r in ((-0.070, 0.016, 0.030, 0.0085), (-0.016, 0.060, 0.040, 0.011), (0.030, 0.058, 0.034, 0.010), (0.072, 0.018, 0.030, 0.0085),
                       (-0.047, -0.052, 0.021, 0.0068), (0.052, -0.054, 0.019, 0.0062), (-0.020, 0.006, 0.026, 0.0075), (0.024, 0.004, 0.023, 0.0068),
                       (-0.004, -0.062, 0.013, 0.0045)):
        pine(x, z, h, r)


def build():
    global PR
    PR = []
    sill()
    world, PR = PR, []
    base()
    stand, PR = PR, []
    village()
    inner, PR = PR, []
    return world, stand, inner


WORLD, STAND, INNER = build()
NL = len(LIGHTS)
LPOS = np.array([l["p"] for l in LIGHTS])
LGLOW = np.array([l["glow"] for l in LIGHTS])
LPRIM = np.array([l["prim"] for l in LIGHTS])
BALL = ("ell", CG, np.ones(3) * RG, np.zeros(3), "glass", None)
HILL = [p for p in INNER if p[4] == "hill"]
SOLID = [p for p in WORLD if p[4] != "pane"]


class Pose:
    """how the globe stands: rolled and pitched about a point on its foot, and shoved a little.
    Everything inside is worked out in the globe's own coordinates, where it never moved"""

    def __init__(self, roll=0.0, pitch=0.0, shift=(0, 0, 0)):
        cz, sz, cx, sx = math.cos(roll), math.sin(roll), math.cos(pitch), math.sin(pitch)
        self.M = np.array([[cz, -sz, 0], [sz, cz, 0], [0, 0, 1]]) @ np.array([[1, 0, 0], [0, cx, -sx], [0, sx, cx]])
        self.piv = np.array([GX + (0.072 if roll <= 0 else -0.072), 0.0, -0.02 if pitch > 0 else 0.02])
        self.shift = np.array(shift, float)
        self.still = roll == 0 and pitch == 0 and not self.shift.any()

    def loc(self, P):
        return (P - self.piv - self.shift) @ self.M + self.piv

    def dloc(self, D):
        return D @ self.M

    def wor(self, P):
        return (P - self.piv) @ self.M.T + self.piv + self.shift

    def dwor(self, D):
        return D @ self.M.T


# ---------------------------------------------------------------- the night outside
def bokeh():
    """the town down in the valley, out of focus: where each light is (as a direction), how big, what colour"""
    rng = np.random.default_rng(11)
    n = 46
    az = rng.uniform(-0.40, 0.40, n)
    el = -0.035 - 0.36 * rng.random(n) ** 1.25
    rad = rng.uniform(0.0045, 0.0105, n) * (1 + 1.2 * (-el))
    pal = np.array([(1.0, 0.62, 0.24), (1.0, 0.72, 0.36), (1.0, 0.50, 0.16), (1.0, 0.80, 0.52), (0.62, 0.78, 1.0), (1.0, 0.28, 0.16), (0.40, 1.0, 0.55)])
    col = pal[rng.choice(7, n, p=(0.30, 0.24, 0.16, 0.12, 0.10, 0.05, 0.03))]
    return az, el, rad, col * rng.uniform(0.25, 0.80, n)[:, None], rng.random(n) * 6.283


BOKEH = bokeh()


def night(D, t=0.0):
    """what is out there in direction D: sky, a wooded ridge, snowfields going down to a town whose lights are soft discs"""
    el, az = np.arcsin(np.clip(D[:, 1], -1, 1)), np.arctan2(D[:, 0], D[:, 2])
    c = mix((0.026, 0.040, 0.095), (0.006, 0.011, 0.034), smooth(0.0, 0.30, el)[:, None])
    ridge = 0.020 + 0.012 * np.sin(az * 9 + 1.0) + 0.006 * np.sin(az * 23)
    k = az / 0.011
    tooth = ridge + 0.014 * (1 - 2 * np.abs(frac(k) - 0.5)) * (0.4 + hash01(np.floor(k)))
    c[el < tooth] = (0.005, 0.009, 0.018)
    f = el < ridge - 0.012
    field = mix((0.026, 0.038, 0.082), (0.010, 0.016, 0.040), smooth(0.0, -0.42, el)[:, None]) * (0.86 + 0.28 * vnoise(az * 26, el * 44))[:, None]
    c[f] = field[f]
    baz, bel, brad, bcol, bph = BOKEH
    for i in range(len(baz)):
        r = np.hypot((az - baz[i]) * np.cos(el), el - bel[i])
        m = r < brad[i] * 3.2
        if m.any():
            disc = smooth(brad[i], brad[i] * 0.72, r[m]) * (0.80 + 0.20 * np.clip(r[m] / brad[i], 0, 1) ** 2)
            tw = 0.86 + 0.14 * math.sin(2 * math.pi * round(2 + bph[i]) * t / LOOP + bph[i])
            c[m] += (disc + 0.16 * np.exp(-(r[m] / (1.7 * brad[i])) ** 2))[:, None] * bcol[i] * tw
    return c


def frost(P):
    """ice on the pane: thick in the corners, a thin line along the bars. 0 clear .. 1 white"""
    x, y = P[:, 0], P[:, 1]
    dx = np.minimum(np.abs(x - MULL[0]), np.abs(x - MULL[1])) - 0.011
    dy = y - RAIL - 0.004
    inner = (x > MULL[0]) & (x < MULL[1])
    reach = np.where(inner, 0.050, 0.030)
    corner = np.exp(-np.maximum(dx, 0) / reach) * np.exp(-np.maximum(dy, 0) / 0.060)
    edge = 0.55 * np.exp(-np.maximum(dy, 0) / 0.013) + 0.50 * np.exp(-np.maximum(dx, 0) / 0.009)
    a = np.arctan2(dy + 0.01, dx + 0.01)
    fern = 0.5 + 0.5 * np.sin(a * 23 + 5 * vnoise(x * 60, y * 60)) * np.sin(np.hypot(dx, dy) * 420 + 3 * vnoise(x * 150, y * 150))
    n = 0.55 * vnoise(x * 85, y * 85) + 0.45 * vnoise(x * 260 + 9, y * 260)
    return smooth(0.30, 0.74, (1.55 * corner + edge) * (0.36 + 0.50 * n + 0.42 * fern))


def ledge(P):
    """snow lying against the glass outside, drifted up in the corners: how far above it each point is"""
    x, y = P[:, 0], P[:, 1]
    dx = np.minimum(np.abs(x - MULL[0]), np.abs(x - MULL[1]))
    top = RAIL + 0.011 + 0.014 * np.exp(-dx / 0.035) + 0.004 * vnoise(x * 34, 0 * x) + 0.0015 * vnoise(x * 140, 0 * x + 3)
    return y - top


# ---------------------------------------------------------------- paint
def paint_world(P, N, A, TAG):
    """the sill's boards, the painted window frame, wax, brass. Returns colour and how shiny"""
    A = A.copy()
    x, y, z = P.T
    GL = np.zeros(len(P))
    m = TAG == "sill"                                                 # boards running left to right, varnished
    b = np.floor((z + 0.045) / 0.105)
    g = 0.62 * vnoise(x * 9 + b * 13.7, z * 150) + 0.38 * vnoise(x * 34 + b * 5, z * 420)
    knot = np.exp(-(((x - 0.085) / 0.020) ** 2 + ((z + 0.012) / 0.008) ** 2) * 2.2) + np.exp(-(((x + 0.045) / 0.016) ** 2 + ((z + 0.105) / 0.007) ** 2) * 2.2)
    A[m] *= ((0.70 + 0.52 * g) * (0.90 + 0.18 * hash01(b)) * (1 - 0.6 * (np.abs(frac((z + 0.045) / 0.105) - 0.5) > 0.485)) * (1 - 0.45 * knot))[m, None]
    for cx, cz, r, k in ((GX, 0.0, 0.0775, 0.62), (CAND[0], CAND[1], 0.0335, 0.5)):        # the dark where things stand
        d = np.hypot(x - cx, z - cz) - r
        A[m] *= (1 - k * np.exp(-np.maximum(d, 0) / 0.010))[m, None]
    GL[m] = 0.55
    m = TAG == "rail"
    A[m] *= (0.90 + 0.14 * vnoise(x * 30, y * 300 + z * 300))[m, None]
    GL[m] = 0.10
    m = (TAG == "brass") | (TAG == "ring")
    GL[m] = 1.6
    m = TAG == "wax"
    GL[m] = 0.15
    m = TAG == "berry"
    GL[m] = 1.2
    return A, GL


def paint_stand(P, N, A, TAG):
    """the base, in the globe's own coordinates: walnut, turned, with a band of inlay and a little brass plate"""
    A = A.copy()
    x, y, z = P.T
    GL = np.zeros(len(P))
    a = np.arctan2(z, x - GX)
    m = (TAG == "wood") | (TAG == "drum")
    g = 0.6 * vnoise(a * 46, y * 26) + 0.4 * vnoise(a * 110 + 4, y * 70)       # the grain runs up the drum
    A[m] *= (0.86 + 0.30 * g)[m, None]
    GL[m] = 0.9
    m = TAG == "drum"                                                 # inlay: one pale band of maple between two fine lines
    v = (y - 0.030) / 0.0050
    A[m] *= (0.78 + 0.22 * smooth(0.0, 0.006, 0.0455 - y))[m, None]   # dark under the bead
    A[m & (np.abs(v) < 1)] = A[m & (np.abs(v) < 1)] * 0.55 + np.array([0.30, 0.19, 0.09])
    A[m & (np.abs(np.abs(v) - 1.3) < 0.24)] = (0.74, 0.52, 0.22)
    m = (TAG == "brass") | (TAG == "plaque") | (TAG == "bow")
    A[m] *= 0.62
    GL[m] = 0.9
    m = TAG == "bow"
    A[m] *= 1.25
    GL[m] = 1.3
    m = TAG == "plaque"                                               # two engraved lines
    A[m & (np.abs(frac((y - 0.0235) / 0.0045) - 0.5) < 0.16) & (np.abs(x - GX) < 0.0125)] *= 0.42
    return A, GL


def paint_inner(P, N, A, ID):
    """the village: snow with a path trodden in it, firs with white shoulders, the clock's face"""
    A = A.copy()
    x, y, z = P.T
    TAG = ITAG[ID]
    fine = hash01(np.floor(x * 900) + np.floor(y * 900) * 7 + np.floor(z * 900) * 3)
    m = TAG == "hill"
    A[m] *= (0.90 + 0.10 * vnoise(x * 160, z * 160))[m, None]
    d = np.abs(x - GX - path_x(z))
    on = m & (d < 0.0050) & (z < 0.020)                               # trodden down to the cobbles
    A[on] = mix((0.40, 0.25, 0.14), (0.62, 0.43, 0.25), fine[on, None])
    A[m & (d >= 0.0050) & (d < 0.0066) & (z < 0.020)] *= 0.62
    m = TAG == "wall"
    for k in np.unique(ID[m]):
        ex = INNER[k][5]
        if ex:
            j = m & (ID == k)
            A[j & (y < ex["y0"] + 0.0016)] = (0.30, 0.27, 0.26)        # a footing of stone
    A[m] *= (0.90 + 0.14 * hash01(np.floor(y * 640)))[m, None]         # courses of boards
    m = (TAG == "pine") | (TAG == "spire")
    for k in np.unique(ID[m]):
        ex = INNER[k][5]
        j = ID == k
        v = (ex["apex"] - y[j]) / ex["h"]
        a = np.arctan2(z[j] - ex["z"], x[j] - ex["x"])
        white = v < (0.62 if TAG[j][0] == "pine" else 0.50) + 0.20 * np.sin(a * 5 + k) + 0.25 * (fine[j] - 0.5)
        c = A[j] * (0.65 + 0.7 * fine[j, None])
        c[white] = SNOW
        A[j] = c
    return A


# ---------------------------------------------------------------- the story
LOOP, PRE = music.LOOP, music.PRE          # the hand comes PRE seconds before the loop ends: frame 0 is mid-shake
NOTES = [n[0] for n in music.MELODY]
DOWN = [n[0] for n in music.MELODY if n[3] in ("running down", "last note")]
WINS = np.array([l["kind"] == "win" for l in LIGHTS])                  # 14 windows; then the lamp, the door, the clock, the star
T_ON = np.array(NOTES[:NL - 1] + [music.T_BELLS])                      # a light a note: windows, lamp post, church; the star waits for the bells
T_OFF = np.array(DOWN[:12] + [music.T_LAST + k for k in (0.50, 0.0, 0.12, 0.24, 0.72, 0.90)])    # and a window out for every note of the end
T_GLOW = (music.T_BELLS, music.T_DOWN)     # everything lit
BEAT_N = np.arange(int(music.BEATS * 4) + 1) * 0.25
BEAT_T = np.array([music.when(b) for b in BEAT_N])
KEY0 = 0.30                                # how the key's bow stands before anyone winds it
SHUTTER = 1 / 24


def tilt(t):
    """the shake, t seconds after it begins: the globe is tipped over to the right, some seventeen degrees,
    rocks back, and stands still within a second and a half"""
    k = math.exp(-t / 0.30) * (1 - math.exp(-t / 0.02)) * float(1 - smooth(1.1, 1.5, t))
    return (-0.47 * math.sin(2 * math.pi * 1.7 * t + 0.10) * k, 0.07 * math.sin(2 * math.pi * 1.9 * t + 0.9) * k,
            (-0.016 * math.sin(2 * math.pi * 1.7 * t) * k, 0.005 * abs(math.sin(2 * math.pi * 3.4 * t)) * k, 0))


def levels(t):
    """how bright each light in the village is: dark, a flash as its note lights it, a steady glow with a little
    life in it, brighter all together while the bells answer, then out one after another as the spring runs down"""
    i = np.arange(NL)
    since, gone = t - T_ON, t - T_OFF
    on = np.clip(since / 0.05, 0, 1) * (1 + 1.1 * np.exp(-np.maximum(since, 0) / 0.22))
    tw = 0.80 + 0.07 * np.sin(2 * math.pi * (3 + i % 4) * t / LOOP * 4 + i * 2.1)
    peak = 1 + 0.22 * float(smooth(T_GLOW[0], T_GLOW[0] + 0.5, t) * (1 - smooth(T_GLOW[1] - 0.3, T_GLOW[1] + 0.6, t)))
    return on * tw * peak * np.exp(-np.maximum(gone, 0) / 0.22)


def story(t):
    """film seconds -> what is going on. The score in music.py is the clock"""
    t = t % LOOP
    tau = (t + PRE) % LOOP                                               # seconds since the shake
    roll, pitch, shift = tilt(tau)
    wound = sum(float(smooth(c - 0.015, c + 0.075, t)) for c in music.CLICKS) / len(music.CLICKS)     # a click, an eighth of a turn
    played = float(np.interp(t, BEAT_T, BEAT_N)) / music.BEATS           # and the same turn back, slowly, as it plays
    lv = levels(t)
    shine = float(smooth(T_GLOW[0] - 0.15, T_GLOW[0] + 0.5, t) * (1 - smooth(T_GLOW[1] - 0.2, T_GLOW[1] + 1.4, t)))
    cand = 0.90 + 0.07 * math.sin(2 * math.pi * 31 * t / LOOP) + 0.05 * math.sin(2 * math.pi * 73 * t / LOOP + 1) \
        + 0.25 * math.exp(-tau / 0.25) * math.sin(tau * 40)                             # the flame shivers at the jolt
    return dict(t=t, tau=tau, roll=roll, pitch=pitch, shift=shift, key=KEY0 + 2 * math.pi * (wound - played), lv=lv,
                glow=float((lv * LGLOW).sum() / LGLOW.sum()), shine=shine, cand=cand, spring=float(music.spring(t)),
                lean=0.9 * math.sin(2 * math.pi * 9 * t / LOOP) + 3.0 * math.exp(-tau / 0.3) * math.sin(tau * 30))


# ---------------------------------------------------------------- the snow in the water
NF, NP = 700, 800                          # flakes that drift, and the heavier glitter that only the shake lifts


def flock():
    """every flake's own numbers: where the shake throws it, how long that takes, how fast it sinks, how it turns"""
    rng = np.random.default_rng(29)
    v = rng.normal(size=(NF * 3, 3))
    v = v / np.linalg.norm(v, axis=1, keepdims=True) * (rng.random((NF * 3, 1)) ** (1 / 3)) * (RG * 0.93)
    v = v[v[:, 1] + CG[1] > ground(v[:, 0], v[:, 2]) + 0.012][:NF]
    rho, th, y = np.hypot(v[:, 0], v[:, 2]), np.arctan2(v[:, 2], v[:, 0]), v[:, 1] + CG[1]
    arm = rng.random(NF) < 0.62                                         # most of them ride three arms of the swirl
    th = np.where(arm, rng.integers(0, 3, NF) * 2.094 + 30 * rho + 14 * (y - 0.12) + rng.normal(0, 0.30, NF), th)
    rho2, th2 = 0.078 * np.sqrt(rng.random(NP)), rng.random(NP) * 6.283                  # the plume: low over the roofs
    y2 = ground(rho2 * np.cos(th2), rho2 * np.sin(th2)) + 0.004 + 0.052 * rng.random(NP) ** 1.4
    n = NF + NP
    return dict(rho=np.r_[rho, rho2], th=np.r_[th, th2], y=np.r_[y, y2], rise=np.r_[rng.uniform(0.22, 0.75, NF), rng.uniform(0.10, 0.50, NP)],
                sink=np.r_[0.0050 + 0.021 * rng.random(NF) ** 1.6, rng.uniform(0.014, 0.040, NP)],
                spin=rng.uniform(2.6, 5.4, n) * (0.6 + 5.0 * np.r_[rho, rho2]), ph=rng.random(n) * 6.283, sway=rng.integers(1, 4, n),
                size=rng.uniform(0.00030, 0.00058, n) * np.where(rng.random(n) < 0.10, 1.6, 1.0) * np.r_[np.ones(NF), np.full(NP, 0.85)])


FLOCK = flock()
SPIN_T = 3.6                               # how long the water keeps turning


def flakes(t):
    """where every flake is, t seconds after the shake (in the globe's own coordinates), and whether it is still afloat"""
    f = FLOCK
    a = np.maximum(t - f["rise"], 0)
    th = f["th"] + f["spin"] * SPIN_T * (1 - np.exp(-np.minimum(t, 60) / SPIN_T)) * 0.5
    y = f["y"] - f["sink"] * a + 0.0016 * np.sin(2 * math.pi * f["sway"] * t / LOOP * 3 + f["ph"]) * (a > 0)
    lim = np.sqrt(np.maximum((RG * 0.95) ** 2 - (np.maximum(y, 0.06) - CG[1]) ** 2, 1e-6))          # the glass keeps them in
    rho = np.minimum(f["rho"] + 0.0020 * np.sin(2 * math.pi * f["sway"] * t / LOOP * 2 + f["ph"] * 1.7), lim)
    x, z = rho * np.cos(th), rho * np.sin(th)
    g = ground(x, z) + 0.0006
    p = np.stack([x, np.maximum(y, g), z], 1)
    return p, y > g


def flakes_at(t):
    """the same, with the throw at the beginning: from where each flake lay at the end of the last loop, up in an arc"""
    p, up = flakes(t)
    k = np.clip(t / FLOCK["rise"], 0, 1)
    if (k < 1).any():
        rest, _ = flakes(LOOP)
        e = (1 - (1 - k) ** 2.6)[:, None]
        p = rest * (1 - e) + p * e
        up = up | (k < 1)
    return p + (GX, 0, 0), up


def snow_in(idx, O, D, far, t, st):
    """the flakes as the bent rays inside the ball see them: every flake a soft point, smeared along where it went
    while the shutter was open. idx says which pixel each ray belongs to. Returns how much flake, and its colour"""
    sub = 16 if t < 1.2 else 4                                         # the throw is fast: more points to a streak
    P, Wt = [], []
    for j in range(sub):
        p, up = flakes_at(max(t - SHUTTER * j / sub, 0.0))
        P.append(p)
        Wt.append(np.where(up, 1.0, 0.0))
    still = np.linalg.norm(P[0] - P[-1], axis=1) < 0.0006              # a flake that hardly moved is one point, not four
    Wt = np.concatenate([np.where(still, (j == 0) * 1.0, w * (1.5 if t < 1.2 else 2.2) / sub) for j, w in enumerate(Wt)])
    P = np.concatenate(P)
    size = np.tile(FLOCK["size"], sub)
    d2c = ((P - POSE.loc(FLAME[None])) ** 2).sum(1)
    col = np.array([0.80, 0.88, 1.0]) * 0.36 + CANDC * (1.3 * st["cand"] * 0.012 / (0.012 + d2c))[:, None]
    for i in np.flatnonzero(st["lv"] > 0.02):                           # and the village's own light on them
        d2 = ((P - LPOS[i]) ** 2).sum(1)
        col += WARM * (st["lv"][i] * LGLOW[i] * 0.9 * 0.00012 / (0.00012 + d2))[:, None]
    col += WARM * 0.15 * st["glow"]
    keep = Wt > 0
    P, Wt, size, col = P[keep], Wt[keep], size[keep], col[keep]
    n = W * H
    GO, GD, GF = np.full((n, 3), np.nan), np.full((n, 3), np.nan), np.zeros(n)
    GO[idx], GD[idx], GF[idx] = O, D, far
    GO2, GD2 = GO.reshape(H, W, 3), GD.reshape(H, W, 3)
    # which pixel's ray passes each flake? Start where it would be seen with no water, then walk the guess
    # across the picture until that pixel's bent ray runs through the flake (Newton, on the rays as they are)
    fx, fy, _ = project(POSE.wor(P))
    cx, cy, _ = project(POSE.wor(CG[None]))
    fx, fy = cx + (fx - cx) * 1.1 - 0.5, cy + (fy - cy) * 1.1 - 0.5
    for it in range(6):
        ix, iy = np.clip(np.round(fx).astype(int), 1, W - 2), np.clip(np.round(fy).astype(int), 1, H - 2)
        o, d = GO2[iy, ix], GD2[iy, ix]
        tt = ((P - o) * d).sum(1)[:, None]
        e = P - o - d * tt
        ax = (GO2[iy, ix + 1] + GD2[iy, ix + 1] * tt - GO2[iy, ix - 1] - GD2[iy, ix - 1] * tt) / 2
        ay = (GO2[iy + 1, ix] + GD2[iy + 1, ix] * tt - GO2[iy - 1, ix] - GD2[iy - 1, ix] * tt) / 2
        a11, a12, a22, b1, b2 = (ax * ax).sum(1), (ax * ay).sum(1), (ay * ay).sum(1), (ax * e).sum(1), (ay * e).sum(1)
        det = a11 * a22 - a12 * a12
        with np.errstate(all="ignore"):
            u, v = np.clip((b1 * a22 - b2 * a12) / det, -8, 8), np.clip((b2 * a11 - b1 * a12) / det, -8, 8)
        bad = ~np.isfinite(u + v)                                       # off the glass: pull the guess in toward the middle
        fx, fy = np.where(bad, cx - 0.5 + (fx - cx + 0.5) * 0.88, ix + u), np.where(bad, cy - 0.5 + (fy - cy + 0.5) * 0.88, iy + v)
    ix, iy = np.round(fx).astype(int), np.round(fy).astype(int)
    alpha, rgb = np.zeros(n), np.zeros((n, 3))
    c2, inv = (P * P).sum(1), 1 / (2 * size * size)
    for dy in (-1, 0, 1):
        for dx in (-1, 0, 1):
            x, y = ix + dx, iy + dy
            ok = (x >= 0) & (x < W) & (y >= 0) & (y < H)
            j = np.where(ok, y * W + x, 0)
            o, d = GO[j], GD[j]
            tt = ((P - o) * d).sum(1)
            d2 = ((P - o) ** 2).sum(1) - tt * tt
            with np.errstate(all="ignore"):
                w = np.exp(-np.maximum(d2, 0) * inv) * ((tt > 0) & (tt < GF[j]) & ok) * Wt
            w = np.nan_to_num(w)
            alpha += np.bincount(j, w, n)
            for k in range(3):
                rgb[:, k] += np.bincount(j, w * col[:, k], n)
    alpha, rgb = alpha[idx], rgb[idx]
    rgb /= np.maximum(alpha, 1e-6)[:, None]
    return np.clip(alpha, 0, 1), rgb


# ---------------------------------------------------------------- light
R0 = 0.115                                 # the candle's light halves in about this far
TOWIN, TOROOM = unit([0.10, 0.55, 0.83]), unit([0.25, 0.45, -0.86])
POSE = Pose()
KEYP = key(KEY0)
SEEN = [np.zeros(0, np.int64), np.zeros(0)]
FLAME_PTS = np.array([(0, 0.004, 0)] + [(0.008 * math.cos(a), 0.004 + 0.010 * math.sin(a * 2 + 1), 0.008 * math.sin(a)) for a in np.arange(8) * 0.785])


def candle(O):
    """how much of the flame each point sees. A flame is not a point: its shadows have soft edges"""
    vis = np.zeros(len(O))
    for off in FLAME_PTS:
        Lj = FLAME + off - O
        dj = np.linalg.norm(Lj, axis=1)
        Lj = fix(Lj / dj[:, None])
        sh = shadowed(O, Lj, dj - 0.016, SOLID)
        Ol, Dl = POSE.loc(O), fix(POSE.dloc(Lj))
        sh |= shadowed(Ol, Dl, dj, STAND + HILL)
        vis += np.where(sh, 0.0, np.where(hit(BALL, Ol, Dl) < dj, 0.62, 1.0))       # glass and water dim it a little
    return vis / len(FLAME_PTS)


def lit(P, N, V, GL, st, shadows=True):
    """light on points in the room: the candle (with shadows, and a shine on varnish and brass), the blue of the night
    through the window, a breath of warm from the room behind us, and whatever the village is giving off"""
    L = FLAME - P
    d2 = (L * L).sum(1)
    d = np.sqrt(d2)
    L = L / d[:, None]
    nl = (N * L).sum(1)
    e = np.clip((nl + 0.12) / 1.12, 0, 1) * R0 * R0 / (R0 * R0 + d2)
    if shadows:
        m = e > 1e-4
        O = P[m] + N[m] * 3e-4
        if POSE.still:                                                    # nothing moves once the globe stands still:
            h = np.round(O * 4e5).astype(np.int64) @ np.array([73856093, 19349663, 83492791])     # remember each point by where it is
            at = np.searchsorted(SEEN[0], h).clip(0, max(len(SEEN[0]) - 1, 0))
            known = SEEN[0][at] == h if len(SEEN[0]) else np.zeros(len(h), bool)
            vis = np.where(known, SEEN[1][at] if len(SEEN[0]) else 0.0, 0.0)
            if not known.all():
                vis[~known] = candle(O[~known])
                K, val = np.r_[SEEN[0], h[~known]], np.r_[SEEN[1], vis[~known]]
                K, first = np.unique(K, return_index=True)
                SEEN[:] = [K, val[first]]
        else:
            vis = candle(O)
        e[m] *= vis
    Hv = unit(L - V)
    spec = np.clip((N * Hv).sum(1), 0, 1) ** 70 * GL * (e > 0) * R0 * R0 / (R0 * R0 + d2) * 3.0
    E = e[:, None] * CANDC * 2.5 * st["cand"]
    E = E + NIGHT * (0.05 + 0.24 * np.clip(N @ TOWIN, 0, 1) ** 1.5)[:, None]
    E += np.array([1.0, 0.72, 0.48]) * (0.030 + 0.16 * np.clip(N @ TOROOM, 0, 1) ** 1.5)[:, None]
    Lg = POSE.wor(CG[None])[0] - P                                        # the village: one warm lamp in the middle of the ball
    g2 = (Lg * Lg).sum(1)
    ng = (N * Lg).sum(1) / np.sqrt(g2)
    E += (np.clip(ng * 0.8 + 0.2, 0, 1) * 0.012 / (0.012 + g2))[:, None] * WARM * 1.9 * st["glow"]
    S = spec[:, None] * CANDC * 2.2 * st["cand"]
    Hg = unit(Lg / np.sqrt(g2)[:, None] - V)                              # and its shine in the varnish
    S += (np.clip((N * Hg).sum(1), 0, 1) ** 40 * GL * 0.012 / (0.012 + g2))[:, None] * WARM * 1.6 * st["glow"]
    S += (GL * (1 - np.clip(-(N * V).sum(1), 0, 1)) ** 4)[:, None] * NIGHT * 0.20 * np.clip(N[:, 1:2], 0, 1)   # the window, in the sill
    return E, S


def shade_world(P, N, ID, V, st, shadows=True):
    """colour of points on the sill and the things on it; the pane shows the night, frost and the snow on the ledge"""
    TAG = WTAG[ID]
    A, GL = paint_world(P, N, WALB[ID], TAG)
    E, S = lit(P, N, V, GL, st, shadows)
    c = A * E + S
    m = TAG == "wax"                                                     # wax glows near the flame
    c[m] += np.array([1.0, 0.50, 0.16]) * (0.95 * np.exp(-np.maximum(0.062 - P[m, 1], 0) / 0.011) * st["cand"])[:, None]
    m = TAG == "pane"
    if m.any():
        Pm = P[m]
        c[m] = night(V[m], st["t"])
        near = CANDC * (0.030 / (0.030 + ((Pm - FLAME) ** 2).sum(1)))[:, None] * st["cand"] * 0.55 + WARM * 0.05 * st["glow"]
        h = ledge(Pm)
        sn = h < 0
        bank = (np.array([0.62, 0.72, 0.95]) * (0.075 + 0.05 * np.clip(1 + h / 0.01, 0, 1))[:, None] + near * 0.75) * (0.9 + 0.2 * vnoise(Pm[:, 0] * 300, Pm[:, 1] * 300))[:, None]
        cm = c[m]
        cm[sn] = bank[sn]
        f = frost(Pm)[:, None]
        sparkle = 1 + 0.5 * (hash01(np.floor(Pm[:, 0] * 760) + np.floor(Pm[:, 1] * 760) * 9) > 0.92)[:, None]
        c[m] = cm * (1 - 0.92 * f) + f * (np.array([0.50, 0.62, 0.90]) * 0.12 + near * 0.9) * sparkle
    return c


def shade_stand(Pl, Nl, ID, Vl, st, prims):
    """the base and the key (worked out in the globe's coordinates, lit in the room's)"""
    TAG = np.array([p[4] for p in prims], dtype=object)[ID]
    A, GL = paint_stand(Pl, Nl, np.array([p[3] for p in prims])[ID], TAG)
    E, S = lit(POSE.wor(Pl), POSE.dwor(Nl), POSE.dwor(Vl), GL, st, False)
    E += np.array([1.0, 0.74, 0.50]) * (0.16 * np.clip(-Nl[:, 2:3], 0, 1) ** 1.5)                    # the room behind us, on the wood
    c = A * E + S * np.where((TAG == "brass") | (TAG == "plaque") | (TAG == "bow"), 1.0, 0.22)[:, None] * np.where(GL[:, None] > 1, A * 1.6, 1.0)
    up = np.clip(Nl[:, 1], 0, 1) * (Pl[:, 1] > 0.05)                    # the collar catches the village's light from above
    return c + A * WARM * (0.6 * st["glow"] * up)[:, None]


def shade_inner(P, N, ID, V, st):
    """the village, in the globe's coordinates: candlelight from the left through the glass, the night from above
    and behind, and every lit window a small lamp on the snow in front of it"""
    A = paint_inner(P, N, IALB[ID], ID)
    TAG = ITAG[ID]
    F = POSE.loc(FLAME[None])[0]
    L = F - P
    d2 = (L * L).sum(1)
    L = L / np.sqrt(d2)[:, None]
    e = np.clip(((N * L).sum(1) + 0.25) / 1.25, 0, 1) * R0 * R0 / (R0 * R0 + d2)
    m = e > 1e-4
    e[m] *= np.where(shadowed(P[m] + N[m] * 2e-4, fix(L[m]), 0.2, INNER), 0.25, 1.0)
    moon = POSE.dloc(unit(np.array([[0.30, 0.62, 0.72]])))[0]
    E = e[:, None] * CANDC * 2.1 * st["cand"] + NIGHT * (0.20 + 0.60 * np.clip(N @ moon, 0, 1) + 0.16 * np.clip(N[:, 1], 0, 1))[:, None]
    E += np.array([1.0, 0.72, 0.48]) * 0.045 * np.clip(-N[:, 2:3], 0, 1)
    lv = st["lv"]
    for i in np.flatnonzero(lv > 0.01):
        Lv = LPOS[i] - P
        v2 = (Lv * Lv).sum(1)
        near = v2 < 0.05 ** 2
        g = np.clip(0.35 + 0.65 * (N[near] * Lv[near]).sum(1) / np.sqrt(v2[near] + 1e-12), 0, 1) * 0.000050 / (0.000050 + v2[near])
        E[near] += (g * (1 - v2[near] / 0.05 ** 2))[:, None] * WARM * 0.95 * lv[i] * LGLOW[i]
    E += WARM * 0.07 * st["glow"]
    c = A * E
    snowy = (TAG == "hill") | (TAG == "snow")                            # snow glitters
    gl = hash01(np.floor(P[:, 0] * 1300) + np.floor(P[:, 1] * 1300) * 5 + np.floor(P[:, 2] * 1300) * 11) > 0.965
    c[snowy & gl] *= 1.7
    on = np.zeros(len(INNER))
    on[LPRIM] = lv
    k = on[ID]
    m = TAG == "win"                                                     # windows: dark glass, or lamplight with a cross bar
    if m.any():
        pr = [INNER[j] for j in ID[m]]
        lo, hi = np.array([p[1] for p in pr]), np.array([p[2] for p in pr])
        u, v = (P[m, 0] - lo[:, 0]) / (hi[:, 0] - lo[:, 0]), (P[m, 1] - lo[:, 1]) / (hi[:, 1] - lo[:, 1])
        bar = (np.abs(u - 0.5) < 0.09) | (np.abs(v - 0.55) < 0.07)
        c[m] = c[m] * 1.5 + np.array([0.02, 0.03, 0.06])
        c[m] += (k[m] * np.where(bar, 0.25, 1.0) * (0.85 + 0.3 * v))[:, None] * np.array([1.0, 0.66, 0.24]) * 2.9
    m = TAG == "lamp"
    c[m] += k[m, None] * np.array([1.0, 0.78, 0.40]) * 3.6
    m = TAG == "star"
    c[m] += k[m, None] * np.array([1.0, 0.80, 0.36]) * 4.0
    m = TAG == "clock"                                                   # a pale face, two hands at ten to two... nearly midnight
    if m.any():
        cx, cy = INNER[int(ID[m][0])][5]["c"]
        dx, dy = P[m, 0] - cx, P[m, 1] - cy
        hand = ((np.abs(dx + 0.0003) < 0.00045) & (dy > -0.0004) & (dy < 0.0032)) | ((np.abs(dy - dx * 1.2) < 0.0005) & (dx > -0.0004) & (dx < 0.0018))
        face = np.where(hand | (np.hypot(dx, dy) > 0.0036), 0.10, 1.0)[:, None]
        c[m] = c[m] * face * 1.6 + (k[m] * face[:, 0])[:, None] * np.array([1.0, 0.86, 0.56]) * 2.4
    return c


WTAG = np.array([p[4] for p in WORLD] + [""], dtype=object)
WALB = np.array([p[3] for p in WORLD] + [np.zeros(3)])
ITAG = np.array([p[4] for p in INNER] + [""], dtype=object)
IALB = np.array([p[3] for p in INNER] + [np.zeros(3)])


def room(R):
    """what the glass reflects of the room behind the camera: dark, a lamp somewhere up on the right, a pale doorway"""
    c = ROOMC * (0.5 + 0.8 * np.clip(0.4 - R[:, 1:2], 0, 1))
    c = c + np.array([1.0, 0.78, 0.50]) * (0.9 * np.exp((R @ unit([0.60, 0.42, -0.68]) - 1) / 0.006))[:, None]
    return c + np.array([0.55, 0.62, 0.85]) * (0.10 * np.exp((R @ HILITE - 1) / 0.03))[:, None]


HILITE = unit([-0.74, 0.60, 0.22])        # a pale doorway behind us: the soft light high on the left of the glass


def hilite(R):
    """that doorway, as the glass shows it: a soft patch with a crisp heart"""
    a = R @ HILITE - 1
    return np.array([0.80, 0.86, 1.0]) * (0.42 * np.exp(a / 0.006) + 0.07 * np.exp(a / 0.05))[:, None]


def see(O, D, st, stand, shadows=False):
    """follow rays that have left the glass (reflected off it, or out through the back) to whatever they reach"""
    T, ID = trace(O, D, WORLD)
    c = room(D)
    Ol, Dl = POSE.loc(O), fix(POSE.dloc(D))
    Tb, IDb = trace(Ol, Dl, stand)
    m = (T < INF) & (T <= Tb)
    if m.any():
        P = O[m] + D[m] * T[m, None]
        c[m] = shade_world(P, normals(WORLD, np.where(m, ID, -1), O + D * np.minimum(T, 9)[:, None])[m], ID[m], D[m], st, shadows)
    m = Tb < T
    if m.any():
        P = Ol[m] + Dl[m] * Tb[m, None]
        c[m] = shade_stand(P, normals(stand, np.where(m, IDb, -1), Ol + Dl * np.minimum(Tb, 9)[:, None])[m], IDb[m], Dl[m], st, stand)
    return c


def globe(idx, Ol, Dl, Ts, st, stand):
    """the glass ball. Each ray that meets it is split: a little bounces off (more at the rim, where it finds the window
    and the candle), the rest bends into the water, where it meets the village, a snowflake, or the far side of the
    ball, and there bends again and goes on to the window behind"""
    t = st["tau"]
    Ps = Ol + Dl * Ts[:, None]
    n = (Ps - CG) / RG
    cos = np.clip(-(Dl * n).sum(1), 0, 1)
    F = 0.035 + 0.965 * (1 - cos) ** 5
    Rl = Dl + 2 * cos[:, None] * n
    Rw, Pw = POSE.dwor(Rl), POSE.wor(Ps)
    refl = see(Pw + POSE.dwor(n) * 2e-4, fix(Rw), st, stand)
    toc = unit(FLAME - Pw)
    ca = (Rw * toc).sum(1)
    glint = CANDC * (9.0 * np.exp((ca - 1) / 0.0012) + 0.55 * np.exp((ca - 1) / 0.02) + 0.05 * np.exp((ca - 1) / 0.25))[:, None] * st["cand"]
    dv = Rw - toc                                                        # the flame itself in the glass: a small warm tongue, taller than wide
    dh = np.hypot(dv[:, 0], dv[:, 2])
    tongue = np.exp(-(dh / 0.050) ** 2 - (dv[:, 1] / 0.150) ** 2)
    sheen = np.array([1.0, 0.66, 0.30]) * (0.20 * np.exp(-(dh * dh + dv[:, 1] ** 2) / 0.32 ** 2) * st["cand"])[:, None]
    # the candle again, small and upside down, in the far wall of the ball
    n2 = n * (-1, -1, 1)
    c2 = ((Dl - 2 * (Dl * n2).sum(1)[:, None] * n2) @ POSE.M.T * toc).sum(1)
    glint += CANDC * (1.3 * np.exp((c2 - 1) / 0.004) + 0.12 * np.exp((c2 - 1) / 0.06))[:, None] * st["cand"]
    D1 = fix(refract(Dl, n, 1 / N_WATER))
    Tin, IDin = trace(Ps, D1, INNER)
    far = -2 * ((Ps - CG) * D1).sum(1)
    buried = np.zeros(len(Ps), bool)                                     # snow lying right against the glass
    for pr in HILL:
        buried |= (((Ps - pr[1]) / pr[2]) ** 2).sum(1) < 1
    inn = (Tin < far) & ~buried
    col = np.zeros((len(Ps), 3))
    if inn.any():
        P = Ps[inn] + D1[inn] * Tin[inn, None]
        N = normals(INNER, np.where(inn, IDin, -1), Ps + D1 * np.minimum(Tin, 1)[:, None])[inn]
        col[inn] = shade_inner(P, N, IDin[inn], D1[inn], st)
    if buried.any():
        hid = np.full(int(buried.sum()), INNER.index(HILL[0]))
        col[buried] = shade_inner(Ps[buried] - n[buried] * 1e-4, n[buried] * 0.5 + (0, 0.5, 0), hid, D1[buried], st) * 0.62
    out = ~inn & ~buried
    if out.any():
        Pe = Ps[out] + D1[out] * far[out, None]
        ne = (Pe - CG) / RG
        back = N_BACK / N_WATER                                          # bend the way out as if the water were thinner
        D0 = unit(D1[out] * (1 - back) + refract(Dl[out], n[out], 1 / N_BACK) * back) if N_BACK != N_WATER else D1[out]
        D2 = refract(D0, -ne, N_BACK)
        col[out] = see(POSE.wor(Pe + ne * 2e-4), fix(POSE.dwor(D2)), st, stand) * np.array([0.86, 0.90, 0.96])
    depth = np.where(inn, Tin, np.where(buried, 0, far))
    col += (NIGHT * 0.020 + WARM * 0.035 * st["glow"])[None] * (depth / (2 * RG))[:, None] ** 1.2          # the water holds a little light
    a, rgb = snow_in(idx, Ps, D1, depth, t, st)
    if t < 1.6:                                                          # in the thick of the throw, let the houses show through
        a = a * np.where(inn & np.isin(ITAG[np.where(inn, IDin, -1)], ("wall", "win", "door", "roof", "lamp", "clock")), 0.38 + 0.62 * float(smooth(0.5, 1.6, t)), 1.0)
    col = col * (1 - a[:, None]) + rgb * a[:, None]
    rim = (1 - cos) ** 3
    col *= (1 - 0.55 * rim ** 1.5)[:, None]                              # thick glass at the edge
    shine = 1 + 0.9 * st["shine"]
    edge = (NIGHT * 0.36 + CANDC * 0.42 * np.clip(-n[:, 0] * 0.8 + 0.35, 0, 1)[:, None] * st["cand"] + WARM * 0.5 * st["glow"]) * (rim ** 2.2)[:, None]
    out = col * (1 - F)[:, None] + (refl * 1.5 + glint) * (F * shine)[:, None] + glint * 0.11 * shine + sheen + hilite(Rw) * (1 + 1.5 * st["shine"]) + edge * shine
    k = np.clip(1.5 * tongue, 0, 1)[:, None]                             # amber over whatever is behind it, white-hot at its heart
    out = out * (1 - 0.92 * k) + np.array([1.0, 0.58, 0.16]) * 1.7 * st["cand"] * k + np.array([1.0, 0.9, 0.7]) * (2.5 * tongue ** 6)[:, None]
    return out, len(np.flatnonzero(a > 0.3))


# ---------------------------------------------------------------- what the camera adds
def splat(img, px, py, col, core=1.0, halo=0.3, ok=None):
    """draw small lights: a bright pixel and a little cross of glow around it"""
    px, py = np.round(px).astype(int), np.round(py).astype(int)
    for dx, dy, w in ((0, 0, core), (1, 0, halo), (-1, 0, halo), (0, 1, halo), (0, -1, halo)):
        x, y = px + dx, py + dy
        k = (x >= 0) & (x < W) & (y >= 0) & (y < H)
        if ok is not None:
            k &= ok
        np.add.at(img, y[k] * W + x[k], (col * w)[k])


def flame(img, st, pane):
    """the candle flame: a teardrop that leans, blue at the wick, with a halo; and its faint double in the window"""
    px, py, _ = project(FLAME)
    for x0, y0, k, sc, only in ((px[0], py[0], 1.0, 1.0, None), (*[v[0] for v in project(FLAME * (1, 1, -1) + (0, 0, 2 * ZW))[:2]], 0.10, 0.62, pane)):
        ys, xs = np.mgrid[int(y0) - 40:int(y0) + 41, int(x0) - 40:int(x0) + 41]
        ok = ((xs >= 0) & (xs < W) & (ys >= 0) & (ys < H)).ravel()
        i = (ys * W + xs).ravel()[ok]
        if only is not None:
            ok2 = only[i]
            i, ok = i[ok2], np.flatnonzero(ok)[ok2]
        v = ((y0 + 5.5 * sc - ys - 0.5) / (15.0 * sc)).ravel()[ok]       # 0 at the wick, 1 at the tip
        dx = (xs + 0.5 - x0).ravel()[ok] - st["lean"] * sc * np.clip(v, 0, 1) ** 2 * 1.6
        wv = 3.3 * sc * np.clip(v, 0, 1) ** 0.42 * np.clip(1 - v, 0, 1) ** 0.75 * 1.75 + 1e-6
        body = np.clip(1.25 - np.abs(dx) / wv, 0, 1) * (v > 0) * (v < 1)
        heat = body * np.clip(0.35 + 1.3 * (1 - np.abs(v - 0.38) * 1.6), 0, 1)
        c = mix((1.0, 0.42, 0.06), (1.0, 0.93, 0.66), np.clip(heat * 1.4 - 0.3, 0, 1)[:, None]) * (heat * 7.5)[:, None]
        c += np.array([0.15, 0.30, 1.0]) * (body * np.clip(1 - v / 0.16, 0, 1) * 1.2)[:, None]
        r2 = dx * dx + ((ys + 0.5 - y0 + 3 * sc).ravel()[ok]) ** 2
        c += CANDC * (0.50 * np.exp(-r2 / (2 * (7 * sc) ** 2)) + 0.10 * np.exp(-r2 / (2 * (19 * sc) ** 2)))[:, None]
        wick = (np.abs(dx) < 0.7) & (v > -0.22) & (v < 0.10)
        img[i] = np.where(wick[:, None] & (k == 1.0), img[i] * 0.25, img[i]) + c * k * st["cand"]


def snow_out(img, t, st, pane, T):
    """snow outside, falling past the glass: the near flakes big and soft and warm from the room, the far ones blue specks"""
    rng = np.random.default_rng(17)
    n = 900
    base = rng.random((n, 3)) * (1.9, 1.5, 3.2) + (-0.95, -0.75, ZW + 0.05)
    base[:, 2] = ZW + 0.05 + 3.2 * rng.random(n) ** 1.8
    ph, turns, sway = rng.random(n) * 6.283, rng.integers(3, 7, n), rng.integers(2, 6, n)       # whole turns: the loop closes
    p = base.copy()
    p[:, 1] = (base[:, 1] - 1.5 * turns * t / LOOP) % 1.5 - 0.75
    p[:, 0] += 0.03 * np.sin(2 * math.pi * sway * t / LOOP + ph)
    px, py, d = project(p)
    ok = (px >= 0) & (px < W - 1) & (py >= 0) & (py < H - 1)
    i = (py.astype(int) * W + px.astype(int)) * ok
    ok &= pane[i]
    dz = p[:, 2] - ZW
    c = np.array([0.34, 0.44, 0.72]) * (0.16 + 0.30 / (1 + dz * 2))[:, None] + (CANDC * 0.50 * st["cand"] + WARM * 0.2 * st["glow"]) * (1 / (1 + (dz / 0.22) ** 2))[:, None]
    near = dz < 0.55
    splat(img, px, py, c, 1.0, 0.0, ok & ~near)
    splat(img, px, py, c, 1.0, 0.42, ok & near)
    return int(ok.sum())


def sprig_bake():
    """a sprig of fir lying in the near right corner, needle by needle: a twig with two side shoots, and along each
    a needle every couple of millimetres, left and right and some standing up. Drawn four times too big and shrunk,
    so each needle is a clean line a dot wide. Returns how much needle is in each pixel, its colour by candle
    and by the night, and the shadow under it"""
    rng = np.random.default_rng(5)
    S = 4
    cov, cand, amb = Image.new("L", (W * S, H * S)), Image.new("RGB", (W * S, H * S)), Image.new("RGB", (W * S, H * S))
    dc, d1, d2 = ImageDraw.Draw(cov), ImageDraw.Draw(cand), ImageDraw.Draw(amb)

    def line(a, b, col, wd):
        px, py, _ = project(np.array([a, b]))
        xy = [(px[0] * S, py[0] * S), (px[1] * S, py[1] * S)]
        mid = (np.array(a) + b) / 2
        k = R0 * R0 / (R0 * R0 + ((mid - FLAME) ** 2).sum()) * 2.6
        dc.line(xy, fill=255, width=wd)
        d1.line(xy, fill=tuple(int(min(255 * c * k, 255)) for c in col), width=wd)
        d2.line(xy, fill=tuple(int(255 * c) for c in col), width=wd)

    def shoot(p0, p1, n, ln, bend):
        ax = unit(np.array(p1) - p0)
        side = unit(np.cross(ax, [0, 1.0, 0]))
        pts = [np.array(p0) + (np.array(p1) - p0) * u + side * bend * math.sin(u * 3.1) for u in np.linspace(0, 1, n)]
        for a, b in zip(pts, pts[1:]):
            line(a, b, (0.30, 0.17, 0.08), 5)
        for i, p in enumerate(pts[1:], 1):
            u = i / (n - 1)
            for s in (-1, 1):
                lift = rng.uniform(0.05, 0.9) if rng.random() < 0.7 else 1.3
                d = unit(ax * rng.uniform(0.55, 0.80) + side * s * math.cos(lift) * 0.75 + np.array([0, 0.75 * math.sin(lift), 0]))
                g = rng.uniform(0.55, 1.25) * (1.25 if lift > 0.6 else 1.0)
                col = np.array((0.10, 0.44, 0.20)) * g if rng.random() > 0.12 else np.array((0.34, 0.62, 0.30))
                line(p, p + d * ln * (1 - 0.45 * u ** 2) * rng.uniform(0.8, 1.1), col, 4)
        line(pts[-1], pts[-1] + ax * ln * 0.7, (0.12, 0.46, 0.22), 4)

    shoot((0.056, 0.0045, -0.100), (0.121, 0.007, -0.079), 27, 0.0125, 0.003)
    shoot((0.078, 0.005, -0.094), (0.100, 0.006, -0.108), 10, 0.0095, 0.001)
    shoot((0.094, 0.006, -0.088), (0.112, 0.008, -0.068), 9, 0.0090, -0.001)
    small = lambda im: np.asarray(im.resize((W, H), Image.BOX), float).reshape(W * H, -1) / 255
    a = small(cov)[:, 0]
    sh = np.asarray(Image.fromarray((a.reshape(H, W) * 255).astype(np.uint8)).transform((W, H), Image.AFFINE, (1, 0, -2.5, 0, 1, -1.5)).resize((W // 2, H // 2), Image.BILINEAR).resize((W, H), Image.BICUBIC), float).ravel() / 255
    return a, small(cand), small(amb), np.clip(sh * 1.5, 0, 1)


SPRIG = []


def sprig(img, st):
    """lay the sprig on the sill: first its shadow, away from the candle, then the needles in the light there is"""
    if not SPRIG:
        SPRIG.extend(sprig_bake())
    a, cand, amb, sh = SPRIG
    img *= (1 - 0.5 * sh * (1 - a))[:, None]
    img *= (1 - a)[:, None]
    img += cand * CANDC * st["cand"] + amb * (NIGHT * 0.30 + np.array([1.0, 0.72, 0.48]) * 0.09 + WARM * 0.25 * st["glow"])


RAYS = []


def rays():
    if not RAYS:
        ys, xs = np.mgrid[0:H, 0:W]
        D = CF + ((xs.ravel() + 0.5 - W / 2) / FOC)[:, None] * CR - ((ys.ravel() + 0.5 - H / 2) / FOC)[:, None] * CU
        D = fix(unit(D))
        T, ID = trace(EYE, D, WORLD)
        RAYS.extend([D, T, ID, normals(WORLD, ID, EYE + D * np.minimum(T, 9)[:, None])])
    return RAYS


INFO = {}
FONT = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf", 9)


def scene(t, readout=True):
    """one 270 x 300 frame at film time t (seconds)"""
    global POSE, KEYP
    st = story(t)
    t = st["t"]
    POSE = Pose(st["roll"], st["pitch"], st["shift"])
    KEYP = key(st["key"])
    stand = STAND + KEYP
    D, Tw, IDw, Nw = rays()
    Ol, Dl = POSE.loc(EYE[None])[0], fix(POSE.dloc(D))
    Tb, IDb = trace(Ol, Dl, stand)
    Ts = hit(BALL, Ol, Dl)
    img = np.zeros((W * H, 3))
    m = (Tw <= Tb) & (Tw <= Ts) & (Tw < INF)                             # the sill, the window, the candle
    img[m] = shade_world(EYE + D[m] * Tw[m, None], Nw[m], IDw[m], D[m], st)
    pane = m & (WTAG[IDw] == "pane")
    m = (Tb < Tw) & (Tb <= Ts)                                           # the base and its key
    P = Ol + Dl * np.minimum(Tb, 9)[:, None]
    img[m] = shade_stand(P[m], normals(stand, np.where(m, IDb, -1), P)[m], IDb[m], Dl[m], st, stand)
    m = (Ts < Tw) & (Ts < Tb)                                            # the glass
    img[m], afloat = globe(np.flatnonzero(m), np.broadcast_to(Ol, (int(m.sum()), 3)), Dl[m], Ts[m], st, stand)
    sprig(img, st)
    flakes_ = snow_out(img, t, st, pane, Tw)
    flame(img, st, pane)
    cx, cy, _ = project(POSE.wor(CG[None]))                              # the lit village, faintly, in the pane behind
    ys, xs = np.divmod(np.flatnonzero(pane), W)
    r2 = (xs - cx[0]) ** 2 + (ys - cy[0] + 4) ** 2
    img[pane] += WARM * (0.030 * st["glow"] * (1 + st["shine"]) * np.exp(-r2 / (2 * 62.0 ** 2)))[:, None]
    if st["shine"] > 0.01:                                               # at the height of the tune the glass throws a star
        gx, gy, _ = project(POSE.wor((CG + RG * unit(HILITE + unit(EYE - CG)))[None]))
        ys, xs = np.mgrid[0:H, 0:W]
        dx, dy = (xs + 0.5 - gx[0]).ravel(), (ys + 0.5 - gy[0]).ravel()
        r2 = dx * dx + dy * dy
        ray = np.exp(-np.minimum(np.abs(dx), np.abs(dy)) ** 2 / 0.5) * np.exp(-r2 / 70.0)
        img += ((np.exp(-r2 / 2.0) * 2.2 + ray * 0.9 + np.exp(-r2 / 30.0) * 0.12) * st["shine"] * (0.85 + 0.15 * math.sin(t * 9)))[:, None] * np.array([1.0, 0.90, 0.70])
    ys, xs = np.mgrid[0:H, 0:W]
    img *= (1 - 0.30 * (((xs - W / 2) / (W / 2)) ** 2 + ((ys - H * 0.45) / (H / 2)) ** 2).ravel() ** 1.3)[:, None].clip(0.4, 1)
    img = (1 - np.exp(-img * 1.75)) ** (1 / 2.2)
    img = img + (img * img * (3 - 2 * img) - img) * 0.35                 # deeper shadows, brighter lights
    img = np.clip(img + (img - img.mean(1, keepdims=True)) * 0.22, 0, 1)  # a touch more colour
    img = (img.reshape(H, W, 3) * 255).astype(np.uint8)
    INFO.update(t=t, lit=int((st["lv"] > 0.05).sum()), windows=int((st["lv"][WINS] > 0.05).sum()), flakes=int(flakes_at(st["tau"])[1].sum()),
                snow=flakes_, spring=st["spring"], key=math.degrees(st["key"]) % 360)
    if readout:
        im = Image.fromarray(img)
        dr = ImageDraw.Draw(im)
        dr.fontmode = "1"
        label = f"windows {INFO['windows']}/{int(WINS.sum())} · flakes {INFO['flakes']} · spring {INFO['spring']:.2f}"
        k = 0.55 + 0.45 * min(st["glow"], 1.0)
        dr.text((6, 4), label, font=FONT, fill=(0, 0, 0))
        dr.text((5, 3), label, font=FONT, fill=(int(255 * k), int(214 * k), int(150 * k)))
        img = np.asarray(im)
    return img


# ---------------------------------------------------------------- the dot-matrix finish
yy, xx = np.mgrid[0:CELL, 0:CELL] + 0.5
DOT = (np.clip(CELL * 0.50 - np.hypot(yy - CELL / 2, xx - CELL / 2), 0, 1) ** 0.8 + 0.07) * 1.5
GRAIN = np.random.default_rng(7).normal(0, 4.0, (6, H * CELL, W * CELL)).astype(np.int16)


def dots(img, i=0):
    """every scene pixel becomes one soft round dot with a dark gap; bright parts bloom; a little grain"""
    s = img.astype(np.float32)
    out = np.empty((H * CELL, W * CELL, 3), np.int16)
    for dy in range(CELL):
        for dx in range(CELL):
            out[dy::CELL, dx::CELL] = s * DOT[dy, dx]
    glow_ = Image.fromarray(np.clip(s * 0.9 - 140, 0, 255).astype(np.uint8)).resize((W // 2, H // 2), Image.BILINEAR)
    out += np.asarray(glow_.resize((W * CELL, H * CELL), Image.BICUBIC), np.int16)
    out += GRAIN[i % 6, ::(1 if i % 12 < 6 else -1)][..., None]
    return np.clip(out, 0, 255).astype(np.uint8)


STILLS = [("1-shake", 0.0), ("2-swirl", 2.45), ("3-village", 4.0), ("4-glow", 10.6), ("5-settled", 17.3), ("6-loop", LOOP - 1 / 30)]

if __name__ == "__main__":                 # python snowglobe.py [outdir] [name ...] -> stills
    out = sys.argv[1] if len(sys.argv) > 1 else os.path.dirname(os.path.abspath(__file__))
    os.makedirs(out, exist_ok=True)
    for name, t in STILLS:
        if len(sys.argv) > 2 and name not in sys.argv[2:]:
            continue
        Image.fromarray(dots(scene(t))).save(os.path.join(out, name + ".png"))
        print(name, t, {k: round(float(v), 2) for k, v in INFO.items()})
