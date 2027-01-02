"""verify.py mix.wav out.png : levels, clipping, loop seam, hit points against the picture's clock and a spectrogram (I cannot hear)."""
import os, sys, wave, numpy as np
from PIL import Image, ImageDraw
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import pool as P
w = wave.open(sys.argv[1]); SR = w.getframerate(); x = np.frombuffer(w.readframes(w.getnframes()), '<i2').reshape(-1, 2).T / 32768.0
m = x.mean(0); print('length %.3f s  peak %.2f dBFS  clipped samples %d  rms %.1f dB' % (len(m) / SR, 20 * np.log10(np.abs(x).max()), (np.abs(x) > 0.999).sum(), 10 * np.log10((x ** 2).mean())))
print('seam: |last-first| sample %.5f ; rms last 100 ms %.5f, first 100 ms %.5f' % (np.abs(x[:, -1] - x[:, 0]).max(), np.sqrt((x[:, -4410:] ** 2).mean()), np.sqrt((x[:, :4410] ** 2).mean())))
print('rms per 2 s (dBFS): ' + ' '.join('%d' % (10 * np.log10((x[:, a * SR:(a + 2) * SR] ** 2).mean() + 1e-12)) for a in range(0, 34, 2)))
# onsets: the steepest rise of a 5 ms energy envelope within 60 ms of each switch time
X = np.fft.rfft(m); X[np.fft.rfftfreq(len(m), 1 / SR) < 1500] = 0; hf = np.fft.irfft(X, len(m))      # the click of each switch lives above 1.5 kHz
e = np.sqrt(np.convolve(hf ** 2, np.ones(220) / 220, 'same'))
def onset(t):
    a, b = int((t - 0.06) * SR), int((t + 0.06) * SR); d = e[a + 110:b] - e[a:b - 110]
    return (a + 110 + int(np.argmax(d))) / SR, 20 * np.log10(e[int(t * SR):int((t + 0.08) * SR)].max() + 1e-9), 20 * np.log10(e[int((t - 0.1) * SR):int((t - 0.02) * SR)].mean() + 1e-9)
for name, ts in (('row on ', [P.row_on(k) for k in range(P.NB)]), ('row off', [P.row_off(k) for k in range(P.NB)])):
    for k, t in enumerate(ts):
        o, after, before = onset(t)
        print('%s %d  switch %.3f s  sound rises at %.3f s (%+.0f ms)  level before %.0f dB, at the hit %.0f dB' % (name, k, t, o, (o - t) * 1000, before, after))
n = 2048; h = 441; win = np.hanning(n); fr = (len(m) - n) // h
S = np.abs(np.fft.rfft(np.stack([m[i * h:i * h + n] * win for i in range(fr)]), axis=1)) ** 2; f = np.fft.rfftfreq(n, 1 / SR)
for lo, hi in ((40, 80), (80, 130), (130, 400), (400, 2000), (2000, 12000)):
    v = 10 * np.log10(S[:, (f >= lo) & (f < hi)].sum(1) + 1e-12)
    print('band %5d-%5d Hz, per 2 s: ' % (lo, hi) + ' '.join('%4d' % v[int(a * 100):int((a + 2) * 100)].mean() for a in range(0, 33, 2)))
img = 10 * np.log10(S[:, :500].T[::-1] + 1e-10); img = np.clip((img - img.max() + 95) / 95, 0, 1)
im = Image.fromarray((img * 255).astype(np.uint8)).resize((1700, 500)); d = ImageDraw.Draw(im)
for s in range(0, 35): d.line((s * 50, 490, s * 50, 500), fill=255); d.text((s * 50 + 2, 478), str(s), fill=255)
im.save(sys.argv[2])
