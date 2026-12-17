# film.py: the reel. Top: sleigh.scene(t) through the dot-matrix finish. Bottom: the code itself in an editor
# (sleigh.py, and music.py when the sound is the point), the function that matters right now highlighted, and a
# status line with the note the music box is playing and how the round is going.
import ast, os, re, subprocess, sys
from multiprocessing import Pool
import numpy as np
from PIL import Image, ImageDraw, ImageFont
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import sleigh, music

FPS, SEC, OUT = 30, music.LOOP, sys.argv[1] if len(sys.argv) > 1 else os.path.join(HERE, "..", "santas-sleigh.mp4")
WV, HV, TOP = 1080, 1920, 1200
COVER = 21.3                                             # the whole town alight under the sleigh
KEEP = os.environ.get("SLEIGH_FRAMES")                   # a folder to keep rendered scene frames in, so a second run is quick
FILES = ("sleigh.py", "music.py")
SRC = {f: open(os.path.join(HERE, f)).read().splitlines() for f in FILES}
FN = {f: {n.name: (n.lineno, n.end_lineno) for n in ast.parse("\n".join(SRC[f])).body if isinstance(n, ast.FunctionDef)} for f in FILES}
NAMES = set().union(*FN.values()) | {"np", "math", "music"}
G = music.GIFT_T
# what the flight is doing, second by second: (from, what, the file, the function to watch)
ACTS = [(0.0, "dark town", 0, "team"), (1.2, "dark town", 1, "sleigh_bells"), (G[0] - sleigh.FLY, "first gift", 0, "gift_at"),
        (G[0], "the street", 0, "since"), (G[1] + 0.3, "the street", 0, "particles"), (G[3] + 0.2, "the street", 1, "chime"),
        (G[5] - 0.8, "the street", 0, "house"), (G[6], "the street", 0, "reindeer"), (G[8], "the street", 1, "melody"),
        (G[10] - 0.3, "the street", 0, "windows"), (G[12] - 0.5, "the street", 0, "strokes"),
        (music.T_GLOW, "the town", 0, "wave"), (17.6, "the town", 1, "pad"), (music.T_TREE, "the town", 0, "big_tree"),
        (21.2, "the town", 0, "bulbs"), (music.T_BANK[0], "the hills", 0, "pose"), (25.0, "the hills", 1, "wind"),
        (26.6, "the hills", 0, "snowfall"), (music.T_BANK[2], "next town", 0, "valley"), (29.0, "next town", 0, "dots")]
font = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf", 24)
small = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf", 22)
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
    return f"gifts {info['gifts']}/{len(G)} · houses lit {info['lit']} · altitude {info['alt']:.0f} m"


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
    notes = [n for n in music.MELODY if n[0] <= t < n[0] + n[1] * music.BEAT + 0.15]
    note = f"♪ {notes[-1][2]:<3}" if notes else "♪ ·  "
    d.rectangle((0, HV - TOP - 40, WV, HV - TOP), fill=(30, 33, 44))
    d.text((24, HV - TOP - 33), f"{note} · {phase} · {readout(info)} · {fn}()", font=small, fill=(160, 166, 190))
    return im


def shot(i):
    """one frame of the picture, and what the scene says about itself (worked out in a pool: a frame takes seconds)"""
    path = os.path.join(KEEP, f"{i:04d}.npz") if KEEP else None
    if path and os.path.exists(path):
        z = np.load(path, allow_pickle=True)
        return z["img"], z["info"].item()
    img = sleigh.scene(i / FPS)
    info = dict(sleigh.INFO)
    if path:
        np.savez_compressed(path + ".tmp.npz", img=img, info=np.array(info, dtype=object))
        os.replace(path + ".tmp.npz", path)
    return img, info


def frame(i, img, info):
    f = Image.new("RGB", (WV, HV))
    f.paste(Image.fromarray(sleigh.dots(img, i)), (0, 0))
    f.paste(editor(i / FPS, info), (0, TOP))
    return f


if __name__ == "__main__":
    wav = os.path.join(HERE, "music.wav")
    if not os.path.exists(wav):
        subprocess.run([sys.executable, os.path.join(HERE, "music.py")], check=True)
    if KEEP:
        os.makedirs(KEEP, exist_ok=True)
    sleigh.stage()                                               # the land is built (and its shadows baked) once, before the pool divides
    ff = subprocess.Popen(["ffmpeg", "-loglevel", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{WV}x{HV}", "-r", str(FPS), "-i", "-",
                           "-i", wav, "-map", "0:v", "-map", "1:a", "-c:v", "libx264", "-preset", "slow", "-crf", os.environ.get("CRF", "29"),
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
