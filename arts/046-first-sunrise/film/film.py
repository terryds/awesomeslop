"""The film as a function of time: frame(t, view) -> 1080x1920 image. Stills and the video are taken from it."""
import sys, os, time
import numpy as np
from PIL import Image
import core, scene, stitch
from stitch import S, C, mix, hashf

ST, WIN, LIGHTS = scene.build()
import motion as mo
from motion import GX, GY, GF, GA, S0, S1, S2, SEND, END, PULL
T_C1, T_SP, T_EX, DAWN0 = mo.CROSS, mo.SPIRAL, mo.EXIT, mo.DAWN
NEEDLE_L = 185.0
GROW, OUT = 0.14, 0.22
s_head, gpos, t_pass, birth = mo.needle_at, mo.on_path, mo.when_passed, mo.sew
def sstep(x): x = np.clip(x, 0, 1); return x * x * (3 - 2 * x)

_xm = (ST[:, 0] + ST[:, 2]) / 2; _ym = (ST[:, 1] + ST[:, 3]) / 2
_kn = ST[:, 11] == 2; _xm[_kn] = ST[_kn, 0]; _ym[_kn] = ST[_kn, 1]
RND = hashf(ST[:, 12] * 91.7)
STRAND = np.floor(ST[:, 15] * 3) + np.round(ST[:, 6] * 3) * 17 + np.round(ST[:, 8] * 3) * 5       # stitches of one thread come out together
GRP = ST[:, 16].astype(int); SUB = ST[:, 17].astype(int); OBJ = ST[:, 19].astype(int)
HAIR = (ST[:, 11] == 1) & (ST[:, 4] < 1.0)          # stray fibres: drawn, but not counted as stitches
TB, SPB, DB = birth(_xm, _ym, RND)
_wo = np.random.default_rng(3).permutation(len(WIN)); WIN_ON = mo.window_on(np.argsort(_wo))
LIGHT_ON = mo.light_on(LIGHTS[:, 2])
V0 = np.random.default_rng(11).normal(0, 1, (len(ST), 3))

train_x, tail_q = mo.train_x, mo.tail_flick
EYE_Y = scene.CAT['by'] - 109.0; NOSE = (scene.CAT['cx'], scene.CAT['by'] - 104.0)

# ---- the unravel: every thing is unpicked on its own thread (motion.UNPICK)
def _ragged(x, y, strand):
    """A little unevenness, so that a thread lets go in runs and not along a ruled line."""
    return 0.07 * (mo.patchy(x, y, 70.0, 5.0) - 0.5) + 0.05 * (hashf(strand * 7.77) - 0.5)
def _first_default(name, x, y):
    ex, ey = mo.WHEN[name][2]; far = np.hypot(ex - x, ey - y)
    return (far - far.min()) / (np.ptp(far) + 1e-6)
def _first(name, x, y, sub=None, grp=None):
    f = _first_default(name, x, y)
    if name == 'sun':
        cx, cy, R = scene.SUN; r = np.hypot(x - cx, y - cy); ang = (np.arctan2(y - cy, x - cx) / (2 * np.pi)) % 1.0
        f = np.where(sub > 0, 0.22 * sub / 28.0, 0.25 + 0.75 * np.clip((1 - r / R) * 0.8 + 0.2 * ang, 0, 1))
    elif name == 'sky':
        f = np.clip(0.85 * (y - 8) / 770.0 + 0.15 * (1 - x / 1080.0), 0, 1)
    elif name == 'pine':
        f = mo.pine_unwound(y)
    elif name == 'cat':
        f = np.where(grp == 4, 0.22 * f, np.where(sub == 0, 0.2 + 0.45 * f, np.where(sub == 1, 0.6 + 0.3 * f, 0.93 + 0.07 * f)))
    return f
TU = np.full(len(ST), 1e9); PDX = np.zeros(len(ST)); PDY = np.zeros(len(ST)); FIRST = np.zeros(len(ST))
for _k, _name in scene.THING.items():
    _m = OBJ == _k
    if not _m.any(): continue
    FIRST[_m] = _first(_name, _xm[_m], _ym[_m], SUB[_m], GRP[_m])
    TU[_m], PDX[_m], PDY[_m] = mo.unpick(_name, _xm[_m], _ym[_m], FIRST[_m] + (_ragged(_xm[_m], _ym[_m], STRAND[_m]) if _name not in ('cat', 'sun') else 0))
assert (TU < 1e8).all(), 'a stitch belongs to nothing'
_m = OBJ == 16; PDX[_m] *= 0.35; PDY[_m] *= 0.35          # the long sky stitches only slip a little way

# ---- the cranes: sewn once, flat (village.crane); bent and flown at every frame (motion.beat, spread, flight)
def _make_cranes():
    old = stitch.rng; out = []
    try:
        for i, (size, _, t0, _, _) in enumerate(mo.FLOCK):
            stitch.rng = np.random.default_rng(900 + i)
            body, wing = scene.crane(size)
            r = np.random.default_rng(910 + i)
            far = wing.copy(); far[:, 6:9] *= 0.86; far[:, 15] = 70.0; far[:, 12] = r.random(len(far)); far[:, 5] -= 0.6
            # sewing order: tail to bill, then the far wing and the near one from the shoulder out
            ob = (body[:, 0] + body[:, 2]) / 2; ob = 0.36 * (ob - ob.min()) / np.ptp(ob)
            ow = (wing[:, 0] + wing[:, 2]) / 2; ow = (ow - ow.min()) / np.ptp(ow)
            order = np.concatenate([ob, 0.30 + 0.34 * ow, 0.58 + 0.38 * ow])
            n = len(order)
            tb = t0 + (mo.SEWN - GROW - 0.04) * order + 0.02 * r.random(n)
            tu = PULL + mo.WHEN['cranes'][0] + 0.10 * i + mo.WHEN['cranes'][1] * (1 - order)
            out.append(dict(size=size, body=body, far=far, near=wing, tb=tb, tu=tu, v0=r.normal(0, 1, (n, 3)), order=order))
    finally:
        stitch.rng = old
    return out
CRANES = _make_cranes()

def cranes(t):
    """All crane stitches at time t, in cloth coordinates, with their sewing and unpicking times."""
    rows, tb, tu, v0 = [], [], [], []
    for i, c in enumerate(CRANES):
        if t < mo.FLOCK[i][2] or t > c['tu'].max() + OUT: continue
        cx, cy, tilt, ph = mo.flight(i, t); span = 92.0 * c['size']
        fx, fy = -np.cos(tilt), -np.sin(tilt); nx, ny = fy, -fx          # flying to the left; n points down the cloth
        parts = [c['body'].copy()]
        for w, far in ((c['far'], 1.0), (c['near'], -1.0)):
            w = w.copy()
            for k in (0, 2):
                w[:, k], w[:, k + 1] = mo.spread(w[:, k].astype(float), w[:, k + 1].astype(float), far, ph, span)
            parts.append(w)
        a = np.concatenate(parts)
        for k in (0, 2):
            lx, ly = a[:, k].copy(), a[:, k + 1].copy()
            a[:, k] = cx + lx * fx + ly * nx; a[:, k + 1] = cy + lx * fy + ly * ny
        kn = a[:, 11] == 2; a[kn, 2] = a[kn, 0] + 1; a[kn, 3] = a[kn, 1]
        a[:, 18] = 0; a[:, 6:9] *= np.array([1.0, 0.95, 0.93])           # dawn on white feathers
        rows.append(a); tb.append(c['tb']); tu.append(c['tu']); v0.append(c['v0'])
    if not rows: return None
    a = np.concatenate(rows); n = len(a)
    return a, np.concatenate(tb), np.concatenate(tu), np.concatenate(v0), np.full(n, 0.12), np.full(n, -0.99)

def transit(a, tb, tu, t, v0, pdx, pdy):
    """Stitches being sewn (each one is drawn out from its start) or unpicked (it slackens, lifts, turns into the pull and is drawn off)."""
    keep = (t >= tb) & (t < tu + OUT)
    a = a[keep]; tb = tb[keep]; tu = tu[keep]; v0 = v0[keep]; pdx = pdx[keep]; pdy = pdy[keep]
    pin = np.clip((t - tb) / GROW, 0, 1); pout = np.clip((t - tu) / OUT, 0, 1)
    m = pin < 1
    if m.any():
        b = a[m]; p = pin[m] ** 0.8; kn = b[:, 11] == 2
        b[:, 2] = np.where(kn, b[:, 2], b[:, 0] + (b[:, 2] - b[:, 0]) * p); b[:, 3] = np.where(kn, b[:, 3], b[:, 1] + (b[:, 3] - b[:, 1]) * p)
        b[:, 4] *= np.where(kn, p ** 0.5, 0.75 + 0.25 * p); b[:, 5] += 1.0 * (1 - p); b[:, 9] *= p
        a[m] = b
    m = pout > 0
    if m.any():
        b = a[m]; q = pout[m]; kn = b[:, 11] == 2
        mx = (b[:, 0] + b[:, 2]) / 2; my = (b[:, 1] + b[:, 3]) / 2
        hx = (b[:, 2] - b[:, 0]) / 2; hy = (b[:, 3] - b[:, 1]) / 2
        # the stitch turns to lie along the pull (by the shorter way round), going slack as it does
        d = np.arctan2(pdy[m], pdx[m]) - np.arctan2(hy, hx); d = (d + np.pi / 2) % np.pi - np.pi / 2
        ang = d * sstep(q / 0.7) + 0.22 * v0[m, 2] * np.sin(np.pi * q); ca, sa = np.cos(ang), np.sin(ang)
        sc = 1 - 0.30 * q
        rx = (hx * ca - hy * sa) * sc; ry = (hx * sa + hy * ca) * sc
        sl = 120.0 * q ** 2.0                                               # ...and is drawn off after its thread
        mx = np.where(kn, b[:, 0], mx) + pdx[m] * sl + v0[m, 0] * 3 * q; my = np.where(kn, b[:, 1], my) + pdy[m] * sl + v0[m, 1] * 3 * q - 4 * np.sin(np.pi * q)
        b[:, 0] = np.where(kn, mx, mx - rx); b[:, 1] = np.where(kn, my, my - ry); b[:, 2] = np.where(kn, mx + 1, mx + rx); b[:, 3] = np.where(kn, my, my + ry)
        b[:, 4] *= np.where(kn, (1 - q) ** 0.6, np.clip(1.9 * (1 - q), 0, 1) ** 0.7)
        b[:, 5] += 3.0 * np.sin(np.pi * q ** 0.6) + 1.0 * q; b[:, 15] += np.where(b[:, 15] >= 1, 100, 0)   # sky and sun stay behind the hills
        b[:, 11] = np.where(kn, 2, 1)       # loose thread: no plunge at the ends
        b[:, 9] *= (1 - q) ** 2
        a[m] = b
    return a[a[:, 4] > 0.05]

# ---- long loose yarns: chosen once, each tied to a place in the picture
def _anchors(seed, n, tt, sp, d, lo, hi, dmin):
    r = np.random.default_rng(seed)
    ok = (ST[:, 11] == 0) & (ST[:, 4] > 2.6) & ~np.isin(GRP, (1, 2, 7, 8)) & (tt > lo) & (tt < hi) & (d > dmin)
    idx = np.nonzero(ok)[0]
    c = ST[idx, 6:9]; sat = c.max(1) - c.min(1)
    w = (0.3 + np.minimum(d[idx], 600) / 250.0) * (0.35 + 3.0 * sat)
    idx = r.choice(idx, n, replace=False, p=w / w.sum())
    col = np.clip(ST[idx, 6:9] * 1.3 + 0.06, 0, 1)
    return dict(x=_xm[idx], y=_ym[idx], col=col, tt=tt[idx], sp=sp[idx], d=d[idx], lag=r.uniform(20, 150, n), off=r.uniform(-13, 13, n),
                bow=r.uniform(-0.26, 0.26, n), lam=r.uniform(120, 230, n), ph=r.uniform(0, 6.28, n), amp=r.uniform(8, 18, n),
                lam2=r.uniform(46, 80, n), ph2=r.uniform(0, 6.28, n), amp2=r.uniform(2, 5, n), seed=r.random(n), wd=r.uniform(3.2, 4.0, n))
YA_IN = _anchors(1, 30, TB, SPB, DB, 0.2, 1.25, 200)

def _yarn_pts(Y, i, s0, s1, slack):
    """Points on yarn i between arc positions s0..s1: from its anchor across to the gold thread's path, then along it."""
    n = max(3, int((s1 - s0) / 6.0)); sg = np.linspace(s0, s1, n); D = Y['d'][i]
    f = np.clip(sg / D, 0, 1); qx, qy = gpos(Y['sp'][i])
    ax, ay = Y['x'][i], Y['y'][i]; nx, ny = -(qy - ay) / D, (qx - ax) / D
    bow = Y['bow'][i] * D * np.sin(np.pi * f)
    x1 = ax + (qx - ax) * f + nx * bow; y1 = ay + (qy - ay) * f + ny * bow
    sp = Y['sp'][i] + np.maximum(sg - D, 0); px, py = gpos(sp); p2x, p2y = gpos(sp + 4); tn = np.hypot(p2x - px, p2y - py) + 1e-6
    o = Y['off'][i] * np.clip((sg - D) / 40.0, 0, 1)
    x2 = px - (p2y - py) / tn * o; y2 = py + (p2x - px) / tn * o
    w = sstep((sg - D + 30) / 60.0); x = x1 * (1 - w) + x2 * w; y = y1 * (1 - w) + y2 * w
    if n >= 7:
        k = np.ones(5) / 5; x[2:-2] = np.convolve(x, k, 'valid'); y[2:-2] = np.convolve(y, k, 'valid')
    tx = np.gradient(x); ty = np.gradient(y); tn = np.hypot(tx, ty) + 1e-6
    wv = slack * (Y['amp'][i] * np.sin(sg / Y['lam'][i] * 6.283 + Y['ph'][i]) + Y['amp2'][i] * np.sin(sg / Y['lam2'][i] * 6.283 + Y['ph2'][i])) \
        * np.clip((sg - s0) / 25.0, 0, 1) * np.clip((s1 - sg) / 25.0, 0.25, 1)
    return x - ty / tn * wv, y + tx / tn * wv

# the coloured threads that run with the gold one: a loose bundle along its path
_rb = np.random.default_rng(77); NB = 12
BUN = dict(col=np.array([C(250, 246, 236), C(214, 40, 40), C(60, 130, 76), C(250, 246, 236), C(150, 104, 62), C(96, 120, 196), C(236, 200, 120), C(250, 246, 236),
                         C(36, 96, 60), C(196, 206, 232), C(226, 70, 50), C(250, 246, 236)]),
           side=np.where(np.arange(NB) % 2, 1.0, -1.0) * _rb.uniform(0.35, 1.0, NB), len=_rb.uniform(300, 680, NB), lag=_rb.uniform(-6, 40, NB),
           lam=_rb.uniform(130, 240, NB), ph=_rb.uniform(0, 6.28, NB), amp=_rb.uniform(9, 22, NB), lam2=_rb.uniform(50, 85, NB), ph2=_rb.uniform(0, 6.28, NB),
           wd=_rb.uniform(3.2, 4.2, NB), seed=_rb.random(NB))
def bundle(S_, s_lead, scale, reverse, lift):
    """Threads following the path behind arc position s_lead. Opening: loose just behind the needle, pulled tight and sunk into
    the cloth further back. Unravel (reverse): loose all along, trailing after the gold thread's tail."""
    for k in range(NB):
        L = BUN['len'][k] * scale; hi = s_lead - BUN['lag'][k]; lo = max(hi - L, -40.0)
        if hi - lo < 14: continue
        n = max(4, int((hi - lo) / 6.0)); sp = np.linspace(lo, hi, n); b = (hi - sp) / max(L, 1.0)          # 0 at the lead .. 1 at the far end
        px, py = gpos(sp); p2x, p2y = gpos(sp + 4); tn = np.hypot(p2x - px, p2y - py) + 1e-6
        slack = np.clip(1 - b * 1.15, 0, 1) ** 1.3 if not reverse else 0.45 + 0.55 * np.sin(np.pi * np.clip(b, 0, 1)) ** 0.5
        o = BUN['side'][k] * (5 + 30 * np.clip(b * 2.2, 0, 1) ** 0.7) * np.clip((hi - sp) / 50.0, 0.15, 1)
        o = o + slack * (BUN['amp'][k] * np.sin(sp / BUN['lam'][k] * 6.283 + BUN['ph'][k]) + 4 * np.sin(sp / BUN['lam2'][k] * 6.283 + BUN['ph2'][k])) * np.clip((hi - sp) / 60.0, 0, 1)
        x = px - (p2y - py) / tn * o; y = py + (p2x - px) / tn * o
        wd = BUN['wd'][k] * np.clip((sp[:-1] - lo) / 40.0, 0.3, 1) ** 0.6                                         # tail end thins as it sinks in
        S_.add(x[:-1], y[:-1], x[1:], y[1:], wd, 1.2 + lift, BUN['col'][k], type=1, lay=150 + BUN['seed'][k], cv=0.0, zj=0)
        S_.ch[-1][:, 12] = BUN['seed'][k]; S_.ch[-1][:, 13] = sp[:-1]

def yarns(S_, t):
    """Opening: the coloured threads that run with the gold one and shoot out sideways to their places."""
    def put(Y, i, s0, s1, slack, lift):
        if s1 - s0 < 10: return
        x, y = _yarn_pts(Y, i, s0, s1, slack); n = len(x)
        S_.add(x[:-1], y[:-1], x[1:], y[1:], Y['wd'][i], 1.2 + lift, Y['col'][i], type=1, lay=150 + Y['seed'][i], cv=0.0, zj=0)
        S_.ch[-1][:, 12] = Y['seed'][i]; S_.ch[-1][:, 13] = (s0 + np.arange(n - 1) * (s1 - s0) / (n - 1))
    Y = YA_IN; sh = s_head(t)
    bundle(S_, sh, float(np.clip(t / 0.22, 0, 1) * (1 - sstep((t - T_C1) / 0.5))), False, 0.5)
    t0 = np.maximum(Y['tt'] - 0.34, t_pass(Y['sp']) + 0.06); t1 = Y['tt'] + 0.16
    for i in np.nonzero((t > t0) & (t < t1))[0]:
        p = (t - t0[i]) / (t1[i] - t0[i]); D = Y['d'][i]
        s0 = D * (1 - sstep(p / 0.45)); s1 = D + 30.0                         # shoots out sideways from the bundle to its place
        if p > 0.6: s1 = s0 + (s1 - s0) * (1 - sstep((p - 0.6) / 0.4))        # then is drawn down into its stitches
        put(Y, i, s0, s1, (1 - sstep(p / 0.7)) ** 1.5, 0.5)                   # pulling tight

# ---- the unravel: the loose thread of each thing, running from where it is being unpicked to where it is pulled
NYARN = {'sky': 5, 'sun': 2, 'train': 2, 'house 3': 3, 'bridge': 1, 'house 2': 2, 'house 1': 3, 'torii': 1, 'fuji': 4, 'forest': 5, 'snow': 5,
         'pine': 4, 'river': 3, 'wall': 4, 'cat': 2}
def _lanes(name, x, y, first, col, n, seed):
    """n loose threads for one thing: for each, where its unpicking has got to (a table over progress 0..1) and its colour there."""
    ex, ey = mo.WHEN[name][2]; cx, cy = x.mean(), y.mean(); dx, dy = ex - cx, ey - cy; dn = np.hypot(dx, dy); dx, dy = dx / dn, dy / dn
    lat = -(x - cx) * dy + (y - cy) * dx
    q = np.quantile(lat, np.linspace(0, 1, n + 1)); B = 16; r = np.random.default_rng(seed); out = []
    for k in range(n):
        m = (lat >= q[k]) & (lat <= q[k + 1])
        bi = np.clip((first[m] * B).astype(int), 0, B - 1); ok = np.bincount(bi, minlength=B) > 0
        if ok.sum() < 2: continue
        tab = np.zeros((B, 5))
        for j, v in enumerate((x[m], y[m], col[m, 0], col[m, 1], col[m, 2])):
            mean = np.bincount(bi, v, B)[ok] / np.bincount(bi, minlength=B)[ok]
            tab[:, j] = np.interp(np.arange(B), np.nonzero(ok)[0], mean)
        p0 = np.nonzero(ok)[0][0] / B; p1 = (np.nonzero(ok)[0][-1] + 1) / B
        out.append(dict(name=name, tab=tab, p0=p0, p1=p1, ex=ex, ey=ey, lam=r.uniform(130, 240), ph=r.uniform(0, 6.28), amp=r.uniform(7, 15),
                        bow=r.uniform(-0.10, 0.10), wd=r.uniform(3.2, 4.0), seed=r.random(), off=r.uniform(-60, 60, 2)))
    return out

def pulled(S_, t, lanes):
    VEL = 3400.0
    for Y in lanes:
        start, lasts, _ = mo.WHEN[Y['name']]; u = t - PULL - start
        ta = Y['p0'] * lasts; tz = Y['p1'] * lasts                       # this thread is being unpicked from ta to tz
        if u <= ta or u > tz + 0.3: continue
        p = np.clip(u / lasts, Y['p0'], Y['p1']) * 16 - 0.5
        ax, ay, cr, cg, cb = (np.interp(p, np.arange(16), Y['tab'][:, j]) for j in range(5))
        ex, ey = Y['ex'] + Y['off'][0], Y['ey'] + Y['off'][1]; D = np.hypot(ex - ax, ey - ay)
        s1 = min(D, VEL * (u - ta)); s0 = 0.0 if u < tz else 2.0 * VEL * (u - tz)      # the far end races off; at the end the near end lets go
        if s1 - s0 < 12: continue
        n = max(3, int((s1 - s0) / 7.0)); sg = np.linspace(s0, s1, n); f = sg / D
        ux, uy = (ex - ax) / D, (ey - ay) / D
        slack = np.exp(-sg / 420.0) * (1.0 if u < tz else 0.5)
        wv = Y['amp'] * slack * np.sin(sg / Y['lam'] * 6.283 + Y['ph'] - 9.0 * t) * np.clip((sg - s0) / 30.0, 0, 1) + Y['bow'] * D * np.sin(np.pi * f)
        x = ax + ux * sg - uy * wv; y = ay + uy * sg + ux * wv
        col = np.clip(np.array([cr, cg, cb]) * 1.25 + 0.05, 0, 1)
        S_.add(x[:-1], y[:-1], x[1:], y[1:], Y['wd'], 3.0, col, type=1, lay=150 + Y['seed'], cv=0.0, zj=0)
        S_.ch[-1][:, 12] = Y['seed']; S_.ch[-1][:, 13] = sg[:-1]

# the river and the cat's tail are sewn afresh at every frame; their sewing / unpicking times come from where they lie at rest
def _dynamic(t):
    d = S()
    x0, y0, x1, y1, hk, wave = scene.river(t)
    d.add(x0, y0, x1, y1, 2.7 + 0.5 * wave, 0.75, mix(C(120, 136, 190), C(250, 248, 240), 0.25 + 0.75 * wave), lay=0.6, cv=0.0, zj=0.0, snow=1)
    d.ch[-1][:, 12] = hk; d.ch[-1][:, 6:9] *= (0.94 + 0.12 * hashf(hk * 77.0))[:, None]; d.ch[-1][:, 13] = hk * 20; d.ch[-1][:, 5] += 0.2 * hk
    nr = len(d.ch[-1])
    scene.tail(d, tail_q(t))
    return d, nr
def _tail_times(b):
    """The tail's stitches change in number as it flicks, so their times are worked out from where they are now."""
    x = (b[:, 0] + b[:, 2]) / 2; y = (b[:, 1] + b[:, 3]) / 2
    cx, cy = scene.CAT['cx'], scene.CAT['by']; ex, ey = mo.WHEN['cat'][2]
    f = 0.22 * np.clip((np.hypot(ex - cx - 120, ey - cy) - np.hypot(ex - x, ey - y) + 30) / 150.0, 0, 1)
    f = 0.22 - f
    tu, px, py = mo.unpick('cat', x, y, f)
    return birth(x, y, hashf(b[:, 12] * 91.7))[0], tu, px, py, np.random.default_rng(6).normal(0, 1, (len(b), 3))
def _dyn_times():
    d, nr = _dynamic(0.0); b = d.arr()[:nr]; x = (b[:, 0] + b[:, 2]) / 2; y = (b[:, 1] + b[:, 3]) / 2; br = hashf(b[:, 12] * 91.7)
    tb = birth(x, y, br)[0]
    tu, px, py = mo.unpick('river', x, y, _first_default('river', x, y) + _ragged(x, y, 0.5 + 0 * x))
    lanes = _lanes('river', x, y, np.clip((tu - PULL - mo.WHEN['river'][0]) / mo.WHEN['river'][1], 0, 1), b[:, 6:9], NYARN['river'], 70)
    return (tb, tu, px, py, np.random.default_rng(5).normal(0, 1, (len(b), 3))), lanes
DYN, LANES = _dyn_times()
for _name, _n in NYARN.items():
    if _name == 'river': continue
    _m = np.array([scene.THING.get(k) == _name for k in OBJ]) & ~HAIR & (ST[:, 11] != 2) & (GRP != 1)
    LANES += _lanes(_name, _xm[_m], _ym[_m], np.clip((TU[_m] - PULL - mo.WHEN[_name][0]) / mo.WHEN[_name][1], 0, 1), ST[_m, 6:9], _n, len(LANES))
_r = np.random.default_rng(99)
CRANE_YARN = [dict(amp=_r.uniform(6, 10), lam=_r.uniform(120, 200), ph=_r.uniform(0, 6.28), seed=_r.random()) for _ in CRANES]

def crane_thread(S_, t):
    """The white thread each crane is sewn with (it comes down from the top of the cloth), and by which it is pulled out again."""
    for i, c in enumerate(CRANES):
        t0 = mo.FLOCK[i][2]; tz = c['tu'].min()
        sewing = t0 - 0.25 < t < t0 + mo.SEWN + 0.3
        if not sewing and not (tz - 0.05 < t < c['tu'].max() + 0.45): continue
        cx, cy, tilt, ph = mo.flight(i, t); Y = CRANE_YARN[i]
        if sewing:
            f = np.clip((t - t0) / mo.SEWN, 0, 1); ax = cx + (60 - 96 * f) * c['size']; ay = cy - 26 * c['size'] * np.sin(np.pi * f)
            ex, ey = ax + 60 + 40 * i, 150.0; D = np.hypot(ex - ax, ey - ay); s1 = D
            s0 = D * (1 - sstep((t - t0 + 0.25) / 0.25)) if t < t0 + mo.SEWN else D * sstep((t - t0 - mo.SEWN) / 0.3)   # comes down; later drawn back up
        else:
            f = np.clip((t - tz) / (c['tu'].max() - tz), 0, 1); ax = cx + (-60 + 90 * f) * c['size']; ay = cy
            ex, ey = ax + 120, 120.0; D = np.hypot(ex - ax, ey - ay)
            s1 = min(D, 2600.0 * (t - tz + 0.05)); s0 = 0.0 if f < 1 else 2400.0 * (t - c['tu'].max())
        if s1 - s0 < 10: continue
        n = max(3, int((s1 - s0) / 7.0)); sg = np.linspace(s0, s1, n); ux, uy = (ex - ax) / D, (ey - ay) / D
        wv = Y['amp'] * np.sin(sg / Y['lam'] * 6.283 + Y['ph'] - 7.0 * t) * np.clip(sg / 30.0, 0, 1)
        x = ax + ux * sg - uy * wv; y = ay + uy * sg + ux * wv
        S_.add(x[:-1], y[:-1], x[1:], y[1:], 3.0, 2.5, C(250, 244, 236), type=1, lay=150 + Y['seed'], cv=0.0, zj=0)
        S_.ch[-1][:, 12] = Y['seed']; S_.ch[-1][:, 13] = sg[:-1]

def assemble_rows(t):
    # ---- static + tagged groups
    a = ST.copy(); grp = GRP; tb = TB.copy(); tu = TU; pdx = PDX; pdy = PDY
    undo = 1 - sstep((t - PULL - 0.05) / 0.8)              # the dawn goes out of the picture as the sky and sun are unpicked
    dawn = sstep((t - DAWN0) / 4.0) * undo
    m = grp == 5; lit = sstep((t - WIN_ON[SUB[m]]) / 0.3)
    flash = 1 + 0.5 * np.exp(-((t - WIN_ON[SUB[m]] - 0.25) / 0.2) ** 2)
    unl = a[m, 6:9].mean(1, keepdims=True) * np.array([0.30, 0.22, 0.20])
    a[m, 6:9] = unl + (a[m, 6:9] - unl) * lit[:, None]; a[m, 9] = lit * flash * (0.95 + 0.05 * np.sin(5 * t + SUB[m]))
    m = grp == 6; u = (t - LIGHT_ON[SUB[m]]) / 0.2
    pop = np.where(u < 0, 0, np.where(u < 1, 1.3 * np.sin(np.clip(u, 0, 1) * np.pi / 2) ** 0.7, 1 + 0.3 * np.exp(-(u - 1) * 3)))
    chase = 0.0
    for tc in (7.3, 8.3, 24.3, 25.9):                    # a twinkle runs up the string of lights
        chase = chase + 1.1 * np.exp(-((LIGHTS[SUB[m], 2] - (t - tc) / 1.2) / 0.07) ** 2)
    a[m, 4] *= pop * (1 + 0.10 * np.minimum(chase, 1)); a[m, 9] *= (0.85 + 0.25 * np.sin(2.3 * t + SUB[m] * 2.1) + chase) * np.minimum(pop, 1.2)
    m = grp == 2; dx = train_x(t) - scene.TRAIN_X0          # the train: every stitch of it slides along the bridge
    a[m, 0] += dx; a[m, 2] += dx
    if dx > 388: a[m, 4] = 0
    m = (grp == 13) & (SUB >= 1); hx, hy = mo.head(t)      # the cat's head nods; its eyes blink; at the end it watches the needle
    gx, gy = mo.gaze(t, scene.CAT['cx'], EYE_Y)
    hx += 3.2 * gx; hy += 2.2 * gy
    a[m, 0] += hx; a[m, 2] += hx; a[m, 1] += hy; a[m, 3] += hy
    m = (grp == 13) & (SUB == 2)
    a[m, 0] += 2.4 * gx; a[m, 2] += 2.4 * gx; a[m, 1] += 1.5 * gy; a[m, 3] += 1.5 * gy
    bl = mo.blink(t)
    if bl > 0.01:
        ey = EYE_Y + hy + 1.5 * gy; kn = a[m, 11] == 2
        a[m, 1] = ey + (a[m, 1] - ey) * (1 - 0.88 * bl); a[m, 3] = ey + (a[m, 3] - ey) * (1 - 0.88 * bl)
        a[m, 4] *= np.where(kn, 1 - bl, 1.0)
    m = grp == 1                                            # snow knots drift down
    yy = (ST[m, 1] + 34 * t * (0.7 + 0.6 * RND[m])) % 1040 - 20
    xx = ST[m, 0] + 13 * np.sin(0.8 * t + RND[m] * 40)
    a[m, 0] = xx; a[m, 2] = xx + 1; a[m, 1] = yy; a[m, 3] = yy
    a[m, 4] *= np.clip((1015 - yy) / 120, 0, 1) ** 0.5 * np.clip((yy + 20) / 30, 0, 1)
    if t < 2.2: tb[m] = birth(xx, yy, RND[m])[0]
    else: tb[m] = 0
    m = grp == 7; td = DAWN0 - 0.2 + (760 - _ym[m]) / 760 * 3.6 + 0.3 * RND[m]; p = np.clip((t - td) / 0.3, 0, 1)   # sky restitched, horizon first
    a[m, 2] = a[m, 0] + (a[m, 2] - a[m, 0]) * p; a[m, 3] = a[m, 1] + (a[m, 3] - a[m, 1]) * p; a[m, 4] *= (p > 0.05); tb[m] = 0
    m = grp == 8; dy = 175 * (1 - sstep((t - (DAWN0 + 0.4)) / 4.4))                                                 # the sun climbs
    a[m, 1] += dy; a[m, 3] += dy; a[m, 4] *= (t > DAWN0 + 0.4); tb[m] = 0
    ray = m & (SUB > 0); p = np.clip((t - (mo.RAYS + 0.07 * SUB[ray])) / 0.3, 0, 1)                                  # then its rays, one by one
    a[ray, 2] = a[ray, 0] + (a[ray, 2] - a[ray, 0]) * p; a[ray, 3] = a[ray, 1] + (a[ray, 3] - a[ray, 1]) * p; a[ray, 4] *= (p > 0.05)
    f = sstep((t - (DAWN0 + 0.4 + (_ym - 300) / 1300 * 2.6)) / 0.9) * undo
    if dawn > 0:
        c = a[:, 6:9]; blue = c[:, 2] > c[:, 0] + 0.04
        c2 = np.where((a[:, 18] > 0)[:, None], np.where(blue[:, None], c * np.array([1.22, 0.93, 0.96]) + np.array([0.04, 0.0, 0.0]), c * np.array([1.0, 0.86, 0.80])),
                      c * np.array([1.08, 0.97, 0.92]))
        f = np.where((grp == 7) | (grp == 8) | (grp == 5) | (grp == 6), 0, f)
        a[:, 6:9] = np.clip(c + (c2 - c) * f[:, None], 0, 1)
    ok = a[:, 4] > 0
    a, tb, tu, v0, pdx, pdy = a[ok], tb[ok], tu[ok], V0[ok], pdx[ok], pdy[ok]
    # ---- river + cat's tail, generated per frame
    d, nr = _dynamic(t)
    kx, ky, ks = mo.nose_knot(t, *NOSE); hx, hy = mo.head(t)
    b = d.arr(); bm_y = (b[:, 1] + b[:, 3]) / 2
    if dawn > 0:
        fb = (sstep((t - (DAWN0 + 0.4 + (bm_y - 300) / 1300 * 2.6)) / 0.9) * undo)[:, None]
        b[:, 6:9] = np.clip(b[:, 6:9] * (1 + fb * (np.array([1.04, 0.86, 0.84]) - 1)), 0, 1)
    assert nr == len(DYN[0]), 'the river changed its stitch count'
    tbd, tud, pxd, pyd, v0d = (np.concatenate(q) for q in zip(DYN, _tail_times(b[nr:])))
    a = np.concatenate([a, b]); tb = np.concatenate([tb, tbd]); tu = np.concatenate([tu, tud])
    pdx = np.concatenate([pdx, pxd]); pdy = np.concatenate([pdy, pyd]); v0 = np.concatenate([v0, v0d])
    # ---- opening / unravel
    sh = s_head(t)
    y_ = S()
    if t < 2.2 or t > PULL - 0.1:
        if t < 2.2: yarns(y_, t)
        else: pulled(y_, t, LANES)
        a = transit(a, tb, tu, t, v0, pdx, pdy)
    if ks > 0:                                             # the snow knot on the cat's nose
        k_ = S(); k_.knot(kx + hx * (t > mo.LAND), ky + hy, 13.0 * ks ** 0.5 + 1e-3, 10.0, C(252, 252, 248), lay=62, cv=0, zj=0)
        a = np.concatenate([a, k_.arr()])
    cr = cranes(t)
    if cr is not None:
        a = np.concatenate([a, transit(*cr[:3], t, *cr[3:])]); crane_thread(y_, t)
    # ---- gold thread + needle (overlay)
    o = S()
    live = t < T_EX or t >= PULL                          # the needle is in the picture (sewing, or being drawn back)
    if sh > 0:
        i1 = int(np.searchsorted(GA, sh))
        if i1 >= 2:
            X, Y, F, A_ = GX[:i1], GY[:i1], GF[:i1], GA[:i1]
            near_ = np.exp(-(sh - A_[:-1]) / 260.0) * (1.0 if live else 0.0)
            vis = (F[:-1] > 0.5) & (F[1:] > 0.5)
            o.add(X[:-1], Y[:-1], X[1:], Y[1:], (5.0 + 0.9 * near_) * vis, 0.0, C(232, 150, 30), type=1, emis=0.20 + 2.0 * near_, gloss=2.2,
                  lay=np.where(F[:-1] > 1.5, 250, 13.2), cv=0, zj=0)
            o.ch[-1][:, 12] = 0.37; o.ch[-1][:, 13] = A_[:-1]
        if sh < SEND - 2 and live:
            ex, ey = gpos(sh); fx, fy = gpos(min(sh + 30, SEND)); dn = np.hypot(fx - ex, fy - ey) + 1e-6
            fc = float(np.interp(sh, GA, GF)); fr = fc > 1.5
            o.add(ex - (fx - ex) / dn * 8, ey - (fy - ey) / dn * 8, ex + (fx - ex) / dn * NEEDLE_L, ey + (fy - ey) / dn * NEEDLE_L, 14.0 if fc > 0.5 else 0.0, 2.5,
                  C(214, 220, 232), type=3, gloss=4, tw=0, lay=300 if fr else 13.25, cv=0, zj=0, emis=mo.needle_glow(t))
    over = np.concatenate([o.arr(), y_.arr()])[:, :16]
    over = over[over[:, 4] > 0]
    # ---- light (night returns as the picture comes undone, so the last frame is exactly the first)
    dl = dawn
    P = core.light_params(lcol=tuple(np.array([1.0, 0.93, 0.83]) * (1 - dl) + np.array([1.10, 0.88, 0.78]) * dl),
                          amb=tuple(np.array([0.030, 0.040, 0.070]) * (1 - dl) + np.array([0.13, 0.080, 0.095]) * dl),
                          fill=tuple(np.array([0.030, 0.036, 0.055]) * (1 - dl) + np.array([0.09, 0.055, 0.065]) * dl),
                          local=5.0 - 2.2 * dl)
    nst = int(((a[:, 4] >= 1.0) | (a[:, 11] != 1)).sum())    # stitches on the cloth (stray fibres and loose threads are not stitches)
    return np.ascontiguousarray(a[:, :16]), np.ascontiguousarray(over), P, nst

def frame(t, view=None, ss=2, timing=None):
    t0 = time.time()
    if t > END - 0.034: t = 0.0          # the last frame is the first: the loop closes exactly
    if view is None: view = mo.camera(t)
    main, over, P, nst = assemble_rows(t)
    buf = core.cloth(view, ss).copy()
    core.raster(buf, main, view, ss)
    if len(over):
        # lay the overlay threads on whatever surface is under them
        s = ss * view[2]
        for k in (0, 2):
            px = np.clip(((over[:, k] - view[0]) * s).astype(int), 0, buf.shape[1] - 1); py = np.clip(((over[:, k + 1] - view[1]) * s).astype(int), 0, buf.shape[0] - 1)
            h = buf[py, px, 0]
            for dxp, dyp in ((3, 0), (-3, 0), (0, 3), (0, -3)):
                h = np.maximum(h, buf[np.clip(py + int(dyp * s / 2), 0, buf.shape[0] - 1), np.clip(px + int(dxp * s / 2), 0, buf.shape[1] - 1), 0])
            if k == 0: h0 = h
            else: h = np.maximum(h, h0)
        # smooth along each chain (rows are stored chain by chain)
        ker = np.ones(9) / 9; hs = np.convolve(np.pad(h, 4, mode='edge'), ker, mode='valid')
        over[:, 5] = np.maximum(hs, h - 0.6) + over[:, 5]
        core.raster(buf, over, view, ss)
    t1 = time.time()
    img, em = core.shade(buf, view, ss, P); t2 = time.time()
    out = core.post(img, em, view[2]); t3 = time.time()
    if timing is not None: timing.update(build=t1 - t0, shade=t2 - t1, post=t3 - t2, n=nst, view=view)
    return out

MACRO = (150.0, 850.0, 3.6)
STILLS = {'s1-burst': (1.1, None), 's2-village': (10.0, None), 's3-macro': (10.0, MACRO), 's4-sunrise': (25.0, None), 's5-unravel': (31.0, None),
          'opening-0.0': (0.0, None), 'opening-0.7': (0.7, None), 'opening-1.5': (1.5, None)}

if __name__ == '__main__':
    outdir = sys.argv[1]; names = sys.argv[2:] or list(STILLS)
    for nm in names:
        if nm in STILLS: t, v = STILLS[nm]
        else: t, v = float(nm), None; nm = 't%05.2f' % t
        T = {}; t0 = time.time()
        img = frame(t, v, timing=T)
        Image.fromarray(img).save(os.path.join(outdir, nm + '.png'))
        print(nm, 't=%.2f' % t, 'total %.2fs' % (time.time() - t0), {k: round(v_, 2) for k, v_ in T.items()}, flush=True)
