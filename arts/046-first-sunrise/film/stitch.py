"""Stitch store + real stitch types: satin / long-and-short fills, fishbone, stem, running, french knots."""
import numpy as np

rng = np.random.default_rng(47)
WS = 1.18     # global floss weight
FIELDS = ['x0', 'y0', 'x1', 'y1', 'w', 'z', 'r', 'g', 'b', 'emis', 'gloss', 'type', 'seed', 'u0', 'tw', 'pad',
          'grp', 'sub', 'snow', 'ton']

def C(r, g, b): return np.array([r, g, b], float) / 255.0
def mix(a, b, t):
    t = np.asarray(t, float)
    return np.asarray(a) * (1 - t[..., None]) + np.asarray(b) * t[..., None]

class S:
    def __init__(self): self.ch = []
    def add(self, x0, y0, x1, y1, w, z, col, emis=0, gloss=1.0, type=0, tw=None, grp=0, sub=0, snow=0, ton=0, cv=0.08, zj=0.12, lay=1):
        x0 = np.atleast_1d(np.asarray(x0, float)); n = len(x0)
        if n == 0: return
        a = np.zeros((n, len(FIELDS)), np.float32)
        col = np.broadcast_to(np.asarray(col, float), (n, 3)).copy()
        col *= (1 + rng.normal(0, cv, (n, 1))) * (1 + rng.normal(0, cv * 0.15, (n, 3)))
        a[:, 0] = x0; a[:, 1] = y0; a[:, 2] = x1; a[:, 3] = y1; a[:, 4] = w
        if type == 0: a[:, 4] *= np.where(a[:, 4] >= 2.6, WS, 1.0)
        a[:, 5] = np.asarray(z, float) + rng.normal(0, zj, n)
        a[:, 6:9] = np.clip(col, 0.004, 1)
        a[:, 9] = emis; a[:, 10] = gloss; a[:, 11] = type; a[:, 12] = rng.random(n); a[:, 13] = rng.random(n) * 20
        a[:, 14] = (1.0 if tw is None else tw); a[:, 15] = lay; a[:, 16] = grp; a[:, 17] = sub; a[:, 18] = snow; a[:, 19] = ton
        self.ch.append(a)
    def knot(self, x, y, d, z, col, **kw):
        x = np.atleast_1d(np.asarray(x, float))
        kw.setdefault('zj', 0.1)
        self.add(x, y, x + 1, y, d, z, col, type=2, **kw)
    def arr(self):
        return np.concatenate(self.ch, 0) if self.ch else np.zeros((0, len(FIELDS)), np.float32)

def inpoly(x, y, poly):
    poly = np.asarray(poly, float); ins = np.zeros(np.shape(x), bool)
    xj, yj = poly[-1]
    for xi, yi in poly:
        c = ((yi > y) != (yj > y)) & (x < (xj - xi) * (y - yi) / (yj - yi + 1e-12) + xi)
        ins ^= c; xj, yj = xi, yi
    return ins

def hashf(a, k=1.0):
    return np.modf(np.abs(np.sin(np.asarray(a, float) * 12.9898 * k + 4.1) * 43758.5453))[0]
def vn(x, seed=0.0):
    x = np.asarray(x, float); i = np.floor(x); f = x - i; f = f * f * (3 - 2 * f)
    return hashf(i + seed * 57.3) * (1 - f) + hashf(i + 1 + seed * 57.3) * f

def fill(S_, M, ar, br, pitch, L, w, z, col, mask=None, step=1.5, over=0.9, minlen=2.5, stag=3, thin=False, lj=0.2, ej=0.5, under=True, **kw):
    """Rows of stitches at constant a, running along b in the mapping M(a,b)->(x,y). Runs longer than L
    are split with staggered junctions (long-and-short); short runs become single satin stitches."""
    na = max(1, int(round((ar[1] - ar[0]) / pitch)))
    a = ar[0] + (np.arange(na) + 0.5) * (ar[1] - ar[0]) / na + rng.normal(0, 0.10 * pitch, na)
    nb = max(2, int((br[1] - br[0]) / step) + 1)
    b = np.linspace(br[0], br[1], nb); step = (br[1] - br[0]) / (nb - 1)
    A, B = np.meshgrid(a, b, indexing='ij')
    X, Y = M(A, B)
    ins = np.ones(A.shape, bool) if mask is None else mask(X, Y, A, B)
    d = np.diff(np.pad(ins, ((0, 0), (1, 1))).astype(np.int8), axis=1)
    ks, s0 = np.nonzero(d == 1); ke, e0 = np.nonzero(d == -1)
    K = []; BS = []; BE = []
    for k, i0, i1 in zip(ks, s0, e0):
        bs = b[i0] - 0.5 * step; be = b[i1 - 1] + 0.5 * step; ln = be - bs
        if ln < minlen: continue
        if L is None or ln <= L * 1.45:
            K.append(k); BS.append(bs); BE.append(be)
        else:
            off = ((k % stag) / stag + rng.uniform(-.13, .13)) * L
            j = np.arange(bs + 0.45 * L + (off % L), be - 0.45 * L, L)
            j = j + rng.uniform(-lj, lj, len(j)) * L
            e = np.concatenate([[bs], j, [be]])
            for q in range(len(e) - 1):
                K.append(k); BS.append(e[q]); BE.append(e[q + 1])
    if not K: return
    K = np.array(K); BS = np.array(BS); BE = np.array(BE); ak = a[K]; bm = (BS + BE) / 2
    xm, ym = M(ak, bm)
    if thin:
        x2, y2 = M(ak + pitch, bm); sp = np.hypot(x2 - xm, y2 - ym)
        m = 2 ** np.clip(np.round(np.log2(pitch * 0.8 / np.maximum(sp, 1e-3))), 0, 7)
        keep = (K % m.astype(int)) == 0
        K, BS, BE, ak, bm, xm, ym = K[keep], BS[keep], BE[keep], ak[keep], bm[keep], xm[keep], ym[keep]
    n = len(K)
    aj = 0.2 * pitch
    x0, y0 = M(ak + rng.normal(0, aj, n), BS - over); x1, y1 = M(ak + rng.normal(0, aj, n), BE + over)
    x0 = x0 + rng.normal(0, ej, n); y0 = y0 + rng.normal(0, ej, n); x1 = x1 + rng.normal(0, ej, n); y1 = y1 + rng.normal(0, ej, n)
    c = col(xm, ym, ak, bm) if callable(col) else col
    zz = z(xm, ym, ak, bm) if callable(z) else z
    ww = w(xm, ym, ak, bm) if callable(w) else w
    if under and kw.get('lay', 1) >= 1:
        # padding stitches of the same thread underneath, offset so they show through the gaps
        xa, ya = M(ak + 0.5 * pitch, BS + 0.5 * (BE - BS)); xb, yb = M(ak + 0.5 * pitch, BE + 0.45 * (BE - BS))
        kw2 = dict(kw); kw2['lay'] = kw['lay'] - 0.004; kw2['emis'] = kw.get('emis', 0) * 0.8
        S_.add(xa, ya, xb, yb, ww, np.asarray(zz) - 0.55, np.asarray(c) * 0.80, **kw2)
    S_.add(x0, y0, x1, y1, ww, zz, c, **kw)

def rotM(cx, cy, ang):
    ca, sa = np.cos(ang), np.sin(ang)
    return lambda a, b: (cx - a * sa + b * ca, cy + a * ca + b * sa)

def satin(S_, poly, ang, w, z, col, L=None, pitch=None, mask=None, **kw):
    """Parallel stitches at angle `ang` clipped to a polygon."""
    poly = np.asarray(poly, float); cx, cy = poly.mean(0)
    ca, sa = np.cos(ang), np.sin(ang)
    pa = -(poly[:, 0] - cx) * sa + (poly[:, 1] - cy) * ca; pb = (poly[:, 0] - cx) * ca + (poly[:, 1] - cy) * sa
    mk = (lambda X, Y, A, B: inpoly(X, Y, poly)) if mask is None else (lambda X, Y, A, B: inpoly(X, Y, poly) & mask(X, Y))
    fill(S_, rotM(cx, cy, ang), (pa.min(), pa.max()), (pb.min(), pb.max()), pitch or w * 0.86, L, w, z, col, mask=mk, **kw)

def chaikin(pts, n=3, closed=False):
    p = np.asarray(pts, float)
    for _ in range(n):
        if closed: q = np.roll(p, -1, 0)
        else: q = p[1:]; p0 = p[:-1]
        a = p if closed else p0
        r = np.empty((2 * len(a), 2)); r[0::2] = 0.75 * a + 0.25 * q; r[1::2] = 0.25 * a + 0.75 * q
        p = r if closed else np.concatenate([p[:1], r, p[-1:]])
    return p

class Curve:
    def __init__(self, pts, smooth=3):
        p = chaikin(pts, smooth) if smooth else np.asarray(pts, float)
        self.x = p[:, 0]; self.y = p[:, 1]
        self.s = np.concatenate([[0], np.cumsum(np.hypot(np.diff(self.x), np.diff(self.y)))]); self.len = self.s[-1]
    def at(self, b): return np.interp(b, self.s, self.x), np.interp(b, self.s, self.y)
    def tan(self, b, h=1.5):
        xa, ya = self.at(np.asarray(b) - h); xb, yb = self.at(np.asarray(b) + h)
        d = np.hypot(xb - xa, yb - ya) + 1e-9
        return (xb - xa) / d, (yb - ya) / d
    def M(self):
        def f(a, b):
            x, y = self.at(b); tx, ty = self.tan(b)
            return x - a * ty, y + a * tx
        return f
    def Mx(self):   # stitches across the band
        def f(a, b):
            x, y = self.at(a); tx, ty = self.tan(a)
            return x - b * ty, y + b * tx
        return f

def band(S_, crv, width, w, z, col, along=True, L=14, pitch=None, off=0.0, b0=0, b1=None, **kw):
    """A strip following a curve; stitches along it (long-and-short) or across it (satin)."""
    if not isinstance(crv, Curve): crv = Curve(crv)
    b1 = crv.len if b1 is None else b1
    wf = width if callable(width) else (lambda b: width + 0 * b)
    wmax = float(np.max(wf(np.linspace(b0, b1, 64))))
    if along:
        fill(S_, crv.M(), (off - wmax / 2, off + wmax / 2), (b0, b1), pitch or w * 0.86, L, w, z, col,
             mask=lambda X, Y, A, B: np.abs(A - off) <= wf(B) / 2, **kw)
    else:
        fill(S_, crv.Mx(), (b0, b1), (off - wmax / 2, off + wmax / 2), pitch or w * 0.86, L, w, z, col,
             mask=lambda X, Y, A, B: np.abs(B - off) <= wf(A) / 2, **kw)

def stem(S_, crv, w, z, col, L=8.0, b0=0, b1=None, **kw):
    """Stem/outline stitch: overlapping, slightly slanted stitches forming a rope line."""
    if not isinstance(crv, Curve): crv = Curve(crv, 2)
    b1 = crv.len if b1 is None else b1
    n = max(1, int((b1 - b0) / (0.55 * L)))
    bs = b0 + np.arange(n) * (b1 - b0 - L * 0.45) / max(n, 1); be = np.minimum(bs + L, b1)
    x0, y0 = crv.at(bs); x1, y1 = crv.at(be); tx, ty = crv.tan((bs + be) / 2)
    o = 0.22 * w
    S_.add(x0 - o * -ty, y0 - o * tx, x1 + o * -ty, y1 + o * tx, w, z, col, **kw)

def running(S_, crv, dash, gap, w, z, col, **kw):
    if not isinstance(crv, Curve): crv = Curve(crv, 2)
    n = int(crv.len / (dash + gap))
    if n < 1: return
    bs = (np.arange(n) + rng.uniform(0, .3, n)) * (dash + gap); be = bs + dash * rng.uniform(0.85, 1.15, n)
    x0, y0 = crv.at(bs); x1, y1 = crv.at(be)
    S_.add(x0, y0, x1, y1, w, z, col, **kw)

def fishbone(S_, p0, ang, Lb, Wb, w, z, col, curve=0.0, lean=0.75, pitch=None, shape=None, **kw):
    """Fishbone stitch: slanted stitches from both edges meeting on a spine (leaves, pine boughs)."""
    n = max(3, int(Lb / (pitch or w * 0.62)))
    t = (np.arange(n) + 0.5) / n; th = ang + curve * t
    dx, dy = np.cos(th), np.sin(th)
    px = p0[0] + np.cumsum(dx) * Lb / n; py = p0[1] + np.cumsum(dy) * Lb / n
    sh = (np.sin(np.pi * t ** 0.7) ** 0.7) if shape is None else shape(t)
    side = np.where(np.arange(n) % 2 == 0, 1.0, -1.0)
    wb = Wb * sh * rng.uniform(0.85, 1.12, n)
    ox = px - dx * lean * wb - side * dy * wb; oy = py - dy * lean * wb + side * dx * wb
    sx = px + side * dy * 0.8 + dx * 1.5; sy = py - side * dx * 0.8 + dy * 1.5
    c = col(ox, oy, t, side) if callable(col) else col
    zz = z(ox, oy, t, side) if callable(z) else z
    S_.add(ox, oy, sx, sy, w, zz, c, **kw)

def lump(S_, cx, cy, rx, ry, z, col, w=3.2, L=13, root=(0.0, 1.7), fan=None, bulge=1.6, rough=0.12, **kw):
    """Padded mound: long-and-short stitches fanning from a root point, clipped to a wobbly ellipse."""
    Rx, Ry = cx + root[0] * rx, cy + root[1] * ry
    if fan is None:
        ha = np.degrees(np.arctan2(1.12 * rx, abs(root[1]) * ry)); fan = (-90 - ha, -90 + ha)
    Rref = 0.9 * (rx + ry); t0, t1 = np.radians(fan[0]), np.radians(fan[1])
    sd = rng.random() * 100
    def M(a, b):
        th = t0 + a / Rref
        return Rx + b * np.cos(th), Ry + b * np.sin(th)
    def mk(X, Y, A, B):
        e = ((X - cx) / rx) ** 2 + ((Y - cy) / ry) ** 2
        ang = np.arctan2(Y - cy, X - cx)
        return e < (1 + rough * (vn(ang * 2.6, sd) - 0.5) * 2) ** 2
    zf = (lambda X, Y, A, B: z + bulge * np.clip(1 - ((X - cx) / rx) ** 2 - ((Y - cy) / ry) ** 2, 0, 1)) if bulge else z
    Rref = np.hypot(rx, ry * (1 + abs(root[1])))
    fill(S_, M, (0, (t1 - t0) * Rref), (1.5, 3.2 * max(rx, ry)), w * 0.85, L, w, zf, col, mask=mk, thin=True, **kw)
