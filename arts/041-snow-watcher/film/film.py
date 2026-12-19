# film.py: the reel. Top: snow.World().frame(t), the window as characters. Bottom: the code itself in an editor
# (snow.py, and music.py when the tune is the point), the function that matters right now highlighted, and a
# status line with the note the music box is playing.
import ast, os, re, subprocess, sys
from PIL import Image, ImageDraw, ImageFont
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import snow, music

FPS, SEC, OUT = 30, music.LOOP, sys.argv[1] if len(sys.argv) > 1 else os.path.join(HERE, "..", "snow-watcher.mp4")
WV, HV, TOP = 1080, 1920, 1200
COVER = 8.5                                              # the candle lit, the cat looking up at the big flake
FILES = ("snow.py", "music.py")
SRC = {f: open(os.path.join(HERE, f)).read().splitlines() for f in FILES}


def functions(tree):
    """every function and method: 'gust', 'Snow.step' -> (first line, last line)"""
    out = {}
    for n in tree.body:
        if isinstance(n, ast.FunctionDef):
            out[n.name] = (n.lineno, n.end_lineno)
        elif isinstance(n, ast.ClassDef):
            for m in n.body:
                if isinstance(m, ast.FunctionDef):
                    out[n.name + "." + m.name] = (m.lineno, m.end_lineno)
    return out


FN = {f: functions(ast.parse("\n".join(SRC[f]))) for f in FILES}
NAMES = {n.split(".")[-1] for f in FILES for n in FN[f]} | {"np", "math", "music", "Snow", "Cat", "Flame", "World", "Grid"}
# what the night is doing, second by second: (from, what, the file, the function to watch)
ACTS = [(0.0, "snow in the dark", 0, "Snow.step"), (music.T_CATCH - 0.25, "the candle catches", 0, "candle"), (2.0, "a first gust", 0, "gust"),
        (3.5, "gymnopédie no. 1", 1, "melody"), (5.2, "one big flake", 0, "Snow.draw"), (7.4, "the cat watches", 0, "Cat.step"),
        (9.2, "felt on the comb", 1, "tine"), (music.T_TAP - 0.6, "a paw on the glass", 0, "Cat.draw"), (13.3, "the tail sways", 0, "draw_fur"),
        (15.1, "every edge leans", 0, "stroke"), (music.T_GUST - 0.7, "the gust", 0, "Snow.air"), (music.T_GUST + 1.0, "spindrift", 0, "Snow.spindrift"),
        (music.T_BACK + 0.3, "the flame leans", 0, "draw_candle"), (22.4, "snow on the sill", 0, "draw_drift"), (24.2, "the left hand", 1, "score"),
        (music.T_OUT - 1.6, "the candle gutters", 0, "candle"), (music.T_OUT + 0.5, "snow in the dark", 0, "World.frame")]
font = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf", 24)
small = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf", 22)
KW = set("def return for in if else elif import from as while and or not None True False continue lambda class pass is".split())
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
        d.text((14, y), f"{n:>3}", font=font, fill=GUT if n != cur else (230, 200, 120))
        x = 76
        for tok, col in tokens(src[n - 1][:66]):
            d.text((x, y), tok, font=font, fill=col); x += d.textlength(tok, font=font)
    notes = [n for n in music.MELODY if n[0] <= t < n[0] + n[1] * music.BEAT + 0.5]
    note = f"♪ {notes[-1][2]:<3}" if notes else "♪ ·  "
    d.rectangle((0, HV - TOP - 40, WV, HV - TOP), fill=(30, 33, 44))
    d.text((24, HV - TOP - 33), f"{note} · {phase} · flame {min(info['flame'], 1.0):.2f} · {fn.split('.')[-1]}()", font=small, fill=(160, 166, 190))
    return im


WORLD = snow.World()


def frame(i):
    t = i / FPS
    f = Image.new("RGB", (WV, HV))
    f.paste(WORLD.frame(t)[0], (0, 0))
    f.paste(editor(t, WORLD.info), (0, TOP))
    return f


if __name__ == "__main__":
    if OUT.endswith((".png", ".jpg")):                       # python film.py still.png 8.5
        t = float(sys.argv[2])
        for i in range(0, int(t * FPS), 3):                  # the simulation has to live through the seconds before
            WORLD.frame(i / FPS)
        frame(int(round(t * FPS))).save(OUT); sys.exit()
    wav = os.path.join(HERE, "music.wav")
    if not os.path.exists(wav):
        subprocess.run([sys.executable, os.path.join(HERE, "music.py")], check=True)
    crf = sys.argv[2] if len(sys.argv) > 2 else "21"
    video = ["-c:v", "libx264rgb", "-preset", "veryfast", "-qp", "0"] if OUT.endswith(".mkv") else \
            ["-c:v", "libx264", "-preset", "slow", "-crf", crf, "-pix_fmt", "yuv420p"]       # .mkv: a lossless master
    ff = subprocess.Popen(["ffmpeg", "-loglevel", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{WV}x{HV}", "-r", str(FPS), "-i", "-",
                           "-i", wav, "-map", "0:v", "-map", "1:a", *video,
                           "-c:a", "aac", "-b:a", "192k", "-t", str(SEC), "-movflags", "+faststart", OUT], stdin=subprocess.PIPE)
    for i in range(int(SEC * FPS)):
        f = frame(i)
        if i == int(COVER * FPS):
            f.save(os.path.join(HERE, "..", "cover.jpg"), quality=90)
        ff.stdin.write(f.tobytes())
    ff.stdin.close(); ff.wait()
