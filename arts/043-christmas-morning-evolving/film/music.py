# music.py: "We Wish You a Merry Christmas" (traditional, public domain), synthesised: numpy and the wave module,
# no samples, no API. One tune at one tempo, and the band grows up with the picture:
#   ascii      bare square-wave blips, and the tick of each glyph landing
#   dots       a music box (the steel comb of 034)
#   pixel art  a chiptune: pulse lead, arpeggios, triangle bass, noise drums
#   realistic  warm bells, a celesta, strings, sleigh bells: the chorus once more, its last line sung twice
# and then everything is sucked back into one blip. The picture reads its clock from here (when, bar, MELODY).
import math, os, wave
import numpy as np

SR = 44100
BEATS = 88                                  # the loop: 29 bars and a pickup, so the next pickup is in time
BEAT, T0 = 30.0 / BEATS, 0.20               # seconds a beat (three to a bar): the loop is 30 s; when the pickup falls
LOOP = BEATS * BEAT

VERSE = ("D5:1 | G5:1 G5:.5 A5:.5 G5:.5 F#5:.5 | E5:1 C5:1 E5:1 | A5:1 A5:.5 B5:.5 A5:.5 G5:.5 | F#5:1 D5:1 F#5:1 | "
         "B5:1 B5:.5 C6:.5 B5:.5 A5:.5 | G5:1 E5:1 D5:.5 D5:.5 | E5:1 A5:1 F#5:1 | G5:2")
CHORUS = ("D5:1 | G5:1 G5:1 G5:1 | F#5:2 F#5:1 | G5:1 F#5:1 E5:1 | D5:2 A5:1 | "
          "B5:1 A5:1 G5:1 | D6:1 D5:1 D5:.5 D5:.5 | E5:1 A5:1 F#5:1 | G5:2")
# the whole band plays the chorus alone, and sings its last line twice ("and a happy new year"): the first time the
# harmony steps aside (E minor under the G), so the tune has to come home again
PARTS = (VERSE, CHORUS, CHORUS + " D5:.5 D5:.5 | E5:1 A5:1 F#5:1 | G5:3")
CHORDS = ["G3 D4 B4", "C4 E4 G4", "A3 C#4 G4", "D4 F#4 A4", "B3 D#4 A4", "E4 G4 B4", "C4 D4 A4", "G3 D4 B4",       # verse
          "G3 D4 B4", "D4 F#4 A4", "E4 G4 B4", "D4 F#4 C5", "G3 D4 B4", "D4 F#4 A4", "C4 D4 A4", "G3 D4 B4",       # chorus
          "G3 D4 B4", "D4 F#4 A4", "E4 G4 B4", "D4 F#4 C5", "G3 D4 B4", "D4 F#4 A4", "C4 D4 A4", "E3 E4 B4",       # ... on the band
          "C4 D4 A4", "G3 D4 B4"]                                                                               # its last line again
STEPS = {"C": 0, "D": 2, "E": 4, "F": 5, "G": 7, "A": 9, "B": 11}


def hz(name):
    semis = STEPS[name[0]] + name.count("#") + 12 * (int(name[-1]) - 4) - 9
    return 440.0 * 2 ** (semis / 12)


def up(name, octaves=1):
    return name[:-1] + str(int(name[-1]) + octaves)


def when(beat):
    return T0 + BEAT * beat


def bar(k):
    """the downbeat of bar k (1 ..), in seconds"""
    return when(1 + 3 * (k - 1))


def melody():
    """every note of the tune: (seconds, beats long, name, the beat it falls on)"""
    out, beat = [], 0.0
    for tune in PARTS:
        for tok in tune.replace("|", " ").split():
            name, n = tok.split(":")
            out.append((when(beat), float(n), name, beat))
            beat += float(n)
    return out


MELODY = melody()
# the film, hung on the tune
T_BURST = T0                    # the pickup: the cursor bursts
T_DOTS = bar(5)                 # the second half of the verse: the music box, the dot matrix
T_PIXEL = bar(9)                # the chorus: the chiptune, pixel art
T_REAL = bar(17)                # the chorus again, the whole band: the realistic room
T_HIGH = bar(22)                # its highest note
T_LAST = bar(26)                # the last note
T_FALL = bar(28)                # everything falls back into one character
STAGE_AT = (0.0, T_DOTS, T_PIXEL, T_REAL)


def stage_of(beat):
    return 0 if beat < 13 else 1 if beat < 25 else 2 if beat < 49 else 3


# ---------------------------------------------------------------- the instruments
def additive(f, n, amps, vib=0.0, det=0.0):
    """a band-limited tone: partial k has loudness amps(k)"""
    t = np.arange(n) / SR
    ph = 2 * math.pi * f * (1 + det) * t + vib * np.sin(2 * math.pi * 5.2 * t)
    y = np.zeros(n)
    k = 1
    while k * f < 0.42 * SR and k < 60:
        a = amps(k)
        if abs(a) > 1e-4:
            y += a * np.sin(k * ph)
        k += 1
    return y


def blip(f, rng, dur=0.11):
    """ascii: the barest thing a computer can sing, a square wave switched on and off"""
    n = int(SR * dur)
    y = additive(f, n, lambda k: (k % 2) / k)
    t = np.arange(n) / SR
    return y * np.minimum(1, t / 0.002) * np.clip((dur - t) / 0.012, 0, 1) * (0.75 + 0.25 * np.exp(-t / 0.03))


def pulse(f, rng, dur=0.3, duty=0.25, vib=0.004):
    """pixel art: a pulse-wave lead, held for its note, with a little vibrato once it has settled"""
    n = int(SR * (dur + 0.05))
    t = np.arange(n) / SR
    y = additive(f, n, lambda k: math.sin(math.pi * k * duty) / k, vib=0.0) if dur < 0.2 else \
        additive(f, n, lambda k: math.sin(math.pi * k * duty) / k, vib=vib * f / 5.2 * 2 * math.pi * 0.2)
    env = np.minimum(1, t / 0.004) * (0.62 + 0.38 * np.exp(-t / 0.09)) * np.clip((dur + 0.04 - t) / 0.04, 0, 1)
    return y * env


def triangle(f, rng, dur=0.3):
    n = int(SR * (dur + 0.03))
    t = np.arange(n) / SR
    y = additive(f, n, lambda k: (k % 2) * (-1) ** (k // 2) / (k * k))
    return y * np.minimum(1, t / 0.004) * np.clip((dur + 0.02 - t) / 0.02, 0, 1)


def tine(f, rng):
    """dots: one plucked tine of 034's music box"""
    ring = 1.25 * (523.0 / f) ** 0.45
    t = np.arange(int(SR * min(ring * 5, 5.0))) / SR
    w = 2 * math.pi * f * t
    y = np.sin(w) * np.exp(-t / ring)
    y += 0.22 * np.sin(w * 1.0022 + 1.0) * np.exp(-t / ring)
    y += 0.38 * np.sin(2 * w + 0.4) * np.exp(-t / (ring * 0.40))
    y += 0.16 * np.sin(3.01 * w) * np.exp(-t / (ring * 0.22))
    if 5.4 * f < 0.45 * SR:
        y += 0.20 * np.sin(5.4 * w) * np.exp(-t / 0.045)
    y *= 1 - np.exp(-t / 0.0012)
    n = int(0.004 * SR)
    y[:n] += 0.05 * rng.normal(size=n) * np.exp(-np.arange(n) / (0.001 * SR))
    return y


def glock(f, rng):
    ring = 0.75 * (1568.0 / f) ** 0.5
    t = np.arange(int(SR * min(ring * 6, 4.0))) / SR
    w = 2 * math.pi * f * t
    y = np.sin(w) * np.exp(-t / ring)
    if 2.76 * f < 0.45 * SR:
        y += 0.30 * np.sin(2.76 * w + 0.6) * np.exp(-t / (ring * 0.18))
    if 5.40 * f < 0.45 * SR:
        y += 0.14 * np.sin(5.40 * w) * np.exp(-t / (ring * 0.06))
    return y * (1 - np.exp(-t / 0.0006))


def celesta(f, rng):
    ring = 0.9 * (523.0 / f) ** 0.4
    t = np.arange(int(SR * min(ring * 5, 4.0))) / SR
    w = 2 * math.pi * f * t
    y = np.sin(w) * np.exp(-t / ring) + 0.30 * np.sin(2 * w) * np.exp(-t / (ring * 0.5))
    y += 0.10 * np.sin(4 * w + 0.3) * np.exp(-t / (ring * 0.12)) + 0.5 * np.sin(0.5 * w) * np.exp(-t / (ring * 0.30))
    return y * (1 - np.exp(-t / 0.004))


def bell(f, rng):
    """realistic: a warm handbell: hum, prime, tierce, quint, nominal; the high partials soft and soon gone"""
    t = np.arange(int(SR * 4.0)) / SR
    y = np.zeros(len(t))
    for ratio, amp, ring in ((0.5, 0.55, 2.4), (1.0, 1.0, 1.7), (1.19, 0.34, 1.0), (1.5, 0.22, 0.8), (2.0, 0.50, 1.0),
                             (2.51, 0.12, 0.45), (3.01, 0.14, 0.35), (4.1, 0.05, 0.2)):
        y += amp * np.sin(2 * math.pi * f * ratio * t + ratio) * np.exp(-t / ring)
    return y * (1 - np.exp(-t / 0.002))


def strings(f, rng, dur=1.0, soft=1.6):
    """a section of strings: three players a few cents apart, a slow bow, a little vibrato"""
    n = int(SR * (dur + 0.5))
    t = np.arange(n) / SR
    y = np.zeros(n)
    for det in (-0.0030, 0.0004, 0.0034):
        y += additive(f, n, lambda k: 1 / k ** soft, vib=0.012 * (1 + 10 * det), det=det + rng.uniform(-3e-4, 3e-4))
    env = np.clip(t / 0.16, 0, 1) ** 1.5 * np.clip((dur + 0.45 - t) / 0.45, 0, 1) ** 1.5
    return y / 3 * env


def jingle(rng, hard=1.0):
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


def hat(rng, hard=1.0, long=0.03):
    n = int(SR * 0.12)
    t = np.arange(n) / SR
    y = shape(rng.normal(size=n), 6000, 14000) * np.exp(-t / long)
    return y / np.abs(y).max() * hard


def kick(rng, hard=1.0):
    n = int(SR * 0.16)
    t = np.arange(n) / SR
    y = np.sin(2 * math.pi * (55 * t + 60 * 0.03 * (1 - np.exp(-t / 0.03)))) * np.exp(-t / 0.06)
    return y * hard


def snare(rng, hard=1.0):
    n = int(SR * 0.14)
    t = np.arange(n) / SR
    y = shape(rng.normal(size=n), 900, 8000) * np.exp(-t / 0.045) + 0.5 * np.sin(2 * math.pi * 190 * t) * np.exp(-t / 0.03)
    return y / np.abs(y).max() * hard


INSTR = dict(blip=blip, pulse=pulse, tri=triangle, tine=tine, glock=glock, celesta=celesta, bell=bell, strings=strings)
GAIN = dict(blip=0.50, pulse=0.42, tri=0.85, tine=1.0, glock=0.75, celesta=1.0, bell=0.62, strings=0.50,
            arp=0.42)
BUS = dict(blip="chip0", pulse="chip", tri="chip", arp="chip", tine="box", glock="bars", celesta="bars", bell="bars", strings="pad")


# ---------------------------------------------------------------- who plays what
def score():
    """everything that is struck or bowed: (seconds, name, how hard, instrument, seconds held)"""
    N = []
    for t, n, name, beat in MELODY:
        st, dur = stage_of(beat), n * BEAT
        last = beat >= 76
        if st == 0:
            N.append((t, name, 1.0, "blip", min(dur * 0.55, 0.13)))
            if beat == 12:                                   # the last blip hands the tune to the music box
                N.append((t, name, 0.45, "tine", 0))
        elif st == 1:
            N.append((t, name, 1.0, "tine", 0))
            if beat == 24:
                N.append((t, name, 0.8, "pulse", dur * 0.9))
        elif st == 2:
            N.append((t, name, 1.0, "pulse", dur * 0.92))
            if beat >= 37:                                   # the second half of the chorus: an octave above, thin
                N.append((t, up(name), 0.28, "pulse", dur * 0.5))
            if beat == 48:
                N.append((t, name, 0.6, "bell", 0))
        else:
            chorus = beat >= 61                              # from the fifth bar the glockenspiel and the violins join the tune
            N.append((t, name, 1.0 if not last else 1.15, "bell", 0))
            N.append((t, up(name), 0.30, "celesta", 0))
            if chorus:
                N.append((t, up(name), 0.30, "glock", 0))
                N.append((t, name, 0.20, "strings", max(dur, BEAT) * 1.0))      # the violins sing the tune
    for b in range(26):
        b0 = 1 + 3 * b
        low, mid, top = CHORDS[b].split()
        st = stage_of(b0)
        if st == 0:
            if b % 2 == 0:
                N.append((when(b0), up(low, -1), 0.55, "blip", 0.07))          # one low blip under every other bar
        elif st == 1:
            N.append((when(b0), low, 0.55, "tine", 0))
            if b == 7:
                for k, nm in enumerate((mid, "G4", top, "D5")):
                    N.append((when(b0 + 0.5 + 0.5 * k), nm, 0.30, "tine", 0))
            else:
                N += [(when(b0 + 1), mid, 0.30 if b != 6 else 0.42, "tine", 0), (when(b0 + 2), top, 0.28, "tine", 0)]
        elif st == 2:
            N.append((when(b0), up(low, -1), 1.0, "tri", BEAT * 0.9))           # oom
            N.append((when(b0 + 1), low, 0.8, "tri", BEAT * 0.45))             # pah
            N.append((when(b0 + 2), low if b != 15 else "D3", 0.8, "tri", BEAT * 0.45))
            arp = (mid, top, up(low), top) * 3                                 # the chord, as fast as a chip can
            for k, nm in enumerate(arp):
                N.append((when(b0 + k * 0.25), up(nm), 0.5 + 0.2 * (k % 4 == 0), "arp", BEAT * 0.22))
        else:
            chorus, last = b >= 18, b == 25
            hold = 3 * BEAT if not last else 6 * BEAT
            for nm, v in ((up(low, -1), 0.55), (low, 0.8), (mid, 0.7), (top, 0.7)) + (((up(mid), 0.5),) if chorus else ()):
                N.append((when(b0) - 0.05, nm, v * (0.75 if not chorus else 1.0), "strings", hold))
            N.append((when(b0), up(low, -1), 0.50, "bell", 0))                 # a low bell on the downbeat
            for k, nm in enumerate((mid, top, up(mid), top, up(mid), top)):    # the celesta: the chord, broken, in quavers
                if not (last and k > 1):
                    N.append((when(b0 + 0.5 * k), up(nm), 0.10 + 0.04 * (k == 0), "celesta", 0))
            if last:
                for k, nm in enumerate(("G4", "B4", "D5", "G5", "B5", "D6", "G6")):
                    N.append((when(b0) + 0.07 * (k + 1), nm, 0.30, "celesta", 0))
                N.append((when(b0), "G3", 0.9, "bell", 0))
    # the big wave: a bell and a run up the bars as the room turns real
    N.append((T_REAL, "G4", 1.0, "bell", 0))
    N.append((T_REAL, "D5", 0.5, "bell", 0))
    for k, nm in enumerate(("G5", "B5", "D6", "G6", "B6", "D7", "G7")):
        N.append((T_REAL + 0.05 * k, nm, 0.26 - 0.02 * k, "glock", 0))
    for k, nm in enumerate(("D7", "A6", "D7")):                             # the highest note: the star catches the sun
        N.append((T_HIGH + 0.06 * k, nm, 0.34 - 0.06 * k, "glock", 0))
    # the present pops open (bar 14), the mouse bobs
    for k, nm in enumerate(("G6", "B6", "D7", "G7")):
        N.append((bar(14) + 0.05 * k, nm, 0.55, "arp", 0.05))
    # falling back: the tune's last chord runs down through every instrument it has been played on
    fall = (("G6", "bell", 0.8, 0), ("D6", "celesta", 0.8, 0), ("B5", "celesta", 0.7, 0), ("G5", "pulse", 0.9, 0.12), ("D5", "pulse", 0.8, 0.12),
            ("B4", "tine", 0.9, 0), ("G4", "tine", 0.8, 0), ("D4", "blip", 0.9, 0.09), ("G3", "blip", 0.9, 0.09))
    for k, (nm, who, v, d) in enumerate(fall):
        N.append((when(82 + 0.5 * k), nm, v, who, d))
    N.append((when(87), "G4", 0.7, "blip", 0.06))                             # the cursor, alone again
    return sorted(N)


def drums():
    """the chiptune's noise channel: oom-pah-pah. (seconds, which, how hard)"""
    out = []
    for b in range(8, 16):
        b0 = 1 + 3 * b
        out += [(when(b0), "kick", 0.9), (when(b0 + 1), "hat", 0.5), (when(b0 + 2), "hat", 0.5), (when(b0 + 1.5), "hat", 0.22), (when(b0 + 2.5), "hat", 0.22)]
        if b % 2 == 1:
            out.append((when(b0 + 2), "snare", 0.5))
    for k in range(6):                                                        # a roll into the big wave
        out.append((when(48) + k * BEAT / 6, "snare", 0.25 + 0.08 * k))
    return out


def shakes():
    """sleigh bells in the realistic room: lightly on the beat while the wave crosses, then every quaver"""
    out = []
    for b in np.arange(49, 79, 0.5):
        loud, on = b >= 55, abs(b - round(b)) < 1e-6
        if not on and not loud:
            continue
        down = on and (round(b) - 1) % 3 == 0
        out.append((when(b), (0.55 if loud else 0.34) * (1.0 if down else 0.62 if on else 0.34)))
    for k in range(18):
        out.append((T_LAST + 0.05 * k, 0.6 * math.exp(-k / 8.0)))
    return out


def band(rng, n):
    buses = {k: np.zeros((2, n)) for k in ("chip0", "chip", "box", "bars", "pad")}
    cache = {}
    for t, name, vel, who, dur in score():
        f = hz(name)
        fn = INSTR["pulse" if who == "arp" else who]
        key = (who, name, round(dur, 3))
        if key not in cache:
            if who == "arp":
                cache[key] = pulse(f, rng, dur, duty=0.125, vib=0)
            elif who in ("blip", "pulse", "tri", "strings"):
                cache[key] = fn(f, rng, dur)
            else:
                cache[key] = fn(f, rng)
        y = cache[key] * vel * GAIN[who] * min(1.0, (700.0 / f) ** 0.5)
        human = 0.0 if who in ("blip", "pulse", "tri", "arp") else 0.003       # a chip is exactly on time; a hand is not
        i = max(int((t + rng.normal(0, human)) * SR), 0)
        pan = float(np.clip(0.5 + 0.22 * math.log2(f / 700.0) / 1.5, 0.15, 0.85))
        if who in ("celesta", "arp"):
            pan = 1 - pan
        if who in ("blip", "tri", "strings"):
            pan = 0.5 if who != "strings" else 0.5 + 0.5 * (pan - 0.5)
        seg = slice(i, min(i + len(y), n))
        buses[BUS[who]][0, seg] += y[:seg.stop - i] * math.cos(pan * math.pi / 2)
        buses[BUS[who]][1, seg] += y[:seg.stop - i] * math.sin(pan * math.pi / 2)
    for t, who, vel in drums():
        y = dict(kick=kick, hat=hat, snare=snare)[who](rng, vel) * (0.50 if who != "kick" else 0.9)
        i = int(t * SR)
        buses["chip"][:, i:i + len(y)] += y * 0.7
    for t, vel in shakes():
        y = jingle(rng, vel) * 0.20
        i, pan = int((t + rng.normal(0, 0.004)) * SR), rng.uniform(0.3, 0.7)
        seg = slice(i, min(i + len(y), n))
        buses["bars"][0, seg] += y[:seg.stop - i] * (1 - pan)
        buses["bars"][1, seg] += y[:seg.stop - i] * pan
    return buses


def room_tone(x, rng, ring=0.33, lo=250, hi=5200):
    """a room round the sound: a bloom of filtered noise, different in each ear"""
    n = int(ring * 5 * SR)
    t = np.arange(n) / SR
    out = np.zeros_like(x)
    for ch in range(2):
        ir = shape(rng.normal(size=n), lo, hi) * np.exp(-t / ring) * (t > 0.012)
        ir /= np.sqrt((ir ** 2).sum())
        m = x.shape[1] + n
        out[ch] = np.fft.irfft(np.fft.rfft(x[ch], m) * np.fft.rfft(ir, m), m)[:x.shape[1]]
    return out


def sweep(rng, n, t0, dur, f0, f1, loud, rise=0.5, pan=(0.5, 0.5)):
    """a whoosh: noise through a band that slides from f0 to f1, swelling to its peak at t0 + rise * dur"""
    m = int(dur * SR)
    out = np.zeros((2, n))
    x = rng.normal(size=m)
    t = np.arange(m) / m
    env = np.where(t < rise, (t / max(rise, 1e-3)) ** 2, ((1 - t) / max(1 - rise, 1e-3)) ** 1.5)
    y = np.zeros(m)
    K = 6
    for k in range(K):                                       # six bands, each loudest when the slide passes it
        fc = f0 * (f1 / f0) ** (k / (K - 1))
        w = np.exp(-((t * (K - 1) - k) / 0.9) ** 2)
        y += shape(x, fc * 0.7, fc * 1.4) * w
    y = y / np.abs(y).max() * env * loud
    i = int(t0 * SR)
    p = pan[0] + (pan[1] - pan[0]) * t
    out[0, i:i + m] += y * np.cos(p * math.pi / 2)
    out[1, i:i + m] += y * np.sin(p * math.pi / 2)
    return out


def shimmer(rng, n, t0, dur, loud, lo=72, hi=96, pan=(0.3, 0.7), up_=True, dens=42):
    """glitter: a few dozen tiny bars from the tune's own scale, rising (or falling) across the wave"""
    out = np.zeros((2, n))
    scale = [0, 2, 4, 7, 9]                                   # G pentatonic, counted from G
    cnt = int(dens * dur)
    for j in range(cnt):
        u = (j + rng.random()) / cnt
        v = u if up_ else 1 - u
        midi = lo + (hi - lo) * v + rng.uniform(-3, 3)
        deg = min(scale, key=lambda s: abs((midi - 67) % 12 - s))
        f = 440.0 * 2 ** ((round((midi - 67) // 12) * 12 + deg + 67 - 69) / 12)
        y = glock(f, rng)[:int(SR * 0.6)] * loud * rng.uniform(0.4, 1.0) * math.sin(math.pi * min(u * 1.15, 1.0)) ** 0.7 * min(1.0, (1500.0 / f) ** 0.7)
        i = int((t0 + u * dur) * SR)
        p = pan[0] + (pan[1] - pan[0]) * u + rng.uniform(-0.1, 0.1)
        seg = slice(i, min(i + len(y), n))
        out[0, seg] += y[:seg.stop - i] * math.cos(np.clip(p, 0, 1) * math.pi / 2)
        out[1, seg] += y[:seg.stop - i] * math.sin(np.clip(p, 0, 1) * math.pi / 2)
    return out


def ticks(rng, n):
    """ascii: each glyph lands with a tick, hundreds in the first second, then a few when snow or a 'z' is typed"""
    out = np.zeros((2, n))
    t = T_BURST
    while t < T_DOTS:
        rate = 160 * math.exp(-(t - T_BURST) / 0.33) + 5.0
        t += rng.exponential(1 / rate)
        m = int(SR * 0.012)
        k = np.arange(m) / SR
        y = rng.normal(size=m) * np.exp(-k / rng.uniform(0.0007, 0.002))
        y = np.convolve(y, np.sin(2 * math.pi * rng.uniform(1800, 5200) * k[:50]) * np.exp(-k[:50] * 3000), "same")
        loud = 0.030 * (0.4 + 0.6 * rng.random()) * (1.0 if t < T_BURST + 1.2 else 0.5)
        i, pan = int(t * SR), rng.uniform(0.15, 0.85)
        out[0, i:i + m] += y / np.abs(y).max() * loud * (1 - pan)
        out[1, i:i + m] += y / np.abs(y).max() * loud * pan
    return out


def effects(rng, n):
    """a whoosh or a shimmer for every wave"""
    fx = np.zeros((2, n))
    fx += sweep(rng, n, T_BURST - 0.02, 0.9, 300, 5000, 0.10, rise=0.12)                      # the burst
    fx += sweep(rng, n, T_DOTS - 0.45, 1.1, 400, 3600, 0.075, rise=0.42)                      # dots: rising, soft
    fx += shimmer(rng, n, T_DOTS - 0.30, 0.9, 0.040, 76, 96, dens=26)
    fx += sweep(rng, n, T_PIXEL - 0.45, 1.1, 5000, 500, 0.085, rise=0.42)                     # pixels: falling
    fx += shimmer(rng, n, T_PIXEL - 0.30, 0.9, 0.045, 72, 98, up_=False, dens=30)
    fx += sweep(rng, n, T_REAL - 1.25, 1.45, 250, 7000, 0.15, rise=0.86, pan=(0.5, 0.25))     # the big one: a long swell ...
    fx += sweep(rng, n, T_REAL - 0.1, 3.0, 1200, 5200, 0.070, rise=0.2, pan=(0.2, 0.8))       # ... and the air behind it, left to right
    fx += shimmer(rng, n, T_REAL - 0.1, 2.7, 0.060, 72, 103, pan=(0.12, 0.88), dens=40)
    fx += sweep(rng, n, T_FALL - 0.1, 1.9, 6000, 180, 0.12, rise=0.80)                        # the fall: sucked inwards
    fx += shimmer(rng, n, T_FALL, 1.5, 0.045, 70, 98, up_=False, dens=30)
    t = np.arange(n) / SR
    boom = np.sin(2 * math.pi * (49 * (t - T_REAL) + 0.5 * np.exp(-np.maximum(t - T_REAL, 0) / 0.2))) * np.exp(-np.maximum(t - T_REAL, 0) / 0.5) * (t >= T_REAL)
    fx += boom * 0.16
    return fx


def render():
    rng = np.random.default_rng(1225)
    n, m = int(round(SR * LOOP)), int(SR * (LOOP + 6))
    b = band(rng, m)
    box = np.stack([shape(c, 150, 9000) for c in b["box"]])
    mix = b["chip0"] * 1.70 + room_tone(b["chip0"], rng, 0.10, 400, 6000) * 0.15      # the blips: almost dry
    mix += box * 0.62 + room_tone(box, rng, 0.33) * 0.27                              # the comb in its wooden box
    mix += b["chip"] * 1.75 + room_tone(b["chip"], rng, 0.20, 300, 7000) * 0.28       # the chip: a small bright room
    bars, pad = b["bars"], np.stack([shape(c, 120, 6500) for c in b["pad"]])
    mix += bars * 0.74 + room_tone(bars, rng, 0.55, 200, 6000) * 0.40                 # the bells: a hall
    mix += pad * 0.42 + room_tone(pad, rng, 0.60, 150, 4500) * 0.30
    fx = effects(rng, m)
    mix += fx + room_tone(fx, rng, 0.45, 300, 7000) * 0.5 + ticks(rng, m)
    mix[:, :m - n] += mix[:, n:]                             # what still rings at the end rings on into the beginning
    mix = mix[:, :n]
    return mix / np.abs(mix).max() * 0.70                    # peaks at -3 dB


def note_at(t):
    """the melody note sounding at t (for the status line)"""
    cur = [n for n in MELODY if n[0] <= t < n[0] + n[1] * BEAT + 0.12]
    return cur[-1][2] if cur else "·"


if __name__ == "__main__":
    import sys
    x = render()
    peak, rms = np.abs(x).max(), math.sqrt((x ** 2).mean())
    path = sys.argv[1] if len(sys.argv) > 1 else os.path.join(os.path.dirname(os.path.abspath(__file__)), "music.wav")
    with wave.open(path, "wb") as f:
        f.setnchannels(2), f.setsampwidth(2), f.setframerate(SR)
        f.writeframes((x.T * 32767).astype("<i2").tobytes())
    print(f"{path} {len(x[0]) / SR:.2f} s · peak {20 * math.log10(peak):.1f} dB · rms {20 * math.log10(rms):.1f} dB · clipped {int((np.abs(x) >= 1).sum())} · "
          f"seam step {abs(x[0, 0] - x[0, -1]):.4f} · dots {T_DOTS:.2f} · pixel {T_PIXEL:.2f} · real {T_REAL:.2f} · last {T_LAST:.2f} · fall {T_FALL:.2f}")
    w = int(SR * 1.0)                                         # loudness second by second, to balance the four bands
    print(" ".join(f"{10 * math.log10((x[:, i:i + w] ** 2).mean() + 1e-9):.0f}" for i in range(0, len(x[0]) - w + 1, w)))
