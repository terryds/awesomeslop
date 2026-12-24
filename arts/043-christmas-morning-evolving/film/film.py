# film.py: christmas morning, evolving. One room (scene.py), drawn four ways, each swept in by a wave of light:
#   ascii -> dot matrix -> pixel art -> realistic (Blender), and then back into the one character it began as.
# The clock is the tune (music.py). Every picture is made at 1080 x 1200 and the reel at 1080 x 1920;
# SCALE and FPS only say how big and how often it is written out (preview: SCALE=0.5 FPS=15; final: SCALE=1 FPS=30).
#   python film.py render            every chunk that is not there yet, then the film
#   python film.py jobs              the small pictures blender has to render for the realistic stage (see rj.sh)
#   python film.py still 0 0.5 1.0   single frames, to look at
import ast, math, multiprocessing, os, re, subprocess, sys
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageFilter
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import scene as S, core, stages as st, music as M, comp

SCALE, FPS = float(os.environ.get("SCALE", "0.5")), int(os.environ.get("FPS", "15"))
OUT = os.environ.get("OUT", os.path.join(HERE, "out"))
PW, PH, WV, HV = S.PW, S.PH, 1080, 1920
SEC = M.LOOP
NF = int(round(SEC * FPS))
CHUNK = 5.0                                              # seconds a chunk
FULLX = 100                                              # the film without code: this 675-wide window of the picture, 9:16
DOTCELL = 4 if SCALE >= 1 else 6                         # at half size a 4 px dot would be 2 px: keep them dots
TICK = 7.5                                               # pixel art moves on twos
bar, when = M.bar, M.when
T_BURST, T_DOTS, T_PIXEL, T_REAL, T_LAST, T_FALL = M.T_BURST, M.T_DOTS, M.T_PIXEL, M.T_REAL, M.T_LAST, M.T_FALL
T_WAKE, T_UP, T_FIRE, T_POP, T_DUCK = bar(10), bar(11), bar(12), bar(14), bar(16)      # the pixel-art cat's morning
# the realistic room, a bar each: the fire flares, the bulbs, the sun, the tail, the star (the high note), the baubles,
# a log settles, the cat looks round, the last note, the tail again
T_FLARE, T_TWINKLE, T_SUN, T_TAIL, T_STAR, T_GLINT, T_LOG, T_TURN, T_TAIL2 = [bar(k) for k in (18, 19, 20, 21, 22, 23, 24, 25, 27)]
W1, W2, W3 = (T_DOTS - 0.42, T_DOTS + 0.48), (T_PIXEL - 0.42, T_PIXEL + 0.48), (T_REAL - 0.25, bar(19))
FALL = 1.55                                              # seconds the fall takes
ROWS, COLS, CW, CH, GI = st.ROWS, st.COLS, st.CW, st.CH, st.GI
R0, C0 = ROWS // 2, COLS // 2                            # the cell of the first and last character
WARM = np.array([1.0, 0.86, 0.60], np.float32)
LG = comp.LG
B = {}                                                   # everything baked once, before the workers start


def smooth(a, b, x):
    x = np.clip((x - a) / (b - a), 0, 1)
    return x * x * (3 - 2 * x)


def notes_between(t0, t1):
    return [n for n in M.MELODY if t0 - 1e-6 <= n[0] < t1 - 1e-6]


# ---------------------------------------------------------------- things that are there in every style
def snow(t):
    """the snow outside the window: (x, y, size) in picture pixels. Every style draws these same flakes its own way"""
    f = B["flakes"]
    y = 232 + (f[:, 1] + f[:, 2] * t) % 392
    x = f[:, 0] + 9 * np.sin(t * f[:, 3] + f[:, 4])
    return x, y, f[:, 5]


def cat_pose(t):
    """what the cat is doing: asleep and breathing; an ear flicks; it lifts its head, gets up, sits and swishes its tail"""
    if t >= T_UP + 0.95 or t < 0:                        # sitting: its tail flicks now and then, and lies still when the big wave comes
        for tf in PXFLICKS:
            q = int((t - tf) * TICK)
            if t >= tf and q < 6:
                return dict(pose="sit", swish=(0.7, 1.0, 1.0, 0.7, 0.35, 0.0)[q])
        return dict(pose="sit", swish=0.0)
    if t >= T_UP:
        return dict(pose="sit", up=(0.12, 0.26, 0.42, 0.58, 0.74, 0.88, 0.96)[min(int((t - T_UP) * TICK), 6)], lift=1.0)
    if t >= T_WAKE:
        return dict(pose="curl", lift=(0.5, 1.0, 1.0)[min(int((t - T_WAKE) * TICK), 2)])
    for te in (bar(6) + 0.17, bar(7) + 0.51, T_PIXEL + 0.55):
        if te <= t < te + 0.21:
            return dict(pose="curl", breath=0.5, ear=1.0 if t - te < 0.14 else 0.5)
    return dict(pose="curl", breath=(0.0, 0.5, 1.0, 0.5)[int(t / 0.6) % 4])


PXFLICKS = (T_UP + 1.1, bar(13), bar(13) + 1.02, bar(15), bar(15) + 0.68, bar(16) + 0.34)
POSES = [dict(pose="curl", breath=b) for b in (0.0, 0.5, 1.0)] + [dict(pose="curl", breath=0.5, ear=e) for e in (0.5, 1.0)] + \
        [dict(pose="curl", lift=v) for v in (0.5, 1.0)] + [dict(pose="sit", up=u, lift=1.0) for u in (0.12, 0.26, 0.42, 0.58, 0.74, 0.88, 0.96)] + \
        [dict(pose="sit", swish=s) for s in (0.0, 0.35, 0.7, 1.0)]


def buf(w, h, pose="sit", **kw):
    if pose == "curl":
        kw.setdefault("flame", True)                     # the fireplace is always there; whether it burns is the stage's business
    return st.buffers(pose, w, h, **kw)


# ---------------------------------------------------------------- 1: ascii
def burst(G0, K0, G, C, R, k, rng):
    """glyphs in flight: each has a home cell, and is drawn where it has got to, with a short tail behind it"""
    rag = B["ragged"]
    ys, xs = np.where((rag >= R) & (rag < R + 14 + 40 * k) & (G0 != GI[" "]))
    if not len(ys):
        return
    for i in rng.choice(len(ys), min(420, len(ys)), replace=False):
        hr, hc = ys[i], xs[i]
        prog = np.clip(R / max(rag[hr, hc], 1e-3), 0, 1) ** 1.5 * rng.uniform(0.75, 1.0)
        dy, dx = (hr - R0) * CH / CW, (hc - C0)
        for j in range(3):
            p = prog * (1 - 0.035 * j)
            r_, c_ = int(round(R0 + (hr - R0) * p)), int(round(C0 + (hc - C0) * p))
            if not (0 <= r_ < ROWS and 0 <= c_ < COLS):
                continue
            if j == 0:
                G[r_, c_] = G0[hr, hc]
                C[r_, c_] = np.clip(np.maximum(K0[hr, hc] * 2.0, WARM * 0.9), 0, 1)
            elif G[r_, c_] == 0:
                G[r_, c_] = st.stroke(np.array(dx), np.array(dy), np.array(0.0), np.array(0.0))
                C[r_, c_] = np.array([0.9, 0.55, 0.25]) * (0.55 - 0.18 * j)


def cursor(on=True, glow=0.9):
    G, C = np.zeros((ROWS, COLS), int), np.zeros((ROWS, COLS, 3))
    if on:
        G[R0, C0], C[R0, C0] = GI["█"], WARM
    return np.asarray(st.ascii_pixels(G, C, glow), np.float32) / 255


def blink(t):
    """the one character: on, off, on"""
    return int(t * 15 + 0.5) % 2 == 0


BURST = 1.50                                             # seconds the burst takes to reach the corners


def ascii_at(t, which="curl", R=None):
    """the room in glyphs. Until R has grown past the corners it is still bursting out of the cursor"""
    G0, K0, tag = B["ascii"][which]
    if R is None and t < T_BURST:
        return cursor(blink(t))
    rag = B["ragged"]
    k = float(np.clip((t - T_BURST) / BURST, 0, 1)) if R is None else 1.0
    if R is None:
        R = 3 + 104 * (1 - (1 - k) ** 1.6)
    rng = np.random.default_rng(int(t * 1000))
    shown = rag < R
    G, C = np.where(shown, G0, 0), K0 * shown[..., None]
    # the room is alive: embers, the cat's breath, snow, the cat's dreams, a ripple from the cursor on every note
    rr, cc = B["rr"], B["cc"]
    m = shown & np.isin(tag, ["log", "flame"])
    C[m] = np.clip(C[m] * (0.8 + 1.6 * st.hash01(rr[m] * 3.1 + cc[m] * 7.7 + int(t * TICK) * 1.37))[:, None], 0, 1)
    m = shown & B["ascii_cat"][which]
    C[m] *= 1.0 + 0.13 * math.sin(2 * math.pi * t / 2.4)
    for tn, n, name, beat in notes_between(t - 0.5, t + 1e-3):
        ring = np.exp(-((B["dist"] - 8 - (t - tn) * 150) / 5.0) ** 2) * 0.55 * math.exp(-(t - tn) / 0.25)
        C *= 1 + ring[..., None]
    out = np.isin(tag, ["sky", "snow", "house", "roof", "pine", "hwin", "snowcap", "trunk"]) & (cc > 55) & shown
    sx, sy, sz = snow(t)
    for x, y, z in zip(sx, sy, sz):
        r_, c_ = int(y // CH), int(x // CW)
        if out[r_, c_] and tag[r_, c_] != "hwin":
            G[r_, c_], C[r_, c_] = GI["*" if z > 1.9 else "·" if z > 1.3 else "."], (0.80, 0.88, 1.0)
    if which == "curl":
        hr, hc = B["ascii_head"]
        for j in range(6):                                   # z z Z: the cat is asleep, in letters made of letters
            age = t - (1.45 + 0.68 * j)
            if 0 < age < 1.7 and shown[hr, hc]:
                r_, c_ = int(hr - 4 - age * 7.5), int(hc + 5 + age * 5 + 1.5 * math.sin(age * 5 + j))
                n = 2 if age < 0.5 else 3 if age < 1.1 else 4
                for a_ in range(n):
                    for b_ in range(n):
                        if (a_ in (0, n - 1) or a_ + b_ == n - 1) and 0 <= r_ + a_ < ROWS and 0 <= c_ + b_ < COLS:
                            G[r_ + a_, c_ + b_], C[r_ + a_, c_ + b_] = GI["z" if n == 2 else "Z"], np.array([1.0, 0.92, 0.70]) * min(1.0, (1.7 - age) / 0.5)
    back = None
    if k < 1.0:                                              # still bursting: fresh glyphs are hot, some are in flight
        heat = np.clip((rag - (R - 9)) / 9, 0, 1)[..., None] * shown[..., None]
        C = C * (1 - heat) + np.maximum(C * 2.2, np.array([0.95, 0.66, 0.32])) * heat
        burst(G0, K0, G, C, R, k, rng)
        if k < 0.45:                                         # the burst itself: a ring of strokes round where the cursor was
            for a in np.linspace(0, 2 * math.pi, 36, endpoint=False):
                for rad in (R + 1.5, R + 3.5):
                    r_, c_ = int(round(R0 + math.sin(a) * rad * CW / CH)), int(round(C0 + math.cos(a) * rad))
                    if 0 <= r_ < ROWS and 0 <= c_ < COLS:
                        G[r_, c_] = st.stroke(np.array(math.cos(a)), np.array(math.sin(a)), np.array(0.0), np.array(0.0))
                        C[r_, c_] = (1.0, 0.85, 0.55) if rad < R + 2 else (0.8, 0.5, 0.25)
            G[R0, C0], C[R0, C0] = GI["*"], (1.0, 0.95, 0.8)
        back = (np.exp(-(B["dpx"] / (60 + 420 * k)) ** 2) * (0.30 * (1 - k) + 0.02))[..., None] * np.array([1.0, 0.7, 0.4], np.float32)
    # once the room is all there it comes up bright (a phone has to show it): the cat most of all
    up = float(smooth(T_BURST + 0.95, T_BURST + 1.3, t)) if R is None else 1.0
    lift = 1.0 + 1.5 * up + (0.5 * math.exp(-max(t - T_BURST - BURST, 0) / 0.18) * (t >= T_BURST + BURST) if R is None else 0.0)
    notcat = ~B["ascii_cat"][which]
    C[notcat] = 1 - (1 - np.clip(C[notcat], 0, 1)) ** lift           # (the dark tones most, so the colours stay)
    return np.asarray(st.ascii_pixels(G, np.clip(C, 0, 1), 0.50 + 0.25 * (1 - k) + 0.60 * up, back), np.float32) / 255


# ---------------------------------------------------------------- 2: dot matrix
def sunrise(t):
    """how far the first sun has crept over the rug, 0..1: a step forward on every note of the music box"""
    ns = notes_between(when(12), T_PIXEL)
    return sum(smooth(tn, tn + 0.22, t) for tn, *_ in ns) / len(ns)


BREATH, EAR = 3.2, 2.1                                   # the dot-matrix cat breathes and flicks its ear this much more than the model
EARS = (bar(5) + 0.75, bar(6) + 0.51, bar(7) + 0.51, bar(8) + 0.34)


def dot_pose(t):
    """the sleeping cat in dots, large enough for a phone: a deep slow breath, and an ear that flicks twice"""
    for te in EARS:
        if te <= t < te + 0.60:
            return dict(pose="curl", breath=0.5 * BREATH, ear=(EAR, EAR, 0.5 * EAR, 0.0, EAR, EAR, 0.5 * EAR, 0.0, 0.0)[int((t - te) / 0.0667)])
    k = 0.5 - 0.5 * math.cos(2 * math.pi * (t - T_DOTS) / 1.36)        # a breath to every four beats
    k *= 1 - float(smooth(T_PIXEL - 0.35, T_PIXEL + 0.1, t))           # ... let out as the pixels fall, so the cat does not jump
    return dict(pose="curl", breath=round(k * 4) / 4 * BREATH)


DOTPOSES = [dict(pose="curl", breath=k / 4 * BREATH) for k in range(5)] + [dict(pose="curl", breath=0.5 * BREATH, ear=e * EAR) for e in (0.0, 0.5, 1.0)]


def dots_at(t, i=0, pose=None):
    w, h = PW // DOTCELL, PH // DOTCELL
    q = pose or dot_pose(t)
    b = buf(w, h, **q)
    u = float(np.clip((t - T_DOTS) / (T_PIXEL - T_DOTS), 0, 1))
    p = sunrise(t)
    zf = 5.1 - 3.9 * p                                       # the edge of the sunlight, creeping from the window towards the cat
    sun = b.sun * smooth(zf - 0.22, zf + 0.22, b.P[:, 2])
    ember = 0.85 + 0.25 * math.sin(t * 5.3) * math.sin(t * 2.1)
    img = st.shade(b, amb=(0.12 + 0.20 * u, 0.15 + 0.15 * u, 0.29 + 0.07 * u), sunc=(1.25, 0.62, 0.30), firec=(0.9 * ember, 0.36 * ember, 0.12 * ember), bulbk=0.0,
                   skyc=(0.30, 0.36, 0.60), skyh=(1.0, 0.62 + 0.1 * u, 0.42 + 0.1 * u), outk=0.75 + 0.6 * u, sun=sun)
    cand, bx, by = B["dotbulbs"]
    ns = notes_between(T_DOTS, T_PIXEL)
    for j, (tn, *_) in enumerate(ns):                        # a bulb comes on with each note
        if t >= tn and j < len(cand):
            v = 1.0 + 1.4 * math.exp(-(t - tn) / 0.16)
            st.splat(img, [bx[cand[j]]], [by[cand[j]]], np.array([1.0, 0.70, 0.34]) * v, 1.0, 0.30 * v)
            if v > 1.25:                                     # it flashes as it comes on
                for ox, oy in ((2, 0), (-2, 0), (0, 2), (0, -2), (1, 1), (1, -1), (-1, 1), (-1, -1)):
                    st.splat(img, [bx[cand[j]] + ox], [by[cand[j]] + oy], np.array([1.0, 0.70, 0.34]) * (v - 1) * 0.6, 1.0, 0.0)
    m = (b.tag == "log").reshape(h, w)                       # embers
    yy, xx = B["dgrid"]
    e = st.hash01(xx * 3.3 + yy * 7.1 + int(t * TICK) * 0.61) < 0.5
    img[m & e] = (1.0, 0.36, 0.08)
    img[(b.tag == "flame").reshape(h, w)] = np.array([0.10, 0.035, 0.02]) * ember
    if pose is None:                                         # the cat's side lifts into the light as it breathes in; the flicking ear flashes
        img[np.isin(b.tag, ["catbody"]).reshape(h, w)] *= 0.86 + 0.34 * q["breath"] / BREATH
        if q.get("ear"):
            img[(b.tag == "catear").reshape(h, w)] *= 1.0 + 0.55 * q["ear"] / EAR
    a, back = B["dotstar"]
    ms = (b.tag == "star").reshape(h, w)
    img[ms] = back[ms]
    glint = 0.9 * math.exp(-max(t - bar(8), 0) / 0.5) * (t >= bar(8))          # on the last note the star catches the light
    img = img * (1 - a) + np.array([0.50, 0.40, 0.20]) * (1 + 1.6 * glint) * a
    o = b.out.reshape(h, w)
    for x, y, z in zip(*snow(t)):
        xi, yi = int(x / DOTCELL), int(y / DOTCELL)
        if o[yi, xi] and (b.tag[yi * w + xi] != "hwin"):
            img[yi, xi] = np.maximum(img[yi, xi], 0.55 + 0.2 * z)
    img = np.clip(img, 0, 1) ** (1 / 1.9)
    return st.dots((img * 255).astype(np.uint8), seed=i, CELL=DOTCELL).astype(np.float32) / 255


# ---------------------------------------------------------------- 3: pixel art
MOUSE = ["..ddd.....ddd..",
         ".dpppd...dpppd.",
         ".dpppdgggdpppd.",
         "..ddgggggggdd..",
         "...ggggggggg...",
         "...gkkgggkkg...",
         "...gkkgggkkg...",
         "...gggnnnggg...",
         "....ggwwwgg....",
         ".....ggggg....."]
MCOL = dict(d=st.RAMP["white"][0], p=st.RAMP["red"][4], g=st.RAMP["white"][2], k=st.RAMP["black"][0], n=st.RAMP["red"][3], w=st.RAMP["white"][3])


def mouse(img, b, t):
    """one present pops open: the lid flies up, a toy mouse on a spring bobs out, looks about, and ducks back in"""
    if not (T_POP <= t < T_DUCK + 0.45):
        return
    lid, box, (x0, x1, y0, y1) = B["gift"]
    tq = int(t * TICK) / TICK
    up = smooth(T_POP, T_POP + 0.14, tq) * (1 - smooth(T_DUCK + 0.14, T_DUCK + 0.40, tq))
    tau = tq - T_POP
    out = (1 - math.exp(-tau / 0.30) * math.cos(tau * 13)) * (1 - smooth(T_DUCK, T_DUCK + 0.20, tq))     # the spring
    piece = img[lid].copy()
    img[lid] = st.RAMP["red"][0]                             # the dark inside
    ys, xs = np.where(lid)                                   # the lid, thrown up and back
    dy, dx = int(round(up * 24 + 2 * math.sin(tau * 6) * up)), int(round(up * 15))
    img[ys - dy, xs + dx] = piece
    cx, base = (x0 + x1) // 2, y1
    top = base - int(round(out * 15)) - 2                    # where the mouse's chin has got to
    for y in range(top + 1, base):                           # the spring: a zigzag
        for x in (cx - 1 + (y % 4 in (1, 2)), cx + (y % 4 in (1, 2))):
            if not box[y, x]:
                img[y, x] = st.RAMP["gold"][2 if y % 2 else 1]
    lean = int(round(2 * math.sin(tau * 4.6))) if out > 0.6 else 0     # it looks one way, then the other
    for r, row in enumerate(MOUSE):
        y = top - len(MOUSE) + 1 + r
        for c, ch in enumerate(row):
            x = cx - 7 + c + lean
            if ch != "." and y <= base and not (box[y, x] and y > y0 + 1):
                img[y, x] = MCOL[ch]
    if tau < 0.3:                                            # pop!
        for a in range(8):
            for rad in (13, 15):
                img[int(base - 8 - rad * math.sin(a * math.pi / 7)), int(cx + rad * 1.2 * math.cos(a * math.pi / 7))] = st.RAMP["gold"][4]


def pixel_at(t, pose=None):
    tk = int(t * TICK)
    q = pose or cat_pose(t)
    b = buf(216, 240, **q)
    fire = float(smooth(T_FIRE, T_FIRE + 0.9, tk / TICK)) if pose is None else 1.0
    sun = float(0.40 + 0.60 * smooth(T_PIXEL, bar(15), tk / TICK)) if pose is None else 1.0
    img = st.clean(st.stage3(b=b, fire=fire, tw=tk, sun=round(sun, 2)))
    if q.get("pose") == "curl" and T_PIXEL - 1 < t < T_WAKE and int(t / 0.55) % 2:      # asleep
        pass
    mouse(img, b, t)
    o = b.out.reshape(240, 216)
    for x, y, z in zip(*snow(tk / TICK)):
        xi, yi = int(x / 5), int(y / 5)
        if o[yi, xi] and b.tag[yi * 216 + xi] != "hwin":
            img[yi, xi] = st.RAMP["white"][3]
    return np.repeat(np.repeat(img, 5, 0), 5, 1).astype(np.float32) / 255


# ---------------------------------------------------------------- 4: realistic (Blender's light, layer by layer, and the parts that move)
# Blender (blend.py) rendered the room ONCE, as four pictures: what the sun lights, the fire, the fairy lights, the sky.
# Added up they are the photograph; here they are added up again for every frame with their own strengths, so the sun
# can come in and the fire can flicker. What moves was rendered small: the fire (a loop), the cat's head, its tail,
# its breathing ribs. Each is laid over the master layer by layer, where it differs from it, so it is lit like the rest.
FIN = os.environ.get("FIN", os.path.join(HERE, "out", "final"))
MASTER = os.environ.get("MASTER", os.path.join(HERE, "out", "room", "master.npz"))
CROPS = dict(hd="0.25:0.46:0.60:0.78", er="0.25:0.46:0.60:0.78", tl="0.30:0.68:0.68:1.0", tw="0.30:0.68:0.68:1.0", br="0.22:0.54:0.66:1.0",
             fl="0.0:0.27:0.50:0.75")
PATCHES = (("m-cat", "0.10:0.72:0.55:1.0"), ("m-win", "0.55:0.89:0.19:0.52"))      # the master's cat and its firs, rendered again
TURNS = tuple(range(0, 49, 3))                           # the head: a picture every three degrees
FLOOP = 48                                               # the fire: frames in its loop (1.6 s)
# one flick of the tail, frame by frame at 30 a second: the tail, and its tip, which follows two frames behind and overshoots
SW = (0.12, 0.45, 0.80, 1.0, 0.97, 0.85, 0.68, 0.50, 0.34, 0.21, 0.11, 0.04, 0.0, 0.0)
WH = (0.0, 0.15, 0.50, 0.90, 1.15, 1.10, 0.95, 0.75, 0.55, 0.38, 0.24, 0.13, 0.06, 0.02)
TW = (0.25, 0.50, 0.42, 0.25, 0.10)                      # ... and the twitch of the tip alone that comes after it
EARSEQ = (2, 3, 3, 2, 1)                                 # the ear's twitch: which of its three pictures, frame by frame


def sprite(img, x, y, k, col):
    """add a small soft light"""
    r = k.shape[0] // 2
    xi, yi = int(round(x)), int(round(y))
    if r <= xi < PW - r and r <= yi < PH - r:
        img[yi - r:yi + r + 1, xi - r:xi + r + 1] += k[..., None] * col


def dust(img, t, amount):
    """dust in the sunbeam: specks drifting in the air between the window and the rug, bright where the sun is"""
    d = B["dust"]
    p = d[:, :3] + np.stack([0.05 * np.sin(t * d[:, 3] + d[:, 4]), 0.035 * np.sin(t * d[:, 4] * 0.7 + d[:, 3]) - 0.012 * (t - T_REAL),
                             0.05 * np.cos(t * d[:, 3] * 0.8 + d[:, 5])], 1)
    x, y, z = core.project(p, PW, PH)
    tw = 0.55 + 0.45 * np.sin(t * (1.5 + d[:, 5]) + d[:, 3] * 9)
    for j in range(len(d)):
        sprite(img, x[j], y[j], B["k_dust"], np.array([1.0, 0.86, 0.62], np.float32) * (amount * tw[j] * min(1.0, 2.2 / z[j])))


def jobs():
    """the list of small pictures blender has to make (blend.py jobs=...): name, window, pose"""
    L = ["hd-%02d %s turn=%d" % (a, CROPS["hd"], a) for a in TURNS] + ["er-%d %s turn=48 ear=%.2f" % (k, CROPS["er"], k / 3) for k in (1, 2, 3)]
    L += ["tl-rest %s" % CROPS["tl"]] + ["tl-%02d %s swish=%.2f whip=%.2f" % (j, CROPS["tl"], s, w) for j, (s, w) in enumerate(zip(SW, WH))]
    L += ["tw-%d %s swish=0 whip=%.2f" % (j, CROPS["tw"], w) for j, w in enumerate(TW)]
    L += ["br-%d %s breath=%.4f" % (k, CROPS["br"], k / 6) for k in range(7)]
    L += ["fl-%02d %s ft=%.5f samples=64" % (j, CROPS["fl"], j / 30) for j in range(FLOOP)]
    return L


def layers(name):
    """a picture's four light layers, (4, h, w, 3), or None if blender has not made it (yet)"""
    p = os.path.join(FIN, name + ".npz")
    if not os.path.exists(p):
        return None
    z = np.load(p)
    return np.stack([z[g].astype(np.float32) for g in LG])


def window(crop):
    """a blender crop (x0:x1:y0:y1, fractions) -> its top row and left column in the picture"""
    b0, b1, c0, c1 = comp.box([float(v) for v in crop.split(":")], PH, PW)
    return PH - b1, c0


def edge(h, w, r0, c0, m):
    """1 inside a part, falling to 0 at its border over m pixels, except where its border is the picture's own"""
    y, x = np.arange(h) + 0.5, np.arange(w) + 0.5
    ky = np.minimum(y if r0 > 0 else m, (h - y) if r0 + h < PH else m)
    kx = np.minimum(x if c0 > 0 else m, (w - x) if c0 + w < PW else m)
    k = np.clip(np.minimum(ky[:, None], kx[None, :]) / m, 0, 1)
    return (k * k * (3 - 2 * k))[None, ..., None].astype(np.float32)


def bake_real():
    M = np.stack([v for v in comp.load(MASTER).values()])
    for name, crop in PATCHES:
        P = layers(name)
        if P is not None:
            r0, c0 = window(crop)
            h, w = P.shape[1:3]
            k = edge(h, w, r0, c0, 40)
            M[:, r0:r0 + h, c0:c0 + w] += (P - M[:, r0:r0 + h, c0:c0 + w]) * k
    B["M"] = M
    parts = {}
    rest = dict(hd=layers("hd-00"), er=layers("hd-00"), tl=layers("tl-rest"), tw=layers("tl-rest"), br=layers("br-0"))
    names = ["hd-%02d" % a for a in TURNS[1:]] + ["er-%d" % k for k in (1, 2, 3)] + ["tl-%02d" % j for j in range(len(SW))] + \
            ["tw-%d" % j for j in range(len(TW))] + ["br-%d" % k for k in range(1, 7)] + ["fl-%02d" % j for j in range(FLOOP)]
    lum = []
    for name in names:
        P, kind = layers(name), name[:2]
        if P is None or (kind != "fl" and rest[kind] is None):
            continue
        r0, c0 = window(CROPS[kind])
        h, w = P.shape[1:3]
        # the fire replaces what the master had in its window. A part of the cat replaces the master only where it
        # differs from the same window rendered at rest (a soft mask), so what did not move stays exactly as it was
        k = edge(h, w, r0, c0, max(6, min(h, w) // 10))
        if kind != "fl":
            ch = (np.abs(P - rest[kind]).sum(0).max(-1) / (rest[kind].sum(0).max(-1) + 0.03) > 0.06).astype(np.uint8) * 255
            ch = Image.fromarray(ch).filter(ImageFilter.MaxFilter(9)).filter(ImageFilter.GaussianBlur(4))
            k = k * np.clip(np.asarray(ch, np.float32) / 255 * 2.2, 0, 1)[None, ..., None]
        parts[name] = (r0, c0, P.astype(np.float16), k[0].astype(np.float16))
        if kind == "fl":
            lum.append(float(P[1].mean()))
    B["parts"] = parts
    B["flick"] = np.clip(np.array(lum) / (np.mean(lum) if lum else 1.0), 0.75, 1.3) if lum else np.ones(1)
    B["fl"] = sorted(n for n in parts if n.startswith("fl-"))
    B["hd"] = [(a, "hd-%02d" % a) for a in TURNS if a == 0 or "hd-%02d" % a in parts]
    B["br"] = [(k / 6, "br-%d" % k) for k in range(7) if k == 0 or "br-%d" % k in parts]


def mix(keys, v):
    """a value among keyed pictures -> [(name, weight)] of the two it lies between (the first key is the picture at rest)"""
    xs = [x for x, n in keys]
    j = int(np.clip(np.searchsorted(xs, v) - 1, 0, max(len(xs) - 2, 0)))
    if len(xs) < 2:
        return []
    f = float(np.clip((v - xs[j]) / (xs[j + 1] - xs[j]), 0, 1))
    return [(n, w) for n, w in ((keys[j][1], 1.0), (keys[j + 1][1], f)) if w > 1e-4 and n in B["parts"]]      # the lower one whole, the upper one faded in over it


def head_turn(t):
    """degrees: a first look towards the window, and on the last note it turns right round to it"""
    a = 17.0 * smooth(T_TURN, T_TURN + 0.75, t) + 31.0 * smooth(T_LAST - 0.06, T_LAST + 0.32, t)
    tau = t - T_LAST - 0.32
    return a - 2.4 * math.exp(-tau / 0.16) * math.sin(tau * 15) if tau > 0 else a


EARS4 = (T_LAST + 0.46, T_LAST + 0.80)                   # ... and its ear twitches, twice
FLICKS = (T_TAIL, T_TAIL2)                               # the tail flicks on these bars; its tip twitches again after each
TWITCH = 0.70


def moving(t, i):
    """which small pictures make up the cat and the fire in frame i: [(name, weight)]"""
    out = []
    if B["fl"]:
        out.append((B["fl"][(i - int(round(T_REAL * 30))) % len(B["fl"])], 1.0))
    out += mix(B["br"], 0.5 - 0.5 * math.cos(2 * math.pi * (t - T_REAL) / 2.7))
    ear = None
    for te in EARS4:
        j = int(math.floor((t - te) * 30 + 1e-6))
        if 0 <= j < len(EARSEQ):
            ear = "er-%d" % EARSEQ[j]
    if ear in B["parts"]:
        out.append((ear, 1.0))
    else:
        out += mix(B["hd"], head_turn(t))
    for tf in FLICKS:
        j = int(math.floor((t - tf) * 30 + 1e-6))
        k = int(math.floor((t - tf - TWITCH) * 30 + 1e-6))
        name = "tl-%02d" % j if 0 <= j < len(SW) else "tw-%d" % k if 0 <= k < len(TW) else None
        if name in B["parts"]:
            out.append((name, 1.0))
    return out


def lights(t, i):
    """how strong each of the four lights is in this frame: the sun and the fairy lights as pictures, the fire and the sky as numbers"""
    u = t - T_REAL
    day = float(smooth(-0.5, 3.2, u))
    last = float(smooth(T_LAST - 0.05, T_LAST + 0.30, t) * (1 - 0.55 * smooth(T_LAST + 0.7, T_LAST + 1.9, t)))     # on the last note every light swells
    sunp = float(smooth(T_SUN - 0.15, T_SUN + 1.2, t))       # the sun comes right in: from the window out across the rug
    sun = 0.36 + 0.08 * day + 0.42 * last + 0.60 * smooth(0.0, 0.35, 1.45 * sunp - B["way"])
    pop = sum(k * math.exp(-(t - tp) / d) for tp, k, d in ((T_FLARE, 1.1, 0.45), (T_LOG, 0.7, 0.25)) if t >= tp)
    fire = (0.62 + 0.38 * float(smooth(T_FLARE, T_FLARE + 0.5, t))) * (1 + pop) * float(B["flick"][(i - int(round(T_REAL * 30))) % len(B["flick"])]) + 0.45 * last
    gm = B["bulbs"]
    ns = notes_between(T_TWINKLE, T_TAIL)
    bulbs = np.full((PH, PW), 0.72 + 0.10 * day + 1.30 * last, np.float32)
    for g in range(len(gm)):                                 # each to its own time; on bar 19 they answer the tune, note by note
        a = 0.26 * math.sin(t * (2.2 + 0.47 * g) + g * 2.1)
        for j, (tn, *_) in enumerate(ns):
            if t >= tn and j % len(gm) == g:
                a += 1.9 * math.exp(-(t - tn) / 0.22) + 0.30 * smooth(tn, tn + 0.1, t)
        bulbs += a * gm[g]
    return sun.astype(np.float32), fire, bulbs, 0.84 + 0.16 * day + 0.22 * last


def real_at(t):
    i = int(round(t * 30))                                   # the moving parts were rendered for 30 frames a second
    M = B["M"]
    sun, fire, bulbs, sky = lights(t, i)
    lin = M[0] * sun[..., None] + M[1] * fire + M[2] * bulbs[..., None] + M[3] * sky
    for name, wgt in moving(t, i):
        r0, c0, P, k = B["parts"][name]
        h, w = P.shape[1:3]
        P, reg = P.astype(np.float32), lin[r0:r0 + h, c0:c0 + w]
        lit = P[0] * sun[r0:r0 + h, c0:c0 + w, None] + P[1] * fire + P[2] * bulbs[r0:r0 + h, c0:c0 + w, None] + P[3] * sky
        reg += (lit - reg) * (k.astype(np.float32) * wgt)
    img = comp.grade(comp.filmic(np.maximum(lin, 0)))
    u = t - T_REAL
    day = float(smooth(-0.5, 3.2, u))
    last = float(smooth(T_LAST - 0.05, T_LAST + 0.30, t) * (1 - 0.55 * smooth(T_LAST + 0.7, T_LAST + 1.9, t)))
    sunp = float(smooth(T_SUN - 0.15, T_SUN + 1.2, t))
    ns = notes_between(T_TWINKLE, T_TAIL)
    for j, (tn, *_) in enumerate(ns):                        # the bulb that answers a note flares
        if 0 <= t - tn < 0.5:
            for bx, by in B["bulbxy"][j::len(ns)]:
                sprite(img, bx, by, B["k_glint"], np.array([1.0, 0.82, 0.50], np.float32) * 1.2 * math.exp(-(t - tn) / 0.16))
    for tp in (T_FLARE, T_LOG):                              # the fire flares, a log settles: sparks go up the chimney
        tau = t - tp
        if 0 <= tau < 1.1:
            sr = np.random.default_rng(int(tp * 100))
            for _ in range(18):
                vx, vy, x0_ = sr.uniform(-40, 70), sr.uniform(90, 230), sr.uniform(50, 200)
                sprite(img, x0_ + vx * tau + 8 * math.sin(tau * 9 + vx), 770 - vy * tau + 70 * tau * tau, B["k_dust"],
                       np.array([1.0, 0.55, 0.15], np.float32) * 2.2 * (1 - tau / 1.1))
    dust(img, t, DUSTK * (0.30 * float(smooth(1.0, 2.4, u)) + 0.70 * sunp + 0.35 * last))
    om = B["outmask"]
    for x, y, z in zip(*snow(t)):
        sprite(img, x, y, B["k_snow"], np.float32(0.34 * z * om[int(y), int(x)]))
    # glints: the star on the high note and on the last one, then the baubles one after another
    sx, sy = B["star"]
    g = 2.2 * math.exp(-(t - T_STAR) / 0.6) * (t >= T_STAR) + 1.9 * math.exp(-(t - T_LAST) / 0.9) * (t >= T_LAST) + 0.12 * (1 + math.sin(t * 2.3)) * day
    sprite(img, sx, sy, B["k_flare"], np.array([1.0, 0.88, 0.60], np.float32) * g)
    for j, (bx, by) in enumerate(B["baubles"]):
        for t0, k in ((T_GLINT, 1.3), (T_LAST + 0.05, 1.0)):
            tb = t0 + min(0.17, 0.8 / len(B["baubles"])) * j * (1.0 if t0 == T_GLINT else 0.35)
            if 0 <= t - tb < 0.6:
                sprite(img, bx - 4, by - 5, B["k_glint"], np.array([1.0, 0.95, 0.85], np.float32) * k * math.sin(math.pi * (t - tb) / 0.6))
    return img


DUSTK = 0.75


# ---------------------------------------------------------------- the waves: each comes from somewhere else
def wave_rise(a, b, k, t):
    """ascii -> dots: dawn. A line of light rises from the floor; each character melts into dots as it is passed"""
    yy, xx = B["yy"], B["xx"]
    front = 1290 - 1400 * k + 24 * np.sin(xx / 130.0 + 2.0 + 3 * k) + 9 * np.sin(xx / 37.0 - 5 * k)
    cy = (B["rr"] + 0.5) * CH
    fc = front[::CH, ::CW][:ROWS, :COLS]
    jit = (st.hash01(B["rr"] * 17.3 + B["cc"] * 3.7) - 0.5) * 110
    turned = np.repeat(np.repeat(cy > fc + jit, CH, 0), CW, 1)
    d = yy - front                                           # > 0: the wave has passed
    a = a * (1 + 1.6 * np.exp(-np.abs(d) / 60.0) * (d < 30))[..., None]      # glyphs glow as the light reaches them
    out = np.where(turned[..., None], b, a)
    glow = np.exp(-(d / 6.0) ** 2) * 0.9 + np.exp(-np.abs(d) / 45.0) * 0.32 + np.exp(-np.abs(d) / 160.0) * 0.10
    out = out + glow[..., None] * np.array([1.0, 0.80, 0.52], np.float32)
    sp = (np.abs(d + 20) < 46) & (B["hb2"] > 0.985 - 0.006 * np.sin(t * 40 + B["hb"] * 6))
    out[sp] = np.maximum(out[sp], np.array([1.0, 0.93, 0.75], np.float32))
    return out


def wave_fall(a, b, k, t):
    """dots -> pixel art: a curtain of blocks falls, each column in its own time, and where a block lands the dots are pixels"""
    yy, xx = B["yy"], B["xx"]
    strip = (xx // 20).astype(int)
    off = st.hash01(strip * 7.13 + 1.7) * 330 + 60 * np.sin(strip / 5.0)
    front = np.floor((k * 1640 - off) / 5) * 5               # the falling edge of each column, on the pixel grid
    d = yy - front                                           # < 0: pixel art already
    out = np.where((d < 0)[..., None], b, a * (1 + 0.9 * np.exp(-np.clip(d, 0, None) / 50.0))[..., None])
    flash = np.exp(d / 70.0) * (d < 0) * 0.30                # just landed: still bright
    out = out * (1 + flash[..., None])
    block = (d >= 0) & (d < 20)                              # the block itself
    out[block] = np.array([1.0, 0.94, 0.74], np.float32)
    trail = (d >= 20) & (d < 150) & (st.hash01((yy // 5) * 3.1 + strip * 9.7 + np.floor(t * 15) * 0.77) > 0.93 + 0.0005 * d)
    out[trail] = np.maximum(out[trail], np.array([0.95, 0.80, 0.50], np.float32))
    return out


def wave_big(px, re, k, t):
    """pixel art -> realistic: the big one, left to right, slow: an edge of light, loose pixels letting go behind it"""
    yy, xx, hb, hb2 = B["yy"], B["xx"], B["hb"], B["hb2"]
    front = -190 + 1480 * k + 0.10 * (yy - 600) + 46 * np.sin(yy / 150.0 + 0.8 + 1.3 * k) + 16 * np.sin(yy / 47.0 - 2.0 * k)
    d = xx - front                                           # < 0: the wave has passed
    out = np.where((d < 0)[..., None], re, px)
    behind = (d < 0) & (hb < 0.42 * np.exp(d / 38.0))
    out[behind] = np.clip(px[behind] * 1.15 + 0.10 * np.exp(d[behind] / 40.0)[:, None], 0, 1)
    ahead = (d >= 0) & (hb < 0.34 * np.exp(-d / 26.0))
    out[ahead] = re[ahead]
    far = (d < -20) & (d > -260) & (hb2 < 0.014 * np.exp(d / 110.0)) & (hb > 0.5)
    out[far] = np.clip(px[far] * 1.3 + 0.12, 0, 1)
    glow = np.exp(-(d / 5.0) ** 2) * 1.0 + np.exp(-(np.abs(d) / 34.0)) * 0.42 + np.exp(-(np.abs(d) / 130.0)) * 0.14
    glow += np.exp(d / 420.0) * (d < 0) * 0.10               # the light it leaves behind fades slowly
    out = out + glow[..., None] * np.array([1.0, 0.90, 0.66], np.float32)
    sp = (np.abs(d - 14) < 30) & (st.hash01(hb2 * 91.0 + np.floor(t * 15) * 0.37) > 0.972)
    out[sp] = np.maximum(out[sp], np.array([1.0, 0.96, 0.80], np.float32))
    return out


def fall(t, i):
    """the ending: a ring closes on the middle of the picture, and inside it the room goes back the way it came:
    realistic, pixel art, dots, glyphs, and at last the one character it started from"""
    u = (t - T_FALL) / FALL
    if u >= 1:
        return cursor(True, 0.9 + 1.2 * math.exp(-(t - T_FALL - FALL) / 0.12)) if t < SEC - 0.26 else cursor(blink(t - SEC), 0.9)
    R = 104 * (1 - u) ** 1.7                                 # in cells, like the burst
    rag = np.repeat(np.repeat(B["ragged"], CH, 0), CW, 1)
    d = rag - R                                              # > 0: gone
    sit = dict(pose="sit", swish=0.0)
    band = 15.0
    out = ascii_at(t, "sit", R=R)
    for lim, img in ((-band, dots_at(t, i, sit)), (-2 * band, pixel_at(t, sit)), (-3 * band, B["fallen"])):
        if R > -lim:
            out = np.where((d < lim)[..., None], img, out)
    edges = sum(np.exp(-((d - lim) / 0.9) ** 2) for lim in (0.0, -band, -2 * band, -3 * band))
    out = out * (1 + 0.5 * np.exp(-np.abs(d) / 6.0))[..., None] + (edges * 0.55)[..., None] * WARM
    out *= (d < 0.6)[..., None]
    G, C = np.zeros((ROWS, COLS), int), np.zeros((ROWS, COLS, 3))        # glyphs flying home
    burst(B["ascii"]["sit"][0], B["ascii"]["sit"][1], G, C, R, 0.3, np.random.default_rng(i))
    fly = np.asarray(st.ascii_pixels(G, C, 0.6), np.float32) / 255
    out = np.where((d >= 0.6)[..., None], fly, out)
    out += (np.exp(-(B["dpx"] / (50 + 300 * (1 - u))) ** 2) * 0.22 * u)[..., None] * np.array([1.0, 0.7, 0.4], np.float32)
    return out


def picture(t, i=0):
    """the picture at time t, 1200 x 1080, float"""
    if t < W1[0]:
        return ascii_at(t)
    if t < W1[1]:
        return wave_rise(ascii_at(t), dots_at(t, i), float(smooth(W1[0], W1[1], t)), t)
    if t < W2[0]:
        return dots_at(t, i)
    if t < W2[1]:
        return wave_fall(dots_at(t, i), pixel_at(t), (t - W2[0]) / (W2[1] - W2[0]), t)
    if t < W3[0]:
        return pixel_at(t)
    if t < W3[1]:
        k = (t - W3[0]) / (W3[1] - W3[0])
        return wave_big(pixel_at(t), real_at(t), k * k * (3 - 2 * k) * 0.35 + k * 0.65, t)
    if t < T_FALL:
        return real_at(t)
    return fall(t, i)


def bake():
    """everything that does not change, worked out once"""
    rr, cc = np.mgrid[0:ROWS, 0:COLS]
    B["rr"], B["cc"] = rr, cc
    B["dist"] = np.hypot((rr - R0) * CH / CW, cc - C0)
    B["ragged"] = B["dist"] + 16 * (st.vnoise(rr * 0.11, cc * 0.11 + 9.0) - 0.5) + 5 * np.random.default_rng(5).random((ROWS, COLS))
    yy, xx = np.mgrid[0:PH, 0:PW].astype(np.float32)
    B["yy"], B["xx"] = yy, xx
    B["dpx"] = np.hypot(yy - (R0 + 0.5) * CH, xx - (C0 + 0.5) * CW)
    B["hb"] = st.hash01((yy // 5) * 91.7 + (xx // 5) * 13.3).astype(np.float32)
    B["hb2"] = st.hash01((yy // 5) * 17.3 + (xx // 5) * 57.1 + 3.3).astype(np.float32)
    rng = np.random.default_rng(12)
    n = 46
    vy = rng.uniform(45, 95, n)
    B["flakes"] = np.stack([rng.uniform(585, 965, n), rng.uniform(0, 392, n), vy, rng.uniform(0.8, 2.0, n), rng.uniform(0, 6, n), 0.8 + (vy - 45) / 30], 1)
    # ascii: asleep (the film) and sitting (the fall)
    B["ascii"], B["ascii_cat"] = {}, {}
    for which in ("curl", "sit"):
        G, C, tag = st.ascii_grid(which, tags=True, **({"flame": True} if which == "sit" else {}))
        B["ascii"][which] = (G, C, tag)
        B["ascii_cat"][which] = np.isin(tag, ["catbody", "cathead", "cattail", "catear"])
    hy, hx = np.where(B["ascii"]["curl"][2] == "catear")
    B["ascii_head"] = (int(hy.min()), int(hx.mean()))
    # dots
    w, h = PW // DOTCELL, PH // DOTCELL
    for q in DOTPOSES + [dict(pose="sit", swish=0.0)]:
        buf(w, h, **q)
    b = buf(w, h, pose="curl", breath=0.0)
    pts = np.array([p for p, c, k in S.bulbs()])
    vis, bx, by = st.visible(b, pts)
    cand = [j for j in np.where(vis)[0] if j % 3 == 0]
    B["dotbulbs"] = ([cand[int(round(k))] for k in np.linspace(0, len(cand) - 1, 13)], bx, by)
    B["dgrid"] = np.mgrid[0:h, 0:w]
    sx, sy, _ = core.project(np.array(S.STAR), w, h)
    im = Image.new("L", (w * 4, h * 4), 0)
    r = (w / 2) / core.TANH * S.STAR_R / np.linalg.norm(np.array(S.STAR) - core.EYE)
    ImageDraw.Draw(im).polygon(st.star_poly(sx[0] * 4, sy[0] * 4, r * 4), fill=255)
    base = st.shade(b, amb=(0.2, 0.23, 0.36), sunc=(0, 0, 0), firec=(0, 0, 0), bulbk=0, skyc=(0.3, 0.36, 0.6), skyh=(1, 0.62, 0.42))
    B["dotstar"] = ((np.asarray(im.resize((w, h), Image.LANCZOS)) / 255.0)[..., None], np.roll(base, 12 * w // 270, 1))
    # pixel art
    for q in POSES:
        buf(216, 240, **q)
    b = buf(216, 240, pose="sit", swish=0.0)
    cx, cz, gh = S.GIFTS[4][0], S.GIFTS[4][1], S.GIFTS[4][4]
    mine = np.array([p["grp"] == "gift" and math.hypot((p.get("c") or [(a + c) / 2 for a, c in zip(p["lo"], p["hi"])])[0] - cx,
                                                       (p.get("c") or [(a + c) / 2 for a, c in zip(p["lo"], p["hi"])])[2] - cz) < 0.2 for p in b.pr] + [False])
    box = mine[b.pid.clip(-1, len(b.pr))].reshape(240, 216) & (b.pid.reshape(240, 216) < 1000)
    lid = box & (b.P[:, 1].reshape(240, 216) > gh - 0.012)
    ys, xs = np.where(lid)
    B["gift"] = (lid, box & ~lid, (xs.min(), xs.max(), ys.min(), ys.max()))
    # realistic: the light layers and the moving parts, and where the lights are in the picture
    bake_real()
    b = st.buffers("sit", COLS * 3, ROWS * 4, flame=True)
    vis, bx, by = st.visible(b, pts)
    sc = PW / (COLS * 3)
    gm = []
    for g in range(5):                                       # the fairy lights in five groups that twinkle apart
        im = Image.new("L", (PW, PH), 0)
        dr = ImageDraw.Draw(im)
        for j in np.where(vis)[0]:
            if j % 5 == g:
                dr.ellipse((bx[j] * sc - 7, by[j] * sc - 7, bx[j] * sc + 7, by[j] * sc + 7), fill=255)
        gm.append(np.clip(np.asarray(im.filter(ImageFilter.GaussianBlur(13)), np.float32) / 255 * 5.0, 0, 1))
    B["bulbs"] = gm
    B["bulbxy"] = [(bx[j] * sc, by[j] * sc) for j in np.where(vis)[0]]
    B["way"] = ((820 - xx) * 0.77 + (yy - 640) * 0.64) / 950.0       # how far from the window, along the way the sun comes in
    # dust in the sunbeam: specks in the air between the window and the rug
    sd = np.array(S.SUN)
    n = 9000
    wx, wy = rng.uniform(S.WX0, S.WX1, n), rng.uniform(S.WY0, S.WY1, n)
    s = rng.uniform(0.15, 1.0, n) * wy / 0.42
    pts3 = np.stack([wx + s * sd[0], wy + s * sd[1], S.RZ + s * sd[2]], 1)
    keep = (s < 0.93 * wy / 0.42) & (rng.random(n) < 0.022) & (pts3[:, 2] > 1.4) & (pts3[:, 0] < 3.05)
    d = pts3[keep]
    B["dust"] = np.concatenate([d, rng.uniform(0.4, 1.6, (len(d), 1)), rng.uniform(0, 6.3, (len(d), 2))], 1)

    def kern(r, sig):
        g = np.mgrid[-r:r + 1, -r:r + 1]
        return np.exp(-(g[0] ** 2 + g[1] ** 2) / (2 * sig * sig)).astype(np.float32)
    B["k_dust"], B["k_snow"] = kern(3, 1.25), kern(6, 2.6)
    g = np.mgrid[-90:91, -90:91].astype(np.float32)
    B["k_flare"] = (0.8 * np.exp(-np.hypot(g[0], g[1]) / 7.0) + 0.9 * np.exp(-np.abs(g[1]) / 30.0) * np.exp(-(g[0] / 2.2) ** 2)
                    + 0.9 * np.exp(-np.abs(g[0]) / 30.0) * np.exp(-(g[1] / 2.2) ** 2) + 0.10 * np.exp(-(np.hypot(g[0], g[1]) / 45) ** 2)
                    ).astype(np.float32) * np.exp(-(np.hypot(g[0], g[1]) / 80) ** 4)
    g = np.mgrid[-34:35, -34:35].astype(np.float32)
    B["k_glint"] = (np.exp(-np.hypot(g[0], g[1]) / 3.5) + 0.7 * np.exp(-np.abs(g[1]) / 11.0) * np.exp(-(g[0] / 1.3) ** 2)
                    + 0.7 * np.exp(-np.abs(g[0]) / 11.0) * np.exp(-(g[1] / 1.3) ** 2)).astype(np.float32) * np.exp(-(np.hypot(g[0], g[1]) / 24) ** 4)
    om = Image.fromarray((b.out.reshape(ROWS * 4, COLS * 3) * 255).astype(np.uint8)).resize((PW, PH), Image.BILINEAR).filter(ImageFilter.GaussianBlur(3))
    B["outmask"] = np.clip(np.asarray(om, np.float32) / 255 * 2 - 1, 0, 1)
    sx, sy, _ = core.project(np.array(S.STAR), PW, PH)
    B["star"] = (sx[0], sy[0])
    bb = [p for p, r, c in S.baubles()]
    vis, bx, by = st.visible(b, np.array(bb), 0.2)
    order = np.argsort(-by[vis])
    B["baubles"] = [(bx[vis][j] * sc, by[vis][j] * sc) for j in order]
    B["fallen"] = real_at(T_FALL)                            # the photograph as it is when it falls apart


# ---------------------------------------------------------------- the reel: picture on top, the code that draws it underneath
FILES = ("scene.py", "stages.py", "film.py", "music.py", "blend.py")
SRC = {f: open(os.path.join(HERE, f)).read().splitlines() for f in FILES}
FN = {f: {n.name: (n.lineno, n.end_lineno) for n in ast.parse("\n".join(SRC[f])).body if isinstance(n, (ast.FunctionDef, ast.ClassDef))} for f in FILES}
NAMES = set().union(*FN.values()) | {"np", "math", "bpy", "S", "st", "M"}
STAGES = ("ascii", "dot matrix", "pixel art", "realistic")
# what is happening, and the code that is doing it: (from, what, file, function or "@a line of it")
ACTS = [(0.0, "one character", "film.py", "blink"), (T_BURST, "it bursts", "film.py", "burst"), (1.25, "the room in glyphs", "stages.py", "ascii_grid"),
        (bar(3), "glyphs that lean", "stages.py", "stroke"), (bar(4), "square-wave blips", "music.py", "blip"),
        (W1[0], "wave: dawn", "film.py", "wave_rise"), (W1[1], "the sun creeps in", "film.py", "sunrise"), (bar(6) + 0.3, "a bulb to a note", "film.py", "dots_at"),
        (bar(7), "a music box", "music.py", "tine"), (bar(8), "round dots", "stages.py", "dots"),
        (W2[0], "wave: falling blocks", "film.py", "wave_fall"), (W2[1], "32 colours", "stages.py", "stage3"), (T_WAKE, "the cat wakes", "film.py", "cat_pose"),
        (T_UP, "the cat sits up", "scene.py", "cat"), (T_FIRE, "the fire catches", "stages.py", "stage3"), (bar(13), "chiptune", "music.py", "pulse"),
        (T_POP, "a present pops open", "film.py", "mouse"), (bar(15) + 0.3, "no orphan pixels", "stages.py", "clean"),
        (W3[0], "the big wave", "film.py", "wave_big"), (T_REAL + 0.9, "blender: four lights, added up", "film.py", "lights"),
        (T_TWINKLE + 0.5, "blender: fairy lights", "blend.py", "@M_BULB = "), (T_SUN, "blender: the sun", "blend.py", "@---- light"),
        (T_TAIL, "the tail flicks", "scene.py", "tail"), (T_STAR, "blender: fir needles", "blend.py", "needles"),
        (T_GLINT, "blender: one skin, one coat", "blend.py", "body_loft"), (T_LOG, "blender: fire is a volume", "blend.py", "set_flame"),
        (T_TURN, "the cat looks round", "blend.py", "cat_pose"), (T_LAST, "every light swells", "film.py", "real_at"),
        (T_TAIL2, "blender: cycles", "blend.py", "@---- render"),
        (T_FALL, "back to one character", "film.py", "fall")]
font = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf", 24)
small = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf", 22)
KW = set("def return for in if else elif import from as while and or not None True False continue lambda global with class".split())
BG, GUT, HL = (22, 24, 32), (90, 96, 120), (44, 50, 70)


def span(f, fn):
    if fn.startswith("@"):
        a = next(i for i, ln in enumerate(SRC[f]) if fn[1:] in ln) + 1
        return a, min(a + 44, len(SRC[f]))
    return FN[f][fn]


def tokens(text):
    if text.lstrip().startswith("#"):
        return [(text, (110, 118, 140))]
    out = []
    for m in re.finditer(r'(#.*$)|("[^"]*")|(\b\d+\.?\d*\b)|([A-Za-z_]\w*)|(\s+)|(.)', text):
        t = m.group(0)
        if m.group(1): col = (110, 118, 140)
        elif m.group(2): col = (152, 200, 120)
        elif m.group(3): col = (236, 160, 100)
        elif m.group(4): col = (198, 140, 236) if t in KW else (120, 180, 240) if t in NAMES else (222, 226, 236)
        else: col = (222, 226, 236)
        out.append((t, col))
    return out


def stage_at(t):
    if t >= T_FALL:
        return max(0, 3 - int((t - T_FALL) / FALL * 4))
    return sum(t >= x for x in (T_DOTS, T_PIXEL, T_REAL))


def editor(t):
    k = max(i for i, a in enumerate(ACTS) if a[0] <= t)
    t0, what, fname, fn = ACTS[k]
    t1 = ACTS[k + 1][0] if k + 1 < len(ACTS) else SEC
    src = SRC[fname]
    a, b = span(fname, fn)
    cur = a + int((t - t0) / (t1 - t0) * (b - a + 0.999))            # the cursor walks through the function being run
    im = Image.new("RGB", (WV, HV - PH), BG); d = ImageDraw.Draw(im)
    d.rectangle((0, 0, WV, 52), fill=(30, 33, 44))
    x = 0
    for name in FILES:                                               # the tabs, the open one lit
        w = int(d.textlength(name, font=small)) + 40
        if name == fname:
            d.rectangle((x, 0, x + w, 52), fill=BG); d.rectangle((x, 0, x + w, 3), fill=(230, 200, 120))
        d.text((x + 20, 13), name, font=small, fill=(222, 226, 236) if name == fname else (120, 126, 150))
        x += w
    d.text((WV - 150, 13), "● %d fps" % FPS, font=small, fill=(120, 220, 140))
    lh, top = 32, 64
    rows = (HV - PH - top - 44) // lh
    first = max(1, min(len(src) - rows + 1, cur - rows // 2))
    for i in range(rows):
        n = first + i
        if n > len(src): break
        y = top + i * lh
        if n == cur: d.rectangle((0, y - 3, WV, y + lh - 5), fill=HL)
        d.text((14, y), f"{n:>4}", font=font, fill=GUT if n != cur else (230, 200, 120))
        x = 90
        for tok, col in tokens(src[n - 1][:65]):
            d.text((x, y), tok, font=font, fill=col); x += d.textlength(tok, font=font)
    s = stage_at(t)
    d.rectangle((0, HV - PH - 40, WV, HV - PH), fill=(30, 33, 44))
    d.text((24, HV - PH - 33), f"♪ {M.note_at(t):<3} · stage {s + 1}/4 {STAGES[s]} · {what} · {fn.lstrip('@- ').split(' ')[0] + '()' if not fn.startswith('@') else fname}",
           font=small, fill=(160, 166, 190))
    for j in range(4):                                               # four lamps: which way of drawing is on
        d.rectangle((WV - 150 + j * 30, HV - PH - 29, WV - 150 + j * 30 + 20, HV - PH - 11), fill=(230, 200, 120) if j == s else (60, 66, 90))
    return im


_b = np.array([[0, 2], [3, 1]])
for _ in range(2):
    _b = np.block([[4 * _b, 4 * _b + 2], [4 * _b + 3, 4 * _b + 1]])
DITHER = np.tile((_b + 0.5) / 64.0, (PH // 8, PW // 8))[..., None].astype(np.float32)


def frames(i):
    """frame i: the picture, and the code underneath"""
    t = i / FPS
    pic = Image.fromarray((np.clip(picture(t, i), 0, 1) * 255 + DITHER).astype(np.uint8))         # dithered, so that slow gradients do not band
    f = Image.new("RGB", (WV, HV))
    f.paste(pic, (0, 0))
    f.paste(editor(t), (0, PH))
    size = (int(WV * SCALE), int(HV * SCALE))
    if SCALE != 1:
        f = f.resize(size, Image.LANCZOS)
    return f


def raw(i):
    return frames(i).tobytes()


def encode(path, size):
    return subprocess.Popen(["ffmpeg", "-loglevel", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", "%dx%d" % size, "-r", str(FPS), "-i", "-",
                             "-c:v", "libx264", "-preset", "medium", "-crf", os.environ.get("CRF", "20"), "-pix_fmt", "yuv420p", "-g", str(FPS * 2), path],
                            stdin=subprocess.PIPE)


if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else "render"
    if cmd == "jobs":                                                # the list of small pictures for blender
        print("\n".join(jobs()))
        sys.exit()
    T0, T1 = float(os.environ.get("T0", "0")), float(os.environ.get("T1", str(SEC)))      # a part of the film only (previews)
    F0, F1 = int(round(T0 * FPS)), min(int(round(T1 * FPS)), NF)
    whole = F0 == 0 and F1 == NF
    work = os.path.join(HERE, "chunks-%dx%d%s" % (int(WV * SCALE), FPS, "" if whole else "-%g-%g" % (T0, T1)))
    os.makedirs(work, exist_ok=True); os.makedirs(OUT, exist_ok=True)
    size = (int(WV * SCALE), int(HV * SCALE))
    if cmd == "still":
        bake()
        for a in sys.argv[2:]:
            t = float(a)
            frames(int(round(t * FPS))).save(os.path.join(work, "still-%05.2f.png" % t))
        sys.exit()
    wav = os.path.join(HERE, "music.wav")
    subprocess.run([sys.executable, os.path.join(HERE, "music.py"), wav], check=True)
    nper = int(CHUNK * FPS)
    chunks = range(math.ceil((F1 - F0) / nper))
    todo = [c for c in chunks if not os.path.exists(os.path.join(work, "code-%02d.mp4" % c))]
    if todo:
        bake()                                                       # once, before the workers start
        with multiprocessing.Pool(int(os.environ.get("PROCS", os.cpu_count()))) as pool:
            for c in todo:                                           # a chunk at a time, so nothing is lost
                name = os.path.join(work, "code-%02d.part.mp4" % c)
                ff = encode(name, size)
                for a in pool.imap(raw, range(F0 + c * nper, min(F0 + (c + 1) * nper, F1)), chunksize=2):
                    ff.stdin.write(a)
                ff.stdin.close(); ff.wait()
                os.replace(name, name.replace(".part", ""))
                print("chunk", c, "done", flush=True)
    lst = os.path.join(work, "code.txt")
    open(lst, "w").write("".join("file '%s'\n" % os.path.join(work, "code-%02d.mp4" % c) for c in chunks))
    subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-f", "concat", "-safe", "0", "-i", lst, "-ss", "%.3f" % (F0 / FPS), "-i", wav, "-map", "0:v", "-map", "1:a",
                    "-c:v", "copy", "-c:a", "aac", "-b:a", "192k", "-t", "%.3f" % ((F1 - F0) / FPS), "-movflags", "+faststart",
                    os.path.join(OUT, os.environ.get("NAME", "film.mp4"))], check=True)
    print("joined", flush=True)
