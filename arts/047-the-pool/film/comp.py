"""the camera: turns the render (a linear picture from
Blender) into a photograph from a cheap digital camera
of the early 2000s.
    comp.py IN.exr OUT.png T [--meter]"""
import io, math, sys
import numpy as np
from PIL import Image
import pool as P
from darkroom import W, H, load, resize, blur, lens

# white balance: most of the green of the water taken out
WB = np.array((1.10, 0.975, 1.035), np.float32)
LUMA = np.array((0.25, 0.6, 0.15), np.float32)
FRINGE = np.array((0.75, 0.45, 1.0), np.float32)

def shoulder(x):
    """The camera's tone curve: straight in the middle,
    a short knee, then clipped. Lights burn out."""
    x = np.maximum(x, 0)
    knee = 1 - np.exp(-(x - 0.6) / 0.4 * 1.15)
    y = np.where(x < 0.6, x, 0.6 + 0.4 * knee / 0.982)
    return np.clip(y, 0, 1)

def photograph(rgb, z, t, seed=None, meter=False):
    """One frame, as the camera would have saved it."""
    if seed is None:
        seed = int(t * 1000) + 17
    rng = np.random.default_rng(seed)
    a = rgb * 0.58 * P.gain(t)     # the slow auto exposure
    if meter:
        print("meter t=%.2f mean %.3f"
              % (t, (a @ LUMA).mean()))
    a = resize(a, W, H)
    z = resize(z, W, H, Image.BILINEAR)
    # haze: a thin veil the colour of the light around it
    air = blur(np.minimum(a, 2.0), 90)
    f = (1 - np.exp(-z / 600.0))[..., None] * 0.9
    veil = air * 0.55 + air.mean((0, 1)) * 0.45
    a = a * (1 - f) + veil * 1.25 * f
    # glare: bright things bleed, with a purple fringe
    hot = np.clip(a - 0.9, 0, 12.0)
    a = (a + 0.10 * blur(hot, 5) + 0.05 * blur(hot, 22)
         + 0.03 * blur(hot, 70) + 0.05 * blur(hot, 3) * FRINGE
         + 0.008 * blur(np.minimum(a, 3.0), 150))
    a = lens(a) * WB               # soft corners, barrel
    lum = (a @ LUMA)[..., None]
    a = shoulder(lum + (a - lum) * 1.04)
    # the sensor: shot noise, and blotchy colour noise
    k = 0.6 + 0.5 * P.gain(t)
    grey = rng.normal(0, 1, (H, W, 1)).astype(np.float32)
    blot = rng.normal(0, 1, (H, W, 3)).astype(np.float32)
    blot = blur(blot, 1.3) * 2.2
    root = np.sqrt(np.clip(a, 0, 1))
    a = (a + k * (0.0025 + 0.034 * root) * grey * 0.55
         + k * (0.0012 + 0.014 * root) * blot)
    a = np.clip(a, 0, 1) ** (1 / 2.2)
    a = a + 0.55 * (a - blur(a, 1.4))   # sharpened in camera
    a = np.clip(a * 1.02 - 0.012, 0, 1)
    a = a * 255 + rng.uniform(0, 1, a.shape)
    im = Image.fromarray(a.clip(0, 255).astype(np.uint8))
    buf = io.BytesIO()             # the card was small
    im.save(buf, "JPEG", quality=86, subsampling=2)
    buf.seek(0)
    return Image.open(buf).convert("RGB")

if __name__ == "__main__":
    src, out, t = sys.argv[1], sys.argv[2], float(sys.argv[3])
    rgb, z = load(src)
    pic = photograph(rgb, z, t, meter="--meter" in sys.argv)
    pic.save(out)
