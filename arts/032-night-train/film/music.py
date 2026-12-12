# music.py: what you hear in the night train. "Silent Night" (Franz Gruber, 1818, public domain) on a music box,
# over the wheels of the train, which are the drum: "ta-dum ta-dum" over the rail joints, in time with the carol.
# No samples, no API: numpy and the wave module. The picture reads its clock from this file: the poles pass on
# the downbeats, the houses light on the notes, the crossing's lamps flash on its bell, the train slows with the tempo.
import math, os, wave
import numpy as np

SR, LOOP = 44100, 30.0
B0, T0 = 0.33, 0.50                        # seconds a beat at full speed (three to a bar), and when the first note falls
BARS = 26                                  # 24 bars of carol, then two in the tunnel to get back up to speed
SLOW, TUNNEL = (36, 48), (72, 78)          # beats: the train slows for the town; in the tunnel it picks up again
V0, V1 = 17.0, 3.0                         # metres a second: across the fields, and past the town
NLIGHTS = 28                               # bulbs round the window frame: one for every note of the last phrase

# the tune, in C: "note:beats", one bar between the strokes
TUNE = ("G5:1.5 A5:.5 G5:1 | E5:3 | G5:1.5 A5:.5 G5:1 | E5:3 | "              # silent night, holy night
        "D6:2 D6:1 | B5:3 | C6:2 C6:1 | G5:3 | "                              # all is calm, all is bright
        "A5:2 A5:1 | C6:1.5 B5:.5 A5:1 | G5:1.5 A5:.5 G5:1 | E5:3 | "         # round yon virgin mother and child
        "A5:2 A5:1 | C6:1.5 B5:.5 A5:1 | G5:1.5 A5:.5 G5:1 | E5:3 | "         # holy infant so tender and mild
        "D6:2 D6:1 | F6:1.5 D6:.5 B5:1 | C6:3 | E6:3 | "                      # sleep in heavenly peace
        "C6:1 G5:1 E5:1 | G5:1.5 F5:.5 D5:1 | C5:3")                          # sleep in heavenly peace
PARTS = ("fields", "village", "crossing", "slowing", "town", "lights")        # four bars each
# the left hand of the comb, a chord a bar: a low tine on the downbeat, two soft ones after it
CHORDS = ("C4 G4 E5", "C4 E4 G4", "C4 G4 E5", "C4 E4 G4", "G3 D4 B4", "G3 F4 B4", "C4 G4 E5", "C4 E4 G4",
          "F3 C4 A4", "F3 A4 C5", "C4 G4 E5", "C4 E4 G4", "F3 C4 A4", "F3 A4 C5", "C4 G4 E5", "C4 E4 G4",
          "G3 D4 B4", "G3 F4 B4", "C4 G4 E5", "A3 E4 C5", "C4 G4 E5", "G3 F4 B4", "C4 G4 E5", "C4 G4 E5")
FILL = {"C": ("E6", "G6", "C7", "G6"), "G": ("D6", "F6", "B6", "G6")}          # what rings between the notes of the last phrase
STEPS = {"C": 0, "D": 2, "E": 4, "F": 5, "G": 7, "A": 9, "B": 11}


def hz(name):
    """'F#5' -> 739.99"""
    semis = STEPS[name[0]] + name.count("#") + 12 * (int(name[-1]) - 4) - 9
    return 440.0 * 2 ** (semis / 12)


def ease(a, b, x):
    x = np.clip((np.asarray(x, float) - a) / (b - a), 0, 1)
    return x * x * (3 - 2 * x)


def tempo():
    """how long every beat is: steady across the fields, longer and longer as the train slows for the town,
    then quick again in the tunnel; the slow beat is whatever makes 26 bars last exactly one loop"""
    b = (np.arange(BARS * 3 * 48) + 0.5) / 48
    bump = ease(*SLOW, b) - ease(*TUNNEL, b)
    b1 = B0 + (LOOP - BARS * 3 * B0) / (bump.sum() / 48)
    return np.concatenate([[0], np.cumsum(B0 + (b1 - B0) * bump) / 48]), b1


_WHEN, B1 = tempo()


def when(beat):
    """beats from the first note -> seconds"""
    return T0 + np.interp(beat, np.arange(len(_WHEN)) / 48, _WHEN)


def beat_at(t):
    """seconds -> beats from the first note (the half second before it belongs to the end of the loop)"""
    return np.interp((np.asarray(t, float) - T0) % LOOP, _WHEN, np.arange(len(_WHEN)) / 48)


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
T_SLOW, T_TOWN, T_LIGHTS, T_LAST = (float(when(b)) for b in (36, 48, 60, 66))
T_BELL = float(when(30))                   # the crossing goes by on the first beat of bar 11
T_DARK = float(when(72)) + 0.30            # the tunnel mouth reaches the window


def speed(t):
    """how fast the train is going, metres a second: it slows with the music and gathers speed again in the tunnel"""
    t = np.asarray(t, float) % LOOP
    return V1 + (V0 - V1) * (1 - ease(T_SLOW, T_SLOW + 6.0, t) + ease(T_DARK + 0.1, LOOP, t))


def tunnel(t):
    """0 outside, 1 in the tunnel that joins the end of the loop to its beginning"""
    t = np.asarray(t, float) % LOOP
    return ease(T_DARK, T_DARK + 0.5, t) + 1 - ease(0.10, 0.45, t)


def bell_level(t):
    """how loud the crossing's bell is from the window seat: it comes, it is here, it is gone"""
    return 1 / (1 + ((np.asarray(t, float) - T_BELL) * V0 / 20.0) ** 2)


BELLS = [float(when(b)) for b in range(22, 40)]             # one ding a beat while the crossing is in earshot


def last_phrase():
    """the last phrase, a note on every half beat: where the tune has none, the comb fills in. Then a run up the comb.
    One bulb of the string round the window lights on each: (seconds, name, how hard)"""
    tune = {n[4]: n[2] for n in MELODY}
    out, k = [], 0
    for q in range(18):
        beat = 60 + q / 2
        if beat in tune:
            out.append((float(when(beat)), tune[beat], 0.0))            # the tune itself plays this one
        else:
            out.append((float(when(beat)), FILL["G" if 63 <= beat < 66 else "C"][k % 4], 0.30))
            k += 1
    run = ("C5", "E5", "G5", "C6", "E6", "G6", "C7", "E7", "G7", "C8")
    out += [(float(when(69)) + 0.062 * i, name, 0.34 - 0.012 * i) for i, name in enumerate(run)]
    return out


SPARKLE = last_phrase()
FAIRY = [s[0] for s in SPARKLE]            # when each bulb comes on
assert len(FAIRY) == NLIGHTS


# ---------------------------------------------------------------- the music box
def tine(f, rng):
    """one plucked tine: a pure tone that rings for a second, a few bright partials that die sooner,
    and the tick of the pin letting go"""
    ring = 1.35 * (523.0 / f) ** 0.45                        # low tines ring longer
    t = np.arange(int(SR * min(ring * 5, 5.0))) / SR
    w = 2 * math.pi * f * t
    y = np.sin(w) * np.exp(-t / ring)
    y += 0.22 * np.sin(w * 1.0022 + 1.0) * np.exp(-t / ring)                 # two tines never quite agree: a slow shimmer
    y += 0.34 * np.sin(2 * w + 0.4) * np.exp(-t / (ring * 0.40))
    y += 0.14 * np.sin(3.01 * w) * np.exp(-t / (ring * 0.22))
    if 5.4 * f < 0.45 * SR:
        y += 0.18 * np.sin(5.4 * w) * np.exp(-t / 0.045)                     # the bar's own overtone, not in tune, gone at once
    if 8.9 * f < 0.45 * SR:
        y += 0.06 * np.sin(8.9 * w) * np.exp(-t / 0.018)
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
    """the music leans in as the town comes round the bend, and settles for the last phrase"""
    return float(1 + 0.30 * (ease(40, 49, beat) - ease(57, 62, beat)))


def score():
    """everything the comb plays: (seconds, name, how hard)"""
    notes = []
    for t, n, name, part, beat in MELODY:
        notes.append((t, name, 0.92 * swell(beat)))
        if part == "town":                                   # the tune doubled an octave down, where it swells
            notes.append((t + 0.012, name[:-1] + str(int(name[-1]) - 1), 0.42))
    for bar, chord in enumerate(CHORDS):
        b0 = 3 * bar
        low, mid, top = chord.split()
        notes.append((when(b0), low, 0.50 * swell(b0)))
        if bar == 23:                                        # the last bar is the run up the comb
            continue
        if 16 <= bar < 20:                                   # under the town: the chord rolled in half beats
            for k, name in enumerate((mid, top, mid, top, mid)):
                notes.append((when(b0 + 0.5 + 0.5 * k), name, 0.24))
        elif bar in (1, 3, 5, 7, 11, 15):                    # under the long notes: a slow roll up the chord
            for k, name in enumerate((mid, top, mid[:-1] + str(int(mid[-1]) + 1), top)):
                notes.append((when(b0 + 0.5 + 0.5 * k), name, 0.22))
        else:
            notes += [(when(b0 + 1), mid, 0.25), (when(b0 + 2), top, 0.25)]
    notes += [(t, name, vel) for t, name, vel in SPARKLE if vel > 0]
    return sorted((float(t), name, vel) for t, name, vel in notes)


def music_box(rng, n):
    out = np.zeros((2, n))
    cache = {}
    for t, name, vel in score():
        f = hz(name)
        if name not in cache:
            cache[name] = tine(f, rng)
        y = cache[name] * vel * (0.94 + 0.12 * rng.random()) * min(1.0, (700.0 / f) ** 0.5)
        i = int((t + rng.normal(0, 0.003)) * SR)             # a pin is never exactly where it should be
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
    """under the town, very quietly: the chord held, like a harmonium a long way off"""
    t = np.arange(n) / SR
    out = np.zeros((2, n))
    for bar in range(12, 24):
        a, b = float(when(3 * bar)), float(when(3 * bar + 3))
        env = ease(a - 0.25, a + 0.45, t) * (1 - ease(b - 0.25, b + 0.55, t))
        lvl = ease(36, 50, 3 * bar + 1.5) * (1 - 0.75 * ease(58, 70, 3 * bar + 1.5))
        for k, name in enumerate(CHORDS[bar].split()):
            f = hz(name) / (2 if k else 1)
            for ch, det in ((0, 0.9985), (1, 1.0015)):
                w = 2 * math.pi * f * det * t
                out[ch] += env * lvl * (np.sin(w) + 0.30 * np.sin(2 * w + k) + 0.10 * np.sin(3 * w)) * (0.8 if k else 1.0)
    return out


# ---------------------------------------------------------------- the train
def knock(rng, f, clack, n=0.22):
    """one wheel over one rail joint: a low knock that drops in pitch, and the click of steel on top of it"""
    t = np.arange(int(SR * n)) / SR
    body = np.sin(2 * math.pi * (f * 0.62 * t + f * 0.38 * 0.035 * (1 - np.exp(-t / 0.035)))) * np.exp(-t / 0.050)
    body += 0.35 * np.sin(2 * math.pi * 2.4 * f * t) * np.exp(-t / 0.022)
    tick = shape(rng.normal(size=len(t)) * np.exp(-t / 0.014), 500, 2600)
    return (body + clack * tick / np.abs(tick).max()) * (1 - np.exp(-t / 0.002))


def wheels(rng, n):
    """the rhythm: on the first beat of the bar ta-dum, on the second ta-dum again but softer, on the third one light tap.
    (dry, and what the tunnel throws back)"""
    out, wet = np.zeros((2, n)), np.zeros((2, n))
    for beat in range(BARS * 3):
        for off, f, clack, vel in (((0.0, 150, 0.50, 1.0), (0.34, 112, 0.32, 0.72)), ((0.0, 142, 0.40, 0.62), (0.34, 108, 0.26, 0.46)),
                                   ((0.0, 132, 0.30, 0.34),))[beat % 3]:
            t = float(when(beat + off))
            v = float(speed(t))
            y = knock(rng, f * (0.94 + 0.12 * rng.random()), clack) * vel * (0.72 + 0.28 * v / V0) * (0.9 + 0.2 * rng.random())
            i = int(t * SR)
            for ch, g in ((0, 0.9), (1, 1.0)):                # the wheels are under the window, a little to the right
                out[ch, i:i + len(y)] += y * g
                wet[ch, i:i + len(y)] += y * g * float(tunnel(t))
    return out, wet


def air(rng, n):
    """under everything: the hum of the car, the rumble of the running gear and the wind along the glass,
    all louder the faster the train goes; and the roar of the tunnel"""
    t = np.arange(n) / SR
    v, tun = speed(t) / V0, tunnel(t)
    out = np.zeros((2, n))
    for ch in range(2):
        rumble = shape(rng.normal(size=n), 45, 170)
        wind = shape(rng.normal(size=n), 350, 1800) * (0.75 + 0.25 * np.sin(2 * math.pi * (3 * t / LOOP + 0.3 * ch)))
        roar = shape(rng.normal(size=n), 120, 900)
        out[ch] = (rumble / np.abs(rumble).max() * (0.030 + 0.050 * v) + wind / np.abs(wind).max() * (0.004 + 0.016 * v ** 1.5)
                   + roar / np.abs(roar).max() * 0.085 * tun)
    hum = sum(a * np.sin(2 * math.pi * f * t) for f, a in ((100, 1.0), (200, 0.35), (300, 0.12)))    # whole cycles in a loop
    return out + hum * 0.012


def ding(rng):
    """the crossing's bell: one stroke, tuned to C, the key of the carol"""
    t = np.arange(int(SR * 0.9)) / SR
    y = sum(a * np.sin(2 * math.pi * hz("C5") * k * t + p) * np.exp(-t / d)
            for k, a, d, p in ((1, 0.7, 0.16, 0), (2, 1.0, 0.13, 1), (2.012, 0.5, 0.13, 2), (3, 0.45, 0.09, 0.5), (4.16, 0.30, 0.05, 0), (5.43, 0.2, 0.03, 1)))
    return y * (1 - np.exp(-t / 0.0015))


def bell(rng, n):
    """ding ding ding: on every beat while the crossing is near, from ahead on the right to behind on the left"""
    out = np.zeros((2, n))
    y = ding(rng)
    for t in BELLS:
        lv = float(bell_level(t))
        pan = float(np.clip(0.5 + (T_BELL - t) * 0.22, 0.12, 0.88))
        i = int(t * SR)
        out[0, i:i + len(y)] += y * lv * math.cos(pan * math.pi / 2)
        out[1, i:i + len(y)] += y * lv * math.sin(pan * math.pi / 2)
    return out


def parts():
    """every layer, a few seconds longer than the loop so that nothing is cut off"""
    rng = np.random.default_rng(1224)
    n, m = int(SR * LOOP), int(SR * (LOOP + 6))
    box = music_box(rng, m)
    box = np.stack([shape(c, 150, 9000) for c in box])
    box = box * 0.80 + bloom(box, rng) * 0.34
    box *= 0.66 / np.abs(box).max()                          # the comb sets the level
    dry, wet = wheels(rng, m)
    dry = np.stack([shape(c, 60, 3200) for c in dry])
    wet = bloom(wet, rng, 0.5, 120, 2400)
    b = bell(rng, m)
    b = b * 0.8 + bloom(b, rng, 0.25) * 0.3
    harm = pad(m)
    return dict(box=box, wheels=dry / np.abs(dry).max() * 0.27 + wet / max(np.abs(wet).max(), 1e-9) * 0.12,
                bell=b / np.abs(b).max() * 0.21, pad=harm / np.abs(harm).max() * 0.050,
                air=np.concatenate([air(rng, n), np.zeros((2, m - n))], 1)), n


def render():
    layers, n = parts()
    mix = sum(layers.values())
    mix[:, :mix.shape[1] - n] += mix[:, n:]                  # what still rings at the end rings on into the beginning
    mix = mix[:, :n]
    return mix * 0.708 / np.abs(mix).max()                   # peaks at -3 dB


if __name__ == "__main__":
    x = render()
    peak, rms = np.abs(x).max(), math.sqrt((x ** 2).mean())
    path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "music.wav")
    with wave.open(path, "wb") as f:
        f.setnchannels(2), f.setsampwidth(2), f.setframerate(SR)
        f.writeframes((x.T * 32767).astype("<i2").tobytes())
    print(f"music.wav {len(x[0]) / SR:.1f} s · peak {20 * math.log10(peak):.1f} dB · rms {20 * math.log10(rms):.1f} dB · "
          f"clipped {int((np.abs(x) >= 1).sum())} · seam {np.abs(x[:, 0] - x[:, -1]).max():.4f} · beat {B0:.2f} -> {B1:.3f} s · "
          f"slowing {T_SLOW:.2f} · town {T_TOWN:.2f} · lights {T_LIGHTS:.2f} · last note {T_LAST:.2f} · tunnel {T_DARK:.2f} s")
