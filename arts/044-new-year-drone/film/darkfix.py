"""darkfix.py SRC DST: the dark frames (before the light snaps on, after it blinks off) still showed render speckle that
changed from frame to frame on a propeller blade. For each of them the two frames before and after are shifted onto it
(the hand moves the camera a few pixels a frame), the median of the five is taken, and it replaces the frame only where
the frame differs from it. Run once after render_all.sh; SRC holds the untouched renders of frames 1-13 and 962-990."""
import sys, os, numpy as np
from PIL import Image
from scipy import ndimage as ndi
import show
SRC, DST = sys.argv[1], sys.argv[2]
FPS, FADE = 30, 0.30
R = lambda f: np.asarray(Image.open(os.path.join(SRC, "f_%05d.jpg" % f)).convert("RGB"), dtype=np.float32)


def save(f, a):
    tmp = os.path.join(DST, "f_%05d.tmp.jpg" % f)
    Image.fromarray((a + 0.5).clip(0, 255).astype(np.uint8)).save(tmp, quality=95, subsampling=0)
    os.replace(tmp, os.path.join(DST, "f_%05d.jpg" % f))


def shift_est(a, b):
    """the translation (dy, dx) that lays b on a, to a fraction of a pixel: phase correlation on the hero's area"""
    A = a[400:1424, 28:1052].mean(2); B = b[400:1424, 28:1052].mean(2)
    w = np.outer(np.hanning(1024), np.hanning(1024))
    X = np.fft.fft2((A - A.mean()) * w) * np.conj(np.fft.fft2((B - B.mean()) * w)); X /= np.abs(X) + 1e-3
    r = np.fft.fftshift(np.fft.ifft2(X).real); y, x = np.unravel_index(r.argmax(), r.shape)
    def sub(v):
        d = v[0] - 2 * v[1] + v[2]
        return 0 if d == 0 else 0.5 * (v[0] - v[2]) / d
    return y - 512 + sub(r[y - 1:y + 2, x]), x - 512 + sub(r[y, x - 1:x + 2])


first_old = R(1)
for lo, hi in ((1, 13), (964, 981)):
    F = {f: R(f) for f in range(lo, hi + 1)}
    for f in range(lo, hi + 1):
        nb = [g for g in range(f - 2, f + 3) if lo <= g <= hi]
        while len(nb) < 5:
            nb = sorted(set(nb + [min(nb) - 1 if min(nb) > lo else max(nb) + 1]))
        st = [F[f] if g == f else ndi.shift(F[g], shift_est(F[f], F[g]) + (0,), order=1, mode="nearest") for g in nb]
        med = np.median(np.stack(st), 0)
        d = ndi.gaussian_filter(np.abs(F[f] - med).mean(2), 1.0)
        m = ndi.gaussian_filter(ndi.maximum_filter(np.clip((d - 3.0) / 3.0, 0, 1), 5), 1.5)[..., None]
        save(f, F[f] * (1 - m) + med * m)
        print(f, "changed %.2f%% of the picture" % (100 * m.mean()), flush=True)
# the last frames dissolve into frame 1 (render_all.py, save): carry the new frame 1 into them
first_new = np.asarray(Image.open(os.path.join(DST, "f_00001.jpg")).convert("RGB"), dtype=np.float32)
for f in range(2, 991):
    t = (f - 1) / FPS
    if t > show.DUR - FADE:
        k = float(show.smooth(show.DUR - FADE, show.DUR, t + 1.0 / FPS))
        save(f, R(f) + k * (first_new - first_old))
        print(f, "dissolve k=%.3f" % k)
