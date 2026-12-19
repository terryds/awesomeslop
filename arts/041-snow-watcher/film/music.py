# music.py: the sound. Erik Satie's "Gymnopédie No. 1" (1888, public domain), twelve bars of it, slow and
# soft on a music box with felt on its comb, the left hand swaying very quietly underneath; around it a
# faint wind, the tick of snow on the glass, a match, a paw. No samples, no API: numpy and the wave module.
# The picture reads its clock from this file, so the candle catches on the first note of the tune.
import math, os, wave
import numpy as np

SR, LOOP = 44100, 30.0
BEAT = LOOP / 36                           # twelve bars of three: 72 beats a minute, "lent et douloureux"
T0 = 1.0 - BEAT                            # the first downbeat, so that the tune itself enters at 1.0 s

# the right hand: bars 5 to 8 of the piece, then bars 13 to 20 (the four bars in between only hold a note).
# "note:beats", r is a rest, bars only for the eye
MELODY_SRC = ("r:1 F#5:1 A5:1 | G5:1 F#5:1 C#5:1 | B4:1 C#5:1 D5:1 | A4:3 | "
              "r:1 F#5:1 A5:1 | G5:1 F#5:1 C#5:1 | B4:1 C#5:1 D5:1 | A4:3 | C#5:3 | F#5:3 | E4:6")
# the left hand, a bar each: a low note on one, the chord on two, left to ring
SWAY = ("G2 B3 D4 F#4", "D2 A3 C#4 F#4", "G2 B3 D4 F#4", "D2 A3 C#4 F#4",
        "G2 B3 D4 F#4", "D2 A3 C#4 F#4", "G2 B3 D4 F#4", "D2 A3 C#4 F#4",
        "F#2 A3 C#4 F#4", "B1 B3 D4 F#4", "E2 G3 B3", "E2 B3 D4 G4")
STEPS = {"C": 0, "D": 2, "E": 4, "F": 5, "G": 7, "A": 9, "B": 11}


def hz(name):
    """'F#5' -> 739.99"""
    semis = STEPS[name[0]] + name.count("#") + 12 * (int(name[-1]) - 4) - 9
    return 440.0 * 2 ** (semis / 12)


def when(beat):
    """beats from the first downbeat -> seconds"""
    return T0 + BEAT * beat


def melody():
    """every note of the tune: (seconds, beats long, name)"""
    out, beat = [], 0.0
    for tok in MELODY_SRC.replace("|", " ").split():
        name, n = tok.split(":")
        if name != "r":
            out.append((when(beat), float(n), name))
        beat += float(n)
    return out


MELODY = melody()
T_CATCH = MELODY[0][0]                     # the first note: the candle catches
T_TAP = MELODY[9][0]                       # the tune comes in a second time: the paw on the glass
T_GUST = when(3 * 7)                       # the long A that ends it: the gust
T_BACK = when(3 * 8)                       # the C sharp: the wind slackens and swirls back
T_OUT = when(3 * 11)                       # the last bar, the E still ringing: the candle is going out
WIND = ((2.9, 0.75, 0.8), (T_GUST + 1.1, 1.0, 1.25))      # the two gusts: (middle, how hard, how long)


# ---------------------------------------------------------------- the instrument
def tine(f, rng):
    """one tine of the comb, plucked through felt: a pure tone that rings for seconds, a shimmer because
    two tines never quite agree, and only a little of the bright partials a bare music box has"""
    ring = min(1.9 * (440.0 / f) ** 0.42, 4.2)               # low tines ring longer
    t = np.arange(int(SR * min(ring * 4.5, 7.5))) / SR
    w = 2 * math.pi * f * t
    y = np.sin(w) * np.exp(-t / ring)
    y += 0.20 * np.sin(w * 1.0018 + 1.0) * np.exp(-t / ring)
    y += 0.24 * np.sin(2 * w + 0.4) * np.exp(-t / (ring * 0.32))
    y += 0.07 * np.sin(3.01 * w) * np.exp(-t / (ring * 0.16))
    if 5.4 * f < 0.45 * SR:
        y += 0.07 * np.sin(5.4 * w) * np.exp(-t / 0.035)                     # the bar's own overtone, gone at once
    y *= 1 - np.exp(-t / 0.005)                                              # the felt: no click, a soft start
    n = int(0.004 * SR)
    y[:n] += 0.012 * rng.normal(size=n) * np.exp(-np.arange(n) / (0.0012 * SR))
    return y


def shape(x, lo, hi):
    """keep only the frequencies between lo and hi (soft edges). It works in a circle, so noise shaped
    over one whole loop has no seam"""
    X = np.fft.rfft(x)
    f = np.fft.rfftfreq(len(x), 1 / SR)
    return np.fft.irfft(X / (1 + (lo / np.maximum(f, 1e-3)) ** 4) / (1 + (f / hi) ** 4), len(x))


def score():
    """everything the comb plays: (seconds, name, how hard)"""
    notes = []
    for i, (t, n, name) in enumerate(MELODY):
        notes.append((t, name, 1.0 if n < 3 else 0.92))
    for bar, chord in enumerate(SWAY):
        low, rest = chord.split()[0], chord.split()[1:]
        notes.append((when(3 * bar), low, 0.30))
        for k, name in enumerate(rest):                      # the chord, very lightly rolled
            notes.append((when(3 * bar + 1) + 0.012 * k, name, 0.13))
    return sorted(notes)


def music_box(rng, n):
    out = np.zeros((2, n))
    cache = {}
    for t, name, vel in score():
        f = hz(name)
        if name not in cache:
            cache[name] = tine(f, rng)
        y = cache[name] * vel * (0.94 + 0.12 * rng.random()) * min(1.0, (600.0 / f) ** 0.5)
        i = int((t + rng.normal(0, 0.003)) * SR)             # a pin is never exactly where it should be
        pan = float(np.clip(0.5 + 0.16 * math.log2(f / 440.0), 0.2, 0.8))    # low tines to the left of the comb
        seg = slice(i, min(i + len(y), n))
        out[0, seg] += y[:seg.stop - i] * math.cos(pan * math.pi / 2)
        out[1, seg] += y[:seg.stop - i] * math.sin(pan * math.pi / 2)
    return out


def room_tone(x, rng):
    """the dark room around the box: a soft bloom, different in each ear"""
    n = int(2.4 * SR)
    t = np.arange(n) / SR
    out = np.zeros_like(x)
    for ch in range(2):
        ir = shape(rng.normal(size=n), 200, 3600) * np.exp(-t / 0.55) * (t > 0.015)
        ir /= np.sqrt((ir ** 2).sum())
        m = x.shape[1] + n
        out[ch] = np.fft.irfft(np.fft.rfft(x[ch], m) * np.fft.rfft(ir, m), m)[:x.shape[1]]
    return out


# ---------------------------------------------------------------- the night outside
def wind_level(t):
    """how hard it blows, 0 to 1: a breath all the time, and the two gusts"""
    lvl = 0.16 + 0.0 * t
    for mid, hard, long in WIND:
        d = (t - mid + LOOP / 2) % LOOP - LOOP / 2
        lvl = lvl + hard * np.exp(-(d / long) ** 2)
    return lvl


def weather(rng, n):
    """wind behind glass: a low breath and a thin whistle that rises with it; and snow ticking on the pane"""
    t = np.arange(n) / SR
    lvl = wind_level(t)
    out = np.zeros((2, n))
    for ch in range(2):
        low = shape(rng.normal(size=n), 90, 380 + 0 * ch)
        mid = shape(rng.normal(size=n), 500, 1100)
        slow = sum(np.sin(2 * math.pi * k * t / LOOP + rng.uniform(0, 6.28)) / k for k in (2, 3, 5, 7, 11)) / 2.3
        out[ch] = (low / np.abs(low).max() * 0.050 * lvl + mid / np.abs(mid).max() * 0.016 * lvl ** 2) * (1 + 0.35 * slow)
    at = np.cumsum(rng.exponential(1 / 26.0, int(LOOP * 40)))
    for p in at[at < LOOP]:
        loud = 0.0035 * (0.35 + float(wind_level(p))) / (rng.random() ** 1.2 + 0.25)
        m = int(SR * 0.012)
        k = np.arange(m) / SR
        tick = np.sin(2 * math.pi * rng.uniform(2600, 6500) * k) * np.exp(-k / rng.uniform(0.0006, 0.0022))
        i, pan = int(p * SR), rng.uniform(0.15, 0.85)
        idx = (i + np.arange(m)) % n
        out[0, idx] += tick * loud * (1 - pan)
        out[1, idx] += tick * loud * pan
    return out


def small_things(rng, n):
    """a match and the flame taking at the first note, one paw on the glass, the puff of the candle going out"""
    t = np.arange(n) / SR
    hiss = shape(rng.normal(size=n), 2200, 7500)
    hiss /= np.abs(hiss).max()
    low = shape(rng.normal(size=n), 120, 600)
    low /= np.abs(low).max()
    a = t - (T_CATCH - 0.13)
    x = hiss * 0.030 * np.clip(a / 0.11, 0, 1) ** 2 * np.exp(-np.clip(a - 0.11, 0, None) / 0.05) * (a > 0)       # the match
    a = t - T_CATCH
    x += low * 0.050 * (1 - np.exp(-np.clip(a, 0, None) / 0.02)) * np.exp(-np.clip(a, 0, None) / 0.14) * (a > 0)  # the flame takes
    a = np.clip(t - T_TAP, 0, None)                                                                              # the paw: a soft pad on a pane
    x += (0.050 * np.sin(2 * math.pi * 170 * a) * np.exp(-a / 0.030) + 0.022 * np.sin(2 * math.pi * 410 * a + 1) * np.exp(-a / 0.016)) * (t >= T_TAP)
    a = t - (T_OUT + 0.45)
    x += hiss * 0.008 * np.exp(-(a / 0.10) ** 2) + low * 0.016 * np.exp(-((a - 0.03) / 0.09) ** 2)                # out
    return np.stack([x * 0.9, x])


def render():
    rng = np.random.default_rng(1888)
    n, m = int(SR * LOOP), int(SR * (LOOP + 9))
    box = music_box(rng, m)
    box = np.stack([shape(c, 60, 5200) for c in box])
    mix = box * 0.80 + room_tone(box, rng) * 0.42
    mix[:, :m - n] += mix[:, n:]                             # what still rings at the end rings on into the beginning
    mix = mix[:, :n]
    mix = mix / np.abs(mix).max() * 0.66                     # the comb sets the level
    mix += weather(rng, n) + small_things(rng, n)
    return mix / np.abs(mix).max() * 0.70                    # peaks at -3 dB


if __name__ == "__main__":
    x = render()
    peak, rms = np.abs(x).max(), math.sqrt((x ** 2).mean())
    path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "music.wav")
    with wave.open(path, "wb") as f:
        f.setnchannels(2), f.setsampwidth(2), f.setframerate(SR)
        f.writeframes((x.T * 32767).astype("<i2").tobytes())
    print(f"music.wav {len(x[0]) / SR:.1f} s · peak {20 * math.log10(peak):.1f} dB · rms {20 * math.log10(rms):.1f} dB · "
          f"clipped {int((np.abs(x) >= 1).sum())} · seam step {np.abs(x[:, 0] - x[:, -1]).max():.4f} · "
          f"candle {T_CATCH:.2f} s · paw {T_TAP:.2f} s · gust {T_GUST:.2f} s · out {T_OUT:.2f} s")
