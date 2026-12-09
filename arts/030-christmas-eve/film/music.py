# music.py: the music box. "We Wish You a Merry Christmas" (traditional, public domain), synthesized here:
# every note is one steel tine of the comb, plucked. No samples, no API: numpy and the wave module.
# The picture reads MELODY from this file, so the bulbs light on the very notes you hear.
import math, os, wave
import numpy as np

SR, LOOP = 44100, 30.0
BEAT, T0 = 0.44, 0.90                      # seconds a beat (three to a bar), and when the first note falls
SLOW_FROM, SLOW = 49, 0.035                # the box runs down: from this beat on every beat is longer than the last

# the tune, in G: "note:beats", bars only for the eye
VERSE = ("D5:1 | G5:1 G5:.5 A5:.5 G5:.5 F#5:.5 | E5:1 C5:1 E5:1 | A5:1 A5:.5 B5:.5 A5:.5 G5:.5 | F#5:1 D5:1 F#5:1 | "
         "B5:1 B5:.5 C6:.5 B5:.5 A5:.5 | G5:1 E5:1 D5:.5 D5:.5 | E5:1 A5:1 F#5:1 | G5:2")
CHORUS = ("D5:1 | G5:1 G5:1 G5:1 | F#5:2 F#5:1 | G5:1 F#5:1 E5:1 | D5:2 A5:1 | "
          "B5:1 A5:1 G5:1 | D6:1 D5:1 D5:.5 D5:.5 | E5:1 A5:1 F#5:1 | G5:2")
CODA = "F#5:1 | B5:1 B5:.5 C6:.5 B5:.5 A5:.5 | G5:1 E5:1 D5:.5 D5:.5 | E5:1 A5:1 F#5:1 | G5:3"
# what the left hand of the comb plays under each bar: a low tine on the downbeat, two soft ones after it
CHORDS = ("G3 D4 B4", "C4 E4 G4", "A3 C#4 G4", "D4 F#4 A4", "B3 D#4 A4", "E4 G4 B4", "C4 D4 A4", "G3 D4 B4",      # verse
          "G3 D4 B4", "D4 F#4 A4", "E4 G4 B4", "D4 F#4 C5", "G3 D4 B4", "D4 F#4 A4", "C4 D4 A4", "G3 D4 B4",      # chorus
          "B3 D#4 A4", "E4 G4 B4", "C4 D4 A4", "G3 D4 B4")                                                       # the end
STEPS = {"C": 0, "D": 2, "E": 4, "F": 5, "G": 7, "A": 9, "B": 11}


def hz(name):
    """'F#5' -> 739.99"""
    semis = STEPS[name[0]] + name.count("#") + 12 * (int(name[-1]) - 4) - 9
    return 440.0 * 2 ** (semis / 12)


def when(beat):
    """beats from the first note -> seconds. Steady, until the spring runs down"""
    over = max(beat - SLOW_FROM, 0.0)
    return T0 + BEAT * (beat + SLOW * over * over)


def melody():
    """every note of the tune: (seconds, beats long, name, which part)"""
    out, beat = [], 0.0
    for part, tune in (("verse", VERSE), ("chorus", CHORUS), ("coda", CODA)):
        for tok in tune.replace("|", " ").split():
            name, n = tok.split(":")
            out.append((when(beat), float(n), name, part))
            beat += float(n)
    return out, beat


MELODY, BEATS = melody()
T_STAR = [n[0] for n in MELODY if n[3] == "verse"][-1]      # the last note of the verse: the star
T_CODA = [n[0] for n in MELODY if n[3] == "coda"][0]        # the first note of the end
T_LAST = MELODY[-1][0]                                      # the very last note


def fire_level(t):
    """how loud the fire is: nothing in the dark, a roar when the star lights, then steady, then dying with the lights"""
    up = np.clip((t - T_STAR - 0.25) / 0.9, 0, 1)
    roar = 1 + 0.9 * np.exp(-np.maximum(t - T_STAR - 1.1, 0) / 0.9)
    return up * up * (3 - 2 * up) * roar * np.clip((T_LAST + 0.6 - t) / (T_LAST + 0.6 - T_CODA), 0, 1) ** 1.5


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
    notes = [(t, name, 1.0 if part != "coda" else 0.9) for t, n, name, part in MELODY]
    for bar, chord in enumerate(CHORDS):
        b0 = 1 + 3 * bar + (bar >= 8) + (bar >= 16)          # each part starts with one beat of pickup
        low, mid, top = chord.split()
        last = bar == len(CHORDS) - 1
        notes.append((when(b0), low, 0.55))
        if bar in (7, 15) or last:                           # under the long notes: roll up the chord
            for k, name in enumerate((mid, "G4", top, "D5") if not last else (mid, "G4", top, "D5", "G5", "B5")):
                notes.append((when(b0 + 0.5 + 0.5 * k) if not last else when(b0) + 0.16 * (k + 1), name, 0.30))
        elif bar == 6 or bar == 14 or bar == 18:             # two chords in this bar
            notes += [(when(b0 + 1), mid, 0.42), (when(b0 + 2), top, 0.26)]
        else:
            notes += [(when(b0 + 1), mid, 0.26), (when(b0 + 2), top, 0.26)]
    for k, name in enumerate(("B5", "D6", "G6", "B6", "D7", "G7")):          # the star: a quick run up the comb
        notes.append((T_STAR + 0.05 + 0.055 * k, name, 0.20 - 0.015 * k))
    return sorted(notes)


def music_box(rng, n):
    out = np.zeros((2, n))
    cache = {}
    for t, name, vel in score():
        f = hz(name)
        if name not in cache:
            cache[name] = tine(f, rng)
        y = cache[name] * vel * (0.92 + 0.16 * rng.random()) * min(1.0, (700.0 / f) ** 0.5)
        i = int((t + rng.normal(0, 0.004)) * SR)             # a pin is never exactly where it should be
        pan = 0.5 + 0.22 * math.log2(f / 700.0) / 1.5        # low tines to the left of the comb, high to the right
        seg = slice(i, min(i + len(y), n))
        out[0, seg] += y[:seg.stop - i] * math.cos(pan * math.pi / 2)
        out[1, seg] += y[:seg.stop - i] * math.sin(pan * math.pi / 2)
    return out


def room_tone(x, rng):
    """the wooden box and the room around it: a short bright bloom, different in each ear"""
    n = int(1.6 * SR)
    t = np.arange(n) / SR
    out = np.zeros_like(x)
    for ch in range(2):
        ir = shape(rng.normal(size=n), 250, 5200) * np.exp(-t / 0.33) * (t > 0.012)
        ir /= np.sqrt((ir ** 2).sum())
        m = x.shape[1] + n
        out[ch] = np.fft.irfft(np.fft.rfft(x[ch], m) * np.fft.rfft(ir, m), m)[:x.shape[1]]
    return out


def fireside(rng, n):
    """the fire: a low breath, and dry pops of every size at random"""
    t = np.arange(n) / SR
    lvl = fire_level(t)
    out = np.zeros((2, n))
    breath = shape(np.cumsum(rng.normal(size=n)) * 0.01, 70, 420)
    breath *= 0.55 + 0.45 * np.interp(t, np.arange(160) * 0.25, rng.random(160))
    whoosh = shape(rng.normal(size=n), 300, 1500) * np.exp(-((t - T_STAR - 0.75) / 0.45) ** 2)
    hiss = shape(rng.normal(size=n), 2500, 9000)
    for ch in range(2):
        out[ch] = (breath / np.abs(breath).max() * 0.050 + hiss / np.abs(hiss).max() * 0.006) * lvl + whoosh / np.abs(whoosh).max() * 0.045
    pops = np.zeros((2, n))
    at = np.cumsum(rng.exponential(1 / 11.0, int(LOOP * 14)))
    for p in at[at < LOOP]:
        loud = float(fire_level(p)) * min(0.012 / (rng.random() ** 1.4 + 0.02), 0.16)
        if loud < 1e-4:
            continue
        m = int(SR * 0.03)
        k = np.arange(m) / SR
        tick = rng.normal(size=m) * np.exp(-k / rng.uniform(0.0006, 0.004))
        tick = np.convolve(tick, np.sin(2 * math.pi * rng.uniform(900, 4200) * k[:60]) * np.exp(-k[:60] * 2500), "same")
        i, pan = int(p * SR), rng.uniform(0.2, 0.8)
        seg = slice(i, min(i + m, n))
        pops[0, seg] += tick[:seg.stop - i] / np.abs(tick).max() * loud * (1 - pan)
        pops[1, seg] += tick[:seg.stop - i] / np.abs(tick).max() * loud * pan
    return out + pops


def render():
    rng = np.random.default_rng(1224)
    n, m = int(SR * LOOP), int(SR * (LOOP + 6))
    box = music_box(rng, m)
    box = np.stack([shape(c, 150, 9000) for c in box])
    mix = box * 0.80 + room_tone(box, rng) * 0.34
    mix = mix / np.abs(mix).max() * 0.70                     # the comb sets the level: peaks at -3 dB
    mix += fireside(rng, m)
    mix[:, :m - n] += mix[:, n:]                             # what still rings at the end rings on into the beginning
    mix = mix[:, :n]
    return np.tanh(mix * 1.05) / 1.05 if np.abs(mix).max() > 0.95 else mix


if __name__ == "__main__":
    x = render()
    peak, rms = np.abs(x).max(), math.sqrt((x ** 2).mean())
    path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "music.wav")
    with wave.open(path, "wb") as f:
        f.setnchannels(2), f.setsampwidth(2), f.setframerate(SR)
        f.writeframes((x.T * 32767).astype("<i2").tobytes())
    print(f"music.wav {len(x[0]) / SR:.1f} s · peak {20 * math.log10(peak):.1f} dB · rms {20 * math.log10(rms):.1f} dB · "
          f"clipped {int((np.abs(x) >= 1).sum())} · star {T_STAR:.2f} s · coda {T_CODA:.2f} s · last note {T_LAST:.2f} s")
