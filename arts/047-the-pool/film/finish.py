"""finish.py: from the packed frames in final/ to the reel's pictures.
    finish.py reel DIR [i j k ...]   camera pass (comp.py) + code panel (reel.py) for every frame (or the ones
                                     named): DIR/f00000.jpg ... 1080x1920. Two at a time, skips what is there.
    finish.py check DIR              brightness of every reel picture: prints the curve's jumps, bad frames, first/last
    finish.py sheet DIR OUT.jpg      16 frames with their times
    finish.py still DIR T OUT.jpg [pic]   the frame at second T (pic: only the 1080x1200 picture)
"""
import os, sys, time
from multiprocessing import Pool
import numpy as np
from PIL import Image, ImageDraw, ImageFont
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import pool as P, frames as F
FINAL = os.path.join(HERE, "final")

def jpg(d, i): return os.path.join(d, "f%05d.jpg" % i)

def one(job):
    d, i = job
    dst = jpg(d, i)
    if os.path.exists(dst): return i
    import comp, reel
    t = F.when(i)
    rgb, z = F.load(F.name(FINAL, i))
    pic = comp.photograph(rgb, z, t)
    reel.frame(t, pic).save(dst + ".part", "JPEG", quality=96, subsampling=0)
    os.replace(dst + ".part", dst)
    return i

def reel_all(d, frames):
    os.makedirs(d, exist_ok=True)
    todo = [(d, i) for i in frames if not os.path.exists(jpg(d, i))]
    lost = [i for _, i in todo if not F.valid(F.name(FINAL, i))]
    if lost:
        print("MISSING %d rendered frames, first %05d: run full_render.sh" % (len(lost), lost[0]), flush=True); sys.exit(1)
    t0 = time.time()
    with Pool(2) as pool:
        for n, i in enumerate(pool.imap_unordered(one, todo, chunksize=4)):
            if n % 30 == 0: print("reel %d/%d  %.0f s" % (len(frames) - len(todo) + n + 1, len(frames), time.time() - t0), flush=True)
    print("REEL DONE %d frames" % len(frames), flush=True)

def luma(path):
    a = np.asarray(Image.open(path).convert("L").crop((0, 0, 1080, 1200)).resize((108, 120), Image.BOX), np.float32)
    return a.mean()

def check(d):
    """The picture's brightness, frame by frame. A frame much darker or brighter than both its neighbours is damaged
    or flickers; the steps of the light rows are listed so they can be held against the clunks."""
    L = np.array([luma(jpg(d, i)) for i in range(F.N)])
    print("brightness each second: " + " ".join("%d" % L[i] for i in range(0, F.N, 30)))
    odd = [i for i in range(1, F.N - 1) if abs(L[i] - (L[i - 1] + L[i + 1]) / 2) > 6 and (L[i] - L[i - 1]) * (L[i] - L[i + 1]) > 0]
    print("frames that stand out from both neighbours (%d): %s" % (len(odd), " ".join("%05d(%.2fs)" % (i, F.when(i)) for i in odd[:40])))
    steps = [i for i in range(1, F.N) if abs(L[i] - L[i - 1]) > 5]
    print("jumps over 5/255: " + " ".join("%.2fs:%+d" % (F.when(i), L[i] - L[i - 1]) for i in steps))
    print("rows on at  " + " ".join("%.2f" % P.row_on(k) for k in range(P.NB)))
    print("rows off at " + " ".join("%.2f" % P.row_off(k) for k in range(P.NB)))
    a = np.asarray(Image.open(jpg(d, 0)).crop((0, 0, 1080, 1200)), np.float32); b = np.asarray(Image.open(jpg(d, F.N - 1)).crop((0, 0, 1080, 1200)), np.float32)
    print("first picture mean %.2f max %d, last picture mean %.2f max %d, mean difference %.2f of 255" % (a.mean(), a.max(), b.mean(), b.max(), np.abs(a - b).mean()))

def sheet(d, out, n=16, cols=4, w=270):
    h = w * 16 // 9
    S = Image.new("RGB", (cols * w, (n // cols) * h), (0, 0, 0))
    font = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSansMono-Bold.ttf", 20)
    for k in range(n):
        i = min(F.N - 1, int(round((k + 0.5) * F.N / n)))
        im = Image.open(jpg(d, i)).resize((w, h), Image.LANCZOS)
        dr = ImageDraw.Draw(im); dr.rectangle((0, 0, 92, 26), fill=(0, 0, 0)); dr.text((5, 2), "%5.1f s" % F.when(i), font=font, fill=(255, 220, 90))
        S.paste(im, ((k % cols) * w, (k // cols) * h))
    S.save(out, quality=90)

if __name__ == "__main__":
    cmd, d = sys.argv[1], sys.argv[2]
    if cmd == "reel": reel_all(d, F.wanted(sys.argv[3:]))
    elif cmd == "check": check(d)
    elif cmd == "sheet": sheet(d, sys.argv[3])
    elif cmd == "still":
        i = min(F.N - 1, int(round(float(sys.argv[3]) * P.FPS)))
        im = Image.open(jpg(d, i))
        if len(sys.argv) > 5: im = im.crop((0, 0, 1080, 1200))
        im.save(sys.argv[4], quality=94)
