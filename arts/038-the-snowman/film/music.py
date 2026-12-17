# music.py: the music box. "In the Bleak Midwinter" (Gustav Holst's tune of 1906, public domain), synthesized here:
# every note is one steel tine of the comb, plucked; under it the wind over the snowfield, and a faint airy pad
# that swells as the northern lights do. No samples, no API: numpy and the wave module.
# The picture reads MELODY and the times below from this file, so each curtain of light rises on the note you hear.
import math, os, wave
import numpy as np

SR, LOOP = 44100, 30.0
BEAT, T0 = 0.43, 0.90                      # seconds a beat (four to a bar), and when the first note falls
SLOW_FROM, SLOW = 52, 0.012                # the box runs down: from this beat on every beat is longer than the last

# the tune, in F: "note:beats", bars only for the eye
LINES = ("A5:1.5 Bb5:.5 C6:1 A5:1 | G5:2 F5:2 | G5:1.5 A5:.5 G5:1 D5:1 | G5:4",        # in the bleak midwinter, frosty wind made moan
         "A5:1.5 Bb5:.5 C6:1 A5:1 | G5:2 F5:2 | G5:1 A5:1 G5:1.5 F5:.5 | F5:4",        # earth stood hard as iron, water like a stone
         "Bb5:1.5 A5:.5 Bb5:1 C6:1 | D6:1 D6:1 A5:2 | C6:1 A5:1 G5:1 F5:1 | E5:4",      # snow had fallen, snow on snow, snow on snow
         "A5:1.5 Bb5:.5 C6:1 A5:1 | G5:2 F5:2 | G5:1 A5:1 G5:1.5 F5:.5 | F5:4")        # in the bleak midwinter, long ago
# what the left hand of the comb plays in each bar, a tine a beat: a low one on the downbeat, soft ones after it.
# A bar that begins with "roll" lies under a long note: one low tine, then the chord rolled up
LEFT = ("F3 C4 A4 C4", "C4 E4 F3 C4", "G3 D4 Bb4 D4", "roll C4 E4 G4 C5 E5",
        "F3 C4 A4 C4", "C4 E4 F3 C4", "G3 D4 C4 Bb4", "roll F3 C4 F4 A4 C5",
        "Bb3 D4 F4 D4", "Bb3 F4 D4 A4", "A3 C4 Bb3 D4", "roll C4 E4 G4 Bb4 C5",
        "F3 C4 A4 C4", "C4 E4 F3 C4", "G3 D4 C4 Bb4", "roll F3 C4 F4 A4 C5 F5 A5")
# the air under each bar: the notes of the pad
AIR = ("F3 C4 A4", "F3 C4 G4", "G3 D4 Bb4", "C4 E4 G4", "F3 C4 A4", "F3 C4 A4", "G3 Bb3 E4", "F3 C4 A4",
       "Bb3 F4 D5", "D4 F4 A4", "F3 C4 A4", "C4 G4 Bb4", "F3 C4 A4", "F3 C4 G4", "G3 Bb3 E4", "F3 C4 A4")
STEPS = {"C": 0, "D": 2, "E": 4, "F": 5, "G": 7, "A": 9, "B": 11}


def hz(name):
    """'Bb5' -> 932.33"""
    semis = STEPS[name[0]] + name.count("#") - name.count("b") + 12 * (int(name[-1]) - 4) - 9
    return 440.0 * 2 ** (semis / 12)


def when(beat):
    """beats from the first note -> seconds. Steady, until the spring runs down"""
    over = max(beat - SLOW_FROM, 0.0)
    return T0 + BEAT * (beat + SLOW * over * over)


def melody():
    """every note of the tune: (seconds, beats long, name, which line)"""
    out, beat = [], 0.0
    for line, tune in enumerate(LINES):
        for tok in tune.replace("|", " ").split():
            name, n = tok.split(":")
            out.append((when(beat), float(n), name, line))
            beat += float(n)
    return out, beat


MELODY, BEATS = melody()
# the night, in beats of the tune: the picture keeps these appointments
T_GLOW = when(8)                                             # "frosty wind": the first green on the horizon
T_WAVE = [when(b) for b in (12, 16, 20, 24, 28, 32)]         # each curtain rises on a note: "moan", "earth", "iron", "water", "stone", "snow"
T_PEAK = when(36)                                            # the top of the tune, "snow on snow": the whole sky
T_RISE = [when(b) for b in (40, 41, 42, 43)]                 # four notes coming down, and the little one comes up a step on each
T_KID = when(44)                                             # the long note: there are two of them now
T_ARM = when(48)                                             # the last line begins: an arm round the little one
T_OUT = [when(60) + 0.7, when(60), when(59.5), when(58), when(57), when(56)]   # each curtain goes out on a note, the first one last
T_LAST = MELODY[-1][0]                                       # the very last note


def swell(t):
    """how much of the northern lights there is, 0..1: the pad breathes with this"""
    t = np.asarray(t, float)
    s = lambda a, b: np.clip((t - a) / (b - a), 0, 1) ** 2 * (3 - 2 * np.clip((t - a) / (b - a), 0, 1))
    up = 0.10 * s(T_GLOW, T_GLOW + 2) + sum(0.11 * s(a, a + 2.2) for a in T_WAVE) + 0.24 * s(T_PEAK - 0.2, T_PEAK + 1.5)
    return up * (1 - s(T_OUT[-1], T_OUT[0] + 2.0))


# ---------------------------------------------------------------- the instrument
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


def score():
    """everything the comb plays: (seconds, name, how hard)"""
    notes = [(t, name, 1.0 if t < T_OUT[-1] else 0.9) for t, n, name, line in MELODY]
    for bar, left in enumerate(LEFT):
        b0, names = 4 * bar, left.split()
        if names[0] == "roll":
            notes.append((when(b0), names[1], 0.50))
            for k, name in enumerate(names[2:]):
                notes.append((when(b0 + 1 + 0.5 * k) if bar < 15 else when(b0) + 0.20 * (k + 1), name, 0.26))
        else:
            for k, name in enumerate(names):
                notes.append((when(b0 + k), name, (0.50, 0.24, 0.36, 0.24)[k]))
    for k, name in enumerate(("C6", "E6", "G6", "C7", "E7")):                 # the little one is here: a quick run up the comb
        notes.append((T_KID + 0.10 + 0.07 * k, name, 0.17 - 0.015 * k))
    return sorted(notes)


def music_box(rng, n):
    out = np.zeros((2, n))
    cache = {}
    for t, name, vel in score():
        f = hz(name)
        if name not in cache:
            cache[name] = tine(f, rng)
        y = cache[name] * vel * (0.92 + 0.16 * rng.random()) * min(1.0, (700.0 / f) ** 0.5)
        i = int((t + rng.normal(0, 0.003)) * SR)             # a pin is never exactly where it should be
        pan = 0.5 + 0.22 * math.log2(f / 700.0) / 1.5        # low tines to the left of the comb, high to the right
        seg = slice(i, min(i + len(y), n))
        out[0, seg] += y[:seg.stop - i] * math.cos(pan * math.pi / 2)
        out[1, seg] += y[:seg.stop - i] * math.sin(pan * math.pi / 2)
    return out


def room_tone(x, rng):
    """the wooden box and the cold air around it: a short bright bloom, different in each ear"""
    n = int(1.6 * SR)
    t = np.arange(n) / SR
    out = np.zeros_like(x)
    for ch in range(2):
        ir = shape(rng.normal(size=n), 250, 5200) * np.exp(-t / 0.40) * (t > 0.012)
        ir /= np.sqrt((ir ** 2).sum())
        m = x.shape[1] + n
        out[ch] = np.fft.irfft(np.fft.rfft(x[ch], m) * np.fft.rfft(ir, m), m)[:x.shape[1]]
    return out


def wind(rng, n):
    """the wind over the snow: soft noise that comes and goes in gusts. Made exactly one loop long, round like a ring,
    so its end is its beginning"""
    t = np.arange(n) / SR
    out = np.zeros((2, n))
    for ch in range(2):
        low, high = shape(rng.normal(size=n), 140, 520), shape(rng.normal(size=n), 500, 1500)
        gust = sum(a * np.sin(2 * math.pi * k * t / LOOP + rng.uniform(0, 6.3)) for k, a in ((1, 0.30), (2, 0.24), (3, 0.20), (5, 0.14), (8, 0.08)))
        gust = np.clip(0.55 + gust, 0.08, None)
        out[ch] = low / np.abs(low).max() * gust * 0.030 + high / np.abs(high).max() * gust ** 2 * 0.008
    return out


def pad(rng, n):
    """the air the lights hum in: for each bar a few soft tones, each two sines that drift against each other, and
    breath at the same pitches; all of it as loud as the sky is bright"""
    t = np.arange(n) / SR
    out = np.zeros((2, n))
    breath = rng.normal(size=n)
    B = np.fft.rfft(breath)
    fr = np.fft.rfftfreq(n, 1 / SR)
    for bar, names in enumerate(AIR):
        a, b = when(4 * bar), when(4 * bar + 4)
        env = np.clip((t - a + 0.55) / 1.1, 0, 1) * np.clip((b + 0.55 - t) / 1.1, 0, 1)      # bars melt into each other
        if bar == 15:
            env = np.clip((t - a + 0.55) / 1.1, 0, 1)
        env = env * env * (3 - 2 * env)
        for k, name in enumerate(names.split()):
            f = hz(name)
            for ch in range(2):
                d = 1 + 0.0016 * (1 if ch else -1)
                tone = np.sin(2 * math.pi * f * d * t + k) + 0.5 * np.sin(2 * math.pi * f * 2.003 * t + 2 * k + ch) + 0.18 * np.sin(2 * math.pi * f * 3 * d * t)
                out[ch] += tone * env * (0.55, 0.42, 0.34)[k] * (1 + 0.15 * np.sin(2 * math.pi * (0.13 + 0.03 * k) * t + bar))
            air = np.fft.irfft(B * np.exp(-((fr - 2 * f) / (0.02 * 2 * f + 6)) ** 2), n)       # a narrow band of noise: breath with a pitch
            out += air / np.abs(air).max() * env * 0.45
    return out * swell(t)


def render():
    rng = np.random.default_rng(1906)
    n, m = int(SR * LOOP), int(SR * (LOOP + 6))
    box = music_box(rng, m)
    box = np.stack([shape(c, 150, 9000) for c in box])
    mix = box * 0.80 + room_tone(box, rng) * 0.38
    mix = mix / np.abs(mix).max() * 0.66
    mix[:, :m - n] += mix[:, n:]                             # what still rings at the end rings on into the beginning
    mix = mix[:, :n]
    p = pad(rng, n)
    mix += p / np.abs(p).max() * 0.085 + wind(rng, n)
    return mix / np.abs(mix).max() * 0.70                    # peaks at -3 dB


if __name__ == "__main__":
    x = render()
    peak, rms = np.abs(x).max(), math.sqrt((x ** 2).mean())
    path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "music.wav")
    with wave.open(path, "wb") as f:
        f.setnchannels(2), f.setsampwidth(2), f.setframerate(SR)
        f.writeframes((x.T * 32767).astype("<i2").tobytes())
    print(f"music.wav {len(x[0]) / SR:.1f} s · peak {20 * math.log10(peak):.1f} dB · rms {20 * math.log10(rms):.1f} dB · "
          f"clipped {int((np.abs(x) >= 1).sum())} · glow {T_GLOW:.2f} s · peak of the tune {T_PEAK:.2f} s · two of them {T_KID:.2f} s · last note {T_LAST:.2f} s")
