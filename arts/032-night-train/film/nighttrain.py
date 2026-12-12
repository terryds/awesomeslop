# nighttrain.py: a window seat in a small local train on Christmas Eve, snow falling.
# Not pixel art: a tiny 3D renderer in numpy. The cabin is boxes and cylinders in metres and never
# moves, so it is cast once. The land outside is a strip of world along a track with a bend in it:
# every frame the rays that go through the glass are sent out again from wherever the train is,
# each at its own instant inside the shutter, so near things smear and far things stand still.
# Then every pixel becomes a soft round dot. The clock is the music's: music.py says when each beat and each note
# falls, and the poles, the houses, the crossing, the train's speed and the bulbs round the window all keep to it.
import hashlib, math, os, pickle, sys, tempfile
import numpy as np
from PIL import Image
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import music

W, H, CELL = 270, 300, 4
EYE = np.array([0.0, 1.20, -1.00])         # cabin metres: x the way the train goes, y up, z out through the window
YAW, PITCH, FOV = 10.0, -7.0, 66.0         # looking out sideways, a little forward, a little down
INF = 1e9
UP = np.array([0.0, 1.0, 0.0])
WX0, WX1, WY0, WY1, WRAD = -0.30, 0.72, 0.80, 1.55, 0.11     # the window: a rounded hole in the wall
GZ = 0.05                                  # the glass sits this deep in the wall
CAN = (0.33, 0.80, -0.15)
RAILH = 1.25                               # cabin floor above the rails
SHUT, SHUT_SNOW = 1 / 60, 1 / 26           # the shutter, and a longer one for the flakes
LOOP = music.LOOP

AMBER = np.array([1.0, 0.70, 0.40])
NIGHT = np.array([0.10, 0.16, 0.34])
MOONC = np.array([0.30, 0.38, 0.62])
WARM = np.array([1.0, 0.72, 0.38])
SEAT, COVER, CREAM, ALU = (0.08, 0.19, 0.42), (0.90, 0.89, 0.84), (0.80, 0.73, 0.58), (0.60, 0.60, 0.63)
SNOW = (0.80, 0.86, 0.97)
FIR = (0.035, 0.11, 0.07)
STRING = [(1.0, 0.78, 0.42), (1.0, 0.16, 0.10), (1.0, 0.62, 0.12), (0.16, 1.0, 0.30), (1.0, 0.80, 0.46), (0.22, 0.42, 1.0),
          (1.0, 0.62, 0.12), (1.0, 0.25, 0.62)]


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


# ---------------------------------------------------------------- the line
SB0, SB1, RB = 212.0, 345.0, 250.0         # the bend: where it starts and ends, and its radius
_S = np.arange(-80.0, 800.0, 0.25)
_TH = np.cumsum(np.where((_S > SB0) & (_S < SB1), 1 / RB, 0.0)) * 0.25
_PX, _PZ = np.cumsum(np.cos(_TH)) * 0.25, np.cumsum(np.sin(_TH)) * 0.25
_PX, _PZ = _PX - np.interp(0, _S, _PX), _PZ - np.interp(0, _S, _PZ)
_T = np.arange(-2.0, 40.0, 0.01)
_V = music.speed(_T)                       # the train slows with the music as the town comes up
_ST = np.cumsum(_V) * 0.01
_ST -= np.interp(0, _T, _ST)


def dist(t):
    """film seconds -> metres along the line"""
    return np.interp(t, _T, _ST)


def frame(s):
    """the track at s metres: a point on it, the way it runs, and the way out of the window"""
    s = np.asarray(s, float)
    th = np.interp(s, _S, _TH)
    z = np.zeros_like(th)
    return (np.stack([np.interp(s, _S, _PX), z, np.interp(s, _S, _PZ)], -1), np.stack([np.cos(th), z, np.sin(th)], -1),
            np.stack([-np.sin(th), z, np.cos(th)], -1))


def emb(s):
    """the line climbs onto an embankment before the town: rail height over the fields"""
    return 0.3 + 7.2 * smooth(214, 300, s)


def at(s, l, y=0.0):
    """a place in the world: s metres along the line, l metres out from the window wall, y above the fields"""
    p, f, n = frame(s)
    return p + n * l + UP * y


def cab2world(t, O, D):
    """rays in the cabin -> rays in the world, each at its own time t"""
    s = dist(t)
    p, f, n = frame(s)
    Ow = p + f * O[0] + n * O[2] + UP * (O[1] + RAILH) + UP * np.asarray(emb(s))[..., None]
    return Ow, f * D[..., 0:1] + n * D[..., 2:3] + UP * D[..., 1:2]


def world2cab(P, t):
    s = dist(t)
    p, f, n = frame(s)
    v = P - p
    return np.stack([(v * f).sum(-1), v[..., 1] - RAILH - emb(s), (v * n).sum(-1)], -1)


# ---------------------------------------------------------------- geometry
PR = []                                    # every primitive: (kind, a, b, colour, tag, group, meta)


def box(lo, hi, col, tag="", grp="in", meta=None):
    PR.append(("box", np.array(lo, float), np.array(hi, float), np.array(col, float), tag, grp, meta))


def cyl(ax, c, r, hl, col, tag="", grp="in", meta=None):
    PR.append(("cyl", (ax, np.array(c, float)), (r, hl), np.array(col, float), tag, grp, meta))


def ell(c, r, col, tag="", grp="in", meta=None):
    PR.append(("ell", np.array(c, float), np.array(r, float) * np.ones(3), np.array(col, float), tag, grp, meta))


def cone(apex, r, h, col, tag="", grp="in", meta=None):
    """point up, round base of radius r, h below the point"""
    PR.append(("cone", np.array(apex, float), (r, h), np.array(col, float), tag, grp, meta))


def hull(N, d, col, tag, grp, meta, bc, br):
    """a convex solid: everything on the inner side of a few planes N.p <= d"""
    PR.append(("hull", np.array(N, float), np.array(d, float), np.array(col, float), tag, grp, dict(meta or {}, bc=np.array(bc, float), br=br)))


def obox(c, axes, half, col, tag="", grp="out", meta=None):
    """a box turned any way: centre, three axes, three half sizes"""
    A, c, half = np.array(axes, float), np.array(c, float), np.array(half, float)
    hull(np.vstack([A, -A]), np.concatenate([A @ c + half, -(A @ c) + half]), col, tag, grp, meta, c, float(np.linalg.norm(half)))


def camera():
    y, p = math.radians(YAW), math.radians(PITCH)
    f = np.array([math.sin(y) * math.cos(p), math.sin(p), math.cos(y) * math.cos(p)])
    r = np.cross([0, 1.0, 0], f)
    r /= np.linalg.norm(r)
    return f, r, np.cross(f, r), (W / 2) / math.tan(math.radians(FOV / 2))


CF, CR, CU, FOC = camera()


def sdrr(x, y, grow=0.0):
    """distance to the window's rounded edge: negative inside the opening"""
    qx = np.abs(x - (WX0 + WX1) / 2) - (WX1 - WX0) / 2 + WRAD
    qy = np.abs(y - (WY0 + WY1) / 2) - (WY1 - WY0) / 2 + WRAD
    return np.hypot(np.maximum(qx, 0), np.maximum(qy, 0)) + np.minimum(np.maximum(qx, qy), 0) - WRAD - grow


def cabin():
    """the inside of the car: the window wall, two facing benches, a little table with a can of coffee and a present,
    curtains tied back; and, for the reflection in the glass, the other side of the aisle"""
    box((-4, -0.1, -2.9), (5, 0, 0.08), (0.16, 0.13, 0.11), "floor")
    box((-4, 2.2, -2.9), (5, 2.3, 0.08), (0.72, 0.68, 0.58), "ceil")
    box((-4, 0, 0), (5, 2.2, 0.08), CREAM, "wall")
    box((-4, 0, -2.98), (5, 2.2, -2.9), CREAM, "farwall")
    box((-4, 0.765, -0.065), (5, 0.80, 0), ALU, "sill")
    box((-4, 0, -0.10), (5, 0.30, 0), (0.22, 0.20, 0.19), "heater")
    for z0, z1 in ((-0.98, -0.06), (-2.84, -1.92)):                                    # benches: ours, and across the aisle
        for xb, d in ((-0.36, 1), (1.34, -1)):
            box((xb, 0.42, z0), (xb + 0.14, 1.10, z1), SEAT, "seat")
            cyl(2, (xb + 0.07, 1.10, (z0 + z1) / 2), 0.07, (z1 - z0) / 2, SEAT, "seat")
            x0, x1 = (xb + 0.14, xb + 0.60) if d > 0 else (xb - 0.46, xb)
            box((x0, 0.22, z0), (x1, 0.42, z1), SEAT, "seat")
            ell(((x0 + x1) / 2, 0.42, (z0 + z1) / 2), (0.23, 0.05, (z1 - z0) / 2), SEAT, "seat")
            box((x0 + 0.03, 0, z0 + 0.04), (x1 - 0.03, 0.22, z1 - 0.04), (0.10, 0.09, 0.09), "")
    box((0.17, 0.772, -0.30), (0.75, 0.80, 0), (0.46, 0.29, 0.15), "table")            # the table under the window
    box((0.165, 0.765, -0.305), (0.755, 0.79, 0), (0.35, 0.34, 0.34), "trim")
    box((0.44, 0.60, -0.20), (0.48, 0.77, 0), (0.25, 0.24, 0.24), "")
    cx, cy, cz = CAN                                                                   # a can of hot coffee
    cyl(1, (cx, cy + 0.052, cz), 0.027, 0.052, (0.80, 0.56, 0.18), "can")
    cyl(1, (cx, cy + 0.105, cz), 0.023, 0.0015, (0.70, 0.70, 0.72), "cantop", "deco")
    gx0, gx1, gz0, gz1, gh = 0.50, 0.66, -0.23, -0.10, 0.095                           # a small present
    box((gx0, 0.80, gz0), (gx1, 0.80 + gh, gz1), (0.62, 0.05, 0.06), "gift")
    e, mx, mz, top, GOLD = 0.004, (gx0 + gx1) / 2, (gz0 + gz1) / 2, 0.80 + gh, (1.0, 0.74, 0.22)
    box((mx - 0.019, 0.80, gz0 - e), (mx + 0.019, top + e, gz1 + e), GOLD, "ribbon", "deco")                   # ribbon, both ways round
    box((gx0 - e, 0.80, mz - 0.019), (gx1 + e, top + e, mz + 0.019), GOLD, "ribbon", "deco")
    for d in (-1, 1):                                                                  # and a bow: two loops, a knot, two tails
        ell((mx + d * 0.040, top + 0.030, mz), (0.036, 0.026, 0.020), GOLD, "bow", "deco")
        ell((mx + d * 0.040, top + 0.030, mz - 0.004), (0.019, 0.012, 0.020), (0.45, 0.26, 0.05), "bowin", "deco")
        obox((mx + d * 0.034, top + 0.006, mz - 0.046), [(math.cos(d * 0.9), 0, math.sin(d * 0.9)), UP, (-math.sin(d * 0.9), 0, math.cos(d * 0.9))],
             (0.010, 0.004, 0.034), GOLD, "ribbon", "deco")
    ell((mx, top + 0.024, mz - 0.004), (0.015, 0.017, 0.018), GOLD, "ribbon", "deco")
    CUR = (0.80, 0.62, 0.36)                                                           # curtains, tied back each side
    for x0, d in ((WX1 + 0.108, 1), (WX0 - 0.108, -1)):
        for k in range(4):
            cyl(1, (x0 + d * 0.047 * k, 1.36, -0.055 - 0.012 * (k % 2)), 0.034, 0.31, CUR, "curtain")
            cyl(1, (x0 + d * (0.058 * k - 0.012), 0.925, -0.058 - 0.012 * (k % 2)), 0.038, 0.105, CUR, "curtain")
        box((x0 - 0.045 if d > 0 else x0 - 0.185, 1.025, -0.105), (x0 + 0.185 if d > 0 else x0 + 0.045, 1.06, -0.02), (0.75, 0.56, 0.22), "tie", "deco")
    cyl(0, (0.2, 1.685, -0.055), 0.012, 1.5, (0.75, 0.58, 0.28), "rail", "deco")
    for x in (-0.9, 0.7, 2.3):                                                         # ceiling lamps, two rows
        for z in (-0.75, -2.15):
            ell((x, 2.16, z), (0.17, 0.05, 0.17), (1, 1, 1), "lampglass", "lamp")
    for x in (-0.36 + 0.07, 1.34 + 0.07):                                              # grab poles across the aisle
        cyl(1, (x, 1.6, -1.92), 0.018, 0.6, (0.75, 0.75, 0.78), "rail", "deco")


LAMPS = [np.array([x, 2.05, z]) for x in (-0.9, 0.7, 2.3) for z in (-0.75, -2.15)]


def fairy():
    """a string of bulbs pinned round the window frame: up the left side, over the top, down the right"""
    g = 0.062
    x0, x1, y0, y1, r = WX0 - g, WX1 + g, WY0 + 0.03, WY1 + g, WRAD + g
    pts = [(x0, y) for y in np.arange(y0, y1 - r, 0.012)]
    pts += [(x0 + r - r * math.cos(a), y1 - r + r * math.sin(a)) for a in np.linspace(0, math.pi / 2, 24)]
    pts += [(x, y1) for x in np.arange(x0 + r, x1 - r, 0.012)]
    pts += [(x1 - r + r * math.sin(a), y1 - r + r * math.cos(a)) for a in np.linspace(0, math.pi / 2, 24)]
    pts += [(x1, y) for y in np.arange(y1 - r, y0, -0.012)]
    pts = np.array(pts)
    run = np.concatenate([[0], np.cumsum(np.hypot(*np.diff(pts, axis=0).T))])
    n = music.NLIGHTS                                                                  # one bulb for every note of the last phrase
    k = (np.arange(n) + 0.5) * run[-1] / n
    xy = np.stack([np.interp(k, run, pts[:, 0]), np.interp(k, run, pts[:, 1])], 1)
    wire = np.stack([pts[::3, 0], pts[::3, 1] + 0.006 * np.sin(run[::3] / 0.098 * 2 * math.pi), np.full(len(pts[::3]), -0.012)], 1)
    return np.column_stack([xy, np.full(n, -0.022)]), np.array([GOLDS[i % len(GOLDS)] for i in range(n)]), wire


GOLDS = [(1.0, 0.74, 0.36), (1.0, 0.66, 0.28), (1.0, 0.80, 0.46), (1.0, 0.58, 0.22), (1.0, 0.76, 0.40)]
BULB, BCOL, WIRE = fairy()
NB = len(BULB)
T_ON = np.array(music.FAIRY)               # each bulb comes on with its note
T_OFF = music.T_DARK + 0.55 + (NB - 1 - np.arange(NB)) * 0.02      # and in the tunnel they go out again


# ---------------------------------------------------------------- the land outside
LIGHTS, SPRITES, HALOS, LINES = [], [], [], []   # lamps that light the snow; bulbs; glows; wires


TON = [-99.0]                              # things made while this is set stay dark until that second: a note of the tune


def light(p, col, k=1.0, blink=0):
    LIGHTS.append((np.array(p, float), np.array(col, float) * k, blink, TON[0]))


def sprite(p, col, k=1.0, blink=3):
    SPRITES.append((np.array(p, float), np.array(col, float) * k, blink, TON[0]))


def halo(p, col, size, blink=0):
    HALOS.append((np.array(p, float), np.array(col, float), size, blink, TON[0]))


def since(ton, t):
    """a light that comes on with a note: dark before it, a flash on it, then steady"""
    d = t - np.asarray(ton, float)
    return (d >= 0) * (1 + 1.8 * np.exp(-np.maximum(d, 0) / 0.22))


NOTES = np.array([n[0] for n in music.MELODY])


def pulse(t):
    """1 on every note of the tune, dying away after it"""
    d = t - NOTES[NOTES <= t]
    return float(np.exp(-d[-1] / 0.30)) if len(d) else 0.0


def pine(c, h, r, tag="pine"):
    c = np.array(c, float)
    cyl(1, c + (0, h * 0.10, 0), 0.07 * r + 0.05, h * 0.10, (0.10, 0.07, 0.05), "", "out")
    n = 4
    for i in range(n):
        yb, ya = h * (0.14 + 0.19 * i), h * (0.50 + 0.168 * i)
        cone(c + (0, ya, 0), r * (1 - 0.19 * i), ya - yb, FIR, tag, "out")


def lamp(c, h=4.6, k=20.0, col=WARM):
    c = np.array(c, float)
    cyl(1, c + (0, h / 2, 0), 0.06, h / 2, (0.05, 0.05, 0.06), "", "out")
    ell(c + (0, h + 0.12, 0), (0.20, 0.17, 0.20), (1, 1, 1), "lampglass", "lamp")
    ell(c + (0, h + 0.30, 0), (0.24, 0.07, 0.24), SNOW, "cap", "out")
    light(c + (0, h - 0.1, 0), col, k)
    halo(c + (0, h + 0.12, 0), col, 1.0)


WALLS = [(0.30, 0.24, 0.18), (0.44, 0.40, 0.33), (0.22, 0.16, 0.12), (0.36, 0.20, 0.14), (0.40, 0.36, 0.30), (0.26, 0.22, 0.20)]
NHOUSE = [0]


def house(c, yaw, w, d, h, rh, lit=0.7, eave=False, glow=2.5):
    """a house: walls with windows painted on, a gable roof under snow, a chimney, perhaps a string of lights on the eaves"""
    c = np.array(c, float)
    U, V = np.array([math.cos(yaw), 0, math.sin(yaw)]), np.array([-math.sin(yaw), 0, math.cos(yaw)])
    seed = NHOUSE[0] = NHOUSE[0] + 1
    col = WALLS[seed % len(WALLS)]
    m = dict(c=c, U=U, V=V, w=w, d=d, h=h, seed=seed, lit=lit, col=np.array(col), ton=TON[0])
    obox(c + UP * h / 2, [U, UP, V], (w / 2, h / 2, d / 2), col, "house", "out", m)
    hu, hv, e = w / 2 + 0.45, d / 2 + 0.6, c + UP * (h - 0.05)
    s1, s2 = V * rh + UP * hv, -V * rh + UP * hv
    s1, s2 = s1 / np.linalg.norm(s1), s2 / np.linalg.norm(s2)
    top = e + UP * rh
    hull([s1, s2, -UP, U, -U], [s1 @ top, s2 @ top, -e[1], U @ e + hu, -(U @ e) + hu], SNOW, "roof", "out", m, e + UP * rh / 2, math.hypot(hu, hv) + rh)
    obox(c + U * w * 0.25 + V * d * 0.12 + UP * (h + rh * 0.8), [U, UP, V], (0.3, rh * 0.45, 0.3), (0.20, 0.15, 0.13), "chimney")
    if lit > 0:
        for sgn in (-1, 1):
            light(c + V * sgn * (d / 2 + 1.8) + UP * 1.5, WARM, glow * lit)
    if eave:
        for sgn in (-1, 1):
            for i, u in enumerate(np.arange(-hu, hu + 0.01, 0.75)):
                sprite(e + U * u + V * sgn * (hv + 0.05) + UP * (-0.12 - 0.10 * abs(math.sin(i * 1.57))), STRING[(i + seed) % 8], 1.0)
    return m


PL, FL = 8.5, 5.2                          # how far out the poles stand, and the fence
POLE_T = np.array([float(music.when(3 * b)) for b in range(16) if b != 10])        # a pole goes by on the first beat of a bar (but for the crossing's),
POST_T = np.array([float(music.when(b)) for b in list(range(48)) + list(range(48, 72, 3))])      # a fence post on every beat, with the wheels
                                                                       # (by the town, where they would crowd, one a bar)
POLE_S, POST_S = dist(POLE_T) + 0.21 * (PL + 1), dist(POST_T) + 0.21 * (FL + 1)


def poles():
    """telegraph poles beside the line, their wires dipping and rising, and a fence close to the rails. They stand
    where the train will be on the beat, so they are far apart across the fields and close together by the town"""
    ss = POLE_S
    for i, s in enumerate(ss):
        e = float(emb(s))
        base = max(0.0, e - (8.5 - 4.6) / 1.6) if e > 0.5 else 0.0
        top = e + 5.7
        p, f, n = frame(s)
        cyl(1, at(s, 8.5, (base + top) / 2), 0.13, (top - base) / 2, (0.13, 0.10, 0.09), "pole", "out")
        for dy, hw in ((-0.35, 0.85), (-0.95, 0.65)):
            obox(at(s, 8.5, top + dy), [f, UP, n], (0.06, 0.06, hw), (0.12, 0.10, 0.09), "arm")
            obox(at(s, 8.5, top + dy + 0.085), [f, UP, n], (0.075, 0.03, hw), SNOW, "cap")
        ell(at(s, 8.5, top + 0.03), (0.16, 0.08, 0.16), SNOW, "cap", "out")
        if i:                                                                          # three wires to the pole before
            k = np.linspace(0, 1, 1600)
            sk = ss[i - 1] + (s - ss[i - 1]) * k
            for dl, dy in ((-0.75, -0.30), (0.75, -0.30), (0.5, -0.90)):
                LINES.append(at(sk, 8.5 + dl)[:, :] + UP * (emb(sk) + 5.7 + dy - 0.05 * (s - ss[i - 1]) * k * (1 - k))[:, None])
    for s in POST_S:
        e = float(emb(s))
        box(at(s, FL, e - 0.2) - (0.10, 0, 0.10), at(s, FL, e + 1.40) + (0.10, 0, 0.10), (0.34, 0.25, 0.17), "post", "out")
        box(at(s, FL, e + 1.40) - (0.13, 0, 0.13), at(s, FL, e + 1.52) + (0.13, 0, 0.13), SNOW, "cap", "out")
    sk = np.arange(POST_S[0], POST_S[-1], 0.05)
    for h in (0.70, 1.15):
        LINES.append(at(sk, FL) + UP * (emb(sk) + h)[:, None])


def embankment():
    for sa in np.arange(206.0, 470.0, 8.0):
        sb, sm = sa + 8.0, sa + 4.0
        p, f, n = frame(sm)
        e, de = float(emb(sm)), float(emb(sb) - emb(sa)) / 8.0
        edge = p + n * 4.9 + UP * e
        along, down = f + UP * de, n * 1.6 - UP
        ns = np.cross(down, along)
        ns = ns / np.linalg.norm(ns) * np.sign(np.cross(down, along)[1])
        nt = UP - f * de
        nt /= np.linalg.norm(nt)
        pa, fa, _ = frame(sa)
        pb, fb, _ = frame(sb)
        hull([nt, ns, -fa, fb, -n, -UP], [nt @ edge, ns @ edge, -(fa @ pa), fb @ pb, -(n @ p) + 5.0, 1.0], SNOW, "emb", "out", None,
             p + n * 6 + UP * e / 2, 16.0 + e)


XZ = 8.6                                   # the crossing's signals stand this far out
SC = float(dist(music.T_BELL)) + 0.21 * (XZ + 1) - 3.3      # the level crossing: its near signal is at the window on the bell's beat
RED = (1.0, 0.06, 0.03)


def crossing():
    """a road over the line: two signal posts with their X and a pair of red lamps taking turns, a barrier down,
    and one car waiting behind it with its headlights on"""
    for sx, grp in ((3.3, 1), (-3.3, 2)):
        x, z = SC + sx, XZ
        cyl(1, (x, 2.3, z), 0.085, 2.3, (0.9, 0.75, 0.1), "xpost", "out")
        ell((x, 4.66, z), (0.12, 0.06, 0.12), SNOW, "cap", "out")
        for a in (0.60, -0.60):
            ca, sa = math.cos(a), math.sin(a)
            obox((x, 4.00, z - 0.11), [(ca, sa, 0), (-sa, ca, 0), (0, 0, 1)], (1.00, 0.13, 0.03), (1.0, 0.82, 0.05), "xbuck")
        box((x - 0.50, 2.86, z - 0.05), (x + 0.50, 2.96, z + 0.05), (0.05, 0.05, 0.05), "", "out")
        for j, dx in enumerate((-0.40, 0.40)):
            g = 1 + (j + grp) % 2
            ell((x + dx, 2.91, z), (0.17, 0.17, 0.17), (1, 1, 1), "xlamp", "lamp", dict(blink=g))
            light((x + dx, 2.2, z - 2.2), RED, 9.0, g)
            halo((x + dx, 2.91, z), (1.0, 0.10, 0.04), 0.42, g)
        box((x - 0.2, 0, z + 0.5), (x + 0.2, 1.25, z + 0.9), (0.85, 0.72, 0.1), "xpost", "out")
    box((SC - 3.1, 1.02, 9.26), (SC + 3.1, 1.13, 9.36), (1.0, 0.82, 0.05), "boom", "out")
    for p, k in (((SC, 2.2, 3.0), 12.0), ((SC, 3.2, 7.0), 28.0), ((SC - 9, 3.5, 13.0), 40.0), ((SC + 9, 3.5, 13.0), 40.0), ((SC, 4.5, 24.0), 75.0),
                 ((SC, 6.0, 44.0), 130.0)):
        light(p, RED, k, 3)                                                            # the red the lamps throw over the snow, on every ding
    cx = SC - 1.0                                                                      # the car
    box((cx - 0.85, 0.28, 11.8), (cx + 0.85, 0.98, 15.8), (0.55, 0.12, 0.10), "car", "out")
    box((cx - 0.78, 0.98, 12.9), (cx + 0.78, 1.52, 15.3), (0.05, 0.06, 0.09), "carwin", "out")
    box((cx - 0.80, 1.52, 12.85), (cx + 0.80, 1.64, 15.35), SNOW, "cap", "out")
    for dx in (-0.58, 0.58):
        ell((cx + dx, 0.70, 11.80), (0.15, 0.11, 0.05), (1, 1, 1), "headlamp", "lamp")
        halo((cx + dx, 0.70, 11.76), (1.0, 0.93, 0.74), 1.2)
        cyl(0, (cx + dx * 1.3, 0.30, 12.6), 0.30, 0.11, (0.03, 0.03, 0.03), "", "out")
    light((cx, 0.9, 9.8), (1.0, 0.93, 0.74), 7.0)
    light((cx, 0.6, 7.0), (1.0, 0.93, 0.74), 3.0)
    for z in (19.0, 46.0, 78.0, 118.0):                                                # lamps along the road, going away
        lamp((SC + 3.6, 0, z), 4.8, 10.0)
    house((SC + 13, 0, 31), 0.1, 9, 6.5, 3.0, 2.2, 0.8, True)
    house((SC - 15, 0, 52), -0.2, 10, 6.5, 3.1, 2.3, 0.6)
    house((SC + 12, 0, 70), 0.0, 9, 6, 5.6, 2.2, 0.7)
    house((SC - 12, 0, 95), 0.3, 9, 6, 3.0, 2.2, 0.5)


def fields():
    """the dark country first: pines in clumps, a barn; then a village with lit windows"""
    rng = np.random.default_rng(11)
    for cs, cl, n, spread in ((8, 30, 5, 9), (34, 22, 4, 6), (40, 62, 9, 16), (-12, 48, 6, 12), (66, 36, 4, 7), (78, 95, 10, 22), (20, 120, 12, 26),
                              (112, 100, 9, 18), (150, 92, 8, 16), (176, 26, 3, 5), (226, 40, 5, 8), (238, 78, 8, 14), (170, 140, 12, 25)):
        for _ in range(n):
            s, l = cs + rng.normal() * spread, max(cl + rng.normal() * spread * 0.6, 13)
            pine(at(s, l), rng.uniform(5.5, 10.5), rng.uniform(1.7, 2.6))
    house((57, 0, 58), 0.25, 11, 7, 3.6, 2.8, 0.0)                                     # a dark barn
    notes = [n for n in music.MELODY if n[3] in ("fields", "village", "crossing")][4:]
    far = [150, 105, 80]                                                               # first, far off, three windows: one a note
    near = [(56, 0.2, 10, 7, 3.0, False), (34, 0.10, 9, 6.5, 3.0, True), (52, -0.25, 10, 7, 5.6, False), (27, 0.05, 9, 6.5, 3.0, True),
            (43, 0.30, 10, 6.5, 3.1, True), (30, -0.10, 8.5, 6, 3.0, True), (50, 0.2, 10, 7, 5.6, True),
            (62, -0.3, 9, 6.5, 3.0, False), (47, 0.0, 10, 7, 3.2, True), (78, 0.4, 9, 6, 3.0, False), (56, 0.1, 9, 6.5, 5.6, True),
            (40, -0.2, 10, 7, 3.1, True), (70, 0.2, 9, 6, 3.0, False), (50, 0.0, 9, 6.5, 3.0, True), (84, 0.3, 10, 7, 5.6, False),
            (44, -0.1, 9, 6, 3.0, True), (64, 0.2, 10, 7, 3.1, False)]
    for i, (tn, beats, name, part, beat) in enumerate(notes):                          # then the village: every note of the tune
        TON[0] = tn                                                                    # lights a house as it comes to the window
        if i < len(far):
            sprite((float(dist(tn)) + 0.40 * far[i], 2.5, far[i]), WARM, 1.6, 0)
            halo((float(dist(tn)) + 0.40 * far[i], 2.5, far[i]), WARM, 1.6)
            continue
        l, yaw, w, d, h, eave = near[(i - len(far)) % len(near)]
        sx = float(dist(tn)) + 0.42 * (l + 1)
        if abs(sx - SC) > 11:                                                          # not on the crossing's road
            house((sx, 0, l), yaw, w, d, h, 2.3, 0.95, eave, 3.5)
    TON[0] = -99.0
    for s_, l in ((100, 92), (128, 100), (150, 96)):                                   # a few that were lit already, farther back
        house((s_, 0, l), 0.2, 10, 7, 3.1, 2.3, 0.45)
    for bar in range(4, 8):                                                            # street lamps: one on the last beat of each bar
        lamp((float(dist(music.when(3 * bar + 2))) + 0.21 * 22, 0, 21), 4.6, 9.0)
    sm = float(dist(music.when(20))) + 4.0
    for y, r in ((0.42, 0.46), (1.05, 0.33), (1.52, 0.22)):                            # somebody built a snowman
        ell((sm, y, 17.5), (r, r, r), (0.92, 0.95, 1.0), "snowman", "out")


TOWN = at(312.0, 50.0)                     # the foot of the big tree in the square
BIG = [(1.6, 4.6, 6.4), (4.3, 3.9, 8.9), (7.0, 3.1, 11.2), (9.5, 2.3, 13.3), (11.8, 1.45, 15.2)]


def big_r(y):
    return max([rb * (ya - y) / (ya - yb) for yb, rb, ya in BIG if yb <= y <= ya] + [0.0])


def town():
    """a small town lit up for Christmas: a big tree in the square, strings of lights out to the lamp posts,
    houses round it, a red gate, a few people"""
    C = TOWN
    _, f, n = frame(318.0)
    rng = np.random.default_rng(21)
    cyl(1, C + UP * 1.0, 0.35, 1.0, (0.12, 0.08, 0.06), "", "out")
    for yb, rb, ya in BIG:
        cone(C + UP * ya, rb, ya - yb, (0.03, 0.13, 0.07), "bigfir", "out")
    a, y, i = 0.0, 1.9, 0
    while y < 14.9:                                                                    # its lights: a spiral, all the way up
        r = max(big_r(y), 0.3) + 0.12
        sprite(C + (r * math.cos(a), y + 0.1 * math.sin(i * 2.4), r * math.sin(a)), STRING[i % 8], 1.25)
        da = 0.62 / math.hypot(r, 1.5 / (2 * math.pi))
        a, y, i = a + da, y + 1.5 * da / (2 * math.pi), i + 1
    sprite(C + UP * 15.75, (1.0, 0.85, 0.45), 5.0, 9)                                  # the star
    halo(C + UP * 15.75, (1.0, 0.80, 0.40), 1.3)
    halo(C + UP * 7.0, (1.0, 0.70, 0.34), 9.0)
    light(C + n * -5 + UP * 5.0, WARM, 42.0)
    light(C + n * 5 + UP * 5.0, WARM, 26.0)
    light(C + f * 5 + UP * 5.0, WARM, 26.0)
    light(C + f * -5 + UP * 5.0, WARM, 26.0)
    for k in range(7):                                                                 # lamp posts round the square
        b = k * 2 * math.pi / 7 + 0.3
        q = C + (f * math.cos(b) + n * math.sin(b)) * 15.5
        lamp(q, 5.2, 9.0)
        for j in range(1, 15):                                                         # and a string of bulbs to each
            u = j / 15
            sprite(mix(C + UP * 12.2, q + UP * 5.2, u) - UP * 4.2 * u * (1 - u), STRING[(j + k) % 8], 1.0)
    ring = []
    for k in range(13):                                                                # houses round the square, open towards the line
        b = -math.pi / 2 + (k - 6) * 0.42
        if abs(k - 6) < 2:
            continue
        ring.append((b, 27.0 + rng.uniform(-1, 4)))
    for k in range(11):
        ring.append((math.pi / 2 + (k - 5) * 0.50 + rng.uniform(-0.1, 0.1), 28.0 + rng.uniform(0, 5)))
    for k in range(26):
        ring.append((rng.uniform(0, 2 * math.pi), rng.uniform(44, 100)))
    for b, r in ring:
        q = C + (f * math.cos(b) + n * math.sin(b)) * r
        if (q - at(318, 0)) @ n < 21:                                                  # not on the embankment
            continue
        yaw = math.atan2((C - q)[2], (C - q)[0]) + math.pi / 2 + rng.uniform(-0.2, 0.2)
        two = rng.random() < 0.4
        house(q, yaw, rng.uniform(8, 11), rng.uniform(6, 7.5), 5.6 if two else 3.1, 2.4, rng.uniform(0.75, 1.0), rng.random() < (0.75 if r < 40 else 0.35), 3.0)
    g = C - n * 21.0                                                                   # the gate, at the square's open side
    for sgn in (-1, 1):
        cyl(1, g + f * 2.3 * sgn + UP * 2.4, 0.22, 2.4, (0.72, 0.11, 0.07), "gate", "out")
    obox(g + UP * 4.95, [f, UP, n], (3.5, 0.20, 0.26), (0.72, 0.11, 0.07), "gate")
    obox(g + UP * 5.20, [f, UP, n], (3.6, 0.06, 0.32), SNOW, "cap")
    obox(g + UP * 3.95, [f, UP, n], (2.7, 0.14, 0.16), (0.72, 0.11, 0.07), "gate")
    light(g - n * 2.5 + UP * 3.0, WARM, 7.0)
    for k in range(9):                                                                 # people
        b, r = rng.uniform(0, 2 * math.pi), rng.uniform(5.5, 12)
        q = C + (f * math.cos(b) + n * math.sin(b)) * r
        cyl(1, q + UP * 0.7, 0.24, 0.7, [(0.10, 0.08, 0.10), (0.30, 0.06, 0.06), (0.06, 0.10, 0.22)][k % 3], "", "out")
        ell(q + UP * 1.55, (0.17, 0.19, 0.17), (0.55, 0.40, 0.32), "", "out")
    for k in range(30):                                                                # pines about the town
        b, r = rng.uniform(0, 2 * math.pi), rng.uniform(36, 120)
        q = C + (f * math.cos(b) + n * math.sin(b)) * r
        if (q - at(318, 0)) @ n > 20:
            pine(q, rng.uniform(6, 11), rng.uniform(1.8, 2.7))
    for k in range(70):                                                                # and lights far away on the hills
        b, r = rng.uniform(0.2, math.pi - 0.2), rng.uniform(140, 900)
        sprite(C + (f * math.cos(b) + n * math.sin(b)) * r + UP * (r * 0.02 * rng.random()), mix(WARM, (1, 0.9, 0.8), rng.random()), 0.55, 0)


def build():
    """the cabin's primitives, then the world's"""
    global PR
    PR = []
    cabin()
    cab = PR
    PR = []
    box((-3000, -6, -3000), (4000, 0, 4000), SNOW, "snow", "out")
    for part in (poles, embankment, fields, crossing, town):
        part()
    world, PR = PR, []
    return cab, world


# ---------------------------------------------------------------- rays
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


def shadowed(O, D, far, things):
    D = fix(D)
    out = np.zeros(len(O), bool)
    for pr in things:
        out |= hit(pr, O, D) < far
    return out


def cast(prims, O, D, skip=()):
    """the nearest thing along every ray: distance, point, normal, which primitive"""
    T, ID = np.full(len(D), INF), np.full(len(D), -1)
    for k, pr in enumerate(prims):
        if pr[5] in skip:
            continue
        t = hit(pr, O, D)
        ID = np.where(t < T, k, ID)
        T = np.minimum(T, t)
    P = O + D * np.minimum(T, 6000.0)[:, None]
    N = np.zeros_like(P)
    for k in np.unique(ID[ID >= 0]):
        m = ID == k
        N[m] = normal(prims[k], P[m])
    return T, P, N, ID


def project(p):
    """cabin points -> pixel x, y, distance from the eye, and whether they are in front of it"""
    v = np.atleast_2d(p) - EYE
    zc = v @ CF
    z = np.maximum(zc, 1e-3)
    return W / 2 + FOC * (v @ CR) / z, H / 2 - FOC * (v @ CU) / z, np.linalg.norm(v, axis=1), zc > 0.05


def pointlight(S, P, N, things, wrap=0.0, soft=0.3):
    """a lamp that never moves: its light on every pixel, shadows and all, worked out once"""
    L = S - P
    d = np.linalg.norm(L, axis=1)
    L = L / d[:, None]
    e = np.clip(((N * L).sum(1) + wrap) / (1 + wrap), 0, 1) / (soft + d * d)
    if things is not None:
        m = e > 1e-4
        e[m] *= ~shadowed(P[m] + N[m] * 4e-3, L[m], d[m] - 0.05, things)
    return e


def occlusion(P, N, things, rng, n=14, reach=0.45):
    """soft dark in the corners: short random rays from every pixel, count how many escape"""
    free = np.zeros(len(P))
    for _ in range(n):
        d = rng.normal(size=P.shape)
        d /= np.linalg.norm(d, axis=1, keepdims=True)
        d = fix(d * np.sign((d * N).sum(1))[:, None] * 0.75 + N * 0.5)
        d /= np.linalg.norm(d, axis=1, keepdims=True)
        free += ~shadowed(P + N * 4e-3, d, reach, things)
    return free / n


def glow(S, P, N, reach=0.9):
    """the small light of one bulb on what is near it"""
    L = S - P
    d2 = (L * L).sum(1)
    e = np.clip((N * L).sum(1) / np.sqrt(d2 + 1e-9) * 0.75 + 0.25, 0, 1) / (0.006 + d2)
    return (e * np.clip(1 - d2 / reach ** 2, 0, 1)).astype(np.float32)


# ---------------------------------------------------------------- the cabin, frozen
def paint_in(P, N, A, TAG):
    """the cabin's surfaces: wall panels, moquette, the head cloths, the can's label, wrapping paper. Colour, and own light"""
    A = A.copy()
    EM = np.zeros_like(A)
    x, y, z = P.T
    cell = hash01(np.floor(x * 60) + np.floor(y * 60) * 7 + np.floor(z * 60) * 3)
    m = TAG == "wall"
    A[m & (y < 0.765)] = np.array([0.40, 0.25, 0.13]) * (0.85 + 0.25 * hash01(np.floor(x / 0.035)))[m & (y < 0.765), None]
    A[m & (y < 0.765) & (frac(x / 0.62 + 0.3) < 0.02)] *= 0.5
    A[m & (y > 1.72)] *= 0.86
    A[m & (np.abs(frac((x - 0.86) / 1.27) - 0.0) < 0.006)] *= 0.7                      # seams at the pillars
    m = TAG == "heater"
    A[m & (frac(y / 0.03) < 0.45)] *= 0.35
    m = TAG == "seat"                                                                 # moquette: a small woven check
    A[m] *= (0.72 + 0.5 * ((frac(y / 0.022 + z / 0.022) < 0.5) ^ (frac(x / 0.022 - z / 0.022) < 0.5)) * 0.6 + 0.25 * cell)[m, None]
    edge = 1.035 + 0.014 * np.abs(np.sin(z * math.pi / 0.06))                          # the head cloth: a narrow folded strip
    c = m & (y > edge) & (z > -0.62)                                                                # over the top of the seat back, lace-edged
    lace = (y < edge + 0.030) & (np.hypot(frac(z / 0.015) - 0.5, frac((y - edge) / 0.015) - 0.5) < 0.30)
    A[c & ~lace] = np.array(COVER) * 0.26 * (0.90 + 0.10 * (frac(z / 0.11) < 0.5))[c & ~lace, None]
    m = TAG == "table"
    A[m] *= (0.82 + 0.3 * hash01(np.floor(z / 0.012)))[m, None]
    m = TAG == "can"                                                                  # gold, a dark band, a red roundel
    h = (y - CAN[1]) / 0.104
    A[m & ((h < 0.07) | (h > 0.93))] = (0.72, 0.72, 0.75)
    A[m & (h > 0.30) & (h < 0.74)] = (0.16, 0.07, 0.04)
    A[m & (np.hypot((x - CAN[0]) / 0.016 + 0.2, (h - 0.52) / 0.15) < 1) & (z < CAN[2])] = (0.80, 0.14, 0.08)
    A[m & (np.abs(h - 0.52) < 0.03) & (z < CAN[2]) & (np.abs(x - CAN[0] + 0.003) < 0.012)] = (0.95, 0.90, 0.75)
    m = TAG == "gift"
    q = np.where(np.abs(N[:, 1]) > 0.5, z, y)
    A[m] *= (0.86 + 0.22 * (np.hypot(frac(x / 0.032) - 0.5, frac(q / 0.032) - 0.5) < 0.2))[m, None]   # small dots in the paper
    m = TAG == "curtain"
    A[m] *= (0.86 + 0.16 * (frac(y / 0.016) < 0.5))[m, None]
    m = TAG == "farwall"                                                              # the windows on the other side: night
    wx = (frac((x - WX0 + 0.125) / 1.27) - 0.5) * 1.27
    A[m & (np.abs(wx) < 0.51) & (y > WY0) & (y < WY1)] = (0.02, 0.03, 0.07)
    A[m & (y < 0.765)] = (0.40, 0.25, 0.13)
    m = TAG == "ceil"
    A[m] *= (0.9 + 0.1 * (frac(z / 0.4) < 0.5))[m, None]
    EM[TAG == "lampglass"] = AMBER * 2.6
    return A, EM


BAKEV = 7


class Cab:
    """what the camera sees of the cabin, once: for every pixel a point, a normal, a colour, and the light each lamp gives it"""

    def __init__(self, prims):
        key = hashlib.md5(pickle.dumps((BAKEV, [(p[0], p[1], p[2], p[4], p[5]) for p in prims], EYE, YAW, PITCH, FOV, W, H, BULB,
                                        (WX0, WX1, WY0, WY1, WRAD, GZ)))).hexdigest()[:12]
        path = os.path.join(tempfile.gettempdir(), f"night-train-{key}.pkl")
        if os.path.exists(path):
            self.__dict__.update(pickle.load(open(path, "rb")))
            return
        rng = np.random.default_rng(3)
        ys, xs = np.mgrid[0:H, 0:W]
        D = CF + ((xs.ravel() + 0.5 - W / 2) / FOC)[:, None] * CR - ((ys.ravel() + 0.5 - H / 2) / FOC)[:, None] * CU
        D = fix(D / np.linalg.norm(D, axis=1, keepdims=True))
        T, P, N, ID = cast(prims, EYE, D)
        TAG = np.array([p[4] for p in prims] + [""], dtype=object)[ID]
        A = np.array([p[3] for p in prims] + [np.zeros(3)])[ID]
        # the window: where a ray meets the wall inside the rounded opening it goes on to the glass, or hits the reveal
        s0, s1 = (0 - EYE[2]) / D[:, 2], (GZ - EYE[2]) / D[:, 2]
        sd0 = sdrr(EYE[0] + D[:, 0] * s0, EYE[1] + D[:, 1] * s0)
        GU, GV = EYE[0] + D[:, 0] * s1, EYE[1] + D[:, 1] * s1
        sd1 = sdrr(GU, GV)
        thru = (TAG == "wall") & (np.abs(P[:, 2]) < 1e-4) & (sd0 < 0)
        GLASS = thru & (sd1 < 0)
        rev = thru & ~GLASS
        k = (sd0 / (sd0 - sd1 - 1e-9))[rev, None]
        P[rev] = (EYE + D * s0[:, None])[rev] * (1 - k) + (EYE + D * s1[:, None])[rev] * k
        e = 1e-3
        gx = sdrr(P[rev, 0] + e, P[rev, 1]) - sdrr(P[rev, 0] - e, P[rev, 1])
        gy = sdrr(P[rev, 0], P[rev, 1] + e) - sdrr(P[rev, 0], P[rev, 1] - e)
        N[rev] = np.stack([-gx, -gy, np.zeros_like(gx)], 1) / np.hypot(gx, gy)[:, None]
        TAG[rev], A[rev] = "reveal", (0.20, 0.20, 0.22)
        sash = (TAG == "wall") & (np.abs(P[:, 2]) < 1e-4) & (sd0 >= 0) & (sd0 < 0.030)
        TAG[sash], A[sash] = "sash", ALU
        TAG[GLASS] = "glass"
        ALB, EM = paint_in(P, N, A, TAG)
        solid = [p for p in prims if p[5] != "lamp"]
        b = dict(D=D, T=T, P=P, N=N, TAG=TAG, ALB=ALB, EM=EM, GLASS=GLASS, GU=GU, GV=GV, SD=sd1)
        b["lamp"] = sum(pointlight(S, P, N, solid if abs(S[0] - 0.7) < 0.1 else None, wrap=0.25, soft=0.6) for S in LAMPS)
        b["wl"] = pointlight(np.array([0.21, 1.25, 0.55]), P, N, None, wrap=0.5, soft=0.35)
        b["ao"] = occlusion(P, N, solid, rng)
        b["bulbs"] = np.stack([glow(s, P, N) for s in BULB])
        # the glass also shows the cabin behind us: send each ray back off it, once
        g = np.flatnonzero(GLASS)
        G = EYE + D[g] * s1[g, None]
        Dr = D[g] * (1, 1, -1)
        T2, P2, N2, ID2 = cast(prims, G, Dr)
        TAG2 = np.array([p[4] for p in prims] + [""], dtype=object)[ID2]
        A2, EM2 = paint_in(P2, N2, np.array([p[3] for p in prims] + [np.zeros(3)])[ID2], TAG2)
        E2 = sum(pointlight(S, P2, N2, None, wrap=0.3, soft=0.6) for S in LAMPS)
        A2[TAG2 == "farwall"] *= 0.25
        b["REFL"] = A2 * E2[:, None] * AMBER * 1.6 + EM2
        pickle.dump(b, open(path, "wb"), protocol=4)
        self.__dict__.update(b)


# ---------------------------------------------------------------- the land, frame by frame
def sky(D):
    """night sky by direction: a low moon in thin cloud, stars, far snowy mountains, nearer dark hills"""
    el, az = np.arcsin(np.clip(D[:, 1], -1, 1)), np.arctan2(D[:, 0], D[:, 2])
    c = mix(np.array([0.050, 0.075, 0.165]), np.array([0.010, 0.018, 0.055]), np.clip(el / 0.5, 0, 1)[:, None] ** 0.6)
    ang = np.arccos(np.clip(D @ MOON, -1, 1))
    cl = 0.6 * vnoise(az * 4.0 + 3, el * 20.0) + 0.4 * vnoise(az * 10 + 7, el * 44.0)
    cloud = smooth(0.50, 0.80, cl) * smooth(0.03, 0.12, el)
    star = (hash01(np.floor(az * 170) + np.floor(el * 170) * 131.0) > 0.988) * (1 - cloud) * (el > 0.05)
    c += star[:, None] * (0.25 + 0.6 * hash01(np.floor(az * 170) * 3.3 + np.floor(el * 170)))[:, None] * np.array([0.8, 0.85, 1.0])
    c += cloud[:, None] * (np.array([0.035, 0.05, 0.09]) + np.array([0.26, 0.28, 0.34]) * np.exp(-ang / 0.22)[:, None])
    c += np.exp(-ang / 0.045)[:, None] * np.array([0.42, 0.46, 0.56]) * 0.7 + np.exp(-ang / 0.20)[:, None] * np.array([0.10, 0.13, 0.20]) * 0.5
    disk = smooth(MOONR * 1.12, MOONR * 0.82, ang)[:, None]
    c = c * (1 - disk) + disk * np.array([1.9, 1.8, 1.5]) * (0.80 + 0.2 * vnoise(az * 160, el * 160))[:, None]
    ridge = lambda a: (0.066 + 0.072 * (1 - np.abs(np.sin(a * 2.3 + 0.7))) ** 1.4 + 0.034 * (1 - np.abs(np.sin(a * 5.3 + 2.0)))
                       + 0.007 * np.sin(a * 23.0 + 1.0))
    r1 = ridge(az)
    m = el < r1
    az2 = az + (r1 - el) * 0.9                                                         # the ridges run down slantwise
    lit = smooth(-0.0015, 0.0015, ridge(az2 + 0.01) - ridge(az2 - 0.01))               # the faces that look at the moon
    rock = mix(np.array([0.040, 0.055, 0.115]), np.array([0.200, 0.250, 0.400]), (lit * (0.70 + 0.30 * vnoise(az * 60 + el * 200, el * 90)))[:, None])
    rock = mix(rock, np.array([0.024, 0.034, 0.066]), smooth(r1 - 0.035, r1 - 0.085, el)[:, None])
    c[m] = rock[m]
    tooth = 1 - 2 * np.abs(frac(az * 150 + 0.3 * hash01(np.floor(az * 150))) - 0.5)
    r2 = 0.030 + 0.016 * (np.sin(az * 5.0 + 4.0) + 0.5 * np.sin(az * 13.0)) + 0.010 * tooth * (0.4 + hash01(np.floor(az * 150) + 7))
    m = el < r2
    c[m] = np.array([0.012, 0.019, 0.034]) + (hash01(np.floor(az * 400) + np.floor(el * 600) * 9.0)[m, None] > 0.88) * np.array([0.02, 0.028, 0.05])
    return c


MOON = np.array([math.sin(-0.20) * math.cos(0.235), math.sin(0.235), math.cos(-0.20) * math.cos(0.235)])
MOONR = 0.021
HCOL = [(1.0, 0.66, 0.26), (1.0, 0.72, 0.34), (1.0, 0.60, 0.22), (0.95, 0.80, 0.55), (1.0, 0.66, 0.26), (0.55, 0.70, 1.0)]


def paint_out(P, N, A, TAG, ID, W_, t, dist_):
    """the land's surfaces: drifted snow and the road through it, lit windows, striped posts, snow on the pines"""
    A = A.copy()
    EM = np.zeros_like(A)
    x, y, z = P.T
    near = (1 / (1 + dist_ / 50.0))
    m = TAG == "snow"
    if m.any():
        xm, zm = x[m], z[m]
        k = 0.80 + 0.30 * vnoise(xm / 7.0, zm / 5.0) * near[m] + 0.20 * vnoise(xm / 1.3, zm / 0.9) * near[m] ** 2 + 0.10 * (1 - near[m])
        k -= 0.16 * ((frac(xm / 31.0) < 0.022) | (frac(zm / 23.0 + 0.4) < 0.03)) * near[m] * (zm > 12)        # the banks between the paddies
        k -= 0.10 * (frac(zm / 0.55) < 0.3) * (zm < 3.2) * (xm < SB0)                                           # sleepers, beside the rail
        k -= 0.42 * smooth(0.60, 0.74, vnoise(xm / 1.1 + 9.0, zm / 0.7)) * (zm < 12) * (xm < SB0)                # dry grass and stones through the snow
        road = (np.abs(xm - SC) < 2.7) & (zm > -9) & (zm < 240)
        k = np.where(road, 0.55 - 0.16 * (np.abs(np.abs(xm - SC) - 1.0) < 0.28) + 0.06 * hash01(np.floor(zm * 3.0)), k)
        sq = np.hypot(xm - TOWN[0], zm - TOWN[2])
        k = np.where(sq < 20, 0.70 + 0.10 * vnoise(xm * 1.5, zm * 1.5), k)
        A[m] *= k[:, None]
    m = TAG == "emb"
    A[m] *= (0.78 + 0.25 * vnoise(x[m] / 2.0, z[m] / 2.0 + y[m]))[:, None]
    m = (TAG == "pine") | (TAG == "bigfir")
    if m.any():
        sn = hash01(np.floor(x[m] * 3.3) + np.floor(y[m] * 4.5) * 7 + np.floor(z[m] * 3.3) * 3)
        A[m] *= (0.6 + 0.8 * sn)[:, None]
        w = sn > np.where(TAG[m] == "pine", 0.40, 0.72)
        A[np.flatnonzero(m)[w]] = (0.74, 0.81, 0.95)
    m = TAG == "pole"
    A[m & (N[:, 0] < -0.55)] = (0.55, 0.60, 0.72)                                      # snow plastered on the windward side
    m = TAG == "xpost"
    A[m & (frac(y / 0.5) < 0.5)] = (0.05, 0.05, 0.05)
    for k in np.unique(ID[TAG == "xbuck"]):                                            # the X: black bands across each yellow arm
        m = ID == k
        u = np.abs((P[m] - W_[k][6]["bc"]) @ W_[k][1][0])
        A[np.flatnonzero(m)[(u > 0.46) & (u < 0.66)]] = (0.03, 0.03, 0.03)
    m = TAG == "boom"
    A[m & (frac(x / 0.62) < 0.5)] = (0.05, 0.05, 0.05)
    m = TAG == "gate"
    A[m & (y < 0.5)] = (0.06, 0.05, 0.05)
    EM[TAG == "lampglass"] = WARM * 3.0
    EM[TAG == "headlamp"] = np.array([1.0, 0.93, 0.74]) * 5.0
    for k in np.unique(ID[(TAG == "xlamp")]):
        on = blink(W_[k][6]["blink"], t)
        EM[ID == k] = np.array(RED) * (0.10 + 5.0 * on)
    for k in np.unique(ID[(TAG == "house") | (TAG == "roof")]):
        q = W_[k][6]
        m = ID == k
        v = P[m] - q["c"]
        u, d, yy = v @ q["U"], v @ q["V"], v[:, 1]
        nu = np.abs(N[m] @ q["U"]) > 0.7
        if W_[k][4] == "roof":
            c = np.tile(np.array(SNOW), (len(u), 1)) * (0.86 + 0.14 * vnoise(u * 0.8, d * 2.0))[:, None]
            c[nu] = q["col"] * 0.8
            c[(~nu) & (np.abs(d) > q["d"] / 2 + 0.42)] *= 0.72                         # the eave's edge
            A[m] = c
            continue
        a, span, face = np.where(nu, d, u), np.where(nu, q["d"], q["w"]), np.where(nu, 1 + (u > 0), 3 + (d > 0))
        n = np.maximum(np.floor(span / 2.5), 1)
        ci = np.floor((a / span + 0.5) * n)
        la = (frac((a / span + 0.5) * n) - 0.5) * span / n
        c = np.tile(q["col"], (len(u), 1)) * (0.85 + 0.2 * hash01(np.floor(yy / 0.22)))[:, None]
        c[yy > q["h"] - 0.25] *= 0.55
        e = np.zeros_like(c)
        for fl, (y0, y1) in enumerate(((0.95, 2.15), (3.65, 4.75))):
            if fl and q["h"] < 5:
                break
            win = (np.abs(la) < 0.58) & (yy > y0) & (yy < y1)
            hh = hash01(q["seed"] * 7.13 + ci * 1.7 + face * 3.1 + fl * 5.3)
            c[win] = (0.02, 0.03, 0.05)
            bars = (np.abs(la) < 0.045) | (np.abs(yy - (y0 + y1) / 2) < 0.04)
            on = win & ~bars & (hh < q["lit"])
            e[on] = np.array(HCOL)[(hh[on] * 97).astype(int) % len(HCOL)] * (0.85 + 0.7 * hash01(hh[on] * 31))[:, None]
        A[m], EM[m] = c, e * float(since(q["ton"], t))
    return A, EM


def blink(g, t):
    """lights that are not steady: the crossing's two red lamps take turns, bulbs twinkle"""
    if g in (1, 2, 3):                                                                 # on the bell: a flash on each ding, left and right in turn
        b = float(music.beat_at(t))
        return math.exp(-2.4 * (b % 1.0)) if g == 3 or int(b) % 2 == g - 1 else 0.0
    return 1.0


class Land:
    def __init__(self, prims):
        self.pr = prims
        self.COL = np.array([p[3] for p in prims] + [np.zeros(3)])
        self.TAGS = np.array([p[4] for p in prims] + [""], dtype=object)
        bc, br = [], []
        for kind, a, b, col, tag, grp, meta in prims:
            if kind == "box":
                bc.append((a + b) / 2), br.append(np.linalg.norm(b - a) / 2)
            elif kind == "cyl":
                bc.append(a[1]), br.append(math.hypot(*b))
            elif kind == "ell":
                bc.append(a), br.append(b.max())
            elif kind == "cone":
                bc.append(a - (0, b[1] / 2, 0)), br.append(max(b))
            else:
                bc.append(meta["bc"]), br.append(meta["br"])
        self.BC, self.BR = np.array(bc), np.array(br)
        self.LP = np.array([l[0] for l in LIGHTS])
        self.LC = np.array([l[1] for l in LIGHTS])
        self.LB = [l[2] for l in LIGHTS]
        self.LT, self.ST = np.array([l[3] for l in LIGHTS]), np.array([s[3] for s in SPRITES])
        self.SP = np.array([s[0] for s in SPRITES])
        self.SC_ = np.array([s[1] for s in SPRITES])
        self.SB = np.array([s[2] for s in SPRITES])

    def seen(self, t):
        """which primitives could be in the window at all"""
        O, F = cab2world(t, EYE, np.stack([CF, CR, CU]))
        v = self.BC - O
        d, a, b = v @ F[0], np.abs(v @ F[1]), np.abs(v @ F[2])
        r = self.BR * 1.4 + 1.5
        k = (d > -r) & (a < np.maximum(d, 0) * 0.86 + r) & (b < np.maximum(d, 0) * 0.80 + r) & (d < 1500)
        k[0] = True
        return np.flatnonzero(k), O

    def lights(self, t, O):
        """the lamps near enough to matter, and how bright each is now"""
        d = np.linalg.norm(self.LP - O, axis=1)
        out = []
        for i in np.flatnonzero(d < 190):
            lv = blink(self.LB[i], t) * float(since(self.LT[i], t))
            if lv > 0.02:
                out.append((self.LP[i], self.LC[i] * lv))
        return out

    def render(self, Dc, t, ns, rng):
        """the colour coming in along each cabin ray, averaged over the shutter; and how far away the first thing was"""
        ids, Oe = self.seen(t)
        prims = [self.pr[i] for i in ids]
        lamps = self.lights(t, Oe)
        acc, T0 = np.zeros((len(Dc), 3)), None
        for k in range(ns):
            tt = t + shutter(t) * ((k + rng.random(len(Dc))) / ns - 0.5)
            O, D = cab2world(tt, EYE, Dc)
            D = fix(D)
            T, P, N, ID = cast(prims, O, D)
            c = np.zeros((len(Dc), 3))
            h = T < INF
            c[~h] = sky(D[~h]) * 0.55
            if h.any():
                gid = ids[ID[h]]
                Ph, Nh, Th = P[h], N[h], T[h]
                A, EM = paint_out(Ph, Nh, self.COL[gid], self.TAGS[gid], gid, self.pr, t, Th)
                E = NIGHT * (0.09 + 0.15 * np.clip(Nh[:, 1:2], 0, 1)) + MOONC * 0.13 * np.clip(Nh @ MOON, 0, 1)[:, None] ** 0.8
                pc = world2cab(Ph, tt[h])                                              # the light from the train's own windows
                win = 0.12 + 0.88 * smooth(0.63, 0.25, np.abs(frac((pc[:, 0] - 0.21) / 1.27 + 0.5) - 0.5) * 1.27)
                side = np.clip(0.55 * Nh[:, 1] - 0.9 * (Nh * (D[h] * (1, 0, 1))).sum(1), 0, 1)
                E += (win * side * smooth(0.5, 2.2, pc[:, 2]) / (1 + (pc[:, 2] / 4.2) ** 2) * smooth(13.0, 6.0, pc[:, 2]) * smooth(-3.5, -1.0, pc[:, 1]))[:, None] * AMBER * 1.7 * CABL[0]
                for S, col in lamps:
                    L = S - Ph
                    d2 = (L * L).sum(1)
                    E += (np.clip(((Nh * L).sum(1) / np.sqrt(d2) + 0.35) / 1.35, 0, 1) / (1.5 + d2))[:, None] * col
                sign = np.isin(self.TAGS[gid], ("xbuck", "xpost", "boom"))                 # painted to be seen: the signal keeps its own colours
                E[sign] = 0.55
                ch = A * E + EM
                fog = np.exp(-Th / 420.0)[:, None]
                c[h] = ch * fog + np.array([0.016, 0.025, 0.055]) * (1 - fog)
            acc += c
            if k == 0:
                T0 = T
        return acc / ns, T0, Oe, lamps


CABL = [1.0]


def shutter(t):
    """the shutter is quicker while the crossing goes by, so that its X stays sharp"""
    return SHUT * (1 - 0.6 * math.exp(-((t - music.T_BELL) / 0.45) ** 2))


# ---------------------------------------------------------------- drawing small things on the picture
def dab(img, x, y, col, ok, mask=None):
    """add light at fractional pixel places, shared between the four pixels around each"""
    x, y = x - 0.5, y - 0.5
    xi, yi = np.floor(x).astype(int), np.floor(y).astype(int)
    fx, fy = x - xi, y - yi
    for dx, dy, w in ((0, 0, (1 - fx) * (1 - fy)), (1, 0, fx * (1 - fy)), (0, 1, (1 - fx) * fy), (1, 1, fx * fy)):
        xx, yy = xi + dx, yi + dy
        k = ok & (xx >= 0) & (xx < W) & (yy >= 0) & (yy < H)
        j = yy[k] * W + xx[k]
        if mask is not None:
            k2 = mask[j]
            np.add.at(img, j[k2], (col[k] * w[k, None])[k2])
        else:
            np.add.at(img, j, col[k] * w[k, None])


def streak(img, x0, y0, x1, y1, col, ok, mask, m=10):
    """a short line of light from one place to another: what a point does while the shutter is open"""
    L = np.hypot(x1 - x0, y1 - y0)
    w = (np.maximum(L, 1.0) / m / (1 + L / 14.0))[:, None]
    for k in range(m):
        f = (k + 0.5) / m
        dab(img, x0 + (x1 - x0) * f, y0 + (y1 - y0) * f, col * w, ok, mask)


def look(P, t):
    """world points at time t -> pixel x, y, distance, in front"""
    return project(world2cab(P, t))


def pix(px, py):
    return np.clip(py.astype(int), 0, H - 1) * W + np.clip(px.astype(int), 0, W - 1)


def bulbs_out(img, L, R, t, TM):
    """every bulb outside: on the eaves, on the big tree, on the strings across the square, far windows on the hills"""
    x0, y0, d, ok = look(L.SP, t - SHUT / 2)
    x1, y1, _, ok1 = look(L.SP, t + SHUT / 2)
    ok = ok & ok1 & (x0 > -20) & (x0 < W + 20) & (y0 > -20) & (y0 < H + 20)
    ok &= d < TM[pix((x0 + x1) / 2, (y0 + y1) / 2)] + 0.6
    i = np.arange(len(d))
    tw = np.where(L.SB == 3, 0.72 + 0.28 * np.sin(t * (2.0 + 3.0 * hash01(i * 1.0)) + i * 2.1), 1.0) * since(L.ST, t) * (0.88 + 0.45 * pulse(t))
    k = np.clip(34.0 / d, 0.30, 1.5) * tw
    col = L.SC_ * (k * 2.3)[:, None]
    streak(img, x0, y0, x1, y1, col, ok, R.GLASS, 6)
    big = ok & (d < 60) & (L.SB != 9)
    streak(img, x0, y0 - 1, x1, y1 - 1, col * 0.22, big, R.GLASS, 3)
    streak(img, x0, y0 + 1, x1, y1 + 1, col * 0.22, big, R.GLASS, 3)
    for j in np.flatnonzero(ok & (L.SB == 9)):                                         # the star: four rays
        flare(img, R, (x0[j] + x1[j]) / 2, (y0[j] + y1[j]) / 2, L.SC_[j] * 0.5, 5.5 * min(1.6, 60 / d[j]))


def flare(img, R, x, y, col, size):
    g = np.flatnonzero(R.GLASS)
    ys, xs = np.divmod(g, W)
    dx, dy = xs + 0.5 - x, ys + 0.5 - y
    r2 = dx * dx + dy * dy
    k = np.exp(-np.minimum(np.abs(dx), np.abs(dy)) ** 2 / 0.4) * np.exp(-r2 / (2.2 * size * size)) * 1.6 + np.exp(-r2 / (size * 0.9)) * 2.5
    img[g] += k[:, None] * col


def halos(img, L, R, t, TM):
    """the glow round each lamp in the snowy air"""
    P = np.array([h[0] for h in HALOS])
    x, y, d, ok = look(P, t)
    ok &= (x > -40) & (x < W + 40) & (y > -40) & (y < H + 40) & (d < 400)
    g = np.flatnonzero(R.GLASS)
    ys, xs = np.divmod(g, W)
    for j in np.flatnonzero(ok):
        lv = blink(HALOS[j][3], t) * float(since(HALOS[j][4], t))
        if lv <= 0.02:
            continue
        inside = 0 <= x[j] < W and 0 <= y[j] < H
        if inside and d[j] > TM[pix(x[j:j + 1], y[j:j + 1])[0]] + 1.2:
            continue
        sz = HALOS[j][2]
        s = float(np.clip(sz * 60.0 / d[j], 1.3, 26.0))
        r2 = (xs + 0.5 - x[j]) ** 2 + (ys + 0.5 - y[j]) ** 2
        a = min(1.0, 22.0 / d[j]) ** 0.5
        img[g] += ((np.exp(-r2 / (2 * s * s)) * 0.55 + np.exp(-r2 / (14 * s * s)) * 0.10) * a * lv)[:, None] * HALOS[j][1]


def wires(img, L, R, t, TM):
    """the telegraph wires and the fence wire: thin pale lines, frosted, catching the train's light"""
    s = float(dist(t))
    for P in LINES:
        x, y, d, ok = look(P, t)
        ok &= (x > -2) & (x < W + 2) & (y > -2) & (y < H + 2)
        if not ok.any():
            continue
        step = np.hypot(np.gradient(x), np.gradient(y))
        ok &= d < TM[pix(x, y)] + 0.3
        k = np.minimum(step, 1.0) * (0.5 + 5.0 / (4.0 + d))
        dab(img, x, y, k[:, None] * (np.array([0.075, 0.095, 0.15]) + AMBER * 0.10 * CABL[0] / (1 + (d / 9.0) ** 2)[:, None]), ok, R.GLASS)


def snowfall(img, R, t, TM, lamps, Oe):
    """the snow: a few thousand flakes in a box that rides with the train. The air close to the car is dragged
    along with it, so the near flakes cross the glass slowly and slanting; farther out they tear past level"""
    rng = np.random.default_rng(17)
    n = 3400
    u = rng.random((n, 3))
    z = 0.30 + 30.0 * u[:, 2] ** 1.7
    drag = 0.26 + 0.74 * smooth(0.4, 3.5, z)
    fall = (1.6 + 2.6 * rng.random(n)) * (1.0 + 0.5 * (z < 2.0))
    s, v = float(dist(t)), float(dist(t + 0.05) - dist(t - 0.05)) / 0.1
    x = (u[:, 0] * 22.0 - drag * s) % 22.0 - 6.0
    y = (u[:, 1] * 8.0 - fall * t + 0.12 * np.sin(t * 3 + u[:, 0] * 40)) % 8.0 - 3.0
    p0 = np.stack([x, y, z], 1)
    p1 = p0 + np.stack([-drag * v, -fall, 0 * z], 1) * SHUT_SNOW
    x0, y0, d, ok = project(p0)
    x1, y1, _, ok1 = project(p1)
    ok = ok & ok1 & (x0 > -30) & (x0 < W + 30) & (y0 > -30) & (y0 < H + 30)
    ok &= d < TM[pix(x0, y0)]
    c = np.tile(np.array([0.30, 0.38, 0.60]) * 0.22, (n, 1))
    c += (CABL[0] * 0.75 / (1 + (z / 1.6) ** 2))[:, None] * AMBER * (0.45 + 0.55 * smooth(0.62, 0.42, np.abs(frac((x - 0.21) / 1.27 + 0.5) - 0.5) * 1.27))[:, None]
    pw = Oe + cab2world(t, np.zeros(3), p0 - EYE)[1]
    for S, col in lamps:                                                               # flakes drifting through lamp light
        d2 = ((pw - S) ** 2).sum(1)
        c += (0.10 / (1.5 + d2))[:, None] * col
    size = np.clip(2.6 / d, 0.10, 1.5)[:, None]
    streak(img, x0, y0, x1, y1, c * size * 1.25, ok, R.GLASS, 26)
    return int(ok.sum())


def blur(a, r):
    """a soft blur of a picture-sized array of colours: three passes of a box, each way"""
    a = a.reshape(H, W, 3).astype(np.float64)
    k = max(int(round(r * 1.1)), 1)
    for ax, n in ((0, H), (1, W)):
        for _ in range(3):
            c = np.cumsum(np.concatenate([np.repeat(a.take([0], ax), k + 1, ax), a, np.repeat(a.take([n - 1], ax), k, ax)], ax), ax)
            a = (c.take(np.arange(2 * k + 1, n + 2 * k + 1), ax) - c.take(np.arange(0, n), ax)) / (2 * k + 1)
    return a.reshape(-1, 3)


def glass(img, R, cab_light):
    """the pane itself: frost creeping in from the edges, breath of mist low down, flakes stuck and melting on it,
    and the cabin's lamps and seats faintly mirrored"""
    g = np.flatnonzero(R.GLASS)
    u, v, sd = R.GU[g], R.GV[g], -R.SD[g]
    soft = blur(img, 5.0)[g]
    wide = blur(img, 16.0)[g]
    mist = (smooth(WY0 + 0.15, WY0 + 0.0, v) * (0.55 + 0.45 * vnoise(u * 9, v * 9)))[:, None] * 0.40
    img[g] = img[g] * (1 - mist) + (soft * 0.92 + wide * 0.20 + NIGHT * 0.012 + AMBER * 0.012 * cab_light) * mist
    low = smooth(WY0 + 0.45, WY0, v)
    corner = np.clip(1 - np.minimum(np.abs(u - WX0), np.abs(u - WX1)) / 0.30, 0, 1) * np.clip(1 - np.minimum(np.abs(v - WY0), np.abs(v - WY1)) / 0.30, 0, 1)
    reach = 0.022 + 0.012 * low + 0.11 * corner ** 1.5 + 0.035 * vnoise(u * 16, v * 16) + 0.03 * vnoise(u * 55, v * 55)
    fr = smooth(reach, reach * 0.35, sd)
    crystal = 0.55 + 0.9 * hash01(np.floor(u * 260) + np.floor(v * 260) * 91.0) * vnoise(u * 70, v * 70)
    fl = NIGHT * 0.22 + wide * 0.9 + soft * 0.4
    frost = np.array([0.62, 0.72, 0.92]) * fl / (1 + 2.2 * fl) * crystal[:, None] + AMBER * np.array([0.9, 0.9, 1.0]) * 0.032 * cab_light * crystal[:, None]
    img[g] = img[g] * (1 - 0.90 * fr[:, None]) + frost * fr[:, None]
    img[g] += R.REFL * 0.013 * cab_light
    rng = np.random.default_rng(29)                                                    # flakes on the glass
    n = 64
    fu, fv = WX0 + (WX1 - WX0) * rng.random(n), WY0 + (WY1 - WY0) * rng.random(n) ** 0.8
    s = (GZ - EYE[2])
    x, y, d, ok = project(np.stack([fu, fv, np.full(n, GZ)], 1))
    j = pix(x, y)
    okj = R.GLASS[j]
    lit = (blur(img, 9.0)[j] * 2.6 + NIGHT * 0.10 + AMBER * 0.035 * cab_light) * np.array([0.85, 0.92, 1.0])
    melt = rng.random(n) < 0.14
    size = 0.35 + 0.65 * rng.random(n)
    dab(img, x, y, lit * size[:, None] * 1.5, okj, R.GLASS)
    dab(img, x + 0.8, y + 0.4, lit * size[:, None] * 0.7, okj & (size > 0.7), R.GLASS)
    for k in np.flatnonzero(melt & okj):                                               # the ones that have started to run
        L = int(4 + 11 * rng.random())
        yy = y[k] + np.arange(L)
        xx = x[k] + 0.7 * np.sin(np.arange(L) * 0.35 + k)
        w = np.linspace(0.10, 0.30, L)[:, None]
        dab(img, xx, yy, lit[k] * w, np.ones(L, bool), R.GLASS)
        dab(img, xx[-1:], yy[-1:] + 1, lit[k:k + 1] * 1.3, np.ones(1, bool), R.GLASS)


def splat(img, px, py, col, core=1.0, halo_=0.3, ok=None):
    px, py = np.round(px).astype(int), np.round(py).astype(int)
    for dx, dy, w in ((0, 0, core), (1, 0, halo_), (-1, 0, halo_), (0, 1, halo_), (0, -1, halo_)):
        x, y = px + dx, py + dy
        k = (x >= 0) & (x < W) & (y >= 0) & (y < H)
        if ok is not None:
            k &= ok
        np.add.at(img, y[k] * W + x[k], col[k] * w)


def steam(img, t, light_):
    """the coffee: two soft strands of steam off the can, swaying, widening and thinning as they rise"""
    rng = np.random.default_rng(23)
    n = 420
    r = rng.random((n, 4))
    age = (0.5 * t + r[:, 0]) % 1.0
    sway = np.sin(age * 4.6 - 2 * math.pi * 5 * t / LOOP + (r[:, 1] < 0.5) * 2.3)
    p = np.array(CAN) + (0, 0.108, 0) + np.stack([(0.020 + 0.05 * age) * (r[:, 2] - 0.5) + 0.065 * age * sway + 0.03 * age * age, 0.36 * age ** 0.85,
                                                 0.02 * (r[:, 3] - 0.5)], 1)
    px, py, d, ok = project(p)
    w = ((1 - age) ** 1.4 * np.minimum(age * 9, 1))[:, None] * np.ones(3)
    thin, wide = np.zeros((W * H, 3)), np.zeros((W * H, 3))
    dab(thin, px, py, w, ok & (age < 0.35))
    dab(wide, px, py, w, ok & (age >= 0.35))
    img += (blur(thin, 1.0) * 0.6 + blur(wide, 2.0)) * (AMBER * 0.30 + light_ * 0.5) * 0.8


TZ = 1.25                                  # the tunnel's wall: this far outside the glass
S_OUT, S_IN = float(dist(0.20)) + 1.5, float(dist(music.T_DARK)) + 1.6        # where the tunnel behind us ends, and where the next begins
TLAMP = np.array([float(music.when(b)) for b in range(73, 78)])               # lamps on its wall: one a beat


def tunnel(img, R, t):
    """the end of the loop and its beginning are one tunnel: a concrete wall close to the glass, lit only by the
    train's own windows, a lamp going by on every beat of the wheels. Returns how much of the window it fills"""
    if 0.6 < t < music.T_DARK - 0.2:
        return 0.0
    g = np.flatnonzero(R.GLASS)
    k = (TZ - EYE[2]) / R.D[g, 2]
    x, y = EYE[0] + R.D[g, 0] * k, EYE[1] + R.D[g, 1] * k
    v = float(music.speed(t))
    a = np.zeros(len(g))
    for dt in np.linspace(-0.5, 0.5, 5) * SHUT:                                         # the mouth, smeared by the shutter
        s = float(dist(t + dt))
        a += ((s + x > S_IN) | (s + x < S_OUT)) / 5
    if a.max() <= 0:
        return 0.0
    s = float(dist(t))
    lit = 0.25 + 0.75 * smooth(0.63, 0.25, np.abs(frac((x - 0.21) / 1.27 + 0.5) - 0.5) * 1.27) * np.exp(-((y - 1.25) / 0.55) ** 2)
    band = 0.70 + 0.45 * vnoise(y * 37.0, y * 0 + 3.7) + 0.25 * vnoise(y * 140.0, y * 0 + 9.1)       # at speed the concrete is only streaks
    band *= 1 - 0.55 * np.exp(-((y - 1.02) / 0.012) ** 2) - 0.45 * np.exp(-((y - 1.09) / 0.010) ** 2)   # two cables along it
    wall = (np.array([0.026, 0.024, 0.023]) * CABL[0] * AMBER + NIGHT * 0.004) * (lit * band)[:, None]
    rim = smooth(0.9, 0.0, np.minimum(np.abs(s + x - S_IN), np.abs(s + x - S_OUT)))                    # the mouth is paler, and snowed on
    wall += rim[:, None] * np.array([0.05, 0.06, 0.09])
    for tb in np.concatenate([TLAMP, TLAMP - LOOP]):                                                 # the lamps
        dx = x - (float(dist(tb)) - s + 0.21 * (TZ + 1))
        wd = 0.05 + v * SHUT * 0.5
        wall += (np.exp(-(dx / wd) ** 2 - ((y - 1.44) / 0.035) ** 2) * 0.9 / (1 + wd * 6))[:, None] * WARM
        wall += (np.exp(-(dx / (0.5 + wd)) ** 2 - ((y - 1.40) / 0.30) ** 2) * 0.07)[:, None] * WARM
    img[g] = img[g] * (1 - a[:, None]) + wall * a[:, None]
    return float(a.mean())


def levels(t):
    """how bright each bulb of the string round the window is: off, a flash as it comes on, then a slow twinkle"""
    i = np.arange(NB)
    since = t - T_ON
    on = np.clip(since / 0.05, 0, 1) * (1 + 1.6 * np.exp(-np.maximum(since, 0) / 0.25)) * (1 - smooth(0, 0.2, t - T_OFF))
    return on * (0.80 + 0.14 * np.sin(t * (1.3 + 2.0 * hash01(i * 1.0)) + i * 2.1))


THE = []


def stage():
    if not THE:
        cab, world = build()
        THE.extend([Cab(cab), Land(world)])
    return THE


INFO = {}


def scene(t, ns=6):
    """one 270 x 300 frame at film time t (seconds)"""
    R, L = stage()
    rng = np.random.default_rng(int(t * 1000) + 5)
    lv = levels(t)
    fairy_ = float(lv.sum() / NB)
    cab_light = 1.0 + 0.25 * fairy_
    CABL[0] = cab_light
    img = np.zeros((W * H, 3))
    g = np.flatnonzero(R.GLASS)
    flakes, lamps = 0, []
    if not (t < 0.12 or t > music.T_DARK + 0.95):                                      # (deep in the tunnel there is no land to draw)
        out, T0, Oe, lamps = L.render(R.D[g], t, ns, rng)
        img[g] = out
        TM = np.full(W * H, 0.0)
        TM[g] = T0
        halos(img, L, R, t, TM)
        wires(img, L, R, t, TM)
        bulbs_out(img, L, R, t, TM)
        flakes = snowfall(img, R, t, TM, lamps, Oe)
    dark = tunnel(img, R, t)
    red = np.array(RED) * blink(3, t) * math.exp(-((float(dist(t)) - SC + 1.0) / 15.0) ** 2)      # the crossing's lamps, in the glass
    img[g] += red * (0.012 + 0.07 * smooth(0.25, 0.0, -R.SD[g]) + 0.04 * smooth(WY0 + 0.3, WY0, R.GV[g]))[:, None]
    seen = img[g].mean(0)                                                              # what the land sends into the car
    glass(img, R, cab_light)
    # the cabin: its own dim lamps, the night coming in at the window, the string of bulbs
    i = ~R.GLASS
    AO = R.ao[:, None]
    E = R.lamp[:, None] * AMBER * 0.062 * (0.45 + 0.55 * AO) + AO * AMBER * 0.004
    E += R.wl[:, None] * (NIGHT * 0.05 + seen * 1.5) * (0.4 + 0.6 * AO)
    E += ((lv[:, None] * BCOL).T @ R.bulbs).T * 0.0020
    E += R.lamp[:, None] * WARM * 0.20 * fairy_
    img[i] = (R.ALB * E + R.EM * 0.5)[i]
    px, py, d, ok = project(WIRE)                                                      # the string's wire, and its bulbs
    j = pix(px, py)
    img[j[ok & ~R.GLASS[j]]] *= 0.45
    px, py, d, ok = project(BULB)
    j = pix(px, py)
    ok &= d < R.T[j] + 0.04
    img[j[ok]] = img[j[ok]] * 0.3 + np.array([0.012, 0.011, 0.010])
    for dx, dy, w in ((0, 0, 3.4), (1, 0, 1.5), (-1, 0, 1.5), (0, 1, 1.5), (0, -1, 1.5), (1, 1, 0.5), (-1, 1, 0.5), (1, -1, 0.5), (-1, -1, 0.5)):
        splat(img, px + dx, py + dy, BCOL * (lv * w)[:, None], 1.0, 0.0, ok)
    qx, qy, _, ok2 = project(BULB * (1, 1, -1) + (0, 0, 2 * GZ))                       # and their images in the glass
    splat(img, qx, qy, BCOL * (lv * 0.5)[:, None], 1.0, 0.2, ok2 & R.GLASS[pix(qx, qy)])
    steam(img, t, AMBER * 0.55 * cab_light + NIGHT * 0.3 + seen * 2.0)
    img = (1 - np.exp(-img * 1.9)) ** (1 / 2.2)
    img = img + (img * img * (3 - 2 * img) - img) * 0.35                               # deeper shadows, brighter lights
    img = np.clip(img + (img - img.mean(1, keepdims=True)) * 0.22, 0, 1)               # a touch more colour
    INFO.update(t=t, s=float(dist(t)), lit=int((lv > 0.05).sum()), snow=int(flakes * (1 - dark)), lamps=len(lamps), kmh=float(music.speed(t)) * 3.6,
                poles=int((POLE_T <= t + 0.02).sum()), posts=int((POST_T <= t + 0.02).sum()))
    return (img.reshape(H, W, 3) * 255).astype(np.uint8)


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


if __name__ == "__main__":                 # python nighttrain.py outdir t [t ...] -> stills at those seconds
    os.makedirs(sys.argv[1], exist_ok=True)
    for t in map(float, sys.argv[2:]):
        Image.fromarray(dots(scene(t, 6))).save(os.path.join(sys.argv[1], f"t{t:05.2f}.png"))
        print(t, {k: round(float(v), 2) for k, v in INFO.items()})
