# drones.py: a drone light show on New Year's Eve, drawn in letters. A black sky, a thin skyline, black
# water. 700 drones are points in 3D seen by one fixed camera, and each is ONE character on a 135 x 100
# grid: how bright and how near it is picks the glyph inside one family (. · • o * @). Between two
# pictures every drone is handed the target point that makes the whole flock fly the least (an optimal
# assignment), then flies there on an eased, slightly curved path while the flock keeps its spacing; while
# it moves it leaves a very short trail of the glyph that leans the way it flies (| / - \). The water is a
# simulated wave equation that breaks every reflection into slivers. Fireworks are particles with gravity
# and drag, and only come at midnight. The clock is the score: music.py says on which beat every picture
# has to be complete and when every shell opens.
import math, sys, os
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import music
from PIL import Image, ImageDraw, ImageFont, ImageFilter

try:
    from scipy.optimize import linear_sum_assignment
except Exception:                                   # no scipy: a small Hungarian of our own, further down
    linear_sum_assignment = None

PW, PH, CW, CH = 1080, 1200, 8, 12          # the picture, and one character cell, in pixels
COLS, ROWS = PW // CW, PH // CH             # 135 x 100
ASPECT = CH / CW                            # world units are columns, so a row is 1.5 units tall
HROW = 64                                   # the row of the horizon: sky above, water below
HY, CX = HROW * ASPECT, COLS / 2
CAM = 320.0                                 # how far the camera stands from the stage
EYE = 34.0                                  # and how high above the water: what is lower shows against the water
N = 700                                     # drones
DT = 1 / 60
TAU = 2 * math.pi
FONT = "/usr/share/fonts/truetype/dejavu/DejaVuSansMono-Bold.ttf"
BIG = ["/usr/share/fonts/opentype/urw-base35/URWGothic-Demi.otf", "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"]

CHARS = "".join(chr(i) for i in range(32, 127)) + "·•"
GI = {c: i for i, c in enumerate(CHARS)}


def fam(s):
    return np.array([GI[c] for c in s])


LIGHT = fam(".·•o*@")                        # a drone, dimmest and farthest first
LEVELS = np.array([0.15, 0.33, 0.62, 0.78, 0.92])
SPARK = fam(".·+*")                          # a firework star as it burns out, last to first
GLINT = fam(".-~=")                          # a light lying on the water
RNG = np.random.default_rng(2027)
HASH = RNG.random((ROWS, COLS))
HASH2 = RNG.random((ROWS, COLS))

# colours
WARM, GOLD, AMBER = np.array([1.0, 0.90, 0.72]), np.array([1.0, 0.74, 0.28]), np.array([1.0, 0.55, 0.16])
ICE, BLUE, ROSE = np.array([0.62, 0.86, 1.0]), np.array([0.30, 0.52, 1.0]), np.array([1.0, 0.42, 0.50])
GREEN, RED, CREAM = np.array([0.22, 0.95, 0.46]), np.array([1.0, 0.20, 0.16]), np.array([1.0, 0.82, 0.62])


def smooth(a, b, x):
    x = np.clip((x - a) / (b - a), 0, 1)
    return x * x * (3 - 2 * x)


def glide(x):
    """least-jerk easing: leaves and arrives with no speed and no acceleration, like a show controller"""
    x = np.clip(x, 0, 1)
    return x * x * x * (10 - 15 * x + 6 * x * x)


def stroke(tx, ty):
    """the glyph that leans like the motion: direction (tx, ty), y down"""
    a = np.degrees(np.arctan2(ty, tx)) % 180
    g = np.full(np.shape(a), GI["-"])
    g[(a > 26) & (a <= 68)] = GI["\\"]
    g[(a > 68) & (a < 112)] = GI["|"]
    g[(a >= 112) & (a < 154)] = GI["/"]
    return g


def project(P):
    """the fixed camera: x right, y up from the water, z away. Returns screen x, y (in columns) and scale"""
    f = CAM / (CAM + P[:, 2])
    return CX + P[:, 0] * f, HY - (P[:, 1] - EYE) * f, f


# ---------------------------------------------------------------- formations
def resample(poly, step, closed=False):
    """points one step apart along a line"""
    p = np.asarray(poly, float)
    if closed:
        p = np.vstack([p, p[:1]])
    s = np.concatenate([[0], np.cumsum(np.hypot(*np.diff(p, axis=0).T))])
    n = max(1, int(round(s[-1] / step)))
    q = np.linspace(0, s[-1], n, endpoint=False) if closed else np.linspace(0, s[-1], n + 1)
    return np.stack([np.interp(q, s, p[:, 0]), np.interp(q, s, p[:, 1])], 1)


def snap(p):
    """the middle of the character cell a point of a flat picture falls in"""
    p = np.asarray(p, float)
    return np.stack([np.floor(p[..., 0] + 0.5), np.floor(p[..., 1] / 1.5) * 1.5 + 0.75], -1)


def beads(poly, step=1.5, closed=False):
    """drones strung along a line like beads: each sits in the middle of a character cell, and no two
    are closer than a step, so a line is one even row of lights whichever way it runs"""
    q = snap(resample(poly, 0.1, closed))
    out = [q[0]]
    for p in q[1:]:
        if np.hypot(*(p - out[-1])) >= step - 1e-6:
            out.append(p)
    if closed and len(out) > 2 and np.hypot(*(out[-1] - out[0])) < step - 1e-6:
        out.pop()
    return np.array(out)


def arc(cx, cy, rx, ry, a0, a1, n=64):
    a = np.radians(np.linspace(a0, a1, n))
    return np.stack([cx + rx * np.cos(a), cy + ry * np.sin(a)], 1)


def lattice(inside, x0, x1, y0, y1, dx=2, dy=1):
    """a brick lattice that sits exactly on character cells (dx columns, dy rows apart), kept where inside"""
    out = []
    for i, y in enumerate(np.arange(0.75 + 1.5 * math.ceil((y0 - 0.75) / 1.5), y1, 1.5 * dy)):
        k = int(round((y - 0.75) / 1.5 / dy))
        xs = np.arange(math.ceil(x0), x1, 1.0)
        xs = xs[(xs.astype(int) + (dx // 2) * (k % 2)) % dx == 0]
        out += [(x, y) for x in xs if inside(x, y)]
    return np.array(out, float).reshape(-1, 2)


def text_mask(text, height, cx, cy, track=0.0, px=8):
    """big digits as a mask in world units: returns inside(x, y) and the box they fill"""
    path = next(p for p in BIG if os.path.exists(p))
    font = ImageFont.truetype(path, 200)
    cap = font.getbbox("0")
    size = int(200 * height * px / (cap[3] - cap[1]))
    font = ImageFont.truetype(path, size)
    boxes, x = [], 0.0
    for ch in text:
        b = font.getbbox(ch)
        boxes.append((x - b[0], b))
        x += b[2] - b[0] + track * px
    w, top, bot = x - track * px, min(b[1] for _, b in boxes), max(b[3] for _, b in boxes)
    im = Image.new("L", (int(w) + 8, bot - top + 8), 0)
    d = ImageDraw.Draw(im)
    for (ox, b), ch in zip(boxes, text):
        d.text((ox + 4, 4 - top), ch, font=font, fill=255)
    m = np.asarray(im) > 128
    W, H = m.shape[1] / px, m.shape[0] / px

    def inside(x, y):
        i, j = int((cy + H / 2 - y) * px), int((x - cx + W / 2) * px)
        return 0 <= i < m.shape[0] and 0 <= j < m.shape[1] and bool(m[i, j])
    return inside, (cx - W / 2, cx + W / 2, cy - H / 2, cy + H / 2)


PARK_GAPS = (1, 1, 1, 1, 2, 2, 2, 2, 2, 2, 3, 3, 3)   # character rows between one row of the grid and the next, far to near
PARK_TOP = 6                                          # the far row, in character rows below the horizon


def park():
    """where the drones a picture does not need wait, dark: a floor over the water. It is laid out as the
    camera will see it and then carried back into the world: every row on a character row of its own, the rows
    drawing apart as they come nearer, every drone exactly two characters from the next, and each nearer row
    wider than the one behind it so the two edges run straight to a vanishing point. In the world that is a
    raked plane, each row a little lower than the one behind it, like seats in a theatre"""
    rows = PARK_TOP + np.concatenate([[0], np.cumsum(PARK_GAPS)])
    best = None
    for w0 in np.arange(20.0, 50.0, 0.05):                   # the far row's width and the slope of the edges that
        for s in np.arange(0.4, 1.6, 0.01):                  # use every drone exactly once
            n = (np.round((w0 + s * (rows - rows[0]) - 1) / 2) * 2 + 1).astype(int)
            if n.sum() == N and n[-1] <= 64 and (best is None or n[-1] - n[0] > best[-1] - best[0]):
                best = n
    out = []
    for i, (row, n) in enumerate(zip(rows, best)):
        z = -74.0 * (row - rows[0]) / (rows[-1] - rows[0])
        f = CAM / (CAM + z)
        for j in range(n):
            col = int(CX) + 2 * (j - n // 2)
            out.append(((col + 0.5 - CX) / f, EYE - (row + 0.5) * ASPECT / f, z))
    return np.array(out)


PARK = park()


class Formation:
    """one picture: a point, a colour, a brightness and a size for every drone. Drones the picture does not
    need wait dark on a floor over the water. live(t, P, C, B) may move or relight the points as time passes"""

    def __init__(self, name):
        self.name, self.p, self.c, self.b, self.s, self.live = name, [], [], [], [], None
        self.fixed = None

    def add(self, pts, col, bright=1.0, size=0.5, z=0.0, lift=EYE):
        pts = np.asarray(pts, float).reshape(-1, pts.shape[-1] if hasattr(pts, "shape") else 2)
        if pts.shape[1] == 2:
            pts = np.concatenate([pts, np.zeros((len(pts), 1)) + z], 1)
        pts = pts + (0, lift, 0)                       # pictures are drawn in sky heights, above eye level
        col = np.asarray(col, float)
        self.p.append(pts)
        self.c.append(np.broadcast_to(col, (len(pts), 3)) if col.ndim == 1 else col)
        self.b.append(np.broadcast_to(np.asarray(bright, float), (len(pts),)))
        self.s.append(np.broadcast_to(np.asarray(size, float), (len(pts),)))
        return sum(len(p) for p in self.p) - len(pts), sum(len(p) for p in self.p)

    def line(self, poly, col, step=1.5, closed=False, **kw):
        return self.add(beads(poly, step, closed), col, **kw)

    def done(self):
        P, C, B, S = (np.concatenate(a).astype(float) for a in (self.p, self.c, self.b, self.s))
        n = len(P)
        if n > N:                                      # too many points for the flock: drop them evenly
            keep = np.round(np.linspace(0, n - 1, N)).astype(int)
            P, C, B, S = P[keep], C[keep], B[keep], S[keep]
        elif n < N:
            spare = np.round(np.linspace(0, N - 1, N - n)).astype(int)
            P = np.concatenate([P, PARK[spare]])
            C = np.concatenate([C, np.zeros((N - n, 3)) + ICE])
            B, S = np.concatenate([B, np.zeros(N - n)]), np.concatenate([S, np.full(N - n, 0.3)])
        self.used = min(n, N)
        self.fixed = (P, C, B, S)
        return self

    def at(self, t):
        P, C, B, S = self.fixed
        if self.live:
            P, C, B = P.copy(), C.copy(), B.copy()
            self.live(t, P, C, B)
        return P, C, B, S


def f_hook():
    """the first frame: the flock already in the air, holding the words. Two lines of the same lattice as the
    numbers: "MIDNIGHT" cool and pale, "IN 10s" below it, the number in gold"""
    F = Formation("hook")
    inside, box = text_mask("MIDNIGHT", HOOK[0], 0.0, HOOK[1], track=HOOK[2])
    p = lattice(inside, *box, dx=2)
    k = ((p[:, 1] - box[2]) / (box[3] - box[2]))[:, None]
    F.add(p, ICE + (np.array([1.0, 0.97, 0.90]) - ICE) * smooth(0.0, 1.0, k), 1.0, 0.5)
    inside, box = text_mask("IN 10s", HOOK[3], 0.0, HOOK[4], track=HOOK[5])
    p = lattice(inside, *box, dx=2)
    gold = (p[:, 0] > box[0] + HOOK[6] * (box[1] - box[0]))[:, None]              # "10s"
    F.add(p, np.where(gold, GOLD * 0.75 + 0.25, WARM), 1.0, 0.5)

    def live(t, P, C, B):
        B *= 0.90 + 0.10 * np.sin(0.22 * P[:, 0] - TAU * 15 * t / music.LOOP)     # a slow shine walking across the words
    F.live = live
    return F.done()


def spin(P, about, ang, tilt=0.0):
    """turn points about a vertical axis through `about`, the axis leaning towards the camera by tilt"""
    q = P - about
    ct, st = math.cos(tilt), math.sin(tilt)
    y, z = q[:, 1] * ct - q[:, 2] * st, q[:, 1] * st + q[:, 2] * ct
    c, s = math.cos(ang), math.sin(ang)
    x, z = q[:, 0] * c + z * s, -q[:, 0] * s + z * c
    y, z = y * ct + z * st, -y * st + z * ct
    return np.stack([x, y, z], 1) + about


HOOK = (16.5, 62.25, 2.5, 27.0, 30.75, 3.0, 0.36)     # "MIDNIGHT": height, y, tracking; "IN 10s": the same, and where the gold starts


def f_sphere():
    """a globe of evenly spread points (a Fibonacci spiral), turning slowly on a leaning axis"""
    F = Formation("sphere")
    k = np.arange(N) + 0.5
    y = 1 - 2 * k / N
    r = np.sqrt(1 - y * y)
    th = k * math.pi * (3 - math.sqrt(5))
    lat = (y + 1) / 2
    col = BLUE + (ICE - BLUE) * lat[:, None] ** 0.8 + 0.25 * smooth(0.75, 1.0, lat)[:, None]
    F.add(np.stack([34 * r * np.cos(th), 48 + 34 * y, 34 * r * np.sin(th)], 1), col, size=0.5)
    c0 = np.array([0.0, 48.0 + EYE, 0.0])

    def live(t, P, C, B):
        P[:] = spin(F.fixed[0], c0, 0.45 * t, 0.35)
    F.live = live
    return F.done()


def f_digit(n):
    """a countdown number, filled with a brick lattice of drones, inside a dial of ten arcs: one arc goes
    dark with every beat"""
    F = Formation(str(n))
    inside, box = text_mask(str(n), 46.0, 0.0, 47.25, track=3.0)
    F.add(lattice(inside, *box, dx=2), WARM, 1.0, 0.5)
    ring = beads(arc(0, 47.25, 43, 43, 90, -270, 400)[:-1], 1.5)               # the dial, clockwise from the top
    turn = (0.25 - np.arctan2(ring[:, 1] - 47.25, ring[:, 0]) / TAU) % 1.0 * 10
    gap = np.abs(turn % 1.0 - 0.5) > 0.42
    lit = turn.astype(int) < n
    F.add(ring[~gap], GOLD, np.where(lit, 0.9, 0.10)[~gap], np.where(lit, 0.5, 0.2)[~gap])
    return F.done()


def f_burst():
    """midnight: the flock throws itself outward like one great shell"""
    F = Formation("burst")
    v = RNG.normal(size=(N, 3))
    v /= np.linalg.norm(v, axis=1)[:, None]
    r = 50 * RNG.uniform(0.50, 1.0, N) ** 0.6
    P = np.stack([v[:, 0] * r * 1.05, 46 + v[:, 1] * r * 0.72, v[:, 2] * r], 1)
    col = np.where(RNG.random((N, 1)) < 0.5, WARM, GOLD)
    F.add(P, col, 1.0, np.where(RNG.random(N) < 0.25, 0.85, 0.5))
    c0, t0 = np.array([0.0, 46.0 + EYE, 0.0]), music.ZERO * music.BEAT

    def live(t, P, C, B):
        P[:] = c0 + (P - c0) * (1 + 0.035 * (t - t0))          # like the stars of a shell, it keeps drifting out
    F.live = live
    return F.done()


YEAR_H, YEAR_Y = 26.0, 30.75                   # small and low enough to leave both flanks to the fireworks


def f_year():
    """2027, in a lattice of gold drones, paler towards the top"""
    F = Formation("2027")
    inside, box = text_mask("2027", YEAR_H, 0.0, YEAR_Y, track=3.5)
    p = lattice(inside, *box, dx=2)
    k = ((p[:, 1] - box[2]) / (box[3] - box[2]))[:, None]
    F.add(p, AMBER + (np.array([1.0, 0.93, 0.70]) - AMBER) * smooth(0.0, 1.0, k), 1.0, 0.5)

    def live(t, P, C, B):
        B *= 0.90 + 0.10 * np.sin(0.22 * P[:, 0] - 3.0 * t)                  # a slow shine walking across the year
    F.live = live
    return F.done()


# ---------------------------------------------------------------- the show
# name, beats of flight, how the flock leaves (which drones go first), swirl. music.LAND has the beat each
# picture is complete on; a flight starts that many beats before it
PLAN = [("hook", 0.0, None, 0.0), ("sphere", 2.8, "up", 1.6), ("10", 2.0, "out", 0.0)]
PLAN += [(str(n), 0.52, "hop", 0.0) for n in range(9, 0, -1)]
PLAN += [("burst", 2.5, "burst", 0.0), ("2027", 3.0, "out", 0.0), ("hook", 3.0, "up", 0.0)]


SETTLE = 0.13       # a glide ends so softly that the picture is complete this much of the flight before it stops


def schedule():
    """PLAN in seconds: name, seconds to fly there, seconds to hold, how the flock leaves, swirl. A glide is
    timed so that the picture reads as complete on its beat, the last drones still easing in after it"""
    land = [0.0] + [music.LAND[p[0]] + SETTLE * p[1] * (p[2] not in ("burst", "hop") and k < len(PLAN) - 2)
                    for k, p in enumerate(PLAN[1:])]
    start = [l - p[1] for l, p in zip(land, PLAN)] + [music.BEATS]
    return [(p[0], p[1] * music.BEAT, (start[k + 1] - land[k]) * music.BEAT, p[2], p[3]) for k, p in enumerate(PLAN)]


SHOW = schedule()
MAKE = dict(hook=f_hook, sphere=f_sphere, burst=f_burst)
MAKE["2027"] = f_year


def hungarian(cost):
    """the assignment problem by shortest augmenting paths, if scipy is not there to do it"""
    n = len(cost)
    u, v, p, way = np.zeros(n + 1), np.zeros(n + 1), np.zeros(n + 1, int), np.zeros(n + 1, int)
    for i in range(1, n + 1):
        p[0], j0 = i, 0
        minv, used = np.full(n + 1, np.inf), np.zeros(n + 1, bool)
        while True:
            used[j0] = True
            i0 = p[j0]
            cur = cost[i0 - 1] - u[i0] - v[1:]
            free = ~used[1:]
            better = free & (cur < minv[1:])
            minv[1:][better], way[1:][better] = cur[better], j0
            j1 = 1 + int(np.argmin(np.where(free, minv[1:], np.inf)))
            delta = minv[j1]
            u[p[used]] += delta
            v[used] -= delta
            minv[1:][free] -= delta
            j0 = j1
            if p[j0] == 0:
                break
        while j0:
            p[j0] = p[way[j0]]
            j0 = way[j0]
    out = np.zeros(n, int)
    out[p[1:] - 1] = np.arange(n)
    return out


def assign(A, B):
    """which drone flies to which point: the pairing with the least total squared distance. Squared, so no
    drone is sent on a long errand to save two others a short one, and so paths do not cross"""
    w = np.array([1.0, 1.0, 0.6])                    # depth counts for less: it is the picture that must not tangle
    cost = (((A[:, None, :] - B[None, :, :]) * w) ** 2).sum(-1)
    if linear_sum_assignment is not None:
        return linear_sum_assignment(cost)[1]
    return hungarian(cost)


LAG, BOW, DIM = 0.22, 0.05, 0.68


class Show:
    def __init__(self):
        self.t0, t = [], 0.0
        for name, fly, hold, *_ in SHOW:
            self.t0.append(t)
            t += fly + hold
        self.length = t
        self.forms, self.perm = {}, {}
        self.seg = self.now = None
        self.zero = music.ZERO * music.BEAT                  # midnight: the flock throws itself outward

    def form(self, k):
        name = SHOW[k][0]
        if name not in self.forms:
            self.forms[name] = MAKE[name]() if name in MAKE else f_digit(int(name))
        return self.forms[name]

    def order(self, k):
        """perm[k][i]: the point of picture k that drone i holds. Each one follows from the one before"""
        if k not in self.perm:
            if k == 0:
                self.perm[k] = np.arange(N)
            else:
                prev = self.order(k - 1)
                t0, fly = self.t0[k], SHOW[k][1]
                A = self.form(k - 1).at(t0)[0][prev]
                B = self.form(k).at(t0 + fly)[0]
                self.perm[k] = assign(A, B)
        return self.perm[k]

    def when(self, name, part=0.6):
        """a time inside the hold of a picture (part 0..1), or inside the flight to it (part < 0)"""
        k = [s[0] for s in SHOW].index(name)
        fly, hold = SHOW[k][1], SHOW[k][2]
        return self.t0[k] + fly + hold * part if part >= 0 else self.t0[k] + fly * (1 + part)

    def ideal(self, k, t):
        """where the controller wants every drone at time t of segment k, with its colour and light"""
        name, fly, hold, leave, swirl = SHOW[k]
        Pb, Cb, Bb, Sb = (a[self.order(k)] for a in self.form(k).at(t))
        u = (t - self.t0[k]) / fly if fly > 0 else 1.0
        self.go = np.zeros(N, bool)
        if u >= 1:
            return Pb, Cb, Bb, Sb, np.ones(N)
        Pa, Ca, Ba, Sa = (a[self.order(k - 1)] for a in self.form(k - 1).at(t))
        d = Pb - Pa
        dist = np.linalg.norm(d, axis=1)
        key = dict(up=Pb[:, 1], down=-Pa[:, 1], right=-Pb[:, 0], left=Pb[:, 0],
                   out=np.hypot(Pb[:, 0], Pb[:, 1] - 47 - EYE), burst=np.zeros(N), hop=np.zeros(N))[leave]
        rank = np.argsort(np.argsort(key + 1e-3 * np.arange(N))) / (N - 1.0)          # who leaves first
        lag = 0.0 if leave in ("burst", "hop") else LAG                                # a slight stagger, like a wave
        self.go = dist > 0.5                                                           # a drone already on its spot has nothing to wait for
        ui = np.clip((u - lag * rank * self.go) / (1 - lag), 0, 1)
        e = 1 - (1 - ui) ** 3 if leave == "burst" else glide(ui)                        # a shell is thrown, a drone glides
        e = e[:, None]
        if swirl:
            c0 = np.array([0.0, 0.0, 0.0])
            a = spin(Pa, c0, -swirl * float(glide(u)))
            b = spin(Pb, c0, swirl * (1 - float(glide(u))))
            P = a * (1 - e) + b * e
        else:
            P = Pa + d * e
        bow = np.sin(np.pi * e) * dist[:, None]
        side = np.stack([-d[:, 1], d[:, 0], np.zeros(N)], 1) / (dist[:, None] + 1e-6)
        P = P + BOW * bow * side                                                       # every path bows the same way round
        P[:, 2] += 0.10 * bow[:, 0] * np.where(np.arange(N) % 2, 1, -1)                 # and odd and even drones take different lanes in depth
        C = Ca + (Cb - Ca) * e
        far = np.clip(dist / 30.0, 0, 1) * (leave not in ("burst", "hop"))               # a drone on a long flight dims its light
        B = (Ba + (Bb - Ba) * e[:, 0]) * (1 - DIM * far * np.sin(np.pi * e[:, 0]))
        S = Sa + (Sb - Sa) * e[:, 0]
        return P, C, B, S, e[:, 0]

    def step(self, t):
        """one tick of the controller: the ideal point, plus what it takes to keep every pair of drones a
        safe distance apart while they are in the air"""
        k = max(i for i in range(len(SHOW)) if self.t0[i] <= t + 1e-9)
        P, C, B, S, e = self.ideal(k, t)
        if k != self.seg:
            self.seg, self.off = k, np.zeros((N, 3))
        fly = np.sin(np.pi * e)[:, None]
        if fly.max() > 1e-3:
            Q = P + self.off * fly
            d = Q[:, None, :] - Q[None, :, :]
            r = np.linalg.norm(d, axis=-1) + np.eye(N) * 99
            near = np.clip(2.4 - r, 0, None) / np.maximum(r, 1e-3)
            self.off = (self.off + 0.35 * (d * near[..., None]).sum(1)) * 0.96
            P = P + self.off * fly
        self.P, self.C, self.B, self.S, self.e = P, C, B, S, e
        sx, sy, f = project(P)
        self.trail = [(sx, sy)] + self.trail[:7]

    def goto(self, t):
        t = t % self.length
        k = max(i for i in range(len(SHOW)) if self.t0[i] <= t + 1e-9)
        if self.now is None or t < self.now - 1e-6 or t - self.now > 1.0:
            self.seg, self.trail = None, []
            self.now = max(self.t0[k], t - 0.25) if t - self.t0[k] > SHOW[k][1] else self.t0[k]
            self.now -= DT
        while self.now < t - 1e-6:
            self.now += DT
            self.step(self.now)
        return k


# ---------------------------------------------------------------- fireworks
# seconds after midnight, x, height of the burst, depth, size, colour, stars, kind: the score has them in beats.
# Kind 0 is a peony, a ball of stars; 1 is glitter, its stars crackling on and off as they fall; 2 is a willow,
# heavy slow stars that hang in the air and drip gold, each with a long tail
SHELLS = [(b * music.BEAT, x, y, z, size, dict(gold=GOLD, rose=ROSE, ice=ICE)[col], n, kind)
          for b, x, y, z, size, col, n, kind in music.FIREWORKS]
RISE, LIFE, DRAG, GRAV = 0.85, 2.5, 1.9, np.array([0.0, -8.0, 0.0])
WILLOW = dict(life=3.9, drag=1.5, grav=np.array([0.0, -13.0, 0.0]), tail=14, gap=0.05)


def shell_stars(i):
    r = np.random.default_rng(100 + i)
    n = SHELLS[i][6]
    v = r.normal(size=(n, 3))
    v /= np.linalg.norm(v, axis=1)[:, None]
    return v * (60.0 * SHELLS[i][4] * r.uniform(0.93, 1.0, n))[:, None], r.random(n)


STARS = [shell_stars(i) for i in range(len(SHELLS))]


def fly(p0, v0, age, drag=DRAG, grav=GRAV):
    """a star under gravity and drag, in closed form: dv/dt = g - k v"""
    age = np.asarray(age, float)[..., None]
    vt = grav / drag
    return p0 + (v0 - vt) * (1 - np.exp(-drag * age)) / drag + vt * age


def fireworks(ts):
    """every lit thing the shells have in the air ts seconds after midnight: position, colour, light,
    the glyph, and whether it is a head or a piece of tail"""
    out = []
    for i, (t0, x, y, z, size, col, n, kind) in enumerate(SHELLS):
        age = ts - t0
        willow = kind == 2
        span, drag, grav, tail, gap = (WILLOW[k] for k in ("life", "drag", "grav", "tail", "gap")) if willow else (LIFE, DRAG, GRAV, 8, 0.04)
        if age < -RISE or age > span:
            continue
        top = np.array([x, y + EYE, z], float)
        if age < 0:                                     # the shell climbing: a thin tail of sparks
            for j in range(5):
                u = 1 + (age - 0.035 * j) / RISE
                if u > 0:
                    p = np.array([x + 1.5 * math.sin(7 * u + i), (y + EYE) * (1 - (1 - u) ** 2), z])
                    out.append((p[None], (col * 0.6 + 0.3)[None], np.array([0.55 * (1 - j / 5)]), np.array([GI["|"] if j else GI["'"]]), j > 0))
            continue
        v0, tw = STARS[i]
        life = span * (0.72 + 0.28 * tw)
        for j in range(tail):
            a = age - gap * j
            if a <= 0:
                continue
            p = fly(top, v0, a, drag, grav)
            k = np.clip(a / life, 0, 1)
            lum = (1 - k) ** 0.6 * (1.0 if j == 0 else 0.62 * (1 - j / tail)) * (1.15 if age < 0.12 else 1.0)
            if kind == 1 and j == 0:                    # a glitter shell: its stars flicker as they fall
                lum = lum * (0.45 + 0.55 * (np.sin(40 * ts + 50 * tw) > 0))
            if j == 0:
                g = SPARK[np.clip(((1 - k) * 4.4).astype(int), 0, 3)]
            else:
                q = fly(top, v0, a + 0.03, drag, grav)
                ax, ay, _ = project(p)
                bx, by, _ = project(q)
                g = stroke(bx - ax, by - ay)
            c = col * (0.75 + 0.25 * (1 - k))[:, None] + 0.40 * ((1 - k) ** 3)[:, None]
            if willow:                                  # its gold burns down to amber as it drips
                c = c + (AMBER * 0.85 - c) * smooth(0.25, 1.0, k)[:, None]
            out.append((p[k < 1], c[k < 1], lum[k < 1], g[k < 1], j > 0))
    return out


# ---------------------------------------------------------------- water
GX, GY = COLS * 2, (ROWS - HROW) * 2         # the ripple grid: half a character each way
WR = ROWS - HROW


PERIOD = int(round(music.LOOP * 60))


class Water:
    """a damped 2D wave equation: h is the height, v its speed. Seen from the shore the far water is squeezed
    flat, so waves travel faster across the picture than down it. Small gusts and drops keep it alive"""

    def __init__(self):
        self.h, self.v = np.zeros((GY, GX)), np.zeros((GY, GX))
        k = np.arange(-3, 4)
        self.stamp = np.exp(-(k[:, None] ** 2 * 2.0 + k[None, :] ** 2 / 4.0))
        self.n = -10 ** 9                                # never run yet: the first goto runs one whole loop up to its frame

    def step(self, n):
        r = np.random.default_rng(7000 + n % PERIOD)     # the same gusts every loop, so the water loops too
        if n % 9 == 0:                                   # a gust touches the surface somewhere
            i, j = int(r.integers(6, GX - 7)), int(r.integers(4, GY - 5))
            self.v[j - 3:j + 4, i - 3:i + 4] += r.uniform(-1.0, 1.0) * 2.2 * self.stamp
        h = self.h
        lx = np.roll(h, 1, 1) + np.roll(h, -1, 1) - 2 * h
        ly = np.roll(h, 1, 0) + np.roll(h, -1, 0) - 2 * h
        ly[0], ly[-1] = h[1] - h[0], h[-2] - h[-1]
        self.v = (self.v + DT * (520.0 * lx + 30.0 * ly)) * math.exp(-DT * 0.32)
        self.h = h + DT * self.v

    def goto(self, t, warm=music.LOOP):
        n = int(round(t * 60))
        if n < self.n or n - self.n > 60 * warm:
            self.__init__()
            self.n = n - int(60 * warm)
        while self.n < n:
            self.n += 1
            self.step(self.n)

    def fields(self):
        """height and sideways slope at every character of the water"""
        h = self.h.reshape(WR, 2, COLS, 2).mean((1, 3))
        return h, np.gradient(h, axis=1)


# ---------------------------------------------------------------- the sheet of characters
class Grid:
    def __init__(self):
        self.g = np.zeros((ROWS, COLS), int)
        self.c = np.zeros((ROWS, COLS, 3))
        self.l = np.zeros((ROWS, COLS))                  # how strongly a cell is held: brighter things win it
        self.e = np.zeros((ROWS, COLS))                  # how much it glows
        self.b = np.zeros((ROWS, COLS, 3))               # the tone of the night under the characters

    def put(self, x, y, glyph, col, lum, glow=1.0, hold=0.0):
        """lights at screen points: each takes its cell if nothing brighter holds it"""
        x, y, glyph, lum = np.asarray(x), np.asarray(y), np.asarray(glyph), np.asarray(lum, float)
        r, c = np.floor(y / ASPECT).astype(int), np.floor(x).astype(int)
        ok = (r >= 0) & (r < ROWS) & (c >= 0) & (c < COLS) & (lum > 0.02)
        o = np.argsort(lum[ok])
        r, c, glyph, col, lum = r[ok][o], c[ok][o], glyph[ok][o], np.asarray(col)[ok][o], lum[ok][o]
        win = lum + hold > self.l[r, c]
        r, c = r[win], c[win]
        self.g[r, c], self.c[r, c] = glyph[win], col[win] * np.clip(lum[win], 0, 1.2)[:, None]
        self.l[r, c], self.e[r, c] = lum[win] + hold, glow


def skyline():
    """the far shore: blocks of nothing in particular, a few rows high, lowest in the middle of the picture"""
    r = np.random.default_rng(35)
    top, x = np.zeros(COLS, int), 0
    while x < COLS:
        w = int(r.integers(2, 8))
        mid = abs((x + w / 2) / COLS - 0.5) * 2
        h = int(round(r.uniform(0.6, 2.4) + 4.2 * mid ** 1.5 * r.uniform(0.3, 1.0)))
        top[x:x + w] = max(1, h)
        x += w
    return top


SKY = skyline()


def draw_shore(cv):
    """a breath of city glow low in the sky, and the skyline cut out of it: shapes only, no lights"""
    rows = np.arange(ROWS)[:, None]
    up = (HROW - rows) / 9.0
    glow = np.where(up > 0, np.exp(-np.clip(up, 0, None) * 1.2), 0) * (0.80 + 0.20 * np.cos((np.arange(COLS)[None, :] - CX) / 50))
    cv.b += glow[..., None] * np.array([0.040, 0.050, 0.086])
    solid = (rows < HROW) & (rows >= HROW - SKY[None, :])
    cv.b[solid] = np.array([0.012, 0.014, 0.022])
    roof = solid & (rows == HROW - SKY[None, :])
    cv.g[solid], cv.c[solid] = np.where(HASH[solid] < 0.5, GI[":"], GI["."]), np.array([0.050, 0.058, 0.085])
    cv.g[roof], cv.c[roof] = GI["_"], np.array([0.085, 0.098, 0.140])
    cv.l[solid] = 0.05
    return solid


def draw_water(cv, h, hx, t):
    """black water: only the crests of the ripples are drawn, faint, with the glyph that lies along them"""
    rows = np.arange(WR)[:, None]
    depth = (rows + 0.5) / WR                                       # 0 at the far shore, 1 at our feet
    amp = np.abs(h)
    crest = (h > 0.030 + 0.03 * HASH[HROW:]) & (HASH2[HROW:] < 0.85)
    g = np.where(h > 0.085, GI["~"], np.where(np.abs(hx) > 0.012, GI["-"], GI["_"]))
    col = np.array([0.070, 0.095, 0.150]) * np.clip(0.45 + 6.0 * amp, 0, 1.5)[..., None] * (0.55 + 0.6 * depth)[..., None]
    sub = cv.g[HROW:]
    sub[crest] = g[crest]
    cv.c[HROW:][crest] = col[crest]
    still = (~crest) & (HASH[HROW:] < 0.030)
    sub[still] = GI["."]
    cv.c[HROW:][still] = np.array([0.045, 0.060, 0.095])
    sheen = np.exp(-rows / 5.0) * (0.75 + 2.5 * h)                   # the sky's glow lying on the far water
    cv.b[HROW:] += np.clip(sheen, 0, 1.5)[..., None] * np.array([0.014, 0.017, 0.030])


TRAIL = 3                                     # how many sixtieths of a second of tail a flying drone leaves
SQUEEZE = 0.56                                # a reflection is seen at a low angle, so it is squeezed flat


def reflect(cv, sx, sy, col, lum, h, hx, weight=1.0):
    """every light is mirrored in the water. The ripples push it sideways, and it only shows on the facets
    that tilt the right way, so it breaks into short slivers running down towards us"""
    up = HY - sy                                   # a light low over the water has its mirror right under it
    weight = weight * np.where(up > 0, 1.0, 0.0)   # and hides it
    for k, fall in enumerate((1.0, 0.72, 0.46, 0.26)):
        y = HY + np.where(up > 0, up * SQUEEZE, -up + 2.2) + 1.5 * k + 0.9
        r = np.clip((y / ASPECT).astype(int) - HROW, 0, WR - 1)
        c0 = np.clip(sx.astype(int), 0, COLS - 1)
        x = sx + (70.0 + 2.0 * r) * hx[r, c0] * (1 + 0.6 * k)
        c1 = np.clip(x.astype(int), 0, COLS - 1)
        facet = np.clip(0.62 + 7.0 * h[r, c1] - 0.25 * k * HASH[r + HROW, c1], 0, 1.25)
        l = lum * fall * facet * weight * 0.60
        g = np.where(k == 0, np.where(l > 0.30, GI["•"], GI["·"]), GLINT[np.clip((l * 9).astype(int), 0, 3)])
        cv.put(x, y, g, col, l, glow=0.55)


# ---------------------------------------------------------------- characters to pixels
def make_atlas():
    font = ImageFont.truetype(FONT, 12)
    out = np.zeros((len(CHARS), CH, CW), np.float32)
    for i, ch in enumerate(CHARS):
        im = Image.new("L", (CW, CH), 0)
        ImageDraw.Draw(im).text((CW / 2, 9), ch, font=font, fill=255, anchor="ms")
        out[i] = np.asarray(im) / 255
    for ch in "·•*+o@":                                  # a light sits in the middle of its cell
        a = out[GI[ch]]
        cy = (a.sum(1) * np.arange(CH)).sum() / max(a.sum(), 1e-6)
        out[GI[ch]] = np.roll(a, int(round((CH - 1) / 2 - cy)), 0)
    return out


ATLAS = make_atlas()


def blur(a, sigma, down):
    """a soft gaussian, done small and in floats so the faintest halo stays smooth"""
    h, w = a.shape[0] // down, a.shape[1] // down
    a = a.astype(np.float32).reshape(h, down, w, down, 3).sum((1, 3)) / (down * down) if down > 1 else a.astype(np.float32)
    s = sigma / down
    k = np.exp(-np.arange(-int(3 * s) - 1, int(3 * s) + 2) ** 2 / (2 * s * s)).astype(np.float32)
    k /= k.sum()
    r = len(k) // 2
    pad = np.pad(a, [(r, r), (0, 0), (0, 0)])
    a = sum(kk * pad[j:j + h] for j, kk in enumerate(k))
    pad = np.pad(a, [(0, 0), (r, r), (0, 0)])
    a = sum(kk * pad[:, j:j + w] for j, kk in enumerate(k))
    if down == 1:
        return a
    return np.stack([np.asarray(Image.fromarray(a[..., c], "F").resize((PW, PH), Image.BICUBIC)) for c in range(3)], -1)


def pixels(cv):
    """the night first, then every cell's glyph in its colour. Each light also gets a small soft core in the
    middle of its cell and a wide faint halo, so a character reads as a point of light"""
    ink = ATLAS[cv.g].transpose(0, 2, 1, 3).reshape(PH, PW)[..., None]
    col = np.repeat(np.repeat(cv.c, CH, 0), CW, 1)
    img = col * ink
    night = np.stack([np.asarray(Image.fromarray(cv.b[..., k].astype(np.float32), "F").resize((PW, PH), Image.BICUBIC)) for k in range(3)], -1)
    core = np.zeros((PH, PW, 3), np.float32)
    lit = cv.c * cv.e[..., None]
    for dy in (-1, 0):
        for dx in (-1, 0):
            core[CH // 2 + dy::CH, CW // 2 + dx::CW] = lit
    out = np.clip(night, 0, 1) + img + 2.6 * blur(core, 2.2, 1) + 7.0 * blur(core, 8.0, 3) + 9.0 * blur(core, 28.0, 6)
    out += (np.random.default_rng(1).random((PH, PW, 1)) - 0.5) / 255
    return Image.fromarray((np.clip(out, 0, 1) * 255).astype(np.uint8))


class Sky:
    """the whole picture: the show, the water under it, the shells over it"""

    def __init__(self):
        self.show, self.water = Show(), Water()

    def frame(self, t, label=True):
        show = self.show
        k = show.goto(t)
        t = t % show.length
        self.water.goto(t)
        h, hx = self.water.fields()
        cv = Grid()
        draw_shore(cv)
        draw_water(cv, h, hx, t)

        # fireworks, behind the flock: a shell never shows in the glare right next to a lit drone
        dx, dy, _ = project(show.P)
        glare = np.zeros((ROWS + 2, COLS + 4), bool)
        on = (show.B > 0.3) & (dx >= 0) & (dx < COLS) & (dy >= 0) & (dy < PH / CW)
        gr, gc = (dy[on] / ASPECT).astype(int), dx[on].astype(int)
        for a in (0, 1, 2):
            for b in (0, 1, 2, 3, 4):
                glare[gr + a, gc + b] = True
        glare = glare[1:-1, 2:-2]
        sparks = fireworks(t - show.zero)
        for p, col, lum, g, tail in sparks:
            sx, sy, f = project(p)
            lum = lum * np.clip(f * 1.15, 0.5, 1.0) * 0.92
            vis = sy < HY - (SKY[np.clip(sx.astype(int), 0, COLS - 1)]) * ASPECT
            vis &= ~glare[np.clip((sy / ASPECT).astype(int), 0, ROWS - 1), np.clip(sx.astype(int), 0, COLS - 1)]
            cv.put(sx[vis], sy[vis], g[vis], col[vis], lum[vis], glow=0.35 if tail else 0.8)
            if not tail:
                reflect(cv, sx, sy, col, lum, h, hx, 0.8)

        # the flock
        sx, sy, f = project(show.P)
        twinkle = 0.93 + 0.07 * np.sin(11.0 * t + 2.4 * np.arange(N))
        if k == len(SHOW) - 1:                                            # flying back to the words: every drone takes over the
            back = 0.93 + 0.07 * np.sin(11.0 * (t - show.length) + 2.4 * show.order(k))   # twinkle of the spot it lands on,
            twinkle += (back - twinkle) * show.e                          # so the last frame is the first again
        near = np.clip(1.0 - show.P[:, 2] / 95.0, 0.55, 1.12)             # far drones are dimmer and smaller
        lum = show.B * twinkle * near
        level = show.S * np.clip(np.clip(f, 0.55, 1.12) ** 1.5 * np.clip(near, 0.5, 1.05), 0, 1.2) * np.clip(show.B / 0.30, 0.45, 1.0) ** 0.5
        glyph = LIGHT[np.searchsorted(LEVELS, level)]
        reflect(cv, sx, sy, show.C, lum, h, hx)
        if len(show.trail) > 2:                                           # a short tail, only while it flies
            hx0, hy0 = show.trail[0]
            flying = np.sin(np.pi * show.e) > 0.03
            for j in range(1, min(len(show.trail), TRAIL + 1)):
                ax, ay = show.trail[j]
                bx, by = show.trail[j - 1]
                moved = np.hypot(hx0 - ax, hy0 - ay)
                on = flying & (moved > 0.75) & (np.hypot(bx - ax, by - ay) > 0.16) & (show.B > 0.25)
                same = (np.floor(ax) == np.floor(hx0)) & (np.floor(ay / ASPECT) == np.floor(hy0 / ASPECT))
                on &= ~same
                cv.put(ax[on], ay[on], stroke(bx - ax, by - ay)[on], show.C[on], (lum * 0.50 * 0.55 ** (j - 1))[on], glow=0.15)
        cv.put(sx, sy, glyph, show.C, lum, glow=1.0, hold=1.0)

        name = SHOW[k][0]
        left = (show.zero - t) / music.BEAT                               # the clock counts in beats: ten of them from "10"
        s = 86400 - min(10, math.ceil(left - 1e-6)) if left > 0 else int(t - show.zero + 1e-6)   # waits at ten to for the words, and
                                                                          # runs in plain seconds once the year has turned
        stamp = "%02d:%02d:%02d" % ((s // 3600) % 24, s // 60 % 60, s % 60)
        moving = int(((np.sin(np.pi * show.e) > 0.05) & show.go).sum())
        text = "drones %d · formation %s · moving %d" % (N, name, moving)
        self.info = dict(name=name, moving=moving, clock=stamp, sparks=sum(len(p[0]) for p in sparks), lit=int((show.B > 0.05).sum()))
        if label:
            for i, ch in enumerate(text):
                cv.g[ROWS - 2, 2 + i], cv.c[ROWS - 2, 2 + i] = GI.get(ch, 0), (0.30, 0.38, 0.48)
                cv.e[ROWS - 2, 2 + i] = 0
        return pixels(cv), text


STILLS = [("1-hook", "hook", 0.0), ("2-sphere", "sphere", 0.5), ("3-ten", "10", 0.5), ("4-three", "3", 0.6),
          ("5-2027", "2027", 0.70), ("6-transition", "sphere", -0.40)]

if __name__ == "__main__":
    sky = Sky()
    if len(sys.argv) > 1 and sys.argv[1] == "stills":
        out = sys.argv[2]
        os.makedirs(out, exist_ok=True)
        for file, name, part in STILLS + ([("x-" + n, n, float(p)) for n, p in zip(sys.argv[3::2], sys.argv[4::2])]):
            t = sky.show.when(name, part)
            img, text = sky.frame(t)
            img.save(os.path.join(out, file + ".png"))
            print("%-14s t=%6.2f  %s" % (file, t, text))
    else:
        t = float(sys.argv[2]) if len(sys.argv) > 2 else 8.0
        img, text = sky.frame(t)
        img.save(sys.argv[1] if len(sys.argv) > 1 else "drones.png")
        print(text)
