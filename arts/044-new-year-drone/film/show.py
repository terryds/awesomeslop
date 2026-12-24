"""One scene, one clock (score.py): where every drone is, what its light does, where the camera is.
Everything else (blender layer, numpy layer, music) reads this."""
import math, os
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageFilter
import score
from score import T_SNAP, T_FULL, T_WAVE, T_LIFT, T_PULL, T_WORDS, T_MORPH, T_YEAR, T_DIVE, T_OFF

HERE = os.path.dirname(os.path.abspath(__file__))
CACHE = os.path.join(HERE, "cache")
os.makedirs(CACHE, exist_ok=True)

W, H = 1080, 1920
VFOV = 50.0
DUR = score.DUR
DECK_Z = 1.2                    # deck of the launch barge above the water (z = 0)
DECK = (-35.0, 35.0, -19.0, 32.0)
HOVER = 1.15                    # the hero waits in a hover this far above the deck
REST = 0.097                    # body centre above the deck when standing on its legs
SP = 1.0                        # parking grid
COLS = 64
FONT = "/usr/share/fonts/opentype/urw-base35/NimbusSans-Bold.otf"
LAT = 1.12                      # metres between neighbours in a letter
RING = 400.0                    # the river of drones bends gently: a piece of a ring this wide
C1 = np.array([4.0 - RING, 8.0, 80.0])  # the ring's centre
V0 = 12.0                       # metres a second along the hero's line
ARC = (-50.0, 80.0)             # the river reaches this far behind and ahead of the hero (metres, at TREF)
LINE_DEPTH = (16.0, 0.0, -16.0)  # HAPPY hangs behind NEW, YEAR in front of it (metres): the words have depth
TREF = 11.5                     # the hero is at the ring's east point, flying north, at this time
TEXT_Z = 64.0                   # bottom of HAPPY NEW YEAR
YEAR_Z = 40.0                   # bottom of 2027
TB = 1.7                        # seconds a drone takes from its stream to its place in the words
TA = 2.7                        # and from the deck to its stream

WARM = np.array([1.0, 0.64, 0.29])
GOLD = np.array([1.0, 0.60, 0.20])
YEAR = np.array([1.0, 0.70, 0.32])


def ease(x):
    x = np.clip(x, 0.0, 1.0)
    return x * x * x * (x * (6 * x - 15) + 10)


def smooth(a, b, x):
    x = np.clip((x - a) / (b - a), 0.0, 1.0)
    return x * x * (3 - 2 * x)


def wrap(a):
    return (a + np.pi) % (2 * np.pi) - np.pi


# ---------------------------------------------------------------- formations
def text_lattice(lines, cap_m, s, gap_m, ppm=16):
    f0 = ImageFont.truetype(FONT, 400)
    b = f0.getbbox("H", anchor="ls")
    size = int(round(400 * cap_m * ppm / (-b[1])))
    font = ImageFont.truetype(FONT, size)
    cap = cap_m * ppm
    pts = []
    for k, line in enumerate(lines):
        wpx = font.getlength(line)
        pad = 40
        img = Image.new("L", (int(wpx) + 2 * pad, int(cap * 1.5) + 2 * pad), 0)
        y0 = pad + int(cap * 1.2)
        ImageDraw.Draw(img).text((pad, y0), line, font=font, fill=255, anchor="ls")
        a = np.asarray(img.filter(ImageFilter.GaussianBlur(float(s * ppm * 0.22)))).astype(np.float32) / 255
        nx = int(wpx / ppm / s / 2) + 2
        xs = np.arange(-nx, nx + 1) * s
        nz = int(cap_m / s)
        zs = (cap_m - nz * s) / 2 + np.arange(-1, nz + 2) * s
        base = (len(lines) - 1 - k) * (cap_m + gap_m)
        for z in zs:
            r = int(round(y0 - z * ppm))
            if r < 0 or r >= a.shape[0]:
                continue
            for x in xs:
                c = int(round(pad + wpx / 2 + x * ppm))
                if 0 <= c < a.shape[1] and a[r, c] > 0.5:
                    pts.append((x, base + z, k))
    return np.array(pts)


# the river in section: the hero's own line, six lines close round it (the camera flies in the gap between them),
# then three shells of lines further out. Everybody flies the same way; every line has its own speed.
#            offset from the axis (outwards, up), speed (x V0), metres apart
def _strands():
    rng = np.random.default_rng(31)
    st = [(0.0, 0.0, 1.0, 2.6)]
    for j, v in enumerate((1.07, 0.95, 1.04, 0.94, 1.06, 0.96)):          # six lines close round the hero's: above, below, both sides
        a = math.radians(30 + 60 * j)
        st.append((1.4 * math.cos(a), 1.4 * math.sin(a), v, 1.7))
    for rad, m, off in ((2.9, 12, 0.5), (4.6, 14, 0.2), (6.5, 16, 0.6)):
        for j in range(m):
            a = (j + off) * 2 * math.pi / m
            st.append((rad * math.cos(a), rad * math.sin(a) * 0.85, 1 + rng.uniform(-0.12, 0.14), rng.uniform(1.8, 2.2) * (1.0 if rad < 3 else 1.25)))
    return st


NEAR = 7                        # the first lines of _strands stay complete
# and a few fast lines that overtake the camera at arm's length: the big blurred passes across the lens
_EXPRESS = [(0.75, 0.45, 1.75, 13.0), (-0.85, 0.25, 1.6, 11.0), (0.1, 1.05, 1.9, 15.0), (-0.35, -0.75, 1.5, 10.0)]


def lane_slots(n):
    """n places in the river: ring radius, height, angle at TREF, angular speed, direction and size of the offset from
    the axis. Place 0 is the hero's."""
    for k in np.arange(1.8, 0.6, -0.01):
        out, keep = [], []
        for i, (dr, dz, v, gap) in enumerate(_strands()):
            g = gap * (k if i >= NEAR else 1.0)
            sm = np.arange(ARC[0] + (i * 0.37 % 1) * g, ARC[1], g)
            if i == 0:                           # room for the camera behind the hero, and the hero exactly at 0
                sm = np.arange(-60, 40) * g
                sm = sm[(sm > ARC[0]) & (sm < ARC[1]) & ~((sm < -0.1) & (sm > -9.0))]
            for q in sm:
                out.append((RING, C1[2], q / RING, V0 * v / RING, math.atan2(dz, dr), math.hypot(dr, dz)))
                keep.append(i < NEAR)
        for j, (dr, dz, v, gap) in enumerate(_EXPRESS):
            for q in np.arange(-70.0 + j * 3.1, 78.0, gap):
                out.append((RING, C1[2], q / RING, V0 * v / RING, math.atan2(dz, dr), math.hypot(dr, dz)))
                keep.append(True)
        if len(out) >= n:
            break
    out = np.array(out); keep = np.array(keep)
    hero = np.where((np.abs(out[:, 2]) < 1e-9) & (out[:, 5] == 0))[0][0]
    keep[hero] = False
    rng = np.random.default_rng(11)
    ex = np.where(keep)[0]
    other = np.array([i for i in range(len(out)) if i != hero and not keep[i]])
    rest = np.sort(np.concatenate([ex, rng.choice(other, n - 1 - len(ex), replace=False)]))
    return out[np.concatenate([[hero], rest])]


def lanes_pos(L, t):
    th = L[:, 2] + L[:, 3] * (t - TREF)
    sm = th * RING
    w = L[:, 5] > 0.05                                       # the hero's line runs straight, the others weave a little
    rr = L[:, 0] + L[:, 5] * np.cos(L[:, 4]) + w * 0.35 * np.sin(sm / 9.0 + 3 * L[:, 4])
    zz = L[:, 1] + L[:, 5] * np.sin(L[:, 4]) + w * 0.3 * np.sin(sm / 7.0 + 5 * L[:, 4]) + 0.4 * np.sin(sm / 16.0 - 0.6 * t)
    return np.stack([C1[0] + rr * np.cos(th), C1[1] + rr * np.sin(th), zz], 1)


NOTCH = 3.2                     # the gap in the year is the late drone's place and the places this many steps round it


def build():
    from scipy.optimize import linear_sum_assignment
    rng = np.random.default_rng(2027)
    t2 = text_lattice(["HAPPY", "NEW", "YEAR"], 24.0, LAT, 9.0)
    n = len(t2)
    line = t2[:, 2].astype(int)
    P2 = np.stack([t2[:, 0], np.array(LINE_DEPTH)[line] + rng.normal(0, 0.35, n), TEXT_Z + t2[:, 1]], 1)
    # 2027: as big as the fleet allows, the few spare drones go dark
    best = None
    for lat in np.arange(0.80, 1.2, 0.004):
        t3 = text_lattice(["2027"], 37.0, lat, 0.0)
        if len(t3) <= n and (best is None or len(t3) > len(best)):
            best = t3
    t3 = best
    P3 = np.stack([t3[:, 0], rng.normal(0, 0.3, len(t3)), YEAR_Z + t3[:, 1]], 1)
    # the gap the late drone fills: the left corner of the foot of the last 7
    foot = np.where(P3[:, 0] > 28)[0]
    foot = foot[P3[foot, 2] < P3[foot, 2].min() + 0.2]
    g3 = foot[np.argmin(P3[foot, 0])]
    lat3 = float(np.diff(np.unique(np.round(P3[:, 2], 3)))[0])
    L = lane_slots(n)
    # streams -> words -> year, each the cheapest reshuffle
    P1 = lanes_pos(L, 14.6)
    c12 = ((P1[:, None, :] - P2[None, :, :]) ** 2).sum(-1)
    r, a12 = linear_sum_assignment(c12)
    c23 = ((P2[:, None, :] - P3[None, :, :]) ** 2).sum(-1)
    r2, c2 = linear_sum_assignment(c23)
    a23 = np.full(n, -1)
    a23[r2] = c2
    wg = int(np.where(a23 == g3)[0][0])          # the hero is the drone that ends up in the gap
    a23[a12[0]], a23[wg] = a23[wg], a23[a12[0]]
    # parking grid: slot 0 is the hero, alone in front. The first to launch fill the streams around the hero.
    k = np.arange(n - 1)
    gx = (k % COLS - (COLS - 1) / 2) * SP
    gy = -12.0 + (k // COLS) * SP
    P0 = np.vstack([[0.0, -14.5, DECK_Z + HOVER], np.stack([gx, gy, np.full(n - 1, DECK_Z + REST)], 1)])
    d0 = np.linalg.norm(P0[1:, :2] - P0[0, :2], axis=1)
    order = np.argsort(d0)                                               # deck drones, launch order
    P9 = lanes_pos(L, 9.0)
    near = np.argsort(np.linalg.norm(P9[1:] - P9[0], axis=1))          # stream places, nearest the hero's first
    P9h = P9[0]
    P9 = P9[1:]
    a01 = np.zeros(n, int)
    for i in range(0, n - 1, 160):
        dk, sl = order[i:i + 160], near[i:i + 160]
        c = (((P0[1:][dk][:, None, :2] - P0[0, :2]) * 0.6 - (P9[sl][None, :, :2] - P9h[:2])) ** 2).sum(-1)
        rr, cc = linear_sum_assignment(c)
        a01[1 + dk[rr]] = 1 + sl[cc]
    Lq = L[a01]
    Q2 = P2[a12[a01]]
    j3 = a23[a12[a01]]
    Q3 = np.where(j3[:, None] >= 0, P3[np.maximum(j3, 0)], Q2 + np.array([0.0, 60.0, -45.0]))
    Q3[0, 1] = 0.0
    dG = np.linalg.norm(Q3 - Q3[0], axis=1)
    wait = (j3 >= 0) & (dG < NOTCH * lat3) & (np.arange(n) > 0)          # its neighbours wait dark until it is there
    np.savez(os.path.join(CACHE, "show8.npz"), Q0=P0, L=Lq, Q2=Q2, Q3=Q3, live=j3 >= 0, line=line[a12[a01]],
             u=rng.random(n), ph=rng.random((n, 4)), wait=wait, dG=dG, lat3=lat3)


_S = None


def S():
    global _S
    if _S is None:
        p = os.path.join(CACHE, "show8.npz")
        if not os.path.exists(p):
            build()
        d = dict(np.load(p))
        n = len(d["Q0"])
        dist = np.linalg.norm(d["Q0"][:, :2] - d["Q0"][0, :2], axis=1)
        d["t_on"] = T_WAVE + 3.6 * (dist / 45.0) ** 0.7                  # the lights ripple out across the deck from the hero ...
        d["t_on"][0] = T_SNAP
        d["t_up"] = T_LIFT + 0.3 + 1.7 * (dist / 45.0) ** 0.6           # ... and after the hero has lifted, they follow, nearest first
        d["t_up"][0] = T_LIFT
        d["TA"] = np.full(n, TA)
        d["TA"][0] = 4.8
        wing = dist < 9.0                                                # the nearest hundred go up with the hero, around it all the way
        d["t_up"][wing] = T_LIFT + 0.04 * dist[wing] / 9.0
        d["TA"][wing] = 4.8
        d["t_up"][0] = T_LIFT
        d["lock"] = np.array(T_WORDS)[d["line"]] - 0.35 * d["u"]          # when it is in its place in the words
        d["tB"] = d["lock"] - TB
        d["tC"] = T_MORPH + 0.3 * d["u"]
        d["N"] = n
        base = np.radians(-90 + 14 * (d["ph"][:, 1] - 0.5))
        base[0] = math.radians(-142)
        d["yaw0"] = base
        L = d["L"]
        d["dyaw"] = wrap(L[:, 2] + L[:, 3] * (d["t_up"] - TREF) + np.sign(L[:, 3]) * np.pi / 2 - base)
        _S = d
    return _S


def _raw(t):
    s = S()
    xa = np.clip((t - s["t_up"]) / s["TA"], 0, 1) ** 1.5
    ea = ease(xa)[:, None]
    p = s["Q0"] + (lanes_pos(s["L"], t) - s["Q0"]) * ea
    p[0, 2] += 0.5 * smooth(T_LIFT - 0.6, T_LIFT + 1.2, t) * (1 - ea[0, 0])          # the hero rises out of its hover a moment before it goes
    eb = ease((t - s["tB"]) / TB)[:, None]
    p = p + (s["Q2"] - p) * eb
    ec = ease((t - s["tC"]) / 1.9)[:, None]
    p = p + (s["Q3"] - p) * ec
    if t > T_MORPH:
        p[0] = _late(t, s)
    # a hover is never perfectly still
    ph = s["ph"]
    amp = 0.035
    p[:, 0] += amp * np.sin(1.7 * t + 6.28 * ph[:, 0])
    p[:, 1] += amp * np.sin(1.3 * t + 6.28 * ph[:, 1])
    p[:, 2] += amp * np.sin(2.1 * t + 6.28 * ph[:, 2]) * (t > s["t_up"])
    return p, ea[:, 0], eb[:, 0]


T_L0, T_L1, T_L2 = 23.55, 24.95, 25.65        # the late drone: its light shows, it overshoots its place, it is in


def _late(t, s):
    """the hero misses the change to 2027: it comes up from the water in a hurry, shoots past its place at the foot
    of the last 7, swings back, wobbles and settles"""
    G, Wd = s["Q3"][0], s["Q2"][0]
    St = np.array([G[0] + 10.0, -34.0, 3.0])
    O = G + np.array([-4.5, 0.0, 9.5])
    if t <= T_L0:
        return Wd + (St - Wd) * ease((t - T_MORPH) / 2.6)
    if t <= T_L1:
        x = (t - T_L0) / (T_L1 - T_L0)
        u = 1 - (1 - x) ** 2.4
        Cc = np.array([G[0] + 4.0, -8.0, G[2] - 14.0])
        return St * (1 - u) ** 2 + 2 * Cc * u * (1 - u) + O * u * u
    q = t - T_L1
    w = 2 * math.pi / 0.5
    f = math.exp(-q / 0.2) * (math.cos(w * q) + math.sin(w * q) / (0.2 * w))
    side = 1.3 * math.exp(-q / 0.25) * math.sin(2 * math.pi * q / 0.36) * float(smooth(0.0, 0.15, q))
    return G + (O - G) * f + np.array([side, 0.0, 0.0])


def hero_trail(t):
    """the late drone drags its light behind it: earlier places and how bright they still are"""
    if not (T_L0 < t < T_L2 + 0.3):
        return np.zeros((0, 3)), np.zeros(0)
    k = np.arange(1, 75) * 0.004
    k = k[t - k > T_L0]
    if len(k) == 0:
        return np.zeros((0, 3)), np.zeros(0)
    return np.array([hero_pos(t - q) for q in k]), 0.16 * np.exp(-k / 0.1) * float(1 - smooth(T_L2 - 0.2, T_L2 + 0.3, t))


_HP = {}


def hero_pos(t):
    k = round(float(t), 5)
    if k not in _HP:
        if len(_HP) > 4000:
            _HP.clear()
        _HP[k] = _raw(t)[0][0].copy()
    return _HP[k]


KEEP = 0.9                      # nobody but the hero comes nearer the lens than this


def drone_pos(t):
    p, ea, eb = _raw(t)
    c = camera(t)[0]
    d = p - c
    r = np.linalg.norm(d, axis=1)
    m = (r < KEEP) & (ea > 0)
    m[0] = False
    if m.any():
        p[m] += d[m] / np.maximum(r[m], 1e-3)[:, None] * (KEEP - r[m])[:, None]
    # and nobody flies through anybody: drones that would come closer than APART make way for each other
    if T_LIFT - 1.5 < t < T_WORDS[2] + 0.5 or T_MORPH < t < T_YEAR + 0.6:
        from scipy.spatial import cKDTree
        air = np.where(ea > 0)[0]
        if len(air) > 1:
            q = p[air]
            pr = cKDTree(q).query_pairs(APART, output_type="ndarray")
            if len(pr):
                dv = q[pr[:, 0]] - q[pr[:, 1]]
                dn = np.maximum(np.linalg.norm(dv, axis=1), 1e-3)
                sh = dv / dn[:, None] * ((APART - dn) * 0.5)[:, None]
                mv = np.zeros_like(q)
                np.add.at(mv, pr[:, 0], sh)
                np.add.at(mv, pr[:, 1], -sh)
                mv[air == 0] = 0
                p[air] += mv
    return p


APART = 0.9


def hero_level(t):
    """the hero's light: a dim catch, a dip, a second catch, then full; off at the end"""
    h = t - T_SNAP
    if h < 0 or t >= T_OFF:
        return 0.0
    if h < 0.10:
        return 0.14
    if h < 0.17:
        return 0.03
    if h < 0.24:
        return 0.5
    if h < 0.29:
        return 0.2
    return min(1.0, 0.6 + (h - 0.29) * 4.5)


def ambient(t):
    """how much of the night the camera sees: almost nothing until the light snaps on, and again after it blinks off"""
    if t >= T_OFF:
        return 0.03 + 0.25 * math.exp(-(t - T_OFF) / 0.035)
    return 0.03 + 0.97 * hero_level(t) ** 0.7 if t < 1.0 else 1.0


def hero_spin(t):
    """propeller speed of the hero, 0..1, and the angle the blades have turned through (radians)"""
    if t >= 1.6:
        return 1.0, 0.0
    x = np.clip((t - (T_SNAP + 0.03)) / 1.0, 0, 1)
    sp = float(x * x * (3 - 2 * x))
    tt = np.linspace(0, max(t, 1e-3), 200)
    xx = np.clip((tt - (T_SNAP + 0.03)) / 1.0, 0, 1)
    ang = float(np.trapezoid(xx * xx * (3 - 2 * xx) * 2 * math.pi * 55, tt))
    return sp, ang


def drone_led(t):
    """colour (N,3) and intensity (N,) of every light; standby (N,) is the small red armed blink."""
    s = S()
    n = s["N"]
    on = smooth(0.0, 0.12, t - s["t_on"])
    flick = 1 - 0.5 * np.exp(-(t - s["t_on"]).clip(0) * 9) * (np.sin(60 * t + 9 * s["ph"][:, 3]) > 0)
    inten = on * flick
    eb = ease((t - s["tB"]) / TB)
    wb = smooth(0.5, 1.0, eb)
    wc = smooth(T_MORPH + 0.8, T_YEAR + 0.2, t)
    col = WARM[None, :] * (1 - wb[:, None]) + GOLD[None, :] * wb[:, None]
    col = col * (1 - wc) + YEAR * wc
    # a little life: each light is its own shade and breathes slightly
    col[:, 1] *= 0.94 + 0.12 * s["ph"][:, 0]
    col[:, 2] *= 0.85 + 0.3 * s["ph"][:, 1]
    inten = inten * (0.9 + 0.1 * np.sin(3.1 * t + 6.28 * s["ph"][:, 2]))
    # in the streams a slow wave of brightness runs along each one
    th = s["L"][:, 2] + s["L"][:, 3] * (t - TREF)
    inten = inten * (1 - 0.3 * (1 - eb) * (0.5 + 0.5 * np.sin(th * RING / 5.0 - 2.2 * t + s["L"][:, 4])))
    # each line of the words flashes as it locks
    fl = np.exp(-np.clip(t - s["lock"], 0, None) / 0.22) * (t >= s["lock"]) * (t < T_MORPH)
    inten = inten * (1 + 1.5 * fl)
    col = col * (1 - 0.5 * fl[:, None]) + 0.5 * fl[:, None]
    inten = inten * np.where(s["live"], 1.0, 1 - smooth(T_MORPH + 0.2, T_MORPH + 0.9, t))
    inten = inten * (1 + 0.6 * wc)
    # the year waits for one drone: the places round its own stay dark until it is in, then light up outwards from it,
    # and a wave of brightness runs through the whole number
    steps = s["dG"] / s["lat3"]
    back = smooth(0.0, 0.14, t - (T_L2 + 0.05 * steps))
    inten = inten * np.where(s["wait"], 1 - smooth(T_MORPH + 0.2, T_MORPH + 0.9, t) + back * (1 + 1.5 * np.exp(-np.clip(t - T_L2 - 0.05 * steps, 0, None) / 0.2)), 1.0)
    q = t - T_L2 - s["dG"] / 170.0
    pw = np.exp(-np.clip(q, 0, None) / 0.28) * (q >= 0) * s["live"]
    inten = inten * (1 + 0.8 * pw)
    col = col * (1 - 0.3 * pw[:, None]) + 0.3 * pw[:, None]
    spark = (np.sin(t * (5 + 6 * s["ph"][:, 0]) + 40 * s["ph"][:, 3]) > 0.988) * smooth(T_WORDS[2] + 0.2, T_WORDS[2] + 0.8, t)
    spark[0] = 0                                   # the hero does not twinkle: the camera ends on it
    inten = inten * (1 + 1.6 * spark)
    col = col * (1 - 0.6 * spark[:, None]) + 0.6 * spark[:, None]
    # the end: the year goes out light by light, the hero last, in one blink
    inten = inten * (1 - smooth(T_OFF - 1.3 + 0.7 * s["u"], T_OFF - 1.0 + 0.7 * s["u"], t))
    inten[0] = hero_level(t) * (0.9 + 0.1 * math.sin(3.1 * t)) * (1 + 0.6 * wc if t < T_DIVE + 2 else 1 + 0.6 * (1 - smooth(T_DIVE + 2, T_DIVE + 3, t)))
    fly = float(smooth(T_L0 - 0.05, T_L0 + 0.08, t))
    inten[0] *= (1 - float(smooth(T_MORPH + 0.1, T_MORPH + 0.5, t)) + fly * (9.0 - 7.6 * float(smooth(T_L2, T_L2 + 0.5, t)))
                 + (3.0 * math.exp(-(t - T_L2) / 0.2) if t >= T_L2 else 0.0))
    k = 0.5 * fly * float(1 - smooth(T_L2 + 0.2, T_L2 + 0.8, t))
    col[0] = col[0] * (1 - k) + k
    standby = ((t * 0.9 + s["ph"][:, 3]) % 1.0 < 0.22) & (t < s["t_on"]) & (t > 0.9 + 0.9 * s["ph"][:, 0])
    standby[0] = False
    return col, inten, standby


def drone_pose(t):
    """yaw and the unit 'up' of every drone (it leans into its acceleration, and faces the way its stream flows)."""
    s = S()
    dt = 0.08
    p0, ea, eb = _raw(t)
    a = (_raw(t + dt)[0] - 2 * p0 + _raw(t - dt)[0]) / dt ** 2
    a = np.clip(a, -5, 5)
    up = a * np.array([0.55, 0.55, 0.0]) + np.array([0, 0, 9.81])
    up /= np.linalg.norm(up, axis=1, keepdims=True)
    w = ea * (1 - smooth(0.0, 0.6, eb))
    yaw = s["yaw0"] + (s["dyaw"] + s["L"][:, 3] * (t - s["t_up"])) * w
    return yaw, up


def spinning(t):
    s = S()
    return t > s["t_on"] + 0.15


# ---------------------------------------------------------------- camera
def _hd(t):
    """the hero's stream heading at t, as the angle its ring has turned through (radians, counter-clockwise from east)"""
    L = S()["L"][0]
    return L[2] + L[3] * (t - TREF)


def _rel_spline(keys):
    """keys: (t, az, el, dist, lead, frame). frame 'h': az and lead are relative to the hero's heading
    (az 0 = right behind it, 90 = on its right; lead = right, forward, up)."""
    from scipy.interpolate import PchipInterpolator
    rows = []
    for t, az, el, dist, lead, fr in keys:
        lead = np.array(lead, float)
        if fr == "h":
            th = _hd(t)
            az = az + math.degrees(th)
            fw = np.array([-math.sin(th), math.cos(th), 0.0]); rt = np.array([math.cos(th), math.sin(th), 0.0])
            lead = rt * lead[0] + fw * lead[1] + np.array([0, 0, lead[2]])
        rows.append([az, el, math.log(dist), *lead])
    rows = np.array(rows)
    rows[:, 0] = np.degrees(np.unwrap(np.radians(rows[:, 0])))
    return PchipInterpolator([k[0] for k in keys], rows)


def _rel_eval(sp, t):
    v = sp(t)
    a, e, d = math.radians(v[0]), math.radians(v[1]), math.exp(v[2])
    h = hero_pos(t)
    return h + d * np.array([math.sin(a) * math.cos(e), -math.cos(a) * math.cos(e), math.sin(e)]), h + v[3:6]


def _look(pos, dist, horizon_row, x=0.0):
    pos = np.array(pos, float)
    f = (H / 2) / math.tan(math.radians(VFOV / 2))
    return np.concatenate([pos, pos + np.array([x - pos[0], dist, dist * (horizon_row - H / 2) / f])])


_C = None
T_BL1 = (T_PULL - 0.45, T_PULL + 0.6)          # hero-relative -> free
T_ARR = T_OFF - 0.7                     # the dive ends here, close on the hero again
F_PX = (H / 2) / math.tan(math.radians(VFOV / 2))


def _free_keys():
    """the free flight from the pull-out to the dive, as time keys: backwards speed (negative: pushing in), x, height,
    and the picture row the horizon sits on. Over the water the camera swings out to the left, arcs round the words
    while they hang there, and glides in low under the year."""
    from scipy.interpolate import PchipInterpolator
    vy = PchipInterpolator([T_PULL, 12.4, 12.9, 13.5, 14.3, 14.9, 15.4, 16.0, 17.0, 18.5, 20.0, 21.0, 22.0, 23.5, 25.0, 26.5, T_DIVE],
                           [0, 20, 80, 100, 82, 44, 16, 5, 3, 3, 12, 30, 12, -4, -5, -4, 0])
    x = ([13.0, 14.0, 15.0, 15.8, 16.5, 18.5, 20.0, 21.0, 22.0, 25.0, T_DIVE], [2, -22, -52, -62, -57, -18, 12, 28, 36, 44, 48])
    z = ([13.0, 14.0, 15.0, 16.0, 18.5, 21.0, 22.0, 25.0, T_DIVE], [76, 58, 36, 20, 11, 8, 7.5, 5.5, 4.5])
    row = PchipInterpolator([T_PULL, 13.0, 14.0, 15.0, 16.0, 18.5, 21.0, 22.0, 25.0, T_DIVE], [1060, 1100, 1180, 1270, 1320, 1300, 1230, 1150, 1180, 1210])
    return vy, x, z, row


def _cam_build():
    from scipy.interpolate import PchipInterpolator
    z = (0, 0, -0.02)
    ra = _rel_spline([
        (0.0, -34, -13, 0.92, z, "w"),
        (1.5, -25, -11, 0.97, z, "w"),
        (3.0, -10, -6, 1.1, z, "w"),
        (4.5, 18, -12, 1.4, (0, 0, -0.05), "w"),
        (6.0, 38, -15, 2.07, (-0.6, 1.0, -0.62), "w"),
        (7.0, 15, 3, 2.3, (0.0, 0.1, -0.05), "w"),
        (8.0, 5, 9, 2.4, (0.0, 0.15, 0.0), "w"),
        (9.0, 8, 6, 2.1, (0.0, 2.5, 0.25), "h"),
        (10.0, -7, 5, 1.8, (0.0, 4.0, 0.3), "h"),
        (11.0, 6, 6, 2.2, (0.0, 4.0, 0.3), "h"),
        (11.5, 2, 6, 2.8, (0.0, 3.0, 0.3), "h"),
        (12.0, 0, 8, 5.0, (0.0, 1.4, 0.5), "h"),
        (12.7, -3, 6, 13.0, (0.0, 4.0, 1.0), "h"),
    ])
    p12, g12 = _rel_eval(ra, T_PULL)
    p11, g11 = _rel_eval(ra, T_PULL - 0.5)
    vy, xk, zk, row = _free_keys()
    tt = np.arange(T_PULL, T_DIVE + 1e-6, 0.1)
    yy = p12[1] - np.concatenate([[0], np.cumsum((vy(tt[1:]) + vy(tt[:-1])) / 2 * 0.1)])
    xs = PchipInterpolator([T_PULL] + xk[0], [p12[0]] + xk[1])
    zs = PchipInterpolator([T_PULL] + zk[0], [p12[2]] + zk[1])
    free = [(T_PULL - 0.5, np.concatenate([p11, g11]))]
    for t, y in zip(tt, yy):
        pos = np.array([float(xs(t)), y, float(zs(t))])
        d = max(-y, 20.0)
        aim = np.array([float(np.interp(t, [14.0, 15.0, 17.0, 21.0], [0.0, -5.0, -4.0, 0.0])), 0.0, pos[2] + d * (float(row(t)) - H / 2) / F_PX])
        w = float(smooth(T_PULL, T_PULL + 1.3, t))
        free.append((t, np.concatenate([pos, g12 * (1 - w) + aim * w])))
    fr = PchipInterpolator([q[0] for q in free], np.array([q[1] for q in free]))
    # the dive: a steady zoom (distance falls exponentially), eased at both ends
    v = fr(T_DIVE)
    h = hero_pos(T_DIVE)
    d = v[:3] - h
    dist = float(np.linalg.norm(d))
    az0 = math.degrees(math.atan2(d[0], -d[1])); el0 = math.degrees(math.asin(d[2] / dist))
    keys = []
    for u in np.linspace(0, 1, 27):
        e = float(ease(u ** 1.15))
        e2 = float(smooth(0.0, 0.6, u))
        dd = math.exp(math.log(dist) * (1 - e) + math.log(0.92) * e)
        k = (dd - 0.92) / (dist - 0.92) * (1 - e2)          # the aim closes on the hero as fast as the camera does
        keys.append((T_DIVE + u * (T_ARR - T_DIVE), az0 + (-34 - az0) * e2, el0 + (-13 - el0) * e2, dd, (v[3:] - h) * k + np.array(z) * (1 - k), "w"))
    keys.append((DUR, -34, -13, 0.92, z, "w"))
    rb = _rel_spline(keys)
    return ra, fr, rb


def _cam_base(t):
    """the planned flight: position and target. Close to the hero the camera is keyed relative to it, so it stays
    framed however the hero flies; in between it flies free through world-space keys. The hand-overs are slow blends:
    one path, no cuts, no kinks."""
    global _C
    if _C is None:
        _C = _cam_build()
    ra, fr, rb = _C
    if t <= T_BL1[0]:
        pos, tgt = _rel_eval(ra, t)
    elif t < T_BL1[1]:
        w = float(ease((t - T_BL1[0]) / (T_BL1[1] - T_BL1[0])))
        p, g = _rel_eval(ra, t)
        v = fr(t)
        pos, tgt = p * (1 - w) + v[:3] * w, g * (1 - w) + v[3:] * w
    elif t <= T_DIVE:
        v = fr(t)
        pos, tgt = v[:3], v[3:]
    else:
        pos, tgt = _rel_eval(rb, t)
    return pos, tgt


# ---- the hand that holds the camera. The planned flight above is what the operator means to do; what the lens does:
# its aim follows the plan like a mass on a spring (a little late on big moves, a little past them), a slow sway and a
# small fast tremor ride on top, and the midnight volley gives it a tiny kick. Every sine fits the loop exactly.
HAND_W, HAND_Z = 11.0, 0.6       # the spring: rad/s and damping
_SW = [(5, 1.0), (8, 0.7), (13, 0.5), (19, 0.35)]                 # sway: cycles per loop, weight
_TR = [(97, 1.0), (131, 0.8), (173, 0.6), (211, 0.45)]            # tremor
KICKS = [(T_WORDS[1] + 0.03, 1.0), (T_YEAR + 0.05, 0.5), (24.05, 0.35), (score.T_FINALE + 0.05, 0.45)]
_HAND = None
HDT = 1.0 / 120


def _hand_amount(t):
    """how unsteady the hand is: calm at the loop's join, busiest in the air among the streams"""
    return float(np.interp(t, [0, 0.6, 2.5, 5.0, 8.0, 12.0, 13.5, 15.5, 21.0, 28.0, 29.5, 31.3, 32.4, DUR],
                           [0.3, 0.3, 0.8, 0.9, 1.5, 1.5, 1.2, 0.6, 0.6, 0.6, 1.2, 0.6, 0.3, 0.3]))


def _hand_build():
    import hashlib
    key = hashlib.md5((open(os.path.join(HERE, "show.py")).read() + open(os.path.join(HERE, "score.py")).read()).encode()).hexdigest()[:12]
    p = os.path.join(CACHE, "hand_%s.npy" % key)
    if os.path.exists(p):
        return np.load(p)
    n = int(round(DUR / HDT))
    ts = np.arange(n + 1) * HDT
    yaw, pit = np.zeros(n + 1), np.zeros(n + 1)
    for i, t in enumerate(ts):
        pos, tgt = _cam_base(min(t, DUR))
        f = tgt - pos
        yaw[i] = math.atan2(f[1], f[0]); pit[i] = math.atan2(f[2], math.hypot(f[0], f[1]))
    yaw = np.unwrap(yaw)
    turn = yaw[-1] - yaw[0]                                  # whole turns over the loop
    out = np.zeros((n + 1, 5))
    for j, sig in enumerate((yaw, pit)):
        x, v = sig[0], 0.0
        per = turn if j == 0 else 0.0
        for lap in range(2):                                  # the second lap starts where the first ended: periodic
            for i in range(n + 1):
                tg = sig[i] + per * lap
                for _ in range(4):
                    a = HAND_W ** 2 * (tg - x) - 2 * HAND_Z * HAND_W * v
                    v += a * HDT / 4; x += v * HDT / 4
                if lap == 1:
                    out[i, j] = x - per - sig[i]
    rng = np.random.default_rng(27)
    for j, amp_s, amp_t in ((2, 0.46, 0.042), (3, 0.38, 0.046), (4, 0.55, 0.06)):       # yaw, pitch, roll: degrees
        for k, w in _SW:
            out[:, j] += amp_s * w * np.sin(2 * math.pi * k * ts / DUR + rng.uniform(0, 6.28))
        for k, w in _TR:
            out[:, j] += amp_t * w * np.sin(2 * math.pi * k * ts / DUR + rng.uniform(0, 6.28))
    amt = np.array([_hand_amount(t) for t in ts])
    out[:, 2:] *= amt[:, None]
    for tk, kk in KICKS:
        q = ts - tk
        e = np.where(q >= 0, np.exp(-np.clip(q, 0, None) / 0.13) * np.sin(2 * math.pi * 7.5 * np.clip(q, 0, None)), 0.0)
        out[:, 3] += 0.30 * kk * e
        out[:, 4] += 0.22 * kk * e * (1 if tk < 20 else -1)
        out[:, 2] -= 0.08 * kk * e
    out[:, 2:] = np.radians(out[:, 2:])
    out[-1] = out[0] = (out[0] + out[-1]) / 2
    np.save(p, out)
    return out


def _hand(t):
    global _HAND
    if _HAND is None:
        _HAND = _hand_build()
    x = min(max(t, 0.0), DUR) / HDT
    i = min(int(x), len(_HAND) - 2)
    return _HAND[i] * (1 - (x - i)) + _HAND[i + 1] * (x - i)


def camera(t):
    """position, target, vfov, f-stop, focus distance: the planned flight (_cam_base) in an unsteady hand (_hand)"""
    t = float(np.clip(t, 0.0, DUR))
    pos, tgt = _cam_base(t)
    hd = float(np.linalg.norm(hero_pos(t) - pos))
    hv = _hand(t)
    f = tgt - pos
    L = float(np.linalg.norm(f))
    yaw = math.atan2(f[1], f[0]) + hv[0] - hv[2]
    pit = math.atan2(f[2], math.hypot(f[0], f[1])) + hv[1] + hv[3]
    d = np.array([math.cos(pit) * math.cos(yaw), math.cos(pit) * math.sin(yaw), math.sin(pit)])
    r = np.array([math.sin(yaw), -math.cos(yaw), 0.0])
    pos = pos + (r * hv[2] + np.array([0, 0, 1.0]) * hv[3]) * (2.0 * min(1.0 + hd / 3.0, 12.0))      # the body sways with the hand: centimetres
    tgt = pos + d * L
    far = float(smooth(T_PULL, T_PULL + 2.5, t) * (1 - smooth(T_DIVE + 1.2, T_ARR - 0.5, t)))
    focus = (hd - 0.07 * (1 - smooth(3.0, 4.5, t)) * (t < 15)) * (1 - far) + 300.0 * far
    fstop = float(np.interp(t, [0, 3, 6, 9, 11, 13, 14.5, T_DIVE + 1.2, T_ARR - 0.3, DUR], [2.8, 2.8, 4, 4, 4.5, 8, 22, 22, 2.8, 2.8]))
    return pos, tgt, VFOV, fstop, focus


def cam_roll(t):
    return float(_hand(float(np.clip(t, 0.0, DUR)))[4])


def deck_visible(t):
    """the launch barge belongs to the opening. Once the camera has left it behind, it is not drawn again."""
    return t < 9.5


def cam_basis(pos, tgt, roll=0.0):
    f = tgt - pos
    f = f / np.linalg.norm(f)
    r = np.cross(f, [0, 0, 1.0])
    r /= np.linalg.norm(r)
    u = np.cross(r, f)
    if roll:
        r, u = r * math.cos(roll) + u * math.sin(roll), u * math.cos(roll) - r * math.sin(roll)
    return r, u, f


def passes(t0=7.0, t1=15.4, n=14):
    """the drones that really go past the lens: (time, side -1 left .. +1 right, speed past the camera in m/s,
    nearest distance), nearest first, at most n and not on top of each other. The sound places its fly-bys here."""
    ts = np.arange(t0, t1, 1 / 30.0)
    D, X, Zc, Pp, Cc = [], [], [], [], []
    for t in ts:
        c, g = camera(t)[:2]
        r, u, f = cam_basis(c, g, cam_roll(t))
        p = drone_pos(t)
        d = p - c
        D.append(np.linalg.norm(d, axis=1)); X.append(d @ r); Zc.append(d @ f); Pp.append(p); Cc.append(c)
    D, X, Zc = np.array(D), np.array(X), np.array(Zc)
    ev = []
    for i in range(1, D.shape[1]):
        k = int(np.argmin(D[:, i]))
        if D[k, i] > 2.4 or k < 2 or k > len(ts) - 3:
            continue
        seen = ((Zc[max(k - 6, 0):k + 7, i] > 0.2) & (np.abs(X[max(k - 6, 0):k + 7, i]) < 0.35 * Zc[max(k - 6, 0):k + 7, i] + 0.3)).any()
        v = float(np.linalg.norm((Pp[k + 1][i] - Cc[k + 1]) - (Pp[k - 1][i] - Cc[k - 1])) * 15)
        if seen and v > 3.0:
            ev.append((float(ts[k]), float(np.clip(X[k, i] / 1.2, -1, 1)), v, float(D[k, i])))
    ev.sort(key=lambda e: e[3] / min(e[2], 12.0))
    out = []
    for e in ev:
        if all(abs(e[0] - o[0]) > 0.24 for o in out):
            out.append(e)
        if len(out) >= n:
            break
    return sorted(out)


# ---------------------------------------------------------------- fireworks
PAL = dict(gold=(1.0, 0.55, 0.14), rose=(1.0, 0.20, 0.38), ice=(0.45, 0.78, 1.0), white=(1.0, 0.9, 0.75),
           violet=(0.72, 0.42, 1.0), green=(0.45, 1.0, 0.55), amber=(1.0, 0.42, 0.08))
#  kind: life (s), drag, gravity, tail samples, tail gap (s), brightness
KINDS = dict(peony=(2.3, 1.6, 2.2, 20, 0.013, 0.060), chrys=(2.8, 1.5, 2.2, 46, 0.014, 0.040), willow=(3.7, 1.05, 3.4, 78, 0.019, 0.019),
             ring=(2.3, 1.6, 2.2, 22, 0.013, 0.075), palm=(3.0, 1.2, 3.6, 70, 0.018, 0.085), strobe=(2.9, 1.3, 2.0, 6, 0.012, 0.085),
             mine=(1.9, 0.9, 4.6, 30, 0.014, 0.060))


def _shells():
    """burst time, where (x, y, z), speed, colour, stars, kind. A few behind the words; from T_YEAR the sky is full:
    gold willows high behind the number, colour on both flanks out to the frame edges, comets off the water."""
    S_ = []
    # by the words: small shells on both flanks, placed by where the camera will be. It is arcing to the right, so
    # shells behind the words drift to the right as they burn: the left ones start at the very edge of the picture.
    #    time, side of the picture (-1 left edge .. 1 right edge), height, speed, colour, stars, kind
    for t, sx, z, v, col, n, kind in ((T_WORDS[1], -0.70, 46, 36, "gold", 220, "peony"), (T_WORDS[1], 0.72, 48, 36, "rose", 220, "peony"),
                                      (16.75, -0.97, 148, 38, "ice", 221, "chrys"), (17.25, 0.90, 152, 38, "gold", 220, "chrys"),
                                      (17.75, -0.97, 54, 34, "rose", 200, "peony"), (18.0, 0.88, 58, 34, "ice", 200, "ring"),
                                      (18.5, -0.97, 118, 40, "violet", 221, "peony"), (18.75, 0.92, 122, 40, "green", 220, "peony"),
                                      (19.25, -0.97, 80, 38, "gold", 220, "strobe"), (19.5, 0.90, 76, 38, "amber", 220, "peony")):
        y = 200.0
        c, g = _cam_base(t + 0.5)
        a = math.atan2(g[0] - c[0], g[1] - c[1]) + math.atan(sx * math.tan(math.radians(VFOV / 2)) * W / H)
        k = (y - c[1]) / 500.0
        S_.append((t, (float(c[0] + (y - c[1]) * math.tan(a)), y, c[2] + (z - c[2]) * k), v * k, col, n, kind))
    rng = np.random.default_rng(22)
    zones = dict(top=((-78, 78), (215, 240), (188, 232), (72, 92)), mid=((88, 124), (205, 225), (138, 176), (50, 64)),
                 low=((120, 142), (185, 205), (60, 100), (40, 52)), edge=((138, 162), (175, 195), (44, 130), (44, 58)))

    def shell(t, zone, side, kind=None, col=None, big=1.0):
        zx, zy, zz, zv = zones[zone]
        x = rng.uniform(*zx) * (side if zone != "top" else 1)
        if kind is None:
            kind = rng.choice(["willow", "willow", "palm", "chrys"]) if zone == "top" else rng.choice(["peony", "peony", "chrys", "ring", "strobe"])
        if col is None:
            col = "gold" if kind in ("willow", "palm") else ("white" if kind == "strobe" else rng.choice(["rose", "ice", "violet", "green", "gold", "amber", "rose", "ice"]))
        n = dict(willow=340, palm=30, chrys=300, peony=260, ring=200, strobe=240, mine=110)[kind]
        S_.append((round(float(t), 3), (float(x), float(rng.uniform(*zy)), float(rng.uniform(*zz))), float(rng.uniform(*zv)) * big, str(col), n, str(kind)))

    def mines(t):
        for x in (-150, -122, 122, 150):
            S_.append((round(float(t), 3), (x, 150.0, 2.0), 62.0, "gold", 110, "mine"))

    def volley(t, big=1.0):
        S_.append((t, (-84.0, 222.0, 190.0), 76.0 * big, "gold", 300, "willow"))
        S_.append((t, (0.0, 236.0, 232.0), 88.0 * big, "gold", 340, "willow"))
        S_.append((t, (86.0, 224.0, 194.0), 76.0 * big, "gold", 300, "willow"))
        shell(t, "low", -1, "peony", "rose", 1.1); shell(t, "low", 1, "peony", "ice", 1.1)
        mines(t)

    volley(T_YEAR)
    side = 1
    k = 0
    for t in np.arange(T_YEAR + 0.375, score.T_FINALE - 0.1, 0.25):
        if abs(t - 24.0) < 0.01:
            volley(24.0)
            continue
        zone = ("mid", "top", "low", "edge", "top", "mid", "edge", "low")[k % 8]
        shell(t, zone, side)
        if k % 3 == 0:
            shell(t + 0.125, ("edge", "low", "mid")[k // 3 % 3], -side)
        side = -side
        k += 1
    volley(score.T_FINALE, 1.05)
    for t in np.arange(score.T_FINALE + 0.125, score.T_FINALE + 1.45, 0.125):       # the finale: both sides at once
        zone = ("mid", "edge", "low", "top")[k % 4]
        shell(t, zone, side); shell(t, zone if zone != "top" else "mid", -side)
        side = -side
        k += 1
    for x, z in ((-70, 200), (0, 232), (70, 204), (-36, 170), (38, 174)):          # and a last wall of gold
        S_.append((score.T_FINALE + 1.5, (float(x), 228.0, float(z)), 84.0, "gold", 360, "willow"))
    mines(score.T_FINALE + 1.5)
    shell(score.T_FINALE + 1.5, "edge", -1, "strobe"); shell(score.T_FINALE + 1.5, "edge", 1, "strobe")
    return sorted(S_, key=lambda q: q[0])


SHELLS = _shells()
# gerbs on two barges out on the flanks: a standing fan of gold sparks under the year
FOUNT = [(-128.0, 150.0), (-106.0, 152.0), (106.0, 152.0), (128.0, 150.0)]
F_ON, F_OFF, F_RATE, F_LIFE = T_YEAR - 0.1, score.T_FINALE + 1.9, 150.0, 1.7


def fireworks(t):
    """every burning point: position (n,3), colour*intensity (n,3)"""
    P, C = [], []
    for i, (tb, p, v, col, n, kind) in enumerate(SHELLS):
        a = t - tb
        life, drag, grav, tail, gap, bright = KINDS[kind]
        if a <= -1.5 or a >= life:
            continue
        rng = np.random.default_rng(100 + i)
        p = np.array(p, float)
        c = np.array(PAL[col])
        if a < 0:                              # the shell climbing
            if kind == "mine":
                continue
            j = np.arange(100)
            aa = a - j * 0.0035
            q = np.stack([p[0] + 0.6 * np.sin(i + aa * 9), np.full(100, p[1]), p[2] * (1 - (aa / 1.5) ** 2)], 1)
            P.append(q)
            C.append(np.array([1.0, 0.75, 0.45])[None, :] * (0.007 * (1 - j / 100) ** 2)[:, None])
            continue
        d = rng.normal(size=(n, 3))
        d /= np.linalg.norm(d, axis=1, keepdims=True)
        if kind == "ring":
            ax = rng.normal(size=3); ax /= np.linalg.norm(ax); ax[1] = abs(ax[1]) + 0.8; ax /= np.linalg.norm(ax)
            d -= ax * (d @ ax)[:, None] * 0.93
            d /= np.linalg.norm(d, axis=1, keepdims=True)
        if kind == "mine":                     # a fan of comets off the water, leaning out
            d = rng.normal(size=(n, 3)) * np.array([0.34, 0.2, 0.0]) + np.array([np.sign(p[0]) * 0.22, 0, 1.0])
            d /= np.linalg.norm(d, axis=1, keepdims=True)
        sp = v * (0.93 + 0.07 * rng.random(n)) * (rng.random(n) ** 0.08 if kind not in ("ring", "palm") else 1.0)
        if kind == "mine":
            sp = v * rng.uniform(0.55, 1.0, n)
        inner = np.zeros(n, bool)
        if kind in ("peony", "chrys") and n > 200:    # a second, slower heart in another colour
            inner = rng.random(n) < 0.3
            sp[inner] *= 0.5
        tw = rng.random(n)
        cc0 = np.tile(c, (n, 1))
        cc0[inner] = PAL["white"]
        for j in range(tail):
            aa = a - j * gap
            if aa <= 0:
                break
            q = p + d * (sp[:, None] * (1 - math.exp(-drag * aa)) / drag)
            q[:, 2] -= grav * aa * aa
            fade = (1 - (aa / life) ** 2.5) * (1 + 4 * math.exp(-aa * 7))
            if kind == "strobe":
                glit = (np.sin(34 * aa + 50 * tw) > 0.55) * 2.6 * (aa > 0.25) + (aa <= 0.25)
            else:
                glit = np.where(aa > life * 0.55, (np.sin(40 * aa + 50 * tw) > 0.2) * 1.6, 1.0)
            br = bright * fade * (1 - j / tail) ** 1.6 * glit * (1.7 if j == 0 else 1.0)
            cc = cc0 * 0.75 + 0.25 if j == 0 else cc0      # the burning head is whiter than its tail
            ok = q[:, 2] > 0.5
            P.append(q[ok])
            C.append((cc * br[:, None])[ok])
    if F_ON < t < F_OFF + F_LIFE:
        k0, k1 = int(max(t - F_LIFE, F_ON) * F_RATE), int(min(t, F_OFF) * F_RATE)
        if k1 > k0:
            k = np.arange(k0, k1)
            for fi, (fx, fy) in enumerate(FOUNT):
                h = np.sin(k[:, None] * np.array([12.9898, 78.233, 37.719, 53.11]) + fi * 3.1) * 43758.5453
                h = h - np.floor(h)
                born = k / F_RATE
                d = np.stack([(h[:, 0] - 0.5) * 0.36 + np.sign(fx) * 0.05, (h[:, 1] - 0.5) * 0.2, np.ones(len(k))], 1)
                sp = 30 + 16 * h[:, 2]
                for j in range(5):
                    aa = t - born - j * 0.02
                    q = np.array([fx, fy, 2.0]) + d * (sp * (1 - np.exp(-0.7 * np.clip(aa, 0, None))) / 0.7)[:, None]
                    q[:, 2] -= 4.9 * aa * aa
                    br = 0.030 * np.clip(1 - aa / F_LIFE, 0, 1) ** 1.2 * (1 - j / 5) * (0.5 + 1.2 * (np.sin(60 * aa + 40 * h[:, 3]) > 0)) * (aa > 0)
                    P.append(q)
                    C.append(np.array([1.0, 0.72, 0.36])[None, :] * br[:, None])
    if not P:
        return np.zeros((0, 3)), np.zeros((0, 3))
    return np.vstack(P), np.vstack(C)


# ---------------------------------------------------------------- city
def _profile(rng, w, h):
    """the top edge of one building, left to right, as (dx, z) points"""
    a = w / 2
    r = rng.random()
    if h < 40:
        kind = "box" if r < 0.42 else "gable" if r < 0.62 else "slant" if r < 0.8 else "chamfer"
    elif h < 90:
        kind = "box" if r < 0.25 else "setback" if r < 0.58 else "slant" if r < 0.68 else "chamfer" if r < 0.78 else "dome" if r < 0.85 else "spire"
    else:
        kind = "spire" if r < 0.42 else "taper" if r < 0.62 else "setback" if r < 0.78 else "chamfer" if r < 0.88 else "twin"
    e = 0.01
    if kind == "gable":
        return [(-a, h), (rng.uniform(-0.3, 0.3) * a, h + rng.uniform(0.2, 0.45) * w), (a, h)]
    if kind == "slant":
        k = rng.uniform(0.72, 0.9)
        return [(-a, h), (a, h * k)] if rng.random() < 0.5 else [(-a, h * k), (a, h)]
    if kind == "chamfer":
        c = rng.uniform(0.18, 0.4) * w
        return [(-a, h - c), (-a + c, h), (a - c, h), (a, h - c)]
    if kind == "dome":
        ph = np.linspace(0, math.pi, 13)
        return [(-a * math.cos(p), h * 0.8 + 0.5 * w * math.sin(p) * rng.uniform(0.95, 1.0)) for p in ph]
    if kind in ("setback", "spire"):
        f1, f2 = rng.uniform(0.55, 0.78), rng.uniform(0.3, 0.5)
        h1, h2 = h * rng.uniform(0.55, 0.75), h * rng.uniform(0.84, 0.93)
        o = rng.uniform(-0.15, 0.15) * a
        pts = [(-a, h1), (-a * f1 + o - e, h1), (-a * f1 + o, h2), (-a * f2 + o - e, h2), (-a * f2 + o, h)]
        if kind == "spire":
            m = rng.uniform(0.18, 0.4) * h
            pts += [(o - 0.8 - e, h), (o - 0.5, h + m * 0.5), (o, h + m), (o + 0.5, h + m * 0.5), (o + 0.8 + e, h)]
        return pts + [(a * f2 + o, h), (a * f2 + o + e, h2), (a * f1 + o, h2), (a * f1 + o + e, h1), (a, h1)]
    if kind == "taper":
        k, f = rng.uniform(0.5, 0.75), rng.uniform(0.12, 0.3)
        return [(-a, h * k), (-a * f, h), (-a * 0.02, h + rng.uniform(4, 22)), (a * f, h), (a, h * k)]
    if kind == "twin":
        g, k = rng.uniform(0.1, 0.2) * a, rng.uniform(0.86, 0.96)
        return [(-a, h), (-g - e, h), (-g, h * 0.62), (g, h * 0.62), (g + e, h * k), (a, h * k)]
    return [(-a, h), (a, h)]


_CITY = None


def city():
    """polys: list of (y, colour factor, (n,2) x-z outline) far to near; wp, wc, wb: window lights and the index of their building."""
    global _CITY
    if _CITY is not None:
        return _CITY
    rng = np.random.default_rng(7)
    n = 600
    x = rng.uniform(-2400, 2400, n)
    y = rng.uniform(1500, 1950, n)
    w = rng.uniform(14, 46, n)
    h = 10 + 38 * rng.random(n) ** 2
    for cx, s, amp in ((300, 260, 125), (-650, 200, 80), (1150, 180, 70), (-1500, 220, 55), (1900, 160, 60), (-120, 90, 60)):
        h += amp * np.exp(-((x - cx) / s) ** 2) * rng.random(n) ** 1.6
    w = np.where(h > 100, w * 0.75, w)
    polys, wp, wc, wb = [], [], [], []
    # far hills behind everything, hazy, a few lights on their slopes
    hx = np.arange(-12000, 12001, 120.0)
    hz_ = 60 + 150 * (0.5 + 0.5 * np.sin(hx / 1900.0 + 1.0)) * (0.6 + 0.4 * np.sin(hx / 733.0 + 2.0)) + 26 * np.sin(hx / 260.0) + 12 * np.sin(hx / 97.0 + 0.7)
    hz_ = np.maximum(hz_ * (0.55 + 0.45 * np.cos(hx / 5200.0) ** 2), 8)
    polys.append((6800.0, 1.9, np.concatenate([[[hx[0], 0]], np.stack([hx, hz_], 1), [[hx[-1], 0]]])))
    m = 500
    lx = rng.uniform(-9000, 9000, m)
    lz = np.interp(lx, hx, hz_) * rng.random(m) ** 2 * 0.7 + 4
    wp.append(np.stack([lx, np.full(m, 6790.0), lz], 1)); wc.append(np.array([1.0, 0.7, 0.4]) * rng.uniform(4, 22, (m, 1))); wb.append(np.full(m, 0))
    o = np.argsort(-y)
    x, y, w, h = x[o], y[o], w[o], h[o]
    for i in range(n):
        bid = len(polys)
        prof = np.array(_profile(rng, w[i], h[i]))
        polys.append((y[i], min(1.0, (y[i] - 1400) / 700), np.concatenate([[[x[i] - w[i] / 2, 0]], prof + [x[i], 0], [[x[i] + w[i] / 2, 0]]])))
        tone = [(1.0, 0.70, 0.40), (1.0, 0.80, 0.56), (0.78, 0.88, 1.0), (1.0, 0.58, 0.28), (1.0, 0.74, 0.46)][rng.integers(5)]
        lit = rng.uniform(0.08, 0.38)
        xs = np.arange(-w[i] / 2 + 1.5, w[i] / 2 - 1, 3.0)
        zs = np.arange(4, prof[:, 1].max() - 2, 3.6)
        if len(xs) == 0 or len(zs) == 0:
            continue
        X, Z = np.meshgrid(xs, zs)
        floor = rng.random(len(zs))[:, None]   # whole floors are busy or dark
        m = (rng.random(X.shape) < lit * (0.3 + 1.6 * floor)) & (Z < np.interp(X, prof[:, 0], prof[:, 1]) - 2.5)
        q = np.stack([x[i] + X[m], np.full(m.sum(), y[i] - 0.5), Z[m]], 1)
        wp.append(q)
        wc.append(np.array(tone) * rng.uniform(0.15, 1.0, (len(q), 1)) ** 2 * 0.45)
        wb.append(np.full(len(q), bid))
        top = prof[:, 1].max()
        if top > 85 and rng.random() < 0.65:   # a lit crown, or a red light on the mast
            j = int(np.argmax(prof[:, 1]))
            if prof[j, 1] > h[i] + 3:
                wp.append(np.array([[x[i] + prof[j, 0], y[i] - 0.5, top]])); wc.append(np.array([[14.0, 0.7, 0.5]])); wb.append(np.array([bid]))
            cc = np.array([(0.3, 0.9, 1.0), (1.0, 0.35, 0.7), (1.0, 0.8, 0.4), (0.5, 0.6, 1.0)][rng.integers(4)])
            xs = np.arange(-w[i] * 0.3, w[i] * 0.3 + 0.1, 1.2)
            zz = np.interp(xs, prof[:, 0], prof[:, 1])
            ok = zz <= h[i] + 0.5
            q = np.stack([x[i] + xs[ok], np.full(ok.sum(), y[i] - 0.5), zz[ok] - 1], 1)
            wp.append(q); wc.append(np.tile(cc * 1.0, (len(q), 1))); wb.append(np.full(len(q), bid))
    # a tall needle with a pod, and a big wheel on the waterfront
    bid = len(polys)
    tx = 860.0
    polys.append((1560.0, 0.25, np.array([[tx - 7, 0], [tx - 3, 60], [tx - 2.4, 168], [tx - 13, 174], [tx - 13, 186], [tx - 6, 192], [tx - 2, 200],
                                          [tx - 0.7, 262], [tx + 0.7, 262], [tx + 2, 200], [tx + 6, 192], [tx + 13, 186], [tx + 13, 174], [tx + 2.4, 168], [tx + 3, 60], [tx + 7, 0]])))
    px = np.arange(-12, 12.1, 1.5)
    wp.append(np.stack([tx + px, np.full(len(px), 1559.0), np.full(len(px), 180.0)], 1)); wc.append(np.tile([0.5, 1.6, 2.2], (len(px), 1))); wb.append(np.full(len(px), bid))
    wp.append(np.array([[tx, 1559.0, 262.0]])); wc.append(np.array([[20.0, 1.0, 0.7]])); wb.append(np.array([bid]))
    fx, fr_ = -560.0, 46.0
    a = np.linspace(0, 2 * math.pi, 72, endpoint=False)
    q = np.stack([fx + fr_ * np.cos(a), np.full(72, 1494.0), 54 + fr_ * np.sin(a)], 1)
    wp.append(q); wc.append(np.where((np.arange(72) % 6 < 3)[:, None], [1.2, 0.3, 1.5], [0.3, 1.3, 1.6]) * 1.6); wb.append(np.full(72, -1))
    for k in range(12):
        rr = np.linspace(6, fr_ - 3, 9)
        q = np.stack([fx + rr * math.cos(k * math.pi / 6), np.full(9, 1494.0), 54 + rr * math.sin(k * math.pi / 6)], 1)
        wp.append(q); wc.append(np.tile([0.9, 0.8, 1.0], (9, 1)) * 0.35); wb.append(np.full(9, -1))
    # the quay: a string of lamps along the water
    xs = np.arange(-2400, 2400, 21.0)
    q = np.stack([xs, np.full(len(xs), 1490.0), np.full(len(xs), 8.0)], 1)
    wp.append(q); wc.append(np.tile(np.array([1.0, 0.62, 0.28]) * 5.0, (len(q), 1))); wb.append(np.full(len(q), -1))
    # the city goes on behind the waterfront: a carpet of street lights, seen from the air
    m = 9000
    q = np.stack([rng.uniform(-5500, 5500, m), 1960 + 4300 * rng.random(m) ** 1.5, np.full(m, 9.0)], 1)
    q[:, 0] = np.round(q[:, 0] / 60) * 60 + rng.normal(0, 6, m) * (rng.random(m) < 0.5)       # streets
    wp.append(q); wc.append(np.array([1.0, 0.66, 0.34]) * rng.uniform(1.5, 8.0, (m, 1))); wb.append(np.full(m, -2))
    _CITY = dict(polys=polys, wp=np.vstack(wp), wc=np.vstack(wc), wb=np.concatenate(wb))
    return _CITY


def deck_lamps():
    """the launch barge's own lights: small lamps on posts all round its edge, red and green at the corners"""
    x0, x1, y0, y1 = DECK
    P, C = [], []
    for xs, ys in ((np.arange(x0, x1 + 0.1, 3.5), [y0, y1]), ([x0, x1], np.arange(y0 + 3.4, y1 - 0.1, 3.4))):
        for x in xs:
            for y in ys:
                P.append((x, y, DECK_Z + 0.9)); C.append((1.0, 0.82, 0.6))
    P = np.array(P); C = np.array(C) * 0.02
    corner = (np.abs(np.abs(P[:, 0]) - x1) < 0.1) & ((P[:, 1] == y0) | (P[:, 1] == y1))
    C[corner] = np.where((P[corner, 0] < 0)[:, None], [1.0, 0.12, 0.08], [0.15, 1.0, 0.3]) * 0.05
    P[corner, 2] += 0.8
    return P, C


if __name__ == "__main__":
    s = S()
    print("drones", s["N"], "in the year", int(s["live"].sum()), "shells", len(SHELLS))
    for t in (0, 1.5, 6, 9, 11, 12, 13.5, 18, 23, 30, 33):
        print(t, np.round(hero_pos(t), 2), [np.round(v, 2) for v in camera(t)[:2]], int((drone_led(t)[1] > 0.1).sum()))
