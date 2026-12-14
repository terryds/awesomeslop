# music.py: what the light show dances to. "Jingle Bells" (James Lord Pierpont, 1857, public domain), the refrain,
# played by a rockabilly trio that does not exist: a twangy guitar with a slapback echo, a walking upright bass,
# a kick, a snare on the backbeat, a shuffling hi-hat, sleigh bells, a cymbal. No samples, no API: numpy and the
# wave module. The picture reads its clock from this file: every string of lights is wired to one of the lists below.
import math, os, wave
import numpy as np

SR, LOOP = 44100, 30.0
BPM = 152
BEAT = 60.0 / BPM                          # seconds; four to a bar, 19 bars to the loop
SWING = 0.64                               # where in the beat the off-beat falls: a shuffle
T_HIT = LOOP - 3 * BEAT                    # the last chord rings three beats, then everything is cut off
T_BAND = T_HIT - 60 * BEAT                 # the band comes in fifteen bars before it
T_INTRO = T_BAND - 8 * BEAT                # and the guitar two bars before the band, alone

# the guitar alone, in E: a boogie figure, then up the chord (one bar between the strokes, "note:beats")
INTRO = ("E3:.5 G#3:.5 B3:.5 C#4:.5 D4:.5 C#4:.5 B3:.5 G#3:.5 | "
         "E3:.5 G#3:.5 B3:.5 D4:.5 E4:.5 G#4:.5 B4:.5 D5:.5")
# the tune, in A; a "+" is two strings at once, the tune on top. Where the tune holds a long note the guitar fills in
TUNE = ("C#5:1 C#5:1 C#5:2 | C#5:1 C#5:1 C#5:2 | "                                    # jingle bells, jingle bells
        "C#5:1 E5:1 A4:1.5 B4:.5 | C#5:2 A4:.5 C#5:.5 E5:.5 F#5:.5 | "                # jingle all the way
        "D5:1 D5:1 D5:1.5 D5:.5 | D5:1 C#5:1 C#5:1 C#5:.5 C#5:.5 | "                  # oh what fun it is to ride
        "C#5:1 B4:1 B4:1 C#5:1 | G#4+B4:2 B4+E5:2 | "                                # in a one-horse open sleigh, hey
        "A4+C#5:1 A4+C#5:1 A4+C#5:2 | A4+C#5:1 A4+C#5:1 A4+C#5:2 | "
        "A4+C#5:1 C#5+E5:1 E4+A4:1.5 B4:.5 | A4+C#5:2 F#5:.5 E5:.5 C#5:.5 A4:.5 | "
        "F#4+D5:1 F#4+D5:1 F#4+D5:1.5 D5:.5 | F#4+D5:1 A4+C#5:1 A4+C#5:1 C#5:.5 C#5:.5 | "
        "G#4+E5:1 G#4+E5:1 B4+D5:1 G#4+B4:1 | "                                       # in a one-horse open sleigh: the whole band, four stops
        "A2+E3+A3+C#4+F#4+A4:3")                                                      # and the last chord
BASS = ("A2 C#3 E3 F#3 | A3 F#3 E3 C#3 | A2 C#3 E3 F#3 | A3 F#3 E3 C#3 | D3 F#3 A3 F#3 | A2 C#3 E3 C#3 | B2 D#3 F#3 A3 | E3:2 F#3 G#3 | "
        "A3 F#3 E3 C#3 | A2 C#3 E3 F#3 | A3 F#3 E3 C#3 | A2 C#3 E3 C#3 | D3 F#3 A3 F#3 | A2 C#3 E3 C#3 | E3 E3 E3 E3 | A2:3")
STEPS = {"C": 0, "D": 2, "E": 4, "F": 5, "G": 7, "A": 9, "B": 11}
COLOUR = {"A": 0, "B": 1, "C#": 2, "D": 3, "E": 4, "F#": 1, "G#": 3, "D#": 2}          # the tune has five notes, the roofline five colours


def hz(name):
    """'F#5' -> 739.99"""
    semis = STEPS[name[0]] + name.count("#") + 12 * (int(name[-1]) - 4) - 9
    return 440.0 * 2 ** (semis / 12)


def when(beat):
    """beats from the moment the band comes in -> seconds; the half beat is pushed late, which is the swing"""
    whole = math.floor(beat)
    f = beat - whole
    f = f * SWING / 0.5 if f < 0.5 else SWING + (f - 0.5) * (1 - SWING) / 0.5
    return T_BAND + (whole + f) * BEAT


def read(score, beat):
    """a part written out in bars -> (seconds, beats long, names, the beat it falls on)"""
    out = []
    for bar in score.split("|"):
        for tok in bar.split():
            name, _, n = tok.partition(":")
            n = float(n or 1)
            out.append((when(beat), n, tuple(name.split("+")), beat))
            beat += n
    return out


LEAD = read(INTRO, -8) + read(TUNE, 0)     # every note the guitar plays
WALK = read(BASS, 0)                       # every note of the bass
NOTE_T = np.array([n[0] for n in LEAD])
NOTE_C = np.array([COLOUR[n[2][-1][:-1]] for n in LEAD])
N_INTRO = len(INTRO.replace("|", " ").split())
BASS_T = np.array([n[0] for n in WALK])
GROOVE = range(0, 14)                      # the bars with the full shuffle; bar 14 is the four stops, bar 15 the last chord
STOPS = [when(56 + k) for k in range(4)]
KICK_T = np.array([when(4 * b + k) for b in GROOVE for k in (0, 2)] + STOPS + [T_HIT])
SNARE_T = np.array([when(-1), when(-0.5)] + [when(4 * b + k) for b in GROOVE for k in (1, 3)] + [when(55.5)] + STOPS + [T_HIT])
HAT_T = np.array([when(4 * b + k / 2) for b in GROOVE for k in range(8)])              # even ones on the beat, odd ones off it
BELL_T = np.array([when(4 * b + k) for b in GROOVE for k in range(4)] + STOPS + [T_HIT])
CRASH_T = np.array([when(28), when(30), when(32), when(48)] + STOPS + [T_HIT])         # the accents: the neighbours' porch lights
T_NEIGH, T_SWING, T_STOPS = when(28), when(32), STOPS[0]


# ---------------------------------------------------------------- the instruments
def shape(x, lo, hi):
    """keep only the frequencies between lo and hi (soft edges)"""
    X = np.fft.rfft(x)
    f = np.fft.rfftfreq(len(x), 1 / SR)
    return np.fft.irfft(X / (1 + (lo / np.maximum(f, 1e-3)) ** 4) / (1 + (f / hi) ** 4), len(x))


def ease(a, b, x):
    x = np.clip((np.asarray(x, float) - a) / (b - a), 0, 1)
    return x * x * (3 - 2 * x)


def twang(f, dur, rng, wobble=0.0035):
    """one note on a steel string picked hard near the bridge: it starts a hair sharp and very bright, the brightness
    is gone in a tenth of a second (that is the twang), and a long note wobbles a little, as from a tremolo arm"""
    t = np.arange(int(SR * (dur + 0.12))) / SR
    ph = 2 * math.pi * f * (t + 0.005 * 0.022 * (1 - np.exp(-t / 0.022)))
    ph += wobble * f / 5.4 * np.sin(2 * math.pi * 5.4 * (t - 0.26)) * ease(0.26, 0.60, t)
    y = np.zeros(len(t))
    snap = 1 + 2.2 * np.exp(-t / 0.055)
    for k in range(1, min(30, int(8000 / f)) + 1):
        a = math.sin(k * math.pi * 0.13) / k * (0.30 + abs(math.sin(k * math.pi * 0.082)))      # where it is picked, where the pickup sits
        y += a * np.sin(k * math.sqrt(1 + 1.1e-4 * k * k) * ph + 0.7 * k) * np.exp(-t * (1 + 0.030 * k * k) / 1.9) * (snap if k > 3 else 1)
    n = int(0.004 * SR)
    y[:n] += 0.5 * shape(rng.normal(size=n), 1500, 5000) * np.exp(-np.arange(n) / (0.0012 * SR))    # the pick on the string
    return y * (1 - np.exp(-t / 0.0008)) * np.where(t < dur, 1.0, np.exp(-(t - dur) / 0.025))


def upright(f, dur):
    """one note on an upright bass: a soft thump, a tone that slides up into place and is gone in half a second"""
    t = np.arange(int(SR * (dur + 0.10))) / SR
    ph = 2 * math.pi * f * (t + 0.035 * 0.016 * np.exp(-t / 0.016))
    y = sum(a * np.sin(k * ph + k) * np.exp(-t / (0.30 / (1 + 0.30 * (k - 1) ** 1.4)))
            for k, a in enumerate((1.0, 0.85, 0.55, 0.30, 0.20, 0.12, 0.08, 0.05), 1))
    y += 0.5 * np.sin(2 * math.pi * 62 * t) * np.exp(-t / 0.022)
    return np.tanh(1.4 * y) * (1 - np.exp(-t / 0.004)) * np.where(t < dur * 0.9, 1.0, np.exp(-(t - dur * 0.9) / 0.03))


def slap(rng):
    """the string slapping back on the fingerboard, between the notes"""
    t = np.arange(int(SR * 0.05)) / SR
    return shape(rng.normal(size=len(t)), 1300, 4200) * np.exp(-t / 0.007)


def kick():
    t = np.arange(int(SR * 0.40)) / SR
    y = np.sin(2 * math.pi * (50 * t + 115 * 0.026 * (1 - np.exp(-t / 0.026)))) * np.exp(-t / 0.105)
    y += 0.30 * np.sin(2 * math.pi * 2400 * t) * np.exp(-t / 0.0025)                   # the beater
    return np.tanh(1.8 * y)


def snare(rng):
    t = np.arange(int(SR * 0.35)) / SR
    body = np.sin(2 * math.pi * (186 * t + 40 * 0.012 * (1 - np.exp(-t / 0.012)))) * np.exp(-t / 0.060) + 0.5 * np.sin(2 * math.pi * 331 * t) * np.exp(-t / 0.035)
    wires = shape(rng.normal(size=len(t)), 1500, 9000) * np.exp(-t / 0.080)
    return 0.55 * body + wires / np.abs(wires).max()


def hat(rng, ring):
    t = np.arange(int(SR * 0.16)) / SR
    y = shape(rng.normal(size=len(t)), 7000, 15000) / 0.3
    y += 0.5 * sum(np.sign(np.sin(2 * math.pi * f * t)) for f in (3141, 4217, 5403, 6211, 7919, 9431))
    return shape(y, 6000, 16000) * np.exp(-t / ring)


def sleigh(rng):
    """one shake of a strap of sleigh bells: a dozen small bells, most of them at once, a few straggling"""
    t = np.arange(int(SR * 0.50)) / SR
    y = np.zeros(len(t))
    for j in range(14):
        f, late = rng.uniform(2600, 5400), 0.0 if j < 5 else min(rng.exponential(0.014), 0.05)
        d = np.maximum(t - late, 0)
        y += (t >= late) * rng.uniform(0.5, 1.0) * np.exp(-d / rng.uniform(0.05, 0.13)) * (
            np.sin(2 * math.pi * f * d) + 0.6 * np.sin(2 * math.pi * f * 1.51 * d + 1) + 0.35 * np.sin(2 * math.pi * f * 2.33 * d + 2))
    return y


def cymbal(rng, ring):
    t = np.arange(int(SR * min(ring * 6, 3.0))) / SR
    y = shape(rng.normal(size=len(t)), 2500, 14000) * np.exp(-t / (ring * 0.8)) * 3
    for f in rng.uniform(350, 9000, 46):
        y += np.sin(2 * math.pi * f * t + rng.uniform(0, 6.28)) * np.exp(-t / rng.uniform(ring * 0.4, ring * 1.3)) * 0.22
    return y * (1 - np.exp(-t / 0.0015))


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


def echo(x, late, gain, lo=200, hi=3200):
    """the slapback: the same thing once more, a tenth of a second later, duller"""
    d = int(late * SR)
    out = x.copy()
    out[d:] += gain * shape(x, lo, hi)[:-d]
    return out


def put(track, y, t, gain=1.0):
    i = int(round(t * SR))
    track[i:i + len(y)] += y[:len(track) - i] * gain


def stereo(x, pan):
    return np.stack([x * math.cos(pan * math.pi / 2), x * math.sin(pan * math.pi / 2)])


# ---------------------------------------------------------------- the players
def guitar(rng, m):
    """the lead: the tune and its fills, every note in LEAD. Two strings at once are picked a few milliseconds apart,
    the last chord is strummed slowly. Then the amplifier: a little grit, the box of the speaker, the slapback, a spring"""
    x = np.zeros(m)
    for t, n, names, beat in LEAD:
        last = beat >= 60
        for k, name in enumerate(names):
            gain = (1.0 if name == names[-1] else 0.55) * (0.75 if last else 1.0)
            put(x, twang(hz(name), min(n * BEAT * (0.96 if n >= 1 else 1.05), 2.0), rng, 0.006 if last else 0.0035), t + k * (0.016 if last else 0.006), gain)
    x = np.tanh(3.6 * x / np.abs(x).max())
    x = shape(x, 130, 5600) + 0.75 * shape(x, 1700, 4600)
    return x


def bass(rng, m):
    x, click = np.zeros(m), np.zeros(m)
    s = slap(rng)
    for t, n, names, beat in WALK:
        put(x, upright(hz(names[0]), n * BEAT), t)
        if beat < 56:
            for k in range(int(n)):
                put(click, s, when(beat + k + 0.5), 0.8 + 0.4 * rng.random())
    return shape(x, 45, 1800), click


def drums(rng, m):
    k, s, h, b, c = (np.zeros(m) for _ in range(5))
    one = kick()
    for t in KICK_T:
        put(k, one, t, 1.15 if t >= STOPS[0] else 1.0)
    for i, t in enumerate(SNARE_T):
        put(s, snare(rng), t, 0.55 if i == 0 else 0.75 if t < T_BAND or abs(t - when(55.5)) < 1e-6 else 1.0)
    for i, t in enumerate(HAT_T):
        put(h, hat(rng, 0.034 if i % 2 == 0 else 0.020), t, 1.0 if i % 2 == 0 else 0.62)
    for i, t in enumerate(BELL_T):
        put(b, sleigh(rng), t, 1.0 if i % 2 else 0.8)
    for j in range(1, 13):                                   # and the strap shaken out under the last chord
        put(b, sleigh(rng), T_HIT + 0.088 * j, 0.75 * math.exp(-j / 6.0))
    for t in CRASH_T:
        put(c, cymbal(rng, 0.9 if t == T_HIT else 0.16 if t >= STOPS[0] else 0.45), t, 1.0 if t >= STOPS[0] else 0.75)
    return k, s, h, b, c


def air(rng, m):
    """a winter night with nobody about: a little wind, so that the dark is not dead silence"""
    return np.stack([shape(rng.normal(size=m), 180, 900) * (0.8 + 0.2 * np.sin(2 * math.pi * (2 * np.arange(m) / m + 0.3 * ch))) for ch in range(2)])


def parts():
    """every player on its own track, a few seconds longer than the loop so that nothing is cut off.
    At the end of the last bar everybody stops dead; only the echo and the room carry over into the dark"""
    rng = np.random.default_rng(1857)
    n, m = int(SR * LOOP), int(SR * (LOOP + 3))
    t = np.arange(m) / SR
    cut = np.exp(-np.maximum(t - LOOP + 0.02, 0) / 0.012)
    g = guitar(rng, m) * cut
    b, click = bass(rng, m)
    k, s, h, bells, c = drums(rng, m)
    g = stereo(echo(g, 0.108, 0.40), 0.44)
    g = g + bloom(g, rng, 0.30, 300, 4500) * 0.20
    s = stereo(echo(s * cut, 0.092, 0.22, 400, 5000), 0.54)
    s = s + bloom(s, rng, 0.22, 400, 7000) * 0.16
    bells = stereo(bells * cut, 0.30)
    bells = bells + bloom(bells, rng, 0.25, 1500, 9000) * 0.20
    c = stereo(c * cut, 0.60)
    c = c + bloom(c, rng, 0.30, 1500, 9000) * 0.25
    lvl = lambda x, v: x * v / np.abs(x).max()
    out = dict(guitar=lvl(g, 0.80), bass=lvl(stereo(b * cut, 0.5), 0.34), slap=lvl(stereo(click, 0.5), 0.07), kick=lvl(stereo(k * cut, 0.5), 0.52),
               snare=lvl(s, 0.50), hat=lvl(stereo(h, 0.68), 0.14), bells=lvl(bells, 0.19), crash=lvl(c, 0.26))
    wind = air(rng, n)
    out["air"] = np.concatenate([lvl(wind, 0.012), np.zeros((2, m - n))], 1)
    return out, n


def master(x):
    """the whole band through one gentle limiter, peaks at -3 dB"""
    x = np.tanh(1.25 * x / np.abs(x).max()) / math.tanh(1.25)
    return x * 0.708 / np.abs(x).max()


def fold(x, n):
    x = x.copy()
    x[:, :x.shape[1] - n] += x[:, n:]                        # what still rings at the end rings on into the beginning
    return x[:, :n]


def render():
    layers, n = parts()
    return master(fold(sum(layers.values()), n))


def save(path, x):
    with wave.open(path, "wb") as f:
        f.setnchannels(2), f.setsampwidth(2), f.setframerate(SR)
        f.writeframes((np.clip(x, -1, 1).T * 32767).astype("<i2").tobytes())


if __name__ == "__main__":
    import sys
    here = os.path.dirname(os.path.abspath(__file__))
    layers, n = parts()
    x = master(fold(sum(layers.values()), n))
    save(os.path.join(here, "music.wav"), x)
    if len(sys.argv) > 1:                                    # python music.py dir -> every player on its own, for checking
        os.makedirs(sys.argv[1], exist_ok=True)
        for name, y in layers.items():
            save(os.path.join(sys.argv[1], name + ".wav"), fold(y, n))
    peak, rms = np.abs(x).max(), math.sqrt((x ** 2).mean())
    print(f"music.wav {len(x[0]) / SR:.1f} s · {BPM} bpm · peak {20 * math.log10(peak):.1f} dB · rms {20 * math.log10(rms):.1f} dB · "
          f"clipped {int((np.abs(x) >= 0.999).sum())} · seam {np.abs(x[:, 0] - x[:, -1]).max():.4f} · "
          f"guitar {T_INTRO:.2f} · band {T_BAND:.2f} · neighbours {T_NEIGH:.2f} · stops {T_STOPS:.2f} · last chord {T_HIT:.2f} s · "
          f"{len(LEAD)} notes, {len(WALK)} bass, {len(KICK_T)} kick, {len(SNARE_T)} snare, {len(HAT_T)} hat, {len(BELL_T)} bells, {len(CRASH_T)} crash")
