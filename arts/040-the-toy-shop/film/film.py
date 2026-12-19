# film.py: the reel. Top: toyshop.scene(t) through the dot-matrix finish. Bottom: the code itself in an editor
# (toyshop.py, and music.py when the tune is the point), the function that matters right now highlighted,
# and a status line with the note the celesta is playing and how much of the shop is awake.
# python film.py [the-toy-shop.mp4] [a second, larger copy]
import ast, hashlib, multiprocessing, os, re, subprocess, sys, tempfile
import numpy as np
from PIL import Image, ImageDraw, ImageFont
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import toyshop, music

FPS, SEC, OUT = 30, music.LOOP, sys.argv[1] if len(sys.argv) > 1 else os.path.join(HERE, "..", "the-toy-shop.mp4")
WV, HV, TOP = 1080, 1920, 1200
COVER = 16.0                                             # the whole shop awake
FILES = ("toyshop.py", "music.py")
SRC = {f: open(os.path.join(HERE, f)).read().splitlines() for f in FILES}
FN = {f: {n.name: (n.lineno, n.end_lineno) for n in ast.parse("\n".join(SRC[f])).body if isinstance(n, ast.FunctionDef)} for f in FILES}
NAMES = set().union(*FN.values()) | {"np", "math", "music"}
C = music.CUE
# what the night is doing, second by second: (from, what, the file, the function to watch)
ACTS = [(0.0, "moonlight", 0, "story"), (C["key"], "the key turns", 0, "mouse"), (C["car"], "the carousel", 0, "carousel"),
        (C["train"], "the train", 0, "train"), (C["house"], "the dolls' house", 0, "switches"), (C["soldiers"], "tin soldiers", 0, "soldiers"),
        (C["shelf"], "fairy lights", 0, "levels"), (4.30, "fairy lights", 1, "bar"), (C["ball"], "the ballerina", 0, "ballerina"),
        (6.19, "the low reed", 1, "low_reed"), (C["jack"], "jack-in-the-box", 0, "jack"), (C["robot"], "the robot", 0, "robot"),
        (8.50, "the celesta", 1, "melody"), (C["horse"], "the rocking horse", 0, "horse"), (C["top"], "the top", 0, "top"),
        (C["teddy"], "the teddy bear", 0, "teddy"), (11.86, "fairy lights", 0, "levels"), (12.70, "plucked strings", 1, "strings"),
        (music.T_BIG, "the whole shop", 0, "scene"), (16.9, "the whole shop", 1, "celesta"), (18.2, "snow outside", 0, "snow"),
        (19.2, "tin drums", 1, "toys"), (music.T_CODA, "past midnight", 0, "hand"), (21.65, "winding down", 1, "when"),
        (23.3, "winding down", 0, "turns"), (music.SLEEP["soldiers"], "lights out", 0, "levels"), (music.SLEEP["train"], "lights out", 0, "pool"),
        (music.SLEEP["car"], "the last notes", 1, "score"), (music.T_LAST, "moonlight", 0, "dots")]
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
    notes = [n for n in music.MELODY if n[0] <= t < n[0] + 0.45]
    note = f"♪ {notes[-1][2]:<3}" if notes else "♪ ·  "
    awake, lit, clock = info
    d.rectangle((0, HV - TOP - 40, WV, HV - TOP), fill=(30, 33, 44))
    d.text((24, HV - TOP - 33), f"{note} · {phase} · toys awake {awake}/{len(music.TOYS)} · bulbs {lit}/{toyshop.NB + toyshop.NCAR} · "
           f"clock 00:00:{clock:02d}", font=small, fill=(160, 166, 190))
    return im


def shot(i):
    """one frame of the shop, 270 x 300, and what the readout says about it"""
    img = toyshop.scene(i / FPS)
    return i, img, (toyshop.INFO["awake"], toyshop.INFO["lit"], toyshop.INFO["clock"])


def shop():
    """every frame of the night, rendered once on all the cores and kept until the film is cut"""
    n = int(SEC * FPS)
    key = hashlib.md5("".join(open(os.path.join(HERE, f)).read() for f in FILES).encode()).hexdigest()[:12]
    path = os.path.join(tempfile.gettempdir(), f"toy-shop-frames-{key}.npz")
    if os.path.exists(path):
        z = np.load(path)
        return z["frames"], z["info"]
    frames, info = np.zeros((n, toyshop.H, toyshop.W, 3), np.uint8), np.zeros((n, 3), int)
    toyshop.room()                                               # bake before the workers start
    with multiprocessing.Pool() as pool:
        for i, img, k in pool.imap_unordered(shot, range(n), chunksize=8):
            frames[i], info[i] = img, k
    np.savez_compressed(path, frames=frames, info=info)
    return frames, info


def frame(i, frames, info):
    f = Image.new("RGB", (WV, HV))
    f.paste(Image.fromarray(toyshop.dots(frames[i], i)), (0, 0))
    f.paste(editor(i / FPS, info[i]), (0, TOP))
    return f


def encoder(path, wav, crf):
    return subprocess.Popen(["ffmpeg", "-loglevel", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{WV}x{HV}", "-r", str(FPS), "-i", "-",
                             "-i", wav, "-map", "0:v", "-map", "1:a", "-c:v", "libx264", "-preset", "slow", "-crf", str(crf), "-pix_fmt", "yuv420p",
                             "-c:a", "aac", "-b:a", "192k", "-t", str(SEC), "-movflags", "+faststart", path], stdin=subprocess.PIPE)


if __name__ == "__main__":
    wav = os.path.join(HERE, "music.wav")
    if not os.path.exists(wav):
        subprocess.run([sys.executable, os.path.join(HERE, "music.py")], check=True)
    frames, info = shop()
    out = [encoder(OUT, wav, os.environ.get("CRF", "23"))] + [encoder(p, wav, "21") for p in sys.argv[2:3]]
    for i in range(int(SEC * FPS)):
        f = frame(i, frames, info)
        if i == int(COVER * FPS):
            f.save(os.path.join(HERE, "..", "cover.jpg"), quality=90)
        for ff in out:
            ff.stdin.write(f.tobytes())
    for ff in out:
        ff.stdin.close(); ff.wait()
