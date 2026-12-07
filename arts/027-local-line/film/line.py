# line.py: a local line in a mountain gorge, through four seasons.
# Every pixel is drawn by the code below. numpy only.
import numpy as np

PW, PH = 180, 200               # the pixel-art canvas
LOOP = 32.0                     # seconds: 4 seasons x (day + night)
VPX, VPY = -110.0, 100.0        # where the track vanishes: far off to the left, at eye level
PORTAL = 126                    # where the track leaves the bridge and goes into the trees
DECK = 92                       # the row of the bridge deck: a railway is level, so this is one straight line
TAU = 2 * np.pi
YY, XX = np.mgrid[0:PH, 0:PW]
XS = np.arange(PW)
ALL = (slice(None), slice(None))
BAYER = np.array([[0, 8, 2, 10], [12, 4, 14, 6], [3, 11, 1, 9], [15, 7, 13, 5]]) / 16
DITHER = BAYER[YY % 4, XX % 4]
# The waterline. We stand on the right bank looking up the gorge: the near bank runs away
# from the bottom right on a diagonal, and the river narrows away under the bridge to a far bend.
SHORE = np.round(np.interp(XS, (0, 38, 50, 57, 70, 180), (144, 140, 132, 127, 127, 152))).astype(int)
# The line the bridge and both near banks stand on: the same, but straight and level across the river.
MIRROR = 137
FOOT = np.maximum(SHORE, MIRROR)


def rgb(*triples):
    return np.array(triples, np.float32).reshape(-1, 3)


FROST = rgb(104, 114, 150, 158, 170, 200, 212, 220, 238, 246, 248, 254)
SEASONS = [
    dict(name="winter", sky=rgb(126, 150, 194, 220, 226, 238), haze=(160, 174, 206), water=(44, 62, 100),
         maple=FROST[[0, 1, 2, 3, 3, 3]],
         woods=[FROST, rgb(98, 92, 112, 146, 140, 160, 200, 200, 218, 240, 242, 250), FROST],
         bank=FROST, shrub=FROST,
         cedar=rgb(26, 54, 62, 44, 80, 80, 154, 176, 200, 238, 242, 252),
         snowline=999, drift=(255, 255, 255), flakes=56, mist=0.5),
    dict(name="spring", sky=rgb(120, 172, 230, 216, 230, 240), haze=(140, 170, 210), water=(92, 138, 172),
         maple=rgb(40, 84, 54, 62, 118, 58, 98, 156, 64, 146, 194, 78, 196, 224, 110, 232, 244, 160),
         woods=[rgb(160, 84, 124, 212, 128, 160, 242, 176, 198, 254, 220, 230),
                rgb(50, 100, 70, 80, 142, 78, 126, 180, 90, 178, 212, 116),
                rgb(66, 116, 70, 108, 160, 84, 158, 198, 100, 206, 228, 140)],
         bank=rgb(176, 92, 132, 224, 138, 168, 246, 184, 204, 255, 226, 234),
         shrub=rgb(34, 78, 60, 58, 116, 66, 100, 158, 76, 160, 200, 100),
         cedar=rgb(22, 56, 54, 34, 80, 60, 58, 110, 68, 98, 142, 80),
         snowline=11, drift=(255, 210, 224), flakes=18, mist=0.6),
    dict(name="summer", sky=rgb(70, 140, 220, 190, 226, 236), haze=(112, 160, 196), water=(60, 124, 150),
         maple=rgb(18, 62, 54, 28, 92, 58, 48, 126, 60, 84, 160, 66, 132, 192, 80, 186, 222, 116),
         woods=[rgb(26, 78, 60, 42, 110, 62, 74, 146, 68, 120, 182, 82),
                rgb(34, 90, 56, 56, 124, 60, 92, 160, 66, 142, 196, 86),
                rgb(22, 70, 62, 38, 102, 68, 64, 134, 74, 104, 168, 86)],
         bank=rgb(30, 86, 56, 52, 122, 60, 90, 160, 66, 146, 200, 88),
         shrub=rgb(20, 66, 56, 38, 102, 60, 76, 146, 64, 136, 190, 84),
         cedar=rgb(16, 50, 54, 26, 72, 60, 46, 100, 66, 80, 130, 76),
         snowline=3, drift=(255, 255, 255), flakes=0, mist=1.0),
    dict(name="autumn", sky=rgb(140, 172, 222, 208, 218, 236), haze=(132, 146, 194), water=(112, 138, 172),
         maple=rgb(96, 18, 34, 150, 26, 34, 196, 40, 32, 226, 70, 32, 244, 120, 38, 252, 172, 62),
         woods=[rgb(118, 28, 38, 176, 44, 38, 218, 72, 40, 240, 118, 58),
                rgb(148, 62, 28, 206, 98, 30, 238, 140, 40, 250, 186, 76),
                rgb(140, 88, 30, 196, 134, 38, 230, 172, 52, 246, 204, 92)],
         bank=rgb(150, 70, 28, 212, 112, 32, 242, 158, 44, 252, 204, 92),
         shrub=rgb(38, 62, 50, 70, 96, 54, 124, 130, 58, 190, 170, 80),
         cedar=rgb(22, 52, 50, 34, 76, 58, 58, 104, 66, 96, 136, 78),
         snowline=9, drift=(232, 96, 36), flakes=16, mist=0.8),
]
PEAK = rgb(84, 100, 156, 110, 126, 178, 140, 154, 198, 170, 180, 214)
STONE = rgb(66, 62, 76, 100, 94, 102, 138, 130, 128, 178, 168, 154)
ROCK = rgb(48, 40, 56, 84, 70, 78, 122, 104, 100, 160, 140, 122, 198, 180, 152)
STEEL = rgb(36, 64, 52, 62, 104, 68, 100, 144, 86, 152, 186, 112)
TILE = rgb(40, 44, 64, 62, 72, 98, 92, 106, 134)
WOOD = rgb(58, 38, 38, 98, 62, 46, 146, 98, 60, 190, 140, 86)
SNOW = rgb(150, 168, 212, 204, 216, 240, 246, 248, 255)
BARK = rgb(44, 26, 36, 78, 46, 46)
CREAM, PLASTER, GLASS = (240, 220, 166), (228, 208, 172), (44, 54, 74)
RED, DEEPRED, IRON = (198, 48, 40), (134, 30, 38), (40, 40, 52)


def hash2(x, y, seed=0):
    """Cheap repeatable noise in 0..1 for integer coordinates."""
    n = (np.asarray(x).astype(np.int64) * 374761393 + np.asarray(y).astype(np.int64) * 668265263
         + seed * 1442695041) & 0xFFFFFFFF
    n = ((n ^ (n >> 13)) * 1274126177) & 0xFFFFFFFF
    return ((n ^ (n >> 16)) & 0xFFFF) / 65535.0


def wobble(x, scale, seed):
    """Smooth 1-D noise in 0..1: the hand-drawn wiggle in every outline."""
    i = np.floor(x / scale)
    f = x / scale - i
    f = f * f * (3 - 2 * f)
    return hash2(i, seed) * (1 - f) + hash2(i + 1, seed) * f


def smooth(v):
    v = np.clip(v, 0, 1)
    return v * v * (3 - 2 * v)


def shade(tones, light):
    """Pick a tone from a dark-to-light ramp."""
    n = len(tones)
    return tones[np.clip(np.floor(light * n).astype(int), 0, n - 1)]


def window(cx, cy, rx, ry):
    """The patch of canvas around a small stamp, so small things stay cheap."""
    s = (slice(max(0, int(cy - ry - 2)), max(0, min(PH, int(cy + ry + 3)))),
         slice(max(0, int(cx - rx - 2)), max(0, min(PW, int(cx + rx + 3)))))
    return s, XX[s], YY[s]


def paint(layer, mask, colour, s=ALL):
    part = layer[s]
    colour = np.broadcast_to(np.asarray(colour, np.float32), mask.shape + (3,))
    part[mask, :3] = colour[mask]
    part[mask, 3] = 1


def box(layer, x0, y0, x1, y1, colour):
    layer[y0:y1, x0:x1] = (*colour, 1)


def scale(x):
    """How big things on the track look at column x: 1 beside the right pier, less up the line."""
    return (np.asarray(x, np.float32) - VPX) / (108 - VPX)


def level(x, h, at=108):
    """The row of a line running to the vanishing point, h pixels above eye level at column `at`."""
    return VPY - h * (np.asarray(x, np.float32) - VPX) / (at - VPX)


def poly(*corners):
    """Mask of a convex polygon, corners given as x, y, x, y, ... on pixel edges."""
    p = np.array(corners, np.float32).reshape(-1, 2)
    side = np.stack([(bx - ax) * (YY + 0.5 - ay) - (by - ay) * (XX + 0.5 - ax)
                     for (ax, ay), (bx, by) in zip(p, np.roll(p, -1, 0))])
    return (side >= 0).all(0) | (side <= 0).all(0)


def stroke(layer, xa, ya, xb, yb, colour):
    """A one-pixel line."""
    n = int(max(abs(xb - xa), abs(yb - ya))) + 1
    x, y = np.round(np.linspace(xa, xb, n)).astype(int), np.round(np.linspace(ya, yb, n)).astype(int)
    ok = (x >= 0) & (x < PW) & (y >= 0) & (y < PH)
    layer[y[ok], x[ok]] = (*colour, 1)


def snowcap(layer, depth=2):
    """Winter: snow settles on whatever faces the sky."""
    solid = layer[..., 3] > 0
    for d in range(depth, 0, -1):
        top = solid & ~np.roll(solid, d, 0)
        paint(layer, top, SNOW[3 - d] if d < 3 else SNOW[1])


def mountains(layer, peaks, tones, snowline, seed):
    """A ridge of peaks: sunlit left faces, shadowed right faces, snow on top."""
    slopes = np.stack([py + np.abs(XX - px) * s for px, py, s in peaks])
    ridge = slopes.min(0) + wobble(XX, 9, seed) * 5 + wobble(XX, 3, seed + 1) * 2
    px = np.array([p[0] for p in peaks])[slopes.argmin(0)]
    below = YY - ridge
    crease = wobble(YY + XX * 0.5, 6, seed + 2) * 12 + below * 0.45       # jagged spurs
    spur = wobble(XX - below * 0.8, 5, seed + 3) - 0.5
    sunlit = (XX - px) < crease - 6 + spur * 10
    light = np.where(sunlit, 0.74, 0.24) + spur * 0.35
    rock = shade(tones, light)
    snowy = below < snowline * (0.5 + wobble(XX + below * np.where(sunlit, -1, 1), 4, seed + 4))
    rock = np.where(snowy[..., None], shade(SNOW, light + 0.12), rock)
    paint(layer, below > 0, rock)


def clump(layer, cx, cy, rx, ry, tones, seed=0, rag=0.5):
    """One cluster of leaves: ragged edge, lit from the upper left."""
    s, X, Y = window(cx, cy, rx, ry)
    u, v = (X - cx) / rx, (Y - cy) / ry
    leafy = hash2(X // 2, Y, seed)
    light = 0.46 - 0.42 * v - 0.24 * u + 0.3 * (leafy - 0.5)
    paint(layer, u * u + v * v + rag * leafy < 1, shade(tones, light), s)


def spray(layer, cx, cy, rx, ry, lean, tones, seed):
    """A bough of maple leaves: a leaning fan, bright on top, deep red underneath."""
    s, X, Y = window(cx, cy, rx, rx)
    u = ((X - cx) * np.cos(lean) - (Y - cy) * np.sin(lean)) / rx
    v = ((X - cx) * np.sin(lean) + (Y - cy) * np.cos(lean)) / ry
    leaf = hash2(X // 2, (Y + X // 2) // 2, seed)        # leaves, two pixels across
    light = 0.49 - 0.36 * v - 0.12 * u + 0.3 * (hash2(X // 2, Y, seed + 1) - 0.5)
    paint(layer, u * u + v * v + 0.75 * leaf < 1, shade(tones, light), s)


def cedar(layer, x, base, height, tones):
    """A cedar: a dark spire of drooping tiers, lit on its left side."""
    s, X, Y = window(x, base - height / 2, height * 0.3 + 1, height / 2)
    y = Y - (base - height)
    tier = (y % 4) / 4
    half = 0.4 + y * 0.27 * (0.55 + 0.45 * tier)
    light = 0.46 - 0.5 * (X - x) / (half + 0.6) + 0.22 * tier - 0.1 * y / height
    paint(layer, (y >= 0) & (Y < base) & (np.abs(X - x) <= half), shade(tones, light), s)


def hill(season, ridge, seed, size, count, haze):
    """A forested slope running down to the river: cedar groves and broadleaf crowns, back to front."""
    layer = np.zeros((PH, PW, 4), np.float32)
    top = np.interp(XS, ridge[0::2], ridge[1::2])
    paint(layer, YY > top[XX] + size * 1.6, season["cedar"][0])
    rng = np.random.default_rng(seed)
    x = rng.uniform(-4, PW + 4, count).round()
    foot = np.interp(x, ridge[0::2], ridge[1::2]) + size * 2.4
    shore = SHORE[np.clip(x, 0, PW - 1).astype(int)] + size
    y = (foot + rng.uniform(0, 1, count) ** 1.3 * np.maximum(shore - foot, 0)).round()
    for i in np.argsort(y):
        if foot[i] > shore[i]:
            continue
        grove = wobble(x[i] + 0.7 * y[i], 13, seed)
        if grove > 0.6:                                 # cedars stand together
            cedar(layer, x[i], y[i], size * (2.2 + 0.9 * rng.random()), season["cedar"])
        else:                                            # and so do the colours
            hue = int(wobble(x[i] - 0.8 * y[i], 12, seed + 5) ** 1.5 * 2.999)
            r = size * (0.8 + 0.35 * rng.random())
            clump(layer, x[i], y[i] - r, r, r * 0.85, season["woods"][hue], int(i))
    layer[..., :3] += (np.float32(season["haze"]) - layer[..., :3]) * haze[..., None] * layer[..., 3:]
    return layer * (YY < SHORE[XX])[..., None]


def bridge(layer):
    """The green steel arch, seen from the near bank: every part shrinks up the line."""
    s = scale(XX)
    near, far = 1 / scale(105.0), 1 / scale(31.0)                # depth of the two springings
    along = (1 / s - near) / (far - near)                        # 0 at the right pier, 1 at the left
    span = (along >= 0) & (along <= 1)
    arch = level(XX, -17 + 19.5 * 4 * along * (1 - along))
    rib = span & (np.abs(YY + 0.5 - arch) < 2.4 * s)
    paint(layer, np.roll(rib, (-1, 4), (0, 1)) & (XX > 36), STEEL[0] * 0.8)     # the rib on the far side
    for x0, x1, top, end in ((26, 35, 110, 3), (98, 111, 115, 5)):  # piers of cut stone: lit face, shadowed end
        course = (YY - top) // 3
        block = (XX + 3 * (course % 2)) // 5
        light = 0.42 + 0.3 * hash2(block, course, x0) - 0.3 * (XX - x0) / (x1 - x0) - 0.25 * ((YY - top) % 3 == 2)
        light = np.where(XX >= x1, 0.1 + 0.16 * hash2(course, x0), light)
        paint(layer, (XX >= x0) & (XX < x1 + end) & (YY >= top - (XX >= x1) * (XX - x1) // 3) & (YY < FOOT[XX] + 3),
              shade(STONE, light))
        box(layer, x0 - 1, top - 2, x1 + 1, top, STONE[3])
        box(layer, x0 - 1, top - 1, x1 + 1, top, STONE[1])
        box(layer, x1 + 1, top - 2, x1 + end, top - 1, STONE[1])
    deck, soffit, chord = np.full(PW, DECK), np.full(PW, DECK + 4), np.full(PW, DECK + 12.0)   # dead level
    posts = []
    for i in range(-1, 12):                                       # posts stand evenly; the eye packs them closer
        x = int(round((108 - VPX) / (near + (far - near) * i / 8) + VPX))
        if 0 <= x < PORTAL:
            u = i / 8
            base = level(x, -17 + 19.5 * 4 * u * (1 - u)) if 0 <= i <= 8 else chord[x]
            posts.append((i, x, soffit[x], int(round(base))))
    for (i, x, top, base), (_, xb, topb, baseb) in zip(posts, posts[1:]):     # a brace in every bay
        if base - top > 3 or baseb - topb > 3:
            if i < 4:
                stroke(layer, x, top, xb, baseb, STEEL[1])
            else:
                stroke(layer, xb, topb, x, base, STEEL[1])
    for i, x, top, base in posts:
        box(layer, x, top, x + 1, base, STEEL[2])
        if scale(x) > 0.72:
            box(layer, x + 1, top, x + 2, base, STEEL[0])
    side = ~span & (XX >= 0) & (XX < PORTAL)
    paint(layer, side & (YY == np.round(chord)[XX]), STEEL[2])    # lower chord of the side trusses
    tone = np.clip(np.floor(2.5 - (YY + 0.5 - arch) / (1.2 * s)), 0, 3).astype(int)
    paint(layer, rib, STEEL[tone])                                # the arch rib, light on top
    thick = (soffit - deck)[XX]
    row = YY - deck[XX]
    girder = (row >= 0) & (row <= thick) & (XX >= 0) & (XX < PORTAL + 2)
    tone = np.where(row == 0, 3, np.where(row == thick, 0, np.where(row * 2 < thick, 2, 1)))
    paint(layer, girder, STEEL[tone])                             # the deck girder
    paint(layer, girder & (row * 2 == thick) & (XX % 4 == 0), STEEL[0])        # rivets
    rail = (XX >= 0) & (XX < PORTAL)
    paint(layer, rail & (row == -2), STEEL[2])                    # handrail
    paint(layer, rail & (row == -1) & (XX % 4 == 1), STEEL[1])


def roof(layer, ridge, eave, tones, snow=False):
    """A tiled roof seen from a little to one side: the ridge sits back, so the whole plane leans."""
    if snow:                                             # winter: the tiles are under a white quilt
        tones = rgb(tones[0], SNOW[1], SNOW[2])
    (ra, rb, ry), (ea, eya, eb, eyb) = ridge, eave
    tiles = poly(ra, ry, rb, ry, eb, eyb, ea, eya)
    tone = 1 + (tiles & ~np.roll(tiles, 1, 0)) - (tiles & ~np.roll(tiles, -1, 0))   # pale ridge, dark eave
    groove = (tone > 0) & ((XX + YY) % 3 == 0) & (not snow)
    paint(layer, tiles, tones[tone - groove])


def house(layer, glow, x0, x1, y0, y1, windows):
    """Plaster wall, dark timber frame, paper windows that glow after dark."""
    box(layer, x0, y0, x1, y1, PLASTER)
    box(layer, x0, y1 - 1, x1, y1, WOOD[1])
    for x in range(x0, x1, 6):
        box(layer, x, y0, x + 1, y1, WOOD[0])
    for wx, ww in windows:
        box(layer, wx - 1, y0 + 1, wx + ww + 1, y1 - 1, WOOD[0])
        box(layer, wx, y0 + 2, wx + ww, y1 - 2, GLASS)
        glow[0, y0 + 2:y1 - 2, wx:wx + ww] = True
        glow[0, y0 + 2:y1 - 2, wx + ww // 2] = ww < 4


def village(layer, glow, season):
    """Old houses climbing the slope above the platform, utility poles, the trees around them."""
    winter = season["name"] == "winter"
    red = rgb(DEEPRED, RED, (232, 96, 70))
    shadow = np.float32(PLASTER) * 0.66
    for x, top, y1 in ((126, 79, 99), (163, 49, 62)):            # utility poles
        box(layer, x, top, x + 1, y1, WOOD[0])
        box(layer, x - 2, top + 2, x + 3, top + 3, WOOD[0])
        box(layer, x - 1, top + 4, x + 2, top + 5, WOOD[0])
    house(layer, glow, 168, 180, 60, 66, ((171, 3), (176, 3)))    # the highest house, half in the trees
    roof(layer, (171, 184, 55), (165, 60, 184, 60), TILE, winter)
    for x, y, r in ((128, 79, 6), (137, 76, 7), (146, 77, 6), (131, 87, 6), (122, 92, 5), (158, 70, 6), (168, 71, 5),
                    (177, 72, 5), (152, 66, 5)):
        clump(layer, x, y, r, r * 0.85, season["woods"][x % 3], x)   # the wood the train goes into
    cedar(layer, 141, 86, 24, season["cedar"])
    cedar(layer, 149, 84, 19, season["cedar"])
    paint(layer, poly(149, 90, 155, 89, 155, 97, 149, 98) | poly(153, 84, 149, 90, 155, 89), shadow)   # red house: its end wall
    box(layer, 151, 92, 153, 95, GLASS); glow[0, 92:95, 151:153] = True
    house(layer, glow, 131, 150, 90, 98, ((134, 3), (141, 5)))
    roof(layer, (135, 154, 84), (128, 90, 151, 90), red, winter)
    roof(layer, (125, 133, 92), (123, 95, 132, 95), TILE, winter)
    house(layer, glow, 156, 180, 84, 91, ((159, 4), (167, 5), (175, 4)))      # the big house
    house(layer, glow, 157, 180, 95, 102, ((161, 5), (171, 6)))
    roof(layer, (160, 186, 76), (152, 84, 184, 84), TILE, winter)
    roof(layer, (157, 186, 91), (153, 95, 184, 95), TILE, winter)
    for x, y, r in ((120, 103, 7), (129, 100, 8), (137, 105, 6), (124, 112, 7), (116, 117, 5), (119, 124, 5),
                    (93, 127, 5), (97, 132, 4)):
        clump(layer, x, y, r, r * 0.8, season["bank"], x + y)


def station(layer, glow, season):
    """The unstaffed halt, running back along the bank: stone platform, shelter, bench, name board, vending machine."""
    winter = season["name"] == "winter"
    g = lambda x, h: level(x, -h, 180)                             # the row h pixels below eye level, in station scale
    stand = lambda x, h=30: int(round(float(g(x, h))))
    edge = np.floor(g(XX, 32)).astype(int)                         # the platform edge slopes away to the left
    course = (YY - edge) // 3
    block = (XX + 3 * (course % 2)) // 6
    light = 0.36 + 0.26 * hash2(block, course, 7) - 0.3 * ((YY - edge) % 3 == 2) + 0.2 * (YY == edge + 1)
    wall = (XX >= 114) & (YY >= edge) & (YY < SHORE[XX] + 3)
    paint(layer, wall, shade(STONE, light))
    paint(layer, poly(119, g(119, 26), 181, g(181, 26), 181, g(181, 32), 114, g(114, 32)), (188, 178, 152))   # platform top
    paint(layer, wall & (YY == edge - 1), (226, 208, 150))
    paint(layer, wall & (YY == edge), STONE[1])
    planks = poly(132, 108, 172, 110, 172, g(172, 27.5), 132, g(132, 27.5))     # shelter: plank wall
    paint(layer, planks, WOOD[1])
    paint(layer, planks & ((XX % 3 == 0) | (YY < g(XX, 12.5))), WOOD[0])
    paint(layer, poly(177, 101, 174, 110.4, 182, 109), WOOD[1])                 # its gable end, in shadow
    paint(layer, poly(174, 110.4, 182, 109, 182, g(182, 28), 174, g(174, 28)) & (XX % 2 == 0), WOOD[0])
    for x in (128, 147, 171):                                      # posts
        box(layer, x, 108, x + 2, stand(x), WOOD[2])
        box(layer, x, 108, x + 1, stand(x), WOOD[3])
    roof(layer, (133, 177, 101), (124, g(124, 10), 174, g(174, 10.5)), TILE, winter)
    stroke(layer, 124, g(124, 10), 173, g(173, 10.5), WOOD[0])
    box(layer, 153, 113, 155, 114, (230, 226, 210)); glow[0, 113, 153:155] = True       # the shelter lamp
    y = stand(138, 29)
    box(layer, 134, y - 10, 143, y - 5, (238, 236, 226))           # name board, left blank
    box(layer, 134, y - 10, 143, y - 9, WOOD[0]); box(layer, 134, y - 6, 143, y - 5, WOOD[0])
    box(layer, 135, y - 5, 136, y, WOOD[0]); box(layer, 141, y - 5, 142, y, WOOD[0])
    y = stand(155, 29)
    box(layer, 150, y - 4, 159, y - 3, WOOD[3]); box(layer, 150, y - 6, 159, y - 5, WOOD[2])   # bench
    box(layer, 151, y - 3, 152, y, WOOD[0]); box(layer, 157, y - 3, 158, y, WOOD[0])
    y = stand(164)
    box(layer, 160, y - 14, 169, y, RED)                           # vending machine
    box(layer, 160, y - 14, 169, y - 13, (236, 110, 90)); box(layer, 168, y - 13, 169, y, DEEPRED)
    box(layer, 161, y - 12, 166, y - 4, (232, 238, 244))
    for row in (y - 11, y - 9, y - 7):
        layer[row, 161:166:2] = (*((210, 60, 50), (60, 110, 190), (230, 170, 50))[(row // 2) % 3], 1)
    box(layer, 161, y - 3, 166, y - 1, IRON)
    glow[1, y - 12:y - 4, 161:166] = True
    box(layer, 177, 95, 178, stand(177, 31), (150, 156, 168))      # platform lamp
    box(layer, 174, 95, 178, 96, (150, 156, 168))
    box(layer, 173, 96, 176, 97, (236, 232, 214)); glow[0, 96, 173:176] = True
    for x, y, r, tones in ((111, 126, 5, "shrub"), (117, 132, 5, "shrub"), (106, 133, 4, "bank"),
                           (166, 146, 5, "bank"), (176, 147, 6, "bank"), (152, 143, 4, "shrub")):
        clump(layer, x, y, r, r * 0.75, season[tones], x)


def maple(layer, season):
    """The big maple that frames the left: dark limbs, tiered clumps of leaves."""
    limbs = (((-2, 52), (14, 44), (30, 34), (48, 26), (66, 15)), ((14, 44), (22, 56), (36, 66), (54, 72)),
             ((-2, 30), (12, 20), (26, 10), (42, 3)), ((-2, 98), (8, 93), (18, 101), (22, 116)),
             ((-2, 72), (10, 75), (14, 84)), ((30, 34), (34, 22), (46, 12)), ((22, 56), (8, 58), (2, 64)))
    crowns = ((10, 4, 16, 6, .1), (36, 2, 16, 5, 0), (62, 4, 16, 6, -.1), (78, 9, 7, 3, -.2), (22, 14, 18, 6, .35),
              (50, 14, 16, 6, .3), (70, 19, 10, 4, .1), (6, 26, 12, 7, .3), (32, 28, 18, 6, .4), (56, 29, 13, 5, .3),
              (14, 41, 16, 6, .4), (40, 42, 16, 6, .35), (60, 42, 8, 3, .2), (4, 54, 10, 7, .2), (26, 56, 16, 6, -.2),
              (46, 60, 12, 4, -.3), (10, 69, 13, 6, -.1), (34, 69, 13, 4, -.25), (51, 73, 8, 3, -.2), (8, 81, 12, 5, 0),
              (5, 91, 10, 6, -.2), (17, 100, 11, 6, -.4), (4, 110, 9, 7, -.3), (16, 119, 10, 5, -.3), (26, 108, 6, 3, -.4))
    bare = season["name"] == "winter"
    twigs = [((cx, cy), min((p for l in limbs for p in l), key=lambda p: (p[0] - cx) ** 2 + (p[1] - cy) ** 2))
             for cx, cy, _, _, _ in crowns] if bare else []
    for line in list(limbs) + twigs:
        for (xa, ya), (xb, yb), w in zip(line, line[1:], (3, 2.4, 1.8, 1.2)):
            n = int(max(abs(xb - xa), abs(yb - ya))) + 1
            for x, y in zip(np.linspace(xa, xb, n), np.linspace(ya, yb, n)):
                s, X, Y = window(x, y, 2, 2)
                w_here = w if line in limbs else 1.0
                paint(layer, np.hypot(X - x, Y - y) < w_here / 2 + 0.3, BARK[0], s)
                paint(layer, (np.hypot(X - x, Y - y - 0.6) < w_here / 2 - 0.5), BARK[1], s)
    if bare:
        return snowcap(layer, 1)
    for cx, cy, rx, ry, lean in crowns:                # shadowed leaves behind
        spray(layer, cx + 1, cy + 2, rx + 3, ry + 3, lean, season["maple"][:3], cx + cy)
    for cx, cy, rx, ry, lean in crowns:                # then each bough, top of the tree first
        tones = season["maple"][1:] if cy > 84 else season["maple"]
        spray(layer, cx, cy - 1, rx, ry, lean, tones, cx * 7 + cy)
    for x, y in ((84, 7), (80, 20), (72, 30), (66, 51), (60, 66), (40, 79), (30, 86), (33, 96)):
        layer[y, x:x + 2] = (*season["maple"][2 + (x % 3)], 1)      # a few leaves letting go


def boulders(layer, rocks, season, seed):
    """River rocks: each a rounded block, lit top-left, dark where it meets the next."""
    for i, (cx, cy, rx, ry) in enumerate(sorted(rocks, key=lambda r: r[1])):
        s, X, Y = window(cx, cy, rx, ry)
        u, v = (X - cx) / rx, (Y - cy) / ry
        r = u * u + v * v
        light = 0.5 - 0.36 * v - 0.3 * u - 0.3 * ((r > 0.6) & (u + v > 0.3)) + 0.22 * ((r < 0.55) & (u + v < -0.45))
        tone = shade(ROCK, light)
        moss = (hash2(i, seed) > 0.5) & (v < -0.5 - 0.25 * hash2(X // 2, 0, i)) & (r < 0.95)
        tone = np.where(moss[..., None], shade(season["shrub"], 0.5 - 0.5 * u), tone)
        paint(layer, r < 1, tone, s)
        paint(layer, (r >= 1) & (r < 1.5) & (v > 0.75), ROCK[0], s)      # the gap beneath it


def build(season):
    """Paint one season's still layers: back (hills), front (bridge, village), tree, fore (rocks)."""
    back, front, tree, fore = (np.zeros((PH, PW, 4), np.float32) for _ in range(4))
    glow = np.zeros((2, PH, PW), bool)                  # warm lights, cool lights
    winter = season["name"] == "winter"
    haze = np.float32(season["haze"])
    far = np.zeros_like(back)
    mountains(far, [(112, 12, 0.62), (97, 21, 0.7), (126, 20, 0.75)], PEAK, season["snowline"], 8)
    mountains(far, [(165, 8, 0.5), (140, 21, 0.5), (84, 27, 0.4), (58, 31, 0.3)], PEAK[:3] * 0.9, 5 * winter, 3)
    far[..., :3] += (haze - far[..., :3]) * 0.2 * far[..., 3:]
    layers = [far]
    fade = np.clip((YY - 40) / 26, 0, 1) * 0.3
    lowmist = 0.1 * np.clip((YY - 92) / 8, 0, 1) + 0.3 * np.clip((YY - SHORE[XX] + 21) / 20, 0, 1)
    # the gorge: slopes come down from the right and from the left by turns, and meet where the river disappears
    layers.append(hill(season, (0, 64, 40, 62, 53, 57, 75, 44, 93, 35, 110, 37, 122, 35, 180, 30), 21, 2.6, 240, 0.58 + fade))
    layers.append(hill(season, (0, 112, 24, 100, 44, 88, 60, 78, 74, 66, 90, 56, 105, 48, 180, 40), 22, 3.4, 400,
                       0.36 + lowmist))
    layers.append(hill(season, (0, 60, 20, 74, 40, 94, 52, 110, 60, 124, 68, 150, 180, 230), 24, 3.8, 300, 0.44 + lowmist))
    layers.append(hill(season, (0, 230, 56, 150, 64, 126, 70, 108, 80, 88, 90, 70, 100, 56, 112, 45, 123, 36, 133, 30,
                                147, 26, 160, 17, 180, 4), 23, 5.0, 620, 0.03 + lowmist * 0.7))
    spit = np.zeros_like(back)                           # trees along both banks where the river narrows
    for x, h in ((43, 13), (50, 10), (56, 8), (78, 9), (88, 12)):
        cedar(spit, x, SHORE[x] + 1, h, season["cedar"])
    for x, r in ((39, 5), (47, 4), (53, 4), (59, 3), (72, 3), (82, 4), (92, 5)):
        clump(spit, x, SHORE[x] - r * 0.6, r, r * 0.8, season["bank"], x)
    spit *= (YY < SHORE[XX])[..., None]
    spit[..., :3] += (haze - spit[..., :3]) * 0.3 * spit[..., 3:]
    for layer in layers + [spit]:
        back *= 1 - layer[..., 3:]
        back += layer
    # the near side of the gorge
    bridge(front)
    village(front, glow, season)
    station(front, glow, season)
    bank = np.interp(XS, (0, 20, 36, 44), (112, 118, 130, 141))
    paint(front, (YY >= bank[XX]) & (XX < 44) & (YY < SHORE[XX] + 2), season["shrub"][0])
    for x, y, r in ((4, 116, 8), (16, 122, 8), (8, 130, 9), (28, 131, 7), (38, 136, 5), (22, 135, 6)):
        clump(front, x, y, r, r * 0.65, season["shrub"][:3], x)
    maple(tree, season)
    rng = np.random.default_rng(5)
    boulders(fore, [(x + rng.integers(-2, 3), SHORE[min(max(x, 0), PW - 1)] + rng.integers(0, 4), rng.integers(3, 6), rng.integers(2, 4))
                    for x in list(range(90, 184, 5)) + list(range(0, 32, 5)) + list(range(122, 184, 9))], season, 1)
    boulders(fore, [(5, 178, 11, 7), (22, 175, 10, 6), (36, 184, 9, 6), (12, 190, 12, 7), (29, 194, 11, 6), (46, 195, 9, 5),
                    (0, 197, 8, 6), (56, 200, 6, 4), (17, 183, 6, 4), (41, 199, 7, 4), (-2, 186, 6, 5), (27, 184, 5, 4)], season, 2)
    if winter:
        snowcap(front, 2)
        snowcap(fore, 3)
    else:
        for x, y in ((9, 174), (27, 172), (40, 181), (20, 188), (4, 187), (50, 192), (33, 190)):
            fore[y, x:x + 2] = (*season["drift"], 1)    # what fell on the rocks
    return back, front, tree, fore, glow


ART = [build(s) for s in SEASONS]
GLOW = ART[0][4]
CLOUDS = np.zeros((PH, PW, 4), np.float32)
for cx, cy, size in ((6, 14, 1.0), (40, 9, 0.8), (112, 18, 0.6)):
    for i in range(8):
        r = (3.5 + 4 * hash2(i, cx)) * size * (1.25 - abs(i - 3.5) / 4.5)
        ex, ey = cx + (i - 3.5) * 4.5 * size, cy - r * 0.55
        s, X, Y = window(ex, ey, r, r)
        puff = (np.hypot(X - ex, Y - ey) < r) & (Y <= cy)
        paint(CLOUDS, puff, shade(rgb(184, 190, 224, 226, 226, 242, 255, 251, 240), 0.15 + (cy - Y) / (5.0 * size) - 0.1 * (X - ex) / r), s)


LIVERY = rgb(IRON, IRON, DEEPRED, RED, CREAM, (252, 238, 196), RED, TILE[1], TILE[2])
BANDS = np.array([0.09, 0.17, 0.24, 0.40, 0.72, 0.78, 0.84, 0.94])       # how far up the body each colour ends
TALL, FACE, LEAD, REAR = 14, 9, 29, 26                                  # the rear car is a little foreshortened
LONG = FACE + LEAD + 1 + REAR


def railcar(x, y, right):
    """The cream-and-red diesel railcar, two solid boxes standing flat on the deck -> colour, alpha, lit windows.
    We see its long side, and at the right its end face turned toward us. `right` is the column just past it."""
    d = right - 1 - x                                     # pixels back from the front corner
    v = (DECK - (y + 0.5)) / TALL                         # 0 on the rail, 1 on the roof: the same rows all along
    face = d < FACE
    j = FACE - 1 - d                                      # across the face, left to right
    rear = d > FACE + LEAD
    i = np.where(rear, d - FACE - LEAD - 1, d - FACE)     # along each car from its near end
    size = np.where(rear, REAR, LEAD)
    gap = d == FACE + LEAD
    band = np.searchsorted(BANDS, v)
    colour = LIVERY[np.clip(band, 0, 8)]
    alpha = (v > 0) & (v < 1) & (d >= 0) & (d < LONG)
    bogie = ((i >= 2) & (i < 9)) | ((i >= size - 9) & (i < size - 2))
    colour = np.where(((band == 0) & ~bogie & ~face)[..., None], np.float32(IRON) * 0.6, colour)
    alpha &= (band > 0) | ~face | (np.abs(j - 4) < 2)                 # the coupler under the face
    alpha &= ~gap | (band < 2)                                        # the gap between the cars
    door = ~face & ~gap & ((i == 1) | (i == size - 2))
    pane = np.where(face, (j > 0) & (j < 8) & (j != 4) & (v > 0.48) & (v < 0.76),
                    (band == 4) & (v > 0.5) & ((door & (v > 0.56)) | ((i >= 4) & (i < size - 4) & (i % 3 != 0)))) & alpha
    colour = np.where((door & (band >= 2) & (band < 6) & ~pane)[..., None], colour * 0.86, colour)
    colour = np.where(pane[..., None], np.float32(GLASS), colour)
    colour = np.where((face & (v > 0.78) & (v < 0.84))[..., None], np.float32(CREAM), colour)
    alpha &= ~(face & (j == FACE - 1) & (v > 0.93))                   # the rounded corner of the roof
    colour = colour * np.where(face, np.where(j == 0, 0.66, 0.9), 1.0)[..., None]        # the face is turned from the sun
    lamp = face & ((j == 2) | (j == 6)) & (v > 0.24) & (v < 0.34) & alpha
    return colour, alpha, pane, lamp, band >= 7


def timeline(t):
    """-> (season index, blend toward next season, daylight 0..1)."""
    k, p = divmod((t % LOOP) / 8, 1)
    from_noon = abs((p - 0.25 + 0.5) % 1 - 0.5)
    return int(k), float(smooth((p - 0.88) / 0.12)), float(smooth((0.31 - from_noon) / 0.12))


def over(img, layer, light=1.0):
    img *= 1 - layer[..., 3:]
    img += layer[..., :3] * light


def halo(img, x, y, radius, colour, strength):
    s, X, Y = window(x, y, radius, radius)
    d = np.hypot(X - x, Y - y)
    img[s] += np.asarray(colour, np.float32) * (strength * np.clip(1 - d / radius, 0, 1)[..., None] ** 2)


def sky(colours, day):
    """Banded gradient, the sun's glow behind the maple, warmth at dawn and dusk."""
    dusk = 4 * day * (1 - day)
    top = rgb(10, 14, 44)[0] * (1 - day) + colours[0] * day
    low = rgb(52, 62, 120)[0] * (1 - day) + colours[1] * day
    low = low * (1 - 0.6 * dusk) + rgb(255, 150, 96)[0] * 0.6 * dusk
    bands = np.floor(np.clip(YY / 64, 0, 1) ** 1.2 * 10 + DITHER) / 10
    img = (top + (low - top) * np.clip(bands, 0, 1)[..., None]).astype(np.float32)
    sun = np.floor(np.clip(1 - np.hypot(XX - 26, YY - 12) / 64, 0, 1) ** 2 * 5) / 5
    img += (rgb(255, 244, 220)[0] - img) * (sun * 0.4 * day)[..., None]
    return img, low


def moon(img, t, day):
    """Night sky: slow-twinkling stars and a moon in the gap between maple and mountain."""
    night = 1 - day
    star = hash2(XX, YY, 5) > 0.99
    twinkle = 0.55 + 0.45 * np.sin(TAU * (2 * t / LOOP + hash2(XX, YY, 6)))
    img += (star * twinkle * night * 190)[..., None]
    mx, my = 94, 11 + 40 * day
    halo(img, mx, my, 22, (90, 110, 170), 0.8 * night)
    disc = np.hypot(XX - mx, YY - my) < 5.2
    seas = disc & (hash2(XX // 2, YY // 2, 9) > 0.72)
    img[disc] += (rgb(246, 240, 214)[0] - img[disc]) * night
    img[seas] += (rgb(206, 204, 196)[0] - img[seas]) * night
    return mx


def mist(img, t, colour, amount, low=False):
    """Mist lifting off the river where it narrows: a few slow wisps, thickest at the waterline."""
    lift = 3 * np.sin(XX * 0.21 + TAU * 2 * t / LOOP) + 2 * np.sin(XX * 0.09 - TAU * t / LOOP)
    above = SHORE[XX] - YY
    veil = np.clip(1 - (above + lift) / (5.0 if low else 4.0 + 5 * amount), 0, 1) * (1 - 0.6 * np.abs(XX - 64) / 64)
    if not low:
        for i, (cx, cy, rx, ry) in enumerate(((62, 120, 22, 3), (86, 126, 16, 3), (42, 130, 14, 3), (70, 113, 14, 2),
                                              (104, 130, 10, 3), (52, 116, 10, 2))):
            x = cx + 7 * np.sin(TAU * (t / LOOP * (1 + i % 2) + i * 0.37))
            y = cy - 2 * np.sin(TAU * (t / LOOP * 2 + i * 0.21)) - (8 * amount - 5) + lift * 0.5
            veil = np.maximum(veil, 0.75 * (1 - ((XX - x) / rx) ** 2 - ((YY - y) / ry) ** 2))
    veil = np.ceil(np.clip(veil * amount, 0, 1) * 3 - 0.3) / 3 * (above > 0)        # three flat steps, no blur
    img += (colour - img) * np.clip(veil, 0, 0.85)[..., None]


def train(img, solid, flat, t, light, night, snow):
    """The railcar goes out up the line by day and comes home by night, lamps lit.
    It slides along the deck as one rigid piece: every row of it stays on its own row."""
    p = (t % 8) / 4
    home = p >= 1
    right = int(np.floor(192 * abs(1 - p) + 1e-4))   # the column just past its front corner
    s = (slice(DECK - TALL, DECK), slice(int(np.clip(right - LONG, 0, PORTAL)), int(np.clip(right, 0, PORTAL))))
    if s[1].start >= s[1].stop:
        return                                            # in the trees past the bridge, or gone off up the line
    colour, alpha, pane, lamp, top = railcar(XX[s], YY[s], right)
    colour = colour + (SNOW[2] - colour) * (snow * top)[..., None]               # snow rides on the roof
    colour *= light
    colour[pane] += (rgb(255, 224, 150)[0] - colour[pane]) * night
    colour[lamp] = (255, 244, 200) if home else (230, 60, 50)                    # headlamps coming, tail lamps going
    img[s] = np.where(alpha[..., None], colour, img[s])
    solid[s] |= alpha
    flat[s] |= alpha
    if home and lamp.any():                               # the beam, and the glare around the lamps
        y, x = np.argwhere(lamp).mean(0) + (s[0].start, s[1].start)
        ahead = XX - x
        beam = (ahead > 0) & (ahead < 40) & (np.abs(YY - y - ahead * 0.04) < 1.5 + ahead * 0.14)
        img[beam] += rgb(120, 110, 70)[0] * night * (1 - ahead[beam] / 40)[:, None]
        halo(img, x, y, 10, (210, 190, 120), night)


def lamps(img, night):
    """After dark: the platform lamp, the vending machine, windows in the village."""
    img[GLOW[0]] += (rgb(255, 208, 122)[0] - img[GLOW[0]]) * night
    img[GLOW[1]] += (rgb(214, 238, 255)[0] - img[GLOW[1]]) * night
    for x, y, r, colour in ((174, 99, 18, (120, 92, 40)), (154, 117, 13, (110, 72, 26)), (163, 120, 11, (50, 76, 100)),
                            (142, 93, 7, (100, 64, 22)), (168, 87, 8, (100, 64, 22)), (166, 98, 7, (100, 64, 22)),
                            (174, 63, 5, (90, 58, 20))):
        halo(img, x, y, r, colour, night)


def river(img, far, solid, flat, t, water, light, moon_x, day):
    """Calm water, mirroring the gorge on the same diagonal as its banks: the bridge, the train and
    the near banks about the line they stand on, the far hills from the far shore. Ripples shear it."""
    reach = (YY >= SHORE[XX]) & (YY < FOOT[XX])        # the far reach under the bridge: pale, streaked with its banks
    up = np.clip(SHORE[XX] - 1 - 2 * (YY - SHORE[XX]), 0, PH - 1)
    img[reach] = (img[up, XX] * 0.4 + img[np.maximum(SHORE - 2, 0)[XX], XX] * 0.25 + np.float32(water) * light * 0.35)[reach]
    sway = np.round(np.sin(YY * 0.9 - TAU * 8 * t / LOOP) * (0.2 + np.maximum(YY - 126, 0) / 60)).astype(int)
    cols = np.clip(XX + sway, 0, PW - 1)
    down = ((YY - FOOT[XX]) * 1.43).astype(int)
    near, back = np.clip(FOOT[XX] - 1 - down, 0, PH - 1), np.clip(SHORE[XX] - 1 - down, 0, PH - 1)
    mirror = np.where(solid[near, cols][..., None], img[near, cols], far[back, cols])
    deck = np.clip(MIRROR - 1 - ((YY - MIRROR) * 1.43).astype(int), 0, PH - 1)   # the deck and the train: one level line
    mirror = np.where(flat[deck, cols][..., None], img[deck, cols], mirror)
    wet = YY >= FOOT[XX]
    img[wet] = mirror[wet] * 0.64 + np.float32(water) * light * 0.36
    img[YY == SHORE[XX]] *= 0.7                        # the dark line where bank meets water
    dash = (XX + (hash2(YY, 0, 3) * 13).astype(int)) // 9
    wink = np.sin(TAU * (4 * t / LOOP + hash2(dash, YY, 8))) > 0.1
    wet = YY > SHORE[XX] + 1
    bright = wet & wink & (hash2(dash, YY, 7) > 0.93)
    img[bright] += (np.float32(water) * light * 1.4 + 30 - img[bright]) * 0.4
    img[wet & ~wink & (hash2(dash, YY, 4) > 0.95)] *= 0.85
    path = np.abs(XX - moon_x) < 3 + (YY - SHORE[XX]) * 0.12
    glint = wet & path & wink & (hash2(dash, YY, 9) > 0.55) & (day < 0.5)
    img[glint] += (rgb(236, 236, 220)[0] - img[glint]) * (0.7 * (1 - day))


def afloat(img, t, colour, weight, light, count=12):
    """Leaves or petals lying on the water, turning slowly where they are."""
    i = np.arange(count)
    x = (hash2(i, 11) ** 2 * 150 + 3 * np.sin(TAU * (t / LOOP * (1 + i % 2) + hash2(i, 12)))).astype(int)
    y = (154 + hash2(i, 13) * 40).astype(int)
    keep = hash2(i, 14) < weight
    img[y[keep], x[keep]] = np.float32(colour) * light
    img[y[keep], x[keep] + 1] = np.float32(colour) * light


def falling(img, t, colour, count, weight):
    """Petals, leaves or snow: a few slow drifters, never a storm."""
    i = np.arange(count)
    laps = 2 + i % 2                                   # whole laps, so the loop is seamless
    y = (hash2(i, 1) * PH + t / LOOP * laps * PH) % PH
    x = (hash2(i, 2) * PW + 5 * np.sin(TAU * ((1 + i % 3) * t / LOOP + hash2(i, 3))) + 0.2 * y) % PW
    keep = hash2(i, 4) < weight
    img[y[keep].astype(int), x[keep].astype(int)] = colour


def fireflies(img, t, weight, count=14):
    """Summer night: slow wandering lights along the banks that breathe in and out."""
    i = np.arange(count)
    x = 6 + 168 * hash2(i, 1) + 8 * np.sin(TAU * ((1 + i % 3) * t / LOOP + hash2(i, 2)))
    y = 124 + 30 * hash2(i, 3) + 5 * np.sin(TAU * ((2 + i % 2) * t / LOOP + hash2(i, 4)))
    breath = np.clip(np.sin(TAU * (6 * t / LOOP + hash2(i, 5))), 0, 1) * weight
    for fx, fy, b in zip(x, y, breath):
        halo(img, fx, fy, 4.5, (150, 190, 60), b)
        if b > 0.3:
            img[int(fy), int(fx)] = (240, 255, 150)


def scene(t):
    """Compose one 180 x 200 frame at time t (seconds)."""
    k, f, day = timeline(t)
    n = (k + 1) % 4
    a, b = ART[k], ART[n]
    back, front, tree, fore = (a[i] * (1 - f) + b[i] * f if f else a[i] for i in range(4))
    mix = lambda key: np.float32(SEASONS[k][key]) * (1 - f) + np.float32(SEASONS[n][key]) * f
    dusk = 4 * day * (1 - day)
    light = rgb(0.30, 0.38, 0.70)[0] * (1 - day) + day + rgb(0.25, -0.02, -0.12)[0] * dusk
    img, horizon = sky(mix("sky"), day)
    moon_x = moon(img, t, day)
    over(img, np.roll(CLOUDS, int(t / LOOP * PW), 1) * (0.25 + 0.75 * day), light)
    over(img, back, light)
    fog = np.minimum(horizon * 1.1 + 24 * day, 255)
    mist(img, t, fog, mix("mist"))
    far = img.copy()                                   # the gorge before anything near is drawn, for the river
    solid = (front[..., 3] > 0.5) | (tree[..., 3] > 0.5)
    share = lambda name: (SEASONS[k]["name"] == name) * (1 - f) + (SEASONS[n]["name"] == name) * f
    flat = (front[..., 3] > 0.5) & (YY <= DECK + 4) & (XX >= 0) & (XX < PORTAL + 2)   # what stands on the level deck
    train(img, solid, flat, t, light, 1 - day, share("winter"))
    over(img, front, light)
    lamps(img, 1 - day)
    mist(img, t, fog, mix("mist"), low=True)
    over(img, tree, light)
    river(img, far, solid, flat, t, mix("water"), light, moon_x, day)
    for s, w in ((k, 1 - f), (n, f)):
        name = SEASONS[s]["name"]
        afloat(img, t, SEASONS[s]["drift"], w * (name != "winter") * (0.9 if name != "summer" else 0.0), light)
    over(img, fore, light)
    for s, w in ((k, 1 - f), (n, f)):
        falling(img, t, np.float32(SEASONS[s]["drift"]) * (0.45 + 0.55 * day), SEASONS[s]["flakes"], w)
    fireflies(img, t, (1 - day) * share("summer"))
    return np.clip(img, 0, 255).astype(np.uint8)
