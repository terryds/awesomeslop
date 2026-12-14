# film.py: the reel. Top: lightshow.scene(lightshow.show(t)) through the dot-matrix finish.
# Bottom: the code itself in an editor (lightshow.py, and music.py when a player is the point), the function that
# matters right now highlighted, a readout of the show in the tab bar and a status line with the notes being played.
import ast, os, re, subprocess, sys
from multiprocessing import Pool
import numpy as np
from PIL import Image, ImageDraw, ImageFont
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import lightshow, music

FPS, SEC, OUT = 30, music.LOOP, sys.argv[1] if len(sys.argv) > 1 else os.path.join(HERE, "..", "light-show.mp4")
WV, HV, TOP = 1080, 1920, 1200
COVER = music.T_HIT + 0.12                               # the last chord: everything lit, the star bursting
KEEP = os.environ.get("LIGHT_SHOW_FRAMES")               # a folder to keep rendered scene frames in, so a second run is quick
FILES = ("lightshow.py", "music.py")
SRC = {f: open(os.path.join(HERE, f)).read().splitlines() for f in FILES}
FN = {f: {n.name: (n.lineno, n.end_lineno) for n in ast.parse("\n".join(SRC[f])).body if isinstance(n, ast.FunctionDef)} for f in FILES}
NAMES = set().union(*FN.values()) | {"np", "math", "music"}
# what the editor is looking at, second by second: (from, the file, the function to watch)
ACTS = [(0.0, 0, "snowfall"), (music.T_INTRO, 1, "twang"), (3.4, 0, "roofline"), (music.T_BAND, 0, "show"), (7.4, 1, "kick"), (8.6, 0, "spruce"),
        (9.9, 1, "snare"), (11.1, 0, "windows"), (12.3, 1, "upright"), (13.6, 0, "reindeer"), (14.9, 1, "hat"), (music.T_NEIGH, 1, "cymbal"),
        (music.T_SWING, 0, "arms"), (19.4, 1, "sleigh"), (20.9, 0, "path_lights"), (22.6, 1, "guitar"), (24.2, 0, "levels"), (25.7, 0, "scene"),
        (music.T_STOPS, 1, "drums"), (music.T_HIT, 0, "star")]
font = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf", 24)
small = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf", 22)
KW = set("def return for in if else elif import from as while and or not None True False continue lambda global with".split())
BG, GUT, HL = (22, 24, 32), (90, 96, 120), (44, 50, 70)
LAMP = dict(guitar=(240, 96, 80), kick=(110, 220, 130), snare=(255, 214, 150), bass=(170, 214, 255), hat=(240, 120, 110), bells=(110, 150, 255),
            crash=(255, 190, 110))                       # the dot in the readout takes the colour of the string that just fired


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


def readout(info):
    return f"bpm {music.BPM} · bulbs {info['lit']}/{info['bulbs']} · channel {info['channel'] or '-'}"


def editor(t, info):
    k = max(i for i, a in enumerate(ACTS) if a[0] <= t)
    t0, which, fn = ACTS[k]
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
    text = readout(info)                                         # the live readout, at the right of the tab bar
    x = WV - 24 - int(d.textlength(text, font=small))
    d.text((x, 13), text, font=small, fill=(170, 176, 200))
    d.ellipse((x - 30, 17, x - 12, 35), fill=LAMP.get(info["channel"], (60, 64, 80)))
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
    note = f"♪ {info['note']:<3} guitar" if info["note"] else "♪ ·   guitar"
    low = f"{info['bass']:<3} bass" if info["bass"] else "·   bass"
    d.rectangle((0, HV - TOP - 40, WV, HV - TOP), fill=(30, 33, 44))
    d.text((24, HV - TOP - 33), f"{note} · {low} · {info['part']} · {fn}()", font=small, fill=(160, 166, 190))
    return im


def shot(i):
    """one frame of the picture, and what the show says about itself. A frame is on screen from i/30 to (i+1)/30,
    so it shows the show as it is in the middle of that: a light is never more than a sixtieth of a second off its note"""
    path = os.path.join(KEEP, f"{i:04d}.npz") if KEEP else None
    if path and os.path.exists(path):
        z = np.load(path, allow_pickle=True)
        return z["img"], z["info"].item()
    img = lightshow.scene(lightshow.show((i + 0.5) / FPS))
    info = dict(lightshow.INFO, **lightshow.SAYS)
    if path:
        np.savez_compressed(path + ".tmp.npz", img=img, info=np.array(info, dtype=object))
        os.replace(path + ".tmp.npz", path)
    return img, info


def frame(i, img, info):
    f = Image.new("RGB", (WV, HV))
    f.paste(Image.fromarray(lightshow.dots(img, i)), (0, 0))
    f.paste(editor((i + 0.5) / FPS, info), (0, TOP))
    return f


if __name__ == "__main__":
    wav = os.path.join(HERE, "music.wav")
    if not os.path.exists(wav):
        subprocess.run([sys.executable, os.path.join(HERE, "music.py")], check=True)
    if KEEP:
        os.makedirs(KEEP, exist_ok=True)
    lightshow.stage()                                            # cast the street once, before the workers split off
    ff = subprocess.Popen(["ffmpeg", "-loglevel", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{WV}x{HV}", "-r", str(FPS), "-i", "-",
                           "-i", wav, "-map", "0:v", "-map", "1:a", "-c:v", "libx264", "-preset", "slow", "-crf", os.environ.get("CRF", "20"),
                           "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "192k", "-t", str(SEC), "-movflags", "+faststart", OUT], stdin=subprocess.PIPE)
    with Pool(os.cpu_count()) as pool:
        for i, (img, info) in enumerate(pool.imap(shot, range(int(SEC * FPS)), 4)):
            f = frame(i, img, info)
            if i == int(COVER * FPS):
                f.save(os.path.join(HERE, "..", "cover.jpg"), quality=90)
            ff.stdin.write(f.tobytes())
            if i % 30 == 0:
                print(i, info["part"], readout(info), flush=True)
    ff.stdin.close(); ff.wait()
