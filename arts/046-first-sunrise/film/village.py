"""The village, stitch by stitch: the parts worth reading.

One stitch is one strand of floss:
    s.add(x0, y0, x1, y1, width, height, colour)
runs from (x0, y0) to (x1, y1) on the cloth. fill() and satin() lay
whole rows of them; s.knot() ties a french knot. Nothing here is
drawn: the renderer (core.c) turns every strand into raised, twisted
thread and lights it from the side.
"""
import numpy as np
import stitch
from stitch import S, C, mix, fill, satin, stem, Curve, inpoly
from stitch import vn, hashf

rng = stitch.rng
SNOW = C(254, 250, 238)
SNOW_SH = C(208, 198, 196)        # snow in shadow: warm, not blue
SNOW_DK = C(118, 108, 122)
DUSK = C(58, 60, 86)              # snow lying between the mounds
PX = 195.0                        # the tall pine's trunk
PINE_TOP, PINE_BOT = 338.0, 1050.0
CAT = dict(cx=305.0, by=1256.0)
SUN = (900.0, 476.0, 58.0)        # x, y when risen, radius
WIN, LIGHTS = [], []              # filled in as they are sewn


# ----------------------------------------------------------- windows
def window(s, x0, y0, w, h, cols, rows, lay, z):
    """A lit window: amber satin stitch, brightest in the middle,
    with dark glazing bars couched over it."""
    WIN.append((x0 + w / 2, y0 + h / 2))
    which = len(WIN) - 1              # so the film can switch it on

    def amber(x, y, a, b):
        d = np.hypot((x - x0 - w / 2) / w, (y - y0 - h / 2) / h)
        glow = 0.5 + 0.5 * np.clip(1 - 1.3 * d, 0, 1)
        return mix(C(226, 112, 28), C(255, 186, 70), glow)

    pane = [(x0, y0), (x0 + w, y0), (x0 + w, y0 + h), (x0, y0 + h)]
    satin(s, pane, 0.0, 3.0, z, amber, L=13, lay=lay,
          grp=5, sub=which, emis=1.0, cv=0.06)
    bar = C(40, 24, 18)
    for i in range(cols + 1):         # upright bars
        x = x0 + w * i / cols
        thick = 3.0 if i in (0, cols) else 2.5
        s.add(x, y0 - 1.5, x, y0 + h + 1.5, thick, z + 0.6, bar,
              lay=lay + 0.1, cv=0.1)
    for j in range(rows + 1):         # cross bars, on top
        y = y0 + h * j / rows
        thick = 3.0 if j in (0, rows) else 2.5
        s.add(x0 - 1.5, y, x0 + w + 1.5, y, thick, z + 0.7, bar,
              lay=lay + 0.11, cv=0.1)


# ------------------------------------------------------ fairy lights
def pine_R(y):
    """Half-width of the pine at height y: a soft cone."""
    f = (y - PINE_TOP - 28) / (PINE_BOT - PINE_TOP - 28)
    return 30 + 156 * np.clip(f, 0, 1) ** 0.85


def spiral(n=900):
    """The gold thread winds 4.5 times round the pine, bottom to top.
    Returns x, y and where it runs: 2 in front of the boughs,
    1 tucking under them, 0 behind the tree (not sewn at all)."""
    turn = np.linspace(0, 4.5 * 2 * np.pi, n)
    top = PINE_TOP + 42
    yc = 1036 - (1036 - top) * (turn / turn[-1]) ** 0.95
    R = pine_R(yc) * 0.93
    x = PX + R * np.cos(turn)
    y = yc + 0.17 * R * np.sin(turn)      # seen slightly from above
    depth = np.sin(turn)
    side = np.where(depth > 0.10, 2.0, 1.0)
    side = np.where(depth > -0.16, side, 0.0)
    return x, y, side


def fairy_lights(s, lay=40):
    """A french knot of bright floss every 30 px along the front of
    the spiral, hung a little off the thread like a real bulb."""
    x, y, side = spiral()
    along = np.r_[0, np.cumsum(np.hypot(np.diff(x), np.diff(y)))]
    bulbs = [C(240, 44, 40), C(50, 110, 245), C(60, 200, 90),
             C(255, 186, 56), C(255, 236, 196)]
    spots = np.arange(18, along[-1], 30.0)
    spots = spots + rng.uniform(-6, 6, len(spots))
    k = 0
    for p in spots:
        i = min(int(np.searchsorted(along, p)), len(x) - 1)
        if side[i] < 1.5:
            continue                      # behind the tree: no bulb
        bx = x[i] + rng.normal(0, 4)
        by = y[i] + rng.uniform(3, 9) * rng.choice([-1, 1])
        LIGHTS.append((bx, by, p / along[-1]))
        colour = bulbs[k % 5]
        if rng.random() > 0.8:            # now and then out of order
            colour = bulbs[rng.integers(5)]
        s.knot(bx, by, rng.uniform(12.5, 16), 5.5, colour, lay=lay,
               grp=6, sub=len(LIGHTS) - 1, emis=3.2, cv=0.03,
               gloss=1.6)
        k += 1


# -------------------------------------------------------------- snow
def drift(s, cx, cy, rx, ry, z, lay, lean=0.0, fade=0.0, w=3.4, L=11,
          flat=0.45, bulge=1.8, bias=0.0, skew=None, tone=0.0,
          clip=None, **kw):
    """A snow drift in long-and-short stitch. The stitches fan down
    and out from a point above the crest, so they follow the mound;
    the lower edge is ragged. No two drifts are alike: each gets a
    long and a short shoulder and sometimes a second crest."""
    if skew is None:
        skew = rng.uniform(-0.45, 0.45)
    hump = rng.uniform(0.0, 0.30)
    hump_x = rng.uniform(-0.5, 0.5)
    # the stitches radiate from (fx, fy), above the crest
    fx, fy = cx + lean * rx, cy - 1.3 * ry
    half = np.degrees(np.arctan2(1.15 * rx, (1.3 + flat) * ry)) + 8
    half = np.radians(min(half, 87))
    a0, a1 = np.pi / 2 - half, np.pi / 2 + half
    arc = np.hypot(rx, ry * 2.4)
    seed = rng.random() * 100

    def fan(a, b):                        # row a, distance b -> x, y
        th = a0 + a / arc
        return fx + b * np.cos(th), fy + b * np.sin(th)

    def inside(X, Y, A, B):
        u = (X - cx) / rx
        u = u / np.where(u > 0, 1 + skew, 1 - skew)
        crest = hump * np.exp(-((u - hump_x) / 0.35) ** 2)
        v = (Y - cy) / ry + crest
        ang = np.arctan2(Y - cy, X - cx)
        wobble = 0.30 * (vn(ang * 2.2, seed) - 0.5)
        wobble += 0.14 * (vn(ang * 6.5, seed + 3) - 0.5)
        ok = u ** 2 + v ** 2 < (1 + wobble) ** 2
        # ragged lower edge
        edge = flat + 0.55 * (vn(X * 0.045, seed + 1) - 0.5)
        edge += 0.2 * (vn(X * 0.16, seed + 2) - 0.5)
        ok &= Y < cy + ry * edge
        if clip is not None:
            ok &= clip(X, Y)
        if fade > 0:                      # thin out into bare cloth
            q = (Y - cy + 0.35 * ry) / (ry * (flat + 0.45))
            q = np.clip(q, 0, 1)
            cell = np.floor(A / 3.0) * 0.731
            cell = cell + np.floor(B / 8.0) * 1.37
            ok &= hashf(cell + seed) > fade * q ** 1.3
        return ok

    def colour(x, y, a, b):
        # lit from the upper left: white there, warm grey below
        t = 0.60 - 0.36 * (x - cx) / rx - 0.50 * (y - cy) / ry + bias
        t = np.clip(t + rng.normal(0, 0.09, np.shape(x)), 0, 1)
        lit = mix(SNOW_SH, SNOW, (t - 0.5) * 2)
        shaded = mix(SNOW_DK, SNOW_SH, t * 2)
        c = np.where(t[..., None] > 0.5, lit, shaded)
        if tone == 0:
            return c
        return mix(c, DUSK, np.clip(tone + 0.25 * (0.5 - t), 0, 1))

    def height(X, Y, A, B):               # padded: a raised middle
        r2 = ((X - cx) / rx) ** 2 + ((Y - cy) / ry) ** 2
        return z + bulge * np.clip(1 - r2, 0, 1) ** 0.7

    kw.setdefault('cv', 0.04)
    fill(s, fan, (0, (a1 - a0) * arc), (2.0, 3.4 * max(rx, ry)),
         w * 0.84, L, w, height, colour, mask=inside, thin=True,
         lay=lay, lj=0.28, **kw)


# ------------------------------------------ quiet snow by the cat
HUSH = (312.0, 1178.0, 270.0, 200.0)   # centre x, y and reach x, y
NIGHT_SNOW = (C(74, 96, 168), C(150, 172, 226))    # shade, light


def near_cat(x, y):
    """1 beside the cat, falling smoothly to 0 a little way off."""
    cx, cy, rx, ry = HUSH
    d = np.hypot((x - cx) / rx, (y - cy) / ry)
    k = np.clip((1.0 - d) / 0.5, 0, 1)
    return k * k * (3 - 2 * k)


def calm(st, snow):
    """A white cat is lost in busy white snow. So the snow round
    it is sewn quieter: the stitches longer and more alike, their
    greys drawn together into a few night blues."""
    x = (st[:, 0] + st[:, 2]) / 2
    y = (st[:, 1] + st[:, 3]) / 2
    k = near_cat(x, y) * snow
    tone = st[:, 6:9].mean(1)             # how bright it was
    tone = 0.5 + 0.42 * (tone - 0.62) / 0.38   # ...less contrast
    blue = mix(*NIGHT_SNOW, np.clip(tone, 0, 1))
    st[:, 6:9] += (blue - st[:, 6:9]) * k[:, None]
    longer = 1 + 0.45 * k * (st[:, 11] == 0)
    for a, b in ((0, 2), (1, 3)):
        mid = (st[:, a] + st[:, b]) / 2
        half = (st[:, b] - st[:, a]) / 2 * longer
        st[:, a], st[:, b] = mid - half, mid + half
    st[:, 5] -= 0.35 * k                  # and lying flatter


def rim(st, cat, edge, nx, ny):
    """The lights on the pine and in the windows catch the cat's
    outline: the stitches along its upper edge take a little warm
    gold, and glow faintly."""
    lamp = np.maximum(-0.75 * nx - 0.65 * ny,     # the pine
                      0.70 * nx - 0.70 * ny)      # the windows
    warm = edge * np.clip(0.25 + lamp, 0, 1)
    gold = C(255, 196, 120)
    st[cat, 6:9] += (gold - st[cat, 6:9]) * (0.80 * warm)[:, None]
    st[cat, 9] = np.maximum(st[cat, 9], 0.30 * warm)


# --------------------------------------------------------------- cat
def cat_face(s, cx, hy, lay, z):
    """Two dark satin eyes, each with a white knot for the glint;
    pink cheeks; a stem-stitch smile; long single-stitch whiskers and
    a tiny satin nose. Returns which stitches are the eyes, so the
    film can close them."""
    eyes = []
    ink = C(26, 24, 40)
    ring = np.linspace(0, 2 * np.pi, 16, endpoint=False)
    nose_y = hy + 8
    for side in (-1, 1):
        ex, ey = cx + side * 15.5, hy + 2.0
        first = len(s.ch)
        oval = np.c_[ex + 5.6 * np.cos(ring),
                     ey + 7.2 * np.sin(ring)]
        satin(s, oval, np.pi / 2, 2.5, z + 4.6, ink, L=None,
              lay=lay + 2, cv=0.03, gloss=2.0, pitch=2.0)
        s.knot(ex - 1.8, ey - 2.8, 3.8, z + 5.6, C(255, 255, 255),
               lay=lay + 2.2, cv=0, emis=0.25)
        eyes += range(first, len(s.ch))
        for k in range(2):                # cheeks
            x = cx + side * (21 + k * 0.5)
            y = hy + 12 + 3 * k
            s.add(x, y, x + side * 7, y + 0.5, 2.4, z + 4.3,
                  C(250, 184, 186), lay=lay + 1.5, cv=0.03)
        smile = Curve([(cx, nose_y + 6.5),
                       (cx + side * 2.5, nose_y + 10.5),
                       (cx + side * 6, nose_y + 11.5),
                       (cx + side * 9, nose_y + 9.5)], 2)
        stem(s, smile, 1.8, z + 4.5, C(110, 84, 96), L=4.5,
             lay=lay + 2, cv=0.03)
        for k, (dx, dy) in enumerate(((34, -7), (37, 1), (33, 9))):
            s.add(cx + side * 17, hy + 12 + k * 1.5,
                  cx + side * (17 + dx), hy + 12 + dy,
                  1.35, z + 4.8, C(236, 236, 240), lay=lay + 2.3,
                  cv=0.02, gloss=1.8)   # whiskers: one long stitch
    nose = [(cx - 4.8, nose_y), (cx + 4.8, nose_y), (cx, nose_y + 6)]
    satin(s, nose, 0.0, 2.3, z + 4.8, C(238, 128, 140), L=None,
          lay=lay + 2.1, cv=0.03, pitch=1.9)
    return eyes


# ------------------------------------------------------------- river
RIVER = np.array([
    (700, 1042), (922, 1042), (945, 1075), (975, 1110), (1040, 1168),
    (1085, 1205), (1085, 1925), (470, 1925), (505, 1750),
    (545, 1500), (585, 1392), (566, 1300), (592, 1200),
    (640, 1112), (688, 1062)],
    float)


def river(t=0.0):
    """Seigaiha, the wave pattern, in sashiko running stitch: rows
    of overlapping fans, three arcs to a fan, each arc a line of
    white dashes. Returns the dashes at time t (x0, y0, x1, y1),
    a random number for each and how bright it is: a slow swell
    runs downstream and the arcs breathe with it."""
    R = 38.0
    fans = []
    for j, cy in enumerate(np.arange(1050, 1925, R / 2)):
        shift = R if j % 2 else 0         # every other row offset
        for cx in np.arange(430 + shift, 1130, 2 * R):
            for ring, size in enumerate((1.0, 0.72, 0.44)):
                fans.append((cx, cy, size * R, ring))
    cx, cy, r, ring = (v[:, None] for v in np.array(fans).T)
    dash, gap = 9.0, 3.8
    k = np.arange(int(np.pi * R / (dash + gap)) + 2)[None, :]
    jitter = hashf(cx * 0.37 + cy * 0.11 + ring)
    a0 = np.pi + (k + jitter - 1) * (dash + gap) / r   # dash starts
    a1 = a0 + dash / r                                 # ...and ends
    ok = (a0 > np.pi + 0.02) & (a1 < 2 * np.pi - 0.02)

    def ends(scale, turn):
        rr = r * scale
        return (cx + rr * np.cos(a0 + turn),
                cy + rr * np.sin(a0 + turn) * 0.92,
                cx + rr * np.cos(a1 + turn),
                cy + rr * np.sin(a1 + turn) * 0.92)

    x0, y0, x1, y1 = ends(1.0, 0.0)
    xm, ym = (x0 + x1) / 2, (y0 + y1) / 2
    # a fan is hidden where the three fans in the row below cover it
    for dx, dy in ((-R, R / 2), (R, R / 2), (0, R)):
        d = np.hypot(xm - cx - dx, (ym - cy - dy) / 0.92)
        ok &= d > R * 1.03
    for px, py in ((xm, ym), (x0, y0), (x1, y1)):
        ok &= inpoly(px, py, RIVER)
    rnd = hashf(cx * 0.731 + cy * 1.37 + k * 3.11 + ring)
    ok &= rnd > np.clip((ym - 1640) / 250, 0, 1) ** 1.5   # fades
    # the swell: a phase that travels down the river
    phase = 1.9 * t - cy * 0.016 + cx * 0.005
    wag = 0.05 * np.sin(phase + 1.3) * np.where(ring % 2 == 0, 1, -1)
    x0, y0, x1, y1 = ends(1 + 0.045 * np.sin(phase), wag)
    swell = 1.9 * t - ym * 0.016 + xm * 0.005
    bright = 0.5 + 0.5 * np.sin(swell - 0.6)
    return x0[ok], y0[ok], x1[ok], y1[ok], rnd[ok], bright[ok]


# -------------------------------------------------------------- dawn
def dawn_sky(s):
    """The first sky of the year: long horizontal stitches, their
    colour taken from a ramp (indigo, plum, rose, apricot, gold)
    with the bands pushed up and down so they blend like dye."""
    ramp = [(0, C(46, 44, 104)), (170, C(86, 62, 132)),
            (330, C(168, 84, 128)), (450, C(232, 116, 104)),
            (560, C(250, 164, 92)), (660, C(255, 214, 132)),
            (760, C(255, 224, 160))]
    ys = np.array([y for y, c in ramp])
    cs = np.array([c for y, c in ramp])

    def colour(x, y, a, b):
        yy = y + 26 * (vn(x * 0.006 + y * 0.01, 2) - 0.5)
        yy = yy + rng.normal(0, 9, len(x))
        rgb = [np.interp(yy, ys, cs[:, c]) for c in range(3)]
        return np.stack(rgb, -1)

    def rows(a, b):                       # gently wavy rows
        return b, a + 7 * np.sin(b * 0.007 + a * 0.004)

    def not_too_high(X, Y, A, B):         # frays out at the top
        thin = np.clip((60 - A) / 60, 0, 1) ** 1.3
        return hashf(np.floor(B / 9) * 0.37 + A) > thin

    fill(s, rows, (8, 770), (-10, 1090), 3.3, 30, 3.7, 0.55, colour,
         lay=0.5, grp=7, cv=0.05, zj=0.06, mask=not_too_high)


def sun(s):
    """Hatsuhinode: the first sunrise. A disc of red floss worked
    in rings from the centre, orange at the heart, then twenty-eight
    short gold rays in straight stitch, long and short by turns."""
    cx, cy, R = SUN

    def rings(a, b):                      # ring a, arc length b
        th = b / np.maximum(a, 1)
        return cx + a * np.cos(th), cy + a * np.sin(th)

    def red(x, y, a, b):
        return mix(C(255, 120, 60), C(226, 34, 36),
                   np.clip(a / R, 0, 1) ** 0.8)

    def domed(x, y, a, b):
        return 0.8 + 0.8 * (1 - (a / R) ** 2)

    fill(s, rings, (1.5, R), (0, 2 * np.pi * R), 3.3, 13, 3.7, domed,
         red, mask=lambda X, Y, A, B: B < 2 * np.pi * A, lay=0.8,
         grp=8, emis=0.55, cv=0.04, zj=0.06)
    for k in range(28):
        a = 2 * np.pi * k / 28 + rng.normal(0, .03)
        r0 = R + 10 + (6 if k % 2 else 0)
        r1 = r0 + (16 if k % 2 else 26)
        s.add(cx + r0 * np.cos(a), cy + r0 * np.sin(a),
              cx + r1 * np.cos(a), cy + r1 * np.sin(a),
              2.8, 0.9, C(255, 200, 96), lay=0.7, grp=8, sub=k + 1,
              emis=0.5, cv=0.04)


# ------------------------------------------------------------ cranes
def crane(k):
    """A red-crowned crane (tancho) for the dawn sky, k times life
    size. It is sewn once, wings spread flat; the film then bends
    the wings at every frame (motion.py). Returns the body, in
    (along, across) the bird, and one wing, in (out along the span,
    back along the chord)."""
    white, grey = C(255, 250, 240), C(198, 192, 206)
    black, red = C(26, 24, 34), C(232, 40, 44)

    # body: long-and-short stitch from tail to breast
    body = S()

    def belly(x, y, a, b):                # shaded underneath
        return mix(white, grey, np.clip(0.42 + a / (15 * k), 0, 1))

    def oval(X, Y, A, B):
        return (B / (26 * k)) ** 2 + (A / (9.5 * k)) ** 2 < 1

    fill(body, lambda a, b: (b, a), (-9.5 * k, 9.5 * k),
         (-26 * k, 26 * k), 2.7, 13, 3.1, 2.6, belly, mask=oval,
         lay=70.5, cv=0.03, under=False)
    for c in np.linspace(-5, 5, 5):       # a short white tail
        body.add(-19 * k, c * k, -37 * k, 1.7 * c * k, 3.0, 2.2,
                 mix(white, grey, 0.3 + 0.06 * c), lay=70.3, cv=0.03)
    for c in (2.0, 5.5):                  # black legs trail behind
        body.add([-20 * k, -43 * k], [c * k, (c + 1) * k],
                 [-45 * k, -68 * k], [(c + 1) * k, (c + 2) * k],
                 2.5, 1.8, black, lay=70.2, cv=0.03)

    # the long neck: black, with the white stripe of the nape
    def nape(x, y, a, b):
        stripe = (a < -0.4) & (b > 16 * k)
        return np.where(stripe[:, None], white, black)

    neck = Curve([(18 * k, 0), (42 * k, 0.5 * k),
                  (66 * k, 1.5 * k)], 2)
    fill(body, neck.M(), (-3.4, 3.4), (0, neck.len), 2.3, 12, 2.7,
         3.0, nape, lay=70.6, cv=0.03, under=False)
    body.add(66 * k, 1.5 * k, 84 * k, 3.5 * k, 2.4, 2.8,
             C(214, 196, 132), lay=70.7, cv=0.03)       # the bill
    body.knot(63 * k, -2.2 * k, 5.0 + 2.5 * k, 3.6, red, lay=70.8,
              emis=0.25, cv=0.02)                       # red crown

    # one wing: every row of stitches is a feather. They lie back
    # along the chord near the body and fan out to the tip.
    wing = S()
    span = 92.0 * k

    def feather(a, b):                    # feather a, b along it
        f = np.clip(a / (0.62 * span), 0, 1)
        lean = np.radians(90 - 76 * f ** 1.5)
        return (a + b * np.cos(lean), 2 + b * np.sin(lean))

    def length(a):
        f = np.clip(a / (0.62 * span), 0, 1)
        long = 30 + 15 * f - 16 * np.clip((f - 0.86) / 0.14, 0, 1)
        return k * long * (0.94 + 0.12 * hashf(np.floor(a / 2.7)))

    def plumage(x, y, a, b):
        f = a / (0.62 * span)
        g = b / length(a)
        flight = (f < 0.56) & (g > 0.46)  # black secondaries
        tint = mix(white, grey, np.clip(0.75 * g - 0.15, 0, 1))
        return np.where(flight[:, None], black, tint)

    fill(wing, feather, (0, 0.62 * span), (0, 48 * k), 2.7, 14, 3.1,
         lambda x, y, a, b: 3.4 - 1.2 * b / length(a), plumage,
         mask=lambda X, Y, A, B: B < length(A),
         lay=71, cv=0.03, under=False, lj=0.15)
    return body.arr(), wing.arr()
