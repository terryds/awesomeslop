# film.py: the reel. Top: livingroom.scene(t) through the dot-matrix finish. Bottom: the code itself in an editor
# (livingroom.py, and music.py when the tune is the point), the function that matters right now highlighted,
# and a status line with the note the music box is playing.
import ast, os, re, subprocess, sys
from PIL import Image, ImageDraw, ImageFont
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import livingroom, music

FPS, SEC, OUT = 30, music.LOOP, sys.argv[1] if len(sys.argv) > 1 else os.path.join(HERE, "..", "christmas-eve.mp4")
WV, HV, TOP = 1080, 1920, 1200
COVER = 15.4                                             # the tree lit, the fire up, the cat asleep
FILES = ("livingroom.py", "music.py")
SRC = {f: open(os.path.join(HERE, f)).read().splitlines() for f in FILES}
FN = {f: {n.name: (n.lineno, n.end_lineno) for n in ast.parse("\n".join(SRC[f])).body if isinstance(n, ast.FunctionDef)} for f in FILES}
NAMES = set().union(*FN.values()) | {"np", "math", "music"}
# what the evening is doing, second by second: (from, what, the file, the function to watch)
ACTS = [(0.0, "darkness", 0, "story"), (0.9, "the spark", 1, "melody"), (2.3, "the spark", 0, "run"), (4.2, "the spark", 0, "spark"),
        (6.5, "fairy lights", 0, "levels"), (8.3, "fairy lights", 1, "tine"), (music.T_STAR, "the star", 0, "star"),
        (11.3, "the fire roars", 0, "flames"), (12.3, "a warm room", 0, "sheen"), (13.2, "snow outside", 0, "snow"),
        (14.0, "the cat sleeps", 0, "pose"), (15.9, "slow breaths", 0, "cat"), (18.0, "a log pops", 0, "fur"),
        (19.3, "fast asleep", 0, "draw_cat"), (20.9, "cocoa steaming", 0, "steam"), (music.T_CODA, "lights out", 1, "when"),
        (24.0, "lights out", 0, "levels"), (26.3, "the last notes", 1, "music_box"), (music.T_LAST, "embers", 0, "dots"), (28.7, "darkness", 0, "dots")]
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


def editor(t):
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
    info = livingroom.INFO
    notes = [n for n in music.MELODY if n[0] <= t < n[0] + n[1] * music.BEAT * 1.6 + 0.3]
    note = f"♪ {notes[-1][2]:<3}" if notes else "♪ ·  "
    d.rectangle((0, HV - TOP - 40, WV, HV - TOP), fill=(30, 33, 44))
    d.text((24, HV - TOP - 33), f"{note} · {phase} · bulbs {info['lit']}/{livingroom.NB} · {fn}()", font=small, fill=(160, 166, 190))
    return im


def frame(i):
    t = i / FPS
    f = Image.new("RGB", (WV, HV))
    f.paste(Image.fromarray(livingroom.dots(livingroom.scene(t), i)), (0, 0))
    f.paste(editor(t), (0, TOP))
    return f


if __name__ == "__main__":
    wav = os.path.join(HERE, "music.wav")
    if not os.path.exists(wav):
        subprocess.run([sys.executable, os.path.join(HERE, "music.py")], check=True)
    ff = subprocess.Popen(["ffmpeg", "-loglevel", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{WV}x{HV}", "-r", str(FPS), "-i", "-",
                           "-i", wav, "-map", "0:v", "-map", "1:a", "-c:v", "libx264", "-preset", "slow", "-crf", "20", "-pix_fmt", "yuv420p",
                           "-c:a", "aac", "-b:a", "192k", "-t", str(SEC), "-movflags", "+faststart", OUT], stdin=subprocess.PIPE)
    for i in range(int(SEC * FPS)):
        f = frame(i)
        if i == int(COVER * FPS):
            f.save(os.path.join(HERE, "..", "cover.jpg"), quality=90)
        ff.stdin.write(f.tobytes())
    ff.stdin.close(); ff.wait()
