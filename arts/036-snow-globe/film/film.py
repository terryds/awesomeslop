# film.py: the reel. Top: snowglobe.scene(t) through the dot-matrix finish. Bottom: the code itself in an editor
# (snowglobe.py, and music.py when the tune is the point), the function that matters right now highlighted,
# and a status line with the note the music box is playing.
import ast, os, re, subprocess, sys
from multiprocessing import Pool
from PIL import Image, ImageDraw, ImageFont
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import snowglobe, music

FPS, SEC, OUT = 30, music.LOOP, sys.argv[1] if len(sys.argv) > 1 else os.path.join(HERE, "..", "snow-globe.mp4")
WV, HV, TOP = 1080, 1920, 1200
COVER = 10.75                                            # every window lit, the star on the spire, the glass shining
FILES = ("snowglobe.py", "music.py")
SRC = {f: open(os.path.join(HERE, f)).read().splitlines() for f in FILES}
FN = {f: {n.name: (n.lineno, n.end_lineno) for n in ast.parse("\n".join(SRC[f])).body if isinstance(n, ast.FunctionDef)} for f in FILES}
NAMES = set().union(*FN.values()) | {"np", "math", "music"}
N = snowglobe.NOTES
# what the globe is doing, second by second: (from, what, the file, the function to watch)
ACTS = [(0.0, "the shake", 0, "tilt"), (music.CLICKS[0], "winding the key", 1, "ratchet"), (1.0, "winding the key", 0, "key"),
        (music.T0, "a window a note", 1, "melody"), (2.66, "a window a note", 0, "levels"), (3.62, "a window a note", 0, "flakes"),
        (N[12], "the lamp post", 0, "shade_inner"), (N[13], "the church", 0, "village"), (N[16], "the clock", 1, "score"),
        (6.5, "snow settling", 0, "snow_in"), (7.9, "through the glass", 0, "globe"), (music.T_BELLS, "the bells answer", 1, "tine"),
        (10.4, "all lit", 0, "hilite"), (11.3, "snow outside", 0, "snow_out"), (12.3, "all lit", 0, "dots"),
        (music.T_DOWN, "the spring runs down", 1, "when"), (14.5, "lights out", 0, "levels"), (15.9, "lights out", 1, "spring"),
        (music.T_LAST, "the last note", 1, "music_box"), (18.0, "quiet", 0, "flakes_at"), (music.T_SHAKE, "the shake", 0, "tilt")]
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
    info = snowglobe.INFO
    notes = [n for n in music.MELODY if n[0] <= t < n[0] + n[1] * music.BEAT * 1.6 + 0.3]
    note = f"♪ {notes[-1][2]:<3}" if notes else "♪ ·  "
    d.rectangle((0, HV - TOP - 40, WV, HV - TOP), fill=(30, 33, 44))
    d.text((24, HV - TOP - 33), f"{note} · {phase} · windows {info['windows']}/14 · spring {info['spring']:.2f} · {fn}()", font=small, fill=(160, 166, 190))
    return im


def frame(i):
    t = i / FPS
    f = Image.new("RGB", (WV, HV))
    f.paste(Image.fromarray(snowglobe.dots(snowglobe.scene(t), i)), (0, 0))
    f.paste(editor(t), (0, TOP))
    return f


def raw(i):
    return frame(i).tobytes()


if __name__ == "__main__":
    wav = os.path.join(HERE, "music.wav")
    if not os.path.exists(wav):
        subprocess.run([sys.executable, os.path.join(HERE, "music.py")], check=True)
    ff = subprocess.Popen(["ffmpeg", "-loglevel", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{WV}x{HV}", "-r", str(FPS), "-i", "-",
                           "-i", wav, "-map", "0:v", "-map", "1:a", "-c:v", "libx264", "-preset", "slow", "-crf", "20", "-pix_fmt", "yuv420p",
                           "-c:a", "aac", "-b:a", "192k", "-t", str(SEC), "-movflags", "+faststart", OUT], stdin=subprocess.PIPE)
    with Pool(os.cpu_count()) as pool:                           # every frame stands alone, so they can be drawn side by side
        for i, f in enumerate(pool.imap(raw, range(round(SEC * FPS)), chunksize=4)):
            if i == int(COVER * FPS):
                Image.frombytes("RGB", (WV, HV), f).save(os.path.join(HERE, "..", "cover.jpg"), quality=90)
            ff.stdin.write(f)
    ff.stdin.close(); ff.wait()
