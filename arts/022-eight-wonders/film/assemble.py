# About Green v2: 8 wonders, each built up on its group of four hits: cube -> clay -> flat colour -> photoreal final.
import subprocess, sys
from PIL import Image
W, H, FPS = 1080, 1920, 24
LOOP = 8.709
HITS = [(0.10, 0.36, 0.63, 0.89), (2.24, 2.52, 2.79, 3.05), (4.40, 4.67, 4.93, 5.20), (6.55, 6.82, 7.09, 7.36)]
import os
if os.environ.get("GRID"):   # a steady bar grid: bar b starts at T0 + b*BAR, four hits an eighth note apart
    T0, BAR = map(float, os.environ["GRID"].split(","))
    GROUPS = [tuple(T0 + b * BAR + k * BAR / 8 for k in range(4)) for b in range(8)]; END = T0 + 8 * BAR
else:
    GROUPS = HITS + [tuple(h + LOOP for h in g) for g in HITS]; END = 2 * LOOP
WONDERS = ["pyramids", "wall", "petra", "christ", "colosseum", "chichen", "taj", "machu"]
REF = {"pyramids": 12, "wall": 1, "petra": 12, "christ": 12, "colosseum": 1, "chichen": 12, "taj": 1, "machu": 12}
def cover(im):
    im = im.convert("RGB"); s = max(W / im.width, H / im.height)
    im = im.resize((round(im.width * s), round(im.height * s)), Image.LANCZOS)
    x, y = (im.width - W) // 2, (im.height - H) // 2; return im.crop((x, y, x + W, y + H))
def zoom(im, k):
    if k <= 1.0001: return im
    w, h = W / k, H / k; x, y = (W - w) / 2, (H - h) / 2
    return im.crop((x, y, x + w, y + h)).resize((W, H), Image.BILINEAR)
cube = [cover(Image.open(f"frames/cube_{i:04d}.png")) for i in range(1, 22)]
stages = {}
for w in WONDERS:
    stages[w] = (cover(Image.open(f"stages/{w}_clay_{REF[w]:04d}.png")),
                 cover(Image.open(f"stages/{w}_flat_{REF[w]:04d}.png")),
                 cover(Image.open(f"finals/{w}.png")))
ff = subprocess.Popen(["ffmpeg", "-loglevel", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-",
                       "-c:v", "libx264", "-preset", "slow", "-crf", "24", "-pix_fmt", "yuv420p", os.environ.get("OUT", "/tmp/wonders/v2_picture.mp4")], stdin=subprocess.PIPE)
n = round(END * FPS); cube_i = 0
for f in range(n):
    t = f / FPS
    g = max([k for k, gg in enumerate(GROUPS) if t >= gg[0]] or [0])
    h1, h2, h3, h4 = GROUPS[g]; start = 0 if g == 0 else h1; stop = GROUPS[g + 1][0] if g + 1 < len(GROUPS) else END
    clay, flat, final = stages[WONDERS[g]]
    if t < h2: img = cube[min(20, int((t - start) * FPS) % 21)]
    else:
        k = 1.0 + 0.07 * (t - h2) / (stop - h2)          # one slow push through clay, colour and the final
        img = zoom(clay if t < h3 else flat if t < h4 else final, k)
    ff.stdin.write(img.tobytes())
ff.stdin.close(); ff.wait(); print("frames", n)
