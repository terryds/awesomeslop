# fire.py: a fireplace on Christmas Eve and a cat asleep in front of it, 30 s, looping. Every visible thing
# is one coloured character on a 120 x 100 grid. Each material has its own small family of letters, every edge
# takes the glyph that leans the way the shape leans, and brightness only picks between the lighter and the
# heavier letters of one family. The fire is a fluid: hot gas leaves the logs, rises, curls, cools and tears
# into tongues, 60 steps a second. Nothing else in the room has a light of its own worth speaking of: the
# stones, the stockings and the cat are lit by the flames the simulation has at that moment.
import math, sys, os
import numpy as np
import music
from PIL import Image, ImageDraw, ImageFont, ImageFilter

PW, PH, CW, CH = 1080, 1200, 9, 12          # the picture, and one character cell, in pixels
COLS, ROWS = PW // CW, PH // CH
ASPECT = CH / CW                            # world units are columns, so a row is 1.33 units tall
LOOP, FPS, DT = music.LOOP, 30, 1 / 60
T_CATCH, T_LAND = music.T_CATCH, music.T_LAND       # the first note: a spark catches; the high one: a log lands
FALL = 0.30                                 # how long the log is in the air
T_SHIFT, T_SINK = T_LAND - FALL, music.T_DIM[0]     # so it lets go here; and here the fire begins to sink
T_SWAP = 28.9                               # in the dark, the pile is laid again for the next loop
TAU = 2 * math.pi
FONT = "/usr/share/fonts/truetype/dejavu/DejaVuSansMono-Bold.ttf"

CHARS = "".join(chr(i) for i in range(32, 127)) + "·°¯"
GI = {c: i for i, c in enumerate(CHARS)}


def fam(s):
    return np.array([GI[c] for c in s])


# one family of letters per material, lightest first
TIP, BODY, CORE = fam(".':;"), fam("sS&"), fam("&%#@W")
STONE, WOOD, BARK = fam("..:;+x"), fam("-=="), fam(".:;=")
EMBER, FUR, WOOL, WAX = fam(".:*o@"), fam(".,';\""), fam(".:xX"), fam(".::;")

X = np.arange(COLS)[None, :] + 0.5 + np.zeros((ROWS, 1))
Y = (np.arange(ROWS)[:, None] + 0.5) * ASPECT + np.zeros((1, COLS))
ROW, COL = np.floor(Y / ASPECT).astype(int), np.floor(X).astype(int)
RNG = np.random.default_rng(42)
HASH, HASH2, HASH3 = RNG.random((ROWS, COLS)), RNG.random((ROWS, COLS)), RNG.random((ROWS, COLS))

# the room, in cells: the opening is columns OL..OR and goes down to the floor row OB
OL, OR, OB = 21, 98, 77
MT, MB = 14, 16                             # the mantel shelf
FLOOR = (OB + 1) * ASPECT
MID = 60.0


def smooth(a, b, x):
    x = np.clip((x - a) / (b - a), 0, 1)
    return x * x * (3 - 2 * x)


def pick(family, level):
    """brightness only chooses inside one material's family"""
    return family[np.clip((np.nan_to_num(level) * len(family)).astype(int), 0, len(family) - 1)]


def stroke(tx, ty, nx=None, ny=None, flat="-"):
    """the glyph that leans like the line: tangent (tx, ty), y down. Given the outward normal as well,
    an upright edge bends into ( or ) and an edge along the bottom of a shape drops to _"""
    if nx is not None:
        tx, ty, nx, ny = np.broadcast_arrays(tx, ty, nx, ny)
    a = np.degrees(np.arctan2(ty, tx)) % 180
    g = np.full(np.shape(a), GI[flat])
    g[(a > 28) & (a <= 74)] = GI["\\"]
    g[(a > 74) & (a < 106)] = GI["|"]
    g[(a >= 106) & (a < 152)] = GI["/"]
    if nx is not None:
        up = (a > 62) & (a < 118)
        g[up & (nx < -0.25)] = GI["("]
        g[up & (nx > 0.25)] = GI[")"]
        g[((a <= 28) | (a >= 152)) & (ny > 0.3)] = GI["_"]
    return g


def thirds(y):
    """a lying line drawn a third of a row fine: macron, hyphen or underline"""
    return np.array([GI["¯"], GI["-"], GI["_"]])[np.clip(((y / ASPECT) % 1 * 3).astype(int), 0, 2)]


class Grid:
    """the sheet of characters: a glyph and a colour per cell, and the glow of the black under it"""

    def __init__(self):
        self.g = np.zeros((ROWS, COLS), int)
        self.c = np.zeros((ROWS, COLS, 3))
        self.b = np.zeros((ROWS, COLS, 3))

    def put(self, m, glyph, col):
        self.g[m] = glyph[m] if np.ndim(glyph) else glyph
        col = np.asarray(col, float)
        self.c[m] = col[m] if col.ndim == 3 else col

    def clear(self, m):
        self.g[m], self.c[m], self.b[m] = 0, 0, 0

    def dot(self, x, y, ch, col):
        r, c = int(y / ASPECT), int(x)
        if 0 <= r < ROWS and 0 <= c < COLS and x >= 0 and y >= 0:
            self.g[r, c], self.c[r, c] = GI[ch], col

    def text(self, r, c, s, col):
        for i, ch in enumerate(s):
            if ch != " " and 0 <= r < ROWS and 0 <= c + i < COLS:
                self.g[r, c + i], self.c[r, c + i] = GI[ch], col


# ---------------------------------------------------------------- the story, as schedules
def keys(t, pts):
    t = t % LOOP
    for (a, va), (b, vb) in zip(pts, pts[1:]):
        if a <= t <= b:
            return va + (vb - va) * float(smooth(a, b, t))
    return pts[-1][1]


def fuel(t):
    """how hard the logs burn"""
    return keys(t, [(0, 0), (T_CATCH, 0), (T_CATCH + 0.12, 0.80), (1.4, 1.20), (2.3, 1.34), (3.8, 1.25), (6.0, 1.10), (T_SHIFT, 1.05), (T_LAND, 0.55),
                    (T_LAND + 0.45, 1.22), (T_LAND + 2.2, 1.04), (T_SINK, 0.95), (25.4, 0.72), (27.0, 0.52), (27.9, 0), (LOOP, 0)])


def spread(t):
    """how far along the logs the fire has run from where the spark caught"""
    return keys(t, [(0, 0), (T_CATCH, 2.0), (1.5, 19.0), (2.3, 40.0), (T_SINK, 40.0), (27.6, 9.0), (LOOP, 6.0)])


def glow(t):
    """how hot the coals are"""
    return keys(t, [(0, 0.80), (T_CATCH, 0.82), (3.0, 1.0), (T_SINK, 1.0), (28.0, 0.92), (LOOP, 0.80)])


# ---------------------------------------------------------------- the logs
class Log:
    """a capsule with bark in its own coordinates: s along it, w across it; turn is how far it has rolled"""

    def __init__(self, ax, ay, bx, by, r, seed):
        self.a, self.b, self.r = (ax, ay), (bx, by), r
        rng = np.random.default_rng(seed)
        self.ph = rng.uniform(0, TAU, 4)
        n = 7                                                # seven long cracks, spread round the trunk
        self.crack = np.stack([np.arange(n) * TAU / n + rng.uniform(-0.2, 0.2, n), *rng.uniform(0, TAU, (4, n))], -1)
        self.twig = [(rng.uniform(5, 55), rng.uniform(0, TAU), rng.uniform(0.3, 0.7), rng.choice([-1, 1]) * rng.uniform(0.5, 1.6)) for _ in range(22)]

    def ends(self, drop):
        return self.a, self.b

    def turn(self, drop):
        return 0.0

    def coords(self, x, y, drop=0.0):
        (ax, ay), (bx, by) = self.ends(drop)
        L = math.hypot(bx - ax, by - ay)
        tx, ty = (bx - ax) / L, (by - ay) / L
        s, w = (x - ax) * tx + (y - ay) * ty, -(x - ax) * ty + (y - ay) * tx
        bump = 0.35 * np.sin(0.55 * s + self.ph[0]) + 0.25 * np.sin(1.3 * s + self.ph[1])
        d = np.maximum(np.abs(w) - self.r - bump, np.abs(s - L / 2) - L / 2)
        return s, w / self.r, d, L, (tx, ty)

    def cracks(self, s, w, drop):
        """how near each point is to a glowing seam, 0 to 1, and which way that seam runs (its slope)"""
        best, lean = np.zeros_like(s), np.zeros_like(s)
        roll = self.turn(drop)
        for th0, p1, p2, p3, p4 in self.crack:
            th = th0 + roll + 0.30 * np.sin(0.42 * s + p1) + 0.16 * np.sin(1.15 * s + p2)
            dth = 0.126 * np.cos(0.42 * s + p1) + 0.184 * np.cos(1.15 * s + p2)
            front = np.cos(th) > 0.1
            slope = self.r * np.cos(th) * dth
            near = np.clip(1.25 - np.abs(w - np.sin(th)) * self.r / np.sqrt(1 + slope ** 2) / 0.62, 0, 1)
            near = near * front * smooth(-0.25, 0.45, np.sin(0.31 * s + p3) + 0.5 * np.sin(0.83 * s + p4))
            lean = np.where(near > best, slope, lean)
            best = np.maximum(best, near)
        for s0, th0, long, k in self.twig:                   # and short side cracks, a few letters long
            th = np.arcsin(np.clip(w, -1, 1))
            a = (th - th0 - roll + math.pi) % TAU - math.pi
            near = np.clip(1.2 - np.abs(s - s0 - k * a * 3) / 0.75, 0, 1) * (np.abs(a) < long) * 0.75
            lean = np.where(near > best, 1.0 / k, lean)
            best = np.maximum(best, near)
        return best, lean


class TopLog(Log):
    """the one that shifts: it stands against the pile, its high end drops, and it rolls as it lands"""

    def ends(self, drop):
        return (self.a[0] - 1.5 * drop, self.a[1] + 0.5 * drop), (self.b[0] + 8.0 * drop, self.b[1] + 16.0 * drop)

    def turn(self, drop):
        return 2.6 * drop


LOGS = [Log(38, 90.0, 90, 94.0, 4.4, 1), TopLog(39.5, 88.0, 77, 70.5, 3.9, 2), Log(29.5, 97.0, 86, 96.2, 5.0, 3)]


# ---------------------------------------------------------------- the fire
class Fire:
    """hot gas in a box of half-unit cells over the hearth, open at the top and at the sides. q is flame: it
    starts at 1 on the burning logs and burns away at a steady rate, so it frays from the outside in; T is the
    heat it leaves in the air, which cools slower and pulls everything up. Velocities live on the cell faces"""
    H = 0.5
    X0, Y0 = float(OL), 34.0
    NX, NY = int((OR + 1 - OL) / H), int((FLOOR - 34.0) / H)

    def __init__(self, seed=5):
        nx, ny = self.NX, self.NY
        self.u, self.v = np.zeros((ny, nx + 1), np.float32), np.zeros((ny + 1, nx), np.float32)
        self.q, self.T = np.zeros((ny, nx), np.float32), np.zeros((ny, nx), np.float32)
        self.rng = np.random.default_rng(seed)
        self.x = self.X0 + (np.arange(nx) + 0.5) * self.H
        self.y = self.Y0 + (np.arange(ny) + 0.5) * self.H
        self.x0f = self.X0 + np.arange(nx + 1) * self.H
        self.gx, self.gy = np.meshgrid(self.x, self.y)
        self.jj, self.ii = np.mgrid[0:ny, 0:nx].astype(np.float32)
        # the pressure is solved exactly: sines across, one small dense inverse per sine down
        k = np.arange(nx)
        S = np.sin(np.pi * (k[:, None] + 1) * (np.arange(nx)[None] + 0.5) / nx)
        self.S = (S / np.linalg.norm(S, axis=1, keepdims=True)).astype(np.float32)
        lam = 2 - 2 * np.cos(np.pi * (k + 1) / nx)
        A = np.zeros((nx, ny, ny))
        i = np.arange(ny)
        A[:, i, i] = 2 + lam[:, None]
        A[:, 0, 0] += 1
        A[:, -1, -1] -= 1
        A[:, i[1:], i[:-1]] = A[:, i[:-1], i[1:]] = -1
        self.Ainv = np.linalg.inv(A).astype(np.float32)
        self.noise = [(self.rng.uniform(0, TAU), k, w) for k, w in ((0.33, 5.1), (-0.52, 8.3), (0.87, -12.7), (-1.35, 17.9), (0.19, -3.3))]
        self.sparks = np.zeros((0, 8))                       # x, y, vx, vy, age, life, size, may leave the hearth
        self.uc, self.vc = np.zeros_like(self.q), np.zeros_like(self.q)
        self.pops = []                                       # (when, where, size, how loud), for the ear
        self.src(0.0)

    @staticmethod
    def sample(a, j, i):
        ny, nx = a.shape
        i, j = np.clip(i, 0, nx - 1.001), np.clip(j, 0, ny - 1.001)
        i0, j0 = i.astype(np.int32), j.astype(np.int32)
        fi, fj = i - i0, j - j0
        k = j0 * nx + i0
        f = a.ravel()
        return (f[k] * (1 - fi) + f[k + 1] * fi) * (1 - fj) + (f[k + nx] * (1 - fi) + f[k + nx + 1] * fi) * fj

    def src(self, drop):
        """where gas can leave the wood: a thin skin along the upper side of each log"""
        self.drop = drop
        skin = np.zeros_like(self.q)
        for n, lg in enumerate(LOGS):
            s, w, d, L, _ = lg.coords(self.gx, self.gy, drop)
            skin = np.maximum(skin, ((np.abs(d) < 0.8) & (w < -0.35) & (s > 5) & (s < L - (5, 13, 5)[n])) * (0.95, 0.92, 1.0)[n])
        self.skin = skin.astype(np.float32)

    def step(self, t, drop):
        if abs(drop - self.drop) > 1e-3:
            self.src(drop)
        nx, ny, h = self.NX, self.NY, self.H
        u, v = self.u, self.v
        # the wood breathes gas in patches that wander along it
        n = sum(np.sin(k * self.x + w * t + p + 0.9 * np.sin(0.21 * self.x + 1.7 * t)) for p, k, w in self.noise) / 2.2
        x0 = 53.0
        arch = 1.0 - 0.25 * smooth(20, 33, np.abs(self.x - MID))
        reach = 1 - smooth(spread(t) - 4, spread(t) + 1, np.abs(self.x - x0))
        a = fuel(t) * np.clip(0.62 + 0.70 * n, 0, 1.15) * arch * reach
        s = self.skin * a[None].astype(np.float32)
        hot = s > 0.05
        self.q = np.where(hot, np.maximum(self.q, np.minimum(1.15 * s, 1.15)), self.q)
        self.T = np.where(hot, np.maximum(self.T, s), self.T)
        # forces: heat rises, eddies are kept alive, the air is never quite still
        fy = -BUOY * self.T
        uc, vc = 0.5 * (u[:, 1:] + u[:, :-1]), 0.5 * (v[1:] + v[:-1])
        w = np.gradient(vc, h, axis=1) - np.gradient(uc, h, axis=0)
        aw = np.abs(w)
        gy, gx = np.gradient(aw, h)
        m = np.hypot(gx, gy) + 1e-3
        fx = CONF * (gy / m) * w
        fy = fy - CONF * (gx / m) * w
        fx = fx + self.T * GUST * (np.sin(0.23 * self.gy + 9.1 * t) + np.sin(0.41 * self.gy + 0.2 * self.gx + 14.3 * t + 2))
        # and it leans, slowly, one way and the other: each tongue in its own time, the tips most of all
        high = np.clip((92 - self.gy) / 30, 0.15, 1.2)
        fx = fx + np.clip(self.T, 0, 0.8) * high * SWAY * (np.sin(2.3 * t + 0.05 * self.gy) + 0.8 * np.sin(3.9 * t + 0.11 * self.gx + 0.10 * self.gy)
                                                          + 0.9 * np.sin(6.1 * t - 0.17 * self.gx + 0.16 * self.gy))
        u[:, 1:-1] += DT * 0.5 * (fx[:, 1:] + fx[:, :-1])
        v[1:-1] += DT * 0.5 * (fy[1:] + fy[:-1])
        # the chimney draws: near the sides the air moves in towards the fire, so it stands over the logs
        off = (self.x0f - MID) / 39.0
        want = -DRAW * np.sign(off) * smooth(0.45, 0.85, np.abs(off))
        u += DT * 6.0 * smooth(0.55, 0.95, np.abs(off))[None].astype(np.float32) * (want[None] - u)
        u -= DT * PULL * off[None].astype(np.float32)
        # only the fire keeps its eddies: the cool air around it is thick, so no great slow wheel can build up
        thick = 0.9 + STILL * (1 - np.clip(self.T / 0.25, 0, 1))
        u[:, 1:-1] *= 1 - DT * 0.5 * (thick[:, 1:] + thick[:, :-1])
        v[1:-1] *= 1 - DT * 0.5 * (thick[1:] + thick[:-1])
        # pressure: burning gas swells a little, everything else keeps its volume
        div = u[:, 1:] - u[:, :-1] + v[1:] - v[:-1] - 5.0 * h * s
        P = np.einsum("kij,jk->ik", self.Ainv, -(div @ self.S.T), optimize=True) @ self.S
        u[:, 1:-1] -= P[:, 1:] - P[:, :-1]
        u[:, 0] -= 2 * P[:, 0]
        u[:, -1] += 2 * P[:, -1]
        v[1:-1] -= P[1:] - P[:-1]
        v[0] -= 2 * P[0]
        v[-1] = 0
        # everything is carried along
        k = DT / h
        uc, vc = 0.5 * (u[:, 1:] + u[:, :-1]), 0.5 * (v[1:] + v[:-1])
        jj, ii = self.jj, self.ii
        bi, bj = ii - k * uc, jj - k * vc
        mi, mj = ii - 0.5 * k * uc, jj - 0.5 * k * vc
        bi, bj = ii - k * self.sample(uc, mj, mi), jj - k * self.sample(vc, mj, mi)
        nuc, nvc = self.sample(uc, bj, bi), self.sample(vc, bj, bi)
        u[:, 1:-1] += 0.5 * ((nuc - uc)[:, 1:] + (nuc - uc)[:, :-1])
        v[1:-1] += 0.5 * ((nvc - vc)[1:] + (nvc - vc)[:-1])
        q1 = self.sample(self.q, bj, bi)                      # there, and back again: what the trip blurred is put back
        back = self.sample(q1, jj + (jj - bj), ii + (ii - bi))
        q = q1 + 0.5 * (self.q - back)
        i0, j0 = np.clip(bi.astype(int), 0, nx - 2), np.clip(bj.astype(int), 0, ny - 2)
        c = np.stack([self.q[j0, i0], self.q[j0 + 1, i0], self.q[j0, i0 + 1], self.q[j0 + 1, i0 + 1]])
        q = np.clip(q, c.min(0), c.max(0))
        # cold air is drawn in between the tongues in pockets that rise with them: there the flame tears
        rise = self.gy + 46 * t
        tear = np.sin(0.21 * rise + 1.3 * np.sin(0.16 * self.gx + 1.1 * t)) * np.sin(0.24 * self.gx + 0.07 * rise + 1.9 * np.sin(0.7 * t))
        self.q = np.clip(q - DT * (COOL_A + COOL_B * q) * (1 + TEAR * np.clip(tear, -0.35, 1)), 0, None)
        self.T = np.clip(self.sample(self.T, bj, bi) * (1 - COOL_T * DT), 0, None)
        self.q[:2] = 0
        self.uc, self.vc = uc, vc
        self.fly(t, drop)

    def add(self, t, x, y, vx, vy, life, size, out=0.0, loud=1.0):
        life = np.minimum(life, max(0.05, LOOP - 0.4 - t % LOOP))
        new = np.stack(np.broadcast_arrays(x, y, vx, vy, 0.0, life, size, out), -1).reshape(-1, 8).astype(float)
        self.sparks = np.vstack([self.sparks, new])
        self.pops += [(t, s[0], s[6], loud) for s in new]

    def fly(self, t, drop):
        """sparks: single grains pulled along by the gas, heavier than it, glowing until they are burnt"""
        r = self.rng
        if abs(t - T_CATCH + 0.10) < DT / 2:
            self.add(t, r.uniform(51, 55, 14), 85.0, r.uniform(-22, 22, 14), r.uniform(-60, -20, 14), r.uniform(0.3, 0.9, 14), r.uniform(0.6, 1, 14), loud=0.5)
        if r.random() < 9.0 * fuel(t) * DT:
            self.add(t, r.uniform(42, 78), r.uniform(78, 90), r.uniform(-9, 9), r.uniform(-45, -20), r.uniform(0.7, 1.7), r.uniform(0.3, 1), loud=0.8)
        a = t - T_LAND                                       # the log lands: a burst, and then a shower
        k = 17 if 0 <= a < 0.10 else 4 if 0.10 <= a < 0.55 else 0
        if k:
            way = r.normal(-math.pi / 2, 0.75, k)
            sp = r.uniform(50, 215, k)
            self.add(t, r.uniform(56, 88, k), r.uniform(82, 90, k), sp * np.cos(way), sp * np.sin(way), r.uniform(0.8, 2.4, k), r.uniform(0.3, 1, k), 1.0, 0.5)
        s = self.sparks
        if not len(s):
            return
        i, j = (s[:, 0] - self.X0) / self.H - 0.5, (s[:, 1] - self.Y0) / self.H - 0.5
        inside = (i > 0) & (i < self.NX - 1) & (j > 0)
        gu, gv = np.where(inside, self.sample(self.uc, j, i), 0), np.where(inside, self.sample(self.vc, j, i), -8)
        s[:, 2] += DT * (2.2 * (gu + 7 * np.sin(5 * t + 9 * s[:, 6]) - s[:, 2]))
        s[:, 3] += DT * (2.2 * (0.55 * gv - s[:, 3]) + 26)
        s[:, 0] += DT * s[:, 2]
        s[:, 1] += DT * s[:, 3]
        s[:, 4] += DT
        self.sparks = s[(s[:, 4] < s[:, 5]) & (s[:, 1] < FLOOR + 14 * s[:, 7])]

    def power(self):
        return float((np.clip(self.q, 0, 1.1) ** 1.5).mean())


BUOY, CONF, GUST = 230.0, 8.5, 46.0
SWAY, TEAR = 62.0, 1.5
DRAW, PULL, STILL = 15.0, 9.0, 3.0
COOL_A, COOL_B, COOL_T = 0.95, 0.35, 1.5


HEAT = np.array([[0.0, .20, .01, .00], [0.12, .45, .03, .00], [0.30, .88, .15, .01], [0.48, 1.0, .38, .03], [0.66, 1.0, .62, .13],
                 [0.84, 1.0, .84, .38], [1.0, 1.0, .95, .72]])


def heat(q):
    """the colour of a flame: deep red tips, orange, a white-yellow core"""
    return np.stack([np.interp(q, HEAT[:, 0], HEAT[:, k]) for k in (1, 2, 3)], -1)


# ---------------------------------------------------------------- the light: the flames, seen from the room
class Light:
    """the fire as 6 x 5 lamps, each as bright as the flame in its patch at this moment, and the coals.
    Whatever is drawn asks at(x, y, nx, ny): how much light arrives there, on a side that faces (nx, ny)"""
    NXP, NYP = 6, 5

    def __init__(self, fire, t, slow=None):
        q = np.clip(fire.q, 0, 1.1) ** 1.5
        ny, nx = fire.NY // self.NYP, fire.NX // self.NXP
        e = q[-ny * self.NYP:, :nx * self.NXP].reshape(self.NYP, ny, self.NXP, nx)
        self.e = np.concatenate([e.mean((1, 3)).ravel(), [0.016 * glow(t) ** 2]]) * 1.35
        gx = fire.x[:nx * self.NXP].reshape(self.NXP, nx).mean(1)
        gy = fire.y[-ny * self.NYP:].reshape(self.NYP, ny).mean(1)
        px, py = np.meshgrid(gx, gy)
        self.x, self.y = np.append(px.ravel(), MID), np.append(py.ravel(), 98.0)
        self.fire = float(self.e.sum())
        # the eye opens in the dark, but slowly: it follows the fire, so every flicker of the flames shows on the stones
        used = self.fire if slow is None else max(slow * 40.5, 0.5 * self.fire)
        self.e *= 2.3 / (0.02 + used) ** 0.42
        a = t - T_LAND                                       # the burst is a lamp too, for a moment
        self.e[(self.NYP - 2) * self.NXP + 4] += 2.6 * math.exp(-a / 0.40) * min(1.0, a / 0.05) if a > 0 else 0.0
        self.total = float(self.e.sum())

    def at(self, x, y, nx=None, ny=None, wrap=0.35, reach=21.0):
        x, y = np.asarray(x, float)[..., None], np.asarray(y, float)[..., None]
        dx, dy = self.x - x, self.y - y
        d2 = dx * dx + dy * dy
        w = 1 / (1 + d2 / reach ** 2) ** 1.25
        if nx is not None:
            face = (dx * np.asarray(nx)[..., None] + dy * np.asarray(ny)[..., None]) / np.sqrt(d2 + 9)
            w = w * np.clip(wrap + (1 - wrap) * face, 0, 1)
        return (w * self.e).sum(-1)


WARM = np.array([1.0, 0.56, 0.20])


def lit(col, L):
    """a surface by firelight: its own colour, seen in orange, never washed out"""
    L = np.asarray(L, float)
    L = 1.15 * L / (1 + 0.30 * L)
    return np.asarray(col, float) * WARM ** 0.5 * L[..., None] if L.ndim else np.asarray(col, float) * WARM ** 0.5 * float(L)


# ---------------------------------------------------------------- shapes
def ell(cx, cy, a, b, rot=0.0):
    c, s = math.cos(rot), math.sin(rot)
    u, v = (X - cx) * c + (Y - cy) * s, -(X - cx) * s + (Y - cy) * c
    return (np.hypot(u / a, v / b) - 1) * min(a, b)


def smin(a, b, k):
    h = np.clip(0.5 + 0.5 * (b - a) / k, 0, 1)
    return b + (a - b) * h - k * h * (1 - h)


def normal(d):
    gy, gx = np.gradient(d, ASPECT, 1.0)
    n = np.hypot(gx, gy) + 1e-9
    return gx / n, gy / n


def rim_of(d, nx, ny):
    """the outermost cells of a shape: one character thick, whichever way it leans"""
    return (d < 0) & (d > -np.maximum(np.abs(nx), ASPECT * np.abs(ny)))


def seg(ax, ay, bx, by):
    dx, dy = bx - ax, by - ay
    u = np.clip(((X - ax) * dx + (Y - ay) * dy) / (dx * dx + dy * dy + 1e-9), 0, 1)
    return np.hypot(X - ax - u * dx, Y - ay - u * dy), u


def capsule(ax, ay, bx, by, r0, r1=None):
    r1 = r0 if r1 is None else r1
    dx, dy = bx - ax, by - ay
    u = np.clip(((X - ax) * dx + (Y - ay) * dy) / (dx * dx + dy * dy + 1e-9), 0, 1)
    return np.hypot(X - ax - u * dx, Y - ay - u * dy) - (r0 + (r1 - r0) * u)


def tri(p0, p1, p2):
    d = np.full(X.shape, -1e9)
    pts = (p0, p1, p2)
    sgn = np.sign((p1[0] - p0[0]) * (p2[1] - p0[1]) - (p1[1] - p0[1]) * (p2[0] - p0[0]))
    for a, b in zip(pts, pts[1:] + pts[:1]):
        ex, ey = b[0] - a[0], b[1] - a[1]
        d = np.maximum(d, sgn * ((X - a[0]) * ey - (Y - a[1]) * ex) / math.hypot(ex, ey))
    return d


def outline(d):
    """the one-cell rim of a shape, and the glyph that leans along it"""
    gy, gx = np.gradient(d, ASPECT, 1.0)
    n = np.hypot(gx, gy) + 1e-9
    nx, ny = gx / n, gy / n
    inside = np.pad(d < 0, 1)
    rim = inside[1:-1, 1:-1] & ~(inside[:-2, 1:-1] & inside[2:, 1:-1] & inside[1:-1, :-2] & inside[1:-1, 2:])
    return rim, stroke(-ny, nx, nx, ny), nx, ny


def blur(a, s):
    """a Gaussian blur of a field on the character grid"""
    n = int(3 * s) + 1
    k = np.exp(-0.5 * (np.arange(-n, n + 1) / s) ** 2)
    k /= k.sum()
    a = np.apply_along_axis(np.convolve, 0, np.pad(a, ((n, n), (0, 0)), mode="edge"), k, "valid")
    return np.apply_along_axis(np.convolve, 1, np.pad(a, ((0, 0), (n, n)), mode="edge"), k, "valid")


# ---------------------------------------------------------------- the surround
def arch_y(x):
    """the top of the opening: a shallow arch"""
    return 46.0 + 5.5 * (np.abs(x - MID) / 39.0) ** 2.2


OPEN = (COL >= OL) & (COL <= OR) & (Y > arch_y(X)) & (ROW <= OB)


def lay_stones():
    """a number for every stone: the jambs in courses, a fan of wedges over the opening"""
    ids = np.zeros((ROWS, COLS), int)
    wall = (COL >= 7) & (COL <= 112) & (ROW > MB) & (ROW <= OB) & ~OPEN
    course = (ROW - MB - 1) // 6
    shift = (course % 2) * 7
    ids[wall] = (1000 + course * 40 + (COL + shift) // 14)[wall]
    ring = wall & (Y > arch_y(X) - 9.5) & (COL >= OL - 6) & (COL <= OR + 6) & (ROW < 41)
    fan = np.floor((X - MID) / (1 + (arch_y(X) - Y) / 95.0) / 8.4 + 0.5)
    ids[ring] = (5000 + fan)[ring]
    return ids


STONES = lay_stones()
TONE = np.random.default_rng(3).uniform(0.6, 1.1, 9000)


def draw_hearth(cv, L):
    ids = STONES
    pad = np.pad(ids, 1)
    c, r, l, dn, up = pad[1:-1, 1:-1], pad[1:-1, 2:], pad[1:-1, :-2], pad[2:, 1:-1], pad[:-2, 1:-1]
    on = ids > 0
    mortar = on & ((r != c) & (r > 0) | (dn != c) & (dn > 0))
    light = L.at(X, Y) * TONE[ids]
    # each stone is a little round: brighter on the side towards the fire
    face = on & ~mortar
    lip = face & ((l == 0) & (X > MID) | (r == 0) & (X < MID) | (dn == 0) & (ROW < OB))
    lv = light * (0.75 + 0.5 * HASH)
    show = face & (lv > 0.07 + 0.12 * HASH2)
    cv.put(show, pick(STONE, lv * 0.95), lit((0.80, 0.59, 0.46), 1.50 * light ** 1.1))
    cv.put(lip & (light > 0.02), stroke(np.where(dn == 0, 1.0, 0.0), np.where(dn == 0, 0.0, 1.0)), lit((1.0, 0.76, 0.52), 1.5 * light))
    # the floor of the hearth and the light that lies on it
    row = (ROW == OB + 1) & (COL >= 3) & (COL <= 116)
    cv.put(row, GI["_"], lit((0.95, 0.72, 0.50), 0.95 * L.at(X, Y)))


def draw_mantel(cv, L):
    l = L.at(X, Y, reach=30.0)
    shelf = (COL >= 3) & (COL <= 116)
    cv.put(shelf & (ROW == MT), GI["_"], lit((0.80, 0.52, 0.32), 1.0 * l))
    cv.put(shelf & (ROW == MT + 1), pick(WOOD, HASH2), lit((0.58, 0.34, 0.18), 0.75 * l))
    cv.put(shelf & (ROW == MB), GI["="], lit((0.95, 0.60, 0.34), 1.25 * l))


# ---------------------------------------------------------------- the garland, the stockings, the candles
NODES = (12.0, 36.0, 60.0, 84.0, 108.0)
SAG, GY = 5.6, (MT + 0.6) * ASPECT


def garland_y(x):
    u = (np.asarray(x) - 12.0) / 24.0 % 1.0
    return GY + SAG * 4 * u * (1 - u)


BULBS = [n + dx for n in NODES[:-1] for dx in (4.0, 9.3, 14.7, 20.0)]
HUES = [(1.0, .20, .12), (1.0, .72, .22), (.30, .95, .35), (.35, .62, 1.0)]


def bulbs_lit(t):
    """one more bulb for every note of the tune; the last eight notes take them away again, two by two, from
    the ends inwards. Once they all burn, each further note still makes one of them swell"""
    n = len(BULBS)
    out = []
    for k, on in enumerate(music.T_BULBS):
        off = music.T_DIM[min(k, n - 1 - k)]
        x = float(smooth(-0.001, 0.05, t - on)) * (1 - float(smooth(0, 0.45, t - off)))
        beats = [on] + [b for i, b in enumerate(music.NOTE[20:-8]) if (5 * i) % n == k]
        swell = max([math.exp(-(t - b) / 0.30) for b in beats if t >= b], default=0.0)
        out.append((x, x * (1 + 1.3 * swell)))
    return out


def draw_garland(cv, t, L):
    x = X
    gy = garland_y(X)
    slope = np.gradient(gy, axis=1)
    d = Y - gy
    thick = 1.75 + 0.6 * np.sin(1.9 * X) * np.sin(0.7 * X + 1)
    body = (np.abs(d) < thick) & (X > NODES[0]) & (X < NODES[-1])
    l = L.at(X, Y, reach=30.0) * (0.80 + 0.28 * d)
    way = (COL + 2 * ROW) % 4                                # needles comb outwards from the string
    g = np.where(d < -0.5, np.where(way < 2, GI["\\"], GI["/"]), np.where(way < 2, GI["/"], GI["\\"]))
    g = np.where(np.abs(d) < 0.6, np.where(HASH < 0.5, GI["%"], GI["*"]), g)
    cv.put(body, g, lit((0.26, 0.62, 0.24), (1.2 + 0.7 * HASH) * l))
    for k, (bx, (on, shine)) in enumerate(zip(BULBS, bulbs_lit(t))):
        by = float(garland_y(bx)) + 1.0
        hue = np.array(HUES[k % 4])
        dim = float(L.at(bx, by, reach=30.0))
        col = lit(0.5 * hue + 0.10, 0.8 * dim) * (1 - on) + on * np.clip(hue * 1.0 + 0.18, 0, 1.1)
        cv.dot(bx, by, "@" if on > 0.5 else "o", col)
        if on > 0:
            cv.b += (shine * (0.30 * np.exp(-((X - bx) ** 2 + (Y - by) ** 2) / 3.5) + 0.05 * np.exp(-np.hypot(X - bx, Y - by) / 3.5)))[..., None] * hue


def draw_stocking(cv, x0, L, col, kind):
    """a cuff, a leg, a heel and a toe that points right; knit in rows"""
    y0 = 24.6
    leg, _ = seg(x0 - 1.0, y0 + 2, x0 - 1.0, y0 + 11.0)
    foot, _ = seg(x0 - 0.6, y0 + 12.6, x0 + 4.4, y0 + 13.6)
    d = smin(leg - 3.7, foot - 3.3, 1.4)
    d = np.maximum(d, y0 - Y)
    nx, ny = normal(d)
    cuff = np.maximum(np.abs(X - x0 + 1.0) - 4.6, np.abs(Y - y0 - 1.33) - 2.0)
    cv.clear((np.minimum(d, cuff) < 1.15) & (ROW > MB))
    l = L.at(X, Y, nx * smooth(-3, 0, d), 0.5 + 0.5 * ny * smooth(-3, 0, d), 0.45, reach=27.0) * 1.35
    inside = d < 0
    band = (ROW - int(y0 / ASPECT)) % 4 == 3 if kind == 0 else np.zeros_like(inside) if kind == 1 else (ROW + COL) % 6 == 0
    white = np.array([1.0, 0.90, 0.78])
    colr = np.where((inside & band)[..., None], white * 0.85, np.array(col))
    cv.put(inside, pick(WOOL, 0.25 + 0.55 * l + 0.15 * (COL % 2)), colr * lit((1, 1, 1), 0.85 * l))
    rim = rim_of(d, nx, ny)
    cv.put(rim, stroke(-ny, nx, nx, ny), np.array(col) * 1.25 * lit((1, 1, 1), 1.15 * l) + 0.03 * l[..., None])
    cv.put(cuff < 0, np.where(COL % 2 == 0, GI["#"], GI["%"]), lit(white, 1.25 * L.at(X, Y, reach=27.0)))


STOCKINGS = [(36.0, (0.95, 0.13, 0.08), 0), (60.0, (0.16, 0.50, 0.20), 1), (84.0, (0.95, 0.13, 0.08), 2)]
CANDLES = [(17.0, 6.0, music.T_CANDLES[0], music.NOTE[-1] + 0.6), (103.0, 6.0, music.T_CANDLES[1], music.NOTE[-1])]


def draw_candle(cv, x, h, t, L, lights, out):
    """a short pillar of wax on the shelf, with a small quiet flame that catches with a phrase of the tune"""
    on = float(smooth(0, 0.10, t - lights) * (1 - smooth(0, 0.7, t - out)))
    on *= 1 + 0.5 * math.exp(-max(t - lights, 0) / 0.25)
    top = MT + 1 - int(h)
    l = float(L.at(x, top * ASPECT, reach=34.0))
    for r in range(top, MT + 1):
        thr = on * math.exp(-(r - top) / 2.2)
        c = lit((0.9, 0.78, 0.60), 0.55 * l) + np.array([1.0, 0.70, 0.36]) * 0.75 * thr
        cv.text(r, int(x) - 2, "|" + (":::" if r > top else "___") + "|" if r > top else " ___ ", c)
    if on > 0.02:
        f = on * (1 + 0.06 * math.sin(TAU * 5.3 * t + x) + 0.05 * math.sin(TAU * 8.1 * t))
        for r, s, c in ((top, "'", (1.0, .6, .25)), (top - 1, "0", (1.0, .95, .72)), (top - 2, "|" if f > 0.96 else "'", (1.0, .70, .28))):
            if r != top:
                cv.text(r, int(x), s, np.array(c) * min(1, f))
        fx, fy = int(x) + 0.5, (top - 0.7) * ASPECT
        cv.b += (f * (0.16 * np.exp(-np.hypot(X - fx, Y - fy) / 2.6) + 0.035 * np.exp(-np.hypot(X - fx, Y - fy) / 9)))[..., None] * WARM


# ---------------------------------------------------------------- the logs, the coals, the flames, on the page
def coal(h):
    """the colour of something that glows by itself"""
    h = np.clip(h, 0, 1.2)
    return np.stack([np.interp(h, [0, .25, .6, 1, 1.2], [0, .42, .95, 1, 1]), np.interp(h, [0, .25, .6, 1, 1.2], [0, .02, .20, .55, .8]),
                     np.interp(h, [0, .25, .6, 1, 1.2], [0, .0, .02, .12, .4])], -1)


def draw_log(cv, n, t, L, drop):
    """bark along the log, firelight on its round upper side, a few fine glowing cracks that run with the grain"""
    lg = LOGS[n]
    s, w, d, ln, (tx, ty) = lg.coords(X, Y, drop)
    inside = (d < 0) & (Y < FLOOR + 0.3)
    nx, ny = normal(d)
    here = relaid(t) if n == 1 else 1.0
    cv.clear(inside)
    near = L.at(X, Y - 4, reach=14.0) * here
    lv = np.clip(near * smooth(0.9, -1.0, w), 0, 1.2)
    row = np.floor((np.arcsin(np.clip(w, -1, 1)) - lg.turn(drop)) * 2.6 + 0.35 * np.sin(0.5 * s + lg.ph[2]))      # lines of bark, broken here and there
    grain = (np.sin(0.75 * s + 2.4 * row + lg.ph[3]) > -0.45) & (row % 2 == 0)
    along = stroke(np.full_like(X, tx), np.full_like(X, ty))
    cv.put(inside & grain, np.where(lv > 0.10, along, GI["."]), lit((0.80, 0.40, 0.18), 0.16 * near + 0.75 * lv))
    seam, lean = lg.cracks(s, w, drop)
    pulse = 0.80 + 0.20 * np.sin(TAU * 5 * t / LOOP + 0.3 * s + lg.ph[2])
    hot = here * glow(t) * seam * pulse * smooth(1, 6, np.minimum(s, ln - s))
    cv.put(inside & (hot > 0.20), stroke(tx - ty * lean, ty + tx * lean), coal(hot * 1.05))
    cv.b += (inside * np.clip(hot, 0, 1) ** 1.5 * 0.16)[..., None] * np.array([1.0, 0.15, 0.02])
    rim = rim_of(d, nx, ny) & inside
    r = L.at(X, Y - 2, nx, ny, (0.10, 0.50, 0.10)[n], reach=15.0) * here * (1.0, 1.35, 1.0)[n]
    cv.put(rim & (r > 0.05), stroke(-ny, nx, nx, ny), lit((1.0, 0.58, 0.28), 1.05 * r))
    draw_end(cv, lg, n, L, drop, (tx, ty), here)


def draw_end(cv, lg, n, L, drop, way, here=1.0):
    """the sawn end: a rim, a ring, a heart, and the split in it that shows how far the log has rolled"""
    ex, ey = lg.ends(drop)[(1, 1, 0)[n]]
    tilt = math.atan2(way[1], way[0])
    e = ell(ex, ey, 3.7, lg.r + 0.3, tilt)
    enx, eny = normal(e)
    cap = (e < 0) & (Y < FLOOR + 0.3)
    el = np.clip(L.at(X, Y - 3, reach=16.0), 0, 1.3) * here
    cv.clear(cap)
    ring = ell(ex, ey, 1.75, lg.r * 0.52, tilt)
    rx, ry = normal(ring)
    cv.put(rim_of(ring, rx, ry), stroke(-ry, rx, rx, ry), lit((0.9, 0.52, 0.28), 0.42 * el))
    if n == 1:
        a = 0.6 + lg.turn(drop)
        split, u = seg(ex, ey, ex + 3.4 * math.cos(a), ey + 3.8 * math.sin(a))
        cv.put((split < 0.7) & cap, stroke(np.array(math.cos(a)), np.array(math.sin(a))), lit((1.0, 0.60, 0.30), 1.5 * el))
    cv.put(rim_of(e, enx, eny) & cap, stroke(-eny, enx, enx, eny), lit((1.0, 0.64, 0.34), (1.9 if n == 1 else 0.85) * el))


def relaid(t):
    """in the last dark second the fallen log's embers go out, and wake where the loop begins"""
    return float(1 - smooth(T_SWAP - 0.8, T_SWAP - 0.05, t) + smooth(T_SWAP + 0.05, LOOP - 0.1, t))


BED = [(float(x), FLOOR - 0.6 - ASPECT * r) for r in range(4) for x in range(31 + 3 * r * r, 92 - 3 * r * r)]
BED_H = np.random.default_rng(8).random((len(BED), 3))


def draw_coals(cv, t):
    """the bed under the logs: each coal breathes on its own"""
    g = glow(t)
    for (x, y), (a, b, c) in zip(BED, BED_H):
        h = g * (0.16 + 1.20 * a ** 1.3) * (0.78 + 0.22 * math.sin(TAU * int(3 + 6 * b) * t / LOOP + TAU * c)) * (1 - 0.7 * (abs(x - MID) / 31) ** 2)
        if h > 0.17:
            cv.dot(x + 0.5, y, ".::**"[min(4, int(h * 5.0))], coal(h))
    # motes: while the fire sleeps a few grains still climb out of the bed, on paths that close with the loop
    quiet = 1 - min(1.0, fuel(t) * 4)
    for k in range(7 if quiet > 0 else 0):
        u = (t / 3.0 + k * 0.391) % 1.0
        x, y = 44 + 5.1 * k + 2.2 * math.sin(5 * u + 2.1 * k), 92 - (26 + 9 * math.sin(3.3 * k)) * u
        h = quiet * (1 - u) * min(1, 8 * u) * (0.75 + 0.25 * math.sin(40 * u + k))
        if h > 0.12:
            cv.dot(x, y, "+" if h > 0.6 else "'" if h > 0.3 else ".", coal(0.85 * h))
    cv.b += (0.17 * g * np.exp(-((X - MID) / 22) ** 2 - ((Y - FLOOR + 2) / 4.0) ** 2) * OPEN)[..., None] * np.array([1.0, 0.13, 0.01])


def flame_field(fire):
    """the flame as the page sees it: the mean over each character cell"""
    q = np.zeros((ROWS, COLS))
    for oy in (-0.42, 0.0, 0.42):
        for ox in (-0.25, 0.25):
            q += fire.sample(fire.q, (Y + oy - fire.Y0) / fire.H - 0.5, (X + ox - fire.X0) / fire.H - 0.5)
    inside = (X > fire.X0) & (X < fire.X0 + fire.NX * fire.H) & (Y > fire.Y0)
    return q / 6 * inside * OPEN


def draw_flames(cv, fire, only=None, gain=1.0):
    q = flame_field(fire) * gain
    i, j = (X - fire.X0) / fire.H - 0.5, (Y - fire.Y0) / fire.H - 0.5
    uu, vv = fire.sample(fire.uc, j, i), fire.sample(fire.vc, j, i)
    gy, gx = np.gradient(q, ASPECT, 1.0)
    slope = np.hypot(gx, gy)
    nx, ny = -gx / (slope + 1e-6), -gy / (slope + 1e-6)
    on = q > 0.055
    if only is not None:
        on &= only
    # the edge of a tongue runs along its outline, the inside of it along the way the gas goes
    edge = stroke(-ny, nx, nx, ny)
    # and gas that goes straight up is never a ruled line: it takes the bend of the stream it is in
    flow = stroke(uu, vv, flat="~")
    bend = np.gradient(uu / (np.abs(vv) + 12.0), ASPECT, axis=0)
    upright = flow == GI["|"]
    flow = np.where(upright, np.where(bend > 0.012, GI[")"], np.where(bend < -0.012, GI["("], np.where(uu > 0, GI["/"], GI["\\"]))), flow)
    flow = np.where(upright & (HASH < 0.22), pick(fam(";s"), HASH2), flow)
    tight = slope > 0.10
    g = np.where(q < 0.15, pick(TIP, q / 0.15), 0)
    mid = (q >= 0.15) & (q < 0.50)
    g = np.where(mid, np.where(tight, edge, flow), g)
    curl = mid & tight & (np.abs(nx) > 0.80) & (q > 0.32)
    g = np.where(curl, np.where(nx < 0, GI["{"], GI["}"]), g)
    g = np.where((q >= 0.50) & (q < 0.72), np.where(tight & (HASH < 0.6), edge, pick(BODY, (q - 0.50) / 0.22)), g)
    g = np.where(q >= 0.72, pick(CORE, (q - 0.72) / 0.30), g)
    cv.put(on, g, heat(q))
    cv.b[on] = 0
    soft = np.clip(q, 0, 1)
    cv.b += (soft ** 1.3 * np.where(OPEN if only is None else only, 1.0, 0.0))[..., None] * heat(q * 0.8) * 0.30
    return q


def draw_sparks(cv, fire):
    for x, y, vx, vy, age, life, size, out in fire.sparks:
        r, c = int(y / ASPECT), int(x)
        if not (0 <= r < ROWS and 0 <= c < COLS) or not (OPEN[r, c] or (out and r > MB + 3)):
            continue
        f = age / life
        h = (1.15 - 0.85 * f) * (0.6 + 0.4 * size)
        sp = math.hypot(vx, vy)
        ch = "*" if h > 0.92 else "+" if h > 0.72 else CHARS[int(stroke(np.array(vx), np.array(vy)))] if sp > 42 else "'" if h > 0.4 else "."
        cv.dot(x, y, ch, coal(h) + (0.25 if h > 0.9 else 0))
        cv.b += (0.09 * h * np.exp(-((X - x) ** 2 + (Y - y) ** 2) / 1.6))[..., None] * np.array([1.0, 0.35, 0.05])


# ---------------------------------------------------------------- the rug and the cat
CATX, CATY = 66.0, 96.0 * ASPECT            # the cat: its middle, and the rug under it


def draw_rug(cv, L):
    """a thin oval rug lying flat: its two edges drawn a third of a row fine, an inner border, a few woven
    dashes; the cat's shadow lies on it"""
    cx, cy = 62.0, CATY - 5.4
    shade = smooth(4.0, -2.0, ell(CATX - 2, CATY + 1.0, 27.0, 8.0))
    red = lit((0.95, 0.24, 0.13), 1.9 * L.at(X, Y, reach=21.0) * (1 - 0.8 * shade))
    for a, b, k in ((51.0, 6.6, 1.0), (45.5, 4.8, 0.6)):
        q = 1 - ((X - cx) / a) ** 2
        h = b * np.sqrt(np.clip(q, 0, 1))
        for y in (cy - h, cy + h):
            cv.put((q > 0) & (ROW == np.floor(y / ASPECT)), thirds(y), red * k)
    inside = ell(cx, cy, 45.5, 4.8) < -1.2
    cv.put(inside & (ROW % 2 == 0) & (np.sin(0.7 * X + 2.0 * ROW) > 0.72), GI["~"], red * 0.45)


EAR_FLICKS = [(T_LAND + 0.08, 1.0), (T_LAND + 0.64, -0.75), (T_LAND + 1.54, 0.55), (T_LAND + 5.4, 0.4)]
FURLIGHT = np.array([1.0, 0.60, 0.26])


def rim_col(L):
    """firelight on fur: orange, going pale gold where it is brightest"""
    L = np.asarray(L, float)[..., None]
    return L * (FURLIGHT + np.array([0.0, 0.30, 0.32]) * np.clip(L - 0.35, 0, 1))


class Cat:
    """curled up asleep between us and the fire: an arched back, the head tucked down on the paws, the tail
    brought round the front. It is a dark shape; the fire behind it draws a bright rim along the back, the
    head and the ears, and that rim flickers as the fire does. It breathes; an ear is a spring that the
    falling log flicks"""

    def __init__(self):
        self.ear, self.ev = 0.0, 0.0

    def step(self, t):
        tt = t % LOOP
        kick = sum(a * math.exp(-((tt - t0) / 0.045) ** 2) for t0, a in EAR_FLICKS)
        self.ev += DT * (175 * kick - 200 * self.ear - 9 * self.ev)
        self.ear += DT * self.ev

    def shape(self, t):
        br = 1 + 0.055 * math.sin(TAU * 8 * t / LOOP)        # eight slow breaths a loop
        gy = CATY
        hx, hy = CATX - 15.5, gy - 7.2
        back = smin(ell(CATX + 7.5, gy - 9.5 * br, 12.5, 9.8 * br), ell(CATX - 5.5, gy - 7.0 * br, 10.0, 7.3 * br), 5.0)
        head = ell(hx, hy, 8.4, 6.7)
        paws = capsule(hx - 6.8, gy - 1.7, hx + 3.0, gy - 1.7, 1.7)
        tail = capsule(CATX + 20.0, gy - 7.0, CATX + 17.5, gy - 2.8, 2.9, 2.8)
        tail = smin(tail, capsule(CATX + 17.5, gy - 2.8, CATX - 2.0, gy - 2.5, 2.8, 2.4), 1.2)
        tail = smin(tail, capsule(CATX - 2.0, gy - 2.5, hx + 7.5, gy - 3.6, 2.4, 1.7), 1.0)
        d = np.minimum(smin(smin(back, head, 1.2), tail, 1.0), paws)
        ears = []
        for sgn, k in ((-1, 0.35 * self.ear), (1, self.ear)):               # each ear: its two corners on the head, and its tip
            bx = hx + sgn * 4.9
            a, b = (bx - 2.5, hy - 4.6), (bx + 2.5, hy - 4.6)
            tip = (bx + sgn * 0.7 + 4.0 * k, hy - 9.6 + 2.0 * abs(k))
            ears.append((tri(a, b, tip), a, b, tip))
            d = np.minimum(d, ears[-1][0])
        return np.maximum(d, Y - gy), tail, head, (hx, hy), ears, br

    def draw(self, cv, lamp, flick, t):
        """lamp: the fire as it burns at this moment; flick: how much brighter or dimmer it is than a moment ago"""
        lit = 0.85 * lamp.at(X, Y, reach=40.0)
        d, tail, head, (hx, hy), ears, br = self.shape(t)
        inside = d < 0
        cv.put(inside | ((ROW > OB) & (d < 1.5)), 0, 0)   # a breath of black round it keeps the shape whole
        cv.b[inside] *= 0.25
        rim, rg, nx, ny = outline(d)
        up = np.clip(0.10 - ny, 0, 1) ** 0.8                 # the fire is behind and above: what faces up is lit
        seen = 1 - np.exp(-1.6 * lit)
        low = (0.40 + 0.24 * smooth(-0.2, 0.5, ny)) * seen   # the underside, just bright enough to close the shape
        Lr = np.clip(1.6 * (1 - np.exp(-3.4 * lit * flick)) * up, low, 1.15)
        # the rim: where it runs flat it is drawn a third of a row fine, so the back can rise and fall with the breath
        yedge = np.clip(Y - d * ny, ROW * ASPECT + 0.05, (ROW + 1) * ASPECT - 0.05)
        rg = np.where((np.abs(nx) < 0.42) & (ny < 0), thirds(yedge), rg)
        # the coat: black, a few dim hairs, and under the lit rim a band of fur that catches the light
        fall = np.exp(np.minimum(d, 0) / 2.6) * Lr * (ny < 0.2)
        fur = inside & (HASH < 0.16 + 1.25 * np.clip(fall, 0, 1))
        hair = np.where((fall > 0.30) & (HASH3 < 0.55), stroke(nx + 0.5 * (HASH2 - 0.5), ny), pick(FUR, 0.10 + fall * 0.95 + 0.3 * (HASH2 - 0.5)))   # lit fur stands out from the body
        cv.put(fur, hair, rim_col(0.13 * seen + 0.85 * fall))
        earzone = np.zeros_like(inside)
        for e in ears:
            earzone |= e[0] < 0.3
        cv.put(rim & ~earzone, rg, rim_col(Lr))
        cv.b += 0.30 * blur(np.where(rim, Lr * (ny < -0.2), 0.0), 1.1)[..., None] * FURLIGHT       # and the lit fur glows a little
        # the ears: two strokes each, from the corners on the head up to the tip
        for dd, a, b, tip in ears:
            col = rim_col(min(1.15, 1.6 * (1 - math.exp(-3.4 * float(lit[int(tip[1] / ASPECT), int(tip[0])]) * flick))))
            gl, gr = CHARS[int(stroke(np.array(tip[0] - a[0]), np.array(tip[1] - a[1])))], CHARS[int(stroke(np.array(tip[0] - b[0]), np.array(tip[1] - b[1])))]
            r0, r1 = int(tip[1] / ASPECT), int(a[1] / ASPECT) - 1
            for r in range(r0, r1 + 1):
                f = (r - r0 + 0.5) / (r1 - r0 + 1)
                xl, xr = tip[0] + f * (a[0] - tip[0]) - 0.5, tip[0] + f * (b[0] - tip[0]) + 0.5
                if int(xr) <= int(xl):
                    xr = int(xl) + 1.5
                for x in np.arange(int(xl) + 1.5, int(xr), 1.0):
                    cv.dot(x, (r + 0.5) * ASPECT, " ", 0)
                cv.dot(xl, (r + 0.5) * ASPECT, gl, col)
                cv.dot(xr, (r + 0.5) * ASPECT, gr, col)
        # the lines inside the shape: the tail laid round the front, the head against the shoulder, the haunch
        dim = rim_col(0.62 * seen)
        trim, tg, tnx, tny = outline(tail)
        tedge = np.clip(Y - tail * tny, ROW * ASPECT + 0.05, (ROW + 1) * ASPECT - 0.05)
        tg = np.where(np.abs(tnx) < 0.42, thirds(tedge), tg)
        cv.put(trim & inside & ~rim & (tny < -0.3) & (X < CATX + 16) & (d < -1.0), tg, dim * 1.4)
        hrim, hg, hnx, hny = outline(head)
        cv.put(hrim & (d < -1.3) & (X > hx + 1.5) & (Y < CATY - 4.2) & (Y > hy - 4.0), hg, dim * 0.9)
        thigh = ell(CATX + 10.5, CATY - 7.4 * br, 8.5, 7.4 * br)
        sgy, sgx = np.gradient(thigh, ASPECT, 1.0)
        arc = (np.abs(thigh) < 0.55) & (d < -2.0) & (X < CATX + 7) & (Y > CATY - 13) & (tail > 0.8)
        cv.put(arc, stroke(-sgy, sgx, sgx, sgy), dim * 0.7)
        # closed eyes, a nose
        fc = rim_col(1.0 * (1 - math.exp(-2.2 * float(lit[int(hy / ASPECT), int(hx)]))))
        for x, ch in ((-4.4, "-"), (-3.4, "-"), (2.4, "-"), (3.4, "-"), (-0.5, "v")):
            cv.dot(hx + x, hy + (2.9 if ch == "v" else 0.6), ch, fc)
        return inside


# ---------------------------------------------------------------- characters to pixels
def make_atlas():
    font = ImageFont.truetype(FONT, 13)
    out = np.zeros((len(CHARS), CH, CW), np.float32)
    for i, ch in enumerate(CHARS):
        im = Image.new("L", (CW, CH), 0)
        ImageDraw.Draw(im).text((CW / 2, 10 if ch == "¯" else 9), ch, font=font, fill=255, anchor="ms")
        out[i] = np.asarray(im) / 255
    return out


ATLAS = make_atlas()


def pixels(cv):
    """black first, with the glow in it, then every cell's glyph in its colour; the bright ones bleed a little"""
    ink = ATLAS[cv.g].transpose(0, 2, 1, 3).reshape(PH, PW)[..., None]
    img = np.repeat(np.repeat(cv.c, CH, 0), CW, 1) * ink
    paper = np.stack([np.asarray(Image.fromarray(cv.b[..., k].astype(np.float32)).resize((PW, PH), Image.BICUBIC)) for k in range(3)], -1)
    small = Image.fromarray((np.clip(img, 0, 1) * 255).astype(np.uint8)).resize((PW // 3, PH // 3), Image.BILINEAR)
    halo = np.asarray(small.filter(ImageFilter.GaussianBlur(2.6)).resize((PW, PH), Image.BILINEAR)) / 255
    out = np.clip(paper, 0, 1) * (1 - 0.6 * ink) + img + 0.38 * halo
    return Image.fromarray((np.clip(out, 0, 1) * 255).astype(np.uint8))


class World:
    """the simulation and its clock. drop is the log that shifts: it lets go, falls, and settles"""

    def __init__(self):
        self.reset()

    def reset(self):
        self.fire, self.cat, self.n, self.drop, self.dv, self.slow, self.bounce = Fire(), Cat(), 0, 0.0, 0.0, 0.0, 0.0

    def step(self):
        t = self.n * DT
        if T_SHIFT < t < T_SWAP:                             # it falls, hits the pile, and bounces a little
            self.dv += DT * 2 / FALL ** 2
            self.drop += DT * self.dv
            if self.drop > 1:
                self.drop, self.dv = 1.0, -0.30 * self.dv if self.dv > 1.0 else 0.0
                if self.dv and not self.bounce:
                    self.bounce = -2 * self.dv / (2 / FALL ** 2)
        elif t >= T_SWAP:
            self.drop = self.dv = 0.0
        self.fire.step(t, self.drop)
        self.cat.step(t)
        self.slow += DT / (0.9 if t < 27 else 0.15) * (self.fire.power() - self.slow)
        self.n += 1

    def hush(self):
        """one step without a picture, for the sound: how much flame there is"""
        self.step()
        return self.fire.power()

    def frame(self, t):
        n = int(round(t / DT))
        if n < self.n:
            self.reset()
        while self.n < n:
            self.step()
        return self.draw(t)

    def draw(self, t):
        cv, fire = Grid(), self.fire
        L = self.L = Light(fire, t, self.slow)
        draw_hearth(cv, L)
        draw_mantel(cv, L)
        for x, h, lights, out in CANDLES:
            draw_candle(cv, x, h, t, L, lights, out)
        for x, col, kind in STOCKINGS:
            draw_stocking(cv, x, L, col, kind)
        draw_garland(cv, t, L)
        draw_log(cv, 0, t, L, self.drop)
        draw_log(cv, 1, t, L, self.drop)
        wood = np.minimum(LOGS[0].coords(X, Y, self.drop)[2], LOGS[1].coords(X, Y, self.drop)[2]) < 0
        s, _, d, ln, way = LOGS[1].coords(X, Y, self.drop)
        clear = (d < 0) & (s > ln - 15)                      # the raised end of the leaning log stands clear of the flames
        draw_flames(cv, fire, ~clear & (~wood | (flame_field(fire) > 0.42)))          # a thin flame lets the wood show through
        draw_end(cv, LOGS[1], 1, L, self.drop, way, relaid(t))
        draw_log(cv, 2, t, L, self.drop)
        draw_coals(cv, t)
        draw_sparks(cv, fire)
        draw_rug(cv, L)
        # the cat's rim follows every flicker: the fire now against the fire of the last second
        flick = float(np.clip(fire.power() / self.slow, 0.55, 1.6)) ** 1.5 if self.slow > 0.02 else 1.0
        self.cat.draw(cv, L, flick, t)
        self.heat, self.lit = min(1.0, fire.power() / 0.125), sum(on > 0.5 for on, _ in bulbs_lit(t))
        cv.text(ROWS - 2, 3, f"heat {self.heat:.2f} · sparks {len(fire.sparks)} · bulbs {self.lit}/{len(BULBS)}", np.array([0.46, 0.36, 0.28]))
        return pixels(cv)


STILLS = [("t0.0", 0.0), ("t1.5", 1.5), ("t3.0", 3.0), ("bulbs", music.T_BULBS[8] + 0.2), ("sparks", T_LAND + 0.3), ("calm", 19.5), ("embers", 26.8), ("seam", LOOP)]

if __name__ == "__main__":
    w = World()
    if sys.argv[1] == "stills":
        for name, t in STILLS:
            if len(sys.argv) > 3 and name not in sys.argv[3:]:
                continue
            w.frame(t).save(os.path.join(sys.argv[2], name + ".png"))
            print(name, t, "light %.2f" % w.L.fire, "sparks", len(w.fire.sparks))
    elif sys.argv[1] == "clip":                              # a small preview, to judge the motion
        import subprocess
        out, a, b = sys.argv[2], float(sys.argv[3]), float(sys.argv[4])
        p = subprocess.Popen(["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", "540x600", "-r", "30", "-i", "-",
                              "-pix_fmt", "yuv420p", "-crf", "24", out], stdin=subprocess.PIPE)
        for n in range(int(a * FPS), int(b * FPS)):
            p.stdin.write(w.frame(n / FPS).resize((540, 600), Image.LANCZOS).tobytes())
        p.stdin.close()
        p.wait()
