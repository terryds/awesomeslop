"""margins of HAPPY (and all the words) in a 1080 wide picture, and the year, over time"""
import numpy as np, show, comp
s = show.S()
for t in np.arange(14.6, 21.01, 0.2):
    c = comp.Cam(t); P = show.drone_pos(t); col, inten, _ = show.drone_led(t)
    x, y, z = c.project(P)
    m = (s["line"] == 0) & (inten > 0.05)
    eb = float(np.mean(show.ease((t - s["tB"][m]) / show.TB)))
    print("%.1f HAPPY x %4.0f..%4.0f (left %4.0f right %4.0f) formed %.2f | all y %4.0f..%4.0f" % (t, x[m].min(), x[m].max(), x[m].min(), comp.W - x[m].max(), eb, y[inten > 0.05].min(), y[inten > 0.05].max()))
for t in np.arange(22, 28.01, 1.0):
    c = comp.Cam(t); P = show.drone_pos(t); col, inten, _ = show.drone_led(t)
    x, y, z = c.project(P); m = s["live"] & (inten > 0.05)
    print("%.1f 2027 x %4.0f..%4.0f y %4.0f..%4.0f" % (t, x[m].min(), x[m].max(), y[m].min(), y[m].max()))
