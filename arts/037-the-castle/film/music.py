# music.py: the celesta. "Coventry Carol" (England, 16th century, public domain), synthesized here: every note
# is one steel bar struck by a felt hammer over its wooden box. Under it a few low strings, the lake lapping at
# the boat, a little wind, and the owl's wings. No samples, no API: numpy and the wave module.
# The picture reads MELODY from this file, so the castle's windows light on the very notes you hear.
import math, os, wave
import numpy as np

SR, LOOP = 44100, 30.0
BEAT, T0 = 0.48, 2.40                      # seconds a beat (three to a bar), and when the first note falls: slowly, after a bar of the left hand alone
SLOW_FROM, SLOW = 36, 0.022                # the last phrase broadens: from this beat on every beat is longer than the last

# the tune, in G minor, an octave above where it is sung: a string to a phrase, "note:beats", bars only for the eye
TUNE = ("G5:1 G5:1 F#5:1 | G5:2 Bb5:1 | A5:2 G5:1 | F#5:3",
        "G5:1 A5:1 Bb5:1 | C6:1 A5:2 | G5:5",
        "D6:1 | C6:2 Bb5:1 | A5:2 Bb5:1 | A5:2 G5:1 | F#5:3",
        "G5:1 F#5:1 G5:1 | C6:1 A5:2 | B5:3")                    # and it ends in the major, as it has for four hundred years
# what stands under it, "chord:beats" (a whole bar where no beats are given)
HARMONY = "Gm Gm F D Gm F Gm Gm F:2 Bb:1 Dm:2 Gm:1 Cm D Gm Cm:1 D:2 G:3"
TRIADS = {"Gm": "G Bb D", "F": "F A C", "D": "D F# A", "Bb": "Bb D F", "Dm": "D F A", "Cm": "C Eb G", "G": "G B D", "G5": "G G D"}
INTRO = (("G3", -4, 0.36), ("D4", -3, 0.17), ("G4", -2, 0.17), ("D4", -1, 0.15))      # before the tune: one bar of the left hand, a bare fifth
OUTRO = (("G4", 2.4, 0.22), ("D5", 3.0, 0.18), ("G5", 3.6, 0.15), ("D6", 4.5, 0.11))  # after it: the same fifth, going up and away (seconds after the last note)
STEPS = {"C": 0, "D": 2, "E": 4, "F": 5, "G": 7, "A": 9, "B": 11}


def hz(name):
    """'F#5' -> 739.99, 'Bb5' -> 932.33"""
    semis = STEPS[name[0]] + name.count("#") - name[1:].count("b") + 12 * (int(name[-1]) - 4) - 9
    return 440.0 * 2 ** (semis / 12)


def when(beat):
    """beats from the first note -> seconds. Steady, until the last phrase broadens"""
    over = max(beat - SLOW_FROM, 0.0)
    return T0 + BEAT * (beat + SLOW * over * over)


def melody():
    """every note of the tune: (seconds, beats long, name, which phrase)"""
    out, beat = [], 0.0
    for phrase, tune in enumerate(TUNE):
        for tok in tune.replace("|", " ").split():
            name, n = tok.split(":")
            out.append((when(beat), float(n), name, phrase))
            beat += float(n)
    return out, beat


def harmony():
    """the chords: (beat it starts on, beats long, name)"""
    out, beat = [], 0.0
    for tok in HARMONY.split():
        name, n = (tok.split(":") + ["3"])[:2]
        out.append((beat, float(n), name))
        beat += float(n)
    return out


MELODY, BEATS = melody()
T_OWL = when(18)                                            # the long note in the middle of the tune: the owl comes over us
T_KEEP = [n[0] for n in MELODY if n[3] == 3][0]             # the first note of the last phrase: the top of the keep begins to light
T_LAST = MELODY[-1][0]                                      # the last note: every window
T_SOFT = T_LAST + 3.5                                       # the whole castle is held so long, and from here the lights go down again
FLAP_HZ, FLAPS = 2.5, 8                                     # the owl beats its wings so fast, so many times, then glides


def wing(t):
    """the owl's wings at second t: 1 up, -1 down, 0 held out flat; and whether it is still beating them"""
    a = t - T_OWL
    amp = float(np.clip((FLAPS / FLAP_HZ + 0.15 - a) / 0.7, 0, 1)) if a > -0.5 else 0.0
    return amp * math.cos(2 * math.pi * FLAP_HZ * a), amp > 0.05


# ---------------------------------------------------------------- the instruments
def bar(f, rng):
    """one bar of the celesta: a round tone that rings on in its resonator, the octave and the twelfth over it
    dying sooner, the clang of the steel itself, not in tune and gone at once, and the felt of the hammer"""
    ring = 1.05 * (784.0 / f) ** 0.5                         # low bars ring longer
    t = np.arange(int(SR * min(ring * 6, 6.0))) / SR
    w = 2 * math.pi * f * t
    y = np.sin(w) * np.exp(-t / ring)
    y += 0.20 * np.sin(w * 1.0017 + 0.8) * np.exp(-t / ring)                 # the box answers a hair flat: a slow shimmer
    y += 0.34 * np.sin(2 * w + 0.3) * np.exp(-t / (ring * 0.42))
    y += 0.15 * np.sin(3 * w + 1.1) * np.exp(-t / (ring * 0.24))
    y += 0.20 * np.sin(4 * w) * np.exp(-t / (ring * 0.15))                   # the bell in it
    for k, amp, tau in ((2.76, 0.16, 0.070), (5.40, 0.11, 0.030), (8.93, 0.05, 0.014)):
        if k * f < 0.45 * SR:
            y += amp * np.sin(k * w) * np.exp(-t / tau)
    y *= 1 - np.exp(-t / 0.0016)
    n = int(0.008 * SR)
    y[:n] += 0.05 * np.convolve(rng.normal(size=n), np.ones(12) / 12, "same") * np.exp(-np.arange(n) / (0.002 * SR))
    return y


def shape(x, lo, hi):
    """keep only the frequencies between lo and hi (soft edges)"""
    X = np.fft.rfft(x)
    f = np.fft.rfftfreq(len(x), 1 / SR)
    return np.fft.irfft(X / (1 + (lo / np.maximum(f, 1e-3)) ** 4) / (1 + (f / hi) ** 4), len(x))


def score():
    """everything the celesta plays: (seconds, name, how hard)"""
    notes = [(t, name, 1.0) for t, n, name, phrase in MELODY]
    notes += [(t, name[:-1] + str(int(name[-1]) + 1), 0.10) for t, n, name, phrase in MELODY]       # a breath of the octave above
    notes += [(when(b), name, vel) for name, b, vel in INTRO] + [(T_LAST + a, name, vel) for name, a, vel in OUTRO]
    chords = harmony()
    for i, (b0, n, chord) in enumerate(chords):              # the left hand: the root, low, then the chord opening upward
        root, third, fifth = TRIADS[chord].split()
        if i == len(chords) - 1:                             # under the last note: rolled up, in the major
            for k, name in enumerate(("G3", "D4", "G4", "B4", "D5", "G5", "B5", "D6")):
                notes.append((when(b0) + 0.11 * k, name, 0.44 - 0.035 * k))
            continue
        notes.append((when(b0), root + "4" if root in "CD" else root + "3", 0.46))
        for k in range(1, int(n)):
            notes.append((when(b0 + k), (fifth, third)[k % 2] + "4", 0.20))
    return sorted(notes)


def celesta(rng, n):
    out = np.zeros((2, n))
    cache = {}
    for t, name, vel in score():
        f = hz(name)
        if name not in cache:
            cache[name] = bar(f, rng)
        y = cache[name] * vel * (0.94 + 0.12 * rng.random()) * min(1.0, (800.0 / f) ** 0.6)
        i = int((t + (rng.normal(0, 0.003) if vel < 1 else 0.0)) * SR)       # the left hand is never exactly on the beat
        pan = 0.5 + 0.20 * math.log2(f / 700.0) / 1.5        # low bars to the left of the keyboard, high to the right
        seg = slice(i, min(i + len(y), n))
        out[0, seg] += y[:seg.stop - i] * math.cos(pan * math.pi / 2)
        out[1, seg] += y[:seg.stop - i] * math.sin(pan * math.pi / 2)
    return out


def hall(x, rng):
    """the cold air over the lake and the stone across it: a long soft tail, different in each ear"""
    n = int(3.0 * SR)
    t = np.arange(n) / SR
    out = np.zeros_like(x)
    for ch in range(2):
        ir = shape(rng.normal(size=n), 300, 4800) * np.exp(-t / 0.62) * (t > 0.022)
        ir /= np.sqrt((ir ** 2).sum())
        m = x.shape[1] + n
        out[ch] = np.fft.irfft(np.fft.rfft(x[ch], m) * np.fft.rfft(ir, m), m)[:x.shape[1]]
    return out


def strings(rng, n):
    """a few low strings holding each chord, far off: bowed in slowly, never quite still"""
    out = np.zeros((2, n))
    t = np.arange(n) / SR
    chords = [(when(b0), when(b0 + beats), chord) for b0, beats, chord in harmony()]
    chords[-1] = (chords[-1][0], T_SOFT + 0.3, "G")          # the last chord is held while the castle is
    chords = [(0.15, T0, "Gm")] + chords + [(T_SOFT + 0.3, LOOP - 0.2, "G5")]     # before the tune the minor; after it a bare fifth, that goes back into it
    for t0, t1, chord in chords:
        root, third, fifth = TRIADS[chord].split()
        env = np.clip((t - t0 + 0.12) / 0.45, 0, 1) * np.clip((t1 + 0.55 - t) / 0.75, 0, 1)
        env = env * env * (3 - 2 * env)
        a, b = max(int((t0 - 0.2) * SR), 0), min(int((t1 + 0.7) * SR), n)
        for name, amp in ((root + "2", 1.0), (fifth + ("2" if fifth in "AB" else "3"), 0.7), (third + "3", 0.5)):
            f = hz(name)
            for det, pan in ((-0.0025, 0.25), (0.0, 0.5), (0.0031, 0.75)):                  # three players, not one
                ph = 2 * math.pi * f * (1 + det) * t[a:b] + 0.004 * f / 5.2 * np.sin(2 * math.pi * 5.2 * t[a:b] + rng.uniform(0, 6))
                y = sum(np.sin(h * ph + rng.uniform(0, 6)) / h ** 1.6 for h in range(1, 9)) * env[a:b] * amp
                out[0, a:b] += y * (1 - pan)
                out[1, a:b] += y * pan
    return np.stack([shape(c, 60, 900) for c in out])


def noise(rng, n, lo, hi):
    """noise between lo and hi that comes round on itself after n samples, so a loop of it has no seam"""
    return shape(rng.normal(size=n), lo, hi)


def swell(rng, n, k):
    """a slow rise and fall, k waves of it at most to the loop, and it too comes round"""
    t = np.arange(n) / n
    y = sum(rng.uniform(0.3, 1.0) * np.sin(2 * math.pi * (j * t + rng.random())) for j in range(1, k + 1))
    return 0.5 + 0.5 * y / np.abs(y).max()


def lake(rng, n):
    """water against the planks: a soft wash that comes and goes, and now and then a small hollow slap"""
    out = np.zeros((2, n))
    wash = noise(rng, n, 500, 2600)
    low = noise(rng, n, 140, 420)
    t = np.arange(n) / SR
    at, p = [], 0.3
    while p < LOOP - 0.4:
        at.append(p)
        p += rng.uniform(0.9, 1.7)
    for p in at:                                             # each lap: up quickly, away slowly
        a = (t - p + LOOP / 2) % LOOP - LOOP / 2             # (round the loop's seam, too)
        env = np.where(a < 0, np.exp(-(a / 0.10) ** 2), np.exp(-a / rng.uniform(0.28, 0.5))) * rng.uniform(0.5, 1.0)
        pan = rng.uniform(0.2, 0.8)
        y = wash * env + low * env ** 2 * rng.uniform(0.6, 1.6)
        out[0] += y * (1 - pan)
        out[1] += y * pan
    return out + noise(rng, n, 300, 1500) * 0.25 * swell(rng, n, 7)


def wind(rng, n):
    """a faint wind off the mountains: a low breath, and a thin whistle in it that wanders"""
    out = np.zeros((2, n))
    for ch in range(2):
        out[ch] = noise(rng, n, 120, 520) * (0.35 + 0.65 * swell(rng, n, 6)) + 0.22 * noise(rng, n, 700, 1300) * swell(rng, n, 9) ** 2
    return out


def wings(rng, n):
    """the owl: a soft push of air on every beat of its wings, going away from us"""
    out = np.zeros((2, n))
    t = np.arange(n) / SR
    air = noise(rng, n, 180, 950)
    for k in range(FLAPS):
        p = T_OWL + (k + 0.3) / FLAP_HZ                      # the downstroke
        env = np.exp(-((t - p) / 0.075) ** 2) / (1 + 0.55 * k) ** 1.3
        pan = 0.62 - 0.014 * k
        out[0] += air * env * (1 - pan)
        out[1] += air * env * pan
    return out


def level(x, db):
    """set a part's loudness: its rms, in dB below full scale"""
    return x * 10 ** (db / 20) / math.sqrt((x ** 2).mean())


def render():
    rng = np.random.default_rng(1591)
    n, m = int(SR * LOOP), int(SR * (LOOP + 8))
    box = celesta(rng, m)
    box = np.stack([shape(c, 120, 10000) for c in box])
    mix = box * 0.80 + hall(box, rng) * 0.42
    mix = mix / np.abs(mix).max() * 0.66                     # the celesta sets the level
    low = strings(rng, m)
    mix += low / np.abs(low).max() * 0.085
    mix[:, :m - n] += mix[:, n:]                             # what still rings at the end rings on into the beginning
    mix = mix[:, :n]
    mix += level(lake(rng, n), -40) + level(wind(rng, n), -39) + wings(rng, n) / 0.25 * 0.03
    return mix / np.abs(mix).max() * 10 ** (-3.0 / 20)       # peaks at -3 dB


if __name__ == "__main__":
    x = render()
    peak, rms = np.abs(x).max(), math.sqrt((x ** 2).mean())
    path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "music.wav")
    with wave.open(path, "wb") as f:
        f.setnchannels(2), f.setsampwidth(2), f.setframerate(SR)
        f.writeframes((x.T * 32767).astype("<i2").tobytes())
    print(f"music.wav {len(x[0]) / SR:.1f} s · peak {20 * math.log10(peak):.1f} dB · rms {20 * math.log10(rms):.1f} dB · "
          f"clipped {int((np.abs(x) >= 1).sum())} · {len(MELODY)} notes · owl {T_OWL:.2f} s · keep {T_KEEP:.2f} s · last note {T_LAST:.2f} s")
