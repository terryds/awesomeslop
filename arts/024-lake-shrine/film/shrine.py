# shrine.py: a mountain shrine by a lake, through four seasons.
# Every pixel is drawn by the code below. numpy only.
import numpy as np

W, H = 360, 400                 # output size (each art pixel is 2x2)
PW, PH = W // 2, H // 2         # the pixel-art canvas
LOOP = 32.0                     # seconds: 4 seasons x (day + night)
HORIZON, SHORE = 104, 150       # far waterline, near waterline
TAU = 2 * np.pi
YY, XX = np.mgrid[0:PH, 0:PW]
BAYER = np.array([[0, 8, 2, 10], [12, 4, 14, 6], [3, 11, 1, 9], [15, 7, 13, 5]]) / 16
DITHER = BAYER[YY % 4, XX % 4]


def rgb(*triples):
    return np.array(triples, np.float32).reshape(-1, 3)


SEASONS = [
    dict(name="spring", sky=rgb(78, 140, 214, 206, 228, 236), water=(70, 124, 160),
         leaf=rgb(138, 62, 106, 196, 98, 142, 234, 150, 180, 250, 196, 212, 255, 236, 240),
         grass=rgb(34, 78, 62, 56, 116, 66, 98, 158, 74, 158, 200, 96),
         woods=rgb(40, 82, 84, 62, 118, 88, 110, 160, 100, 236, 168, 192),
         snowline=20, drift=(255, 206, 222), flakes=26),
    dict(name="summer", sky=rgb(40, 118, 206, 176, 222, 232), water=(40, 112, 146),
         leaf=rgb(18, 62, 60, 30, 98, 62, 60, 140, 64, 116, 184, 74, 188, 224, 112),
         grass=rgb(22, 70, 58, 40, 106, 60, 80, 150, 64, 146, 196, 84),
         woods=rgb(24, 66, 70, 38, 98, 74, 72, 138, 82, 96, 160, 90),
         snowline=7, drift=(255, 255, 255), flakes=0),
    dict(name="autumn", sky=rgb(86, 128, 192, 246, 216, 176), water=(74, 104, 138),
         leaf=rgb(104, 26, 40, 166, 40, 38, 216, 80, 36, 244, 138, 44, 255, 204, 96),
         grass=rgb(74, 62, 50, 124, 104, 54, 176, 148, 66, 220, 194, 104),
         woods=rgb(98, 46, 52, 162, 78, 44, 212, 132, 52, 240, 190, 80),
         snowline=13, drift=(232, 110, 40), flakes=22),
    dict(name="winter", sky=rgb(112, 142, 190, 222, 228, 238), water=(98, 124, 158),
         leaf=rgb(150, 166, 204, 196, 208, 232, 232, 238, 248, 255, 255, 255, 255, 255, 255),
         grass=rgb(132, 150, 194, 188, 202, 230, 230, 236, 248, 255, 255, 255),
         woods=rgb(62, 82, 116, 110, 130, 164, 190, 204, 226, 240, 244, 252),
         snowline=999, drift=(255, 255, 255), flakes=70),
]
ROCK = rgb(50, 42, 66, 84, 68, 86, 128, 104, 104, 178, 150, 128)
PEAK = rgb(58, 68, 116, 84, 96, 146, 122, 132, 172, 164, 168, 196)
BARK = rgb(40, 26, 38, 70, 46, 50, 112, 78, 64)
PINE = rgb(14, 40, 48, 24, 62, 58, 44, 92, 66)
SNOW = rgb(150, 168, 212, 204, 216, 240, 246, 248, 255)
INK = {"K": (38, 28, 40), "R": (66, 82, 108), "r": (132, 150, 174), "D": (44, 54, 78),
       "G": (222, 176, 84), "V": (206, 62, 44), "v": (146, 40, 42), "W": (236, 226, 208),
       "w": (186, 176, 178), "B": (122, 80, 54), "b": (78, 50, 42), "L": (58, 40, 40),
       "S": (164, 162, 166), "s": (106, 106, 122), "N": (214, 186, 116)}

# Sprites are drawn as their left half and mirrored. L = paper that glows at night.
SHRINE = """
....K...................
.....K...K..............
......K.K...............
.......K...GG....GG....G
......KKKKKKKKKKKKKKKKKK
......rrrrrrrrrrrrrrrrrr
.....rRRRRRRRRRRRRRRRRRR
.....rRRRRRRRRRRRRRRRRRR
....rRRRRRRRRRRRRRRRRRRR
...rrRRRRRRRRRRRRRRRRRRR
..rrRRRRRRRRRRRRRRRRRRRR
rrrRRRRRRRRRRRRRRRRRRRRR
KDDDDRRRRRRRRRRRRRRRRRRR
.KKKDDDDDDDDDDDDDDDDDDDD
....GKKKKKKKKKKKKKKKKKKK
......bbVvbbbbbbVvbbbbbb
......bKVvKKKKKKVvKNNNNN
.......wVvWWWWWWVvLLNLLL
.......wVvWWWWWWVvLLLLLL
.......wVvWbbbWWVvLLLLLL
.......wVvWbLbWWVvLLLLLL
.......wVvWbbbWWVvLLLLLL
.......wVvWWWWWWVvLLLLLL
....BBBBBBBBBBBBBBBBBBBB
....VbbVbbbVbbbVbbsSSSSS
....bbbbbbbbbbbbbbsSSSSS
..SSSSSSSSSSSSSSSSssssss
..SsSSSSsSSSSsSSSSSSSSSS
.sssssssssssssssssssssss"""
TORII = ["K............", "KKKK.........", ".KKKKKKKKKKKK", ".VVVVVVVVVVVV", "..vvVvvvvvvvv",
         "....Vv.......", "....Vv......G", "..VVVVVVVVVVG", "..vvVvvvvvvvv"] + ["....Vv......."] * 19 + ["...KKKK......"] * 2
LANTERN = ["....s", "...SS", ".SSSS", "SSSSS", ".ssss", "..SLL", "..SLL", "..SLL", ".SSSS",
           "...sS", "...SS", "...SS", "...SS", "..sSS", ".sSSS"]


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


def shade(tones, light, dither=0.0):
    """Pick a tone from a dark-to-light ramp (optionally dithered)."""
    n = len(tones)
    return tones[np.clip((light * n + (DITHER - 0.5) * dither).astype(int), 0, n - 1)]


def paint(layer, mask, colour):
    colour = np.broadcast_to(np.asarray(colour, np.float32), (PH, PW, 3))
    layer[mask, :3] = colour[mask]
    layer[mask, 3] = 1


def stamp(layer, sprite, x0, y0, glow):
    """Draw a half-sprite and its mirror image; remember the paper that glows."""
    for j, row in enumerate(sprite):
        row = row + row[-2::-1]
        for i, ch in enumerate(row):
            if ch != ".":
                layer[y0 + j, x0 + i] = (*INK[ch], 1)
                glow[y0 + j, x0 + i] = ch == "L" and (i + j) % 3 > 0   # lattice
    roof = (layer[..., :3] == INK["R"]).all(-1)
    layer[roof & (XX % 3 == 0) & (YY % 2 == 0), :3] = INK["D"]           # roof tiles


def snowcap(layer, depth=2):
    """Winter: snow settles on whatever faces the sky."""
    solid = layer[..., 3] > 0
    for d in range(depth, 0, -1):
        top = solid & ~np.roll(solid, d, 0)
        paint(layer, top, SNOW[3 - d] if d < 3 else SNOW[1])


def mountains(layer, peaks, tones, snowline, seed):
    """A ridge of peaks: sunlit left faces, shadowed right faces, snow on top."""
    slopes = np.stack([py + np.abs(XX - px) * s for px, py, s in peaks])
    ridge = slopes.min(0) + wobble(XX, 9, seed) * 7 + wobble(XX, 3, seed + 1) * 3
    px = np.array([p[0] for p in peaks])[slopes.argmin(0)]
    below = YY - ridge
    crease = wobble(YY + XX * 0.5, 6, seed + 2) * 14 + below * 0.45       # jagged spurs
    spur = wobble(XX - below * 0.8, 5, seed + 3) - 0.5
    sunlit = (XX - px) < crease - 7 + spur * 10
    light = np.where(sunlit, 0.74, 0.24) + spur * 0.35
    rock = shade(tones, light)
    snowy = below < snowline * (0.55 + wobble(XX + below * np.where(sunlit, -1, 1), 4, seed + 4))
    rock = np.where(snowy[..., None], shade(SNOW, light + 0.12), rock)
    paint(layer, below > 0, rock)


def woods(layer, tones, seed, base, height):
    """The far shore: a hill line bristling with little tree tops."""
    tree = (XX + (hash2(XX // 3, 0, seed) * 3).astype(int)) // 5
    tip = np.abs((XX % 5) - 2) * 1.5 - hash2(tree, 1, seed) * 5
    top = base - height * wobble(XX, 26, seed) - 3 * wobble(XX, 7, seed + 1) + tip
    kind = hash2(tree, 2, seed)
    light = 0.2 + 0.5 * hash2(tree, 3, seed) + 0.25 * ((XX % 5) < 2) - (YY - top) * 0.04
    colour = shade(tones[:3], light)
    colour = np.where((kind > 0.86)[..., None] & (light > 0.3)[..., None], tones[3], colour)
    paint(layer, (YY > top) & (YY < HORIZON), colour)


def crag(layer, mask, seed, cells=170):
    """Rock: cracked blocks, each with a lit top-left edge and a dark crack."""
    rng = np.random.default_rng(seed)
    cx, cy = rng.uniform(0, PW, cells), rng.uniform(100, PH, cells)
    near = (((XX[..., None] - cx) * 0.5) ** 2 + (YY[..., None] - cy) ** 2).argmin(-1)
    light = 0.34 + 0.36 * hash2(near, 0, seed) - (YY - 120) * 0.004
    edge_lit = (near != np.roll(near, 1, 0)) | (near != np.roll(near, 1, 1))
    edge_dark = (near != np.roll(near, -1, 0)) | (near != np.roll(near, -1, 1))
    light = light + 0.25 * edge_lit - 0.4 * edge_dark
    paint(layer, mask, shade(ROCK, light))


def turf(layer, top, tones, seed, x0=0, x1=PW, thick=4):
    """Grass (or snow) lying over the top edge of a bank, with ragged tufts."""
    blade = (hash2(XX, 0, seed) * 3).astype(int) * (hash2(XX // 2, 1, seed) > 0.5)
    hang = thick + (hash2(XX // 2, 2, seed) * 4).astype(int)
    d = YY - (top - blade)
    light = 0.95 - d / (hang + 1) * 0.8 + 0.2 * (hash2(XX // 2, YY, seed) - 0.5)
    paint(layer, (d >= 0) & (d < hang + blade) & (XX >= x0) & (XX < x1), shade(tones, light))


def clump(layer, cx, cy, rx, ry, tones, seed):
    """One cluster of leaves: ragged edge, lit from the upper left."""
    u, v = (XX - cx) / rx, (YY - cy) / ry
    leafy = hash2(XX // 2, YY, seed)
    inside = u * u + v * v + 0.55 * leafy < 1
    light = 0.5 - 0.5 * v - 0.22 * u + 0.4 * (leafy - 0.5)
    paint(layer, inside, shade(tones, light))


def cedar(layer, x, base, height, tones, seed):
    """A tall cedar: drooping tiers that widen toward the ground."""
    y = YY - (base - height)
    tier = (y % 8) / 8
    half = 0.6 + y * 0.17 * (0.3 + 0.7 * tier) + 1.2 * hash2(XX, YY // 2, seed)
    light = 0.35 - 0.4 * (XX - x) / (half + 1) + 0.4 * tier + 0.25 * hash2(XX // 2, YY, seed)
    paint(layer, (y >= 0) & (YY < base - 3) & (np.abs(XX - x) < half), shade(tones, light))
    paint(layer, (YY >= base - 4) & (YY < base) & (np.abs(XX - x) < 1.5), BARK[0])


def tree(layer, season, seed=11):
    """The old tree on the near bank: limbs fork, leaf clumps crown each fork."""
    rng = np.random.default_rng(seed)
    crowns = []

    def limb(x, y, angle, length, width, depth):
        for s in range(int(length)):
            x, y = x + np.cos(angle), y - np.sin(angle)
            angle += rng.normal(0, 0.05) + (0.012 if depth else 0) * np.sign(np.cos(angle))
            w = max(1.0, width * (1 - 0.35 * s / length))
            span = (np.abs(XX - x) < w / 2) & (YY == int(y))
            paint(layer, span, BARK[1])
            paint(layer, span & (XX <= x - w / 2 + 1), BARK[2 if w > 2 else 1])
            paint(layer, span & (XX >= x + w / 2 - 1.2) & (w > 2), BARK[0])
        if depth:
            crowns.append((x, y, depth))
            crowns.append((x - 0.5 * length * np.cos(angle), y + 0.5 * length * np.sin(angle) - 3, depth + 1))
        if depth < 4:
            for turn in (0.6, -0.55) if depth else (0.7, 0.05, -0.8):
                limb(x, y, angle + turn + rng.normal(0, 0.15), length * 0.66, width * 0.62, depth + 1)

    limb(152, 186, 1.70, 50, 10, 0)
    if season["name"] == "winter":
        return snowcap(layer, 1)
    for x, y, depth in crowns:                       # shadowed leaves behind
        clump(layer, x + 1, y + 1, 14 - 2 * depth, 9 - depth, season["leaf"][:2], int(x + y))
    for x, y, depth in sorted(crowns, key=lambda c: c[1]):
        r = 17 - 3.2 * depth + rng.uniform(0, 3)
        clump(layer, x, y - 3, r, r * 0.46, season["leaf"], int(x * 7 + y))


def build(season):
    """Paint one season's still layers: far (hazy), mid (reflected), fore."""
    far, mid, fore = (np.zeros((PH, PW, 4), np.float32) for _ in range(3))
    glow = np.zeros((2, PH, PW), bool)
    winter = season["name"] == "winter"
    line = season["snowline"]
    mountains(far, [(150, 60, 0.9), (184, 52, 0.8), (108, 72, 1.0)], PEAK[1:] * 0.9 + 34, line * 0.6, 3)
    mountains(far, [(66, 30, 1.05), (22, 58, 0.8), (104, 66, 0.9)], PEAK, line, 8)
    woods(far, season["woods"] * 0.85 + 30, 5, 95, 9)
    woods(far, season["woods"], 2, 101, 5)
    # the shrine's rocky point
    top = 126 + 24 * smooth((XX - 68) / 22) + (wobble(XX, 4, 1) * 2).astype(int)
    for x, h, s in ((1, 74, 1), (14, 58, 2), (70, 46, 3), (44, 50, 4)):
        cedar(mid, x, 128, h, np.vstack([PINE, SNOW[1:]]) if winter else PINE, s)
    if winter:
        snowcap(mid, 1)
    crag(mid, (YY >= top) & (YY < SHORE) & (XX < 92), 4)
    steps = (np.abs(XX - 31) < 4 + (YY - 126) // 8) & (YY >= 126) & (YY < SHORE)
    paint(mid, steps, np.where((YY % 3 == 0)[..., None], INK["s"], INK["S"]))
    turf(mid, top, season["grass"], 6, 0, 92)
    paint(mid, steps & (YY > 128), np.where((YY % 3 == 0)[..., None], INK["s"], INK["S"]))
    for x, y, r in ((7, 124, 6), (58, 125, 5), (80, 140, 5)):
        clump(mid, x, y, r, r * 0.7, season["woods"] if not winter else season["leaf"], x)
    stamp(mid, SHRINE.split(), 8, 98, glow[0])
    stamp(mid, LANTERN, 62, 111, glow[0])
    stamp(mid, TORII, 96, SHORE - 30, glow[0])
    if winter:
        snowcap(mid, 2)
    # the near bank, its old tree and a stone lantern
    bank = 192 - 22 * smooth((XX - 60) / 110) + wobble(XX, 9, 3) * 3
    crag(fore, YY >= bank, 9)
    turf(fore, bank, season["grass"], 7, thick=7)
    stamp(fore, LANTERN, 122, 168, glow[1])
    tree(fore, season)
    if winter:
        snowcap(fore, 2)
    return far, mid, fore, glow


ART = [build(s) for s in SEASONS]
HAZE = np.clip(0.1 + (YY - 30) / 130, 0.1, 0.62)[..., None].astype(np.float32)
CLOUDS = np.zeros((PH, PW, 4), np.float32)
for cx, cy, size in ((30, 22, 1.0), (128, 46, 0.7), (92, 12, 0.5)):
    for i in range(6):
        ex, r = cx + (i - 2.5) * 7 * size, (5 + 3 * hash2(i, cx)) * size * (1.3 - abs(i - 2.5) / 4)
        puff = (((XX - ex) / (r * 1.5)) ** 2 + ((YY - cy) / r) ** 2 < 1) & (YY <= cy + 1)
        paint(CLOUDS, puff, shade(SNOW, 0.75 - (YY - cy + r) / r * 0.35, 1))


def timeline(t):
    """-> (season index, blend toward next season, daylight 0..1)."""
    k, p = divmod((t % LOOP) / 8, 1)
    from_noon = abs((p - 0.25 + 0.5) % 1 - 0.5)
    return int(k), float(smooth((p - 0.88) / 0.12)), float(smooth((0.31 - from_noon) / 0.12))


def over(img, layer, light=1.0):
    img *= 1 - layer[..., 3:]
    img += layer[..., :3] * light


def halo(img, x, y, radius, colour, strength):
    d = np.hypot(XX - x, YY - y)
    img += np.asarray(colour, np.float32) * (strength * np.clip(1 - d / radius, 0, 1)[..., None] ** 2)


def sky(t, colours, day):
    """Banded gradient, drifting clouds, a warm glow at dawn and dusk."""
    dusk = 4 * day * (1 - day)
    top = rgb(10, 14, 44)[0] * (1 - day) + colours[0] * day
    low = rgb(52, 62, 120)[0] * (1 - day) + colours[1] * day
    low = low * (1 - 0.6 * dusk) + rgb(255, 150, 96)[0] * 0.6 * dusk
    bands = np.floor(np.clip(YY / HORIZON, 0, 1) ** 1.3 * 14 + DITHER) / 14
    img = top + (low - top) * np.clip(bands, 0, 1)[..., None]
    return img.astype(np.float32), low


def moon(img, t, day):
    """Night sky: slow-twinkling stars and a moon that sets as dawn comes."""
    night = 1 - day
    star = hash2(XX, YY, 5) > 0.992
    twinkle = 0.55 + 0.45 * np.sin(TAU * (2 * t / LOOP + hash2(XX, YY, 6)))
    img += (star * twinkle * night * 190)[..., None]
    mx, my = 118, 24 + 46 * day
    halo(img, mx, my, 26, (90, 110, 170), 0.8 * night)
    disc = np.hypot(XX - mx, YY - my) < 6.6
    seas = disc & (hash2(XX // 2, YY // 2, 9) > 0.72)
    img[disc] += (rgb(246, 240, 214)[0] - img[disc]) * night
    img[seas] += (rgb(206, 204, 196)[0] - img[seas]) * night
    return mx


def lake(img, t, water, mid, light, glow, moon_x, day):
    """Still water: a mirrored world, gently sheared by ripples, with glints."""
    depth = np.arange(PH - HORIZON)
    sway = np.round(np.sin(depth * 0.8 - TAU * 8 * t / LOOP) * (0.4 + depth / 90)).astype(int)
    rows = np.clip(HORIZON - 1 - (depth * 0.95).astype(int), 0, PH - 1)
    cols = np.clip(np.arange(PW) + sway[:, None], 0, PW - 1)
    img[HORIZON:] = img[rows[:, None], cols] * 0.72 + np.float32(water) * light * 0.28
    near = np.arange(PH - SHORE)                       # the shrine's own reflection
    rows = SHORE - 1 - near
    cols = np.clip(np.arange(PW) + sway[SHORE - HORIZON:, None], 0, PW - 1)
    mirror = mid[rows[:, None], cols]
    broken = hash2(near // 2, (near + 4 * t).astype(int) // 3, 2) > near / 90   # ripples cut it up
    mirror = mirror * broken[:, None, None]
    img[SHORE:] *= 1 - mirror[..., 3:] * 0.75
    img[SHORE:] += mirror[..., :3] * light * rgb(0.4, 0.46, 0.55)
    img[SHORE:] += glow[rows[:, None], cols][..., None] * rgb(250, 170, 70) * (1 - day)
    dash = (XX + (hash2(YY, 0, 3) * 9).astype(int)) // 5
    wink = np.sin(TAU * (4 * t / LOOP + hash2(dash, YY, 8))) > 0.3
    far_away = np.clip(1.25 - (YY - HORIZON) / 60, 0.3, 1)
    lit = (YY > HORIZON + 1) & wink & (hash2(dash, YY, 7) > 1 - 0.05 * far_away)
    path = np.abs(XX - moon_x) < 3 + (YY - HORIZON) * 0.1
    lit |= (YY > HORIZON) & path & wink & (hash2(dash, YY, 4) > 0.62) & (day < 0.5)
    img[lit] += (255 - img[lit]) * (0.25 + 0.35 * (1 - day))


def falling(img, t, colour, count, weight):
    """Petals, leaves or snow: a few slow drifters, never a storm."""
    i = np.arange(count)
    laps = 2 + i % 2                                   # whole laps, so the loop is seamless
    y = (hash2(i, 1) * PH + t / LOOP * laps * PH) % PH
    x = (hash2(i, 2) * PW + 5 * np.sin(TAU * ((1 + i % 3) * t / LOOP + hash2(i, 3))) - 0.2 * y) % PW
    keep = hash2(i, 4) < weight
    img[y[keep].astype(int), x[keep].astype(int)] = colour


def fireflies(img, t, weight, count=16):
    """Summer night: slow wandering lights that breathe in and out."""
    i = np.arange(count)
    x = 70 + 100 * hash2(i, 1) + 9 * np.sin(TAU * ((1 + i % 3) * t / LOOP + hash2(i, 2)))
    y = 138 + 44 * hash2(i, 3) + 6 * np.sin(TAU * ((2 + i % 2) * t / LOOP + hash2(i, 4)))
    breath = np.clip(np.sin(TAU * (6 * t / LOOP + hash2(i, 5))), 0, 1) * weight
    for fx, fy, b in zip(x, y, breath):
        halo(img, fx, fy, 4.5, (150, 190, 60), b)
        if b > 0.3:
            img[int(fy), int(fx)] = (240, 255, 150)


def lanterns(img, glow, night):
    """Paper screens and stone lanterns light up warm after dark."""
    img[glow] += (rgb(255, 196, 104)[0] - img[glow]) * night
    for x, y, r in ((31, 119, 16), (66, 118, 10), (126, 175, 12)):
        halo(img, x, y, r, (120, 70, 20), night)


def scene(t):
    """Compose one frame at time t (seconds)."""
    k, f, day = timeline(t)
    a, b, b_season = ART[k], ART[(k + 1) % 4], SEASONS[(k + 1) % 4]
    far, mid, fore = (a[i] * (1 - f) + b[i] * f for i in range(3))
    mix = lambda key: np.float32(SEASONS[k][key]) * (1 - f) + np.float32(b_season[key]) * f
    dusk = 4 * day * (1 - day)
    light = rgb(0.30, 0.38, 0.70)[0] * (1 - day) + day + rgb(0.25, -0.02, -0.12)[0] * dusk
    img, horizon = sky(t, mix("sky"), day)
    moon_x = moon(img, t, day)
    over(img, np.roll(CLOUDS, int(t / LOOP * PW), 1) * (0.25 + 0.6 * day), light)
    hazy = far[..., :3] * light * (1 - HAZE) + far[..., 3:] * HAZE * horizon
    over(img, np.concatenate([hazy, far[..., 3:]], -1))
    mist = 0.55 * np.exp(-((YY - HORIZON) / 5.0) ** 2)[..., None]
    img += (horizon * 1.05 - img) * mist
    lake(img, t, mix("water"), mid, light, a[3][0], moon_x, day)
    over(img, mid, light)
    over(img, fore, light)
    lanterns(img, a[3][0] | a[3][1], 1 - day)
    for s, w in ((k, 1 - f), ((k + 1) % 4, f)):
        falling(img, t, SEASONS[s]["drift"], SEASONS[s]["flakes"], w)
    fireflies(img, t, (1 - day) * ((k == 1) * (1 - f) + (k == 0) * f))
    img = np.clip(img, 0, 255).astype(np.uint8)
    return img.repeat(2, 0).repeat(2, 1)
