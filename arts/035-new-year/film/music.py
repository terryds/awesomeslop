# music.py: the score, and the clock of the show. "Auld Lang Syne" (traditional, public domain), synthesized
# here: a music box for the first line, a tick and a soft drum under every number of the countdown, a big chord
# and the thump of every shell at midnight, the whole chorus warm and bright over the new year, and its last
# line once more on the music box alone while the year flies back into the words.
# No samples, no API: numpy and the wave module. drones.py reads LAND, ZERO and FIREWORKS from this file,
# so every picture is complete on its beat and every shell opens on its own boom.
import math, os, wave
import numpy as np

SR = 44100
BEATS, LOOP = 60, 30.0                      # sixty beats, then round again
BEAT = LOOP / BEATS                         # 0.5 s: every beat and every half beat falls on a frame of the film

# the beat every picture is complete on
ZERO = 20                                   # midnight
LAND = dict([("sphere", 5)] + [(str(n), ZERO - n) for n in range(10, 0, -1)]
            + [("burst", ZERO + 2.5), ("2027", ZERO + 6), ("hook", BEATS - 1)])

# the tune, in F: "note:beats", bars only for the eye. The first line starts on beat 0 (its bars on 1 and 5),
# the climb on 10, the chorus on 19 (its eight bars on 20, 24 ... 48), the tag on 51
VERSE = "C5:1 | F5:1.5 F5:.5 F5:1 A5:1 | G5:1.5 F5:.5 G5:1 A5:1 | F5:1"    # "should auld acquaintance be forgot"
CLIMB = "C5:1 D5:1 E5:1 F5:1 G5:1 A5:1 A#5:1 C6:1 E6:1"            # one step for every number, ten down to two
CHORUS = ("D6:1 | C6:1.5 A5:.5 A5:1 F5:1 | G5:1.5 F5:.5 G5:1 D6:1 | C6:1.5 A5:.5 A5:1 C6:1 | D6:3 "     # "for auld lang syne, my dear, for auld lang syne,
          "D6:1 | C6:1.5 A5:.5 A5:1 F5:1 | G5:1.5 F5:.5 G5:1 A5:1 | F5:1.5 D5:.5 D5:1 C5:1 | F5:3")      # we'll tak a cup o' kindness yet, for auld lang syne"
TAG = "A5:1 | F5:1.5 D5:.5 D5:1 C5:1 | F5:3"                               # "for auld lang syne", once more, on the comb alone
# the harmony: (from beat, beats long, chord)
CHORDS = {"F": ("F2", "F3 A3 C4"), "F7": ("F2", "F3 A3 D#4"), "C7": ("C3", "E3 G3 A#3"), "Bb": ("A#2", "F3 A#3 D4"), "Dm": ("D3", "F3 A3 D4"),
          "Csus": ("C3", "F3 G3 A#3")}
HARMONY = [(0, 1, "F"), (1, 4, "F"), (5, 4, "C7"), (9, 1, "F"), (10, 6, "Csus"), (16, 4, "C7"),
           (20, 4, "F"), (24, 4, "C7"), (28, 3, "F"), (31, 1, "F7"), (32, 4, "Bb"),
           (36, 4, "F"), (40, 4, "C7"), (44, 2, "Dm"), (46, 1, "Bb"), (47, 1, "C7"), (48, 4, "F"),
           (52, 2, "Dm"), (54, 1, "Bb"), (55, 1, "C7"), (56, 4, "F")]
END = ZERO + 32                             # the end of the chorus: from here the band falls back to the music box
# the shells: beats after midnight, x, height of the burst, depth, size, colour, stars, kind
# (0 a peony, 1 crackling glitter, 2 a willow that hangs and drips gold)
FIREWORKS = [(0.0, -54, 74, 45, 0.78, "gold", 44, 0), (0.0, 54, 74, 45, 0.78, "gold", 44, 0),            # midnight: the first wave
             (2.0, 0, 88, 60, 0.70, "ice", 40, 1), (3.0, -62, 50, 50, 0.60, "rose", 36, 0),
             (4.0, 62, 52, 50, 0.60, "ice", 36, 1), (5.0, -20, 86, 60, 0.66, "gold", 38, 0),
             (6.0, -60, 44, 45, 0.62, "gold", 38, 0), (6.0, 60, 44, 45, 0.62, "gold", 38, 0),            # "2027" is whole: the second wave
             (6.0, 0, 84, 60, 0.86, "rose", 46, 0), (7.5, -36, 82, 55, 0.62, "ice", 38, 1),
             (8.5, 36, 82, 55, 0.62, "rose", 38, 0), (10.0, -60, 46, 45, 0.62, "rose", 38, 0),
             (10.0, 60, 46, 45, 0.62, "ice", 38, 1), (10.0, 0, 86, 60, 0.86, "gold", 46, 0),
             (10.5, -40, 78, 55, 0.60, "gold", 36, 0),
             (12.0, -55, 66, 50, 0.74, "gold", 50, 2), (12.0, 55, 66, 50, 0.74, "gold", 50, 2),          # the long high note: willows
             (13.0, 0, 90, 60, 0.74, "ice", 44, 1), (14.0, -30, 84, 55, 0.66, "rose", 40, 0),
             (15.0, 32, 84, 55, 0.66, "gold", 40, 0),
             (16.0, -60, 46, 45, 0.64, "ice", 38, 0), (16.0, 60, 46, 45, 0.64, "ice", 38, 0),
             (16.0, 0, 86, 60, 0.92, "gold", 50, 0), (17.5, -44, 78, 55, 0.64, "rose", 40, 1),
             (18.5, 44, 78, 55, 0.64, "gold", 40, 1),
             (20.0, 0, 92, 60, 0.92, "gold", 56, 2), (20.0, -60, 44, 45, 0.62, "rose", 38, 0),
             (20.0, 60, 44, 45, 0.62, "rose", 38, 0), (22.0, -26, 88, 60, 0.66, "ice", 40, 0),
             (22.5, 26, 88, 60, 0.66, "ice", 40, 1),
             (24.0, -56, 64, 50, 0.74, "gold", 50, 2), (24.0, 56, 64, 50, 0.74, "gold", 50, 2),
             (24.0, 0, 86, 60, 0.90, "rose", 50, 0), (25.0, -40, 80, 55, 0.64, "ice", 40, 1),
             (26.0, 40, 80, 55, 0.64, "gold", 40, 1), (27.0, 0, 90, 60, 0.70, "rose", 42, 0),
             (28.0, -60, 46, 45, 0.64, "gold", 40, 0), (28.0, 60, 46, 45, 0.64, "gold", 40, 0),          # the last note: five at once
             (28.0, -32, 84, 55, 0.76, "gold", 48, 2), (28.0, 32, 84, 55, 0.76, "gold", 48, 2),
             (28.0, 0, 90, 60, 1.00, "ice", 56, 1), (29.0, -50, 70, 50, 0.62, "gold", 38, 0),
             (29.5, 50, 70, 50, 0.62, "rose", 38, 0), (30.5, 0, 90, 60, 0.90, "gold", 56, 2)]            # and one willow left to burn out
KNEE = 3.4                                  # the level the mix starts to lean on the soft knee
STEPS = {"C": 0, "D": 2, "E": 4, "F": 5, "G": 7, "A": 9, "B": 11}


def hz(name):
    """'A#5' -> 932.33"""
    semis = STEPS[name[0]] + name.count("#") + 12 * (int(name[-1]) - 4) - 9
    return 440.0 * 2 ** (semis / 12)


def up(name, octaves=1):
    return name[:-1] + str(int(name[-1]) + octaves)


def notes(tune, beat, part):
    """a line of the tune as (seconds, beats long, name, which part)"""
    out = []
    for tok in tune.replace("|", " ").split():
        name, n = tok.split(":")
        out.append((beat * BEAT, float(n), name, part))
        beat += float(n)
    return out


MELODY = (notes(VERSE, 0, "verse") + notes(CLIMB, ZERO - 10, "countdown") + notes(CHORUS, ZERO - 1, "chorus")
          + notes(TAG, END - 1, "tag"))


def swell(beat):
    """how full the band is: a music box at first, growing through the countdown, everything at midnight,
    and falling back to the music box as the year flies off"""
    return float(np.interp(beat, [0, ZERO - 11, ZERO - 10, ZERO - 0.1, ZERO, END, BEATS], [0.22, 0.22, 0.30, 0.85, 1.0, 1.0, 0.22]))


# ---------------------------------------------------------------- the instruments
def tine(f, rng):
    """one tine of the music box: a pure tone that rings for a second, bright partials that die sooner,
    one of them out of tune and gone at once, and the tick of the pin letting go"""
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


def pad(f, sec, bright):
    """a soft pad: three voices a hair apart, a slow breath in and out, more overtones as the band fills"""
    t = np.arange(int(SR * (sec + 1.4))) / SR
    y = np.zeros(len(t))
    for det, ph in ((-0.0028, 0.0), (0.0, 1.3), (0.0031, 2.9)):
        for h in range(1, 7):
            if h * f < 6000:
                y += np.sin(2 * math.pi * f * h * (1 + det) * t + ph * h) * bright ** (h - 1) / h
    return y * np.clip(t / 0.45, 0, 1) ** 1.5 * np.clip((sec + 1.4 - t) / 1.4, 0, 1) ** 2 / 3


def lead(f, sec):
    """the tune sung out: a warm bowed voice, a little vibrato once the note has settled"""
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
    """a drum skin: a low note that falls as it dies"""
    t = np.arange(int(SR * sec)) / SR
    f = f1 + (f0 - f1) * np.exp(-t / 0.045)
    return np.sin(2 * math.pi * np.cumsum(f) / SR) * np.exp(-t / ring) * np.clip(t / 0.003, 0, 1)


def shape(x, lo, hi):
    """keep only the frequencies between lo and hi (soft edges)"""
    X = np.fft.rfft(x)
    f = np.fft.rfftfreq(len(x), 1 / SR)
    return np.fft.irfft(X / (1 + (lo / np.maximum(f, 1e-3)) ** 4) / (1 + (f / hi) ** 4), len(x))


def tick(rng):
    """the clock: a dry wooden click"""
    t = np.arange(int(SR * 0.09)) / SR
    y = np.sin(2 * math.pi * 1750 * t) * np.exp(-t / 0.011) + 0.5 * np.sin(2 * math.pi * 2630 * t) * np.exp(-t / 0.007)
    y[:200] += 0.6 * rng.normal(size=200) * np.exp(-np.arange(200) / 40.0)
    return y


def boom(rng, size, kind):
    """a shell opening: the crack, the thump in the chest, the rumble rolling away; crackle if it glitters,
    a long soft sizzle if it is a willow"""
    n = int(SR * 2.6)
    t = np.arange(n) / SR
    y = 0.9 * np.pad(thump(105, 40, 0.30, 1.6), (0, n - int(SR * 1.6)))
    y += 0.55 * shape(rng.normal(size=n) * np.exp(-t / 0.42), 30, 420)
    y += 0.50 * shape(rng.normal(size=n) * np.exp(-t / 0.05), 300, 3200)
    y += 0.10 * shape(rng.normal(size=n) * np.exp(-t / 0.7) * np.clip(t / 0.05, 0, 1), 1500, 7000)   # the stars hissing out
    if kind == 2:
        y += 0.10 * shape(rng.normal(size=n) * np.exp(-t / 1.1) * np.clip(t / 0.25, 0, 1), 2500, 9000)
    if kind == 1:
        for p in rng.uniform(0.15, 1.5, 70):
            i, m = int(p * SR), 90
            y[i:i + m] += 0.16 * rng.uniform(0.3, 1.0) * rng.normal(size=m) * np.exp(-np.arange(m) / 14.0)
    return y * (0.55 + 0.6 * size)


def put(out, y, sec, gain=1.0, pan=0.5):
    """lay a sound into the stereo mix at a time; pan 0 is left, 1 right"""
    i = max(int(round(sec * SR)), 0)
    seg = slice(i, min(i + len(y), out.shape[1]))
    out[0, seg] += y[:seg.stop - i] * gain * math.cos(pan * math.pi / 2) * 1.414
    out[1, seg] += y[:seg.stop - i] * gain * math.sin(pan * math.pi / 2) * 1.414


def room(x, rng, ring=0.55):
    """the night air around it all: a soft bloom, different in each ear"""
    n = int(2.4 * SR)
    t = np.arange(n) / SR
    out = np.zeros_like(x)
    for ch in range(2):
        ir = shape(rng.normal(size=n), 220, 5200) * np.exp(-t / ring) * (t > 0.015)
        ir /= np.sqrt((ir ** 2).sum())
        m = x.shape[1] + n
        out[ch] = np.fft.irfft(np.fft.rfft(x[ch], m) * np.fft.rfft(ir, m), m)[:x.shape[1]]
    return out


# ---------------------------------------------------------------- the score
def music_box(rng, n):
    """everything the comb plays: the tune, and under it one tine of the chord on every beat"""
    hits = []
    for sec, beats, name, part in MELODY:
        b = sec / BEAT
        hits.append((b, name, {"verse": 0.80, "countdown": 0.55 + 0.04 * (b - ZERO + 10), "chorus": 1.0, "tag": 0.78}[part]))
        if part == "chorus":                                 # the new year: the tune again an octave up, like bells
            hits.append((b, up(name), 0.50))
        if part == "tag":                                    # and fainter, as the bells ring off
            hits.append((b, up(name), 0.22))
    for b0, beats, chord in HARMONY:
        low, mid = CHORDS[chord]
        mid = mid.split()
        for k in range(int(beats * 2)):
            b = b0 + k / 2
            full = b >= ZERO and b < END
            if b < 1 or ZERO - 10 <= b < ZERO or (k % 2 and not full):
                continue                                     # quarters under the first line, quavers under the chorus
            j = k % 8
            name = (up(low), mid[1], mid[2], mid[1], up(mid[0]), mid[2], up(mid[1]), mid[2])[j]
            hits.append((b, name, (0.42 if j == 0 else 0.24) * (1.25 if full else 1.0)))
    for k, name in enumerate(("F5", "A5", "C6", "F6", "A6", "C7", "F7")):      # midnight: a run up the comb
        hits.append((ZERO + 0.11 * k, name, 0.42 - 0.03 * k))
    out, cache = np.zeros((2, n)), {}
    for b, name, vel in sorted(hits):
        f = hz(name)
        if name not in cache:
            cache[name] = tine(f, rng)
        pan = 0.5 + 0.2 * math.log2(f / 700.0) / 1.5          # low tines to the left of the comb, high to the right
        put(out, cache[name] * (0.92 + 0.16 * rng.random()), b * BEAT + abs(rng.normal(0, 0.002)), vel, pan)
    return out


def band(rng, n):
    """the pad under everything, and what joins it at midnight: a bass, a bowed voice singing the tune"""
    out = np.zeros((2, n))
    for b0, beats, chord in HARMONY:
        low, mid = CHORDS[chord]
        g = max(swell(b0), swell(b0 + beats * 0.6))
        for k, name in enumerate(mid.split() + ([up(low)] if g > 0.25 else [])):
            put(out, pad(hz(name), beats * BEAT, 0.35 + 0.4 * g), b0 * BEAT - 0.12, 0.10 + 0.20 * g, 0.3 + 0.2 * k)
        if b0 >= ZERO:
            for k in range(0, int(beats), 2):
                put(out, bass(hz(low), 2 * BEAT), (b0 + k) * BEAT, 0.50 if b0 + k < END else 0.3)
    for sec, beats, name, part in MELODY:
        if part == "chorus":
            put(out, lead(hz(name) / 2, beats * BEAT), sec, 0.20, 0.42)
            put(out, lead(hz(name), beats * BEAT), sec, 0.085, 0.58)
    return out


def countdown(rng, n):
    """ten to one: a tick and a soft drum on every number, each a little louder, a low C under them, the air
    rising in the last four, then the big drum and a wash of cymbal at midnight"""
    out = np.zeros((2, n))
    for k in range(10):
        b = ZERO - 10 + k
        put(out, tick(rng), b * BEAT, 0.30 + 0.045 * k, 0.5 + 0.12 * (-1) ** k)
        put(out, thump(118, 62, 0.16, 0.6), b * BEAT, 0.16 + 0.06 * k)
        put(out, bass(hz("C2"), BEAT), b * BEAT, 0.14 + 0.04 * k)
    m = int(4 * BEAT * SR)
    t = np.arange(m) / m
    rise = shape(rng.normal(size=m), 1200, 9000) * t ** 2.5
    put(out, rise / np.abs(rise).max(), (ZERO - 4) * BEAT, 0.20)
    for k in range(8):                                       # a roll into midnight
        put(out, shape(rng.normal(size=4000) * np.exp(-np.arange(4000) / 700.0), 900, 6000), (ZERO - 2 + k / 4) * BEAT, 0.05 + 0.03 * k)
    put(out, thump(92, 44, 0.55, 2.0), ZERO * BEAT, 0.95)
    for b in range(ZERO + 2, END, 2):                        # the new year: a drum on every half bar, a big one where
        big = b - ZERO in (2, 6, 10, 12, 16, 20, 24, 28)     # the shells open together
        put(out, thump(88, 44, 0.40, 1.6), b * BEAT, 0.50 if big else 0.20)
    m = int(3.2 * SR)
    wash = shape(rng.normal(size=m), 3500, 12000) * np.exp(-np.arange(m) / (0.8 * SR))
    for b, g in ((0, 0.22), (6, 0.12), (10, 0.14), (16, 0.14), (20, 0.12), (24, 0.14), (28, 0.20)):
        put(out, wash / np.abs(wash).max(), (ZERO + b) * BEAT, g)
    return out


def shells(rng, n):
    """every shell of FIREWORKS, on its beat, on its side of the sky"""
    out = np.zeros((2, n))
    for b, x, y, z, size, col, stars, kind in FIREWORKS:
        together = sum(1 for f in FIREWORKS if f[0] == b)    # shells that open as one share the air
        put(out, boom(rng, size, kind), (ZERO + b) * BEAT, 0.42 * together ** -0.3, 0.5 + x / 160.0)
    return out


def render():
    rng = np.random.default_rng(2027)
    n, m = int(round(SR * LOOP)), int(SR * (LOOP + 6))
    box = np.stack([shape(c, 150, 9000) for c in music_box(rng, m)])
    mix = box * 0.80 + room(box, rng) * 0.36
    warm = band(rng, m)
    mix += warm * 1.30 + room(warm, rng) * 0.38
    hits = countdown(rng, m)
    mix += hits * 1.30 + room(hits, rng) * 0.28
    sky = shells(rng, m)
    mix += sky * 2.20 + room(sky, rng, 0.9) * 1.00
    mix[:, :m - n] += mix[:, n:]                             # what still rings at the end rings on into the beginning
    mix = mix[:, :n]
    mix = np.tanh(mix / KNEE)                                # a soft knee, so the booms and the last bars do not own the level
    return mix / np.abs(mix).max() * 0.70                    # peaks at -3 dB


if __name__ == "__main__":
    x = render()
    path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "music.wav")
    with wave.open(path, "wb") as f:
        f.setnchannels(2), f.setsampwidth(2), f.setframerate(SR)
        f.writeframes((x.T * 32767).astype("<i2").tobytes())
    db = lambda v: 20 * math.log10(max(v, 1e-9))
    part = lambda a, b: db(math.sqrt((x[:, int(a * BEAT * SR):int(b * BEAT * SR)] ** 2).mean()))
    print(f"music.wav {len(x[0]) / SR:.2f} s · beat {BEAT:.4f} s · peak {db(np.abs(x).max()):.1f} dB · clipped {int((np.abs(x) >= 0.999).sum())} · "
          f"rms first line {part(0, 10):.1f} · countdown {part(10, 20):.1f} · midnight {part(20, 36):.1f} · chorus {part(36, 52):.1f} · tag {part(52, 60):.1f} dB · "
          f"seam {abs(x[:, 0] - x[:, -1]).max():.4f}")
