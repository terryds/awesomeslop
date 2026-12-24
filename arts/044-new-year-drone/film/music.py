# music.py: the score of the drone light show. "Auld Lang Syne" (traditional, public domain) in F, synthesized
# with numpy alone: a relay click and a propeller spinning up in the dark, a lone music box for the first line,
# a pad, a bass and a pulse joining as the drones join, a lift on the dominant while the camera pulls out, the
# whole warm chorus under the fireworks (a boom for every shell of show.SHELLS, on its burst), then the band
# thinning to the music box and one last note as the light goes off. The clock is score.py; nothing here is a
# hard-coded time. Writes music.wav (44.1 kHz, 16 bit, stereo), which loops: the tail rings on into the start.
import math, os, sys, wave
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import score

SR = 44100
BEAT, DUR = score.BEAT, score.DUR
BAR = 4 * BEAT
T_SNAP, T_FULL, T_PICKUP, T_VERSE = score.T_SNAP, score.T_FULL, score.T_PICKUP, score.T_VERSE
T_WAVE, T_SWARM, T_PULL = score.T_WAVE, score.T_SWARM, score.T_PULL
T_PAD = score.T_LIFT + 2 * BEAT             # the pad joins a bar-half after the hero lifts off
T_PH2 = T_PULL - BAR                        # the second phrase, with the growing band
T_CH = score.T_WORDS[1]                     # the chorus's downbeat
T_YEAR, T_DIVE, T_LAST, T_OFF = score.T_YEAR, score.T_DIVE, score.T_LAST, score.T_OFF

try:                                        # the shells are read at run time, never copied
    import show
    SHELLS = [(float(s[0]), float(s[1][0]), float(s[2]), str(s[5])) for s in show.SHELLS]
    if not SHELLS:
        raise ValueError("no shells")
    SHELL_SRC = "show.SHELLS"
except Exception as err:                    # show.py is missing or half-written: a small stand-in so this still runs
    SHELLS = [(T_CH + 1.2, -88.0, 44.0, "peony"), (T_CH + 3.0, 60.0, 56.0, "willow"), (T_YEAR, 0.0, 90.0, "chrys"),
              (T_YEAR + 0.5, 110.0, 46.0, "ring"), (T_YEAR + 2.0, -100.0, 40.0, "mine"), (T_YEAR + 4.0, 40.0, 70.0, "strobe")]
    SHELL_SRC = f"DUMMY ({type(err).__name__}: {err})"

# the tune: "note:beats", bars only for the eye
VERSE = ("C5:1 | F5:1.5 F5:.5 F5:1 A5:1 | G5:1.5 F5:.5 G5:1 A5:1 | F5:1.5 F5:.5 A5:1 C6:1 | D6:3 "      # from T_PICKUP
         "D6:1 | C6:1.5 A5:.5 A5:1 F5:1 | G5:1.5 F5:.5 G5:1 A5:1")                                    # ... into the lift
CHORUS = ("D6:1 | C6:1.5 A5:.5 A5:1 F5:1 | G5:1.5 F5:.5 G5:1 D6:1 | C6:1.5 A5:.5 A5:1 C6:1 | D6:3 "    # from T_WORDS[0]
          "D6:1 | C6:1.5 A5:.5 A5:1 F5:1 | G5:1.5 F5:.5 G5:1 A5:1 | F5:1.5 D5:.5 D5:1 C5:1 | F5:4")
RUN = (("C5", 0), ("E5", .5), ("G5", 1), ("A#5", 1.5), ("C6", 2), ("E6", 2.25), ("G6", 2.5), ("A#6", 2.75))   # beats after T_PULL + BAR
CHORDS = {"F": ("F2", "F3 A3 C4"), "F7": ("F2", "F3 A3 D#4"), "C7": ("C3", "E3 G3 A#3"), "Bb": ("A#2", "F3 A#3 D4"),
          "Dm": ("D3", "F3 A3 D4"), "Csus": ("C3", "F3 G3 A#3")}
_H = lambda t0, rows: [(t0 + b * BEAT, n * BEAT, c) for b, n, c in rows]
HARMONY = (_H(T_VERSE, [(0, 4, "F"), (4, 4, "C7"), (8, 3, "F"), (11, 1, "F7"), (12, 4, "Bb")])
           + _H(T_PH2, [(0, 4, "F")]) + _H(T_PULL, [(0, 4, "Csus"), (4, 4, "C7")])
           + _H(T_CH, [(0, 4, "F"), (4, 4, "C7"), (8, 3, "F"), (11, 1, "F7"), (12, 4, "Bb"),
                       (16, 4, "F"), (20, 4, "C7"), (24, 2, "Dm"), (26, 1, "Bb"), (27, 1, "C7"), (28, 4, "F")]))
KNEE = 3.2
STEPS = {"C": 0, "D": 2, "E": 4, "F": 5, "G": 7, "A": 9, "B": 11}


def hz(name):
    semis = STEPS[name[0]] + name.count("#") + 12 * (int(name[-1]) - 4) - 9
    return 440.0 * 2 ** (semis / 12)


def up(name, octaves=1):
    return name[:-1] + str(int(name[-1]) + octaves)


def notes(tune, t0):
    out = []
    for tok in tune.replace("|", " ").split():
        name, n = tok.split(":")
        out.append((t0, float(n), name))
        t0 += float(n) * BEAT
    return out


def part_of(t):
    if t < T_PH2 - BEAT - 1e-6:
        return "verse"
    if t < T_PULL - 1e-6:
        return "second"
    return "lift"


MELODY = [(t, n, name, part_of(t)) for t, n, name in notes(VERSE, T_PICKUP)] + \
         [(t, n, name, "chorus") for t, n, name in notes(CHORUS, score.T_WORDS[0])]


def swell(t):
    """how full the band is"""
    return float(np.interp(t, [T_PAD, T_SWARM, T_PULL, T_CH - 0.05, T_CH, T_DIVE, T_LAST, T_LAST + 1],
                           [0.16, 0.30, 0.45, 0.90, 1.0, 1.0, 0.45, 0.0]))


# ---------------------------------------------------------------- the instruments (after 035's)
def tine(f, rng):
    ring = 1.2 * (523.0 / f) ** 0.45
    t = np.arange(int(SR * min(ring * 5, 5.0))) / SR
    w = 2 * math.pi * f * t
    y = np.sin(w) * np.exp(-t / ring) + 0.22 * np.sin(w * 1.0022 + 1.0) * np.exp(-t / ring)
    y += 0.36 * np.sin(2 * w + 0.4) * np.exp(-t / (ring * 0.40)) + 0.15 * np.sin(3.01 * w) * np.exp(-t / (ring * 0.22))
    if 5.4 * f < 0.45 * SR:
        y += 0.18 * np.sin(5.4 * w) * np.exp(-t / 0.045)
    y *= 1 - np.exp(-t / 0.0012)
    n = int(0.004 * SR)
    y[:n] += 0.05 * rng.normal(size=n) * np.exp(-np.arange(n) / (0.001 * SR))
    return y * min(1.0, (700.0 / f) ** 0.5)


def bell(f, sec=1.6):
    """a small bright bell: partials out of the harmonic series"""
    t = np.arange(int(SR * sec)) / SR
    y = sum(a * np.sin(2 * math.pi * f * r * t + r) * np.exp(-t / d)
            for r, a, d in ((1, 1, .45), (2.76, .5, .22), (5.4, .28, .10), (8.93, .14, .05)) if f * r < 18000)
    return y * (1 - np.exp(-t / 0.001))


def pad(f, sec, bright):
    t = np.arange(int(SR * (sec + 1.4))) / SR
    y = np.zeros(len(t))
    for det, ph in ((-0.0028, 0.0), (0.0, 1.3), (0.0031, 2.9)):
        for h in range(1, 7):
            if h * f < 6000:
                y += np.sin(2 * math.pi * f * h * (1 + det) * t + ph * h) * bright ** (h - 1) / h
    return y * np.clip(t / 0.45, 0, 1) ** 1.5 * np.clip((sec + 1.4 - t) / 1.4, 0, 1) ** 2 / 3


def lead(f, sec):
    t = np.arange(int(SR * (sec + 0.5))) / SR
    vib = 0.004 * np.clip((t - 0.18) / 0.3, 0, 1) * np.sin(2 * math.pi * 5.4 * t)
    ph = 2 * math.pi * f * np.cumsum(1 + vib) / SR
    y = sum(np.sin(h * ph + 0.7 * h) / h ** 1.35 for h in range(1, 9) if h * f < 7000)
    return y * np.clip(t / 0.07, 0, 1) * np.clip((sec + 0.5 - t) / 0.5, 0, 1) ** 1.5


def bass(f, sec):
    t = np.arange(int(SR * (sec + 0.3))) / SR
    w = 2 * math.pi * f * t
    y = np.sin(w) + 0.35 * np.sin(2 * w) + 0.12 * np.sin(3 * w)
    return y * np.clip(t / 0.02, 0, 1) * np.exp(-t / 0.9) * np.clip((sec + 0.3 - t) / 0.3, 0, 1)


def thump(f0, f1, ring, sec=1.2):
    t = np.arange(int(SR * sec)) / SR
    f = f1 + (f0 - f1) * np.exp(-t / 0.045)
    return np.sin(2 * math.pi * np.cumsum(f) / SR) * np.exp(-t / ring) * np.clip(t / 0.003, 0, 1)


def shape(x, lo, hi):
    """keep only the frequencies between lo and hi (soft edges)"""
    X = np.fft.rfft(x)
    f = np.fft.rfftfreq(len(x), 1 / SR)
    return np.fft.irfft(X / (1 + (lo / np.maximum(f, 1e-3)) ** 4) / (1 + (f / hi) ** 4), len(x))


def burst(rng, sec, decay, lo, hi):
    n = int(sec * SR)
    return shape(rng.normal(size=n) * np.exp(-np.arange(n) / (decay * SR)), lo, hi)


def relay(rng, f=2900.0):
    """a dry electrical click: a contact closing"""
    t = np.arange(int(SR * 0.05)) / SR
    y = np.sin(2 * math.pi * f * t) * np.exp(-t / 0.0035) + 0.5 * np.sin(2 * math.pi * f * 1.83 * t) * np.exp(-t / 0.002)
    y[:120] += 0.9 * rng.normal(size=120) * np.exp(-np.arange(120) / 18.0)
    return y


def boom(rng, size, kind):
    """a shell opening: crack, thump, rumble; crackle for chrys/strobe, a long sizzle for a willow, a mine is a
    short light thud and a whoosh. Most of it sits under 400 Hz, below the tune."""
    n = int(SR * (3.4 if kind == "willow" else 2.6))
    t = np.arange(n) / SR
    if kind == "mine":
        y = 0.7 * np.pad(thump(150, 62, 0.11, 0.6), (0, n - int(SR * 0.6)))
        y += 0.30 * shape(rng.normal(size=n) * np.exp(-t / 0.035), 250, 2600)
        hump = np.sin(np.pi * np.clip(t / 0.55, 0, 1)) ** 2
        y += 0.16 * shape(rng.normal(size=n) * hump * (1 - np.clip(t / 0.55, 0, 1)), 500, 2500)
        y += 0.16 * shape(rng.normal(size=n) * hump * np.clip(t / 0.55, 0, 1), 2500, 9000)
        return y * (0.40 + 0.45 * size)
    y = 0.9 * np.pad(thump(105 - 25 * size, 40, 0.26 + 0.12 * size, 1.6), (0, n - int(SR * 1.6)))
    y += 0.55 * shape(rng.normal(size=n) * np.exp(-t / (0.30 + 0.25 * size)), 30, 380)
    y += 0.36 * shape(rng.normal(size=n) * np.exp(-t / 0.045), 300, 3000)
    y += 0.08 * shape(rng.normal(size=n) * np.exp(-t / 0.7) * np.clip(t / 0.05, 0, 1), 1800, 7000)
    if kind == "willow":
        y += 0.11 * shape(rng.normal(size=n) * np.exp(-t / 1.3) * np.clip(t / 0.3, 0, 1), 3000, 10000)
    if kind in ("chrys", "strobe"):
        k, span = (110, 1.9) if kind == "strobe" else (70, 1.5)
        for p in rng.uniform(0.12, span, k):
            i, m = int(p * SR), 90
            y[i:i + m] += 0.15 * rng.uniform(0.3, 1.0) * rng.normal(size=m) * np.exp(-np.arange(m) / 14.0)
    return y * (0.50 + 0.75 * size)


def put(out, y, sec, gain=1.0, pan=0.5):
    i = max(int(round(sec * SR)), 0)
    seg = slice(i, min(i + len(y), out.shape[1]))
    if seg.stop <= seg.start:
        return
    pan = min(max(pan, 0.0), 1.0)
    out[0, seg] += y[:seg.stop - i] * gain * math.cos(pan * math.pi / 2) * 1.414
    out[1, seg] += y[:seg.stop - i] * gain * math.sin(pan * math.pi / 2) * 1.414


def room(x, rng, ring=0.55):
    n = int(2.4 * SR)
    t = np.arange(n) / SR
    out = np.zeros_like(x)
    for ch in range(2):
        ir = shape(rng.normal(size=n), 220, 5200) * np.exp(-t / ring) * (t > 0.015)
        ir /= np.sqrt((ir ** 2).sum())
        m = x.shape[1] + n
        out[ch] = np.fft.irfft(np.fft.rfft(x[ch], m) * np.fft.rfft(ir, m), m)[:x.shape[1]]
    return out


def ramp(n, pts_t, pts_v):
    return np.interp(np.arange(n) / SR, pts_t, pts_v)


# ---------------------------------------------------------------- the score
def music_box(rng, n):
    """the tune on the comb, and under it tines of the chord: sparse at first, quavers under the chorus"""
    hits = []
    for t, beats, name, part in MELODY:
        hits.append((t, name, {"verse": 0.44, "second": 0.56, "lift": 0.62, "chorus": 0.84}[part]))
        if part == "second":
            hits.append((t, up(name), 0.14))
        if part == "chorus":
            hits.append((t, up(name), 0.40 if t < T_LAST else 0.20))
    for k, (name, b) in enumerate(RUN):                      # the lift: a run climbing to the pickup
        hits.append((T_PULL + BAR + b * BEAT, name, 0.34 + 0.05 * k))
        hits.append((T_PULL + BAR + b * BEAT, up(name), 0.08 + 0.02 * k))
    for t0, dur, chord in HARMONY:
        low, mid = CHORDS[chord]
        mid = mid.split()
        for k in range(int(round(dur / BEAT * 2))):
            t = t0 + k * BEAT / 2
            j = int(round((t - T_VERSE) / (BEAT / 2))) % 8
            full = T_CH <= t < T_DIVE
            if t < T_PAD and j % 4:                          # alone: two tines a bar
                continue
            if not full and j % 2:                           # the band growing or thinning: crotchets
                continue
            if T_PULL + BAR <= t < T_CH:                     # the run has the comb
                continue
            name = (up(low), mid[1], mid[2], mid[1], up(mid[0]), mid[2], up(mid[1]), mid[2])[j]
            vel = (0.42 if j == 0 else 0.24) * (1.25 if full else 1.0)
            if not full:
                vel *= 0.50 if t < T_PAD else 0.62
            if t >= T_LAST:
                vel *= 0.7
            hits.append((t, name, vel))
    for t0, g in ((T_CH, 0.42), (T_YEAR, 0.50)):             # the reveals: a run up the comb
        for k, name in enumerate(("F5", "A5", "C6", "F6", "A6", "C7", "F7")):
            hits.append((t0 + 0.055 * k, name, g - 0.03 * k))
    out, cache = np.zeros((2, n)), {}
    for t, name, vel in sorted(hits):
        f = hz(name)
        if name not in cache:
            cache[name] = tine(f, rng)
        pan = 0.5 + 0.2 * math.log2(f / 700.0) / 1.5
        put(out, cache[name] * (0.92 + 0.16 * rng.random()), t + abs(rng.normal(0, 0.002)), vel, pan)
    out *= ramp(n, [T_OFF - 0.4, T_OFF + 0.5], [1.0, 0.0]) ** 2   # a damper on the comb, so the last note is alone
    return out


def band(rng, n):
    """pad from T_PAD, bass from T_SWARM, a bowed voice singing the chorus"""
    out = np.zeros((2, n))
    for t0, dur, chord in HARMONY:
        if t0 + dur <= T_PAD:
            continue
        low, mid = CHORDS[chord]
        a = max(t0, T_PAD)
        d = t0 + dur - a
        g = max(swell(a), swell(a + d * 0.6))
        last = t0 >= T_LAST
        if last:
            d, g = 0.1, 0.30
        voices = mid.split() + ([up(low)] if g > 0.25 else []) + ([up(mid.split()[2])] if g > 0.8 else [])
        for k, name in enumerate(voices):
            put(out, pad(hz(name), d, 0.35 + 0.4 * g), a - 0.12, (0.10 + 0.20 * g) * (0.5 if k == 4 else 1), 0.3 + 0.13 * k)
        if a >= T_SWARM - 1e-6 and not (T_PULL <= a < T_CH):
            for k in range(int(round(d / BEAT / 2 + 0.49)) if not last else 1):
                t = a + 2 * k * BEAT
                gb = 0.26 if t < T_PULL else 0.50 if t < T_DIVE else 0.30 if t < T_LAST else 0.16
                put(out, bass(hz(low), min(2 * BEAT, max(d - 2 * k * BEAT, BEAT))), t, gb)
    for t, beats, name, part in MELODY:
        if part == "chorus":
            g = 1.0 if t < T_DIVE else 0.7
            sec = beats * BEAT if t < T_LAST else 0.6
            put(out, lead(hz(name) / 2, sec), t, 0.20 * g, 0.42)
            put(out, lead(hz(name), sec), t, 0.085 * g, 0.58)
        elif part == "second":
            put(out, lead(hz(name) / 2, beats * BEAT), t, 0.07, 0.45)
    return out


def drums(rng, n):
    """the pulse from T_SWARM, the lift (pedal, riser, roll), the chorus kit and its washes, the bells on the words"""
    out = np.zeros((2, n))
    hat = lambda: burst(rng, 0.06, 0.012, 6000, 13000)
    t = T_SWARM
    while t < T_PULL - 1e-6:                                 # a gentle pulse
        k = int(round((t - T_SWARM) / BEAT))
        g = np.interp(t, [T_SWARM, T_PULL], [0.6, 1.0])
        put(out, thump(110, 58, 0.14, 0.5), t, (0.16 if k % 2 == 0 else 0.08) * g)
        put(out, hat(), t + BEAT / 2, 0.035 * g, 0.62)
        t += BEAT
    # the lift
    nb = int(round((T_CH - T_PULL) / (BEAT / 2)))
    for k in range(nb):
        u = k / nb
        t = T_PULL + k * BEAT / 2
        put(out, bass(hz("C2"), BEAT / 2), t, 0.12 + 0.30 * u)
        if k % 2 == 0:
            put(out, thump(118, 62, 0.16, 0.6), t, 0.10 + 0.34 * u)
    m = int((T_CH - T_PULL) * SR)
    u = np.arange(m) / m
    rise = np.zeros(m)
    for c, (lo, hi) in enumerate(((300, 900), (700, 2000), (1500, 4200), (3200, 8000), (6000, 13000))):
        rise += shape(rng.normal(size=m), lo, hi) * np.exp(-((u - (0.35 + 0.16 * c)) / 0.22) ** 2)
    rise *= u ** 1.6 * np.clip((1 - u) / 0.01, 0, 1)
    rise /= np.abs(rise).max()
    put(out, rise, T_PULL, 0.26, 0.40)
    put(out, np.roll(rise, 997), T_PULL, 0.12, 0.80)
    t, k = T_PULL + BAR, 0                                   # a roll, quickening
    while t < T_CH - 1e-3:
        u = (t - T_PULL - BAR) / BAR
        put(out, burst(rng, 0.09, 0.016, 900, 6000), t, 0.04 + 0.16 * u ** 1.5, 0.5 + 0.1 * (-1) ** k)
        t += BEAT / (4 if u < 0.5 else 8)
        k += 1
    # the chorus
    put(out, thump(92, 44, 0.55, 2.0), T_CH, 0.95)
    put(out, thump(84, 38, 0.70, 2.4), T_YEAR, 1.15)
    put(out, bass(hz("A#1"), 3.0), T_YEAR, 0.45)
    t = T_CH
    while t < T_DIVE - 1e-6:
        k = int(round((t - T_CH) / (BEAT / 2)))
        if k % 4 == 0 and t not in (T_CH, T_YEAR):
            put(out, thump(88, 44, 0.36, 1.4), t, 0.50 if k % 16 == 0 else 0.30)
        if k % 4 == 2:
            put(out, burst(rng, 0.22, 0.05, 700, 7000), t, 0.085, 0.45)
        put(out, hat(), t, 0.05 if k % 2 == 0 else 0.032, 0.64)
        t += BEAT / 2
    put(out, thump(88, 44, 0.36, 1.4), T_DIVE, 0.26)
    wash = burst(rng, 3.4, 0.85, 3500, 12000)
    wash /= np.abs(wash).max()
    for tw, g in ((T_CH, 0.22), (T_YEAR, 0.30), (T_CH + 4 * BAR, 0.13), (T_CH + 5 * BAR, 0.10), (T_DIVE, 0.10)):
        put(out, wash, tw, g, 0.5)
        put(out, np.roll(wash, 311), tw, g * 0.6, 0.15), put(out, np.roll(wash, 733), tw, g * 0.6, 0.85)
    for tw, name, pan in zip(score.T_WORDS, ("D7", "C7", "F7"), (0.35, 0.5, 0.65)):   # HAPPY / NEW / YEAR lock
        put(out, bell(hz(name)), tw, 0.20, pan)
    put(out, bell(hz("D7")), T_YEAR, 0.24, 0.5), put(out, bell(hz("A#6")), T_YEAR, 0.16, 0.3)
    return out


def machine(rng, n):
    """the drone: relay click, a flicker of buzz, the propellers spinning up and settling under the music"""
    out = np.zeros((2, n))
    put(out, relay(rng), T_SNAP, 0.45, 0.5)
    m = int((T_FULL - T_SNAP + 0.1) * SR)                    # the light catching: mains buzz in fits
    t = np.arange(m) / SR
    buzz = sum(np.sin(2 * math.pi * 100 * h * t + h) / h for h in range(1, 40, 2))
    gate = np.zeros(m)
    for a, b in ((0.012, 0.045), (0.075, 0.095), (0.13, 0.20), (0.235, 0.26), (0.30, 0.44)):
        gate[int(a * SR):int(b * SR)] = 1.0
    gate = np.convolve(gate, np.hanning(180) / np.hanning(180).sum(), "same")
    buzz = shape(buzz * gate, 350, 5000) * np.clip((m / SR - t) / 0.1, 0, 1)
    put(out, buzz, T_SNAP, 0.11, 0.5)
    t0, t1 = T_SNAP + 0.03, T_PICKUP                         # propellers
    t = np.arange(n) / SR
    u = np.clip((t - t0) / (t1 - t0), 0, 1)
    u = 1 - (1 - u) ** 2.2
    lvl = np.clip((t - t0) / (t1 - t0), 0, 1) ** 1.3 * np.interp(t, [t1, T_VERSE, T_PAD, T_SWARM, T_PULL - 0.5], [1, 0.75, 0.38, 0.18, 0.0])
    for det, pan, ph in ((1.0, 0.38, 0.0), (1.013, 0.62, 2.0)):
        f = (60 + 130 * u) * det * (1 + 0.006 * np.sin(2 * math.pi * 0.7 * t + ph))
        w = 2 * math.pi * np.cumsum(f) / SR
        y = sum(a * np.sin(h * w + ph * h) for h, a in ((1, 0.5), (2, 1.0), (3, 0.22), (4, 0.5), (6, 0.22), (8, 0.10)))
        air = shape(rng.normal(size=n), 500, 4200) * (0.6 + 0.4 * np.sin(2 * w))
        put(out, (y * 0.5 + air * 0.9) * lvl, 0.0, 0.15, pan)
    return out


def sparkles(rng, n):
    """lights coming on: tiny glints from T_WAVE, thicker as the swarm fills, gone into the lift"""
    out = np.zeros((2, n))
    t = T_WAVE
    while t < T_PULL + BAR:
        dens = np.interp(t, [T_WAVE, T_SWARM, T_PULL, T_PULL + BAR], [3.0, 9.0, 12.0, 6.0])
        f = rng.choice([hz(x) for x in ("C7", "F7", "A7", "C8", "D8", "F8")]) * rng.uniform(0.995, 1.005)
        m = int(0.12 * SR)
        tt = np.arange(m) / SR
        y = np.sin(2 * math.pi * f * tt) * np.exp(-tt / 0.02) * (1 - np.exp(-tt / 0.0005))
        y[:40] += 0.3 * rng.normal(size=40) * np.exp(-np.arange(40) / 8.0)
        put(out, y, t, rng.uniform(0.025, 0.065), rng.uniform(0.1, 0.9))
        t += rng.exponential(1.0 / dens)
    return out


def shells(rng, n):
    """every shell of show.SHELLS on its burst, on its side of the sky, bigger with speed"""
    out = np.zeros((2, n))
    ts = np.array([s[0] for s in SHELLS])
    used = 0
    for tb, x, speed, kind in SHELLS:
        if not (0 <= tb < DUR):
            continue
        kind = kind if kind in ("peony", "chrys", "willow", "ring", "palm", "strobe", "mine") else "peony"
        size = min(max((speed - 30.0) / 65.0, 0.0), 1.0)
        together = int((np.abs(ts - tb) < 0.06).sum())       # shells that open as one share the air
        near = int((np.abs(ts - tb) < 0.75).sum())           # and a thick sky is not a loud one
        g = 0.42 * together ** -0.35 * max(near / together / 2.0, 1.0) ** -0.40
        put(out, boom(rng, size, kind), tb, g, 0.5 + x / 300.0 * 0.84)
        used += 1
    return out, used


def last_note(rng, n):
    """T_OFF: one soft high tine, the switch going off"""
    out = np.zeros((2, n))
    y = tine(hz("F6"), rng)
    y *= np.exp(-np.arange(len(y)) / (0.42 * SR))
    put(out, y, T_OFF, 0.50, 0.55)
    return out


def bandrms(x, a, b, lo, hi):
    seg = x[:, int(a * SR):int(b * SR)]
    return math.sqrt(sum((shape(c, lo, hi) ** 2).mean() for c in seg) / 2)


def render():
    rng = np.random.default_rng(2027)
    n, m = int(round(SR * DUR)), int(SR * (DUR + 6))
    stems = {}
    box = np.stack([shape(c, 150, 9000) for c in music_box(rng, m)])
    stems["box"] = box * 0.62 + room(box, rng) * 0.28
    warm = band(rng, m)
    stems["band"] = warm * 1.30 + room(warm, rng) * 0.38
    kit = drums(rng, m)
    stems["drums"] = kit * 1.30 + room(kit, rng) * 0.28
    mach = machine(rng, m)
    stems["machine"] = mach + room(mach, rng) * 0.10
    spark = sparkles(rng, m)
    stems["sparkles"] = spark + room(spark, rng) * 0.5
    sky, used = shells(rng, m)
    stems["sky"] = sky * 5.0 + room(sky, rng, 0.9) * 2.0
    gate = ramp(m, [T_LAST + 0.8, T_OFF - 0.3], [1.0, 0.0])  # by T_OFF only the comb is left
    for k in ("band", "drums", "sky", "machine", "sparkles"):
        stems[k] = stems[k] * gate
    end = last_note(rng, m)
    click = np.zeros((2, m))
    put(click, relay(rng, 2100.0), T_OFF, 0.10, 0.5)
    stems["end"] = end * 0.80 + room(end, rng, 0.35) * 0.16 + click
    mix = sum(stems.values())
    lead_band = bandrms(stems["box"] + stems["band"], T_YEAR, T_DIVE, 450, 3500)
    sky_band = bandrms(stems["sky"], T_YEAR, T_DIVE, 450, 3500)
    mix[:, :m - n] += mix[:, n:]                             # what still rings at the end rings on into the beginning
    mix = mix[:, :n]
    mix = np.tanh(mix / KNEE)
    mix = mix / np.abs(mix).max() * 0.70
    air = np.stack([shape(rng.normal(size=n), 45, 170) for _ in range(2)])   # night air: FFT-shaped, so it is periodic
    mix += air / np.sqrt((air ** 2).mean()) * 0.0011
    mix = mix / np.abs(mix).max() * 0.70                     # peaks at -3 dB
    return mix, used, 20 * math.log10(lead_band / max(sky_band, 1e-9))


if __name__ == "__main__":
    x, used, margin = render()
    q = np.round(x.T * 32767).astype("<i2")
    with wave.open(os.path.join(HERE, "music.wav"), "wb") as f:
        f.setnchannels(2), f.setsampwidth(2), f.setframerate(SR)
        f.writeframes(q.tobytes())
    db = lambda v: 20 * math.log10(max(v, 1e-9))
    part = lambda a, b: db(math.sqrt((x[:, int(a * SR):int(b * SR)] ** 2).mean()))
    step = np.abs(np.diff(x, axis=1)).max()
    print(f"music.wav {x.shape[1] / SR:.3f} s · peak {db(np.abs(x).max()):.2f} dB · clipped {int((np.abs(q) >= 32767).sum())}")
    print("rms dB · " + " · ".join(f"{a:g}-{b:g}: {part(a, b):.1f}" for a, b in
                                   ((0, 0.4), (T_VERSE, T_PH2), (T_PULL, T_CH), (T_CH, T_CH + 4 * BAR), (T_CH + 4 * BAR, T_OFF), (T_OFF, DUR))))
    print(f"seam |x[0]-x[-1]| {abs(x[:, 0] - x[:, -1]).max():.5f} (x[0] {x[0, 0]:+.5f}, x[-1] {x[0, -1]:+.5f}; largest step anywhere {step:.4f})")
    print(f"shells used {used} of {len(SHELLS)} from {SHELL_SRC} · tune over shells, 450-3500 Hz, {T_YEAR:g}-{T_DIVE:g} s: {margin:+.1f} dB")
