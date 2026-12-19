# snow.py: a cat on a windowsill watching the snow fall, 30 s, looping. Seen from inside a dark room:
# black, white and cool grey characters, and one warm thing, a candle. Every visible thing is one
# coloured character on a 120 x 100 grid. The character is chosen by what it is drawing: each material
# has its own small family of letters, every edge takes the glyph that leans the way the shape leans,
# and brightness only picks between the lighter and heavier letters of one family. The snow, the tail,
# the flame and the drift on the sill are simulated, 60 steps a second; nothing is keyed by hand.
# The clock is the score's: music.py says when the tune comes in, and the candle catches on that note.
import math, sys, os
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageFilter
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import music

PW, PH, CW, CH = 1080, 1200, 9, 12          # the picture, and one character cell, in pixels
COLS, ROWS = PW // CW, PH // CH
ASPECT = CH / CW                            # world units are columns, so a row is 1.33 units tall
LOOP, FPS, DT = music.LOOP, 30, 1 / 60
T_CATCH, T_TAP, T_GUST, T_BACK, T_OUT = music.T_CATCH, music.T_TAP, music.T_GUST, music.T_BACK, music.T_OUT
TAU = 2 * math.pi
FONT = "/usr/share/fonts/truetype/dejavu/DejaVuSansMono-Bold.ttf"

CHARS = "".join(chr(i) for i in range(32, 127)) + "·°¯"
GI = {c: i for i, c in enumerate(CHARS)}


def fam(s):
    return np.array([GI[c] for c in s])


# one family of letters per material, lightest first
FUR = fam(".,';\"vwW")
WAX, FROST = fam(".::;"), fam(".·:'")

X = np.arange(COLS)[None, :] + 0.5 + np.zeros((ROWS, 1))
Y = (np.arange(ROWS)[:, None] + 0.5) * ASPECT + np.zeros((1, COLS))
RNG = np.random.default_rng(41)
HASH = RNG.random((ROWS, COLS))
HASH2 = RNG.random((ROWS, COLS))
HASH3 = RNG.random((ROWS, COLS))

WARM = np.array([1.0, 0.62, 0.24])          # the candle
COOL = np.array([0.70, 0.78, 0.92])         # everything else
SNOWC = np.array([0.88, 0.93, 1.0])

# the window, in cells: glass is columns GL..GR and rows GT..GB; the jambs, the top rail and the one
# cross-bar are single strokes around and across it. Under it the sill, two rows deep.
GL, GR, GT, GB, BAR = 9, 110, 5, 75, 20
SILL0 = (GB + 1) * ASPECT                   # where the glass meets the sill outside: the drift grows from here
BY = 78 * ASPECT                            # the inside sill's front edge: the cat and the candle sit on it
BX = 77.0                                   # the cat
CX, CTOP = 33.5, 70 * ASPECT                # the candle: its middle, and the top of the wax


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

    def dot(self, x, y, ch, col):
        r, c = int(y / ASPECT), int(x)
        if 0 <= r < ROWS and 0 <= c < COLS and x >= 0 and y >= 0:
            self.g[r, c], self.c[r, c] = GI[ch], col

    def line(self, x0, y0, x1, y1, col, fade=0.0):
        """a thin stroke: every cell it crosses takes the glyph of its lean"""
        ch = CHARS[int(stroke(np.array(x1 - x0), np.array(y1 - y0)))]
        rows = abs(y1 - y0) / ASPECT
        if ch in "/\\|":                                    # a leaning line: one glyph in every row it passes
            ra, rb = sorted((int(y0 / ASPECT), int(y1 / ASPECT)))
            for r in range(ra, rb + 1):
                f = float(np.clip(((r + 0.5) * ASPECT - y0) / (y1 - y0), 0, 1))
                self.dot(x0 + f * (x1 - x0), (r + 0.5) * ASPECT, ch, np.asarray(col) * (1 - fade * f))
            return
        n = max(2, int(2.5 * math.hypot(x1 - x0, y1 - y0)))
        for i in range(n + 1):
            f = i / n
            y = y0 + f * (y1 - y0)
            if ch in "¯-_":                                 # a lying line is drawn a third of a row fine
                ch = "¯-_"[int((y / ASPECT) % 1 * 3)]
            self.dot(x0 + f * (x1 - x0), y, ch, np.asarray(col) * (1 - fade * f))

# ---------------------------------------------------------------- the story, as schedules
def keys(t, pts):
    """a value eased between (time, value) points"""
    t = t % LOOP
    for (a, va), (b, vb) in zip(pts, pts[1:]):
        if a <= t <= b:
            return va + (vb - va) * float(smooth(a, b, t))
    return pts[-1][1]


def gust(t):
    """the wind along the wall, units a second: a first gust to the right as the candle has just caught,
    a long calm to watch in, one hard gust to the left on the long note that ends the tune, a slack swirl
    back on the next, and calm again"""
    return keys(t, [(0, -1.5), (2.05, -1.5), (2.6, 20), (3.5, 17), (5.0, 2), (6.0, -1.5), (T_GUST - 0.8, -2.5), (T_GUST + 0.1, -21),
                    (T_BACK - 0.5, -23), (T_BACK + 0.4, 9), (T_BACK + 1.6, 3), (T_BACK + 3.4, -1.5), (LOOP, -1.5)])


def candle(t):
    """how much the candle burns: it catches on the first note with a small stumble, gutters as the last
    note rings, and is out half a second into the last bar"""
    t = t % LOOP
    on = float(smooth(T_CATCH, T_CATCH + 0.42, t)) * (1 - 0.30 * math.exp(-((t - T_CATCH - 0.24) / 0.06) ** 2))
    off = float(smooth(T_OUT - 1.4, T_OUT + 0.6, t))
    stutter = 1 - 0.55 * float(smooth(T_OUT - 1.7, T_OUT - 0.5, t)) * abs(math.sin(TAU * 2.3 * t)) ** 3
    flick = 1 + 0.045 * math.sin(TAU * 7.3 * t) + 0.035 * math.sin(TAU * 11.1 * t + 1) + 0.03 * math.sin(TAU * 3.1 * t)
    return on * (1 - off) * stutter * flick


def window(t, spans):
    t = t % LOOP
    return 1.0 if any(a <= t < b for a, b in spans) else 0.0


EAR_TURNS = [(2.45, 4.3), (T_TAP + 3.3, T_TAP + 4.6), (T_GUST - 0.3, T_BACK + 0.9), (T_BACK + 4.0, T_BACK + 5.0)]
PAW_UP = [(T_TAP - 0.40, T_TAP + 0.30)]                     # one gentle tap on the glass, on the note
FLICKS = [(2.5, 1.0), (T_TAP + 0.9, -0.8), (T_GUST + 0.2, 1.0), (T_BACK + 3.6, -0.8)]
HERO_T0, HERO_X = T_TAP - 5.0, 61.0                         # the big flake the cat follows down, and taps at


# ---------------------------------------------------------------- snow
SX0, SX1, STOP = -45.0, 165.0, GT * ASPECT - 4              # the air the flakes live in is wider than the window
EDDY = [(20.0, 58.0, 11.0, 1), (62.0, 80.0, 13.0, -1), (104.0, 50.0, 10.0, 1), (140.0, 74.0, 12.0, -1)]
WAVES = [(0.050, 0.085, 0.9, 0.3, 30.0), (-0.11, 0.10, -1.3, 2.1, 16.0), (0.21, -0.17, 2.1, 4.0, 7.0)]


class Snow:
    """thousands of flakes, each with a depth z (0 far, 1 at the glass). Every flake is pulled towards
    the speed of the air where it is plus its own fall; near flakes are bigger and faster. Flakes near
    the glass that reach the sill stay there: the drift is a height per column that they build, and a
    gust lifts grains off it again"""

    N, M = 3400, 420                                        # flakes in the air, and grains of spindrift
    PITCH, RC = 25.0, 5.5                                   # the eddies that roll along the sill: how far apart, how big

    def __init__(self):
        r = np.random.default_rng(41)
        n = self.N
        self.z = r.random(n) ** 2.0
        self.z[0] = 1.0
        self.x, self.y = r.uniform(SX0, SX1, n), r.uniform(STOP, SILL0, n)
        self.fall = (4.0 + 15.0 * self.z ** 1.2) * r.uniform(0.8, 1.2, n)
        self.s = 0.35 + 0.65 * self.z                       # far flakes cross the picture slower
        self.vx, self.vy = np.zeros(n), self.fall * self.s
        self.ph, self.fl = r.uniform(0, TAU, n), r.uniform(1.2, 3.5, n)
        self.near = smooth(0.55, 0.85, self.z)
        c = np.arange(COLS) + 0.5
        self.h = 0.5 + 1.6 * np.exp(-(c - GL) / 7) + 2.0 * np.exp(-(GR + 1 - c) / 9) + 0.2 * np.sin(0.23 * c)
        self.h0 = self.h.copy()
        self.eddy = np.array([e[0] for e in EDDY])
        self.u = r.random(n)                                # when in the cross-fade at the seam this flake changes over
        self.gx, self.gy, self.gvx, self.gvy = np.zeros((4, self.M))
        self.age, self.life, self.roll = np.ones(self.M), np.zeros(self.M), 0.0
        self.r = r
        self.hero = None

    def air(self, x, y, t):
        """the wind field: the gust, a few travelling waves of a stream function (so it swirls without
        piling flakes up), eddies that ride along the glass, and a lift off the sill when it blows"""
        g = gust(t)
        k = 0.22 + abs(g) / 22
        u, v = g * (0.85 + 0.15 * np.sin(0.035 * y + 0.7 * t)), np.zeros_like(x)
        for kx, ky, w, p, a in WAVES:
            c = a * k * np.cos(kx * x + ky * y + w * t + p)
            u, v = u + c * ky, v - c * kx
        for (x0, y0, rc, sgn), ex in zip(EDDY, self.eddy):
            dx, dy = x - ex, y - y0
            q = (dx * dx + dy * dy) / (rc * rc)
            sw = sgn * (2.0 + 0.55 * abs(g)) * np.exp(0.5 - 0.5 * q) / rc * self.near
            u, v = u - sw * dy, v + sw * dx
        v = v - 0.42 * abs(g) * np.exp(-np.clip(SILL0 - y, 0, None) / 11) * self.near
        return u, v

    def step(self, t):
        g = gust(t)
        self.eddy = (self.eddy + 0.45 * g * DT - SX0) % (SX1 - SX0) + SX0
        if self.hero is None and HERO_T0 <= t % LOOP < HERO_T0 + 0.05:
            self.x[0], self.y[0], self.vx[0], self.vy[0], self.hero = HERO_X, STOP + 3, 0.0, 9.0, True
        u, v = self.air(self.x, self.y, t)
        u = u + 1.6 * np.sin(self.fl * t + self.ph)                       # every flake flutters a little
        tx, ty = u * self.s, (self.fall + v) * self.s
        if self.hero:                                       # the big one comes straight down, slowly
            tx[0], ty[0] = 0.25 * tx[0] - 0.8, 12.5 + 0.2 * (ty[0] - 12.5)
        self.vx += (tx - self.vx) * DT / 0.22
        self.vy += (ty - self.vy) * DT / 0.22
        self.x += self.vx * DT
        self.y += self.vy * DT
        self.x = (self.x - SX0) % (SX1 - SX0) + SX0
        col = np.clip(self.x.astype(int), 0, COLS - 1)
        onglass = (self.x >= GL) & (self.x < GR + 1)
        lands = onglass & (self.z > 0.45) & (self.y >= SILL0 - self.h[col])
        np.add.at(self.h, col[lands], 0.26 * (0.4 + self.z[lands]))
        h = self.h[GL:GR + 1]
        pad = np.concatenate([h[:1], h, h[-1:]])
        self.h[GL:GR + 1] = h + 0.012 * (pad[:-2] + pad[2:] - 2 * h)       # the drift slumps a little
        if t % LOOP > T_OUT - 1.9:                          # and as the candle gutters it sinks back to where it began
            self.h += (self.h0 - self.h) * DT / 1.1
        self.spindrift(g)
        gone = lands | (self.y > SILL0 + 3)
        if self.hero and gone[0]:
            self.hero = False
        if self.hero is None:
            gone[0], self.y[0] = False, -900.0
        k = int(gone.sum())
        self.x[gone], self.y[gone] = self.r.uniform(SX0, SX1, k), STOP - self.r.uniform(0, 8, k)
        self.vx[gone], self.vy[gone] = g * self.s[gone], self.fall[gone] * self.s[gone]

    def spindrift(self, g):
        """a gust lifts grains off the drift, and the eddies rolling along the sill carry them round:
        each grain is pulled towards the air of the eddy it is in, which turns the way the wind rolls it"""
        blow = float(smooth(7, 17, abs(g)))
        self.roll += 0.30 * g * DT
        if blow <= 0 and (self.age >= self.life).all():
            return
        dead = np.flatnonzero(self.age >= self.life)
        k = min(len(dead), int(self.r.poisson(230 * blow * DT)))
        if k:
            i = dead[:k]
            ph = (self.r.random(k) ** 1.6 * 0.5 + (0.5 if g < 0 else 0.0)) % 1      # where an eddy lifts, upwind of its middle
            c = np.clip((np.floor(self.r.uniform(GL, GR, k) / self.PITCH) + ph) * self.PITCH + self.roll % self.PITCH, GL + 1, GR - 1).astype(int)
            self.gx[i], self.gy[i] = c + self.r.random(k), SILL0 - self.h[c] - 0.5
            self.gvx[i], self.gvy[i] = 0.3 * g, -4.0
            self.age[i], self.life[i] = 0.0, self.r.uniform(0.7, 1.7, k)
            np.subtract.at(self.h, c, 0.04)                 # what blows away is gone from the drift
            self.h = np.maximum(self.h, 0.35)
        cx = (np.floor((self.gx - self.roll) / self.PITCH) + 0.5) * self.PITCH + self.roll
        dx, dy = self.gx - cx, self.gy - (SILL0 - 9.0)
        om = np.sign(g) * 0.20 * abs(g) * np.exp(0.5 - 0.5 * (dx * dx + dy * dy) / self.RC ** 2)
        u = 0.30 * g - om * dy
        v = om * dx + 3.0 - 9.0 * blow * np.exp(-np.clip(SILL0 - self.gy, 0, None) / 4.0)
        self.gvx += (u - self.gvx) * DT / 0.10
        self.gvy += (v - self.gvy) * DT / 0.10
        self.gx += self.gvx * DT
        self.gy += self.gvy * DT
        self.age += DT
        self.age[(self.gy > SILL0 - self.h[np.clip(self.gx.astype(int), 0, COLS - 1)]) & (self.age > 0.2)] = 9.0
        self.cx, self.cy = cx, SILL0 - 9.0

    def draw_spindrift(self, cv, L, flame, hide):
        """a grain is the stroke of its own flight, bent into ( or ) where it goes round an eddy"""
        on = np.flatnonzero(self.age < self.life)
        if not len(on) or L <= 0:
            return
        x, y, vx, vy = self.gx[on], self.gy[on], self.gvx[on], self.gvy[on]
        r, c = np.floor(y / ASPECT).astype(int), np.floor(x).astype(int)
        ok = (r >= GT) & (r <= GB) & (c >= GL) & (c <= GR)
        ok[ok] = ~hide[r[ok], c[ok]]
        on, x, y, vx, vy, r, c = on[ok], x[ok], y[ok], vx[ok], vy[ok], r[ok], c[ok]
        g = stroke(vx, vy, x - self.cx[on], y - self.cy)
        g = np.where(np.hypot(vx, vy) < 5.0, GI["."], g)
        a = self.age[on] / self.life[on]
        w = (L * np.exp(-np.hypot(x - flame[0], y - flame[1]) / 24))[:, None]
        br = (float(smooth(0, 0.35, L)) * 0.80 * smooth(0, 0.12, a) * (1 - a) ** 0.6)[:, None]
        cv.g[r, c], cv.c[r, c] = g, (SNOWC * (1 - 0.7 * w) + WARM * 1.25 * w) * br

    def draw(self, cv, L, flame, hide, fade=None):
        """a flake is the glyph of its size; in a gust the near ones become the stroke of their own flight.
        Returns how many are in the window"""
        o = np.argsort(self.z)
        x, y, z, vx, vy = self.x[o], self.y[o], self.z[o], self.vx[o], self.vy[o]
        r, c = np.floor(y / ASPECT).astype(int), np.floor(x).astype(int)
        ok = (r >= GT) & (r <= GB) & (c >= GL) & (c <= GR)
        f = np.ones(self.N) if fade is None else fade[o]
        ok &= f > 0.03
        x, y, z, vx, vy, r, c, f = x[ok], y[ok], z[ok], vx[ok], vy[ok], r[ok], c[ok], f[ok]
        sub = y / ASPECT - r
        g = np.where(sub < 0.36, GI["'"], np.where(sub < 0.68, GI["·"], GI["."]))
        g = np.where((z > 0.36) & (sub >= 0.68), GI[","], g)
        g = np.where(z > 0.60, GI["+"], g)
        g = np.where(z > 0.80, GI["*"], g)
        g = np.where(z > 0.95, GI["o"], g)
        slant = np.abs(vx) > 0.5 * np.abs(vy) + 1.5
        g = np.where(slant & (z <= 0.60) & (z > 0.2), np.where(vx > 0, GI["`"], GI[","]), g)
        lean = stroke(vx, vy)
        br = (0.15 + 0.85 * z ** 1.3) * f
        d = np.hypot(x - flame[0], y - flame[1])
        w = (L * np.exp(-d / 24) * (0.25 + 0.75 * z))[:, None]
        col = SNOWC * br[:, None] * (1 - 0.7 * w) + WARM * br[:, None] * 1.25 * w
        for back, zmin, dim in ((0.14, 0.86, 0.28), (0.07, 0.60, 0.55)):       # behind it, the stroke of its flight
            tr, tc = np.floor((y - back * vy) / ASPECT).astype(int), np.floor(x - back * vx).astype(int)
            tk = slant & (z > zmin) & (tr >= GT) & (tr <= GB) & (tc >= GL) & (tc <= GR)
            tk[tk] = ~hide[tr[tk], tc[tk]]
            cv.g[tr[tk], tc[tk]], cv.c[tr[tk], tc[tk]] = lean[tk], col[tk] * dim
        keep = ~hide[r, c]
        cv.g[r[keep], c[keep]], cv.c[r[keep], c[keep]] = g[keep], col[keep]
        if self.hero:
            hx, hy = self.x[0], self.y[0]
            for dx, dy, ch in ((-1, -1, "\\"), (0, -1, "|"), (1, -1, "/"), (-1, 0, "-"), (1, 0, "-"), (-1, 1, "/"), (0, 1, "|"), (1, 1, "\\")):
                if GT * ASPECT < hy + dy * ASPECT < SILL0 - self.h[int(np.clip(hx + dx, 0, COLS - 1))]:
                    cv.dot(hx + dx, hy + dy * ASPECT, ch, SNOWC * 0.36)
            cv.dot(hx, hy, "*", (1.0, 1.0, 1.0))
            cv.b += 0.10 * np.exp(-np.hypot(X - self.x[0], Y - self.y[0]) / 2.2)[..., None] * SNOWC
        return int(round(f.sum()))


def draw_drift(cv, h, L, flame):
    """the snow on the outside sill: its surface is drawn a third of a row fine with _ - and the macron,
    under it a few specks. Returns the cells it covers"""
    ys = SILL0 - h[None, :]
    top = np.floor(ys / ASPECT)
    row = np.arange(ROWS)[:, None]
    glass = (X >= GL) & (X < GR + 1) & (row <= GB)
    sub = ys / ASPECT - top + 0 * X
    body = glass & (row > top)
    surf = glass & (row == top)
    d = np.hypot(X - flame[0], Y - flame[1])
    w = np.exp(-d / 30)[..., None]
    col = (SNOWC * 0.50 * (1 - 0.6 * w) + WARM * 1.15 * w) * L
    cv.put(body, np.where(HASH2 < 0.34, GI["."], np.where(HASH2 < 0.46, GI["·"], 0)), col * (0.60 + 0.3 * HASH[..., None]))
    cv.put(surf, np.where(sub > 0.66, GI["_"], np.where(sub > 0.33, GI["-"], GI["¯"])), col)
    return body | surf


# ---------------------------------------------------------------- the frost, the frame
def frost_field():
    f = np.zeros((ROWS, COLS))
    top, bot = GT * ASPECT, SILL0
    for cx, cy in ((GL, top), (GR + 1, top)):
        dx, dy = np.abs(X - cx), np.abs(Y - cy)
        f = np.maximum(f, np.exp(-dx * dy / 22 - (dx + dy) / 15))
    fern = 0.5 + 0.5 * np.sin(0.9 * X + 1.7 * np.sin(0.6 * Y)) * np.sin(0.8 * Y + 1.3 * np.sin(0.5 * X))
    return f * (0.55 + 0.75 * fern)


FROSTF = frost_field()


def draw_frost(cv, L, flame):
    on = (FROSTF > 0.20 + 0.62 * HASH) & (X >= GL) & (X < GR + 1) & (Y > GT * ASPECT) & (Y < SILL0)
    d = np.hypot(X - flame[0], Y - flame[1])
    w = np.exp(-d / 26)[..., None]
    col = (COOL * (0.18 + 0.50 * FROSTF[..., None]) * (1 - 0.5 * w) + WARM * 0.9 * w) * L
    cv.put(on, pick(FROST, FROSTF * 1.15 - 0.1 + 0.15 * HASH2), col)


def lamp(L, flame, x, y, reach=34.0):
    """the candle's light on something at (x, y): warm near it, a trace of cool grey far from it"""
    d = np.hypot(x - flame[0], y - flame[1])
    return L / (1 + (d / reach) ** 2)


def draw_frame(cv, L, flame):
    """thin strokes: two jambs, a top rail, one cross-bar, and the sill, lit by how near the flame is"""
    def tone(m, k=1.0):
        w = lamp(L, flame, X, Y)[..., None]
        return (WARM * 1.05 * w + COOL * 0.42 * float(smooth(0, 0.35, L))) * k
    row, colm = np.arange(ROWS)[:, None] + 0 * X, np.floor(X)
    jamb = ((colm == GL - 1) | (colm == GR + 1)) & (row >= GT) & (row <= GB)
    cv.put(jamb, GI["|"], tone(jamb))
    rail = (row == GT - 1) & (colm >= GL) & (colm <= GR)
    cv.put(rail, GI["_"], tone(rail))
    bar = (row == BAR) & (colm >= GL) & (colm <= GR)
    cv.put(bar, GI["-"], tone(bar, 0.85))
    wide = (colm >= GL - 5) & (colm <= GR + 5)
    cv.put(wide & ((row == GB + 1) | (row == GB + 2)), 0, 0)
    edge = wide & (row == GB + 2)
    cv.put(edge, GI["_"], tone(edge, 1.25))
    lip = wide & (row == GB + 3)
    cv.put(lip, GI["_"], tone(lip, 0.45))


# ---------------------------------------------------------------- shapes with a surface
def ell(cx, cy, a, b):
    return (np.hypot((X - cx) / a, (Y - cy) / b) - 1) * min(a, b)


def smin(a, b, k):
    h = np.clip(0.5 + 0.5 * (b - a) / k, 0, 1)
    return b + (a - b) * h - k * h * (1 - h)


def capsule(ax, ay, bx, by, r0, r1=None):
    r1 = r0 if r1 is None else r1
    dx, dy = bx - ax, by - ay
    u = np.clip(((X - ax) * dx + (Y - ay) * dy) / (dx * dx + dy * dy + 1e-9), 0, 1)
    return np.hypot(X - ax - u * dx, Y - ay - u * dy) - (r0 + (r1 - r0) * u)


def tri(p0, p1, p2):
    """inside a triangle: the largest of the three signed distances to its sides"""
    d = np.full(X.shape, -1e9)
    pts = (p0, p1, p2)
    sgn = np.sign((p1[0] - p0[0]) * (p2[1] - p0[1]) - (p1[1] - p0[1]) * (p2[0] - p0[0]))
    for a, b in zip(pts, pts[1:] + pts[:1]):
        ex, ey = b[0] - a[0], b[1] - a[1]
        n = math.hypot(ex, ey)
        d = np.maximum(d, sgn * ((X - a[0]) * ey - (Y - a[1]) * ex) / n)
    return d


def surface(d, L, flame, round_=8.0, zl=14.0):
    """a soft body from its outline: the normal leans outward at the rim and faces us in the middle, and
    the candle lights whatever looks at it. Returns the outward normal, and the light"""
    gy, gx = np.gradient(d, ASPECT, 1.0)
    n = np.hypot(gx, gy) + 1e-9
    nx, ny = gx / n, gy / n
    k = smooth(0, round_, -d)
    n3 = np.stack([nx * (1 - k), ny * (1 - k), 0.22 + k], -1)
    n3 /= np.linalg.norm(n3, axis=-1, keepdims=True)
    lv = np.stack([flame[0] - X, flame[1] - Y, zl + 0 * X], -1)
    dist = np.linalg.norm(lv, axis=-1, keepdims=True)
    lam = np.clip(0.30 + 0.70 * (n3 * lv / dist).sum(-1), 0, 1)
    return nx, ny, lamp(L, flame, X, Y, 55.0) * (0.04 + 0.96 * lam)


def draw_fur(cv, d, L, flame, vis, round_=8.0, rim=True, skip=None, coat=(0.95, 0.92, 0.90), gain=1.0):
    """fur: where the candle reaches it the coat is drawn, specks in the dark and tufts in the light,
    all from one family; the rim is one line of leaning glyphs, cool on the
    side the candle does not reach, so the animal stays a soft silhouette"""
    nx, ny, lit = surface(d, L, flame, round_)
    inside = d < 0
    lvl = np.clip(lit * 1.15 * gain, 0, 1)
    g = np.where(lvl > 0.045, pick(FUR, lvl * 1.05 + 0.13 * (HASH - 0.5)), 0)
    cv.put(inside, g, WARM * (0.20 + 1.0 * lvl)[..., None] * np.asarray(coat))
    if not rim:
        return lvl
    rim = inside & (d > -np.maximum(np.abs(nx), ASPECT * np.abs(ny)))
    if skip is not None:
        rim &= ~skip
    edge = (WARM * (0.25 + 1.4 * lvl)[..., None] + COOL * 0.78 * (1 - smooth(0.06, 0.30, lvl))[..., None]) * vis
    cv.put(rim, stroke(-ny, nx, nx, ny), edge)
    return lvl


# ---------------------------------------------------------------- the cat
TAILN = 31
NOD = (1.6, 3.2, 0.26)                                      # looking down: the head goes this far forward, down, and tips
EAR = (3.8, 3.4)                                            # an ear that turns goes this far out and down
SWAY = 3.8                                                  # how hard the tail is swung


def tail_rest():
    q = np.arange(TAILN) / (TAILN - 1)
    return 0.12 + (TAU / 4 - 0.04) * smooth(0.08, 0.30, q) + 0.75 * smooth(0.55, 1.0, q) ** 1.3


class Cat:
    """it sits with its back to us. What moves is simulated: the tail is a chain of 31 joints that a wave
    runs down, the head eases after whatever the eyes follow, an ear and a paw are springs"""

    def __init__(self):
        self.gaze, self.ear, self.paw = np.array([-0.7, -0.1]), 0.0, 0.0
        self.phi, self.om = np.zeros(TAILN), np.zeros(TAILN)
        self.rest = tail_rest()

    def step(self, t, hero):
        tt = t % LOOP
        target = np.array([-0.7 + 0.10 * math.sin(TAU * 4 * t / LOOP), -0.12 + 0.14 * math.sin(TAU * 3 * t / LOOP + 1)])
        if hero is not None:                                # the eyes are on the big flake, all the way down
            target = np.array([np.clip((hero[0] - BX) / 24, -1, 0.1), np.clip((hero[1] - (BY - 49.5)) / 26, -1, 1)])
        elif T_GUST - 0.2 < tt < T_BACK + 0.3:              # the gust: it looks up into it
            target = np.array([-0.95, -0.55])
        self.gaze += (target - self.gaze) * DT / 0.22
        self.ear += (window(t, EAR_TURNS) - self.ear) * DT / 0.09
        self.paw += (window(t, PAW_UP) - self.paw) * DT / 0.10
        q = np.arange(TAILN) / (TAILN - 1)
        force = SWAY * math.sin(TAU * 0.30 * t) * q + 0.3 * SWAY * math.sin(TAU * 0.80 * t + 1) * q ** 3
        for t0, a in FLICKS:                                # a flick starts where the tail leaves the sill
            force = force + 30 * a * math.exp(-((tt - t0) / 0.13) ** 2) * np.exp(-((q - 0.45) / 0.20) ** 2)
        lap = np.concatenate([[0], self.phi[2:] - 2 * self.phi[1:-1] + self.phi[:-2], [self.phi[-2] - self.phi[-1]]])
        self.om += DT * (27.0 ** 2 * lap - 2.4 * self.om - 5.0 * self.phi + force)
        self.om[q < 0.30] = 0                               # the part lying on the sill stays put
        self.phi += DT * self.om

    def head(self):
        """the head goes where the eyes go: up and back to look up, forward and down to look down"""
        return BX - 0.5 + 1.4 * self.gaze[0] - NOD[0] * self.gaze[1], BY - 49.5 + NOD[1] * self.gaze[1]

    def tail(self):
        a = self.rest + self.phi
        x = BX + 5.0 + np.concatenate([[0], np.cumsum(1.08 * np.cos(a))])
        y = BY - 3.2 + np.concatenate([[0], np.cumsum(1.08 * np.sin(a))])
        return x, y

    def draw(self, cv, L, flame, vis):
        gx, gy = self.gaze
        hx, hy = self.head()
        al = -NOD[2] * gy                                    # nose up tips the whole head back
        ca, sa = math.cos(al), math.sin(al)
        P = lambda u, v: (hx + u * ca - v * sa, hy + u * sa + v * ca)
        # body: a pear, wide haunches under narrow shoulders, and the paw when it is up
        d = smin(ell(BX + 1.0, BY - 10.5, 19.0, 15.0), ell(BX + 0.5, BY - 28.0, 12.5, 15.0), 9.0)
        d = smin(d, capsule(BX + 0.5, BY - 30.0, hx + 0.3, hy + 6.0, 11.0, 9.2), 3.0)        # a cat has hardly any neck
        if self.paw > 0.03:
            p = self.paw
            d = smin(d, capsule(BX - 8.0, BY - 28.0, BX - 8.0 - 11.0 * p, BY - 28.0 - 8.0 * p, 2.6, 2.3), 2.0)
            d = smin(d, ell(BX - 8.0 - 12.0 * p, BY - 28.0 - 9.2 * p, 2.9, 2.6), 1.0)
        d = smin(d, ell(BX - 15.0, BY - 2.4, 5.0, 2.9), 1.5)                 # the front paws, tucked at the left
        d = np.maximum(d, Y - BY)
        # head: one round skull; the ears are two strokes each, an upright outer edge and a leaning inner one
        d = smin(d, ell(hx, hy, 13.0, 9.8), 3.0)
        crown = (np.abs(X - hx) < 11.6) & (Y < hy - 4.4)             # the top of the head is drawn with the ears
        lvl = draw_fur(cv, d, L, flame, vis, skip=crown)
        nx, ny, lit = surface(d, L, flame)
        for c in range(int(hx - 3.9), int(hx + 3.9) + 1):
            y = hy - 9.8 * math.sqrt(1 - ((c + 0.5 - hx) / 13.0) ** 2) + 0.5 + (c + 0.5 - hx) * math.sin(al)
            cv.dot(c + 0.5, y, "¯-_"[int((y / ASPECT) % 1 * 3)], (WARM * 0.25 + COOL * 0.66) * vis)
        k = 1 + 0.14 * gy
        for sgn, turn in ((-1, 0.0), (1, self.ear)):
            tip = P(sgn * (10.8 + EAR[0] * turn), (-16.6 + EAR[1] * turn) * k)
            draw_fur(cv, tri(P(sgn * 12.2, -2.6), P(sgn * 5.0, -8.0), tip), L, flame, vis, rim=False)
            a, b = P(sgn * 11.2, -4.2), P(sgn * 4.6, -8.9)
            lv = float(lvl[int(a[1] / ASPECT), int(a[0])])
            col = (WARM * (0.25 + 1.4 * lv) + COOL * 0.78 * (1 - float(smooth(0.06, 0.30, lv)))) * vis
            cv.line(a[0], a[1], tip[0], tip[1], col)
            cv.line(b[0], b[1], tip[0], tip[1], col)
        # the line of the haunch, inside the body
        hd = ell(BX + 6.0, BY - 10.5, 12.5, 12.0)
        gyy, gxx = np.gradient(hd, ASPECT, 1.0)
        arc = (np.abs(hd) < 0.55) & (d < -2.5) & (X < BX + 9) & (Y < BY - 6)
        cv.put(arc, stroke(-gyy, gxx, gxx, gyy), np.maximum(WARM * (0.25 + 2.0 * lit)[..., None], COOL * 0.30) * vis)
        # whiskers: thin, the brightest hairs it has
        wl = (WARM * 1.5 * lamp(L, flame, hx - 13, hy, 40) + COOL * 0.40) * vis
        for v0, a in ((1.4, -0.22), (3.6, 0.20)):
            mx, my = P(-12.9 + 0.3 * abs(v0 - 2.5), v0)
            b = math.pi + a + al
            cv.line(mx, my, mx + 8.0 * math.cos(b), my + 8.0 * math.sin(b), wl, fade=0.5)
        for v0, a in ((1.4, -0.16), (3.6, 0.26)):
            rx, ry = P(12.9 - 0.3 * abs(v0 - 2.5), v0)
            cv.line(rx, ry, rx + 6.5 * math.cos(a + al), ry + 6.5 * math.sin(a + al), COOL * 0.50 * vis, fade=0.5)
        # the tail hangs over the edge of the sill, thick at the root, round at the tip
        tx, ty = self.tail()
        A, AB = np.stack([tx[:-1], ty[:-1]], 1), np.stack([np.diff(tx), np.diff(ty)], 1)
        rx_, ry_ = X[..., None] - A[:, 0], Y[..., None] - A[:, 1]
        u = np.clip((rx_ * AB[:, 0] + ry_ * AB[:, 1]) / (AB ** 2).sum(1), 0, 1)
        q = (np.arange(TAILN) + u) / TAILN
        dt = (np.hypot(rx_ - u * AB[:, 0], ry_ - u * AB[:, 1]) - (2.45 - 0.75 * q)).min(-1)
        draw_fur(cv, dt, L, flame, vis, round_=2.6, gain=2.4)               # the tail hangs in the candle's light


# ---------------------------------------------------------------- the candle
class Flame:
    """the flame is a spring: the draught of a gust pushes it over and it swings back"""

    def __init__(self):
        self.lean, self.v = 0.0, 0.0

    def step(self, t):
        g = gust(t)
        want = 0.034 * g + 0.012 * abs(g) * math.sin(TAU * 4.3 * t) + 0.04 * math.sin(TAU * 1.7 * t)
        self.v += DT * (70 * (want - self.lean) - 7 * self.v)
        self.lean += DT * self.v

    def tip(self, L):
        size = 0.25 + 0.75 * min(1.0, L)
        return CX + 2.6 * self.lean * size, CTOP - 1.0 - 4.4 * size


def draw_candle(cv, t, L, fl, vis):
    tt = t % LOOP
    size = (0.25 + 0.75 * min(1.0, L)) * (1 - 0.22 * abs(fl.lean))
    fx, fy = fl.tip(L)
    cv.b += (L * (0.20 * np.exp(-np.hypot(X - fx, Y - fy) / 4.2) + 0.055 * np.exp(-np.hypot(X - fx, Y - fy) / 23)))[..., None] * WARM
    # the wax: a short pillar, brightest under the flame where the light comes through it
    half, mid = 2.5, (CTOP + BY) / 2
    d = np.maximum(np.abs(X - CX) - half, np.abs(Y - mid) - (BY - CTOP) / 2)
    gy, gx = np.gradient(d, ASPECT, 1.0)
    inside = d < 0
    through = np.exp(-(Y - CTOP) / 7.0) * L
    cream = np.array([1.0, 0.86, 0.60])
    cv.put(inside, pick(WAX, 0.1 + 0.9 * through), cream * (0.14 * vis + 0.80 * through)[..., None])
    side = inside & (np.abs(X - CX) > half - 1)
    cv.put(side, GI["|"], cream * (0.30 * vis + 0.70 * through)[..., None])
    top = inside & (Y < CTOP + ASPECT) & ~side
    cv.put(top, GI["_"], cream * (0.3 * vis + 0.9 * L))
    r0 = int(round(CTOP / ASPECT)) - 1                     # the row just over the wax
    if L <= 0.02:
        cv.dot(CX, (r0 + 0.5) * ASPECT, "'", np.array([0.50, 0.40, 0.30]) * vis)     # the cold wick
    else:                                                   # the flame, row by row from the wick: a blue root,
        rows = (":", "(o)", "(0)", "(0)", "/o\\", "|", "'")    # a hot belly, a point; a draught shears the rows over
        n = int(np.clip(round(7 * size + 0.4 * math.sin(TAU * 5.3 * t)), 1, 7))
        sel = sorted((6, 0, 1, 4, 2, 3, 5)[:n])                # a small flame keeps its root and its point
        hot, k = np.array([1.0, 0.95, 0.74]), min(1.0, 0.4 + L)
        ink = {":": np.array([0.40, 0.52, 1.0]) * 0.6, "0": hot * 1.15, "o": np.array([1.0, 0.86, 0.50]), "|": WARM * 1.05, "'": WARM * 0.9}
        for i, p in enumerate(sel):
            c0 = int(math.floor(CX + 5.2 * fl.lean * (i / 6) ** 1.3)) - len(rows[p]) // 2
            for j, ch in enumerate(rows[p]):
                if ch == "|" and abs(fl.lean) > 0.3:
                    ch = "/" if fl.lean > 0 else "\\"
                cv.dot(c0 + j + 0.5, (r0 - i + 0.5) * ASPECT, ch, ink.get(ch, WARM * 1.1) * k)
    if T_OUT + 0.4 < tt < T_OUT + 2.0:                      # out: a thread of smoke goes up from the wick
        a = tt - T_OUT - 0.4
        for k in range(5):
            y = CTOP - 2 - 5.5 * a - 2.4 * k
            x = CX + 1.4 * math.sin(1.1 * k + 3 * a) * (0.3 + 0.25 * k)
            if y < CTOP - 1.5:
                cv.dot(x, y, "()~')"[k], COOL * 0.34 * (1 - a / 1.6) * (1 - 0.15 * k))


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
    """black first, with the candle's glow in it, then every cell's glyph in its colour; the bright ones bleed a little"""
    ink = ATLAS[cv.g].transpose(0, 2, 1, 3).reshape(PH, PW)[..., None]
    img = np.repeat(np.repeat(cv.c, CH, 0), CW, 1) * ink
    paper = np.stack([np.asarray(Image.fromarray(cv.b[..., k].astype(np.float32), "F").resize((PW, PH), Image.BICUBIC)) for k in range(3)], -1)
    small = Image.fromarray((np.clip(img, 0, 1) * 255).astype(np.uint8)).resize((PW // 3, PH // 3), Image.BILINEAR)
    halo = np.asarray(small.filter(ImageFilter.GaussianBlur(2.2)).resize((PW, PH), Image.BILINEAR)) / 255
    out = np.clip(paper, 0, 1) * (1 - 0.6 * ink) + img + 0.40 * halo
    out += (np.random.default_rng(1).random((PH, PW, 1)) - 0.5) / 255          # no banding in the glow
    return Image.fromarray((np.clip(out, 0, 1) * 255).astype(np.uint8))


FADE = 4.0                                                  # seconds of cross-fade before the seam


class World:
    def __init__(self, warm=6.0):
        self.warm, self.now = warm, None

    def reset(self, t):
        self.snow, self.cat, self.flame, self.now = Snow(), Cat(), Flame(), t - self.warm
        self.next = None

    def frame(self, t, label=True):
        """advance everything to time t, then draw from the far side of the glass towards the room"""
        if self.now is None or t < self.now - 1e-6:
            self.reset(min(t, 0.0))
        while self.now < t - 1e-6:
            hero = (self.snow.x[0], self.snow.y[0]) if self.snow.hero else None
            self.snow.step(self.now)
            if self.now >= LOOP - self.warm - 1e-6:         # the seam: the snow of the next loop is already falling,
                if self.next is None:                       # from the same start this one had, one loop later
                    self.next = Snow()
                self.next.step(self.now - LOOP)
            self.cat.step(self.now, hero)
            self.flame.step(self.now)
            self.now += DT
        L = candle(t)
        vis = float(smooth(0.0, 0.35, L))                   # how much of the room can be seen at all
        fxy = self.flame.tip(L)
        cv = Grid()
        hide = np.zeros((ROWS, COLS), bool)
        w = float(smooth(LOOP - FADE, LOOP, t)) if self.next is not None else 0.0
        h = self.snow.h if w == 0 else (1 - w) * self.snow.h + w * self.next.h
        if vis > 0:
            hide = draw_drift(cv, h, vis, fxy) & (HASH < 3 * vis)
        if w == 0:
            flakes = self.snow.draw(cv, L, fxy, hide)
        else:                                               # flake by flake, this loop's snow gives way to the next one's
            k = smooth(0, 0.15, w - 0.85 * self.snow.u)
            flakes = self.snow.draw(cv, L, fxy, hide, 1 - k) + self.next.draw(cv, L, fxy, hide, k)
        self.snow.draw_spindrift(cv, L, fxy, hide)
        draw_frost(cv, vis, fxy)
        draw_frame(cv, L, fxy)
        draw_candle(cv, t, L, self.flame, vis)
        self.cat.draw(cv, L, fxy, vis)
        self.info = dict(flakes=flakes, wind=abs(gust(t)) / 10, sill=float(h[GL:GR + 1].mean()), flame=L, chars=int((cv.g > 0).sum()))
        text = "flakes %d · wind %.1f · sill %.1f cm" % (flakes, self.info["wind"], self.info["sill"])
        if label and vis > 0:                               # the readout can only be read by candlelight
            for i, ch in enumerate(text):
                cv.g[ROWS - 2, 2 + i], cv.c[ROWS - 2, 2 + i] = GI.get(ch, 0), COOL * 0.42 * vis
        return pixels(cv), text


STILLS = [("t0.0", 0.0), ("t1.5", 1.5), ("t3.0", 3.0), ("watch", 8.0), ("gust", 16.3), ("settle", 25.4)]

if __name__ == "__main__":
    w = World()
    if len(sys.argv) > 1 and sys.argv[1] == "stills":
        out = sys.argv[2]
        only = sys.argv[3:]
        for name, t in STILLS:
            if only and name not in only:
                continue
            img, text = w.frame(t)
            img.save(os.path.join(out, name + ".png"))
            print(name, t, text)
    else:
        img, text = w.frame(float(sys.argv[2]) if len(sys.argv) > 2 else 8.0)
        img.save(sys.argv[1] if len(sys.argv) > 1 else "snow.png")
        print(text)
