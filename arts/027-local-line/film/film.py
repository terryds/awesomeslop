# film.py: the reel. Top: line.scene(t) at 6x. Bottom: line.py itself in an editor, the line being run highlighted.
import os
import ast, re, subprocess, sys
import numpy as np
from PIL import Image, ImageDraw, ImageFont
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import line

FPS, SEC, OUT = 30, 32.0, sys.argv[1] if len(sys.argv) > 1 else "picture.mp4"
WV, HV, TOP = 1080, 1920, 1200
SRC = open(os.path.join(HERE, "line.py")).read().splitlines()
FN = {n.name: (n.lineno, n.end_lineno) for n in ast.parse("\n".join(SRC)).body if isinstance(n, ast.FunctionDef)}
ACTIVE = {0: ["snowcap", "river"], 1: ["falling", "moon"], 2: ["mist", "fireflies"], 3: ["train", "lamps"]}   # per season: (day, night)
font = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf", 24)
small = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf", 22)
KW = set("def return for in if else import from as while and or not None True False continue lambda".split())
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


def editor(t):
    k, f, day = line.timeline(t)
    fn = ACTIVE[k][0 if day > 0.5 else 1]
    a, b = FN[fn]
    u = (t % 4) / 4
    cur = a + int(u * (b - a))                       # the cursor walks through the function being run
    im = Image.new("RGB", (WV, HV - TOP), BG); d = ImageDraw.Draw(im)
    d.rectangle((0, 0, WV, 52), fill=(30, 33, 44))
    d.text((24, 13), "line.py", font=small, fill=(222, 226, 236))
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
    season = line.SEASONS[k]["name"]
    clock = (6 + (t % 8) / 8 * 24) % 24              # each season's 8 seconds is one whole day, from 06:00
    d.rectangle((0, HV - TOP - 40, WV, HV - TOP), fill=(30, 33, 44))
    d.text((24, HV - TOP - 33), f"{season} · {'day' if day > 0.5 else 'night'} · {int(clock):02d}:{int(clock % 1 * 60):02d} · {fn}()", font=small, fill=(160, 166, 190))
    d.text((WV - 24 - d.textlength("for aizu", font=small), HV - TOP - 33), "for aizu", font=small, fill=(110, 118, 140))
    return im


if __name__ == "__main__":
    music = os.path.join(HERE, "music.mp3")
    ff = subprocess.Popen(["ffmpeg", "-loglevel", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{WV}x{HV}", "-r", str(FPS), "-i", "-",
                           "-i", music, "-map", "0:v", "-map", "1:a", "-c:v", "libx264", "-preset", "slow", "-crf", "20", "-pix_fmt", "yuv420p",
                           "-af", f"afade=t=in:d=0.3,afade=t=out:st={SEC - 1.2}:d=1.2", "-c:a", "aac", "-b:a", "160k", "-t", str(SEC),
                           "-movflags", "+faststart", OUT], stdin=subprocess.PIPE)
    for i in range(int(SEC * FPS)):
        t = i / FPS
        frame = Image.new("RGB", (WV, HV))
        frame.paste(Image.fromarray(line.scene(t).repeat(6, 0).repeat(6, 1)), (0, 0))
        frame.paste(editor(t), (0, TOP))
        if i == 2 * FPS:
            frame.save(os.path.join(HERE, "..", "cover.jpg"), quality=90)      # winter day, train on the bridge
        ff.stdin.write(frame.tobytes())
    ff.stdin.close(); ff.wait()
