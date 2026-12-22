# music.py: the sound. The traditional "O Christmas Tree" ("O Tannenbaum", public domain), slow, on a soft
# music box with quiet low notes under it, and the fire: a low breath as strong as the simulated flames are,
# and one dry pop for every spark the simulation throws. No samples, no API: numpy and the wave module.
# The picture reads its clock from MELODY, so the bulbs light on the very notes you hear.
import math, os, wave
import numpy as np

SR, LOOP = 44100, 30.0
BEAT, T0 = 0.75, 0.70                      # 80 beats a minute, three to a bar; the first note is the fire catching

# the tune, in D: "note:beats", r is a rest, bars only for the eye
TREE = ("A4:.5 | D5:.75 D5:.25 D5:1.5 E5:.5 | F#5:.75 F#5:.25 F#5:1.5 "
        "F#5:.5 | E5:.5 F#5:.5 G5:1 C#5:1 | E5:1 D5:1.5")
GREEN = ("A5:.5 | A5:.75 F#5:.25 B5:1.5 A5:.5 | A5:.75 G5:.25 G5:1.5 "
         "G5:.5 | G5:.75 E5:.25 A5:1.5 G5:.5 | G5:.75 F#5:.25 F#5:1.5")
PHRASES = (TREE, GREEN, TREE)
# the left hand, a bar each: "beat:note", a low tine on one, soft ones to follow
HOME = ("0:D3 1:A3 2:F#4", "0:B2 1:F#3 2:D4", "0:E3 1:B3 2:A2", "0:A2 .5:G3 1:D3 1.5:A3 2:D4")
AWAY = ("0:D3 1:A3 2:F#4", "0:E3 1:B3 2:E4", "0:A2 1:E3 2:C#4", "0:D3 1:A3 2:F#4")
LOW = HOME + AWAY + HOME
STEPS = {"C": 0, "D": 2, "E": 4, "F": 5, "G": 7, "A": 9, "B": 11}


def hz(name):
    """'F#5' -> 739.99"""
    semis = STEPS[name[0]] + name.count("#") + 12 * (int(name[-1]) - 4) - 9
    return 440.0 * 2 ** (semis / 12)


def when(beat):
    """beats from the first note -> seconds"""
    return T0 + BEAT * beat


def melody():
    """every note of the tune: (seconds, beats long, name)"""
    out, beat = [], 0.0
    for tok in " ".join(PHRASES).replace("|", " ").split():
        name, n = tok.split(":")
        out.append((when(beat), float(n), name))
        beat += float(n)
    return out


MELODY = melody()
NOTE = [n[0] for n in MELODY]
T_CATCH = NOTE[0]                          # the first note: the fire catches
T_BULBS = NOTE[4:20]                       # sixteen notes, sixteen bulbs, from the second "O Christmas Tree"
T_CANDLES = (NOTE[8], NOTE[15])            # "how lovely are thy branches", and the middle part
T_LAND = NOTE[26]                          # the last high note: the log lands and the sparks fly
T_DIM = NOTE[-8:]                          # the last eight notes take the bulbs with them, two by two


# ---------------------------------------------------------------- the instrument
def tine(f, rng):
    """one tine, plucked softly: a pure tone that rings, a shimmer because two tines never quite agree,
    a few bright partials that die sooner, and hardly any click"""
    ring = min(1.7 * (440.0 / f) ** 0.42, 3.4)
    t = np.arange(int(SR * min(ring * 4.5, 7.0))) / SR
    w = 2 * math.pi * f * t
    y = np.sin(w) * np.exp(-t / ring)
    y += 0.20 * np.sin(w * 1.0019 + 1.0) * np.exp(-t / ring)
    y += 0.28 * np.sin(2 * w + 0.4) * np.exp(-t / (ring * 0.34))
    y += 0.10 * np.sin(3.01 * w) * np.exp(-t / (ring * 0.18))
    if 5.4 * f < 0.45 * SR:
        y += 0.11 * np.sin(5.4 * w) * np.exp(-t / 0.040)     # the bar's own overtone, gone at once
    y *= 1 - np.exp(-t / 0.003)
    n = int(0.004 * SR)
    y[:n] += 0.02 * rng.normal(size=n) * np.exp(-np.arange(n) / (0.001 * SR))
    return y


def shape(x, lo, hi):
    """keep only the frequencies between lo and hi (soft edges). It works in a circle, so noise shaped
    over one whole loop has no seam"""
    F = np.fft.rfft(x)
    f = np.fft.rfftfreq(len(x), 1 / SR)
    return np.fft.irfft(F / (1 + (lo / np.maximum(f, 1e-3)) ** 4) / (1 + (f / hi) ** 4), len(x))


def score():
    """everything the comb plays: (seconds, name, how hard)"""
    notes = [(t, name, 1.0 if n >= 0.5 else 0.8) for t, n, name in MELODY]
    for bar, tones in enumerate(LOW):
        for tok in tones.split():
            b, name = tok.split(":")
            low = float(b) == 0 or name in ("A2", "D3")
            notes.append((when(0.5 + 3 * bar + float(b)), name, 0.34 if low else 0.17))
    end = NOTE[-1]
    notes += [(end + 1.5 * BEAT + 0.375 * k, name, 0.20 - 0.03 * k) for k, name in enumerate(("F#4", "A4", "D5"))]
    return sorted(notes)


def music_box(rng, n):
    out = np.zeros((2, n))
    cache = {}
    for t, name, vel in score():
        f = hz(name)
        if name not in cache:
            cache[name] = tine(f, rng)
        y = cache[name] * vel * (0.94 + 0.12 * rng.random()) * min(1.0, (640.0 / f) ** 0.5)
        i = int((t + abs(rng.normal(0, 0.003))) * SR)        # a pin is never exactly where it should be
        pan = float(np.clip(0.5 + 0.16 * math.log2(f / 500.0), 0.2, 0.8))
        seg = slice(i, min(i + len(y), n))
        out[0, seg] += y[:seg.stop - i] * math.cos(pan * math.pi / 2)
        out[1, seg] += y[:seg.stop - i] * math.sin(pan * math.pi / 2)
    return out


def room_tone(x, rng):
    """the room around the box: a soft bloom, different in each ear"""
    n = int(2.0 * SR)
    t = np.arange(n) / SR
    out = np.zeros_like(x)
    for ch in range(2):
        ir = shape(rng.normal(size=n), 200, 4200) * np.exp(-t / 0.45) * (t > 0.013)
        ir /= np.sqrt((ir ** 2).sum())
        m = x.shape[1] + n
        out[ch] = np.fft.irfft(np.fft.rfft(x[ch], m) * np.fft.rfft(ir, m), m)[:x.shape[1]]
    return out


# ---------------------------------------------------------------- the fire
def crackle(rng, n):
    """the simulation runs once without a picture; its flames set the breath, each of its sparks is a pop"""
    import fire
    w = fire.World()
    level = np.array([w.hush() for _ in range(int(LOOP / fire.DT))])
    t = np.arange(n) / SR
    lvl = np.interp(t, np.arange(len(level)) * fire.DT, level / level.max())
    out = np.zeros((2, n))
    for ch in range(2):
        breath, hiss = shape(rng.normal(size=n), 60, 330), shape(rng.normal(size=n), 1800, 7000)
        out[ch] = breath / np.abs(breath).max() * 0.085 * lvl + hiss / np.abs(hiss).max() * 0.010 * (0.12 + lvl)
    for p, x, size, loud in w.fire.pops:
        m = int(SR * 0.03)
        k = np.arange(m) / SR
        tick = rng.normal(size=m) * np.exp(-k / rng.uniform(0.0006, 0.0035))
        tick = np.convolve(tick, np.sin(2 * math.pi * rng.uniform(900, 3800) * k[:60]) * np.exp(-k[:60] * 2500), "same")
        tick *= 0.11 * loud * size ** 1.6 / np.abs(tick).max()
        idx = (int(p * SR) + np.arange(m)) % n
        pan = float(np.clip(0.5 + (x - 60) / 60, 0.15, 0.85))
        out[0, idx] += tick * (1 - pan)
        out[1, idx] += tick * pan
    # the log: a soft knock of wood on wood, a smaller one as it bounces; and the breath the fire takes first
    for at, amp in ((T_LAND, 0.20), (T_LAND + w.bounce, 0.07)):
        a = np.clip(t - at, 0, None)
        knock = np.sin(2 * math.pi * 82 * a) * np.exp(-a / 0.075) + 0.5 * np.sin(2 * math.pi * 197 * a + 1) * np.exp(-a / 0.03)
        out += amp * knock * (1 - np.exp(-a / 0.002)) * (t >= at)
    whoosh = shape(rng.normal(size=n), 150, 900)
    a = t - T_CATCH
    out += whoosh / np.abs(whoosh).max() * 0.09 * np.clip(a / 0.25 + 0.4, 0, 1) * np.exp(-np.clip(a - 0.15, 0, None) / 0.5)
    return out


def render():
    rng = np.random.default_rng(1824)
    n, m = int(SR * LOOP), int(SR * (LOOP + 8))
    box = np.stack([shape(c, 60, 6500) for c in music_box(rng, m)])
    mix = box * 0.80 + room_tone(box, rng) * 0.40
    mix[:, :m - n] += mix[:, n:]                             # what still rings at the end rings on into the beginning
    mix = mix[:, :n]
    mix = mix / np.abs(mix).max() * 0.66                     # the comb sets the level
    mix += crackle(rng, n)
    return mix / np.abs(mix).max() * 0.70                    # peaks at -3 dB


if __name__ == "__main__":
    x = render()
    peak, rms = np.abs(x).max(), math.sqrt((x ** 2).mean())
    path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "music.wav")
    with wave.open(path, "wb") as f:
        f.setnchannels(2), f.setsampwidth(2), f.setframerate(SR)
        f.writeframes((x.T * 32767).astype("<i2").tobytes())
    print(f"music.wav {len(x[0]) / SR:.1f} s · peak {20 * math.log10(peak):.1f} dB · rms {20 * math.log10(rms):.1f} dB · "
          f"clipped {int((np.abs(x) >= 1).sum())} · seam step {np.abs(x[:, 0] - x[:, -1]).max():.4f} · bulbs {T_BULBS[0]:.2f}-{T_BULBS[-1]:.2f} s · "
          f"candles {T_CANDLES[0]:.2f} {T_CANDLES[1]:.2f} s · log {T_LAND:.2f} s · last note {NOTE[-1]:.2f} s")
