# snowman.py: a snowman sits on a knoll above a huge snowfield and watches the northern lights come.
# Not pixel art: a tiny 3D renderer in numpy. The land is a height field in metres that every ray is
# marched over; the pines are cones; the snowman (and the little one) are distance fields: balls of snow
# melted into each other, twig arms, a knitted scarf that is a ribbon along a curve in the wind. The aurora
# is thin sheets of light a hundred metres up, standing on wavy lines, and each ray is walked through them.
# The camera never moves, so the land is cast once and only the light changes; what moves (a scarf, an arm, the
# little one coming up out of the snow) is cast again in its own small window. Then every pixel becomes a soft
# round dot. The clock is the music's: music.py says when each note falls, and the sky keeps to it.
import hashlib, math, os, pickle, sys, tempfile
import numpy as np
from PIL import Image
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import music

K = int(os.environ.get("SNOWMAN_K", 1))    # 1: 270 x 300 dots of 4 px. 2: 540 x 600 dots of 2 px
W, H, CELL = 270 * K, 300 * K, 4 // K
SS = int(os.environ.get("SNOWMAN_SS", 2))  # rays per dot, each way
EYE = np.array([1.62, 1.50, -3.45])        # metres: x right, y up, z out over the valley. The snowman sits at 0, 0, 0
YAW, PITCH, FOV = -15.0, 2.2, 52.0         # over his shoulder, a hair above level
INF = 1e9
UP = np.array([0.0, 1.0, 0.0])
LOOP = music.LOOP

SNOW = np.array([0.82, 0.87, 0.97])
FIR = np.array([0.030, 0.075, 0.060])
WARM = np.array([1.0, 0.70, 0.36])
MOONC = np.array([0.30, 0.38, 0.62])
ROSE = np.array([0.95, 0.22, 0.62])
GREEN, TEAL, VIOLET, PINK = np.array([0.20, 1.0, 0.42]), np.array([0.10, 0.80, 0.62]), np.array([0.50, 0.22, 0.95]), np.array([0.95, 0.25, 0.55])
RED, CREAM, MUSTARD, BLUE = np.array([0.80, 0.10, 0.07]), np.array([0.90, 0.84, 0.70]), np.array([0.95, 0.62, 0.12]), np.array([0.12, 0.34, 0.60])
CARROT, TWIG = np.array([1.0, 0.42, 0.06]), np.array([0.16, 0.10, 0.06])


def smooth(a, b, x):
    x = np.clip((np.asarray(x, float) - a) / (b - a), 0, 1)
    return x * x * (3 - 2 * x)


def mix(a, b, k):
    return np.asarray(a, float) * (1 - k) + np.asarray(b, float) * k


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


def noise1(x):
    xi = np.floor(x)
    f = x - xi
    f = f * f * (3 - 2 * f)
    return hash01(xi * 1.7 + 9.1) * (1 - f) + hash01((xi + 1) * 1.7 + 9.1) * f


def norm(v):
    return v / np.maximum(np.linalg.norm(v, axis=-1, keepdims=True), 1e-12)


# ---------------------------------------------------------------- the camera
def camera():
    y, p = math.radians(YAW), math.radians(PITCH)
    f = np.array([math.sin(y) * math.cos(p), math.sin(p), math.cos(y) * math.cos(p)])
    r = norm(np.cross(UP, f))
    return f, r, np.cross(f, r), (W / 2) / math.tan(math.radians(FOV / 2))


CF, CR, CU, FOC = camera()
FH, RH = norm(CF * (1, 0, 1)), CR           # level forward, level right: the valley is laid out along these
WIND = norm(-RH + 0.25 * FH)                # the breeze: to the left of the picture, a little away from us
MOON = norm(RH * math.sin(0.30) * math.cos(0.40) + UP * math.sin(0.40) + FH * math.cos(0.30) * math.cos(0.40))
MOONR = 0.021
LMOON = norm(RH * math.sin(1.05) * math.cos(0.50) + UP * math.sin(0.50) + FH * math.cos(1.05) * math.cos(0.50))   # its light rakes in from the right
LAUR = norm(FH * 0.80 + UP * 0.60)          # where the aurora's light comes from, more or less


def rays(ss=SS):
    ys, xs = np.mgrid[0:H * ss, 0:W * ss]
    D = CF + (((xs.ravel() + 0.5) / ss - W / 2) / FOC)[:, None] * CR - (((ys.ravel() + 0.5) / ss - H / 2) / FOC)[:, None] * CU
    return norm(D)


def project(p):
    v = np.atleast_2d(p) - EYE
    zc = v @ CF
    z = np.maximum(zc, 1e-3)
    return W / 2 + FOC * (v @ CR) / z, H / 2 - FOC * (v @ CU) / z, np.linalg.norm(v, axis=1), zc > 0.05


def place(u, v):
    """a spot u metres to the right of the eye and v metres out, on the snow"""
    p = EYE + RH * u + FH * v
    return np.array([p[0], float(height(p[0], p[2])), p[2]])


# ---------------------------------------------------------------- the land
_R = np.arange(0.0, 400.0, 0.25)
_KN = -np.cumsum(0.50 * smooth(3, 9, _R) * (1 - smooth(70, 190, _R))) * 0.25          # the hillside: its slope, added up


def height(x, z):
    """the snowfield: the brow of a hill he sits on, a wide valley far below it, hills rolling up beyond"""
    r = np.hypot(x * 0.75, z)
    h = np.interp(r, _R, _KN)
    h = h + smooth(150, 500, r) * (3.0 * np.sin(x / 190 + 0.8) * np.cos(z / 240 + 0.3) + 5.0 * (vnoise(x / 170 + 3, z / 170 + 7) - 0.5))
    h = h + smooth(450, 1100, r) * 34.0 * vnoise(x / 260 + 7.7, z / 260 + 1.2) ** 1.5
    h = h + smooth(700, 3000, r) * (25 + 210.0 * vnoise(x / 560 + 1.3, z / 560 + 4.1) ** 1.3)
    return h + 0.10 * np.exp(-(x * x + z * z) / 1.5)


def river(u, v):
    """a frozen river down the valley, by where it is from the eye: (how far from its middle, half its width)"""
    return u - (70.0 + 190.0 * np.sin(v / 330.0 + 0.3) + 55.0 * np.sin(v / 120.0 + 2.0)), 19.0 + 6.0 * np.sin(v / 90.0) + 0.022 * v


def drifts(x, z):
    """what the wind has carved, too small to hide anything: long ridges lying along the wind, ripples on them"""
    r = np.hypot(x, z)
    u, v = x * WIND[0] + z * WIND[2], -x * WIND[2] + z * WIND[0]
    big = 0.50 * (1 - np.abs(2 * vnoise(u / 16 + 5, v / 5.5) - 1)) ** 1.6 * smooth(7, 40, r)
    mid = 0.085 * (1 - np.abs(2 * vnoise(u / 2.6 + 1, v / 0.75 + 3) - 1)) ** 2 * smooth(0.9, 2.4, r)
    return big + mid + 0.018 * vnoise(u / 0.45, v / 0.22) + 0.04 * vnoise(x / 1.3 + 9, z / 1.3)


def march(O, D):
    """where every ray meets the snow"""
    T = np.full(len(D), INF)
    act = np.flatnonzero(D[:, 1] < 0.075)
    t, prev = np.full(len(act), 0.3), np.full(len(act), 0.3)
    for _ in range(700):
        if not len(act):
            break
        p = O + D[act] * t[:, None]
        hh = p[:, 1] - height(p[:, 0], p[:, 2])
        hit = hh < 0
        if hit.any():
            a, b, d = prev[hit], t[hit], D[act[hit]]
            for _ in range(10):
                m = (a + b) / 2
                q = O + d * m[:, None]
                under = q[:, 1] < height(q[:, 0], q[:, 2])
                a, b = np.where(under, a, m), np.where(under, m, b)
            T[act[hit]] = (a + b) / 2
        keep = ~hit & (t < 7000)
        prev = t[keep]
        t = prev + np.maximum(0.45 * hh[keep], 0.02 + 0.006 * prev)
        act = act[keep]
    return T


def hit_cone(O, D, a, r, h):
    """a cone, point up at a, round base of radius r, h below it"""
    k2 = (r / h) ** 2
    ox, oy, oz = O[0] - a[0], O[1] - a[1], O[2] - a[2]
    dx, dy, dz = D[:, 0], D[:, 1], D[:, 2]
    A, B, C = dx * dx + dz * dz - k2 * dy * dy, ox * dx + oz * dz - k2 * oy * dy, ox * ox + oz * oz - k2 * oy * oy
    A = np.where(np.abs(A) < 1e-9, 1e-9, A)
    disc = B * B - A * C
    sq = np.sqrt(np.maximum(disc, 0))
    t = np.full(len(D), INF)
    for s in (-1, 1):
        tt = (-B + s * sq) / A
        yy = oy + tt * dy
        t = np.minimum(t, np.where((disc > 0) & (tt > 1e-4) & (yy < 0) & (yy > -h), tt, INF))
    return t


def pines():
    """a line of pines along the valley, clumps beyond it, two near ones on the knoll's shoulder: (foot, height, radius)"""
    rng = np.random.default_rng(5)
    out = [(place(9.5, 23.0), 9.5, 2.5), (place(13.5, 29.0), 13.0, 3.2), (place(17.0, 25.0), 8.5, 2.2), (place(-34.0, 62.0), 15.0, 3.3),
           (place(30.0, 78.0), 16.0, 3.6), (place(38.0, 92.0), 13.0, 3.2), (place(-46.0, 120.0), 16.0, 3.6)]
    for u, v in ((-70, 215), (-52, 232), (-90, 250), (120, 240), (138, 262), (160, 228), (20, 290), (-190, 300), (230, 300)):   # stragglers below the hill
        out.append((place(u, v), rng.uniform(11, 16), rng.uniform(2.8, 3.6)))
    for u in np.arange(-330, 400, 7.0):                                                # the line
        if vnoise(u / 60.0 + 2.0, 0.5) < 0.30:
            continue
        for _ in range(int(rng.integers(1, 3))):
            v = 455 + 70 * math.sin(u / 140.0 + 1.0) + 30 * math.sin(u / 47.0) + rng.normal() * 12
            if abs(float(river(u, v)[0])) < 55:
                continue
            out.append((place(u + rng.normal() * 3, v), rng.uniform(10, 17), rng.uniform(2.6, 3.8)))
    for cu, cv, n, sp in ((-260, 560, 16, 40), (60, 600, 22, 55), (330, 640, 16, 40), (-120, 820, 20, 70), (260, 900, 26, 80), (-420, 980, 22, 70),
                          (40, 1150, 26, 110), (520, 1250, 24, 90), (-300, 1450, 24, 120), (200, 1700, 30, 160), (-700, 1500, 20, 100), (800, 1800, 24, 130)):
        for _ in range(n):
            out.append((place(cu + rng.normal() * sp, cv + rng.normal() * sp * 0.6), rng.uniform(11, 19), rng.uniform(2.8, 4.2)))
    return out


TIERS = 5


def cast_pines(G, D, ss):
    """the pines, each a stack of cones, tried only against the rays near it"""
    Ws, Hs = W * ss, H * ss
    T, N, MAT, AL = G["T"], G["N"], G["MAT"], G["AL"]
    idx = np.arange(Ws * Hs).reshape(Hs, Ws)
    for k, (c, h, r) in enumerate(pines()):
        px, py, d, ok = project(np.array([c + UP * h, c - UP * 1.0, c + RH * r, c - RH * r]))
        if not ok.all():
            continue
        x0, x1 = int(max(px[3] * ss - 2, 0)), int(min(px[2] * ss + 3, Ws))
        y0, y1 = int(max(py[0] * ss - 2, 0)), int(min(py[1] * ss + 3, Hs))
        if x0 >= x1 or y0 >= y1:
            continue
        ii = idx[y0:y1, x0:x1].ravel()
        d_ = D[ii]
        for i in range(TIERS):
            yb, ya = h * (0.10 + 0.17 * i), h * (0.42 + 0.145 * i)
            rr, hc = r * (1 - 0.17 * i), ya - yb
            apex = c + UP * ya
            t = hit_cone(EYE, d_, apex, rr, hc)
            m = t < T[ii]
            if not m.any():
                continue
            j = ii[m]
            P = EYE + d_[m] * t[m, None]
            v = P - apex
            rad = np.hypot(v[:, 0], v[:, 2]) + 1e-9
            T[j], MAT[j] = t[m], 7
            N[j] = norm(np.stack([v[:, 0] / rad, np.full(len(j), rr / hc), v[:, 2] / rad], 1))
            az, dn = np.arctan2(v[:, 0], v[:, 2]), -v[:, 1] / hc
            snowy = (dn > 0.60) & (vnoise(az * 3.0 + k * 3.1 + i, dn * 2.0 + k) > 0.38) | (dn < 0.12) & (i == TIERS - 1)   # snow lies along the boughs
            twig = 0.75 + 0.5 * hash01(np.floor(az * 9) + np.floor(dn * 7) * 13.0 + k)
            AL[j] = np.where(snowy[:, None], SNOW * (0.34 + 0.3 * smooth(0.6, 1.0, dn))[:, None], FIR * twig[:, None])
        trunk = c + UP * h * 0.06                                                      # a dark foot under the lowest boughs
        t = hit_cone(EYE, d_, c + UP * h * 0.3, r * 0.16, h * 0.34)
        m = t < T[ii]
        j = ii[m]
        T[j], MAT[j], AL[j] = t[m], 7, (0.03, 0.025, 0.02)
        N[j] = norm((EYE + d_[m] * t[m, None] - trunk) * (1, 0, 1))


# ---------------------------------------------------------------- the snowman: a distance field
def sd_ell(p, c, r):
    q = p - c
    k0, k1 = np.linalg.norm(q / r, axis=1), np.linalg.norm(q / (np.asarray(r) ** 2), axis=1)
    return k0 * (k0 - 1) / np.maximum(k1, 1e-9)


def sd_ball(p, c, r):
    return np.linalg.norm(p - c, axis=1) - r


def sd_cap(p, a, b, ra, rb=None):
    """a stick from a to b, perhaps thinner at b"""
    a, b = np.asarray(a, float), np.asarray(b, float)
    pa, ba = p - a, b - a
    h = np.clip((pa @ ba) / (ba @ ba), 0, 1)
    return np.linalg.norm(pa - ba * h[:, None], axis=1) - (ra + ((ra if rb is None else rb) - ra) * h)


def sd_ring(p, c, R, r, tall=1.0):
    q = p - c
    return np.hypot(np.hypot(q[:, 0], q[:, 2]) - R, q[:, 1] / tall) - r


def sd_ribbon(p, pts, wide, hh, r):
    """a flat band along a bent line: hh to each side of it along `wide`, r thick"""
    d = np.full(len(p), INF)
    n = len(pts) - 1
    for i in range(n):
        a, b = pts[i], pts[i + 1]
        pa, ba = p - a, b - a
        h = np.clip((pa @ ba) / (ba @ ba), 0, 1)
        q = pa - ba * h[:, None]
        s = q @ wide
        rest = np.linalg.norm(q - s[:, None] * wide, axis=1)
        taper = hh * (1.0 - 0.25 * (i + h) / n)
        d = np.minimum(d, np.hypot(np.maximum(np.abs(s) - taper, 0), rest) - r)
    return d


def smin(a, b, k):
    h = np.clip(0.5 + 0.5 * (b - a) / k, 0, 1)
    return b + (a - b) * h - k * h * (1 - h)


HEAD, CHEST, NECK = np.array([0.0, 1.45, -0.035]), np.array([0.0, 0.92, -0.01]), np.array([0.0, 1.215, -0.02])   # he leans back a little


class Man:
    """a sitting snowman: where he sits, how big he is, which way he looks; the colours of his wool; how his arm hangs"""

    def __init__(self, base, size, yaw, scarf, hat, cuff, kid=False, arm=0.0, tilt=0.0, rise=1.0, lean=0.0, toward=None):
        self.base, self.s, self.kid, self.arm = np.asarray(base, float), size, kid, arm
        self.rise, self.lean = rise, lean                                              # the little one: how far up out of the snow, how far over
        self.F = np.array([math.sin(yaw), 0, math.cos(yaw)])
        self.S = np.array([math.cos(yaw), 0, -math.sin(yaw)])
        self.scarf, self.hat, self.cuff = scarf, hat, cuff
        self.head = HEAD + (np.array([0.02, 0.03, -0.03]) if kid else 0) + np.array([0.0, 0.0, -tilt])
        self.hr = 0.32 if kid else 0.285                                               # the little one has a big head
        self.wl = np.array([WIND @ self.S, 0.0, WIND @ self.F])                        # the wind, as he feels it
        self.tail_t = 0.0
        to = norm(np.asarray(toward, float) - self.base) if toward is not None else self.S
        self.to = np.array([to @ self.S, 0.0, to @ self.F])                            # the way it leans, as it feels it

    def bound(self):
        """a ball he is wholly inside"""
        return self.base + UP * 0.9 * self.s, 1.55 * self.s

    def local(self, p):
        v = (p - self.base) / self.s
        return np.stack([v @ self.S, v[:, 1], v @ self.F], 1)

    def body(self, q):
        """from where he sits to his own body: sunk in the snow by what has not risen yet, tipped over by his lean"""
        if not self.kid:
            return q
        a = 0.26 * self.lean
        h = q @ self.to
        q = q + self.to * (h * (math.cos(a) - 1) - q[:, 1] * math.sin(a))[:, None]
        y = h * math.sin(a) + q[:, 1] * math.cos(a)
        return np.stack([q[:, 0], y + 2.15 * (1 - self.rise), q[:, 2]], 1)

    def world(self, q):
        return self.base + (self.S * q[0] + UP * q[1] + self.F * q[2]) * self.s

    def tail(self):
        """the long end of the scarf, out on the breeze: a wave runs down it"""
        wl, t = self.wl, self.tail_t
        side = np.array([-wl[2], 0, wl[0]])
        knot = NECK + wl * 0.27 + UP * 0.0
        u = np.linspace(0, 1, 11)
        L = 0.78 if not self.kid else 0.62
        y = -0.07 * u - 0.09 * u * u + 0.075 * u ** 0.7 * np.sin(2 * math.pi * (1.25 * u - 16 * t / LOOP) + (1.0 if self.kid else 0.0))
        z = 0.07 * u * np.sin(2 * math.pi * (0.8 * u - 16 * t / LOOP) + 1.3)
        return knot, knot + wl * (L * u)[:, None] + UP * y[:, None] + side * z[:, None]

    def parts(self, q0):
        """distances to his parts, in his own metres: snow, scarf, hat, cuff and bobble, carrot, twigs.
        (The long end of the scarf and the arm that moves are cast apart: see Loose)"""
        q = self.body(q0)
        hd, hr = self.head, self.hr
        snow = sd_ell(q, (0, 0.24, 0), (0.64, 0.50, 0.62))
        snow = smin(snow, sd_ball(q, CHEST, 0.41), 0.07)
        snow = smin(snow, sd_ball(q, hd, hr), 0.05)
        snow = smin(snow, sd_ell(q, (0, 0.02, 0.03), (0.78, 0.11, 0.76)), 0.14)          # the snow he has sunk into, heaped round him
        snow = snow + 0.010 * np.sin(q[:, 0] * 23 + 1) * np.sin(q[:, 1] * 19 + 2) * np.sin(q[:, 2] * 21)
        wl = self.wl
        knot = NECK + wl * 0.27
        scarf = sd_ring(q, NECK, 0.285, 0.070, 1.25)
        scarf = np.minimum(scarf, sd_ball(q, knot, 0.085))
        drop = np.array([knot, knot + wl * 0.05 - UP * 0.17, knot + wl * 0.09 - UP * 0.34])             # and the short end hangs
        scarf = np.minimum(scarf, sd_ribbon(q, drop, norm(wl + np.array([-wl[2], 0, wl[0]]) * 0.5), 0.070, 0.020))
        hc = hd + UP * 0.075
        hat = np.maximum(sd_ell(q, hc + UP * 0.02, (hr + 0.022, hr + 0.035, hr + 0.022)), hc[1] - q[:, 1])
        cuff = sd_ring(q, hc + UP * 0.035, hr - 0.005, 0.052, 1.15)
        cuff = np.minimum(cuff, sd_ball(q, hd + UP * (hr + 0.135), 0.092 if not self.kid else 0.105))
        nose = sd_cap(q, hd + np.array([0, -0.01, hr - 0.04]), hd + np.array([0, -0.02, hr + (0.31 if not self.kid else 0.22)]), 0.052, 0.008)
        tw = np.full(len(q), INF)
        for sx in (-1, 1) if self.kid else (-1,):                                      # (his other arm moves: it is cast apart)
            a = np.array([0.33 * sx, 1.04, 0.04])
            b = np.array([0.84, 1.16, 0.26]) if sx > 0 else np.array([-0.95, 1.50, -0.10])
            if self.kid:
                b = a + (b - a) * 0.8 + UP * 0.08
            e = norm(b - a)
            tw = np.minimum(tw, sd_cap(q, a, b, 0.024, 0.016))
            j = a + (b - a) * 0.74
            for off in (np.array([0.0, 0.17, 0.02]), np.array([0.0, -0.10, 0.13])):
                tw = np.minimum(tw, sd_cap(q, j, j + e * 0.13 + off * (1, 1, 1), 0.015, 0.009))
        if not self.kid:
            return snow, scarf, hat, cuff, nose, tw
        up = -q0[:, 1]                                                                 # the little one: nothing of it below the snow,
        snow, scarf, hat, cuff, nose, tw = (np.maximum(d, up) for d in (snow, scarf, hat, cuff, nose, tw))
        mound = sd_ell(q0, (0, 0.0, 0.03), mix((0.56, 0.40, 0.54), (0.74, 0.12, 0.72), self.rise))  # and the heap it comes up out of
        return smin(snow, mound, 0.10), scarf, hat, cuff, nose, tw

    def dist(self, p):
        return np.minimum.reduce(self.parts(self.local(p))) * self.s

    def wool(self, q):
        """the scarf's colour: stripes, and the rib of the knitting"""
        v = q - NECK
        rad = np.hypot(v[:, 0], v[:, 2])
        knot = NECK + self.wl * 0.27
        along = np.where(rad < 0.40, np.arctan2(v[:, 2], v[:, 0]) * 0.285, (q - knot) @ self.wl + 0.03)
        along = np.where((rad < 0.42) & (q[:, 1] < knot[1] - 0.10), q[:, 1], along)
        stripe = frac(along / 0.15) < np.where(rad < 0.40, 0.36, 0.24)
        fringe = (rad > 0.40) & (((q - knot) @ self.wl) > (0.56 if self.kid else 0.71))
        rib = 0.80 + 0.20 * (frac(q[:, 1] / 0.034 + along / 0.5) < 0.55)
        return np.where((stripe | fringe)[:, None], CREAM, self.scarf) * rib[:, None]

    def paint(self, p):
        """the colour of each point on him"""
        q0 = self.local(p)
        ds = np.stack(self.parts(q0), 1)
        q = self.body(q0)
        k = ds.argmin(1)
        A = np.tile(SNOW * 1.02, (len(p), 1))
        A *= (0.93 + 0.10 * vnoise(q0[:, 0] * 14 + q0[:, 2] * 9, q0[:, 1] * 14))[:, None]
        m = k == 1
        A[m] = self.wool(q)[m]
        m = k == 2
        a = np.arctan2(q[:, 2] - self.head[2], q[:, 0] - self.head[0])
        A[m] = (self.hat * (0.78 + 0.22 * (frac(a / 0.20) < 0.5))[:, None])[m]
        m = k == 3
        A[m] = (self.cuff * (0.80 + 0.20 * (frac(a / 0.11) < 0.5))[:, None])[m]
        A[k == 4] = CARROT
        A[k == 5] = TWIG
        return A, np.where(k == 5, 8, k + 2)                                           # 2 snow, 3 scarf, 4 hat, 5 cuff, 6 carrot, 8 twig (7 is a pine)


SHOULDER, HAND = np.array([0.33, 1.04, 0.04]), np.array([1.03, 1.20, 0.34])


class Loose:
    """what moves on a snowman every frame, cast apart from him in its own small window: the long end of his scarf
    on the breeze, or the arm that comes down round the little one"""

    def __init__(self, man, what, to=None):
        self.man, self.what = man, what
        if what == "tail":
            self.knot, self.pts = man.tail()
            self.c, self.r = man.world(self.pts.mean(0)) if not man.kid else man.base + UP * 0.5 * man.s, (0.62 if not man.kid else 1.5) * man.s
        else:
            k = man.arm
            k = k * k * (3 - 2 * k)
            hand = mix(HAND, to, k)                                                              # a twig with a bend in it: out from his shoulder,
            elbow = mix(mix(SHOULDER, HAND, 0.50), np.array([0.74, 1.03, -0.10]), k)            # then down, to rest on a small woolly hat
            ctl = 2 * elbow - 0.5 * (SHOULDER + hand)
            u = np.linspace(0, 1, 9)[:, None]
            self.pts = (1 - u) ** 2 * SHOULDER + 2 * u * (1 - u) * ctl + u * u * hand
            e = norm(self.pts[-1] - self.pts[-2])
            j = self.pts[-2]
            self.twigs = [(j, j + e * 0.14 + mix(np.array([0.0, 0.17, 0.02]), np.array([0.06, -0.02, 0.12]), k)),   # and its fingers settle
                          (j, j + e * 0.14 + mix(np.array([0.0, -0.10, 0.13]), np.array([-0.07, -0.06, 0.08]), k))]
            self.c, self.r = man.world(self.pts.mean(0)), 0.62 * man.s

    def bound(self):
        return self.c, self.r

    def dist(self, p):
        m = self.man
        q0 = m.local(p)
        q = m.body(q0)
        if self.what == "tail":
            d = sd_ribbon(q, self.pts, UP, 0.078, 0.020)
            return (np.maximum(d, -q0[:, 1]) if m.kid else d) * m.s
        d = np.full(len(p), INF)
        for i in range(len(self.pts) - 1):
            d = np.minimum(d, sd_cap(q, self.pts[i], self.pts[i + 1], 0.027 - 0.0013 * i, 0.027 - 0.0013 * (i + 1)))
        for a, b in self.twigs:
            d = np.minimum(d, sd_cap(q, a, b, 0.015, 0.009))
        return d * m.s

    def paint(self, p):
        if self.what == "tail":
            return self.man.wool(self.man.body(self.man.local(p))), np.full(len(p), 3)
        return np.tile(TWIG, (len(p), 1)), np.full(len(p), 8)


def trace(men, O, D, T0):
    """walk each ray up to the snowmen: step by the distance to the nearest of them until it touches"""
    T = np.full(len(D), INF)
    if not men:
        return T
    lo, hi = np.full(len(D), INF), np.zeros(len(D))
    for m in men:                                                                      # only rays that come near one of them
        c, rad = m.bound()
        oc = c - O
        b = D @ oc
        near = (oc @ oc - b * b) < rad * rad
        lo, hi = np.where(near, np.minimum(lo, b - rad), lo), np.where(near, np.maximum(hi, b + rad), hi)
    act = np.flatnonzero(hi > 0)
    t = np.maximum(lo[act], 0.05)
    for _ in range(140):
        if not len(act):
            break
        p = O + D[act] * t[:, None]
        d = np.minimum.reduce([m.dist(p) for m in men])
        done = d < 0.0015
        T[act[done]] = t[done]
        t = t + d * 0.85
        keep = ~done & (t < hi[act]) & (t < T0[act])
        act, t = act[keep], t[keep]
    return T


def soft_shadow(men, P, L, reach=4.0, k=9.0):
    """how much of a light gets past the snowmen to each point"""
    sh, t = np.ones(len(P)), np.full(len(P), 0.03)
    for _ in range(36):
        d = np.minimum.reduce([m.dist(P + L * t[:, None]) for m in men])
        sh = np.minimum(sh, np.clip(k * d / t, 0, 1))
        t = t + np.clip(d, 0.02, 0.35)
        if (t > reach).all():
            break
    return sh


def nearness(men, P, N):
    """soft dark where things touch: step out along the normal and see how soon something is near"""
    occ = np.zeros(len(P))
    for i, h in enumerate((0.03, 0.08, 0.16, 0.30, 0.50)):
        d = np.minimum.reduce([m.dist(P + N * h) for m in men])
        occ += np.clip(h - d, 0, h) / h * 0.5 ** i
    return np.clip(1 - 1.0 * occ, 0, 1)


# ---------------------------------------------------------------- the story
STILLS = (("1-alone", 0.0), ("2-glow", 5.6), ("3-aurora", 11.0), ("4-peak", 17.6), ("5-together", 24.0))


def story(t):
    """what the night is doing at second t. Every time in here is a note of the tune"""
    s = lambda a, b: float(smooth(a, b, t))
    hit = lambda a, k=0.8: (1 - math.exp(-(t - a) / 0.10)) * math.exp(-(t - a) / k) if t > a else 0.0     # a flare, on the note
    note = sum(math.exp(-(t - n[0]) / 0.30) for n in music.MELODY if 0 <= t - n[0] < 2.5)                 # every note: a shimmer
    top = 1 + 0.45 * s(music.T_PEAK, music.T_PEAK + 0.9) + 0.35 * hit(music.T_PEAK, 1.1)
    dim = lambda z: (1 - 0.35 * (1 - math.exp(-(t - z) / 0.12)) if t > z else 1.0) * (1 - s(z, z + 1.7))         # and out: a drop on the note, then away
    waves = [(s(a, a + 1.7) + (0.55 if i else 1.0) * hit(a)) * dim(z) * top * (1 + 0.10 * note) for i, (a, z) in enumerate(zip(music.T_WAVE, music.T_OUT))]
    rise = sum(0.25 * s(a, a + 0.40) for a in music.T_RISE) * (1 - s(music.T_LAST + 1.25, LOOP - 0.45))
    return dict(glow=(s(music.T_GLOW, music.T_GLOW + 1.6) + 0.5 * hit(music.T_GLOW, 1.0)) * (1 - s(music.T_OUT[1], music.T_OUT[0] + 1.6)),
                waves=waves, rose=s(music.T_KID - 1.2, music.T_KID + 2.5), rise=round(rise, 3),
                lean=round(s(music.T_KID + 0.1, music.T_KID + 1.3) * (1 - s(music.T_LAST + 0.7, music.T_LAST + 1.5)), 3),
                arm=round(s(music.T_ARM, music.T_ARM + 1.8) * (1 - s(music.T_LAST + 0.2, music.T_LAST + 1.2)), 3))


def big_one(arm=0.0):
    return Man((0, 0.02, 0), 1.0, math.radians(YAW + 44), RED, RED * 0.92, CREAM, arm=arm)


BESIDE = np.array([0.86, 0.0, 0.34])       # where the little one sits, as the big one feels it: at his side, a little ahead


def little_one(rise, lean):
    b = big_one().world(BESIDE)
    b[1] = float(height(b[0], b[2])) + 0.01
    return Man(b, 0.40, math.radians(YAW + 30), MUSTARD, BLUE, CREAM, kid=True, tilt=0.03, rise=rise, lean=lean, toward=(0.15, b[1], 0.1))


def loose(t, s):
    """what has to be cast again this frame: two scarf ends, one arm"""
    big, kid = big_one(s["arm"]), little_one(s["rise"], s["lean"])
    big.tail_t, kid.tail_t = t, t + 0.4
    out = [Loose(big, "tail"), Loose(big, "arm", BESIDE + np.array([-0.15, 0.76, -0.17]))]
    return out + ([Loose(kid, "tail")] if s["rise"] > 0.3 else [])


# ---------------------------------------------------------------- the northern lights
# each curtain stands on a line across the land: a point on it (metres right of the eye, metres out), the way the line runs,
# how far it swings from side to side and over what length, a phase, how tall its rays grow, its strength
CURTAINS = [(0.0, 1600.0, 0.07, 160.0, 230.0, 2.9, 70.0, 1.30),                        # the first: a low arc, far off
            (0.0, 640.0, -0.16, 120.0, 105.0, 2.1, 65.0, 0.90),                        # a band across the middle of the sky
            (0.0, 950.0, 0.12, 110.0, 150.0, 4.3, 70.0, 0.90),                         # one behind it, slanting the other way
            (0.0, 430.0, 0.30, 85.0, 90.0, 0.9, 75.0, 0.80),                           # nearer, higher
            (0.0, 310.0, -0.34, 65.0, 75.0, 3.0, 80.0, 3.60),                          # nearer still
            (0.0, 225.0, 0.25, 50.0, 60.0, 5.2, 90.0, 4.20)]                           # and almost overhead: only its hem and rays come into the picture
A0, A1 = 95.0, 380.0                       # the sheets hang between these heights
NS, ASUB = 26, 2                           # samples where a ray passes a sheet; the sky is worked out on every second row of dots
OCT = (3.5, 9.0, 24.0, 64.0)               # the rays in a curtain come in bundles of these widths, metres
DRIFT = (1.1, 1.9, 3.2, 5.0)               # and each size of bundle drifts along the curtain at its own speed, metres a second
GAIN = 0.046
_SKY = {}


def sheets():
    """the part of the northern lights that never changes, worked out once: for every sky ray and every curtain, the
    stretch of the ray that can lie inside the sheet (the sheet swings only so far from its line), and the samples on it"""
    if _SKY:
        return _SKY
    ny = (H + ASUB - 1) // ASUB
    ys, xs = np.mgrid[0:ny, 0:W]
    ys = ys * ASUB + (ASUB - 1) / 2
    D = norm(CF + (((xs.ravel() + 0.5) - W / 2) / FOC)[:, None] * CR - (((ys.ravel() + 0.5) - H / 2) / FOC)[:, None] * CU)
    m = np.flatnonzero(D[:, 1] > 0.012)
    d = D[m]
    X, Z, sy = d @ RH / d[:, 1], d @ FH / d[:, 1], d[:, 1]
    hyp = np.hypot(X, Z)
    jit = hash01(np.arange(len(d)) * 0.37)[:, None]
    cur = []
    for px, pz, th, sw, ln, ph, tall, gain in CURTAINS:
        Ua, Va = X * math.cos(th) + Z * math.sin(th), -X * math.sin(th) + Z * math.cos(th)
        u0, v0 = px * math.cos(th) + pz * math.sin(th), -px * math.sin(th) + pz * math.cos(th)
        reach = 1.14 * sw + 3.0 * (3.5 + 0.008 * A1 * hyp)                             # no further from its line than this
        va = np.where(np.abs(Va) < 1e-6, 1e-6, Va)
        lo, hi = np.clip(np.minimum((v0 - reach) / va, (v0 + reach) / va), A0, A1), np.clip(np.maximum((v0 - reach) / va, (v0 + reach) / va), A0, A1)
        i = np.flatnonzero(hi > lo + 1e-3)
        da = ((hi - lo) / NS)[i, None]
        a = lo[i, None] + (np.arange(NS)[None, :] + jit[i]) * da
        far = a * hyp[i, None]
        wide = 3.5 + 0.008 * far
        w = np.maximum(wide, 0.9 * np.abs(Va[i, None]) * da)                           # a sheet is never thinner than the step across it
        fine = np.maximum(0.013 * far, 1.6 * np.abs(Ua[i, None]) * da)                 # nor its rays finer than can be seen from here
        wo = [(smooth(0.6, 1.5, lam / fine) * g).astype(np.float32) for lam, g in zip(OCT, (1.0, 0.8, 0.45, 0.22))]
        cur.append(dict(i=i, a=a, u=a * Ua[i, None] - u0, v=a * Va[i, None] - v0, w=w.astype(np.float32),
                        k=(wide / w * da / sy[i, None] * smooth(0.012, 0.06, sy)[i, None]).astype(np.float32), wo=wo, ws=sum(wo)))
    _SKY.update(m=m, ny=ny, cur=cur, sy=sy, X=X)
    return _SKY


def aurora(t, waves, glow, rose=0.0):
    """the northern lights as a picture of the sky, H x W. For each ray and each curtain: walk the stretch where the ray
    passes the sheet and add up the light. Nothing here has to come round again: when the film loops the sky is dark"""
    S = sheets()
    acc = np.zeros((len(S["m"]), 3))
    top = mix(VIOLET, ROSE, rose * 0.75)
    for ci, ((px, pz, th, sw, ln, ph, tall, gain), c) in enumerate(zip(CURTAINS, S["cur"])):
        amp = waves[ci] * gain
        if amp < 0.004:
            continue
        a, u, v = c["a"], c["u"], c["v"]
        way = 1 if ci % 2 else -1
        a1 = u / ln + ph + way * 0.045 * t + 0.35 * math.sin(0.21 * t + ci)            # the folds travel slowly along the curtain
        a2 = u / (ln * 0.37) + ph * 2.3 - way * 0.11 * t
        line, slope = sw * np.sin(a1) + 0.14 * sw * np.sin(a2), sw / ln * np.cos(a1) + 0.14 * sw / (ln * 0.37) * np.cos(a2)
        dz = (v - line) / np.sqrt(1 + slope * slope)                                   # distance to the sheet, squarely
        dens = np.exp(-(dz / c["w"]) ** 2) * c["k"]
        s_ = u + 0.8 * line                                                            # a place along the curtain
        ray = 0.0
        for oi, lam in enumerate(OCT):                                                 # fine rays near, only the broad ones far off
            if c["wo"][oi].max() > 0.01:
                ray = ray + c["wo"][oi] * noise1((s_ + way * DRIFT[oi] * t * (1 if oi % 2 else -1)) / lam + ph * 9 + ci * 3.7 + oi)
        ws = c["ws"]
        ray = (ray / np.maximum(ws, 1e-6)) * smooth(0, 0.3, ws) + 0.5 * (1 - smooth(0, 0.3, ws))
        ray = smooth(0.12, 0.90, ray) ** 1.2
        patch = smooth(0.34, 0.80, noise1((s_ - way * 9.0 * t) / 380.0 + ph * 3 + 0.31 * ci))               # bright stretches and dim ones, passing
        hb = 106.0 + 14.0 * np.sin(s_ / 170.0 + ph + 0.05 * t) + 8.0 * np.sin(s_ / 53.0 + 2.0 * ph - 0.09 * t)   # the hem
        up = a - hb
        vert = smooth(-7.0, 14.0, up) * np.exp(-np.maximum(up, 0) / (tall * (0.35 + 0.9 * ray))) * smooth(A1, A1 - 110.0, a)
        high = smooth(55, 190, up)
        wgt = GAIN * dens * (0.06 + 0.94 * ray) * (0.12 + 0.88 * patch) * vert
        hw = wgt * (1 + (1.5 + rose) * high)
        lowk = smooth(20, 100, up) * 0.8
        g1, g2, g3 = (hw * (1 - 0.95 * high) * (1 - lowk)).sum(1), (hw * (1 - 0.95 * high) * lowk).sum(1), (hw * 0.95 * high).sum(1)
        g4 = (wgt * np.exp(-(up / 6.0) ** 2) * (0.25 + 0.9 * rose) * patch).sum(1)     # a pink fringe along the hem
        soft = amp / np.sqrt(1 + ((g1 + g2 + g3) / 1.25) ** 2)                         # where a fold lies along the line of sight it would blaze: hold it
        acc[c["i"]] += (g1[:, None] * GREEN + g2[:, None] * TEAL + g3[:, None] * top + g4[:, None] * PINK) * soft[:, None]
    acc += GREEN * (glow * 0.30 * np.exp(-S["sy"] / 0.085) * (0.6 + 0.4 * noise1(S["X"] * 0.5 + 3.0 + 0.02 * t)))[:, None]   # the first glow, low down
    half = np.zeros((S["ny"] * W, 3))
    half[S["m"]] = acc
    half = half.reshape(S["ny"], W, 3)
    f = np.clip((np.arange(H) - (ASUB - 1) / 2) / ASUB, 0, S["ny"] - 1)                # and back to every row
    i0 = np.minimum(f.astype(int), S["ny"] - 2)
    k = (f - i0)[:, None, None]
    return half[i0] * (1 - k) + half[i0 + 1] * k


# ---------------------------------------------------------------- the sky
def ridge(az):
    return (0.030 + 0.040 * (1 - np.abs(np.sin(az * 2.3 + 0.7))) ** 1.4 + 0.020 * (1 - np.abs(np.sin(az * 5.3 + 2.0))) + 0.005 * np.sin(az * 23.0 + 1.0)
            + 0.003 * np.sin(az * 61.0))


def sky(D):
    """the night by direction: deep blue, paler low down, a thin moon, far mountains. (colour, how much of it is open sky)"""
    el = np.arcsin(np.clip(D[:, 1], -1, 1))
    az = np.arctan2(D @ RH, D @ FH)
    c = mix(np.array([0.040, 0.066, 0.150]), np.array([0.008, 0.014, 0.050]), np.clip(el / 0.55, 0, 1)[:, None] ** 0.55)
    ang = np.arccos(np.clip(D @ MOON, -1, 1))
    c += np.exp(-ang / 0.05)[:, None] * np.array([0.30, 0.34, 0.44]) * 0.5 + np.exp(-ang / 0.22)[:, None] * np.array([0.06, 0.08, 0.13]) * 0.6
    bite = norm(MOON + RH * 0.011 + UP * 0.005)                                        # the dark of the moon covers most of it
    disk = smooth(MOONR * 1.06, MOONR * 0.90, ang)
    cres = disk * smooth(MOONR * 0.98, MOONR * 1.12, np.arccos(np.clip(D @ bite, -1, 1)))
    c = c * (1 - disk[:, None]) + disk[:, None] * np.array([0.022, 0.032, 0.070]) + cres[:, None] * np.array([1.7, 1.6, 1.35])
    op = np.ones(len(D))
    r1 = ridge(az)
    m = el < r1
    az2 = az + (r1 - el) * 0.9
    lit = smooth(-0.006, 0.006, ridge(az2 + 0.012) - ridge(az2 - 0.012)) * 0.6 + 0.4 * vnoise(az2 * 55, el * 90)
    lit = lit * (0.35 + 0.65 * smooth(r1 - 0.045, r1, el))                             # the tops catch the moon
    rock = mix(np.array([0.026, 0.040, 0.092]), np.array([0.120, 0.160, 0.290]), lit[:, None])
    rock = mix(rock, np.array([0.036, 0.058, 0.125]), smooth(r1 - 0.012, r1 - 0.05, el)[:, None])
    c[m], op[m] = rock[m], 0.0
    return c, op


def stars(n=330):
    rng = np.random.default_rng(12)
    x, y = rng.uniform(0, W, n), rng.uniform(0, H * 0.60, n)
    b = 0.07 + 0.93 * rng.random(n) ** 5.0
    tint = np.stack([0.85 + 0.15 * rng.random(n), 0.88 + 0.08 * rng.random(n), 0.85 + 0.15 * rng.random(n)], 1)
    return x.astype(int), y.astype(int), b, tint, rng.uniform(0.6, 2.4, n), rng.uniform(0, 6.3, n)


# ---------------------------------------------------------------- one cast of the rays, kept
BAKEV = 2


def cached(name, key, make):
    path = os.path.join(tempfile.gettempdir(), f"snowman-{name}-{hashlib.md5(pickle.dumps(key)).hexdigest()[:12]}.pkl")
    if os.path.exists(path):
        return pickle.load(open(path, "rb"))
    v = make()
    pickle.dump(v, open(path, "wb"), protocol=4)
    return v


def src():
    return hashlib.md5(open(os.path.abspath(__file__), "rb").read().split(b"# ---------------------------------------------------------------- the story")[0]).hexdigest()


class Land:
    """the still part: for every ray, how far the snow or a pine is, its normal, its colour"""

    def __init__(self):
        self.D = rays()
        g = cached("land", (BAKEV, src(), W, H, SS, EYE, YAW, PITCH, FOV), self.make)
        self.__dict__.update(g)

    def make(self):
        D = self.D
        T = march(EYE, D)
        P = EYE + D * np.minimum(T, 9000.0)[:, None]
        e = np.clip(0.0015 * T, 0.03, 12.0)
        full = lambda x, z: height(x, z) + drifts(x, z)
        hx = full(P[:, 0] + e, P[:, 2]) - full(P[:, 0] - e, P[:, 2])
        hz = full(P[:, 0], P[:, 2] + e) - full(P[:, 0], P[:, 2] - e)
        N = norm(np.stack([-hx, 2 * e, -hz], 1))
        MAT = np.where(T < INF, 1, 0)
        AL = np.tile(SNOW, (len(D), 1)) * (0.93 + 0.09 * vnoise(P[:, 0] * 0.9, P[:, 2] * 0.9))[:, None]
        uu, vv = (P - EYE) @ RH, (P - EYE) @ FH
        du, hw = river(uu, vv)
        ice = (T < INF) & (vv > 230) & (vv < 2100) & (np.abs(du) < hw) & (np.hypot(P[:, 0] * 0.75, P[:, 2]) > 205)
        MAT = np.where(ice, 9, MAT)
        N[ice] = UP
        bank = (T < INF) & ~ice & (np.abs(du) < hw * 1.5) & (vv > 230) & (vv < 2100)
        AL[bank] *= 0.80
        G = dict(T=T, N=N, MAT=MAT, AL=AL)
        cast_pines(G, D, SS)
        return {k: (v.astype(np.float32) if v.dtype == np.float64 else v) for k, v in G.items()}



def lay(G, D, men, new, reach):
    """lay one more snowman over what is there: a new depth, normal and colour where he is, and round him the shade
    he throws from the moon and from the northern lights"""
    T, N, MAT, AL, AO, SM, SA = (G[k].copy() for k in ("T", "N", "MAT", "AL", "AO", "SM", "SA"))
    Ts = trace([new], EYE, D, T)
    h = np.flatnonzero(Ts < T)
    P = EYE + D[h] * Ts[h, None]
    e = 0.004
    n = np.zeros((len(h), 3))
    for k in ((1, -1, -1), (-1, -1, 1), (-1, 1, -1), (1, 1, 1)):
        k = np.array(k, float)
        n += k * new.dist(P + k * e)[:, None]
    T[h], N[h] = Ts[h], norm(n)
    AL[h], MAT[h] = new.paint(P)
    AO[h], SM[h], SA[h] = 1, 1, 1
    c = new.bound()[0]
    Pall = EYE + D * np.minimum(T, 9000.0)[:, None].astype(float)
    close = np.flatnonzero((T < 14.0) & (np.linalg.norm(Pall - c, axis=1) < reach))
    mine = np.zeros(len(D), bool)
    mine[h] = True
    for who, sel in (([new], close[~mine[close]]), (men, h)):                          # what he does to the rest; what all of them do to him
        if not len(sel):
            continue
        Ps, Ns = Pall[sel] + N[sel] * 0.01, N[sel].astype(float)
        AO[sel] *= nearness(who, Ps, Ns)
        SM[sel] *= soft_shadow(who, Ps, LMOON, k=10.0)
        SA[sel] *= 0.35 + 0.65 * soft_shadow(who, Ps, LAUR, k=2.5)                     # the aurora is wide: its shadows are soft and never black
    return dict(T=T, N=N, MAT=MAT, AL=AL, AO=AO, SM=SM, SA=SA)


_MEN = {}


def people(L, t):
    """the snowmen at second t laid over the land. The big one never moves and is cast once; the little one is cast
    again while it rises and leans (and kept when it is all the way down or up); scarf ends and the arm every frame"""
    s = story(t)
    big, kid = big_one(), little_one(s["rise"], s["lean"])
    key = (BAKEV, src(), W, H, SS, EYE, YAW, PITCH, FOV)

    def first():
        G = dict(T=L.T, N=L.N, MAT=L.MAT, AL=L.AL)
        G.update(AO=np.ones(len(L.D), np.float32), SM=np.ones(len(L.D), np.float32), SA=np.ones(len(L.D), np.float32))
        return lay(G, L.D, [big], big, 6.0)

    if "big" not in _MEN:
        _MEN["big"] = cached("big", key, first)
    still = (s["rise"], s["lean"]) in ((0.0, 0.0), (1.0, 1.0))
    if still and (s["rise"], "kid") in _MEN:
        G = _MEN[s["rise"], "kid"]
    else:
        make = lambda: lay(_MEN["big"], L.D, [big, kid], kid, 1.9)
        G = cached("kid", key + (s["rise"], s["lean"], BESIDE), make) if still else make()
        if still:
            _MEN[s["rise"], "kid"] = G
    T, N, MAT, AL, AO, SM, SA = (G[k].copy() for k in ("T", "N", "MAT", "AL", "AO", "SM", "SA"))
    for o in loose(t, s):
        Ts = trace([o], EYE, L.D, T)
        h = np.flatnonzero(Ts < T)
        if not len(h):
            continue
        P = EYE + L.D[h] * Ts[h, None]
        n = np.zeros((len(h), 3))
        for k in ((1, -1, -1), (-1, -1, 1), (-1, 1, -1), (1, 1, 1)):
            k = np.array(k, float)
            n += k * o.dist(P + k * 0.004)[:, None]
        T[h], N[h] = Ts[h], norm(n)
        AL[h], MAT[h] = o.paint(P)
        AO[h], SM[h], SA[h] = 0.9, 1, 1
    return dict(T=T, N=N, MAT=MAT, AL=AL, AO=AO, SM=SM, SA=SA), s


# ---------------------------------------------------------------- light
def down(a, ss=SS):
    """rays back to dots: the mean of each dot's rays"""
    return a.reshape(H, ss, W, ss, -1).mean((1, 3))


def blur1(a, r):
    k = np.exp(-(np.arange(-3 * r, 3 * r + 1) / r) ** 2 / 2)
    return np.stack([np.convolve(np.pad(a[:, c], 3 * r, mode="edge"), k / k.sum(), "valid") for c in range(a.shape[1])], 1)


def village(L):
    """a few warm windows very far away: the lowest place in the valley the eye can see, a little right of the middle"""
    def make():
        T = L.T.reshape(H * SS, W * SS)
        ys, xs = np.mgrid[0:H * SS, 0:W * SS]
        P = EYE + L.D.reshape(H * SS, W * SS, 3) * np.minimum(T, 9000)[..., None]
        ok = (T > 1150) & (T < 2100) & (L.MAT.reshape(T.shape) == 1) & (xs > W * SS * 0.50) & (xs < W * SS * 0.93)
        rng = np.random.default_rng(4)
        j = np.flatnonzero(ok.ravel())
        if not len(j):
            return np.zeros((0, 3)), np.zeros(0)
        c = P.reshape(-1, 3)[j[np.argmin(np.abs(xs.ravel()[j] - W * SS * 0.74) + 3.0 * np.abs(T.ravel()[j] - 1500) / 30)]]
        pts = c + np.stack([rng.normal(0, 85, 17), np.zeros(17), rng.normal(0, 120, 17)], 1)
        pts = np.vstack([pts, c + np.stack([rng.normal(-520, 40, 3), np.zeros(3), rng.normal(180, 50, 3)], 1)])     # and a farm off to the side
        pts[:, 1] = height(pts[:, 0], pts[:, 2]) + 4.0
        return pts, 0.45 + 0.55 * rng.random(len(pts))

    return cached("village", (BAKEV, src(), W, H, SS), make)


INFO = {}


def scene(t, seed=0):
    """the picture at second t: W x H dots, 0..255"""
    L = stage()
    G, s = people(L, t)
    D = L.D
    T, N, MAT, AL = G["T"].astype(float), G["N"].astype(float), G["MAT"], G["AL"].astype(float)
    # the northern lights first: they are a picture in the sky, and the lamp everything else is lit by
    AUR = aurora(t, s["waves"], s["glow"], s["rose"])
    skyrows = int(H * 0.56)
    flat = AUR[:skyrows].reshape(-1, 3)
    E = flat.mean(0) * 1.35                                                             # what the whole sky sends down
    cols = blur1(AUR[:skyrows].mean(0) * 2.0, 9 * K)                                   # and what stands over each part of the land
    low = blur1(AUR[int(H * 0.30):skyrows].mean(0) * 2.0, 5 * K)
    xi = np.clip((np.arange(H * SS * W * SS) % (W * SS)) // SS, 0, W - 1)
    yi = np.arange(H * SS * W * SS) // (W * SS) // SS
    C, OPEN = sky(D)
    C += (1 - OPEN)[:, None] * (MAT == 0)[:, None] * (E * 0.10 + low[xi] * 0.12)       # the mountains catch a little of it
    V = -D
    g = MAT > 0
    n, al, v = N[g], AL[g], V[g]
    mat, xg = MAT[g], xi[g]
    ao, sm, sa = G["AO"][g].astype(float), G["SM"][g].astype(float), G["SA"][g].astype(float)
    ndm = n @ LMOON
    land, pine, ice = mat == 1, mat == 7, mat == 9
    body = ~(land | pine | ice)
    amb = np.array([0.036, 0.056, 0.120]) * (0.55 + 0.45 * n[:, 1:2]) * ao[:, None]
    lit = amb + MOONC * (np.clip(ndm, 0, 1) * sm * 0.80 * (1 + 1.1 * smooth(500, 2600, T[g])))[:, None]    # the far hills stand in clearer air than the eye expects
    wrap = np.clip((n @ LAUR + 0.55) / 1.55, 0, 1)
    lit += E * (wrap * sa * (0.45 + 0.55 * ao))[:, None]
    nv = np.clip((n * v).sum(1), 0, 1)
    graze = (1 - nv) ** 3                                                              # far snow, seen along its face, mirrors the sky a little
    lit += (cols[xg] * 0.45 + low[xg] * 0.75) * (land * graze * smooth(15, 400, T[g]) * 0.9)[:, None]
    lit += low[xg] * (land * np.clip(n @ LAUR, 0, 1) ** 2 * sa * 0.30)[:, None]
    rim = (1 - nv) ** 2.5 * np.clip(n @ LAUR + 0.35, 0, 1) * body                      # he sits against the light: it runs round his edges
    lit += (E * 1.5 + MOONC * 0.12) * (rim * sa)[:, None]
    back = np.clip(n @ norm(-FH + 0.5 * UP + 0.4 * RH) * 0.6 + 0.4, 0, 1) * body * ao  # the snow all round him gives a little light back
    lit += (np.array([0.040, 0.056, 0.100]) + E * 0.22) * back[:, None]
    wool = (mat >= 3) & (mat <= 6)
    lit += np.array([0.060, 0.058, 0.066]) * (wool * ao)[:, None]                      # wool and carrot keep a little of their own colour at night
    c = al * lit
    c[pine] = (al * (amb * 0.9 + MOONC * np.clip(ndm * 0.6 + 0.4, 0, 1)[:, None] * 0.55 + E * 0.38 + low[xg] * 0.30))[pine]
    HZN = H / 2 + FOC * math.tan(math.radians(PITCH))                                  # the row the level horizon falls on
    ym = np.clip((2 * HZN - yi[g] - 1.5 * K).astype(int), 0, H - 1)                    # ice: a dull mirror to the sky above it
    mir = AUR[ym, xg] * 0.95 + low[xg] * 0.25 + mix(np.array([0.040, 0.066, 0.150]), np.array([0.010, 0.018, 0.058]), np.clip((HZN - ym) / (H * 0.5), 0, 1)[:, None] ** 0.55) * 0.42
    c[ice] = (mir + al * lit * 0.10)[ice]
    P = EYE + D[g] * T[g][:, None]
    glint = (hash01(np.floor(P[:, 0] * 31) * 1.3 + np.floor(P[:, 2] * 31) * 71.0 + np.floor(P[:, 1] * 31) * 13.0) > 0.9955) & (mat <= 2) & (T[g] < 30)
    c += (glint * sm * (0.35 + 0.65 * np.clip(ndm * 2.2, 0, 1)))[:, None] * (MOONC * 1.2 + E * 1.2)       # snow crystals catching the light
    haze = (1 - np.exp(-T[g] / 4200.0))[:, None]
    hz = np.array([0.040, 0.066, 0.140]) + low[xg] * 0.20 + E * 0.08
    C[g] = c * (1 - haze) + hz * haze
    img = down(C)
    open_ = down(OPEN[:, None] * (MAT == 0)[:, None])[..., 0]
    depth = T.reshape(H, SS, W, SS).min((1, 3))
    img += AUR * open_[..., None]
    sx, sy_, sb, tint, tw, tp = STARS
    okb = open_[sy_, sx] > 0.99
    b = sb * (0.82 + 0.18 * np.sin(2 * math.pi * np.round(tw * LOOP / 2) * t / LOOP + tp)) * okb       # each twinkles a whole number of times a loop
    np.add.at(img, (sy_, sx), tint * b[:, None] * 0.95)
    big = b > 0.55
    for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
        np.add.at(img, (np.clip(sy_[big] + dy, 0, H - 1), np.clip(sx[big] + dx, 0, W - 1)), tint[big] * (b[big, None] - 0.45) * 0.42)
    lamps(img, depth, t, float(E[1]))
    nflakes = snowfall(img, depth, t, E)
    img = grade(img)
    INFO.update(t=t, flakes=nflakes, aurora=min(1.0, sum(s["waves"]) / 8.7 + 0.06 * s["glow"]), green=float(E[1]), waves=sum(w > 0.5 for w in s["waves"]),
                friends=1 + (s["rise"] > 0.5), rise=s["rise"], arm=s["arm"])
    return (np.clip(img, 0, 1) * 255).astype(np.uint8)


def splat(img, x, y, col, r):
    """a soft round spot of light, r dots across its heart"""
    R = int(math.ceil(r * 2.5)) + 1
    xi, yi = int(round(x)), int(round(y))
    x0, x1, y0, y1 = max(xi - R, 0), min(xi + R + 1, W), max(yi - R, 0), min(yi + R + 1, H)
    if x0 >= x1 or y0 >= y1:
        return
    yy, xx = np.mgrid[y0:y1, x0:x1]
    img[y0:y1, x0:x1] += np.exp(-((xx - x) ** 2 + (yy - y) ** 2) / (r * r))[..., None] * col


def lamps(img, depth, t, sky=0.0):
    """the village's windows: points of warm light and the glow round each. Under a bright sky the eye still finds
    them: the snow round each is held a little darker, and their glow reaches further"""
    pts, k = VILLAGE
    if not len(pts):
        return
    x, y, d, ok = project(pts)
    for i in range(len(pts)):
        if not ok[i] or not (1 <= x[i] < W - 1 and 1 <= y[i] < H - 1) or depth[int(y[i]), int(x[i])] < d[i] - 60:
            continue
        f = k[i] * (0.90 + 0.10 * math.sin(2 * math.pi * 10 * t / LOOP + i * 2.4))
        if sky > 0.01:
            R = int(8 * K)
            x0, x1, y0, y1 = max(int(x[i]) - R, 0), min(int(x[i]) + R + 1, W), max(int(y[i]) - R, 0), min(int(y[i]) + R + 1, H)
            yy, xx = np.mgrid[y0:y1, x0:x1]
            img[y0:y1, x0:x1] *= 1 - min(0.9 * sky, 0.30) * np.exp(-((xx - x[i]) ** 2 + 2.5 * (yy - y[i]) ** 2) / (3.2 * K) ** 2)[..., None]
        splat(img, x[i], y[i], WARM * (1.3 + 2.0 * sky) * f, (0.55 + 0.5 * min(sky, 0.3)) * K)
        splat(img, x[i], y[i], WARM * (0.17 + 0.55 * sky) * f, 2.6 * K)


NFLAKE = 2100
BOX = np.array([16.0, 10.0])               # the flakes live in a box this wide and high that wraps round on itself


def snowfall(img, depth, t, E):
    """big slow flakes. Each falls a whole number of boxes in one loop of the film, so the end meets the beginning.
    The ones close to the eye are out of focus: wide, faint discs"""
    rng = np.random.default_rng(17)
    u = rng.random((NFLAKE, 3))
    z = 0.55 + 42.0 * u[:, 2] ** 2.1
    fall = BOX[1] * rng.integers(2, 4, NFLAKE) / LOOP
    wind = BOX[0] * rng.integers(1, 2, NFLAKE) / LOOP
    sway = 0.10 * np.sin(2 * math.pi * (rng.integers(3, 8, NFLAKE) * t / LOOP + u[:, 0] * 7))
    x = (u[:, 0] * BOX[0] - wind * t + sway) % BOX[0] - BOX[0] / 2
    y = (u[:, 1] * BOX[1] - fall * t) % BOX[1] - BOX[1] / 2 + 1.0
    p = EYE + RH * x[:, None] + UP * y[:, None] + FH * z[:, None]
    px, py, d, ok = project(p)
    ok &= (px > -8) & (px < W + 8) & (py > -8) & (py < H + 8)
    size = rng.uniform(0.7, 1.3, NFLAKE)
    col = np.array([0.34, 0.42, 0.62]) * 0.9 + E * 0.55
    n = 0
    for i in np.flatnonzero(ok):
        xi, yi = int(np.clip(px[i], 0, W - 1)), int(np.clip(py[i], 0, H - 1))
        if depth[yi, xi] < d[i]:
            continue
        sharp = 0.016 * FOC / d[i] * size[i]                                           # a flake's own size in dots
        soft = 1.5 * K * abs(1 / d[i] - 1 / 9.0) * 3.2                                 # and how far out of focus it is
        r = max(math.hypot(sharp, soft), 0.42 * K)
        lum = min(1.0, (sharp * sharp + 0.10 * K * K) / (r * r)) * (0.55 + 0.65 * min(1.0, 3.0 / d[i])) * 1.25
        splat(img, px[i], py[i], col * lum * (1.5 if r > 1.6 * K else 1.0), r)
        n += 1
    return n


def grade(img):
    """a soft shoulder for the bright parts, a little darker toward the corners"""
    yy, xx = np.mgrid[0:H, 0:W]
    vig = 1 - 0.22 * (((xx - W / 2) / (W / 2)) ** 2 + ((yy - H * 0.45) / (H / 2)) ** 2) ** 1.2 * 0.5
    img = np.maximum(img, 0) * vig[..., None] * 1.18
    return 1 - np.exp(-img * 1.25) if False else img / (1 + np.maximum(img - 0.55, 0) ** 1.0 * 0.9)


_STAGE = []


def stage():
    global VILLAGE, STARS
    if not _STAGE:
        L = Land()
        _STAGE.append(L)
        VILLAGE = village(L)
        STARS = stars(240 * K * K)
    return _STAGE[0]


# ---------------------------------------------------------------- the dot-matrix finish
yy, xx = np.mgrid[0:CELL, 0:CELL] + 0.5
DOT = (np.clip(CELL * 0.50 - np.hypot(yy - CELL / 2, xx - CELL / 2), 0, 1) ** 0.8 + 0.07) * 1.5 if CELL == 4 else np.array([[1.22, 0.96], [0.96, 0.66]])
GRAIN = np.random.default_rng(7).normal(0, 3.6, (6, H * CELL, W * CELL)).astype(np.int16)


def dots(img, i=0):
    """every scene pixel becomes one soft round dot with a dark gap; bright parts bloom in their own colour; a little grain"""
    s = img.astype(np.float32)
    out = np.empty((H * CELL, W * CELL, 3), np.float32)
    mx = np.maximum(s.max(2, keepdims=True), 1.0)
    for dy in range(CELL):
        for dx in range(CELL):
            out[dy::CELL, dx::CELL] = s * np.minimum(DOT[dy, dx], 255.0 / mx)
    bloom = s / mx * np.clip(mx * 0.9 - 130, 0, 255)
    glow_ = Image.fromarray(bloom.astype(np.uint8)).resize((W // (2 * K), H // (2 * K)), Image.BILINEAR)
    out += np.asarray(glow_.resize((W * CELL, H * CELL), Image.BICUBIC), np.float32)
    out *= np.minimum(1.0, 255.0 / np.maximum(out.max(2, keepdims=True), 1.0))
    out += GRAIN[i % 6, ::(1 if i % 12 < 6 else -1)][..., None]
    return np.clip(out, 0, 255).astype(np.uint8)


if __name__ == "__main__":                 # python snowman.py outdir [name ...] -> the five stills (or the ones named)
    os.makedirs(sys.argv[1], exist_ok=True)
    for name, t in STILLS:
        if len(sys.argv) > 2 and not any(a in name for a in sys.argv[2:]):
            continue
        Image.fromarray(dots(scene(t))).save(os.path.join(sys.argv[1], name + ".png"))
        print(name, {k: round(float(v), 3) for k, v in INFO.items()}, flush=True)
