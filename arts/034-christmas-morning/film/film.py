# film.py: the reel. Top: morning.scene(t) through the dot-matrix finish. Bottom: the code itself in an editor
# (morning.py, and music.py when the tune is the point), the function that matters right now highlighted,
# and a status line with the note the music box is playing and where the morning has got to.
import ast, multiprocessing, os, re, subprocess, sys
from PIL import Image, ImageDraw, ImageFont
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import morning, music

FPS, SEC, OUT = 30, music.LOOP, sys.argv[1] if len(sys.argv) > 1 else os.path.join(HERE, "..", "christmas-morning.mp4")
WV, HV, TOP = 1080, 1920, 1200
COVER = 24.9                                             # the tree lit, the fire up, the sun in, the cat on the armchair
FILES = ("morning.py", "music.py")
SRC = {f: open(os.path.join(HERE, f)).read().splitlines() for f in FILES}
FN = {f: {n.name: (n.lineno, n.end_lineno) for n in ast.parse("\n".join(SRC[f])).body if isinstance(n, ast.FunctionDef)} for f in FILES}
NAMES = set().union(*FN.values()) | {"np", "math", "music"}
# what the morning is doing, second by second: (from, what, the file, the function to watch)
G = music.T_GIFTS
ACTS = [(0.0, "blue dawn", 0, "story"), (music.T0, "the sunbeam", 1, "melody"), (1.9, "the sunbeam", 0, "run"), (3.2, "the sunbeam", 0, "sunroom"),
        (4.4, "dust in the beam", 0, "motes"), (music.T_WAKE, "the cat wakes", 0, "pose"), (7.0, "the cat wakes", 0, "cat"),
        (music.T_BATS[0], "the ribbon", 0, "play"), (music.T_BATS[3] + 0.1, "onto the armchair", 0, "hop"), (music.T_HOP, "onto the armchair", 0, "facing"),
        (G[0], "the train", 0, "gifts"), (G[0] + 1.2, "the train", 1, "glock"), (G[1], "the snow globe", 0, "sheet"), (G[1] + 1.2, "the snow globe", 0, "toy"),
        (G[2], "the book", 0, "wrapping"), (G[2] + 1.2, "the book", 1, "shakes"), (G[3], "the scarf", 0, "toy"), (G[3] + 1.0, "the scarf", 1, "celesta"),
        (music.T_FINALE, "fairy lights", 0, "levels"), (20.4, "fairy lights", 1, "tine"), (21.6, "fairy lights", 0, "levels"),
        (music.T_STAR, "the star", 0, "star"), (23.2, "the fire is relit", 0, "flames"), (music.T_TAG, "christmas morning", 0, "picture"),
        (25.2, "christmas morning", 1, "bell"), (music.LAST[-2][0], "the box runs down", 1, "when"), (music.T_LAST, "back to dawn", 0, "scene"),
        (28.6, "blue dawn", 0, "dots")]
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
    notes = [n for n in music.MELODY if n[0] <= t < n[0] + n[1] * music.BEAT * 1.6 + 0.3]
    note = f"♪ {notes[-1][2]:<3}" if notes else "♪ ·  "
    d.rectangle((0, HV - TOP - 40, WV, HV - TOP), fill=(30, 33, 44))
    d.text((24, HV - TOP - 33), f"{note} · {phase} · sun {info['sun']:.2f} · gifts {info['opened']}/4 · bulbs {info['lit']}/{morning.NB} · {fn}()", font=small, fill=(160, 166, 190))
    return im


def frame(i):
    t = i / FPS
    f = Image.new("RGB", (WV, HV))
    f.paste(Image.fromarray(morning.dots(morning.scene(t), i)), (0, 0))
    f.paste(editor(t, morning.INFO), (0, TOP))
    return f


def raw(i):
    return frame(i).tobytes()


if __name__ == "__main__":
    wav = os.path.join(HERE, "music.wav")
    if not os.path.exists(wav):
        subprocess.run([sys.executable, os.path.join(HERE, "music.py")], check=True)
    morning.room()                                               # bake once, before the workers start
    ff = subprocess.Popen(["ffmpeg", "-loglevel", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{WV}x{HV}", "-r", str(FPS), "-i", "-",
                           "-i", wav, "-map", "0:v", "-map", "1:a", "-c:v", "libx264", "-preset", "slow", "-crf", os.environ.get("CRF", "21"), "-pix_fmt", "yuv420p",
                           "-c:a", "aac", "-b:a", "192k", "-t", str(SEC), "-movflags", "+faststart", OUT], stdin=subprocess.PIPE)
    with multiprocessing.Pool(os.cpu_count()) as pool:
        for i, f in enumerate(pool.imap(raw, range(int(SEC * FPS)), chunksize=4)):
            if i == int(COVER * FPS):
                Image.frombytes("RGB", (WV, HV), f).save(os.path.join(HERE, "..", "cover.jpg"), quality=90)
            ff.stdin.write(f)
    ff.stdin.close(); ff.wait()
