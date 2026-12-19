# music.py: the celesta. The opening theme of Tchaikovsky's "Dance of the Sugar Plum Fairy" (The Nutcracker, 1892,
# public domain), synthesized here: every note is one steel bar struck by a felt hammer, the strings underneath are
# plucked, a low reed answers, and the toys make their own small noises. No samples, no API: numpy and the wave module.
# The picture reads CUE, SLEEP, MELODY and TAPS from this file, so every toy wakes on the very note you hear.
import math, os, wave
import numpy as np

SR, LOOP = 44100, 30.0
STEP, T0 = 0.21, 0.10                      # seconds a semiquaver (eight to a bar), and when the first bar starts
SLOW_FROM, SLOW = 96, 0.0174               # the spring runs down: from this step on every step is longer than the last

# the tune, in E minor: "note:semiquavers", a "/" hangs the lower notes of the chord under it, bars only for the eye
THEME = ("r:2 G6/E5/B5:1 E6/B4/G5:1 G6/E5/B5:2 F#6/C5/E5/A5:2 | D#6/A4/C5/F#5:2 E6/A#4/C#5/G5:2 D6/B4/F5/G#5:1 D6/F5/G#5:1 D6/B4/F5/G#5:2 | "
         "C#6/A#4/E5/G5:1 C#6/E5/G5:1 C#6/A#4/E5/G5:2 C6/A4/D#5/F#5:1 C6/D#5/F#5:1 C6/A4/D#5/F#5:2 | "
         "B5/G4/E5:1 E6/B4/G5:1 C6/A4/E5:1 E6/C5/F#5:1 B5/G4/E5:2 r:2")
ANSWER = ("r:2 G5/E4/C5:1 E5/G4:1 G5/E4/C5:2 F#5/D#4/C5:2 | C6/A4/D#5/F#5:2 B5/G4/E5/G5:2 G6/E5/A#5/C#6:1 G6/A#5/C#6:1 G6/E5/A#5/C#6:2 | "
          "F#6/D5/G#5/B5/D6:1 F#6/B5/D6:1 F#6/D5/G#5/B5/D6:2 E6/C#5/F#5/A#5:1 E6/F#5/A#5:1 E6/C#5/F#5/A#5:2 | "
          "D#6/B4/F#5/B5:1 F#6/D#5:1 E6/F#5/A#5:1 F#6/F#4:1 D#6/B4/F#5/B5:2 r:2")
CODA = ("r:2 E6/F#4/C#5/A#5:1 C#6/A#4/E5/F#5:1 E6/F#4/C#5/A#5:2 D#6/B4/F#5/B5:2 | r:2 D6/E4/B4/G#5:1 B5/G#4/D5/E5:1 D6/E4/B4/G#5:2 C#6/A4/E5/A5:2 | "
        "r:2 C6/D4/A4/F#5:1 A5/F#4/C5/D5:1 C6/D4/A4/F#5:2 B5/G4/D5/G5:2 | r:2 B5/A5:.5 D#6/F#5:.5 F#6/D#5:.5 B6/B4:.5 E6/E5/G5/B5:2 r:2")
PARTS = (("theme", THEME), ("answer", ANSWER), ("big", THEME), ("coda", CODA))
# the plucked strings, a bar at a time, one entry a quaver: the basses, then the chord that answers them
E_BAR = "E3 G3+B3+E4 E3 A3+C4+F#4"
PIZZ = dict(theme=(E_BAR, "E3 A#3+C#4+G4 E3 B3+D4+G#4", "E3 C#4+E4+A#4 E3 D#4+F#4+C5", "E4+B3+G4+B4 E4+A3+F#4+C5 E4+B3+G4+B4 r"),
            answer=("A#2 E3+G3+C4 A2 F#3+C4+D#4", "G2 E3+G3+B3+E4 F#2 F#3+A#3+C#4+E4", "F#3 G#3+B3+D4+F#4 F#2 F#3+A#3+C#4+E4",
                    "B2+F#3+B3+D#4+F#4 C3+F#3+A3+E4+F#4 B2+F#3+B3+D#4+F#4 r"),
            coda=("F#3 r A#3+C#4+E4 B2+F#3+B3+D#4", "E3 r G#3+B3+D4 A2+E3+A3+C#4", "D3 r F#3+A3+C4 G2+D3+G3+B3", "B2 r E2+G3+B3+E4 r"))
PIZZ["big"] = PIZZ["theme"]
# the low reed (a bass clarinet in the score) answers each phrase with a quick run down: (the step it starts on, its notes)
REED = ((30, "E3:.5 D3:.5 C3:.5 B2:.5 A#2:4 A2:4 G2:4 F#2:6"), (62, "B2:.5 A2:.5 G2:.5 F#2:.5 E2:14"),
        (94, "G4:.5 F#4:.5 E4:.5 D4:.5 C#4:5"), (102, "F#4:.5 E4:.5 D#4:.5 C#4:.5 B3:5"), (110, "E4:.5 D4:.5 C#4:.5 B3:.5 A3:5"),
        (118, "D4:.5 C4:.5 B3:.5 A3:.5 G3:5"))
STEPS = {"C": 0, "D": 2, "E": 4, "F": 5, "G": 7, "A": 9, "B": 11}


def hz(name):
    """'F#5' -> 739.99"""
    semis = STEPS[name[0]] + name.count("#") + 12 * (int(name[-1]) - 4) - 9
    return 440.0 * 2 ** (semis / 12)


def when(step):
    """semiquavers from the start of the tune -> seconds. Steady, until the spring runs down"""
    over = max(step - SLOW_FROM, 0.0)
    return T0 + STEP * (step + SLOW * over * over)


def melody():
    """every note of the tune: (seconds, semiquavers long, name, which part, the notes under it, its step)"""
    out, step = [], 0.0
    for part, tune in PARTS:
        for tok in tune.replace("|", " ").split():
            names, n = tok.split(":")
            if names != "r":
                top, *under = names.split("/")
                out.append((when(step), float(n), top, part, under, step))
            step += float(n)
    return out, step


MELODY, NSTEPS = melody()
T_BIG, T_CODA, T_LAST = when(64), when(96), MELODY[-1][0]

# the night's programme: which step of the tune wakes each toy, and which step of the last phrase sends it back to sleep
CUE_STEP = dict(key=2, car=4, train=8, house=10, soldiers=12, shelf=16, ball=24, jack=32, robot=36, horse=44, top=48, teddy=52,
                pend=64)
SLEEP_STEP = dict(pend=96, teddy=98, top=100, horse=102, robot=106, jack=108, ball=110, soldiers=114, shelf=115, house=116,
                  train=118, car=122, key=124)
CUE = {k: when(s) for k, s in CUE_STEP.items()}
SLEEP = {k: when(s) for k, s in SLEEP_STEP.items()}
TOYS = ("key", "car", "train", "house", "soldiers", "ball", "jack", "robot", "horse", "top", "teddy")
# the tin soldiers drum the "ti-ka-tum" of the tune: every run of three repeated notes, every beat of the big phrase,
# and a few last taps with the tune as it runs down
TAPS = sorted({n[0] for n in MELODY if CUE["soldiers"] - 0.01 <= n[0] < SLEEP["soldiers"] - 0.01 and
               (n[3] in ("big", "coda") or (n[5] % 32) in (12, 13, 14, 16, 17, 18, 20, 21, 22))} |
              {when(s) for s in range(64, 94) if s % 4 != 3})
CHUFFS = [when(s) for s in range(CUE_STEP["train"], SLEEP_STEP["train"] + 1, 2)]      # the engine, a chuff a quaver
TICKS = [0.5 * k for k in range(60)]                                                  # the wall clock: sixty ticks to the loop


# ---------------------------------------------------------------- the instruments
def bar(f, rng):
    """one celesta bar: a struck steel plate over a wooden resonator. A pure bell tone, an octave shimmer,
    the plate's own out-of-tune overtones gone at once, and the soft knock of the felt"""
    ring = 0.62 * (1046.0 / f) ** 0.40                       # low bars ring longer
    t = np.arange(int(SR * min(ring * 6, 4.0))) / SR
    w = 2 * math.pi * f * t
    y = np.sin(w) * np.exp(-t / ring)
    y += 0.18 * np.sin(w * 1.0015 + 1.0) * np.exp(-t / ring)                 # a slow shimmer
    y += 0.30 * np.sin(2 * w + 0.4) * np.exp(-t / (ring * 0.45))
    y += 0.20 * np.sin(4 * w + 1.1) * np.exp(-t / (ring * 0.16))             # the bell in it
    for k, a, d in ((2.76, 0.26, 0.050), (5.40, 0.16, 0.022), (8.93, 0.07, 0.010)):
        if k * f < 0.45 * SR:
            y += a * np.sin(k * w) * np.exp(-t / d)
    y *= 1 - np.exp(-t / 0.0009)
    n = int(0.006 * SR)
    y[:n] += 0.06 * rng.normal(size=n) * np.exp(-np.arange(n) / (0.0015 * SR))
    return y


def pluck(f, rng):
    """one plucked string: a comb of harmonics, the high ones dying first, and it is over in a third of a second"""
    t = np.arange(int(SR * 0.9)) / SR
    y = np.zeros(len(t))
    for k in range(1, 15):
        if k * f > 5000:
            break
        y += np.sin(2 * math.pi * k * f * t * (1 + 0.0003 * k * k) + rng.random() * 6.283) / k ** 1.15 * np.exp(-t * (3.2 + 1.5 * k))
    return y * (1 - np.exp(-t / 0.002))


def reed(f, dur):
    """a low clarinet-like note: only the odd harmonics, a soft start, a little breath"""
    t = np.arange(int(SR * (dur + 0.08))) / SR
    y = sum(np.sin(2 * math.pi * k * f * t) / k ** 1.5 for k in (1, 3, 5, 7, 9) if k * f < 4000)
    return y * np.clip(t / 0.018, 0, 1) * np.clip((dur + 0.08 - t) / 0.07, 0, 1)


def shape(x, lo, hi):
    """keep only the frequencies between lo and hi (soft edges)"""
    X = np.fft.rfft(x)
    f = np.fft.rfftfreq(len(x), 1 / SR)
    return np.fft.irfft(X / (1 + (lo / np.maximum(f, 1e-3)) ** 4) / (1 + (f / hi) ** 4), len(x))


def put(out, y, t, gain, pan):
    """lay one sound into the stereo tape at second t"""
    i = int(t * SR)
    seg = slice(i, min(i + len(y), out.shape[1]))
    out[0, seg] += y[:seg.stop - i] * gain * math.cos(pan * math.pi / 2)
    out[1, seg] += y[:seg.stop - i] * gain * math.sin(pan * math.pi / 2)


def score():
    """everything the celesta plays: (seconds, name, how hard)"""
    notes = []
    for t, n, name, part, under, step in MELODY:
        soft = 1.0 if part != "coda" else 0.85 - 0.25 * (t - T_CODA) / (T_LAST - T_CODA)
        loud = (1.15 if part == "big" else 1.0) * soft
        notes.append((t, name, loud))
        notes += [(t, u, 0.42 * loud) for u in under]
        if part == "big":                                    # the big phrase is doubled, an octave up and an octave down
            notes += [(t, name[:-1] + str(int(name[-1]) - 1), 0.45), (t, name[:-1] + str(int(name[-1]) + 1), 0.16)]
    for k, name in enumerate(("E5", "G5", "B5", "E6", "G6", "B6", "E7")):   # a sweep up the keys into the big phrase
        notes.append((T_BIG - 0.40 + 0.05 * k, name, 0.22))
    return sorted(notes)


def celesta(rng, n):
    out, cache = np.zeros((2, n)), {}
    for t, name, vel in score():
        f = hz(name)
        if name not in cache:
            cache[name] = bar(f, rng)
        pan = 0.5 + 0.20 * math.log2(f / 1200.0) / 1.5       # low bars to the left, high to the right
        put(out, cache[name], t + rng.normal(0, 0.003), vel * (0.94 + 0.12 * rng.random()) * min(1.0, (1300.0 / f) ** 0.6), pan)
    return out


def strings(rng, n):
    """pizzicato: cellos and basses in octaves, the chord on the off-quaver. Softer as the box runs down"""
    out = np.zeros((2, n))
    for p, (part, _) in enumerate(PARTS):
        loud = dict(theme=1.0, answer=1.0, big=1.25, coda=0.7)[part]
        for b, bar_ in enumerate(PIZZ[part]):
            for q, tok in enumerate(bar_.split()):
                for k, name in enumerate(tok.split("+") if tok != "r" else ()):
                    low = hz(name) < 180
                    put(out, pluck(hz(name), rng), when(32 * p + 8 * b + 2 * q) + 0.004 * k, (0.46 if low else 0.20) * loud, 0.42 + 0.03 * k)
                    if low:
                        put(out, pluck(hz(name) / 2, rng), when(32 * p + 8 * b + 2 * q), 0.34 * loud, 0.40)
    return out


def low_reed(n):
    out = np.zeros((2, n))
    for s0, run in REED:
        step = s0
        for tok in run.split():
            name, m = tok.split(":")
            m = float(m)
            y = reed(hz(name), when(step + m) - when(step) - (0.0 if m < 1 else 0.10))
            if m > 1:                                        # the note it lands on dies away
                y *= np.exp(-np.arange(len(y)) / SR / (0.45 * m * STEP))
            put(out, y, when(step), 0.17 if m < 1 else 0.20, 0.36)
            step += m
    return out


# ---------------------------------------------------------------- the toys' own noises, all quiet
def click(rng, f, d=0.004, m=0.03):
    k = np.arange(int(SR * m)) / SR
    return (rng.normal(size=len(k)) * np.exp(-k / d) * 0.6 + np.sin(2 * math.pi * f * k) * np.exp(-k / (d * 2.5))) * np.exp(-k / 0.012)


def toys(rng, n):
    out = np.zeros((2, n))
    for k in range(13):                                      # the key: a ratchet, quick and then slower
        put(out, click(rng, 2300 + 200 * (k % 2), 0.002), CUE["key"] - 0.20 + 0.055 * k + 0.0016 * k * k, 0.030, 0.72)
    for i, t in enumerate(CHUFFS):                           # the engine: a soft chuff, every other one softer
        m = int(SR * 0.16)
        k = np.arange(m) / SR
        y = shape(rng.normal(size=m), 250, 1400) * np.minimum(k / 0.012, 1) * np.exp(-k / 0.045)
        fade = min(1.0, (i + 1) / 3, (len(CHUFFS) - i) / 4)
        put(out, y / np.abs(y).max(), t, (0.022 if i % 2 == 0 else 0.013) * fade, 0.30)
    for i, t in enumerate(TAPS):                             # the tin drums: a tight rattle with a small ring
        k = np.arange(int(SR * 0.09)) / SR
        y = shape(rng.normal(size=len(k)), 900, 6000) * np.exp(-k / 0.014) * 0.7
        y += (np.sin(2 * math.pi * 410 * k) + 0.6 * np.sin(2 * math.pi * 655 * k)) * np.exp(-k / 0.030)
        put(out, y / np.abs(y).max(), t, 0.034 * (1.0 if t < T_CODA else 0.55), 0.22)
    k = np.arange(int(SR * 0.9)) / SR                        # the jack-in-the-box: boing, the spring you see
    f = 250 + 190 * np.exp(-5 * k) * np.cos(17 * k)
    y = np.sin(2 * math.pi * np.cumsum(f) / SR) * np.exp(-k / 0.22) * np.minimum(k / 0.004, 1)
    put(out, y + 0.3 * click(rng, 900, 0.006, 0.9)[:len(y)], CUE["jack"], 0.060, 0.80)
    for j, name in enumerate(("E7", "G7", "B7", "E8")):      # the ballerina: four tiny bells
        put(out, bar(hz(name), rng)[:int(SR * 0.6)], CUE["ball"] + 0.03 + 0.07 * j, 0.030, 0.66)
    for i, t in enumerate(TICKS):                            # the wall clock, heard when the tune thins out
        loud = 0.004 + 0.016 * float(np.clip((t - T_CODA) / 5.0, 0, 1)) + 0.010 * (t < 0.4)
        put(out, click(rng, 1500 if i % 2 else 1150, 0.003), t + 0.002, loud, 0.40)
    return out


def room_tone(x, rng):
    """the shop around it: a short bright bloom, different in each ear"""
    n = int(1.6 * SR)
    t = np.arange(n) / SR
    out = np.zeros_like(x)
    for ch in range(2):
        ir = shape(rng.normal(size=n), 250, 6000) * np.exp(-t / 0.36) * (t > 0.012)
        ir /= np.sqrt((ir ** 2).sum())
        m = x.shape[1] + n
        out[ch] = np.fft.irfft(np.fft.rfft(x[ch], m) * np.fft.rfft(ir, m), m)[:x.shape[1]]
    return out


def render():
    rng = np.random.default_rng(1892)
    n, m = int(SR * LOOP), int(SR * (LOOP + 6))
    cel = np.stack([shape(c, 200, 11000) for c in celesta(rng, m)])
    band = cel + np.stack([shape(c, 60, 4200) for c in strings(rng, m)]) * 0.55 + np.stack([shape(c, 80, 2600) for c in low_reed(m)])
    mix = band * 0.80 + room_tone(band, rng) * 0.30
    mix = mix / np.abs(mix).max() * 0.66                     # the music sets the level
    noises = toys(rng, m)
    mix += noises + room_tone(noises, rng) * 0.20
    mix[:, :m - n] += mix[:, n:]                             # what still rings at the end rings on into the beginning
    mix = mix[:, :n]
    return mix / np.abs(mix).max() * 0.705                   # peaks at -3 dB


if __name__ == "__main__":
    x = render()
    peak, rms = np.abs(x).max(), math.sqrt((x ** 2).mean())
    path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "music.wav")
    with wave.open(path, "wb") as f:
        f.setnchannels(2), f.setsampwidth(2), f.setframerate(SR)
        f.writeframes((x.T * 32767).astype("<i2").tobytes())
    print(f"music.wav {len(x[0]) / SR:.1f} s · peak {20 * math.log10(peak):.1f} dB · rms {20 * math.log10(rms):.1f} dB · "
          f"clipped {int((np.abs(x) >= 1).sum())} · big phrase {T_BIG:.2f} s · coda {T_CODA:.2f} s · last note {T_LAST:.2f} s")
