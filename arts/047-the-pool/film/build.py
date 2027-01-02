"""the pool: every room, tile and drop of water, made in
code. Nothing is downloaded. pool.py holds the plan and
the clock, kit.py the plain tools (walls with holes,
tubes, shader maths), render.py points Blender at it."""
import math
import numpy as np
import pool as P
import kit
from kit import (wall, flat, ring, slab, box, cyl, annulus,
                 tube, sweep, spline, loft, sheet, lamp, part)
from kit import (sin, cos, exp, sqrt, frac, lo, hi, gt,
                 clamp, lerp, mix, band, noise)

TILE, S, WT, PX = P.TILE, P.SPRING, P.WT, P.PX
WHITE, CREAM = (0.86, 0.87, 0.85), (0.85, 0.83, 0.77)
SCALE, RUST = (0.55, 0.50, 0.33), (0.42, 0.21, 0.08)
WATER = (0.33, 0.045, 0.075)  # what a metre of it takes
                              # from red, green and blue
RUSTY = "rusty tile"          # tiles with steel fixed to them
LIGHT = {"sky": 5.0, "row": 40.0, "room": 34.0, "dim": 26.0,
         "gap": 30.0}

# ================================================ the rooms
def arch(c, w=3.6, top=S, depth=WT, **more):
    """An arched opening, c metres along its wall."""
    return dict(c=c, w=w, top=top, depth=depth, **more)

def niche(c, w=3.6, top=S):
    """A blind arch: it only looks like a way out."""
    return arch(c, w, top, depth=0.3, back=True)

def shell(r, south=(), east=(), north=(), west=()):
    """A plain room: floor, ceiling, four walls."""
    x0, x1, y0, y1 = r["x0"], r["x1"], r["y0"], r["y1"]
    zf, zc = r["zf"], r["zc"]
    slab(x0, x1, y0, y1, zf); slab(x0, x1, y0, y1, zc)
    wall(flat((x0, y0), (x1, y0)), zf, zc, south)
    wall(flat((x1, y0), (x1, y1)), zf, zc, east)
    wall(flat((x1, y1), (x0, y1)), zf, zc, north)
    wall(flat((x0, y1), (x0, y0)), zf, zc, west)

def hall():
    """Eight bays of arches over a flooded nave, a row of
    lights in each, a black doorway at the far end."""
    H, XW, CX = P.HALL, P.XW, P.CX
    Z0, Z1 = P.DEEP, P.HZ
    bays = [P.BAY * (k + 0.5) for k in range(P.NB)]
    slab(-2.4, 2.4, 0, H + P.MOUTH_D, Z0)
    slab(-XW, XW, 0, H, Z1)
    for sg in (-1, 1):             # a ledge under each aisle
        slab(min(sg * 2.4, sg * XW), max(sg * 2.4, sg * XW),
             0, H, P.LEDGE)
        wall(flat((sg * 2.4, 0), (sg * 2.4, H)), Z0, P.LEDGE)
    east = [niche(c) for c in bays]
    east[2] = arch(bays[2], sill=P.LEDGE)   # to the chair
    east[int(P.DOOR_Y // P.BAY)] = dict(c=P.DOOR_Y, w=0.9 * P.DOOR_K, arch=False,
                   top=2.1 * P.DOOR_K, depth=WT, sill=P.LEDGE)
    mouth = arch(XW, P.MOUTH_W, P.MOUTH_S, P.MOUTH_D,
                 back=True)
    wall(flat((-XW, 0), (XW, 0)), Z0, Z1)
    wall(flat((XW, 0), (XW, H)), Z0, Z1, east)
    wall(flat((XW, H), (-XW, H)), Z0, Z1, [mouth])
    wall(flat((-XW, H), (-XW, 0)), Z0, Z1,
         [niche(H - c) for c in bays])
    for sg in (-1, 1):
        arcade(sg, bays)
    w = 2 * (CX - 0.45)            # arches across the nave
    for k in range(1, P.NB):
        y = k * P.BAY
        wall(flat((w / 2, y - 0.45), (-w / 2, y - 0.45)),
             S, Z1, [arch(w / 2, w, depth=0.9, n=40)])
        wall(flat((-w / 2, y + 0.45), (w / 2, y + 0.45)),
             S, Z1, [arch(w / 2, w, depth=0, n=40)])
    for k, y in enumerate(bays):
        for sg in (-1, 1):
            lamp(sg * 1.275, y, 0.6, 1.8, Z1, "row%d" % k)
            lamp(sg * 5.025, y, 0.6, 1.2, Z1, "row%d" % k)

def arcade(sg, bays):
    """A row of round columns carrying arches, and an arch
    across the aisle behind each column."""
    H, XW, CX, Z1 = P.HALL, P.XW, P.CX, P.HZ
    xi, xo = sg * (CX - 0.45), sg * (CX + 0.45)
    there = [arch(c, depth=0.9) for c in bays]
    back = [arch(H - c, depth=0) for c in bays]
    if sg < 0:
        there, back = ([arch(H - c, depth=0.9) for c in bays],
                       [arch(c, depth=0) for c in bays])
        wall(flat((xi, H), (xi, 0)), S, Z1, there)
        wall(flat((xo, 0), (xo, H)), S, Z1, back)
    else:
        wall(flat((xi, 0), (xi, H)), S, Z1, there)
        wall(flat((xo, H), (xo, 0)), S, Z1, back)
    a, b = sorted((sg * (CX + 0.45), sg * XW)); w = b - a
    for k in range(P.NB + 1):
        y = k * P.BAY
        cyl(sg * CX, y, P.COL_R, P.LEDGE, S - 0.15)
        box(sg * CX - 0.525, sg * CX + 0.525, y - 0.525,
            y + 0.525, S - 0.15, S, faces="xXyYz")
        if 0 < k < P.NB:
            wall(flat((b, y - 0.45), (a, y - 0.45)), S, Z1,
                 [arch(w / 2, w, depth=0.9)])
            wall(flat((a, y + 0.45), (b, y + 0.45)), S, Z1,
                 [arch(w / 2, w, depth=0)])

def chair_rooms():
    """The same room three times in a row. Only the first
    has the chair."""
    r = P.RB; w = r["x1"] - r["x0"]
    mid = (r["y0"] + r["y1"]) / 2
    for i, g in enumerate(("chair", "chair2", "chair3")):
        dx = i * (w + WT)
        q = dict(r, x0=r["x0"] + dx, x1=r["x1"] + dx)
        west = arch(r["y1"] - 11.25, depth=0,
                    sill=P.LEDGE if i == 0 else r["zf"])
        east = arch(w / 2) if i < 2 else niche(w / 2)
        north = niche(w / 2, 2.4, 1.8)
        if i == 0:                 # on to the stairs
            north = arch(q["x1"] - PX, 2.4, 1.8)
        shell(q, [niche(w / 2, 2.4, 1.8)], [east], [north],
              [west])
        if i < 2:
            slab(q["x1"], q["x1"] + WT, 9.45, 13.05, r["zf"])
        for ax in (-1.8, 1.8):
            for ay in (-1.8, 1.8):
                lamp((q["x0"] + q["x1"]) / 2 + ax, mid + ay,
                     0.6, 1.2, r["zc"], g)
    slab(PX - 1.2, PX + 1.2, r["y1"], r["y1"] + WT, r["zf"])

def chair():
    """A cheap moulded garden chair, one piece of white
    plastic gone a little yellow. Its feet rest on the
    water (render.py turns it; flood() dents the water)."""
    part("chair")
    def seat(u, v):                # rounded, dished, with a
        x = 0.25 * u * (1 - 0.10 * v * v)     # rolled front
        y = 0.24 * v * (1 - 0.10 * u * u) - 0.01
        z = 0.432 - 0.016 * (1 - u * u) * (1 - v * v)
        z -= 0.07 * max(0.0, -v - 0.72) ** 2 / 0.08
        z += 0.05 * max(0.0, v - 0.7) ** 2 / 0.09
        return (x, y, z)
    sheet(seat, 10, 10, 0.016, "plastic")
    for sx in (-1, 1):
        # a front leg runs up into the arm and back
        x = 0.25 * sx
        loft([(1.08 * x, -0.25, 0), (x, -0.215, 0.36),
              (x, -0.21, 0.58), (x, -0.15, 0.655),
              (x, 0.05, 0.665), (0.98 * x, 0.27, 0.655)],
             [0.02, 0.026, 0.026, 0.034, 0.036, 0.03],
             [0.03, 0.034, 0.03, 0.013, 0.012, 0.012],
             "plastic")
        # a back leg
        loft([(0.98 * x, 0.30, 0), (0.9 * x, 0.235, 0.34),
              (0.88 * x, 0.215, 0.45)], [0.02, 0.026, 0.03],
             [0.03, 0.034, 0.03], "plastic")
    # the back: a hoop, and five slats with gaps between
    hoop = [(-0.222, 0.215, 0.40), (-0.238, 0.262, 0.62),
            (-0.225, 0.305, 0.80), (-0.14, 0.325, 0.885),
            (0, 0.33, 0.905), (0.14, 0.325, 0.885),
            (0.225, 0.305, 0.80), (0.238, 0.262, 0.62),
            (0.222, 0.215, 0.40)]
    loft(hoop, 0.013, 0.024, "plastic", hint=(0, 1, 0))
    for i in range(-2, 3):
        x = 0.079 * i
        top = 0.90 - 0.03 * (i / 2) ** 2
        loft([(x, 0.205, 0.40), (x, 0.262, 0.62),
              (x * 0.96, 0.322, top)], 0.028, 0.007,
             "plastic")
    part("place")

def stairs():
    """One flight goes down into the water. The same
    flight hangs from the ceiling, upside down."""
    r, sh = P.RS, P.SHAFT
    zc, zf = r["zc"], r["zf"]
    def to_shaft(u):               # the far wall is round
        dx = r["x1"] - u - sh["x"]
        return (sh["y"] - math.sqrt(sh["r"] ** 2 - dx * dx)
                - r["y1"] + 0.004)
    shell(r, south=[arch(PX - r["x0"], 2.4, 1.8, 0)],
          north=[arch(r["x1"] - PX, 2.4, 1.8, to_shaft,
                      sill=sh["zf"] - 0.002)],
          west=[niche((r["y1"] - r["y0"]) / 2, 2.4, 1.8)])
    xa, xb, y0 = r["x1"] - 1.8, r["x1"], r["y0"] + 0.45
    n, rise, run, h = 11, 0.18, 0.3, 0.9
    for way in (-1, 1):            # -1: the flight we know
        Z = (lambda z: z) if way < 0 else (lambda z: zc - z)
        for i in range(n + 1):
            top = zf + rise * min(i + 1, n)
            za, zb = sorted((Z(zf), Z(top)))
            ya = y0 + run * i
            yb = ya + run if i < n else r["y1"]   # landing
            box(xa, xb, ya, yb, za, zb, RUSTY,
                faces="xyZ" if way < 0 else "xyz")
        x = xa + 0.06
        tube([(x, y0 + 0.1, Z(zf + rise + h)),
              (x, y0 + run * n, Z(zf + rise * n + h)),
              (x, r["y1"] - 0.05, Z(zf + rise * n + h))],
             0.022)
        for i in (1, 4, 7, 10):    # posts, and their rust
            y, zt = y0 + run * (i + 0.5), zf + rise * (i + 1)
            tube([(x, y, Z(zt)), (x, y, Z(zt + h))], 0.016)
            kit.rust(xa, y, Z(zt), 0.07, 0.5, way)
    for x in (r["x0"] + 1.65, r["x0"] + 3.75):
        lamp(x, (r["y0"] + r["y1"]) / 2, 0.6, 1.2, zc,
             "stairs")

def shaft():
    """A round shaft open to a soft white sky, steps down
    into deep water, a slide coming out of the wall."""
    sh = P.SHAFT
    cx, cy, R, top, zf = (sh[k] for k in ("x", "y", "r",
                                          "top", "zf"))
    hw = R * math.asin(1.2 / R)
    door = dict(w=2 * hw, top=1.8, rise=1.195, sill=zf)
    hole = arch(R * math.radians(32), 1.3, 3.9, 1.6, n=16,
                sill=3.35, back=True, backmat="dark")
    wall(ring(cx, cy, R), -1.8, top,
         [dict(door, c=R * math.radians(270)),
          dict(door, c=R * math.radians(90)), hole], RUSTY)
    annulus(cx, cy, 3.3, R + 0.05, zf, mat=RUSTY)
    for i in range(6):             # round steps, going down
        r0, z = 3.3 - 0.3 * i, zf - 0.2 * i
        cyl(cx, cy, r0, z - 0.2, z, 96, RUSTY)
        annulus(cx, cy, r0 - 0.3 if i < 5 else 0.001, r0,
                z - 0.2, mat=RUSTY)
    annulus(cx, cy, R, R + 0.45, top)
    annulus(cx, cy, 0.001, R + 3, top + 2.5, 48, "L:sky")
    cyl(cx, cy, R + 3, top, top + 2.5, 48, "L:sky")
    z = zf - 0.004
    slab(PX - 1.2, PX + 1.2, P.RS["y1"], cy - R + 0.4, z)
    slab(PX - 1.2, PX + 1.2, cy + R - 0.4, P.RE["y0"], z)
    def pol(a, r, z):
        a = math.radians(a)
        return (cx + r * math.cos(a), cy + r * math.sin(a), z)
    slide(pol)
    for a in (236, 250):           # two rails down the steps
        tube(spline([pol(a, 3.05, -0.6), pol(a, 3.05, 0.5),
                     pol(a, 2.95, 0.62), pol(a, 2.75, 0.6),
                     pol(a, 1.55, -0.4), pol(a, 1.5, -0.55),
                     pol(a, 1.5, -1.6)], 6), 0.024)
        tube([pol(a, 2.2, -1.3), pol(a, 2.2, 0.08)], 0.02)
        kit.rust(*pol(a, 3.05, zf), 0.16, 0.3)
        kit.rust(*pol(a, 2.2, zf - 0.4), 0.13, 0.3)

def slide(pol):
    """A fibreglass chute winding down from a hole in the
    shaft wall. Rust has run down the tiles under it."""
    path = spline([pol(32, 5.6, 4.02), pol(32, 4.4, 3.94),
                   pol(36, 3.75, 3.82), pol(52, 3.38, 3.52),
                   pol(78, 3.25, 3.1), pol(108, 3.15, 2.62),
                   pol(138, 2.95, 2.1), pol(166, 2.6, 1.6),
                   pol(192, 2.2, 1.12), pol(212, 1.85, 0.74),
                   pol(226, 1.55, 0.52), pol(236, 1.3, 0.46)],
                  10)
    rr = 0.36
    bowl = [(rr * math.cos(a), rr * math.sin(a) + 0.1)
            for a in np.linspace(math.pi, 2 * math.pi, 14)]
    lip = [(-rr - 0.03, 0.2), (-rr, 0.2)]
    prof = lip + bowl + [(-a, b) for a, b in lip[::-1]]
    under = [(a * 1.045, b * 1.045 - 0.016) for a, b in prof]
    sweep(path, prof + under[::-1], "slide")
    for i in (34, 62, 88):         # thin posts in the water
        x, y, z = path[i]
        tube([(x, y, -1.7), (x, y, z - 0.25)], 0.038)
    kit.rust(*pol(32, P.SHAFT["r"], 3.4), 0.5, 1.5)
    kit.rust(*pol(26, P.SHAFT["r"], 3.5), 0.12, 2.6)

def last_room():
    """Rings spread on the water with nobody there. The
    way out is a door 2.5 times too big, left ajar; next
    to it, the same door at its proper size."""
    r, sh, K = P.RE, P.SHAFT, P.DOOR_K
    w = r["x1"] - r["x0"]
    def from_shaft(u):
        dx = r["x0"] + u - sh["x"]
        return (r["y0"] - sh["y"] + 0.004
                - math.sqrt(sh["r"] ** 2 - dx * dx))
    way_out = dict(c=r["y1"] - P.DOOR_Y, w=0.9 * K, depth=0,
                   top=2.1 * K, arch=False, sill=P.LEDGE)
    shell(r, south=[arch(PX - r["x0"], 2.4, 1.8, from_shaft,
                         sill=sh["zf"] - 0.002)],
          west=[way_out], north=[niche(w / 2)],
          east=[niche(w / 2)])
    for ax in (-1.8, 1.8):
        for ay in (-1.8, 1.8):
            lamp((r["x0"] + r["x1"]) / 2 + ax,
                 (r["y0"] + r["y1"]) / 2 + ay, 0.6, 1.2,
                 r["zc"], "ripples")
    x, y = r["x0"], P.DOOR_Y + 0.45 * K
    door(lambda a, o, z: (x + o, y - a, z), K, P.DOOR_AJAR,
         through=WT)
    door(lambda a, o, z: (x + o, 36.0 - a, z), 1.0)

def door(M, K, ajar=0.0, through=0.0):
    """A panelled door, K times 0.9 x 2.1 m: frame, leaf
    on three hinges, lever handle, a gap underneath.
    M(along, out, up) puts it in its wall."""
    w, h, f, th = 0.9 * K, 2.1 * K, 0.07 * K, 0.04 * K
    P_ = lambda p: M(*p)
    for o in ((0, 0.4 * f), (-through - 0.4 * f, -through)):
        box(-f, 0, *o, 0, h + f, "paint", P_)       # frame
        box(w, w + f, *o, 0, h + f, "paint", P_)
        box(-f, w + f, *o, h, h + f, "paint", P_)
        if not through:
            break
    a = math.radians(ajar)
    ca, sa = math.cos(a), math.sin(a)
    def L(p):                      # the leaf swings on u = w
        q, d, z = p
        return M(w - q * ca + d * sa, q * sa + d * ca, z)
    box(0, w - 0.02 * K, 0, th, 0.05 * K, h - 0.01,
        "paint", L)
    e = 0.012 * K                  # two raised panels a side
    for z0, z1 in ((0.2 * K, 0.95 * K), (1.08 * K, 1.95 * K)):
        for d0 in (-e, th):
            box(0.13 * K, w - 0.15 * K, d0, d0 + e, z0, z1,
                "paint", L)
    q, z = w - 0.1 * K, 1.0 * K
    for d0, sg in ((0, -1), (th, 1)):
        d1 = d0 + sg * 0.05 * K
        box(q - 0.03 * K, q + 0.03 * K,
            *sorted((d0, d0 + sg * 0.008 * K)),
            z - 0.09 * K, z + 0.09 * K, "steel", L) # plate
        tube([L((q, d0, z)), L((q, d1, z)),
              L((q - 0.14 * K, d1, z))], 0.011 * K) # lever
    if not ajar:                   # light under a shut door
        box(0, w, 0, 0.002, 0, 0.05 * K, "L:gap", P_,
            faces="Y")
    for z in (0.25 * K, 1.05 * K, 1.85 * K):         # hinges
        tube([L((0, -0.01, z - 0.05 * K)),
              L((0, -0.01, z + 0.05 * K))], 0.012 * K, n=8)

# ============================================== the surfaces
def tiles(name):
    """White 15 cm tiles in grey grout, no two alike."""
    m = kit.Mat(name)
    x, y, z = kit.position()
    u, v = kit.uv()                # metres along the wall
    px = kit.pixel()               # metres one pixel sees
    fu, fv = frac(u / TILE), frac(v / TILE)
    du = TILE * lo(fu, 1 - fu)     # how far to a joint
    dv = TILE * lo(fv, 1 - fv)
    joint = kit.joint(du, dv, px, P.GROUT)
    r1, r2, r3, r4 = kit.dice(u / TILE, v / TILE)
    lumpy, fine = noise(2.3), noise(9.0, detail=2, rough=0.65)
    tone = 0.965 + 0.07 * r1 + 0.08 * (noise(0.7) - 0.5)
    white = mix(0.5 * r4, WHITE, CREAM) * tone
    dark = clamp(1.6 * (lumpy - 0.42))   # joints gone dark
    grout = mix(dark, (0.40, 0.40, 0.385), (0.24, 0.24, 0.22))
    white, grout, dull, chip = wear(
        white, grout, z, u, v, fu, fv, r2, r3, lumpy, fine)
    if name == RUSTY:              # where steel meets tile
        white = mix(0.75 * rust_runs(x, y, z, fine), white,
                    RUST)
    col = mix(joint, white, grout)
    col = sunk(col, x, y, z)
    # relief: a rounded edge, a hair of tilt, a dip where
    # a corner has chipped; the wall itself not quite flat
    near = clamp(0.0025 / px)
    edge = clamp(1 - lo(du, dv) / 0.006) ** 2
    tilt = ((r2 - 0.5) * (fu - 0.5) + (r3 - 0.5) * (fv - 0.5))
    height = (-0.0011 * near * edge + 0.0016 * tilt
              + 0.006 * noise(0.7) - 0.0015 * near * chip)
    rough = lerp(joint, 0.05 + 0.07 * r3 + 0.05 * fine, 0.8)
    rough = lerp(hi(dull, chip), rough, 0.55)
    soft = kit.relief(height, soft=0.014)   # no sharp edges
    return m.surface(col, rough, soft)

def wear(white, grout, z, u, v, fu, fv, r2, r3, lumpy, fine):
    """Twenty years of standing water: a tide line, damp,
    runs down the walls, dull and chipped tiles."""
    up = gt(z, 0.0)                # above the water
    damp = up * clamp(1 - z / (0.06 + 0.45 * lumpy))
    tide = up * band(z, 0.07 + 0.10 * lumpy,
                     0.02 + 0.05 * fine)
    older = up * band(z, 0.34 + 0.22 * lumpy, 0.035)
    run = clamp(2.4 * (noise(1.0, (7 * u, 0.35 * v)) - 0.5))
    run = run * (1 - kit.is_floor())
    white = mix(0.30 * damp, white, (0.55, 0.56, 0.50))
    white = mix(0.24 * run, white, (0.60, 0.58, 0.50))
    white = mix(0.60 * tide + 0.22 * older, white, SCALE)
    grout = mix(0.8 * damp, grout, (0.17, 0.17, 0.13))
    dull = gt(r3, 0.9)             # one in ten is dull
    white = mix(0.10 * dull, white, (0.60, 0.60, 0.57))
    new = gt(r2, 0.03) * gt(0.06, r2)    # replaced later
    white = mix(0.5 * new, white, (0.88, 0.89, 0.90))
    chip = gt(r2, 0.986) * gt(0.1 + 0.2 * fine, fu + fv)
    white = mix(chip, white, (0.50, 0.45, 0.38))
    return white, grout, dull, chip

def rust_runs(x, y, z, fine):
    """Brown that has run from every bit of steel that
    touches a tile (kit.rust() marked the places)."""
    s = 0
    for ax, ay, az, r, run, way in kit.RUST:
        d2 = ((x - ax) ** 2 + (y - ay) ** 2) / r ** 2
        fall = (z - az) * way      # metres down the run
        s += (exp(-d2) * exp(-hi(fall, 0.0) / run)
              * gt(fall, -0.03))
    return clamp(s * (0.3 + 1.4 * fine))

def sunk(col, x, y, z):
    """Under the water line: turquoise by depth, and the
    moving net of light the surface throws."""
    T = kit.value("T")             # seconds
    under = gt(0.0, z)
    depth = hi(-1.0 * z, 0.0)
    # light goes down, then comes back up to the lens
    way = depth * (1.1 + 1 / hi(kit.looking_down(), 0.4))
    r, g, b = (exp(-k * way) for k in WATER)
    col = mix(under, col, col * (0.86, 0.97, 0.96))
    col = col * kit.V(kit.vec(r, g, b), True)
    # inside the last doorway everything goes dark
    col = col * exp(-1.4 * hi(y - P.HALL - 0.2, 0.0))
    floor = kit.is_floor()
    net = kit.picture(caustic_image(),
                      lerp(floor, x + y, x) / P.CAUSTIC_L,
                      lerp(floor, 1.6 * z - 0.04 * T, y)
                      / P.CAUSTIC_L)
    on_floor = under * 0.30 * clamp(1 - 0.3 * depth)
    on_wall = (gt(z, 0.0) * (1 - floor) * 0.035
               * exp(-1.6 * hi(z, 0.0)))
    light = (on_floor + on_wall) * (lo(net, 4.0) - 1)
    return col * (1 + light)

def caustic_image(t=None):
    """pool.caustic(t) as a picture the tiles can read."""
    import bpy
    im = (bpy.data.images.get("caustic") or
          bpy.data.images.new("caustic", 384, 384,
                              is_data=True,
                              float_buffer=True))
    if t is not None:
        c = P.caustic(t, 384)
        im.pixels.foreach_set(np.repeat(c, 4).ravel())
        im.update()
    return im

def flood():
    """Still water over everything: a window at our feet,
    a mirror further off."""
    m = kit.Mat("water")
    x, y, _ = kit.position()
    T = kit.value("T")             # seconds
    px = kit.pixel(flat_water=True)
    # calm in places, breathing a little in others
    calm = 0.25 + 0.75 * clamp(3 * noise(0.13, (x, y)) - 1.1)
    # a mirror at the far end of the hall, before the dark
    calm = calm * (1 - 0.88 * clamp((y - 16.0) / 5)
                   * gt(6.8, x))
    h, blur = 0, 0
    for kx, ky, amp, om, ph in P.WAVES:
        k = math.hypot(kx, ky)
        keep = clamp(2.5 / (k * px))   # too fine to see?
        h += amp * keep * sin(kx * x + ky * y - om * T + ph)
        blur += (1 - keep) * (amp * k) ** 2 / 2  # then blur
    h = 0.6 * calm * h + rings(x, y) + contact(x, y, T)
    n = kit.relief(h)
    rough = sqrt(1.4 * sqrt(blur))
    glass = kit.surface(1.0, rough, n, IOR=1.36,
                        Transmission_Weight=1.0)
    # more of a mirror at a low angle than real water is
    shine = 0.85 * kit.facing(n) ** 2.6
    wet = kit.blend(shine, glass, kit.mirror(rough, n))
    # lamp light and bounce light pass straight through
    ghost = hi(kit.ray("Is Shadow Ray"),
               kit.ray("Is Diffuse Ray"))
    return m.blend(ghost, wet, kit.clear((0.93, 0.97, 0.96)))

def rings(x, y):
    """Up to eight rings at once, spreading. render.py
    sets them from pool.ripple(t) for every frame."""
    h = 0
    for i in range(8):
        cx, cy, R, A = (kit.value("ring%d%s" % (i, c))
                        for c in "xyRA")
        dr = sqrt((x - cx) ** 2 + (y - cy) ** 2) - R
        h += (A * exp(-1.0 * (dr / P.RING_W) ** 2)
              * cos(dr * P.RING_K))
    return h

def contact(x, y, T):
    """Each foot of the chair dents the water a little
    and sends out small slow rings."""
    h = 0
    for i in range(4):
        fx = kit.value("foot%dx" % i)
        fy = kit.value("foot%dy" % i)
        r = sqrt((x - fx) ** 2 + (y - fy) ** 2)
        h += (0.0008 * cos(50 * r - 3.5 * T) * exp(r / -0.22)
              - 0.004 * exp(-1.0 * (r / 0.05) ** 2))
    return h

def tubes(name):
    """A ceiling panel of old tubes, no two the same age.
    Seen in a mirror it is only a soft glint."""
    m = kit.Mat(name)
    g = name[2:]
    kind = "row" if "row" in g else "room"
    kind = {"sky": "sky", "ripples": "dim", "gap": "gap"}.get(
        g, kind)
    level = kit.value("level", 1.0)    # the switch
    if kind in ("sky", "gap"):
        sky = (0.94, 0.985, 0.97)
        return m.glow(sky, level * LIGHT[kind])
    age = kit.island()
    col = mix(0.5 * age, (1.0, 0.985, 0.93), (1.0, 0.93, 0.8))
    u, v = kit.uv()
    d2 = (u - 0.5) ** 2 + (v - 0.5) ** 2
    glint = lerp(kit.ray("Is Glossy Ray"), 1.0,
                 0.30 * exp(-9.0 * d2))
    power = LIGHT[kind] * (0.85 + 0.2 * age)
    return m.glow(col, level * power * glint)

MATS = {}
def material(name):
    """Every surface in the place, made when first used."""
    if name in MATS:
        return MATS[name]
    rusty = dict(dirt=RUST, dirt_at=0.62, dirt_scale=9.0)
    if name in ("tile", RUSTY):
        m = tiles(name)
    elif name == "water":
        m = flood()
    elif name.startswith("L:"):
        m = tubes(name)
    elif name == "steel":
        m = kit.plain(name, (0.70, 0.71, 0.72), 0.25,
                      metal=1.0, grain=40.0, **rusty)
    elif name == "trim":
        m = kit.plain(name, (0.60, 0.61, 0.60), 0.45)
    elif name == "plastic":        # yellowed by the years
        m = kit.plain(name, (0.86, 0.85, 0.79), 0.42,
                      grain=300.0, dirt=(0.80, 0.73, 0.52),
                      dirt_at=0.42, dirt_scale=5.0, edge=2.0)
    elif name == "paint":
        m = kit.plain(name, (0.80, 0.80, 0.76), 0.35,
                      grain=25.0, dirt=(0.62, 0.58, 0.48),
                      dirt_at=0.55, dirt_scale=1.5, edge=2.5)
    elif name == "slide":
        m = kit.plain(name, (0.80, 0.77, 0.62), 0.24,
                      coat=0.5, grain=6.0,
                      dirt=(0.5, 0.4, 0.26), dirt_at=0.52,
                      dirt_scale=2.2, edge=3.0)
    else:
        m = kit.plain(name, (0.01, 0.01, 0.01), 0.9)
    MATS[name] = m
    return m

def build(col):
    """The whole place, once. Nothing in it moves but the
    chair, the water and the light."""
    kit.G.__init__(); kit.RUST.clear()
    hall(); chair_rooms(); chair(); stairs(); shaft()
    last_room()
    far = P.HALL + P.MOUTH_D + 2
    slab(-9, 34, -2, far, -2.2, "dark")
    slab(-9, 34, -2, far, 0.0, "water")
    return kit.G.objects(col, material)
