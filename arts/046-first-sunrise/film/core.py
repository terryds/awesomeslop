"""ctypes wrapper: cloth, stitch raster, shading, post."""
import ctypes, os, subprocess, time
import numpy as np
from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
_so = os.path.join(HERE, 'libstitch.so')
_c = os.path.join(HERE, 'core.c')
if not os.path.exists(_so) or os.path.getmtime(_so) < os.path.getmtime(_c):
    subprocess.check_call(['gcc', '-O3', '-march=native', '-ffast-math', '-fopenmp', '-shared', '-fPIC', _c, '-o', _so, '-lm'])
lib = ctypes.CDLL(_so)
FP = ctypes.POINTER(ctypes.c_float)
def _p(a): return a.ctypes.data_as(FP)
ci, cf = ctypes.c_int, ctypes.c_float
lib.cloth.argtypes = [FP, ci, ci, cf, cf, cf, FP]
lib.raster.argtypes = [FP, ci, ci, cf, cf, cf, FP, ci]
lib.shade.argtypes = [FP, FP, FP, ci, ci, cf, FP, FP, ci, ci, ci]
lib.emfield.argtypes = [FP, ci, ci, ci, FP]
lib.down.argtypes = [FP, ci, ci, ci, ci, FP]
lib.blur.argtypes = [FP, ci, ci, ci, ci, ci]

W, H = 1080, 1200          # the picture: top part of the 1080x1920 reel (the editor sits below)
NS = 16
CLOTH = np.array([0.060, 0.082, 0.205], np.float32) ** 2.2   # indigo-black linen (linear)
_cloth_cache = {}

def cloth(view, ss):
    key = (tuple(view), ss)
    if key not in _cloth_cache:
        if len(_cloth_cache) > 1: _cloth_cache.clear()
        vx, vy, zoom = view
        buf = np.empty((H * ss, W * ss, 9), np.float32)
        lib.cloth(_p(buf), W * ss, H * ss, vx, vy, ss * zoom, _p(CLOTH))
        _cloth_cache[key] = buf
    return _cloth_cache[key]

def raster(buf, st, view, ss):
    st = np.ascontiguousarray(st, np.float32)
    vx, vy, zoom = view
    lib.raster(_p(buf), buf.shape[1], buf.shape[0], vx, vy, ss * zoom, _p(st), len(st))

def light_params(ldir=(-0.62, -0.50, 0.60), lcol=(1.0, 0.93, 0.83), amb=(0.030, 0.040, 0.070), fill=(0.030, 0.036, 0.055),
                 specK=1.0, shin=9.0, shadowK=0.96, aoK=1.5, emK=0.95, key=1.25, local=5.0):
    l = np.array(ldir, np.float32); l /= np.linalg.norm(l)
    P = np.zeros(20, np.float32)
    P[0:3] = l; P[3:6] = np.array(lcol) * key; P[6:9] = amb; P[9] = specK; P[10] = shin; P[11] = shadowK; P[12] = aoK; P[13] = emK
    P[14:17] = fill; P[17] = local
    return P

LF_DS = 8
def lightfield(buf, s):
    """Warm light thrown by everything that glows: blurred emission at several radii (about 1/r falloff)."""
    Hb, Wb = buf.shape[:2]; lw, lh = Wb // LF_DS, Hb // LF_DS
    e = np.empty((lh, lw, 3), np.float32); lib.emfield(_p(buf), Wb, Hb, LF_DS, _p(e))
    k = s / LF_DS            # texels per scene px
    out = np.zeros_like(e)
    for r, wgt in ((7, 1.0), (18, 1.4), (42, 1.8), (95, 2.0), (190, 1.6)):
        g = e.copy(); lib.blur(_p(g), lw, lh, 3, max(1, int(r * k / 1.7 + .5)), 3); out += wgt * g
    return np.ascontiguousarray(out), lw, lh

def shade(buf, view, ss, P):
    Hb, Wb = buf.shape[:2]
    LF, lw, lh = lightfield(buf, ss * view[2])
    out = np.empty((Hb, Wb, 3), np.float32); em = np.empty((Hb, Wb, 3), np.float32)
    lib.shade(_p(buf), _p(out), _p(em), Wb, Hb, ss * view[2], _p(P), _p(LF), lw, lh, LF_DS)
    img = np.empty((H, W, 3), np.float32); e = np.empty((H, W, 3), np.float32)
    lib.down(_p(out), Wb, Hb, 3, ss, _p(img)); lib.down(_p(em), Wb, Hb, 3, ss, _p(e))
    return img, e

def _up(a, size):
    return np.stack([np.asarray(Image.fromarray(a[..., c], 'F').resize(size, Image.BILINEAR)) for c in range(3)], -1)

_vig = None
def post(img, em, zoom=1.0, expo=1.0, glow=1.0):
    global _vig
    q = np.ascontiguousarray(em.reshape(H // 4, 4, W // 4, 4, 3).mean((1, 3)))
    g1 = q.copy(); lib.blur(_p(g1), W // 4, H // 4, 3, max(1, int(1.0 * zoom + .5)), 3)
    g2 = q.copy(); lib.blur(_p(g2), W // 4, H // 4, 3, max(2, int(3.5 * zoom + .5)), 3)
    g = _up(0.55 * g1 + 0.40 * g2, (W, H)) * glow                 # tight halo only: no veil
    soft = img.copy(); lib.blur(_p(soft), W, H, 3, max(1, int(0.9 * zoom + .5)), 2)   # threads are never razor sharp
    img = 0.88 * img + 0.12 * soft + 0.75 * g
    if _vig is None:
        yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
        r2 = ((xx - W / 2) / (W * 0.75)) ** 2 + ((yy - H / 2) / (H * 0.75)) ** 2
        _vig = (1 - 0.34 * np.clip(r2, 0, 1) ** 1.2)[..., None]
    img = img * _vig * expo
    img = 1 - np.exp(-1.25 * img)                      # soft shoulder
    img = np.clip(img, 0, 1) ** (1 / 2.2)
    img = img * img * (3 - 2 * img) * 0.45 + img * 0.55   # deeper toe, more contrast
    img = img + (np.random.default_rng(1).random((H, W, 1), np.float32) - 0.5) / 255
    return (np.clip(img, 0, 1) * 255 + 0.5).astype(np.uint8)

def render(st, view=(0, 0, 1.0), ss=2, P=None, expo=1.0, glow=1.0, base=None, timing=None):
    t0 = time.time()
    buf = (cloth(view, ss) if base is None else base).copy()
    raster(buf, st, view, ss); t1 = time.time()
    img, em = shade(buf, view, ss, P if P is not None else light_params()); t2 = time.time()
    out = post(img, em, view[2], expo, glow); t3 = time.time()
    if timing is not None: timing.update(raster=t1 - t0, shade=t2 - t1, post=t3 - t2)
    return out
