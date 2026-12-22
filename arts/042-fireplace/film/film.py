# film.py: the reel. Top: fire.World().frame(t), the hearth as characters. Bottom: the code itself in an editor
# (fire.py, and music.py when the tune is the point), the function that matters right now highlighted, and a
# status line with the note the music box is playing. A frame depends only on the simulation, and that is quick,
# so two processes each run all of it and draw half of the film.
import ast, os, re, subprocess, sys
from PIL import Image, ImageDraw, ImageFont
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import fire, music

FPS, SEC, OUT = 30, music.LOOP, sys.argv[1] if len(sys.argv) > 1 else os.path.join(HERE, "..", "fireplace.mp4")
WV, HV, TOP = 1080, 1920, 1200
COVER = music.T_BULBS[-1] + 6.0                         # everything lit, a calm fire
FILES = ("fire.py", "music.py")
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
NAMES = {n.split(".")[-1] for f in FILES for n in FN[f]} | {"np", "math", "music", "Fire", "Cat", "Light", "Log", "TopLog", "World", "Grid"}
# what the night is doing, second by second: (from, what, the file, the function to watch)
ACTS = [(0.0, "embers", 0, "draw_coals"), (music.T_CATCH - 0.1, "the fire catches", 0, "Fire.step"), (2.95, "one bulb, one note", 0, "bulbs_lit"),
        (music.T_CANDLES[0], "a candle catches", 0, "draw_candle"), (6.7, "o christmas tree", 1, "melody"), (8.2, "firelight on stone", 0, "draw_hearth"),
        (music.T_CANDLES[1], "the other candle", 0, "draw_candle"), (11.2, "the last bulbs", 0, "draw_garland"), (12.6, "one tine of the comb", 1, "tine"),
        (fire.T_SHIFT - 0.4, "a log shifts", 0, "TopLog.ends"), (music.T_LAND + 0.1, "sparks", 0, "Fire.fly"), (17.4, "the cat sleeps on", 0, "Cat.draw"),
        (19.6, "tongues and curls", 0, "draw_flames"), (music.T_DIM[0], "bulbs out, two by two", 0, "bulbs_lit"), (24.3, "the crackle", 1, "crackle"),
        (26.6, "the fire sinks", 0, "fuel"), (28.3, "embers", 0, "relaid")]
font = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf", 24)
small = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf", 22)
KW = set("def return for in if else elif import from as while and or not None True False continue lambda class pass is".split())
BG, GUT, HL = (22, 24, 32), (90, 96, 120), (44, 50, 70)


def tokens(text):
    if text.lstrip().startswith("#"):
        return [(text, (110, 118, 140))]
    out = []
    for m in re.finditer(r'(#.*$)|(""".*$|"[^"]*")|(\b\d+\.?\d*\b)|([A-Za-z_]\w*)|(\s+)|(.)', text):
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
    d.text((24, HV - TOP - 33), f"{note} · {phase} · heat {info.heat:.2f} · {fn.split('.')[-1]}()", font=small, fill=(160, 166, 190))
    return im


WORLD = fire.World()


def frame(i):
    t = i / FPS
    f = Image.new("RGB", (WV, HV))
    f.paste(WORLD.frame(t), (0, 0))
    f.paste(editor(t, WORLD), (0, TOP))
    return f


def part(a, b, path):
    """frames a to b, without loss"""
    ff = subprocess.Popen(["ffmpeg", "-loglevel", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{WV}x{HV}", "-r", str(FPS), "-i", "-",
                           "-c:v", "libx264rgb", "-preset", "ultrafast", "-qp", "0", "-threads", "1", path], stdin=subprocess.PIPE)
    for i in range(a, b):
        f = frame(i)
        if i == int(COVER * FPS):
            f.save(os.path.join(HERE, "..", "cover.jpg"), quality=90)
        ff.stdin.write(f.tobytes())
    ff.stdin.close()
    return ff.wait()


if __name__ == "__main__":
    if OUT.endswith((".png", ".jpg")):                       # python film.py still.png 8.5
        frame(int(round(float(sys.argv[2]) * FPS))).save(OUT); sys.exit()
    if len(sys.argv) == 5 and sys.argv[2] == "part":         # python film.py half.mkv part 0 450
        sys.exit(part(int(sys.argv[3]), int(sys.argv[4]), OUT))
    wav, n = os.path.join(HERE, "music.wav"), int(SEC * FPS)
    if not os.path.exists(wav):
        subprocess.run([sys.executable, os.path.join(HERE, "music.py")], check=True)
    env = {**os.environ, "OPENBLAS_NUM_THREADS": "1", "OMP_NUM_THREADS": "1"}
    halves = [os.path.join(HERE, f"half{k}.mkv") for k in (0, 1)]
    jobs = [subprocess.Popen([sys.executable, __file__, h, "part", str(k * n // 2), str((k + 1) * n // 2)], env=env) for k, h in enumerate(halves)]
    if any([j.wait() for j in jobs]):
        sys.exit("a half failed")
    # python film.py out.mp4 crf [another.mp4 crf ...]: as many copies as asked for, from the same frames
    want = sys.argv[1:] if len(sys.argv) > 2 else [OUT, "24"]
    for out, crf in zip(want[::2], want[1::2]):
        subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-i", halves[0], "-i", halves[1], "-i", wav,
                        "-filter_complex", "[0:v][1:v]concat=n=2,scale=out_color_matrix=bt709:out_range=tv,format=yuv420p[v]", "-map", "[v]", "-map", "2:a",
                        "-c:v", "libx264", "-preset", "medium", "-crf", crf, "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709",
                        "-c:a", "aac", "-b:a", "192k", "-t", str(SEC), "-movflags", "+faststart", out], check=True)
    for h in halves:
        os.remove(h)
