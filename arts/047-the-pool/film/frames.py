"""frames.py: the film's frames on disk, for full_render.sh and finish.py.
A rendered frame is kept small: Blender's 11 MB linear EXR becomes one 16-bit grey PNG (about 1 MB) holding
red, green, blue and depth one under the other, the colours on a cube-root curve cut to 11 bits (finer than
the camera pass can show), the depth on a square-root curve cut to 10 bits.
    frames.py total                      how many frames the film has
    frames.py todo OUT N [i j k ...]     check what is there, write OUT/tmp/jobs.txt for the next N missing frames
    frames.py pack OUT PID               follow Blender (process PID): pack each EXR as it appears, delete it
    frames.py check OUT [i j k ...]      exit 0 only when every frame is there and reads back whole
"""
import os, sys, time, shutil, signal
import numpy as np
from PIL import Image
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import pool as P

W, H = 720, 800                    # the "cheap" preset of render.py, the route of the motion test
PRESET = "cheap"
N = int(round(P.END * P.FPS))      # frame i shows second i / FPS; the last one is the frame before the loop point
CAP, ZCAP = 64.0, 500.0
MIN_FREE = 700 * 2 ** 20           # stop when the disk has less than this left
STALL = 25 * 60                    # seconds without a new frame before Blender counts as hung

def name(out, i): return os.path.join(out, "f%05d.png" % i)
def when(i): return i / P.FPS
def free(out): return shutil.disk_usage(out).free
def say(*a): print(time.strftime("%Y-%m-%d %H:%M:%S"), *a, flush=True)

def encode(rgb, z):
    c = np.round(2047 * np.cbrt(np.clip(rgb, 0, CAP) / CAP)).astype(np.uint16) * 32
    d = np.round(1023 * np.sqrt(np.clip(z, 0, ZCAP) / ZCAP)).astype(np.uint16) * 64
    return np.concatenate([c[..., 0], c[..., 1], c[..., 2], d], 0)

def decode(a):
    h = a.shape[0] // 4
    c = (a[:3 * h].reshape(3, h, -1).astype(np.float32) / 32 / 2047) ** 3 * CAP
    z = (a[3 * h:].astype(np.float32) / 64 / 1023) ** 2 * ZCAP
    return np.moveaxis(c, 0, -1), z

def pack(exr, png):
    """EXR -> small PNG, written under a temporary name and renamed only when whole."""
    import darkroom
    rgb, z = darkroom.load(exr)
    assert rgb.shape == (H, W, 3), "wrong size %s" % (rgb.shape,)
    tmp = png + ".part"
    Image.fromarray(encode(rgb, z)).save(tmp, "PNG", compress_level=9)
    if not valid(tmp): raise IOError("packed frame does not read back: " + tmp)
    os.replace(tmp, png)

def load(png):
    """A packed frame as (linear rgb, depth), like darkroom.load() gives for an EXR."""
    return decode(np.asarray(Image.open(png)))

def valid(png):
    try:
        if os.path.getsize(png) < 20000: return False
        im = Image.open(png)
        if im.size != (W, 4 * H) or not im.mode.startswith("I"): return False
        im.load()
        return True
    except Exception:
        return False

def wanted(args): return sorted({int(a) for a in args}) if args else list(range(N))

def missing(out, frames):
    bad = []
    for i in frames:
        p = name(out, i)
        if not os.path.exists(p): bad.append(i)
        elif not valid(p):
            os.remove(p); bad.append(i)             # a damaged frame is rendered again
    return bad

def todo(out, n, frames):
    os.makedirs(os.path.join(out, "tmp"), exist_ok=True)
    bad = missing(out, frames)
    jobs = os.path.join(out, "tmp", "jobs.txt")
    with open(jobs, "w") as f:
        for i in bad[:n]:
            f.write("%.6f %s %s\n" % (when(i), os.path.join(out, "tmp", "f%05d.exr" % i), PRESET))
    print("%d %d %d" % (len(frames) - len(bad), len(frames), min(n, len(bad))))

def alive(pid):
    try:
        os.kill(pid, 0)
        with open("/proc/%d/stat" % pid) as f: return f.read().split(") ")[-1][0] != "Z"
    except Exception:
        return False

def follow(out, pid, frames):
    """Runs beside one Blender. Exit 0: Blender ended (see how far it got with todo). 3: disk nearly full. 4: Blender hung."""
    jobs = [l.split() for l in open(os.path.join(out, "tmp", "jobs.txt")) if l.strip()]
    total = len(frames); done = total - len(missing(out, frames))
    t_last = t0 = time.time(); packed = 0
    def stop(code, why):
        say("ERROR", why)
        try: os.kill(pid, signal.SIGKILL)
        except Exception: pass
        sys.exit(code)
    while jobs:
        if free(out) < MIN_FREE: stop(3, "disk: only %d MB free, need %d" % (free(out) >> 20, MIN_FREE >> 20))
        t, exr, _ = jobs[0]
        i = int(os.path.basename(exr)[1:6])
        if os.path.exists(exr):
            try:
                pack(exr, name(out, i))
            except Exception as e:                  # a broken EXR: drop it, the frame stays missing and is rendered again
                say("frame %05d could not be packed (%s), will be rendered again" % (i, e))
            else:
                done += 1; packed += 1
                dt = time.time() - t_last
                rate = (time.time() - t0) / packed
                say("frame %05d t=%.3f %3.0fs %4d KB  %d/%d  about %.1f h left" % (i, float(t), dt, os.path.getsize(name(out, i)) >> 10, done, total, (total - done) * rate / 3600))
            if os.path.exists(exr): os.remove(exr)
            jobs.pop(0); t_last = time.time()
            continue
        if not alive(pid):
            time.sleep(1.0)
            if not os.path.exists(exr): break       # Blender is gone and left nothing more
            continue
        if time.time() - t_last > STALL: stop(4, "no frame for %d minutes: Blender hung, killed" % (STALL // 60))
        time.sleep(0.5)
    sys.exit(0)

if __name__ == "__main__":
    cmd = sys.argv[1]
    if cmd == "total": print(N)
    elif cmd == "todo": todo(sys.argv[2], int(sys.argv[3]), wanted(sys.argv[4:]))
    elif cmd == "pack": follow(sys.argv[2], int(sys.argv[3]), wanted(sys.argv[4:]))
    elif cmd == "check":
        fr = wanted(sys.argv[3:]); bad = missing(sys.argv[2], fr)
        print("%d/%d frames whole" % (len(fr) - len(bad), len(fr)) + (", missing from %05d" % bad[0] if bad else ""))
        sys.exit(1 if bad else 0)
