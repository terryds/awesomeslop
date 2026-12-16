# film.py: the reel. Top: drones.Sky().frame(t), the night sky as characters. Bottom: the code itself in an
# editor (drones.py, and music.py when the sound is the point), the function that matters right now
# highlighted, and a status line with the show's clock, the note being played and the formation in the air.
# The picture takes its clock from the score: music.BEAT is the only tempo there is.
import ast, os, re, subprocess, sys
from multiprocessing import Process
from PIL import Image, ImageDraw, ImageFont
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import drones, music

FPS, SEC, OUT = 30, music.LOOP, sys.argv[1] if len(sys.argv) > 1 else os.path.join(HERE, "..", "new-year.mp4")
WV, HV, TOP = 1080, 1920, 1200
FRAMES = int(round(SEC * FPS))
COVER = (music.ZERO + 13.6) * music.BEAT                 # "2027", shells open on both flanks and above it
FILES = ("drones.py", "music.py")
SRC = {f: open(os.path.join(HERE, f)).read().splitlines() for f in FILES}
FN = {f: {} for f in FILES}
for f in FILES:
    for n in ast.walk(ast.parse("\n".join(SRC[f]))):
        if isinstance(n, ast.FunctionDef) and n.name not in FN[f]:
            FN[f][n.name] = (n.lineno, n.end_lineno)
NAMES = set().union(*FN.values()) | {"np", "math", "music"}
# what the show is doing, beat by beat: (from beat, the file, the function to watch)
ACTS = [(0, 0, "f_hook"), (1.3, 0, "text_mask"), (2.6, 0, "assign"), (4, 0, "ideal"), (5.4, 0, "f_sphere"), (6.6, 0, "spin"),
        (7.8, 0, "step"), (9, 0, "lattice"), (10, 0, "f_digit"), (12.5, 1, "tick"), (15, 1, "countdown"), (18, 0, "glide"),
        (20, 0, "f_burst"), (21.5, 1, "boom"), (23, 0, "fireworks"), (24.5, 0, "fly"), (26, 0, "f_year"), (29, 1, "lead"),
        (32, 0, "shell_stars"), (34.5, 0, "reflect"), (38, 1, "shells"), (41, 0, "draw_water"), (44, 1, "music_box"),
        (47, 0, "fireworks"), (50, 1, "band"), (53, 0, "pixels"), (55.5, 0, "assign"), (57.3, 0, "stroke"), (59, 0, "f_hook")]
font = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf", 24)
small = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf", 22)
KW = set("def return for in if else elif import from as while and or not None True False continue lambda class pass try except break".split())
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
    beat = t / music.BEAT
    k = max(i for i, a in enumerate(ACTS) if a[0] <= beat + 1e-6)
    b0, which, fn = ACTS[k]
    b1 = ACTS[k + 1][0] if k + 1 < len(ACTS) else music.BEATS
    if k == 0: b0 = ACTS[-1][0] - music.BEATS                    # the last act runs on into the first: one walk across the seam
    if k == len(ACTS) - 1: b1 = music.BEATS + ACTS[1][0]
    src = SRC[FILES[which]]
    a, b = FN[FILES[which]][fn]
    cur = a + int((beat - b0) / (b1 - b0) * (b - a + 0.999))     # the cursor walks through the function being run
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
    notes = [n for n in music.MELODY if n[0] <= t + 1e-6 < n[0] + n[1] * music.BEAT]
    note = f"♪ {notes[-1][2]:<3}" if notes else "♪ ·  "
    d.rectangle((0, HV - TOP - 40, WV, HV - TOP), fill=(30, 33, 44))
    d.text((24, HV - TOP - 33), f"{info['clock']} · {note} · formation {info['name']} · {fn}()", font=small, fill=(160, 166, 190))
    return im


def frames(first, last):
    """frames first..last-1, one after another: the flock and the water are simulated, so they are run in order"""
    sky = drones.Sky()
    for i in range(first, last):
        t = i / FPS
        f = Image.new("RGB", (WV, HV))
        f.paste(sky.frame(t)[0], (0, 0))
        f.paste(editor(t, sky.info), (0, TOP))
        yield i, f


def part(first, last, path):
    """one stretch of the film, kept lossless until the halves are joined"""
    ff = subprocess.Popen(["ffmpeg", "-loglevel", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{WV}x{HV}", "-r", str(FPS), "-i", "-",
                           "-c:v", "libx264rgb", "-preset", "ultrafast", "-qp", "0", path], stdin=subprocess.PIPE)
    for i, f in frames(first, last):
        if i == int(COVER * FPS):
            f.save(os.path.join(HERE, "..", "cover.jpg"), quality=90)
        ff.stdin.write(f.tobytes())
    ff.stdin.close(); ff.wait()


if __name__ == "__main__":
    if OUT.endswith(".png"):                             # python film.py still.png 12.0 (a beat)
        i = int(float(sys.argv[2]) * music.BEAT * FPS)
        next(frames(i, i + 1))[1].save(OUT); sys.exit()
    wav = os.path.join(HERE, "music.wav")
    subprocess.run([sys.executable, os.path.join(HERE, "music.py")], check=True)
    crf = sys.argv[2] if len(sys.argv) > 2 else "19"
    cuts = [0, FRAMES // 2, FRAMES]                      # two halves at once: every frame is a pure function of its time
    parts = [OUT + f".part{k}.mkv" for k in range(len(cuts) - 1)]
    jobs = [Process(target=part, args=(cuts[k], cuts[k + 1], parts[k])) for k in range(len(parts))]
    [j.start() for j in jobs]; [j.join() for j in jobs]
    lst = OUT + ".parts.txt"
    open(lst, "w").write("".join(f"file '{os.path.abspath(p)}'\n" for p in parts))
    subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-f", "concat", "-safe", "0", "-i", lst, "-i", wav, "-map", "0:v", "-map", "1:a",
                    "-c:v", "libx264", "-preset", "slow", "-crf", crf, "-pix_fmt", "yuv420p", "-r", str(FPS),
                    "-c:a", "aac", "-b:a", "192k", "-t", str(SEC), "-movflags", "+faststart", OUT], check=True)
    for p in parts + [lst]:
        os.remove(p)
