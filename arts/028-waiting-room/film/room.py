# room.py: a country station waiting room through one day, 32 s, looping.
# Not pixel art: a tiny 3D renderer in numpy. Boxes, cylinders and ellipsoids in
# world metres, one fixed camera, a sun that really moves, shadows through the
# window mullions, then every pixel becomes a soft round dot.
import hashlib, math, os, tempfile
import numpy as np
from PIL import Image, ImageDraw, ImageFont

W, H, CELL, LOOP = 270, 300, 4, 32.0
RX, RY, RZ = 7.0, 3.5, 6.0                 # the room: x left->right (east->west), y up, z towards the south wall
EYE = np.array([4.6, 1.55, -0.6])          # camera by the north wall, a little right of the middle
LOOK = np.array([2.6, 1.2, 6.0])           # looking at the door and the stove corner, a little down
FOV = 70.0
INF = 1e9

WOOD, DARK, PLASTER = (0.60, 0.39, 0.20), (0.21, 0.12, 0.065), (0.93, 0.83, 0.64)
HONEY, CEIL, LEG, CASE = (0.50, 0.27, 0.105), (0.56, 0.36, 0.19), (0.33, 0.19, 0.09), (0.38, 0.23, 0.11)
IRON, STEEL, BRASS = (0.05, 0.045, 0.045), (0.42, 0.44, 0.46), (0.78, 0.58, 0.25)
GREEN, INDIGO, RED = (0.12, 0.36, 0.13), (0.16, 0.20, 0.44), (0.72, 0.16, 0.13)
CAT, CLOCK, RUG, KETTLE = (4.25, 0.45, 3.68), (3.53, 2.76), (1.85, 2.85), (0.80, 0.77, 3.52)

# ---------------------------------------------------------------- geometry
PR = []                                    # every primitive: (kind, a, b, colour, tag, group)


def box(lo, hi, col, tag="", grp="in"):
    PR.append(("box", np.array(lo, float), np.array(hi, float), np.array(col, float), tag, grp))


def cyl(ax, c, r, hl, col, tag="", grp="in"):
    PR.append(("cyl", (ax, np.array(c, float)), (r, hl), np.array(col, float), tag, grp))


def ell(c, r, col, tag="", grp="in"):
    PR.append(("ell", np.array(c, float), np.array(r, float), np.array(col, float), tag, grp))


# openings the light can come through: (wall, u0, u1, v0, v1, panes across, panes up, bar width)
MULL = 0.07
SILL, HEAD = 0.95, 2.45
WIN = [("S", 0.35, 1.75, SILL, HEAD, 4, 3, MULL),      # south window A, by the stove corner
       ("S", 4.70, 5.95, SILL, HEAD, 4, 3, MULL),      # south window B, over the side bench
       ("W", 1.50, 3.30, SILL, HEAD, 4, 3, MULL),      # two west windows, out of frame on the right:
       ("W", 3.90, 5.70, SILL, HEAD, 4, 3, MULL)]      # the afternoon sun comes through these
# the sliding door: two wooden leaves on two tracks, the inner one left a little open
DX0, DX1, DTOP = 2.90, 4.16, 2.10          # the doorway
LEAF, STILE, AJAR = 0.67, 0.10, 0.40       # leaf width, the width of its frame, how far it stands open
PANEL, GLASS0, GLASS1, BAR = 0.95, 1.07, 1.98, 0.04      # solid wood below, two panes above
OLD = 0.72                                 # how much light the door's old glass lets through
LEAVES = [(DX0, RZ - 0.05), (DX1 - LEAF - AJAR, RZ - 0.10)]                # (left edge, depth of its track)
DOORC, LEAFC, PANELC = (0.24, 0.14, 0.07), (0.44, 0.27, 0.13), (0.66, 0.45, 0.23)


def doorway():
    """where light gets through the door: glass that no leaf's wood covers, and the open gap"""
    cuts = sorted({DX0, DX1} | {x + d for x, _ in LEAVES for d in (0, STILE, LEAF - STILE, LEAF)})
    for a, b in zip(cuts, cuts[1:]):
        m = (a + b) / 2
        over = [x for x, _ in LEAVES if x < m < x + LEAF]
        if not over:
            WIN.append(("S", a, b, 0.03, DTOP, 1, 1, 0.0))                     # the gap: open air
        elif all(x + STILE < m < x + LEAF - STILE for x in over):
            WIN.append(("S", a, b, GLASS0, GLASS1, 1, 2, BAR))                 # glass, one bar across


doorway()


def bench(x0, x1, z0, z1, legs, h=0.45):
    box((x0, h - 0.07, z0), (x1, h, z1), (0.78, 0.56, 0.31), "bench")
    box((x0 + 0.12, h - 0.16, z0 + 0.05), (x1 - 0.12, h - 0.07, z0 + 0.09), LEG)
    for x in legs:
        box((x, 0, z0 + 0.04), (x + 0.10, h - 0.07, z1 - 0.04), LEG)


def cushion(x, z, col=INDIGO):
    ell((x, 0.47, z), (0.25, 0.06, 0.20), col, "cushion", "deco")


def plant(x, y, z, s, tag, pot=(0.62, 0.30, 0.16)):
    """a pot and a few leafy blobs above it"""
    cyl(1, (x, y + 0.42 * s, z), 0.36 * s, 0.42 * s, pot, "pot")
    for dx, dy, dz, r in ((0, 1.5, 0, 0.75), (-0.5, 2.2, 0.2, 0.55), (0.5, 2.3, -0.2, 0.55), (0, 3.0, 0, 0.5)):
        ell((x + dx * s, y + dy * s, z + dz * s), (r * s, r * s * 1.1, r * s), GREEN, tag, "deco")


def shell():
    """floor, plank ceiling and beams, the walls and their openings, the sliding door, the ticket window"""
    box((-1, -0.2, -3), (RX + 1, 0, RZ), HONEY, "floor", "shell")
    box((-1, RY, -3), (RX + 1, RY + 0.1, RZ + 0.2), CEIL, "ceil", "shell")
    for z in (1.9, 4.3):                                                       # two big cross beams
        box((-0.2, RY - 0.26, z - 0.11), (RX + 1, RY, z + 0.11), DARK, "beam", "shell")
    for x in (1.2, 3.5, 5.8):                                                  # and three running south
        box((x - 0.07, RY - 0.14, -3), (x + 0.07, RY, RZ), DARK, "beam", "shell")
    box((-0.2, RY - 0.18, RZ - 0.07), (RX + 1, RY, RZ), DARK, "beam", "shell")
    box((0, RY - 0.18, -3), (0.07, RY, RZ), DARK, "beam", "shell")
    # south wall with its openings
    x0 = -0.2
    for u0, u1, v0, v1 in ((0.35, 1.75, SILL, HEAD), (DX0, DX1, 0.0, DTOP), (4.70, 5.95, SILL, HEAD)):
        box((x0, 0, RZ), (u0, RY, RZ + 0.16), PLASTER, "wall", "shell")
        if v0 > 0:
            box((u0, 0, RZ), (u1, v0, RZ + 0.16), PLASTER, "wall", "shell")
            box((u0 - 0.12, v0 - 0.06, RZ - 0.09), (u1 + 0.12, v0, RZ + 0.16), CASE, "sill", "shell")
            box((u0 - 0.09, v0, RZ - 0.04), (u0, v1 + 0.09, RZ + 0.16), CASE, "frame", "shell")
            box((u1, v0, RZ - 0.04), (u1 + 0.09, v1 + 0.09, RZ + 0.16), CASE, "frame", "shell")
            box((u0, v1, RZ - 0.04), (u1, v1 + 0.09, RZ + 0.16), CASE, "frame", "shell")
        box((u0, v1, RZ), (u1, RY, RZ + 0.16), PLASTER, "wall", "shell")
        x0 = u1
    box((x0, 0, RZ), (RX + 1, RY, RZ + 0.16), PLASTER, "wall", "shell")
    for wall, u0, u1, v0, v1, nu, nv, bar in WIN:                              # mullions
        if wall != "S" or bar != MULL:
            continue
        for i in range(1, nu):
            u = u0 + (u1 - u0) * i / nu
            box((u - MULL / 2, v0, RZ + 0.03), (u + MULL / 2, v1, RZ + 0.09), CASE, "frame", "shell")
        for j in range(1, nv):
            v = v0 + (v1 - v0) * j / nv
            box((u0, v - MULL / 2, RZ + 0.03), (u1, v + MULL / 2, RZ + 0.09), CASE, "frame", "shell")
    # the door: a heavy frame and lintel, a sill track on the floor, a mat, a little green sign
    box((DX0 - 0.11, 0, RZ - 0.15), (DX0, DTOP + 0.19, RZ + 0.16), DOORC, "frame", "shell")
    box((DX1, 0, RZ - 0.15), (DX1 + 0.11, DTOP + 0.19, RZ + 0.16), DOORC, "frame", "shell")
    box((DX0 - 0.11, DTOP, RZ - 0.17), (DX1 + 0.11, DTOP + 0.19, RZ + 0.16), DOORC, "frame", "shell")
    box((DX0, 0, RZ - 0.15), (DX1, 0.03, RZ + 0.16), STEEL, "track", "shell")
    box((DX0 + 0.12, 0, RZ - 1.05), (DX1 - 0.02, 0.012, RZ - 0.20), (0.50, 0.12, 0.10), "mat", "shell")
    box((3.30, DTOP + 0.035, RZ - 0.19), (3.76, DTOP + 0.155, RZ - 0.17), (0.10, 0.55, 0.30), "exit", "shell")
    for x, z in LEAVES:                                                        # each leaf, piece by piece
        for a, b in ((0, STILE), (LEAF - STILE, LEAF)):                        # stiles
            box((x + a, 0.03, z), (x + b, DTOP, z + 0.04), LEAFC, "doorleaf", "shell")
        for a, b in ((0.03, 0.17), (PANEL - 0.02, GLASS0), ((GLASS0 + GLASS1 - BAR) / 2, (GLASS0 + GLASS1 + BAR) / 2),
                     (GLASS1, DTOP)):                                          # rails and the glazing bar
            box((x + STILE, a, z), (x + LEAF - STILE, b, z + 0.04), LEAFC, "doorleaf", "shell")
        box((x + STILE, 0.17, z + 0.012), (x + LEAF - STILE, PANEL - 0.02, z + 0.03), PANELC, "panel", "shell")
        pull = x + (LEAF - STILE / 2 if z < RZ - 0.07 else STILE / 2)          # a brass pull on the leading stile
        box((pull - 0.025, 1.00, z - 0.004), (pull + 0.025, 1.24, z), BRASS, "pull", "shell")
    box((0, 0, RZ - 0.12), (0.12, RY, RZ), DARK, "post", "shell")              # corner post
    # east wall with the ticket window
    box((-0.16, 0, -3), (0, RY, 2.9), PLASTER, "wall", "shell")
    box((-0.16, 0, 4.3), (0, RY, RZ), PLASTER, "wall", "shell")
    box((-0.16, 0, 2.9), (0, 1.05, 4.3), PLASTER, "wall", "shell")
    box((-0.16, 1.95, 2.9), (0, RY, 4.3), PLASTER, "wall", "shell")
    box((-1.0, 0, 2.0), (-0.9, RY, 6.2), (0.42, 0.33, 0.22), "office", "shell")       # the office behind
    box((-0.9, 1.05, 3.7), (-0.5, 1.5, 4.2), (0.30, 0.20, 0.12), "", "shell")        # a desk shape in there
    box((-0.04, 0.98, 2.8), (0.34, 1.05, 4.4), WOOD, "counter")                # the little counter
    box((0, 0.6, 2.86), (0.26, 0.98, 2.92), LEG, "", "deco")
    box((0, 0.6, 4.28), (0.26, 0.98, 4.34), LEG, "", "deco")
    for a, b in (((0, 1.05, 2.82), (0.05, 2.02, 2.9)), ((0, 1.05, 4.3), (0.05, 2.02, 4.38)),
                 ((0, 1.95, 2.82), (0.05, 2.03, 4.38)), ((0, 1.48, 2.9), (0.03, 1.52, 4.3)),
                 ((0, 1.05, 3.58), (0.03, 1.95, 3.62))):
        box(a, b, CASE, "frame", "shell")


def walls():
    """what hangs on the walls: boards, a calendar, the clock, a glove on a peg, the shrine shelf"""
    box((0, 2.18, 2.95), (0.03, 2.95, 4.25), (0.90, 0.89, 0.84), "timetable", "shell")
    box((0, 1.95, 4.55), (0.03, 2.75, 5.0), (0.92, 0.90, 0.82), "notice", "shell")
    box((0, 1.25, 4.55), (0.03, 1.75, 4.9), (0.86, 0.80, 0.62), "note", "shell")
    box((0, 1.40, 5.15), (0.04, 2.50, 5.8), (0.50, 0.70, 0.90), "poster", "shell")
    box((2.0, 1.25, RZ - 0.03), (2.52, 2.2, RZ), (0.94, 0.92, 0.86), "calendar", "shell")
    box((2.05, 2.5, RZ - 0.03), (2.4, 2.95, RZ), (0.30, 0.42, 0.50), "picture", "shell")
    cyl(2, (CLOCK[0], CLOCK[1], RZ - 0.04), 0.31, 0.04, (0.93, 0.90, 0.80), "clock", "shell")
    box((4.33, 1.60, RZ - 0.035), (4.62, 1.68, RZ), LEG, "", "shell")           # the peg rail
    box((4.46, 1.56, RZ - 0.08), (4.49, 1.62, RZ), BRASS, "", "shell")
    ell((4.475, 1.36, RZ - 0.06), (0.075, 0.15, 0.035), (0.10, 0.09, 0.09), "glove", "deco")
    ell((4.54, 1.40, RZ - 0.06), (0.03, 0.07, 0.03), (0.10, 0.09, 0.09), "glove", "deco")   # its thumb
    box((4.95, 2.70, RZ - 0.32), (5.95, 2.74, RZ), LEG, "", "deco")             # the shrine shelf
    box((5.20, 2.74, RZ - 0.25), (5.70, 3.00, RZ - 0.03), (0.80, 0.62, 0.34), "shrine", "deco")
    box((5.10, 3.00, RZ - 0.31), (5.80, 3.06, RZ), DARK, "", "deco")
    box((5.28, 3.06, RZ - 0.22), (5.62, 3.13, RZ - 0.06), DARK, "", "deco")
    for x in (5.06, 5.84):
        cyl(1, (x, 2.81, RZ - 0.15), 0.035, 0.07, (0.95, 0.95, 0.92), "", "deco")       # two small vases
        ell((x, 2.93, RZ - 0.15), (0.05, 0.07, 0.05), GREEN, "", "deco")
    ell((5.45, 2.775, RZ - 0.29), (0.035, 0.035, 0.035), (0.95, 0.55, 0.10), "", "deco")  # an offering


def stove_corner():
    """cast-iron stove with a fire behind its window, kettle, firewood crate, tools, the braided rug"""
    ell((RUG[0], 0.0, RUG[1]), (1.10, 0.014, 0.72), (0.70, 0.30, 0.22), "rug", "deco")
    sx, sz = 0.85, 3.60
    box((sx - 0.50, 0, sz - 0.45), (sx + 0.50, 0.025, sz + 0.45), (0.36, 0.34, 0.33), "plate", "deco")
    box((sx - 0.30, 0.16, sz - 0.25), (sx + 0.30, 0.72, sz + 0.25), IRON, "stove")
    box((sx - 0.36, 0.72, sz - 0.31), (sx + 0.36, 0.77, sz + 0.31), (0.075, 0.07, 0.07), "stove")
    box((sx - 0.33, 0.13, sz - 0.28), (sx + 0.33, 0.17, sz + 0.28), (0.075, 0.07, 0.07), "stove")
    for dx in (-0.27, 0.21):
        for dz in (-0.25, 0.19):
            box((sx + dx, 0, sz + dz), (sx + dx + 0.06, 0.14, sz + dz + 0.06), IRON, "stove", "deco")
    box((sx - 0.22, 0.24, sz - 0.275), (sx + 0.22, 0.66, sz - 0.25), (0.085, 0.08, 0.08), "stove", "deco")   # its door
    cyl(1, (sx, (0.77 + RY) / 2, sz + 0.14), 0.065, (RY - 0.77) / 2, (0.085, 0.08, 0.085), "stove")           # the pipe
    box((sx - 0.17, 0.30, sz - 0.285), (sx + 0.17, 0.60, sz - 0.275), (1.0, 0.45, 0.12), "fire", "lamp")
    box((sx + 0.30, 0.30, sz - 0.12), (sx + 0.31, 0.56, sz + 0.12), (1.0, 0.45, 0.12), "fire2", "lamp")
    kx, ky, kz = KETTLE
    cyl(1, (kx, ky + 0.075, kz), 0.12, 0.075, BRASS, "kettle")
    ell((kx, ky + 0.15, kz), (0.105, 0.05, 0.105), BRASS, "kettle", "deco")
    box((kx + 0.11, ky + 0.06, kz - 0.02), (kx + 0.21, ky + 0.11, kz + 0.02), BRASS, "kettle", "deco")
    box((kx - 0.09, ky + 0.24, kz - 0.012), (kx + 0.09, ky + 0.265, kz + 0.012), DARK, "kettle", "deco")
    for x in (kx - 0.09, kx + 0.075):
        box((x, ky + 0.15, kz - 0.012), (x + 0.015, ky + 0.25, kz + 0.012), DARK, "kettle", "deco")
    box((0.08, 0, 2.72), (0.66, 0.32, 3.14), (0.34, 0.20, 0.09), "crate")       # firewood
    for y, xs in ((0.405, (0.18, 0.37, 0.56)), (0.565, (0.275, 0.465))):
        for x in xs:
            cyl(2, (x, y, 2.93), 0.092, 0.24, (0.17, 0.10, 0.06), "log", "deco")
    box((1.36, 0, 3.74), (1.58, 0.03, 3.90), IRON, "", "deco")                 # the tool stand
    for x in (1.40, 1.47, 1.54):
        cyl(1, (x, 0.40, 3.82), 0.016, 0.38, (0.10, 0.09, 0.09), "", "deco")
    box((1.36, 0.03, 3.80), (1.44, 0.17, 3.84), (0.10, 0.09, 0.09), "", "deco")  # a shovel blade
    box((1.37, 0.76, 3.80), (1.57, 0.79, 3.84), (0.10, 0.09, 0.09), "", "deco")


def furniture():
    """benches with cushions, the cat, the newspaper, the bookshelf, umbrellas, plants, the travel bag"""
    bench(3.0, 6.3, 4.45, 4.87, (3.2, 4.6, 6.0))
    bench(2.7, 6.6, 3.45, 3.90, (2.95, 4.6, 6.25))
    bench(1.0, 3.9, 1.10, 1.56, (1.3, 3.55))
    bench(4.78, 6.0, 5.40, 5.84, (4.9, 5.8))
    for x, z, col in ((3.15, 3.67, INDIGO), (5.35, 3.67, INDIGO), (6.05, 3.67, INDIGO), (3.55, 4.66, INDIGO),
                      (5.6, 4.66, RED), (2.25, 1.33, INDIGO), (2.95, 1.33, RED)):
        cushion(x, z, col)
    box((3.28, 0.45, 1.16), (3.78, 0.462, 1.50), (0.86, 0.84, 0.77), "paper", "deco")
    box((3.28, 0.462, 1.16), (3.78, 0.47, 1.33), (0.80, 0.78, 0.71), "paper", "deco")   # folded over
    cx, cy, cz = CAT                                                           # the cat, curled up
    ell((cx, cy + 0.15, cz), (0.36, 0.16, 0.21), (0.95, 0.48, 0.12), "cat")
    ell((cx - 0.33, cy + 0.12, cz - 0.11), (0.135, 0.12, 0.125), (0.95, 0.48, 0.12), "cathead")
    for x in (cx - 0.44, cx - 0.29):
        box((x, cy + 0.20, cz - 0.14), (x + 0.065, cy + 0.285, cz - 0.09), (0.95, 0.48, 0.12), "catear", "deco")
    ell((cx + 0.04, cy + 0.05, cz - 0.215), (0.29, 0.05, 0.05), (0.95, 0.48, 0.12), "cattail", "deco")
    # the bookshelf of free paperbacks, a pot of flowers on top
    box((1.05, 0, 5.62), (2.45, 0.95, 5.98), LEG, "shelf")
    box((1.02, 0.95, 5.59), (2.48, 0.99, 5.98), WOOD, "shelf")
    for y in (0.07, 0.52):
        box((1.10, y, 5.612), (2.40, y + 0.37, 5.63), (0.5, 0.5, 0.5), "books", "deco")
    plant(2.22, 0.99, 5.80, 0.13, "leafw", (0.90, 0.90, 0.92))
    box((1.25, 0.99, 5.70), (1.55, 1.07, 5.92), (0.30, 0.45, 0.60), "", "deco")  # a few books left lying
    # umbrella stand by the door
    cyl(1, (2.64, 0.25, 5.78), 0.125, 0.25, (0.90, 0.92, 0.95), "vase")
    for dx, dz, top, col in ((-0.05, 0.03, 0.98, RED), (0.05, 0.0, 0.92, (0.12, 0.16, 0.34)), (0.0, -0.05, 1.02, (0.85, 0.66, 0.15))):
        cyl(1, (2.64 + dx, (0.3 + top) / 2, 5.78 + dz), 0.032, (top - 0.3) / 2, col, "umbrella", "deco")
        box((2.61 + dx, top, 5.765 + dz), (2.71 + dx, top + 0.035, 5.795 + dz), LEG, "umbrella", "deco")
    # plants: the big one in the corner, pink flowers on a little cabinet, one hanging from a joist
    box((0.36, 0, 5.22), (0.80, 0.10, 5.66), LEG, "", "deco")
    plant(0.58, 0.10, 5.44, 0.42, "leafw", (0.90, 0.90, 0.92))
    box((4.32, 0, 5.62), (4.66, 0.72, 5.98), WOOD, "cabinet")
    plant(4.49, 0.72, 5.80, 0.14, "leafp")
    hx, hy, hz = 4.55, 2.72, 5.25
    box((hx - 0.008, hy, hz - 0.008), (hx + 0.008, RY, hz + 0.008), DARK, "", "deco")
    cyl(1, (hx, hy, hz), 0.13, 0.09, (0.80, 0.74, 0.62), "pot", "deco")
    for dx, dy, dz, r in ((0, 0.13, 0, 0.21), (-0.16, -0.05, 0.05, 0.12), (0.15, -0.12, -0.05, 0.11), (-0.10, -0.33, 0, 0.09),
                          (0.12, -0.42, 0.03, 0.08), (0.02, -0.22, -0.10, 0.10)):
        ell((hx + dx, hy + dy, hz + dz), (r, r * 1.25, r), GREEN, "leaf", "deco")
    # the travel bag on the side bench
    cyl(0, (5.42, 0.45 + 0.17, 5.62), 0.17, 0.31, (0.46, 0.25, 0.10), "bag")
    box((5.29, 0.78, 5.60), (5.55, 0.86, 5.635), (0.50, 0.30, 0.14), "", "deco")


def lights():
    """two green enamel pendants, the paper lantern, the vending machine"""
    for lx, ly, lz in LAMPS:
        box((lx - 0.008, ly + 0.2, lz - 0.008), (lx + 0.008, RY, lz + 0.008), DARK, "", "lamp")
        cyl(1, (lx, ly + 0.09, lz), 0.25, 0.025, (0.08, 0.34, 0.24), "shade", "lamp")
        cyl(1, (lx, ly + 0.16, lz), 0.12, 0.05, (0.08, 0.34, 0.24), "shade", "lamp")
        ell((lx, ly, lz), (0.075, 0.075, 0.075), (1.0, 0.78, 0.45), "bulb", "lamp")
    lx, ly, lz = LANT
    box((lx - 0.008, ly + 0.25, lz - 0.008), (lx + 0.008, RY, lz + 0.008), DARK, "", "lamp")
    ell((lx, ly, lz), (0.29, 0.26, 0.29), (0.98, 0.90, 0.74), "lantern", "lamp")
    for dy in (-0.26, 0.25):
        cyl(1, (lx, ly + dy, lz), 0.11, 0.025, DARK, "", "lamp")
    box((6.10, 0, 5.25), (6.85, 1.85, 5.90), (0.90, 0.92, 0.94), "vend")


def outdoors():
    """platform, track, the bank with its flower beds and white fence, fields, a name board, a lamp, trees"""
    box((-60, -0.9, RZ + 0.16), (60, 0, 9.0), (0.66, 0.63, 0.57), "plat", "out")
    box((-90, -1.25, 9.0), (90, -0.95, 12.6), (0.36, 0.31, 0.27), "gravel", "out")
    box((-90, -0.95, 10.1), (90, -0.82, 10.18), STEEL, "", "out")
    box((-90, -0.95, 11.5), (90, -0.82, 11.58), STEEL, "", "out")
    box((-300, -1.4, 12.6), (300, 0.40, 15.0), (0.30, 0.52, 0.20), "bank", "out")
    box((-300, 0.40, 12.9), (300, 0.98, 13.5), (0.25, 0.50, 0.20), "flowers", "out")
    box((-300, 0.40, 13.9), (300, 1.22, 13.95), (0.96, 0.96, 0.94), "fence", "out")
    box((-300, -1.4, 15.0), (300, 0.2, 400), (0.42, 0.62, 0.24), "field", "out")
    box((-0.75, 0, 7.6), (-0.68, 1.75, 7.67), DARK, "", "out")
    box((0.68, 0, 7.6), (0.75, 1.75, 7.67), DARK, "", "out")
    box((-0.8, 1.15, 7.6), (0.8, 1.75, 7.66), (0.94, 0.94, 0.90), "name", "out")
    px, pz = PLAMP[0], PLAMP[2]
    box((px - 0.04, 0, pz - 0.04), (px + 0.04, 2.5, pz + 0.04), (0.20, 0.25, 0.22), "", "out")
    cyl(1, (px, 2.42, pz - 0.14), 0.17, 0.02, (0.10, 0.22, 0.17), "shade", "out")
    ell((px, PLAMP[1], pz - 0.14), (0.07, 0.06, 0.07), (1.0, 0.85, 0.6), "plamp", "lamp")
    for x in (-7.0, 8.5):
        box((x, -1, 16.4), (x + 0.16, 5.6, 16.56), (0.25, 0.20, 0.16), "", "out")
        box((x - 0.6, 4.9, 16.44), (x + 0.76, 5.02, 16.52), (0.25, 0.20, 0.16), "", "out")
    for x, z, s in ((-9, 24, 0.8), (-1.5, 30, 0.9), (3.3, 22, 0.6), (11.5, 30, 1.0), (7.0, 26, 0.6)):
        cyl(1, (x, 0.6, z), 0.16 * s, 1.0, (0.28, 0.19, 0.12), "", "out")
        ell((x, 2.5 * s, z), (1.5 * s, 1.5 * s, 1.5 * s), (0.16, 0.42, 0.14), "tree", "out")
        ell((x + 0.7 * s, 3.3 * s, z), (1.0 * s, 1.0 * s, 1.0 * s), (0.20, 0.48, 0.16), "tree", "out")


LAMPS = [(1.10, 2.50, 3.10), (5.25, 2.62, 3.30)]       # the pendants
LANT = (3.75, 3.03, 3.90)                              # the paper lantern
PLAMP = (5.45, 2.34, 8.3)
STOVE = (0.95, 0.45, 3.10)                             # where the firelight seems to come from
VEND = (6.40, 1.30, 4.95)                              # and the vending machine's glow
for part in (shell, walls, stove_corner, furniture, lights, outdoors):
    part()
OCC = [p for p in PR if p[5] == "in"]      # the things that cast shadows inside the room
SOLID = [p for p in PR if p[5] != "lamp"]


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
    else:
        N = (P - a) / (b * b)
    return N / np.linalg.norm(N, axis=1, keepdims=True)


def fix(D):
    return np.where(np.abs(D) < 1e-7, 1e-7, D)


def shadowed(O, D, far, things=None):
    """is there something between each point O and the light in direction D?"""
    D = fix(D)
    out = np.zeros(len(O), bool)
    for pr in (OCC if things is None else things):
        out |= hit(pr, O, D) < far
    return out


def camera():
    f = LOOK - EYE
    f /= np.linalg.norm(f)
    r = np.cross([0, 1.0, 0], f)
    r /= np.linalg.norm(r)
    u = np.cross(f, r)
    return f, r, u, (W / 2) / math.tan(math.radians(FOV / 2))


def hash01(x):
    return np.modf(np.sin(x * 127.1 + 311.7) * 43758.5453)[0] % 1.0


# ---------------------------------------------------------------- the frozen picture
def gbuffer():
    """what the camera sees, once: for every pixel a point, a normal, a colour"""
    f, r, u, foc = camera()
    ys, xs = np.mgrid[0:H, 0:W]
    D = f + ((xs.ravel() + 0.5 - W / 2) / foc)[:, None] * r - ((ys.ravel() + 0.5 - H / 2) / foc)[:, None] * u
    D = fix(D / np.linalg.norm(D, axis=1, keepdims=True))
    O = np.broadcast_to(EYE, D.shape)
    T, ID = np.full(len(D), INF), np.full(len(D), -1)
    for k, pr in enumerate(PR):
        t = hit(pr, O, D)
        ID = np.where(t < T, k, ID)
        T = np.minimum(T, t)
    P = EYE + D * np.minimum(T, 500.0)[:, None]
    N, A = np.zeros_like(P), np.zeros_like(P)
    TAG = np.array([""] * len(P), dtype=object)
    for k, pr in enumerate(PR):
        m = ID == k
        if m.any():
            N[m], A[m], TAG[m] = normal(pr, P[m]), pr[3], pr[4]
    return D, T, P, N, paint(P, N, A, TAG), TAG


def pick(colours, k):
    """one of a few colours for each value of k in 0..1"""
    return np.array(colours)[np.clip((k * len(colours)).astype(int), 0, len(colours) - 1)]


SPINES = [(0.72, 0.20, 0.16), (0.20, 0.36, 0.62), (0.90, 0.80, 0.52), (0.24, 0.50, 0.30), (0.88, 0.56, 0.18),
          (0.50, 0.26, 0.48), (0.92, 0.90, 0.84), (0.16, 0.22, 0.36)]
BLOOMS = [(0.98, 0.42, 0.62), (0.98, 0.96, 0.92), (0.86, 0.26, 0.58), (1.0, 0.82, 0.25), (0.98, 0.60, 0.72)]


def paint(P, N, A, TAG):
    """procedural textures: planks, wainscot, book spines, the rug, the calendar, the clock face..."""
    A = A.copy()
    x, y, z = P.T
    cell = hash01(np.floor(x * 14) + np.floor(y * 14) * 7 + np.floor(z * 14) * 3)   # a speckle, 7 cm grain

    def frac(v):
        return np.modf(v)[0] % 1.0

    m = TAG == "floor"                                                # honey boards running east-west
    b = np.floor(z / 0.15)
    A[m] *= (0.74 + 0.44 * hash01(b) - 0.25 * (np.abs(z / 0.15 - b - 0.5) > 0.44)
             - 0.2 * (np.abs(frac(x / 2.3 + hash01(b + 9)) - 0.5) > 0.492))[m, None]
    A[m, 2] *= (0.8 + 0.4 * hash01(b + 3))[m]
    m = TAG == "wall"
    along = np.where(np.abs(N[:, 0]) > 0.5, z, x)
    low = m & (y < 1.0)                                               # wainscot below, cream plaster above
    A[low] = np.array(WOOD) * (0.72 + 0.34 * hash01(np.floor(along / 0.12)) - 0.3 * (frac(along / 0.12) < 0.1))[low, None]
    A[m & (y > 0.93) & (y < 1.0)] = CASE
    A[m & (y < 0.09)] = CASE
    A[m & (y > 1.0)] *= (0.96 + 0.05 * np.sin(along * 2.1 + y * 3.3))[m & (y > 1.0), None]
    m = TAG == "ceil"                                                 # planks between the beams
    A[m] *= (0.74 + 0.4 * hash01(np.floor(x / 0.2)) - 0.25 * (frac(x / 0.2) < 0.1))[m, None]
    m = (TAG == "bench") | (TAG == "counter") | (TAG == "shelf") | (TAG == "cabinet")
    A[m] *= (0.86 + 0.24 * hash01(np.floor(z / 0.15) + np.floor(y / 0.3) * 5))[m, None]
    m = TAG == "timetable"                                            # rows of departures, a blue foot
    ink = (frac(y / 0.075) < 0.55) & (frac(z / 0.065) < 0.7) & (hash01(np.floor(y / 0.075) * 13 + np.floor(z / 0.065) * 7) > 0.3)
    A[m & ink & (y > 2.36) & (y < 2.80) & (np.abs(z - 3.6) < 0.58)] = (0.16, 0.18, 0.28)
    A[m & (y < 2.30)] = (0.20, 0.36, 0.62)
    A[m & (y > 2.85)] = (0.20, 0.36, 0.62)
    m = TAG == "notice"
    A[m & (frac(y / 0.07) < 0.5) & (np.abs(z - 4.775) < 0.17) & (y < 2.52)] = (0.30, 0.30, 0.36)
    A[m & (y > 2.58)] = (0.74, 0.20, 0.14)
    m = TAG == "note"
    A[m & (frac(y / 0.06) < 0.4) & (np.abs(z - 4.725) < 0.12)] = (0.35, 0.30, 0.28)
    m = TAG == "poster"                                               # a mountain over blossom
    A[m & ((y - 1.85) < 0.42 - 1.3 * np.abs(z - 5.45))] = (0.93, 0.95, 0.98)
    A[m & ((y - 1.85) < 0.22 - 1.3 * np.abs(z - 5.45))] = (0.36, 0.48, 0.66)
    A[m & (y < 1.85 + 0.05 * np.sin(z * 19))] = (0.96, 0.62, 0.72)
    A[m & (y < 1.58)] = (0.30, 0.52, 0.26)
    A[m & ((np.abs(z - 5.475) > 0.29) | (np.abs(y - 1.95) > 0.51))] = (0.95, 0.93, 0.88)
    m = TAG == "calendar"                                             # a picture, a red band, the days
    A[m & (y > 1.76)] = (0.52, 0.74, 0.92)
    A[m & (y > 1.76) & (y < 1.98 + 0.06 * np.sin(x * 14))] = (0.30, 0.56, 0.26)
    A[m & (y > 1.76) & (y < 1.86)] = (0.95, 0.78, 0.30)
    A[m & (y > 1.69) & (y < 1.76)] = (0.78, 0.18, 0.14)
    A[m & (y < 1.66) & (y > 1.30) & (frac(y / 0.065) < 0.45) & (frac((x - 2.03) / 0.068) < 0.5) & (np.abs(x - 2.26) < 0.23)] = (0.25, 0.25, 0.30)
    m = TAG == "picture"
    A[m & (y < 2.70 + 0.08 * np.sin(x * 11))] = (0.80, 0.70, 0.45)
    A[m & ((np.abs(x - 2.225) > 0.145) | (np.abs(y - 2.725) > 0.195))] = DARK
    m = TAG == "books"                                                # spines of many colours and heights
    k = np.floor(x / 0.048)
    row = np.where(y > 0.5, y - 0.52, y - 0.07) / 0.37
    A[m] = (pick(SPINES, hash01(k * 1.7 + (y > 0.5) * 31)) * (0.85 + 0.15 * (frac(row * 3.0) > 0.15))[:, None])[m]
    A[m & ((row > 0.62 + 0.36 * hash01(k + (y > 0.5) * 17)) | (frac(x / 0.048) < 0.12))] = (0.07, 0.045, 0.03)
    m = (TAG == "clock") & (N[:, 2] < -0.5)
    rr = np.hypot(x - CLOCK[0], y - CLOCK[1])
    A[m & (rr > 0.262)] = (0.10, 0.08, 0.06)
    ang = np.arctan2(x - CLOCK[0], y - CLOCK[1]) / (2 * math.pi) * 12
    A[m & (rr > 0.20) & (rr < 0.245) & (np.abs(ang - np.round(ang)) < 0.09)] = (0.15, 0.13, 0.12)
    m = TAG == "shrine"
    A[m & (np.abs(x - 5.45) < 0.11) & (y < 2.95)] = (0.90, 0.68, 0.22)
    A[m & (np.abs(x - 5.45) < 0.012)] = DARK
    m = TAG == "rug"                                                  # braided: ring after ring of rag
    rr = np.hypot((x - RUG[0]) / 1.10, (z - RUG[1]) / 0.72)
    ring = np.floor(rr * 10)
    twist = hash01(np.floor(np.arctan2(z - RUG[1], x - RUG[0]) * (6 + 4 * ring)) + ring * 7)
    A[m] = (pick([(0.74, 0.24, 0.17), (0.22, 0.30, 0.54), (0.90, 0.82, 0.62), (0.30, 0.48, 0.32), (0.86, 0.60, 0.22),
                  (0.90, 0.82, 0.62)], hash01(ring * 1.31 + 0.2)) * (0.78 + 0.3 * twist)[:, None])[m]
    m = TAG == "cushion"                                              # a scatter of small white flowers
    A[m & (np.hypot(frac(x / 0.10) - 0.5, frac(z / 0.10) - 0.5) < 0.24)] = (0.93, 0.92, 0.90)
    m = TAG == "paper"
    A[m & (frac(z / 0.04) < 0.5) & (frac(x / 0.25) < 0.86)] = (0.48, 0.47, 0.45)
    A[m & (x > 3.56) & (x < 3.74) & (z > 1.36) & (z < 1.47)] = (0.35, 0.36, 0.38)
    m = TAG == "cat"                                                  # white, with an orange saddle and faint stripes
    A[m] *= (0.88 + 0.12 * np.sign(np.sin(x * 55)))[m, None]
    A[m & ((np.abs(x - CAT[0] - 0.08) > 0.17 + 0.03 * np.sin(z * 40)) | (y < CAT[1] + 0.15))] = (0.98, 0.96, 0.90)
    m = TAG == "cathead"                                              # an orange cap between the ears
    A[m & ((y < CAT[1] + 0.15) | (np.abs(x - CAT[0] + 0.33) < 0.022))] = (0.98, 0.96, 0.90)
    m = TAG == "cattail"
    A[m & (x < CAT[0] - 0.16)] = (0.98, 0.96, 0.90)
    m = TAG == "crate"
    A[m] *= (0.62 + 0.38 * (frac(y / 0.11) < 0.74))[m, None]
    m = (TAG == "log") & (np.abs(N[:, 2]) > 0.5)                      # the sawn ends
    A[m] = np.array([0.90, 0.70, 0.44]) * (0.85 + 0.3 * cell[m, None])
    m = TAG == "vase"                                                 # blue on white
    A[m & (np.sin(np.arctan2(z - 5.78, x - 2.64) * 5 + y * 20) > 0.45) & (y > 0.08) & (y < 0.42)] = (0.20, 0.34, 0.70)
    m = TAG == "bag"
    A[m & (np.abs(np.abs(x - 5.42) - 0.15) < 0.028)] = (0.80, 0.60, 0.30)
    A[m & (np.abs(N[:, 0]) > 0.5)] = (0.32, 0.17, 0.07)
    m = TAG == "lantern"                                              # its bamboo ribs
    A[m] *= (0.86 + 0.14 * (frac(y / 0.065) < 0.7))[m, None]
    m = (TAG == "leaf") | (TAG == "leafw") | (TAG == "leafp") | (TAG == "tree")
    A[m] *= (0.62 + 0.75 * cell)[m, None]
    A[(TAG == "leafw") & (cell > 0.80)] = (0.98, 0.97, 0.92)
    A[(TAG == "leafp") & (cell > 0.55)] = (0.98, 0.42, 0.60)
    m = TAG == "vend"                                                 # a lit case of bottles, a panel, a slot
    f = m & (N[:, 2] < -0.5)
    A[f & (y > 1.72)] = (0.80, 0.16, 0.13)
    case = f & (y > 0.92) & (y < 1.68) & (x > 6.16) & (x < 6.79)
    A[case] = (0.80, 0.92, 1.0)
    shelf = np.floor((y - 0.92) / 0.19)
    A[case & (frac((y - 0.92) / 0.19) > 0.2) & (frac((y - 0.92) / 0.19) < 0.85) & (frac((x - 6.16) / 0.075) < 0.66)] = \
        pick(BLOOMS + SPINES[:5], hash01(np.floor((x - 6.16) / 0.075) * 3.1 + shelf * 17))[
            case & (frac((y - 0.92) / 0.19) > 0.2) & (frac((y - 0.92) / 0.19) < 0.85) & (frac((x - 6.16) / 0.075) < 0.66)]
    A[f & (y > 0.44) & (y < 0.84) & (x > 6.16) & (x < 6.79)] = (0.22, 0.46, 0.78)
    A[f & (y > 0.10) & (y < 0.30) & (x > 6.20) & (x < 6.75)] = (0.07, 0.07, 0.09)
    A[m & (N[:, 0] < -0.5) & (np.abs(y - 1.0) < 0.3)] = (0.22, 0.46, 0.78)
    m = TAG == "panel"                                                # the door's lower boards
    A[m] *= (0.86 + 0.2 * hash01(np.floor(x / 0.095) + 40))[m, None]
    A[m & (frac(x / 0.095) < 0.10)] *= 0.6
    m = TAG == "mat"
    A[m & ((np.abs(x - (DX0 + DX1 + 0.10) / 2) > 0.47) | (np.abs(z - RZ + 0.625) > 0.37))] = (0.30, 0.24, 0.14)
    m = TAG == "exit"                                                 # a running figure, more or less
    A[m & (np.abs(x - 3.44) < 0.05) & (np.abs(y - DTOP - 0.095) < 0.045)] = (0.92, 0.95, 0.90)
    A[m & (x > 3.60) & (x < 3.72) & (np.abs(y - DTOP - 0.095) < 0.02)] = (0.92, 0.95, 0.90)
    # outside
    m = TAG == "plat"
    A[m & (z > 8.35) & (z < 8.5)] = (0.92, 0.76, 0.18)                # the yellow line
    m = TAG == "name"
    A[m & (np.abs(y - 1.30) < 0.035)] = (0.15, 0.40, 0.28)
    A[m & (np.abs(y - 1.52) < 0.07) & (np.abs(x) < 0.5) & (frac(x / 0.2) < 0.7)] = (0.12, 0.12, 0.16)
    m = TAG == "flowers"                                              # beds of pink, white and yellow
    k = hash01(np.floor(x / 0.22) * 1.3 + np.floor(y / 0.19) * 7.7 + np.floor(z / 0.3))
    A[m & (k > 0.30)] = pick(BLOOMS, (k[m & (k > 0.30)] - 0.30) / 0.70)
    m = TAG == "fence"                                                # pickets, with the field between them
    A[m & (frac(x / 0.34) > 0.55) & (np.abs(y - 1.06) > 0.05) & (np.abs(y - 0.62) > 0.05)] = (0.36, 0.56, 0.24)
    m = TAG == "field"                                                # paddies and their dykes
    A[m] *= (0.80 + 0.4 * hash01(np.floor(x / 14) + np.floor(z / 22) * 5))[m, None]
    return A


def pointlight(S, P, N, down=False):
    """a lamp that never moves: its light on every pixel, shadows and all, worked out once"""
    L = S - P
    d = np.linalg.norm(L, axis=1)
    L = L / d[:, None]
    e = np.clip((N * L).sum(1), 0, 1) / (0.3 + d * d)
    if down:
        e *= np.clip(0.12 + (S[1] + 0.05 - P[:, 1]) / d * 2.5, 0.12, 1)       # under an enamel shade
    m = e > 1e-4
    e[m] *= ~shadowed(P[m] + N[m] * 4e-3, L[m], d[m] - 0.12, SOLID)
    return e


def skylight(P, N):
    """soft daylight from the windows: rays from every pixel to a grid of spots on the glass"""
    e = np.zeros(len(P))
    for wall, u0, u1, v0, v1, nu, nv, bar in WIN:
        for i in range(nu + 1):
            for j in range(nv):
                u = np.full(len(P), u0 + (u1 - u0) * (i + 0.5) / (nu + 1))
                v = np.full(len(P), v0 + (v1 - v0) * (j + 0.5) / nv)
                S = np.stack([u, v, np.full(len(P), RZ)], 1) if wall == "S" else np.stack([np.full(len(P), RX), v, u], 1)
                L = S - P
                d = np.linalg.norm(L, axis=1) + 1e-6
                L /= d[:, None]
                g = np.clip((N * L).sum(1), 0, 1) * np.abs(L[:, 2] if wall == "S" else L[:, 0]) / (0.5 + d * d)
                g *= ~shadowed(P + N * 4e-3, L, d - 0.02)
                e += g * (u1 - u0) * (v1 - v0) / ((nu + 1) * nv)
    return e


def occlusion(P, N, rng, n=24, reach=0.55):
    """soft dark in the corners: short random rays from every pixel, count how many escape"""
    free = np.zeros(len(P))
    for _ in range(n):
        d = rng.normal(size=P.shape)
        d /= np.linalg.norm(d, axis=1, keepdims=True)
        d = fix(d * np.sign((d * N).sum(1))[:, None] * 0.75 + N * 0.5)
        d /= np.linalg.norm(d, axis=1, keepdims=True)
        free += ~shadowed(P + N * 4e-3, d, reach, SOLID)
    return free / n


def bake():
    key = hashlib.md5(open(os.path.abspath(__file__), "rb").read()).hexdigest()[:12]
    path = os.path.join(tempfile.gettempdir(), f"waiting-room-{key}.npz")
    if os.path.exists(path):
        z = np.load(path, allow_pickle=True)
        return [z[k] for k in z.files]
    rng = np.random.default_rng(3)
    D, T, P, N, A, TAG = gbuffer()
    ins = (P[:, 2] < RZ + 1e-3) & (T < INF)
    pend = sum(pointlight(np.array(s), P, N, True) for s in LAMPS)
    lant = pointlight(np.array(LANT), P, N)
    stove = pointlight(np.array(STOVE), P, N)
    vend = pointlight(np.array(VEND), P, N)
    plamp = pointlight(np.array(PLAMP) - (0, 0.1, 0.14), P, N, True)
    sky = np.where(ins, skylight(P, N), 0)
    ao = occlusion(P, N, rng)
    body = [p for p in PR if p[4] == "cat"][0]                     # the cat with its lungs full: the pixels it gains
    rim = (hit(("ell", body[1], body[2] + (0.0, 0.035, 0.012)), EYE, D) < T) & (TAG != "cat")
    out = [D, T, P, N, A, TAG, ins, pend, lant, stove, vend, plamp, sky, ao, rim]
    np.savez(path, *out)
    return out


D, T, P, N, ALB, TAG, INS, PEND, LANTL, STOVEL, VENDL, PLAMPL, SKYL, AO, RIM = bake()
OUTS = ~INS & (T < INF)                    # pixels that look at the platform and beyond
VOID = T >= INF                            # pixels that look at the sky and the mountains
FAR = VOID | (P[:, 2] > 9.3)               # pixels a passing train could cover
GLASS = ~INS & (EYE[2] + D[:, 2] * np.minimum(T, 500) > RZ + 0.2) & (D[:, 2] > 0)
XDOOR = EYE[0] + D[:, 0] * (RZ - 0.08 - EYE[2]) / D[:, 2]                      # where each ray crosses the door's plane
GLASS &= (XDOOR < DX1 - AJAR) | (XDOOR > DX1)                                  # no glass in the open gap
DOORG = GLASS & (XDOOR > DX0) & (XDOOR < DX1)                                  # the door's own old panes
PHI, TANE = np.arctan2(D[:, 0], D[:, 2]), D[:, 1] / np.hypot(D[:, 0], D[:, 2])
RIDGE1 = 0.052 + 0.022 * np.sin(2.3 * PHI + 0.4) + 0.014 * np.sin(6.1 * PHI + 1.7) + 0.005 * np.sin(17 * PHI)
RIDGE2 = 0.020 + 0.009 * np.sin(3.7 * PHI + 2.0) + 0.006 * np.sin(11 * PHI + 1.0)
STAR = hash01(np.arange(W * H) * 0.731) > 0.965
CLOCKF = (TAG == "clock") & (N[:, 2] < -0.5) & (np.hypot(P[:, 0] - CLOCK[0], P[:, 1] - CLOCK[1]) < 0.25)
FIRE, FIRE2, BULB, PBULB = [np.flatnonzero(TAG == k) for k in ("fire", "fire2", "bulb", "plamp")]
PAPER, EXIT, OFFICE = [np.flatnonzero(TAG == k) for k in ("lantern", "exit", "office")]
CASEG = np.flatnonzero((TAG == "vend") & (N[:, 2] < -0.5) & (P[:, 1] > 0.92) & (P[:, 1] < 1.68) & (P[:, 0] > 6.16))
FLOOR = np.flatnonzero((TAG == "floor") & INS)
WAX = 0.55 + 0.45 * hash01(np.floor(P[:, 2] / 0.15) + 5)                        # some boards shine more than others
RIM = np.flatnonzero(RIM)
RIM = RIM[(TAG[np.minimum(RIM + W, W * H - 1)] == "cat") | (TAG[np.minimum(RIM + W, W * H - 1)] == "cathead")]
JIT = np.random.default_rng(5).random(W * H)
HALF = (np.arange(H)[::2, None] * W + np.arange(W)[None, ::2]).ravel()        # every other pixel, for the beams
FONT = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf", 9)


# ---------------------------------------------------------------- the day
def smooth(a, b, x):
    x = np.clip((x - a) / (b - a), 0, 1)
    return x * x * (3 - 2 * x)


def mix(a, b, k):
    return np.asarray(a, float) * (1 - k) + np.asarray(b, float) * k


def hour(t):
    """film seconds -> clock hours. Daylight gets most of the reel, the small hours go by fast."""
    return float(np.interp(t % LOOP, [0, 0.8, 10.5, 19.5, 21.2, 26.4, 27.6, 31.0, 32.0],
                           [6.1, 6.5, 12.0, 17.5, 18.4, 19.5, 21.2, 28.8, 30.1]))


def aim(az, el):
    az, el = math.radians(az), math.radians(el)
    return np.array([math.sin(az) * math.cos(el), math.sin(el), math.cos(az) * math.cos(el)])


def azimuth(d):
    """the sun's compass angle from due south: it lingers in the south all morning,
    then swings round to the west windows and sets a little north of west"""
    x = 2 * min(max(d, 0.0), 1.0) - 1
    return -80.0 * (-x) ** 1.5 if x < 0 else 96.0 * x ** 0.85


def sun(h):
    """where the sun is (or the moon, once it is down), and what colour its light has"""
    d = (h - 6.5) / 11.0
    if 0 <= d <= 1:
        el = 27.0 * math.sin(math.pi * d)
    else:
        el = -35.0 * math.sin(math.pi * ((h - 17.5) % 24) / 13.0)
    L = aim(azimuth(d), max(el, 0.0))
    low = mix((1.0, 0.62, 0.30), (1.0, 0.36, 0.10), d > 0.5)       # gold at sunrise, orange at sunset
    C = mix(low, (1.0, 0.93, 0.80), smooth(4, 34, el) ** 1.5) * 5.0 * smooth(-0.6, 5, el)
    m = ((h - 20.2) % 24) / 8.8
    elm = 40.0 * math.sin(math.pi * m) if m < 1 else -10.0
    if el < -0.6 and elm > 0:                                      # the moon takes over the same code
        L, C = aim(-58 + 120 * m, elm), np.array([0.30, 0.42, 0.75]) * 0.42 * smooth(0, 8, elm)
    return el, elm, L, C


def sky(h, el, Lsun):
    """the colours of the air: zenith, horizon, and the light the sky itself gives"""
    day, dusk = smooth(-9, 7, el), math.exp(-(el / 8.0) ** 2)
    warm = mix((1.0, 0.55, 0.45), (1.0, 0.40, 0.12), h > 12)
    zen = mix((0.006, 0.010, 0.035), (0.16, 0.34, 0.72), day) + dusk * np.array([0.10, 0.05, 0.12])
    hor = mix((0.015, 0.022, 0.060), (0.62, 0.76, 0.95), day) * (1 - 0.5 * dusk) + dusk * warm * 0.75
    return zen, hor, zen * 0.6 + hor * 0.5


def through_windows(P, L):
    """how much of a light in direction L reaches each point P through the window panes (0..1),
    and how far away the glass is. The mullions are what make the pattern on the floor."""
    vis, far = np.zeros(len(P)), np.full(len(P), INF)
    for wall, u0, u1, v0, v1, nu, nv, bar in WIN:
        a, plane = (2, RZ) if wall == "S" else (0, RX)
        la = L[..., a]
        if np.ndim(la) == 0 and la <= 1e-4:
            continue
        s = (plane - P[:, a]) / np.maximum(la, 1e-4)
        u, v = P[:, 2 - a] + s * L[..., 2 - a], P[:, 1] + s * L[..., 1]
        pu, pv = (u1 - u0) / nu, (v1 - v0) / nv
        fu, fv = (u - u0) / pu, (v - v0) / pv
        soft = 0.010 + 0.0045 * s                                  # the shadow edge softens with distance
        du = (0.5 - np.abs(fu - np.floor(fu) - 0.5)) * pu - bar / 2
        dv = (0.5 - np.abs(fv - np.floor(fv) - 0.5)) * pv - bar / 2
        c = np.clip(du / soft + 0.5, 0, 1) * np.clip(dv / soft + 0.5, 0, 1) * ((fu > 0) & (fu < nu) & (fv > 0) & (fv < nv))
        c *= OLD if bar == BAR else 1.0
        far = np.where(c > vis, s, far)
        vis = np.maximum(vis, c)
    return vis, far


def sunlight(L, pts=None):
    """direct light on every pixel in the room: Lambert, through the windows, behind the furniture"""
    pts = np.flatnonzero(INS) if pts is None else pts
    Lp = L if L.ndim == 1 else L[pts]
    ndl = (N[pts] * Lp).sum(1)
    k = ndl > 0.0
    pts, ndl, Lp = pts[k], ndl[k], (Lp if L.ndim == 1 else Lp[k])
    vis, far = through_windows(P[pts] + N[pts] * 4e-3, Lp)
    k = vis > 0.01
    kk = np.flatnonzero(k)
    blocked = shadowed(P[pts[kk]] + N[pts[kk]] * 4e-3, Lp if L.ndim == 1 else Lp[kk], far[kk])
    vis[kk[blocked]] = 0
    out = np.zeros(W * H)
    out[pts] = vis * ndl
    return out


def sheen(glow):
    """the floor is waxed: each floor pixel's mirror ray asks the windows too, and shows their light"""
    i = FLOOR
    R = D[i] * (1, -1, 1)
    vis, far = through_windows(P[i] + (0, 4e-3, 0), R)
    k = np.flatnonzero(vis > 0.01)
    vis[k[shadowed(P[i[k]] + (0, 4e-3, 0), R[k], far[k])]] = 0
    return (vis * (0.05 + 0.75 * (1 - R[:, 1]) ** 4) * WAX[i])[:, None] * glow


def shafts(L, lamp=None):
    """sunbeams hanging in the air: march along every other pixel's ray, ask the windows each step
    (lamp: a point light outside instead of the sun, for the train)"""
    d = D[HALF]
    reach = np.minimum(np.minimum(T[HALF], (RZ - EYE[2]) / np.maximum(d[:, 2], 1e-3)), 9.0)
    acc = np.zeros(len(d))
    for i in range(10):
        s = reach * (i + JIT[HALF]) / 10
        p = EYE + d * s[:, None]
        if lamp is None:
            acc += through_windows(p, L)[0]
        else:
            l = lamp - p
            far = np.linalg.norm(l, axis=1)
            l /= far[:, None]
            acc += through_windows(p, l)[0] * (0.10 + 0.90 * np.clip(l[:, 0], 0, 1) ** 2) * 220.0 / (8.0 + far * far)
    a = (acc / 10 * reach).reshape(H // 2, W // 2)
    a = (a + np.roll(a, 1, 0) + np.roll(a, -1, 0) + np.roll(a, 1, 1) + np.roll(a, -1, 1)) / 5      # calm the sampling noise
    im = Image.fromarray(a.astype(np.float32))
    return np.asarray(im.resize((W, H), Image.BILINEAR)).ravel()


def motes(t, L, C, img):
    """dust: a few hundred specks drifting on slow sine paths, shining only where the sun is"""
    rng = np.random.default_rng(11)
    n = 900
    base = rng.random((n, 3)) * (RX - 0.4, 2.6, RZ + 0.4) + (0.2, 0.15, -0.6)
    ph, k = rng.random((n, 3)) * 6.283, rng.integers(1, 4, (n, 3))
    p = base + 0.28 * np.sin(2 * math.pi * k * t / LOOP + ph) * (1, 0.6, 1)
    f, r, u, foc = camera()
    v = p - EYE
    zc = v @ f
    px, py = W / 2 + foc * (v @ r) / zc, H / 2 - foc * (v @ u) / zc
    ok = (zc > 0.3) & (px >= 0) & (px < W - 1) & (py >= 0) & (py < H - 1)
    i = (py.astype(int) * W + px.astype(int))[ok]
    lit = through_windows(p[ok], L)[0] * (np.linalg.norm(v[ok], axis=1) < T[i])
    tw = 0.6 + 0.4 * np.sin(2 * math.pi * 26 * t / LOOP + ph[ok, 0] * 9)
    np.add.at(img, i, (lit * tw * 0.50 / (0.5 + 0.12 * zc[ok]))[:, None] * (C * 0.5 + C.max() * 0.2))
    return int((lit > 0.5).sum())


def steam(t, img, light):
    """the kettle: a thread of puffs rising off the spout, widening and thinning as they go"""
    rng = np.random.default_rng(23)
    n = 34
    age = (t * 20 / LOOP + rng.random(n)) % 1.0
    p = np.array(KETTLE) + (0.21, 0.12, 0.0) + np.stack([0.10 * age * np.sin(age * 5 + rng.random(n) * 6.283) + 0.04 * age,
                                                 0.75 * age ** 0.8, 0.10 * age * np.cos(age * 4 + rng.random(n) * 6.283)], 1)
    f, r, u, foc = camera()
    v = p - EYE
    zc = v @ f
    px, py = (W / 2 + foc * (v @ r) / zc).astype(int), (H / 2 - foc * (v @ u) / zc).astype(int)
    for dx, dy, w in ((0, 0, 1.0), (1, 0, 0.6), (0, -1, 0.6), (-1, 0, 0.6), (0, 1, 0.4)):
        np.add.at(img, (py + dy) * W + px + dx, (w * 0.55 * (1 - age) ** 1.2)[:, None] * light)


def train(t):
    """the evening train: where its nose is (x, metres) while it is in the station, else None"""
    if 21.3 <= t < 23.6:
        return -9.0 + 60.0 * (1 - (t - 21.3) / 2.3) ** 2.4        # braking in from the west
    if 23.6 <= t < 24.7:
        return -9.0                                               # standing at the platform
    if 24.7 <= t < 26.6:
        return -9.0 - 70.0 * ((t - 24.7) / 1.9) ** 2.2            # pulling out
    return None


def draw_train(xf, img, amb):
    """the train itself, ray-traced as one long box behind whatever stands on the platform"""
    idx = np.flatnonzero(FAR)
    d = D[idx]
    tb = hit(("box", np.array([xf, -0.8, 9.45]), np.array([xf + 40.6, 3.0, 12.2])), EYE, d)
    k = tb < T[idx]
    idx, p = idx[k], EYE + d[k] * tb[k][:, None]
    u, y = p[:, 0] - xf, p[:, 1]
    c = np.tile(np.array([0.80, 0.78, 0.70]), (len(idx), 1))                  # cream body
    c[(y > 0.62) & (y < 0.82)] = (0.10, 0.36, 0.34)                           # one green band
    c[y < 0.22] = (0.05, 0.05, 0.06)
    c[y > 2.75] = (0.30, 0.31, 0.33)
    c[np.abs(u - 20.3) < 0.3] = (0.04, 0.04, 0.05)                            # the gap between the cars
    glow = np.zeros(len(idx))
    side = np.abs(p[:, 2] - 9.45) < 1e-3
    cu = np.modf(np.clip(u, 0, 40.5) / 20.3)[0] * 20.3                         # position along one car
    win = side & (y > 1.25) & (y < 2.1) & (np.modf(cu / 1.55)[0] > 0.22) & (cu > 1.3) & (cu < 19.2)
    door = side & (y > 0.25) & (y < 2.2) & ((np.abs(cu - 4.3) < 0.55) | (np.abs(cu - 16.0) < 0.55))
    c[door] = (0.55, 0.54, 0.50)
    glow[win | (door & (y > 1.3) & (y < 2.0) & (np.abs(np.abs(cu - 10.15) - 5.85) < 0.32))] = 1.0
    nose = np.abs(p[:, 0] - xf) < 1e-3
    glow[nose & (y > 1.5) & (y < 2.3)] = 0.5
    img[idx] = c * (amb * 1.3 + np.array([0.10, 0.07, 0.04])) + glow[:, None] * np.array([0.80, 0.50, 0.22])
    lampz = nose & (np.abs(y - 0.95) < 0.14) & (np.abs(np.abs(p[:, 2] - 10.82) - 0.85) < 0.16)
    img[idx[lampz]] = (6.0, 5.6, 4.6)


def headlight(xf):
    """the train's headlight as a point light outside: it throws the window pattern across the room"""
    S = np.array([xf - 0.2, 1.55, 10.8])
    pts = np.flatnonzero(INS)
    L = S - P
    d = np.linalg.norm(L, axis=1)
    L /= d[:, None]
    beam = 0.10 + 0.90 * np.clip(L[:, 0], 0, 1) ** 2                          # it points up the line
    return sunlight(L, pts) * beam * 220.0 / (8.0 + d * d), shafts(None, S)


def lamps(h, t):
    """what is switched on: the pendants for the evening, the lantern from dusk till dawn (turned low
    in the small hours), the platform lamp all night, the stove and the vending machine always"""
    hh = h % 24
    ceiling = smooth(19.32, 19.42, hh) * (1 - smooth(22.6, 22.9, hh))   # on as the train leaves
    lantern = max(smooth(17.2, 17.9, hh), 1 - smooth(6.0, 6.5, hh)) * (0.40 + 0.60 * ceiling)
    platform = max(smooth(16.9, 17.2, hh), 1 - smooth(6.2, 6.6, hh))
    fire = 0.80 + 0.12 * math.sin(2 * math.pi * 13 * t / LOOP) + 0.08 * math.sin(2 * math.pi * 37 * t / LOOP + 1)
    office = max(smooth(16.3, 16.8, hh) * (1 - smooth(19.6, 20.0, hh)), 1 - smooth(7.4, 8.0, hh)) * (hh > 5)
    return ceiling, lantern, platform, fire, office


def flames(t, img, fire):
    """the stove's window: a bed of embers, tongues of flame that lick upward, the bars of the door"""
    for i, a in ((FIRE, 0), (FIRE2, 2)):
        u, v = (P[i, a] - (0.85, 0, 3.60)[a]) / 0.17, (P[i, 1] - 0.30) / 0.30
        lick = 0.75 + 0.25 * np.sin(u * 7 + 2 * math.pi * 11 * t / LOOP) * np.sin(u * 3 - 2 * math.pi * 5 * t / LOOP)
        heat = np.clip(1.25 * lick - 1.1 * v - 0.35 * u * u, 0, 1)
        c = heat[:, None] * np.array([1.0, 0.40, 0.07]) * 2.4 + (heat ** 3)[:, None] * np.array([0.8, 0.7, 0.3]) * 1.6 + (0.22, 0.03, 0.0)
        c[(np.abs(u) < 0.07) | (np.abs(v - 0.52) < 0.06)] *= 0.12
        img[i] = c * fire


def breathe(t, img):
    """the cat is asleep: one row of pixels along its back fills and empties, ten breaths a loop"""
    a = 0.5 - 0.5 * math.cos(2 * math.pi * 10 * t / LOOP)
    img[RIM] += (img[RIM + W] - img[RIM]) * a


def clock(h, img):
    """the wall clock keeps the scene's own time"""
    i = np.flatnonzero(CLOCKF)
    x, y = P[i, 0] - CLOCK[0], P[i, 1] - CLOCK[1]
    for turn, length, width in (((h % 12) / 12, 0.13, 0.026), (h % 1, 0.20, 0.018)):
        a = 2 * math.pi * turn
        hx, hy = math.sin(a), math.cos(a)
        along = np.clip(x * hx + y * hy, -0.03, length)
        img[i[np.hypot(x - along * hx, y - along * hy) < width]] *= 0.06


def outside(t, img, h, el, elm, L, C, zen, hor, amb):
    """through the glass: sky, clouds, two green ridges, stars; the platform and the flowers are real geometry"""
    v = np.flatnonzero(VOID)
    e = TANE[v]
    k = np.clip(e / 0.5, 0, 1)[:, None] ** 0.6
    c = hor * (1 - k) + zen * k
    drift = 2 * math.pi * t / LOOP
    puff = 0.5 + 0.25 * np.sin(9 * PHI[v] + drift + 14 * e) + 0.17 * np.sin(23 * PHI[v] + 2 * drift + 50 * e) + 0.1 * np.sin(51 * PHI[v] + 90 * e)
    puff = smooth(0.52, 0.80, puff * smooth(0.07, 0.13, e) * smooth(0.50, 0.24, e))[:, None]
    c = c * (1 - puff * 0.85) + puff * 0.85 * (amb * 1.1 + C * 0.16 + hor * 0.25)
    Ls = aim(azimuth((h - 6.5) / 11.0), el)
    c += (np.clip(D[v] @ Ls, 0, 1) ** 40)[:, None] * np.array([1.0, 0.6, 0.3]) * 1.2 * smooth(-8, 2, el) * smooth(40, 8, el)
    c += (np.clip(D[v] @ Ls, 0, 1) ** 2500)[:, None] * 8.0 * smooth(-1, 1, el)
    night = 1 - smooth(-12, -3, el)
    c += (STAR[v] * night * (0.5 + 0.5 * hash01(v * 1.7)))[:, None] * 0.5
    if elm > 0:
        c += (np.clip(D[v] @ L, 0, 1) ** 1500)[:, None] * 2.0 * night
    lit = amb * 0.9 + C * 0.24
    far = np.array([0.26, 0.50, 0.42]) * lit * 0.5 + hor * 0.5            # the far ridge, blue with distance
    c = np.where((e < RIDGE1[v])[:, None], far, c)
    wood = np.where((hash01(np.floor(PHI[v] * 160)) > 0.45)[:, None], np.array([0.13, 0.36, 0.12]), np.array([0.22, 0.50, 0.16]))
    c = np.where((e < RIDGE2[v])[:, None], wood * lit * 0.85 + hor * 0.15, c)
    c = np.where((e < 0.004)[:, None], np.array([0.42, 0.62, 0.24]) * lit, c)
    img[v] = c
    o = np.flatnonzero(OUTS)
    ndl = np.maximum(np.clip(N[o] @ L, 0, 1), 0.30)[:, None]                  # a sunny day: nothing out there is quite in shade
    haze = np.clip((T[o] - 12) / 120, 0, 0.5)[:, None]
    img[o] = (ALB[o] * (C * ndl + amb * (0.45 + 0.55 * AO[o])[:, None] * (0.7 + 0.3 * N[o, 1:2]))) * (1 - haze) + hor * haze
    bright = 1 - 0.62 * smooth(-6, 6, el)                                     # the camera is exposed for the room
    img[v] *= bright
    img[o] *= bright


# ---------------------------------------------------------------- one frame
INFO = {}


def scene(t, readout=True):
    """one 270 x 300 frame of the day at film time t (seconds)"""
    t = t % LOOP
    h = hour(t) % 24
    el, elm, L, C = sun(h)
    zen, hor, amb = sky(h, el, L)
    ceiling, lantern, platform, fire, office = lamps(h, t)
    img = np.zeros((W * H, 3))
    outside(t, img, h, el, elm, L, C, zen, hor, amb)
    xf = train(t)
    if xf is not None:
        draw_train(xf, img, amb)
    # light inside the room, term by term
    direct = sunlight(L) if C.max() > 1e-3 else np.zeros(W * H)
    wsum = direct * ALB.mean(1)
    tot = wsum.sum() + 1e-9
    centre, tint = (P * wsum[:, None]).sum(0) / tot, (ALB * wsum[:, None]).sum(0) / tot
    to = centre - P
    dist = np.linalg.norm(to, axis=1) + 1e-6
    bounce = tot / INS.sum() * 9.0 * (0.35 + 0.65 * np.clip((N * to).sum(1) / dist, 0, 1)) / (1 + 0.22 * dist * dist)
    fill = mix(amb, amb.mean() * np.array([1.22, 0.97, 0.70]), 0.7)           # daylight, warmed by all that wood
    E = direct[:, None] * C
    E += bounce[:, None] * C * tint * 2.2                                     # sun off the floor
    E += (SKYL * 1.3 + 0.035 * AO)[:, None] * fill * 1.0                      # sky through the windows
    E += (PEND * AO)[:, None] * np.array([1.0, 0.74, 0.40]) * 2.2 * ceiling
    E += (LANTL * (0.5 + 0.5 * AO))[:, None] * np.array([1.0, 0.64, 0.32]) * 2.0 * lantern
    E += STOVEL[:, None] * np.array([1.0, 0.36, 0.08]) * 0.9 * fire
    E += VENDL[:, None] * np.array([0.62, 0.82, 1.0]) * 0.55
    E += PLAMPL[:, None] * np.array([1.0, 0.80, 0.50]) * 2.0 * platform
    if xf is not None:
        lit, beams = headlight(xf)
        E += lit[:, None] * np.array([1.0, 0.95, 0.80])
        stand = smooth(8, -4, xf) * (1 - smooth(-36, -46, xf))
        E += (SKYL * stand)[:, None] * np.array([1.0, 0.72, 0.40]) * 0.6      # its lit windows, standing
    ins = np.flatnonzero(INS)
    img[ins] = ALB[ins] * E[ins]
    plat = np.flatnonzero(OUTS)
    img[plat] += ALB[plat] * E[plat] * (P[plat, 2] < 12.6)[:, None] * (el < 5)
    img[FLOOR] += sheen((hor * 0.7 + zen * 0.3) * (1 - 0.62 * smooth(-6, 6, el)) * 1.6)
    img[BULB] = np.array([1.0, 0.80, 0.50]) * (0.10 + 5.0 * ceiling)
    img[PBULB] = np.array([1.0, 0.85, 0.60]) * (0.10 + 5.0 * platform)
    img[PAPER] += ALB[PAPER] * np.array([1.0, 0.60, 0.26]) * 2.6 * lantern     # the lantern's paper, lit from inside
    img[CASEG] += ALB[CASEG] * np.array([0.85, 0.95, 1.0]) * 1.0              # the vending machine never sleeps
    img[EXIT] += ALB[EXIT] * 0.22                                             # the sign has its own small light
    img[OFFICE] += np.array([1.0, 0.75, 0.45]) * 0.5 * office
    flames(t, img, fire)
    breathe(t, img)
    clock(h, img)
    img[GLASS] = img[GLASS] * 0.93 + np.array([1.0, 0.7, 0.4]) * 0.012 * max(ceiling, lantern)   # a little room in the glass
    img[DOORG] = img[DOORG] * OLD + amb * 0.05                                # old glass: dimmer and a little milky
    if xf is not None:
        img += np.minimum(beams, 3.0)[:, None] * np.array([1.0, 0.95, 0.80]) * 0.009
    if C.max() > 1e-3:
        img += np.minimum(shafts(L), 2.0)[:, None] * C * 0.006
    n = motes(t, L, C, img) if C.max() > 1e-3 else 0
    steam(t, img, amb * 0.5 + C * 0.12 + np.array([1.0, 0.7, 0.4]) * 0.25 * max(ceiling, 0.5 * lantern) + np.array([0.05, 0.02, 0.0]))
    expo = 1.55 + 1.1 * (1 - smooth(-10, 4, el))                              # the eye opens up at night
    out = (1 - np.exp(-img * expo)) ** (1 / 2.2)
    out = out + (out * out * (3 - 2 * out) - out) * 0.4                       # deeper shadows, brighter sun
    out = np.clip(out + (out - out.mean(1, keepdims=True)) * 0.22, 0, 1)      # a touch more colour
    out = (out.reshape(H, W, 3) * 255).astype(np.uint8)
    INFO.update(hour=h % 24, el=el, moon=elm, motes=n, train=xf is not None, lamps=ceiling > 0.5)
    if readout:
        im = Image.fromarray(out)
        dr = ImageDraw.Draw(im)
        dr.fontmode = "1"
        body = f"sun {el:.0f}°" if el > 0 else (f"moon {elm:.0f}°" if elm > 0 else "sun down")
        dr.text((5, 3), f"{int(h % 24):02d}:{int(h % 1 * 60):02d} · {body} · motes {n}", font=FONT, fill=(255, 196, 120))
        out = np.asarray(im)
    return out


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
    glow = Image.fromarray(np.clip(s * 0.9 - 140, 0, 255).astype(np.uint8)).resize((W // 2, H // 2), Image.BILINEAR)
    out += np.asarray(glow.resize((W * CELL, H * CELL), Image.BICUBIC), np.int16)
    out += GRAIN[i % 6, ::(1 if i % 12 < 6 else -1)][..., None]
    return np.clip(out, 0, 255).astype(np.uint8)


if __name__ == "__main__":                 # python room.py [seconds ...] -> stills next to this file
    import sys
    for t in [float(a) for a in sys.argv[1:]] or [2.8, 10.5, 15.5, 22.0, 27.2]:
        Image.fromarray(dots(scene(t))).save(os.path.join(os.path.dirname(os.path.abspath(__file__)), f"still_{t:04.1f}.png"))
