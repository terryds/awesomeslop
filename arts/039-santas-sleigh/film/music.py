# music.py: what you hear from Santa's seat. "Jingle Bells" (James Lord Pierpont, 1857, public domain), slow, on a
# music box, with a strap of sleigh bells keeping time, the wind of the flight, and a small chime every time a gift
# lands. No samples, no API: numpy and the wave module. The picture reads its clock from this file: the sleigh's
# speed, the note each gift lands on, the notes the rest of the town lights on, the beats the bank begins and ends on.
import math, os, wave
import numpy as np

SR, LOOP = 44100, 30.0
BARS, INTRO = 16, 4                        # sixteen bars of four, and four beats of bells alone before them
BEAT = LOOP / (BARS * 4 + INTRO)           # 0.441 s: about two thirds of the speed it is usually sung at
T0 = INTRO * BEAT                          # when the first note falls

# the tune, in G: "note:beats", one bar between the strokes
TUNE = ("B5:1 B5:1 B5:2 | B5:1 B5:1 B5:2 | B5:1 D6:1 G5:1.5 A5:.5 | B5:4 | "            # jingle bells, jingle bells, jingle all the way
        "C6:1 C6:1 C6:1.5 C6:.5 | C6:1 B5:1 B5:1 B5:.5 B5:.5 | "                        # oh what fun it is to ride in a
        "B5:1 A5:1 A5:1 B5:1 | A5:2 D6:2 | "                                            # one-horse open sleigh, hey
        "B5:1 B5:1 B5:2 | B5:1 B5:1 B5:2 | B5:1 D6:1 G5:1.5 A5:.5 | B5:4 | "            # jingle bells, jingle bells, jingle all the way
        "C6:1 C6:1 C6:1.5 C6:.5 | C6:1 B5:1 B5:1 B5:.5 B5:.5 | "                        # oh what fun it is to ride in a
        "D6:1 D6:1 C6:1 A5:1 | G5:4")                                                   # one-horse open sleigh
PARTS = ("the street", "the street", "the town", "over the hills")                      # four bars each
# the left hand of the comb, a chord a bar
CHORDS = ("G3 D4 B4", "G3 D4 B4", "G3 D4 B4", "G3 D4 B4", "C4 E4 G4", "G3 D4 B4", "A3 E4 G4", "D4 F#4 C5",
          "G3 D4 B4", "G3 D4 B4", "E3 E4 B4", "G3 D4 B4", "C4 E4 G4", "G3 D4 B4", "D4 F#4 C5", "G3 D4 B4")
GIFT_BEATS = (4, 6, 8, 10, 12, 16, 18, 20, 22, 24, 26, 28, 30, 32)                      # a gift lands on each of these
GLOW_BARS = (8, 12)                        # the big phrase: the rest of the town lights on its notes
BANK = (49, 54, 59)                        # beats: the sleigh leans left over the hills, then right, and is level again
STEPS = {"C": 0, "D": 2, "E": 4, "F": 5, "G": 7, "A": 9, "B": 11}
# how fast the sleigh flies, metres a second, at these seconds: slow along the street, away over the hills
SPEED = ((0.0, 30.0), (3.2, 12.0), (16.6, 12.0), (20.0, 21.0), (23.0, 44.0), (26.5, 53.0), (28.6, 38.0), (30.0, 30.0))


def hz(name):
    """'F#5' -> 739.99"""
    semis = STEPS[name[0]] + name.count("#") + 12 * (int(name[-1]) - 4) - 9
    return 440.0 * 2 ** (semis / 12)


def up(name, octaves=1):
    return name[:-1] + str(int(name[-1]) + octaves)


def ease(a, b, x):
    x = np.clip((np.asarray(x, float) - a) / (b - a), 0, 1)
    return x * x * (3 - 2 * x)


def when(beat):
    """beats from the first note -> seconds"""
    return T0 + np.asarray(beat, float) * BEAT


def speed(t):
    """how fast the sleigh is flying, metres a second"""
    return np.interp(np.asarray(t, float) % LOOP, [k[0] for k in SPEED], [k[1] for k in SPEED])


def melody():
    """every note of the tune: (seconds, beats long, name, which part, the beat it falls on)"""
    out, beat = [], 0.0
    for bar, tune in enumerate(TUNE.split("|")):
        for tok in tune.split():
            name, n = tok.split(":")
            out.append((float(when(beat)), float(n), name, PARTS[bar // 4], beat))
            beat += float(n)
    return out


MELODY = melody()
GIFTS = [n for n in MELODY if n[4] in GIFT_BEATS]           # the notes the gifts land on
GIFT_T = [n[0] for n in GIFTS]
GLOW_T = [n[0] for n in MELODY if GLOW_BARS[0] * 4 <= n[4] < GLOW_BARS[1] * 4]      # the notes the town lights on
T_GLOW, T_TREE = GLOW_T[0], float(when(40))                 # the last gift and the first of the town; the tree in the square
T_BANK = [float(when(b)) for b in BANK]
V_MAX = max(k[1] for k in SPEED)
assert len(GIFT_T) == len(GIFT_BEATS)


# ---------------------------------------------------------------- the music box (the comb of ../030-christmas-eve)
def tine(f, rng):
    """one plucked tine: a pure tone that rings for a second, a few bright partials that die sooner,
    and the tick of the pin letting go"""
    ring = 1.25 * (523.0 / f) ** 0.45                        # low tines ring longer
    t = np.arange(int(SR * min(ring * 5, 5.0))) / SR
    w = 2 * math.pi * f * t
    y = np.sin(w) * np.exp(-t / ring)
    y += 0.22 * np.sin(w * 1.0022 + 1.0) * np.exp(-t / ring)                 # two tines never quite agree: a slow shimmer
    y += 0.38 * np.sin(2 * w + 0.4) * np.exp(-t / (ring * 0.40))
    y += 0.16 * np.sin(3.01 * w) * np.exp(-t / (ring * 0.22))
    if 5.4 * f < 0.45 * SR:
        y += 0.20 * np.sin(5.4 * w) * np.exp(-t / 0.045)                     # the bar's own overtone, not in tune, gone at once
    if 8.9 * f < 0.45 * SR:
        y += 0.07 * np.sin(8.9 * w) * np.exp(-t / 0.018)
    y *= 1 - np.exp(-t / 0.0012)
    n = int(0.004 * SR)
    y[:n] += 0.05 * rng.normal(size=n) * np.exp(-np.arange(n) / (0.001 * SR))
    return y


def shape(x, lo, hi):
    """keep only the frequencies between lo and hi (soft edges)"""
    X = np.fft.rfft(x)
    f = np.fft.rfftfreq(len(x), 1 / SR)
    return np.fft.irfft(X / (1 + (lo / np.maximum(f, 1e-3)) ** 4) / (1 + (f / hi) ** 4), len(x))


def swell(beat):
    """the music leans in for the big phrase, when the whole town lights, and settles over the hills"""
    return float(1 + 0.28 * (ease(28, 33, beat) - ease(46, 52, beat)))


def sparkle():
    """a run up the comb as the tree in the square lights, and a slower one over the last note, back to the beginning"""
    run = ("G6", "A6", "B6", "D7", "E7", "G7", "A7", "B7")
    out = [(float(when(40)) + 0.11 * i, name, 0.20 - 0.012 * i) for i, name in enumerate(run)]
    out += [(float(when(60 + 0.5 * (i + 1))), name, 0.24 - 0.02 * i) for i, name in enumerate(("B4", "D5", "G5", "B5", "D6", "G6", "B6"))]
    return out


def score():
    """everything the comb plays: (seconds, name, how hard)"""
    notes = [(float(when(b - INTRO)), name, 0.30 + 0.05 * b) for b, name in enumerate(("G4", "D5", "G5", "A5"))]     # four soft tines lead in
    notes.append((0.0, "G3", 0.40))
    for t, n, name, part, beat in MELODY:
        notes.append((t, name, 0.92 * swell(beat)))
        if part == "the town":                               # the tune doubled an octave down and an octave up, where it swells
            notes += [(t, up(name, -1), 0.40), (t, up(name), 0.22)]
        elif part == "over the hills":
            notes.append((t, up(name, -1), 0.26))
    for bar, chord in enumerate(CHORDS):
        b0 = 4 * bar
        low, mid, top = chord.split()
        notes.append((when(b0), low, 0.52 * swell(b0)))
        if bar == 15:                                        # the last bar is the run up the comb
            continue
        if 8 <= bar < 12:                                    # under the big phrase: the chord rolled in half beats
            for k, name in enumerate((mid, top, up(mid), top, mid, top, up(mid))):
                notes.append((when(b0 + 0.5 + 0.5 * k), name, 0.23))
        elif bar in (3, 7):                                  # under the long notes: a slow roll up the chord
            for k, name in enumerate((mid, top, up(mid), up(top), up(mid), top)):
                notes.append((when(b0 + 1 + 0.5 * k), name, 0.22))
        else:
            notes += [(when(b0 + 1), mid, 0.25), (when(b0 + 2), top, 0.25), (when(b0 + 3), mid, 0.22)]
    notes += sparkle()
    return sorted((float(t), name, vel) for t, name, vel in notes)


def music_box(rng, n):
    out = np.zeros((2, n))
    cache = {}
    on_gift = set(round(t, 4) for t in GIFT_T)
    for t, name, vel in score():
        f = hz(name)
        if name not in cache:
            cache[name] = tine(f, rng)
        y = cache[name] * vel * (0.92 + 0.16 * rng.random()) * min(1.0, (700.0 / f) ** 0.5)
        late = rng.normal(0, 0.003)                          # a pin is never exactly where it should be (but a gift's is)
        i = max(int(round((t + (0 if round(t, 4) in on_gift else late)) * SR)), 0)
        pan = 0.5 + 0.22 * math.log2(f / 700.0) / 1.5        # low tines to the left of the comb, high to the right
        seg = slice(i, min(i + len(y), n))
        out[0, seg] += y[:seg.stop - i] * math.cos(pan * math.pi / 2)
        out[1, seg] += y[:seg.stop - i] * math.sin(pan * math.pi / 2)
    return out


def bloom(x, rng, ring=0.33, lo=250, hi=5200):
    """a little room round a sound: a short bright tail, different in each ear"""
    n = int(ring * 5 * SR)
    t = np.arange(n) / SR
    out = np.zeros_like(x)
    for ch in range(2):
        ir = shape(rng.normal(size=n), lo, hi) * np.exp(-t / ring) * (t > 0.012)
        ir /= np.sqrt((ir ** 2).sum())
        m = x.shape[1] + n
        out[ch] = np.fft.irfft(np.fft.rfft(x[ch], m) * np.fft.rfft(ir, m), m)[:x.shape[1]]
    return out


def pad(n):
    """under the big phrase, very quietly: the chord held, like a harmonium a long way below"""
    t = np.arange(n) / SR
    out = np.zeros((2, n))
    for bar in range(8, 14):
        a, b = float(when(4 * bar)), float(when(4 * bar + 4))
        env = ease(a - 0.25, a + 0.45, t) * (1 - ease(b - 0.25, b + 0.55, t))
        lvl = 1.0 if bar < 12 else 0.55 - 0.25 * (bar - 12)
        for k, name in enumerate(CHORDS[bar].split()):
            f = hz(name) / (2 if k else 1)
            for ch, det in ((0, 0.9985), (1, 1.0015)):
                w = 2 * math.pi * f * det * t
                out[ch] += env * lvl * (np.sin(w) + 0.30 * np.sin(2 * w + k) + 0.10 * np.sin(3 * w)) * (0.8 if k else 1.0)
    return out


# ---------------------------------------------------------------- the sleigh
def jingle(rng):
    """one shake of the strap: seven small round bells, each with its own pitch, each rattled two or three times
    by the pellet inside it"""
    m = int(SR * 0.50)
    t = np.arange(m) / SR
    y = np.zeros(m)
    for k in range(7):
        f = 2300.0 * 2 ** (k / 7.5) * rng.uniform(0.98, 1.02)
        for hit in range(rng.integers(2, 4)):
            t0 = rng.uniform(0.0, 0.012) + hit * rng.uniform(0.016, 0.034)
            d = np.maximum(t - t0, 0)
            a = (t >= t0) * (0.55 ** hit) * rng.uniform(0.6, 1.0)
            y += a * (np.sin(2 * math.pi * f * d) * np.exp(-d / 0.110) + 0.55 * np.sin(2 * math.pi * f * 1.83 * d + 1) * np.exp(-d / 0.060)
                      + 0.30 * np.sin(2 * math.pi * f * 2.71 * d + 2) * np.exp(-d / 0.035)) * (1 - np.exp(-d / 0.0006))
    click = shape(rng.normal(size=m) * np.exp(-t / 0.020), 3500, 12000)
    return y / np.abs(y).max() + 0.25 * click / np.abs(click).max()


def sleigh_bells(rng, n):
    """they keep time: a shake on every beat, the first and third of the bar a little harder, a light one between"""
    out = np.zeros((2, n))
    for half in range((BARS * 4 + INTRO) * 2):
        beat = half / 2 - INTRO
        vel = (1.0, 0.72, 0.86, 0.72)[int(beat) % 4] if half % 2 == 0 else 0.34
        vel *= 0.80 + 0.20 * float(speed(when(beat))) / V_MAX
        y = jingle(rng) * vel * rng.uniform(0.9, 1.1)
        i = int(round(float(when(beat)) * SR))
        pan = 0.5 + rng.uniform(-0.12, 0.12)                 # the team is straight ahead
        out[0, i:i + len(y)] += y[:n - i] * math.cos(pan * math.pi / 2)
        out[1, i:i + len(y)] += y[:n - i] * math.sin(pan * math.pi / 2)
    return out


def chime(name):
    """a gift lands: one small bright bar struck, the octave over the note of the tune, and its octave an instant after"""
    f = hz(up(name))
    t = np.arange(int(SR * 1.6)) / SR
    y = np.zeros(len(t))
    for f_, a, t0 in ((f, 1.0, 0.0), (2 * f, 0.40, 0.055), (3 * f, 0.16, 0.110)):
        d = np.maximum(t - t0, 0)
        w = 2 * math.pi * f_ * d
        y += (t >= t0) * a * (np.sin(w) * np.exp(-d / 0.42) + 0.30 * np.sin(2.76 * w) * np.exp(-d / 0.10)
                              + 0.12 * np.sin(5.40 * w) * np.exp(-d / 0.03)) * (1 - np.exp(-d / 0.0008))
    return y


def chimes(n):
    """one on each gift, from the side of the street its house is on"""
    out = np.zeros((2, n))
    for k, (t, _, name, _, _) in enumerate(GIFTS):
        y = chime(name)
        i = int(round(t * SR))
        pan = 0.34 if k % 2 == 0 else 0.66                   # the houses take turns: left, right
        out[0, i:i + len(y)] += y * math.cos(pan * math.pi / 2)
        out[1, i:i + len(y)] += y * math.sin(pan * math.pi / 2)
    return out


def wind(rng, n):
    """the air going by: more of it and higher the faster the sleigh flies, gusting; a whoosh into the climb,
    one into each lean of the bank, a small one as each gift is thrown. (n is one loop exactly: it has no seam)"""
    t = np.arange(n) / SR
    v = speed(t) / V_MAX
    out = np.zeros((2, n))
    gust = np.zeros(n)
    for tc, wd, a in [(float(when(36)), 0.9, 0.8), (T_BANK[0] + 0.5, 0.8, 1.0), (T_BANK[1] + 0.5, 0.8, 0.9)] + [(g - 1.0, 0.16, 0.22) for g in GIFT_T]:
        for k in (-1, 0, 1):
            gust += a * np.exp(-((t - tc - k * LOOP) / wd) ** 2)
    for ch in range(2):
        low = shape(rng.normal(size=n), 120, 520)
        mid = shape(rng.normal(size=n), 420, 1700) * (0.72 + 0.28 * np.sin(2 * math.pi * (5 * t / LOOP + 0.25 * ch)))
        high = shape(rng.normal(size=n), 1500, 5200) * (0.70 + 0.30 * np.sin(2 * math.pi * (8 * t / LOOP + 0.4 * ch + 0.1)))
        out[ch] = (low / np.abs(low).max() * (0.030 + 0.050 * v) + mid / np.abs(mid).max() * (0.012 + 0.060 * v ** 1.5 + 0.045 * gust)
                   + high / np.abs(high).max() * (0.002 + 0.030 * v ** 2 + 0.028 * gust))
    return out


def parts():
    """every layer, a few seconds longer than the loop so that nothing is cut off"""
    rng = np.random.default_rng(1225)
    n, m = int(SR * LOOP), int(SR * (LOOP + 6))
    box = music_box(rng, m)
    box = np.stack([shape(c, 150, 9000) for c in box])
    box = box * 0.80 + bloom(box, rng) * 0.34
    box *= 0.66 / np.abs(box).max()                          # the comb sets the level
    bells = sleigh_bells(rng, m)
    bells = bells * 0.75 + bloom(bells, rng, 0.25, 1500, 9000) * 0.30
    ch = chimes(m)
    ch = ch * 0.75 + bloom(ch, rng, 0.45, 800, 8000) * 0.40
    harm = pad(m)
    return dict(box=box, bells=bells / np.abs(bells).max() * 0.11, chimes=ch / np.abs(ch).max() * 0.20, pad=harm / np.abs(harm).max() * 0.045,
                wind=np.concatenate([wind(rng, n), np.zeros((2, m - n))], 1)), n


def render(only=None):
    layers, n = parts()
    mix = sum(layers.values())
    scale = 0.708 / np.abs(fold(mix, n)).max()               # peaks at -3 dB
    return fold(layers[only] if only else mix, n) * scale


def fold(x, n):
    """what still rings at the end rings on into the beginning"""
    x = x.copy()
    x[:, :x.shape[1] - n] += x[:, n:]
    return x[:, :n]


if __name__ == "__main__":
    x = render()
    peak, rms = np.abs(x).max(), math.sqrt((x ** 2).mean())
    path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "music.wav")
    with wave.open(path, "wb") as f:
        f.setnchannels(2), f.setsampwidth(2), f.setframerate(SR)
        f.writeframes((x.T * 32767).astype("<i2").tobytes())
    print(f"music.wav {len(x[0]) / SR:.1f} s · peak {20 * math.log10(peak):.1f} dB · rms {20 * math.log10(rms):.1f} dB · "
          f"clipped {int((np.abs(x) >= 1).sum())} · seam {np.abs(x[:, 0] - x[:, -1]).max():.4f} · beat {BEAT:.3f} s · "
          f"gifts {GIFT_T[0]:.2f} .. {GIFT_T[-1]:.2f} · tree {T_TREE:.2f} · bank {T_BANK[0]:.2f} {T_BANK[1]:.2f} {T_BANK[2]:.2f} s")
