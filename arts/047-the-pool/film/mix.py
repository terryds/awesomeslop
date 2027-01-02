"""Sound for the pool, on the picture's clock (pool.py). numpy only.
    mix.py out.wav [gain]        the film: gain 3.0
The recordings are not in this folder: fetch them from the pages listed in ../README.md and cut the excerpts named below
(44.1 kHz, 16 bit, stereo; "srcA-Bs" in a file name = seconds A to B of the original) into wav/ next to this file.
Real recordings (PD / CC0, see ../README.md): door and lid thuds, relay and switch clicks, transformer hum, pool room tone,
lapping, drips, a splash. Computed: the hall's reverb (a synthetic impulse response). Synthesized: only the buzz of a
fluorescent ballast striking (no PD/CC0 recording of one exists)."""
import os, sys, wave
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import pool as P
SR = 44100; D = P.END; N = int(SR * D); W = os.path.join(HERE, 'wav', '')
rng = np.random.default_rng(48)
out = sys.argv[1]

def load(f, a=0.0, b=None, mono=False):
    w = wave.open(W + f); w.setpos(int(a * SR)); n = w.getnframes() - int(a * SR) if b is None else int((b - a) * SR)
    x = np.frombuffer(w.readframes(n), '<i2').reshape(-1, 2).T / 32768.0
    return x[:1].repeat(2, 0) if mono else x
def bp(x, lo, hi, soft=0.25):
    """Band-pass by FFT with soft (raised-cosine in log f) edges."""
    X = np.fft.rfft(x, axis=-1); f = np.fft.rfftfreq(x.shape[-1], 1 / SR) + 1e-9
    g = np.clip((np.log2(f / lo) + soft) / (2 * soft), 0, 1) * np.clip((np.log2(hi / f) + soft) / (2 * soft), 0, 1)
    return np.fft.irfft(X * (g * g * (3 - 2 * g)), x.shape[-1], axis=-1)
def env(*p): return np.interp(np.arange(N) / SR, [q[0] for q in p], [q[1] for q in p])
# the rough cut's clock -> the final film's (the path starts 1.4 m further in and runs a little faster; the hall goes dark from 27.5 s)
_OLD = [0, 1.6, 3, 6, 9, 12, 16, 18, 21.5, 23.5, 28.5, 29.6, 32.5, 34]; _NEW = [0, 1.4, 1.9, 4.8, 7.5, 10.5, 14.3, 16.3, 19.8, 21.6, 26.1, P.row_off(0), P.row_off(P.NB - 1), 34]
def tw(t): return float(np.interp(t, _OLD, _NEW))
def envw(*p): return env(*[(q[0] if q[0] <= 1.6 else tw(q[0]), q[1]) for q in p])
rms = lambda x: np.sqrt((x ** 2).mean()) + 1e-12
def add(o, x, t, g=1.0, pan=0.5):
    i = int(round(t * SR)); x = np.atleast_2d(x)
    if x.shape[0] == 1: x = np.concatenate([x * np.cos(pan * np.pi / 2), x * np.sin(pan * np.pi / 2)]) * 1.414
    elif pan != 0.5: x = x * np.array([[np.cos(pan * np.pi / 2)], [np.sin(pan * np.pi / 2)]]) * 1.414
    if i < 0: x = x[:, -i:]; i = 0
    n = min(x.shape[1], o.shape[1] - i)
    if n > 0: o[:, i:i + n] += g * x[:, :n]
def fade(x, a=0.003, b=0.05):
    n = x.shape[-1]; k = np.arange(n) / SR
    return x * np.clip(k / a, 0, 1) * np.clip((n / SR - k) / b, 0, 1)
def loop(x, xf=2.0):
    """Cut to the film's length so that the end would run into the start without a seam."""
    n = int(xf * SR); y = x[:, n:n + N].copy(); w = np.linspace(0, 1, n)
    y[:, -n:] = y[:, -n:] * np.sqrt(1 - w) + x[:, :n] * np.sqrt(w)
    return y
def slow(x, r):
    """Play a hit slower (r < 1): heavier, lower."""
    n = x.shape[-1]; return np.stack([np.interp(np.arange(0, n - 1, r), np.arange(n), c) for c in x])
def hit(f, t, dur=0.9, pre=0.012, lo=40, hi=9000, r=1.0):
    """One event cut out of a recording: starts a few ms before its measured onset, peak set to 1."""
    x = fade(bp(load(f, t - pre, t + dur), lo, hi), 0.002, dur * 0.4)
    if r != 1.0: x = slow(x, r)
    return x / np.abs(x).max()

# ---- the room itself (computed): the impulse response of a long tiled hall over water
def hall_ir(rt=3.6, pre=0.022, seed=1):
    r = np.random.default_rng(seed); n = int((rt * 1.25) * SR); t = np.arange(n) / SR
    ir = np.zeros((2, n))
    for lo_, hi_, k in ((60, 250, 1.15), (250, 1000, 1.0), (1000, 3000, 0.72), (3000, 9000, 0.42)):   # highs die sooner on water and air
        ir += bp(r.normal(size=(2, n)), lo_, hi_) * np.exp(-6.91 * t / (rt * k)) * (1.0 if lo_ < 3000 else 0.6)
    ir *= np.clip(t / 0.03, 0, 1) ** 0.5                                            # the diffuse field builds up
    ir /= np.abs(ir).max()
    for d, g, pn in ((0.031, 0.55, 0.3), (0.058, 0.45, 0.7), (0.097, 0.36, 0.45), (0.171, 0.30, 0.55), (0.262, 0.2, 0.4)):   # slaps off the near walls, then the far end
        i = int(d * SR); ir[0, i] += g * np.cos(pn * np.pi / 2) * 1.6; ir[1, i] += g * np.sin(pn * np.pi / 2) * 1.6
    i = int(pre * SR)
    ir /= np.sqrt((ir ** 2).sum(1, keepdims=True))                                    # unit energy: wet(x, 1) is as loud as x
    return np.concatenate([np.zeros((2, i)), ir], 1)
def conv(x, ir):
    n = x.shape[1] + ir.shape[1]; m = 1 << (n - 1).bit_length()
    return np.fft.irfft(np.fft.rfft(x, m) * np.fft.rfft(ir, m), m)[:, :n]
IR = hall_ir()
def wet(dry_bus, amount=1.0):
    y = conv(dry_bus, IR)[:, :dry_bus.shape[1]]
    return y * amount

L = {}
on = [P.row_on(k) for k in range(P.NB)]; off = [P.row_off(k) for k in range(P.NB)]
r_on = [P.room_on(i) for i in range(len(P.ROOMS))]; r_off = sorted({round(P.room_off(i), 3) for i in range(len(P.ROOMS))})
assert abs(P.lights_on(r_on[0] + 0.001)[P.ROOMS[0]] - 1.45) < 0.05 and P.lights_on(r_off[0] + 0.01)[P.ROOMS[0]] < 0.02, "pool.py's room switch times moved"

# ---- 1 the switchgear (real hits): each row comes on with a heavy clunk somewhere in the wall and a relay click at the tubes
THUD = [('clunk_E_door_open_close_full.wav', 6.96, 0.86), ('clunk_C_springlocked_cellar_door_src3.5-7.5s.wav', 0.42, 0.9), ('clunk_B_metal_door_close_and_lock_full.wav', 3.10, 0.84),
        ('clunk_C_springlocked_cellar_door_src3.5-7.5s.wav', 3.14, 0.88), ('clunk_A_dumpster_lid_slam_full.wav', 0.92, 0.8), ('clunk_E_door_open_close_full.wav', 4.49, 0.84),
        ('clunk_B_metal_door_close_and_lock_full.wav', 8.98, 0.86), ('clunk_A_dumpster_lid_slam_full.wav', 4.06, 0.82)]
thud = [hit(f, t, 0.28, lo=45, hi=5000, r=r) for f, t, r in THUD]                   # played 15 % slower: heavier
SW = [1.11, 2.24, 4.18, 5.46, 7.62, 8.58]
click = [hit('clunk_F_lamp_switch_clicks_full.wav', t, 0.08, pre=0.004, lo=500, hi=12000) for t in SW]
relay = hit('clunk_G_heating_relay_click_full.wav', 1.15, 0.12, pre=0.004, lo=400, hi=12000)
pling = hit('strike_A_pling_buzz_teck_full.wav', 0.06, 0.08, pre=0.004, lo=700, hi=12000)
teck = hit('strike_A_pling_buzz_teck_full.wav', 2.37, 0.1, pre=0.004, lo=300, hi=10000)
def ballast(dur=0.34):
    """SYNTHESIZED: a fluorescent ballast striking: two or three stuttering bursts of 100 Hz buzz, the last one holding."""
    n = int(dur * SR); t = np.arange(n) / SR
    saw = sum(np.sin(2 * np.pi * 100 * h * t + rng.uniform(0, 6.3)) / h ** 0.8 for h in range(1, 40))
    gate = ((t < 0.035) | ((t > 0.075) & (t < 0.12)) | (t > 0.17)) * 1.0
    gate = np.convolve(gate, np.hanning(200) / np.hanning(200).sum(), 'same')
    x = saw * gate * np.exp(-np.maximum(t - 0.17, 0) / 0.07)
    return bp(x[None], 90, 6000)[0] / np.abs(x).max()
dry = np.zeros((2, N + SR)); rev = np.zeros((2, N + SR))
for k in range(P.NB):                                                               # on: the rows race away from us, each a little further and wetter
    if k > 0 and on[k] == on[k - 1]: continue                                       # rows on one switch: one clunk
    far = k / (P.NB - 1); g = 1.0 - 0.45 * far; pan = 0.5 + 0.12 * (-1) ** k
    if k == 0: g = 1.2                                                              # the first strike: the rows over our heads and the first one we see
    add(dry, thud[k], on[k], 1.0 * g * (1 - 0.35 * far), pan); add(rev, thud[k], on[k], 1.0 * g, pan)
    add(dry, click[k % 6], on[k] + 0.004, 0.55 * g * (1 - 0.4 * far), 1 - pan); add(rev, click[k % 6], on[k] + 0.004, 0.35 * g, 1 - pan)
    add(dry, pling, on[k] + 0.03, 0.14 * g * (1 - 0.7 * far), pan); add(rev, pling, on[k] + 0.03, 0.2 * g, pan)
    b = ballast(); add(dry, b, on[k] + 0.012, 0.10 * g * (1 - 0.6 * far), pan); add(rev, b, on[k] + 0.012, 0.16 * g, pan)
for i, t in enumerate(r_on):                                                        # the side rooms follow, further off: relays only
    add(rev, relay, t, 0.35, 0.75); add(rev, thud[(i + 3) % 8], t, 0.22, 0.75)
for i, t in enumerate(r_off):                                                       # the rooms behind us go dark first: dull, through the doorway
    x = bp(thud[(i + 5) % 8], 45, 700); add(rev, x, t, 0.3, 0.35); add(dry, x, t, 0.07, 0.35)
for k in range(P.NB):                                                               # off: the dark comes up the hall towards us
    near = k / (P.NB - 1); g = 0.5 + 0.5 * near; pan = 0.35 + 0.1 * (-1) ** k
    if k == P.NB - 1: g, pan = 1.15, 0.5                                            # the last row, right over our heads
    x = thud[(2, 3, 4, 5, 7, 1, 4, 0)[k]]
    add(dry, x, off[k], 1.0 * g * (0.4 + 0.6 * near), pan); add(rev, x, off[k], 1.0 * g, pan)
    add(dry, teck, off[k] + 0.003, 0.5 * g * (0.4 + 0.6 * near), 1 - pan); add(rev, teck, off[k] + 0.003, 0.35 * g, 1 - pan)
    add(dry, relay, off[k], 0.4 * g * (0.4 + 0.6 * near), pan); add(rev, relay, off[k], 0.3 * g, pan)
L['clunks'] = (dry * 0.5)[:, :N]
L['clunk echo'] = wet(rev * 0.5, 0.5)[:, :N]

# ---- 2 mains hum (real: a transformer's 100 Hz hum, and real fluorescent tubes buzzing): it grows with every row and dies with it
lit = np.zeros(N); t_ = np.arange(N) / SR
for k in range(P.NB): lit += ((t_ >= on[k]) & (t_ < off[k])) / P.NB
lit = np.convolve(lit, np.hanning(1764) / np.hanning(1764).sum(), 'same')            # 40 ms: a step, not a click
h1 = bp(load('hum_A_transformer_100hz_weisswasser_src10-32s.wav'), 85, 800); h1 = np.concatenate([h1, h1[:, ::-1]], 1)[:, :N + 2 * SR]; h1 = loop(h1)
h2 = bp(load('hum_D_fluorescent_lamps_buzz_caixaforum_src85-107s.wav'), 90, 750); h2 = np.concatenate([h2, h2[:, ::-1]], 1)[:, :N + 2 * SR]; h2 = loop(h2)
place = envw((0, 1), (16.5, 1), (18, 0.45), (22, 0.45), (23.5, 0.8), (28.5, 0.8), (29.5, 1), (D, 1))     # the shaft has no tubes: the hum falls behind
L['hum'] = (h1 / rms(h1) * 0.012 + h2 / rms(h2) * 0.008) * lit * place

# ---- 3 the room (real: an empty public swimming hall, ventilation and quiet water); it is there while there is light to see it by
tn = loop(bp(load('tone_A_empty_swimhall_munstertherme_src100-136s.wav'), 70, 7000))
awake = envw((0, 0), (0.1, 0), (0.5, 0.5), (1.6, 1), (16.5, 1), (18, 1.25), (22, 1.25), (23.5, 0.9), (29.6, 0.9), (31.5, 0.55), (32.6, 0.45), (33.3, 0.0), (D, 0))
L['room'] = tn / rms(tn) * 0.017 * awake

# ---- 4 water (real): lapping in a hollow, and now and then a small slap under the pool's edge
lp = bp(load('lap_B_rock_crevice_holsvik_src2-32s.wav'), 180, 4500); lp = loop(np.concatenate([lp, lp[:, ::-1]], 1)[:, :N + 2 * SR])
near_water = envw((0, 0), (0.3, 0), (1.5, 0.7), (6, 0.8), (9, 1.1), (11, 1.0), (16, 0.8), (18, 1.2), (22, 1.2), (24, 1.0), (29, 0.9), (32.6, 0.7), (33.4, 0), (D, 0))
L['lapping'] = lp / rms(lp) * 0.011 * near_water
sl = np.zeros((2, N + SR)); la = bp(load('lap_A_pool_overflow_edge_src0-32s.wav'), 200, 8000)
for src, t, g, pan in ((8.04, 4.3, 0.8, 0.7), (9.92, 9.6, 1.0, 0.72), (17.19, 14.4, 0.7, 0.3), (8.04, 20.1, 0.9, 0.6), (9.92, 25.9, 0.8, 0.25), (17.19, 28.3, 0.6, 0.6)):
    x = fade(la[:, int((src - 0.05) * SR):int((src + 0.7) * SR)], 0.02, 0.3); add(sl, x / np.abs(x).max(), tw(t), g, pan)
L['slaps'] = (sl * 0.25 + wet(sl * 0.25, 0.7))[:, :N]

# ---- 5 single drips (real: drips falling in a well), each left to ring in the hall
dr = np.zeros((2, N + SR)); da = load('drip_A_well_adomyne_src76-104s.wav')
for src, t, g, pan in ((1.59, 3.2, 0.7, 0.3), (5.43, 7.9, 0.6, 0.7), (10.49, 12.3, 0.9, 0.65), (18.96, 15.6, 0.8, 0.7), (20.29, 18.4, 1.0, 0.4), (25.26, 19.9, 0.7, 0.6),
                         (6.64, 22.3, 0.9, 0.35), (27.39, 26.8, 0.7, 0.3), (1.59, 31.3, 0.6, 0.6)):
    x = fade(bp(da[:, int((src - 0.02) * SR):int((src + 0.5) * SR)], 300, 10000), 0.004, 0.25); add(dr, x / np.abs(x).max(), tw(t), g, pan)
L['drips'] = (dr * 0.17 + wet(dr * 0.17, 1.2))[:, :N]

# ---- 6 a splash, far off, with nobody there (real: one splash in a bathtub, heard only through the hall)
sp = np.zeros((2, N + SR)); x = fade(bp(load('splash_A_bathtub_splashes_src0-35s.wav', 25.0, 26.6), 120, 2200), 0.01, 0.6); x /= np.abs(x).max()
T_SPLASH = tw(21.9)
add(sp, x, T_SPLASH, 1.0, 0.72)
L['splash'] = (sp * 0.008 + wet(sp * 0.04, 1.0))[:, :N]

mix = sum(L.values())
mix *= env((0, 1), (off[-1] + 0.3, 1), (D - 0.1, 0.0), (D, 0))                                    # the last tail dies into silence before the loop
# ---- level: one fixed gain and a look-ahead limiter that only touches the few peaks above -3 dB
G = float(sys.argv[2]) if len(sys.argv) > 2 else 1.0; THR = 10 ** (-3.1 / 20)
mix = mix * G
blk = 44; nb = N // blk; pk = np.abs(mix[:, :nb * blk]).max(0).reshape(nb, blk).max(1)
pk = np.max(np.stack([np.roll(pk, k) for k in range(-4, 5)]), 0)
pk = np.convolve(np.pad(pk, 6, mode='edge'), np.hanning(13) / np.hanning(13).sum(), 'valid')
gr = np.minimum(1.0, THR / np.maximum(pk, 1e-9)); gr = np.interp(np.arange(N), (np.arange(nb) + 0.5) * blk, gr)
mix = mix * gr; mix = np.clip(mix, -THR * 1.02, THR * 1.02)
print('gain %.2f  limiter: %.1f%% of the time, deepest %.1f dB  peak %.1f dB at %.2f s' % (G, 100 * (gr < 0.98).mean(), 20 * np.log10(gr.min()), 20 * np.log10(np.abs(mix).max()), np.abs(mix).max(0).argmax() / SR))
print('seam: last 50 ms rms %.5f, first 50 ms rms %.5f' % (rms(mix[:, -2205:]), rms(mix[:, :2205])))
print('layer        ' + ' '.join('%4d' % a for a in range(0, 34, 2)))
for k, v in L.items():
    print(k.ljust(12), ' '.join('%4s' % (int(20 * np.log10(rms(v[:, a * SR:(a + 2) * SR]) * G)) if rms(v[:, a * SR:(a + 2) * SR]) > 1e-6 else '.') for a in range(0, 34, 2)))
w = wave.open(out, 'wb'); w.setnchannels(2); w.setsampwidth(2); w.setframerate(SR)
w.writeframes((np.clip(mix.T, -1, 1) * 32767).astype('<i2').tobytes()); w.close()
