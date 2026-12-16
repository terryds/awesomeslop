# film.py: the reel. Top: castle.scene(t) through the dot-matrix finish. Bottom: the code itself in an editor
# (castle.py, and music.py when the sound is the point), the function that matters right now highlighted, and a
# status line with the note the celesta is playing and what the castle says about itself.
import ast, os, re, subprocess, sys
from multiprocessing import Pool
import numpy as np
from PIL import Image, ImageDraw, ImageFont
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import castle, music

FPS, SEC, OUT = 30, music.LOOP, sys.argv[1] if len(sys.argv) > 1 else os.path.join(HERE, "..", "the-castle.mp4")
WV, HV, TOP = 1080, 1920, 1200
COVER = 25.2                                             # every window lit, the lanterns going up
KEEP = os.environ.get("CASTLE_FRAMES")                   # a folder to keep rendered scene frames in, so a second run is quick
FILES = ("castle.py", "music.py")
SRC = {f: open(os.path.join(HERE, f)).read().splitlines() for f in FILES}
FN = {f: {n.name: (n.lineno, n.end_lineno) for n in ast.parse("\n".join(SRC[f])).body if isinstance(n, ast.FunctionDef)} for f in FILES}
NAMES = set().union(*FN.values()) | {"np", "math", "music"}
N = [n[0] for n in music.MELODY]
# what the night is doing, second by second: (from, what, the file, the function to watch)
ACTS = [(0.0, "the lake at night", 0, "advance"), (0.45, "the lake at night", 1, "score"), (N[0], "the viaduct", 1, "melody"),
        (N[3], "the great hall", 0, "lit_at"), (N[5], "the great hall", 0, "windows"), (N[6], "the long range", 0, "turn"), (7.4, "the long range", 1, "bar"),
        (N[9], "the west towers", 0, "reflected"), (N[12], "the spires", 0, "water"), (music.T_OWL - 0.35, "the owl", 0, "owl_at"),
        (12.1, "the owl", 1, "wing"), (N[15], "the apse", 0, "owl_shape"), (15.1, "the apse", 1, "celesta"), (N[18], "the keep", 0, "windows"),
        (18.0, "the keep", 1, "strings"), (music.T_KEEP, "the keep's top", 0, "lit_at"), (21.0, "the keep's top", 0, "sky_lanterns"),
        (music.T_LAST, "every window", 0, "lanterns_up"), (24.4, "every window", 0, "snowfall"), (25.4, "every window", 1, "hall"),
        (music.T_SOFT, "lights down", 0, "fade"), (28.0, "lights down", 0, "out_at"), (28.9, "the lake at night", 0, "dots")]
font = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf", 24)
small = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf", 22)
tiny = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf", 20)
KW = set("def return for in if else elif import from as while and or not None True False continue lambda global with".split())
BG, GUT, HL = (22, 24, 32), (90, 96, 120), (44, 50, 70)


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


def readout(info):
    return f"windows {info['windows']}/{info['of']} · lanterns {info['lanterns']} · owl {info['owl']}"


def editor(t, info):
    k = max(i for i, a in enumerate(ACTS) if a[0] <= t)
    t0, phase, which, fn = ACTS[k]
    t1 = ACTS[k + 1][0] if k + 1 < len(ACTS) else SEC
    src = SRC[FILES[which]]
    a, b = FN[FILES[which]][fn]
    cur = a + int((t - t0) / (t1 - t0) * (b - a + 0.999))        # the cursor walks through the function being run
    im = Image.new("RGB", (WV, HV - TOP), BG); d = ImageDraw.Draw(im)
    d.rectangle((0, 0, WV, 52), fill=(30, 33, 44))
    x = 0
    for i, name in enumerate(FILES):                             # two tabs, the open one lit
        w = int(d.textlength(name, font=small)) + 48
        if i == which:
            d.rectangle((x, 0, x + w, 52), fill=BG); d.rectangle((x, 0, x + w, 3), fill=(230, 200, 120))
        d.text((x + 24, 13), name, font=small, fill=(222, 226, 236) if i == which else (120, 126, 150))
        x += w
    d.text((WV - 330, 13), "● running · 30 fps", font=small, fill=(120, 220, 140))
    lh, top = 32, 64
    rows = (HV - TOP - top - 44) // lh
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
    notes = [n for n in music.MELODY if n[0] <= t < n[0] + n[1] * music.BEAT * 1.25 + 0.3]
    note = f"♪ {notes[-1][2]:<3}" if notes else "♪ ·  "
    d.rectangle((0, HV - TOP - 40, WV, HV - TOP), fill=(30, 33, 44))
    d.text((24, HV - TOP - 32), f"{note} · {phase} · {readout(info)} · {fn}()", font=tiny, fill=(160, 166, 190))
    return im


def shot(i):
    """one frame of the picture, and what the scene says about itself (worked out in a pool: a frame takes seconds)"""
    path = os.path.join(KEEP, f"{i:04d}.npz") if KEEP else None
    if path and os.path.exists(path):
        z = np.load(path, allow_pickle=True)
        return z["img"], z["info"].item()
    img = castle.scene(i / FPS)
    info = dict(castle.INFO)
    if path:
        np.savez_compressed(path + ".tmp.npz", img=img, info=np.array(info, dtype=object))
        os.replace(path + ".tmp.npz", path)
    return img, info


def frame(i, img, info):
    f = Image.new("RGB", (WV, HV))
    f.paste(Image.fromarray(castle.dots(img, i)), (0, 0))
    f.paste(editor(i / FPS, info), (0, TOP))
    return f


if __name__ == "__main__":
    wav = os.path.join(HERE, "music.wav")
    if not os.path.exists(wav):
        subprocess.run([sys.executable, os.path.join(HERE, "music.py")], check=True)
    if KEEP:
        os.makedirs(KEEP, exist_ok=True)
    castle.stage()                                               # built once, here, and shared by the pool
    ff = subprocess.Popen(["ffmpeg", "-loglevel", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{WV}x{HV}", "-r", str(FPS), "-i", "-",
                           "-i", wav, "-map", "0:v", "-map", "1:a", "-c:v", "libx264", "-preset", "slow", "-crf", os.environ.get("CRF", "24"),
                           "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "192k", "-t", str(SEC), "-movflags", "+faststart", OUT], stdin=subprocess.PIPE)
    with Pool(os.cpu_count()) as pool:
        for i, (img, info) in enumerate(pool.imap(shot, range(int(SEC * FPS)), 4)):
            f = frame(i, img, info)
            if i == int(COVER * FPS):
                f.save(os.path.join(HERE, "..", "cover.jpg"), quality=90)
            ff.stdin.write(f.tobytes())
            if i % 30 == 0:
                print(i, readout(info), flush=True)
    ff.stdin.close(); ff.wait()
