# music.py: the music box of christmas eve (030), the morning after. The same comb of steel tines plays
# "We Wish You a Merry Christmas" (traditional, public domain), a little faster, and the morning joins in:
# a glockenspiel, a celesta, sleigh bells, a bell for the star. No samples, no API: numpy and the wave module.
# The picture reads its clock from this file (MELODY, BEATS_AT ...), so what you see lands on what you hear.
import math, os, wave
import numpy as np

SR, LOOP = 44100, 30.0
BEAT, T0 = 0.38, 0.60                      # seconds a beat (three to a bar), and when the first note falls
SLOW_FROM, SLOW = 60, 0.20                 # the box runs down: from this beat on every beat is longer than the last

# the tune, in G: "note:beats", bars only for the eye
VERSE = ("D5:1 | G5:1 G5:.5 A5:.5 G5:.5 F#5:.5 | E5:1 C5:1 E5:1 | A5:1 A5:.5 B5:.5 A5:.5 G5:.5 | F#5:1 D5:1 F#5:1 | "
         "B5:1 B5:.5 C6:.5 B5:.5 A5:.5 | G5:1 E5:1 D5:.5 D5:.5 | E5:1 A5:1 F#5:1 | G5:2")
CHORUS = ("D5:1 | G5:1 G5:1 G5:1 | F#5:2 F#5:1 | G5:1 F#5:1 E5:1 | D5:2 A5:1 | "
          "B5:1 A5:1 G5:1 | D6:1 D5:1 D5:.5 D5:.5 | E5:1 A5:1 F#5:1 | G5:2")
CODA = "F#5:1 | B5:1 B5:.5 C6:.5 B5:.5 A5:.5 | G5:1 E5:1 D5:.5 D5:.5 | E5:1 A5:1 F#5:1 | G5:3"
TAG = "D5:1 | E5:1 A5:1 F#5:1 | G5:3"      # "and a happy new year" once more, alone, as the spring runs down
PARTS = (("verse", VERSE), ("chorus", CHORUS), ("coda", CODA), ("tag", TAG))
# what the left hand of the comb plays under each bar: a low tine on the downbeat, two soft ones after it
CHORDS = ("G3 D4 B4", "C4 E4 G4", "A3 C#4 G4", "D4 F#4 A4", "B3 D#4 A4", "E4 G4 B4", "C4 D4 A4", "G3 D4 B4",      # verse
          "G3 D4 B4", "D4 F#4 A4", "E4 G4 B4", "D4 F#4 C5", "G3 D4 B4", "D4 F#4 A4", "C4 D4 A4", "G3 D4 B4",      # chorus
          "B3 D#4 A4", "E4 G4 B4", "C4 D4 A4", "G3 D4 B4",                                                       # the end
          "C4 E4 A4", "G3 D4 B4")                                                                                # and the tag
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
    """every note of the tune: (seconds, beats long, name, which part, the beat it falls on)"""
    out, beat = [], 0.0
    for part, tune in PARTS:
        for tok in tune.replace("|", " ").split():
            name, n = tok.split(":")
            out.append((when(beat), float(n), name, part, beat))
            beat += float(n)
    return out, beat


MELODY, BEATS = melody()
START = {part: [n[4] for n in MELODY if n[3] == part][0] for part, _ in PARTS}      # the beat each part's pickup falls on
BAR = [1 + 3 * k for k in range(20)] + [62, 65]                     # the downbeat of every bar, in beats
# the morning, hung on the tune
INTRO = [n for n in MELODY if n[3] == "verse" and n[4] < BAR[4]]    # the first four bars, the box alone: the sunbeam
T_WAKE = when(BAR[4])                                               # bar 5: the box is joined by a glockenspiel, the cat wakes
T_BATS = [when(BAR[6] + k) for k in range(4)]                       # "and a happy new year": four swipes at the ribbon
T_HOP = when(BAR[7] + 2)                                            # the pickup of the chorus: onto the armchair
T_GIFTS = [when(BAR[k]) for k in (8, 10, 12, 14)]                   # the chorus: a present on every other downbeat
FINALE = [n for n in MELODY if n[3] == "coda"]                      # the last phrase: the bulbs, note by note
T_FINALE, T_STAR = FINALE[0][0], FINALE[-1][0]                      # ... and on its last note the star
LAST = [n for n in MELODY if n[3] == "tag"]
T_TAG, T_LAST = LAST[0][0], LAST[-1][0]                             # the box alone again; its very last note


def fire_level(t):
    """how loud the fire is: embers ticking at dawn, a roar when it is relit just after the star, then dying back"""
    up = np.clip((t - T_STAR - 0.35) / 0.8, 0, 1)
    roar = 1 + 0.9 * np.exp(-np.maximum(t - T_STAR - 1.15, 0) / 0.9)
    return 0.10 + up * up * (3 - 2 * up) * roar * np.clip((T_LAST + 1.4 - t) / (T_LAST + 1.4 - T_TAG), 0, 1) ** 1.5


# ---------------------------------------------------------------- the instruments
def tine(f, rng):
    """one plucked tine of the music box, exactly as on christmas eve: a pure tone that rings for a second,
    a few bright partials that die sooner, and the tick of the pin letting go"""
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


def glock(f, rng):
    """a glockenspiel bar under a hard mallet: the note, and the bar's own high partials (2.76 and 5.4 times
    the note, as a free bar has them) that flash and are gone"""
    ring = 0.75 * (1568.0 / f) ** 0.5
    t = np.arange(int(SR * min(ring * 6, 4.0))) / SR
    w = 2 * math.pi * f * t
    y = np.sin(w) * np.exp(-t / ring)
    if 2.76 * f < 0.45 * SR:
        y += 0.30 * np.sin(2.76 * w + 0.6) * np.exp(-t / (ring * 0.18))
    if 5.40 * f < 0.45 * SR:
        y += 0.14 * np.sin(5.40 * w) * np.exp(-t / (ring * 0.06))
    y *= 1 - np.exp(-t / 0.0006)
    n = int(0.003 * SR)
    y[:n] += 0.08 * rng.normal(size=n) * np.exp(-np.arange(n) / (0.0007 * SR))
    return y


def celesta(f, rng):
    """a celesta: a felt hammer on a steel plate over a wooden box. Rounder than the glockenspiel, a soft start"""
    ring = 0.9 * (523.0 / f) ** 0.4
    t = np.arange(int(SR * min(ring * 5, 4.0))) / SR
    w = 2 * math.pi * f * t
    y = np.sin(w) * np.exp(-t / ring) + 0.30 * np.sin(2 * w) * np.exp(-t / (ring * 0.5))
    y += 0.10 * np.sin(4 * w + 0.3) * np.exp(-t / (ring * 0.12)) + 0.5 * np.sin(0.5 * w) * np.exp(-t / (ring * 0.30))
    return y * (1 - np.exp(-t / 0.004))


def bell(f, rng):
    """a small bell for the star: partials where a bell has them (hum, prime, tierce, quint, nominal ...), each
    with its own length"""
    t = np.arange(int(SR * 4.5)) / SR
    y = np.zeros(len(t))
    for ratio, amp, ring in ((0.5, 0.45, 2.2), (1.0, 1.0, 1.5), (1.19, 0.55, 1.1), (1.5, 0.30, 0.8), (2.0, 0.55, 0.9),
                             (2.51, 0.22, 0.5), (3.01, 0.20, 0.35), (4.1, 0.10, 0.2)):
        y += amp * np.sin(2 * math.pi * f * ratio * t + ratio) * np.exp(-t / ring)
    return y * (1 - np.exp(-t / 0.001))


def jingle(rng, hard=1.0):
    """one shake of the sleigh bells: a dozen little bells, each a pellet rattling in a slit sphere - high, never
    in tune with each other, struck a few milliseconds apart"""
    n = int(SR * 0.30)
    t = np.arange(n) / SR
    y = np.zeros(n)
    for _ in range(12):
        f, d = rng.uniform(2600, 7400), int(rng.uniform(0, 0.022) * SR)
        ring = rng.uniform(0.03, 0.09)
        y[d:] += rng.uniform(0.4, 1.0) * np.sin(2 * math.pi * f * t[:n - d] + rng.uniform(0, 6)) * np.exp(-t[:n - d] / ring)
    y += 0.5 * shape(rng.normal(size=n), 5000, 11000) * np.exp(-t / 0.035)
    return y / np.abs(y).max() * hard


def shape(x, lo, hi):
    """keep only the frequencies between lo and hi (soft edges)"""
    X = np.fft.rfft(x)
    f = np.fft.rfftfreq(len(x), 1 / SR)
    return np.fft.irfft(X / (1 + (lo / np.maximum(f, 1e-3)) ** 4) / (1 + (f / hi) ** 4), len(x))


def up(name, octaves=1):
    return name[:-1] + str(int(name[-1]) + octaves)


# ---------------------------------------------------------------- who plays what
def score():
    """everything that is struck: (seconds, name, how hard, which instrument)"""
    notes = []
    for t, n, name, part, beat in MELODY:
        notes.append((t, name, {"verse": 1.0, "chorus": 1.0, "coda": 1.0, "tag": 0.85}[part], "tine"))
        if part == "verse" and beat >= BAR[4]:               # the morning joins in: a glockenspiel, an octave above
            notes.append((t, up(name), 0.20, "glock"))
        if part in ("chorus", "coda"):
            notes.append((t, up(name), 0.30 if part == "chorus" else 0.36, "glock"))
    for bar, chord in enumerate(CHORDS):
        b0 = BAR[bar]
        low, mid, top = chord.split()
        last, tag = bar == 19, bar >= 20
        notes.append((when(b0), low, 0.55 if not tag else 0.42, "tine"))
        if bar in (7, 15):                                   # under the long notes: roll up the chord
            for k, name in enumerate((mid, "G4", top, "D5")):
                notes.append((when(b0 + 0.5 + 0.5 * k), name, 0.30, "tine"))
        elif last:
            for k, name in enumerate((mid, "G4", top, "D5", "G5", "B5")):
                notes.append((when(b0) + 0.14 * (k + 1), name, 0.30, "tine"))
        elif bar == 21:
            for k, name in enumerate((mid, top, "D5")):
                notes.append((when(b0) + 0.30 * (k + 1), name, 0.24, "tine"))
        elif bar in (6, 14, 18):                             # two chords in this bar
            notes += [(when(b0 + 1), mid, 0.42, "tine"), (when(b0 + 2), top, 0.26, "tine")]
        else:
            notes += [(when(b0 + 1), mid, 0.26, "tine"), (when(b0 + 2), top, 0.26, "tine")]
        if 8 <= bar < 20:                                    # the celesta: the chord, broken, in quavers
            for k, name in enumerate((mid, top, up(mid), top, up(mid), top)):
                if not (last and k > 1):
                    notes.append((when(b0 + 0.5 * k), up(name), 0.085 + 0.03 * (k == 0), "celesta"))
    for t in T_BATS:                                         # the cat's paw on the ribbon: one high bar, struck short
        notes.append((t, "D7", 0.10, "glock"))
    for t in T_GIFTS:                                        # a present opens: three bars, up
        for k, name in enumerate(("G6", "B6", "D7")):
            notes.append((t + 0.045 * k, name, 0.22 - 0.03 * k, "glock"))
    for k, name in enumerate(("G5", "B5", "D6", "G6", "B6", "D7", "G7", "B7", "D8")):    # the star: a run up the bars,
        notes.append((T_STAR + 0.04 + 0.045 * k, name, 0.30 - 0.012 * k, "glock"))
    notes.append((T_STAR, "G5", 0.50, "bell"))                                           # a bell,
    notes.append((T_STAR + 0.42, "D6", 0.22, "bell"))
    for k, name in enumerate(("D7", "B6", "G6", "D6")):                                  # and the run falling back
        notes.append((T_STAR + 0.76 + 0.19 * k, name, 0.15 - 0.02 * k, "glock"))
    return sorted(notes)


def shakes():
    """the sleigh bells: (seconds, how hard). Nothing while the box is alone; from the cat's waking on, lightly
    on the beat; through the chorus and the last phrase on every beat with a lighter one between; a long shake
    for the star"""
    out = []
    for b in np.arange(BAR[4], START["tag"], 0.5):
        loud = b >= START["chorus"]
        on = abs(b - round(b)) < 1e-6
        if not on and not loud:
            continue
        down = on and (round(b) - 1) % 3 == 0 and b < START["chorus"] or on and (round(b) - BAR[8]) % 3 == 0 and loud
        out.append((when(b), (0.55 if loud else 0.30) * (1.0 if down else 0.62 if on else 0.34)))
    for k in range(22):
        out.append((T_STAR + 0.05 * k, 0.75 * math.exp(-k / 9.0)))
    return out


INSTR = {"tine": tine, "glock": glock, "celesta": celesta, "bell": bell}
GAIN = {"tine": 1.0, "glock": 0.75, "celesta": 1.0, "bell": 0.55}


def band(rng, n):
    """the music box and the bars and bells around it, each note placed left or right by its pitch"""
    out = {k: np.zeros((2, n)) for k in INSTR}
    cache = {}
    for t, name, vel, who in score():
        f = hz(name)
        if (who, name) not in cache:
            cache[who, name] = INSTR[who](f, rng)
        y = cache[who, name] * vel * GAIN[who] * (0.92 + 0.16 * rng.random()) * min(1.0, (700.0 / f) ** 0.5)
        i = int((t + rng.normal(0, 0.003)) * SR)             # a pin is never exactly where it should be
        pan = float(np.clip(0.5 + 0.22 * math.log2(f / 700.0) / 1.5, 0.15, 0.85))
        if who == "celesta":
            pan = 1 - pan                                    # the celesta sits across from the comb
        seg = slice(i, min(i + len(y), n))
        out[who][0, seg] += y[:seg.stop - i] * math.cos(pan * math.pi / 2)
        out[who][1, seg] += y[:seg.stop - i] * math.sin(pan * math.pi / 2)
    return out


def sleigh(rng, n):
    out = np.zeros((2, n))
    for t, vel in shakes():
        y = jingle(rng, vel)
        i, pan = int((t + rng.normal(0, 0.004)) * SR), rng.uniform(0.3, 0.7)
        seg = slice(i, min(i + len(y), n))
        out[0, seg] += y[:seg.stop - i] * (1 - pan)
        out[1, seg] += y[:seg.stop - i] * pan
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
    """the hearth: embers ticking now and then at dawn; when the fire is relit a whoosh, a low breath and dry pops"""
    t = np.arange(n) / SR
    lvl = fire_level(t % LOOP)
    out = np.zeros((2, n))
    breath = shape(np.cumsum(rng.normal(size=n)) * 0.01, 70, 420)
    breath *= 0.55 + 0.45 * np.interp(t, np.arange(160) * 0.25, rng.random(160))
    whoosh = shape(rng.normal(size=n), 300, 1500) * np.exp(-((t - T_STAR - 0.85) / 0.40) ** 2)
    hiss = shape(rng.normal(size=n), 2500, 9000)
    for ch in range(2):
        out[ch] = (breath / np.abs(breath).max() * 0.045 + hiss / np.abs(hiss).max() * 0.005) * np.maximum(lvl - 0.10, 0) \
            + whoosh / np.abs(whoosh).max() * 0.040
    pops = np.zeros((2, n))
    at = np.cumsum(rng.exponential(1 / 10.0, int(LOOP * 13)))
    for p in at[at < LOOP]:
        loud = float(fire_level(p)) * min(0.012 / (rng.random() ** 1.4 + 0.02), 0.14)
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
    rng = np.random.default_rng(1225)
    n, m = int(SR * LOOP), int(SR * (LOOP + 6))
    b = band(rng, m)
    box = np.stack([shape(c, 150, 9000) for c in b["tine"]])
    bars = b["glock"] + b["celesta"] + b["bell"]
    mix = box * 0.80 + room_tone(box, rng) * 0.34            # the comb in its box, as on christmas eve
    peak = np.abs(mix).max()
    mix += bars * 0.80 * peak + room_tone(bars, rng) * 0.36 * peak     # the bars a step behind it, in a little more room
    bells = sleigh(rng, m)
    mix += (bells * 0.140 + room_tone(bells, rng) * 0.070) * peak
    mix = mix / np.abs(mix).max() * 0.70                     # peaks at -3 dB
    mix[:, :n] += fireside(rng, n)
    mix[:, :m - n] += mix[:, n:]                             # what still rings at the end rings on into the beginning
    mix = mix[:, :n]
    return mix / np.abs(mix).max() * 0.70 if np.abs(mix).max() > 0.708 else mix


if __name__ == "__main__":
    x = render()
    peak, rms = np.abs(x).max(), math.sqrt((x ** 2).mean())
    path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "music.wav")
    with wave.open(path, "wb") as f:
        f.setnchannels(2), f.setsampwidth(2), f.setframerate(SR)
        f.writeframes((x.T * 32767).astype("<i2").tobytes())
    print(f"music.wav {len(x[0]) / SR:.1f} s · peak {20 * math.log10(peak):.1f} dB · rms {20 * math.log10(rms):.1f} dB · "
          f"clipped {int((np.abs(x) >= 1).sum())} · seam step {abs(x[0, 0] - x[0, -1]):.4f} · wake {T_WAKE:.2f} · bats "
          f"{' '.join(f'{t:.2f}' for t in T_BATS)} · hop {T_HOP:.2f} · gifts {' '.join(f'{t:.2f}' for t in T_GIFTS)} · "
          f"finale {T_FINALE:.2f} · star {T_STAR:.2f} · tag {T_TAG:.2f} · last note {T_LAST:.2f}")
