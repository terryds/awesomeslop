"""Render frames of the film: state -> blender layer (only where drones are near) -> numpy composite -> frames/f_%05d.jpg
Resumable (finished frames are skipped, every file is written under a temporary name and renamed), one blender at a time
(one process renders a whole batch of frames), intermediate layers deleted as it goes, a failed frame retried once and logged.
Exit code 0 only when every wanted frame exists.

  render_all.py                      the final: 1080x1920, 30 fps, into frames/
  render_all.py --rough              the moving draft: 540x960, 15 fps, low samples, into rough/
  render_all.py --frames 1,300,512   only these frame numbers (1-based), e.g. to test or to redo
"""
import argparse, fcntl, os, subprocess, sys, time

ap = argparse.ArgumentParser()
ap.add_argument("--rough", action="store_true")
ap.add_argument("--fps", type=int, default=None)
ap.add_argument("--scale", type=float, default=None, help="picture size relative to 1080x1920")
ap.add_argument("--samples", type=int, default=None)
ap.add_argument("--out", default=None)
ap.add_argument("--frames", default=None, help="comma list and a-b ranges of 1-based frame numbers")
ap.add_argument("--batch", type=int, default=10)
ap.add_argument("--log", default=None)
ap.add_argument("--force", action="store_true", help="render even if the frame exists")
a = ap.parse_args()
HERE = os.path.dirname(os.path.abspath(__file__))
os.chdir(HERE)
FPS = a.fps or (15 if a.rough else 30)
SCALE = a.scale or (0.5 if a.rough else 1.0)
SAMPLES = a.samples or (16 if a.rough else 32)
OUT = a.out or ("rough" if a.rough else "frames")
LOG = a.log or ("rough.log" if a.rough else "render.log")
os.environ["COMP_SCALE"] = str(SCALE)
BLENDER = "/home/exedev/tools/blender-4.5.18-linux-x64/blender"

import numpy as np
from PIL import Image
import show, comp, state

N = int(round(show.DUR * FPS))
os.makedirs(OUT, exist_ok=True)
os.makedirs("st", exist_ok=True)
os.makedirs("bl", exist_ok=True)
TAG = "r" if a.rough else "f"
DARK_X = 4
FADE = 0.30                      # the last frames dissolve into frame 1, so the loop joins exactly


def _die_with_parent():
    # blender must never outlive this script (kill, timeout of the caller, crash): PR_SET_PDEATHSIG = 1
    import ctypes, signal
    ctypes.CDLL("libc.so.6").prctl(1, signal.SIGKILL)


def _stale_blender():
    # a blender left over from a run that was killed before this protection existed, or by other means
    me = os.path.join(HERE, "")
    for p in os.listdir("/proc"):
        if not p.isdigit():
            continue
        try:
            cmd = open("/proc/%s/cmdline" % p, "rb").read().split(b"\0")
            cwd = os.readlink("/proc/%s/cwd" % p)
        except OSError:
            continue
        if cmd and cmd[0].decode(errors="replace") == BLENDER and b"bl.py" in cmd and os.path.join(cwd, "") == me:
            try:
                os.kill(int(p), 9)
                log("killed a leftover blender (pid %s)" % p)
            except OSError:
                pass


def log(msg):
    line = time.strftime("%H:%M:%S ") + msg
    print(line, flush=True)
    with open(LOG, "a") as f:
        f.write(line + "\n")


def fpath(i):
    return os.path.join(OUT, "f_%05d.jpg" % i)


def tof(i):
    return (i - 1) / FPS


def bl_scale(t):
    """blender renders at 2/3 size and is scaled up under the full-size numpy layer, except where the hero fills the
    frame and its fine detail would soften: there it renders at full size"""
    if a.rough:
        return 1.0
    hd = float(np.linalg.norm(show.hero_pos(t) - show.camera(t)[0]))
    return 1.0 if hd < 1.2 else 2.0 / 3.0


def samples(t):
    """the dark frames (before the light snaps on, after it blinks off) show every grain of render noise on the motors:
    they get more samples, and state.py gives them all the same noise seed, so what is left does not flicker"""
    return SAMPLES * (DARK_X if show.ambient(t) < 0.5 else 1)


def save(i, img):
    t = tof(i)
    if t > show.DUR - FADE and i != 1:
        first = np.asarray(Image.open(fpath(1)).convert("RGB"), np.float32)
        k = float(show.smooth(show.DUR - FADE, show.DUR, t + 1.0 / FPS))
        img = (img.astype(np.float32) * (1 - k) + first * k + 0.5).astype(np.uint8)
    tmp = fpath(i) + ".tmp.jpg"
    Image.fromarray(img).save(tmp, quality=95, subsampling=0)
    os.replace(tmp, fpath(i))


def prefix(i):
    return "bl/%s_%05d" % (TAG, i)


def clean(i):
    for p in ("st/%s_%05d.npz" % (TAG, i), prefix(i) + "_rgba.npy", prefix(i) + "_z.npy", prefix(i) + "_rgba.tmp.npy", prefix(i) + "_z.tmp.npy"):
        if os.path.exists(p):
            os.remove(p)


def run_blender(frames):
    """one blender process for all these frames; returns the seconds it took"""
    lst = "st/%s_batch.txt" % TAG
    with open(lst, "w") as f:
        for i in frames:
            f.write("st/%s_%05d.npz %s %.4f %d\n" % (TAG, i, prefix(i), SCALE * bl_scale(tof(i)), samples(tof(i))))
    t0 = time.time()
    try:
        r = subprocess.run([BLENDER, "-b", "-P", "bl.py", "--", lst], capture_output=True, text=True, timeout=900 * len(frames) + 300, preexec_fn=_die_with_parent)
        for ln in r.stdout.splitlines():
            if (ln.startswith("BLFAIL") or "Error" in ln or "Traceback" in ln) and "Not freed memory" not in ln:
                log("  blender: " + ln[:300])
        if r.returncode != 0:
            log("  blender exit code %d" % r.returncode)
    except subprocess.TimeoutExpired:
        log("  blender timed out on frames %s" % frames)
    for p in os.listdir("bl"):                      # anything a dead blender left behind
        if "_bltmp" in p:
            subprocess.run(["rm", "-rf", os.path.join("bl", p)])
    return time.time() - t0


def composite(i, with_bl):
    for attempt in (1, 2):
        try:
            t0 = time.time()
            save(i, comp.render(tof(i), prefix(i) if with_bl else None, quiet=True))
            return time.time() - t0
        except Exception as e:
            log("  f_%05d composite failed (attempt %d): %r" % (i, attempt, e))
    return None


def main():
    lock = open("render.lock", "w")
    try:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except OSError:
        print("another render_all.py is running here (render.lock); not starting a second blender")
        return 2
    _stale_blender()
    if a.frames:
        want = []
        for part in a.frames.split(","):
            if "-" in part:
                lo, hi = part.split("-")
                want += list(range(int(lo), int(hi) + 1))
            else:
                want.append(int(part))
    else:
        want = list(range(1, N + 1))
    want = sorted(set(i for i in want if 1 <= i <= N))
    if any(tof(i) > show.DUR - FADE for i in want) and 1 not in want and not os.path.exists(fpath(1)):
        want = [1] + want                           # the loop's dissolve needs the first frame
    todo = [i for i in want if a.force or not os.path.exists(fpath(i))]
    log("START %dx%d %d fps, %d frames in the film, %d wanted, %d already there, %d to render (blender %d samples) -> %s/" % (
        comp.W, comp.H, FPS, N, len(want), len(want) - len(todo), len(todo), SAMPLES, OUT))
    t_start = time.time()
    done = 0
    failed = []
    k = 0
    while k < len(todo):
        # the next batch: frames in order, until it holds a.batch blender frames
        batch, nb = [], 0
        while k < len(todo) and nb < a.batch:
            i = todo[k]
            need = comp.blender_wanted(tof(i))[0]
            batch.append((i, need))
            nb += need
            k += 1
        blf = [i for i, need in batch if need]
        bt = 0.0
        if blf:
            for i in blf:
                clean(i)
                state.main(tof(i), "st/%s_%05d.npz" % (TAG, i))
            bt = run_blender(blf)
            for i in [i for i in blf if not os.path.exists(prefix(i) + "_rgba.npy")]:
                log("  f_%05d: blender layer missing, retrying it alone" % i)
                bt += run_blender([i])
        for i, need in batch:
            if need and not os.path.exists(prefix(i) + "_rgba.npy"):
                log("FAILED f_%05d t=%.3f: no blender layer after a retry" % (i, tof(i)))
                failed.append(i)
                clean(i)
                continue
            ct = composite(i, need)
            clean(i)
            if ct is None:
                log("FAILED f_%05d t=%.3f: composite" % (i, tof(i)))
                failed.append(i)
                continue
            done += 1
            el = time.time() - t_start
            log("f_%05d t=%6.3f %s comp %4.1fs | %d/%d | %.1f min elapsed, about %.0f min left" % (
                i, tof(i), ("blender %5.1fs" % (bt / len(blf))) if need else "numpy only    ", ct, done, len(todo), el / 60,
                el / max(done, 1) * (len(todo) - done - len(failed)) / 60))
    missing = [i for i in want if not os.path.exists(fpath(i))]
    log("END %d rendered, %d missing%s, %.1f min" % (done, len(missing), (" " + str(missing[:40])) if missing else "", (time.time() - t_start) / 60))
    return 0 if not missing else 1


if __name__ == "__main__":
    sys.exit(main())
