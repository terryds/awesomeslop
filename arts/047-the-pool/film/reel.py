"""The reel: the photograph on top (1080x1200), and under it the code that is making it right now,
in an editor (1080x720): tabs, line numbers, the function at work highlighted, a status line.
    reel.py still OUT.png T PICTURE.png        one full-size 1080x1920 frame from a finished 1080x1200 picture
"""
import ast, os, sys
from PIL import Image, ImageDraw, ImageFont
HERE = os.path.dirname(os.path.abspath(__file__))
import re
import pool as P

WV, HV, TOP = 1080, 1920, 1200
FILES = ("pool.py", "build.py", "comp.py")
SRC = {f: open(os.path.join(HERE, f)).read().splitlines() for f in FILES}
FN = {f: {n.name: (n.lineno, n.end_lineno) for n in ast.parse("\n".join(SRC[f])).body if isinstance(n, ast.FunctionDef)} for f in FILES}
# what the picture is doing, second by second: (from, what, file, the function at work)
ACTS = [(0.0, "the tubes strike, row by row", 0, "lights_on"),
        (1.6, "eight bays of arches", 1, "hall"),
        (2.6, "an arch is a hole in a wall", 1, "arch"),
        (3.5, "tiles, grout, a hair of tilt", 1, "tiles"),
        (4.8, "twenty years of standing water", 1, "wear"),
        (5.9, "a chair on the water", 1, "chair"),
        (8.3, "it turns, by itself", 0, "chair_turn"),
        (9.3, "its feet dent the water", 1, "contact"),
        (10.3, "the same stairs, twice", 1, "stairs"),
        (12.0, "rust under the rail", 1, "rust_runs"),
        (13.4, "a cheap camera", 2, "photograph"),
        (15.3, "a shaft open to a white sky", 1, "shaft"),
        (17.3, "a slide out of the wall", 1, "slide"),
        (18.9, "still water, a mirror far off", 1, "flood"),
        (20.9, "rings with nobody there", 0, "ripple"),
        (22.3, "a door 2.5 times too big", 1, "door"),
        (25.6, "one slow path, no cuts", 0, "camera"),
        (27.9, "the lights die, the far end first", 0, "row_off"),
        (33.3, "the black doorway", 0, "drift")]
MONO = "/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf"
font, small = ImageFont.truetype(MONO, 24), ImageFont.truetype(MONO, 22)
KW = set("def return for in if else elif import from as while and or not None True False continue lambda class pass is global try except assert".split())
NAMES = {n for f in FILES for n in FN[f]} | {"np", "P", "kit", "math"} | set("wall flat ring slab box cyl annulus tube sweep spline loft sheet lamp part sin cos exp sqrt frac lo hi gt clamp lerp mix band noise curve".split())
BG, BAR, GUT, HL, BAND = (20, 22, 34), (28, 31, 46), (86, 92, 120), (48, 54, 80), (26, 29, 44)
TXT, DIM, COM, STR, NUM, KWC, NAM, GOLD = (222, 226, 236), (120, 126, 150), (112, 122, 150), (152, 200, 120), (236, 160, 100), (198, 140, 236), (120, 180, 240), (110, 214, 204)

def docstring_lines(src):
    """Lines that lie inside a triple-quoted string."""
    out, inside = set(), False
    for i, l in enumerate(src):
        k = l.count('"""')
        if inside or k: out.add(i)
        if k % 2: inside = not inside
    return out
DOC = {f: docstring_lines(SRC[f]) for f in FILES}

def tokens(text, doc):
    if doc: return [(text, STR)]
    if text.lstrip().startswith("#"): return [(text, COM)]
    out = []
    for m in re.finditer(r'("[^"]*"|\'[^\']*\')|(#.*$)|(\b\d+\.?\d*\b)|([A-Za-z_]\w*)|(\s+)|(.)', text):
        t = m.group(0)
        col = STR if m.group(1) else COM if m.group(2) else NUM if m.group(3) else TXT
        if m.group(4): col = KWC if t in KW else NAM if t in NAMES else TXT
        out.append((t, col))
    return out

def editor(t):
    k = max(i for i, a in enumerate(ACTS) if a[0] <= t)
    t0, phase, which, fn = ACTS[k]
    t1 = ACTS[k + 1][0] if k + 1 < len(ACTS) else P.END
    name = FILES[which]; src = SRC[name]
    a, b = FN[name][fn]
    cur = a + int((t - t0) / (t1 - t0) * (b - a + 0.999))        # the cursor walks through the function at work
    im = Image.new("RGB", (WV, HV - TOP), BG); d = ImageDraw.Draw(im)
    d.rectangle((0, 0, WV, 52), fill=BAR)
    x = 0
    for i, nm in enumerate(FILES):                              # tabs, the open one lit
        w = int(d.textlength(nm, font=small)) + 48
        if i == which:
            d.rectangle((x, 0, x + w, 52), fill=BG); d.rectangle((x, 0, x + w, 3), fill=GOLD)
        d.text((x + 24, 13), nm, font=small, fill=TXT if i == which else DIM)
        x += w
    d.text((WV - 24 - d.textlength("● rendering", font=small), 13), "● rendering", font=small, fill=(120, 220, 140))
    lh, top = 32, 62
    rows = (HV - TOP - top - 42) // lh
    first = max(1, min(len(src) - rows + 1, cur - rows // 2))
    for i in range(rows):
        n = first + i
        if n > len(src): break
        y = top + i * lh
        if a <= n <= b: d.rectangle((0, y - 3, WV, y + lh - 3), fill=BAND); d.rectangle((0, y - 3, 4, y + lh - 3), fill=GOLD)
        if n == cur: d.rectangle((4, y - 3, WV, y + lh - 3), fill=HL)
        d.text((12, y), f"{n:>3}", font=font, fill=GUT if n != cur else GOLD)
        x = 70
        for tok, col in tokens(src[n - 1][:69], (n - 1) in DOC[name]):
            d.text((x, y), tok, font=font, fill=col); x += d.textlength(tok, font=font)
    d.rectangle((0, HV - TOP - 40, WV, HV - TOP), fill=BAR)
    status = f"{phase} · {t:4.1f} s · {P.drift(t):4.1f} m in · {P.room(t)} · {fn}()"
    d.text((24, HV - TOP - 33), status, font=small, fill=(160, 166, 190))
    return im

def frame(t, picture):
    f = Image.new("RGB", (WV, HV))
    f.paste(picture.convert("RGB").resize((WV, TOP)), (0, 0)); f.paste(editor(t), (0, TOP))
    return f

if __name__ == "__main__":
    out, t, pic = sys.argv[2], float(sys.argv[3]), sys.argv[4]
    frame(t, Image.open(pic)).save(out)
