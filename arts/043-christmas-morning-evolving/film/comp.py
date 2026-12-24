# comp.py: put the realistic picture together from its light layers, and develop it (numpy only, no blender)
#   comp.py out.png master.npz [part.npz@x0:x1:y0:y1 ...] [sun=1.0 fire=1.0 bulbs=1.0 sky=1.0]
# master.npz: the four light layers of the whole frame (layers.py). part.npz: the same four layers of a small cropped
# render (a moved head, a tail, the flames), given with the crop it was rendered with (fractions, y from the top);
# it is laid over the master with a feathered edge, layer by layer, so it can be lit by the same gains.
import sys, os, numpy as np
from PIL import Image
HERE = os.path.dirname(os.path.abspath(__file__))
LG = ("sun", "fire", "bulbs", "sky")
_L = np.load(os.path.join(HERE, "filmic.npz"))
LUT, LO, HI = _L["lut"], float(_L["lo"]), float(_L["hi"])
EXPOSURE = 0.05                                              # stops, as in blend.py
BLACK, CONTRAST, SAT = 0.022, 0.27, 1.08                     # the grade: deeper blacks, a firmer curve, richer colour


def load(path):
    z = np.load(path)
    return {g: z[g].astype(np.float32) for g in LG}


def filmic(lin):
    """scene-linear -> display, through blender's Filmic (High Contrast) table, trilinear"""
    n = LUT.shape[0]
    x = (np.log2(np.clip(lin * 2.0 ** EXPOSURE, 2.0 ** LO, 2.0 ** HI)) - LO) / (HI - LO) * (n - 1)
    i = np.clip(np.floor(x).astype(np.int32), 0, n - 2)
    f = x - i
    out = np.zeros(lin.shape, np.float32)
    for dr in (0, 1):
        for dg in (0, 1):
            for db in (0, 1):
                w = (f[..., 0] if dr else 1 - f[..., 0]) * (f[..., 1] if dg else 1 - f[..., 1]) * (f[..., 2] if db else 1 - f[..., 2])
                out += w[..., None] * LUT[i[..., 0] + dr, i[..., 1] + dg, i[..., 2] + db]
    return out


def grade(d):
    d = np.clip((d - BLACK) / (1 - BLACK), 0, 1)
    d = d + CONTRAST * (d * d * (3 - 2 * d) - d)
    y = (d * np.array([0.2126, 0.7152, 0.0722], np.float32)).sum(-1, keepdims=True)
    return np.clip(y + (d - y) * SAT, 0, 1)


def feather(h, w, m):
    """1 inside, falling to 0 at the border over m pixels"""
    ky = np.clip(np.minimum(np.arange(h) + 0.5, h - np.arange(h) - 0.5) / m, 0, 1)
    kx = np.clip(np.minimum(np.arange(w) + 0.5, w - np.arange(w) - 0.5) / m, 0, 1)
    k = np.minimum(ky[:, None], kx[None, :])
    return (k * k * (3 - 2 * k))[..., None].astype(np.float32)


def box(crop, H, W):
    """blender's border for crop=x0:x1:y0:y1 -> pixel rows (from the bottom) and columns; blender rounds down"""
    x0, x1, y0, y1 = crop
    return int((1 - y1) * H + 1e-4), int((1 - y0) * H + 1e-4), int(x0 * W + 1e-4), int(x1 * W + 1e-4)


def overlay(master, part, crop, margin=None):
    """lay a cropped render over the master, every layer, with a feathered edge"""
    H, W = master[LG[0]].shape[:2]
    b0, b1, c0, c1 = box(crop, H, W)                         # rows counted from the bottom
    h, w = part[LG[0]].shape[:2]
    r0 = H - b1
    k = feather(h, w, margin or max(6, min(h, w) // 10))
    out = {}
    for g in LG:
        m = master[g].copy()
        m[r0:r0 + h, c0:c0 + w] = m[r0:r0 + h, c0:c0 + w] * (1 - k) + part[g] * k
        out[g] = m
    return out


def develop(layers, gains=None):
    gains = gains or {}
    return grade(filmic(sum(layers[g] * gains.get(g, 1.0) for g in LG)))


def save(d, path):
    Image.fromarray((d * 255 + 0.5).astype(np.uint8)).save(path)


if __name__ == "__main__":
    out, master = sys.argv[1], load(sys.argv[2])
    gains = {}
    for a in sys.argv[3:]:
        if "@" in a:
            p, c = a.split("@")
            master = overlay(master, load(p), [float(v) for v in c.split(":")])
        else:
            k, v = a.split("=")
            if k in LG:
                gains[k] = float(v)
            else:
                globals()[k.upper()] = float(v)
    save(develop(master, gains), out)
