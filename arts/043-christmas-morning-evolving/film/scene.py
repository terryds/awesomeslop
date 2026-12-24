# scene.py: ONE description of the christmas-morning room (after 034), in world metres:
# x left->right, y up, z towards the window wall. Pure python (no numpy) so that the numpy
# stages (ascii, dots, pixel art) and Blender (realistic) both build from exactly this.
import math, random

PW, PH = 1080, 1200
RX, RY, RZ = 6.0, 3.0, 5.0
EYE = (4.30, 1.42, 0.45)
LOOK = (1.50, 0.95, 4.40)
FOV = 58.0                                   # horizontal, across the 1080
FOCUS = (2.05, 0.5, 3.3)                     # what the lens is focused on (presents / tree front)

WX0, WX1, WY0, WY1 = 1.55, 3.25, 0.85, 2.55  # the window in the far wall
BAR = 0.05
BZ0, BZ1, BX = 2.00, 3.80, 0.45              # chimney breast on the left wall
FZ0, FZ1, FTOP = 2.35, 3.45, 0.96            # mouth of the fireplace
FZ = (FZ0 + FZ1) / 2
MANT = 1.40
TREE = (1.20, 4.20)
TIERS = [(0.42, 0.84, 1.40), (0.84, 0.74, 1.76), (1.26, 0.60, 2.10), (1.66, 0.45, 2.40), (2.02, 0.30, 2.68)]
STAR = (TREE[0], 2.80, TREE[1])
STAR_R = 0.13
RUG = (2.35, 2.25, 1.05, 0.95)               # centre x, z, half sizes
CHAIR = (3.02, 3.90, 3.05, 3.87)             # x0, x1, z0, z1 (faces the camera, -z)
CATAT = (2.78, 2.00)
CK = 1.32                                    # a big cat
SUN = (0.10, -0.42, -1.0)                   # the way the morning sun travels (not normalised)
ZH = RZ + 30.0                               # the village: house fronts stand on this plane

WOOD, DARK, CREAM = (0.50, 0.30, 0.14), (0.20, 0.115, 0.06), (0.80, 0.72, 0.58)
FLOORC, CASE, BRASS = (0.46, 0.27, 0.13), (0.90, 0.86, 0.78), (0.80, 0.60, 0.25)
RED, GREEN, GOLD, WHITE = (0.72, 0.09, 0.08), (0.10, 0.36, 0.14), (0.92, 0.66, 0.18), (0.94, 0.93, 0.89)
BLUE, PURPLE = (0.14, 0.28, 0.62), (0.52, 0.18, 0.50)
FIR, VELVET, KNIT = (0.05, 0.22, 0.09), (0.10, 0.34, 0.22), (0.86, 0.78, 0.62)
STONE = (0.50, 0.45, 0.40)
GINGER, GINGERD, CATW = (0.80, 0.47, 0.18), (0.55, 0.27, 0.08), (0.95, 0.90, 0.82)
BAUBLES = [(0.80, 0.07, 0.07), (0.92, 0.66, 0.18), (0.12, 0.30, 0.80), (0.84, 0.86, 0.90), (0.75, 0.10, 0.10), (0.92, 0.66, 0.18)]
STRING = [(1.0, 0.78, 0.42), (1.0, 0.70, 0.30), (1.0, 0.84, 0.55)]

# houses across the street: (centre x, width, wall height, roof height, wall colour, lit windows)
HOUSES = [(-13.0, 6.0, 3.4, 2.6, (0.50, 0.24, 0.17)), (-5.5, 5.4, 4.0, 2.4, (0.74, 0.62, 0.42)),
          (1.6, 6.4, 3.2, 3.0, (0.36, 0.44, 0.54)), (9.2, 5.6, 3.9, 2.5, (0.60, 0.32, 0.22)),
          (16.5, 6.0, 3.3, 2.8, (0.70, 0.60, 0.46)), (24.0, 5.5, 3.8, 2.4, (0.45, 0.30, 0.25))]
PINES = [(-2.4, RZ + 27.0, 7.5), (-25.5, ZH + 10.0, 8.0), (-23.2, ZH + 14.0, 12.5), (-20.6, ZH + 9.5, 9.5), (-16.2, ZH + 13.0, 13.0), (-14.9, ZH + 10.0, 7.5),
         (-10.2, ZH + 11.5, 11.5), (-8.9, ZH + 9.0, 8.5), (-5.2, ZH + 14.0, 12.0), (-3.4, ZH + 11.0, 9.0)]     # x, z, height: no two alike, as firs are


def box(lo, hi, col, tag="", grp="in", yaw=0.0, **more):
    return dict(k="box", lo=tuple(lo), hi=tuple(hi), col=tuple(col), tag=tag, grp=grp, yaw=yaw, **more)


def cyl(ax, c, r, hl, col, tag="", grp="in", **more):
    return dict(k="cyl", ax=ax, c=tuple(c), r=r, hl=hl, col=tuple(col), tag=tag, grp=grp, **more)


def ell(c, r, col, tag="", grp="in", **more):
    if isinstance(r, (int, float)):
        r = (r, r, r)
    return dict(k="ell", c=tuple(c), r=tuple(r), col=tuple(col), tag=tag, grp=grp, **more)


def cone(apex, r, h, col, tag="", grp="in", **more):
    return dict(k="cone", apex=tuple(apex), r=r, h=h, col=tuple(col), tag=tag, grp=grp, **more)


def tree_r(y):
    return max([rb * (ya - y) / (ya - yb) for yb, rb, ya in TIERS if yb <= y <= ya] + [0.0])


def on_tree(a, y, out=0.0):
    r = tree_r(y) + out
    return (TREE[0] + r * math.cos(a), y, TREE[1] + r * math.sin(a))


TOCAM = math.atan2(EYE[2] - TREE[1], EYE[0] - TREE[0])


def garland(k):
    """a point on the mantel garland, k 0..1 from the near end to the far end"""
    z = BZ0 - 0.05 + (BZ1 - BZ0 + 0.10) * k
    sag = abs(math.sin(math.pi * k * 3))
    return (0.78 + 0.02 * sag, MANT + 0.03 - 0.10 * sag, z)


def stones():
    """the visible faces of the chimney breast as courses of blocks (the courses run round the corner).
    Each: (face, a0, a1, y0, y1, shade) with face 'x' (the front, a = z) or 'z' (the near side, a = x)"""
    rnd = random.Random(7)
    out, y = [], 0.0
    while y < RY - 0.01:
        h = 0.24 if y < FTOP - 0.01 else min(rnd.choice((0.20, 0.24, 0.28)), RY - y)
        for face, lo, hi in (("x", BZ0, BZ1), ("z", 0.0, BX)):
            a = lo - (rnd.uniform(0.0, 0.25) if face == "x" else 0)
            while a < hi - 0.01:
                w = rnd.uniform(0.28, 0.52) if face == "x" else rnd.uniform(0.2, 0.45)
                a0, a1 = max(a, lo), min(a + w, hi)
                if hi - a1 < 0.07:
                    a1 = hi
                if a1 - a0 > 0.05:
                    if not (face == "x" and y + h <= FTOP + 0.02 and a0 >= FZ0 - 0.02 and a1 <= FZ1 + 0.02):
                        if face == "x" and y < FTOP:                       # never hang over the mouth
                            if a0 < FZ0 < a1:
                                a1 = FZ0
                            if a0 < FZ1 < a1:
                                a0 = FZ1
                        out.append((face, a0, a1, y, y + h, rnd.random()))
                a += w
        y += h
    return out


def bulbs():
    """warm fairy lights: along the garland, then a spiral up the tree. (position, colour, kind)"""
    out = []
    for i in range(12):
        p = garland((i + 0.5) / 12)
        out.append(((p[0] + 0.05, p[1] - 0.01, p[2]), STRING[i % 3], "garland"))
    a, y, n = TOCAM - 1.9, 0.52, 0
    while y < 2.60:
        r = max(tree_r(y), 0.07)
        out.append((on_tree(a, y + 0.02 * math.sin(n * 2.4), 0.02), STRING[n % 3], "tree"))
        da = 0.21 / math.hypot(r, 0.42 / (2 * math.pi))
        a, y, n = a + da, y + 0.42 * da / (2 * math.pi), n + 1
    return out


def baubles():
    rnd = random.Random(11)
    placed = []
    while len(placed) < 16:
        a, y = TOCAM + rnd.uniform(-1.5, 1.5), rnd.uniform(0.60, 2.30)
        if tree_r(y) < 0.14:
            continue
        p = on_tree(a, y, -0.01)
        p = (p[0], p[1] - 0.05, p[2])
        if all(math.dist(p, q[0]) > 0.34 for q in placed):
            placed.append((p, 0.066, BAUBLES[len(placed) % len(BAUBLES)]))
    return placed


# presents: centre x, z, size x, z, height, y0, yaw, paper, ribbon, pattern
GIFTS = [(2.02, 3.80, 0.52, 0.44, 0.44, 0, 0.22, RED, WHITE, "plain"),
         (1.24, 3.42, 0.34, 0.30, 0.50, 0, -0.30, BLUE, GOLD, "stripe"),
         (2.08, 3.22, 0.50, 0.34, 0.21, 0, -0.12, GREEN, RED, "plain"),
         (2.10, 3.22, 0.24, 0.22, 0.15, 0.21, 0.35, GOLD, RED, "dots"),
         (2.62, 3.58, 0.34, 0.34, 0.32, 0, 0.50, WHITE, RED, "dots")]

# the cat, in its own axes (across u, up y, forwards n), metres before CK. Sitting, seen from behind.
SIT = dict(
    body=[((0, 0.125, -0.03), (0.165, 0.125, 0.165)), ((0, 0.235, -0.01), (0.138, 0.145, 0.138)),
          ((0, 0.335, 0.015), (0.112, 0.115, 0.112)), ((0, 0.415, 0.035), (0.082, 0.075, 0.082)),
          ((-0.115, 0.085, 0.03), (0.082, 0.085, 0.115)), ((0.115, 0.085, 0.03), (0.082, 0.085, 0.115))],
    head=((0, 0.495, 0.055), (0.098, 0.084, 0.092)),
    ears=[((-0.066, 0.626, 0.05), 0.064, 0.112), ((0.066, 0.626, 0.05), 0.064, 0.112)],
    tail=None)                                           # see tail(): it lies curled round the cat's right side, on the rug


def tail(swish=0.0, whip=None, n=12):
    """the sitting cat's tail as n points from root to tip, in the cat's own axes: out from under it at the back,
    round its right haunch on the rug, the tip clear of the body. swish (-1..1) flicks the outer two thirds up and
    outwards; whip is the same for the very tip, which follows a moment later (by default it moves with the rest)"""
    whip = swish if whip is None else whip

    def raw(sw, wh):
        pts = []
        for i in range(n):
            s = i / (n - 1)
            g = max(0.0, (s - 0.30) / 0.70)
            w = sw + (wh - sw) * g
            r = 0.185 + 0.125 * min(1.0, s / 0.55) ** 0.8 + 0.035 * s + (0.10 if w > 0 else 0.03) * w * g ** 1.4
            a = 0.10 + 1.86 * s - 0.30 * abs(w) * g
            pts.append((r * math.sin(a), 0.040 + 0.19 * abs(w) * g ** 1.7, -0.01 - r * math.cos(a)))
        return pts
    rest, bent = raw(0.0, 0.0), raw(swish, whip)
    out = [bent[0]]
    for i in range(1, n):                                # the tail bends, it does not stretch: every piece keeps its length
        d = [b - a for a, b in zip(bent[i - 1], bent[i])]
        k = math.dist(rest[i - 1], rest[i]) / math.sqrt(sum(v * v for v in d))
        out.append(tuple(p + v * k for p, v in zip(out[-1], d)))
    return out


SIT["tail"] = tail()
# curled up asleep (stages 1 and 2)
CURL = dict(
    body=[((-0.11, 0.105, -0.03), (0.17, 0.105, 0.16)), ((0.01, 0.12, -0.05), (0.185, 0.12, 0.165)),
          ((0.11, 0.105, 0.0), (0.145, 0.105, 0.14))],
    head=((0.15, 0.125, 0.175), (0.105, 0.088, 0.098)),
    ears=[((0.085, 0.272, 0.165), 0.064, 0.115), ((0.215, 0.272, 0.18), 0.064, 0.115)],
    tail=[(-0.30 * math.sin(a), 0.04, 0.27 * math.cos(a) + 0.01) for a in [1.5 - 1.75 * i / 11 for i in range(12)]])


def _parts(q):
    """a pose as flat lists in the cat's own axes: 6 body ellipsoids, head, 2 ears, 12 tail beads"""
    body = list(q["body"])
    if len(body) == 3:                                   # the curled cat has three: the sitting cat's six grow out of them
        body = [body[1], body[1], body[2], body[2], body[0], body[2]]
    return body, q["head"], q["ears"], q["tail"]


def _mix(a, b, k):
    if isinstance(a, (int, float)):
        return a + (b - a) * k
    return tuple(_mix(x, y, k) for x, y in zip(a, b))


def cat(pose="sit", up=None, turn=0.0, swish=0.0, breath=0.0, ear=0.0, lift=0.0, whip=None):
    """the cat as ellipsoids + two ear cones. sit: back to the camera, watching the window.
    up 0..1 melts the curled cat into the sitting one; turn (degrees) turns the head towards the window;
    swish (-1..1) flicks the tail (whip: its tip, see tail()); breath (0..1) fills the chest; ear (0..1) flicks the curled cat's near ear;
    lift (0..1) raises the curled cat's head"""
    if up is None:
        up = 1.0 if pose == "sit" else 0.0
    fx, fz = LOOK[0] - EYE[0], LOOK[2] - EYE[2]
    n = math.hypot(fx, fz)
    F = (fx / n, fz / n)                      # sitting: faces away from us (into the room)
    U = (F[1], -F[0])                         # across it: to the right of the picture when facing away

    def lay(p, flip):
        u, y, f = p
        if flip:                              # asleep: nose towards us, a little further up the rug
            u, f = -u, 0.13 - f
        return (CATAT[0] + (U[0] * u + F[0] * f) * CK, 0.012 + y * CK, CATAT[1] + (U[1] * u + F[1] * f) * CK)

    def turned(p):                            # the head's parts swing round the top of the neck
        a = math.radians(turn)
        u, y, f = p[0], p[1], p[2] - 0.035
        return (u * math.cos(a) + f * math.sin(a), y, 0.035 - u * math.sin(a) + f * math.cos(a))

    sb, sh, se, st = _parts(SIT)
    cb, ch, ce, ct = _parts(CURL)
    k = up * up * (3 - 2 * up)
    arch = math.sin(math.pi * up) * 0.05      # getting up, it stretches a little
    out = []
    for i in range(6):
        c = _mix(lay(cb[i][0], True), lay(sb[i][0], False), k)
        r = _mix(cb[i][1], sb[i][1], k)
        g = 1 + 0.07 * breath * (i < 4) * (1 - 0.5 * k)
        out.append(ell((c[0], c[1] * g + arch * CK, c[2]), (r[0] * CK * g, r[1] * CK * g, r[0] * CK * g), GINGER, "catbody", "cat"))
    hc = (ch[0][0], ch[0][1] + 0.11 * lift, ch[0][2])
    c = _mix(lay(hc, True), lay(turned(sh[0]), False), k)
    r = _mix(ch[1], sh[1], k)
    out.append(ell((c[0], c[1] + arch * CK, c[2]), (r[0] * CK, r[1] * CK, r[0] * CK), GINGER, "cathead", "cat"))
    if turn and up >= 1.0:                    # only seen once the head has turned: muzzle and cheeks
        for p, rr in (((0.0, 0.468, 0.150), (0.052, 0.040, 0.050)), ((-0.050, 0.462, 0.118), (0.045, 0.040, 0.040)),
                      ((0.050, 0.462, 0.118), (0.045, 0.040, 0.040))):
            out.append(ell(lay(turned(p), False), (rr[0] * CK, rr[1] * CK, rr[2] * CK), CATW if p[0] == 0 else GINGER, "cathead", "cat"))
    for j in range(2):
        ca = (ce[j][0][0] + (0.016 * ear if j == 1 else 0), ce[j][0][1] + 0.11 * lift - (0.016 * ear if j == 1 else 0), ce[j][0][2])
        apex = _mix(lay(ca, True), lay(turned(se[j][0]), False), k)
        big = 1 + 0.24 * ear * (j == 1) * (1 - k)        # the ear that flicks stands up as it does
        out.append(cone((apex[0], apex[1] + arch * CK + (big - 1) * ce[j][2] * CK, apex[2]), _mix(ce[j][1], se[j][1], k) * CK * big, _mix(ce[j][2], se[j][2], k) * CK * big,
                        GINGERD, "catear", "cat", turn=turn if up >= 1.0 else 0.0))
    tl = tail(swish, whip)
    for i in range(12):
        c = _mix(lay(ct[i], True), lay(tl[i], False), k)
        out.append(ell(c, _mix(0.040 - 0.0008 * i, 0.043 - 0.0017 * i, k) * CK, GINGERD if i > 9 or i % 3 == 0 else GINGER, "cattail", "cat"))
    return out


def room():
    """everything that is the same in every stage"""
    P = []
    A = P.append
    # shell
    A(box((-1, -0.2, -3), (RX + 1, 0, RZ), FLOORC, "floor", "shell"))
    A(box((-1, RY, -3), (RX + 1, RY + 0.1, RZ + 0.2), (0.62, 0.52, 0.38), "ceil", "shell"))
    for z in (1.6, 3.3):
        A(box((0, RY - 0.20, z - 0.09), (RX + 1, RY, z + 0.09), DARK, "beam", "shell"))
    A(box((-0.16, 0, -3), (0, RY, RZ + 0.16), CREAM, "wall", "shell"))
    A(box((-0.16, 0, RZ), (WX0, RY, RZ + 0.16), CREAM, "wall", "shell"))
    A(box((WX0, 0, RZ), (WX1, WY0, RZ + 0.16), CREAM, "wall", "shell"))
    A(box((WX0, WY1, RZ), (WX1, RY, RZ + 0.16), CREAM, "wall", "shell"))
    A(box((WX1, 0, RZ), (RX + 1, RY, RZ + 0.16), CREAM, "wall", "shell"))
    A(box((-0.16, 0, RZ - 0.03), (RX + 1, 0.14, RZ), CASE, "skirting", "shell"))
    A(box((WX0 - 0.14, WY0 - 0.06, RZ - 0.14), (WX1 + 0.14, WY0, RZ + 0.16), CASE, "frame", "shell"))      # sill
    A(box((WX0 - 0.09, WY0, RZ - 0.04), (WX0, WY1 + 0.09, RZ + 0.16), CASE, "frame", "shell"))
    A(box((WX1, WY0, RZ - 0.04), (WX1 + 0.09, WY1 + 0.09, RZ + 0.16), CASE, "frame", "shell"))
    A(box((WX0, WY1, RZ - 0.04), (WX1, WY1 + 0.09, RZ + 0.16), CASE, "frame", "shell"))
    for i in (1, 2):
        u = WX0 + (WX1 - WX0) * i / 3
        A(box((u - BAR / 2, WY0, RZ + 0.03), (u + BAR / 2, WY1, RZ + 0.09), CASE, "frame", "shell"))
    v = (WY0 + WY1) / 2
    A(box((WX0, v - BAR / 2, RZ + 0.03), (WX1, v + BAR / 2, RZ + 0.09), CASE, "frame", "shell"))
    for x0, x1 in ((WX0 - 0.40, WX0 - 0.08), (WX1 + 0.08, WX1 + 0.40)):                # curtains
        A(box((x0, 0.30, RZ - 0.12), (x1, WY1 + 0.22, RZ - 0.04), (0.50, 0.09, 0.09), "curtain"))
    A(cyl(0, ((WX0 + WX1) / 2, WY1 + 0.24, RZ - 0.08), 0.022, (WX1 - WX0) / 2 + 0.50, BRASS, "rod"))
    # fireplace
    A(box((0, 0, BZ0), (BX, FTOP, FZ0), STONE, "stone"))
    A(box((0, 0, FZ1), (BX, FTOP, BZ1), STONE, "stone"))
    A(box((0, FTOP, BZ0), (BX, RY, BZ1), STONE, "stone"))
    A(box((0, 0, FZ0), (0.06, FTOP, FZ1), (0.05, 0.04, 0.04), "soot"))
    A(box((BX, 0, BZ0 - 0.05), (1.00, 0.06, BZ1 + 0.05), (0.38, 0.35, 0.33), "hearth"))
    for x, y, r in ((0.20, 0.13, 0.060), (0.33, 0.12, 0.055), (0.265, 0.215, 0.050)):
        A(cyl(2, (x, y, FZ + 0.04 * (y > 0.2)), r, 0.40, (0.16, 0.09, 0.05), "log"))
    A(ell((0.27, 0.34, FZ), (0.10, 0.20, 0.30), (1.0, 0.55, 0.12), "flame", "fire"))
    A(box((BX - 0.02, MANT - 0.12, BZ0 - 0.10), (0.76, MANT, BZ1 + 0.10), (0.30, 0.17, 0.08), "mantel"))
    for k, (z0, col, cuff) in enumerate(((2.28, RED, WHITE), (2.90, GREEN, WHITE), (3.52, RED, WHITE))):
        A(ell((0.84, 1.07, z0), (0.085, 0.19, 0.10), col, "sock", "sock%d" % k))
        A(ell((0.84, 0.90, z0 - 0.08), (0.08, 0.085, 0.155), col, "sock", "sock%d" % k))
        A(box((0.75, 1.20, z0 - 0.105), (0.93, 1.30, z0 + 0.105), cuff, "cuff", "sock%d" % k))
    for i in range(30):
        g = garland(i / 29)
        A(ell(g, (0.055, 0.050, 0.07), FIR, "garland", "garland"))
    # tree
    A(cyl(1, (TREE[0], 0.24, TREE[1]), 0.06, 0.24, (0.22, 0.13, 0.07), "trunk", "tree"))
    A(cone((TREE[0], 0.16, TREE[1]), 0.80, 0.16, (0.66, 0.09, 0.09), "skirt", "tree"))
    for yb, rb, ya in TIERS:
        A(cone((TREE[0], ya, TREE[1]), rb, ya - yb, FIR, "fir", "tree"))
    for p, r, col in baubles():
        A(ell(p, r, col, "bauble", "bauble"))
    A(ell(STAR, (STAR_R, STAR_R, 0.03), GOLD, "star", "star"))
    for cx, cz, sx, sz, h, y0, yaw, col, rib, pat in GIFTS:
        e = 0.004
        A(box((cx - sx / 2, y0, cz - sz / 2), (cx + sx / 2, y0 + h, cz + sz / 2), col, "gift", "gift", yaw, rib=rib, pat=pat))
        A(box((cx - 0.028, y0, cz - sz / 2 - e), (cx + 0.028, y0 + h + e, cz + sz / 2 + e), rib, "ribbon", "gift", yaw, pivot=(cx, cz)))
        A(box((cx - sx / 2 - e, y0, cz - 0.028), (cx + sx / 2 + e, y0 + h + e, cz + 0.028), rib, "ribbon", "gift", yaw, pivot=(cx, cz)))
        c, s = math.cos(yaw), math.sin(yaw)
        for d in (-0.05, 0.05):
            A(ell((cx + d * c, y0 + h + 0.03, cz - d * s), (0.055, 0.035, 0.04), rib, "bow", "gift"))
    # rug, armchair, throw
    cx, cz, hx, hz = RUG
    A(box((cx - hx, 0, cz - hz), (cx + hx, 0.014, cz + hz), (0.52, 0.10, 0.09), "rug", "rug"))
    a0, a1, z0, z1 = CHAIR
    A(box((a0 + 0.02, 0.10, z0 + 0.03), (a1 - 0.02, 0.40, z1), VELVET, "velvet", "chair"))
    A(ell(((a0 + a1) / 2, 0.42, z0 + 0.36), (0.25, 0.075, 0.34), VELVET, "velvet", "chair"))
    for x in (a0, a1 - 0.20):
        A(box((x, 0.10, z0), (x + 0.20, 0.62, z1), VELVET, "velvet", "chair"))
        A(cyl(2, (x + 0.10, 0.62, (z0 + z1) / 2), 0.115, (z1 - z0) / 2, VELVET, "velvet", "chair"))
    A(box((a0 + 0.04, 0.30, z1 - 0.22), (a1 - 0.04, 1.04, z1), VELVET, "velvet", "chair"))
    A(cyl(0, ((a0 + a1) / 2, 1.04, z1 - 0.11), 0.11, (a1 - a0) / 2 - 0.04, VELVET, "velvet", "chair"))
    for x in (a0 + 0.03, a1 - 0.10):
        for z in (z0 + 0.03, z1 - 0.10):
            A(box((x, 0, z), (x + 0.07, 0.10, z + 0.07), DARK, "leg", "chair"))
    x = a0                                                                             # the throw, over the left arm
    A(cyl(2, (x + 0.10, 0.625, z0 + 0.26), 0.142, 0.27, KNIT, "knit", "throw"))
    A(box((x - 0.045, 0.22, z0 - 0.012), (x + 0.0, 0.64, z0 + 0.53), KNIT, "knit", "throw"))
    A(box((x - 0.045, 0.14, z0 - 0.012), (x + 0.0, 0.22, z0 + 0.53), KNIT, "fringe", "throw"))
    A(box((x + 0.0, 0.34, z0 - 0.04), (x + 0.22, 0.66, z0 + 0.0), KNIT, "knit", "throw"))
    A(box((x + 0.0, 0.27, z0 - 0.04), (x + 0.22, 0.34, z0 + 0.0), KNIT, "fringe", "throw"))
    A(ell((x + 0.26, 0.50, z0 + 0.27), (0.13, 0.06, 0.25), KNIT, "knit", "throw"))
    # outdoors: snow, sill snow; the houses are painted on the plane z = ZH (see HOUSES)
    A(box((-90, -1, RZ + 0.16), (90, -0.15, ZH + 30), (0.80, 0.85, 0.95), "snow", "out"))
    A(box((WX0 - 0.12, WY0 - 0.03, RZ + 0.16), (WX1 + 0.12, WY0 + 0.07, RZ + 0.34), (0.86, 0.90, 1.0), "snowcap", "out"))
    for x, z, h in PINES:
        A(cyl(1, (x, 0.2, z), 0.10, 0.4, (0.16, 0.10, 0.07), "trunk", "out"))
        for i in range(4):
            yb, ya = 0.3 + h * 0.2 * i, 0.3 + h * (0.2 * i + 0.42)
            A(cone((x, ya, z), h * 0.30 * (1 - 0.2 * i), ya - yb, (0.06, 0.20, 0.12), "pine", "out"))
    A(box((-200, -1, ZH + 40), (200, 80, ZH + 40.1), (0.4, 0.5, 0.7), "sky", "out"))
    return P


def build(pose="sit", flame=None, **catkw):
    """the whole room. flame: whether the fire burns (by default only once the cat is up)"""
    if flame is None:
        flame = pose != "curl"
    return [p for p in room() if flame or p["tag"] != "flame"] + cat(pose, **catkw)
