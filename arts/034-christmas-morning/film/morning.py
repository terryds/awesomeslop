# morning.py: the living room of christmas eve (030), the morning after. Blue dawn, embers,
# the lights off; then the sun comes up and a beam through the window creeps over the floor,
# the cat wakes and the presents open.
# The same tiny 3D renderer in numpy: boxes, cylinders, ellipsoids and cones in world metres,
# one fixed camera, then every pixel becomes a soft round dot. New here: the sun is a real
# light that moves, so its patch on the floor (bars, shadows, dust) is worked out every frame.
import hashlib, math, os, pickle, sys, tempfile
import numpy as np
from PIL import Image, ImageDraw, ImageFont
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import music

W, H, CELL = 270, 300, 4
RX, RY, RZ = 6.0, 3.0, 5.0                 # the room: x left->right, y up, z towards the window wall
EYE = np.array([4.25, 1.65, 0.25])         # camera in the near right corner
LOOK = np.array([1.05, 0.55, 4.65])        # looking into the far left corner, a little down
FOV = 66.0
INF = 1e9

WOOD, DARK, CREAM = (0.50, 0.30, 0.14), (0.20, 0.115, 0.06), (0.84, 0.75, 0.58)
FLOORC, CASE, BRASS = (0.50, 0.28, 0.12), (0.90, 0.86, 0.78), (0.80, 0.60, 0.25)
RED, GREEN, GOLD, WHITE = (0.74, 0.10, 0.09), (0.10, 0.36, 0.14), (0.92, 0.68, 0.20), (0.95, 0.94, 0.90)
FIR, VELVET = (0.05, 0.21, 0.09), (0.15, 0.40, 0.40)
WX0, WX1, WY0, WY1 = 1.45, 3.25, 0.85, 2.60        # the window in the far wall
PANES, BAR = (3, 2), 0.05
BZ0, BZ1, BX = 1.95, 3.85, 0.45            # the chimney breast on the left wall: from z, to z, how far it stands out
FZ0, FZ1, FTOP = 2.30, 3.50, 1.00          # the mouth of the fireplace
FZ = (FZ0 + FZ1) / 2
MANT = 1.42                                # top of the mantel shelf
TREE = (1.15, 4.25)                        # the tree's trunk
TIERS = [(0.40, 0.74, 1.42), (0.82, 0.65, 1.76), (1.24, 0.53, 2.08), (1.63, 0.40, 2.36), (1.99, 0.27, 2.64)]
STAR = np.array([TREE[0], 2.75, TREE[1]])
RUG = (2.00, 2.20, 0.95, 1.00)             # centre x, z and half sizes
TABLE = (3.80, 2.72)
MUG = (3.73, 0.575, 2.66)
CAT = (2.45, 0.012, 1.65)
SIDE = np.array([6.5, 1.9, 1.6])           # a reading lamp out of the picture, to the right
KNIT = (0.84, 0.77, 0.62)
ZB = RZ + 22.0                             # the painted houses across the street
LAMP = np.array([-3.6, 2.75, RZ + 13.6])   # the street lamp
WINPTS = np.array([(x, y, RZ + 0.20) for y in (1.25, 1.75, 2.25) for x in (1.75, 2.35, 2.95)])   # the sky, seen from inside

# ---------------------------------------------------------------- geometry
PR = []                                    # every primitive: (kind, a, b, colour, tag, group)


def box(lo, hi, col, tag="", grp="in"):
    PR.append(("box", np.array(lo, float), np.array(hi, float), np.array(col, float), tag, grp))


def cyl(ax, c, r, hl, col, tag="", grp="in"):
    PR.append(("cyl", (ax, np.array(c, float)), (r, hl), np.array(col, float), tag, grp))


def ell(c, r, col, tag="", grp="in"):
    PR.append(("ell", np.array(c, float), np.array(r, float), np.array(col, float), tag, grp))


def cone(apex, r, h, col, tag="", grp="in"):
    """point up, round base of radius r, h below the point"""
    PR.append(("cone", np.array(apex, float), (r, h), np.array(col, float), tag, grp))


def quad(o, u, v, outer, col, tag="", grp="live", **more):
    """a flat sheet: corner o, two edges u and v (at right angles), and which way its outside faces"""
    PR.append(("quad", (np.array(o, float), np.array(u, float), np.array(v, float)), np.array(outer, float),
               np.array(col, float), tag, grp, more))


def camera():
    f = LOOK - EYE
    f = f / np.linalg.norm(f)
    r = np.cross([0, 1.0, 0], f)
    r /= np.linalg.norm(r)
    u = np.cross(f, r)
    return f, r, u, (W / 2) / math.tan(math.radians(FOV / 2))


CF, CR, CU, FOC = camera()


def shell():
    """floor, ceiling and beams, two walls, the window with its bars, curtains"""
    box((-1, -0.2, -3), (RX + 1, 0, RZ), FLOORC, "floor", "shell")
    box((-1, RY, -3), (RX + 1, RY + 0.1, RZ + 0.2), (0.62, 0.52, 0.38), "ceil", "shell")
    for z in (1.5, 3.3):
        box((0, RY - 0.20, z - 0.09), (RX + 1, RY, z + 0.09), DARK, "beam", "shell")
    box((0, RY - 0.12, RZ - 0.08), (RX + 1, RY, RZ), DARK, "beam", "shell")
    box((0, RY - 0.12, -3), (0.08, RY, RZ), DARK, "beam", "shell")
    box((-0.16, 0, -3), (0, RY, RZ + 0.16), CREAM, "wall", "shell")                    # left wall
    box((-0.16, 0, RZ), (WX0, RY, RZ + 0.16), CREAM, "wall", "shell")                  # far wall, around the window
    box((WX0, 0, RZ), (WX1, WY0, RZ + 0.16), CREAM, "wall", "shell")
    box((WX0, WY1, RZ), (WX1, RY, RZ + 0.16), CREAM, "wall", "shell")
    box((WX1, 0, RZ), (RX + 1, RY, RZ + 0.16), CREAM, "wall", "shell")
    box((WX0 - 0.14, WY0 - 0.06, RZ - 0.12), (WX1 + 0.14, WY0, RZ + 0.16), CASE, "frame", "shell")
    box((WX0 - 0.09, WY0, RZ - 0.04), (WX0, WY1 + 0.09, RZ + 0.16), CASE, "frame", "shell")
    box((WX1, WY0, RZ - 0.04), (WX1 + 0.09, WY1 + 0.09, RZ + 0.16), CASE, "frame", "shell")
    box((WX0, WY1, RZ - 0.04), (WX1, WY1 + 0.09, RZ + 0.16), CASE, "frame", "shell")
    for i in range(1, PANES[0]):
        u = WX0 + (WX1 - WX0) * i / PANES[0]
        box((u - BAR / 2, WY0, RZ + 0.03), (u + BAR / 2, WY1, RZ + 0.09), CASE, "frame", "shell")
    for j in range(1, PANES[1]):
        v = WY0 + (WY1 - WY0) * j / PANES[1]
        box((WX0, v - BAR / 2, RZ + 0.03), (WX1, v + BAR / 2, RZ + 0.09), CASE, "frame", "shell")
    for x0, x1 in ((WX0 - 0.36, WX0 - 0.07), (WX1 + 0.07, WX1 + 0.36)):                # curtains, tied back
        box((x0, 0.42, RZ - 0.10), (x1, WY1 + 0.20, RZ - 0.03), (0.52, 0.10, 0.10), "curtain")
    cyl(0, ((WX0 + WX1) / 2, WY1 + 0.22, RZ - 0.07), 0.022, (WX1 - WX0) / 2 + 0.45, BRASS, "", "deco")


def fireplace():
    """a stone chimney breast, the firebox with its logs, the hearth, a heavy mantel and what stands on it"""
    S = (0.50, 0.45, 0.40)
    box((0, 0, BZ0), (BX, FTOP, FZ0), S, "stone")                                      # two piers
    box((0, 0, FZ1), (BX, FTOP, BZ1), S, "stone")
    box((0, FTOP, BZ0), (BX, RY, BZ1), S, "stone")                                     # and everything above the mouth
    box((0, 0, FZ0), (0.20, FTOP, FZ1), (0.05, 0.04, 0.04), "soot")
    box((0.20, 0.0, FZ0), (0.21, FTOP, FZ1), (0.03, 0.02, 0.02), "fire", "lamp")       # the sheet the flames are drawn on
    box((BX, 0, BZ0 + 0.08), (1.04, 0.05, BZ1 - 0.08), (0.40, 0.37, 0.34), "hearth")
    for z in (FZ - 0.34, FZ + 0.34):                                                   # andirons
        box((0.22, 0, z - 0.02), (0.44, 0.07, z + 0.02), (0.03, 0.03, 0.03), "", "deco")
        box((0.41, 0, z - 0.02), (0.44, 0.26, z + 0.02), (0.03, 0.03, 0.03), "", "deco")
    for x, y, r in ((0.28, 0.115, 0.048), (0.38, 0.11, 0.044), (0.33, 0.185, 0.038)):      # what is left of the logs
        cyl(2, (x, y, FZ + 0.03 * (y > 0.15)), r, 0.40, (0.10, 0.07, 0.06), "log", "deco")
    ell((0.33, 0.05, FZ), (0.13, 0.055, 0.46), (0.36, 0.34, 0.33), "ash", "deco")          # and a bed of ash
    box((BX, MANT - 0.10, BZ0 - 0.07), (0.74, MANT, BZ1 + 0.07), (0.30, 0.17, 0.08), "mantel")
    for z in (BZ0 + 0.10, BZ1 - 0.10):                                                 # corbels
        box((BX, MANT - 0.30, z - 0.05), (0.62, MANT - 0.10, z + 0.05), (0.26, 0.15, 0.07), "mantel", "deco")
    # stockings, filled overnight: fat, and things sticking out of the top
    for k, (z0, col, cuff, tag) in enumerate(((2.14, RED, WHITE, "sock"), (2.62, GREEN, WHITE, "sock"),
                                              (3.12, WHITE, RED, "sockstripe"), (3.62, RED, WHITE, "sock"))):
        ell((0.81, 1.12, z0), (0.078, 0.16, 0.092), col, tag, "deco")
        ell((0.81, 0.985, z0 + 0.065), (0.072, 0.078, 0.135), col, tag, "deco")
        box((0.735, 1.24, z0 - 0.09), (0.885, 1.33, z0 + 0.09), cuff, "cuff", "deco")
        cyl(1, (0.83, 1.41, z0 - 0.045), 0.016, 0.085, WHITE, "cane", "deco")                  # a candy cane
        ell((0.83, 1.50, z0 - 0.025), (0.016, 0.022, 0.036), WHITE, "cane", "deco")
        ell((0.83, 1.355, z0 + 0.04), (0.045, 0.045, 0.045), (GOLD, (0.95, 0.50, 0.10), GOLD, (0.30, 0.55, 0.90))[k], "bauble", "deco")
        if k % 2 == 0:
            box((0.80, 1.33, z0 - 0.005), (0.86, 1.43, z0 + 0.03), ((0.16, 0.30, 0.62), 0, GREEN)[k], "", "deco")
    # the garland: a rope of fir along the edge of the shelf, sagging between the stockings
    for i, (gx, gy, gz) in enumerate(garland(np.linspace(0, 1, 40))):
        ell((gx - 0.01, gy, gz), (0.045, 0.042, 0.06), FIR, "garland", "deco")
    for z, h in CANDLES:                                                               # three candles
        cyl(1, (0.56, MANT + 0.012, z), 0.05, 0.012, BRASS, "", "deco")
        cyl(1, (0.56, MANT + 0.024 + h / 2, z), 0.026, h / 2, (0.93, 0.88, 0.76), "candle", "deco")
    box((BX, MANT, 2.36), (BX + 0.025, MANT + 0.27, 2.58), (0.80, 0.70, 0.50), "photo1", "deco")
    box((BX, MANT, 3.22), (BX + 0.025, MANT + 0.21, 3.44), (0.60, 0.70, 0.80), "photo2", "deco")
    wy, wz, wr = 2.24, FZ, 0.27                                                        # the wreath, and its bow
    for a in np.arange(20) / 20 * 2 * math.pi:
        ell((BX + 0.04, wy + wr * math.cos(a), wz + wr * math.sin(a)), (0.05, 0.078, 0.078), FIR, "wreath", "deco")
    for dz in (-0.065, 0.065):
        ell((BX + 0.09, wy - wr, wz + dz), (0.03, 0.05, 0.065), RED, "bow", "deco")
        box((BX + 0.07, wy - wr - 0.17, wz + dz * 0.9 - 0.02), (BX + 0.10, wy - wr, wz + dz * 0.9 + 0.02), RED, "bow", "deco")


CANDLES = ((2.12, 0.08), (2.90, 0.12), (3.70, 0.05))          # burnt down overnight


def garland(k):
    """points along the mantel garland, k in 0..1 from the near end to the far end"""
    k = np.asarray(k, float)
    z = BZ0 - 0.05 + (BZ1 - BZ0 + 0.10) * k
    sag = np.abs(np.sin(math.pi * k * 4))
    return np.stack([0.75 + 0.02 * sag, MANT + 0.02 - 0.08 * sag, z], -1)


def tree_r(y):
    """how wide the tree is at height y: the widest of its tiers there"""
    return max([rb * (ya - y) / (ya - yb) for yb, rb, ya in TIERS if yb <= y <= ya] + [0.0])


def on_tree(a, y, out=0.0):
    r = tree_r(y) + out
    return np.array([TREE[0] + r * math.cos(a), y, TREE[1] + r * math.sin(a)])


TOCAM = math.atan2(EYE[2] - TREE[1], EYE[0] - TREE[0])     # the side of the tree the camera sees
BAUBLES = [(0.85, 0.08, 0.08), (0.95, 0.68, 0.18), (0.14, 0.34, 0.85), (0.86, 0.88, 0.92), (0.62, 0.16, 0.62)]


def tree():
    """five tiers of fir, a trunk in a red skirt, baubles, presents underneath"""
    x, z = TREE
    cyl(1, (x, 0.22, z), 0.06, 0.22, (0.22, 0.13, 0.07), "", "tree")
    cone((x, 0.13, z), 0.86, 0.13, (0.66, 0.09, 0.09), "skirt", "deco")
    for yb, rb, ya in TIERS:
        cone((x, ya, z), rb, ya - yb, FIR, "fir", "tree")
    rng = np.random.default_rng(4)
    placed = []
    while len(placed) < 30:
        a, y = TOCAM + rng.uniform(-1.7, 1.7), rng.uniform(0.52, 2.34)
        p = on_tree(a, y, 0.0) - (0, 0.035, 0)
        if tree_r(y) > 0.10 and all(np.linalg.norm(p - q) > 0.20 for q in placed):
            placed.append(p)
            ell(p, (0.052, 0.052, 0.052), BAUBLES[len(placed) % 5], "bauble", "deco")
    cyl(1, STAR - (0, 0.10, 0), 0.012, 0.05, GOLD, "", "deco")
    # presents: (x0, x1, height, z0, z1, y0, paper, ribbon, pattern)
    for x0, x1, h, z0, z1, y0, col, rib, tag in (
            (1.42, 1.80, 0.27, 3.36, 3.66, 0, RED, WHITE, "giftdots"),
            (1.08, 1.36, 0.42, 3.42, 3.66, 0, (0.16, 0.30, 0.62), GOLD, "giftstripe"),
            (1.86, 2.22, 0.22, 3.76, 4.08, 0, (0.14, 0.42, 0.20), RED, "gift"),
            (1.50, 1.72, 0.15, 3.42, 3.62, 0.27, WHITE, RED, "gift"),
            (2.08, 2.30, 0.34, 4.26, 4.48, 0, GOLD, RED, "giftstripe"),
            (1.88, 2.06, 0.15, 3.40, 3.58, 0, (0.60, 0.20, 0.55), WHITE, "gift"),
            (0.52, 0.76, 0.20, 3.98, 4.20, 0.0, WHITE, GREEN, "giftdots"),
            # and the ones that were not there last night
            (0.80, 1.02, 0.50, 3.84, 4.04, 0, (0.60, 0.20, 0.55), GOLD, "giftstripe"),
            (1.94, 2.14, 0.15, 3.82, 4.02, 0.22, GOLD, WHITE, "giftdots"),
            (1.12, 1.32, 0.13, 3.46, 3.62, 0.42, RED, GOLD, "gift"),
            (2.26, 2.50, 0.44, 3.70, 3.94, 0, RED, WHITE, "giftstripe"),
            (2.16, 2.44, 0.20, 3.36, 3.60, 0, (0.16, 0.30, 0.62), GOLD, "gift"),
            (2.22, 2.38, 0.13, 3.42, 3.56, 0.20, (0.14, 0.42, 0.20), GOLD, "giftdots"),
            (0.62, 0.84, 0.16, 4.30, 4.52, 0, GOLD, GREEN, "gift")):
        box((x0, y0, z0), (x1, y0 + h, z1), col, tag)
        cx, cz, e = (x0 + x1) / 2, (z0 + z1) / 2, 0.004
        box((cx - 0.025, y0, z0 - e), (cx + 0.025, y0 + h + e, z1 + e), rib, "ribbon", "deco")
        box((x0 - e, y0, cz - 0.025), (x1 + e, y0 + h + e, cz + 0.025), rib, "ribbon", "deco")
        for d in (-0.04, 0.04):
            ell((cx + d, y0 + h + 0.025, cz), (0.045, 0.03, 0.025), rib, "ribbon", "deco")


def furniture():
    """the rug, an armchair with a knitted blanket over its arm, the little table, cocoa and cookies, books"""
    cx, cz, hx, hz = RUG
    box((cx - hx, 0, cz - hz), (cx + hx, 0.012, cz + hz), (0.55, 0.10, 0.09), "rug", "deco")
    # armchair, facing the room
    a0, a1, z0, z1 = 2.52, 3.40, 2.74, 3.56
    box((a0 + 0.02, 0.10, z0 + 0.03), (a1 - 0.02, 0.40, z1), VELVET, "velvet")
    ell(((a0 + a1) / 2, 0.42, z0 + 0.36), (0.26, 0.075, 0.36), (0.18, 0.46, 0.45), "velvet")
    for x in (a0, a1 - 0.20):
        box((x, 0.10, z0), (x + 0.20, 0.64, z1), VELVET, "velvet")
        cyl(2, (x + 0.10, 0.64, (z0 + z1) / 2), 0.115, (z1 - z0) / 2, VELVET, "velvet")
    box((a0 + 0.04, 0.30, z1 - 0.22), (a1 - 0.04, 1.02, z1), VELVET, "velvet")
    cyl(0, ((a0 + a1) / 2, 1.02, z1 - 0.11), 0.11, (a1 - a0) / 2 - 0.04, VELVET, "velvet")
    ell(((a0 + a1) / 2, 0.76, z1 - 0.22), (0.26, 0.27, 0.08), (0.18, 0.46, 0.45), "velvet")
    for x in (a0 + 0.03, a1 - 0.10):
        for z in (z0 + 0.03, z1 - 0.10):
            box((x, 0, z), (x + 0.07, 0.10, z + 0.07), DARK, "", "deco")
    x = a1 - 0.20                                                                      # the blanket: over the right arm,
    cyl(2, (x + 0.10, 0.64, z0 + 0.25), 0.135, 0.27, KNIT, "knit")                     # folded double on top of it,
    cyl(2, (x + 0.10, 0.645, z0 + 0.20), 0.152, 0.13, KNIT, "knit")
    for k in range(8):                                                                 # down the outside in soft folds,
        z, hem = z0 - 0.01 + 0.068 * k, 0.25 + 0.05 * math.sin(k * 1.9) + 0.010 * k
        cyl(1, (a1 + 0.014, (0.66 + hem) / 2, z), 0.043, (0.66 - hem) / 2, KNIT, "knit")
        cyl(1, (a1 + 0.014, hem - 0.03, z), 0.036, 0.03, KNIT, "fringe", "deco")
    for k in range(4):                                                                 # a corner down the front of the arm,
        xx, hem = x + 0.02 + 0.062 * k, 0.44 - 0.055 * k
        cyl(1, (xx, (0.66 + hem) / 2, z0 - 0.014), 0.041, (0.66 - hem) / 2, KNIT, "knitf")
        cyl(1, (xx, hem - 0.03, z0 - 0.014), 0.034, 0.03, KNIT, "fringe", "deco")
    ell((x - 0.01, 0.57, z0 + 0.24), (0.07, 0.11, 0.21), KNIT, "knit")                 # and the other spilling onto the seat
    ell((x - 0.13, 0.495, z0 + 0.25), (0.18, 0.035, 0.21), KNIT, "knit")
    for k in range(4):
        xx, hem = x - 0.26 + 0.062 * k, 0.40 - 0.035 * k
        cyl(1, (xx, (0.50 + hem) / 2, z0 + 0.02), 0.04, (0.50 - hem) / 2, KNIT, "knitf")
        cyl(1, (xx, hem - 0.025, z0 + 0.02), 0.033, 0.025, KNIT, "fringe", "deco")
    # side table
    tx, tz = TABLE
    cyl(1, (tx, 0.555, tz), 0.27, 0.018, (0.58, 0.36, 0.17), "tabletop")
    cyl(1, (tx, 0.575, tz), 0.21, 0.002, (0.93, 0.90, 0.82), "doily", "deco")
    cyl(1, (tx, 0.28, tz), 0.03, 0.27, DARK)
    cyl(1, (tx, 0.015, tz), 0.15, 0.015, DARK, "", "deco")
    mx, my, mz = MUG                                                                   # the mug: big, red, and empty
    cyl(1, (mx, my + 0.095, mz), 0.088, 0.095, (0.80, 0.12, 0.10), "mug")
    cyl(1, (mx, my + 0.191, mz), 0.074, 0.003, (0.96, 0.94, 0.90), "mugin", "deco")       # white inside, drunk to the last drop
    box((mx - 0.15, my + 0.05, mz - 0.016), (mx - 0.085, my + 0.15, mz + 0.016), (0.80, 0.12, 0.10), "", "deco")
    px, pz = tx + 0.07, tz + 0.10                                                      # the plate: half a cookie, and crumbs
    cyl(1, (px, 0.578, pz), 0.150, 0.006, WHITE, "plate", "deco")
    cyl(1, (px + 0.045, 0.592, pz + 0.035), 0.050, 0.009, (0.70, 0.45, 0.20), "cookie", "deco")
    for dx, dz, r in ((-0.07, -0.02, 0.022), (-0.035, 0.065, 0.017), (0.0, -0.075, 0.019), (-0.09, 0.05, 0.013), (0.075, -0.06, 0.014),
                      (-0.02, -0.01, 0.012)):
        ell((px + dx, 0.588, pz + dz), (r, 0.008, r), (0.62, 0.38, 0.15), "", "deco")
    # a bookshelf on the far wall, right of the window
    b0, b1 = 3.74, 4.60
    box((b0, 0, RZ - 0.34), (b1, 2.18, RZ), (0.30, 0.18, 0.09), "shelf")
    for y in (0.08, 0.60, 1.12, 1.64):
        box((b0 + 0.05, y, RZ - 0.352), (b1 - 0.05, y + 0.44, RZ - 0.34), (0.5, 0.5, 0.5), "books", "deco")
    cyl(1, (b0 + 0.22, 2.26, RZ - 0.17), 0.08, 0.08, (0.70, 0.30, 0.16), "", "deco")   # a poinsettia on top
    for dx, dy, dz in ((0, 0.22, 0), (-0.10, 0.17, 0.03), (0.10, 0.18, -0.03), (0, 0.15, -0.09)):
        ell((b0 + 0.22 + dx, 2.26 + dy, RZ - 0.17 + dz), (0.10, 0.06, 0.10), (0.80, 0.08, 0.10), "poinsettia", "deco")


CK = 1.15                                  # the cat: a big one
CATU = np.array([-CR[0], 0, -CR[2]])       # across it, when it sits facing us: towards the left of the picture
CATN = np.array([-CF[0], 0, -CF[2]]) / np.hypot(CF[0], CF[2])    # and the way it faces then: towards us
FUR, TABBY = (0.97, 0.95, 0.90), (0.40, 0.34, 0.30)
# five ways to be a cat. Each part: across its body, up, forwards, how wide, how tall (metres, before CK);
# pawside and hindside: how far its left and right legs are apart (across, forwards); tail: ten points from root
# to tip. All of them have the same parts, so one pose can melt into the next (blend)
CURL = dict(rump=(-0.13, 0.12, -0.02, 0.19, 0.12), mid=(0.0, 0.13, -0.04, 0.20, 0.135), shoulder=(0.12, 0.12, 0.02, 0.17, 0.12),
            chest=(0.14, 0.10, 0.06, 0.12, 0.10), head=(0.24, 0.13, 0.17, 0.140, 0.120), paw=(0.16, 0.035, 0.31, 0.047, 0.035),
            hind=(-0.10, 0.07, 0.0, 0.07, 0.06), foot=(-0.12, 0.03, 0.0, 0.05, 0.03), pawside=(0.058, 0.0), hindside=(0.0, 0.085),
            tail=[(-0.31 * math.sin(a), 0.05, 0.29 * math.cos(a)) for a in np.linspace(1.45, -0.55, 10)])   # wrapped round to the front
# sitting up, facing us: a pear of a body, two straight front legs, the tail out to one side and curling forwards
SIT = dict(rump=(0.0, 0.115, -0.04, 0.170, 0.115), mid=(0.0, 0.235, -0.02, 0.142, 0.145), shoulder=(0.0, 0.345, 0.01, 0.116, 0.118),
           chest=(0.0, 0.27, 0.075, 0.092, 0.130), head=(0.0, 0.525, 0.05, 0.138, 0.120), paw=(0.0, 0.032, 0.165, 0.046, 0.032),
           hind=(0.0, 0.085, 0.05, 0.085, 0.080), foot=(0.0, 0.03, 0.13, 0.05, 0.03), pawside=(0.055, 0.0), hindside=(0.135, 0.0),
           tail=[(-0.12 - 0.33 * math.sin(2.2 * s), 0.048, -0.12 + 0.30 * (1 - math.cos(2.2 * s))) for s in np.linspace(0, 1, 10)])
# the same on the armchair, where there is less room: the tail tucked round its feet
PERCH = dict(SIT, tail=[(-0.215 * math.sin(a), 0.045, 0.02 + 0.20 * math.cos(a)) for a in np.linspace(2.2, -0.2, 10)])
# up on its haunches, both paws in the air after the ribbon
REAR = dict(rump=(0.0, 0.12, -0.05, 0.160, 0.120), mid=(0.0, 0.27, -0.03, 0.132, 0.150), shoulder=(0.0, 0.42, 0.0, 0.112, 0.115),
            chest=(0.0, 0.34, 0.065, 0.090, 0.135), head=(0.0, 0.60, 0.04, 0.138, 0.120), paw=(0.0, 0.56, 0.23, 0.046, 0.040),
            hind=(0.0, 0.09, 0.05, 0.088, 0.085), foot=(0.0, 0.03, 0.14, 0.05, 0.03), pawside=(0.115, 0.0), hindside=(0.135, 0.0),
            tail=[(-0.12 - 0.40 * s, 0.05 + 0.05 * s * s, -0.13 + 0.16 * s * s) for s in np.linspace(0, 1, 10)])
# in the air, stretched out along the way it is going, tail streaming behind
LEAP = dict(rump=(0.0, 0.20, -0.21, 0.125, 0.112), mid=(0.0, 0.25, -0.03, 0.120, 0.108), shoulder=(0.0, 0.30, 0.14, 0.108, 0.100),
            chest=(0.0, 0.25, 0.19, 0.090, 0.085), head=(0.0, 0.40, 0.29, 0.138, 0.120), paw=(0.0, 0.17, 0.47, 0.046, 0.036),
            hind=(0.0, 0.13, -0.33, 0.075, 0.080), foot=(0.0, 0.06, -0.47, 0.05, 0.034), pawside=(0.055, 0.0), hindside=(0.07, 0.0),
            tail=[(0.0, 0.24 + 0.16 * s - 0.10 * s * s, -0.33 - 0.44 * s) for s in np.linspace(0, 1, 10)])
for _p in (CURL, SIT, PERCH, REAR, LEAP):
    _p.update({k: np.array(v, float) for k, v in _p.items()})
BREATH = dict(rump=0.5, mid=1.0, shoulder=0.7)             # how much of each breath shows where


def blend(a, b, k):
    """a pose between two poses"""
    return a if k <= 0 else b if k >= 1 else {p: a[p] * (1 - k) + b[p] * k for p in a}


def facing(turn):
    """the cat's own axes when it has turned on the spot: across it, and the way it faces"""
    c, s = math.cos(turn), math.sin(turn)
    return CATU * c + CATN * s, CATN * c - CATU * s


def cat(q, grp="cat"):
    """the cat as a handful of ellipsoids, in the pose q shape, standing at q at and turned by q turn. Its back
    rises and falls with q breath (-1 out, 1 in), one ear can flick (q ear), each front paw can be somewhere of
    its own (q paws) and the tail can swing (q wag). Returns the primitives and where its head is"""
    part, out = q["shape"], []
    org = np.array([q["at"][0], q["y"], q["at"][1]])
    U, F = facing(q["turn"])

    def lay(u, y, n):
        return org + (U * u + F * n + np.array([0, y, 0.0])) * CK

    def blob(c, rh, ry, col, tag):
        out.append(("ell", np.asarray(c, float), np.array([rh, ry, rh]) * CK, np.array(col, float), tag, grp))

    for k in ("rump", "mid", "shoulder"):
        u, y, n, rh, ry = part[k]
        up = ry * 0.09 * q["breath"] * BREATH[k]             # the ribs fill: taller, and the belly stays on the rug
        blob(lay(u, y + up, n), rh, ry + up, FUR, "catback")
    u, y, n, rh, ry = part["chest"]
    blob(lay(u, y, n), rh, ry, FUR, "catchest")
    u, y, n, rh, ry = part["head"]
    h = lay(u + q["nod"][0], y + q["nod"][1] + 0.012 * q["breath"], n + q["nod"][2])     # the head rides on the breath a little
    blob(h, rh, ry, FUR, "cathead")
    blob(h + (F * 0.092 + np.array([0, -0.046, 0])) * CK, 0.070, 0.050, FUR, "catmuzzle")
    for s, tw in ((1, q["ear"]), (-1, 0.0)):                 # ears: one of them flicks outwards and down
        apex = h + (U * (0.090 + 0.040 * tw) * s + np.array([0, 0.235 - 0.050 * tw, 0])) * CK
        out.append(("cone", apex, (0.070 * CK, 0.165 * CK), np.array(TABBY), "catear", grp))
    su, sy, sn, srh, sry = part["shoulder"]
    pu, py, pn, prh, pry = part["paw"]
    hu, hy, hn, hrh, hry = part["hind"]
    fu, fy, fn, frh, fry = part["foot"]
    for j, s in enumerate((-1, 1)):                          # front legs: from the shoulder to each paw, slim, a white sock
        du, dn = part["pawside"] * s
        a = np.array([su + du * 0.6, sy - 0.35 * sry, sn + 0.035 + dn * 0.6])
        b = np.array([pu + du, py, pn + dn]) + q["paws"][j]
        for k in np.linspace(0, 1, 8):
            last = k > 0.99
            blob(lay(*(a + (b - a) * k)), prh if last else 0.040 - 0.004 * k, (max(pry, 0.036) if last else 0.040),
                 FUR, "catpaw" if k > 0.8 else "catleg")
        du, dn = part["hindside"] * s                        # hind legs: a haunch and a foot
        blob(lay(hu + du, hy, hn + dn), hrh, hry, FUR, "catback")
        blob(lay(fu + du, fy, fn + dn), frh, fry, FUR, "catpaw")
    for i, (u, y, n) in enumerate(part["tail"]):             # the tail: thick at the root, a dark tip
        w = q["wag"] * (i / 9.0) ** 2
        blob(lay(u + 0.02 * w, y + 0.01 * abs(w), n + 0.07 * w), 0.050 - 0.0012 * i, 0.046, TABBY, "cattail" if i < 8 else "cattip")
    return out, h


RIBC = (1.0, 0.82, 0.16)


def ribbon(at, spin=0.0):
    """a curl of gold ribbon that fell off a present in the night; at: where it is (x, y, z)"""
    out = []
    for i in range(30):
        a = i * 0.60 + spin
        p = np.array(at) + CATU * (0.013 * i - 0.19) + CATN * 0.036 * math.cos(a) + np.array([0, 0.04 + 0.036 * math.sin(a), 0])
        out.append(("ell", p, np.full(3, 0.019), np.array(RIBC), "curl", "live"))
    return out


# the four presents that open. Centre x, z; size across x, across z, height; paper, ribbon, pattern, what is inside
# (two in front, two behind, and a clear path left for the sun to reach the cat)
GIFTS = [((1.50, 2.12), (0.76, 0.32, 0.37), (0.14, 0.42, 0.20), GOLD, "plain", "train"),
         ((1.72, 2.98), (0.40, 0.40, 0.44), (0.16, 0.30, 0.62), WHITE, "dots", "globe"),
         ((1.20, 2.98), (0.37, 0.16, 0.43), GOLD, RED, "stripe", "book"),
         ((1.20, 1.74), (0.46, 0.33, 0.24), WHITE, GREEN, "dots", "scarf")]
TOY = {g[5]: np.array([g[0][0], 0.018 + 0.003 * k, g[0][1]]) for k, g in enumerate(GIFTS)}
BIG = dict(train=1.4, globe=1.35, book=1.25, scarf=1.45)    # generous presents: they have to be seen from across the room
TRAINR, TRAINB, TRAINY = (0.80, 0.12, 0.10), (0.15, 0.35, 0.78), (0.97, 0.76, 0.14)
AXLES = (-0.18, -0.07, 0.10, 0.20)
SCARF1, SCARF2, SCARF3 = (0.13, 0.32, 0.74), (0.96, 0.93, 0.85), (0.80, 0.14, 0.12)


def toy(name, o):
    """what was inside: a wooden train, a snow globe, a book, a knitted scarf"""
    c, k = TOY[name], BIG[name]
    B = lambda lo, hi, col, tag="": box(c + np.array(lo) * k, c + np.array(hi) * k, col, tag, "live")
    C = lambda ax, at, r, hl, col, tag="": cyl(ax, c + np.array(at) * k, r * k, hl * k, col, tag, "live")
    if name == "train":
        for wx in AXLES:                                                               # axles, a wheel at each end
            C(2, (wx, 0.040, 0), 0.040, 0.082, (0.10, 0.09, 0.09), "wheel")
        B((-0.235, 0.045, -0.06), (0.01, 0.085, 0.06), TRAINR)
        C(0, (-0.14, 0.137, 0), 0.054, 0.09, TRAINB)                                   # boiler
        C(1, (-0.19, 0.215, 0), 0.022, 0.035, TRAINR)                                  # funnel
        B((-0.05, 0.085, -0.06), (0.01, 0.215, 0.06), (0.15, 0.52, 0.25), "cab")
        B((-0.07, 0.215, -0.07), (0.03, 0.24, 0.07), TRAINR)
        B((0.05, 0.045, -0.06), (0.25, 0.085, 0.06), TRAINR)                           # and a wagon
        B((0.06, 0.085, -0.055), (0.24, 0.165, 0.055), TRAINY, "wagon")
    elif name == "globe":
        C(1, (0, 0.035, 0), 0.10, 0.035, (0.62, 0.10, 0.10), "globebase")
        ell(c + np.array((0, 0.175, 0)) * k, np.full(3, 0.112 * k), (0.70, 0.86, 0.98), "globe", "live")
    elif name == "book":
        B((-0.115, 0, -0.03), (0.115, 0.30, 0.03), (0.07, 0.36, 0.22), "book")
    else:                                                                              # folded in three, striped,
        for j in range(3):
            B((-0.17 + 0.008 * j, 0.048 * j, -0.085), (0.17 - 0.008 * j, 0.048 * (j + 1) - 0.006, 0.085), SCARF1, "scarf")
        if o > 0.5:                                                                    # and one end rolls out as the paper falls
            end = -0.085 - 0.42 * float(smooth(0.5, 1.0, o))
            B((0.03, 0, -0.10), (0.17, 0.144, -0.085), SCARF1, "scarfd")
            B((0.03, 0.0, end), (0.17, 0.022, -0.085), SCARF1, "scarft")
            for j in range(7):                                                         # a fringe of tassels at the end of it
                B((0.03 + 0.02 * j, 0.0, end - 0.07), (0.042 + 0.02 * j, 0.018, end), SCARF2, "tassel")


UP = np.array([0, 1.0, 0])


def sheet(o, across, out, ang, length, col, **more):
    """one fold of wrapping paper, hinged at o: ang 0 stands up, 90 degrees lies flat outwards. Returns its far edge"""
    d = UP * math.cos(ang) + np.array(out) * math.sin(ang)
    quad(o, across, d * length, np.array(out) * math.cos(ang) - UP * math.sin(ang), col, "paper", **more)
    return np.array(o, float) + d * length


def gifts(opens):
    """the presents that open, each o in 0..1: first the bow pops off, then the four sides of paper fall outwards
    like a flower opening, each folding back on itself as it lands, the lid flips over the back, and what was
    inside is standing there"""
    global PR
    keep, PR = PR, []
    for k, ((cx, cz), (wx, wz, h), col, rib, pat, name) in enumerate(GIFTS):
        o = float(opens[k])
        y0 = 0.014 + 0.003 * k
        x0, x1, z0, z1 = cx - wx / 2, cx + wx / 2, cz - wz / 2, cz + wz / 2
        fall, fold = float(smooth(0.15, 0.85, o)), float(smooth(0.45, 1.0, o))
        more = dict(rib=rib, pat=pat)
        for j, (o_, across, out) in enumerate((((x0, y0, z0), (wx, 0, 0), (0, 0, -1)), ((x0, y0, z1), (wx, 0, 0), (0, 0, 1)),
                                               ((x0, y0, z0), (0, 0, wz), (-1, 0, 0)), ((x1, y0, z0), (0, 0, wz), (1, 0, 0)))):
            a1 = fall * math.radians((84, 80, 86, 82)[j])
            a2 = a1 * (1 - fold) + math.radians((-80, -76, -82, -78)[j]) * fold
            tip = sheet(sheet(o_, across, out, a1, h / 2, col, **more), across, out, a2, h / 2, col, **more)
            if j == 1:                                                                 # the lid goes over the back
                sheet(tip + (0, 0.004, 0), across, out, math.radians(-90 + 166 * float(smooth(0.12, 0.75, o))), wz, col, top=1, **more)
        box((x0, y0 - 0.002, z0), (x1, y0 + 0.004, z1), mix(col, WHITE, 0.3), "", "live")
        p = min(o / 0.3, 1.0)                                                          # the bow: up, and gone
        if p < 1:
            for d in (-0.06, 0.06):
                ell((cx + d * (1 + p), y0 + h + 0.035 + 0.55 * p, cz), np.array([0.075, 0.045, 0.04]) * (1 - p * p), rib, "ribbon", "live")
        if o > 0:
            toy(name, o)
    out, PR = PR, keep
    return out


def outdoors():
    """snow, a low wall, a pine, the street lamp, and a painted row of houses across the street"""
    box((-90, -1, RZ + 0.16), (90, -0.15, ZB), (0.80, 0.85, 0.95), "snow", "out")
    box((WX0 - 0.12, WY0 - 0.03, RZ + 0.16), (WX1 + 0.12, WY0 + 0.075, RZ + 0.32), (0.85, 0.90, 1.0), "snowcap", "out")
    for i in range(10):                                                                # fresh snow, piled on the sill
        ell((WX0 - 0.05 + 0.21 * i, WY0 + 0.05, RZ + 0.25), (0.17, 0.075 + 0.07 * hash01(np.array(i * 3.3)), 0.09),
            (0.88, 0.92, 1.0), "snowcap", "out")
    box((-60, -0.15, RZ + 4.5), (60, 0.42, RZ + 4.9), (0.30, 0.28, 0.27), "lowwall", "out")
    box((-60, 0.42, RZ + 4.45), (60, 0.55, RZ + 4.95), (0.85, 0.90, 1.0), "snowcap", "out")
    px, pz = 0.75, RZ + 8.0
    cyl(1, (px, 0.2, pz), 0.10, 0.4, (0.16, 0.10, 0.07), "", "out")
    for yb, rb, ya in ((0.35, 1.05, 1.70), (1.05, 0.85, 2.35), (1.75, 0.62, 2.95), (2.40, 0.40, 3.45)):
        cone((px, ya, pz), rb, ya - yb, (0.06, 0.20, 0.12), "pine", "out")
    lx, ly, lz = LAMP
    box((lx - 0.05, -0.15, lz - 0.05), (lx + 0.05, ly - 0.16, lz + 0.05), (0.05, 0.06, 0.06), "", "out")
    box((lx - 0.16, ly - 0.16, lz - 0.16), (lx + 0.16, ly + 0.16, lz + 0.16), (1.0, 0.80, 0.45), "lampglass", "lamp")
    box((lx - 0.22, ly + 0.16, lz - 0.22), (lx + 0.22, ly + 0.26, lz + 0.22), (0.85, 0.90, 1.0), "snowcap", "out")
    box((-90, -1, ZB), (90, 30, ZB + 0.1), (0.05, 0.07, 0.14), "backdrop", "out")


def build():
    """all the primitives of the room that never move. The cat, the ribbon and the presents that open are cast every frame"""
    global PR
    PR = []
    for part in (shell, fireplace, tree, furniture, outdoors):
        part()
    return PR


# the string of lights: a garland along the mantel, then a spiral up the tree.
# Each entry: position, colour, kind. The spark visits them in this order.
STRING = [(1.0, 0.78, 0.42), (1.0, 0.16, 0.10), (1.0, 0.62, 0.12), (0.16, 1.0, 0.30), (1.0, 0.80, 0.46), (0.22, 0.42, 1.0),
          (1.0, 0.62, 0.12), (1.0, 0.25, 0.62)]


def string():
    pos, col, kind = [], [], []
    g = garland(np.linspace(0.02, 0.98, 14))
    for i, p in enumerate(g):
        pos.append(p + (0.045, -0.02, 0))
        col.append((1.0, 0.74, 0.36))
        kind.append("garland")
    a, y = math.atan2(BZ1 - TREE[1], 0.75 - TREE[0]), 0.50
    while y < 2.56:                                         # evenly spaced along the spiral
        r = max(tree_r(y), 0.07)
        pos.append(on_tree(a, y + 0.02 * math.sin(len(pos) * 2.4), 0.03))
        col.append(STRING[len(pos) % len(STRING)])
        kind.append("tree")
        da = 0.164 / math.hypot(r, 0.40 / (2 * math.pi))
        a, y = a + da, y + 0.40 * da / (2 * math.pi)
    return np.array(pos), np.array(col), np.array(kind)


BULB, BCOL, BKIND = string()
NB = len(BULB)
NG = int((BKIND == "garland").sum())
CANDLE = np.array([(0.56, MANT + 0.024 + h + 0.035, z) for z, h in CANDLES])
CAND_AT = [int(np.argmin(np.abs(BULB[:NG, 2] - c[2]))) for c in CANDLE]   # the bulb whose lighting lights each candle
FIRE1, FIRE2 = np.array([0.41, 0.48, FZ - 0.18]), np.array([0.41, 0.40, FZ + 0.20])
PATH = np.vstack([BULB, STAR])             # the spark's road


# ---------------------------------------------------------------- rays
def hit(pr, O, D):
    """distance along each ray O + t D to one primitive (INF where it misses)"""
    kind, a, b = pr[:3]
    if kind == "box":
        inv = 1.0 / D
        t0, t1 = (a - O) * inv, (b - O) * inv
        tn, tf = np.minimum(t0, t1).max(-1), np.maximum(t0, t1).min(-1)
        return np.where((tf >= tn) & (tn > 1e-4), tn, INF)
    if kind == "quad":
        o, u, v = a
        dn = D @ b
        t = ((o - O) @ b) / np.where(np.abs(dn) < 1e-9, 1e-9, dn)
        p = O + t[..., None] * D - o
        s1, s2 = (p @ u) / (u @ u), (p @ v) / (v @ v)
        return np.where((t > 1e-4) & (s1 >= 0) & (s1 <= 1) & (s2 >= 0) & (s2 <= 1), t, INF)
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
    elif kind == "quad":
        return np.tile(b, (len(P), 1))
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


def fix(D):
    return np.where(np.abs(D) < 1e-7, 1e-7, D)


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


# ---------------------------------------------------------------- the frozen picture
def gbuffer(prims):
    """what the camera sees, once: for every pixel a distance, a point, a normal, and which primitive"""
    ys, xs = np.mgrid[0:H, 0:W]
    D = CF + ((xs.ravel() + 0.5 - W / 2) / FOC)[:, None] * CR - ((ys.ravel() + 0.5 - H / 2) / FOC)[:, None] * CU
    D = fix(D / np.linalg.norm(D, axis=1, keepdims=True))
    T, ID = np.full(len(D), INF), np.full(len(D), -1)
    for k, pr in enumerate(prims):
        if pr[5] == "ghost":
            continue
        t = hit(pr, EYE, D)
        ID = np.where(t < T, k, ID)
        T = np.minimum(T, t)
    P = EYE + D * np.minimum(T, 500.0)[:, None]
    N = np.zeros_like(P)
    for k in np.unique(ID[ID >= 0]):
        m = ID == k
        N[m] = normal(prims[k], P[m])
    return D, T, P, N, ID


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


def skylight(P, N, things):
    """the light of the sky through the window: nine lamps spread over the glass, each with its own shadows"""
    e = np.zeros(len(P))
    for S in WINPTS:
        L = S - P
        d = np.linalg.norm(L, axis=1)
        L = L / d[:, None]
        k = np.clip(((N * L).sum(1) + 0.15) / 1.15, 0, 1) * np.clip(L[:, 2], 0, 1) / (0.5 + d * d)
        m = k > 1e-4
        k[m] *= ~shadowed(P[m] + N[m] * 4e-3, L[m], d[m] - 0.05, things)
        e += k / len(WINPTS)
    return e


def mirror(P, D, things):
    """the window, seen in the varnish of the floor: which bits of floor show the sky"""
    Rd = fix(D * (1, -1, 1))
    s = (RZ + 0.06 - P[:, 2]) / Rd[:, 2]
    gx, gy = P[:, 0] + Rd[:, 0] * s, P[:, 1] + Rd[:, 1] * s
    m = (Rd[:, 2] > 0) & (P[:, 1] < 0.02) & (gx > WX0) & (gx < WX1) & (gy > WY0) & (gy < WY1)
    e = np.zeros(len(P))
    i = np.flatnonzero(m)
    e[i] = ~shadowed(P[i] + (0, 4e-3, 0), Rd[i], s[i] + 0.05, things)
    return e


def occlusion(P, N, things, rng, n=16, reach=0.55):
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


BAKEV = 5


def bake():
    prims = build()
    key = hashlib.md5(pickle.dumps((BAKEV, [(p[0], p[1], p[2], p[5]) for p in prims], EYE, LOOK, FOV, W, H, BULB, WINPTS, SIDE))).hexdigest()[:12]
    path = os.path.join(tempfile.gettempdir(), f"christmas-morning-{key}.pkl")
    if os.path.exists(path):
        return pickle.load(open(path, "rb")), prims
    rng = np.random.default_rng(3)
    solid = [p for p in prims if p[5] != "lamp"]
    notree = [p for p in solid if p[5] != "tree" and p[4] not in ("bauble", "skirt")]
    inside = [p for p in solid if p[5] != "out"]
    D, T, P, N, ID = gbuffer(prims)
    b = dict(D=D, T=T, P=P, N=N, ID=ID)
    b["fire1"] = pointlight(FIRE1, P, N, solid, soft=0.5)
    b["fire2"] = pointlight(FIRE2, P, N, solid, soft=0.5)
    b["fireb"] = pointlight(np.array([1.25, 0.45, FZ]), P, N, None, wrap=0.6, soft=1.2)
    b["tree"] = (pointlight(np.array([TREE[0], 0.9, TREE[1]]), P, N, notree, wrap=0.3, soft=0.8)
                 + pointlight(np.array([TREE[0], 1.6, TREE[1]]), P, N, notree, wrap=0.3, soft=0.8)) / 2
    b["star"] = pointlight(STAR, P, N, notree, wrap=0.2, soft=0.4)
    b["mant"] = pointlight(np.array([1.0, MANT + 0.12, FZ]), P, N, solid, wrap=0.3, soft=0.6)
    b["side"] = pointlight(SIDE, P, N, solid, wrap=0.25, soft=1.0)
    b["sky"] = skylight(P, N, inside)
    b["wref"] = mirror(P, D, inside)
    b["lamp"] = pointlight(LAMP, P, N, None, wrap=0.4, soft=2.0)
    b["ao"] = occlusion(P, N, solid, rng)
    b["bulbs"] = np.stack([glow(s, P, N) for s in BULB])
    b["cands"] = np.stack([glow(s, P, N, 1.8) for s in CANDLE])
    pickle.dump(b, open(path, "wb"), protocol=4)
    return b, prims


def pick(colours, k):
    """one of a few colours for each value of k in 0..1"""
    return np.array(colours)[np.clip((k * len(colours)).astype(int), 0, len(colours) - 1)]


SPINES = [(0.72, 0.20, 0.16), (0.20, 0.36, 0.62), (0.90, 0.80, 0.52), (0.24, 0.50, 0.30), (0.88, 0.56, 0.18),
          (0.50, 0.26, 0.48), (0.92, 0.90, 0.84), (0.16, 0.22, 0.36)]
STONES = [(0.56, 0.50, 0.44), (0.42, 0.38, 0.35), (0.64, 0.55, 0.44), (0.36, 0.34, 0.34), (0.58, 0.46, 0.37), (0.48, 0.46, 0.45)]
HOUSES = [(-15.6, 5.0, 2.6, 2.0, (0.20, 0.17, 0.16)), (-9.9, 5.4, 2.9, 2.1, (0.30, 0.13, 0.10)),
          (-4.1, 4.8, 2.6, 2.3, (0.32, 0.28, 0.22)), (1.6, 5.2, 2.8, 2.0, (0.20, 0.17, 0.16))]


def paint(P, N, A, TAG):
    """procedural textures: stone, planks, the rug, knitting, wrapping paper, book spines, the houses outside.
    Returns each pixel's colour, and the light it gives off by itself"""
    A = A.copy()
    EM = np.zeros_like(A)
    EM2 = np.zeros_like(A)                                            # the same, in daylight
    x, y, z = P.T
    cell = hash01(np.floor(x * 14) + np.floor(y * 14) * 7 + np.floor(z * 14) * 3)     # a speckle, 7 cm grain
    fine = hash01(np.floor(x * 40) + np.floor(y * 40) * 7 + np.floor(z * 40) * 3)     # and a finer one
    along = np.where(np.abs(N[:, 0]) > 0.5, z, x)                                     # the way across a wall

    m = TAG == "floor"                                                # boards running left to right
    b = np.floor(z / 0.14)
    A[m] *= (0.74 + 0.44 * hash01(b) - 0.28 * (np.abs(z / 0.14 - b - 0.5) > 0.43)
             - 0.2 * (np.abs(frac(x / 1.9 + hash01(b + 9)) - 0.5) > 0.49))[m, None]
    m = TAG == "wall"                                                 # wainscot below, striped paper above
    low = m & (y < 0.90)
    A[low] = np.array(WOOD) * (0.80 + 0.25 * hash01(np.floor(along / 0.40)) - 0.35 * (frac(along / 0.40) < 0.06))[low, None]
    A[m & (y > 0.84) & (y < 0.90)] = np.array(WOOD) * 0.6
    A[m & (y < 0.10)] = np.array(WOOD) * 0.6
    up = m & (y >= 0.90)
    A[up] *= (0.90 + 0.10 * (frac(along / 0.22) < 0.5))[up, None]
    m = TAG == "ceil"
    A[m] *= (0.85 + 0.2 * hash01(np.floor(x / 0.3)))[m, None]
    m = (TAG == "stone") | (TAG == "hearth")                          # courses of rough stone
    v = np.where(np.abs(N[:, 1]) > 0.5, x, y)
    row = np.floor(v / 0.17)
    u = along / 0.30 + hash01(row) * 0.9
    st = pick(STONES, hash01(np.floor(u) * 3.1 + row * 7.7)) * (0.82 + 0.3 * cell)[:, None]
    st[(frac(u) < 0.07) | (frac(v / 0.17) < 0.10)] = (0.16, 0.14, 0.13)
    A[m] = st[m]
    A[m & (x < BX - 0.01) & (z > FZ0 - 0.01) & (z < FZ1 + 0.01) & (y < FTOP + 0.01)] *= 0.3      # soot inside
    m = TAG == "mantel"
    A[m] *= (0.8 + 0.4 * hash01(np.floor(y / 0.025) + np.floor(z / 0.6)))[m, None]
    m = TAG == "sockstripe"
    A[m & (frac(y / 0.09) < 0.5)] = RED
    m = (TAG == "garland") | (TAG == "wreath") | (TAG == "fir") | (TAG == "pine")
    A[m] *= (0.55 + 0.95 * fine)[m, None]
    A[((TAG == "garland") | (TAG == "wreath")) & (cell > 0.90)] = (0.85, 0.10, 0.08)  # berries
    m = TAG == "fir"                                                  # lighter at the tips of each tier
    for yb, rb, ya in TIERS:
        tip = m & (y > yb) & (y < yb + 0.10) & (np.hypot(x - TREE[0], z - TREE[1]) > rb * 0.80)
        A[tip] *= 1.5
    m = TAG == "pine"
    A[m & (hash01(np.floor(x * 5) + np.floor(y * 9) * 7 + np.floor(z * 5) * 3) > 0.42)] = (0.80, 0.86, 0.98)    # snow on the boughs
    m = TAG == "skirt"
    A[m & (np.hypot(x - TREE[0], z - TREE[1]) > 0.76)] = WHITE
    m = TAG == "bauble"                                               # a small shine
    hl = np.clip(N @ (np.array([-0.2, 0.75, -0.6]) / 0.98), 0, 1) ** 12
    A[m] = A[m] * (0.75 + 0.35 * N[m, 1:2]) + hl[m, None] * 0.9
    m = TAG == "giftdots"
    q = np.where(np.abs(N[:, 1]) > 0.5, z, y)
    A[m & (np.hypot(frac(along / 0.09) - 0.5, frac(q / 0.09) - 0.5) < 0.24)] = (0.96, 0.90, 0.80)
    m = TAG == "giftstripe"
    A[m & (frac((along + q) / 0.10) < 0.4)] *= 0.55
    m = TAG == "rug"                                                  # red field, cream border, a diamond in the middle
    a, bb = (x - RUG[0]) / RUG[2], (z - RUG[1]) / RUG[3]
    edge = np.maximum(np.abs(a), np.abs(bb))
    A[m & (np.hypot(frac(a * 3.5) - 0.5, frac(bb * 3.5) - 0.5) < 0.16)] = (0.80, 0.55, 0.20)
    A[m & (np.abs(a) + np.abs(bb) < 0.50)] = (0.90, 0.82, 0.62)
    A[m & (np.abs(a) + np.abs(bb) < 0.40)] = (0.10, 0.28, 0.20)
    A[m & (np.abs(a) + np.abs(bb) < 0.16)] = (0.80, 0.55, 0.20)
    A[m & (edge > 0.76)] = (0.90, 0.82, 0.62)
    A[m & (edge > 0.81) & (edge < 0.88) & (frac((a + bb) * 6) < 0.5)] = (0.10, 0.28, 0.20)
    A[m & (edge > 0.94)] = (0.40, 0.07, 0.07)
    A[m] *= (0.88 + 0.2 * cell)[m, None]
    m = TAG == "velvet"
    A[m] *= (0.86 + 0.22 * cell)[m, None]
    for tag, across, down in (("knit", z, np.where(np.abs(N[:, 1]) > 0.7, x, y)), ("knitf", x, y)):    # cable knit
        m = TAG == tag
        c = frac(across / 0.075)
        rope = np.where(frac(down / 0.06 + np.abs(c - 0.33) * 1.7) < 0.55, 1.08, 0.74)                # the twist of each cable
        A[m] *= np.where(c < 0.66, rope, 0.52 + 0.12 * (frac(down / 0.03) < 0.5))[m, None]
    m = TAG == "fringe"                                               # tassels, and the dark between them
    A[m] *= np.where(frac(np.where(np.abs(N[:, 0]) > np.abs(N[:, 2]), z, x) / 0.034) < 0.55, 1.0, 0.16)[m, None]
    m = TAG == "tabletop"
    A[m] *= (0.85 + 0.25 * hash01(np.floor(z / 0.05)))[m, None]
    m = TAG == "doily"                                                # lace: holes round the edge
    A[m & (np.hypot(x - TABLE[0], z - TABLE[1]) > 0.17) & (frac(np.arctan2(z - TABLE[1], x - TABLE[0]) * 14 / math.pi) < 0.4)] *= 0.55
    m = TAG == "mug"
    A[m & (np.abs(y - MUG[1] - 0.095) < 0.024)] = WHITE
    m = TAG == "mugin"                                                # the empty mug: a ring of cocoa left at the bottom
    r = np.hypot(x - MUG[0], z - MUG[2])
    A[m & (r < 0.050)] = (0.34, 0.19, 0.10)
    A[m & (r < 0.026)] = (0.80, 0.74, 0.66)
    m = TAG == "cookie"                                               # a bite out of it, and chocolate chips
    A[m & (fine > 0.72)] = (0.25, 0.13, 0.07)
    A[m & (np.hypot(x - TABLE[0] - 0.07 - 0.085, z - TABLE[1] - 0.10 - 0.05) < 0.040)] = WHITE
    m = TAG == "ash"
    A[m] *= (0.65 + 0.6 * fine)[m, None]
    m = TAG == "log"                                                  # burnt through, white at the edges
    A[m & (fine > 0.62)] = (0.40, 0.38, 0.37)
    m = TAG == "cane"
    A[m & (frac((y + z) / 0.05) < 0.5)] = RED
    # what was in the presents
    m = TAG == "cab"
    if m.any():
        h = (y - TOY["train"][1]) / BIG["train"]
        A[m & (h > 0.13) & (h < 0.19) & (np.abs(N[:, 1]) < 0.5)] = (0.98, 0.90, 0.62)
    m = TAG == "wheel"                                                # black wheels, yellow hubs
    if m.any():
        c, k = TOY["train"], BIG["train"]
        r = np.hypot(np.min([np.abs(x - c[0] - a * k) for a in AXLES], 0), y - c[1] - 0.040 * k)
        A[m & (np.abs(N[:, 2]) > 0.5) & (r < 0.019 * k)] = TRAINY
    m = TAG == "wagon"
    A[m & (frac(x / 0.08) < 0.25)] *= 0.7
    m = TAG == "book"
    if m.any():
        c, k = TOY["book"], BIG["book"]
        ax, ay = np.abs(x - c[0]) / k, (y - c[1]) / k - 0.15
        A[m & ((N[:, 0] > 0.5) | (N[:, 1] > 0.5))] = (0.93, 0.89, 0.76)             # pages
        front = m & (N[:, 2] < -0.5)
        A[front & (ax < 0.10) & (np.abs(ay) < 0.135) & ((ax > 0.078) | (np.abs(ay) > 0.113))] = GOLD     # a gold frame,
        A[front & (ax + np.abs(ay - 0.035) < 0.052)] = GOLD                                             # a star,
        A[front & (ax < 0.055) & (np.abs(ay + 0.06) < 0.011)] = GOLD                                    # a title
    for tag, across, off in (("scarf", x, TOY["scarf"][0]), ("scarft", z, TOY["scarf"][2]), ("scarfd", y, 0.0)):   # broad stripes
        m = TAG == tag
        band = frac((across - off) / (0.085 * BIG["scarf"]) + 0.25)
        A[m] = np.where(band < 0.5, 1.0, 0.0)[m, None] * (np.array(SCARF1) - SCARF3) + SCARF3
        A[m & (np.abs(band - 0.75) < 0.07)] = SCARF2                                   # a thin cream line in the red
        A[m] *= (0.84 + 0.16 * (frac((x + y + z - across) / 0.02) < 0.5))[m, None]     # the rib of the knitting
    m = TAG == "globe"
    if m.any():
        k = BIG["globe"]
        c = TOY["globe"] + np.array((0, 0.175, 0)) * k
        a, b = (P - c) @ CR / k, (y - c[1]) / k
        A[m & (fine > 0.90)] = (1.0, 1.0, 1.0)                                         # flakes in the water
        A[m & (np.abs(a) < 0.014) & (b < -0.02) & (b > -0.06)] = (0.35, 0.20, 0.10)   # a little fir on a hill of snow
        A[m & (b > -0.035) & (b < 0.062) & (np.abs(a) < 0.062 * (0.062 - b) / 0.097)] = (0.06, 0.42, 0.18)
        A[m & (b < -0.048 + 0.012 * np.cos(a * 40))] = (1.0, 1.0, 1.0)
        A[m & (np.hypot(a + 0.048, b - 0.055) < 0.02)] = (1.6, 1.6, 1.6)             # the shine of the glass
    m = TAG == "globebase"
    A[m & (np.abs(y - TOY["globe"][1] - 0.035 * BIG["globe"]) < 0.014)] = GOLD
    m = TAG == "books"
    k = np.floor(x / 0.05)
    shelf = np.floor((y - 0.08) / 0.52)
    row = (y - 0.08 - shelf * 0.52) / 0.44
    A[m] = (pick(SPINES, hash01(k * 1.7 + shelf * 31)) * (0.85 + 0.15 * (frac(row * 3.0) > 0.15))[:, None])[m]
    A[m & ((row > 0.62 + 0.36 * hash01(k + shelf * 17)) | (frac(x / 0.05) < 0.12))] = (0.07, 0.045, 0.03)
    m = TAG == "curtain"
    A[m] *= (0.72 + 0.4 * np.abs(np.sin(x * 34)))[m, None]
    for tag, zc in (("photo1", 2.47), ("photo2", 3.33)):
        m = TAG == tag
        A[m & (np.hypot(z - zc, y - MANT - 0.11) < 0.05)] = (0.90, 0.72, 0.58)
        A[m & ((np.abs(z - zc) > 0.085) | (y < MANT + 0.03) | (frac((y - MANT) / 0.24 + 0.02) > 0.93))] = (0.25, 0.15, 0.08)
    m = TAG == "poinsettia"
    A[m] *= (0.7 + 0.5 * cell)[m, None]
    # outside
    m = TAG == "snow"
    road = m & (z > RZ + 14.6) & (z < RZ + 19.0)
    A[road] = (0.70, 0.73, 0.82)
    A[road & (np.abs(np.abs(z - RZ - 16.8) - 0.9) < 0.22)] = (0.50, 0.52, 0.60)       # tyre tracks
    A[m] *= (0.9 + 0.2 * hash01(np.floor(x * 2.1) + np.floor(z * 1.3) * 5))[m, None]
    m = TAG == "lowwall"
    A[m] *= (0.7 + 0.6 * cell)[m, None]
    m = TAG == "lampglass"
    EM[m], EM2[m] = (2.6, 1.9, 0.9), (0.55, 0.55, 0.50)
    m = TAG == "backdrop"                                             # a painted flat: sky, a wooded hill, houses
    if m.any():
        A[m], EM[m], EM2[m] = 0, backdrop(x[m], y[m], 0.0), backdrop(x[m], y[m], 1.0)
    return A, EM, EM2


DAYWALL = [(0.50, 0.22, 0.16), (0.74, 0.60, 0.40), (0.36, 0.46, 0.58), (0.58, 0.30, 0.20)]


def backdrop(xb, yb, d):
    """the far side of the street as a painted flat: at dawn (d 0), or with the sun on it (d 1)"""
    L = lambda a, b: np.array(a, float) * (1 - d) + np.array(b, float) * d
    k = np.clip(1 - (yb - 1.5) / 5.5, 0, 1)[:, None] ** 1.6
    c = L((0.07, 0.11, 0.27), (0.30, 0.54, 0.90)) * (1 - k) + L((0.66, 0.44, 0.46), (1.0, 0.88, 0.64)) * k
    ridge = 4.1 + 0.5 * np.sin(xb * 0.23 + 1.0) + 0.25 * np.sin(xb * 0.71)
    tree_ = ridge + 1.1 * (1 - 2 * np.abs(frac(xb / 0.9 + 0.3 * hash01(np.floor(xb / 0.9))) - 0.5)) * (0.4 + hash01(np.floor(xb / 0.9) + 7))
    c[yb < tree_] = L((0.05, 0.08, 0.14), (0.10, 0.22, 0.22))
    c[(yb < tree_) & (yb > tree_ - 0.28)] = L((0.30, 0.36, 0.56), (1.0, 0.93, 0.82))
    c[yb < ridge - 0.45] = L((0.24, 0.30, 0.50), (0.66, 0.74, 0.92))
    e = np.zeros_like(c)
    snowc = L((0.40, 0.47, 0.68), (1.0, 0.96, 0.90))
    for i, (xc, w, hw, hr, col) in enumerate(HOUSES):
        wallc = L(np.array(col) * 0.8 + (0.02, 0.04, 0.10), DAYWALL[i])
        dx = xb - xc
        half = w / 2 + 0.35 - (yb - hw) * (w / 2 - 0.4) / hr
        ch = (np.abs(dx - w * 0.22) < 0.24) & (yb > hw) & (yb < hw + hr + 0.55)
        c[ch], e[ch] = wallc * 0.7, 0
        c[ch & (yb > hw + hr + 0.40)] = snowc
        roof = (yb >= hw) & (yb < hw + hr) & (np.abs(dx) < half)
        c[roof], e[roof] = snowc * (0.80 + 0.22 * (yb[roof, None] - hw) / hr), 0
        wall = (np.abs(dx) < w / 2) & (yb < hw)
        c[wall], e[wall] = wallc, 0
        c[wall & (yb > hw - 0.14)] = wallc * 0.5
        for j, wx in enumerate((-w * 0.29, 0.0, w * 0.29)):
            lit = hash01(np.array(i * 3.7 + j * 1.3)) > 0.30
            door = j == 1 and i % 2 == 0
            win = wall & (np.abs(dx - wx) < (0.36 if door else 0.44)) & (yb > (-0.15 if door else 0.95)) & (yb < 1.95)
            if door:
                c[win] = L((0.10, 0.05, 0.04), (0.42, 0.10, 0.08))
                continue
            c[win] = L((0.03, 0.035, 0.05), (0.20, 0.28, 0.38))
            bars = (np.abs(dx - wx) < 0.05) | (np.abs(yb - 1.45) < 0.05)
            c[win & bars] = L((0.03, 0.035, 0.05), (0.90, 0.88, 0.84))
            if lit:
                e[win & ~bars] = np.array([1.0, 0.66, 0.26]) * (1.0 - 0.75 * d)
            c[wall & (np.abs(dx - wx) < 0.52) & (yb > 0.82) & (yb < 0.95) & (not door)] = snowc
    c[yb < 0.05] = L((0.20, 0.25, 0.42), (0.86, 0.88, 0.96))
    return c * (0.85 - 0.03 * d) + e


# ---------------------------------------------------------------- one pose of the room, ready to light
class Room:
    def __init__(self):
        b, prims = bake()
        self.__dict__.update(b)
        ID = self.ID
        self.TAG = np.array([p[4] for p in prims] + [""], dtype=object)[ID]
        self.GRP = np.array([p[5] for p in prims] + ["void"], dtype=object)[ID]
        A = np.array([p[3] for p in prims] + [np.zeros(3)])[ID]
        self.ALB, self.EM, self.EM2 = paint(self.P, self.N, A, self.TAG)
        self.INSIDE = [p for p in prims if p[5] not in ("out", "lamp")]
        self.OUTSIDE = [p for p in prims if p[5] == "out" and p[4] != "backdrop"]
        P, D, T, TAG = self.P, self.D, self.T, self.TAG
        self.OUT = (self.GRP == "out") | (TAG == "lampglass")
        self.INS = ~self.OUT & (T < INF)
        s = (RZ + 0.06 - EYE[2]) / D[:, 2]
        self.GU, self.GV = EYE[0] + D[:, 0] * s, EYE[1] + D[:, 1] * s          # where each ray crosses the glass
        self.GLASS = (self.OUT | (T >= INF)) & (D[:, 2] > 0) & (self.GU > WX0) & (self.GU < WX1) & (self.GV > WY0) & (self.GV < WY1)
        pw, ph = (WX1 - WX0) / PANES[0], (WY1 - WY0) / PANES[1]
        lu, lv = frac((self.GU - WX0) / pw), frac((self.GV - WY0) / ph) * ph - BAR / 2
        drift = 0.05 + 0.24 * (2 * np.abs(lu - 0.5)) ** 3 + 0.02 * np.sin(self.GU * 50)
        self.FROST = np.flatnonzero(self.GLASS & (lv < drift))                  # snow in the corners of each pane
        self.FIRE = np.flatnonzero(TAG == "fire")
        self.LOG = np.flatnonzero(TAG == "log")
        self.ASH = np.flatnonzero(TAG == "ash")
        self.SNOW = np.flatnonzero(((TAG == "snow") | (TAG == "snowcap")) & (self.N[:, 1] > 0.3))
        self.FLOOR = TAG == "floor"
        self.SHEEN = sheen(self)
        b = np.floor(P[:, 2] / 0.14)                                           # and the window, in the same varnish
        self.WREF = self.wref * (0.45 + 0.9 * hash01(b + 3)) * (np.abs(P[:, 2] / 0.14 - b - 0.5) < 0.42) \
            * (0.6 + 0.6 * vnoise(P[:, 0] * 7.0, P[:, 2] * 40.0)) * np.clip(-D[:, 1] * 0 + 1.2 + 3.0 * D[:, 1], 0.15, 1)


def sheen(R):
    """the varnish on the boards: how much of the fire each bit of floor throws at the camera"""
    L = FIRE1 - R.P
    d2 = (L * L).sum(1)
    Hf = L / np.sqrt(d2)[:, None] - R.D
    Hf /= np.linalg.norm(Hf, axis=1, keepdims=True)
    b = np.floor(R.P[:, 2] / 0.14)
    gloss = (0.45 + 0.9 * hash01(b + 3)) * (np.abs(R.P[:, 2] / 0.14 - b - 0.5) < 0.42)       # every board its own shine
    wave = 0.75 + 0.5 * vnoise(R.P[:, 0] * 7.0, R.P[:, 2] * 40.0)
    return np.where(R.FLOOR & (R.fire1 > 1e-5), np.clip(Hf[:, 1], 0, 1) ** 14 * gloss * wave / (0.6 + 0.10 * d2), 0)


THE = []


def room():
    if not THE:
        THE.append(Room())
    return THE[0]


# ---------------------------------------------------------------- the morning, hung on the tune
LOOP = music.LOOP
T_WAKE, T_BATS, T_HOP, T_GIFTS = music.T_WAKE, music.T_BATS, music.T_HOP, music.T_GIFTS
T_FINALE, T_STAR, T_LAST = music.T_FINALE, music.T_STAR, music.T_LAST
T_JUMP = T_BATS[3] + 0.30                  # the cat leaves the rug, and lands on the armchair on the chorus's pickup
T_DIM, T_MELT = music.LAST[-2][0], T_LAST + 0.9      # the day starts to go back; the room melts back into dawn
OPEN = 3 * music.BEAT                      # a present takes one bar to open
NOTE_T = np.array([n[0] for n in music.MELODY])
PITCH = sorted({music.hz(n[2]) for n in music.MELODY})
NOTE_G = np.array([PITCH.index(music.hz(n[2])) % 4 for n in music.MELODY])     # which bulbs answer which note
AZ, EL = (-0.50, 0.03), (24.0, 34.0)       # where the sun is before the first note, and after the last of the intro
PLAY_AT, SIT_AT, SEAT = np.array([2.40, 1.75]), np.array([2.90, 3.04]), 0.495      # where the cat plays; where it sits to watch
RIBBON_AT = PLAY_AT + CATN[::2] * 0.40     # the ribbon: on the rug in front of it
RIBBON_TO = PLAY_AT + CATU[::2] * 0.50 + CATN[::2] * 0.10                          # ... and where it ends up


def smooth(a, b, x):
    x = np.clip((x - a) / (b - a), 0, 1)
    return x * x * (3 - 2 * x)


def mix(a, b, k):
    return np.asarray(a, float) * (1 - k) + np.asarray(b, float) * k


def keys(t, ks):
    """a value that eases from one key to the next: ks is (time, value) pairs"""
    for (t0, a), (t1, b) in zip(ks, ks[1:]):
        if t < t1:
            return mix(a, b, smooth(t0, t1, t))
    return np.asarray(ks[-1][1], float)


def aim(to):
    """how far the cat has to turn on the spot to face the way to (x, z)"""
    return math.atan2(-(to[0] * CATU[0] + to[1] * CATU[2]), to[0] * CATN[0] + to[1] * CATN[2])


TURN_HOP, TURN_WATCH = aim(SIT_AT - PLAY_AT), 0.40 * aim(np.array([1.6, 2.5]) - SIT_AT)


def sun_dir(az, el):
    """the way to the sun: az 0 is straight out of the window, positive to the right of it; el its height"""
    return np.array([math.cos(el) * math.sin(az), math.sin(el), math.cos(el) * math.cos(az)])


def run(notes, t):
    """a runner that dashes forward on every note and waits for the next: how far it has got, 0..1. A beat of
    music is always the same stretch of road. notes: (seconds, beats long, ...); the last one only ends the road"""
    at = np.array([n[0] for n in notes])
    done = np.concatenate([[0], np.cumsum([n[1] for n in notes[:-1]])])
    t = np.asarray(t, float)
    k = np.clip(np.searchsorted(at, t, "right") - 1, 0, len(notes) - 2)
    x = np.clip((t - at[k]) / (0.6 * (at[k + 1] - at[k])), 0, 1) * (t >= at[0])
    return (done[k] + (done[k + 1] - done[k]) * (1 - (1 - x) ** 2)) / done[-1]


SUNRUN = music.INTRO + [(T_WAKE, 1)]                        # the sunbeam: a step across the floor on every note of the intro
CLOCK = np.arange(0, LOOP, 1 / 480)
T_ON = CLOCK[np.searchsorted(run(music.FINALE, CLOCK) * NB, np.arange(NB) + 0.5)]      # when each bulb comes on,
T_OFF = CLOCK[np.searchsorted(run([(T_DIM, 1), (T_LAST, 1), (T_LAST + 1.0, 0)], CLOCK) * NB, np.arange(NB) + 0.5)]   # and goes out
T_STAROFF = T_LAST + 0.65


def hop(a, b, k, h):
    """from a to b through the air, k in 0..1, h metres high on the way"""
    return mix(a, b, k) + np.array([0, 4 * h * k * (1 - k), 0])


def play(t):
    """the ribbon's morning: lying on the rug; scooped up by the first swipe, kept in the air by the next two,
    sent flying by the fourth; then it lies where it fell. Returns where it is, and how far it has turned"""
    b1, b2, b3, b4 = T_BATS
    p = lambda at, y: np.array([at[0], y, at[1]])
    U, F = CATU[::2] * CK, CATN[::2] * CK
    r0, r1 = p(RIBBON_AT, 0.012), p(RIBBON_TO, 0.012)
    h2, h3, h4 = p(PLAY_AT + F * 0.33 + U * 0.05, 0.60), p(PLAY_AT + F * 0.33 - U * 0.05, 0.62), p(PLAY_AT + F * 0.33, 0.60)
    spin = 9.0 * float(np.clip(t - b1, 0, b4 + 0.75 - b1))
    if t < b1:
        return r0, 0.0
    for t0, t1, a, b, h in ((b1, b2, r0, h2, 0.20), (b2, b3, h2, h3, 0.20), (b3, b4, h3, h4, 0.20), (b4, b4 + 0.55, h4, r1, 0.30),
                            (b4 + 0.55, b4 + 0.75, r1, r1 + (U[0] * 0.08, 0, U[1] * 0.08), 0.06)):
        if t < t1:
            return hop(a, b, (t - t0) / (t1 - t0), h), spin
    return r1 + (U[0] * 0.08, 0, U[1] * 0.08), spin


REST = np.zeros(3)


def pose(t, asleep=False):
    """the cat's morning. Asleep and breathing until the sun has crossed the floor; then it sits up, looks at the
    ribbon, scoops it up and bats it, a paw to a beat; turns, jumps onto the armchair and watches the presents,
    an ear flicking at every bow that pops. Each paw has its own keys: up before the beat, down on it"""
    a = (t / (LOOP / 8)) % 1.0
    breath = -math.cos(math.pi * a / 0.42) if a < 0.42 else math.cos(math.pi * (a - 0.42) / 0.58)
    if asleep:
        return dict(shape=CURL, at=np.array(CAT[::2]), y=CAT[1], turn=0.0, breath=breath, ear=0.0, eyes=0.0, wag=0.0,
                    paws=np.zeros((2, 3)), nod=REST)
    b1, b2, b3, b4 = T_BATS
    wake = float(smooth(T_WAKE + 0.15, T_WAKE + 1.20, t))
    rear = float(keys(t, [(b1 - 0.02, 0), (b1 + 0.26, 1), (b4 + 0.08, 1), (T_JUMP - 0.02, 0.15)]))
    leap = float(keys(t, [(T_JUMP - 0.10, 0), (T_JUMP + 0.08, 1), (T_HOP - 0.10, 1), (T_HOP + 0.10, 0)]))
    air = float(np.clip((t - T_JUMP) / (T_HOP - T_JUMP), 0, 1))
    shape = blend(blend(blend(blend(CURL, SIT, wake), REAR, rear), LEAP, leap), PERCH, float(t > T_HOP - 0.1) * (1 - leap))
    at = mix(mix(CAT[::2], PLAY_AT, wake), SIT_AT, air)
    y = CAT[1] + (SEAT - CAT[1]) * air + 0.42 * 4 * air * (1 - air) - 0.035 * math.exp(-((t - T_HOP - 0.07) / 0.07) ** 2)
    turn = float(keys(t, [(b4 + 0.05, 0), (T_JUMP, TURN_HOP), (T_HOP + 0.03, TURN_HOP), (T_HOP + 0.36, TURN_WATCH)]))
    up, dn = (0.0, 0.15, -0.04), (0.09, -0.03, 0.08)         # a paw drawn back, and where it meets the ribbon (inwards)
    left = keys(t, [(b2 - 0.20, REST), (b2 - 0.08, up), (b2, dn), (b2 + 0.16, REST),
                    (b4 - 0.20, REST), (b4 - 0.08, up), (b4, dn), (b4 + 0.18, REST)])
    right = keys(t, [(b1 - 0.42, REST), (b1 - 0.16, (0, 0.17, 0.05)), (b1, (-0.03, 0.025, 0.16)), (b1 + 0.16, (0, 0.05, 0)),
                     (b3 - 0.20, REST), (b3 - 0.08, up), (b3, dn), (b3 + 0.16, REST),
                     (b4 - 0.20, REST), (b4 - 0.08, up), (b4, dn), (b4 + 0.18, REST)]) * (-1, 1, 1)
    nod = keys(t, [(T_WAKE + 1.2, REST), (b1 - 0.35, (0, -0.04, 0.035)), (b1 + 0.25, (0, 0.02, 0)), (b4 + 0.2, REST)])
    ear = sum(math.exp(-((t - a - 0.10) / 0.08) ** 2) for a in [T_WAKE + 0.2] + list(T_GIFTS) + [T_STAR])
    wag = math.sin(math.pi * (t - T_WAKE) / music.BEAT) * float(smooth(T_WAKE + 1.0, T_WAKE + 1.5, t)) * (1 - leap) * (1 - 0.5 * (t > T_HOP))
    return dict(shape=shape, at=at, y=float(y), turn=turn, breath=breath * (1 - 0.7 * wake), ear=ear, wag=wag,
                eyes=float(smooth(T_WAKE + 0.15, T_WAKE + 0.5, t)), paws=np.array([left, right]), nod=nod)


def story(t):
    """film seconds -> what is going on: where the sun is, how much day there is, the cat, the ribbon, the presents,
    the star, the fire"""
    t = t % LOOP
    k = float(run(SUNRUN, t))
    fade = float(1 - smooth(T_DIM, T_LAST + 1.1, t))
    star = float(smooth(T_STAR, T_STAR + 0.2, t) * (1 + 1.2 * math.exp(-max(t - T_STAR, 0) * 1.6)) * (1 - smooth(T_STAROFF, T_STAROFF + 0.5, t)))
    a = t - T_STAR - 0.35                                                      # the fire is relit just after the star
    fire = 0.0 if a < 0 else float(smooth(0, 0.9, a) * (1 + 0.6 * math.exp(-max(a - 0.9, 0) * 0.9)) * (1 - smooth(T_DIM, T_LAST + 0.9, t)))
    at, spin = play(t)
    return dict(t=t, sun=k, az=float(mix(AZ[0], AZ[1], k)), el=math.radians(float(mix(EL[0], EL[1], k))),
                beam=float(smooth(0, 0.16, k)) * fade, day=float(smooth(0, 0.9, k)) * fade, star=star, fire=fire,
                side=float(smooth(T_STAR + 0.4, T_STAR + 1.8, t)) * fade, embers=0.75 + 0.25 * math.sin(t * 2 * math.pi * 4 / LOOP),
                open=[float(np.clip((t - a) / OPEN, 0, 1)) for a in T_GIFTS], cat=pose(t), ribbon=at, spin=spin)


def levels(t):
    """how bright each bulb is: off all morning; on the last phrase they come on along the string, each with a
    flash, on the notes; then a twinkle that answers the tune (every note has its own quarter of the bulbs); and
    out again, along the same road, as the box runs down"""
    i = np.arange(NB)
    since, gone = t - T_ON, t - T_OFF
    on = np.clip(since / 0.05, 0, 1) * (1 + 1.1 * np.exp(-np.maximum(since, 0) / 0.30))
    tw = 0.64 + 0.12 * np.sin(t * (1.3 + 2.0 * hash01(i * 1.0)) + i * 2.1)
    k = int(np.searchsorted(NOTE_T, t, "right")) - 1
    if k >= 0 and t > T_STAR:
        tw += np.where(i % 4 == NOTE_G[k], 0.9, -0.18) * math.exp(-(t - NOTE_T[k]) / 0.30)
    off = np.where(gone < 0, 1.0, np.where(gone < 0.05, 0.12, 0.9 * np.exp(-np.maximum(gone - 0.05, 0) / 0.09)))
    return on * tw * off


def splat(img, px, py, col, core=1.0, halo=0.3, ok=None):
    """draw small lights: a bright pixel and a little cross of glow around it"""
    px, py = np.round(px).astype(int), np.round(py).astype(int)
    for dx, dy, w in ((0, 0, core), (1, 0, halo), (-1, 0, halo), (0, 1, halo), (0, -1, halo)):
        x, y = px + dx, py + dy
        k = (x >= 0) & (x < W) & (y >= 0) & (y < H)
        if ok is not None:
            k &= ok
        np.add.at(img, y[k] * W + x[k], col[k] * w)


def flames(R, t, img, fire, emb):
    """the hearth: at dawn only embers in what is left of the logs and in the ash; in the finale, flames again"""
    i = R.FIRE
    u, v = (R.P[i, 2] - FZ) / 0.60, R.P[i, 1] / FTOP
    n = 0.6 * vnoise(u * 3.0 + 5, v * 3.2 - t * 2.8) + 0.4 * vnoise(u * 7.0 + 9, v * 6.5 - t * 4.6)
    tong = 0.5 + 0.5 * np.sin(u * 8.5 + 4 * vnoise(u * 2.0, t * 1.4) + t * 5.0)
    top = 0.12 + fire * (0.46 + 0.30 * tong) * (1 - 0.7 * u * u)
    heat = np.clip(2.0 * (top - v) + 1.1 * (n - 0.5), 0, 1) * min(fire, 1.0) ** 0.5
    stops = np.array([(0.03, 0.01, 0.0), (0.75, 0.09, 0.0), (1.0, 0.40, 0.04), (1.0, 0.74, 0.22), (1.0, 0.95, 0.70)])
    k = heat * 4
    j = np.clip(k.astype(int), 0, 3)
    c = stops[j] * (1 - (k - j))[:, None] + stops[j + 1] * (k - j)[:, None]
    img[i] = img[i] * 0.5 + c * (0.4 + 2.6 * heat)[:, None] * min(fire * 8, 1.0) + np.array([0.10, 0.03, 0.01]) * fire
    img[i] += (np.clip(0.30 - v, 0, 1) * (1 - u * u).clip(0))[:, None] * np.array([1.0, 0.22, 0.03]) * 1.1 * emb * (1 - min(fire, 1))
    for i, sc, k in ((R.LOG, 14, 0.42), (R.ASH, 22, 0.50)):
        em = np.clip(vnoise(R.P[i, 2] * sc, R.P[i, 1] * sc + R.P[i, 0] * sc + t * 0.6) - k, 0, 1) * (R.N[i, 1] < 0.8)
        img[i] += em[:, None] * np.array([2.6, 0.55, 0.06]) * (min(fire, 1.2) + 2.2 * emb)
    if fire > 0:
        rng = np.random.default_rng(31)                                # sparks going up the chimney
        n = 14
        age = (t * 0.9 + rng.random(n)) % 1.0
        p = np.stack([np.full(n, 0.30), 0.30 + 0.65 * age, FZ + 0.30 * (rng.random(n) - 0.5) + 0.05 * np.sin(age * 9 + rng.random(n) * 6)], 1)
        px, py, d = project(p)
        splat(img, px, py, (1 - age)[:, None] * np.array([2.0, 0.9, 0.2]) * min(fire, 1.0), 1.0, 0.0)


def star(img, glow, t):
    """the star on top: a five-pointed shape drawn around its place in the picture (dull gold by day, until it
    lights), and a ring of sparks as it does"""
    px, py, d = project(STAR)
    px, py = px[0], py[0]
    ys, xs = np.mgrid[int(py) - 12:int(py) + 13, int(px) - 12:int(px) + 13]
    dx, dy = xs + 0.5 - px, ys + 0.5 - py
    a = np.abs((np.arctan2(dx, -dy) + math.pi / 5) % (2 * math.pi / 5) - math.pi / 5)
    ro, ri = 8.6, 3.5
    edge = ro * ri * math.sin(math.pi / 5) / (ro * np.sin(a) + ri * np.sin(math.pi / 5 - a))
    inside = np.clip(edge - np.hypot(dx, dy) + 0.5, 0, 1)
    i = (ys * W + xs).ravel()
    k = inside.ravel()[:, None]
    gold = np.array([1.0, 0.70, 0.16])
    core = np.clip(1.25 - np.hypot(dx, dy) / ro, 0.25, 1).ravel()[:, None]
    img[i] = img[i] * (1 - k) + k * gold * (0.75 * img[i].mean(1, keepdims=True) * (0.6 + 0.6 * core) + 0.003 + 1.05 * glow * core)
    halo = np.exp(-(dx * dx + dy * dy) / 45.0).ravel()[:, None]
    img[i] += halo * gold * 0.35 * glow
    age = t - T_STAR
    if 0 <= age < 0.8 and glow > 0:
        ang = np.arange(18) * 2 * math.pi / 18 + 0.2
        r = 9 + 34 * (1 - (1 - age / 0.8) ** 2) * (0.7 + 0.3 * hash01(np.arange(18) * 1.0))
        splat(img, px + r * np.cos(ang), py + r * np.sin(ang) + 9 * age * age,
              np.tile(gold * 2.2 * (1 - age / 0.8) ** 1.5, (18, 1)), 1.0, 0.2)


# ---------------------------------------------------------------- the sun
PW, PH = (WX1 - WX0) / PANES[0], (WY1 - WY0) / PANES[1]
JIT = np.array([(0, 0, 0), (1, 0.6, 0), (-1, 0.4, 0), (0.3, -1, 0), (-0.5, -0.7, 0)]) * 0.011


def inbeam(P, S):
    """is a point in the air in the sunbeam? Follow the light back to the window: through the glass, not a bar"""
    k = (RZ + 0.06 - P[:, 2]) / S[2]
    gx, gy = P[:, 0] + S[0] * k, P[:, 1] + S[1] * k
    bar = (np.abs(frac((gx - WX0) / PW + 0.5) - 0.5) * PW < BAR * 0.7) | (np.abs(frac((gy - WY0) / PH + 0.5) - 0.5) * PH < BAR * 0.7)
    return (P[:, 2] < RZ) & (P[:, 1] > 0) & (gx > WX0) & (gx < WX1) & (gy > WY0) & (gy < WY1) & ~bar


def sunlit(P, N, S, things, soft=3):
    """how much sun each point gets: it has to face it, and see it through the window, past the bars and
    whatever stands in the way. A few suns a little apart make the edges of the shadows soft"""
    e = np.clip(N @ S, 0, 1)
    k = (RZ - P[:, 2]) / S[2]
    gx, gy = P[:, 0] + S[0] * k, P[:, 1] + S[1] * k
    m = np.flatnonzero((e > 0.01) & (P[:, 2] < RZ) & (gx > WX0 - 0.03) & (gx < WX1 + 0.03) & (gy > WY0 - 0.03) & (gy < WY1 + 0.03))
    lit = np.zeros(len(P))
    for j in range(soft):
        Sj = S + JIT[j]
        lit[m] += ~shadowed(P[m] + N[m] * 4e-3, np.broadcast_to(Sj / np.linalg.norm(Sj), (len(m), 3)), 12.0, things)
    return e * lit / soft


SUNK = 2.3                                 # how bright the sun is
MEMO = {}


def sunroom(R, S, live):
    """the sun on the room. What the room itself shadows only changes when the sun moves, so it is kept from one
    frame to the next; what the cat, the ribbon and the presents shadow is worked out every frame"""
    key = S.tobytes()
    if MEMO.get("sun") != key:
        P, N = R.P, R.N
        e = np.clip(N @ S, 0, 1) * R.INS
        k = (RZ - P[:, 2]) / S[2]
        gx, gy = P[:, 0] + S[0] * k, P[:, 1] + S[1] * k
        m = np.flatnonzero((e > 0.01) & (P[:, 2] < RZ) & (gx > WX0 - 0.03) & (gx < WX1 + 0.03) & (gy > WY0 - 0.03) & (gy < WY1 + 0.03))
        O = P[m] + N[m] * 4e-3
        suns = [(S + j) / np.linalg.norm(S + j) for j in JIT[:3]]
        MEMO.update(sun=key, e=e, suns=suns, lit=[(m[i], O[i]) for i in (np.flatnonzero(~shadowed(O, np.broadcast_to(s, O.shape), 12.0, R.INSIDE)) for s in suns)])
    out = np.zeros(W * H)
    for s, (i, O) in zip(MEMO["suns"], MEMO["lit"]):
        out[i] += ~shadowed(O, np.broadcast_to(s, O.shape), 12.0, live)
    return MEMO["e"] * out / 3


def sunout(R, S):
    """the sun on the garden and the street: long shadows of the wall, the pine and the lamp post"""
    key = S.tobytes()
    if MEMO.get("out") != key:
        o = R.OUT
        MEMO.update(out=key, so=np.clip(R.N[o] @ S, 0, 1) * ~shadowed(R.P[o] + R.N[o] * 4e-3, np.broadcast_to(S, R.P[o].shape), 60.0, R.OUTSIDE))
    return MEMO["so"]


def shaft(R, S, n=16):
    """the beam in the air: how many metres of sunlit dust each pixel looks through"""
    far = np.minimum(R.T, 9.0)
    acc = np.zeros(len(far))
    jit = hash01(np.arange(len(far)) * 0.7131)
    for i in range(n):
        acc += inbeam(EYE + R.D * (far * (i + jit) / n)[:, None], S) * far / n
    return acc


def motes(img, R, t, S, col):
    """dust: specks drifting anywhere in the room, seen only where they cross the beam"""
    rng = np.random.default_rng(11)
    n = 520
    base = rng.random((n, 3)) * (3.4, 2.3, 4.4) + (0.5, 0.08, 0.4)
    ph, turns = rng.random((n, 3)) * 6.283, rng.integers(1, 4, (n, 3))
    p = base + (0.16, 0.10, 0.16) * np.sin(2 * math.pi * turns * t / LOOP + ph)
    px, py, d = project(p)
    ok = (px >= 0) & (px < W - 1) & (py >= 0) & (py < H - 1)
    i = (py.astype(int) * W + px.astype(int)) * ok
    ok &= inbeam(p, S) & (d < R.T[i])
    tw = 0.35 + 0.65 * np.abs(np.sin(t * (0.8 + 2.0 * rng.random(n)) + ph[:, 0]))
    c = (tw * np.clip(3.0 / d, 0.5, 1.6))[:, None] * col
    splat(img, px, py, c, 1.0, 0.0, ok & (d > 3.2))
    splat(img, px, py, c, 1.0, 0.28, ok & (d <= 3.2))
    return int(ok.sum())


# ---------------------------------------------------------------- what moves: the cat, the ribbon, the presents
def bounds(pr):
    kind, a, b = pr[:3]
    if kind == "box":
        return a, b
    if kind == "ell":
        return a - b, a + b
    if kind == "cyl":
        e = np.full(3, b[0])
        e[a[0]] = b[1]
        return a[1] - e, a[1] + e
    if kind == "cone":
        return a - (b[0], b[1], b[0]), a + (b[0], 0, b[0])
    pts = np.array([a[0], a[0] + a[1], a[0] + a[2], a[0] + a[1] + a[2]])
    return pts.min(0), pts.max(0)


def window(prims, pad=4):
    """the pixels the moving things can be in"""
    mask = np.zeros((H, W), bool)
    for pr in prims:
        lo, hi = bounds(pr)
        px, py, d = project(np.array([[x, y, z] for x in (lo[0], hi[0]) for y in (lo[1], hi[1]) for z in (lo[2], hi[2])]))
        mask[max(int(py.min()) - pad, 0):int(py.max()) + pad + 2, max(int(px.min()) - pad, 0):int(px.max()) + pad + 2] = True
    return np.flatnonzero(mask.ravel())


def contact(R, live):
    """the soft shadows the moving things lay on the room, away from the window"""
    occ = np.ones(W * H)
    lo, hi = np.min([bounds(p)[0] for p in live], 0) - 0.9, np.max([bounds(p)[1] for p in live], 0) + 0.9
    g = np.flatnonzero(R.INS & (R.P[:, 1] < 0.7) & (R.P[:, 0] > lo[0]) & (R.P[:, 0] < hi[0]) & (R.P[:, 2] > lo[2]) & (R.P[:, 2] < hi[2]))
    P = R.P[g] + R.N[g] * 4e-3
    hid = np.zeros(len(g))
    for S in WINPTS[3:6]:
        L = S - P
        d = np.linalg.norm(L, axis=1)
        hid += shadowed(P, L / d[:, None], d, live)
    occ[g] = 1 - 0.62 * hid / 3
    return occ


def wrapping(pr, P):
    """wrapping paper: its pattern on the outside, plain and paler inside, and the ribbon down the middle"""
    (o, u, v), outer, col, more = pr[1], pr[2], pr[3], pr[6]
    wu, wv = np.linalg.norm(u), np.linalg.norm(v)
    lu, lv = ((P - o) @ u) / wu, ((P - o) @ v) / wv
    out = ((EYE - P) @ outer) > 0
    A = np.tile(col, (len(P), 1))
    if more["pat"] == "dots":
        A[np.hypot(frac(lu / 0.09) - 0.5, frac(lv / 0.09) - 0.5) < 0.27] = RED if col.mean() > 0.7 else (0.96, 0.90, 0.80)
    elif more["pat"] == "stripe":
        A[frac((lu + lv) / 0.10) < 0.4] *= 0.55
    A[~out] = mix(col, (0.97, 0.95, 0.90), 0.35)
    rib = np.abs(lu - wu / 2) < 0.030
    if more.get("top"):
        rib |= np.abs(lv - wv / 2) < 0.030
    A[rib] = more["rib"]
    return A, np.where(out[:, None], outer, -outer)


def fur(P, N, TAG, head, org, U, F):
    """the cat's coat: a grey tabby with dark stripes, a white bib, muzzle and paws, pink in the ears and on the nose.
    Also returns each point's place on the face: across, up, and whether it looks at us"""
    A = np.tile(np.array(FUR), (len(P), 1))
    u = (P - org) @ U / CK
    grey, dark = (0.50, 0.44, 0.38), (0.17, 0.14, 0.12)
    m = TAG == "catback"
    A[m] = grey
    A[m & (np.sin(u * 2 * math.pi / 0.115 + 7 * P[:, 1]) > 0.35)] = dark        # stripes across its back
    m = TAG == "catleg"
    A[m] = grey
    A[m & (np.sin(P[:, 1] * 2 * math.pi / 0.085 + u * 30) > 0.45)] = dark       # and round its legs
    m = (TAG == "cattail") | (TAG == "cattip")
    A[m] = grey
    A[m & (np.sin((P[:, 0] - P[:, 2] + P[:, 1]) * 48) > 0.1)] = dark            # rings round its tail
    A[TAG == "cattip"] = dark
    v = (P - head) / CK
    a, b, front = v @ U, v[:, 1], v @ F > 0
    m = TAG == "catear"
    A[m] = (0.36, 0.31, 0.27)
    A[m & front & (np.abs(np.abs(a) - 0.092) < 0.024) & (b < 0.175)] = (0.90, 0.56, 0.52)
    m = TAG == "cathead"
    A[m] = grey
    A[m & (frac(np.abs(a) / 0.050 + 0.22) < 0.38) & (b > 0.058)] = dark         # the M every tabby wears
    A[m & (np.abs(a) > 0.105) & (frac(b / 0.045) < 0.4) & (b < 0.03)] = dark    # whisker stripes on its cheeks
    A[m & (np.abs(a) < 0.020 + 0.5 * np.maximum(-b, 0)) & (b < 0.075)] = FUR    # a white blaze, widening down to the muzzle
    m = TAG == "catmuzzle"
    A[m & (np.abs(a) < 0.019) & (b > -0.034)] = (0.95, 0.45, 0.45)              # nose
    return A * 0.95, a, b, front


def draw_live(R, img, prims, w, q, head, lamps, amb, S, sunc, things, others):
    """the things that move are cast again every frame: a window of rays against their primitives, lit by the
    same lamps and the same sun as the room, shadowing themselves and each other"""
    D = R.D[w]
    T, ID = np.full(len(w), INF), np.zeros(len(w), int)
    for k, pr in enumerate(prims):
        tt = hit(pr, EYE, D)
        ID = np.where(tt < T, k, ID)
        T = np.minimum(T, tt)
    m = T < R.T[w]
    w, D, T, ID = w[m], D[m], T[m], ID[m]
    P = EYE + D * T[:, None]
    N, A = np.zeros_like(P), np.zeros_like(P)
    for k in np.unique(ID):
        j = ID == k
        N[j], A[j] = normal(prims[k], P[j]), prims[k][3]
        if prims[k][0] == "quad":
            A[j], N[j] = wrapping(prims[k], P[j])
    TAG = np.array([p[4] for p in prims], dtype=object)[ID]
    A = paint(P, N, A, TAG)[0]
    iscat = np.array([s.startswith("cat") for s in TAG], bool)
    Af, a, b, front = fur(P, N, TAG, head, np.array([q["at"][0], q["y"], q["at"][1]]), *facing(q["turn"]))
    A[iscat] = Af[iscat]
    A[TAG == "curl"] *= (0.75 + 0.5 * np.clip(N[TAG == "curl", 1:2], 0, 1))
    E = np.zeros_like(P)
    for Sx, col, wrap, soft in lamps:
        if np.max(col) > 1e-4:
            E += pointlight(Sx, P, N, prims if wrap < 0.5 else None, wrap, soft)[:, None] * col
    E += (0.5 + 0.5 * N[:, 1:2]) * amb
    sun = sunlit(P, N, S, things, 1)
    # fur lets the sun through: a cat with the sun behind it is not a black shape but glows, most of all at its edges
    inbeam_ = sunlit(P, S[None, :] + N * 0, S, others, 1) * iscat
    soft = 0.58 * np.clip((N @ S + 0.9) / 1.9, 0, 1) + 0.5 * np.clip(1 - np.abs((N * D).sum(1)), 0, 1) ** 3
    E += (sun + soft * inbeam_)[:, None] * sunc
    c = A * E
    hd = (TAG == "cathead") & front
    for sx in (-0.060, 0.060):
        ea, eb = a - sx, b - 0.022
        if q["eyes"] < 0.5:                                                    # asleep: two closed lines
            c[hd & (np.abs(ea) < 0.036) & (np.abs(eb + 0.004 - 6 * ea * ea) < 0.0075)] *= 0.20
        else:                                                                  # awake: green eyes, a slit of pupil
            r = (ea / 0.033) ** 2 + (eb / (0.026 * q["eyes"])) ** 2
            c[hd & (r < 1.35)] *= 0.18
            k = hd & (r < 1)
            c[k] = np.array([0.62, 0.85, 0.22]) * (0.10 + 0.9 * E[k].mean(1, keepdims=True))
            c[k & (np.abs(ea) < 0.011)] *= 0.06
    img[w] = c


INFO = {}
BACK = np.array([0.45, 0.45, -0.77])
WARMW = np.array([1.0, 0.78, 0.50])
FIREC = np.array([1.0, 0.61, 0.31])
SIDEC = np.array([1.0, 0.80, 0.56])
EMBC = np.array([1.0, 0.30, 0.08])
DAWN, DAYSKY = np.array([0.20, 0.34, 0.80]), np.array([0.66, 0.80, 1.0])     # the colour of the window's light
FONT = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf", 9)


def picture(st):
    """the room in one state of the morning (story), as light: 270 x 300 pixels, not yet squeezed into 0..1"""
    t, fire, side, day, beam, emb = st["t"], st["fire"], st["side"], st["day"], st["beam"], st["embers"]
    R = room()
    S = sun_dir(st["az"], st["el"])
    SUNC = mix((1.0, 0.56, 0.24), (1.0, 0.72, 0.42), day) * SUNK * beam        # low and golden
    SKY = mix(DAWN * 4.2, DAYSKY * 7.0, day)                                    # the sky's light through the glass
    AMB = mix(DAWN * 0.085, DAYSKY * 0.26, day) + SUNC * 0.010                  # and what is left of it everywhere
    lv = levels(t)
    cand = np.array([smooth(T_ON[i], T_ON[i] + 0.3, t) * (1 - smooth(T_OFF[i], T_OFF[i] + 0.3, t)) for i in CAND_AT]) \
        * (0.88 + 0.12 * np.sin(t * 9 + np.arange(3) * 2.2))
    gar, tre = lv[:NG].sum() / NG, lv[NG:].sum() / (NB - NG)
    f1 = fire * (0.82 + 0.20 * math.sin(t * 11.3) + 0.10 * math.sin(t * 23.7 + 1))
    f2 = fire * (0.82 + 0.20 * math.sin(t * 8.9 + 2) + 0.10 * math.sin(t * 19.1))
    AO = R.ao[:, None]
    cat_, head = cat(st["cat"])
    wraps = gifts(st["open"])
    rest = ribbon(st["ribbon"], st["spin"]) + wraps
    live = cat_ + rest
    things = R.INSIDE + live
    w = window(live)
    # the sun: its patch on the room, and the warm light the patch throws back up
    sun = sunroom(R, S, live) if beam > 0 else np.zeros(W * H)
    fl = (sun > 0.2) & (R.N[:, 1] > 0.9)
    C, kb = np.array([2.2, 0.3, 2.2]), 0.0
    if fl.sum() > 30:
        C, kb = R.P[fl].mean(0) + (0, 0.30, 0), min(fl.sum() / 3500.0, 1.4)
    BOUNCE = SUNC * np.array([1.0, 0.72, 0.50]) * 0.32 * kb
    # light inside the room, term by term
    E = R.sky[:, None] * SKY + AO * AMB * (0.7 + 0.3 * R.N[:, 1:2])            # the window, and the grey of the room
    E += AO * np.clip(R.N @ BACK, 0, 1)[:, None] * AMB * 0.8                   # off the walls behind the camera
    E += (pointlight(C, R.P, R.N, None, 0.6, 1.5)[:, None] * (0.4 + 0.6 * AO)) * BOUNCE
    E += (R.fire1 + R.fire2)[:, None] * EMBC * 0.16 * emb * (1 - min(fire, 1.0))     # the embers
    E += (R.fire1 * f1 + R.fire2 * f2)[:, None] * FIREC * 1.7                  # the fire, two flickers a little apart
    E += (R.fireb[:, None] * AO) * FIREC * 0.50 * fire                         # and its light off the hearth and walls
    E += AO * FIREC * 0.09 * fire
    E += AO * np.clip(R.N @ BACK, 0, 1)[:, None] * FIREC * 0.32 * fire
    E += R.side[:, None] * SIDEC * 6.0 * side                                  # the reading lamp, from the right
    E += (R.tree[:, None] * (0.5 + 0.5 * AO)) * WARMW * 1.15 * tre             # all the tree's bulbs together
    E += R.mant[:, None] * WARMW * 0.06 * (gar + cand.sum() * 0.3)
    E += R.star[:, None] * np.array([1.0, 0.80, 0.42]) * 0.40 * st["star"]
    E += ((lv[:, None] * BCOL).T @ R.bulbs).T * 0.012                          # every bulb on what is next to it
    E += (cand[:, None] * np.array([1.0, 0.62, 0.25])).T.dot(R.cands).T * 0.016
    room_light = float(np.clip(0.9 * fire + 0.35 * tre + 0.1 * gar, 0, 1.2))
    img = np.zeros((W * H, 3))
    # outside: the sky's blue on the snow, the low sun and its long shadows, the street lamp until it is day
    o = R.OUT
    skyo = mix((0.17, 0.26, 0.56), (0.50, 0.62, 0.92), day)
    img[o] = R.ALB[o] * (skyo * (0.55 + 0.45 * np.clip(R.N[o, 1:2], 0, 1)) * (0.5 + 0.5 * R.ao[o, None]) + sunout(R, S)[:, None] * SUNC * 0.30
                         + R.lamp[o, None] * np.array([1.0, 0.70, 0.34]) * 16.0 * (1 - day)) + mix(R.EM[o], R.EM2[o], day)
    i = R.SNOW                                                                 # the snow glitters where the sun is on it
    gl = (hash01(i * 0.917 + np.floor(t * 5 + hash01(i * 0.31) * 5) * 13.7) > 0.965) * np.clip(R.N[i] @ S, 0, 1) * beam
    img[i] += (gl * (img[i].mean(1) > 0.5))[:, None] * np.array([2.2, 2.0, 1.6])
    i = R.INS
    img[i] = R.ALB[i] * (E[i] * contact(R, cat_ + wraps)[i, None] + sun[i, None] * SUNC)
    img += R.SHEEN[:, None] * FIREC * 4.0 * f1                                 # the fire, shining in the boards
    img += R.WREF[:, None] * mix(DAWN * 0.12, DAYSKY * 0.22, day)              # and the window
    flames(R, t, img, fire, emb)
    draw_live(R, img, live, w, st["cat"], head, [
        (WINPTS[3], SKY / 3, 0.15, 0.5), (WINPTS[4], SKY / 3, 0.15, 0.5), (WINPTS[5], SKY / 3, 0.15, 0.5),
        (C, BOUNCE, 0.6, 1.5), (FIRE1, FIREC * 1.7 * f1 + EMBC * 0.16 * emb * (1 - min(fire, 1.0)), 0.25, 0.5),
        (FIRE2, FIREC * 1.7 * f2, 0.25, 0.5), (SIDE, SIDEC * 6.5 * side, 0.30, 1.0),
        (np.array([1.25, 0.45, FZ]), FIREC * 0.50 * fire, 0.6, 1.2), (np.array([TREE[0], 1.3, TREE[1]]), WARMW * 1.15 * tre, 0.6, 0.8),
        (EYE, FIREC * 0.30 * fire + AMB * 1.4 + BOUNCE * 1.3, 0.9, 1.0)], AMB * 0.9 + FIREC * 0.16 * fire + WARMW * 0.03 * tre, S, SUNC, things, R.INSIDE + rest)
    # the glass: a pale reflection of the room, snow in the corners of the panes
    img[R.GLASS] = img[R.GLASS] * 0.94 + WARMW * 0.010 * room_light
    px, py, d = project(LAMP)
    ys, xs = np.divmod(np.flatnonzero(R.GLASS), W)
    r2 = (xs - px[0]) ** 2 + (ys - py[0]) ** 2
    img[R.GLASS] += (np.exp(-r2 / 14.0) * 0.55 + np.exp(-r2 / 110.0) * 0.10)[:, None] * np.array([1.0, 0.70, 0.34]) * (1 - day)
    img[R.FROST] = np.array([0.80, 0.86, 1.0]) * (skyo * 1.15 + SUNC * 0.10 + WARMW * 0.10 * room_light)
    # the bulbs themselves (glass beads until they are lit), and their images in the floor boards and the window glass
    px, py, d = project(BULB)
    j = np.clip(np.round(py).astype(int), 0, H - 1) * W + np.clip(np.round(px).astype(int), 0, W - 1)
    seen = d < R.T[j] + 0.07
    splat(img, px, py, BCOL * (0.02 + 0.55 * AMB.mean()) * (lv[:, None] < 0.05), 1.0, 0.0, seen)
    splat(img, px, py, BCOL * (lv * 3.4)[:, None], 1.0, 0.20, seen)
    qx, qy, d = project(BULB * (1, -1, 1))
    j = np.clip(np.round(qy).astype(int), 0, H - 1) * W + np.clip(np.round(qx).astype(int), 0, W - 1)
    for dy, wt in ((-1, 0.5), (0, 1.0), (1, 0.8), (2, 0.5), (3, 0.25)):               # long soft streaks in the varnish
        k = np.clip(j + dy * W, 0, W * H - 1)
        np.add.at(img, k[seen & R.FLOOR[k]], (BCOL * (lv * 0.05 * wt)[:, None])[seen & R.FLOOR[k]])
    qx, qy, d = project(BULB * (1, 1, -1) + (0, 0, 2 * RZ))
    j = np.clip(np.round(qy).astype(int), 0, H - 1) * W + np.clip(np.round(qx).astype(int), 0, W - 1)
    splat(img, qx, qy, BCOL * (lv * 0.30)[:, None], 1.0, 0.25, R.GLASS[j])
    px, py, d = project(CANDLE)                                                # candle flames: two pixels tall
    for dy, wt in ((0, 3.0), (-1, 1.6)):
        splat(img, px, py + dy, cand[:, None] * np.array([1.0, 0.72, 0.30]) * wt, 1.0, 0.12 if dy == 0 else 0.0)
    star(img, st["star"], t)
    # the beam in the air, and the dust in it
    dust = 0
    if beam > 0:
        img += (shaft(R, S) * (~R.GLASS))[:, None] * SUNC * 0.018
        dust = motes(img, R, t, S, SUNC * 0.22)
    return img, int((lv > 0.05).sum()), dust


def scene(t, readout=True):
    """one 270 x 300 frame at film time t (seconds). At the very end the room melts back into the dawn it began in:
    the same light, drawn twice - the morning as it is, and the cat asleep on the rug among unopened presents"""
    st = story(t)
    img, lit, dust = picture(st)
    k = float(smooth(T_MELT, T_MELT + 1.3, st["t"]))
    if k > 0:
        img = img * (1 - k) + picture(dict(st, cat=pose(st["t"], True), open=[0.0] * 4, ribbon=play(0.0)[0], spin=0.0))[0] * k
    img = (1 - np.exp(-img * 1.6)) ** (1 / 2.2)
    img = img + (img * img * (3 - 2 * img) - img) * 0.35                       # deeper shadows, brighter lights
    img = np.clip(img + (img - img.mean(1, keepdims=True)) * 0.22, 0, 1)       # a touch more colour
    img = (img.reshape(H, W, 3) * 255).astype(np.uint8)
    INFO.update(t=st["t"], sun=st["sun"] * st["beam"], day=st["day"], fire=st["fire"], lit=lit, dust=dust,
                opened=sum(o > 0 for o in st["open"]) * (k < 0.5))
    if readout:
        im = Image.fromarray(img)
        dr = ImageDraw.Draw(im)
        dr.fontmode = "1"
        g = 0.55 + 0.45 * min(st["day"] + st["fire"], 1.0)
        label = f"sun {INFO['sun']:.2f} · gifts {INFO['opened']}/4 · bulbs {lit}/{NB}"
        dr.text((6, 4), label, font=FONT, fill=(0, 0, 0))
        dr.text((5, 3), label, font=FONT, fill=(int(255 * g), int(226 * g), int(170 * g)))
        img = np.asarray(im)
    return img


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


if __name__ == "__main__":                 # python morning.py outdir seconds ... -> stills, 1080 x 1200
    os.makedirs(sys.argv[1], exist_ok=True)
    for t in map(float, sys.argv[2:]):
        Image.fromarray(dots(scene(t))).save(os.path.join(sys.argv[1], f"{t:05.2f}.png"))
        print(t, {k: round(float(v), 2) for k, v in INFO.items()})
