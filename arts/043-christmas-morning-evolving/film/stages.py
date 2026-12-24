# stages.py: the three drawn stages of the room in scene.py, all 1080 x 1200:
#   s1 ascii (041's method), s2 dot matrix (034's look), s3 pixel art; plus the opening and the wave.
#   python stages.py outdir [s1 s2 s3 open wave]
import math, os, sys
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageFilter
import scene as S, core

PW, PH = S.PW, S.PH
SUND = np.array(S.SUN) / np.linalg.norm(S.SUN)
FIREP = np.array([0.42, 0.32, S.FZ])


def smooth(a, b, x):
    x = np.clip((x - a) / (b - a), 0, 1)
    return x * x * (3 - 2 * x)


def hash01(x):
    return np.modf(np.sin(x * 127.1 + 311.7) * 43758.5453)[0] % 1.0


def vnoise(x, y):
    xi, yi = np.floor(x), np.floor(y)
    fx, fy = x - xi, y - yi
    fx, fy = fx * fx * (3 - 2 * fx), fy * fy * (3 - 2 * fy)
    h = lambda i, j: hash01(i + j * 57.0)
    return (h(xi, yi) * (1 - fx) + h(xi + 1, yi) * fx) * (1 - fy) + (h(xi, yi + 1) * (1 - fx) + h(xi + 1, yi + 1) * fx) * fy


# ---------------------------------------------------------------- what the camera sees
class Buf:
    pass


_CACHE = {}


def buffers(pose, w, h, **kw):
    """per pixel: tag, object key, point, normal, base colour (with each material's pattern), sun, fire.
    kw: the cat's pose (up, turn, swish, breath, ear, lift) and whether the fire burns (flame)"""
    ck = (pose, w, h) + tuple(sorted(kw.items()))
    if ck in _CACHE:
        return _CACHE[ck]
    pr = S.build(pose, **kw)
    curled = kw.get("up", 0.0 if pose == "curl" else 1.0) < 0.5
    D, T, P, N, ID = core.gbuffer(pr, w, h)
    tags = np.array([p["tag"] for p in pr] + ["void"])
    grps = np.array([p["grp"] if p["grp"] not in ("shell", "in", "out") else p["tag"] for p in pr] + ["void"])
    b = Buf()
    b.w, b.h, b.pr = w, h, pr
    b.tag, b.key = tags[ID].copy(), grps[ID].copy()
    b.col = np.array([p["col"] for p in pr] + [(0, 0, 0)])[ID].copy()
    b.sub = np.zeros(len(D))                        # a pattern inside the material: 0 plain, 1 its second tone, -1 a seam
    b.pid = ID.copy()
    # the village, painted on the plane z = ZH
    th = (S.ZH - core.EYE[2]) / D[:, 2]
    hx, hy = core.EYE[0] + th * D[:, 0], core.EYE[1] + th * D[:, 1]
    far = (T > th) & (th > 0)
    for k, (cx, wd, hh, hr, hc) in enumerate(S.HOUSES):
        u = np.abs(hx - cx)
        roofy = hh + hr * (1 - u / (wd / 2))
        inside = far & (hy > -0.2) & (u < wd / 2 + 0.35) & (hy < roofy + 0.30)
        wall = inside & (u < wd / 2) & (hy < roofy)
        snow = inside & ~wall & (hy > hh - 0.4)
        win = wall & (((np.abs(u - wd * 0.26) < 0.35) & (hy > 0.9) & (hy < 1.9)) | ((u < 0.3) & (hy > hh + 0.2) & (hy < hh + 0.95)))
        for m, tg, c in ((wall, "house", hc), (snow, "roof", (0.86, 0.90, 1.0)), (win, "hwin", (1.0, 0.75, 0.35))):
            b.tag[m], b.key[m], b.col[m] = tg, "house%d" % k, c
            T[m] = th[m]
            P[m] = np.stack([hx[m], hy[m], np.full(m.sum(), S.ZH)], 1)
            N[m] = (0, 0.5, -0.87) if tg == "roof" else (0, 0, -1)
            b.pid[m] = 1000 + k
    b.D, b.T, b.P, b.N = D, T, P, N
    x, y, z = P[:, 0], P[:, 1], P[:, 2]
    tg = b.tag
    # patterns
    m = tg == "floor"
    b.sub[m & (np.abs((x / 0.135) % 1.0 - 0.5) > 0.44)] = -1
    b.sub[m & (np.abs((z + 1.3 * np.floor(x / 0.135) * 0.37) / 1.9 % 1.0 - 0.5) > 0.492)] = -1
    b.plank = np.floor(x / 0.135)
    m = tg == "stone"
    b.stone = np.zeros(len(D))
    b.seamv = np.zeros(len(D))
    for face, a0, a1, y0, y1, sh in S.stones():
        a = z if face == "x" else x
        onface = (np.abs(N[:, 0]) > 0.5) if face == "x" else (np.abs(N[:, 2]) > 0.5)
        q = m & onface & (a >= a0) & (a < a1) & (y >= y0) & (y < y1)
        b.stone[q] = sh
        e = 0.014
        b.sub[q & ((a - a0 < e) | (a1 - a < e) | (y - y0 < e) | (y1 - y < e))] = -1
        b.seamv[q & ((a - a0 < e) | (a1 - a < e))] = 1
    m = tg == "rug"
    cx, cz, hx_, hz_ = S.RUG
    ed = np.minimum(hx_ - np.abs(x - cx), hz_ - np.abs(z - cz))
    b.sub[m & (ed > 0.06) & (ed < 0.09)] = 1
    b.sub[m & (ed <= 0.06)] = 2
    b.sub[m & (ed > 0.205) & (ed < 0.225)] = 1
    dia = np.abs((x - cx) * 9 % 1 - 0.5) + np.abs((z - cz) * 9 % 1 - 0.5)
    b.sub[m & (ed > 0.26) & (dia < 0.17)] = 1
    m = tg == "gift"
    for k in np.unique(ID[m]):
        p = pr[k]
        q = ID == k
        c = core.pivot(p)
        loc = core.rot(P[q] - c, -p["yaw"])
        if p["pat"] == "stripe":
            b.sub[q] = (((loc[:, 0] + loc[:, 1] + loc[:, 2]) * 7) % 1.0 > 0.62) * 1.0
        elif p["pat"] == "dots":
            g = loc * 11
            d = np.sort(np.abs(g % 1.0 - 0.5), 1)[:, :2]
            b.sub[q] = (np.hypot(d[:, 0], d[:, 1]) < 0.27) * 1.0
    m = tg == "fir"
    b.sub[m] = vnoise(x[m] * 9 + z[m] * 9, y[m] * 13) + 0.35 * (((y[m] * 7.5) % 1.0) - 0.5)
    m = np.isin(tg, ["catbody", "cathead", "cattail"])
    b.sub[m] = (np.sin(y[m] * 38 + 2.5 * np.sin((x[m] + z[m]) * 16) + (22 * (x[m] - z[m]) if curled else 0)) > 0.45) * 1.0
    m = tg == "curtain"
    b.sub[m] = np.sin(x[m] * 2 * math.pi * 5.5 / 0.32)
    m = tg == "knit"
    b.sub[m] = ((y[m] * 28 + z[m] * 18) % 1.0 > 0.5) * 1.0
    m = tg == "wall"
    b.sub[m] = 0
    # light
    b.out = z > S.RZ + 0.12
    ndl = np.clip(-(N @ SUND), 0, 1)
    lit = ndl > 0
    lit &= ~b.out
    blockers = [p for p in pr if p["tag"] not in ("floor", "sky", "snow", "pine")]
    O = P + N * 2e-3
    idx = np.where(lit)[0]
    sh = np.zeros(len(D), bool)
    sh[idx] = core.shadowed(O[idx], -SUND, 60.0, blockers)
    b.sun = np.where(b.out, np.clip(ndl + 0.25, 0, 1), ndl * (~sh) * lit)
    v = FIREP - P
    d = np.linalg.norm(v, axis=1)
    b.fire = np.clip(np.clip((N * v).sum(1) / d, 0, 1) / (0.35 + d * d), 0, 1.3) * (~b.out)
    b.fire[(tg == "soot") | (tg == "log")] = 1.2
    bl = np.zeros(len(D))
    for pos, c, kind in S.bulbs():
        dd = ((P - np.array(pos)) ** 2).sum(1)
        bl += 0.004 / (0.004 + dd)
    b.bulb = np.clip(bl, 0, 3) * (~b.out)
    b.up = N[:, 1]
    b.depth = T
    for k, v in list(vars(b).items()):                 # many poses are kept: keep them small
        if isinstance(v, np.ndarray) and v.dtype == np.float64:
            setattr(b, k, v.astype(np.float32))
    _CACHE[ck] = b
    return b


def marks(w, h):
    """screen positions of the small bright things: bulbs, star, flame centre"""
    bx, by, bz = core.project(np.array([p for p, c, k in S.bulbs()]), w, h)
    sx, sy, sz = core.project(np.array(S.STAR), w, h)
    return (bx, by, bz), (sx[0], sy[0], sz[0])


def visible(b, pts, tol=0.12):
    """which world points are not hidden behind something"""
    x, y, zc = core.project(pts, b.w, b.h)
    xi, yi = np.clip(x.astype(int), 0, b.w - 1), np.clip(y.astype(int), 0, b.h - 1)
    d = np.linalg.norm(pts - core.EYE, axis=1)
    return (b.T.reshape(b.h, b.w)[yi, xi] > d - tol) & (x >= 0) & (x < b.w) & (y >= 0) & (y < b.h), x, y


# ---------------------------------------------------------------- 2: dot matrix
def shade(b, amb, sunc, firec, bulbk, skyc, skyh, outk=1.0, patk=1.0, sun=None):
    """a soft, continuous picture of the room (for the dots)"""
    tg, col = b.tag, b.col.copy()
    x, y, z = b.P[:, 0], b.P[:, 1], b.P[:, 2]
    s = b.sub
    col[tg == "floor"] *= (0.86 + 0.28 * hash01(b.plank[tg == "floor"]))[:, None]
    col[(tg == "floor") & (s < 0)] *= 0.55
    m = tg == "stone"
    col[m] *= (0.72 + 0.5 * b.stone[m])[:, None]
    col[m & (s < 0)] *= 0.45
    m = tg == "rug"
    col[m & (s == 1)] = (0.80, 0.68, 0.45)
    col[m & (s == 2)] = (0.10, 0.10, 0.22)
    m = tg == "gift"
    for k in np.unique(b.pid[m]):
        q = (b.pid == k) & (s > 0)
        p = b.pr[k]
        col[q] = (0.78, 0.12, 0.12) if (p["pat"] == "dots" and p["col"] == S.WHITE) else (0.95, 0.93, 0.88) if p["pat"] == "dots" \
            else np.clip(np.array(p["col"]) * 1.9 + 0.1, 0, 1)
    m = tg == "fir"
    col[m] *= (0.55 + 0.9 * np.clip(s[m], 0, 1.2))[:, None]
    m = np.isin(tg, ["catbody", "cathead", "cattail"])
    col[m & (s > 0)] *= 0.70
    col[m] *= np.array([2.0, 1.5, 1.1])                     # ginger even in blue light
    col[tg == "catear"] = np.array(S.GINGER) * 1.2
    m = tg == "curtain"
    col[m] *= (0.75 + 0.3 * s[m])[:, None]
    m = tg == "knit"
    col[m] *= (0.88 + 0.12 * s[m])[:, None]
    hemi = 0.62 + 0.38 * b.up
    sun = b.sun if sun is None else sun                 # the film lets the sun in a little at a time
    light = np.array(amb)[None] * hemi[:, None] + np.array(sunc)[None] * sun[:, None] + np.array(firec)[None] * b.fire[:, None] \
        + np.array([1.0, 0.72, 0.38])[None] * (bulbk * b.bulb)[:, None]
    img = col * light
    m = tg == "sky"
    hgt = np.clip(b.D[:, 1] / 0.5, 0, 1)
    img[m] = np.array(skyh)[None] * (1 - hgt[m])[:, None] ** 2 + np.array(skyc)[None] * (1 - (1 - hgt[m]) ** 2)[:, None]
    o = b.out & ~m
    img[o] = col[o] * (np.array(amb) * 1.2 + np.array(sunc) * 0.55 * b.sun[o][:, None]) * outk
    img[tg == "hwin"] = (1.0, 0.72, 0.32)
    img[tg == "flame"] = np.array(firec) / max(max(firec), 1e-3) * np.array([1.0, 0.85, 0.5])
    img[tg == "star"] = np.array(S.GOLD) * (0.35 + bulbk)
    return np.clip(img, 0, None).reshape(b.h, b.w, 3)


def splat(img, px, py, col, core_=1.0, halo=0.3):
    h, w = img.shape[:2]
    for x, y in zip(px, py):
        xi, yi = int(x), int(y)
        if 1 <= xi < w - 1 and 1 <= yi < h - 1:
            img[yi, xi] = np.maximum(img[yi, xi], np.array(col) * core_)
            for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                img[yi + dy, xi + dx] += np.array(col) * halo


CELL = 4


def dots(img, seed=7, CELL=CELL):
    """034's finish: every scene pixel one soft round dot with a dark gap; bright parts bloom; a little grain"""
    H, W = img.shape[:2]
    yy, xx = np.mgrid[0:CELL, 0:CELL] + 0.5
    DOT = (np.clip(CELL * 0.50 - np.hypot(yy - CELL / 2, xx - CELL / 2), 0, 1) ** 0.8 + 0.07) * 1.5
    s = img.astype(np.float32)
    out = np.empty((H * CELL, W * CELL, 3), np.int16)
    for dy in range(CELL):
        for dx in range(CELL):
            out[dy::CELL, dx::CELL] = s * DOT[dy, dx]
    glow_ = Image.fromarray(np.clip(s * 0.9 - 140, 0, 255).astype(np.uint8)).resize((W // 2, H // 2), Image.BILINEAR)
    out += np.asarray(glow_.resize((W * CELL, H * CELL), Image.BICUBIC), np.int16)
    out += np.random.default_rng(seed).normal(0, 4.0, (H * CELL, W * CELL)).astype(np.int16)[..., None]
    return np.clip(out, 0, 255).astype(np.uint8)


def stage2():
    w, h = PW // CELL, PH // CELL
    b = buffers("curl", w, h)
    img = shade(b, amb=(0.20, 0.23, 0.36), sunc=(1.25, 0.62, 0.30), firec=(0.9, 0.36, 0.12), bulbk=0.0,
                skyc=(0.30, 0.36, 0.60), skyh=(1.0, 0.62, 0.42), outk=1.0)
    (bx, by, bz), star = marks(w, h)
    pts = np.array([p for p, c, k in S.bulbs()])
    vis, bx, by = visible(b, pts)
    on = vis & (np.arange(len(pts)) % 3 == 0)                 # the first few bulbs are coming on
    splat(img, bx[on], by[on], (1.0, 0.70, 0.34), 1.0, 0.22)
    # embers
    rng = np.random.default_rng(3)
    m = (b.tag == "log").reshape(h, w)
    e = rng.random((h, w)) < 0.5
    img[m & e] = (1.0, 0.36, 0.08)
    sx, sy, _ = core.project(np.array(S.STAR), w, h)
    im = Image.new("L", (w * 4, h * 4), 0)
    r = (w / 2) / core.TANH * S.STAR_R / np.linalg.norm(np.array(S.STAR) - core.EYE)
    ImageDraw.Draw(im).polygon(star_poly(sx[0] * 4, sy[0] * 4, r * 4), fill=255)
    a = (np.asarray(im.resize((w, h), Image.LANCZOS)) / 255.0)[..., None]
    img[(b.tag == "star").reshape(h, w)] = img[2, 2]
    back = np.roll(img, 12, 1)
    m = (b.tag == "star").reshape(h, w)
    img[m] = back[m]
    img = img * (1 - a) + np.array([0.50, 0.40, 0.20]) * a
    img = np.clip(img, 0, 1) ** (1 / 1.9)
    return Image.fromarray(dots((img * 255).astype(np.uint8)))


# ---------------------------------------------------------------- 3: pixel art
def hx(s):
    return tuple(int(s[i:i + 2], 16) for i in (0, 2, 4))


RAMP = dict(                                           # dark -> light, hue shifting towards warm
    wall=[hx("6e5560"), hx("a8846c"), hx("d6b488"), hx("f2dca6")],
    wood=[hx("2e1c24"), hx("58302a"), hx("8c5230"), hx("be8244"), hx("e6b86a")],
    stone=[hx("3a3644"), hx("625c66"), hx("928a86"), hx("c4b8a2")],
    fir=[hx("0e2428"), hx("164030"), hx("286436"), hx("4e8c3c"), hx("96bc50")],
    teal=[hx("123438"), hx("1c5a50"), hx("36866a"), hx("74b888")],
    red=[hx("3c1026"), hx("7a182c"), hx("b42c30"), hx("e0583c"), hx("f69a66")],
    gold=[hx("7a4420"), hx("b87428"), hx("e8ae3c"), hx("fcde78"), hx("fff8cc")],
    ginger=[hx("5a2a20"), hx("9c5026"), hx("d4843a"), hx("f4b868")],
    blue=[hx("1a2048"), hx("2c4684"), hx("4e7cc0"), hx("92b8e4")],
    white=[hx("7c7c9c"), hx("b0b4cc"), hx("dcdee8"), hx("f8f6ee")],
    purple=[hx("4a2058"), hx("864290"), hx("b876b8")],
    black=[hx("160e1a")])
TAGRAMP = dict(wall="wall", ceil="wall", floor="wood", beam="wood", mantel="wood", trunk="wood", leg="wood", log="wood",
               stone="stone", hearth="stone", soot="black", fir="fir", garland="fir", pine="fir", velvet="teal",
               curtain="red", skirt="red", rug="red", knit="wall", fringe="wall", cuff="white", frame="white", skirting="white",
               snow="white", snowcap="white", roof="white", star="gold", rod="gold", flame="gold", hwin="gold",
               catbody="ginger", cathead="ginger", cattail="ginger", catear="ginger", house="wall", sky="blue", void="black")
BAYER = np.array([[0, 8, 2, 10], [12, 4, 14, 6], [3, 11, 1, 9], [15, 7, 13, 5]]) / 16.0 - 0.47


def ramp_of(col):
    """which ramp paints a thing of this colour (presents, stockings, baubles, ribbons)"""
    r, g, bl = col
    if r > 0.8 and g > 0.8 and bl > 0.75:
        return "white"
    if r > 0.75 and g > 0.5 and bl < 0.4:
        return "gold"
    if r > 0.45 and g < 0.2 and bl > 0.4:
        return "purple"
    if r > 0.5 and g < 0.25:
        return "red"
    if bl > 0.5 and r < 0.3:
        return "blue"
    if g > r and g > bl:
        return "fir"
    return "white"


def stage3(pose="sit", b=None, fire=1.0, tw=0, sun=1.0):
    """pixel art. fire 0..1: embers -> a full fire; tw: the frame of the twinkle; sun 0..1: how far the morning has come"""
    w, h = 216, 240
    b = b or buffers(pose, w, h)
    tg, s = b.tag, b.sub
    n = w * h
    names = np.array([TAGRAMP.get(t, "") for t in tg], dtype=object)
    for k in range(len(S.HOUSES)):
        names[(b.pid == 1000 + k) & (tg == "house")] = ("red", "wall", "blue", "red", "wall", "stone")[k]
    for k in np.unique(b.pid[names == ""]):
        names[b.pid == k] = ramp_of(b.pr[k]["col"])
    # light, as a level 0..1
    hemi = 0.5 + 0.5 * b.up
    lv = 0.30 + 0.20 * hemi + 0.50 * sun * b.sun + (0.22 + 0.33 * fire) * np.clip(b.fire, 0, 1) + 0.10 * np.clip(b.bulb, 0, 1.5) - 0.07 * (1 - sun)
    side = np.clip(b.N @ np.array([0.75, 0.25, -0.6]), -1, 1)          # the side towards us and the fill reads lighter
    lv += 0.12 * side
    wl = np.isin(tg, ["wall", "ceil"])
    lv[wl] -= 0.10 * np.clip(b.bulb[wl], 0, 1.5)
    lv[b.out] = 0.42 + 0.45 * b.sun[b.out] * (0.5 + 0.5 * sun)
    lv[tg == "house"] = 0.40
    lv[np.isin(tg, ["knit", "fringe"])] += 0.3
    lv = np.clip(lv, 0, 1)
    yy, xx = np.mgrid[0:h, 0:w]
    dith = BAYER[yy % 4, xx % 4].ravel()
    soft = np.isin(tg, ["wall", "ceil", "floor", "rug", "sky", "snow"])   # where a band may dither into the next
    out = np.zeros((n, 3), np.uint8)
    idxs = np.zeros(n, int)
    for name in np.unique(names):
        m = names == name
        r = np.array(RAMP[name])
        k = lv[m] * (len(r) - 0.001)
        if name == "wall":
            k = lv[m] * 1.6 * (len(r) - 0.001) - 0.3
        k = k + np.where(soft[m], dith[m] * 0.34, 0)
        idxs[m] = np.clip(k.astype(int), 0, len(r) - 1)
    # patterns move a pixel along its ramp, or onto another ramp
    m = (tg == "floor") & (s < 0)
    idxs[m] -= 1
    m = tg == "floor"
    idxs[m] += (hash01(b.plank[m]) > 0.72)
    m = tg == "stone"
    idxs[m] += (b.stone[m] > 0.66) * 1 - (b.stone[m] < 0.25) * 1
    idxs[m & (s < 0)] = 0
    m = tg == "fir"
    idxs[m] = np.clip(idxs[m] + np.where(s[m] > 0.78, 1, np.where(s[m] < 0.30, -1, 0)), 0, 4)
    m = np.isin(tg, ["catbody", "cathead", "cattail"]) & (s > 0)
    idxs[m] -= 1
    idxs[tg == "catear"] = np.maximum(idxs[tg == "catear"], 2)
    m = (tg == "curtain")
    idxs[m] += np.where(s[m] > 0.55, 1, np.where(s[m] < -0.55, -1, 0))
    m = (tg == "knit") & (s > 0) & (yy.ravel() % 2 == 0)
    idxs[m] -= 1
    for name in np.unique(names):
        m = names == name
        r = np.array(RAMP[name])
        out[m] = r[np.clip(idxs[m], 0, len(r) - 1)]
    m = (tg == "rug") & (s == 1)
    out[m] = np.array(RAMP["gold"])[np.clip(idxs[m] - 1, 1, 3)]
    m = (tg == "rug") & (s == 2)
    out[m] = np.array(RAMP["blue"])[np.clip(idxs[m] - 2, 0, 1)]
    m = (tg == "gift") & (s > 0)
    for k in np.unique(b.pid[m]):
        q = (b.pid == k) & (s > 0)
        p = b.pr[k]
        if p["pat"] == "dots":
            out[q] = RAMP["red"][2] if p["col"] == S.WHITE else RAMP["white"][3]
        else:
            r = np.array(RAMP[ramp_of(p["col"])])
            out[q] = r[np.clip(idxs[q] + 1, 0, len(r) - 1)]
    # sky: a banded dawn
    m = tg == "sky"
    hgt = np.clip(b.D[m, 1] / 0.42 + dith[m] * 0.10, 0, 1)
    skyr = np.array([RAMP["gold"][4], RAMP["red"][4], RAMP["blue"][3], RAMP["blue"][3], RAMP["blue"][2]])
    out[m] = skyr[np.clip((hgt * 5).astype(int), 0, 4)]
    out[tg == "hwin"] = RAMP["gold"][3]
    m = tg == "flame"
    u = (b.P[m, 2] - S.FZ) / 0.30                              # tongues of flame: pointed, taller in the middle
    v = (b.P[m, 1] - 0.14) / 0.40
    Hh = (0.45 + 0.55 * np.abs(np.sin(u * 5.2 + 0.9 + 1.9 * tw))) * np.sqrt(np.clip(1 - u * u, 0, 1)) + 0.05   # the tongues change places
    Hh = Hh * (0.12 + 0.88 * fire) * (1.0 + 0.10 * ((tw * 7) % 3 - 1)) if fire > 0.02 else Hh * 0
    fy = v / np.maximum(Hh, 1e-3) + 0.25 * np.abs(u)
    fl = np.array([RAMP["gold"][4], RAMP["gold"][3], RAMP["gold"][2], RAMP["red"][3], RAMP["black"][0]])[np.clip((fy * 4).astype(int), 0, 4)]
    out[m] = fl
    flame_back = np.zeros(n, bool)
    flame_back[np.where(m)[0][fy >= 1.0]] = True
    m = tg == "log"
    out[m] = np.where((hash01(xx.ravel()[m] * 3.1 + yy.ravel()[m] * 7.7 + 0.37 * (tw % 4)) > 0.6)[:, None], RAMP["red"][3], RAMP["wood"][1])
    m = tg == "soot"
    out[m] = np.where((b.fire[m] > 0.9)[:, None] & (b.P[m, 1] < 0.5)[:, None], RAMP["red"][0], RAMP["black"][0])
    img = out.reshape(h, w, 3)
    # outlines: where a nearer thing ends, its last pixel takes its ramp's darkest tone; not along edges that catch the sun
    key, dep = b.key.reshape(h, w), b.T.reshape(h, w)
    nm = names.reshape(h, w)
    quiet = np.isin(key, ["wall", "floor", "ceil", "sky", "snow", "void", "skirting", "soot", "flame", "rug", "hearth"])
    edge = np.zeros((h, w), bool)
    for dy, dx in ((0, 1), (0, -1), (1, 0), (-1, 0)):
        k2 = np.roll(key, (dy, dx), (0, 1))
        d2 = np.roll(dep, (dy, dx), (0, 1))
        edge |= (k2 != key) & (dep < d2 - 0.02)
    edge &= ~quiet
    edge &= ~flame_back.reshape(h, w)
    edge[0, :] = edge[-1, :] = edge[:, 0] = edge[:, -1] = False
    sunny = (b.sun.reshape(h, w) > 0.3) & (b.up.reshape(h, w) > 0.3)
    edge &= ~sunny
    dark = np.zeros((h, w, 3), np.uint8)
    for name in np.unique(nm):
        dark[nm == name] = RAMP[name][0]
    img[edge] = dark[edge]
    # a light upper edge where the sun or the lamp side catches a top
    # bulbs, star, baubles' glints
    pts = np.array([p for p, c, k in S.bulbs()])
    vis, bx, by = visible(b, pts)
    for j, (x, y) in enumerate(zip(bx[vis], by[vis])):
        xi, yi = int(x), int(y)
        if 1 <= xi < w - 1 and 1 <= yi < h - 1:
            if (j + tw) % 3 == 0:                              # twinkling: every third bulb rests, in turn
                img[yi, xi] = RAMP["gold"][2]
                continue
            img[yi, xi] = RAMP["gold"][4]
            for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                if tuple(img[yi + dy, xi + dx]) != RAMP["gold"][4]:
                    img[yi + dy, xi + dx] = RAMP["gold"][2]
    for p in b.pr:
        if p["tag"] == "bauble":
            v, x, y = visible(b, np.array([p["c"]]), 0.2)
            if v[0] and 1 <= int(x[0]) - 1 and int(y[0]) - 1 >= 1:
                img[int(y[0]) - 1, int(x[0]) - 1] = RAMP["white"][3]
    sx, sy, _ = core.project(np.array(S.STAR), w, h)
    star_px(img, sx[0], sy[0], core.TANH and (w / 2) / core.TANH * S.STAR_R / np.linalg.norm(np.array(S.STAR) - core.EYE))
    # the cat's ears get a pink inside? it is seen from behind: no. A lighter rim where the sun catches its fur
    cat = np.isin(key, ["cat"])
    rim = cat & ~np.roll(cat, 1, 1) | cat & ~np.roll(cat, 1, 0)
    rimlit = rim & (np.roll(b.sun.reshape(h, w), -1, 1) > 0.2) | rim & (b.sun.reshape(h, w) > 0.05)
    img[rimlit & ~edge] = RAMP["ginger"][3]
    return img


def star_poly(cx, cy, r, rot=0.0):
    return [(cx + r * (1.0 if i % 2 == 0 else 0.42) * math.cos(math.pi / 2 + i * math.pi / 5 + rot),
             cy - r * (1.0 if i % 2 == 0 else 0.42) * math.sin(math.pi / 2 + i * math.pi / 5 + rot)) for i in range(10)]


def star_px(img, cx, cy, r):
    h, w = img.shape[:2]
    im = Image.new("L", (w, h), 0)
    ImageDraw.Draw(im).polygon(star_poly(cx, cy, r + 0.6), fill=255)
    m = np.asarray(im) > 0
    grow = m | np.roll(m, 1, 0) | np.roll(m, -1, 0) | np.roll(m, 1, 1) | np.roll(m, -1, 1)
    img[grow & ~m] = RAMP["gold"][0]
    img[m] = RAMP["gold"][3]
    inner = m & np.roll(m, 1, 0) & np.roll(m, -1, 0) & np.roll(m, 1, 1) & np.roll(m, -1, 1)
    img[inner] = RAMP["gold"][4]


def clean(img, key=None):
    """no orphan pixels: a pixel none of whose 4 neighbours shares its colour takes the commonest neighbour"""
    h, w = img.shape[:2]
    code = img[..., 0].astype(int) * 65536 + img[..., 1].astype(int) * 256 + img[..., 2]
    nb = [np.roll(code, sh, ax) for sh, ax in ((1, 0), (-1, 0), (1, 1), (-1, 1))]
    lonely = np.ones((h, w), bool)
    for q in nb:
        lonely &= q != code
    keep = np.zeros((h, w), bool)
    for c in (RAMP["gold"][4], RAMP["white"][3]):             # bulbs and glints are meant to be single pixels
        keep |= code == c[0] * 65536 + c[1] * 256 + c[2]
    lonely &= ~keep
    ys, xs = np.where(lonely)
    out = img.copy()
    for y, x in zip(ys, xs):
        if 0 < y < h - 1 and 0 < x < w - 1:
            cs = [nb[i][y, x] for i in range(4)]
            c = max(set(cs), key=cs.count)
            out[y, x] = (c >> 16, (c >> 8) & 255, c & 255)
    return out


def stage3_png():
    img = clean(stage3())
    ncol = len(np.unique(img.reshape(-1, 3), axis=0))
    print("pixel art colours:", ncol)
    return Image.fromarray(img).resize((PW, PH), Image.NEAREST), img


# ---------------------------------------------------------------- 1: ascii
CW, CH = 9, 12
COLS, ROWS = PW // CW, PH // CH
FONT = "/usr/share/fonts/truetype/dejavu/DejaVuSansMono-Bold.ttf"
CHARS = "".join(chr(i) for i in range(32, 127)) + "·°¯█"
GI = {c: i for i, c in enumerate(CHARS)}


def fam(s):
    return np.array([GI[c] for c in s])


FAM = dict(wall=fam("  . ·.:"), ceil=fam("  . ·:"), floor=fam(" ..-~="), beam=fam("=##"), mantel=fam("=##"), stone=fam(" ..:;i"),
           hearth=fam("-=="), soot=fam("  . "), fir=fam(".'^v*A"), garland=fam("'^*"), trunk=fam("|H"), velvet=fam(".:;%%"),
           curtain=fam(":|!I"), skirt=fam("~~="), rug=fam(".::;+"), knit=fam(".~sS"), fringe=fam("'\"!"), cuff=fam("oO0"),
           frame=fam("=##"), skirting=fam("__="), snow=fam(" .·:"), snowcap=fam("·:*"), roof=fam("·:*"), house=fam(".:+"),
           sky=fam("    .  "), pine=fam("'^A"), catbody=fam("ooO0@@"), cathead=fam("ooO0@@"), cattail=fam("sSS$"),
           catear=fam("AA"), gift=fam(":+=#"), ribbon=fam("+X"), bow=fam("&8"), sock=fam("oO0"), bauble=fam("oO@"),
           star=fam("*"), rod=fam("-="), log=fam("=#"), flame=fam("'^(){}"), leg=fam("|#"), hwin=fam("o#"), void=fam(" "))


def make_atlas():
    font = ImageFont.truetype(FONT, 13)
    out = np.zeros((len(CHARS), CH, CW), np.float32)
    for i, ch in enumerate(CHARS):
        im = Image.new("L", (CW, CH), 0)
        ImageDraw.Draw(im).text((CW / 2, 10 if ch == "¯" else 9), ch, font=font, fill=255, anchor="ms")
        out[i] = np.asarray(im) / 255
    return out


ATLAS = make_atlas()


def stroke(tx, ty, nx, ny):
    """041: the glyph that leans like the line: tangent (tx, ty), y down, outward normal (nx, ny)"""
    a = np.degrees(np.arctan2(ty, tx)) % 180
    g = np.full(np.shape(a), GI["-"])
    g[(a > 28) & (a <= 74)] = GI["\\"]
    g[(a > 74) & (a < 106)] = GI["|"]
    g[(a >= 106) & (a < 152)] = GI["/"]
    up = (a > 62) & (a < 118)
    g[up & (nx < -0.45) & (np.abs(a - 90) > 9)] = GI["("]
    g[up & (nx > 0.45) & (np.abs(a - 90) > 9)] = GI[")"]
    flat = (a <= 28) | (a >= 152)
    g[flat & (ny > 0.3)] = GI["_"]
    g[flat & (ny < -0.3)] = GI["¯"]
    return g


def ascii_grid(pose="curl", tags=False, **kw):
    """the room as glyph + colour per cell, before dawn"""
    sx, sy = 3, 4                                            # samples per cell (each 3 px square)
    w, h = COLS * sx, ROWS * sy
    b = buffers(pose, w, h, **kw)
    tg = b.tag.reshape(ROWS, sy, COLS, sx).transpose(0, 2, 1, 3).reshape(ROWS, COLS, -1)
    bkey = np.where(b.tag == "cattail", "cattail", np.where(np.isin(b.tag, ["cathead", "catear"]), "cathead", b.key))   # the cat's head and tail get outlines of their own
    key = bkey.reshape(ROWS, sy, COLS, sx).transpose(0, 2, 1, 3).reshape(ROWS, COLS, -1)
    cell = lambda a: a.reshape(ROWS, sy, COLS, sx).transpose(0, 2, 1, 3).reshape(ROWS, COLS, -1)
    dep = cell(b.T)
    # the nearest thing in a cell owns it (so thin things survive), unless it has only a sliver
    order = np.argsort(dep, 2)
    own_i = order[:, :, 2]                                     # the third nearest sample: its thing covers >= 3 of 12 or nearly
    rr, cc = np.mgrid[0:ROWS, 0:COLS]
    own_tag, own_key = tg[rr, cc, own_i], key[rr, cc, own_i]
    mine = key == own_key[..., None]
    share = mine.mean(2)
    # light before dawn: a dim blue room; warm from the embers, glints
    hemi = 0.55 + 0.45 * b.up
    lv = cell(0.34 * hemi + 0.10 + 0.5 * np.clip(b.fire, 0, 1.0) + 0.0 * b.sun)
    lv = (lv * mine).sum(2) / np.maximum(mine.sum(2), 1)
    warm = cell(np.clip(b.fire * 0.55 - 0.08, 0, 0.6))
    warm = (warm * mine).sum(2) / np.maximum(mine.sum(2), 1)
    col = cell(b.col[:, 0]), cell(b.col[:, 1]), cell(b.col[:, 2])
    base = np.stack([(c * mine).sum(2) / np.maximum(mine.sum(2), 1) for c in col], -1)
    sub = (cell(b.sub) * mine).sum(2) / np.maximum(mine.sum(2), 1)
    stone_e = (cell((b.sub < 0) * 1.0) * mine).sum(2) / np.maximum(mine.sum(2), 1)
    G = np.zeros((ROWS, COLS), int)
    hsh = hash01(rr * 12.9898 + cc * 78.233)
    level = np.clip(lv * 1.5 + (hsh - 0.5) * 0.30, 0, 0.999)
    for t in np.unique(own_tag):
        m = own_tag == t
        f = FAM.get(t, FAM["gift"])
        G[m] = f[(level[m] * len(f)).astype(int)]
    # materials with a drawing of their own
    seamv = (cell(b.seamv) * mine).sum(2) / np.maximum(mine.sum(2), 1)
    m = (own_tag == "stone") & (stone_e > 0.22)
    G[m] = np.where(seamv[m] > 0.2, np.where(stone_e[m] - seamv[m] > 0.2, GI["+"], GI["|"]), GI["_"])
    seam = m.copy()
    m = (own_tag == "floor") & (stone_e > 0.25)
    G[m] = GI["_"]
    m = (own_tag == "rug") & (np.abs(sub - 1) < 0.4)
    G[m] = GI["x"]
    m = (own_tag == "rug") & (sub > 1.5)
    G[m] = GI["#"]
    m = (own_tag == "curtain")
    G[m] = np.where(sub[m] > 0.3, GI["|"], np.where(sub[m] < -0.3, GI[":"], GI["!"]))
    m = (own_tag == "gift") & (sub > 0.45)
    G[m] = GI["o"]
    # colour: the thing's own colour, cooled and dimmed; warmed where the embers reach
    lum = base.mean(2, keepdims=True)
    cool = (base * 0.62 + lum * 0.38 + 0.04) * np.array([0.66, 0.84, 1.30])
    wcol = base * np.array([1.35, 0.85, 0.45]) + np.array([0.25, 0.08, 0.0])
    bright = (0.95 + 1.05 * np.clip(lv, 0, 1))[..., None]
    C = cool * bright * (1 - warm[..., None]) + wcol * (0.5 + 0.6 * np.clip(lv, 0, 1))[..., None] * warm[..., None]
    C = np.maximum(C, np.array([0.16, 0.21, 0.38]))            # nothing drawn is quite black
    C[seam] *= 0.8
    outd = own_tag == "sky"
    C[outd] = (0.16, 0.22, 0.42)
    m = np.isin(own_tag, ["snow", "snowcap", "roof"])
    C[m] = np.array([0.36, 0.46, 0.72]) * (0.6 + 0.5 * hsh[m])[:, None]
    m = own_tag == "house"
    C[m] = np.array([0.26, 0.31, 0.52])
    C[np.isin(own_tag, ["fir", "garland"])] *= 1.55
    C[np.isin(own_tag, ["frame", "skirting"])] *= 0.72
    C[np.isin(own_tag, ["velvet"])] *= 1.5
    m = np.isin(own_tag, ["catbody", "cathead", "cattail", "catear"])     # the cat keeps its own colour: it is who we are looking at
    C[m] = np.array([1.0, 0.60, 0.24]) * (0.50 + 0.55 * np.clip(lv[m] * 1.6, 0, 1))[:, None]
    stripe = m & (sub > 0.5) & (own_tag != "catear")
    C[stripe] *= 0.60
    G[stripe & (own_tag != "cattail")] = GI["#"]
    C[own_tag == "catear"] = (1.0, 0.72, 0.40)
    # edges: where two things meet, a stroke that leans the way the outline leans, in the nearer thing's colour
    kk = bkey.reshape(h, w)
    dd = b.T.reshape(h, w)
    idmap = b.pid.reshape(h, w)
    E = np.zeros((ROWS, COLS), bool)
    ink = C.copy()
    quiet = ["sky", "void", "snow"]
    # foreground mask per cell neighbourhood: samples that belong to the owner of the cell
    own_full = np.repeat(np.repeat(own_key, sy, 0), sx, 1)
    fg = (kk == own_full).astype(np.float32)
    # gradient of the owner's mask around each cell, over a 3x3-cell window
    pad_y, pad_x = sy, sx
    gx = np.zeros((ROWS, COLS))
    gy = np.zeros((ROWS, COLS))
    kpad = np.pad(kk, ((pad_y, pad_y), (pad_x, pad_x)), mode="edge")
    for r in range(ROWS):
        for c in range(COLS):
            if share[r, c] > 0.97 and True:
                continue
            win = (kpad[r * sy:(r + 3) * sy, c * sx:(c + 3) * sx] == own_key[r, c]).astype(float)
            ys, xs = np.mgrid[0:3 * sy, 0:3 * sx]
            n1 = win.sum()
            if n1 < 2 or n1 > win.size - 2:
                continue
            mx, my = (xs * win).sum() / n1 - (xs.mean()), (ys * win).sum() / n1 - ys.mean()
            gx[r, c], gy[r, c] = -mx, -my                    # pointing out of the thing
            E[r, c] = True
    E &= ~np.isin(own_tag, quiet)
    nrm = np.hypot(gx, gy) + 1e-9
    nx, ny = gx / nrm, gy / nrm
    S_ = stroke(-ny, nx, nx, ny)
    strong = E & (share < 0.80) & (nrm > 0.25)
    G[strong] = S_[strong]
    boost = np.where(np.isin(own_tag, ["wall", "ceil", "floor"]), 1.0, 1.45)
    C[strong] = np.clip(C[strong] * boost[strong][:, None] + 0.05, 0, 1)
    m = strong & np.isin(own_tag, ["catbody", "cathead", "cattail", "catear"])
    C[m] = (1.0, 0.86, 0.62)                                   # its outline, bright
    # the small warm things: embers, a few bulbs, lit windows across the street, the star's glint
    G[own_tag == "hwin"] = GI["#"]
    C[own_tag == "hwin"] = (1.0, 0.66, 0.26)
    m = own_tag == "flame"
    G[m] = np.where(hsh[m] > 0.6, GI["*"], np.where(hsh[m] > 0.3, GI["."], GI[":"]))
    C[m] = np.array([1.0, 0.42, 0.10]) * (0.45 + 0.6 * hsh[m])[:, None]
    m = own_tag == "log"
    G[m] = np.where(hsh[m] > 0.72, GI["*"], np.where(hsh[m] > 0.45, GI["="], GI["-"]))
    C[m] = np.where((hsh[m] > 0.72)[:, None], np.array([1.0, 0.40, 0.08]) * (0.6 + 1.4 * (hsh[m] - 0.72))[:, None],
                    np.array([0.34, 0.12, 0.06]) * (0.6 + 0.8 * hsh[m])[:, None])
    pts = np.array([p for p, c, k in S.bulbs()])
    vis, bx, by = visible(b, pts)
    for i in np.where(vis)[0]:
        if i % 5 == 2:
            r, c = int(by[i] / sy), int(bx[i] / sx)
            G[r, c], C[r, c] = GI["°"], (1.0, 0.74, 0.36)
    sxp, syp, _ = core.project(np.array(S.STAR), w, h)
    r, c = int(syp[0] / sy), int(sxp[0] / sx)
    G[own_tag == "star"] = GI[" "]
    G[r - 2:r + 3, c - 2:c + 3][own_tag[r - 2:r + 3, c - 2:c + 3] != "fir"] = GI[" "]
    G[r, c], C[r, c] = GI["*"], (0.80, 0.78, 0.60)
    for dr, dc, ch in ((-1, 0, "|"), (1, 0, "|"), (0, -1, "-"), (0, 1, "-"), (-1, -1, "\\"), (1, 1, "\\"), (-1, 1, "/"), (1, -1, "/")):
        G[r + dr, c + dc], C[r + dr, c + dc] = GI[ch], (0.45, 0.50, 0.55)
    if tags:
        return G, np.clip(C, 0, 1), own_tag
    return G, np.clip(C, 0, 1)


def ascii_pixels(G, C, glow=0.40, back=None):
    ink = ATLAS[G].transpose(0, 2, 1, 3).reshape(PH, PW)[..., None]
    img = np.repeat(np.repeat(C, CH, 0), CW, 1) * ink
    small = Image.fromarray((np.clip(img, 0, 1) * 255).astype(np.uint8)).resize((PW // 3, PH // 3), Image.BILINEAR)
    halo = np.asarray(small.filter(ImageFilter.GaussianBlur(2.2)).resize((PW, PH), Image.BILINEAR)) / 255
    out = img + glow * halo
    if back is not None:
        out += back
    return Image.fromarray((np.clip(out, 0, 1) * 255).astype(np.uint8))


def stage1():
    G, C = ascii_grid("curl")
    return ascii_pixels(G, C)


# ---------------------------------------------------------------- the opening
def opening(t):
    """0.0: black and one blinking character; 0.8: it bursts and the first glyphs fly out; 1.5: much of the room is drawn"""
    G0, C0 = ascii_grid("curl")
    rr, cc = np.mgrid[0:ROWS, 0:COLS]
    r0, c0 = ROWS // 2, COLS // 2
    G, C = np.zeros_like(G0), np.zeros_like(C0)
    if t < 0.5:
        G[r0, c0], C[r0, c0] = GI["█"], (1.0, 0.86, 0.60)
        return ascii_pixels(G, C, 0.9)
    dist = np.hypot((rr - r0) * CH / CW, cc - c0)
    rng = np.random.default_rng(5)
    ragged = dist + 16 * (vnoise(rr * 0.11, cc * 0.11 + 9.0) - 0.5) + 5 * rng.random((ROWS, COLS))
    k = (t - 0.5) / 1.0                                      # 0 at the burst, 1 at 1.5 s
    R = 3 + 58 * k ** 1.25
    shown = ragged < R
    G[shown], C[shown] = G0[shown], C0[shown]
    front = shown & (ragged > R - 5)                         # freshly landed glyphs are still hot
    heat = np.clip((ragged - (R - 5)) / 5, 0, 1)[..., None]
    C = np.where(front[..., None], C * (1 - heat) + np.maximum(C * 2.2, np.array([0.9, 0.62, 0.30])) * heat, C)
    # glyphs in flight: each has a home cell further out, and is drawn where it has got to, as the stroke of its flight
    nfly = 260 if k < 0.6 else 420
    ys, xs = np.where((ragged >= R) & (ragged < R + 14 + 40 * k) & (G0 != GI[" "]))
    pick = rng.choice(len(ys), min(nfly, len(ys)), replace=False)
    for i in pick:
        hr, hc = ys[i], xs[i]
        prog = np.clip(R / max(ragged[hr, hc], 1e-3), 0, 1) ** 1.5 * rng.uniform(0.75, 1.0)
        fr, fc = r0 + (hr - r0) * prog, c0 + (hc - c0) * prog
        dy, dx = (hr - r0) * CH / CW, (hc - c0)
        for j in range(3):                                   # the glyph, and a short tail behind it
            pr_ = prog * (1 - 0.035 * j)
            r_, c_ = int(round(r0 + (hr - r0) * pr_)), int(round(c0 + (hc - c0) * pr_))
            if 0 <= r_ < ROWS and 0 <= c_ < COLS and not shown[r_, c_] or (j == 0 and 0 <= r_ < ROWS and 0 <= c_ < COLS):
                if j == 0:
                    G[r_, c_] = G0[hr, hc]
                    C[r_, c_] = np.clip(np.maximum(C0[hr, hc] * 2.0, np.array([1.0, 0.80, 0.50]) * 0.9), 0, 1)
                elif G[r_, c_] == 0:
                    G[r_, c_] = stroke(np.array(dx), np.array(dy), np.array(0.0), np.array(0.0))
                    C[r_, c_] = np.array([0.9, 0.55, 0.25]) * (0.55 - 0.18 * j)
    if k < 0.5:                                              # the burst itself: a ring of strokes round where the cursor was
        for a in np.linspace(0, 2 * math.pi, 28, endpoint=False):
            for rad in (R + 1.5, R + 3.5):
                r_, c_ = int(round(r0 + math.sin(a) * rad * CW / CH)), int(round(c0 + math.cos(a) * rad))
                if 0 <= r_ < ROWS and 0 <= c_ < COLS:
                    G[r_, c_] = stroke(np.array(math.cos(a)), np.array(math.sin(a)), np.array(0.0), np.array(0.0))
                    C[r_, c_] = (1.0, 0.85, 0.55) if rad < R + 2 else (0.8, 0.5, 0.25)
        G[r0, c0], C[r0, c0] = GI["*"], (1.0, 0.95, 0.8)
    yy, xx = np.mgrid[0:PH, 0:PW]
    d = np.hypot(yy - (r0 + 0.5) * CH, xx - (c0 + 0.5) * CW)
    back = (np.exp(-(d / (60 + 260 * k)) ** 2) * (0.20 * (1 - k) + 0.02))[..., None] * np.array([1.0, 0.7, 0.4])
    return ascii_pixels(G, C, 0.55, back)


# ---------------------------------------------------------------- the wave
def wave(pix_small, real):
    """pixel art (not yet swept) on the right, realistic on the left, a bright edge of light and loose pixels between"""
    px = np.asarray(Image.fromarray(pix_small).resize((PW, PH), Image.NEAREST)).astype(np.float32) / 255
    re = np.asarray(real.convert("RGB").resize((PW, PH))).astype(np.float32) / 255
    yy, xx = np.mgrid[0:PH, 0:PW].astype(np.float32)
    front = 610 + 0.10 * (yy - 600) + 46 * np.sin(yy / 150.0 + 0.8) + 16 * np.sin(yy / 47.0)
    d = xx - front                                           # < 0: the wave has passed
    out = np.where((d < 0)[..., None], re, px)
    # loose pixels: 5 px blocks of the pixel art that have not let go yet (behind the edge), drifting back from it,
    # and blocks ahead of the edge that have already turned
    B5 = 5
    by, bx = (yy // B5).astype(int), (xx // B5).astype(int)
    hb = hash01(by * 91.7 + bx * 13.3)
    hb2 = hash01(by * 17.3 + bx * 57.1 + 3.3)
    behind = (d < 0) & (hb < 0.42 * np.exp(d / 38.0))
    drift = (hb2 * 6).astype(int) * B5
    src_y = np.clip(yy + drift * 0, 0, PH - 1).astype(int)
    out[behind] = np.clip(px[behind] * 1.15 + 0.10 * np.exp(d[behind] / 40.0)[:, None], 0, 1)
    ahead = (d >= 0) & (hb < 0.34 * np.exp(-d / 26.0))
    out[ahead] = re[ahead]
    # far-flung single blocks, lifted off the picture
    far = (d < -20) & (d > -260) & (hb2 < 0.014 * np.exp(d / 110.0)) & (hb > 0.5)
    out[far] = np.clip(px[far] * 1.3 + 0.12, 0, 1)
    # the edge of light
    glow = np.exp(-(d / 5.0) ** 2) * 1.0 + np.exp(-(np.abs(d) / 34.0)) * 0.42 + np.exp(-(np.abs(d) / 130.0)) * 0.12
    out = out + glow[..., None] * np.array([1.0, 0.90, 0.66])
    # sparks: bright square pixels riding just ahead of the edge
    sp = (np.abs(d - 14) < 30) & (hb2 > 0.972)
    out[sp] = np.maximum(out[sp], np.array([1.0, 0.96, 0.80]))
    return Image.fromarray((np.clip(out, 0, 1) * 255).astype(np.uint8))


if __name__ == "__main__":
    out = sys.argv[1]
    what = sys.argv[2:] or ["s1", "s2", "s3", "open", "wave"]
    os.makedirs(out, exist_ok=True)
    if "s1" in what:
        stage1().save(os.path.join(out, "s1-ascii.png"))
    if "s2" in what:
        stage2().save(os.path.join(out, "s2-dots.png"))
    if "s3" in what or "wave" in what:
        big, small = stage3_png()
        big.save(os.path.join(out, "s3-pixel.png"))
        real = os.path.join(out, "s4-real.png")
        if "wave" in what and os.path.exists(real):
            wave(small, Image.open(real)).save(os.path.join(out, "s5-wave.png"))
    if "open" in what:
        for t in (0.0, 0.8, 1.5):
            opening(t).save(os.path.join(out, "opening-%.1f.png" % t))
