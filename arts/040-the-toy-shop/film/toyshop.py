# toyshop.py: a small old toy shop at midnight. It starts in moonlight; a brass key turns,
# and the toys wake one by one, each with its own light.
# Not pixel art: a tiny 3D renderer in numpy. Boxes, cylinders, ellipsoids and cones in world
# metres, one fixed camera, every lamp a real light, then every pixel becomes a soft round dot.
# The shop itself is cast once and frozen; the toys that move are cast again every frame.
import hashlib, math, os, pickle, sys, tempfile
import numpy as np
from PIL import Image
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import music

W, H, CELL = 270, 300, 4
RX, RY, RZ = 5.0, 3.0, 4.4                 # the shop: x left->right, y up, z towards the street
EYE = np.array([3.62, 1.75, 0.10])         # camera behind the counter, in the near right corner
LOOK = np.array([2.02, 0.80, 3.00])        # looking across the floor into the far left corner
FOV = 64.0
INF = 1e9

WOOD, DARK, CREAM = (0.50, 0.30, 0.14), (0.20, 0.115, 0.06), (0.84, 0.74, 0.55)
FLOORC, CASE, BRASS = (0.50, 0.29, 0.13), (0.88, 0.84, 0.76), (0.86, 0.62, 0.22)
RED, GREEN, GOLD, WHITE = (0.78, 0.10, 0.08), (0.10, 0.40, 0.18), (0.95, 0.70, 0.20), (0.95, 0.94, 0.90)
BLUE, BLACK, FLESH, TEAL = (0.13, 0.26, 0.62), (0.03, 0.03, 0.035), (0.95, 0.72, 0.58), (0.10, 0.27, 0.27)
YEL, ORANGE, PINK, TIN = (1.0, 0.80, 0.16), (0.95, 0.45, 0.08), (0.96, 0.55, 0.66), (0.52, 0.62, 0.70)
BEAR, TAN = (0.55, 0.33, 0.14), (0.86, 0.68, 0.42)

WX0, WX1, WY0, WY1 = 1.62, 4.70, 0.82, 2.50        # the shop window in the far wall
PANES, BAR = (4, 2), 0.05
SZ0, SZM, SZ1 = 1.50, 3.15, RZ             # the shelves on the left wall: two bays
SY0, SY1, SY2, SD = 0.80, 1.62, 2.44, 0.42 # counter height of the cabinet, the middle board, the top, how deep
CAR = (2.05, 2.35)                         # the carousel, on a low plinth in the middle of the floor
TAB = 0.10                                 # the top of the plinth
TR = 1.05                                  # the train runs round it on a circle of this radius
RUGR = 0.90
CTR = (3.16, 0.95, 1.98, 0.92)             # the counter: from x, from z, to z, its top
MOUSE = np.array([3.31, CTR[3], 1.17])           # the wind-up mouse, on the counter
BALL = np.array([3.08, WY0, RZ - 0.25])        # the music box
TILL = np.array([3.57, CTR[3], 1.88])
TOP = np.array([1.853, 0.0, 1.616])
HORSE = np.array([2.62, 0.0, 3.72])
ROBOT = np.array([0.23, SY1 + 0.02, 3.62])
SOLDIERS = [np.array([0.24, SY1 + 0.02, z]) for z in (2.22, 2.47, 2.72, 2.97)]
TEDDY = np.array([2.27, WY0, RZ - 0.24])       # in the window
JACK = np.array([3.56, CTR[3], 1.10])
HOUSE = np.array([0.23, SY0 + 0.02, 2.62])
CLOCK = np.array([1.06, 2.02, RZ])
PEND = [np.array([2.55, 2.50, 2.75]), np.array([1.15, 2.50, 1.75])]
ZB = RZ + 22.0                             # the painted houses across the street
LAMP = np.array([0.9, 2.75, RZ + 9.0])     # the street lamp
MOON = np.array([0.52, 0.50, 0.69]) / np.linalg.norm([0.52, 0.50, 0.69])

# ---------------------------------------------------------------- geometry
PR = []                                    # every primitive: (kind, a, b, colour, tag, group)


def box(lo, hi, col, tag="", grp="in"):
    PR.append(("box", np.array(lo, float), np.array(hi, float), np.array(col, float), tag, grp))


def cyl(ax, c, r, hl, col, tag="", grp="in"):
    PR.append(("cyl", (ax, np.array(c, float)), (r, hl), np.array(col, float), tag, grp))


def ell(c, r, col, tag="", grp="in"):
    r = (r, r, r) if np.isscalar(r) else r
    PR.append(("ell", np.array(c, float), np.array(r, float), np.array(col, float), tag, grp))


def cone(apex, r, h, col, tag="", grp="in"):
    """point up, round base of radius r, h below the point"""
    PR.append(("cone", np.array(apex, float), (r, h), np.array(col, float), tag, grp))


def chain(p0, p1, r0, r1, n, col, tag=""):
    """a limb: n ellipsoids from p0 to p1, thinning from r0 to r1"""
    for k in np.linspace(0, 1, n):
        ell(np.array(p0) * (1 - k) + np.array(p1) * k, np.array(r0) * (1 - k) + np.array(r1) * k, col, tag)


def kit(fn):
    """a part of a toy, built in its own measurements: returns its primitives instead of adding them to the room"""
    def wrap(*a, **k):
        global PR
        keep, PR = PR, []
        fn(*a, **k)
        out, PR = PR, keep
        return out
    return wrap


def rot_y(a):
    """turn about the upright: a toy's front (its +z) points to (sin a, 0, cos a)"""
    c, s = math.cos(a), math.sin(a)
    return np.array([[c, 0, s], [0, 1.0, 0], [-s, 0, c]])


def rot_x(a):
    """tip forwards (a > 0) or backwards"""
    c, s = math.cos(a), math.sin(a)
    return np.array([[1.0, 0, 0], [0, c, -s], [0, s, c]])


def rot_z(a):
    c, s = math.cos(a), math.sin(a)
    return np.array([[c, -s, 0], [s, c, 0], [0, 0, 1.0]])


EYE3 = np.eye(3)


def xf(prims, M=EYE3, c=(0, 0, 0), s=1.0, grp=None):
    """put a part somewhere: turned by M, scaled by s, moved to c. Parts of parts multiply up"""
    M, c, out = np.asarray(M, float) * s, np.asarray(c, float), []
    for p in prims:
        if p[0] == "xf":
            out.append(("xf", (M @ p[1][0], c + M @ p[1][1]), p[2], p[3], p[4], grp or p[5]))
        else:
            out.append(("xf", (M, c), p, p[3], p[4], grp or p[5]))
    return out


def camera():
    f = LOOK - EYE
    f = f / np.linalg.norm(f)
    r = np.cross([0, 1.0, 0], f)
    r /= np.linalg.norm(r)
    u = np.cross(f, r)
    return f, r, u, (W / 2) / math.tan(math.radians(FOV / 2))


CF, CR, CU, FOC = camera()


# ---------------------------------------------------------------- the shop
def shell():
    """floor, ceiling and beams, two walls, the shop window with its bars and its ledge"""
    box((-1, -0.2, -3), (RX + 1, 0, RZ), FLOORC, "floor", "shell")
    box((-1, RY, -3), (RX + 1, RY + 0.1, RZ + 0.2), (0.60, 0.50, 0.36), "ceil", "shell")
    for z in (1.6, 3.2):
        box((0, RY - 0.18, z - 0.08), (RX + 1, RY, z + 0.08), DARK, "beam", "shell")
    box((0, RY - 0.12, RZ - 0.08), (RX + 1, RY, RZ), DARK, "beam", "shell")
    box((0, RY - 0.12, -3), (0.08, RY, RZ), DARK, "beam", "shell")
    box((-0.16, 0, -3), (0, RY, RZ + 0.16), CREAM, "wall", "shell")                    # left wall
    box((-0.16, 0, RZ), (WX0, RY, RZ + 0.16), CREAM, "wall", "shell")                  # far wall, around the window
    box((WX0, 0, RZ), (WX1, WY0, RZ + 0.16), CREAM, "wall", "shell")
    box((WX0, WY1, RZ), (WX1, RY, RZ + 0.16), CREAM, "wall", "shell")
    box((WX1, 0, RZ), (RX + 1, RY, RZ + 0.16), CREAM, "wall", "shell")
    box((WX0 - 0.12, WY0 - 0.06, RZ - 0.44), (WX1 + 0.12, WY0, RZ + 0.16), WOOD, "board", "shell")   # the display ledge
    box((WX0 - 0.10, WY0, RZ - 0.04), (WX0, WY1 + 0.10, RZ + 0.16), DARK, "frame", "shell")
    box((WX1, WY0, RZ - 0.04), (WX1 + 0.10, WY1 + 0.10, RZ + 0.16), DARK, "frame", "shell")
    box((WX0, WY1, RZ - 0.04), (WX1, WY1 + 0.10, RZ + 0.16), DARK, "frame", "shell")
    for i in range(1, PANES[0]):
        u = WX0 + (WX1 - WX0) * i / PANES[0]
        box((u - BAR / 2, WY0, RZ + 0.03), (u + BAR / 2, WY1, RZ + 0.09), DARK, "frame", "shell")
    v = WY0 + (WY1 - WY0) * 0.70                                                       # one bar across, high up
    box((WX0, v - BAR / 2, RZ + 0.03), (WX1, v + BAR / 2, RZ + 0.09), DARK, "frame", "shell")


def shelves():
    """the left wall: a cabinet with doors, two rows of deep shelves over it, and the low chest under the clock"""
    box((0, 0, SZ0), (0.02, SY2, SZ1), TEAL, "shelfback")
    box((0, 0, SZ0), (SD + 0.10, SY0 - 0.04, SZ1), WOOD, "cabinet")
    box((0, SY0 - 0.04, SZ0 - 0.03), (SD + 0.14, SY0, SZ1), WOOD, "board")
    for z in (SZ0, SZM, SZ1 - 0.02):
        box((0, SY0, z - 0.03), (SD, SY2, z + 0.03), WOOD, "upright")
    box((0, SY1 - 0.04, SZ0), (SD, SY1, SZ1), WOOD, "board")
    box((0, SY2 - 0.02, SZ0 - 0.04), (SD + 0.05, SY2 + 0.05, SZ1), WOOD, "board")
    box((SD + 0.10, 0, RZ - 0.52), (WX0 - 0.16, SY0 - 0.04, RZ), WOOD, "cabinetf")     # the chest on the far wall
    box((SD + 0.10, SY0 - 0.04, RZ - 0.56), (WX0 - 0.13, SY0, RZ), WOOD, "board")


def counter():
    """the shop counter in front of us, the brass till on it"""
    x0, z0, z1, top = CTR
    box((x0 + 0.03, 0, z0 + 0.03), (RX, top - 0.04, z1 - 0.03), WOOD, "counter")
    box((x0, top - 0.04, z0), (RX, top, z1), (0.46, 0.26, 0.11), "countertop")
    global PR
    PR += xf(till(), rot_y(math.radians(196)), TILL, 0.92)


@kit
def till():
    """a brass cash register: drawer, a slope of round keys, the glass with the price flags, a crank"""
    box((-0.21, 0, -0.17), (0.21, 0.09, 0.19), (0.30, 0.17, 0.08), "tilldrawer")
    box((-0.19, 0.09, -0.16), (0.19, 0.17, 0.17), BRASS, "till")
    for k in range(4):                                                                 # the keys, in four steps
        box((-0.19, 0.17 + 0.04 * k, -0.16), (0.19, 0.21 + 0.04 * k, 0.15 - 0.055 * k), BRASS, "tillkeys")
    box((-0.19, 0.33, -0.16), (0.19, 0.47, -0.04), BRASS, "tillhead")
    box((-0.15, 0.36, -0.04), (0.15, 0.45, -0.03), (0.04, 0.04, 0.05), "tillglass", "deco")
    cyl(0, (0, 0.47, -0.10), 0.07, 0.19, BRASS, "tillarch")
    cyl(0, (0.21, 0.24, 0.0), 0.014, 0.03, BRASS, "", "deco")
    box((0.225, 0.24, -0.012), (0.245, 0.36, 0.012), BRASS, "", "deco")
    ell((0.25, 0.37, 0.0), 0.026, (0.10, 0.05, 0.03), "", "deco")
    ell((0, 0.045, 0.195), (0.03, 0.016, 0.014), BRASS, "", "deco")


def middle():
    """the round rug, the pedestal table the carousel stands on"""
    cx, cz = CAR
    cyl(1, (cx, 0.006, cz), RUGR, 0.006, RED, "rug", "deco")
    cyl(1, (cx, TAB / 2, cz), 0.60, TAB / 2, (0.42, 0.24, 0.11), "tabletop")


BLOCKC = [RED, BLUE, YEL, GREEN, (0.90, 0.45, 0.10), (0.55, 0.20, 0.55)]


def blocks(x, y, z, s=0.16, rows=(3, 2, 1), ax=2, seed=0):
    """a little pyramid of alphabet blocks"""
    n = seed
    for j, k in enumerate(rows):
        for i in range(k):
            o = (i - (k - 1) / 2) * (s + 0.01)
            c = (x, y + j * s, z + o) if ax == 2 else (x + o, y + j * s, z)
            box((c[0] - s / 2, c[1], c[2] - s / 2), (c[0] + s / 2, c[1] + s, c[2] + s / 2), BLOCKC[n % 6], "block")
            n += 1


@kit
def ball(r, col):
    ell((0, 0, 0), r, col, "ball")


@kit
def drum(r=0.16, h=0.11):
    cyl(1, (0, h, 0), r, h, WHITE, "drum")


@kit
def boat():
    box((-0.05, 0, -0.17), (0.05, 0.06, 0.17), RED, "")
    ell((0, 0.03, 0.17), (0.05, 0.03, 0.07), RED)
    cyl(1, (0, 0.24, 0.02), 0.008, 0.18, DARK)
    cone((0, 0.42, 0.02), 0.11, 0.30, WHITE, "sail")


@kit
def rings():
    """a stacking toy: a cone of coloured rings on a peg"""
    cyl(1, (0, 0.012, 0), 0.11, 0.012, WOOD)
    cone((0, 0.36, 0), 0.115, 0.34, RED, "rings")
    ell((0, 0.35, 0), 0.03, YEL)


def filler():
    """what else stands about: blocks, balls, a drum, boxes on top of the shelves, a boat in the window"""
    global PR
    blocks(0.20, SY1, 4.04, 0.15, (2, 1), seed=1)                                   # beside the robot
    PR += xf(ball(0.13, RED), c=(0.28, SY2 + 0.18, 3.55))
    PR += xf(drum(0.17, 0.11), c=(0.24, SY2 + 0.05, 2.85))
    for z0, z1, h, col, tag in ((1.95, 2.45, 0.22, (0.16, 0.30, 0.62), "giftstripe"), (2.05, 2.35, 0.16, YEL, "giftdots"),
                                (3.85, 4.25, 0.26, GREEN, "giftdots")):
        y0 = SY2 + 0.05 + (0.22 if h == 0.16 else 0)
        box((0.04, y0, z0), (0.40, y0 + h, z1), col, tag)
    PR += xf(boat(), rot_y(1.2), (0.24, SY2 + 0.05, 3.15))
    x0 = SD + 0.10                                                                     # on the chest under the clock
    PR += xf(ball(0.15, BLUE), c=(x0 + 0.24, SY0 + 0.15, RZ - 0.26))
    blocks(x0 + 0.72, SY0, RZ - 0.26, 0.15, (2, 1), ax=0, seed=2)
    PR += xf(rings(), c=(0.24, SY0, 3.62), s=1.25)
    PR += xf(drum(0.16, 0.10), c=(3.66, CTR[3], 1.50), s=0.55)                         # on the counter: a drum, some blocks
    blocks(3.40, CTR[3], 1.62, 0.105, (2, 1), ax=0, seed=3)
    PR += xf(boat(), rot_y(-1.57), (WX0 + 2.25, WY0, RZ - 0.18), s=1.3)
    cx, cy, cz = CLOCK                                                                 # the wall clock, and its case
    box((cx - 0.30, cy - 0.95, cz - 0.13), (cx + 0.30, cy + 0.36, cz), (0.32, 0.17, 0.08), "clockcase")
    cone((cx, cy + 0.56, cz - 0.065), 0.36, 0.20, (0.26, 0.14, 0.07), "")
    cyl(2, (cx, cy, cz - 0.135), 0.25, 0.012, WHITE, "clockface", "deco")
    box((cx - 0.17, cy - 0.88, cz - 0.137), (cx + 0.17, cy - 0.34, cz - 0.13), (0.05, 0.04, 0.04), "clockglass", "deco")
    for p in PEND:                                                                     # two hanging lamps
        cyl(1, p + (0, 0.34, 0), 0.008, 0.20, BLACK, "", "deco")
        cone(p + (0, 0.14, 0), 0.25, 0.17, (0.08, 0.30, 0.20), "shade", "lamp")
        ell(p + (0, -0.05, 0), (0.05, 0.06, 0.05), WHITE, "pbulb", "lamp")


def house():
    """the dolls' house, on the cabinet: two floors, a stepped red roof, a chimney"""
    @kit
    def h():
        box((-0.48, 0, -0.17), (0.48, 0.46, 0.17), (0.66, 0.30, 0.22), "house")
        for k in range(6):
            hw = 0.21 * (1 - k / 6.5)
            box((-0.51, 0.46 + 0.037 * k, -hw), (0.51, 0.46 + 0.037 * (k + 1), hw), (0.24, 0.30, 0.44), "roof")
        box((0.26, 0.56, -0.05), (0.35, 0.74, 0.04), (0.55, 0.22, 0.15), "roof")
    return xf(h(), rot_y(math.pi / 2), HOUSE)


def outdoors():
    """snow, a low wall, the street lamp, and a painted row of shops across the street"""
    box((-90, -1, RZ + 0.16), (90, -0.15, ZB), (0.80, 0.85, 0.95), "snow", "out")
    box((WX0 - 0.12, WY0 - 0.03, RZ + 0.16), (WX1 + 0.12, WY0 + 0.07, RZ + 0.30), (0.85, 0.90, 1.0), "snowcap", "out")
    lx, ly, lz = LAMP
    box((lx - 0.06, -0.15, lz - 0.06), (lx + 0.06, ly - 0.2, lz + 0.06), (0.04, 0.05, 0.05), "", "out")
    box((lx - 0.20, ly - 0.20, lz - 0.20), (lx + 0.20, ly + 0.20, lz + 0.20), (1.0, 0.80, 0.45), "lampglass", "lamp")
    box((lx - 0.27, ly + 0.20, lz - 0.27), (lx + 0.27, ly + 0.31, lz + 0.27), (0.85, 0.90, 1.0), "snowcap", "out")
    box((-90, -1, ZB), (90, 30, ZB + 0.1), (0.05, 0.07, 0.14), "backdrop", "out")


# ---------------------------------------------------------------- the toys
@kit
def mouse_body():
    """a tin clockwork mouse on wheels, nose to +z: big round ears, a pink nose, a curl of tail"""
    ell((0, 0.105, -0.02), (0.088, 0.088, 0.150), CASE, "mouse")
    ell((0, 0.098, 0.135), (0.062, 0.060, 0.090), CASE, "mouse")
    ell((0, 0.088, 0.225), 0.022, PINK, "nose")
    for s in (-1, 1):
        ell((0.070 * s, 0.200, 0.085), (0.058, 0.058, 0.014), PINK, "ear")
        ell((0.036 * s, 0.135, 0.185), 0.015, BLACK, "eye")
        cyl(0, (0.088 * s, 0.036, -0.06), 0.036, 0.012, RED, "wheel")
    chain((0, 0.07, -0.16), (0.06, 0.025, -0.25), 0.014, 0.012, 4, PINK)
    chain((0.06, 0.025, -0.25), (-0.03, 0.02, -0.33), 0.012, 0.009, 4, PINK)


@kit
def key():
    """a big brass butterfly key on its shaft"""
    cyl(1, (0, 0.06, 0), 0.016, 0.06, BRASS, "keywing")
    for s in (-1, 1):
        ell((0.052 * s, 0.158, 0), (0.054, 0.046, 0.013), GOLD, "keywing")
    ell((0, 0.12, 0), 0.022, GOLD, "keywing")


def mouse(q):
    """the first to wake: its key turns and it shuffles on the spot"""
    parts = mouse_body() + xf(key(), rot_x(-0.22) @ rot_y(q["key"]), (0, 0.17, -0.05), 1.5)
    return xf(parts, rot_y(math.radians(232)) @ rot_x(q["hop"]), MOUSE, 0.84)


@kit
def pony(col):
    """one carousel horse, nose to +z, hung on its pole"""
    cyl(1, (0, 0.10, 0), 0.011, 0.34, GOLD, "brass")
    ell((0, 0, 0), (0.05, 0.055, 0.115), WHITE, "pony")
    ell((0, 0.065, 0.095), (0.034, 0.062, 0.042), WHITE, "pony")
    ell((0, 0.12, 0.14), (0.03, 0.034, 0.058), WHITE, "pony")
    ell((0, 0.10, 0.062), (0.014, 0.062, 0.026), GOLD, "mane")
    ell((0, 0.0, -0.125), (0.017, 0.05, 0.024), GOLD, "mane")
    ell((0, 0.04, -0.01), (0.054, 0.03, 0.05), col, "saddle")
    for s in (-1, 1):
        for z in (-0.075, 0.075):
            cyl(1, (0.024 * s, -0.085, z + 0.01 * s), 0.013, 0.045, WHITE, "pony")


@kit
def carousel_frame():
    cyl(1, (0, 0.035, 0), 0.56, 0.035, RED, "carbase")
    cyl(1, (0, 0.52, 0), 0.06, 0.46, GOLD, "carpole")
    cyl(1, (0, 0.92, 0), 0.22, 0.07, GOLD, "cardrum")
    cyl(1, (0, 1.01, 0), 0.61, 0.03, GOLD, "valance")
    cone((0, 1.34, 0), 0.61, 0.31, RED, "canopy")
    cyl(1, (0, 1.37, 0), 0.014, 0.05, GOLD, "brass")
    ell((0, 1.44, 0), 0.045, GOLD, "brass")


NPONY = 5
SADDLES = [RED, BLUE, GREEN, (0.55, 0.20, 0.55), (0.10, 0.45, 0.50)]
CARC = np.array([CAR[0], TAB, CAR[1]])


def carousel(q):
    parts = carousel_frame()
    for k in range(NPONY):
        a = 2 * math.pi * k / NPONY
        y = 0.42 + 0.07 * math.sin(2 * q["spin"] + k * 2.5)
        parts += xf(pony(SADDLES[k]), rot_y(-a), (0.39 * math.cos(a), y, 0.39 * math.sin(a)), 1.40)
    return xf(parts, rot_y(-q["spin"]), CARC)


def car_bulbs(q):
    """the bulbs round the edge of the canopy"""
    a = np.arange(14) * 2 * math.pi / 14 + q["spin"]
    return CARC + np.stack([0.62 * np.cos(a), np.full(14, 0.99), 0.62 * np.sin(a)], 1)


@kit
def loco():
    """a tin engine, nose to +z, wheels on the rail (y = 0)"""
    box((-0.07, 0.05, -0.21), (0.07, 0.085, 0.21), BLACK)
    cyl(2, (0, 0.165, 0.06), 0.08, 0.15, GREEN, "boiler")
    cyl(2, (0, 0.165, 0.215), 0.07, 0.006, BLACK)
    cyl(2, (0, 0.275, 0.20), 0.036, 0.022, BRASS, "headlamp")
    cyl(1, (0, 0.28, 0.13), 0.028, 0.045, BLACK)
    cyl(1, (0, 0.335, 0.13), 0.042, 0.014, BRASS, "brass")
    ell((0, 0.245, 0.02), 0.038, BRASS, "brass")
    box((-0.092, 0.085, -0.21), (0.092, 0.29, -0.08), RED, "cab")
    box((-0.105, 0.29, -0.23), (0.105, 0.31, -0.06), (0.30, 0.31, 0.36))
    for s in (-1, 1):
        for z in (-0.14, 0.0, 0.14):
            cyl(0, (0.085 * s, 0.058, z), 0.058, 0.012, RED, "wheel")
    box((-0.075, 0.012, 0.21), (0.075, 0.07, 0.25), RED)


@kit
def wagon(col, load):
    box((-0.07, 0.05, -0.16), (0.07, 0.075, 0.16), BLACK)
    box((-0.085, 0.075, -0.15), (0.085, 0.19, 0.15), col, "wagon")
    for s in (-1, 1):
        for z in (-0.09, 0.09):
            cyl(0, (0.085 * s, 0.045, z), 0.045, 0.012, BLACK, "wheel")
    if load == "balls":
        for i, z in enumerate((-0.08, 0.02, 0.10)):
            ell((0.01 * (-1) ** i, 0.22, z), 0.055, BLOCKC[i + 2])
    elif load == "gifts":
        box((-0.06, 0.19, -0.11), (0.06, 0.29, 0.0), WHITE, "giftdots")
        box((-0.05, 0.19, 0.02), (0.05, 0.26, 0.11), (0.55, 0.20, 0.55), "")
    else:                                                                              # the guard's van
        box((-0.085, 0.19, -0.15), (0.085, 0.27, 0.15), col, "van")
        box((-0.095, 0.27, -0.16), (0.095, 0.29, 0.16), (0.30, 0.31, 0.36))


TRAIN = [(loco, (), 0.0), (wagon, (BLUE, "balls"), 0.47), (wagon, (YEL, "gifts"), 0.83), (wagon, (RED, "van"), 1.19)]
TS = 1.18                                  # the train's scale


def on_track(a, r=TR):
    return np.array([CAR[0] + r * math.cos(a), 0.012, CAR[1] + r * math.sin(a)])


def train(q):
    """engine and three wagons on the circle, each turned along the rail. The engine leads, towards bigger angles"""
    out = []
    for fn, args, back in TRAIN:
        a = q["train"] - back * TS / TR
        out += xf(fn(*args), rot_y(-a), on_track(a), TS)
    return out


@kit
def soldier_body():
    """a tin soldier with a drum: navy legs, red coat, white belts, a tall black hat"""
    box((-0.075, 0, -0.055), (0.075, 0.014, 0.11), GREEN)
    for s in (-1, 1):
        cyl(1, (0.032 * s, 0.11, 0), 0.026, 0.10, (0.10, 0.13, 0.36))
        cyl(1, (0.082 * s, 0.30, 0.01), 0.022, 0.07, RED)
        ell((0.074 * s, 0.24, 0.05), 0.024, FLESH)
    cyl(1, (0, 0.295, 0), 0.062, 0.09, RED, "soldier")
    ell((0, 0.435, 0), (0.05, 0.054, 0.05), FLESH, "soldierhead")
    cyl(1, (0, 0.525, 0), 0.05, 0.055, BLACK, "shako")
    ell((0, 0.61, 0.02), (0.02, 0.04, 0.02), YEL)
    cyl(1, (0, 0.215, 0.10), 0.068, 0.045, WHITE, "sdrum")


@kit
def sticks(left, right):
    for s, up in ((-1, left), (1, right)):
        ell((0.04 * s, 0.285 + 0.045 * up, 0.10), (0.008, 0.008, 0.05), TAN)


def soldiers(q):
    out = []
    for i, p in enumerate(SOLDIERS):                                          # every stick comes down on a tap you hear
        out += xf(soldier_body() + sticks(*q["sticks"]), rot_y(math.radians(108)), p + (0, 0.014 * q["bob"], 0), 1.16)
    return out


@kit
def robot_body():
    for s in (-1, 1):
        box((0.065 * s - 0.045, 0, -0.06), (0.065 * s + 0.045, 0.04, 0.09), (0.18, 0.20, 0.24))
        box((0.065 * s - 0.032, 0.04, -0.04), (0.065 * s + 0.032, 0.18, 0.04), TIN)
        cyl(0, (0.105 * s, 0.515, 0), 0.028, 0.014, RED)
    box((-0.135, 0.18, -0.09), (0.135, 0.42, 0.09), TIN, "robot")
    cyl(1, (0, 0.435, 0), 0.04, 0.016, (0.18, 0.20, 0.24))
    box((-0.095, 0.45, -0.08), (0.095, 0.59, 0.08), TIN, "robothead")
    cyl(1, (0, 0.62, 0), 0.007, 0.03, (0.18, 0.20, 0.24))
    ell((0, 0.665, 0), 0.024, RED, "antenna")


@kit
def robot_arm():
    box((-0.03, -0.17, -0.03), (0.03, 0.03, 0.03), TIN)
    ell((0, -0.20, 0), (0.038, 0.034, 0.038), RED)


def robot(q):
    parts = robot_body()
    for s, a in ((-1, q["arm"]), (1, q["arm"] * 0.25)):
        parts += xf(robot_arm(), rot_x(-a), (0.168 * s, 0.39, 0))
    return xf(parts, rot_y(math.radians(118)), ROBOT, 1.13)


@kit
def teddy_body():
    ell((0, 0.165, 0), (0.135, 0.165, 0.115), BEAR, "teddy")
    ell((0, 0.395, 0.02), (0.108, 0.098, 0.098), BEAR, "teddyhead")
    ell((0, 0.37, 0.105), (0.048, 0.04, 0.036), TAN)
    ell((0, 0.385, 0.14), (0.017, 0.013, 0.011), BLACK)
    for s in (-1, 1):
        ell((0.042 * s, 0.425, 0.098), 0.013, BLACK, "eye")
        ell((0.088 * s, 0.48, 0.0), (0.042, 0.042, 0.022), BEAR, "teddy")
        ell((0.088 * s, 0.48, 0.016), (0.024, 0.024, 0.012), TAN)
        ell((0.095 * s, 0.06, 0.12), (0.058, 0.058, 0.105), BEAR, "teddy")
        ell((0.095 * s, 0.065, 0.222), (0.042, 0.044, 0.012), TAN)
        ell((0.05 * s, 0.292, 0.10), (0.045, 0.03, 0.02), RED)
    ell((0, 0.29, 0.11), 0.022, RED)
    ell((-0.145, 0.225, 0.05), (0.046, 0.088, 0.052), BEAR, "teddy")


@kit
def teddy_arm():
    """the arm that waves, hung from its shoulder"""
    ell((0, -0.075, 0.02), (0.046, 0.092, 0.052), BEAR, "teddy")
    ell((0, -0.15, 0.045), (0.032, 0.03, 0.02), TAN)


@kit
def lantern():
    cyl(1, (0, 0.012, 0), 0.055, 0.012, BLACK)
    cyl(1, (0, 0.10, 0), 0.05, 0.077, YEL, "lantern")
    cone((0, 0.235, 0), 0.066, 0.06, BLACK)
    ell((0, 0.245, 0), 0.016, BRASS)


LANTERN = TEDDY + (-0.36, 0, 0.04)


def teddy(q):
    parts = teddy_body() + xf(teddy_arm(), rot_z(q["wave"]), (0.145, 0.30, 0.03))
    return xf(parts, rot_y(math.radians(160)) @ rot_z(q["nod"]), TEDDY, 1.55) + xf(lantern(), c=LANTERN, s=1.35)


@kit
def jack_box():
    box((-0.13, 0, -0.13), (0.13, 0.26, 0.13), RED, "jackbox")
    cyl(0, (0.15, 0.13, 0), 0.012, 0.025, BRASS)
    ell((0.185, 0.165, 0), 0.022, YEL)


@kit
def jack_lid():
    box((-0.13, 0, 0), (0.13, 0.02, 0.26), BLUE, "jacklid")


@kit
def jack_head():
    ell((0, 0, 0), (0.078, 0.082, 0.078), (0.97, 0.90, 0.84), "jackhead")
    ell((0, -0.008, 0.078), 0.02, RED)
    ell((0, -0.085, 0), (0.105, 0.028, 0.105), WHITE, "ruff")
    cone((0, 0.24, 0), 0.074, 0.19, (0.55, 0.20, 0.55), "jhat")
    ell((0, 0.24, 0), 0.026, YEL)
    for s in (-1, 1):
        ell((0.12 * s, -0.07, 0.02), (0.055, 0.024, 0.024), GREEN)
        ell((0.175 * s, -0.06, 0.03), 0.028, WHITE)


def jack(q):
    p = q["pop"]
    parts = jack_box() + xf(jack_lid(), rot_x(math.radians(-112) * min(p * 3, 1)), (0, 0.26, -0.13))
    if p > 0.02:
        h = 0.02 + 0.20 * p

        @kit
        def spring():
            cyl(1, (0, 0.26 + h / 2, 0), 0.036, h / 2, WHITE, "spring")
        parts += spring() + xf(jack_head(), rot_z(0.12 * math.sin(q["t"] * 5) * min(p, 1)), (0, 0.26 + h + 0.085, 0))
    return xf(parts, rot_y(math.radians(205)), JACK, 0.52)


@kit
def music_box():
    cyl(1, (0, 0.04, 0), 0.135, 0.04, (0.70, 0.12, 0.30), "mbox")
    cyl(1, (0, 0.083, 0), 0.118, 0.003, (0.75, 0.80, 0.90), "mirror")


@kit
def dancer():
    """a ballerina on one point, arms in a ring over her head"""
    cyl(1, (0, 0.075, 0), 0.011, 0.075, WHITE)
    ell((0, 0.012, 0.004), (0.012, 0.012, 0.022), PINK)
    chain((0.012, 0.15, 0), (0.07, 0.10, -0.02), 0.014, 0.011, 4, WHITE)                 # the other leg, bent
    ell((0, 0.165, 0), (0.105, 0.02, 0.105), WHITE, "tutu")
    ell((0, 0.215, 0), (0.032, 0.058, 0.026), (0.82, 0.12, 0.40), "bodice")
    ell((0, 0.30, 0), (0.03, 0.034, 0.03), FLESH)
    ell((0, 0.312, -0.008), (0.031, 0.028, 0.029), (0.30, 0.16, 0.07))
    ell((0, 0.345, -0.012), 0.016, (0.30, 0.16, 0.07))
    for s in (-1, 1):
        chain((0.034 * s, 0.25, 0), (0.07 * s, 0.33, 0), 0.011, 0.010, 4, FLESH)
        chain((0.07 * s, 0.33, 0), (0.016 * s, 0.405, 0), 0.010, 0.009, 4, FLESH)


def ballerina(q):
    return xf(music_box() + xf(dancer(), rot_y(q["twirl"]), (0, 0.086, 0)), rot_y(3.4), BALL, 2.45)


@kit
def top_body():
    """a big tin humming top, standing on its point: a fat striped belly, a dome, a handle with a knob"""
    global PR
    cyl(1, (0, 0.02, 0), 0.012, 0.02, (0.6, 0.6, 0.6))

    @kit
    def c():
        cone((0, 0, 0), 0.20, 0.20, RED, "top")
    PR += xf(c(), rot_x(math.pi), (0, 0.03, 0))
    ell((0, 0.25, 0), (0.205, 0.085, 0.205), WHITE, "top")
    ell((0, 0.30, 0), (0.15, 0.105, 0.15), RED, "top")
    cyl(1, (0, 0.46, 0), 0.018, 0.08, BRASS)
    ell((0, 0.56, 0), (0.05, 0.042, 0.05), RED)


def top(q):
    lean = rot_y(q["swing"]) @ rot_x(q["tilt"]) @ rot_y(q["whirl"] - q["swing"])
    return xf(top_body(), lean, TOP + (0, TOPS * max(0.20 * math.sin(q["tilt"]) - 0.25 * math.cos(q["tilt"]), 0), 0), TOPS)


TOPS = 1.25                                # the top's scale


@kit
def rocking_horse():
    """a dapple-grey rocking horse on red rockers, nose to +z"""
    for s in (-1, 1):
        for z in np.linspace(-0.56, 0.56, 13):
            ell((0.15 * s, 0.03 + 0.20 * z * z, z), (0.024, 0.027, 0.062), RED, "rocker")
        for z0, z1 in ((0.20, 0.40), (-0.20, -0.40)):
            chain((0.09 * s, 0.50, z0), (0.15 * s, 0.10, z1), (0.045, 0.06, 0.05), (0.03, 0.05, 0.035), 5, WHITE, "rhorse")
            ell((0.15 * s, 0.085, z1 + 0.01 * np.sign(z1)), (0.034, 0.03, 0.045), BLACK)
        ell((0.052 * s, 0.99, 0.445), 0.016, BLACK, "eye")
        cone((0.04 * s, 1.105, 0.385), 0.024, 0.07, WHITE, "rhorse")
    for z in (-0.33, 0.33):
        box((-0.15, 0.045, z - 0.03), (0.15, 0.065, z + 0.03), RED, "rocker")
    ell((0, 0.61, 0), (0.135, 0.15, 0.31), WHITE, "rhorse")
    chain((0, 0.70, 0.24), (0, 0.93, 0.375), (0.075, 0.10, 0.09), (0.06, 0.08, 0.075), 4, WHITE, "rhorse")
    ell((0, 0.97, 0.44), (0.062, 0.068, 0.10), WHITE, "rhorse")
    ell((0, 0.915, 0.53), (0.046, 0.047, 0.062), WHITE, "rmuzzle")
    chain((0, 1.06, 0.36), (0, 0.76, 0.17), (0.022, 0.05, 0.04), (0.025, 0.06, 0.045), 6, (0.24, 0.15, 0.09), "")
    chain((0, 0.66, -0.31), (0, 0.33, -0.44), (0.03, 0.05, 0.035), (0.035, 0.07, 0.03), 5, (0.24, 0.15, 0.09), "")
    ell((0, 0.665, -0.02), (0.142, 0.10, 0.17), BLUE, "cloth")
    ell((0, 0.745, -0.02), (0.12, 0.04, 0.13), RED, "saddle")


def horse(q):
    return xf(rocking_horse(), rot_y(math.radians(-112)) @ rot_x(q["rock"]), HORSE, 0.95)


@kit
def bob():
    cyl(1, (0, -0.22, 0), 0.006, 0.22, BRASS)
    cyl(2, (0, -0.46, 0), 0.055, 0.008, BRASS, "brass")


def pendulum(q):
    return xf(bob(), rot_z(q["tick"]), CLOCK + (0, -0.32, -0.142))


# who moves: name -> (how it is built, the middle of the ball it stays inside, that ball's radius)
ACTORS = dict(mouse=(mouse, MOUSE + (0, 0.20, 0), 0.37), carousel=(carousel, CARC + (0, 0.72, 0), 1.0),
              train=(train, np.array([CAR[0], 0.2, CAR[1]]), TR + 0.42), soldiers=(soldiers, np.array([0.24, SY1 + 0.4, 2.39]), 0.68),
              robot=(robot, ROBOT + (0, 0.4, 0), 0.50), teddy=(teddy, TEDDY + (-0.10, 0.50, 0), 0.80),
              jack=(jack, JACK + (0, 0.20, 0), 0.30), ballerina=(ballerina, BALL + (0, 0.60, 0), 0.72),
              top=(top, TOP + (0, 0.30, 0), 0.62), horse=(horse, HORSE + (0, 0.55, 0), 0.82),
              pendulum=(pendulum, CLOCK + (0, -0.6, -0.14), 0.34))

# every lamp that stands still: where, colour, how strong, wrap, softness, the toy it belongs to (which does not shade it)
WARM, AMBER, GLASS_, CYAN = (1.0, 0.76, 0.46), (1.0, 0.62, 0.26), (1.0, 0.84, 0.60), (0.45, 1.0, 0.90)
LAMPS = dict(
    car=(CARC + (0, 0.72, 0), WARM, 0.50, 0.35, 0.45, "carousel"),
    carup=(CARC + (0, 1.55, 0), WARM, 0.10, 0.4, 0.5, "carousel"),
    key=(MOUSE + (0, 0.30, 0), AMBER, 0.10, 0.5, 0.05, "mouse"),
    lo1=(np.array([SD - 0.04, SY1 - 0.10, 2.60]), WARM, 0.24, 0.3, 0.25, ""),
    lo2=(np.array([SD - 0.04, SY1 - 0.10, (SZM + SZ1) / 2]), WARM, 0.36, 0.3, 0.25, ""),
    hi1=(np.array([SD - 0.04, SY2 - 0.10, 2.60]), WARM, 0.36, 0.3, 0.25, ""),
    hi2=(np.array([SD - 0.04, SY2 - 0.10, (SZM + SZ1) / 2]), WARM, 0.36, 0.3, 0.25, ""),
    lantern=(LANTERN + (0, 0.13, 0), AMBER, 0.10, 0.5, 0.04, "teddy"),
    house=(HOUSE + (0.42, 0.25, 0), AMBER, 0.045, 0.5, 0.06, ""),
    robot=(ROBOT + (0.30, 0.50, -0.12), CYAN, 0.035, 0.6, 0.05, "robot"),
    jack=(JACK + (-0.16, 0.42, -0.22), WARM, 0.07, 0.6, 0.05, ""),
    mirror=(BALL + (0, 0.22, 0), GLASS_, 0.10, 0.6, 0.05, "ballerina"),
    pend1=(PEND[0] + (0, -0.06, 0), WARM, 1.3, 0.2, 0.7, ""),
    pend2=(PEND[1] + (0, -0.06, 0), WARM, 0.95, 0.2, 0.7, ""))


def build():
    """all the primitives of the shop. The toys are redrawn every frame; here only their sleeping shapes, to cast shadows"""
    global PR
    PR = []
    for part in (shell, shelves, counter, middle, filler, outdoors):
        part()
    PR += house()
    for name, (fn, c, r) in ACTORS.items():
        if name not in ("train", "pendulum"):
            PR += xf(fn(REST), grp="ghost:" + name)
    return PR


# the string of fairy lights: in swags off the top of the shelves, round the corner, over the clock and the window
STRING = [(1.0, 0.78, 0.42), (1.0, 0.18, 0.10), (1.0, 0.62, 0.12), (0.18, 1.0, 0.32), (1.0, 0.80, 0.46), (0.25, 0.45, 1.0),
          (1.0, 0.62, 0.12), (1.0, 0.28, 0.62)]


def string():
    pts, step, hook = [], 0.118, 0.72
    n1 = int((SZ1 - 0.1 - SZ0 - 0.25) / step)
    for i in range(n1):
        s = i * step
        pts.append((SD + 0.07, SY2 - 0.02 - 0.13 * abs(math.sin(math.pi * s / hook)), SZ0 + 0.25 + s))
    n2 = int((WX1 + 0.1 - SD - 0.2) / step)
    for i in range(n2):
        s = i * step
        x = SD + 0.2 + s
        y = (SY2 + 0.30 if x < WX0 - 0.1 else WY1 + 0.20) - 0.12 * abs(math.sin(math.pi * s / hook))
        pts.append((x, y, RZ - 0.06))
    pos = np.array(pts)
    return pos, np.array([STRING[i % len(STRING)] for i in range(len(pos))])


BULB, BCOL = string()
NB = len(BULB)
NCAR = 14                                  # and the bulbs round the carousel's canopy


# ---------------------------------------------------------------- rays
def fix(D):
    return np.where(np.abs(D) < 1e-7, 1e-7, D)


def hit(pr, O, D):
    """distance along each ray O + t D to one primitive (INF where it misses)"""
    kind, a, b = pr[:3]
    if kind == "xf":                                               # a turned part: turn the rays instead
        M, c = a
        return hit(b, (O - c) @ M / (M[0] @ M[0]), fix(D @ M / (M[0] @ M[0])))
    if kind == "box":
        inv = 1.0 / D
        t0, t1 = (a - O) * inv, (b - O) * inv
        tn, tf = np.minimum(t0, t1).max(-1), np.maximum(t0, t1).min(-1)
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


def local(pr, P):
    """a point in a part's own measurements"""
    if pr[0] != "xf":
        return P
    M, c = pr[1]
    return (P - c) @ M / (M[0] @ M[0])


def normal(pr, P):
    """the way each surface point faces, in the room and in the part's own frame"""
    kind, a, b = pr[:3]
    if kind == "xf":
        s = math.sqrt(a[0][0] @ a[0][0])
        NL = normal(b, local(pr, P))[1]
        return NL @ a[0].T / s, NL
    N = np.zeros_like(P)
    if kind == "box":
        q = (P - (a + b) / 2) / ((b - a) / 2)
        k = np.abs(q).argmax(1)
        N[np.arange(len(P)), k] = np.sign(q[np.arange(len(P)), k])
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
    N = N / np.linalg.norm(N, axis=1, keepdims=True)
    return N, N


def shadowed(O, D, far, things):
    """is there something between each point O and the light in direction D?"""
    D = fix(D)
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


def project(p):
    """world points -> pixel x, y and distance from the eye"""
    v = np.atleast_2d(p) - EYE
    zc = np.maximum(v @ CF, 1e-3)
    return W / 2 + FOC * (v @ CR) / zc, H / 2 - FOC * (v @ CU) / zc, np.linalg.norm(v, axis=1)


def cast(prims, O, D, skip_ghosts=True):
    """the nearest thing along each ray: distance, point, normal, the point and normal in the part's own frame, which"""
    T, ID = np.full(len(D), INF), np.full(len(D), -1)
    for k, pr in enumerate(prims):
        if skip_ghosts and pr[5].startswith("ghost"):
            continue
        t = hit(pr, O, D)
        ID = np.where(t < T, k, ID)
        T = np.minimum(T, t)
    P = O + D * np.minimum(T, 500.0)[:, None]
    N, PL, NL = np.zeros_like(P), P.copy(), np.zeros_like(P)
    for k in np.unique(ID[ID >= 0]):
        m = ID == k
        N[m], NL[m] = normal(prims[k], P[m])
        PL[m] = local(prims[k], P[m])
    return T, P, N, PL, NL, ID


# ---------------------------------------------------------------- the frozen picture
def rays():
    ys, xs = np.mgrid[0:H, 0:W]
    D = CF + ((xs.ravel() + 0.5 - W / 2) / FOC)[:, None] * CR - ((ys.ravel() + 0.5 - H / 2) / FOC)[:, None] * CU
    return fix(D / np.linalg.norm(D, axis=1, keepdims=True))


def pointlight(S, P, N, things, wrap=0.0, soft=0.3):
    """a lamp that never moves: its light on every pixel, shadows and all, worked out once"""
    L = S - P
    d = np.linalg.norm(L, axis=1)
    L = L / d[:, None]
    e = np.clip(((N * L).sum(1) + wrap) / (1 + wrap), 0, 1) / (soft + d * d)
    if things:
        m = e > 1e-4
        e[m] *= ~shadowed(P[m] + N[m] * 4e-3, L[m], d[m] - 0.05, things)
    return e


def moonlight(P, N, things):
    """cold light from outside, through the window bars, onto the floor and the toys"""
    e = np.clip(N @ MOON, 0, 1)
    m = e > 0
    e[m] *= ~shadowed(P[m] + N[m] * 4e-3, np.broadcast_to(MOON, P[m].shape), 9.0, things)
    return e


def occlusion(P, N, things, rng, n=14, reach=0.5):
    """soft dark in the corners: short random rays from every pixel, count how many escape"""
    free = np.zeros(len(P))
    for _ in range(n):
        d = rng.normal(size=P.shape)
        d /= np.linalg.norm(d, axis=1, keepdims=True)
        d = fix(d * np.sign((d * N).sum(1))[:, None] * 0.75 + N * 0.5)
        d /= np.linalg.norm(d, axis=1, keepdims=True)
        free += ~shadowed(P + N * 4e-3, d, reach, things)
    return free / n


def glow(S, P, N, reach=1.3):
    """the small light of one bulb on what is near it (no shadows: it only reaches a metre)"""
    L = S - P
    d2 = (L * L).sum(1)
    e = np.clip((N * L).sum(1) / np.sqrt(d2 + 1e-9) * 0.75 + 0.25, 0, 1) / (0.012 + d2)
    return (e * np.clip(1 - d2 / reach ** 2, 0, 1)).astype(np.float32)


BAKEV = 1


def bake():
    prims = build()
    key = hashlib.md5(pickle.dumps((BAKEV, [(p[0], p[1], p[2], p[5]) for p in prims], EYE, LOOK, FOV, W, H, BULB, MOON,
                                    [(k, v[0], v[3:]) for k, v in LAMPS.items()]))).hexdigest()[:12]
    path = os.path.join(tempfile.gettempdir(), f"toy-shop-{key}.pkl")
    if os.path.exists(path):
        return pickle.load(open(path, "rb")), prims
    rng = np.random.default_rng(3)
    solid = [p for p in prims if p[5] != "lamp"]
    inside = [p for p in solid if p[5] != "out"]
    D = rays()
    T, P, N, PL, NL, ID = cast(prims, EYE, D)
    b = dict(D=D, T=T, P=P, N=N, PL=PL, NL=NL, ID=ID)
    b["moon"] = moonlight(P, N, inside)
    b["lamp"] = pointlight(LAMP, P, N, None, wrap=0.4, soft=2.0)
    b["ao"] = occlusion(P, N, [p for p in solid if p[5] != "ghost:carousel"], rng)
    b["vis"], b["moonvis"] = {}, {}
    for name, (S, col, gain, wrap, soft, own) in LAMPS.items():
        e = pointlight(S, P, N, [p for p in inside if p[5] != "ghost:" + own], wrap, soft)
        if name.startswith("pend"):                                # the shade sends it downwards
            e *= np.clip((S[1] - P[:, 1]) / (np.linalg.norm(P - S, axis=1) + 1e-6) * 3 + 0.25, 0, 1)
        b["L_" + name] = e.astype(np.float32)
    for actor, (fn, c, r) in ACTORS.items():                       # how much of each lamp reaches each toy
        pts = c + rng.normal(size=(24, 3)) * r * 0.3
        others = [p for p in inside if p[5] != "ghost:" + actor]
        for name, (S, *_, own) in LAMPS.items():
            L = S - pts
            d = np.linalg.norm(L, axis=1)
            b["vis"][actor, name] = 1.0 if own == actor else float(
                (~shadowed(pts, L / d[:, None], d - 0.05, [p for p in others if p[5] != "ghost:" + own])).mean())
        b["moonvis"][actor] = float((~shadowed(pts, np.broadcast_to(MOON, pts.shape), 9.0, others)).mean())
    b["bulbs"] = np.stack([glow(s, P, N) for s in BULB])
    pickle.dump(b, open(path, "wb"), protocol=4)
    return b, prims


def pick(colours, k):
    """one of a few colours for each value of k in 0..1"""
    return np.array(colours)[np.clip((k * len(colours)).astype(int), 0, len(colours) - 1)]


SPINES = [(0.72, 0.20, 0.16), (0.20, 0.36, 0.62), (0.90, 0.80, 0.52), (0.24, 0.50, 0.30), (0.88, 0.56, 0.18),
          (0.50, 0.26, 0.48), (0.92, 0.90, 0.84), (0.16, 0.22, 0.36)]
HOUSES = [(-15.6, 5.0, 2.9, 2.0, (0.20, 0.17, 0.16)), (-9.9, 5.4, 3.3, 2.1, (0.30, 0.13, 0.10)),
          (-4.1, 4.8, 2.9, 2.3, (0.32, 0.28, 0.22)), (1.6, 5.2, 3.2, 2.0, (0.20, 0.17, 0.16)),
          (7.3, 5.2, 2.8, 2.2, (0.30, 0.13, 0.10)), (13.0, 5.0, 3.1, 2.0, (0.32, 0.28, 0.22))]


def paint_room(P, N, A, TAG):
    """procedural textures of the shop itself: boards, the rail, the rug, wallpaper, doors, the street outside.
    Returns each pixel's colour, and the light it gives off by itself"""
    A = A.copy()
    EM = np.zeros_like(A)
    x, y, z = P.T
    cell = hash01(np.floor(x * 14) + np.floor(y * 14) * 7 + np.floor(z * 14) * 3)     # a speckle, 7 cm grain
    along = np.where(np.abs(N[:, 0]) > 0.5, z, x)                                     # the way across a wall
    rad, ang = np.hypot(x - CAR[0], z - CAR[1]), np.arctan2(z - CAR[1], x - CAR[0])

    m = TAG == "floor"                                                # boards running left to right
    b = np.floor(z / 0.15)
    A[m] *= (0.74 + 0.44 * hash01(b) - 0.28 * (np.abs(z / 0.15 - b - 0.5) > 0.43)
             - 0.2 * (np.abs(frac(x / 1.9 + hash01(b + 9)) - 0.5) > 0.49))[m, None]
    tie = m & (np.abs(rad - TR) < 0.115) & (frac(ang * TR / 0.125) < 0.42)             # the track: sleepers, two rails
    A[tie] = (0.17, 0.10, 0.06)
    A[m & (np.abs(np.abs(rad - TR) - 0.078) < 0.017)] = (0.62, 0.62, 0.66)
    m = TAG == "rug"                                                  # a round rug: red, a ring of gold diamonds, a cream edge
    k = rad / RUGR
    A[m & (k > 0.60) & (k < 0.80) & (np.abs(frac(ang * 9 / math.pi) - 0.5) + np.abs(k - 0.70) * 5 < 0.42)] = (0.92, 0.68, 0.22)
    A[m & (k > 0.84) & (k < 0.90)] = (0.92, 0.84, 0.64)
    A[m & (k > 0.90) & (frac(ang * 30 / math.pi) < 0.5)] = (0.10, 0.30, 0.22)
    A[m & (k < 0.56)] = (0.10, 0.30, 0.24)
    A[m & (k < 0.52)] = (0.60, 0.09, 0.08)
    A[m] *= (0.88 + 0.2 * cell)[m, None]
    m = TAG == "wall"                                                 # panelling below, striped paper above
    low = m & (y < 0.82)
    A[low] = np.array(WOOD) * (0.80 + 0.25 * hash01(np.floor(along / 0.40)) - 0.35 * (frac(along / 0.40) < 0.06))[low, None]
    up = m & (y >= 0.82)
    A[up] = np.where((frac(along / 0.24) < 0.5)[:, None], (0.80, 0.70, 0.50), (0.62, 0.60, 0.42))[up]
    m = TAG == "ceil"
    A[m] *= (0.85 + 0.2 * hash01(np.floor(x / 0.3)))[m, None]
    m = (TAG == "board") | (TAG == "upright") | (TAG == "tabletop")
    A[m] *= (0.82 + 0.3 * hash01(np.floor(along / 0.5) + np.floor(y / 0.02) * 3))[m, None]
    m = TAG == "countertop"                                           # long planks, worn pale where the parcels slide
    b = np.floor(x / 0.11)
    A[m] *= (0.80 + 0.30 * hash01(b + 5) - 0.30 * (frac(x / 0.11) < 0.10) + 0.12 * vnoise(x * 9, z * 2.5))[m, None]
    m = TAG == "shelfback"                                            # dark green planks behind the toys
    A[m] *= (0.80 + 0.35 * hash01(np.floor(z / 0.16)) - 0.4 * (frac(z / 0.16) < 0.07))[m, None]
    for tag, u, u0 in (("cabinet", z, SZ0), ("cabinetf", x, SD + 0.10), ("counter", np.where(np.abs(N[:, 0]) > 0.5, z, x), 0.0)):
        m = TAG == tag                                                # doors: a frame, a sunk panel, a brass knob
        du, dv = frac((u - u0) / 0.48), y / (SY0 - 0.04)
        frame = (np.abs(du - 0.5) > 0.40) | (dv < 0.12) | (dv > 0.90)
        A[m] *= np.where(frame, 1.0, 0.66)[m, None] * (0.9 + 0.2 * cell[m, None])
        A[m & (np.abs(du - 0.5) > 0.48)] *= 0.35
        A[m & (np.hypot((du - 0.88) * 0.48, y - 0.42) < 0.028)] = BRASS
    m = TAG == "clockcase"
    A[m] *= (0.85 + 0.3 * hash01(np.floor(x / 0.05)))[m, None]
    m = TAG == "clockface"                                            # midnight: both hands straight up
    u, v = x - CLOCK[0], y - CLOCK[1]
    r, a = np.hypot(u, v), np.arctan2(u, v)
    A[m & (r > 0.215)] = BRASS
    A[m & (r > 0.165) & (r < 0.20) & (np.abs(frac(a * 6 / math.pi + 0.5) - 0.5) < 0.13)] = (0.08, 0.06, 0.05)
    A[m & (np.abs(u) < 0.016) & (v > -0.03) & (v < 0.155)] = (0.06, 0.05, 0.05)
    A[m & (r < 0.03)] = (0.06, 0.05, 0.05)
    m = TAG == "shade"                                                # enamel outside, white and lit inside
    EM[m & (N[:, 1] < -0.5)] = (1.0, 0.80, 0.50)
    EM[TAG == "pbulb"] = (3.0, 2.3, 1.3)
    # outside
    m = TAG == "snow"
    road = m & (z > RZ + 12.5) & (z < RZ + 18.0)
    A[road] = (0.48, 0.52, 0.64)
    A[road & (np.abs(np.abs(z - RZ - 15.2) - 0.9) < 0.22)] = (0.30, 0.32, 0.40)       # tyre tracks
    A[m] *= (0.9 + 0.2 * hash01(np.floor(x * 2.1) + np.floor(z * 1.3) * 5))[m, None]
    EM[TAG == "lampglass"] = (2.6, 1.9, 0.9)
    m = TAG == "backdrop"                                             # a painted flat: sky, a wooded hill, shops
    if m.any():
        xb, yb = x[m], y[m]
        k = np.clip(1 - (yb - 1.5) / 5.5, 0, 1)[:, None]
        c = np.array([0.030, 0.042, 0.10]) * (1 - k) + np.array([0.105, 0.11, 0.20]) * k
        ridge = 4.6 + 0.5 * np.sin(xb * 0.23 + 1.0) + 0.25 * np.sin(xb * 0.71)
        tree_ = ridge + 1.1 * (1 - 2 * np.abs(frac(xb / 0.9 + 0.3 * hash01(np.floor(xb / 0.9))) - 0.5)) * (0.4 + hash01(np.floor(xb / 0.9) + 7))
        c[yb < tree_] = (0.028, 0.045, 0.065)
        c[(yb < tree_) & (yb > tree_ - 0.28)] = (0.20, 0.25, 0.38)
        c[yb < ridge - 0.45] = (0.15, 0.19, 0.31)
        star = (hash01(np.floor(xb * 2.2) + np.floor(yb * 2.2) * 91.0) > 0.975) & (yb > tree_ + 0.3)
        c[star] = (0.75, 0.80, 0.95)
        e = np.zeros_like(c)
        for i, (xc, w, hw, hr, col) in enumerate(HOUSES):
            dx = xb - xc
            half = w / 2 + 0.35 - (yb - hw) * (w / 2 - 0.4) / hr
            ch = (np.abs(dx - w * 0.22) < 0.24) & (yb > hw) & (yb < hw + hr + 0.55)
            c[ch], e[ch] = np.array(col) * 0.5, 0
            c[ch & (yb > hw + hr + 0.40)] = (0.40, 0.47, 0.66)
            roof = (yb >= hw) & (yb < hw + hr) & (np.abs(dx) < half)
            c[roof], e[roof] = np.array([0.36, 0.43, 0.63]) * (0.85 + 0.25 * (yb[roof, None] - hw) / hr), 0
            wall = (np.abs(dx) < w / 2) & (yb < hw)
            c[wall], e[wall] = np.array(col) * 0.42, 0
            c[wall & (yb > hw - 0.14)] = np.array(col) * 0.2
            for j, wx in enumerate((-w * 0.29, 0.0, w * 0.29)):
                lit = hash01(np.array(i * 3.7 + j * 1.3)) > 0.45
                door = j == 1 and i % 2 == 0
                win = wall & (np.abs(dx - wx) < (0.36 if door else 0.44)) & (yb > (-0.15 if door else 1.0)) & (yb < 2.15)
                if door:
                    c[win] = (0.10, 0.05, 0.04)
                    continue
                c[win] = (0.03, 0.035, 0.05)
                if lit:
                    bars = (np.abs(dx - wx) < 0.05) | (np.abs(yb - 1.55) < 0.05)
                    e[win & ~bars] = np.array([1.0, 0.66, 0.26]) * 0.7
                c[wall & (np.abs(dx - wx) < 0.52) & (yb > 0.86) & (yb < 1.0) & (not door)] = (0.40, 0.47, 0.66)
        c[yb < 0.05] = (0.16, 0.20, 0.32)
        A[m], EM[m] = 0, c * 0.85 + e
    return A, EM


# which of the story's lights each glowing thing follows
CHAN = dict(mouse="key", ear="key", nose="key", keywing="key", cardrum="car", headlamp="train", cab="train", van="train", robot="robot", robothead="robot",
            antenna="robot", lantern="lantern", house="house", mirror="mirror", shade="pend", pbulb="pend",
            lampglass="out", backdrop="out")


def paint_toys(PL, NL, A, TAG):
    """the toys' paint, in each toy's own measurements (x across, y up, z to its front): colour, and its own light"""
    A = A.copy()
    EM = np.zeros_like(A)
    x, y, z = PL.T
    ang, rad = np.arctan2(z, x), np.hypot(x, z)
    front, side, up = NL[:, 2] > 0.5, np.abs(NL[:, 0]) > 0.5, NL[:, 1] > 0.5
    tags = set(np.unique(TAG))

    def at(tag):
        return TAG == tag if tag in tags else None

    if (m := at("mouse")) is not None:                                # lit from inside when it runs
        EM[m] = np.array([1.0, 0.60, 0.20]) * 0.15
    for tag in ("ear", "nose"):
        if (m := at(tag)) is not None:
            EM[m] = np.array([1.0, 0.30, 0.25]) * 0.30
    if (m := at("keywing")) is not None:                              # the key catches the light as it turns
        EM[m] = np.array([1.0, 0.52, 0.10]) * (0.16 + 0.30 * np.clip(NL[m, 1:2], 0, 1))
    if (m := at("carbase")) is not None:
        A[m & ~up & (frac(ang * 8 / math.pi) < 0.5)] = (0.95, 0.88, 0.70)
        A[m & up] = (0.20, 0.10, 0.05)
        A[m & up & (rad > 0.50)] = GOLD
    if (m := at("carpole")) is not None:
        A[m & (frac(y * 7 + ang / (2 * math.pi)) < 0.5)] = (0.95, 0.90, 0.80)
    if (m := at("cardrum")) is not None:                              # mirrors round the middle, lit
        k = np.abs(frac(ang * 5 / math.pi) - 0.5) < 0.36
        A[m & k] = (0.9, 0.9, 0.85)
        EM[m & k] = np.array([1.0, 0.80, 0.45]) * 0.8
    if (m := at("canopy")) is not None:
        A[m & (frac(ang * 6 / math.pi) < 0.5)] = (0.96, 0.90, 0.74)
        A[m & (rad > 0.50)] = GOLD
    if (m := at("valance")) is not None:
        A[m & (frac(ang * 12 / math.pi) < 0.5)] = RED
    if (m := at("boiler")) is not None:
        A[m & (frac(z / 0.10 + 0.1) < 0.16)] = BRASS
    if (m := at("headlamp")) is not None:
        EM[m & front] = np.array([1.0, 0.90, 0.65]) * 3.0
    for tag, y0, y1 in (("cab", 0.185, 0.265), ("van", 0.20, 0.25)):
        if (m := at(tag)) is not None:
            win = m & (y > y0) & (y < y1) & ((side & (np.abs(frac(z / 0.10) - 0.5) < 0.30)) | (~side & (np.abs(x) < 0.06) & (tag == "cab")))
            A[win], EM[win] = (0.05, 0.05, 0.07), np.array([1.0, 0.68, 0.28]) * 1.5
            A[m & (y < 0.10)] = GOLD
    if (m := at("wagon")) is not None:
        A[m & (y > 0.165)] *= 0.6
        A[m & side & (frac(z / 0.075) < 0.12)] *= 0.6
    if (m := at("wheel")) is not None:
        A[m & (np.hypot(y - 0.05, z - np.round(z / 0.09) * 0.09) < 0.02)] = BRASS
    if (m := at("soldier")) is not None:                              # white belts crossed, a gold button
        A[m & (NL[:, 2] > 0) & (np.abs(np.abs(x) - (y - 0.225) * 0.45) < 0.014)] = WHITE
        A[m & (y < 0.225)] = WHITE
        A[m & (y > 0.365)] = GOLD
    if (m := at("soldierhead")) is not None:
        f = m & (NL[:, 2] > 0.2)
        A[f & (np.hypot(np.abs(x) - 0.019, y - 0.445) < 0.0085)] = BLACK
        A[f & (np.hypot(np.abs(x) - 0.03, y - 0.42) < 0.011)] = (0.95, 0.45, 0.40)
        A[f & (np.abs(x) < 0.022) & (np.abs(y - 0.412) < 0.006)] = (0.25, 0.12, 0.06)
    if (m := at("shako")) is not None:
        A[m & (y < 0.49)] = GOLD
        A[m & (NL[:, 2] > 0.6) & (np.abs(y - 0.525) < 0.022)] = GOLD
    for tag, h, a2 in (("drum", y / 0.22, ang), ("sdrum", (y - 0.17) / 0.09, np.arctan2(z - 0.10, x))):
        if (m := at(tag)) is not None:                                # red and white teeth, gold hoops
            A[m & ~up & (np.abs(frac(a2 * 4 / math.pi) - 0.5) * 2 < h)] = RED
            A[m & ~up & ((h < 0.16) | (h > 0.84))] = GOLD
            A[m & up] = (0.95, 0.90, 0.78)
    if (m := at("robot")) is not None:                                # a dark panel on its chest: a dial, three buttons
        p = m & front & (np.abs(x) < 0.10) & (y > 0.215) & (y < 0.385)
        A[p] = (0.10, 0.11, 0.14)
        d = p & (np.hypot(x + 0.045, y - 0.31) < 0.038)
        A[d], EM[d] = (0.9, 0.9, 0.8), np.array([1.0, 0.70, 0.25]) * 1.2
        A[d & (np.abs(x + 0.045 - (y - 0.31) * 0.6) < 0.007) & (y > 0.31)] = BLACK
        EM[d & (np.abs(x + 0.045 - (y - 0.31) * 0.6) < 0.007) & (y > 0.31)] = 0
        for i, c in enumerate(((1.0, 0.15, 0.10), (1.0, 0.80, 0.10), (0.2, 1.0, 0.3))):
            k = p & (np.hypot(x - 0.045, y - 0.35 + 0.045 * i) < 0.016)
            A[k], EM[k] = c, np.array(c) * 1.3
        A[m & ~p & ((frac(x / 0.27 + 0.5) < 0.06) | (frac(x / 0.27 + 0.5) > 0.94) | (y < 0.195) | (y > 0.405))] *= 0.6
    if (m := at("robothead")) is not None:                            # two round eyes, a grille for a mouth
        A[m & front] = (0.16, 0.18, 0.22)
        e = m & front & (np.hypot(np.abs(x) - 0.045, y - 0.535) < 0.034)
        A[e], EM[e] = (0.5, 0.75, 0.72), np.array([0.30, 1.0, 0.88]) * 2.6
        g = m & front & (np.abs(x) < 0.055) & (np.abs(y - 0.48) < 0.014)
        A[g] = np.where((frac(x / 0.022) < 0.5)[:, None], (0.08, 0.08, 0.10), (0.9, 0.9, 0.9))[g]
        A[m & (y > 0.575)] *= 0.6
    if (m := at("antenna")) is not None:
        EM[m] = np.array([1.0, 0.15, 0.08]) * 2.0
    for tag in ("teddy", "teddyhead"):
        if (m := at(tag)) is not None:
            A[m] *= (0.85 + 0.3 * hash01(np.floor(x * 60) + np.floor(y * 60) * 7 + np.floor(z * 60) * 3))[m, None]
    if (m := at("teddy")) is not None:
        A[m & (NL[:, 2] > 0.35) & (np.hypot(x, y - 0.15) < 0.085) & (np.abs(x) < 0.09)] = TAN
    if (m := at("lantern")) is not None:
        EM[m] = np.array([1.0, 0.66, 0.22]) * 2.4
        k = m & ((np.abs(frac(ang * 2 / math.pi) - 0.5) < 0.10) | (np.abs(y - 0.10) > 0.068))
        A[k], EM[k] = BLACK, 0
    if (m := at("jackbox")) is not None:                              # every side its own colour, a gold star, gold edges
        u, v = np.where(side, z, x), y - 0.13
        A[m & side] = BLUE
        A[m & (np.abs(u) + np.abs(v) < 0.075) & ~up] = YEL
        A[m & ((np.abs(u) > 0.108) | (np.abs(v) > 0.108)) & ~up] = GOLD
        A[m & up] = (0.10, 0.05, 0.03)
    if (m := at("jacklid")) is not None:
        A[m & ((np.abs(x) > 0.108) | (z < 0.022) | (z > 0.238))] = GOLD
    if (m := at("spring")) is not None:
        A[m] = np.where((frac(y / 0.034 + ang / 6.283) < 0.5)[:, None], (0.85, 0.85, 0.88), (0.25, 0.25, 0.30))[m]
    if (m := at("jackhead")) is not None:                             # a painted face: eyes, cheeks, a wide red smile
        f = m & (NL[:, 2] > 0.15)
        A[f & (np.hypot(np.abs(x) - 0.03, y - 0.022) < 0.012)] = BLACK
        A[f & (np.hypot(np.abs(x) - 0.045, y + 0.018) < 0.014)] = (0.98, 0.50, 0.50)
        A[f & (np.abs(y + 0.036 - 9 * x * x) < 0.008) & (np.abs(x) < 0.042)] = RED
    if (m := at("ruff")) is not None:
        A[m & (frac(ang * 5 / math.pi) < 0.5)] = RED
    if (m := at("jhat")) is not None:
        A[m & (x * np.sign(0.14 - y + 0.2) > 0) & (frac(y / 0.06) < 0.5)] = YEL
        A[m & (y < 0.075)] = YEL
    if (m := at("mbox")) is not None:
        A[m & ~up & ((y < 0.014) | (y > 0.066))] = GOLD
        A[m & ~up & (np.hypot(frac(ang * 4 / math.pi) - 0.5, (y - 0.04) / 0.045) < 0.3)] = WHITE
        A[m & up] = GOLD
    if (m := at("mirror")) is not None:
        EM[m] = np.array([0.80, 0.90, 1.0]) * (0.35 + 0.5 * (frac(ang * 3 / math.pi + rad * 9) < 0.25))[m, None]
    if (m := at("tutu")) is not None:
        A[m] = np.where((frac(ang * 7 / math.pi) < 0.5)[:, None], (1.0, 0.72, 0.82), (0.95, 0.30, 0.55))[m]
    if (m := at("top")) is not None:                                  # bands down the cone, stars round the dome
        A[m] = RED                                                    # broad hoops: red, white, blue, gold
        A[m & (y > 0.075) & (y < 0.135)] = WHITE
        A[m & (y >= 0.135) & (y < 0.195)] = BLUE
        A[m & (y >= 0.195) & (y < 0.235)] = WHITE
        A[m & (y >= 0.235) & (y < 0.285)] = RED
        A[m & (y >= 0.285) & (y < 0.315)] = GOLD
        d = m & (y >= 0.315)                                          # four wedges on the dome, to see it turn
        A[d] = np.where((frac(ang * 2 / math.pi) < 0.5)[:, None], WHITE, RED)[d]
        A[d & (rad < 0.05)] = GOLD
    if (m := at("rhorse")) is not None:                               # dapples
        k = hash01(np.floor(x * 13) + np.floor(y * 13) * 7 + np.floor(z * 13) * 3)
        A[m & (k > 0.72)] = (0.62, 0.63, 0.66)
        A[m & (z > 0.43) & (np.abs(y - 0.955 + (z - 0.44) * 0.5) < 0.013)] = RED       # the bridle
    if (m := at("rmuzzle")) is not None:
        A[m] = (0.72, 0.68, 0.66)
        A[m & (np.abs(z - 0.50) < 0.012)] = RED
    if (m := at("rocker")) is not None:
        A[m & side & (np.abs(frac(z / 0.20) - 0.5) < 0.12)] = GOLD
    if (m := at("saddle")) is not None:
        A[m & (np.abs(y - np.round(y / 0.05) * 0.05) < 0.006) & side] = GOLD
    if (m := at("cloth")) is not None:
        A[m & (y < 0.615)] = GOLD
    if (m := at("house")) is not None:                                # six windows and a red door; lit from inside
        f = m & front
        wall = m.copy()
        A[m] *= (0.92 + 0.12 * (frac(y / 0.04) < 0.5))[m, None]
        for u0, v0 in [(-0.32, 0.34), (0.0, 0.34), (0.32, 0.34), (-0.32, 0.13), (0.32, 0.13)]:
            du, dv = np.abs(x - u0), np.abs(y - v0)
            A[f & (du < 0.105) & (dv < 0.092)] = (0.98, 0.97, 0.93)
            pane = f & (du < 0.085) & (dv < 0.072) & (du > 0.011) & (dv > 0.011)
            A[pane], EM[pane] = (0.05, 0.06, 0.12), np.array([1.0, 0.66, 0.22]) * 1.25
        door = f & (np.abs(x) < 0.07) & (y < 0.22)
        A[door] = (0.10, 0.34, 0.22)
        A[door & (np.hypot(x - 0.04, y - 0.11) < 0.014)] = GOLD
        g = m & side & (np.abs(z) < 0.07) & (np.abs(y - 0.30) < 0.08)
        A[g], EM[g] = (0.05, 0.06, 0.12), np.array([1.0, 0.70, 0.25]) * 2.0
        A[g & ((np.abs(z) < 0.009) | (np.abs(y - 0.30) < 0.009))], EM[g & ((np.abs(z) < 0.009) | (np.abs(y - 0.30) < 0.009))] = WHITE, 0
    if (m := at("roof")) is not None:
        A[m] *= (0.80 + 0.35 * hash01(np.floor(x / 0.06) + np.floor(y / 0.037) * 5))[m, None]
    if (m := at("block")) is not None:                                # a pale face with a coloured border and a letter-ish mark
        k = np.abs(NL).argmax(1)
        u, v = np.where(k == 0, z, x), np.where(k == 1, z, y)
        A[m] *= (0.9 + 0.2 * hash01(np.floor(u * 50) + np.floor(v * 50) * 3))[m, None]
    if (m := at("ball")) is not None:                                 # a band and a star-ish ring of dots
        A[m & (np.abs(NL[:, 1]) < 0.22)] = (0.95, 0.90, 0.75)
        A[m & (np.abs(NL[:, 1] - 0.55) < 0.12)] = YEL
    if (m := at("rings")) is not None:
        A[m] = pick([RED, ORANGE, YEL, GREEN, BLUE, (0.55, 0.20, 0.55)], np.clip(1 - y / 0.34, 0, 0.999))[m]
    if (m := at("sail")) is not None:
        A[m & (frac(y / 0.08) < 0.3)] = RED
    if (m := at("giftdots")) is not None:
        k = np.abs(NL).argmax(1)
        u, v = np.where(k == 0, z, x), np.where(k == 1, z, y)
        A[m & (np.hypot(frac(u / 0.09) - 0.5, frac(v / 0.09) - 0.5) < 0.24)] = (0.96, 0.90, 0.80)
    if (m := at("giftstripe")) is not None:
        A[m & (frac((x + y + z) / 0.10) < 0.4)] = (0.95, 0.90, 0.75)
    if (m := at("till")) is not None:                                 # embossed brass
        A[m] *= (0.80 + 0.35 * (np.hypot(frac(x / 0.06) - 0.5, frac(y / 0.06) - 0.5) < 0.33))[m, None]
    if (m := at("tillkeys")) is not None:                             # rows of round ivory keys
        k = m & up & (np.hypot(frac(x / 0.063 + 0.5) - 0.5, 0) < 0.33) & (np.abs(x) < 0.17)
        A[k] = (0.96, 0.93, 0.84)
        A[m & front] *= 0.7
    if (m := at("tillglass")) is not None:                            # the price flags
        k = m & (np.abs(frac(x / 0.075) - 0.5) < 0.32) & (y > 0.375) & (y < 0.435)
        A[k] = (0.95, 0.93, 0.86)
    if (m := at("tilldrawer")) is not None:
        A[m & front & (np.abs(x) < 0.18) & (np.abs(y - 0.045) < 0.03)] *= 0.7
    for tag in ("till", "tillkeys", "tillhead", "tillarch", "brass", "keywing"):       # brass shines
        if (m := at(tag)) is not None:
            A[m] = np.clip(A[m] * (0.80 + 0.5 * np.clip(NL[m, 1:2], 0, 1) ** 2), 0, 1)
    return A, EM


def paint(P, N, PL, NL, A, TAG):
    A, EM = paint_room(P, N, A, TAG)
    A, E2 = paint_toys(PL, NL, A, TAG)
    return A, EM + E2


# ---------------------------------------------------------------- one frozen shop, ready to light
class Room:
    def __init__(self):
        b, prims = bake()
        self.__dict__.update(b)
        ID = self.ID
        self.TAG = np.array([p[4] for p in prims] + [""], dtype=object)[ID]
        self.GRP = np.array([p[5] for p in prims] + ["void"], dtype=object)[ID]
        A = np.array([p[3] for p in prims] + [np.zeros(3)])[ID]
        self.ALB, self.EM = paint(self.P, self.N, self.PL, self.NL, A, self.TAG)
        self.EMCH = {}                                                        # the pixels each of the story's lights owns
        for tag, ch in CHAN.items():
            i = np.flatnonzero((self.TAG == tag) & (self.EM.sum(1) > 0))
            if len(i):
                self.EMCH.setdefault(ch, []).append(i)
        self.EMCH = {k: np.concatenate(v) for k, v in self.EMCH.items()}
        P, D, T, TAG = self.P, self.D, self.T, self.TAG
        self.OUT = (self.GRP == "out") | (TAG == "lampglass")
        self.INS = ~self.OUT & (T < INF)
        s = (RZ + 0.06 - EYE[2]) / D[:, 2]
        self.GU, self.GV = EYE[0] + D[:, 0] * s, EYE[1] + D[:, 1] * s          # where each ray crosses the glass
        self.GLASS = (self.OUT | (T >= INF)) & (D[:, 2] > 0) & (self.GU > WX0) & (self.GU < WX1) & (self.GV > WY0) & (self.GV < WY1)
        pw = (WX1 - WX0) / PANES[0]
        lu, lv = frac((self.GU - WX0) / pw), self.GV - WY0
        drift = 0.05 + 0.20 * (2 * np.abs(lu - 0.5)) ** 3 + 0.012 * np.sin(self.GU * 50)
        self.FROST = np.flatnonzero(self.GLASS & (lv < drift))                  # snow in the corners of each pane
        self.FLOOR = TAG == "floor"
        self.SHEEN = sheen(self, LAMPS["car"][0], self.L_car)
        self.WIN = {}
        for name, (fn, c, r) in ACTORS.items():                                # the patch of picture each toy stays in
            px, py, d = project(c)
            k = FOC * r / max(d[0] - r, 0.4) * 1.12
            ys, xs = np.mgrid[max(int(py[0] - k), 0):min(int(py[0] + k) + 2, H), max(int(px[0] - k), 0):min(int(px[0] + k) + 2, W)]
            self.WIN[name] = (ys * W + xs).ravel()
        self.SHELL = [p for p in prims if p[5] == "shell"]
        self.POOL = pool(self.P)[:, None]


def pool(P):
    """at first the carousel's light only reaches what stands round it"""
    return np.exp(-((P - LAMPS["car"][0]) ** 2).sum(-1) / 1.15 ** 2)


def sheen(R, S, lit):
    """the varnish on the boards: how much of a lamp each bit of floor throws at the camera"""
    L = S - R.P
    d2 = (L * L).sum(1)
    Hf = L / np.sqrt(d2)[:, None] - R.D
    Hf /= np.linalg.norm(Hf, axis=1, keepdims=True)
    b = np.floor(R.P[:, 2] / 0.15)
    gloss = (0.45 + 0.9 * hash01(b + 3)) * (np.abs(R.P[:, 2] / 0.15 - b - 0.5) < 0.42)       # every board its own shine
    wave = 0.75 + 0.5 * vnoise(R.P[:, 0] * 7.0, R.P[:, 2] * 40.0)
    return np.where(R.FLOOR & (lit > 1e-5), np.clip(Hf[:, 1], 0, 1) ** 14 * gloss * wave / (0.6 + 0.10 * d2), 0)


THE = []


def room():
    if not THE:
        THE.append(Room())
    return THE[0]


# ---------------------------------------------------------------- the night
LOOP = music.LOOP
WAKE, SLEEP = music.CUE, music.SLEEP       # when each one wakes and goes back to sleep: on notes of the tune
TAPS = np.array(music.TAPS)
NOTES = np.array([n[0] for n in music.MELODY])
TRAIN0 = 3.30                              # where the engine sleeps: on the near left of the circle, nose towards us
INFO = dict(awake=0, lit=0, clock=0)       # for the readout under the picture


def smooth(a, b, x):
    x = np.clip((x - a) / (b - a), 0, 1)
    return x * x * (3 - 2 * x)


def ran(k, t, ramp=1.0, down=None):
    """how many seconds toy k has been running at full speed, counting its run-up and its running down"""
    I = lambda a, r: 0.0 if t < a else ((t - a) ** 2 / (2 * r) if t < a + r else t - a - r / 2)
    return I(WAKE[k], ramp) - I(SLEEP[k], down or ramp)


def turns(k, t, speed, ramp, down=None, whole=1.0):
    """the angle toy k has turned through by t, at about `speed` turns a second: tuned so that the night
    adds up to whole turns and every toy stops exactly where it started"""
    total = ran(k, LOOP, ramp, down)
    return 2 * math.pi * whole * max(round(speed * total / whole), 1) * ran(k, t, ramp, down) / total


def stick(t, hand):
    """how high a drumstick is: down on each of its taps, up between them"""
    return float(np.clip(np.abs(TAPS[hand::2] - t).min() / 0.085, 0, 1))


def story(t):
    """film seconds -> what every toy and every lamp is doing"""
    t = t % LOOP
    quick = lambda x: 1 - (1 - min(max(x, 0.0), 1.0)) ** 2                  # on at once with its note, then settling
    a = {k: float(quick((t - WAKE[k]) / 0.25) * (1 - smooth(SLEEP[k], SLEEP[k] + 0.5, t))) for k in WAKE}
    x = t - WAKE["jack"]
    pop = 0.0 if x < 0 else (1 - math.exp(-5 * x) * math.cos(17 * x)) * (1 - float(smooth(SLEEP["jack"], SLEEP["jack"] + 0.3, t)))
    up = float(smooth(WAKE["top"], WAKE["top"] + 0.5, t) * (1 - smooth(SLEEP["top"], SLEEP["top"] + 1.6, t)))
    hit = float(np.abs(TAPS - t).min()) if a["soldiers"] > 0 else 1.0
    q = dict(t=t, a=a, key=turns("key", t, 1.1, 0.3, whole=0.5), hop=0.07 * a["key"] * math.sin(t * 11.0),
             spin=turns("car", t, 0.15, 0.8, 1.4), train=TRAIN0 + turns("train", t, 0.125, 0.4, 1.2),
             sticks=(a["soldiers"] * stick(t, 0), a["soldiers"] * stick(t, 1)), bob=a["soldiers"] * max(1 - hit / 0.10, 0),
             arm=a["robot"] * (1.9 + 0.5 * math.sin(t * 3.0)), pop=pop, nod=0.08 * a["teddy"] * math.sin(t * 2.1),
             wave=a["teddy"] * (2.55 + 0.45 * math.sin(t * 7.5)), twirl=turns("ball", t, 0.45, 0.6),
             whirl=turns("top", t, 1.3, 0.5, 1.6), swing=1.92 + turns("top", t, 0.5, 0.5, 1.6),
             tilt=1.0 * (1 - up) + 0.08 * up, rock=0.15 * a["horse"] * math.sin(2 * math.pi * 0.6 * (t - WAKE["horse"])),
             tick=0.22 * math.sin(2 * math.pi * t))
    fl = lambda f, p: 0.94 + 0.06 * math.sin(t * f + p)
    grow = 0.60 + 0.40 * float(smooth(WAKE["jack"], WAKE["pend"], t))      # the carousel's lamp: a pool of light, then the room
    q["open"] = 0.45 * float(smooth(WAKE["house"], WAKE["ball"], t)) + 0.55 * float(smooth(WAKE["jack"], WAKE["pend"], t))
    q["L"] = dict(key=a["key"] * fl(13, 0), car=a["car"] * grow * fl(7, 1), carup=a["car"] * grow, train=a["train"],
                  lo1=a["house"], house=a["house"], hi1=a["soldiers"], lo2=a["shelf"], hi2=a["shelf"], lantern=a["teddy"] * fl(11, 2),
                  robot=a["robot"], jack=a["jack"], mirror=a["ball"], pend1=a["pend"], pend2=a["pend"], pend=a["pend"])
    return q


REST = dict(t=0.0, a={k: 0.0 for k in WAKE}, key=0.0, hop=0.0, spin=0.0, train=TRAIN0, sticks=(0.0, 0.0), bob=0.0, arm=0.0, pop=0.0,
            nod=0.0, wave=0.0, open=0.0, twirl=0.0, whirl=0.0, swing=1.92, tilt=1.0, rock=0.0, tick=0.0)
NSHELF = int((SZ1 - 0.1 - SZ0 - 0.25) / 0.118)     # the bulbs along the top of the shelves; the rest go round the far wall


def switches():
    """when each fairy light comes on and goes out. The run along the shelf is quick, on one note; after that every
    note of the tune lights the next bulb or two, and the last phrase puts them out again from the far end"""
    i = np.arange(NB)
    on = WAKE["house"] + 0.62 * i / NSHELF
    notes = NOTES[(NOTES >= WAKE["shelf"] - 0.01) & (NOTES < WAKE["pend"] - 0.3)]
    far = i >= NSHELF
    on[far] = notes[((i[far] - NSHELF) * len(notes) / (NB - NSHELF)).astype(int)] + 0.025 * ((i[far] - NSHELF) % 2)
    last = NOTES[(NOTES >= SLEEP["teddy"] - 0.01) & (NOTES < SLEEP["train"] - 0.01)]
    off = last[((NB - 1 - i) * len(last) / NB).astype(int)] + 0.03 * (i % 3)
    return on, off


SWITCH = switches()


def levels(t):
    """how bright each fairy light is: off until its note, a flash, a slow twinkle, and at the end out again in turn"""
    i = np.arange(NB)
    since, gone = t - SWITCH[0], t - SWITCH[1]
    lit = np.clip(since / 0.05, 0, 1) * (1 + 1.1 * np.exp(-np.maximum(since, 0) / 0.30))
    tw = 0.66 + 0.14 * np.sin(2 * math.pi * t * np.round(6 + 10 * hash01(i * 1.0)) / LOOP + i * 2.1)
    return lit * tw * np.where(gone < 0, 1.0, np.exp(-np.maximum(gone, 0) / 0.09))


def hand(img, t, depth):
    """the wall clock's second hand: it ticks twice a second, once round in a loop, so the shop's minute past midnight
    ends where it began"""
    k = 2 * math.pi * (int(t * 2 + 1e-6) % 60) / 60
    p = CLOCK + (0, 0, -0.15) + np.linspace(-0.04, 0.20, 14)[:, None] * np.array([math.sin(k), math.cos(k), 0])
    px, py, ok, j = seen(p, depth, 0.2)
    img[np.unique(j[ok])] *= (0.80, 0.10, 0.08)


def splat(img, px, py, col, core=1.0, halo=0.3, ok=None):
    """draw small lights: a bright pixel and a little cross of glow around it"""
    px, py = np.round(px).astype(int), np.round(py).astype(int)
    for dx, dy, w in ((0, 0, core), (1, 0, halo), (-1, 0, halo), (0, 1, halo), (0, -1, halo)):
        x, y = px + dx, py + dy
        k = (x >= 0) & (x < W) & (y >= 0) & (y < H)
        if ok is not None:
            k &= ok
        np.add.at(img, y[k] * W + x[k], col[k] * w)


def seen(p, depth, slack=0.07):
    """picture place of some points, and whether nothing stands in front of them"""
    px, py, d = project(p)
    j = np.clip(np.round(py).astype(int), 0, H - 1) * W + np.clip(np.round(px).astype(int), 0, W - 1)
    return px, py, d < depth[j] + slack, j


def flare(img, p, col, size, depth):
    """a lamp that looks at us: a soft round halo and four short rays"""
    px, py, ok, _ = seen(p, depth, 0.12)
    if not ok[0]:
        return
    x0, y0, r = px[0], py[0], int(size * 3) + 2
    ys, xs = np.mgrid[int(y0) - r:int(y0) + r + 1, int(x0) - r:int(x0) + r + 1]
    k = ((xs >= 0) & (xs < W) & (ys >= 0) & (ys < H)).ravel()
    dx, dy = (xs + 0.5 - x0).ravel()[k], (ys + 0.5 - y0).ravel()[k]
    r2 = dx * dx + dy * dy
    v = np.exp(-r2 / (0.5 * size)) * 4.0 + np.exp(-r2 / (size * size)) * 0.55 + np.exp(-np.minimum(np.abs(dx), np.abs(dy)) ** 2 / 0.4) * np.exp(-r2 / (size * size * 2)) * 1.0
    img[(ys * W + xs).ravel()[k]] += v[:, None] * np.asarray(col)


def snow(img, t, R, warm, out):
    """snow outside: flakes falling through the lamp light, the near ones lit by the shop"""
    rng = np.random.default_rng(17)
    n = 1700
    base = rng.random((n, 3)) * (30, 8.0, 21.0) + (-14, -0.3, RZ + 0.5)
    ph, turns, sway = rng.random(n) * 6.283, rng.integers(2, 5, n), rng.integers(2, 6, n)      # whole turns: the loop closes
    p = base.copy()
    p[:, 1] = (base[:, 1] - 8.0 * turns * t / LOOP) % 8.0 - 0.3
    p[:, 0] += 0.25 * np.sin(2 * math.pi * sway * t / LOOP + ph)
    px, py, d = project(p)
    ok = (px >= 0) & (px < W - 1) & (py >= 0) & (py < H - 1)
    i = (py.astype(int) * W + px.astype(int)) * ok
    ok &= R.GLASS[i] & (d < R.T[i])
    dl = np.linalg.norm(p - LAMP, axis=1)
    c = (np.array([0.20, 0.25, 0.40]) * 0.60 + (1.6 / (0.6 + dl * dl))[:, None] * np.array([1.0, 0.72, 0.36])) * out
    c += warm * np.array([1.0, 0.62, 0.30]) * (0.5 / (1 + ((p[:, 2] - RZ) / 2.0) ** 2))[:, None]
    near = d < 10
    splat(img, px, py, c, 1.0, 0.0, ok & ~near)
    splat(img, px, py, c, 1.0, 0.35, ok & near)


def puffs(img, q, depth, light):
    """the engine's steam: puffs left behind along the rail, rising and thinning"""
    if q["a"]["train"] <= 0:
        return
    born = (math.floor(q["t"] / 0.07) - np.arange(22)) * 0.07
    age = q["t"] - born
    a = np.array([story(b)["train"] for b in born])
    p = np.stack([CAR[0] + TR * np.cos(a), 0.44 + 0.55 * age ** 0.8, CAR[1] + TR * np.sin(a)], 1)
    p += np.stack([0.09 * np.sin(born * 40), 0.05 * np.sin(born * 57), 0.09 * np.cos(born * 31)], 1) * age[:, None] * 3
    px, py, ok, _ = seen(p, depth, 0.3)
    v = np.clip(1 - age / 1.5, 0, 1) ** 1.3 * np.minimum(age * 8, 1) * (born > WAKE["train"]) * (born < SLEEP["train"])
    splat(img, px, py, v[:, None] * light * 0.6, 1.0, 0.7, ok)


# where the gold dust flies when each one wakes: its middle, how far the dust goes
DUST = dict(key=(MOUSE + (0, 0.25, 0), 0.34), car=(CARC + (0, 0.95, 0), 0.95), house=(HOUSE + (0.25, 0.35, 0), 0.60),
            teddy=(TEDDY + (0, 0.45, -0.1), 0.55),
            soldiers=(np.array([0.4, SY1 + 0.45, 2.6]), 0.60), robot=(ROBOT + (0.2, 0.45, 0), 0.45), jack=(JACK + (0, 0.30, 0), 0.32),
            ball=(BALL + (0, 0.6, -0.1), 0.60), top=(TOP + (0, 0.3, 0), 0.50), horse=(HORSE + (0, 0.7, 0), 0.75))


def dust(img, t, depth, train_at):
    """a puff of gold sparks round each toy as it wakes: they fly out, sink a little and go out within a second"""
    for i, (k, (c, r)) in enumerate(list(DUST.items()) + [("train", (train_at, 0.45))]):
        age = t - WAKE[k]
        if not 0 < age < 1.1:
            continue
        rng = np.random.default_rng(50 + i)
        n = 30
        d = rng.normal(size=(n, 3))
        d /= np.linalg.norm(d, axis=1, keepdims=True)
        x = age / 1.1
        p = c + d * r * (0.25 + 0.95 * (1 - (1 - x) ** 2)) * (0.6 + 0.4 * rng.random((n, 1))) - (0, 0.25 * age * age, 0)
        px, py, ok, _ = seen(p, depth, 0.5)
        v = (1 - x) ** 1.3 * (0.5 + rng.random(n)) * (0.6 + 0.4 * np.sin(t * 30 + np.arange(n)))
        splat(img, px, py, v[:, None] * np.array([1.0, 0.82, 0.45]) * 3.0, 1.0, 0.40, ok)


def draw(R, img, depth, name, prims, lamps, amb, L, blobs=()):
    """a toy that moves is cast again every frame: a small window of rays against its own primitives,
    lit by the same lamps as the shop (it shadows itself under the strong ones), with soft shadows under it"""
    w = R.WIN[name]
    if blobs:
        g = np.flatnonzero(R.FLOOR[w] | (R.TAG[w] == "rug"))
        G, dark = R.P[w[g]], np.zeros(len(g))
        for x, z, r in blobs:
            dark = np.maximum(dark, np.exp(-((G[:, 0] - x) ** 2 + (G[:, 2] - z) ** 2) / r ** 2))
        img[w[g]] *= (1 - 0.6 * np.clip(dark * 1.3, 0, 1))[:, None]
    D = R.D[w]
    T, P, N, PL, NL, ID = cast(prims, EYE, D, False)
    m = T < depth[w]
    w, T, P, N, PL, NL, ID = w[m], T[m], P[m], N[m], PL[m], NL[m], ID[m]
    if not len(w):
        return
    TAG = np.array([p[4] for p in prims], dtype=object)[ID]
    A, EM = paint_toys(PL, NL, np.array([p[3] for p in prims])[ID], TAG)
    ch = np.array([L.get(CHAN.get(tg, ""), 1.0) for tg in TAG])
    E = np.zeros_like(P) + amb * (0.55 + 0.45 * N[:, 1:2])
    for S, col, wrap, soft, hard in lamps:
        E += pointlight(S, P, N, prims if hard else None, wrap, soft)[:, None] * col
    mv = R.moonvis[name]
    if mv > 0.02:
        e = np.clip(N @ MOON, 0, 1)
        k = e > 0
        e[k] *= ~shadowed(P[k] + N[k] * 4e-3, np.broadcast_to(MOON, P[k].shape), 9.0, list(prims) + R.SHELL)
        E += e[:, None] * NIGHT * MOONK
    img[w] = A * E + EM * ch[:, None]
    depth[w] = T


BACK = np.array([0.45, 0.45, -0.77])
NIGHT = np.array([0.10, 0.18, 0.42])
MOONK = 0.80
WARMW = np.array([1.0, 0.78, 0.50])
HEADC = np.array([1.0, 0.86, 0.60])


def scene(t):
    """one 270 x 300 frame at film time t (seconds)"""
    q = story(t)
    t, L, a = q["t"], q["L"], q["a"]
    R = room()
    lv = levels(t)
    cb = car_bulbs(q)
    n = np.arange(len(cb))
    cl = np.clip((t - WAKE["car"] - 0.03 * n) / 0.06, 0, 1) * (0.8 + 0.25 * np.sin(t * 6 + n * 2.2)) * np.clip((SLEEP["car"] + 0.035 * n - t) / 0.06, 0, 1)
    AO = R.ao[:, None]
    # light inside the shop, term by term
    E = R.moon[:, None] * NIGHT * MOONK + AO * NIGHT * 0.034                   # the night, through the window
    warm = 0.0
    for name, (S, col, gain, wrap, soft, own) in LAMPS.items():
        if L[name] > 0.003:
            near = (R.POOL * (1 - q["open"]) + q["open"]) if name.startswith("car") else 1.0
            E += getattr(R, "L_" + name)[:, None] * near * np.array(col) * (gain * L[name])
            warm += gain * L[name] * (0.3 if name.startswith("pend") else 0.32 if name.startswith("car") else 0.12)
    strs = float(lv.mean())
    warm = warm + 0.25 * strs
    INFO.update(awake=sum(a[k] > 0.5 for k in music.TOYS), clock=int(t * 2 + 1e-6) % 60)
    L["out"] = 0.45 + 0.55 * float(smooth(0.0, 0.45, warm))                    # the street comes up with the shop
    INFO["lit"] = int((lv > 0.2).sum() + (cl > 0.2).sum())
    E += ((lv[:, None] * BCOL).T @ R.bulbs).T * 0.014                          # every fairy light on what is next to it
    E += AO * WARMW * 0.030 * warm                                             # and all of it, off the walls and ceiling
    E += AO * np.clip(R.N @ BACK, 0, 1)[:, None] * WARMW * 0.05 * warm
    head = on_track(q["train"] + 0.20 * TS / TR) + (0, 0.275 * TS, 0)          # the engine's lamp throws a beam along the floor
    fwd = np.array([-math.sin(q["train"]), 0, math.cos(q["train"])])
    if L["train"] > 0.003:
        v = R.P - head
        d = np.linalg.norm(v, axis=1)
        cosa = (v @ fwd) / d
        beam = smooth(0.80, 0.985, cosa) * np.clip(-(R.N * v).sum(1) / d * 0.8 + 0.2, 0, 1) / (0.25 + d * d)
        E += beam[:, None] * HEADC * 3.4 * L["train"]
    room_light = float(np.clip(warm, 0, 1.3))
    img = np.zeros((W * H, 3))
    o = R.OUT
    img[o] = (R.ALB[o] * (NIGHT * (0.55 + 0.45 * np.clip(R.N[o, 1:2], 0, 1)) * (0.5 + 0.5 * R.ao[o, None])
                          + R.lamp[o, None] * np.array([1.0, 0.70, 0.34]) * 7.0)) * L["out"]
    near = o & (R.P[:, 2] < RZ + 0.5)                                          # the snow on the sill catches the shop
    img[near] += R.ALB[near] * WARMW * 0.10 * room_light
    i = R.INS
    img[i] = R.ALB[i] * E[i]
    for ch, idx in R.EMCH.items():                                             # windows and lamp glass, each on its own switch
        img[idx] += R.EM[idx] * L[ch]
    img += R.SHEEN[:, None] * WARMW * 0.16 * L["car"]                           # the carousel, shining in the boards
    # the glass: a pale reflection of the shop, snow in the corners of the panes, a halo round the street lamp
    img[R.GLASS] = img[R.GLASS] * 0.94 + WARMW * 0.010 * room_light
    px, py, d = project(LAMP)
    ys, xs = np.divmod(np.flatnonzero(R.GLASS), W)
    r2 = (xs - px[0]) ** 2 + (ys - py[0]) ** 2
    img[R.GLASS] += (np.exp(-r2 / 14.0) * 0.55 + np.exp(-r2 / 110.0) * 0.10)[:, None] * np.array([1.0, 0.70, 0.34]) * L["out"]
    snow(img, t, R, room_light, L["out"])
    img[R.FROST] = np.array([0.62, 0.70, 0.90]) * (NIGHT * L["out"] + WARMW * 0.22 * room_light)
    # the toys
    depth = R.T.copy()
    amb = NIGHT * 0.034 + WARMW * 0.040 * warm
    for name, (fn, c, r) in ACTORS.items():
        lamps = []
        for ln, (S, col, gain, wrap, soft, own) in LAMPS.items():
            k = gain * L[ln] * R.vis[name, ln]
            if own == name and ln == "car":
                k *= 1.1
            elif ln.startswith("car"):
                k *= float(pool(c)) * (1 - q["open"]) + q["open"]
            if k > 0.002 and not (own == name and ln in ("key", "robot")):
                lamps.append((S, np.array(col) * k, max(wrap, 0.3), soft, ln in ("car", "pend1", "pend2") and own != name))
        if name == "carousel":                                                 # its own bulbs, all round its rim
            for k in range(4):
                lamps.append((CARC + (0.75 * math.cos(k * 1.571 + 0.6), 0.72, 0.75 * math.sin(k * 1.571 + 0.6)), WARMW * 0.30 * L["car"], 0.5, 0.25, False))
        if strs > 0.01:
            lamps.append((c + (0.5, 0.9, 0.2), WARMW * 0.10 * strs, 0.6, 0.4, False))
        if L["train"] > 0.003 and name != "train":
            v = c - head
            k = float(smooth(0.6, 0.95, (v @ fwd) / np.linalg.norm(v)))
            if k > 0.01:
                lamps.append((head, HEADC * 1.5 * L["train"] * k, 0.3, 0.25, False))
        blobs = [(*on_track(q["train"] - b * TS / TR)[[0, 2]], 0.17) for *_, b in TRAIN] if name == "train" else ()
        draw(R, img, depth, name, fn(q), lamps, amb, L, blobs)
    # the small lights themselves, and their streaks in the floor boards
    px, py, ok, _ = seen(BULB, depth)
    splat(img, px, py, BCOL * (lv * 4.0)[:, None] + 0.004, 1.0, 0.42, ok)
    px, py, ok, _ = seen(cb, depth, 0.10)
    splat(img, px, py, np.array([1.0, 0.80, 0.42]) * (cl * 3.6)[:, None], 1.0, 0.32, ok)
    for pts, cols in ((cb, np.array([1.0, 0.80, 0.42]) * cl[:, None] * 0.10), (BULB, BCOL * lv[:, None] * 0.04)):
        qx, qy, d = project(pts * (1, -1, 1))
        j = np.clip(np.round(qy).astype(int), 0, H - 1) * W + np.clip(np.round(qx).astype(int), 0, W - 1)
        for dy, w in ((-1, 0.5), (0, 1.0), (1, 0.8), (2, 0.5), (3, 0.25)):
            k = np.clip(j + dy * W, 0, W * H - 1)
            g = R.FLOOR[k] & (depth[k] >= R.T[k])
            np.add.at(img, k[g], (cols * w)[g])
    if L["train"] > 0.003:
        facing = float(np.clip((EYE - head) @ fwd / np.linalg.norm(EYE - head), 0, 1))
        flare(img, head + fwd * 0.03, HEADC * L["train"] * (0.25 + 1.0 * facing ** 2), 2.6 + 2.0 * facing, depth)
    if L["key"] > 0.003:
        flare(img, MOUSE + (0, 0.30, 0), np.array([1.0, 0.62, 0.22]) * 0.09 * L["key"], 4.5, depth + 1)
    if L["lantern"] > 0.003:
        flare(img, LANTERN + (0, 0.12, 0), np.array([1.0, 0.66, 0.25]) * 0.35 * L["lantern"], 2.6, depth + 0.2)
    for p in PEND:
        flare(img, p + (0, -0.05, 0), WARMW * 0.5 * L["pend"], 3.5, depth + 0.2)
    dust(img, t, depth, head)
    hand(img, t, depth)
    puffs(img, q, depth, NIGHT * 0.3 + WARMW * (0.25 * L["car"] + 0.2 * room_light))
    expo = 1.45 + 0.35 * math.exp(-5 * warm)                                  # the eye opens up in the dark
    img = (1 - np.exp(-img * expo)) ** (1 / 2.2)
    img = img + (img * img * (3 - 2 * img) - img) * 0.35                       # deeper shadows, brighter lights
    img = np.clip(img + (img - img.mean(1, keepdims=True)) * 0.22, 0, 1)       # a touch more colour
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


STILLS = [("t0.0", 0.0), ("t0.6", 0.6), ("t1.5", 1.5), ("t3.0", 3.0), ("mid", 8.0), ("climax", 16.0), ("winddown", 25.0), ("end", 29.9)]

if __name__ == "__main__":                 # python toyshop.py [outdir] [name ...] -> stills of a few moments of the night
    out = sys.argv[1] if len(sys.argv) > 1 else os.path.dirname(os.path.abspath(__file__))
    os.makedirs(out, exist_ok=True)
    for name, t in STILLS:
        if len(sys.argv) > 2 and name not in sys.argv[2:]:
            continue
        Image.fromarray(dots(scene(t))).save(os.path.join(out, name + ".png"))
        print(name, t, flush=True)
