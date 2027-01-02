"""the pool: the plan of the place, the one path through
it, the light switches and the water. Plain numpy.
Metres, z up, the water lies at z = 0, north is +y.
One tile is 15 cm, a door is 2.1 m."""
import math
import numpy as np

TILE, GROUT = 0.15, 0.0028
END, FPS = 34.0, 30
EYE = 1.25         # the lens floats this far over the water
HFOV = 68.0        # degrees across the picture

# ---- the plan ---------------------------------------------
BAY, NB = 4.5, 8   # the hall: eight bays, a light row each
HALL = NB * BAY
CX = 3.0           # the columns stand at x = -3 and x = +3
COL_R = 19 * TILE / (2 * math.pi)    # 19 tiles go round one
XW = 6.6           # inner face of the hall's side walls
WT = 0.45          # every wall is three tiles thick
HZ, SPRING = 5.7, 2.7     # ceiling; where arches spring
DEEP, LEDGE = -1.1, -0.5  # nave floor; ledge under the aisles
MOUTH_W, MOUTH_S, MOUTH_D = 2.4, 1.8, 30.0   # black doorway

PX = 10.8          # the east rooms hang on this line
RB = dict(x0=7.05, x1=14.55, y0=7.5, y1=15.0,
          zc=4.8, zf=-0.6)        # the room with the chair
CHAIR = (10.7, 12.0)
RS = dict(x0=7.8, x1=13.8, y0=15.45, y1=20.4,
          zc=4.2, zf=-0.6)        # the room with the stairs
SHAFT = dict(x=PX, y=25.05, r=176 * TILE / (2 * math.pi),
             top=9.6, zf=-0.45)       # open to a white sky
RE = dict(x0=7.05, x1=14.55, y0=29.7, y1=37.2,
          zc=6.3, zf=-0.75)           # ripples, and the door
DOOR_Y, DOOR_K = 33.0, 2.5   # a door 2.5 times too big
DOOR_AJAR = 52               # degrees: just enough to pass
RIPPLE = (11.9, 34.2)

# ---- the one path: a smooth line through these points -----
WAY = [(0, 6.2), (0, 7.6), (0.8, 9.5), (2.9, 10.9),
       (5.4, 11.25), (7.3, 11.3), (8.8, 11.6), (9.7, 12.5),
       (10.3, 13.7), (PX, 15.2), (PX, 18.0), (PX, 21.5),
       (PX, 25.0), (PX, 28.4), (PX, 29.9), (10.7, 31.2),
       (10.3, 32.5), (9.5, 33.6), (8.3, 33.9), (6.9, 33.3),
       (5.3, 33.5), (3.5, 33.9), (1.8, 34.5), (0.5, 35.5),
       (0, 36.9), (0, 38.6), (0, 40.5), (0, 43.0)]

def _path():
    p = np.array(WAY, float)
    p = np.concatenate([[2 * p[0] - p[1]], p,
                        [2 * p[-1] - p[-2]]])
    out = []
    for i in range(1, len(p) - 2):          # Catmull-Rom
        a, b, c, d = p[i - 1], p[i], p[i + 1], p[i + 2]
        for u in np.linspace(0, 1, 200, endpoint=False):
            out.append(0.5 * (2 * b + (c - a) * u
                       + (2 * a - 5 * b + 4 * c - d) * u * u
                       + (3 * b - a - 3 * c + d) * u ** 3))
    out = np.array(out)
    step = np.hypot(*np.diff(out, axis=0).T)
    return out, np.concatenate([[0], np.cumsum(step)])
PATH, PATH_S = _path()

def at(s):
    """The point of the path s metres along it."""
    s = np.clip(s, 0, PATH_S[-1])
    return np.array([np.interp(s, PATH_S, PATH[:, 0]),
                     np.interp(s, PATH_S, PATH[:, 1])])

def curve(keys, t):
    """A smooth curve through (t, value) keys that never
    overshoots: the drift cannot run backwards."""
    x = np.array([k[0] for k in keys], float)
    y = np.array([k[1] for k in keys], float)
    h = np.diff(x); d = np.diff(y) / h
    m = np.zeros_like(y)
    m[1:-1] = np.where(d[:-1] * d[1:] > 0, 2 * d[:-1] * d[1:]
                       / (d[:-1] + d[1:] + 1e-12), 0)
    i = int(np.clip(np.searchsorted(x, t) - 1, 0, len(x) - 2))
    u = (min(max(t, x[0]), x[-1]) - x[i]) / h[i]
    return float((2 * u**3 - 3 * u**2 + 1) * y[i]
                 + (u**3 - 2 * u**2 + u) * h[i] * m[i]
                 + (3 * u**2 - 2 * u**3) * y[i + 1]
                 + (u**3 - u**2) * h[i] * m[i + 1])

# metres along the path, second by second: a slow float,
# 1.5 m/s at most, slower where there is something to see
DRIFT = [(0, 1.4), (1.5, 2.05), (3, 4.0), (4.5, 6.22),
         (6, 8.45), (7.5, 10.6), (9, 12.35), (10.5, 14.35),
         (12, 16.55), (13.5, 18.78), (15, 21.02), (17, 24.0),
         (19, 27.0), (21, 30.0), (22.5, 32.12), (24, 34.22),
         (25.5, 36.32), (27, 38.47), (28.5, 40.7),
         (30, 42.94), (31.5, 45.18), (33, 47.4), (END, 48.9)]
# where the lens tips up or down, and glances sideways
PITCH = [(0, -4), (4.8, -4), (7.0, -6), (9.2, -10), (11, -3),
         (13.3, 0), (15.6, 8), (17.8, 7), (19.6, 1),
         (20.3, 1), (21.8, 12), (22.9, 10), (24.7, 4),
         (26.2, 3), (28.0, 4), (END, 4)]
GLANCE = [(0, 23), (1.5, 27), (2.5, 24), (3.5, 14),
          (4.5, 5), (5.5, 0), (6.4, 0), (7.4, -10),
          (8.0, -19), (8.8, -29), (9.2, -34), (9.9, -30),
          (11.1, -24), (12.2, -26), (13.7, 0), (19.4, 0),
          (21.8, 35), (22.6, 31), (23.0, 27), (23.4, 22),
          (23.8, 16), (24.2, 7), (24.6, 1), (25.0, -3),
          (26.0, 9), (26.8, 22), (27.6, 31), (28.2, 44),
          (28.8, 65), (29.4, 91), (30.0, 122), (30.6, 148),
          (31.2, 168), (32.2, 180), (END, 180)]

def drift(t):
    """How far along the path we are at second t."""
    return curve(DRIFT, t)

def camera(t):
    """Where the lens is at second t and where it looks
    (yaw, pitch, roll): a little ahead, with a slow sway."""
    s = drift(t)
    p, a = at(s), at(s + 2.6)
    if s + 2.6 > PATH_S[-1]:
        a = p + np.array([0, 1.0])
    sway = math.sin(2 * math.pi * t / 4.3 + 0.7)
    yaw = math.atan2(a[1] - p[1], a[0] - p[0])
    yaw += math.radians(0.5 * sway + curve(GLANCE, t))
    nod = 0.4 * math.sin(2 * math.pi * t / 6.1)
    pitch = math.radians(curve(PITCH, t) + nod)
    roll = math.radians(0.45) * math.sin(t / 1.16 + 1.0)
    z = EYE + 0.025 * math.sin(2 * math.pi * t / 5.3)
    return np.array([p[0], p[1], z]), yaw, pitch, roll

def room(t):
    p = camera(t)[0]
    if p[0] < XW + WT:
        return "hall" if p[1] < HALL else "doorway"
    for name, r in (("chair", RB), ("stairs", RS),
                    ("ripples", RE)):
        if r["y0"] - WT <= p[1] <= r["y1"]:
            return name
    return "shaft"

def chair_turn(t):
    """The chair turns a few degrees while we pass. By
    itself."""
    return -58 + curve([(0, 0), (6.6, 0), (10.4, 16),
                        (END, 16)], t)

# ---- the lights -------------------------------------------
ROOMS = ("chair", "chair2", "chair3", "stairs", "sky",
         "ripples", "gap")

def row_on(k):
    """The rows race away from us. The first we can see
    strikes at once, with those over our heads."""
    return 0.095 + 0.25 * max(0, k - 3)

def row_off(k):
    """...and die one by one, the far end first, while
    we back away into the doorway. The last row is the
    one over our heads."""
    return 28.2 + 0.72 * k

def room_on(i):
    return 1.3 + 0.05 * i

def room_off(i):
    """The side rooms go with the rows next to them."""
    return row_off(min(i, 5)) + 0.02

def strike(dt):
    """A tube striking: over-bright for an instant, a short
    ring, then steady."""
    if dt < 0:
        return 0.0
    ring = math.exp(-dt / 0.07) * math.cos(dt / 0.0175)
    return 1.0 + 0.45 * ring

def die(dt):
    """The afterglow of a tube: gone in half a second."""
    return 0.012 * math.exp(-dt / 0.08) * (dt < 0.4)

def lights_on(t):
    """How bright every group of tubes is at second t."""
    L = {}
    for k in range(NB):
        on, off = row_on(k), row_off(k)
        lit = strike(t - on) if t < off else die(t - off)
        L["row%d" % k] = lit
    for i, g in enumerate(ROOMS):
        on, off = room_on(i), room_off(i)
        L[g] = strike(t - on) if t < off else die(t - off)
    return L

# the exposure the camera settles on, like a slow automatic
GAIN = [(0, 1.7), (0.5, 1.5), (1.6, 1.0), (4.8, 1.0),
        (7.5, 1.05), (10.5, 1.2), (14.3, 1.1), (16.3, 0.85),
        (19.8, 0.85), (21.9, 1.2), (25.2, 1.2), (26.6, 1.05),
        (30, 1.05), (32, 1.2), (33.2, 1.4), (END, 1.4)]
def gain(t):
    return curve(GAIN, t)

# ---- the water --------------------------------------------
def _waves():
    """Nine slow swells, 0.35 m to 5 m long, millimetres
    high: (kx, ky, height, speed, phase)."""
    r = np.random.default_rng(7)
    W = []
    for i in range(9):
        lam = 0.35 * 1.42 ** i * r.uniform(0.85, 1.15)
        a = r.uniform(0, 2 * math.pi)
        k = 2 * math.pi / lam
        amp = 0.0018 * lam ** 0.8 * r.uniform(0.7, 1.2)
        om = math.sqrt(9.81 * k * math.tanh(k * 0.8)) * 0.55
        W.append((k * math.cos(a), k * math.sin(a), amp, om,
                  r.uniform(0, 2 * math.pi)))
    return W
# plus four short ripples that only break up reflections
FINE = [(2 * math.pi / l * math.cos(a),
         2 * math.pi / l * math.sin(a), h, 2.2, p)
        for l, a, h, p in ((0.19, 0.4, 0.00030, 0.0),
                           (0.13, 2.1, 0.00022, 1.7),
                           (0.09, 3.9, 0.00014, 4.0),
                           (0.16, 5.2, 0.00026, 2.9))]
WAVES = _waves() + FINE

# rings with nobody there: x, y, first second, seconds
# between rings, speed, height, how many rings at once
RINGS = [(CHAIR[0], CHAIR[1], 6.6, 5.0, 0.30, 0.012, 1),
         (RIPPLE[0], RIPPLE[1], 13.3, 0.9, 0.42, 0.007, 7)]
RING_W, RING_K = 0.13, 25.0

def ripple(t):
    """The rings alive at second t: x, y, radius, height."""
    out = []
    for (cx, cy, t0, every, c, amp, n) in RINGS:
        for j in range(n):
            age = (t - t0) % (every * n) - j * every
            if n == 1:
                age = (t - t0) % every
            if t < t0 or age < 0:
                continue
            R = 0.25 + c * age
            fade = math.exp(-age / (2.6 if n == 1 else 4.0))
            out.append((cx, cy, R, amp * fade / (1 + R / 4)))
    return out

def feet(t):
    """Where the chair's four feet touch the water."""
    a = math.radians(chair_turn(t))
    c, s = math.cos(a), math.sin(a)
    return [(CHAIR[0] + x * c - y * s,
             CHAIR[1] + x * s + y * c)
            for x, y in ((-0.27, -0.25), (0.27, -0.25),
                         (-0.245, 0.30), (0.245, 0.30))]

# ---- the light the water throws ---------------------------
CAUSTIC_L = 2.7    # the pattern repeats every 2.7 m
def _caustic_waves():
    r = np.random.default_rng(11)
    W = []
    while len(W) < 26:
        m, n = r.integers(-9, 10, 2)
        if not 2 <= math.hypot(m, n) <= 9.5:
            continue
        k = 2 * math.pi * math.hypot(m, n) / CAUSTIC_L
        W.append((2 * math.pi * m / CAUSTIC_L,
                  2 * math.pi * n / CAUSTIC_L,
                  r.uniform(0.6, 1.0) / k ** 1.5,
                  math.sqrt(9.81 * k) * 0.22,
                  r.uniform(0, 2 * math.pi)))
    return W
CAUSTIC_WAVES = _caustic_waves()

def caustic(t, n=384, focus=0.04):
    """The moving net of light on the pool floor, one tile
    of it (n x n, mean 1): rays from above are bent by a
    small wave field and counted where they land."""
    m = n * 2
    u = (np.arange(m) + 0.5) / m * CAUSTIC_L
    X, Y = np.meshgrid(u, u)
    gx = np.zeros_like(X); gy = np.zeros_like(X)
    for (kx, ky, a, om, ph) in CAUSTIC_WAVES:
        c = a * np.cos(kx * X + ky * Y - om * t + ph)
        gx += kx * c; gy += ky * c
    px = ((X - focus * gx) / CAUSTIC_L * n) % n
    py = ((Y - focus * gy) / CAUSTIC_L * n) % n
    x0 = np.floor(px).astype(int); fx = px - x0
    y0 = np.floor(py).astype(int); fy = py - y0
    img = np.zeros(n * n)
    for dx, dy, w in ((0, 0, (1 - fx) * (1 - fy)),
                      (1, 0, fx * (1 - fy)),
                      (0, 1, (1 - fx) * fy), (1, 1, fx * fy)):
        cell = ((y0 + dy) % n) * n + (x0 + dx) % n
        img += np.bincount(cell.ravel(), w.ravel(), n * n)
    return (img.reshape(n, n) / 4.0).astype(np.float32)
