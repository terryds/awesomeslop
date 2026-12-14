# lightshow.py: a house across a snowy street at night, wired up as a Christmas light show.
# Not pixel art: a tiny 3D renderer in numpy. The house, the lawn and the street are boxes, slabs, cones and balls
# in metres, and the camera never moves, so everything solid is cast once: for every pixel a point, a normal, a colour,
# and how much light each lamp and each single bulb gives it. A frame is then only a sum: every bulb's level times
# its baked light on the snow, plus the bulbs themselves drawn as points with halos, the falling snow, the smoke
# and the snowman's arms. Then every pixel becomes a soft round dot.
# The show is a dict of levels, one per channel (state()), and the music writes that dict (show()): music.py says
# when every note, every drum and every shake of the sleigh bells falls, and each string of lights listens to one of them.
import hashlib, math, os, pickle, sys, tempfile
import numpy as np
from PIL import Image
from scipy import sparse
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import music

W, H, CELL = 270, 300, 4
SS = int(os.environ.get("SS", 2))          # rays per pixel, each way
WW, HH = W * SS, H * SS
EYE = np.array([0.0, 1.45, 0.0])           # metres: x along the street, y up, z across it towards the house
YAW, FOV, HORIZON = -4.0, 47.0, 0.745      # the camera is level and its lens shifted up, so walls stay upright
INF = 1e9
UP = np.array([0.0, 1.0, 0.0])

NIGHT = np.array([0.10, 0.16, 0.34])
MOONC = np.array([0.30, 0.38, 0.62])
WARM = np.array([1.0, 0.70, 0.36])
SNOW = np.array([0.80, 0.86, 0.97])
SIDING, TRIM, WOOD = np.array([0.235, 0.205, 0.185]), np.array([0.62, 0.62, 0.60]), np.array([0.15, 0.11, 0.08])
RED, GREEN, BLUE, AMBER, WHITE = (1.0, 0.05, 0.03), (0.05, 1.0, 0.14), (0.07, 0.24, 1.0), (1.0, 0.42, 0.02), (1.0, 0.74, 0.38)
C9 = [RED, GREEN, WHITE, BLUE, AMBER]      # the big bulbs on the roofline, in this order
GUTTER = 0.36                              # how much of the chase is the gutter; the rest is the gable
ICE = (0.62, 0.84, 1.0)
GOLD = (1.0, 0.78, 0.30)
MOON = np.array([-0.52, 0.56, -0.64]) / np.linalg.norm([-0.52, 0.56, -0.64])   # behind us, up to the left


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


# ---------------------------------------------------------------- geometry
PR = []                                    # every primitive: (kind, a, b, colour, tag, meta)


def box(lo, hi, col, tag="", meta=None):
    PR.append(("box", np.array(lo, float), np.array(hi, float), np.array(col, float), tag, meta))


def cyl(ax, c, r, hl, col, tag="", meta=None):
    PR.append(("cyl", (ax, np.array(c, float)), (r, hl), np.array(col, float), tag, meta))


def ell(c, r, col, tag="", meta=None):
    PR.append(("ell", np.array(c, float), np.array(r, float) * np.ones(3), np.array(col, float), tag, meta))


def cone(apex, r, h, col, tag="", meta=None):
    """point up, round base of radius r, h below the point"""
    PR.append(("cone", np.array(apex, float), (r, h), np.array(col, float), tag, meta))


def hull(N, d, col, tag="", meta=None):
    """a convex solid: everything on the inner side of a few planes N.p <= d"""
    PR.append(("hull", np.array(N, float), np.array(d, float), np.array(col, float), tag, meta))


def obox(c, axes, half, col, tag="", meta=None):
    """a box turned any way: centre, three axes, three half sizes"""
    A, c, half = np.array(axes, float), np.array(c, float), np.array(half, float)
    hull(np.vstack([A, -A]), np.concatenate([A @ c + half, -(A @ c) + half]), col, tag, meta)


def camera():
    a = math.radians(YAW)
    f = np.array([math.sin(a), 0.0, math.cos(a)])
    r = np.array([math.cos(a), 0.0, -math.sin(a)])
    return f, r, UP, (WW / 2) / math.tan(math.radians(FOV / 2))


CF, CR, CU, FOC = camera()
CY = HORIZON * HH


def project(p):
    """points -> fine pixel x, y, distance from the eye"""
    v = np.atleast_2d(p) - EYE
    z = np.maximum(v @ CF, 1e-3)
    return WW / 2 + FOC * (v @ CR) / z, CY - FOC * (v @ CU) / z, np.linalg.norm(v, axis=1)


# ---------------------------------------------------------------- the house's own axes
PSI = math.radians(32.0)                   # the house stands turned on its lot: we see its front and its left gable
HO = np.array([0.6, 0.0, 16.6])            # the middle of its front wall, at the ground
HX = np.array([math.cos(PSI), 0, math.sin(PSI)])       # along the front wall, to the right
HZ = np.array([-math.sin(PSI), 0, math.cos(PSI)])      # into the house
MW, MD, WH, RISE = 3.3, 6.0, 5.8, 3.9     # main block: half width, depth, wall height, roof rise
GX0, GX1, GZ0, GZ1, GH, GRISE = 3.3, 6.3, 1.0, 6.0, 2.9, 1.7       # the garage wing
PORCH = 1.9
GHD = (GZ1 - GZ0) / 2                       # half the garage's depth
GD0, GD1 = GX0 + 0.4, GX1 - 0.4            # its door


def hp(x, y, z):
    """a point given in the house's axes"""
    return HO + HX * x + UP * y + HZ * z


def hv(v):
    return HX * v[0] + UP * v[1] + HZ * v[2]


def hbox(lo, hi, col, tag="", meta=None):
    lo, hi = np.array(lo, float), np.array(hi, float)
    obox(hp(*((lo + hi) / 2)), [HX, UP, HZ], (hi - lo) / 2, col, tag, meta)


def unit(v):
    v = np.array(v, float)
    return v / np.linalg.norm(v)


def slab(top, s, n, L, th, a, a0, a1):
    """one side of a roof, deep in snow: from the point `top` down the slope s for L metres, th thick along n,
    and from a0 to a1 along the ridge a (all in the house's axes)"""
    top, s, n, a = np.array(top, float), unit(s), unit(n), unit(a)
    c = top + s * L / 2 + n * th / 2 + a * (a0 + a1) / 2
    obox(hp(*c), [hv(s), hv(n), hv(a)], (L / 2, th / 2, (a1 - a0) / 2), SNOW, "slab", dict(n=hv(n), c=hp(*c), th=th))


ROOFS = dict(                                                                          # top point, slope, normal, length, thickness
    front=((0, WH + RISE, MD / 2), unit((0, -RISE, -MD / 2)), unit((0, MD / 2, -RISE)), math.hypot(RISE, MD / 2) + 0.6, 0.44),
    back=((0, WH + RISE, MD / 2), unit((0, -RISE, MD / 2)), unit((0, MD / 2, RISE)), math.hypot(RISE, MD / 2) + 0.6, 0.44),
    garage=((0, GH + GRISE, (GZ0 + GZ1) / 2), unit((0, -GRISE, -GHD)), unit((0, GHD, -GRISE)), math.hypot(GRISE, GHD) + 0.5, 0.38),
    garageb=((0, GH + GRISE, (GZ0 + GZ1) / 2), unit((0, -GRISE, GHD)), unit((0, GHD, GRISE)), math.hypot(GRISE, GHD) + 0.5, 0.38),
    porch=((0, 3.22, 0), unit((0, -0.66, -2.3)), unit((0, 2.3, -0.66)), math.hypot(0.66, 2.3), 0.34))
WINS = [("F", -2.05, 1.10, 2.35, 0.60), ("F", 2.05, 1.10, 2.35, 0.60),                 # face, where along it, sill, head, half width
        ("F", -2.05, 3.75, 4.95, 0.54), ("F", 0.0, 3.75, 4.95, 0.54), ("F", 2.05, 3.75, 4.95, 0.54),
        ("L", 3.0, 1.10, 2.35, 0.60), ("L", 3.0, 3.75, 4.95, 0.54), ("L", 3.0, 6.75, 7.65, 0.40)]
DOOR = (0.0, 0.45, 2.52, 0.50)
CHIM = hp(2.3, WH + RISE + 1.25, MD / 2)   # the chimney's mouth


def house():
    """two storeys of clapboard under a steep roof, a porch along the front, a garage wing, a chimney"""
    hbox((-MW, 0, 0), (MW, WH, MD), SIDING, "wall")
    for name in ("front", "back"):
        top, s, n, L, th = ROOFS[name]
        slab(top, s, n, L, th, (1, 0, 0), -MW - 0.45, MW + 0.45)
    r = hp(0, WH + RISE, MD / 2)
    nf, nb = hv(ROOFS["front"][2]), hv(ROOFS["back"][2])
    hull([nf, nb, -UP, HX, -HX], [nf @ r, nb @ r, -WH, HX @ hp(MW, 0, 0), -(HX @ hp(-MW, 0, 0))], SIDING, "wall")     # the gables
    hbox((-MW - 0.45, WH + RISE - 0.05, MD / 2 - 0.32), (MW + 0.45, WH + RISE + 0.40, MD / 2 + 0.32), SNOW, "snowcap")
    hbox((1.9, WH + RISE - 1.2, MD / 2 - 0.4), (2.7, WH + RISE + 1.1, MD / 2 + 0.4), (0.36, 0.17, 0.13), "chimney")
    hbox((1.82, WH + RISE + 1.1, MD / 2 - 0.48), (2.78, WH + RISE + 1.25, MD / 2 + 0.48), SNOW, "snowcap")
    hbox((-0.03, WH + RISE + 0.3, MD / 2 - 0.03), (0.03, WH + RISE + 1.0, MD / 2 + 0.03), (0.05, 0.05, 0.05))       # the star's mast
    # the garage wing
    hbox((GX0, 0, GZ0), (GX1, GH, GZ1), SIDING, "wall")
    for name in ("garage", "garageb"):
        top, s, n, L, th = ROOFS[name]
        slab(top, s, n, L, th, (1, 0, 0), GX0, GX1 + 0.45)
    r = hp(0, GH + GRISE, (GZ0 + GZ1) / 2)
    nf, nb = hv(ROOFS["garage"][2]), hv(ROOFS["garageb"][2])
    hull([nf, nb, -UP, HX, -HX], [nf @ r, nb @ r, -GH, HX @ hp(GX1, 0, 0), -(HX @ hp(GX0, 0, 0))], SIDING, "wall")
    hbox((GX0, GH + GRISE - 0.05, (GZ0 + GZ1) / 2 - 0.28), (GX1 + 0.45, GH + GRISE + 0.34, (GZ0 + GZ1) / 2 + 0.28), SNOW, "snowcap")
    # the porch: a floor, steps, four posts, a rail, a low roof
    hbox((-MW, 0, -PORCH), (MW, 0.45, 0), WOOD * 1.3, "porch")
    hbox((-0.95, 0, -PORCH - 0.34), (0.95, 0.30, -PORCH), SNOW * 0.9, "snowcap")
    hbox((-0.95, 0, -PORCH - 0.68), (0.95, 0.15, -PORCH - 0.34), SNOW * 0.9, "snowcap")
    for x in (-MW + 0.09, -1.15, 1.15, MW - 0.09):
        hbox((x - 0.08, 0.45, -PORCH + 0.02), (x + 0.08, 2.72, -PORCH + 0.18), TRIM, "trim")
    hbox((-MW, 2.56, -PORCH), (MW, 2.76, -PORCH + 0.2), TRIM, "trim")
    for x0, x1 in ((-MW + 0.17, -1.23), (1.23, MW - 0.17)):
        hbox((x0, 0.50, -PORCH + 0.07), (x1, 1.28, -PORCH + 0.13), TRIM, "rail")
        hbox((x0, 1.28, -PORCH + 0.03), (x1, 1.36, -PORCH + 0.17), SNOW, "snowcap")
    hbox((-MW + 0.07, 0.50, -PORCH + 0.17), (-MW + 0.13, 1.28, 0), TRIM, "rail")
    top, s, n, L, th = ROOFS["porch"]
    slab(top, s, n, L + 0.25, th, (1, 0, 0), -MW - 0.3, MW + 0.3)
    for x, r in ((1.8, 0.55), (2.75, 0.62)):                                           # bushes under the snow, in front of it
        ell(hp(x, 0.22, -PORCH - 0.75), (r, r * 0.80, r * 0.8), SNOW, "drift")
    ell(hp(-MW - 0.05, 0.10, -1.0), (0.5, 0.52, 1.0), SNOW, "drift")                   # and a drift against its end
    ell(hp(-MW - 0.7, 0.15, 1.5), (0.8, 0.6, 1.0), SNOW, "drift")


# ---------------------------------------------------------------- lights
BULBS = []                                 # every bulb: place, colour, channel, which one in its channel, where along it, how strong
LAMPS = []                                 # the few big lights, with shadows: name, place, colour
CHAN = dict(roof=0, win=1, tree=2, deer=3, cane=4, arch=5, star=6, nbl=7, nbr=8)


def bulb(p, col, ch, k=0, u=0.0, w=1.0):
    BULBS.append((np.array(p, float), np.array(col, float), CHAN[ch], k, u, w))


def along(pts, step):
    """places every `step` metres along a line through the points"""
    pts = np.array(pts, float)
    run = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(pts, axis=0), axis=1))])
    n = max(int(round(run[-1] / step)), 1)
    k = (np.arange(n) + 0.5) * run[-1] / n
    return np.stack([np.interp(k, run, pts[:, i]) for i in range(pts.shape[1])], 1)


def roofline():
    """big coloured bulbs under every edge of the roof, one string, in the order the chase runs: from the right along
    the gutter (the garage's and the porch's gutters run with it), then up the gable to the peak and down its far side"""
    top, s, n, L, th = ROOFS["front"]
    e = np.array(top) + s * (L + 0.07) + n * 0.10
    gutter = along([hp(MW + 0.45, e[1], e[2]), hp(-MW - 0.45, e[1], e[2])], 0.44)
    x = -MW - 0.53
    rake = [np.array(top) + s * l + n * 0.10 for l in (L, 0)]
    top, s, n, L, th = ROOFS["back"]
    rake += [np.array(top) + s * l + n * 0.10 for l in (0.35, L)]
    rake = along([hp(x, q[1], q[2]) for q in rake], 0.44)
    for i, p in enumerate(gutter):
        bulb(p - UP * 0.06, C9[i % 5], "roof", i % 5, GUTTER * i / len(gutter), 1.0)
    for i, p in enumerate(rake):
        bulb(p - UP * 0.06, C9[(i + 2) % 5], "roof", (i + 2) % 5, GUTTER + (1 - GUTTER) * i / (len(rake) - 1), 1.0)
    top, s, n, L, th = ROOFS["garage"]
    e = np.array(top) + s * (L + 0.07) + n * 0.10
    Q = along([hp(GX1 + 0.45, e[1], e[2]), hp(GX0 + 0.1, e[1], e[2])], 0.46)
    for i, p in enumerate(Q):
        bulb(p - UP * 0.06, C9[(i + 1) % 5], "roof", (i + 1) % 5, GUTTER * 0.5 * i / len(Q), 1.0)
    top, s, n, L, th = ROOFS["porch"]
    e = np.array(top) + s * (L + 0.31) + n * 0.08
    Q = along([hp(MW + 0.3, e[1], e[2]), hp(-MW - 0.3, e[1], e[2])], 0.44)
    for i, p in enumerate(Q):
        bulb(p - UP * 0.06, C9[(i + 3) % 5], "roof", (i + 3) % 5, GUTTER * i / len(Q), 1.0)


def face(f, a, y, out=0.06):
    """a point on the front wall (a metres along it) or on the left gable wall"""
    return hp(a, y, -out) if f == "F" else hp(-MW - out, y, a)


def windows():
    """warm white bulbs round every window, and a few in the wreath on the door"""
    for k, (f, a, y0, y1, hw) in enumerate(WINS):
        g = 0.17
        ring = [(a - hw - g, y0 - g), (a - hw - g, y1 + g), (a + hw + g, y1 + g), (a + hw + g, y0 - g), (a - hw - g, y0 - g)]
        for q in along(ring, 0.30):
            bulb(face(f, q[0], q[1]), WHITE, "win", k, 0, 0.17)
    for i in range(8):
        b = i * math.pi / 4
        bulb(hp(0.27 * math.cos(b), 1.86 + 0.27 * math.sin(b), -0.08), (RED, WHITE)[i % 2], "win", len(WINS), 0, 0.30)


TREE = np.array([-4.45, 0.0, 13.4])         # the spruce on the lawn
TIERS = [(0.5, 1.25, 2.2), (1.3, 1.10, 3.0), (2.1, 0.90, 3.7), (2.85, 0.68, 4.35), (3.55, 0.45, 4.95)]
STRING = [RED, WHITE, GREEN, AMBER, BLUE, WHITE, RED, GREEN, AMBER, BLUE]


def tree_r(y):
    return max([rb * (ya - y) / (ya - yb) for yb, rb, ya in TIERS if yb <= y <= ya] + [0.0])


def spruce():
    C = TREE
    cyl(1, C + UP * 0.5, 0.18, 0.5, (0.10, 0.07, 0.05))
    for yb, rb, ya in TIERS:
        cone(C + UP * ya, rb, ya - yb, (0.03, 0.12, 0.07), "fir")
    a, y, i = 0.6, 0.72, 0
    while y < 4.8:                                                                    # its lights: one string wound all the way up
        r = max(tree_r(y), 0.12) + 0.10
        bulb(C + (r * math.cos(a), y + 0.06 * math.sin(i * 2.4), r * math.sin(a)), STRING[i % 10], "tree", i, y / 4.95, 0.55)
        da = 0.34 / math.hypot(r, 0.50 / (2 * math.pi))
        a, y, i = a + da, y + 0.50 * da / (2 * math.pi), i + 1
    bulb(C + UP * 5.05, GOLD, "tree", i, 1.0, 1.3)


DEER = [dict(at=(2.5, 12.8), ax=(0.98, 0, -0.20), s=0.92, graze=False), dict(at=(3.75, 12.3), ax=(-0.96, 0, -0.28), s=0.85, graze=True)]
BODY = [[(-0.45, 0), (-0.43, 0.57)], [(-0.29, 0), (-0.35, 0.57)], [(0.27, 0), (0.30, 0.60)], [(0.43, 0), (0.39, 0.60)],
        [(-0.50, 0.60), (-0.47, 0.95), (0.30, 1.0), (0.46, 0.85), (0.40, 0.60), (-0.50, 0.60)], [(-0.48, 0.92), (-0.60, 1.04)]]
HEADUP = [[(0.30, 1.0), (0.50, 1.45)], [(0.46, 0.85), (0.63, 1.30)], [(0.50, 1.45), (0.58, 1.55), (0.87, 1.42), (0.85, 1.33), (0.63, 1.30)],
          [(0.55, 1.55), (0.45, 1.98)], [(0.50, 1.76), (0.34, 1.88)], [(0.58, 1.55), (0.68, 2.00)], [(0.63, 1.78), (0.79, 1.90)]]
HEADDOWN = [[(0.32, 0.98), (0.70, 0.64)], [(0.46, 0.80), (0.63, 0.50)], [(0.70, 0.64), (0.80, 0.56), (0.93, 0.22), (0.85, 0.18), (0.63, 0.50)],
            [(0.72, 0.64), (0.98, 0.98)], [(0.86, 0.82), (1.04, 0.80)], [(0.66, 0.60), (0.80, 1.04)], [(0.73, 0.83), (0.66, 0.98)]]


def reindeer():
    """two wire reindeer covered in small ice-white bulbs, one looking up, one grazing; the first has a red nose"""
    for k, d in enumerate(DEER):
        o, ax = np.array([d["at"][0], 0, d["at"][1]]), unit(d["ax"])
        lines = BODY + (HEADDOWN if d["graze"] else HEADUP)
        for line in lines:
            for q in along(line, 0.125):
                bulb(o + ax * q[0] * d["s"] + UP * (q[1] * d["s"] + 0.04), ICE, "deer", k, 0, 0.12)
        nose = (0.90, 0.20) if d["graze"] else (0.88, 1.38)
        bulb(o + ax * nose[0] * d["s"] + UP * (nose[1] * d["s"] + 0.04) - (0, 0, 0.03), RED, "deer", k, 0, 0.5 if k == 0 else 0.0)


STEPS = hp(0, 0, -2.6)                     # the foot of the porch steps
KERB = 10.05                               # where the lawn stops and the street starts
PU = np.array([-1.0, 0.0, -1.0]) / math.sqrt(2)        # from there the path runs slantwise across the lawn to the street,
PV = np.array([1.0, 0.0, -1.0]) / math.sqrt(2)         # so we see it from the side; PV points across it, to its near edge
PLEN = (STEPS[2] - KERB) * math.sqrt(2)
ARCHES = (0.6, 2.5, 4.4)                   # metres down the path
CANES = [(1.5, 0.9), (0.6, -0.9), (3.4, 0.9), (2.5, -0.9), (5.2, 0.9), (4.4, -0.9)]       # down it, and across: near edge, far edge, near, far...


def on_path(a, b=0.0, y=0.0):
    return STEPS + PU * a + PV * b + UP * y


def path_lights():
    """three arches of blue bulbs over the path, far enough apart that each stands on its own, and candy canes staked
    beside it: one in front of every arch and one in every gap, so they come out as a row of six"""
    for k, (a, b) in enumerate(CANES):
        line = [(0, 0.10), (0, 1.12)] + [(0.17 - 0.17 * math.cos(q), 1.12 + 0.17 * math.sin(q)) for q in np.linspace(0.3, math.pi * 1.1, 6)]
        for i, q in enumerate(along(line, 0.065)):
            bulb(on_path(a, b, q[1]) + np.array([1.0, 0, 0]) * q[0], (RED, (1.0, 0.80, 0.66))[(i // 3) % 2], "cane", k, 0, 0.08)
    hw, leg = 0.62, 1.30
    for k, a in enumerate(ARCHES):
        line = [(-hw, 0.1), (-hw, leg)] + [(-hw * math.cos(q), leg + hw * math.sin(q)) for q in np.linspace(0.2, math.pi - 0.2, 9)] + [(hw, leg), (hw, 0.1)]
        for i, q in enumerate(along(line, 0.105)):
            bulb(on_path(a, q[0], q[1]), ((0.10, 0.32, 1.0), (0.30, 0.62, 1.0))[i % 2], "arch", k, 0, 0.11)


STAR = hp(0, WH + RISE + 1.55, MD / 2 - 0.1)


def star():
    """a five-pointed star of gold bulbs on a mast at the middle of the ridge, turned to face the street"""
    pts = [(math.sin(i * math.pi / 5) * (0.66 if i % 2 == 0 else 0.27), math.cos(i * math.pi / 5) * (0.66 if i % 2 == 0 else 0.27)) for i in range(11)]
    for q in along(pts, 0.125):
        bulb(STAR + (q[0], q[1], -0.05), GOLD, "star", 0, 0, 0.45)
    bulb(STAR + (0, 0, -0.08), (1.0, 0.9, 0.6), "star", 1, 0, 1.2)
    LAMPS.append(("star", STAR + (0, 0.1, -0.5), np.array(GOLD) * 3.0, True))


# ---------------------------------------------------------------- the lawn and the street
SNOWMAN, MAN = np.array([-2.5, 0.0, 13.0]), 0.86      # where he stands, and how big he is
LANTERN = 4.2
POST = np.array([-5.2, 0.0, 10.7])        # the street lamp, at the kerb
NEIGH = [dict(x0=-21.0, x1=-6.3, z0=21.5, z1=29.5, h=5.5, rh=2.6, col=(0.34, 0.20, 0.16), door=-9.85, lx=-9.05, seed=3, ch="nbl"),
         dict(x0=6.3, x1=17.0, z0=22.0, z1=29.5, h=3.1, rh=2.5, col=(0.30, 0.34, 0.36), door=7.85, lx=6.95, seed=8, ch="nbr")]


def yard():
    box((-300, -5, -60), (300, 0, 400), SNOW, "snow")
    rng = np.random.default_rng(5)
    for x in np.arange(-19, 19, 1.35):                                                 # the banks the plough left, both sides of the street
        if abs(x - on_path(PLEN)[0]) > 1.7 and not -0.9 < x < 5.2:                     # (none where they would hide the path and the reindeer)
            ell((x + rng.uniform(-0.3, 0.3), -0.10, 10.35 + rng.uniform(-0.1, 0.2)), (rng.uniform(0.9, 1.4), rng.uniform(0.24, 0.38), rng.uniform(0.5, 0.75)), SNOW, "drift")
        elif abs(x - on_path(PLEN)[0]) > 1.7:
            ell((x + rng.uniform(-0.3, 0.3), -0.10, 10.30), (rng.uniform(0.9, 1.3), rng.uniform(0.15, 0.19), 0.5), SNOW, "drift")
        ell((x + rng.uniform(-0.3, 0.3), -0.10, 2.55 + rng.uniform(-0.1, 0.2)), (rng.uniform(0.9, 1.4), rng.uniform(0.34, 0.50), rng.uniform(0.5, 0.75)), SNOW, "drift")
    for a in np.arange(0.5, PLEN - 0.3, 0.8):                                          # snow shovelled off the path, and off the drive
        for sb in (-1, 1):
            ell(on_path(a + rng.uniform(-0.2, 0.2), sb * 1.30, -0.05), (0.36, rng.uniform(0.12, 0.18), 0.36), SNOW, "drift")
    for z in np.arange(-8.2, 1.0, 1.2):
        ell(hp(GX0 + 0.15, -0.05, z), (0.5, rng.uniform(0.22, 0.34), 0.75), SNOW, "drift")
    # the snowman
    s, k = SNOWMAN, MAN
    for y, r in ((0.46, 0.52), (1.14, 0.38), (1.64, 0.27)):
        ell(s + UP * y * k, np.array([r, r * 0.95, r]) * k, (0.92, 0.95, 1.0), "snowman")
    cyl(1, s + UP * 1.90 * k, 0.30 * k, 0.02, (0.03, 0.03, 0.04))
    cyl(1, s + UP * 2.06 * k, 0.19 * k, 0.15 * k, (0.03, 0.03, 0.04))
    cyl(1, s + UP * 1.95 * k, 0.195 * k, 0.03, (0.6, 0.06, 0.05))
    cyl(1, s + UP * 1.40 * k, 0.29 * k, 0.055, (0.70, 0.06, 0.05), "scarf")
    box(s + np.array([0.10, 1.02, -0.37]) * k, s + np.array([0.22, 1.40, -0.30]) * k, (0.70, 0.06, 0.05), "scarf")
    ell(s + np.array([0.02, 1.63, -0.33]) * k, np.array([0.045, 0.045, 0.16]) * k, (1.0, 0.36, 0.04))
    for dx in (-0.10, 0.12):
        ell(s + np.array([dx, 1.73, -0.245]) * k, 0.040, (0.01, 0.01, 0.01))
    for y in (0.95, 1.14, 1.30):
        ell(s + np.array([0.01, y, -math.sqrt(max(0.38 ** 2 - (y - 1.14) ** 2, 0))]) * k, 0.040, (0.01, 0.01, 0.01))
    # the mailbox
    m = np.array([-4.2, 0, 10.5])
    box(m + (-0.05, 0, -0.05), m + (0.05, 1.05, 0.05), WOOD)
    box(m + (-0.25, 1.05, -0.13), m + (0.25, 1.33, 0.13), (0.10, 0.16, 0.34), "mailbox")
    ell(m + (0, 1.34, 0), (0.27, 0.09, 0.15), SNOW, "drift")
    box(m + (0.17, 1.2, -0.16), m + (0.21, 1.52, -0.13), (0.8, 0.07, 0.05))
    LAMPS.append(("spot", s + (-1.0, 0.25, 0.95), np.array([0.75, 0.88, 1.0]) * 1.5, True))    # a little spotlight in the snow behind him
    # the street lamp
    cyl(1, POST + UP * (LANTERN / 2 - 0.15), 0.06, LANTERN / 2 - 0.15, (0.04, 0.04, 0.05))
    cyl(1, POST + UP * 0.25, 0.09, 0.25, (0.04, 0.04, 0.05))
    cyl(1, POST + UP * LANTERN, 0.13, 0.17, (1, 1, 1), "lampglass")
    cone(POST + UP * (LANTERN + 0.42), 0.24, 0.25, (0.04, 0.04, 0.05))
    ell(POST + UP * (LANTERN + 0.30), (0.25, 0.08, 0.25), SNOW, "drift")
    LAMPS.append(("lamp", POST + UP * LANTERN + (0.25, 0, -0.1), WARM * 10.0, True))
    # the neighbours: a dark house each side, each with a porch light that waits for the cymbal
    for q in NEIGH:
        x0, x1, z0, z1, h, rh = q["x0"], q["x1"], q["z0"], q["z1"], q["h"], q["rh"]
        box((x0, 0, z0), (x1, h, z1), q["col"], "nb", q)
        e, hvv, hu = np.array([(x0 + x1) / 2, h - 0.05, (z0 + z1) / 2]), (z1 - z0) / 2 + 0.6, (x1 - x0) / 2 + 0.45
        s1, s2 = unit((0, hvv, rh)), unit((0, hvv, -rh))
        top = e + UP * rh
        hull([s1, s2, -UP, (1, 0, 0), (-1, 0, 0)], [s1 @ top, s2 @ top, -e[1], e[0] + hu, -e[0] + hu], SNOW, "nbroof", q)
        box((e[0] + 1.5, h + 0.5, e[2] - 0.4), (e[0] + 2.3, h + rh + 0.9, e[2] + 0.4), (0.2, 0.13, 0.11))
        box((q["door"] - 1.3, 0, z0 - 1.2), (q["door"] + 1.3, 0.3, z0), SNOW * 0.9, "snowcap")
        p = np.array([q["lx"], 2.25, z0 - 0.12])
        bulb(p, WHITE, q["ch"], 0, 0, 2.2)
        LAMPS.append((q["ch"], p + (0, -0.1, -0.5), WARM * 0.8, True))
    for i in range(34):                                                                # pines behind the houses
        x, z = rng.uniform(-48, 48), rng.uniform(34, 70)
        hgt, r = rng.uniform(7, 13), rng.uniform(2.0, 3.0)
        c = np.array([x, 0, z])
        for k in range(4):
            yb, ya = hgt * (0.14 + 0.19 * k), hgt * (0.50 + 0.168 * k)
            cone(c + UP * ya, r * (1 - 0.19 * k), ya - yb, (0.03, 0.09, 0.06), "pine")
    for k, (f, a, y0, y1, hw) in enumerate(WINS):                                      # what the lit rooms throw out of the windows
        LAMPS.append(("rooms", face(f, a, (y0 + y1) / 2 - 0.2, 1.4), WARM * 0.20, False))


def build():
    global PR
    PR = []
    BULBS.clear(), LAMPS.clear()
    yard(), house(), spruce(), roofline(), windows(), reindeer(), path_lights(), star()
    return PR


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


def cast(prims, O, D):
    """the nearest thing along every ray: distance, point, normal, which primitive"""
    T, ID = np.full(len(D), INF), np.full(len(D), -1)
    for k, pr in enumerate(prims):
        t = hit(pr, O, D)
        ID = np.where(t < T, k, ID)
        T = np.minimum(T, t)
    P = O + D * np.minimum(T, 6000.0)[:, None]
    N = np.zeros_like(P)
    for k in np.unique(ID[ID >= 0]):
        m = ID == k
        N[m] = normal(prims[k], P[m])
    return T, P, N, ID


def pointlight(S, P, N, things, wrap=0.25, soft=0.6):
    """a lamp that never moves: its light on every pixel, shadows and all, worked out once"""
    L = S - P
    d = np.linalg.norm(L, axis=1)
    L = L / d[:, None]
    e = np.clip(((N * L).sum(1) + wrap) / (1 + wrap), 0, 1) / (soft + d * d)
    if things is not None:
        m = e > 2e-4
        e[m] *= ~shadowed(P[m] + N[m] * 2e-2, L[m], d[m] - 0.05, things)
    return e


def occlusion(P, N, things, rng, n=6, reach=1.6):
    """soft dark in the corners: short random rays from every pixel, count how many escape"""
    free = np.zeros(len(P))
    for _ in range(n):
        d = rng.normal(size=P.shape)
        d /= np.linalg.norm(d, axis=1, keepdims=True)
        d = fix(d * np.sign((d * N).sum(1))[:, None] * 0.75 + N * 0.5)
        d /= np.linalg.norm(d, axis=1, keepdims=True)
        free += ~shadowed(P + N * 2e-2, d, reach, things)
    return free / n


def glowmap(P, N, BP, BW, reach=5.0):
    """the small light of every single bulb on what is near it: a sparse table, pixels by bulbs"""
    P, N = P.astype(np.float32), N.astype(np.float32)
    rows, cols, vals = [], [], []
    for j in range(len(BP)):
        L = BP[j].astype(np.float32) - P
        d2 = (L * L).sum(1)
        m = np.flatnonzero(d2 < reach * reach)
        d2m = d2[m]
        e = np.clip((N[m] * L[m]).sum(1) / np.sqrt(d2m + 1e-9) * 0.7 + 0.3, 0, 1) / (0.40 + d2m) * (1 - d2m / reach ** 2) ** 2 * BW[j]
        k = e > 1.5e-3
        rows.append(m[k]), cols.append(np.full(int(k.sum()), j)), vals.append(e[k])
    return sparse.csr_matrix((np.concatenate(vals), (np.concatenate(rows), np.concatenate(cols))), shape=(len(P), len(BP)), dtype=np.float32)


# ---------------------------------------------------------------- surfaces
def sky(D):
    """night sky by direction: deep blue, a little paler low down, a few stars, the dark line of far woods"""
    el, az = np.arcsin(np.clip(D[:, 1], -1, 1)), np.arctan2(D[:, 0], D[:, 2])
    c = mix(np.array([0.030, 0.045, 0.105]), np.array([0.006, 0.011, 0.036]), np.clip(el / 0.75, 0, 1)[:, None] ** 0.6)
    cl = 0.6 * vnoise(az * 3.0 + 3, el * 9.0) + 0.4 * vnoise(az * 8 + 7, el * 22.0)
    cloud = smooth(0.45, 0.85, cl) * smooth(0.04, 0.3, el)
    c += cloud[:, None] * np.array([0.012, 0.018, 0.036])
    g = 150.0
    star = (hash01(np.floor(az * g) + np.floor(el * g) * 131.0) > 0.9984) * (1 - cloud) * (el > 0.10)
    c += star[:, None] * (0.10 + 0.55 * hash01(np.floor(az * g) * 3.3 + np.floor(el * g)) ** 2)[:, None] * np.array([0.8, 0.85, 1.0])
    tooth = 1 - 2 * np.abs(frac(az * 90 + 0.3 * hash01(np.floor(az * 90))) - 0.5)
    r2 = 0.035 + 0.016 * (np.sin(az * 5.0 + 4.0) + 0.5 * np.sin(az * 13.0)) + 0.014 * tooth * (0.4 + hash01(np.floor(az * 90) + 7))
    c[el < r2] = np.array([0.008, 0.013, 0.026])
    return c


def paint(P, N, ID, T, prims):
    """what everything is made of: clapboard, window glass, snow in its several kinds, brick, spruce.
    Colour, steady glow, the glow of the rooms when they are lit, and which window a pixel belongs to"""
    TAG = np.array([p[4] for p in prims] + [""], dtype=object)[ID]
    A = np.array([p[3] for p in prims] + [np.zeros(3)])[ID]
    EM, EMW, WID = np.zeros_like(A), np.zeros_like(A), np.full(len(P), -1)
    x, y, z = P.T
    v = P - HO
    xl, zl, nx, nz = v @ HX, v @ HZ, N @ HX, N @ HZ
    near = 1 / (1 + T / 30.0)
    m = TAG == "snow"                                                                  # the ground
    k = 0.80 + 0.20 * vnoise(x / 2.3, z / 1.5) + 0.10 * (vnoise(x / 0.45, z / 0.30) - 0.5) * near
    street = (z > 3.0) & (z < KERB)
    ruts = (np.abs(z - 4.9) < 0.20) | (np.abs(z - 6.35) < 0.20) | (np.abs(z - 7.55) < 0.17) | (np.abs(z - 8.9) < 0.17)
    k = np.where(street, 0.40 + 0.12 * vnoise(x / 3.0, z * 2.5) - 0.17 * ruts * (0.5 + 0.5 * vnoise(x / 1.5, z)), k)
    pa, pb = (P - STEPS) @ PU, (P - STEPS) @ PV
    path = (((np.abs(pb) < 0.58) & (pa > 0)) | (np.hypot(pa, pb) < 0.85)) & (z >= KERB)
    k = np.where(path, 0.44 + 0.12 * vnoise(xl * 5, zl * 3), k)
    drive = (xl > GX0 + 0.45) & (xl < GX1 + 0.1) & (zl < GZ0) & (z >= KERB)
    k = np.where(drive, 0.82 - 0.26 * ((np.abs(xl - GD0 - 0.5) < 0.2) | (np.abs(xl - GD1 + 0.5) < 0.2)) + 0.08 * vnoise(xl * 2, zl), k)
    A[m] = SNOW * k[m, None]
    A[m & street] *= np.array([0.86, 0.94, 1.08])
    m = (TAG == "drift") | (TAG == "snowcap")
    A[m] *= (0.86 + 0.14 * vnoise(x * 2.1 + y * 3, z * 2.1))[m, None]
    for i in np.unique(ID[TAG == "slab"]):                                             # roofs: snow on top, a dark board under it
        m = ID == i
        q = prims[i][5]
        h, nd = (P[m] - q["c"]) @ q["n"], N[m] @ q["n"]
        c = SNOW * (0.88 + 0.12 * vnoise(x[m] * 1.3, (y[m] + z[m]) * 1.3))[:, None]
        c[(nd < -0.7) | ((np.abs(nd) < 0.7) & (h < -q["th"] * 0.16))] = WOOD
        A[m] = c
    m = TAG == "wall"
    if m.any():
        c = SIDING * (1 - 0.34 * (frac(y / 0.19) < 0.17))[:, None] * (0.92 + 0.08 * hash01(np.floor(y / 0.19) * 3.1))[:, None]
        F = m & (nz < -0.7) & (np.abs(zl) < 0.03)
        Lf = m & (nx < -0.7) & (np.abs(xl + MW) < 0.03)
        G = m & (nz < -0.7) & (np.abs(zl - GZ0) < 0.03)
        c[F & (np.abs(xl) > MW - 0.13)] = TRIM
        c[Lf & ((zl < 0.13) | (zl > MD - 0.13))] = TRIM
        c[Lf & (y > WH)] *= np.array([0.80, 0.84, 0.90])
        c[(F | Lf) & (y < 0.5)] = (0.20, 0.20, 0.21)
        for k_, (f, a0, y0, y1, hw) in enumerate(WINS):
            on = F if f == "F" else Lf
            da = (xl if f == "F" else zl) - a0
            c[on & (np.abs(da) < hw + 0.10) & (y > y0 - 0.10) & (y < y1 + 0.10)] = TRIM
            c[on & (np.abs(da) < hw + 0.16) & (y > y0 - 0.20) & (y < y0 - 0.08)] = SNOW
            g = on & (np.abs(da) < hw) & (y > y0) & (y < y1)
            bars = (np.abs(da) < 0.035) | (np.abs(y - (y0 + y1) / 2) < 0.035)
            c[g & ~bars] = (0.02, 0.03, 0.05)
            EM[g & ~bars] = np.array([0.006, 0.010, 0.022])
            cur = 0.55 + 0.45 * smooth(hw * 0.95, hw * 0.35, np.abs(da))               # curtains drawn back
            EMW[g & ~bars] = (WARM * (0.55 + 0.3 * hash01(k_ * 7.7)))[None, :] * (cur * (0.8 + 0.3 * (y - y0) / (y1 - y0)))[g & ~bars, None]
            WID[g] = k_
        a0, y0, y1, hw = DOOR                                                          # the front door, and its wreath
        c[F & (np.abs(xl - a0) < hw + 0.10) & (y > y0) & (y < y1 + 0.10)] = TRIM
        d = F & (np.abs(xl - a0) < hw) & (y > y0) & (y < y1)
        pan = (np.abs(np.abs(xl - a0) - 0.25) < 0.16) & ((np.abs(y - 0.95) < 0.30) | (np.abs(y - 1.95) < 0.38))
        c[d] = np.where(pan[d, None], np.array([0.40, 0.045, 0.04]), np.array([0.52, 0.07, 0.055]))
        rr = np.hypot(xl - a0, y - 1.86)
        wr = d & (rr > 0.16) & (rr < 0.37)
        c[wr] = np.array([0.03, 0.17, 0.06]) * (0.6 + 0.9 * hash01(np.floor(xl * 31) + np.floor(y * 31) * 9))[wr, None]
        c[d & (np.abs(xl - a0) < 0.11) & (np.abs(y - 1.53) < 0.075)] = (0.75, 0.05, 0.04)
        gd = G & (xl > GD0) & (xl < GD1) & (y < 2.3)                                   # the garage door: panels, a row of little panes
        gw = (GD1 - GD0) / 3
        c[G & (xl > GD0 - 0.12) & (xl < GD1 + 0.12) & (y < 2.42)] = TRIM
        c[gd] = np.array([0.36, 0.36, 0.37]) * (1 - 0.30 * ((frac(y / 0.575) < 0.07) | (frac((xl - GD0) / gw) < 0.05)))[gd, None]
        pane = gd & (y > 1.80) & (y < 2.12) & (np.abs(frac((xl - GD0) / gw) - 0.5) < 0.33)
        c[pane] = (0.02, 0.03, 0.05)
        EM[pane] = np.array([0.006, 0.010, 0.022])
        A[m] = c[m]
    m = TAG == "rail"
    A[m] = np.where(((frac((xl + zl) / 0.40) < 0.22) | (y > 1.20) | (y < 0.58))[m, None], TRIM * 0.8, SIDING * 0.75)
    m = TAG == "porch"
    A[m & (N[:, 1] > 0.7)] = mix(WOOD * 1.5, SNOW, smooth(-0.9, -1.7, zl)[m & (N[:, 1] > 0.7), None])
    m = TAG == "chimney"
    A[m & ((frac(y / 0.16) < 0.18) | (frac((xl + zl) / 0.4 + np.floor(y / 0.16) * 0.5) < 0.08))] = (0.42, 0.38, 0.35)
    m = (TAG == "fir") | (TAG == "pine")
    if m.any():
        g = np.where(TAG[m] == "fir", 1.35, 0.55)
        sn = hash01(np.floor(x[m] * 3.3 * g) + np.floor(y[m] * 4.5 * g) * 7 + np.floor(z[m] * 3.3 * g) * 3)
        A[m] *= (0.6 + 0.8 * sn)[:, None]
        w = sn > np.where(TAG[m] == "fir", 0.70, 0.42)
        A[np.flatnonzero(m)[w]] = (0.70, 0.78, 0.92)
    m = TAG == "scarf"
    A[m & (frac(y / 0.07 + x / 0.09) < 0.4)] = (0.75, 0.72, 0.65)
    EM[TAG == "lampglass"] = WARM * 3.2
    for i in np.unique(ID[(TAG == "nb") | (TAG == "nbroof")]):                         # the neighbours' houses
        q = prims[i][5]
        m = ID == i
        u, yy, side = x[m] - q["x0"], y[m], np.abs(N[m, 0]) > 0.7
        if prims[i][4] == "nbroof":
            c = SNOW * (0.86 + 0.14 * vnoise(u * 0.8, z[m] * 1.5))[:, None]
            c[side] = np.array(q["col"]) * 0.8
            A[m] = c
            continue
        a, span = np.where(side, z[m] - q["z0"], u), np.where(side, q["z1"] - q["z0"], q["x1"] - q["x0"])
        n = np.maximum(np.floor(span / 2.6), 1)
        ci, la = np.floor(a / span * n), (frac(a / span * n) - 0.5) * span / n
        c = np.tile(np.array(q["col"]), (len(u), 1)) * (0.80 + 0.25 * (frac(yy / 0.22) < 0.8))[:, None]
        e = np.zeros_like(c)
        for fl, (y0, y1) in enumerate(((0.95, 2.15), (3.55, 4.70))):
            if fl and q["h"] < 5:
                break
            win = (np.abs(la) < 0.58) & (yy > y0) & (yy < y1)
            c[(np.abs(la) < 0.68) & (yy > y0 - 0.1) & (yy < y1 + 0.1)] = TRIM * 0.8
            hh = hash01(q["seed"] * 7.13 + ci * 1.7 + side * 3.1 + fl * 5.3)
            bars = (np.abs(la) < 0.045) | (np.abs(yy - (y0 + y1) / 2) < 0.04)
            c[win & ~bars] = (0.02, 0.03, 0.05)
            e[win & ~bars & (hh < 0.22)] = WARM * 0.20                                 # somebody is still up
        dr = ~side & (np.abs(x[m] - q["door"]) < 0.5) & (yy < 2.15)
        c[~side & (np.abs(x[m] - q["door"]) < 0.62) & (yy < 2.27)] = TRIM * 0.8
        c[dr] = (0.10, 0.16, 0.12)
        e[dr] = 0
        A[m], EM[m] = c, e
    return A, EM, EMW, WID


# ---------------------------------------------------------------- everything that stands still, cast once
def cached(name, key, make):
    path = os.path.join(tempfile.gettempdir(), f"light-show-{name}-{key}.pkl")
    if os.path.exists(path):
        return pickle.load(open(path, "rb"))
    out = make()
    pickle.dump(out, open(path, "wb"), protocol=4)
    return out


def md5(*things):
    return hashlib.md5(pickle.dumps(things)).hexdigest()[:12]


class Bake:
    """what the camera sees, once: for every fine pixel a point, a normal, a colour; the night's own light on it;
    the light of each lamp; and the light of each of the thousand bulbs"""

    def __init__(self):
        prims = build()
        geo = [(p[0], p[1], p[2]) for p in prims]
        key = md5(geo, EYE, YAW, FOV, HORIZON, WW, HH)
        ys, xs = np.mgrid[0:HH, 0:WW]
        D = CF + ((xs.ravel() + 0.5 - WW / 2) / FOC)[:, None] * CR - ((ys.ravel() + 0.5 - CY) / FOC)[:, None] * CU
        D = fix(D / np.linalg.norm(D, axis=1, keepdims=True))
        solid = [p for p in prims if p[4] != "lampglass"]

        def gbuf():
            T, P, N, ID = cast(prims, EYE, D)
            h = T < INF
            ao, moon = np.ones(len(P)), np.zeros(len(P))
            ao[h] = occlusion(P[h], N[h], solid, np.random.default_rng(3))
            ml = np.clip(N[h] @ MOON, 0, 1)
            lit = ml > 0
            ml[lit] *= ~shadowed(P[h][lit] + N[h][lit] * 2e-2, np.tile(MOON, (int(lit.sum()), 1)), 80.0, solid)
            moon[h] = ml
            return T, P.astype(np.float32), N.astype(np.float32), ID, ao.astype(np.float32), moon.astype(np.float32)

        self.T, P, N, self.ID, ao, moon = cached("g", key, gbuf)
        P, N = P.astype(float), N.astype(float)
        self.hit = h = self.T < INF
        self.ALB, self.EM, self.EMW, self.WID = paint(P, N, self.ID, self.T, prims)
        self.EM[~h] = sky(D[~h])
        self.E0 = (NIGHT * (0.055 + 0.105 * np.clip(N[:, 1:2], 0, 1)) * (0.35 + 0.65 * ao[:, None]) + MOONC * 0.12 * moon[:, None]).astype(np.float32)
        self.fog = np.exp(-np.minimum(self.T, 500.0) / 190.0)[:, None].astype(np.float32)

        def lampmaps():
            out = {}
            for name, S, col, sh in LAMPS:
                e = np.zeros(len(P))
                e[h] = pointlight(S, P[h], N[h], solid if sh else None)
                out[name] = out.get(name, 0) + (e[:, None] * col).astype(np.float32)
            return out

        self.LM = cached("l", md5(key, [(a, b, c, d) for a, b, c, d in LAMPS]), lampmaps)
        self.BP = np.array([b[0] for b in BULBS])
        self.BC = np.array([b[1] for b in BULBS])
        self.BCH = np.array([b[2] for b in BULBS])
        self.BK = np.array([b[3] for b in BULBS])
        self.BU = np.array([b[4] for b in BULBS])
        self.BW = np.array([b[5] for b in BULBS])
        Ph, Nh = np.where(h[:, None], P, 1e6), N
        self.G = cached("b", md5(key, self.BP, self.BW), lambda: glowmap(Ph, Nh, self.BP, self.BW))
        bx, by, bd = project(self.BP)                                                  # where each bulb is in the picture, if it is seen
        ok = (bx > 1) & (bx < WW - 2) & (by > 1) & (by < HH - 2)
        j = np.clip(by.astype(int), 0, HH - 1) * WW + np.clip(bx.astype(int), 0, WW - 1)
        self.bx, self.by, self.bd, self.bok = bx, by, bd, ok & (bd < self.T[j] + 0.30)
        cell = np.floor(self.BP / 3.0) * 10 + self.BCH[:, None]                        # bulbs in clumps: each clump is one far lamp with shadows
        _, self.clump = np.unique(cell, axis=0, return_inverse=True)
        self.clump = self.clump.ravel()
        nc = self.clump.max() + 1
        self.CP = np.stack([np.bincount(self.clump, self.BP[:, i], nc) for i in range(3)], 1) / np.bincount(self.clump, minlength=nc)[:, None]
        self.Tlo = self.T.reshape(H, SS, W, SS).min((1, 3)).ravel()
        casters = [p for p in solid if p[4] != "fir"]
        tag = np.array([p[4] for p in prims] + [""], dtype=object)[self.ID]

        def mirror():
            """the street is packed snow with ice in the ruts: where does each of its pixels see the show mirrored?"""
            st = np.flatnonzero(h & (tag == "snow") & (P[:, 2] > 3.0) & (P[:, 2] < KERB))
            x, z = P[st, 0], P[st, 2]
            Nn = np.stack([(vnoise(x * 1.5, z * 5.0) - 0.5) * 0.10 + (vnoise(x * 5.0, z * 13.0) - 0.5) * 0.04, np.ones(len(st)),
                           (vnoise(x * 1.2 + 9, z * 4.0) - 0.5) * 0.16 + (vnoise(x * 4.0 + 5, z * 12.0) - 0.5) * 0.07], 1)
            Nn /= np.linalg.norm(Nn, axis=1, keepdims=True)
            R = D[st] - 2 * (D[st] * Nn).sum(1)[:, None] * Nn
            R[:, 1] = np.abs(R[:, 1]) + 1e-3
            T2, P2, _, _ = cast(solid, P[st] + UP * 1e-2, fix(R))
            Q = np.where((T2 < INF)[:, None], P2, EYE + R * 1e5)
            qx, qy, _ = project(Q)
            ok = (qx >= 0) & (qx < WW) & (qy >= 0) & (qy < HH) & ((Q - EYE) @ CF > 0.1)
            ruts = (np.abs(z - 4.9) < 0.20) | (np.abs(z - 6.35) < 0.20) | (np.abs(z - 7.55) < 0.17) | (np.abs(z - 8.9) < 0.17)
            w = (0.20 + 0.30 * ruts + 0.25 * smooth(0.45, 0.8, vnoise(x * 1.1, z * 3.0))) * (0.8 + 0.4 * vnoise(x * 6.0, z * 20.0))
            return st, np.where(ok, qy.astype(int) * WW + qx.astype(int), -1), w.astype(np.float32)

        self.street, self.RJ, self.RW = cached("m2", key, mirror)

        def farmaps():
            out = np.zeros((len(P), nc), np.float32)
            for i in range(nc):
                out[h, i] = pointlight(self.CP[i], P[h], N[h], casters, 0.3, 7.0)
            return out

        self.FAR = cached("f", md5(key, self.CP), farmaps)


THE = []


def stage():
    if not THE:
        THE.append(Bake())
    return THE[0]


# ---------------------------------------------------------------- the show: a level for every channel
def state(**kw):
    """the show at one instant. roof, win, tree, deer, cane, arch: a number, or one per window/deer/arch, or a function of
    where a bulb is along its string and which group it is in; star and rooms: a number; burst: the star's flash;
    nbl, nbr: the neighbours' porch lights; spot: the spotlight behind the snowman; arm: his swing (-1..1), wave: both
    arms up (0..1); t: seconds, for the snow and the smoke"""
    S = dict(roof=0.0, win=0.0, tree=0.0, deer=0.0, cane=0.0, arch=0.0, star=0.0, burst=0.0, rooms=0.0, nbl=0.0, nbr=0.0, spot=0.0, arm=0.0, wave=0.0, t=0.0)
    S.update(kw)
    return S


def per(B, ch, v, by="k"):
    """the level of every bulb in one channel: v is a number, or a list indexed by the bulb's group, or a function of where it is along the string"""
    m = B.BCH == CHAN[ch]
    if callable(v):
        return m, v(B.BU[m], B.BK[m])
    v = np.asarray(v, float)
    return m, (np.full(int(m.sum()), float(v)) if v.ndim == 0 else v[B.BK[m] % len(v)])


def levels(B, S):
    lv = np.zeros(len(B.BP))
    for ch in ("roof", "win", "tree", "deer", "cane", "arch", "nbl", "nbr"):
        m, v = per(B, ch, S[ch])
        lv[m] = v
    m = B.BCH == CHAN["cane"]
    m = B.BCH == CHAN["star"]
    lv[m] = S["star"] * (1 + 1.5 * S["burst"])
    i = np.arange(len(lv))
    tw = 0.90 + 0.10 * np.sin(S["t"] * (2.0 + 3.0 * hash01(i * 1.0)) + i * 2.1)        # no two bulbs are quite alike
    return lv * tw * (0.85 + 0.3 * hash01(i * 3.7))


def since(T, t):
    """seconds since the latest of the times T (a long time, before the first), and which one it was"""
    i = int(np.searchsorted(T, t + 1e-9)) - 1
    return (t - T[i] if i >= 0 else 1e9), i


LOOP = music.LOOP
ALL_T = np.array(music.STOPS + [music.T_HIT])              # the five times the whole band hits together
WIRED = (("crash", music.CRASH_T), ("snare", music.SNARE_T), ("kick", music.KICK_T), ("guitar", music.NOTE_T), ("bass", music.BASS_T),
         ("bells", music.BELL_T), ("hat", music.HAT_T))    # which player each channel listens to
SAYS = {}


def show(t):
    """the show at second t, read off the score. The roofline is the guitar: alone, it chases on bulb by bulb, a stretch
    to a note; with the band, every note lights the bulbs of its own colour and sends a spark along the string.
    The tree is the kick, the windows the snare, the reindeer the bass (they take turns), the candy canes the hi-hat
    (on the beat the near ones, off it the far ones), the arches the sleigh bells (one after the other down the path),
    the neighbours' porch lights the cymbal. The snowman keeps time. On the four stops and the last chord everything
    is on at once, and the star waits for the last chord"""
    t = t % LOOP
    S = state(t=t)
    SAYS.clear()
    SAYS.update(part="dark", channel="", note="", bass="", beat=0)
    if t < music.T_INTRO:
        return S
    dn, n = since(music.NOTE_T, t)
    da, ia = since(ALL_T, t)
    hit = 0.45 * math.exp(-da / 0.16) if t >= music.T_HIT else 0.95 * math.exp(-da / 0.24) - 0.48     # all together: four flashes, then on for good
    name = music.LEAD[n][2][-1]
    SAYS.update(part="guitar intro", note=name, beat=int((t - music.T_BAND) // music.BEAT),
                channel=min((since(T, t)[0], k, who) for k, (who, T) in enumerate(WIRED))[2])
    ds, _ = since(music.SNARE_T, t)
    if t < music.T_BAND:                                   # the guitar alone: the roofline comes on, a stretch to a note
        lo_, hi_ = n / music.N_INTRO, (n + 1) / music.N_INTRO
        head = lo_ + (hi_ - lo_) * min(dn / 0.06, 1.0)
        S["roof"] = lambda u, k: (u <= head) * (0.80 + 1.9 * math.exp(-dn / 0.14) * (u > lo_ - 0.02))
        S["win"] = 1.1 * math.exp(-ds / 0.12)              # (the drummer's two taps before the band comes in)
        return S
    full = t >= music.T_STOPS
    SAYS["part"] = "last chord" if t >= music.T_HIT else "everything on" if full else "snowman swings" if t >= music.T_SWING else \
        "the neighbours" if t >= music.T_NEIGH else "the band"
    held = dn < music.LEAD[n][1] * music.BEAT
    flash, col = max(math.exp(-dn / 0.20), 0.5 * held), music.NOTE_C[n]
    if full:
        S["roof"] = 1.0 + hit
    else:
        S["roof"] = lambda u, k: 0.36 + 1.35 * flash * (k == col) + 0.9 * np.exp(-((u - dn / 0.45) / 0.07) ** 2)
    dk, _ = since(music.KICK_T, t)
    S["tree"] = 1.0 + hit if full else (lambda u, k: 0.42 + 1.15 * np.exp(-np.maximum(dk - 0.05 * u, 0) / 0.19) * (dk >= 0.05 * u - 0.017))
    S["win"] = 1.0 + hit if full else 0.07 + 1.3 * math.exp(-ds / 0.13)
    db, nb = since(music.BASS_T, t)
    SAYS["bass"] = music.WALK[nb][2][0]
    S["deer"] = 1.0 + hit if full else [1.25 * max(math.exp(-db / 0.5), 0.45) if nb % 2 == k else 0.10 for k in (0, 1)]
    dh, nh = since(music.HAT_T, t)
    S["cane"] = 1.0 + hit if full else [1.25 * max(math.exp(-dh / 0.30), 0.5) if nh % 2 == k else 0.05 for k in (0, 1)]
    _, nj = since(music.BELL_T, t)
    S["arch"] = 1.0 + hit if full else [0.07 + 1.3 * sum(math.exp(-(t - music.BELL_T[j]) / 0.24) for j in range(max(nj - 5, 0), nj + 1) if j % 3 == k)
                                        for k in range(3)]
    dc, _ = since(music.CRASH_T, t)
    for ch, t_on in (("nbl", music.CRASH_T[0]), ("nbr", music.CRASH_T[1])):
        if t >= t_on:                                      # a porch light flicks on (and stutters once), then jumps with every crash
            S[ch] = 0.0 if 0.085 < t - t_on < 0.125 else 0.50 + 1.1 * math.exp(-dc / 0.30) + 0.5 * (t >= music.T_HIT)
    if t >= music.T_SWING:                                 # the snowman: a spotlight comes up on him and his arms swing, one way a beat
        S["spot"] = float(smooth(0, 0.25, t - music.T_SWING))
        b = (t - music.T_BAND) / music.BEAT
        S["arm"] = (1 if int(b) % 2 == 0 else -1) * (2 * float(smooth(0, 0.16, (b % 1) * music.BEAT)) - 1)
    if full:
        S["arm"], S["wave"], S["rooms"] = 0.0, (1.0 if t >= music.T_HIT else 0.35 + 0.65 * math.exp(-da / 0.22)), 1.0
    if t >= music.T_HIT:
        S["star"], S["burst"] = 1.0, 0.25 + 0.95 * math.exp(-da / 0.45)
    return S


# ---------------------------------------------------------------- drawing small things on the picture
def dab(img, x, y, col, ok, w_=None, h_=None):
    """add light at fractional pixel places, shared between the four pixels around each"""
    w_, h_ = w_ or img.shape[1], h_ or img.shape[0]
    flat = img.reshape(-1, 3)
    x, y = x - 0.5, y - 0.5
    xi, yi = np.floor(x).astype(int), np.floor(y).astype(int)
    fx, fy = x - xi, y - yi
    for dx, dy, w in ((0, 0, (1 - fx) * (1 - fy)), (1, 0, fx * (1 - fy)), (0, 1, (1 - fx) * fy), (1, 1, fx * fy)):
        xx, yy = xi + dx, yi + dy
        k = ok & (xx >= 0) & (xx < w_) & (yy >= 0) & (yy < h_)
        np.add.at(flat, yy[k] * w_ + xx[k], col[k] * w[k, None])


def blur(a, k):
    """a soft blur: three passes of a box 2k+1 wide, each way"""
    a = a.astype(np.float32)
    for ax in (0, 1):
        n = a.shape[ax]
        for _ in range(3):
            pad = [(0, 0)] * 3
            pad[ax] = (k + 1, k)
            c = np.cumsum(np.pad(a, pad, mode="edge"), axis=ax, dtype=np.float64)
            hi, lo = [slice(None)] * 3, [slice(None)] * 3
            hi[ax], lo[ax] = slice(2 * k + 1, 2 * k + 1 + n), slice(0, n)
            a = ((c[tuple(hi)] - c[tuple(lo)]) / (2 * k + 1)).astype(np.float32)
    return a


def glow(img, x, y, col, s, rays=0.0):
    """a soft round glow in the snowy air, with the four rays of a star if asked"""
    ys, xs = np.mgrid[0:H, 0:W]
    dx, dy = xs + 0.5 - x, ys + 0.5 - y
    r2 = dx * dx + dy * dy
    k = np.exp(-r2 / (2 * s * s)) * 0.55 + np.exp(-r2 / (14 * s * s)) * 0.10
    if rays:
        k += rays * (np.exp(-np.minimum(np.abs(dx), np.abs(dy)) ** 2 / 0.5) * np.exp(-r2 / (s * 2.0) ** 2) * 1.3
                     + np.exp(-(np.abs(dx) - np.abs(dy)) ** 2 / 1.0) * np.exp(-r2 / (s * 1.1) ** 2) * 0.6)
    img += k[..., None] * np.asarray(col)


def arms(img, B, S, E):
    """the snowman's two stick arms, thick enough to see from across the street, snow along their tops and a red mitten
    on each: they swing together with the beat, or both go up. The spotlight behind him catches them"""
    s = SNOWMAN
    rim = np.array([0.10, 0.12, 0.16]) + np.array([0.75, 0.88, 1.0]) * 0.5 * S["spot"]
    for sgn in (-1, 1):
        a = math.radians(18 + 36 * sgn * S["arm"] + 46 * S["wave"])
        sh = s + np.array([sgn * 0.33, 1.22, -0.05]) * MAN
        d = np.array([sgn * math.cos(a), math.sin(a), -0.10])
        segs = [(sh, sh + d * 0.56, 0.062, (0.50, 0.37, 0.25)), (sh + d * 0.62, sh + d * 0.66, 0.095, (0.85, 0.07, 0.05))]
        for p, q, r, col in segs:
            k = np.linspace(0, 1, 80)[:, None]
            x, y, dd = project(p + (q - p) * k)
            rad = r * FOC / dd                                                         # half its thickness, in fine pixels
            n = int(rad.max()) + 1
            for oy in range(-n, n + 1):
                for ox in range(-n, n + 1):
                    m = np.hypot(ox, oy) <= np.maximum(rad, 0.6)
                    xi, yi = np.clip((x + ox).astype(int), 0, WW - 1)[m], np.clip((y + oy).astype(int), 0, HH - 1)[m]
                    top = oy < -0.45 * rad[m]
                    lit = E[yi * WW + xi] * 0.9 + rim * np.where(top, 1.0, 0.45)[:, None]
                    c = np.where(top[:, None] & (r < 0.09), np.array([0.80, 0.86, 0.97]), np.array(col))
                    img[yi, xi] = c * lit


def snowfall(img, B, S, lights):
    """the snow: a few thousand flakes in the air between us and the house, each lit by whatever is on near it"""
    rng = np.random.default_rng(17)
    n = 2600
    u = rng.random((n, 3))
    t = S["t"]
    z = 1.2 + 30.0 * u[:, 2] ** 1.5
    fall = 0.9 + 1.0 * rng.random(n)
    x = (u[:, 0] * 44.0 + 0.35 * t + 0.25 * np.sin(t * 0.9 + u[:, 1] * 30)) % 44.0 - 22.0
    y = (u[:, 1] * 14.0 - fall * t) % 14.0 - 0.5
    p0 = np.stack([x, y, z], 1)
    p1 = p0 + np.stack([0.35 + 0 * z, -fall, 0 * z], 1) / 30.0
    x0, y0, d = project(p0)
    x1, y1, _ = project(p1)
    x0, y0, x1, y1 = x0 / SS, y0 / SS, x1 / SS, y1 / SS
    ok = (x0 > -5) & (x0 < W + 5) & (y0 > -5) & (y0 < H + 5)
    ok &= d < B.Tlo[np.clip(y0.astype(int), 0, H - 1) * W + np.clip(x0.astype(int), 0, W - 1)]
    c = np.tile(np.array([0.30, 0.38, 0.60]) * 0.30, (n, 1))
    for Sp, col in lights:
        c += (1.0 / (3.0 + ((p0 - Sp) ** 2).sum(1)))[:, None] * col
    size = np.clip(3.4 / d, 0.13, 1.6)[:, None]
    for k in range(4):
        f = (k + 0.5) / 4
        dab(img, x0 + (x1 - x0) * f, y0 + (y1 - y0) * f, c * size * 0.30, ok)


def smoke(img, B, S, lights):
    """smoke from the chimney: two thin strands of many small puffs that rise, lean with the wind, spread and thin out"""
    t = S["t"]
    ys, xs = np.mgrid[0:H, 0:W]
    col = np.array([0.050, 0.058, 0.080])
    for Sp, c in lights:
        col = col + c * 0.10 / (6.0 + ((CHIM + UP * 1.5 - Sp) ** 2).sum())
    out = np.zeros((H, W))
    n = 44
    for k in range(n):
        age = (t * 0.2 + k / n) % 1.0
        st = k % 2 * 2 - 1
        sway = 0.10 * math.sin(k * 2.1 + t * 0.9) + st * (0.05 + 0.22 * age) * math.sin(age * 7.0 + k * 0.37 + st)
        p = CHIM + np.array([1.5 * age ** 1.5 + sway, 0.05 + 3.6 * age ** 0.9, 0.0])
        x, y, d = project(p)
        x, y = x[0] / SS, y[0] / SS
        s = (0.07 + 0.36 * age) * FOC / SS / d[0]
        a = 0.55 * smooth(0, 0.06, age) * (1 - age) ** 1.6 / (0.6 + s * 0.45)
        out += np.exp(-((xs + 0.5 - x) ** 2 + (ys + 0.5 - y) ** 2) / (2 * s * s)) * a
    img += (1 - np.exp(-out * 0.9))[..., None] * col * 1.6


INFO = {}
NEARK, FARK = 0.034, 0.046
CORE = np.array([1.7, 1.15, 1.25, 0.75, 0.95, 1.00, 0.9, 2.2, 2.2])                    # how bright a bulb of each channel is drawn
BIG = np.array([1, 0, 0, 0, 0, 0, 0, 1, 1], bool)
FINE = np.array([0, 0, 0, 1, 1, 1, 0, 0, 0], bool)


def scene(S):
    """one 270 x 300 frame of the show in state S"""
    B = stage()
    lv = levels(B, S)
    E = B.E0 + B.LM["lamp"]
    for name, k in (("nbl", S["nbl"]), ("nbr", S["nbr"]), ("rooms", S["rooms"]), ("spot", S["spot"]), ("star", S["star"] * (0.35 + 1.0 * S["burst"]))):
        if k > 0:
            E = E + B.LM[name] * k
    E = E + (B.G @ (lv[:, None] * B.BC).astype(np.float32)) * NEARK                    # every bulb's light on the snow and the boards
    cl = np.stack([np.bincount(B.clump, (lv * B.BW) * B.BC[:, i], len(B.CP)) for i in range(3)], 1)       # and, farther off, every clump's,
    E = E + (B.FAR @ cl.astype(np.float32)) * FARK                                     # over the lawn and the street, with shadows
    img = B.ALB * E + B.EM
    w = B.WID >= 0
    img[w] += B.EMW[w] * S["rooms"]
    img = img * B.fog + np.array([0.010, 0.016, 0.040]) * (1 - B.fog) * B.hit[:, None]
    img = img.reshape(HH, WW, 3)
    arms(img, B, S, E)
    lay = np.zeros((HH, WW, 3), np.float32)                                            # the bulbs themselves: a point each, and a halo
    size = np.clip(15.0 / B.bd, 0.55, 1.25)
    core = (B.BC * (lv * size * CORE[B.BCH])[:, None]).astype(np.float32) * (SS * SS)
    fine = np.zeros((HH, WW, 3), np.float32)                                           # the small close-set ones get no halo, or they'd run together
    dab(lay, B.bx, B.by, core, B.bok & ~FINE[B.BCH])
    dab(fine, B.bx, B.by, core, B.bok & FINE[B.BCH])
    big = B.bok & BIG[B.BCH]                                                           # the big bulbs are more than one dot
    for ox, oy in ((-0.7, 0), (0.7, 0), (0, -0.7), (0, 0.7)):
        dab(lay, B.bx + ox * SS, B.by + oy * SS, core * 0.30, big)
    off = np.array([0.020, 0.022, 0.028]) * (SS * SS)                                  # an unlit bulb is still a little glass
    dab(lay, B.bx, B.by, np.tile(off, (len(lv), 1)) * (B.BW > 0.4)[:, None], B.bok & (lv < 0.02))
    k1, k2 = 1 * SS, 5 * SS
    img = img + fine + blur(fine, k1) * ((k1 + 0.5) ** 2 * 6.28 * 0.02 / SS ** 2) + lay * 0.80 + blur(lay, k1) * ((k1 + 0.5) ** 2 * 6.28 * 0.085 / SS ** 2) + blur(lay, k2) * ((k2 + 0.5) ** 2 * 6.28 * 0.009 / SS ** 2)
    soft = blur(img, SS).reshape(-1, 3)                                                # the street's ice mirrors all of it, brokenly
    ok = B.RJ >= 0
    img.reshape(-1, 3)[B.street[ok]] += soft[B.RJ[ok]] * B.RW[ok, None] * 1.4
    img = img.reshape(H, SS, W, SS, 3).mean((1, 3))
    lights = [(B.CP[i], cl[i] * 0.07) for i in np.flatnonzero(cl.sum(1) > 0.05)] + [(POST + UP * LANTERN, WARM * 7.0)]    # light in the air
    x, y, d = project(POST + UP * LANTERN)
    glow(img, x[0] / SS, y[0] / SS, WARM * 0.7, 0.55 * FOC / SS / d[0])
    for q in NEIGH:
        if S[q["ch"]] > 0:
            p = np.array([q["lx"], 2.25, q["z0"] - 0.12])
            x, y, d = project(p)
            glow(img, x[0] / SS, y[0] / SS, WARM * 0.6 * S[q["ch"]], 0.5 * FOC / SS / d[0])
            lights.append((p, WARM * 3.0 * S[q["ch"]]))
    if S["star"] > 0:
        x, y, d = project(STAR)
        glow(img, x[0] / SS, y[0] / SS, np.array(GOLD) * S["star"] * (0.20 + 0.30 * S["burst"]), (0.6 + 0.8 * S["burst"]) * FOC / SS / d[0], rays=0.25 + S["burst"])
        lights.append((STAR, np.array(GOLD) * 3.0 * S["star"] * (0.4 + S["burst"])))
    smoke(img, B, S, lights)
    snowfall(img, B, S, lights)
    img = (1 - np.exp(-img * 1.7)) ** (1 / 2.2)
    img = img + (img * img * (3 - 2 * img) - img) * 0.35                               # deeper shadows, brighter lights
    img = np.clip(img + (img - img.mean(2, keepdims=True)) * 0.22, 0, 1)               # a touch more colour
    INFO.update(bulbs=len(lv), lit=int((lv > 0.05).sum()), seen=int(B.bok.sum()))
    return (img * 255).astype(np.uint8)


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


if __name__ == "__main__":                 # python lightshow.py outdir t [t ...] -> stills at those seconds
    os.makedirs(sys.argv[1], exist_ok=True)
    for t in sys.argv[2:]:
        Image.fromarray(dots(scene(show(float(t))))).save(os.path.join(sys.argv[1], f"t{float(t):05.2f}.png"))
        print(t, SAYS, INFO, flush=True)
