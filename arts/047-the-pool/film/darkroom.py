"""darkroom: the plain tools comp.py is written with. Reads Blender's EXR, resizes, blurs, bends the picture
like a small cheap lens."""
import math, struct
import numpy as np
from PIL import Image

W, H = 1080, 1200

def read_exr(path):
    """An uncompressed multilayer EXR as {channel name: float array}. Just enough of the format for our own files."""
    b = open(path, "rb").read()
    assert struct.unpack("<I", b[:4])[0] == 20000630
    multi = bool(struct.unpack("<I", b[4:8])[0] & 0x1000)
    p = 8; parts = []
    while True:                                              # one header per part (Blender writes one part per pass)
        chans = []; win = None
        while b[p] != 0:
            e = b.index(0, p); name = b[p:e].decode(); p = e + 1
            p = b.index(0, p) + 1
            size = struct.unpack("<i", b[p:p + 4])[0]; p += 4
            data = b[p:p + size]; p += size
            if name == "channels":
                q = 0
                while data[q] != 0:
                    e = data.index(0, q); chans.append((data[q:e].decode(), struct.unpack("<i", data[e + 1:e + 5])[0])); q = e + 17
            elif name == "dataWindow": win = struct.unpack("<4i", data)
            elif name == "compression": assert data[0] == 0, "write the EXR uncompressed"
        p += 1
        parts.append((chans, win))
        if not multi or b[p] == 0: break
    p += 1 if multi else 0
    out = {}
    for chans, win in parts:
        w, h = win[2] - win[0] + 1, win[3] - win[1] + 1
        offs = np.frombuffer(b, "<u8", h, p); p += 8 * h
        for cn, _ in chans: out[cn] = np.empty((h, w), np.float32)
        for y in range(h):
            q = int(offs[y]) + (12 if multi else 8)
            for cn, t in chans:
                out[cn][y] = np.frombuffer(b, "<f2" if t == 1 else "<f4", w, q); q += (2 if t == 1 else 4) * w
    return out

def load(path):
    c = read_exr(path)
    get = lambda suffix: next(v for k, v in c.items() if k.endswith(suffix))
    rgb = np.stack([get("Combined.R"), get("Combined.G"), get("Combined.B")], -1)
    return np.nan_to_num(rgb, posinf=50.0), np.minimum(get(".Z"), 500.0)

def resize(a, w, h, how=Image.LANCZOS):
    if a.shape[1] == w and a.shape[0] == h: return a
    if a.ndim == 2: return np.asarray(Image.fromarray(a.astype(np.float32), "F").resize((w, h), how))
    return np.stack([resize(a[..., i], w, h, how) for i in range(a.shape[2])], -1)

def _box(a, r, axis):
    if r < 1: return a
    pad = [(0, 0)] * a.ndim; pad[axis] = (r + 1, r)
    c = np.cumsum(np.pad(a, pad, mode="edge"), axis=axis, dtype=np.float64)
    n = a.shape[axis]
    return ((np.take(c, np.arange(2 * r + 1, 2 * r + 1 + n), axis=axis) - np.take(c, np.arange(0, n), axis=axis)) / (2 * r + 1)).astype(np.float32)

def blur(a, sigma):
    """Gaussian blur of a float image (three box blurs), done small when the blur is big."""
    k = max(1, int(sigma / 4))
    h, w = a.shape[:2]
    s = resize(a, max(2, w // k), max(2, h // k), Image.BOX) if k > 1 else a
    sg = sigma / k
    if sg < 1.2:                                             # a small blur: a true 5-tap kernel
        g = np.exp(-0.5 * (np.arange(-3, 4) / sg) ** 2); g /= g.sum()
        for ax in (0, 1):
            pad = [(0, 0)] * s.ndim; pad[ax] = (3, 3)
            p = np.pad(s, pad, mode="edge"); n = s.shape[ax]
            s = sum(g[i] * np.take(p, np.arange(i, i + n), axis=ax) for i in range(7)).astype(np.float32)
    else:
        r = max(1, int(round((math.sqrt(12 * sg * sg / 3 + 1) - 1) / 2)))
        for _ in range(3):
            s = _box(_box(s, r, 0), r, 1)
    return resize(s, w, h, Image.BILINEAR) if k > 1 else s

def lens(a, k1=-0.035, ca=0.0011):
    """A little barrel distortion, the colours not quite on top of each other, soft corners."""
    h, w = a.shape[:2]
    y, x = np.mgrid[0:h, 0:w].astype(np.float32)
    u, v = (x - w / 2) / (w / 2), (y - h / 2) / (w / 2)
    r2 = u * u + v * v
    out = np.empty_like(a)
    for i, sc in enumerate((1 + ca, 1.0, 1 - ca)):
        f = (1 + k1 * r2) * sc / (1 + k1 * 0.6)
        sx, sy = np.clip(u * f * w / 2 + w / 2, 0, w - 1.001), np.clip(v * f * w / 2 + h / 2, 0, h - 1.001)
        x0, y0 = sx.astype(int), sy.astype(int); fx, fy = sx - x0, sy - y0
        c = a[..., i]
        out[..., i] = (c[y0, x0] * (1 - fx) + c[y0, x0 + 1] * fx) * (1 - fy) + (c[y0 + 1, x0] * (1 - fx) + c[y0 + 1, x0 + 1] * fx) * fy
    soft = blur(out, 1.6); m = np.clip((r2 - 0.55) / 1.1, 0, 1)[..., None] * 0.7
    out = out * (1 - m) + soft * m
    return out * (1 - 0.26 * np.clip(r2 / 2.2, 0, 1) ** 1.2)[..., None]            # vignette

