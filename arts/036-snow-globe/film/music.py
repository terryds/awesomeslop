# music.py: the music box in the base of the globe. "Shchedryk" (Mykola Leontovych, 1916, public domain), the tune
# the English-speaking world calls "Carol of the Bells": four notes that go round and round. Synthesized here:
# every note is one steel tine of the comb, plucked. No samples, no API: numpy and the wave module.
# The picture reads its clock from this file: the shake, the clicks of the key, and one window for every note.
import math, os, wave
import numpy as np

SR, LOOP = 44100, 19.0
PRE = 0.15                                 # the hand comes this long before the loop ends, so frame 0 is mid-shake
T_SHAKE = LOOP - PRE
BEAT, T0 = 0.32, 1.70                      # seconds a beat (three to a bar), and when the first note falls
SLOW_FROM, SLOW = 36, 0.040                # the spring runs down: from this beat on every beat is longer than the last
CLICKS = [0.42 + 0.135 * k for k in range(8)]      # the ratchet of the winding key, an eighth of a turn each

# the tune, in G minor: "note:beats", bars only for the eye
RING = "Bb5:1 A5:.5 Bb5:.5 G5:1"                                             # the four notes
BELLS = ("G6:1 G6:.5 G6:.5 F6:.5 Eb6:.5 | D6:1 D6:.5 D6:.5 C6:.5 Bb5:.5 | "
         "C6:1 C6:.5 C6:.5 D6:.5 C6:.5 | G5:1 G5:.5 G5:.5 G5:.5 G5:.5")      # the high answer
PARTS = (("alone", " | ".join([RING] * 4)), ("together", " | ".join([RING] * 4)), ("bells", BELLS),
         ("running down", " | ".join([RING] * 3)), ("last note", "G5:3"))
UNDER = "G4 F4 Eb4 D4"                     # the second voice, when it comes in: one long low tine a bar, going down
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
    """every note of the tune: (seconds, beats long, name, which part)"""
    out, beat = [], 0.0
    for part, tune in PARTS:
        for tok in tune.replace("|", " ").split():
            name, n = tok.split(":")
            out.append((when(beat), float(n), name, part))
            beat += float(n)
    return out, beat


MELODY, BEATS = melody()
T_BELLS = [n[0] for n in MELODY if n[3] == "bells"][0]          # the high answer begins: everything is lit
T_DOWN = [n[0] for n in MELODY if n[3] == "running down"][0]    # the spring starts to give out
T_LAST = MELODY[-1][0]                                          # the very last note


def spring(t):
    """how wound the spring is, 0..1: each click of the key winds it an eighth, every beat played lets a little go"""
    wound = sum(min(max((t - c) / 0.05, 0.0), 1.0) for c in CLICKS) / len(CLICKS)
    b = np.interp(t, [when(k * 0.25) for k in range(int(BEATS * 4) + 1)], np.arange(int(BEATS * 4) + 1) * 0.25)
    return wound * (1 - 0.97 * b / BEATS)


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
    hard = {"alone": 1.0, "together": 0.84, "bells": 1.30, "running down": 0.85, "last note": 0.8}
    notes = [(t, name, hard[part]) for t, n, name, part in MELODY]
    for bar, name in enumerate(UNDER.split()):               # bars 5-8: the low voice, and a third above the four notes
        notes.append((when(12 + 3 * bar), name, 0.40))
        if bar >= 2:
            notes += [(when(12 + 3 * bar + b), up, 0.34) for b, up in ((0, "D6"), (1, "C6"), (1.5, "D6"), (2, "Bb5"))]
    for bar, low in enumerate(("G3 D4", "G3 Bb4", "G3 C4", "G3 D4")):        # bars 9-12: the four notes go on underneath
        b0 = 24 + 3 * bar
        notes += [(when(b0 + b), name, 0.36) for b, name in ((0, "Bb5"), (1, "A5"), (1.5, "Bb5"), (2, "G5"))][bar == 3:]
        a, b = low.split()
        notes += [(when(b0), a, 0.55), (when(b0 + 1), b, 0.28), (when(b0 + 2), "G4", 0.24)]
    for k, name in enumerate(("G6", "Bb6", "D7", "G7")):     # a quick run up the comb as the star lights
        notes.append((T_BELLS - 0.20 + 0.045 * k, name, 0.17 - 0.02 * k))
    notes.append((when(36), "G4", 0.40))                     # one low tine as it starts to slow
    for k, name in enumerate(("G3", "D4", "G4", "Bb4", "D5")):               # and the last chord, rolled
        notes.append((T_LAST + 0.11 * k, name, 0.42 - 0.04 * k))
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
    """the wooden base and the room around it: a short bright bloom, different in each ear"""
    n = int(1.6 * SR)
    t = np.arange(n) / SR
    out = np.zeros_like(x)
    for ch in range(2):
        ir = shape(rng.normal(size=n), 250, 5200) * np.exp(-t / 0.30) * (t > 0.012)
        ir /= np.sqrt((ir ** 2).sum())
        m = x.shape[1] + n
        out[ch] = np.fft.irfft(np.fft.rfft(x[ch], m) * np.fft.rfft(ir, m), m)[:x.shape[1]]
    return out


def slosh(rng, n):
    """the shake: a soft thump of the base on the sill, water going round in glass (a breath of noise whose pitch
    rises and falls back, lapping as it goes), and a few grains of glitter ticking on the inside of the ball"""
    t = np.arange(n) / SR - T_SHAKE
    out = np.zeros((2, n))
    env = np.clip(t / 0.07, 0, 1) * np.exp(-np.maximum(t - 0.07, 0) / 0.42) * (t > 0)
    lap = 0.62 + 0.38 * np.cos(2 * math.pi * 5.4 * np.maximum(t, 0) * np.exp(-np.maximum(t, 0) / 2.5))
    for ch in range(2):
        noise = rng.normal(size=n)
        low, mid, high = shape(noise, 350, 900), shape(noise, 900, 2400), shape(noise, 2600, 7000)
        k = np.clip(t / 0.16, 0, 1) * np.exp(-np.maximum(t - 0.16, 0) / 0.30)      # 0 -> 1 -> 0: how high the breath is
        y = low / np.abs(low).max() * (1 - 0.7 * k) + mid / np.abs(mid).max() * (0.35 + 0.65 * k) + high / np.abs(high).max() * 0.30 * k
        out[ch] = y * env * lap * 0.125
    thump = np.sin(2 * math.pi * (95 * np.maximum(t, 0) - 110 * np.maximum(t, 0) ** 2)) * np.exp(-np.maximum(t, 0) / 0.05) * (t > 0) * (t < 0.3)
    out += thump * 0.11
    for p in T_SHAKE + 0.03 + np.sort(rng.random(26)) ** 1.6 * 1.3:             # glitter on glass
        m = int(0.05 * SR)
        k = np.arange(m) / SR
        f = rng.uniform(3200, 7400)
        ping = (np.sin(2 * math.pi * f * k) + 0.4 * np.sin(2 * math.pi * f * 2.76 * k)) * np.exp(-k / rng.uniform(0.004, 0.014))
        i, pan, loud = int(p * SR), rng.uniform(0.25, 0.75), 0.016 * rng.uniform(0.3, 1.0) * math.exp(-(p - T_SHAKE) / 0.8)
        out[0, i:i + m] += ping * loud * (1 - pan)
        out[1, i:i + m] += ping * loud * pan
    return out


def ratchet(rng, n):
    """the winding key: each click a pawl dropping on a brass tooth, a dry tick with a small ring to it,
    every one a little higher as the spring tightens"""
    out = np.zeros((2, n))
    m = int(0.06 * SR)
    k = np.arange(m) / SR
    for j, c in enumerate(CLICKS):
        f = 2100 * (1 + 0.035 * j) * rng.uniform(0.98, 1.02)
        tick = rng.normal(size=m) * np.exp(-k / 0.0016) * 0.9
        tick += (np.sin(2 * math.pi * f * k) + 0.5 * np.sin(2 * math.pi * f * 1.83 * k + 1)) * np.exp(-k / 0.009)
        tick += 0.5 * np.sin(2 * math.pi * 410 * k) * np.exp(-k / 0.012)          # the wood of the base answers
        i = int(c * SR)
        loud = 0.105 * (0.8 + 0.05 * j)
        out[0, i:i + m] += tick * loud * 0.45
        out[1, i:i + m] += tick * loud * 0.55                                    # the key is on the right
    return out


def air(rng, n):
    """a quiet room at night: a very low, very faint breath. Made in a circle, so it has no seam"""
    out = np.zeros((2, n))
    for ch in range(2):
        y = shape(rng.normal(size=n), 70, 420)
        out[ch] = y / np.abs(y).max() * 0.0075
    return out


def render():
    rng = np.random.default_rng(1916)
    n, m = int(SR * LOOP), int(SR * (LOOP + 6))
    box = music_box(rng, m)
    box = np.stack([shape(c, 150, 9000) for c in box])
    mix = box * 0.80 + room_tone(box, rng) * 0.34
    mix = mix / np.abs(mix).max() * 0.70                     # the comb sets the level: peaks at -3 dB
    mix += slosh(rng, m) + ratchet(rng, m)
    mix[:, :m - n] += mix[:, n:]                             # what still rings (or sloshes) at the end goes on into the beginning
    mix = mix[:, :n] + air(rng, n)
    return np.tanh(mix * 1.05) / 1.05 if np.abs(mix).max() > 0.95 else mix


if __name__ == "__main__":
    x = render()
    peak, rms = np.abs(x).max(), math.sqrt((x ** 2).mean())
    path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "music.wav")
    with wave.open(path, "wb") as f:
        f.setnchannels(2), f.setsampwidth(2), f.setframerate(SR)
        f.writeframes((x.T * 32767).astype("<i2").tobytes())
    seam = np.abs(x[:, 0] - x[:, -1]).max()
    print(f"music.wav {len(x[0]) / SR:.1f} s · peak {20 * math.log10(peak):.1f} dB · rms {20 * math.log10(rms):.1f} dB · "
          f"clipped {int((np.abs(x) >= 1).sum())} · seam step {seam:.4f} · first note {T0:.2f} s · bells {T_BELLS:.2f} s · "
          f"running down {T_DOWN:.2f} s · last note {T_LAST:.2f} s · shake {T_SHAKE:.2f} s")
