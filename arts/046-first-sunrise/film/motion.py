"""Everything that moves: the needle's clock, the camera, the train,
the cat, and the order in which stitches are sewn and pulled out."""
import numpy as np
import scene
from stitch import hashf

# the gold thread's path: across the cloth, then round the pine
GX, GY, GF, GA, S1, S2 = scene.gold_path()
SEND = GA[-1]

END = 30.5                    # the film loops here
S0 = 960.0                    # at 0.0 s the needle is already here
CROSS = 0.85                  # ...and has raced across by now
SPIRAL = 7.0                  # ...has wound up the pine by now
EXIT = 7.9                    # ...and leaves the picture
DAWN = 19.8                   # the sky starts to be restitched
RAYS = 23.3                   # the sun's rays, one by one
PULL = 27.0                   # the thread is pulled: all is undone
BACK = (1.55, 2.0, 2.6, 3.4)  # ...the needle is drawn back (+PULL)


def ease(u):
    u = np.clip(u, 0, 1)
    return u * u * (3 - 2 * u)


# ------------------------------------------------------------ needle
def needle_at(t):
    """How far along its path the needle is, in pixels of thread."""
    if t >= PULL:
        return rewind(t - PULL)
    if t < CROSS:
        return S0 + (S1 - S0) * (t / CROSS) ** 0.75    # fast at once
    if t < SPIRAL:
        u = (t - CROSS) / (SPIRAL - CROSS)
        return S1 + (S2 - S1) * u ** 0.9
    u = (t - SPIRAL) / (EXIT - SPIRAL)
    return min(SEND, S2 + (SEND - S2) * u)


def rewind(u):
    """The end of the film: the gold thread is drawn back the way
    it came, off the pine and across the cloth, until needle and
    thread lie exactly where the film began."""
    if u < BACK[1]:
        return SEND - (SEND - S2) * np.clip(
            (u - BACK[0]) / (BACK[1] - BACK[0]), 0, 1)
    if u < BACK[2]:
        return S2 - (S2 - S1) * (u - BACK[1]) / (BACK[2] - BACK[1])
    v = np.clip((u - BACK[2]) / (BACK[3] - BACK[2]), 0, 1)
    return S1 - (S1 - S0) * (1 - (1 - v) ** 2.2)       # settling


def needle_glow(t):
    """The needle is lit while it races, and again as it returns."""
    return 0.06 + 0.5 * max(1 - ease((t - CROSS) / 0.5),
                            ease((t - PULL - BACK[2]) / 0.6))


def on_path(s):
    return np.interp(s, GA, GX), np.interp(s, GA, GY)


def when_passed(s):
    """When did the needle go by this point of the path?"""
    u = np.clip((s - S0) / (S1 - S0), 0, 1)
    return CROSS * u ** (1 / 0.75)


# ---------------------------------------------- sewing and unpicking
_cross = np.arange(0, int(np.searchsorted(GA, S1)), 3)
_whole = np.arange(0, int(np.searchsorted(GA, S2)), 3)


def nearest(x, y, idx, clock, spread):
    """For every stitch: the nearest point of the gold thread, when
    the thread was there, and how far away the stitch is."""
    x = np.asarray(x, float)
    y = np.asarray(y, float)
    n = len(x)
    when, where, dist = np.empty(n), np.empty(n), np.empty(n)
    px, py, pa = GX[idx], GY[idx], GA[idx]
    for i in range(0, n, 8000):                # in chunks: less RAM
        d = np.hypot(x[i:i + 8000, None] - px,
                     y[i:i + 8000, None] - py)
        j = d.argmin(1)
        dm = d[np.arange(len(j)), j]
        # blend path points that are about equally near: no seams
        w = np.exp(-(d - dm[:, None]) / 90.0)
        when[i:i + 8000] = (w * clock).sum(1) / w.sum(1)
        where[i:i + 8000] = pa[j]
        dist[i:i + 8000] = dm
    return when + spread * (dist / 700.0) ** 0.6, where, dist


def patchy(x, y, size=170.0, seed=0.0):
    """Smooth noise 0..1: makes a front ragged, not a ruled line."""
    fx = np.asarray(x, float) / size
    fy = np.asarray(y, float) / size
    ix, iy = np.floor(fx), np.floor(fy)
    u, v = ease(fx - ix), ease(fy - iy)

    def h(i, j):
        return hashf(i * 12.345 + j * 71.137 + seed)

    top = h(ix, iy) * (1 - u) + h(ix + 1, iy) * u
    bot = h(ix, iy + 1) * (1 - u) + h(ix + 1, iy + 1) * u
    return top * (1 - v) + bot * v


def sew(x, y, rnd):
    """When each stitch lands: after the needle has gone by, the
    stitching spreads sideways from the gold thread to reach it.
    The whole village is there 1.3 s into the film."""
    t, where, dist = nearest(x, y, _cross, when_passed(GA[_cross]),
                             spread=0.27)
    t = t + 0.10 * patchy(x, y) + 0.04 * patchy(x, y, 45.0, 3.0)
    return np.clip(t + 0.04 * rnd - 0.10, 0.02, 1.28), where, dist


# The end. Nothing is wiped away: each thing is unpicked by its own
# thread, one after another, and the cat goes last.
UNPICK = [      # what, starts (s after PULL), lasts, pulled towards
    ("cranes", 0.00, 0.30, (700, -500)),
    ("sky", 0.05, 0.60, (2400, 330)),
    ("sun", 0.12, 0.45, (1700, 100)),
    ("train", 0.50, 0.38, (1900, 950)),
    ("house 3", 0.75, 0.40, (1500, 150)),
    ("bridge", 0.85, 0.35, (1900, 1010)),
    ("house 2", 0.95, 0.35, (640, -600)),
    ("house 1", 1.10, 0.42, (-500, 250)),
    ("torii", 1.40, 0.25, (440, -700)),
    ("fuji", 1.35, 0.55, (668, -700)),
    ("forest", 1.50, 0.60, (-900, 640)),
    ("snow", 1.70, 0.60, (2000, 1100)),
    ("pine", 2.00, 0.60, (-800, 560)),
    ("river", 2.35, 0.50, (1700, 1800)),
    ("wall", 2.50, 0.40, (-700, 1500)),
    ("cat", 2.86, 0.24, (1500, 1420)),
]
WHEN = {name: rest for name, *rest in UNPICK}


def unpick(name, x, y, first=None):
    """When each stitch of one thing lets go, and which way it is
    drawn off. A thread is pulled from one side, so the stitches
    nearest that side come out first (unless `first` says so)."""
    start, lasts, (ex, ey) = WHEN[name]
    far = np.hypot(ex - x, ey - y)
    if first is None:
        first = (far - far.min()) / (np.ptp(far) + 1e-6)
    t = PULL + start + lasts * np.clip(first, 0, 1)
    return t, (ex - x) / far, (ey - y) / far


def pine_unwound(y):
    """The pine goes as the gold thread unwinds from it, top first:
    0 at the tip .. 1 at the foot (for unpick's `first`)."""
    u = np.linspace(BACK[1], BACK[2], 200)
    ys = np.maximum.accumulate([on_path(rewind(v))[1] for v in u])
    f = np.interp(y, ys, np.linspace(0.0, 0.9, 200))
    return f + 0.1 * np.clip((y - ys[-1]) / 180.0, 0, 1)


# ------------------------------------------------------------ camera
WIDE = (540.0, scene.Y0 + 600.0, 1.0)          # the whole village
SHOTS = [                 # time, centre x, centre y, zoom
    (0.0, *WIDE),
    (2.3, *WIDE),                      # the burst is seen whole
    (3.6, 420, 800, 1.30),             # push in on the pine...
    (4.8, 320, 680, 1.75),
    (6.0, 300, 545, 2.00),             # ...climbing with the needle
    (7.0, 290, 470, 2.00),
    (7.6, 295, 520, 1.85),
    (8.8, 310, 850, 1.65),             # ease back, glide down...
    (10.0, 322, 1120, 2.50),           # ...and settle on the cat
    (11.5, 322, 1145, 2.90),
    (13.0, 330, 1150, 2.90),
    (14.2, 600, 1040, 1.70),           # ease back again...
    (15.4, 823, 960, 2.10),            # ...across to the bridge
    (17.0, 760, 958, 2.15),            # ride along with the train
    (19.0, 640, 950, 1.90),
    (19.8, 625, 945, 1.85),
    (23.0, *WIDE),                     # pull back for the sunrise
    (26.6, 540, 812, 1.08),            # ...and lean in, very slowly
    (28.8, *WIDE),
    (END, *WIDE),
]
_K = np.array(SHOTS, float)


def camera(t):
    """One continuous take. The lens glides between the shots; the
    path is averaged over 1.8 s so there is never a corner in it.
    Returns the view (left, top, zoom) the stitches are drawn in:
    zooming re-renders the thread, it never enlarges pixels."""
    ts = t + np.linspace(-0.9, 0.9, 37)
    w = np.hanning(39)[1:-1]
    w = w / w.sum()
    cx = float(w @ np.interp(ts, _K[:, 0], _K[:, 1]))
    cy = float(w @ np.interp(ts, _K[:, 0], _K[:, 2]))
    lz = float(w @ np.interp(ts, _K[:, 0], np.log(_K[:, 3])))
    zoom = float(np.exp(lz))
    # never look past the edge of the embroidery
    left = np.clip(cx - 540 / zoom, 0, 1080 - 1080 / zoom)
    top = np.clip(cy - 600 / zoom, scene.Y0,
                  scene.Y0 + 1200 - 1200 / zoom)
    return float(left), float(top), zoom


# ------------------------------------------------------------- train
ARRIVE = (14.4, 19.0)         # rolls in from the right, brakes
LEAVE = (25.2, 29.6)          # pulls out again at sunrise
STOP_X, AWAY_X = 596.0, 1094.0


def train_x(t):
    """The one-car local: it brakes to a halt at the end of the
    bridge, waits through the dawn, and runs back the way it came."""
    if t < ARRIVE[1]:
        u = np.clip((t - ARRIVE[0]) / (ARRIVE[1] - ARRIVE[0]), 0, 1)
        return AWAY_X + (STOP_X - AWAY_X) * (1 - (1 - u) ** 2)
    u = np.clip((t - LEAVE[0]) / (LEAVE[1] - LEAVE[0]), 0, 1)
    return STOP_X + (AWAY_X - STOP_X) * u ** 2


# --------------------------------------------------------------- cat
LAND = 11.7                   # a snow knot lands on the cat's nose
SHAKE = 12.45                 # ...and is shaken off


def blink(t):
    """0 = eyes open, 1 = shut. A slow blink, a squeeze when the
    snow lands, one more after the shake, and a last one at the
    gold thread as everything else has come undone."""
    b = np.exp(-((t - 10.35) / 0.11) ** 2)
    b += np.exp(-((t - LAND - 0.16) / 0.20) ** 2)
    b += np.exp(-((t - 12.95) / 0.10) ** 2)
    b += np.exp(-((t - PULL - 2.70) / 0.075) ** 2)
    return float(min(b, 1.0))


def gaze(t, cat_x, cat_y):
    """At the end the cat watches the needle go by: which way it
    looks (x, y, each -1..1), nothing before."""
    w = ease((t - PULL - 1.85) / 0.35)
    nx, ny = on_path(needle_at(max(t, PULL)) + 90.0)
    dx, dy = nx - cat_x, ny - cat_y
    far = np.hypot(dx, dy) + 1e-6
    return float(w * dx / far), float(w * dy / far)


def head(t):
    """The head dips under the snowflake, then shakes it off."""
    dip = 3.0 * np.exp(-((t - LAND - 0.10) / 0.16) ** 2)
    dt = t - SHAKE
    shake = 0.0
    if dt > 0:
        shake = 4.5 * np.sin(2 * np.pi * 4.5 * dt)
        shake *= np.exp(-dt / 0.16)
    return float(shake), float(dip)


def nose_knot(t, nose_x, nose_y):
    """One french knot drifts down, settles on the nose, slides off.
    Returns x, y and size (0..1)."""
    fall = np.clip((t - 9.0) / (LAND - 9.0), 0, 1)
    x = nose_x + 14 * np.sin(2.4 * (LAND - t)) * (1 - fall)
    y = nose_y - 150 * (1 - fall)
    size = float(t > 9.0)
    off = np.clip((t - SHAKE) / 0.45, 0, 1)
    if off > 0:
        x, y = x + 20 * off ** 2, y + 34 * off ** 2
        size = 1 - off
    return float(x), float(y), size


def tail_flick(t):
    """The tail idles, and now and then flicks: -1 .. 1."""
    q = 0.22 * np.sin(1.3 * t) + 0.10 * np.sin(2.9 * t + 1)
    flicks = (10.8, 11.25, 12.7, 13.15, 23.1, 25.7, PULL + 2.3)
    for k, tk in enumerate(flicks):
        side = 0.95 if k % 2 else -0.85
        q += side * np.exp(-((t - tk) / 0.24) ** 2)
    return float(np.clip(q, -1, 1))


# ------------------------------------------------------ small things
def window_on(order):
    """Windows light one by one, scattered, 0.44 s apart."""
    return 1.9 + 0.44 * order


def light_on(frac):
    """A fairy light pops on as the needle passes it on the pine."""
    return CROSS + (SPIRAL - CROSS) * frac ** (1 / 0.9) + 0.06


# ------------------------------------------------------------ cranes
FLOCK = [  # size, sewn at (x, y), from when, beats/s, climbs
    (1.30, (790, 398), 22.7, 1.40, 62),
    (1.05, (915, 356), 23.2, 1.52, 38),
    (0.85, (1030, 322), 23.7, 1.66, 22)]
SEWN = 0.8                    # seconds to sew one crane

# One wing beat in four stitched poses: how far the arm and the
# hand of the wing are lifted (degrees), and how far the tip trails.
POSES = [(54, 66, 0.00),      # wings up
         (12, 24, 0.00),      # the down stroke, spread wide
         (-28, -36, 0.05),    # wings down
         (14, -22, 0.28)]     # the up stroke, tips trailing


def beat(phase):
    """The wing at any moment of the beat. The four poses are
    joined by a smooth curve (Catmull-Rom), so a wing glides from
    one pose to the next and never jumps."""
    i = int(np.floor(phase * 4)) % 4
    u = phase * 4 - np.floor(phase * 4)
    p0, p1, p2, p3 = (np.array(POSES[(i + j - 1) % 4], float)
                      for j in range(4))
    return 0.5 * (2 * p1 + (p2 - p0) * u
                  + (2 * p0 - 5 * p1 + 4 * p2 - p3) * u ** 2
                  + (3 * p1 - p0 - 3 * p2 + p3) * u ** 3)


def spread(out, back, far, phase, span):
    """Bend the flat wing: where a point `out` along the span and
    `back` along the chord lies now, seen a little from above.
    far = +1 for the wing beyond the body, -1 for the near one."""
    arm, hand, trail = beat(phase)
    o = np.linspace(0, 1.3 * span, 60)
    bend = ease((o / span - 0.2) / 0.4)
    lift = np.radians(arm + (hand - arm) * bend)
    sweep = trail * ease((o / span - 0.3) / 0.4)
    # one step along the span, as drawn on the cloth: sideways
    # (which we see slanting up the cloth) and upwards
    dx = far * 0.18 * np.cos(lift) - sweep
    dy = -far * 0.28 * np.cos(lift) - 0.95 * np.sin(lift)
    step = o[1] - o[0]
    x = np.interp(out, o, np.cumsum(dx) * step) - 0.93 * back
    y = np.interp(out, o, np.cumsum(dy) * step) + 0.06 * back * far
    return x + 7 * span / 92, y - 2.5 * far


def flight(i, t):
    """Crane i at time t: where it is, how it is tilted, and the
    phase of its wing beat. It is sewn in place, then takes wing
    and crosses the dawn sky from the sun towards the pine."""
    size, (x0, y0), t0, rate, climb = FLOCK[i]
    u = max(t - t0 - SEWN, 0.0)
    go = u - 0.6 * (1 - np.exp(-u / 0.6))        # eases into flight
    x = x0 - 120 * go
    y = y0 - climb * ease(go / 1.4)              # climbing a little
    phase = 0.22 + 0.06 * i + rate * go
    y += -3.5 * size * np.cos(2 * np.pi * (phase - 0.30))  # it bobs
    tilt = 0.16 * np.sin(np.pi * min(go / 1.4, 1.0))
    return float(x), float(y), float(tilt), float(phase % 1.0)


THREADS = [(0.0, "gold"), (1.9, "amber"),
           (3.4, "gold"), (7.9, "pine green"), (9.6, "white floss"),
           (11.4, "snow white"), (13.0, "indigo"),
           (14.6, "vermilion"), (19.4, "sashiko white"),
           (19.9, "rose"), (21.5, "sun red"), (22.8, "crane white"),
           (24.4, "gold"), (25.4, "crane white"),
           (PULL, "pulling out"), (PULL + 2.6, "gold")]


def thread(t):
    """Name of the thread in the needle (for the little readout)."""
    return [name for t0, name in THREADS if t0 <= t][-1]
