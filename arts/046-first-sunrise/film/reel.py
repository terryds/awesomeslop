"""The reel: the embroidery on top (1080x1200), and under it the code that is placing the stitches right now,
in an editor (1080x720): tabs, line numbers, the function at work highlighted, a status line.
    reel.py frames OUTDIR [first last]     540x960 frames for the rough cut
    reel.py still OUT.png T                one full-size 1080x1920 frame
"""
import ast, os, re, sys, time
from PIL import Image, ImageDraw, ImageFont
HERE = os.path.dirname(os.path.abspath(__file__))
import film, motion

FPS = 15

WV, HV, TOP = 1080, 1920, 1200
FILES = ("village.py", "motion.py", "core.c")
SRC = {f: open(os.path.join(HERE, f)).read().splitlines() for f in FILES}

def py_functions(src):
    return {n.name: (n.lineno, n.end_lineno) for n in ast.parse("\n".join(src)).body if isinstance(n, ast.FunctionDef)}
def c_function(src, name):
    """The comment block above a C function, down to its closing brace."""
    k = next(i for i, l in enumerate(src) if re.match(r"static inline \w+ %s\(" % name, l))
    a = k
    while src[a - 1].startswith("//"): a -= 1
    b = next(i for i in range(k, len(src)) if src[i] == "}")
    return a + 1, b + 1
FN = {f: py_functions(SRC[f]) for f in FILES[:2]}
FN["core.c"] = {"sheen": c_function(SRC["core.c"], "sheen")}
# what the picture is doing, second by second: (from, what, file, the function at work)
ACTS = [(0.0, "the needle races across", 1, "sew"), (1.5, "windows light up", 0, "window"),
        (3.3, "gold thread round the pine", 0, "spiral"), (5.2, "fairy lights", 0, "fairy_lights"), (7.7, "one continuous take", 1, "camera"),
        (8.9, "quiet blue snow", 0, "calm"), (9.9, "a cat in white floss", 0, "cat_face"), (10.9, "snow on its nose", 1, "nose_knot"),
        (11.9, "a blink, a shake", 1, "head"), (12.9, "the sheen of silk", 2, "sheen"), (14.5, "the last train", 1, "train_x"),
        (16.5, "a sashiko river", 0, "river"), (19.5, "first light", 0, "dawn_sky"), (21.3, "hatsuhinode", 0, "sun"),
        (22.7, "three cranes", 0, "crane"), (24.3, "four poses, one wing beat", 1, "beat"), (25.3, "wings in thread", 1, "spread"),
        (26.2, "across the dawn", 1, "flight"), (26.9, "unpicked, thread by thread", 1, "unpick"), (29.0, "the needle comes back", 1, "rewind")]
MONO = "/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf"
font, small, tiny = ImageFont.truetype(MONO, 24), ImageFont.truetype(MONO, 22), ImageFont.truetype(MONO, 19)
KW = set("def return for in if else elif import from as while and or not None True False continue lambda class pass is "
         "float int static inline void const".split())
NAMES = {n for f in FILES for n in FN[f]} | {"np", "s", "fill", "satin", "stem", "mix", "Curve", "C", "rng", "hashf", "vn", "sstep", "powf", "sqrtf", "fmaxf"}
BG, BAR, GUT, HL, BAND = (20, 22, 34), (28, 31, 46), (86, 92, 120), (48, 54, 80), (26, 29, 44)
TXT, DIM, COM, STR, NUM, KWC, NAM, GOLD = (222, 226, 236), (120, 126, 150), (112, 122, 150), (152, 200, 120), (236, 160, 100), (198, 140, 236), (120, 180, 240), (236, 190, 96)

def docstring_lines(src):
    """Lines that lie inside a triple-quoted string."""
    out, inside = set(), False
    for i, l in enumerate(src):
        k = l.count('"""')
        if inside or k: out.add(i)
        if k % 2: inside = not inside
    return out
DOC = {f: docstring_lines(SRC[f]) if f.endswith(".py") else set() for f in FILES}

def tokens(text, c_code, doc):
    if doc: return [(text, STR)]
    if text.lstrip().startswith("//" if c_code else "#"): return [(text, COM)]
    out = []
    com = r"(//.*$)" if c_code else r"(#.*$)"
    for m in re.finditer(com + r'|("[^"]*"|\'[^\']*\')|(\b\d+\.?\d*f?\b)|([A-Za-z_]\w*)|(\s+)|(.)', text):
        t = m.group(0)
        col = COM if m.group(1) else STR if m.group(2) else NUM if m.group(3) else TXT
        if m.group(4): col = KWC if t in KW else NAM if t in NAMES else TXT
        out.append((t, col))
    return out

def editor(t, info):
    k = max(i for i, a in enumerate(ACTS) if a[0] <= t)
    t0, phase, which, fn = ACTS[k]
    t1 = ACTS[k + 1][0] if k + 1 < len(ACTS) else motion.END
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
    d.text((WV - 24 - d.textlength("● stitching", font=small), 13), "● stitching", font=small, fill=(120, 220, 140))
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
        for tok, col in tokens(src[n - 1][:69], name.endswith(".c"), (n - 1) in DOC[name]):
            d.text((x, y), tok, font=font, fill=col); x += d.textlength(tok, font=font)
    d.rectangle((0, HV - TOP - 40, WV, HV - TOP), fill=BAR)
    status = f"{phase} · {info['n']:,} stitches · lens {info['view'][2]:.1f}x · {fn}()"
    d.text((24, HV - TOP - 33), status, font=small, fill=(160, 166, 190))
    return im

def frame(t, ss=2):
    if t > motion.END - 0.034: t = 0.0                          # the loop closes on the same frame, picture and code
    T = {}
    f = Image.new("RGB", (WV, HV))
    pic = Image.fromarray(film.frame(t, ss=ss, timing=T))
    d = ImageDraw.Draw(pic)                                     # the tiny readout in the corner of the picture
    txt = f"stitches {T['n']:,} · thread {motion.thread(t)}"
    pic.paste(Image.new("RGB", (int(d.textlength(txt, font=tiny)) + 24, 30), (14, 16, 30)), (10, TOP - 40))
    d.text((22, TOP - 36), txt, font=tiny, fill=(170, 176, 204))
    f.paste(pic, (0, 0)); f.paste(editor(t, T), (0, TOP))
    return f, T

if __name__ == "__main__":
    mode, out = sys.argv[1], sys.argv[2]
    if mode == "still":
        f, T = frame(float(sys.argv[3])); f.save(out); print(out, T)
    else:
        # draft OUT fps first last [step]: 540x960 PNGs (rendered at 1x, halved) ; full OUT 30 first last: 1080x1920 JPEGs. Existing frames are kept.
        FPS = int(sys.argv[3]); N = int(round(motion.END * FPS))
        a = int(sys.argv[4]) if len(sys.argv) > 4 else 0; b = min(int(sys.argv[5]), N) if len(sys.argv) > 5 else N
        st = int(sys.argv[6]) if len(sys.argv) > 6 else 1
        os.makedirs(out, exist_ok=True); t0 = time.time()
        for i in range(a, b, st):
            fn = os.path.join(out, "f%04d.%s" % (i, "png" if mode == "draft" else "jpg"))
            if os.path.exists(fn): continue
            f, T = frame(i / FPS, ss=1 if mode == "draft" else 2)
            if mode == "draft": f.reduce(2).save(fn + ".tmp.png", compress_level=1); os.replace(fn + ".tmp.png", fn)
            else: f.save(fn + ".tmp.jpg", quality=96, subsampling=0); os.replace(fn + ".tmp.jpg", fn)
            print("frame %d t %.3f stitches %d  %.1fs" % (i, i / FPS, T["n"], time.time() - t0), flush=True)
        print("done", a, b, "%.1fs" % (time.time() - t0), flush=True)
