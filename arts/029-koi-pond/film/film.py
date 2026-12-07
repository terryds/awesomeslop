# film.py: the reel. Top: pond.Pond().frame(t), the pond as characters. Bottom: pond.py itself in an editor,
# the function that matters right now highlighted, and a status line with the pond's own clock.
import ast, os, re, subprocess, sys
from PIL import Image, ImageDraw, ImageFont
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import pond

FPS, SEC, OUT = 30, 32.0, sys.argv[1] if len(sys.argv) > 1 else "picture.mp4"
WV, HV, TOP = 1080, 1920, 1200
COVER = 16.0                                             # golden hour, both koi in the open
SRC = open(os.path.join(HERE, "pond.py")).read().splitlines()
FN = {n.name: (n.lineno, n.end_lineno) for n in ast.walk(ast.parse("\n".join(SRC))) if isinstance(n, ast.FunctionDef)}
# what the day is doing, second by second: (from, the function to watch)
ACTS = [(0.0, "light"), (1.6, "mist"), (3.4, "shadows"), (5.4, "draw_pads"), (7.0, "dapple"), (8.4, "caustic"), (10.2, "swim"),
        (12.2, "fin"), (13.8, "step"), (15.4, "draw_ripples"), (17.0, "sparkle"), (18.4, "grade"), (20.0, "draw_lamp"),
        (21.8, "draw_sky"), (24.0, "stroke"), (25.6, "fireflies"), (27.4, "pixels"), (29.6, "light")]
font = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf", 24)
small = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf", 22)
KW = set("def return for in if else elif import from as while and or not None True False continue lambda class pass".split())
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
        elif m.group(4): col = (198, 140, 236) if t in KW else (120, 180, 240) if t in FN or t in ("np", "math") else (222, 226, 236)
        else: col = (222, 226, 236)
        out.append((t, col))
    return out


def editor(t, info):
    k = max(i for i, a in enumerate(ACTS) if a[0] <= t)
    t0, fn = ACTS[k]
    t1 = ACTS[k + 1][0] if k + 1 < len(ACTS) else SEC
    a, b = FN[fn]
    cur = a + int((t - t0) / (t1 - t0) * (b - a + 0.999))        # the cursor walks through the function being run
    im = Image.new("RGB", (WV, HV - TOP), BG); d = ImageDraw.Draw(im)
    d.rectangle((0, 0, WV, 52), fill=(30, 33, 44))
    d.text((24, 13), "pond.py", font=small, fill=(222, 226, 236))
    d.text((WV - 330, 13), "● running · 30 fps", font=small, fill=(120, 220, 140))
    lh, top = 32, 64
    rows = (HV - TOP - top - 44) // lh
    first = max(1, min(len(SRC) - rows + 1, cur - rows // 2))
    for i in range(rows):
        n = first + i
        if n > len(SRC): break
        y = top + i * lh
        if n == cur: d.rectangle((0, y - 3, WV, y + lh - 5), fill=HL)
        d.text((14, y), f"{n:>3}", font=font, fill=GUT if n != cur else (230, 200, 120))
        x = 76
        for tok, col in tokens(SRC[n - 1][:66]):
            d.text((x, y), tok, font=font, fill=col); x += d.textlength(tok, font=font)
    h = info["clock"]
    d.rectangle((0, HV - TOP - 40, WV, HV - TOP), fill=(30, 33, 44))
    d.text((24, HV - TOP - 33), f"{int(h):02d}:{int(h % 1 * 60):02d} · {info['name']} · {info['chars']} chars · {fn}()", font=small, fill=(160, 166, 190))
    return im


POND = pond.Pond(warm=pond.LOOP)                         # one whole loop of water before the first frame, so the last frame meets it


def frame(i):
    t = i / FPS
    f = Image.new("RGB", (WV, HV))
    f.paste(POND.frame(t)[0], (0, 0))
    f.paste(editor(t, POND.info), (0, TOP))
    return f


if __name__ == "__main__":
    if OUT.endswith(".png"):                             # python film.py still.png 16.0
        frame(int(float(sys.argv[2]) * FPS)).save(OUT); sys.exit()
    music = os.path.join(HERE, "music.mp3")
    ff = subprocess.Popen(["ffmpeg", "-loglevel", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{WV}x{HV}", "-r", str(FPS), "-i", "-",
                           "-i", music, "-map", "0:v", "-map", "1:a", "-c:v", "libx264", "-preset", "slow", "-crf", "20", "-pix_fmt", "yuv420p",
                           "-af", f"afade=t=in:d=0.3,afade=t=out:st={SEC - 1.2}:d=1.2", "-c:a", "aac", "-b:a", "160k", "-t", str(SEC),
                           "-movflags", "+faststart", OUT], stdin=subprocess.PIPE)
    for i in range(int(SEC * FPS)):
        f = frame(i)
        if i == int(COVER * FPS):
            f.save(os.path.join(HERE, "..", "cover.jpg"), quality=90)
        ff.stdin.write(f.tobytes())
    ff.stdin.close(); ff.wait()
