# livingroom.py: a living room on Christmas Eve. It starts in the dark; one spark
# runs along the string of fairy lights and every bulb it passes comes on.
# Not pixel art: a tiny 3D renderer in numpy. Boxes, cylinders, ellipsoids and cones
# in world metres, one fixed camera, every lamp a real light, then every pixel
# becomes a soft round dot. The bulbs come on with the notes of music.py's music box.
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
MOON = np.array([0.30, 0.62, 0.72]) / np.linalg.norm([0.30, 0.62, 0.72])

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
    for x, y, r in ((0.28, 0.125, 0.055), (0.38, 0.12, 0.05), (0.33, 0.205, 0.045)):
        cyl(2, (x, y, FZ + 0.03 * (y > 0.2)), r, 0.44, (0.10, 0.06, 0.04), "log", "deco")
    box((BX, MANT - 0.10, BZ0 - 0.07), (0.74, MANT, BZ1 + 0.07), (0.30, 0.17, 0.08), "mantel")
    for z in (BZ0 + 0.10, BZ1 - 0.10):                                                 # corbels
        box((BX, MANT - 0.30, z - 0.05), (0.62, MANT - 0.10, z + 0.05), (0.26, 0.15, 0.07), "mantel", "deco")
    # stockings
    for z0, col, cuff, tag in ((2.14, RED, WHITE, "sock"), (2.62, GREEN, WHITE, "sock"), (3.12, WHITE, RED, "sockstripe"),
                               (3.62, RED, WHITE, "sock")):
        box((0.74, 0.99, z0 - 0.065), (0.78, 1.26, z0 + 0.065), col, tag, "deco")
        ell((0.76, 0.99, z0 + 0.05), (0.026, 0.065, 0.115), col, tag, "deco")
        box((0.735, 1.24, z0 - 0.075), (0.785, 1.33, z0 + 0.075), cuff, "cuff", "deco")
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


CANDLES = ((2.12, 0.17), (2.90, 0.25), (3.70, 0.13))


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
            (0.52, 0.76, 0.20, 3.98, 4.20, 0.0, WHITE, GREEN, "giftdots")):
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
    mx, my, mz = MUG                                                                   # cocoa
    cyl(1, (mx, my + 0.075, mz), 0.068, 0.075, (0.80, 0.12, 0.10), "mug")
    cyl(1, (mx, my + 0.148, mz), 0.056, 0.004, (0.30, 0.15, 0.07), "cocoa", "deco")
    ell((mx + 0.015, my + 0.154, mz - 0.01), (0.018, 0.012, 0.018), WHITE, "", "deco")
    ell((mx - 0.02, my + 0.154, mz + 0.012), (0.016, 0.012, 0.016), WHITE, "", "deco")
    box((mx - 0.115, my + 0.04, mz - 0.012), (mx - 0.065, my + 0.115, mz + 0.012), (0.80, 0.12, 0.10), "", "deco")
    px, pz = tx + 0.07, tz + 0.10                                                      # cookies
    cyl(1, (px, 0.578, pz), 0.125, 0.006, WHITE, "plate", "deco")
    for dx, dz, dy in ((-0.045, -0.03, 0), (0.05, -0.02, 0), (0.0, 0.055, 0), (0.0, 0.0, 0.016)):
        cyl(1, (px + dx, 0.592 + dy, pz + dz), 0.042, 0.008, (0.72, 0.48, 0.22), "cookie", "deco")
    # a bookshelf on the far wall, right of the window
    b0, b1 = 3.74, 4.60
    box((b0, 0, RZ - 0.34), (b1, 2.18, RZ), (0.30, 0.18, 0.09), "shelf")
    for y in (0.08, 0.60, 1.12, 1.64):
        box((b0 + 0.05, y, RZ - 0.352), (b1 - 0.05, y + 0.44, RZ - 0.34), (0.5, 0.5, 0.5), "books", "deco")
    cyl(1, (b0 + 0.22, 2.26, RZ - 0.17), 0.08, 0.08, (0.70, 0.30, 0.16), "", "deco")   # a poinsettia on top
    for dx, dy, dz in ((0, 0.22, 0), (-0.10, 0.17, 0.03), (0.10, 0.18, -0.03), (0, 0.15, -0.09)):
        ell((b0 + 0.22 + dx, 2.26 + dy, RZ - 0.17 + dz), (0.10, 0.06, 0.10), (0.80, 0.08, 0.10), "poinsettia", "deco")


CK = 1.15                                  # the cat: a big one
CATU = np.array([-CR[0], 0, -CR[2]])       # its nose-ward side: towards the left of the picture
CATN = np.array([-CF[0], 0, -CF[2]]) / np.hypot(CF[0], CF[2])    # and the side it shows us
FUR, TABBY = (0.97, 0.95, 0.90), (0.40, 0.34, 0.30)
# the cat, curled up. Each part: along its body, up, towards us, how wide, how tall (metres, before CK)
CURL = dict(rump=(-0.13, 0.12, -0.02, 0.19, 0.12), mid=(0.0, 0.13, -0.04, 0.20, 0.135), shoulder=(0.12, 0.12, 0.02, 0.17, 0.12),
            chest=(0.14, 0.10, 0.06, 0.12, 0.10), head=(0.24, 0.13, 0.17, 0.140, 0.120), paw=(0.16, 0.035, 0.31, 0.047, 0.035),
            hind=(-0.10, 0.07, 0.0, 0.07, 0.06))
TAIL = [(-0.31 * math.sin(a), 0.05, 0.29 * math.cos(a)) for a in np.linspace(1.45, -0.55, 10)]     # wrapped round to the front
BREATH = dict(rump=0.5, mid=1.0, shoulder=0.7)             # how much of each breath shows where


def lay(u, y, n):
    """a point of the cat, from its own measurements to the room's"""
    return np.array(CAT) + (CATU * u + CATN * n + np.array([0, y, 0.0])) * CK


def cat(q, grp="cat"):
    """the cat as a handful of ellipsoids, curled up asleep: its back rises and falls with q breath (-1 out, 1 in),
    and one ear can flick (q ear). Returns the primitives and where its head is"""
    part = CURL
    out = []

    def blob(c, rh, ry, col, tag):
        out.append(("ell", np.asarray(c, float), np.array([rh, ry, rh]) * CK, np.array(col, float), tag, grp))

    for k in ("rump", "mid", "shoulder"):
        u, y, n, rh, ry = part[k]
        up = ry * 0.09 * q["breath"] * BREATH[k]             # the ribs fill: taller, and the belly stays on the rug
        blob(lay(u, y + up, n), rh, ry + up, FUR, "catback")
    u, y, n, rh, ry = part["chest"]
    blob(lay(u, y, n), rh, ry, FUR, "catchest")
    u, y, n, rh, ry = part["head"]
    h = lay(u, y + 0.012 * q["breath"], n)                   # the head rides on the breath a little
    blob(h, rh, ry, FUR, "cathead")
    blob(h + (CATN * 0.092 + np.array([0, -0.046, 0])) * CK, 0.070, 0.050, FUR, "catmuzzle")
    for s, tw in ((-1, q["ear"]), (1, 0.0)):                 # ears: one of them flicks outwards and down
        apex = h + (CR * (0.088 + 0.040 * tw) * s + np.array([0, 0.215 - 0.050 * tw, 0])) * CK
        out.append(("cone", apex, (0.066 * CK, 0.150 * CK), np.array(TABBY), "catear", grp))
    su, sy, sn = part["shoulder"][:3]
    pu, py, pn, prh, pry = part["paw"]
    for s in (-1, 1):                                        # front legs: from the shoulder out to each paw
        for k in np.linspace(0.25, 1, 5):
            c = lay(su + (pu - su) * k, sy * 0.55 + (py - sy * 0.55) * k, sn + 0.04 + (pn - sn - 0.04) * k) + CR * 0.058 * s * CK
            blob(c, prh * (1.15 - 0.15 * k), pry + (prh - pry) * (1 - k), FUR, "catpaw")
        u, y, n, rh, ry = part["hind"]
        blob(lay(u, y, n + 0.085 * s), rh, ry, FUR, "catback")
        blob(lay(u - 0.02, 0.03, n + 0.085 * s), 0.05, 0.03, FUR, "catpaw")
    for i, (u, y, n) in enumerate(TAIL):                     # the tail, wrapped round to the front
        blob(lay(u, y, n), 0.052 - 0.001 * i, 0.05, TABBY, "cattail")
    return out, h


ASLEEP = dict(breath=0.0, ear=0.0)


def outdoors():
    """snow, a low wall, a pine, the street lamp, and a painted row of houses across the street"""
    box((-90, -1, RZ + 0.16), (90, -0.15, ZB), (0.80, 0.85, 0.95), "snow", "out")
    box((WX0 - 0.12, WY0 - 0.03, RZ + 0.16), (WX1 + 0.12, WY0 + 0.075, RZ + 0.32), (0.85, 0.90, 1.0), "snowcap", "out")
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
    """all the primitives of the room. The cat is redrawn every frame; here only its sleeping shape, to cast a shadow"""
    global PR
    PR = []
    for part in (shell, fireplace, tree, furniture, outdoors):
        part()
    return PR + cat(ASLEEP, "ghost")[0]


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


def moonlight(P, N, things):
    """cold light from outside, through the window bars, onto the floor"""
    e = np.clip(N @ MOON, 0, 1)
    m = e > 0
    e[m] *= ~shadowed(P[m] + N[m] * 4e-3, np.broadcast_to(MOON, P[m].shape), 7.0, things)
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


BAKEV = 3


def bake():
    prims = build()
    key = hashlib.md5(pickle.dumps((BAKEV, [(p[0], p[1], p[2], p[5]) for p in prims], EYE, LOOK, FOV, W, H, BULB, MOON, SIDE))).hexdigest()[:12]
    path = os.path.join(tempfile.gettempdir(), f"christmas-eve-{key}.pkl")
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
    b["moon"] = moonlight(P, N, inside)
    b["lamp"] = pointlight(LAMP, P, N, None, wrap=0.4, soft=2.0)
    b["ao"] = occlusion(P, N, [p for p in solid if p[5] != "ghost"], rng)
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
    A[m & (np.abs(y - MUG[1] - 0.075) < 0.02)] = WHITE
    m = TAG == "cookie"
    A[m & (cell > 0.72)] = (0.22, 0.11, 0.05)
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
    A[road] = (0.48, 0.52, 0.64)
    A[road & (np.abs(np.abs(z - RZ - 16.8) - 0.9) < 0.22)] = (0.30, 0.32, 0.40)       # tyre tracks
    A[m] *= (0.9 + 0.2 * hash01(np.floor(x * 2.1) + np.floor(z * 1.3) * 5))[m, None]
    m = TAG == "lowwall"
    A[m] *= (0.7 + 0.6 * cell)[m, None]
    EM[TAG == "lampglass"] = (2.6, 1.9, 0.9)
    m = TAG == "backdrop"                                             # a painted flat: sky, a wooded hill, houses
    if m.any():
        xb, yb = x[m], y[m]
        k = np.clip(1 - (yb - 1.5) / 5.5, 0, 1)[:, None]
        c = np.array([0.030, 0.042, 0.10]) * (1 - k) + np.array([0.105, 0.11, 0.20]) * k
        ridge = 4.1 + 0.5 * np.sin(xb * 0.23 + 1.0) + 0.25 * np.sin(xb * 0.71)
        tree_ = ridge + 1.1 * (1 - 2 * np.abs(frac(xb / 0.9 + 0.3 * hash01(np.floor(xb / 0.9))) - 0.5)) * (0.4 + hash01(np.floor(xb / 0.9) + 7))
        c[yb < tree_] = (0.028, 0.045, 0.065)
        c[(yb < tree_) & (yb > tree_ - 0.28)] = (0.20, 0.25, 0.38)
        c[yb < ridge - 0.45] = (0.15, 0.19, 0.31)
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
                lit = hash01(np.array(i * 3.7 + j * 1.3)) > 0.30
                door = j == 1 and i % 2 == 0
                win = wall & (np.abs(dx - wx) < (0.36 if door else 0.44)) & (yb > (-0.15 if door else 0.95)) & (yb < 1.95)
                if door:
                    c[win] = (0.10, 0.05, 0.04)
                    continue
                c[win] = (0.03, 0.035, 0.05)
                if lit:
                    bars = (np.abs(dx - wx) < 0.05) | (np.abs(yb - 1.45) < 0.05)
                    e[win & ~bars] = np.array([1.0, 0.66, 0.26]) * 1.15
                c[wall & (np.abs(dx - wx) < 0.52) & (yb > 0.82) & (yb < 0.95) & (not door)] = (0.40, 0.47, 0.66)
        c[yb < 0.05] = (0.16, 0.20, 0.32)
        A[m], EM[m] = 0, c * 0.85 + e
    return A, EM


# ---------------------------------------------------------------- one pose of the room, ready to light
class Room:
    def __init__(self):
        b, prims = bake()
        self.__dict__.update(b)
        ID = self.ID
        self.TAG = np.array([p[4] for p in prims] + [""], dtype=object)[ID]
        self.GRP = np.array([p[5] for p in prims] + ["void"], dtype=object)[ID]
        A = np.array([p[3] for p in prims] + [np.zeros(3)])[ID]
        self.ALB, self.EM = paint(self.P, self.N, A, self.TAG)
        P, D, T, TAG = self.P, self.D, self.T, self.TAG
        self.OUT = (self.GRP == "out") | (TAG == "lampglass")
        self.INS = ~self.OUT & (T < INF)
        s = (RZ + 0.06 - EYE[2]) / D[:, 2]
        self.GU, self.GV = EYE[0] + D[:, 0] * s, EYE[1] + D[:, 1] * s          # where each ray crosses the glass
        self.GLASS = (self.OUT | (T >= INF)) & (D[:, 2] > 0) & (self.GU > WX0) & (self.GU < WX1) & (self.GV > WY0) & (self.GV < WY1)
        pw, ph = (WX1 - WX0) / PANES[0], (WY1 - WY0) / PANES[1]
        lu, lv = frac((self.GU - WX0) / pw), frac((self.GV - WY0) / ph) * ph - BAR / 2
        drift = 0.035 + 0.16 * (2 * np.abs(lu - 0.5)) ** 3 + 0.012 * np.sin(self.GU * 50)
        self.FROST = np.flatnonzero(self.GLASS & (lv < drift))                  # snow in the corners of each pane
        self.FIRE = np.flatnonzero(TAG == "fire")
        self.LOG = np.flatnonzero(TAG == "log")
        self.FLOOR = TAG == "floor"
        self.SHEEN = sheen(self)
        corners = np.array([lay(u, y, n) for u in (-0.52, 0.52) for y in (-0.02, 0.50) for n in (-0.42, 0.50)])
        px, py, d = project(corners)                                           # the patch of picture the cat is in
        ys, xs = np.mgrid[max(int(py.min()), 0):min(int(py.max()) + 2, H), max(int(px.min()), 0):min(int(px.max()) + 2, W)]
        self.CATWIN = (ys * W + xs).ravel()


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


# ---------------------------------------------------------------- the evening
LOOP = music.LOOP
T_STAR, T_CODA, T_LAST = music.T_STAR, music.T_CODA, music.T_LAST      # the star lights; the lights start going out; the last note
T_GLINT = 0.25                                                         # the spark appears
VERSE = [n for n in music.MELODY if n[3] == "verse"]
CODA = [n for n in music.MELODY if n[3] == "coda"]
NOTE_T = np.array([n[0] for n in music.MELODY])
PITCH = sorted({music.hz(n[2]) for n in music.MELODY})
NOTE_G = np.array([PITCH.index(music.hz(n[2])) % 4 for n in music.MELODY])     # which bulbs answer which note


def smooth(a, b, x):
    x = np.clip((x - a) / (b - a), 0, 1)
    return x * x * (3 - 2 * x)


def mix(a, b, k):
    return np.asarray(a, float) * (1 - k) + np.asarray(b, float) * k


def run(notes, t):
    """a runner on the string that dashes forward on every note and waits for the next: where it is, in bulbs.
    A beat of music is the same stretch of string, so with 88 bulbs every quaver lights two"""
    at = np.array([n[0] for n in notes])
    done = np.concatenate([[0], np.cumsum([n[1] for n in notes[:-1]])])
    t = np.asarray(t, float)
    k = np.clip(np.searchsorted(at, t, "right") - 1, 0, len(notes) - 2)
    x = np.clip((t - at[k]) / (0.6 * (at[k + 1] - at[k])), 0, 1)
    return NB * (done[k] + (done[k + 1] - done[k]) * (1 - (1 - x) ** 2)) / done[-1]


CLOCK = np.arange(0, LOOP, 1 / 480)
RAN = run(VERSE, CLOCK)
T_ON = CLOCK[np.searchsorted(RAN, np.arange(NB) + 0.5)]                # when the spark reaches each bulb
T_OFF = CLOCK[np.searchsorted(run(CODA, CLOCK), np.arange(NB) + 0.5)]  # and when each one goes out again


T_POP = 18.28                              # one of the fire's louder pops (music.py, fireside), alone in a quiet second


def pose(t):
    """the cat's evening: asleep, all of it. Eight slow breaths to the loop, in a little quicker than out,
    and one ear that flicks when a log pops. It does not wake"""
    a = (t / (LOOP / 8)) % 1.0
    breath = -math.cos(math.pi * a / 0.42) if a < 0.42 else math.cos(math.pi * (a - 0.42) / 0.58)
    d = t - T_POP - 0.07                                   # it hears it a moment later
    ear = math.exp(-(d / 0.09) ** 2) + 0.45 * math.exp(-((d - 0.30) / 0.09) ** 2)
    return dict(breath=breath, ear=ear)


def story(t):
    """film seconds -> what is going on: the spark, the star, the fire, the lamp, the night outside, the cat"""
    t = t % LOOP
    s = float(run(VERSE, t))
    star = float(smooth(T_STAR, T_STAR + 0.2, t) * (1 + 1.2 * math.exp(-max(t - T_STAR, 0) * 1.6))
                 * (1 + 0.5 * math.exp(-((t - T_LAST) / 0.15) ** 2)) * (1 - smooth(T_LAST + 0.1, T_LAST + 1.0, t)))
    a = t - T_STAR - 0.25                                                      # the fire roars up just after the star
    fire = 0.0 if a < 0 else float(smooth(0, 0.9, a) * (1 + 0.75 * math.exp(-max(a - 0.9, 0) * 0.9))
                                   * (1 - 0.87 * smooth(T_CODA, T_LAST, t)) * (1 - smooth(T_LAST, T_LAST + 1.0, t)))
    side = float(smooth(T_STAR + 0.3, T_STAR + 1.8, t) * (1 - smooth(T_CODA + 0.5, T_LAST - 0.4, t)))
    out = float((0.05 + 0.20 * smooth(0.3 * NB, NB, s) + 0.75 * smooth(T_STAR, T_STAR + 1.6, t))
                * (1 - 0.95 * smooth(T_CODA + 1.5, T_LAST + 0.9, t)))          # the eye is not used to the dark yet
    glint = float(smooth(T_GLINT, T_GLINT + 0.5, t) * (1 - smooth(T_STAR, T_STAR + 0.15, t)))
    return dict(t=t, s=s, star=star, fire=fire, side=side, out=out, glint=glint, cat=pose(t))


def levels(t):
    """how bright each bulb is: off until the spark comes, a flash as it passes, then a twinkle that answers
    the tune (every note has its own quarter of the bulbs), and at the end a blink and out"""
    i = np.arange(NB)
    since, gone = t - T_ON, t - T_OFF
    on = np.clip(since / 0.05, 0, 1) * (1 + 1.1 * np.exp(-np.maximum(since, 0) / 0.30))
    tw = 0.64 + 0.12 * np.sin(t * (1.3 + 2.0 * hash01(i * 1.0)) + i * 2.1)
    k = int(np.searchsorted(NOTE_T, t, "right")) - 1
    if k >= 0 and t > T_STAR:
        tw += np.where(i % 4 == NOTE_G[k], 1.15, -0.22) * math.exp(-(t - NOTE_T[k]) / 0.30)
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


def flames(R, t, img, fire):
    """the fire: tongues of flame on the back of the firebox, embers in the logs"""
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
    img[i] = c * (0.4 + 2.6 * heat)[:, None] * min(fire * 8, 1.0) + np.array([0.10, 0.03, 0.01]) * fire
    i = R.LOG
    em = np.clip(vnoise(R.P[i, 2] * 14, R.P[i, 1] * 14 + t * 0.6) - 0.42, 0, 1) * (R.N[i, 1] < 0.6)
    img[i] += em[:, None] * np.array([2.6, 0.55, 0.06]) * min(fire, 1.2)
    rng = np.random.default_rng(31)                                    # sparks going up the chimney
    n = 14
    age = (t * 0.9 + rng.random(n)) % 1.0
    p = np.stack([np.full(n, 0.30), 0.30 + 0.65 * age, FZ + 0.30 * (rng.random(n) - 0.5) + 0.05 * np.sin(age * 9 + rng.random(n) * 6)], 1)
    px, py, d = project(p)
    splat(img, px, py, (1 - age)[:, None] * np.array([2.0, 0.9, 0.2]) * min(fire, 1.0), 1.0, 0.0)


def star(img, glow, t):
    """the star on top: a five-pointed shape drawn around its place in the picture, and a ring of sparks as it lights"""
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
    img[i] = img[i] * (1 - k) + k * gold * (0.10 * img[i].mean(1, keepdims=True) + 0.003 + 1.05 * glow * core)
    halo = np.exp(-(dx * dx + dy * dy) / 45.0).ravel()[:, None]
    img[i] += halo * gold * 0.35 * glow
    age = t - T_STAR
    if 0 <= age < 0.8:
        ang = np.arange(18) * 2 * math.pi / 18 + 0.2
        r = 9 + 34 * (1 - (1 - age / 0.8) ** 2) * (0.7 + 0.3 * hash01(np.arange(18) * 1.0))
        splat(img, px + r * np.cos(ang), py + r * np.sin(ang) + 9 * age * age,
              np.tile(gold * 2.2 * (1 - age / 0.8) ** 1.5, (18, 1)), 1.0, 0.2)


def road(q):
    """a point on the spark's road, q in bulbs from the start of the string"""
    q = np.clip(np.atleast_1d(np.asarray(q, float)), 0, NB)
    i = np.minimum(q.astype(int), NB - 1)
    return PATH[i] * (1 - (q - i))[:, None] + PATH[i + 1] * (q - i)[:, None]


def spark(img, R, t, s, glint):
    """the spark itself: a white-hot point with four rays and a halo, a long tail still glowing where it has
    just been, and embers falling away from it. Returns where it is, so it can light the room around it"""
    head = road(s)[0]
    px, py, d = project(head)
    x0, y0 = px[0], py[0]
    back = np.linspace(0, 1, 44)[1:]                                   # the tail: the last ten bulbs of road,
    q = s - 10 * back
    warm = np.exp(-(t - np.interp(q, RAN, CLOCK)) / 0.32) * (1 - back) ** 0.8 * (q > 0)     # as long as they are still hot
    tx, ty, td = project(road(q))
    j = np.clip(np.round(ty).astype(int), 0, H - 1) * W + np.clip(np.round(tx).astype(int), 0, W - 1)
    warm = warm * np.where(td < R.T[j] + 0.12, 1.0, 0.25)              # dimmer behind the branches
    splat(img, tx, ty, warm[:, None] * np.array([1.0, 0.60, 0.18]) * 2.4 * glint, 1.0, 0.22)
    born = (math.floor(t / 0.05) - np.arange(16)) * 0.05              # embers: one every 50 ms, each falls for 0.8 s
    age = t - born
    p = road(run(VERSE, born))
    h1, h2, h3 = hash01(born * 91.7), hash01(born * 37.3 + 5), hash01(born * 53.9 + 9)
    p = p + np.stack([(h1 - 0.5) * 0.5 * age, (0.35 * h2 - 0.05) * age - 1.1 * age * age, (h3 - 0.5) * 0.5 * age], 1)
    ex, ey, ed = project(p)
    splat(img, ex, ey, ((1 - age / 0.8) ** 2 * (0.5 + h2) * (born > T_GLINT))[:, None] * np.array([1.5, 0.95, 0.40]) * glint, 1.0, 0.0)
    ys, xs = np.mgrid[int(y0) - 9:int(y0) + 10, int(x0) - 9:int(x0) + 10]
    ok = ((xs >= 0) & (xs < W) & (ys >= 0) & (ys < H)).ravel()
    dx, dy = (xs + 0.5 - x0).ravel()[ok], (ys + 0.5 - y0).ravel()[ok]
    r2 = dx * dx + dy * dy
    beat = 0.85 + 0.15 * math.sin(t * 43)
    rays = np.exp(-np.minimum(np.abs(dx), np.abs(dy)) ** 2 / 0.35) * np.exp(-r2 / 26.0)      # a four-pointed flare
    img[(ys * W + xs).ravel()[ok]] += ((np.exp(-r2 / 1.6) * 7.0 + rays * 2.2 + np.exp(-r2 / 9.0) * 0.75 + np.exp(-r2 / 42.0) * 0.14)
                                       * beat * glint)[:, None] * np.array([1.0, 0.86, 0.60])
    return head


def snow(img, t, R, warm, out):
    """snow outside: flakes falling through the lamp light, the near ones lit by the room. Returns how many are in the window"""
    rng = np.random.default_rng(17)
    n = 1500
    base = rng.random((n, 3)) * (26, 8.0, 21.0) + (-18, -0.3, RZ + 0.5)
    ph, turns, sway = rng.random(n) * 6.283, rng.integers(2, 5, n), rng.integers(2, 6, n)      # whole turns: the loop closes
    p = base.copy()
    p[:, 1] = (base[:, 1] - 8.0 * turns * t / LOOP) % 8.0 - 0.3
    p[:, 0] += 0.25 * np.sin(2 * math.pi * sway * t / LOOP + ph)
    px, py, d = project(p)
    ok = (px >= 0) & (px < W - 1) & (py >= 0) & (py < H - 1)
    i = (py.astype(int) * W + px.astype(int)) * ok
    ok &= R.GLASS[i] & (d < R.T[i])
    dl = np.linalg.norm(p - LAMP, axis=1)
    c = (np.array([0.20, 0.25, 0.40]) * 0.55 + (1.6 / (0.6 + dl * dl))[:, None] * np.array([1.0, 0.72, 0.36])) * out
    c += warm * np.array([1.0, 0.62, 0.30]) * (0.5 / (1 + ((p[:, 2] - RZ) / 2.0) ** 2))[:, None]
    near = d < 12
    splat(img, px, py, c, 1.0, 0.0, ok & ~near)
    splat(img, px, py, c, 1.0, 0.35, ok & near)
    return int(ok.sum())


def steam(img, t, light):
    """the cocoa: a thread of puffs rising off the mug, widening and thinning as they go"""
    rng = np.random.default_rng(23)
    n = 40
    age = (14 * t / LOOP + rng.random(n)) % 1.0
    p = np.array(MUG) + (0, 0.14, 0) + np.stack([0.07 * age * np.sin(age * 5 + rng.random(n) * 6.283 + t * 0.4),
                                                 0.42 * age ** 0.8, 0.07 * age * np.cos(age * 4 + rng.random(n) * 6.283)], 1)
    px, py, d = project(p)
    splat(img, px, py, ((0.20 * (1 - age) ** 1.2) * np.sin(np.minimum(age * 8, 1.57)))[:, None] * light, 1.0, 0.55)


def fur(P, N, TAG, head):
    """the cat's coat: a grey tabby with dark stripes, a white bib, muzzle and paws, pink in the ears and on the nose.
    Also returns each point's place on the face: across, up, and whether it looks at us"""
    A = np.tile(np.array(FUR), (len(P), 1))
    u = (P - np.array(CAT)) @ CATU / CK
    grey, dark = (0.50, 0.44, 0.38), (0.17, 0.14, 0.12)
    m = TAG == "catback"
    A[m] = grey
    A[m & (np.sin(u * 2 * math.pi / 0.115 + 7 * P[:, 1]) > 0.35)] = dark        # stripes across its back
    m = TAG == "cattail"
    A[m] = grey
    A[m & (np.sin((P[:, 0] - P[:, 2] + P[:, 1]) * 48) > 0.1)] = dark            # rings round its tail
    v = (P - head) / CK
    a, b, front = v @ CR, v[:, 1], v @ (EYE - head) > 0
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


def draw_cat(R, img, q, lamps, glow_):
    """the cat is the one thing that breathes, so it is cast again every frame: a small window of rays against
    its ellipsoids, lit by the same lamps as the room (and shadowing itself), with a soft shadow on the rug"""
    prims, head = cat(q)
    w = R.CATWIN
    D = R.D[w]
    T, ID = np.full(len(w), INF), np.zeros(len(w), int)
    for k, pr in enumerate(prims):
        tt = hit(pr, EYE, D)
        ID = np.where(tt < T, k, ID)
        T = np.minimum(T, tt)
    ground = np.flatnonzero((T >= R.T[w]) & (R.P[w, 1] < 0.03))
    G, dark = R.P[w[ground]], np.zeros(len(ground))
    for kind, c, r, *_ in prims:
        if kind == "ell" and c[1] - r[1] < 0.10:
            dark = np.maximum(dark, np.exp(-((G[:, 0] - c[0]) ** 2 + (G[:, 2] - c[2]) ** 2) / (1.2 * r[0]) ** 2))
    img[w[ground]] *= (1 - 0.55 * np.clip(dark * 1.4, 0, 1))[:, None]
    m = T < R.T[w]
    w, D, T, ID = w[m], D[m], T[m], ID[m]
    P = EYE + D * T[:, None]
    N = np.zeros_like(P)
    for k in np.unique(ID):
        N[ID == k] = normal(prims[k], P[ID == k])
    TAG = np.array([p[4] for p in prims], dtype=object)[ID]
    A, a, b, front = fur(P, N, TAG, head)
    E = np.zeros_like(P)
    for S, col, wrap, soft in lamps:
        E += pointlight(S, P, N, prims if wrap < 0.5 else None, wrap, soft)[:, None] * col
    E += (0.5 + 0.5 * N[:, 1:2]) * glow_                                       # and the glow of the room itself
    c = A * E
    for sx in (-0.060, 0.060):                                                 # eyes: two closed lines, fast asleep
        ea, eb = a - sx, b - 0.022
        c[(TAG == "cathead") & front & (np.abs(ea) < 0.036) & (np.abs(eb + 0.004 - 6 * ea * ea) < 0.0075)] *= 0.20
    img[w] = c


INFO = {}
BACK = np.array([0.45, 0.45, -0.77])
WARMW = np.array([1.0, 0.78, 0.50])
FIREC = np.array([1.0, 0.61, 0.31])
SIDEC = np.array([1.0, 0.80, 0.56])
NIGHT = np.array([0.11, 0.17, 0.34])
FONT = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf", 9)


def scene(t, readout=True):
    """one 270 x 300 frame at film time t (seconds)"""
    st = story(t)
    t, s, fire, side, out = st["t"], st["s"], st["fire"], st["side"], st["out"]
    R = room()
    lv = levels(t)
    cand = np.array([float(smooth(T_ON[k] + 0.1, T_ON[k] + 0.5, t) * (1 - smooth(T_OFF[k], T_OFF[k] + 0.25, t))) for k in CAND_AT])
    cand = cand * (0.88 + 0.12 * np.sin(t * 9 + np.arange(3) * 2.2))
    gar, tre = lv[:NG].sum() / NG, lv[NG:].sum() / (NB - NG)
    f1 = fire * (0.82 + 0.20 * math.sin(t * 11.3) + 0.10 * math.sin(t * 23.7 + 1))
    f2 = fire * (0.82 + 0.20 * math.sin(t * 8.9 + 2) + 0.10 * math.sin(t * 19.1))
    AO = R.ao[:, None]
    # light inside the room, term by term
    E = (R.moon[:, None] * NIGHT * 0.42 + AO * NIGHT * 0.020) * out            # the night, through the window
    E = E + (R.fire1 * f1 + R.fire2 * f2)[:, None] * FIREC * 1.7               # the fire, two flickers a little apart
    E += (R.fireb[:, None] * AO) * FIREC * 0.50 * fire                         # and its light off the hearth and walls
    E += AO * FIREC * 0.09 * fire
    E += AO * np.clip(R.N @ BACK, 0, 1)[:, None] * FIREC * 0.32 * fire         # and off the walls behind the camera
    E += R.side[:, None] * SIDEC * 6.0 * side                                  # the reading lamp, from the right
    E += (R.tree[:, None] * (0.5 + 0.5 * AO)) * WARMW * 1.15 * tre             # all the tree's bulbs together
    E += R.mant[:, None] * WARMW * 0.06 * (gar + cand.sum() * 0.3)
    E += R.star[:, None] * np.array([1.0, 0.80, 0.42]) * 0.40 * st["star"]
    E += ((lv[:, None] * BCOL).T @ R.bulbs).T * 0.012                          # every bulb on what is next to it
    E += (cand[:, None] * np.array([1.0, 0.62, 0.25])).T.dot(R.cands).T * 0.016
    head = road(s)[0]
    if st["glint"] > 0:                                                        # the spark carries its own pool of light
        E += glow(head, R.P, R.N, 1.7)[:, None] * np.array([1.0, 0.82, 0.55]) * 0.055 * st["glint"]
    room_light = float(np.clip(0.9 * fire + 0.35 * tre + 0.1 * gar, 0, 1.2))
    img = np.zeros((W * H, 3))
    o = R.OUT
    img[o] = (R.ALB[o] * (NIGHT * (0.55 + 0.45 * np.clip(R.N[o, 1:2], 0, 1)) * (0.5 + 0.5 * R.ao[o, None])
                          + R.lamp[o, None] * np.array([1.0, 0.70, 0.34]) * 16.0) + R.EM[o]) * out
    near = o & (R.P[:, 2] < RZ + 0.5)                                          # the snow on the sill catches the room
    img[near] += R.ALB[near] * WARMW * 0.10 * room_light
    i = R.INS
    img[i] = R.ALB[i] * E[i]
    img += R.SHEEN[:, None] * FIREC * 4.0 * f1                                 # the fire, shining in the boards
    flames(R, t, img, fire)
    draw_cat(R, img, st["cat"], [
        (FIRE1, FIREC * 1.7 * f1, 0.25, 0.5), (FIRE2, FIREC * 1.7 * f2, 0.25, 0.5), (SIDE, SIDEC * 6.5 * side, 0.30, 1.0),
        (np.array([1.25, 0.45, FZ]), FIREC * 0.50 * fire, 0.6, 1.2), (np.array([TREE[0], 1.3, TREE[1]]), WARMW * 1.15 * tre, 0.6, 0.8),
        (np.array([1.0, MANT + 0.12, FZ]), WARMW * 0.06 * (gar + cand.sum() * 0.3), 0.6, 0.6),
        (EYE, FIREC * 0.30 * fire, 0.9, 1.0),
        (head, np.array([1.0, 0.82, 0.55]) * 0.04 * st["glint"], 0.6, 0.3)], FIREC * 0.16 * fire + NIGHT * 0.012 * out + WARMW * 0.03 * tre)
    # the glass: a pale reflection of the room, snow in the corners of the panes, a halo round the street lamp
    img[R.GLASS] = img[R.GLASS] * 0.94 + WARMW * 0.010 * room_light
    px, py, d = project(LAMP)
    ys, xs = np.divmod(np.flatnonzero(R.GLASS), W)
    r2 = (xs - px[0]) ** 2 + (ys - py[0]) ** 2
    img[R.GLASS] += (np.exp(-r2 / 14.0) * 0.55 + np.exp(-r2 / 110.0) * 0.10)[:, None] * np.array([1.0, 0.70, 0.34]) * out
    flakes = snow(img, t, R, room_light, out)
    img[R.FROST] = np.array([0.62, 0.70, 0.90]) * (NIGHT * out + WARMW * 0.22 * room_light)
    # the bulbs themselves, and their images in the floor boards and the window glass
    px, py, d = project(BULB)
    j = np.clip(np.round(py).astype(int), 0, H - 1) * W + np.clip(np.round(px).astype(int), 0, W - 1)
    seen = d < R.T[j] + 0.07
    splat(img, px, py, BCOL * (lv * 3.4)[:, None] + 0.002, 1.0, 0.20, seen)
    qx, qy, d = project(BULB * (1, -1, 1))
    j = np.clip(np.round(qy).astype(int), 0, H - 1) * W + np.clip(np.round(qx).astype(int), 0, W - 1)
    for dy, w in ((-1, 0.5), (0, 1.0), (1, 0.8), (2, 0.5), (3, 0.25)):                # long soft streaks in the varnish
        k = np.clip(j + dy * W, 0, W * H - 1)
        np.add.at(img, k[seen & R.FLOOR[k]], (BCOL * (lv * 0.05 * w)[:, None])[seen & R.FLOOR[k]])
    qx, qy, d = project(BULB * (1, 1, -1) + (0, 0, 2 * RZ))
    j = np.clip(np.round(qy).astype(int), 0, H - 1) * W + np.clip(np.round(qx).astype(int), 0, W - 1)
    splat(img, qx, qy, BCOL * (lv * 0.30)[:, None], 1.0, 0.25, R.GLASS[j])
    px, py, d = project(CANDLE)                                                # candle flames: two pixels tall
    for dy, w in ((0, 3.0), (-1, 1.6)):
        splat(img, px, py + dy, cand[:, None] * np.array([1.0, 0.72, 0.30]) * w, 1.0, 0.12 if dy == 0 else 0.0)
    star(img, st["star"], t)
    if st["glint"] > 0:
        spark(img, R, t, s, st["glint"])
    steam(img, t, NIGHT * 0.25 * out + FIREC * 0.9 * fire + WARMW * 0.25 * tre)
    expo = 1.9 - 0.3 * min(room_light, 1.0)                                    # the eye opens up in the dark
    img = (1 - np.exp(-img * expo)) ** (1 / 2.2)
    img = img + (img * img * (3 - 2 * img) - img) * 0.35                       # deeper shadows, brighter lights
    img = np.clip(img + (img - img.mean(1, keepdims=True)) * 0.22, 0, 1)       # a touch more colour
    img = (img.reshape(H, W, 3) * 255).astype(np.uint8)
    INFO.update(st, lit=int((lv > 0.05).sum()), snow=flakes)
    if readout:
        im = Image.fromarray(img)
        dr = ImageDraw.Draw(im)
        dr.fontmode = "1"
        k = 0.45 + 0.55 * min(room_light + 0.5 * st["glint"] * s / NB, 1.0)
        label = f"bulbs {INFO['lit']}/{NB} · fire {fire:.1f} · snow {flakes}"
        dr.text((6, 4), label, font=FONT, fill=(0, 0, 0))
        dr.text((5, 3), label, font=FONT, fill=(int(255 * k), int(214 * k), int(150 * k)))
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


STILLS = [("1-dark", 1.6), ("2-reveal", 6.0), ("3-star", 10.8), ("4-cozy", 13.0), ("5-cat", 15.4), ("6-twitch", 18.37),
          ("7-out", 25.2), ("8-end", 28.6)]

if __name__ == "__main__":                 # python livingroom.py [outdir] [name ...] -> stills
    out = sys.argv[1] if len(sys.argv) > 1 else os.path.dirname(os.path.abspath(__file__))
    os.makedirs(out, exist_ok=True)
    for name, t in STILLS:
        if len(sys.argv) > 2 and name not in sys.argv[2:]:
            continue
        Image.fromarray(dots(scene(t))).save(os.path.join(out, name + ".png"))
        print(name, t, {k: (round(float(v), 2) if not isinstance(v, (str, dict)) else "") for k, v in INFO.items()})
