"""Sound for the embroidered village, on the picture's clock (motion.py). numpy only.
    GAIN=1.95 T_BELL=21.5 python mix.py A mix.wav      the film's sound (A = sounds only)
    python mix.py B out.wav                            a round 3 variant, not used: the same with Satie's Gymnopedie no. 1 low underneath
Real recordings: see ../README.md. They are not in this folder: fetch them from the pages listed there and cut the excerpts
named below (44.1 kHz, 16 bit, stereo; "srcA-Bs" in a file name = seconds A to B of the original) into wav/ next to this file.
Synthesized here: thread pulls, needle pops, the snow pat (no PD/CC0 sewing foley exists)."""
import sys, wave, os
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import motion as mo, film
SR = 44100; D = mo.END; N = int(SR * D); W = os.path.join(HERE, 'wav', '')
rng = np.random.default_rng(47)
which = sys.argv[1]; out = sys.argv[2]

def load(f, a=0.0, b=None):
    w = wave.open(W + f); w.setpos(int(a * SR)); n = w.getnframes() - int(a * SR) if b is None else int((b - a) * SR)
    return np.frombuffer(w.readframes(n), '<i2').reshape(-1, 2).T / 32768.0
def bp(x, lo, hi, soft=0.25):
    """Band-pass by FFT with soft (raised-cosine in log f) edges."""
    X = np.fft.rfft(x, axis=-1); f = np.fft.rfftfreq(x.shape[-1], 1 / SR) + 1e-9
    g = np.clip((np.log2(f / lo) + soft) / (2 * soft), 0, 1) * np.clip((np.log2(hi / f) + soft) / (2 * soft), 0, 1)
    return np.fft.irfft(X * (g * g * (3 - 2 * g)), x.shape[-1], axis=-1)
def env(*p): return np.interp(np.arange(N) / SR, [q[0] for q in p], [q[1] for q in p])
rms = lambda x: np.sqrt((x ** 2).mean()) + 1e-12
def add(o, x, t, g=1.0, pan=0.5):
    i = int(t * SR); x = np.atleast_2d(x)
    if x.shape[0] == 1: x = np.concatenate([x * np.cos(pan * np.pi / 2), x * np.sin(pan * np.pi / 2)]) * 1.414
    if i < 0: x = x[:, -i:]; i = 0
    n = min(x.shape[1], N - i)
    if n > 0: o[:, i:i + n] += g * x[:, :n]
def fade(x, a=0.01, b=0.05):
    n = x.shape[-1]; k = np.arange(n) / SR
    return x * np.clip(k / a, 0, 1) * np.clip((n / SR - k) / b, 0, 1)
def loop(x, xf=2.0):
    """Cut to the film's length so that the end runs into the start without a seam."""
    n = int(xf * SR); y = x[:, n:n + N].copy(); w = np.linspace(0, 1, n)
    y[:, -n:] = y[:, -n:] * np.sqrt(1 - w) + x[:, :n] * np.sqrt(w)
    return y
def pan_of(x): return float(np.clip(0.5 + (x - 540) / 1080 * 0.7, 0.1, 0.9))

L = {}
# ---- 1 winter air (real): a snowy night's hush + a windy December night, far off; almost nothing just before dawn
wa = loop(bp(load('wind_A_overnight_snowfall_src100-160s.wav'), 45, 5000)); wc = loop(bp(load('wind_C_december_night_nitra_src120-180s.wav'), 150, 3500))
duck = env((0, 1), (18.6, 1), (19.6, 0.25), (21.2, 0.22), (22.5, 0.8), (D, 1))
L['air'] = (wa / rms(wa) * 0.015 + wc / rms(wc) * 0.008 * env((0, 1), (9, 1.25), (13, 1), (D, 1))) * duck

# ---- 2 thread and needle (synthesized foley)
def pull(dur, f0, f1, grit=0.5):
    """Thread drawn through cloth: a hiss whose pitch slides, broken up by the weave it rubs past."""
    n = int(dur * SR); k = np.arange(n) / n; x = rng.normal(size=n)
    X = np.fft.rfft(x); f = np.fft.rfftfreq(n, 1 / SR) + 1
    y = 0
    for j in range(6):                        # a band-pass whose centre slides: six short overlapping grains of it
        c = f0 * (f1 / f0) ** ((j + 0.5) / 6); g = np.exp(-(np.log2(f / c) / 0.55) ** 2)
        y = y + np.fft.irfft(X * g, n) * np.exp(-((k - (j + 0.5) / 6) / 0.20) ** 2)
    rate = 55 + 60 * k                        # the thread catching on each weave thread
    tick = 1 - grit * (0.5 + 0.5 * np.sin(2 * np.pi * np.cumsum(rate) / SR * dur * 6)) ** 3
    return y * tick * np.sin(np.pi * k) ** 0.6
def pop(f=150.0):
    """The needle going through taut linen: a soft drum-like thump with a tiny click on it."""
    n = int(0.09 * SR); k = np.arange(n) / SR
    return np.sin(2 * np.pi * f * k * (1 + 0.6 * np.exp(-k / 0.008))) * np.exp(-k / 0.018) + 0.25 * rng.normal(size=n) * np.exp(-k / 0.0015)
th = np.zeros((2, N))
# the burst: one long racing pull as the needle crosses, stitches popping in behind it (their real landing times)
add(th, pull(1.0, 1100, 5200, 0.3)[int(0.12 * SR):], 0.0, 0.9, 0.7); add(th, pull(0.7, 2500, 700, 0.5), 0.8, 0.5, 0.35)   # already moving at 0.0
tb = np.sort(film.TB[(film.TB > 0.0) & (film.TB < 1.3)]); xs = film._xm
for t in np.arange(0.03, 1.3, 0.045):
    dens = ((tb > t) & (tb < t + 0.045)).sum() / len(tb) * 30
    add(th, pop(rng.uniform(110, 230)), t + rng.uniform(0, 0.02), min(dens, 1.0) * 0.55 + 0.08, rng.uniform(0.2, 0.8))
# winding the pine: one pull for every half turn in front of the tree
turn_t = [t for t in np.arange(mo.CROSS + 0.15, mo.SPIRAL, 0.01) if int((mo.needle_at(t) - mo.S1) / (mo.S2 - mo.S1) * 9) != int((mo.needle_at(t - 0.01) - mo.S1) / (mo.S2 - mo.S1) * 9)]
for i, t in enumerate(turn_t):
    add(th, pull(0.55, 1400 + 250 * i, 3200 + 300 * i, 0.6), t - 0.3, 0.33, 0.3 + 0.1 * (i % 2)); add(th, pop(170 + 10 * i), t - 0.32, 0.30, 0.3)
add(th, pull(0.9, 2000, 6000, 0.3), mo.SPIRAL + 0.05, 0.4, 0.2)                                        # the needle leaves
# dawn: the sky is restitched row by row, quietly; the sun's rays one by one
for t in np.arange(mo.DAWN + 0.1, mo.DAWN + 3.6, 0.42): add(th, pull(0.5, 1200, 2600, 0.7), t, 0.16, rng.uniform(0.3, 0.7)); add(th, pop(130), t, 0.14, 0.5)
for k in range(28): add(th, pop(210 + 6 * k), mo.RAYS + 0.07 * (k + 1), 0.16, 0.72)
for i, c in enumerate(mo.FLOCK):                                                                      # the cranes are sewn in: a few quick small stitches each
    for t in np.arange(c[2], c[2] + mo.SEWN, 0.115): add(th, pop(rng.uniform(240, 330)), t, 0.13, 0.75 + 0.05 * i)
    add(th, pull(0.5, 1800, 3400, 0.6), c[2] + 0.1, 0.12, 0.75)
# the unravel: one long soft slide under it all, and a quick tug as each thing is unpicked by its own thread (motion.UNPICK)
add(th, pull(3.3, 3800, 700, 0.35), mo.PULL, 0.55, 0.5)
for name, start, lasts, (ex, ey) in mo.UNPICK:
    f0 = rng.uniform(1500, 3200)
    add(th, pull(lasts + 0.22, f0, f0 * 0.45, 0.6), mo.PULL + start, 0.34, float(np.clip(0.5 + (ex - 540) / 4000, 0.2, 0.8))); add(th, pop(rng.uniform(140, 220)), mo.PULL + start, 0.22, 0.5)
add(th, pull(0.8, 900, 3000, 0.4), mo.PULL + mo.BACK[2], 0.35, 0.6)                                    # the needle is drawn back to where it began
L['thread'] = th * 0.20

# ---- 3 lights (real): a tick for every window, a small chime tink for the bulbs as the needle passes them
ck = load('click_A_clickick_full.wav').mean(0); ck = fade(bp(ck, 600, 9000)[:int(0.25 * SR)], 0.001, 0.1); ck /= np.abs(ck).max()
ko = load('chime_A_koshi_windchime_full.wav').mean(0)
tinks = [fade(bp(ko[int((a - 0.02) * SR):int((a + 0.9) * SR)], 900, 12000), 0.003, 0.6) for a in (0.50, 1.90, 3.50, 24.12, 39.76)]
tinks = [x / np.abs(x).max() for x in tinks]
li = np.zeros((2, N))
for i, t in enumerate(film.WIN_ON): add(li, ck, t, 0.55, pan_of(film.WIN[i][0]))
for i, t in enumerate(np.sort(film.LIGHT_ON)):
    add(li, ck, t, 0.22, 0.3)
    if i % 3 == 0: add(li, tinks[(i // 3) % 5], t, 0.30, 0.25 + 0.1 * (i % 2))
for tc in (7.3, 24.3, 25.9):                                                                          # the twinkle that runs up the lights
    for j in range(5): add(li, tinks[j], tc + 0.2 + 0.2 * j, 0.14, 0.3)
L['lights'] = li * 0.30

# ---- 4 the cat (real bell, synthesized snow pat): snow lands on its nose, it shakes, the collar bell rings
hb = load('chime_B_small_bronze_bell_strikes_full.wav').mean(0); hb = fade(bp(hb[int(46.30 * SR):int(47.5 * SR)], 1200, 14000), 0.002, 0.8); hb /= np.abs(hb).max()
ct = np.zeros((2, N)); n = int(0.12 * SR); k = np.arange(n) / SR
add(ct, bp(rng.normal(size=n), 300, 2500) * np.exp(-k / 0.02), mo.LAND, 0.35, 0.45)
for j, g in enumerate((1.0, 0.6, 0.4)): add(ct, hb, mo.SHAKE + 0.03 + 0.11 * j, 0.5 * g, 0.45)
L['cat'] = ct * 0.30

# ---- 5 the local train (real, heard from a window in Tokyo): rolls in and brakes; pulls out again at sunrise
tr = bp(load('train_B2_shinagawa_window_src186-222s.wav'), 70, 2600); tr /= rms(tr[:, 15 * SR:24 * SR])
tn = np.zeros((2, N))
add(tn, tr[:, int(9.5 * SR):int(16.5 * SR)], mo.ARRIVE[0] - 1.2)             # the swell of its approach, on the picture's arrival
add(tn, tr[:, int(22.0 * SR):int(30.0 * SR)], mo.LEAVE[0] - 0.4)              # the tail of the pass, as it leaves
L['train'] = tn * 0.050 * env((0, 0), (mo.ARRIVE[0] - 1.2, 0), (mo.ARRIVE[0] + 0.6, 0.7), (16.8, 1.0), (mo.ARRIVE[1] - 0.6, 0.55), (mo.ARRIVE[1] + 0.5, 0),
                              (mo.LEAVE[0] - 0.4, 0), (mo.LEAVE[0] + 1.2, 0.55), (mo.PULL + 0.45, 0.6), (mo.PULL + 0.95, 0), (D, 0))

# ---- 6 the temple bell (real: the evening bell of Mii-dera): one stroke as the sun clears the trees, left to ring
T_BELL = float(os.environ.get('T_BELL', 21.5))
be = load('bell_A_miidera_evening_bell_src17-107s.wav', 2.55, 2.55 + 13.0); be = bp(be, 40, 6000); be /= np.abs(be).max()
bl = np.zeros((2, N)); add(bl, fade(be, 0.02, 0.1), T_BELL - 0.15)
L['bell'] = bl * 0.62 * env((0, 1), (mo.PULL + 0.3, 1), (mo.PULL + 2.9, 0.0), (D, 0))

# ---- 6b the cranes (real: swans' wings in flight, Kozmice bird meadows): soft wing beats crossing the dawn sky
wg = bp(load('wing_A2_swans_flight_two_passes_kozmice_src304-360s.wav', 14.2, 19.6), 380, 1500); wg /= rms(wg[:, int(3.0 * SR):])
T_FLY = mo.FLOCK[0][2] + mo.SEWN - 0.1
wn = np.zeros((2, N)); add(wn, fade(wg, 0.3, 0.3), T_FLY)
L['wings'] = wn * 0.030 * env((0, 0), (T_FLY, 0), (T_FLY + 0.9, 1), (mo.PULL - 0.2, 1), (mo.PULL + 0.45, 0), (D, 0))

# ---- 7 mix B: an old piano, far away (real: Satie, Gymnopedie no. 1, Robin Alciatore / Musopen)
if which == 'B':
    pn = load('music_A_satie_gymnopedie1_alciatore_src0-60s.wav', 1.6, 1.6 + 31.5); pn = bp(pn, 90, 5000); pn /= rms(pn)
    q = np.zeros((2, N)); add(q, pn, 1.3)
    L['piano'] = q * 0.024 * env((0, 0), (1.3, 0), (2.6, 1), (20.6, 1), (21.4, 0.6), (24.0, 0.8), (29.5, 0.8), (32.6, 0), (D, 0))

mix = sum(L.values())
# ---- level: lift the bed to about -16 LUFS without flattening it: one fixed gain, and a look-ahead limiter that only touches the few peaks above -3.5 dB
G = float(os.environ.get('GAIN', 1.0)); THR = 10 ** (-3.6 / 20)
mix = mix * G
blk = 44; nb = N // blk; pk = np.abs(mix[:, :nb * blk]).max(0).reshape(nb, blk).max(1)
pk = np.max(np.stack([np.roll(pk, k) for k in range(-4, 5)]), 0)                    # hold +-4 ms
pk = np.convolve(np.pad(pk, 6, mode='edge'), np.hanning(13) / np.hanning(13).sum(), 'valid')
gr = np.minimum(1.0, THR / np.maximum(pk, 1e-9)); gr = np.interp(np.arange(N), (np.arange(nb) + 0.5) * blk, gr)
mix = mix * gr; mix = np.clip(mix, -THR * 1.02, THR * 1.02); g = G
print('gain %.2f  limiter: %.1f%% of the time, deepest %.1f dB  peak %.1f dB at %.2f s' % (G, 100 * (gr < 0.98).mean(), 20 * np.log10(gr.min()), 20 * np.log10(np.abs(mix).max()), np.abs(mix).max(0).argmax() / SR))
print('seam: last 5 ms rms %.4f, first 5 ms rms %.4f, jump %.4f' % (rms(mix[:, -220:]), rms(mix[:, :220]), np.abs(mix[:, 0] - mix[:, -1]).max()))
print('layer      ' + ' '.join('%4d' % a for a in range(0, 30, 3)))
for k, v in L.items():
    print(k.ljust(10), ' '.join('%4s' % (int(20 * np.log10(rms(v[:, a * SR:(a + 3) * SR]) * g)) if rms(v[:, a * SR:(a + 3) * SR]) > 1e-6 else '.') for a in range(0, 30, 3)))
w = wave.open(out, 'wb'); w.setnchannels(2); w.setsampwidth(2); w.setframerate(SR)
w.writeframes((np.clip(mix.T, -1, 1) * 32767).astype('<i2').tobytes()); w.close()
np.save(out[:-4] + '-layers.npy', np.array([np.abs(v).max(0).reshape(-1, 441)[:].max(1) * g if False else np.sqrt((v.mean(0)[:N // 441 * 441].reshape(-1, 441) ** 2).mean(1)) * g for v in L.values()]))
print(list(L))
