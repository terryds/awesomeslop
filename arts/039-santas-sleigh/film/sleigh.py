# sleigh.py: Christmas Eve from Santa's seat. Reins in two mittens, a team of reindeer ahead, a snowy town below.
# Not pixel art: a tiny 3D renderer in numpy, a cousin of ../032-night-train. The sleigh and the team are boxes,
# ellipsoids and a curved sheet in metres, cast from the driver's eye every frame; the land is a strip of world laid
# along the flight line (a valley, a street, a square, hills, and the same again beyond), cast from wherever the
# sleigh now is, each ray at its own instant inside the shutter. A gift leaves the sleigh on a note, drops into a
# chimney and that house lights. Then every pixel becomes a soft round dot. The clock is the music's: music.py says
# how fast the sleigh flies, which note each gift lands on, and which notes the rest of the town lights on.
import hashlib, math, os, sys, tempfile
import numpy as np
from PIL import Image
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import music

K = int(os.environ.get("SLEIGH_K", "2"))   # 2: the film's 540 x 600 dots; 1: a quick look at half that
W, H, CELL = 270 * K, 300 * K, 4 // K
FOV = 72.0
FOC = (W / 2) / math.tan(math.radians(FOV / 2))
INF = 1e9
UP = np.array([0.0, 1.0, 0.0])
SHUT, SHUT_SNOW = 1 / 60, 1 / 45

# ---------------------------------------------------------------- the score
LOOP = music.LOOP
DROP_T = np.array(music.GIFT_T)            # a gift lands on each of these seconds: fourteen notes of the tune
GLOW_T = np.array(music.GLOW_T)            # the rest of the town takes light on these notes, outwards from the last gift
T_GLOW = music.T_GLOW
FLY, AHEAD = 1.25, 30.0                    # a gift is in the air this long, and lands this far ahead of the sleigh

AMBER = np.array([1.0, 0.70, 0.40])
NIGHT = np.array([0.10, 0.16, 0.34])
MOONC = np.array([0.34, 0.42, 0.66])
WARM = np.array([1.0, 0.72, 0.38])
GOLD = np.array([1.0, 0.72, 0.22])
REDN = np.array([1.0, 0.10, 0.05])
SNOW = (0.80, 0.86, 0.97)
FIR = (0.035, 0.11, 0.07)
STRING = [(1.0, 0.78, 0.42), (1.0, 0.16, 0.10), (1.0, 0.62, 0.12), (0.16, 1.0, 0.30), (1.0, 0.80, 0.46), (0.22, 0.42, 1.0),
          (1.0, 0.62, 0.12), (1.0, 0.25, 0.62)]
HCOL = [(1.0, 0.54, 0.15), (1.0, 0.60, 0.20), (1.0, 0.48, 0.11), (1.0, 0.66, 0.28), (1.0, 0.54, 0.15), (1.0, 0.58, 0.18)]
WALLS = [(0.42, 0.14, 0.10), (0.46, 0.40, 0.30), (0.26, 0.18, 0.13), (0.38, 0.22, 0.14), (0.44, 0.38, 0.30), (0.20, 0.26, 0.34),
         (0.50, 0.46, 0.38), (0.30, 0.12, 0.10)]


def smooth(a, b, x):
    x = np.clip((np.asarray(x, float) - a) / (b - a), 0, 1)
    return x * x * (3 - 2 * x)


def mix(a, b, k):
    return np.asarray(a, float) * (1 - k) + np.asarray(b, float) * k


def hash01(x):
    return np.modf(np.sin(np.asarray(x, float) * 127.1 + 311.7) * 43758.5453)[0] % 1.0


def frac(v):
    return np.modf(v)[0] % 1.0


def vnoise(x, y):
    """smooth value noise"""
    xi, yi = np.floor(x), np.floor(y)
    fx, fy = x - xi, y - yi
    fx, fy = fx * fx * (3 - 2 * fx), fy * fy * (3 - 2 * fy)
    h = lambda i, j: hash01(i + j * 57.0)
    return (h(xi, yi) * (1 - fx) + h(xi + 1, yi) * fx) * (1 - fy) + (h(xi, yi + 1) * (1 - fx) + h(xi + 1, yi + 1) * fx) * fy


def unit(v):
    v = np.asarray(v, float)
    return v / np.linalg.norm(v, axis=-1, keepdims=True)


# ---------------------------------------------------------------- the flight line
# Speed by the clock; then, by metres flown: how the line bends, how high it is. One loop of it ends where the next
# begins, one valley on: the world repeats every TILE, and the town ahead is this town again, still dark.
_VK = np.array(music.SPEED, float)
_AK = np.array([(0, 36), (3.9, 12.0), (5.0, 11.5), (15.9, 11.5), (17.2, 14), (20.2, 44), (22.8, 62), (26.6, 62), (30, 36)], float)     # seconds, metres up
_T = np.arange(0.0, LOOP + 0.005, 0.01)
_ST = np.concatenate([[0], np.cumsum(np.interp(_T[:-1] + 0.005, _VK[:, 0], _VK[:, 1])) * 0.01])
PER = float(_ST[-1])                       # metres in one loop
DS = 0.25
_S = np.arange(0.0, PER, DS)
S_L, S_M, S_R = (float(np.interp(t, _T, _ST)) for t in music.T_BANK)       # the bank over the hills: left from here, right from here, level by here


def csmooth(a, metres, n=2):
    """a running mean round the loop"""
    k = max(int(metres / DS) | 1, 3)
    for _ in range(n):
        a = np.convolve(np.concatenate([a[-k:], a, a[:k]]), np.ones(k) / k, "same")[k:-k]
    return a


def _line():
    turn = math.radians(42)
    kap = np.where((_S >= 80) & (_S < 280), 0.0042 * np.sin(2 * np.pi * (_S - 80) / 200), 0.0)     # the street wanders
    kap = kap - turn / (S_M - S_L) * ((_S >= S_L) & (_S < S_M)) + turn / (S_R - S_M) * ((_S >= S_M) & (_S < S_R))
    kap = csmooth(kap, 30)
    kap -= kap.mean()                                                                  # the heading comes back to where it began
    psi = np.cumsum(kap) * DS
    x, z = np.cumsum(np.sin(psi)) * DS, np.cumsum(np.cos(psi)) * DS
    alt = csmooth(np.interp(np.interp(_S, _ST, _T), _AK[:, 0], _AK[:, 1]), 24)
    v = np.interp(np.interp(_S, _ST, _T), _VK[:, 0], _VK[:, 1])
    bank = csmooth(np.clip(0.62 * np.arctan(2.6 * v * v * -kap / 9.8), -0.60, 0.60), 14)
    climb = csmooth(np.arctan(np.gradient(alt, DS)), 20)
    return psi, x, z, alt, bank, climb


_PSI, _X, _Z, _ALT, _BANK, _CLIMB = _line()
TILE = np.array([_X[-1] + math.sin(_PSI[-1]) * DS, 0.0, _Z[-1] + math.cos(_PSI[-1]) * DS])      # one loop on


def dist(t):
    """film seconds -> metres along the line"""
    t = np.asarray(t, float)
    return np.interp(t % LOOP, _T, _ST) + PER * np.floor(t / LOOP)


speed = music.speed


def _per(a, s):
    return np.interp(np.asarray(s, float) % PER, _S, a, period=PER)


def pose(s):
    """the sleigh at s metres: where it is, and its forward, right and up (it noses up as it climbs, leans into a turn)"""
    s = np.asarray(s, float)
    k = np.floor(s / PER)[..., None]
    P = np.stack([_per(_X, s), _per(_ALT, s), _per(_Z, s)], -1) + k * TILE
    psi, th, ro = _per(_PSI, s), 0.20 * _per(_CLIMB, s), _per(_BANK, s)
    f = np.stack([np.sin(psi) * np.cos(th), np.sin(th), np.cos(psi) * np.cos(th)], -1)
    r0 = np.stack([np.cos(psi), 0 * psi, -np.sin(psi)], -1)
    u0 = np.cross(f, r0)
    cr, sr = np.cos(ro)[..., None], np.sin(ro)[..., None]
    return P, f, r0 * cr + u0 * sr, u0 * cr - r0 * sr


def at(s, l, y=0.0):
    """a place on the ground: s metres along the line, l metres to its right, y up"""
    s = np.asarray(s, float)
    k = np.floor(s / PER)[..., None]
    psi = _per(_PSI, s)
    return (np.stack([_per(_X, s), 0 * psi, _per(_Z, s)], -1) + k * TILE
            + np.stack([np.cos(psi), 0 * psi, -np.sin(psi)], -1) * np.asarray(l, float)[..., None] + UP * np.asarray(y, float)[..., None])


def street_l(P):
    """for points on the ground of the valley at the origin: metres along the line, and to the right of it"""
    j = np.clip(np.searchsorted(_Z[:int(S_L / DS)], P[..., 2]), 0, int(S_L / DS) - 1)
    return _S[j], (P[..., 0] - _X[j]) * np.cos(_PSI[j])


def gaze(t):
    """where the driver is looking, from the sleigh's own nose: a little into the turn, and down at the town"""
    s = float(dist(t))
    ro, cl = float(_per(_BANK, s)), float(_per(_CLIMB, s))
    return -0.15 * ro, math.radians(-12.5) - 0.15 * cl


class Cam:
    """the eye at time t: in the world, and inside the sleigh (x right, y up, z ahead, metres from the eye)"""

    def __init__(self, t):
        self.t, self.s = t, float(dist(t))
        self.E, self.f, self.r, self.u = pose(self.s)
        gy, gp = gaze(t)
        self.Fs = np.array([math.cos(gp) * math.sin(gy), math.sin(gp), math.cos(gp) * math.cos(gy)])
        self.Rs = unit(np.cross(UP, self.Fs))
        self.Us = np.cross(self.Fs, self.Rs)
        self.B = np.stack([self.r, self.u, self.f])                                    # rows: the sleigh's axes in the world
        self.F, self.R, self.U = self.Fs @ self.B, self.Rs @ self.B, self.Us @ self.B

    def to_sleigh(self, P):
        return (np.asarray(P, float) - self.E) @ self.B.T

    def to_world(self, p):
        return self.E + np.asarray(p, float) @ self.B

    def project(self, p):
        """sleigh points -> pixel x, y, distance from the eye, in front"""
        v = np.atleast_2d(p)
        zc = v @ self.Fs
        z = np.maximum(zc, 1e-3)
        return W / 2 + FOC * (v @ self.Rs) / z, H / 2 - FOC * (v @ self.Us) / z, np.linalg.norm(v, axis=1), zc > 0.05

    def look(self, P):
        return self.project(self.to_sleigh(P))

    def rays(self, jx, jy):
        ys, xs = np.mgrid[0:H, 0:W]
        D = self.Fs + ((xs + jx - W / 2) / FOC)[..., None] * self.Rs - ((ys + jy - H / 2) / FOC)[..., None] * self.Us
        return fix(unit(D))


# ---------------------------------------------------------------- geometry
PR = []                                    # every primitive: (kind, a, b, colour, tag, group, meta)


def box(lo, hi, col, tag="", grp="", meta=None):
    PR.append(("box", np.array(lo, float), np.array(hi, float), np.array(col, float), tag, grp, meta))


def cyl(ax, c, r, hl, col, tag="", grp="", meta=None):
    PR.append(("cyl", (ax, np.array(c, float)), (r, hl), np.array(col, float), tag, grp, meta))


def ell(c, r, col, tag="", grp="", meta=None):
    PR.append(("ell", np.array(c, float), np.array(r, float) * np.ones(3), np.array(col, float), tag, grp, meta))


def cone(apex, r, h, col, tag="", grp="", meta=None):
    """point up, round base of radius r, h below the point"""
    PR.append(("cone", np.array(apex, float), (r, h), np.array(col, float), tag, grp, meta))


def hull(N, d, col, tag, grp, meta, bc, br):
    """a convex solid: everything on the inner side of a few planes N.p <= d"""
    PR.append(("hull", np.array(N, float), np.array(d, float), np.array(col, float), tag, grp, dict(meta or {}, bc=np.array(bc, float), br=br)))


def obox(c, axes, half, col, tag="", grp="", meta=None):
    """a box turned any way: centre, three axes, three half sizes"""
    A, c, half = np.array(axes, float), np.array(c, float), np.array(half, float)
    hull(np.vstack([A, -A]), np.concatenate([A @ c + half, -(A @ c) + half]), col, tag, grp, meta, c, float(np.linalg.norm(half)))


def turned(o, M, kind, a, b, col, tag="", grp="", meta=None):
    """a primitive made at the origin of its own frame, then put at o with its axes the rows of M"""
    PR.append(("xf", (kind, a, b), (np.array(o, float), np.array(M, float)), np.array(col, float), tag, grp, meta))


def axes_z(d):
    """a frame whose z runs along d"""
    c = unit(d)
    a = unit(np.cross(UP, c) if abs(c[1]) < 0.99 else np.cross([1.0, 0, 0], c))
    return np.stack([a, np.cross(c, a), c])


def rot_x(a):
    return np.array([[1, 0, 0], [0, math.cos(a), math.sin(a)], [0, -math.sin(a), math.cos(a)]])


def rot_y(a):
    return np.array([[math.cos(a), 0, -math.sin(a)], [0, 1, 0], [math.sin(a), 0, math.cos(a)]])


def fix(D):
    return np.where(np.abs(D) < 1e-7, 1e-7, D)


# the sleigh's front: a red sheet bowed round the driver, z = Z0 - C x^2 + Q (y - Y0), its top edge a shallow U
DZ0, DC, DQ, DY0, DK, DXM = 1.02, 0.62, 0.30, -0.87, 0.36, 1.25


def dash_top(x):
    return DY0 + DK * x * x + 0.05 * np.exp(-(x / 0.16) ** 2)                          # a small crest in the middle


def dash_z(x, y):
    return DZ0 - DC * x * x + DQ * (y - DY0)


def hit(pr, O, D):
    """distance along each ray O + t D to one primitive (INF where it misses)"""
    kind, a, b = pr[:3]
    if kind == "xf":
        o, M = b
        return hit(a, (O - o) @ M.T, fix(D @ M.T))
    if kind == "plane":
        t = (a - O[..., 1]) / D[..., 1]
        return np.where(t > 1e-4, t, INF)
    if kind == "dash":
        A = DC * D[..., 0] ** 2 + 1e-12
        B = D[..., 2] + 2 * DC * O[..., 0] * D[..., 0] - DQ * D[..., 1]
        C = O[..., 2] + DC * O[..., 0] ** 2 - DQ * (O[..., 1] - DY0) - DZ0
        disc = B * B - 4 * A * C
        sq = np.sqrt(np.maximum(disc, 0))
        t = np.full(np.broadcast(A, C).shape, INF)
        for s in (-1, 1):
            tt = (-B + s * sq) / (2 * A)
            x, y = O[..., 0] + tt * D[..., 0], O[..., 1] + tt * D[..., 1]
            t = np.minimum(t, np.where((disc > 0) & (tt > 1e-4) & (np.abs(x) < DXM) & (y < dash_top(x)) & (y > -1.6), tt, INF))
        return t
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
        t = np.full(np.broadcast(dx, ox).shape, INF)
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
    if kind == "xf":
        o, M = b
        return normal(a, (P - o) @ M.T) @ M
    N = np.zeros_like(P)
    if kind == "plane":
        N[:, 1] = 1
        return N
    if kind == "dash":
        N = np.stack([-2 * DC * P[:, 0], np.full(len(P), DQ), -np.ones(len(P))], 1)
    elif kind == "box":
        q = (P - (a + b) / 2) / ((b - a) / 2)
        k = np.abs(q).argmax(1)
        N[np.arange(len(P)), k] = np.sign(q[np.arange(len(P)), k])
    elif kind == "hull":
        return a[(P @ a.T - b).argmax(1)]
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


def bound(pr):
    """a ball round a primitive: centre, radius"""
    kind, a, b = pr[:3]
    if kind == "xf":
        c, r = bound(a + (None, None, None, pr[6]))
        return b[0] + c @ b[1], r
    if kind == "box":
        return (a + b) / 2, np.linalg.norm(b - a) / 2
    if kind == "cyl":
        return a[1], math.hypot(*b)
    if kind == "ell":
        return a, b.max()
    if kind == "cone":
        return a - (0, b[1] / 2, 0), max(b[0], b[1] / 2) * 1.2
    if kind == "hull":
        return pr[6]["bc"], pr[6]["br"]
    return np.zeros(3), 1e6                                        # the ground, the sleigh's front: everywhere


def rects(BC, BR, E, F, R, U, pad=2):
    """the patch of the picture each ball can fall in: x0, x1, y0, y1, and whether it is in the picture at all"""
    v = BC - E
    z, out = v @ F, []
    for a, size, sg in ((v @ R, W, 1.0), (v @ U, H, -1.0)):
        h = np.hypot(a, z)
        ang = np.arctan2(a, z)
        b = np.where(h <= BR, 4.0, np.arcsin(np.clip(BR / np.maximum(h, 1e-9), 0, 1)))
        p0 = size / 2 + sg * FOC * np.tan(np.clip(ang - b, -1.45, 1.45))
        p1 = size / 2 + sg * FOC * np.tan(np.clip(ang + b, -1.45, 1.45))
        out += [np.clip(np.floor(np.minimum(p0, p1)) - pad, 0, size).astype(int), np.clip(np.ceil(np.maximum(p0, p1)) + pad, 0, size).astype(int)]
    return out[0], out[1], out[2], out[3], (out[1] > out[0]) & (out[3] > out[2]) & (z > -BR)


def cast(prims, idx, rc, O, D):
    """the nearest thing along every ray of the picture, each primitive tried only on its own patch"""
    T, ID = np.full((H, W), INF), np.full((H, W), -1)
    x0, x1, y0, y1 = rc[:4]
    per = O.ndim == 3
    for j in idx:
        sl = (slice(y0[j], y1[j]), slice(x0[j], x1[j]))
        t = hit(prims[j], O[sl] if per else O, D[sl])
        Tv = T[sl]
        m = t < Tv
        Tv[m] = t[m]
        ID[sl][m] = j
    P = (O if per else O[None, None]) + D * np.minimum(T, 9000.0)[..., None]
    N = np.zeros_like(P)
    for j in idx:
        sl = (slice(y0[j], y1[j]), slice(x0[j], x1[j]))
        m = ID[sl] == j
        if m.any():
            N[sl][m] = normal(prims[j], P[sl][m])
    return T.ravel(), P.reshape(-1, 3), N.reshape(-1, 3), ID.ravel()


class Set:
    """a list of primitives with what is needed to find them quickly"""

    def __init__(self, prims):
        self.pr = prims
        bb = [bound(p) for p in prims]
        self.BC, self.BR = np.array([b[0] for b in bb]).reshape(-1, 3), np.array([b[1] for b in bb])
        self.COL = np.array([p[3] for p in prims] + [np.zeros(3)])
        names = sorted(set(p[4] for p in prims))
        self.code = {n: i for i, n in enumerate(names)}
        self.TAG = np.array([self.code[p[4]] for p in prims] + [-1])

    def tag(self, ID, *names):
        return np.isin(self.TAG[ID], [self.code[n] for n in names if n in self.code])

    def ids(self, *names):
        return np.flatnonzero(np.isin(self.TAG[:-1], [self.code[n] for n in names if n in self.code]))


# ---------------------------------------------------------------- the sleigh, from the driver's seat
HANDS = [np.array([-0.17, -0.745, 0.74]), np.array([0.16, -0.735, 0.76])]              # the two fists, low in the driver's lap
LANT = np.array([-0.52, -0.79, 0.755])                                                  # the lantern's flame
STROKES = []                                                                           # thin things: (points, width in metres, colour, glow)
GLINTS = []                                                                            # small lights on the sleigh and the team: (point, colour, size)


def stroke(pts, wd, col, glow=0.0):
    STROKES.append((np.array(pts, float), wd, np.array(col, float), glow))


def sag(a, b, drop, n=24):
    u = np.linspace(0, 1, n)[:, None]
    return np.asarray(a) * (1 - u) + np.asarray(b) * u - UP * drop * 4 * u * (1 - u)


def gift(o, M, half, style, grp="fg"):
    turned(o, M, "box", -np.array(half, float), np.array(half, float), [(0.70, 0.06, 0.06), (0.06, 0.38, 0.14), (0.10, 0.22, 0.62), (0.86, 0.84, 0.80)][style % 4],
           "gift", grp, dict(o=np.array(o, float), M=np.array(M, float), half=np.array(half, float), style=style))


def sleigh():
    """what the driver sees of the sleigh: its bowed red front with a gold rail, two sleeves and mittens with the
    reins in them, a brass lantern on a hook, the mouth of the sack and a few presents"""
    PR.append(("dash", None, None, np.array([0.50, 0.035, 0.03]), "dash", "fg", None))
    box((-1.3, -1.9, -0.6), (1.3, -1.7, 1.3), (0.10, 0.05, 0.03), "floor", "fg")
    ell((0.0, -1.62, 0.36), (0.62, 0.40, 0.56), (0.58, 0.05, 0.05), "sleeve", "fg")       # the driver's own red lap
    for sg, h in ((-1, HANDS[0]), (1, HANDS[1])):
        elbow = np.array([sg * 0.33, -1.27, 0.38])
        d = unit(h - elbow)
        M = axes_z(d)
        turned((h + elbow) / 2 - d * 0.03, M, "cyl", (2, np.zeros(3)), (0.072, 0.26), (0.62, 0.05, 0.05), "sleeve", "fg")
        turned(h - d * 0.085, M, "ell", np.zeros(3), np.array([0.084, 0.084, 0.044]), (1.0, 1.0, 0.98), "fur", "fg")
        turned(h, M, "ell", np.zeros(3), np.array([0.062, 0.058, 0.082]), (0.05, 0.30, 0.13), "mitten", "fg", dict(o=h, M=M))
        turned(h + M[0] * -sg * 0.052 + M[1] * 0.025 + d * 0.01, M, "ell", np.zeros(3), np.array([0.027, 0.030, 0.050]), (0.05, 0.30, 0.13), "mitten", "fg",
               dict(o=h, M=M))
    # the lantern: a brass base and cap, a glass with a flame in it, hung from a hook on the rail
    lx, ly, lz = LANT
    cyl(1, (lx, ly - 0.075, lz), 0.058, 0.012, (0.75, 0.52, 0.16), "brass", "fg")
    cyl(1, (lx, ly, lz), 0.046, 0.066, (1, 1, 1), "flame", "fg")
    cyl(1, (lx, ly + 0.072, lz), 0.058, 0.008, (0.75, 0.52, 0.16), "brass", "fg")
    cone((lx, ly + 0.135, lz), 0.060, 0.058, (0.75, 0.52, 0.16), "brass", "fg")
    # the sack, and what is at the top of it
    ell((0.56, -1.27, 0.66), (0.36, 0.50, 0.33), (0.40, 0.25, 0.11), "sack", "fg")
    gift((0.44, -0.80, 0.76), rot_y(0.5) @ rot_x(0.25), (0.105, 0.075, 0.085), 1)
    gift((0.66, -0.76, 0.70), rot_y(-0.3) @ rot_x(-0.2), (0.085, 0.11, 0.085), 3)
    gift((0.56, -0.85, 0.54), rot_y(0.9), (0.09, 0.07, 0.07), 2)


def antler(o, M, sg, col, at_=lambda q: q):
    """one antler: a beam going up, out and back, then forward at the top, and its tines"""
    beam = np.array([(0.05, 0.67, 0.70), (0.12, 0.82, 0.64), (0.22, 1.00, 0.57), (0.29, 1.19, 0.56), (0.28, 1.36, 0.64)])
    u = np.linspace(0, 1, 13)
    cr = np.stack([np.interp(u, np.linspace(0, 1, 5), beam[:, k]) for k in range(3)], 1)
    stroke(o + at_(cr[:5] * (sg, 1, 1)) * BIG_ @ M, 0.046, col)
    stroke(o + at_(cr[4:] * (sg, 1, 1)) * BIG_ @ M, 0.034, col)
    for tine in (((0.07, 0.72, 0.68), (0.10, 0.76, 0.86), (0.08, 0.86, 0.96)), ((0.11, 0.80, 0.65), (0.15, 0.88, 0.82), (0.13, 0.99, 0.90)),
                 ((0.22, 1.00, 0.57), (0.34, 1.10, 0.50), (0.39, 1.24, 0.52)),
                 ((0.29, 1.19, 0.56), (0.39, 1.31, 0.53), (0.41, 1.40, 0.56)), ((0.28, 1.36, 0.64), (0.21, 1.46, 0.73)), ((0.28, 1.36, 0.64), (0.33, 1.49, 0.71))):
        stroke(o + at_(np.array(tine) * (sg, 1, 1)) * BIG_ @ M, 0.026, col)


def gait(ph):
    """how far a leg is thrown out in the flying gallop, 0 tucked to 1 stretched: it hangs at each end, and is quick between"""
    e = 0.5 + 0.5 * math.sin(ph)
    return e * e * (3 - 2 * e)


def swing(deg):
    """a leg bone's direction in the animal's side view: degrees from straight down, forward positive"""
    a = math.radians(deg)
    return np.array([0.0, -math.cos(a), math.sin(a)])


def reindeer(o, M, ph, lead, seed, look=0.0):
    """one reindeer in its own frame (x right, y up, z the way it flies, origin in the middle of its body): a deep
    chest, a barrel, two round haunches, a neck carried high, antlers; legs of two and three bones that reach out
    and tuck under. Returns where its nose is"""
    M = rot_x(0.05 * math.sin(ph - 0.6)) @ M                                           # it rocks as it gallops
    m = dict(o=o, M=M, lead=lead, seed=seed)
    put = lambda c, r, col, tag, R=None: turned(o + np.array(c, float) * BIG_ @ M, (R @ M) if R is not None else M, "ell", np.zeros(3),
                                                np.array(r, float) * BIG_ * np.ones(3), col, tag, "fg", m)
    bone = lambda a, b, r, col, tag: put((a + b) / 2, (r[0], r[1], np.linalg.norm(b - a) / 2 * 1.12), col, tag, axes_z(b - a))
    coat = mix((0.36, 0.21, 0.11), (0.27, 0.16, 0.09), hash01(seed * 3.7))
    pale = (0.80, 0.74, 0.64)
    put((0, 0.00, 0.02), (0.205, 0.235, 0.50), coat, "deer")                            # the barrel
    put((0, -0.03, 0.34), (0.195, 0.265, 0.25), coat, "deer")                           # the chest, deep
    put((0, 0.07, -0.34), (0.175, 0.20, 0.27), coat, "haunch")                          # the croup
    for sg in (-1, 1):
        put((sg * 0.105, -0.02, -0.42), (0.135, 0.225, 0.215), coat, "haunch")          # a round haunch each side
    put((0, 0.17, -0.635), (0.050, 0.085, 0.045), (0.92, 0.89, 0.82), "tail", rot_x(0.5))
    # the neck and the head turn together (the one in front looks round: that is how the driver sees its nose)
    piv = np.array([0, 0.10, 0.44])
    nod = 0.05 * math.sin(ph)
    Ry = rot_y(look)
    hd = lambda q: piv + (np.asarray(q, float) + (0, nod, 0) - piv) @ Ry
    put(hd((0, 0.31 - nod * 0.5, 0.565)), (0.105, 0.125, 0.32), coat, "neck", rot_x(-0.80) @ Ry)
    put(hd((0, 0.08 - nod, 0.60)), (0.135, 0.20, 0.12), (0.74, 0.68, 0.58), "mane", Ry)             # the pale ruff under the throat
    put(hd((0, 0.62, 0.77)), (0.090, 0.100, 0.150), coat, "head", rot_x(0.25) @ Ry)
    put(hd((0, 0.565, 0.915)), (0.058, 0.060, 0.105), mix(coat, pale, 0.40), "head", rot_x(0.22) @ Ry)
    nose = hd((0, 0.548, 1.015))
    put(nose, 0.060 if lead else 0.034, (1, 1, 1) if lead else (0.04, 0.03, 0.03), "rednose" if lead else "nose")
    for sg in (-1, 1):
        put(hd((sg * 0.125, 0.70, 0.66)), (0.075, 0.032, 0.045), coat * 0.8, "head", rot_y(sg * 0.5) @ Ry)          # ears
        antler(o, M, sg, (0.80, 0.72, 0.58), hd)
        # the legs. In front: the forearm, and the cannon that folds back under the chest. Behind: thigh, shank, cannon
        e = gait(ph + sg * 0.30)
        a0 = np.array([sg * 0.115, -0.10, 0.36])
        a1 = a0 + 0.30 * swing(mix(8, 74, e))
        a2 = a1 + 0.29 * swing(mix(-118, 66, e))
        bone(a0 + (0, 0.07, 0), a1, (0.062, 0.075), coat * 0.92, "leg")
        stroke(o + np.array([a1, a2]) * BIG_ @ M, 0.058, coat * 0.62)
        stroke(o + np.array([a2, a2 + 0.07 * swing(mix(-118, 66, e) + 12)]) * BIG_ @ M, 0.066, (0.05, 0.04, 0.04))
        e = gait(ph - 0.55 + sg * 0.30)
        h0 = np.array([sg * 0.115, -0.03, -0.42])
        h1 = h0 + 0.27 * swing(mix(42, -52, e))
        h2 = h1 + 0.25 * swing(mix(-62, -70, e))
        h3 = h2 + 0.23 * swing(mix(14, -78, e))
        bone(h0 + (0, 0.05, 0), h1, (0.085, 0.115), coat * 0.95, "leg")
        bone(h1 - 0.03 * swing(mix(-62, -70, e)), h2, (0.048, 0.058), coat * 0.85, "leg")
        stroke(o + np.array([h2, h3]) * BIG_ @ M, 0.056, coat * 0.62)
        stroke(o + np.array([h3, h3 + 0.07 * swing(mix(14, -78, e) + 12)]) * BIG_ @ M, 0.066, (0.05, 0.04, 0.04))
    for k, a in enumerate(np.linspace(-0.9, 0.9, 3)):                                # bells along the collar
        GLINTS.append((o + np.array([0.20 * math.sin(a), 0.03 + 0.25 * math.cos(a), 0.385]) * BIG_ @ M, GOLD, 0.8 + 0.5 * hash01(seed * 5.1 + k)))
    nose = o + (nose + (0, 0, 0.02) @ Ry) * BIG_ @ M
    if lead:
        GLINTS.append((nose, REDN, -1.0))                                              # (a negative size: the nose, drawn its own way)
    return nose


PAIRS = (3.3, 5.5, 7.7, 9.9)               # metres ahead of the driver: four pairs
LEAD = 12.3                                # and one in front, with a red nose
LOW, LOW_LEAD, APART, BIG_ = 1.30, 0.55, 0.72, 1.15    # the team flies this far under the driver's eye line (the one in front higher), the pairs this far each side of it
STRIDE = 2 * music.BEAT                    # one bound of the gallop to two beats of the bells


def team(cam):
    """nine reindeer, each where the flight line will be when the sleigh gets there, so the team bends through a turn;
    the reins from the two fists, the traces, the pole between the pairs. All in the sleigh's own space"""
    t, spots, nose = cam.t, [], None
    for i, d in enumerate(PAIRS + (LEAD,)):
        P, f, r, u = pose(cam.s + d)
        Md = np.stack([r, u, f]) @ cam.B.T                                             # its axes, seen from the sleigh
        for sg in ((-1, 1) if d != LEAD else (0,)):
            seed = i * 2 + (sg > 0)
            ph = 2 * math.pi * (t / STRIDE + 0.29 * i + 0.13 * sg)
            c = cam.to_sleigh(P - u * ((LOW if d != LEAD else LOW_LEAD) - 0.06 * math.sin(ph + 0.9)) + r * sg * APART)
            look = 0.62 + 0.20 * math.sin(2 * math.pi * 3 * t / LOOP) if d == LEAD else 0.10 * sg * math.sin(2 * math.pi * (5 * t / LOOP + 0.17 * seed))
            n_ = reindeer(c, Md, ph, d == LEAD, seed, look)
            nose = n_ if d == LEAD else nose
            spots.append((i, sg, c, Md))
    leather, brassy = (0.62, 0.30, 0.12), (0.62, 0.44, 0.14)
    col = {sg: [c + np.array([sg2 * 0.0, 0.29, 0.385]) * BIG_ @ Md for i, sg2, c, Md in spots if sg2 in (sg, 0)] for sg in (-1, 1)}
    for sg, h in ((-1, HANDS[0]), (1, HANDS[1])):                                      # the reins: fist, over the rail, to the collars
        x = sg * 0.13
        rail = np.array([x, dash_top(x) + 0.025, dash_z(x, dash_top(x)) + 0.01])
        stroke(sag(h + (0, 0.055, 0.03), rail, 0.012, 10), 0.022, leather)
        pts = [rail] + col[sg]
        for a, b in zip(pts[:-1], pts[1:]):
            stroke(sag(a, b, 0.10 if a is rail else 0.05, 28), 0.022, leather)
    mid = [np.array([0, -1.45, dash_z(0, -1.45) + 0.05])]                              # the pole, from under the sleigh's front
    for i in range(len(PAIRS)):
        cs = [c for j, sg, c, Md in spots if j == i]
        Md = [M for j, sg, c, M in spots if j == i][0]
        m_ = (cs[0] + cs[1]) / 2 + np.array([0, -0.02, 0.36]) * BIG_ @ Md
        mid.append(m_)
        for c in cs:
            stroke(np.array([c + np.array([0, 0.0, 0.385]) * BIG_ @ Md + unit(m_ - c) * 0.25, m_]), 0.022, brassy)
    mid.append(spots[-1][2] + np.array([0, 0.0, -0.55]) * BIG_ @ spots[-1][3])
    for a, b in zip(mid[:-1], mid[1:]):
        stroke(sag(a, b, 0.03, 12), 0.030, brassy)
    return nose


def foreground(cam):
    """everything that rides with the sleigh, at this instant"""
    global PR
    PR, STROKES[:], GLINTS[:] = [], [], []
    sleigh()
    nose = team(cam)
    a = np.linspace(0, 2 * math.pi, 14)                                                # its ring
    brass = (0.62, 0.43, 0.13)
    stroke(LANT + np.stack([0.026 * np.cos(a), 0.158 + 0.026 * np.sin(a), 0 * a], 1), 0.008, brass)
    xr = LANT[0]                                                                       # and a crook on the rail to hang it from: up, over, down
    foot = np.array([xr, dash_top(xr) - 0.01, dash_z(xr, dash_top(xr) - 0.01)])
    top, rad = LANT[1] + 0.20, (foot[2] - LANT[2]) / 2
    a = np.linspace(0, math.pi, 12)
    arc = np.stack([0 * a + xr, top + rad * np.sin(a), foot[2] - rad + rad * np.cos(a)], 1)
    stroke(np.vstack([foot, arc, LANT + (0, 0.180, 0)]), 0.016, brass)
    for a in (0.6, 2.2, 3.8, 5.4):                                                     # the lantern's four thin posts
        stroke([LANT + (0.05 * math.cos(a), -0.066, 0.05 * math.sin(a)), LANT + (0.05 * math.cos(a), 0.066, 0.05 * math.sin(a))], 0.007, (0.30, 0.20, 0.06))
    fg, PR = Set(PR), []
    return fg, nose


def groups(ID, mask):
    """the points of each primitive under a mask, without looking through the whole picture once for each: (primitive, where)"""
    idx = np.flatnonzero(mask)
    if not len(idx):
        return []
    o = idx[np.argsort(ID[idx], kind="stable")]
    ids, a = np.unique(ID[o], return_index=True)
    return list(zip(ids, np.split(o, a[1:])))


def gift_paint(q, N, m):
    """wrapping paper with small dots, a ribbon both ways round. q: points in the box's own frame"""
    h = m["half"]
    A = np.tile(np.array([(0.70, 0.06, 0.06), (0.06, 0.38, 0.14), (0.10, 0.22, 0.62), (0.86, 0.84, 0.80)][m["style"] % 4]), (len(q), 1))
    rib = np.array([(1.0, 0.74, 0.22), (0.80, 0.08, 0.06), (0.85, 0.86, 0.90), (0.75, 0.06, 0.06)][m["style"] % 4])
    s = q / h
    k = np.abs(s).argmax(1)                                                            # which face
    a, b = s[np.arange(len(q)), (k + 1) % 3], s[np.arange(len(q)), (k + 2) % 3]
    A *= (0.82 + 0.30 * (np.hypot(frac(a * 2.5) - 0.5, frac(b * 2.5) - 0.5) < 0.22))[:, None]
    r = (np.abs(a) < 0.20) | (np.abs(b) < 0.20)
    A[r] = rib
    return A, r


def paint_fg(fg, P, N, ID, lit):
    """the sleigh's and the team's surfaces: lacquer and gold leaf, knitted mittens, fur, burlap, hide and harness.
    Returns colour, own light, and how much each point shines like metal"""
    A = fg.COL[ID].copy()
    EM, SH = np.zeros_like(A), np.zeros(len(A))
    x, y, z = P.T
    m = fg.tag(ID, "dash")
    if m.any():
        xm, d = x[m], y[m] - dash_top(x[m])                                             # d: metres below the rail
        c = np.tile(np.array([0.50, 0.035, 0.03]), (len(xm), 1)) * (0.80 + 0.25 * smooth(-0.9, 0.0, d))[:, None]
        gold = d > -0.050                                                              # the rail
        gold |= (d < -0.072) & (d > -0.086)                                            # a pinstripe under it
        for cx in (-0.40, 0.40):                                                       # a scroll each side
            u, v = (xm - cx) * np.sign(cx), d + 0.235
            r, th = np.hypot(u, v), np.arctan2(v, u)
            gold |= (r < 0.135) & (r > 0.02) & (np.abs(frac(r * 9.0 - th / (2 * math.pi)) - 0.5) < 0.13)
        r, th = np.hypot(xm, d + 0.235), np.arctan2(xm, d + 0.235)
        ph = np.abs(frac(th / (math.pi / 3) + 0.5) - 0.5) * (math.pi / 3)                 # a snowflake in the middle: six arms, barbed
        arm = (r * np.sin(ph) < 0.010) & (r < 0.118)
        for rb in (0.054, 0.086):
            arm |= (np.abs(r * np.sin(ph) - (r * np.cos(ph) - rb) * 0.9) < 0.008) & (r * np.cos(ph) > rb) & (r * np.sin(ph) < 0.030)
        gold |= arm | (r < 0.020)
        c[gold] = np.array([0.95, 0.66, 0.20]) * (0.85 + 0.3 * vnoise(xm[gold] * 60, d[gold] * 60))[:, None]
        A[m] = c
        SH[m] = np.where(gold, 1.0, 0.25)
    m = fg.tag(ID, "sleeve")
    A[m] *= (0.85 + 0.2 * vnoise(x[m] * 40, y[m] * 40 + z[m] * 40))[:, None]
    m = fg.tag(ID, "fur")
    A[m] *= (0.72 + 0.4 * vnoise(x[m] * 160, y[m] * 160 + z[m] * 130))[:, None]
    for j, k in groups(ID, fg.tag(ID, "mitten")):                                      # knitted: ribs, and a band of white stitches
        q = fg.pr[j][6]
        l = (P[k] - q["o"]) @ q["M"].T
        c = np.tile(fg.COL[j], (len(k), 1)) * (0.80 + 0.35 * (frac(l[:, 2] / 0.012) < 0.5))[:, None]
        band = np.abs(l[:, 2] + 0.035) < 0.014
        c[band & (frac(np.arctan2(l[:, 1], l[:, 0]) * 3.2) < 0.5)] = (0.85, 0.85, 0.80)
        A[k] = c
    m = fg.tag(ID, "sack")
    A[m] *= (0.70 + 0.35 * ((frac(x[m] / 0.016 + y[m] / 0.016) < 0.5) ^ (frac(z[m] / 0.016 - y[m] / 0.016) < 0.5)) + 0.2 * vnoise(x[m] * 20, y[m] * 20))[:, None]
    for j, k in groups(ID, fg.tag(ID, "gift")):
        q = fg.pr[j][6]
        A[k], r = gift_paint((P[k] - q["o"]) @ q["M"].T, N[k], q)
        SH[k] = 0.5 * r
    m = fg.tag(ID, "brass")
    SH[m] = 1.0
    m = fg.tag(ID, "flame")
    if m.any():
        h = (y[m] - LANT[1]) / 0.066
        core = np.exp(-((x[m] - LANT[0]) / 0.016) ** 2 - ((h + 0.25) / 0.55) ** 2)
        EM[m] = AMBER * (0.50 + 0.15 * h)[:, None] + np.array([1.0, 0.85, 0.5]) * 2.6 * core[:, None]
        A[m] = 0
    for j, k in groups(ID, fg.tag(ID, "deer", "haunch", "leg", "neck", "head", "mane", "tail")):
        q = fg.pr[j][6]
        l = (P[k] - q["o"]) @ q["M"].T / BIG_                                          # the animal's own frame
        c = np.tile(fg.COL[j], (len(k), 1))
        tg = fg.pr[j][4]
        if tg in ("haunch", "leg"):
            c *= (0.78 + 0.30 * smooth(-0.30, 0.20, l[:, 1]) + 0.12 * vnoise(l[:, 0] * 30 + q["seed"], l[:, 1] * 14))[:, None]
            if tg == "haunch":                                                         # the pale patch round the tail
                pale = smooth(0.165, 0.085, np.hypot(l[:, 0] * 1.15, (l[:, 1] - 0.07) * 0.9)) * smooth(-0.45, -0.56, l[:, 2])
                c = c * (1 - 0.55 * pale[:, None]) + np.array([0.86, 0.81, 0.72]) * 0.55 * pale[:, None]
        elif tg == "deer":
            c *= (0.80 + 0.30 * smooth(-0.25, 0.20, l[:, 1]) + 0.12 * vnoise(l[:, 0] * 30 + q["seed"], l[:, 2] * 14))[:, None]    # darker belly, hair
            pad = (np.abs(l[:, 2] - 0.02) < 0.27) & (l[:, 1] > 0.09)                                                          # a red saddle cloth, gold-edged
            edge = pad & ((np.abs(l[:, 2] - 0.02) > 0.225) | (l[:, 1] < 0.125))
            c[pad] = (0.62, 0.05, 0.05)
            c[edge] = (0.95, 0.68, 0.22)
            star = pad & (np.hypot(l[:, 0], l[:, 2] - 0.02) < 0.075)
            c[star] = (0.95, 0.68, 0.22)
            girth = np.abs(l[:, 2] - 0.02) < 0.035
            c[girth & ~pad] = (0.50, 0.05, 0.05)
            coll = np.abs(l[:, 2] - 0.385) < 0.045                                                                            # the collar
            c[coll] = (0.66, 0.05, 0.05)
            SH[k[edge | star]] = 0.8
        elif tg == "neck":
            coll = np.abs(l[:, 2] - 0.385) < 0.045
            c[coll] = (0.66, 0.05, 0.05)
            c[~coll] *= (0.85 + 0.2 * vnoise(l[~coll, 0] * 30, l[~coll, 1] * 14))[:, None]
        A[k] = c
    m = fg.tag(ID, "rednose")
    EM[m] = REDN * 4.0 + np.array([1.0, 0.5, 0.3]) * 1.5
    A[m] = 0
    return A, EM, SH


def light_fg(cam, P, N, D, nose, glow):
    """the light on the sleigh and the team: the night sky, the moon, the lantern, the red nose, the town below"""
    Ms = MOON @ cam.B.T
    E = NIGHT * (0.16 + 0.12 * np.clip(N[:, 1:2], -1, 1)) + MOONC * 0.55 * np.clip(N @ Ms, 0, 1)[:, None]
    E += MOONC * 0.10 * np.clip(0.3 + N @ Ms, 0, 1)[:, None]
    L = LANT - P
    d2 = (L * L).sum(1)
    nl = (N * L).sum(1) / np.sqrt(d2 + 1e-9)
    E += (np.clip((nl + 0.45) / 1.45, 0, 1) * (0.20 / (0.10 + d2) + 0.26 / (1 + d2 / 30.0)))[:, None] * AMBER       # near, and a soft reach along the team
    L2 = nose - P
    d2n = (L2 * L2).sum(1)
    E += (np.clip(((N * L2).sum(1) / np.sqrt(d2n + 1e-9) + 0.5) / 1.5, 0, 1) * 1.1 / (0.5 + d2n))[:, None] * REDN
    E += glow * np.clip(0.25 - N[:, 1:2], 0, 1.25)                                     # the town's light, from under
    Hv = unit(unit(L) - D)                                                             # a glint off lacquer and gold
    spec = np.clip((N * Hv).sum(1), 0, 1) ** 40 * 1.6 / (0.25 + d2)
    Hm = unit(Ms - D)
    spec += np.clip((N * Hm).sum(1), 0, 1) ** 30 * 0.9
    return E, spec


# ---------------------------------------------------------------- the land below
LIGHTS, SPRITES, HALOS, CHIMS = [], [], [], []   # lamps that light the snow; bulbs; glows; chimneys (top, when lit, smoking)
TON = [-99.0]                              # things made while this is set stay dark until that second
HILLS = []                                 # (centre x, z, radius x, z, height)
OFF = [np.zeros(3), 0]                     # where the valley being built lies, and which one it is


def light(p, col, k=1.0):
    LIGHTS.append((np.array(p, float), np.array(col, float) * k, TON[0]))


def sprite(p, col, k=1.0, kind=3, dt=0.0):
    SPRITES.append((np.array(p, float), np.array(col, float) * k, kind, TON[0] + dt))


def halo(p, col, size):
    HALOS.append((np.array(p, float), np.array(col, float), size, TON[0]))


def since(ton, t):
    """a light that comes on with a note: dark before it, a flash on it, then steady"""
    d = t - np.asarray(ton, float)
    return (d >= 0) * (1 + 2.2 * np.exp(-np.maximum(d, 0) / 0.30))


def ground(x, z):
    """how high the land is: flat in the valley, hills at its ends"""
    h = np.zeros(np.broadcast(x, z).shape)
    for k in (-1, 0, 1, 2):
        for cx, cz, rx, rz, hh in HILLS:
            q = 1 - ((x - cx - k * TILE[0]) / rx) ** 2 - ((z - cz - k * TILE[2]) / rz) ** 2
            h = np.maximum(h, -hh + 2 * hh * np.sqrt(np.maximum(q, 0)))
    return h


def pine(c, h, r, n=4, trunk=True):
    c = np.array(c, float)
    if trunk:
        cyl(1, c + (0, h * 0.10, 0), 0.07 * r + 0.05, h * 0.10, (0.10, 0.07, 0.05), "trunk")
    for i in range(n):
        f = i / n
        yb, ya = h * (0.14 + 0.76 * f * 0.86), h * (0.14 + 0.86 * (0.42 + 0.58 * (i + 1) / n))
        cone(c + (0, ya, 0), r * (1 - 0.72 * f), ya - yb, FIR, "pine")


def lamp(c, h=4.4, k=13.0):
    c = np.array(c, float)
    cyl(1, c + (0, h / 2, 0), 0.07, h / 2, (0.05, 0.05, 0.06), "post")
    ell(c + (0, h + 0.14, 0), (0.24, 0.20, 0.24), (1, 1, 1), "lampglass")
    ell(c + (0, h + 0.34, 0), (0.28, 0.08, 0.28), SNOW, "cap")
    light(c + (0, h - 0.1, 0), WARM, k)
    halo(c + (0, h + 0.14, 0), WARM, 1.1)
    sprite(c + (0, h + 0.14, 0), WARM, 1.3, 0)


NHOUSE = [0]


def house(c, yaw, w, d, h, rh, style=0, smoke=False, bulbs=True):
    """a house: walls with a door, a wreath on it, a big window with a tree behind it and small ones round the sides;
    a gable roof deep in snow, a chimney. Its front looks along V. All of it dark until TON"""
    c = np.array(c, float)
    U, V = np.array([math.cos(yaw), 0, math.sin(yaw)]), np.array([-math.sin(yaw), 0, math.cos(yaw)])
    seed = NHOUSE[0] = NHOUSE[0] + 1
    col = WALLS[seed % len(WALLS)]
    m = dict(c=c, U=U, V=V, w=w, d=d, h=h, rh=rh, seed=seed, col=np.array(col), ton=TON[0], style=style)
    obox(c + UP * h / 2, [U, UP, V], (w / 2, h / 2, d / 2), col, "house", "", m)
    hu, hv, e = w / 2 + 0.45, d / 2 + 0.6, c + UP * (h - 0.05)
    s1, s2 = unit(V * rh + UP * hv), unit(-V * rh + UP * hv)
    top = e + UP * rh
    hull([s1, s2, -UP, U, -U], [s1 @ top, s2 @ top, -e[1], U @ e + hu, -(U @ e) + hu], SNOW, "roof", "", m, e + UP * rh / 2, math.hypot(hu, hv) + rh)
    if style < 2:
        cu, cv = w * (0.24 if seed % 2 else -0.24), -d * 0.14
        ct = h + rh * (1 - abs(cv) / hv) + 1.15                                        # the chimney's top
        m["chim"] = c + U * cu + V * cv + UP * ct
        obox(c + U * cu + V * cv + UP * (ct - 1.3), [U, UP, V], (0.48, 1.3, 0.48), (0.30, 0.17, 0.13), "chimney", "", m)
        obox(c + U * cu + V * cv + UP * (ct + 0.07), [U, UP, V], (0.56, 0.08, 0.56), SNOW, "chimcap", "", m)
        CHIMS.append((m["chim"], TON[0], smoke, seed))
        halo(m["chim"] + UP * 0.2, GOLD, 0.55)
    front = c + V * (d / 2)
    AMB = (1.0, 0.60, 0.24)
    light(front + V * 3.4 + UP * 0.9, AMB, 6.5)                                        # the windows' light on the snow, front and back
    light(c - V * (d / 2 + 2.6) + UP * 0.9, AMB, 3.4)
    for sg in (-1, 1):
        light(c + U * sg * (w / 2 + 2.4) + UP * 0.9, AMB, 2.6)
    halo(front + V * 0.4 + UP * 1.6, AMB, 2.3)
    if style == 0:
        du = w * 0.24
        sprite(front + U * du + V * 0.12 + UP * 2.45, WARM, 1.6, 0)                    # a lamp over the door
        halo(front + U * du + V * 0.15 + UP * 1.55, (0.45, 1.0, 0.40), 0.36)           # and the wreath's own glow
    if bulbs:
        for sgn in (-1, 1):                                                            # a string of bulbs along each eave: they run on, one by one
            for i, u in enumerate(np.arange(-hu, hu + 0.01, 0.70)):
                sprite(e + U * u + V * sgn * (hv + 0.05) + UP * (-0.14 - 0.10 * abs(math.sin(i * 1.57))), STRING[(i + seed) % 8], 1.0, 3, 0.10 + 0.035 * i)
    return m


def church(c, yaw):
    U, V = np.array([math.cos(yaw), 0, math.sin(yaw)]), np.array([-math.sin(yaw), 0, math.cos(yaw)])
    c = np.array(c, float)
    m = house(c, yaw, 17, 9, 7.5, 5.0, 2, bulbs=False)
    tw = c + U * 10.4
    obox(tw + UP * 8.5, [U, UP, V], (2.4, 8.5, 2.4), (0.44, 0.40, 0.34), "tower", "", dict(c=tw, U=U, V=V, ton=TON[0]))
    for k in range(4):                                                                 # a spire of four snowy faces
        a = k * math.pi / 2
        n_ = unit((U * math.cos(a) + V * math.sin(a)) * 9.0 + UP * 2.6)
        (PLN.append((n_, n_ @ (tw + UP * 26.0))))
    hull([p[0] for p in PLN[-4:]] + [-UP], [p[1] for p in PLN[-4:]] + [-17.0], SNOW, "spire", "", None, tw + UP * 21.5, 6.0)
    sprite(tw + UP * 26.3, (1.0, 0.85, 0.45), 3.5, 9)
    halo(tw - V * 2.5 + UP * 12.5, WARM, 1.2)
    light(tw + UP * 9 + U * 5, WARM, 14.0)
    return m


PLN = []
BIG = [(1.6, 4.6, 6.4), (4.3, 3.9, 8.9), (7.0, 3.1, 11.2), (9.5, 2.3, 13.3), (11.8, 1.45, 15.2)]


def big_tree(C):
    """the tree in the square: its lights run up it in a spiral, then the star"""
    cyl(1, C + UP * 1.0, 0.35, 1.0, (0.12, 0.08, 0.06), "trunk")
    for yb, rb, ya in BIG:
        cone(C + UP * ya, rb, ya - yb, (0.03, 0.13, 0.07), "bigfir")
    a, y, i = 0.0, 1.9, 0
    while y < 14.9:
        r = max([rb * (ya - y) / (ya - yb) for yb, rb, ya in BIG if yb <= y <= ya] + [0.3]) + 0.12
        sprite(C + (r * math.cos(a), y + 0.1 * math.sin(i * 2.4), r * math.sin(a)), STRING[i % 8], 1.5, 3, 0.004 * i)
        da = 0.62 / math.hypot(r, 1.5 / (2 * math.pi))
        a, y, i = a + da, y + 1.5 * da / (2 * math.pi), i + 1
    sprite(C + UP * 15.75, (1.0, 0.85, 0.45), 6.0, 9, 0.004 * i)
    halo(C + UP * 15.75, (1.0, 0.80, 0.40), 1.3)
    halo(C + UP * 7.0, (1.0, 0.70, 0.34), 7.0)
    for a in range(4):
        light(C + (6 * math.cos(a * 1.57 + 0.4), 5.0, 6 * math.sin(a * 1.57 + 0.4)), WARM, 30.0)


S_SQ = 400.0                               # the square is this far along
HOUSE_S = np.array([float(dist(t)) + AHEAD for t in DROP_T])       # each house on the street stands where its gift will find it
HOUSE_L = np.array([(-1) ** i * (10.5 + 2.5 * hash01(i * 3.3)) for i in range(len(DROP_T))])
DROPS = []                                 # (when it lands, chimney top) for the valley at the origin


def wave(p):
    """when the light reaches a place, once it starts to spread from the last house of the street: on a note of the big phrase"""
    d = float(np.linalg.norm((np.asarray(p) - at(HOUSE_S[-1], 0.0))[[0, 2]]))
    return float(GLOW_T[min(int(d / 24.0), len(GLOW_T) - 1)])


def valley(k):
    """one valley: hills with a pass, a street of fourteen houses, a square with a tree and a church, the rest of the
    town round it, lamps, pines. k says which valley: the one behind is lit already, the ones ahead wait"""
    off, late = TILE * k, LOOP * k
    OFF[:] = [off, k]
    rng = np.random.default_rng(5)
    put = lambda s, l: at(s, l) + off
    for cx, cz, rx, rz, hh in HILLS:                                                   # the hills
        ell((cx + off[0], -hh, cz + off[2]), (rx, 2 * hh, rz), SNOW, "hill")
    n = 0
    while n < 250:                                                                     # pines on them, thick on the slopes
        x, z = rng.uniform(-330, 330), rng.uniform(-135, 115)
        g = float(ground(x, z))
        s_, l_ = z, x - float(np.interp(z % PER, _S, _X))
        if g < 1.5 and rng.random() < 0.93 or abs(l_) < 9:
            continue
        hgt = rng.uniform(6, 12)
        pine((x + off[0], g - 0.3, z + off[2]), hgt, hgt * rng.uniform(0.22, 0.30), 3, False)
        n += 1
    for i, (s, l) in enumerate(zip(HOUSE_S, HOUSE_L)):                                 # the street: a house for every gift
        TON[0] = DROP_T[i] + late
        sg = 1 if l > 0 else -1
        _, f, r, _ = pose(s)
        a = math.radians(rng.uniform(38, 58))
        V = -f * math.cos(a) - r * sg * math.sin(a)                                    # its front turned to the street, and to whoever flies in
        m = house(put(s, l), math.atan2(-V[0], V[2]), rng.uniform(8.5, 10.5), rng.uniform(6.2, 7.2), 3.1 if i % 3 != 1 else 5.4, 2.5, 0, smoke=i % 4 == 2)
        if k == 0:
            DROPS.append((DROP_T[i], m["chim"], m["c"]))
    TON[0] = -99.0
    for n_, s in enumerate(np.arange(84, S_SQ - 18, 21.0)):                            # street lamps, either side in turn
        lamp(put(s, 4.7 * (1 if n_ % 2 else -1)), 4.4, 9.0)
    for n_, s in enumerate(np.arange(96, S_SQ + 150, 34.0)):                           # and lamps in the lanes behind: a dark town still shows where it is
        lamp(put(s, (22.5 + 6 * hash01(n_ * 1.7)) * (1 if n_ % 2 else -1) + (60 * math.sin(n_ * 2.1) if s > S_SQ + 30 else 0)), 4.2, 7.0)
    C = put(S_SQ, 0.0)                                                                 # the square
    TON[0] = music.T_TREE + late
    big_tree(C)
    TON[0] = music.T_TREE + music.BEAT + late
    church(put(S_SQ + 4, 31.0), math.atan2(*(-pose(S_SQ)[1][[2, 0]] * 1)) + math.pi / 2)
    spots = []
    for j in range(11):                                                                # houses round the square
        b = j * 2 * math.pi / 11 + 0.25
        spots.append((S_SQ + 30 * math.cos(b) * 1.1, 30 * math.sin(b) * 1.15, None))
    for s in np.arange(100, S_SQ - 40, 21.0):                                          # a back row behind each side of the street
        for sg in (-1, 1):
            spots.append((s + rng.uniform(-4, 4), sg * rng.uniform(30, 39), sg))
    for n_, s in enumerate(np.arange(HOUSE_S[-1] + 13.0, S_SQ - 34, 12.5)):            # the street goes on to the square: these take their light from the wave
        spots.append((s, (12.0 + 1.5 * rng.random()) * (-1) ** (n_ + len(HOUSE_S)), (-1) ** (n_ + len(HOUSE_S))))
    for j in range(70):                                                                # and the rest of the town, thinning outwards
        b, r_ = rng.uniform(0, 2 * math.pi), rng.uniform(44, 118) * (1 + 0.5 * rng.random() ** 3)
        spots.append((S_SQ + 55 + r_ * math.cos(b) * 1.25, r_ * math.sin(b), None))
    for j in range(40):                                                                # a few more where the hills begin, and farms up on them
        spots.append((rng.uniform(PER - 190, PER - 10), rng.uniform(-150, 70), None))
    placed = [put(s, l) for s, l in zip(HOUSE_S, HOUSE_L)] + [put(S_SQ + 4, 31.0)] * 3
    for s, l, sg in spots:
        q = put(s, l)
        if min(np.linalg.norm(q - p) for p in placed) < 12.5 or (abs(l) < 9 and s < S_SQ + 14) or ground(q[0], q[2]) > 17.0 \
                or np.linalg.norm(q - put(S_SQ + 4, 31.0)) < 19:
            continue
        placed.append(q)
        q = q + UP * (float(ground(q[0], q[2])) - 0.15 * (ground(q[0], q[2]) > 0))
        TON[0] = wave(q - off) + late
        to = (C - q) if sg is None else -pose(s)[2] * sg
        yaw = math.atan2(-to[0], to[2]) + rng.uniform(-0.5, 0.5)
        house(q, yaw, rng.uniform(8, 10.5), rng.uniform(6, 7.2), 5.4 if rng.random() < 0.3 else 3.1, 2.5, 0, smoke=rng.random() < 0.3,
              bulbs=rng.random() < 0.8)
    TON[0] = -99.0
    for j in range(7):                                                                 # lamps round the square
        b = j * 2 * math.pi / 7 + 0.3
        lamp(put(S_SQ + 14.5 * math.cos(b), 14.5 * math.sin(b)), 5.0, 9.0)
        TON[0] = music.T_TREE + 2 * music.BEAT + late + 0.04 * j
        for i in range(1, 13):                                                         # a string of bulbs from the tree to each
            u = i / 13
            sprite(mix(C + UP * 12.2, put(S_SQ + 14.5 * math.cos(b), 14.5 * math.sin(b)) + UP * 5.0, u) - UP * 4.0 * u * (1 - u), STRING[(i + j) % 8], 1.0, 3, 0.02 * i)
        TON[0] = -99.0
    n = 0
    while n < 70:                                                                      # pines in the gardens and the fields
        s, l = rng.uniform(80, PER - 95), rng.normal() * 70
        q = put(s, l)
        if min(np.linalg.norm(q - p) for p in placed) < 8.5 or (abs(l) < 8 and s < S_SQ + 20) or np.linalg.norm(q - C) < 19:
            continue
        hgt = rng.uniform(5, 10)
        pine(q + UP * (float(ground(q[0], q[2])) - 0.2), hgt, hgt * rng.uniform(0.24, 0.32), 4, True)
        n += 1
    q = put(HOUSE_S[2] - 9, HOUSE_L[2] - 6.5)                                          # somebody built a snowman
    for y, r_ in ((0.5, 0.55), (1.25, 0.40), (1.82, 0.27)):
        ell(q + UP * y, (r_, r_, r_), (0.92, 0.95, 1.0), "snowman")


def build():
    global PR
    PR = []
    HILLS[:] = [(-135, -30, 120, 70, 30), (235, -20, 125, 75, 30), (-40, -62, 90, 42, 13), (70, 70, 60, 34, 9), (-250, 60, 110, 80, 26),
                (290, 50, 110, 90, 24), (-300, -90, 120, 60, 22), (300, -95, 130, 60, 28), (-360, 280, 130, 150, 30), (400, 300, 140, 160, 32)]
    PR.append(("plane", 0.0, None, np.array(SNOW), "snow", "", None))
    for k in (-1, 0, 1, 2):
        valley(k)
    world, PR = PR, []
    return world


def sky(D):
    """night sky by direction: a big low moon in thin cloud, stars, far snowy mountains"""
    el, az = np.arcsin(np.clip(D[:, 1], -1, 1)), np.arctan2(D[:, 0], D[:, 2])
    c = mix(np.array([0.050, 0.080, 0.180]), np.array([0.008, 0.016, 0.055]), np.clip(el / 0.6, 0, 1)[:, None] ** 0.6)
    ang = np.arccos(np.clip(D @ MOON, -1, 1))
    cl = 0.6 * vnoise(az * 3.0 + 3, el * 9.0) + 0.4 * vnoise(az * 8 + 7, el * 21.0)
    cloud = smooth(0.55, 0.90, cl) * smooth(0.03, 0.12, el) * 0.6
    g = 150 * K / 2
    star = (hash01(np.floor(az * g) + np.floor(el * g) * 131.0) > 0.9925) * (1 - cloud) * (el > 0.06)
    c += star[:, None] * (0.25 + 0.75 * hash01(np.floor(az * g) * 3.3 + np.floor(el * g)))[:, None] * np.array([0.8, 0.85, 1.0])
    c += cloud[:, None] * (np.array([0.030, 0.045, 0.085]) + np.array([0.26, 0.28, 0.34]) * np.exp(-ang / 0.25)[:, None])
    c += np.exp(-ang / 0.06)[:, None] * np.array([0.42, 0.46, 0.56]) * 0.7 + np.exp(-ang / 0.25)[:, None] * np.array([0.10, 0.13, 0.20]) * 0.6
    disk = smooth(MOONR * 1.08, MOONR * 0.90, ang)[:, None]
    c = c * (1 - disk) + disk * np.array([1.9, 1.8, 1.5]) * (0.74 + 0.26 * vnoise(az * 90, el * 90))[:, None]
    ridge = lambda a: (0.036 + 0.050 * (1 - np.abs(np.sin(a * 2.3 + 0.7))) ** 1.4 + 0.030 * (1 - np.abs(np.sin(a * 5.3 + 2.0)))
                       + 0.006 * np.sin(a * 23.0 + 1.0))
    r1 = ridge(az)
    m = el < r1
    az2 = az + (r1 - el) * 0.9                                                         # the ridges run down slantwise
    lit = smooth(-0.0015, 0.0015, ridge(az2 + 0.01) - ridge(az2 - 0.01))               # the faces that look at the moon
    rock = mix(np.array([0.030, 0.045, 0.100]), np.array([0.085, 0.110, 0.200]), (lit * (0.55 + 0.45 * vnoise(az * 60 + el * 200, el * 90)))[:, None])
    rock = mix(rock, np.array([0.024, 0.036, 0.078]), smooth(r1 - 0.012, r1 - 0.050, el)[:, None])
    c[m] = rock[m]
    return c


MOON = unit([math.sin(-0.42) * math.cos(0.31), math.sin(0.31), math.cos(-0.42) * math.cos(0.31)])
MOONR = 0.050
SM, SX0, SX1, SZ0 = 0.25, -430.0, 430.0, -190.0   # the baked moon shadows: metres a cell, and the ground they cover
HAZE = np.array([0.020, 0.032, 0.070])


def windows(a, yy, span, q, face, tall):
    """small windows along a wall: which points are glass, which of those have a light behind, and its colour"""
    n = np.maximum(np.floor(span / 2.6), 1)
    ci = np.floor((a / span + 0.5) * n)
    la = (frac((a / span + 0.5) * n) - 0.5) * span / n
    win, on = np.zeros(len(a), bool), np.zeros(len(a), bool)
    e = np.zeros((len(a), 3))
    for fl, (y0, y1) in enumerate(((0.95, 2.15), (3.45, 4.60)) if not tall else ((1.6, 5.6),)):
        if fl and q["h"] < 5:
            break
        w_ = (np.abs(la) < (0.55 if not tall else 0.62)) & (yy > y0) & (yy < y1)
        if tall:
            w_ &= (yy < y1 - 0.6) | (np.hypot(la, yy - (y1 - 0.62)) < 0.62)             # arched
        hh = hash01(q["seed"] * 7.13 + ci * 1.7 + face * 3.1 + fl * 5.3)
        bars = (np.abs(la) < 0.05) | (np.abs(yy - (y0 + y1) / 2) < 0.045)
        o_ = w_ & ~bars & (hh < 0.86)
        e[o_] = np.array(HCOL)[(hh[o_] * 97).astype(int) % len(HCOL)] * (1.3 + 0.7 * hash01(hh[o_] * 31))[:, None]
        win |= w_
        on |= o_
    return win, on, e


def paint_land(L, P, N, ID, t, T):
    """the land's surfaces: drifted snow, the street trodden through it, roofs, walls, windows dark or lit,
    a tree behind the big one, a wreath on the door, snow on the pines"""
    A = L.COL[ID].copy()
    EM = np.zeros_like(A)
    x, y, z = P.T
    near = 1 / (1 + T / 90.0)
    m = L.tag(ID, "snow", "hill")
    if m.any():
        xm, zm, nr = x[m], z[m], near[m]
        k = 0.80 + 0.26 * vnoise(xm / 9.0, zm / 7.0) * nr + 0.16 * vnoise(xm / 1.7, zm / 1.3) * nr ** 2 + 0.10 * (1 - nr)
        kz = np.floor((zm + 190) / TILE[2])                                            # which valley
        q = np.stack([xm - kz * TILE[0], 0 * xm, zm - kz * TILE[2]], 1)
        s_, l_ = street_l(q)
        on = (s_ > 70) & (s_ < S_SQ) & (q[:, 2] > 60)
        road = on & (np.abs(l_) < 3.3)
        k = np.where(road, 0.56 - 0.13 * (np.abs(np.abs(l_) - 1.1) < 0.30) + 0.08 * vnoise(xm * 2.0, zm * 2.0), k)
        k = np.where(on & ~road & (np.abs(l_) < 4.3), k * 1.08, k)                     # banks where it was shovelled
        c0 = at(S_SQ, 0.0)
        sq = np.hypot(q[:, 0] - c0[0], q[:, 2] - c0[2])
        k = np.where(sq < 17.5, 0.60 + 0.10 * vnoise(xm * 1.2, zm * 1.2) - 0.06 * (frac(sq / 2.5) < 0.12), k)
        A[m] *= k[:, None]
        for td, chim, hc in DROPS:                                                     # a ring of gold runs out over the snow from a house as it lights
            age = t - td
            if 0 < age < 1.3:
                rr = np.hypot(xm - hc[0], zm - hc[2])
                R = 5.0 + 26.0 * age ** 0.7
                EM[m] += (np.exp(-((rr - R) / (1.2 + 2.0 * age)) ** 2) * (1 - age / 1.3) ** 1.5 * 0.55)[:, None] * GOLD
    m = L.tag(ID, "pine", "bigfir")
    if m.any():
        sn = hash01(np.floor(x[m] * 2.6) + np.floor(y[m] * 3.4) * 7 + np.floor(z[m] * 2.6) * 3)
        A[m] *= (0.6 + 0.8 * sn)[:, None]
        w = (sn > np.where(L.tag(ID[m], "pine"), 0.46, 0.74)) & (N[m, 1] > -0.5)
        A[np.flatnonzero(m)[w]] = (0.74, 0.81, 0.95)
    EM[L.tag(ID, "lampglass")] = WARM * 3.0
    for j, k in groups(ID, L.tag(ID, "gift")):
        q = L.pr[j][6]
        A[k], r = gift_paint((P[k] - q["o"]) @ q["M"].T, N[k], q)
        EM[k] = A[k] * 0.75 + GOLD * 0.06
    for j, k in groups(ID, L.tag(ID, "house", "roof", "chimney", "chimcap", "tower")):
        q = L.pr[j][6]
        tg = L.pr[j][4]
        v = P[k] - q["c"]
        u, d, yy = v @ q["U"], v @ q["V"], v[:, 1]
        Nk = N[k]
        nu = np.abs(Nk @ q["U"]) > 0.7
        lv = float(since(q["ton"], t))
        if tg == "tower":
            a = np.where(nu, d, u)
            c = np.tile(np.array([0.44, 0.40, 0.34]), (len(u), 1)) * (0.85 + 0.2 * hash01(np.floor(yy / 0.5)))[:, None]
            e = np.zeros_like(c)
            w_ = (np.abs(a) < 0.55) & (yy > 10.5) & (yy < 13.2) & ((yy < 12.7) | (np.hypot(a, yy - 12.7) < 0.55))
            c[w_] = (0.02, 0.03, 0.05)
            e[w_] = np.array([1.0, 0.75, 0.36]) * 1.6
            A[k], EM[k] = c, e * lv
            continue
        if tg == "chimcap":
            hole = (np.abs(u - (P[k] - q["chim"]) @ q["U"] * 0 - (q["chim"] - q["c"]) @ q["U"]) < 0.30) & (np.abs(d - (q["chim"] - q["c"]) @ q["V"]) < 0.30) & (Nk[:, 1] > 0.5)
            c = np.tile(np.array(SNOW), (len(u), 1))
            c[hole] = (0.02, 0.02, 0.02)
            A[k] = c
            EM[k[hole]] = GOLD * 2.5 * math.exp(-max(t - q["ton"], 0) / 0.5) * (t >= q["ton"]) + WARM * 0.25 * (t >= q["ton"])
            continue
        if tg == "chimney":
            A[k] = np.array([0.34, 0.17, 0.12]) * (0.75 + 0.4 * (frac(yy / 0.30) < 0.82) * (frac((u + d) / 0.6 + 0.5 * np.floor(yy / 0.30)) < 0.9))[:, None]
            continue
        if tg == "roof":
            c = np.tile(np.array(SNOW), (len(u), 1)) * (0.88 + 0.12 * vnoise(u * 0.8, d * 2.0))[:, None]
            c[nu] = q["col"] * 0.8
            c[(~nu) & (np.abs(d) > q["d"] / 2 + 0.44)] *= 0.62                         # the eave's edge
            e = np.zeros_like(c)
            if q["style"] < 2:
                att = nu & (np.hypot(d, yy - q["h"] - q["rh"] * 0.36) < 0.48)           # a round window under the gable
                c[att] = (0.02, 0.03, 0.05)
                e[att] = np.array(HCOL[q["seed"] % len(HCOL)]) * 1.2
            A[k], EM[k] = c, e * lv
            continue
        front = (~nu) & (Nk @ q["V"] > 0.7)
        a, span, face = np.where(nu, d, u), np.where(nu, q["d"], q["w"]), np.where(nu, 1 + (u > 0), 3 + (d > 0))
        c = np.tile(q["col"], (len(u), 1)) * (0.85 + 0.2 * hash01(np.floor(yy / 0.22)))[:, None]
        c[yy > q["h"] - 0.25] *= 0.55
        c[yy < 0.35] *= 0.6
        win, on, e = windows(a, yy, span, q, face, q["style"] == 2)
        if q["style"] == 0:                                                            # the front: a door with a wreath, and the big window
            keep = ~front | (yy > 2.8)
            win, on, e = win & keep, on & keep, e * keep[:, None]
            c[win] = (0.02, 0.03, 0.05)
            du, pu = q["w"] * 0.24, -q["w"] * 0.17
            door = front & (np.abs(u - du) < 0.62) & (yy < 2.15)
            c[door] = np.array([(0.30, 0.05, 0.05), (0.05, 0.16, 0.10), (0.22, 0.13, 0.07)][q["seed"] % 3]) * (0.8 + 0.3 * (np.abs(u - du) < 0.50))[door, None]
            rr = np.hypot(u - du, yy - 1.52)
            ring = front & (rr > 0.19) & (rr < 0.43)
            c[ring] = (0.05, 0.22, 0.09)
            e[ring] = np.array([0.20, 0.85, 0.28]) * (0.55 + 0.9 * (hash01(np.floor(np.arctan2(yy[ring] - 1.52, u[ring] - du) * 2.6) + q["seed"]) > 0.6))[:, None]
            bow = front & (np.hypot((u - du) / 1.4, yy - 1.16) < 0.13)
            c[bow], e[bow] = (0.6, 0.04, 0.04), (1.0, 0.10, 0.06)
            pw = front & (np.abs(u - pu) < 1.45) & (yy > 0.75) & (yy < 2.45)
            c[pw] = (0.02, 0.03, 0.05)
            tx, ty = (u - pu) / 1.45, (yy - 0.75) / 1.70
            e[pw] = np.array([1.0, 0.56, 0.16]) * 1.7
            tree = pw & (ty < 0.86) & (np.abs(tx) < 0.60 * (0.90 - ty) * (0.80 + 0.20 * (frac(ty * 4.0) < 0.5)) + 0.04)
            e[tree] = np.array([0.02, 0.30, 0.10])
            orn = tree & (hash01(np.floor(tx * 9 + 40) * 5.1 + np.floor(ty * 9) * 9.7 + q["seed"]) > 0.56)
            e[orn] = np.array(STRING)[(hash01(np.floor(tx[orn] * 9 + 40) + np.floor(ty[orn] * 9) * 3.0) * 8).astype(int) % 8] * 1.9
            e[pw & (np.hypot(tx * 1.45, (ty - 0.89) * 1.7) < 0.13)] = (1.9, 1.5, 0.5)  # its star
            e[pw & ((np.abs(tx) > 0.93) | (np.abs(ty - 0.5) > 0.47))] *= 0.25          # the frame
        else:
            c[win] = (0.02, 0.03, 0.05)
        e[win & ~on] = 0
        A[k], EM[k] = c, e * lv
    return A, EM


class Land(Set):
    def __init__(self, prims):
        Set.__init__(self, prims)
        self.LP, self.LC, self.LT = (np.array([l[i] for l in LIGHTS]) for i in range(3))
        self.SP, self.SC_, self.SB, self.ST = (np.array([s[i] for s in SPRITES]) for i in range(4))
        self.HP, self.HC, self.HS, self.HT = (np.array([h[i] for h in HALOS]) for i in range(4))
        self.occ = self.ids("house", "roof", "pine", "bigfir", "hill", "tower", "spire", "chimney")
        self.n0 = len(prims)
        self.bake()

    def bake(self):
        """the moon does not move, so its shadows are worked out once: for every patch of ground of one valley, how
        high the shadow over it reaches (a ray from the patch to the moon: the height at which it first leaves
        everything). Kept on disk between runs"""
        key = hashlib.md5(np.concatenate([self.BC[self.occ].ravel(), self.BR[self.occ], MOON, TILE, [SM, SX0, SX1, SZ0]]).tobytes()).hexdigest()[:12]
        path = os.path.join(tempfile.gettempdir(), f"sleigh-shadow-{key}.npy")
        if os.path.exists(path):
            self.SMAP = np.load(path)
            return
        nx, nz = int((SX1 - SX0) / SM), int(math.ceil(TILE[2] / SM))
        top = 90.0
        Hm = np.zeros((nz, nx), np.float32)
        gx, gz = SX0 + (np.arange(nx) + 0.5) * SM, SZ0 + (np.arange(nz) + 0.5) * SM
        slope = MOON[[0, 2]] / MOON[1]
        Dm = fix(-MOON)
        for j in self.occ:
            c, r = self.BC[j], self.BR[j] + 0.3
            for m in (-2, -1, 0, 1, 2):                                                # the same thing in the valleys either side
                g = c[[0, 2]] - slope * c[1] - m * TILE[[0, 2]]
                ext = r / MOON[1] + SM
                x0, x1 = int(max((g[0] - ext - SX0) / SM, 0)), int(min((g[0] + ext - SX0) / SM + 1, nx))
                z0, z1 = int(max((g[1] - ext - SZ0) / SM, 0)), int(min((g[1] + ext - SZ0) / SM + 1, nz))
                for za in range(z0, z1, 400):
                    zb = min(za + 400, z1)
                    if x1 <= x0 or zb <= za:
                        continue
                    O = np.zeros((zb - za, x1 - x0, 3))
                    O[..., 0], O[..., 2] = gx[None, x0:x1] + m * TILE[0], gz[za:zb, None] + m * TILE[2]
                    O += MOON * (top / MOON[1])
                    tt = hit(self.pr[j], O, np.broadcast_to(Dm, O.shape))
                    hgt = np.where(tt < INF, top - tt * MOON[1], 0.0).astype(np.float32)
                    np.maximum(Hm[za:zb, x0:x1], hgt, out=Hm[za:zb, x0:x1])
        np.save(path + ".tmp.npy", Hm)
        os.replace(path + ".tmp.npy", path)
        self.SMAP = Hm

    def shade(self, P):
        """how much moonlight reaches each point: 0 in shadow, 1 in the open"""
        g = P[:, [0, 2]] - (MOON[[0, 2]] / MOON[1]) * P[:, 1:2]
        kz = np.floor((g[:, 1] - SZ0) / TILE[2])
        fx, fz = (g[:, 0] - kz * TILE[0] - SX0) / SM - 0.5, (g[:, 1] - kz * TILE[2] - SZ0) / SM - 0.5
        nz, nx = self.SMAP.shape
        ok = (fx > 0) & (fx < nx - 1)
        xi, zi = np.clip(np.floor(fx).astype(int), 0, nx - 2), np.clip(np.floor(fz).astype(int), 0, nz - 2)
        ax, az = np.clip(fx - xi, 0, 1), np.clip(fz - zi, 0, 1)
        Hm = self.SMAP
        h = (Hm[zi, xi] * (1 - ax) + Hm[zi, xi + 1] * ax) * (1 - az) + (Hm[zi + 1, xi] * (1 - ax) + Hm[zi + 1, xi + 1] * ax) * az
        return 1 - smooth(0.12, 0.55, h - P[:, 1]) * ok

    def with_gifts(self, t):
        """the land, and any gift now in the air"""
        extra = []
        global PR
        PR = []
        for td, chim, hc in DROPS:
            u = (t - (td - FLY)) / FLY
            if 0 < u < 1:
                gift(gift_at(td, chim, t), rot_y(7.0 * u + td) @ rot_x(5.0 * u), (0.50, 0.50, 0.50), int(td * 7) % 4, "air")
        extra, PR = PR, []
        if not extra:
            return self
        L = Land.__new__(Land)
        L.__dict__.update(self.__dict__)
        L.pr = self.pr + extra
        bb = [bound(p) for p in extra]
        L.BC, L.BR = np.vstack([self.BC, [b[0] for b in bb]]), np.concatenate([self.BR, [b[1] for b in bb]])
        L.COL = np.vstack([self.COL[:-1], [p[3] for p in extra], np.zeros((1, 3))])
        L.TAG = np.concatenate([self.TAG[:-1], [self.code.setdefault("gift", len(self.code))] * len(extra), [-1]])
        return L

    def render(self, cam, c0, c1, D, rng, t):
        """the colour coming up each ray from the land or the sky, each at its own instant inside the shutter"""
        u = rng.random((H, W, 1))
        O = c0.E + (c1.E - c0.E) * u
        Dw = fix(unit((D @ c0.B) * (1 - u) + (D @ c1.B) * u))
        x0, x1, y0, y1, ok = rc = rects(self.BC, self.BR + 0.5, cam.E, cam.F, cam.R, cam.U)
        ok &= np.linalg.norm(self.BC - cam.E, axis=1) - self.BR < 2600
        idx = np.flatnonzero(ok)
        T, P, N, ID = cast(self.pr, idx, rc, O, Dw)
        Df = Dw.reshape(-1, 3)
        c = np.zeros((H * W, 3))
        h = T < INF
        c[~h] = sky(Df[~h]) * 0.60
        hi = np.flatnonzero(h)
        Ph, Nh, Th, IDh = P[hi], N[hi], T[hi], ID[hi]
        A, EM = paint_land(self, Ph, Nh, IDh, t, Th)
        moon = np.clip(Nh @ MOON, 0, 1) ** 0.8
        E = NIGHT * (0.09 + 0.14 * np.clip(Nh[:, 1:2], 0, 1)) + MOONC * 0.38 * (moon * self.shade(Ph))[:, None]
        Efull = np.zeros((H, W, 3))
        P2, N2 = P.reshape(H, W, 3), N.reshape(H, W, 3)
        lv = since(self.LT, t)
        amp = self.LC.max(1) * np.maximum(lv, 1e-6)
        floor = np.where(amp > 12.0, 0.004, 0.012) / amp                               # where a lamp's light is this faint, it is let go
        reach = np.sqrt(1 / floor)
        lx0, lx1, ly0, ly1, lok = rects(self.LP, reach, cam.E, cam.F, cam.R, cam.U)
        lok &= (lv > 0) & (np.linalg.norm(self.LP - cam.E, axis=1) - reach < 700)
        near = []
        for i in np.flatnonzero(lok):
            sl = (slice(ly0[i], ly1[i]), slice(lx0[i], lx1[i]))
            Lv = self.LP[i] - P2[sl]
            d2 = np.einsum("...i,...i", Lv, Lv)
            fall = 1 / (1.5 + d2) - floor[i]
            m = fall > 0
            if not m.any():
                continue
            nl = np.einsum("...i,...i", N2[sl], Lv)
            Efull[sl] += (np.clip((nl / np.sqrt(d2 + 1e-9) + 0.35) / 1.35, 0, 1) * fall * m)[..., None] * (self.LC[i] * lv[i])
            near.append(i)
        E += Efull.reshape(-1, 3)[hi]
        ch = A * E + EM
        fog = np.exp(-Th / 1100.0)[:, None]
        c[hi] = ch * fog + HAZE * (1 - fog)
        return c, T, near

def gift_at(td, chim, t):
    """a gift's flight: out of the sleigh's side, up a little, and down into the chimney on its note"""
    t0 = td - FLY
    u = np.clip((np.asarray(t, float) - t0) / FLY, 0, 1)[..., None]
    c = Cam(t0)
    side = 1.0 if (chim - c.E) @ c.r > 0 else -1.0
    a = c.E + c.r * side * 1.25 - c.u * 0.55 + c.f * 1.2
    v0 = c.f * float(speed(t0))                                                        # it leaves with the sleigh's own speed
    p = a + v0 * (u * FLY) * (1 - u) ** 2 + (chim + UP * 0.2 - a) * (u * u * (3 - 2 * u)) + UP * 5.0 * u * (1 - u) * (1 - u) * 2.2
    return p[0] if p.shape[0] == 1 and np.ndim(t) == 0 else p


# ---------------------------------------------------------------- drawing small things on the picture
def dab(img, x, y, col, ok):
    """add light at fractional pixel places, shared between the four pixels around each"""
    x, y = x - 0.5, y - 0.5
    xi, yi = np.floor(x).astype(int), np.floor(y).astype(int)
    fx, fy = x - xi, y - yi
    for dx, dy, w in ((0, 0, (1 - fx) * (1 - fy)), (1, 0, fx * (1 - fy)), (0, 1, (1 - fx) * fy), (1, 1, fx * fy)):
        xx, yy = xi + dx, yi + dy
        k = ok & (xx >= 0) & (xx < W) & (yy >= 0) & (yy < H)
        np.add.at(img, yy[k] * W + xx[k], col[k] * w[k, None])


def streak(img, x0, y0, x1, y1, col, ok, m=8):
    """a short line of light from one place to another: what a point does while the shutter is open"""
    L = np.hypot(x1 - x0, y1 - y0)
    w = (np.maximum(L, 1.0) / m / (1 + L / (14.0 * K)))[:, None]
    for k in range(m):
        f = (k + 0.5) / m
        dab(img, x0 + (x1 - x0) * f, y0 + (y1 - y0) * f, col * w, ok)


def pix(px, py):
    return np.clip(py.astype(int), 0, H - 1) * W + np.clip(px.astype(int), 0, W - 1)


def glowat(img, x, y, col, s, cross=0.0):
    """a soft round glow at one place, only where it reaches"""
    r = int(min(4.2 * s + 2, 260 * K))
    x0, x1, y0, y1 = max(int(x) - r, 0), min(int(x) + r + 1, W), max(int(y) - r, 0), min(int(y) + r + 1, H)
    if x1 <= x0 or y1 <= y0:
        return
    yy, xx = np.mgrid[y0:y1, x0:x1] + 0.5
    dx, dy = xx - x, yy - y
    r2 = dx * dx + dy * dy
    k = np.exp(-r2 / (2 * s * s)) * 0.55 + np.exp(-r2 / (14 * s * s)) * 0.10
    if cross:
        k += np.exp(-np.minimum(np.abs(dx), np.abs(dy)) ** 2 / (0.35 * K * K)) * np.exp(-r2 / (2.6 * s * s * 9)) * cross
    k *= smooth(1.0, 0.55, np.sqrt(r2) / (r + 0.5))                                     # nothing left of it at the edge of its patch
    img.reshape(H, W, 3)[y0:y1, x0:x1] += k[..., None] * col


def blur(a, r):
    """a soft blur of a picture-sized array of colours: three passes of a box, each way"""
    a = a.reshape(H, W, -1).astype(np.float64)
    k = max(int(round(r * 1.1)), 1)
    for ax, n in ((0, H), (1, W)):
        for _ in range(3):
            c = np.cumsum(np.concatenate([np.repeat(a.take([0], ax), k + 1, ax), a, np.repeat(a.take([n - 1], ax), k, ax)], ax), ax)
            a = (c.take(np.arange(2 * k + 1, n + 2 * k + 1), ax) - c.take(np.arange(0, n), ax)) / (2 * k + 1)
    return a.reshape(H * W, -1)


def halos(img, L, cam, t, TM):
    """the glow round each lamp and each lit house in the snowy air"""
    x, y, d, ok = cam.look(L.HP)
    lv = since(L.HT, t)
    ok &= (x > -60) & (x < W + 60) & (y > -60) & (y < H + 60) & (d < 900) & (lv > 0)
    for j in np.flatnonzero(ok):
        if 0 <= x[j] < W and 0 <= y[j] < H and d[j] > TM[pix(x[j:j + 1], y[j:j + 1])[0]] + 2.5:
            continue
        s = float(np.clip(L.HS[j] * 60.0 * K / d[j], 1.2 * K, 30.0 * K))
        glowat(img, x[j], y[j], L.HC[j] * min(1.0, 30.0 / d[j]) ** 0.5 * min(lv[j], 2.4) * (0.75 if L.HS[j] > 0.6 else 1.0), s)


def bulbs(img, L, cam, c0, c1, t, TM):
    """every bulb outside: along the eaves, up the big tree, across the square; each drawn as the streak the shutter makes of it"""
    x0, y0, d, ok = c0.look(L.SP)
    x1, y1, _, ok1 = c1.look(L.SP)
    lv = since(L.ST, t)
    ok = ok & ok1 & (x0 > -20) & (x0 < W + 20) & (y0 > -20) & (y0 < H + 20) & (lv > 0) & (d < 1200)
    ok &= d < TM[pix((x0 + x1) / 2, (y0 + y1) / 2)] + 0.7
    i = np.arange(len(d))
    tw = np.where(L.SB == 3, 0.75 + 0.25 * np.sin(2 * math.pi * t / LOOP * np.round(10 + 14 * hash01(i * 1.0)) + i * 2.1), 1.0) * np.minimum(lv, 2.6)
    k = np.clip(40.0 / d, np.where(L.SB == 0, 0.42, 0.22), 1.6) * tw                    # (a street lamp carries a long way)
    col = L.SC_ * (k * 2.8 * K)[:, None]
    streak(img, x0, y0, x1, y1, col, ok, 6)
    big = ok & (d < 70)
    for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
        streak(img, x0 + dx, y0 + dy, x1 + dx, y1 + dy, col * 0.30, big, 3)
    for j in np.flatnonzero(ok & (L.SB == 9)):                                         # stars: four rays
        glowat(img, (x0[j] + x1[j]) / 2, (y0[j] + y1[j]) / 2, L.SC_[j] * 0.22 * min(lv[j], 2.0), K * 2.2 * min(1.8, 80 / d[j]), 3.0)


def particles(img, cam, c0, c1, t, TM):
    """gold dust: the trail a gift leaves in the air, and the burst from a chimney when it lands"""
    n_trail, n_burst = 170, 190
    P, C = [], []
    for td, chim, hc in DROPS:
        t0 = td - FLY
        if t0 < t < td:                                                                # the gift's own light
            x, y, d, ok = cam.look(gift_at(td, chim, t)[None])
            if ok[0] and d[0] < TM[pix(x, y)[0]] + 1.0:
                glowat(img, x[0], y[0], GOLD * 0.28, float(np.clip(120.0 * K / d[0], 3 * K, 36 * K)), 0.0)
        if t0 < t < td + 1.3:                                                          # the trail
            j = np.arange(n_trail)
            tb = t0 + FLY * (j + 0.5) / n_trail
            age = t - tb
            life = 0.75 + 0.6 * hash01(j * 1.7 + td)
            k = (age > 0) & (age < life)
            drift = (np.stack([hash01(j * 3.1 + td), hash01(j * 5.3 + td) * 0.3, hash01(j * 7.7 + td)], 1) - (0.5, 0.6, 0.5)) * (0.5 + 2.4 * age[:, None])
            p = gift_at(td, chim, tb) + drift
            b = np.clip(1 - age / life, 0, 1) ** 1.3 * (0.45 + 0.9 * (np.sin(age * 25 + j * 2.4) > 0.2)) * k
            P.append(p), C.append(mix(GOLD, (1.0, 0.95, 0.8), hash01(j * 9.1)[:, None]) * b[:, None] * 1.7)
        if td <= t < td + 1.7:                                                         # the burst
            j = np.arange(n_burst)
            age = t - td
            h1, h2, h3 = hash01(j * 1.3 + td), hash01(j * 2.9 + td), hash01(j * 4.1 + td)
            ang, sp = h1 * 2 * math.pi, 1.2 + 4.2 * h2
            v = np.stack([np.cos(ang) * sp * 0.75, 3.5 + 8.5 * h3, np.sin(ang) * sp * 0.75], 1)
            p = chim + v * age * (1 / (1 + 0.5 * age)) - UP * 2.4 * age * age + UP * 0.3
            life = 0.9 + 1.0 * h2
            b = np.clip(1 - age / life, 0, 1) ** 1.2 * (0.5 + 0.9 * (np.sin(age * 22 + j * 2.4) > 0.0))
            P.append(p), C.append(mix(GOLD, (1.0, 0.95, 0.8), h1[:, None]) * b[:, None] * 3.2)
            j2 = np.arange(140)                                                        # and a spiral of it winds up round the house
            tau = age * 1.15 - 0.55 * j2 / 140
            ang2 = 2 * math.pi * 1.6 * tau + td * 3.0
            rad = 8.0 * (1 - 0.35 * tau)
            p2 = hc + np.stack([np.cos(ang2) * rad, 0.4 + 10.0 * tau + 0.25 * np.sin(j2 * 2.1), np.sin(ang2) * rad], 1)
            b2 = ((tau > 0) & (tau < 1)) * np.clip(1 - tau, 0, 1) ** 0.6 * (0.5 + 0.9 * (np.sin(age * 20 + j2 * 1.9) > 0.0)) * (j2 / 140) ** 0.3
            P.append(p2), C.append(mix(GOLD, (1.0, 0.95, 0.8), hash01(j2 * 3.3)[:, None]) * b2[:, None] * 2.6)
            x, y, d, ok = cam.look(chim[None] + UP * 1.2)
            if ok[0]:                                                                  # and a flash over the chimney
                glowat(img, x[0], y[0], GOLD * 1.5 * math.exp(-age / 0.28), float(np.clip(110.0 * K / d[0], 2 * K, 26 * K)), 1.2)
    if not P:
        return 0
    P, C = np.vstack(P), np.vstack(C)
    x0, y0, d, ok = c0.look(P)
    x1, y1, _, ok1 = c1.look(P)
    ok = ok & ok1 & (C.max(1) > 0.01) & (x0 > -20) & (x0 < W + 20) & (y0 > -20) & (y0 < H + 20) & (d < TM[pix(x0, y0)] + 0.5)
    k = np.clip(18.0 / d, 0.25, 3.0)[:, None] * K
    streak(img, x0, y0, x1, y1, C * k, ok, 6)
    for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
        streak(img, x0 + dx, y0 + dy, x1 + dx, y1 + dy, C * k * 0.25, ok & (d < 30), 4)
    return int(ok.sum())


def smoke(img, cam, t, TM):
    """smoke from the chimneys: puffs that rise, lean with the wind, widen and thin"""
    bufs = [np.zeros((H * W, 1)) for _ in range(3)]
    warm = [np.zeros((H * W, 1)) for _ in range(3)]
    cp = np.array([c[0] for c in CHIMS])
    x, y, d, ok = cam.look(cp)
    sel = [i for i in np.flatnonzero(ok & (d < 320) & (x > -80) & (x < W + 80) & (y > -150) & (y < H + 40)) if CHIMS[i][2] or t >= CHIMS[i][1]]
    for i in sel:
        top, ton, _, seed = CHIMS[i]
        j = np.arange(16)
        age = (t * 0.30 + j / 16 + hash01(seed * 1.0)) % 1.0
        if not CHIMS[i][2]:
            age = np.where(age * 3.3 < t - ton, age, -1)                                # a fire only just lit: the smoke is still short
        age_ = age
        age = np.maximum(age, 0)
        p = top + np.stack([1.6 * age ** 1.3 * 3.3 + 0.25 * np.sin(age * 9 + j), 0.3 + 4.6 * age ** 0.8, 0.9 * age * 3.3 + 0.25 * np.cos(age * 7 + j * 2)], 1)
        px, py, dd, k = cam.look(p)
        k &= (age_ >= 0) & (dd < TM[pix(np.nan_to_num(px), np.nan_to_num(py))] + 1.0)
        size = (0.35 + 1.5 * age) * FOC / dd
        w = ((1 - age) ** 1.2 * np.minimum(age * 8, 1) * np.clip(size, 0.4, 3.0) ** 2 * 0.6)[:, None]
        lit = float(since(ton, t) > 0)
        for b, (lo, hi_) in enumerate(((0, 2.2), (2.2, 6), (6, 1e9))):
            kk = k & (size >= lo) & (size < hi_)
            dab(bufs[b], px, py, w, kk)
            dab(warm[b], px, py, w * lit * np.clip(1 - age * 2.5, 0, 1)[:, None], kk)
    for b, r in enumerate((1.3, 3.5, 9.0)):
        if bufs[b].any():
            img += blur(bufs[b], r) * np.array([0.085, 0.10, 0.14]) + blur(warm[b], r) * WARM * 0.10


def snowfall(img, cam, t, TM, nose):
    """the snow: flakes in a box that rides with the sleigh, streaming back past it; warm by the lantern, red by the nose"""
    rng = np.random.default_rng(17)
    n = 5200
    u = rng.random((n, 3))
    v = float(speed(t))
    size = np.array([18.0, 12.0, 34.0])
    drag = 0.30 + 0.70 * smooth(0.8, 7.0, np.hypot(u[:, 0] - 0.5, u[:, 1] - 0.5) * 16)
    drag = np.round(drag * PER / size[2]) * size[2] / PER                              # (a whole number of boxes in a loop, so the snow has no seam)
    fall = 1.2 + 0.4 * rng.integers(0, 5, n)
    s = float(dist(t))
    p0 = np.stack([(u[:, 0] * size[0] + 0.5 * np.sin(2 * math.pi * t * 6 / LOOP + u[:, 2] * 30)) % size[0] - size[0] / 2,
                   (u[:, 1] * size[1] - fall * t) % size[1] - size[1] / 2,
                   (u[:, 2] * size[2] - drag * s) % size[2] + 0.25], 1)
    vel = np.stack([0 * fall, -fall, -drag * v], 1) + (UP * -0.0) @ cam.B.T
    p1 = p0 + vel * SHUT_SNOW
    x0, y0, d, ok = cam.project(p0)
    x1, y1, _, ok1 = cam.project(p1)
    ok = ok & ok1 & (x0 > -40) & (x0 < W + 40) & (y0 > -40) & (y0 < H + 40) & (d < TM[pix(x0, y0)])
    c = np.tile(np.array([0.34, 0.42, 0.62]) * 0.26, (n, 1))
    c += (0.55 / (0.6 + ((p0 - LANT) ** 2).sum(1)))[:, None] * AMBER * 0.5
    c += (2.2 / (0.8 + ((p0 - nose) ** 2).sum(1)))[:, None] * REDN
    sz = np.clip(2.4 / d, 0.10, 1.6)[:, None] * K
    ln = np.hypot(x1 - x0, y1 - y0)
    streak(img, x0, y0, x1, y1, c * sz * 1.2, ok & (ln < 14 * K), 28)
    streak(img, x0, y0, x1, y1, c * sz * 1.2, ok & (ln >= 14 * K) & (ln < 90 * K), 200)
    return int(ok.sum())


def strokes(img, cam, TF, nose, glow):
    """the thin things of the sleigh and the team, drawn over the picture: reins, traces, antlers, shins. Each is
    walked half a pixel at a time; a pixel takes the colour of whatever covers it most (the nearer, if two do)"""
    Ms = MOON @ cam.B.T
    X, Y, D_, WP, CC = [], [], [], [], []
    for pts, wd, c, _ in STROKES:
        x, y, d, ok = cam.project(pts)
        if not ok.any() or (x.max() < -30) or (x.min() > W + 30) or (y.max() < -30) or (y.min() > H + 30):
            continue
        run = np.concatenate([[0], np.cumsum(np.hypot(np.diff(x), np.diff(y)))])
        n = int(min(max(run[-1] / 0.5, 2), 6000))
        u = np.linspace(0, run[-1], n)
        P = np.stack([np.interp(u, run, pts[:, k]) for k in range(3)], 1)
        x, y, d, ok = cam.project(P)
        L1, L2 = LANT - P, nose - P
        E = NIGHT * 0.24 + MOONC * 0.34 * (0.55 + 0.45 * Ms[1]) + (0.16 / (0.10 + (L1 * L1).sum(1)) + 0.22 / (1 + (L1 * L1).sum(1) / 30.0))[:, None] * AMBER
        E = E + (0.9 / (0.5 + (L2 * L2).sum(1)))[:, None] * REDN + glow * 0.4
        ok &= (x > -20) & (x < W + 20) & (y > -20) & (y < H + 20)
        ok &= d < TF[pix(x, y)] + 0.06
        X.append(x[ok]), Y.append(y[ok]), D_.append(d[ok]), WP.append((wd * FOC / np.maximum(d, 0.05))[ok]), CC.append((c * E)[ok])
    a = np.zeros((H * W, 1))
    if not X:
        return a
    x, y, d, wp, cc = np.concatenate(X), np.concatenate(Y), np.concatenate(D_), np.concatenate(WP), np.vstack(CC)
    xi, yi = np.floor(x).astype(int), np.floor(y).astype(int)
    R = np.ceil(wp / 2).astype(int).clip(1, 14)
    J, S, A_, I = [], [], [], []
    for r in np.unique(R):
        k0 = np.flatnonzero(R == r)
        for dy in range(-r, r + 1):
            for dx in range(-r, r + 1):
                xx, yy = xi[k0] + dx, yi[k0] + dy
                al = np.clip(wp[k0] / 2 + 0.5 - np.hypot(xx + 0.5 - x[k0], yy + 0.5 - y[k0]), 0, 1) * np.minimum(wp[k0], 1.0)
                k = (al > 0) & (xx >= 0) & (xx < W) & (yy >= 0) & (yy < H)
                J.append(yy[k] * W + xx[k]), A_.append(al[k]), I.append(k0[k]), S.append(al[k] * (1 + 0.3 / (1 + d[k0[k]])))
    J, S, A_, I = np.concatenate(J), np.concatenate(S), np.concatenate(A_), np.concatenate(I)
    o = np.lexsort((S, J))
    last = np.flatnonzero(np.diff(J[o], append=-1) != 0)                               # the best of each pixel
    j, w = J[o][last], o[last]
    a[j, 0] = A_[w]
    img[j] = img[j] * (1 - A_[w][:, None]) + cc[I[w]] * A_[w][:, None]
    return a


def glints(img, cam, t, TF, nose):
    """bells on the collars, catching the lantern; and the red nose in the snowy air"""
    for p, c, s in GLINTS:
        x, y, d, ok = cam.project(p)
        if not ok[0] or not (0 <= x[0] < W and 0 <= y[0] < H):
            continue
        hidden = d[0] > TF[pix(x, y)[0]] + 0.12
        if s < 0:                                                                      # the nose: seen even from behind, as a glow round the head
            k = 0.45 if hidden else 1.0
            glowat(img, x[0], y[0], REDN * 0.95 * k, 4.2 * K * min(2.2, 15.0 / d[0]), 0.0)
            glowat(img, x[0], y[0], REDN * 0.20, 17.0 * K * min(2.2, 15.0 / d[0]), 0.0)
            if not hidden:
                glowat(img, x[0], y[0], np.array([1.0, 0.45, 0.3]) * 1.6, 1.1 * K * min(2.2, 15.0 / d[0]), 1.2)
        elif not hidden:
            tw = 0.35 + 0.65 * max(0.0, math.sin(2 * math.pi * t / LOOP * round(43 * s) + 40 * s)) ** 3
            glowat(img, x[0], y[0], c * (0.08 + 0.9 * tw) * min(1.0, 5.0 / d[0]), 0.22 * K * min(2.0, 5.0 / d[0]) + 0.22 * K, 0.35 * tw)


# ---------------------------------------------------------------- one frame
THE = []
INFO = {}


def stage():
    global CHIM_T
    if not THE:
        THE.append(Land(build()))
        CHIM_T = np.array([c[1] for c in CHIMS])
    return THE[0]


def scene(t, ns=3):
    """one frame at film time t (seconds)"""
    L = stage().with_gifts(t)
    rng = np.random.default_rng(int(t * 1000) + 5)
    cam, c0, c1 = Cam(t), Cam(t - SHUT / 2), Cam(t + SHUT / 2)
    fg, nose = foreground(cam)
    lv = since(L.LT, t)                                                                # how much of the town is alight under us
    dl = np.linalg.norm(L.LP - cam.E, axis=1)
    glow = WARM * min(float((L.LC.max(1) * np.minimum(lv, 1) / (400.0 + dl * dl)).sum()) * 0.55, 0.5)
    rc = rects(fg.BC, fg.BR, np.zeros(3), cam.Fs, cam.Rs, cam.Us)
    idx = np.flatnonzero(rc[4])
    img, TF, TM = np.zeros((H * W, 3)), None, None
    for k in range(ns):
        jx, jy = ((k + 0.5) / ns, (k * 0.618 + 0.3) % 1.0) if ns > 1 else (0.5, 0.5)
        D = cam.rays(jx, jy)
        T, P, N, ID = cast(fg.pr, idx, rc, np.zeros(3), D)
        c, TL, lamps = L.render(cam, c0, c1, D, rng, t)
        h = np.flatnonzero(T < INF)
        A, EM, SH = paint_fg(fg, P[h], N[h], ID[h], 0)
        E, spec = light_fg(cam, P[h], N[h], D.reshape(-1, 3)[h], nose, glow)
        c[h] = A * E + EM + (spec * SH)[:, None] * mix(AMBER, A, 0.5)
        img += c / ns
        if k == 0:
            TF, TM = T, np.minimum(T, TL)
    halos(img, L, cam, t, TM)
    smoke(img, cam, t, TM)
    bulbs(img, L, cam, c0, c1, t, TM)
    dust = particles(img, cam, c0, c1, t, TM)
    x, y, d, ok = cam.project(LANT)                                                    # the lantern's glow
    glowat(img, x[0], y[0], AMBER * 0.30, 10.0 * K, 0.0)
    strokes(img, cam, TF, nose, glow)
    glints(img, cam, t, TF, nose)
    flakes = snowfall(img, cam, t, TM, nose)
    img = (1 - np.exp(-img * 1.9)) ** (1 / 2.2)
    img = img + (img * img * (3 - 2 * img) - img) * 0.35                               # deeper shadows, brighter lights
    img = np.clip(img + (img - img.mean(1, keepdims=True)) * 0.22, 0, 1)               # a touch more colour
    INFO.update(t=t, s=cam.s, alt=float(cam.E[1] - ground(cam.E[0], cam.E[2])), kmh=float(speed(t)) * 3.6, lit=int(((CHIM_T <= t) & (CHIM_T > 0)).sum()),
                gifts=int((DROP_T <= t).sum()), snow=flakes, dust=dust, lamps=len(lamps))
    return (img.reshape(H, W, 3) * 255).astype(np.uint8)


# ---------------------------------------------------------------- the dot-matrix finish
if CELL == 2:
    DOT = np.array([[1.22, 0.96], [0.96, 0.66]])    # a dot two pixels across: its bright heart, its two shoulders, and the gap
else:
    yy_, xx_ = np.mgrid[0:CELL, 0:CELL] + 0.5
    DOT = (np.clip(CELL * 0.50 - np.hypot(yy_ - CELL / 2, xx_ - CELL / 2), 0, 1) ** 0.8 + 0.07) * 1.5
GRAIN = np.random.default_rng(7).normal(0, 2.0, (6, H * CELL, W * CELL)).astype(np.int16)


def dots(img, i=0):
    """every scene pixel becomes one soft round dot with a dark gap; bright parts bloom; a little grain"""
    s = img.astype(np.float32)
    out = np.empty((H * CELL, W * CELL, 3), np.float32)
    mx = np.maximum(s.max(2, keepdims=True), 1.0)
    for dy in range(CELL):
        for dx in range(CELL):
            out[dy::CELL, dx::CELL] = s * np.minimum(DOT[dy, dx], 255.0 / mx)          # a dot's heart is brighter, never paler
    bloom = s / mx * np.clip(mx * 0.9 - 140, 0, 255)                                   # the bloom is the colour of the light it comes off
    glow_ = Image.fromarray(bloom.astype(np.uint8)).resize((W // (2 * K), H // (2 * K)), Image.BILINEAR)
    o = out + np.asarray(glow_.resize((W * CELL, H * CELL), Image.BICUBIC), np.float32)
    o *= np.minimum(1.0, 255.0 / np.maximum(o.max(2, keepdims=True), 1.0))             # and where it is too much, it is held, not whitened
    o += GRAIN[i % 6, ::(1 if i % 12 < 6 else -1)][..., None]
    return np.clip(o, 0, 255).astype(np.uint8)


STILLS = (("1-approach", 0.0), ("2-drop", float(DROP_T[4]) - 0.5), ("3-lit", float(DROP_T[6]) + 0.3), ("4-town", 20.3), ("5-bank", 26.0), ("6-next", 29.0))

if __name__ == "__main__":                 # python sleigh.py outdir [name:t ...] -> stills at those seconds
    os.makedirs(sys.argv[1], exist_ok=True)
    todo = [(a.split(":")[0], float(a.split(":")[1])) for a in sys.argv[2:]] or STILLS
    for name, t in todo:
        Image.fromarray(dots(scene(t))).save(os.path.join(sys.argv[1], f"{name}.png"))
        print(name, {k: round(float(v), 2) for k, v in INFO.items()}, flush=True)
