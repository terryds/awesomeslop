"""The numpy layer: sky, hills, city, water, every far light, fireworks, glow, and the final grade.
The blender layer (near drones, deck) is laid in between, from the same camera.
usage: comp.py T out.png [blender_prefix]      (COMP_SCALE=0.5 renders 540x960)"""
import math, os, sys, time
import numpy as np
from PIL import Image, ImageDraw
from scipy import ndimage, signal
import show

SC = float(os.environ.get("COMP_SCALE", 1.0))
W, H = int(round(1080 * SC)), int(round(1920 * SC))
RB = 48.0            # drones nearer than this also have a body in the blender layer (it shrinks away over the last metres)
RB_FADE = 12.0
LED_E = 8.0          # radiance of a lit dome (the blender material uses the same number)
LED_A = math.pi * 0.027 ** 2
EXPO = 1.0
SHUTTER = 1.0 / 60   # motion blur: the lights are drawn along where they go in this time
BL_GAIN = 1.0


class Cam:
    def __init__(s, t):
        s.pos, s.tgt, vfov, s.fstop, s.focus = show.camera(t)
        s.roll = show.cam_roll(t)
        s.r, s.u, s.f = show.cam_basis(s.pos, s.tgt, s.roll)
        s.F = (H / 2) / math.tan(math.radians(vfov / 2))
        s.ap = (0.018 / math.tan(math.radians(vfov / 2))) / (2 * s.fstop)   # aperture radius, metres

    def project(s, P):
        d = P - s.pos
        z = d @ s.f
        zz = np.where(z > 1e-3, z, 1e-3)
        return W / 2 + s.F * (d @ s.r) / zz, H / 2 - s.F * (d @ s.u) / zz, z

    def coc(s, z):
        """radius of the blur disc in pixels for something z metres away"""
        return s.F * s.ap * np.abs(z - s.focus) / (np.maximum(z, 1e-3) * s.focus)

    def rays(s):
        x = (np.arange(W) + 0.5 - W / 2) / s.F
        y = (H / 2 - np.arange(H) - 0.5) / s.F
        d = s.f[None, None, :] + x[None, :, None] * s.r[None, None, :] + y[:, None, None] * s.u[None, None, :]
        return (d / np.linalg.norm(d, axis=2, keepdims=True)).astype(np.float32)


# ---------------------------------------------------------------- noise
_rng = np.random.default_rng(5)
_NZ = _rng.random((256, 256)).astype(np.float32)


def vnoise(u, v):
    u0, v0 = np.floor(u).astype(int), np.floor(v).astype(int)
    fu, fv = u - u0, v - v0
    fu, fv = fu * fu * (3 - 2 * fu), fv * fv * (3 - 2 * fv)
    a = _NZ[v0 % 256, u0 % 256]; b = _NZ[v0 % 256, (u0 + 1) % 256]
    c = _NZ[(v0 + 1) % 256, u0 % 256]; d = _NZ[(v0 + 1) % 256, (u0 + 1) % 256]
    return (a * (1 - fu) + b * fu) * (1 - fv) + (c * (1 - fu) + d * fu) * fv


def fbm(u, v, oct=4):
    s, a, tot = 0.0, 1.0, 0.0
    for i in range(oct):
        s = s + a * vnoise(u * 2 ** i + 17 * i, v * 2 ** i + 31 * i)
        tot += a
        a *= 0.5
    return s / tot


# ---------------------------------------------------------------- sky
ZEN = np.array([0.005, 0.012, 0.050], np.float32)
HOR = np.array([0.024, 0.045, 0.115], np.float32)
GLOW = np.array([0.20, 0.13, 0.09], np.float32)


def sky(d, clouds=True, want_n=False):
    """d: (...,3) unit directions. Deep blue above, lighter and warmer where the city is."""
    e = np.abs(d[..., 2])
    az = d[..., 1] / np.maximum(np.sqrt(d[..., 0] ** 2 + d[..., 1] ** 2), 1e-4)      # 1 towards the city
    k = np.exp(-e / 0.30)[..., None]
    c = ZEN * (1 - k) + HOR * k
    g = (np.exp(-e / 0.085) * (0.25 + 0.75 * np.clip(az, 0, 1) ** 2))[..., None]
    c = c + GLOW * g * 0.55
    n = None
    if clouds:
        q = 1.0 / (e + 0.12)
        n = fbm(d[..., 0] * q * 1.3 + 40, d[..., 1] * q * 0.5 + 10)
        n = np.clip((n - 0.5) * 3.2, 0, 1)[..., None] * np.exp(-e / 0.5)[..., None]
        c = c + n * (HOR * 0.5 + GLOW * g * 0.8)
    return (c, n) if want_n else c


# ---------------------------------------------------------------- lights
def splat(buf, px, py, col):
    x0 = np.floor(px - 0.5).astype(int); y0 = np.floor(py - 0.5).astype(int)
    fx = px - 0.5 - x0; fy = py - 0.5 - y0
    for dx, dy, w in ((0, 0, (1 - fx) * (1 - fy)), (1, 0, fx * (1 - fy)), (0, 1, (1 - fx) * fy), (1, 1, fx * fy)):
        x, y = x0 + dx, y0 + dy
        m = (x >= 0) & (x < W) & (y >= 0) & (y < H)
        idx = y[m] * W + x[m]
        for c in range(3):
            buf[..., c] += np.bincount(idx, col[m, c] * w[m], minlength=W * H).reshape(H, W)


def disc(r):
    n = int(math.ceil(r)) + 1
    y, x = np.mgrid[-n:n + 1, -n:n + 1]
    d = np.sqrt(x * x + y * y)
    k = np.clip(r + 0.5 - d, 0, 1) * (0.8 + 0.35 * (d / max(r, 1)) ** 4)      # a slightly brighter rim, like a real lens
    return (k / k.sum()).astype(np.float32)


def conv_disc(img, r):
    """defocus, with the picture continued past its edges (no dark border)"""
    k = disc(r)
    n = k.shape[0] // 2
    p = np.pad(img, ((n, n), (n, n), (0, 0)), mode="edge")
    return np.stack([signal.fftconvolve(p[..., c], k, mode="same")[n:-n, n:-n] for c in range(3)], 2)


def draw_points(px, py, flux, rad, mask_fn=None, depth=None):
    """px, py: pixels; flux: (n,3) summed radiance; rad: blur radius in px. Returns an (H,W,3) light buffer."""
    out = np.zeros((H, W, 3), np.float32)
    m = (px > -80) & (px < W + 80) & (py > -80) & (py < H + 80) & (flux.max(1) > 1e-6)
    px, py, flux, rad = px[m], py[m], flux[m], rad[m]
    depth = depth[m] if depth is not None else None
    if len(px) == 0:
        return out
    small = rad < 1.3
    if small.any():
        b = np.zeros((H, W, 3), np.float32)
        f = flux[small]
        if mask_fn is not None:
            f = f * mask_fn(px[small], py[small], depth[small])[:, None]
        splat(b, px[small], py[small], f)
        out += ndimage.gaussian_filter(b, (0.85, 0.85, 0))
    big = ~small
    if big.any():
        lr = np.log(rad[big]) / math.log(1.22)
        bins = np.round(lr).astype(int)
        for bn in np.unique(bins):
            s = np.where(big)[0][bins == bn]
            r = 1.22 ** bn
            b = np.zeros((H, W, 3), np.float32)
            splat(b, px[s], py[s], flux[s])
            if r <= 2.2:
                lay = ndimage.gaussian_filter(b, (r * 0.72, r * 0.72, 0))
            else:
                k = disc(r)
                lay = np.stack([signal.fftconvolve(b[..., c], k, mode="same") for c in range(3)], 2)
            if mask_fn is not None:
                lay = lay * mask_fn(None, None, float(depth[s].min()))[..., None]
            out += lay
    return np.maximum(out, 0)


def streaks(c0, c1, P0, P1, flux, rad=None, extra=None, kmax=14):
    """points that move from P0 (seen by camera c0) to P1 (camera c1) while the shutter is open: each becomes a short
    row of samples. Returns px, py, flux, rad, depth (+ extra repeated)."""
    x0, y0, z0 = c0.project(P0)
    x1, y1, z1 = c1.project(P1)
    ok = (z0 > 0.3) & (z1 > 0.3)
    x0, y0, x1, y1, z0, z1, flux = x0[ok], y0[ok], x1[ok], y1[ok], z0[ok], z1[ok], flux[ok]
    rad = np.full(len(x0), 0.5) if rad is None else rad[ok]
    L = np.hypot(x1 - x0, y1 - y0)
    on = (x0 > -50) & (x0 < W + 50) & (y0 > -50) & (y0 < H + 50) & (flux.max(1) > 1e-6)
    K = int(np.clip(math.ceil(np.percentile(L[on], 99) / 1.6), 1, kmax)) if on.any() else 1
    f = (np.arange(K) + 0.5) / K
    px = (x0[None, :] + (x1 - x0)[None, :] * f[:, None]).ravel()
    py = (y0[None, :] + (y1 - y0)[None, :] * f[:, None]).ravel()
    fl = np.tile(flux / K, (K, 1))
    rr = np.tile(np.maximum(rad, np.where(L > 3.0 * K, L / K * 0.45, 0)), K)
    out = [px, py, fl, rr, np.tile((z0 + z1) / 2, K)]
    if extra is not None:
        out.append(np.tile(extra[ok], K))
    return out


# ---------------------------------------------------------------- water
_wr = np.random.default_rng(9)
_NW = 44
WAVE_CUT = 3.0       # a wave fades out before it is this many times finer than what a pixel can hold: no woven pattern far out
_WL = np.exp(np.linspace(math.log(0.5), math.log(26.0), _NW)) * _wr.uniform(0.9, 1.1, _NW)   # wavelengths, metres
_WD = -math.pi / 2 + _wr.normal(0, 0.62, _NW)                              # a breeze off the city, crests of every length and many headings: no grid
_WK = np.stack([np.cos(_WD), np.sin(_WD)], 1) * (2 * math.pi / _WL)[:, None]
_WO = np.sqrt(9.81 * 2 * math.pi / _WL) * 0.55                             # a little slower than deep-water waves
_WP = _wr.uniform(0, 2 * math.pi, _NW)
_WA = _wr.uniform(0.6, 1.4, _NW)


def water_shimmer(cam, rays, tz, t, y0):
    """the water's surface as the camera sees it: many small waves in world space (so they crowd together towards the
    horizon by themselves), each faded out where it gets smaller than a pixel. Returns for rows y0.. : n and n2 (two
    independent fields, zero mean, unit variance where all waves resolve) and the resolved share of the variance."""
    r = rays[y0:]
    tz = tz[y0:]
    wx = (cam.pos[0] + r[..., 0] * tz).astype(np.float32)
    wy = (cam.pos[1] + r[..., 1] * tz).astype(np.float32)
    wx, wy = wx + 4.0 * np.sin(wy / 31.0 + 1.3) + 2.0 * np.sin(wx / 13.0 + wy / 47.0), wy + 3.0 * np.sin(wx / 23.0 + 0.4)   # nothing repeats
    hn = np.maximum(np.hypot(r[..., 0], r[..., 1]), 1e-4)
    vx, vy = r[..., 0] / hn, r[..., 1] / hn
    fd = (tz * tz / (cam.F * max(cam.pos[2], 0.5))).astype(np.float32)        # metres a pixel covers along the view
    fl = (tz / cam.F).astype(np.float32)                                    # and across it
    n = np.zeros(wx.shape, np.float32)
    n2 = np.zeros(wx.shape, np.float32)
    var = np.zeros(wx.shape, np.float32)
    for i in range(_NW):
        kx, ky = float(_WK[i, 0]), float(_WK[i, 1])
        kp = kx * vx + ky * vy
        kq = -kx * vy + ky * vx
        att = np.exp(-0.5 * ((kp * fd * WAVE_CUT) ** 2 + (kq * fl * WAVE_CUT) ** 2)).astype(np.float32)
        ph = kx * wx + ky * wy - float(_WO[i]) * t + float(_WP[i])
        n += float(_WA[i]) * att * np.cos(ph)
        n2 += float(_WA[i]) * att * np.sin(ph * 0.83 + 1.0 + i)
        var += (float(_WA[i]) ** 2 * 0.5) * att * att
    tot = float((_WA ** 2).sum() * 0.5)
    return n / math.sqrt(tot), n2 / math.sqrt(tot), var / tot


def reflect(rb, cam):
    """a light's image in the water: drawn out downwards, towards the camera, and spread sideways"""
    L = 0.045 * cam.F
    a = math.exp(-1.0 / L)
    lo = signal.lfilter([1 - a], [1, -a], rb, axis=0)
    L2 = 0.012 * cam.F
    a2 = math.exp(-1.0 / L2)
    up = signal.lfilter([1 - a2], [1, -a2], rb[::-1], axis=0)[::-1]
    s = 0.62 * lo + 0.38 * up
    return ndimage.gaussian_filter(s, (2.0 * SC, 3.6 * SC, 0))


# ---------------------------------------------------------------- the frame
def poly_px(cam, pts):
    qx, qy, qz = cam.project(pts)
    if qz.min() < 1:
        return None
    return [(float(a), float(b)) for a, b in zip(qx, qy)]


_DK = None


def deck_far(cam):
    """the launch deck seen from the air: its painted pads and rings, laid into the picture in perspective.
    Returns (rgb linear, alpha) or None."""
    global _DK
    if _DK is None:
        p = os.path.join(show.CACHE, "deck.png")
        if os.path.exists(p):
            im = Image.open(p).convert("RGB")
            _DK = [im.reduce(k) for k in (2, 4, 8, 16, 32)]
        else:
            _DK = []
    x0, x1, y0, y1 = show.DECK
    dz = show.DECK_Z
    qx, qy, qz = cam.project(np.array([[x0, y1, dz], [x1, y1, dz], [x1, y0, dz], [x0, y0, dz]], float))
    if qz.min() < 1 or not _DK:
        return None
    wpx = max(abs(qx[2] - qx[3]), abs(qx[1] - qx[0]), 8.0)
    tex = _DK[-1]
    for m in _DK:
        if m.width <= 2.0 * wpx or m is _DK[-1]:
            tex = m
            break
    tw, th = tex.size
    src = [(0, 0), (tw, 0), (tw, th), (0, th)]
    Am, bv = [], []
    for (u, v), X, Y in zip(src, qx, qy):
        Am.append([X, Y, 1, 0, 0, 0, -u * X, -u * Y]); bv.append(u)
        Am.append([0, 0, 0, X, Y, 1, -v * X, -v * Y]); bv.append(v)
    try:
        co = np.linalg.solve(np.array(Am, float), np.array(bv, float))
    except np.linalg.LinAlgError:
        return None
    rgb = np.asarray(tex.transform((W, H), Image.PERSPECTIVE, tuple(co), Image.BILINEAR), np.float32) / 255
    al = np.asarray(Image.new("L", tex.size, 255).transform((W, H), Image.PERSPECTIVE, tuple(co), Image.BILINEAR), np.float32) / 255
    return rgb ** 2.2 * 2.6 + 0.010, al[..., None]


def blender_wanted(t):
    """is anything near enough for the blender layer, and is the deck in it"""
    c = show.camera(t)[0]
    d = np.linalg.norm(show.drone_pos(t) - c, axis=1)
    return bool(d.min() < RB), bool(c[2] < 60 and show.deck_visible(t))


def breathe(t):
    """the exposure is never perfectly steady (every sine fits the loop)"""
    w = 2 * math.pi / show.DUR
    return 1.0 + 0.03 * math.sin(3 * w * t + 1.0) + 0.018 * math.sin(7 * w * t + 2.2) + 0.008 * math.sin(41 * w * t)


def grain(t, out):
    """film grain: a little clumped, the same in all three colours mostly, strongest in the dark middle tones"""
    rng = np.random.default_rng(int(round(t * 1000)) + 77)
    g = ndimage.gaussian_filter(rng.normal(0, 1, (H, W)).astype(np.float32), 0.45 * max(SC, 0.6))
    g /= g.std()
    c = rng.normal(0, 1, (H, W, 3)).astype(np.float32)
    lum = out.mean(2)
    amp = 0.003 + 0.012 * np.sqrt(np.clip(lum, 0, 1)) * (1 - 0.6 * np.clip(lum, 0, 1))
    return (g[..., None] * 0.85 + c * 0.35) * amp[..., None]


def render(t, bl=None, quiet=False):
    t0 = time.time()
    A = show.ambient(t)
    cam = Cam(t)
    h = SHUTTER / 2
    ca, cb = Cam(max(t - h, 0.0)), Cam(min(t + h, show.DUR))
    ta, tb = max(t - h, 0.0), min(t + h, show.DUR)
    rays = cam.rays()
    hr = H / 2 + cam.F * cam.f[2] / math.hypot(cam.f[0], cam.f[1])        # the horizon's row at the frame centre
    coc_inf = float(cam.coc(1e6))
    use_bl = bl is not None
    bl_deck = use_bl and cam.pos[2] < 60
    deck_on = show.deck_visible(t)

    # --- sky
    img, cloud = sky(rays, want_n=True)
    star_rng = np.random.default_rng(3)
    sd = star_rng.normal(size=(2500, 3)); sd[:, 2] = np.abs(sd[:, 2]) + 0.05
    sd /= np.linalg.norm(sd, axis=1, keepdims=True)
    sf = (star_rng.random(2500) ** 6 * 0.5 + 0.02)[:, None] * np.array([0.8, 0.9, 1.0]) * np.clip(sd[:, 2:3] * 3, 0, 1)
    far = [streaks(ca, cb, ca.pos + sd * 1e5, cb.pos + sd * 1e5, sf)[:3]]

    # --- water and land below the horizon
    below = rays[..., 2] < -1e-4
    tz = np.where(below, cam.pos[2] / np.maximum(-rays[..., 2], 1e-4), 0).astype(np.float32)
    wy = cam.pos[1] + rays[..., 1] * tz
    water = below & (wy < 1492)
    mir = rays.copy(); mir[..., 2] *= -1
    wcol = sky(mir, clouds=False) * 0.22 + np.array([0.002, 0.005, 0.012], np.float32)
    img = np.where(water[..., None], wcol, img)
    land = below & ~water
    kl = (1 - np.exp(-np.clip(wy - 1492, 0, None) / 3000.0))[..., None]
    lcol = np.array([0.010, 0.012, 0.020], np.float32) * (1 - kl) + (HOR * 0.75 + GLOW * 0.10) * kl
    img = np.where(land[..., None], lcol, img)

    # --- hills and city: silhouettes far to near, an id for every pixel so windows know what hides them
    c = show.city()
    S2 = 2
    lay = Image.new("RGB", (W * S2, H * S2), (0, 0, 0)); am = Image.new("L", (W * S2, H * S2), 0); idb = Image.new("I", (W, H), 0)
    dl, da, di = ImageDraw.Draw(lay), ImageDraw.Draw(am), ImageDraw.Draw(idb)
    for i, (y, hz, pts) in enumerate(c["polys"]):
        P = np.stack([pts[:, 0], np.full(len(pts), y), pts[:, 1]], 1)
        qx, qy, qz = cam.project(P)
        if qz.min() < 1 or qx.max() < -50 or qx.min() > W + 50:
            continue
        col = np.array([0.006, 0.008, 0.016]) * (1 - min(hz, 1)) + np.array([0.016, 0.024, 0.05]) * hz
        dl.polygon([(float(a) * S2, float(b) * S2) for a, b in zip(qx, qy)], fill=tuple(int(min(v * 2550, 255)) for v in col))
        da.polygon([(float(a) * S2, float(b) * S2) for a, b in zip(qx, qy)], fill=255)
        di.polygon([(float(a), float(b)) for a, b in zip(qx, qy)], fill=i + 1)
    a = (np.asarray(am.reduce(S2), np.float32) / 255)[..., None]
    img = img * (1 - a) + np.asarray(lay.reduce(S2), np.float32) / 2550 * a
    idb = np.asarray(idb)
    img = img * A
    wp, wc, wb = c["wp"], c["wc"], c["wb"]
    cx_, cy_, cz_ = cam.project(wp)
    inside = (cz_ > 1) & (cx_ >= 0) & (cx_ < W) & (cy_ >= 0) & (cy_ < H)
    ids = np.zeros(len(wp), int)
    ids[inside] = idb[np.clip(cy_[inside].astype(int), 0, H - 1), np.clip(cx_[inside].astype(int), 0, W - 1)]
    vis = inside & ((wb == -1) | (ids == wb + 1) | ((wb == -2) & (ids <= 1)))
    blink = np.where(wc[:, 0] > 9.0, 0.5 + 0.5 * math.sin(t * 4.0), 1.0)[:, None]
    wfl = wc * blink * A * 0.7
    q = streaks(ca, cb, wp[vis], wp[vis], wfl[vis] * (cam.F / cz_[vis][:, None]) ** 2)
    far.append(q[:3])
    q = streaks(ca, cb, wp[vis] * np.array([1, 1, -1.0]), wp[vis] * np.array([1, 1, -1.0]), wfl[vis] * (cam.F / cz_[vis][:, None]) ** 2 * 0.55)
    refl = [q[:3]]

    # --- the launch barge from afar: a lit platform with lamps along its edge (near, the deck is blender's)
    x0, x1, y0, y1 = show.DECK
    dz = show.DECK_Z
    if not bl_deck and deck_on:
        lays = Image.new("L", (W, H), 0); ds = ImageDraw.Draw(lays)
        for quad in ([[x0, y0, 0], [x1, y0, 0], [x1, y0, dz], [x0, y0, dz]], [[x0, y0, 0], [x0, y1, 0], [x0, y1, dz], [x0, y0, dz]],
                     [[x1, y0, 0], [x1, y1, 0], [x1, y1, dz], [x1, y0, dz]]):
            p = poly_px(cam, np.array(quad, float))
            if p:
                ds.polygon(p, fill=255)
        dk = deck_far(cam)
        if dk is not None:
            ad = dk[1]
            as_ = ndimage.gaussian_filter(np.asarray(lays, np.float32) / 255, 0.7 * SC)[..., None] * (1 - ad)
            img = img * (1 - ad - as_) + (dk[0] * ad + np.array([0.012, 0.013, 0.018], np.float32) * as_) * A
            water = water & ((ad + as_)[..., 0] < 0.5)
    lp, lc = show.deck_lamps()
    lz_ = cam.project(lp)[2]
    lfl = lc * (A if deck_on else 0.0) * (cam.F / np.maximum(lz_, 0.5)[:, None]) ** 2 * np.clip(lz_ / 30.0, 1, None)[:, None] ** 1.2
    lamp = streaks(ca, cb, lp, lp, lfl, cam.coc(np.maximum(lz_, 0.5)))
    refl.append(streaks(ca, cb, lp * np.array([1, 1, -1.0]), lp * np.array([1, 1, -1.0]), lfl * 0.5)[:3])

    # --- drones
    s = show.S()
    P = show.drone_pos(t)
    Pa, Pb = show.drone_pos(ta), show.drone_pos(tb)
    col, inten, standby = show.drone_led(t)
    dist = np.linalg.norm(P - cam.pos, axis=1)
    z = (P - cam.pos) @ cam.f
    boost = np.clip(dist / 60.0, 1, None) ** 1.6                # far lights hold up better than 1/d^2: glare, and the eye
    wgt = 0.45 * show.smooth(4.0, 12.0, dist) + 0.55 * show.smooth(15.0, 45.0, dist)   # up close the dome itself is in the blender layer
    dfl = col * (inten * LED_E * LED_A * wgt)[:, None] * (cam.F / np.maximum(z, 0.3)[:, None]) ** 2 * boost[:, None] * (1 + 1.0 * show.smooth(150, 250, dist))[:, None]
    drad = np.sqrt(cam.coc(np.maximum(z, 0.3)) ** 2 + (cam.F * 0.027 / np.maximum(z, 0.3)) ** 2)
    near = dist <= RB + 2 if use_bl else np.zeros(len(P), bool)
    off = np.zeros_like(P)
    if use_bl and near.any():
        yaw_, up_ = show.drone_pose(t)
        off[near] = -up_[near] * 0.05                              # the light hangs under the body
    lit = (inten > 0.003) & (z > 0.3)
    q = streaks(ca, cb, Pa[lit] * np.array([1, 1, -1.0]), Pb[lit] * np.array([1, 1, -1.0]), dfl[lit] / np.maximum(wgt[lit], 0.05)[:, None] * 0.42)
    refl.append(q[:3])
    m = lit & ~near
    dfar = streaks(ca, cb, Pa[m], Pb[m], dfl[m], np.maximum(drad[m], 0.8))
    tp, tw = show.hero_trail(t)                                 # the late drone drags its light behind it
    if len(tp):
        tx, ty, tz_ = cam.project(tp)
        dfar[0] = np.concatenate([dfar[0], tx]); dfar[1] = np.concatenate([dfar[1], ty])
        dfar[2] = np.vstack([dfar[2], dfl[0][None, :] * tw[:, None]]); dfar[3] = np.concatenate([dfar[3], np.full(len(tp), 0.9)])
    m = lit & near
    dnear = streaks(ca, cb, Pa[m] + off[m], Pb[m] + off[m], dfl[m], np.maximum(drad[m], 0.8), extra=dist[m]) if m.any() else None

    # --- fireworks
    fp, fc = show.fireworks(t)
    fire = None
    if len(fp):
        fz = (fp - cam.pos) @ cam.f
        ffl = fc * (cam.F / np.maximum(fz, 1)[:, None]) ** 2 * 5.0
        fire = streaks(ca, cb, fp, fp, ffl, kmax=6)
        refl.append(streaks(ca, cb, fp * np.array([1, 1, -1.0]), fp * np.array([1, 1, -1.0]), ffl * 0.6, kmax=4)[:3])

    # --- far lights and the background's focus
    fpx = np.concatenate([q[0] for q in far]); fpy = np.concatenate([q[1] for q in far]); ffx = np.vstack([q[2] for q in far])
    lights = draw_points(fpx, fpy, ffx, np.full(len(fpx), 0.5))
    if not use_bl:
        lights += draw_points(*lamp[:4])
    fglow = None
    if fire is not None:
        fl = draw_points(fire[0], fire[1], fire[2], np.full(len(fire[0]), 0.5))
        # burning stars light their own smoke, and the clouds above them
        q8 = fl[::8, ::8]
        g1 = ndimage.zoom(ndimage.gaussian_filter(q8, (7 * SC, 7 * SC, 0)), (H / q8.shape[0], W / q8.shape[1], 1), order=1)
        g2 = ndimage.zoom(ndimage.gaussian_filter(q8, (26 * SC, 26 * SC, 0)), (H / q8.shape[0], W / q8.shape[1], 1), order=1)
        puff = (0.55 + 0.9 * fbm(np.arange(W)[None, :] / (90.0 * SC) + t * 0.05, np.arange(H)[:, None] / (70.0 * SC), 3))[..., None]
        fglow = g1 * puff * 0.22 + g2 * (0.15 + 2.0 * cloud) * 0.30
        lights += fl + fglow * np.where(below, 0.0, 1.0)[..., None]
    # reflections
    rpx = np.concatenate([q[0] for q in refl]); rpy = np.concatenate([q[1] for q in refl]); rfl = np.vstack([q[2] for q in refl])
    rb = np.zeros((H, W, 3), np.float32)
    mm = (rpx > -20) & (rpx < W + 20) & (rpy > hr - 4) & (rpy < H + 300)
    splat(rb, rpx[mm], np.clip(rpy[mm], 0, H - 1), rfl[mm])
    if fglow is not None:                      # the glow in the sky also lies on the water, upside down about the horizon
        hi = int(round(hr))
        if 2 < hi < H - 2:
            nrow = min(hi, H - hi)
            rb[hi:hi + nrow] += fglow[hi - nrow:hi][::-1] * 0.5
    wl = np.zeros((H, W, 3), np.float32)
    if water.any():
        y0 = int(np.argmax(water.any(1)))
        streak = reflect(rb, cam)
        n, n2, var = water_shimmer(cam, rays, tz, t, y0)
        g = np.exp(1.5 * n - 1.125 * var)
        # each light's image is also pushed sideways by the waves it lies on
        yy_, xx_ = np.mgrid[y0:H, 0:W].astype(np.float32)
        xs = xx_ + n2 * (9.0 * SC)
        ys = yy_ + n * (5.0 * SC)
        sh = np.stack([ndimage.map_coordinates(streak[..., k], [ys, xs], order=1, mode="nearest") for k in range(3)], 2)
        wl[y0:] = sh * g[..., None] * water[y0:, :, None]
        img[y0:] *= np.where(water[y0:], 1.0 + 0.13 * np.tanh(n * 1.2), 1.0)[..., None]
    bg = img + lights + wl
    # a little air: far things sink into the horizon haze
    hz = np.exp(-np.abs(np.arange(H) - hr) / (0.03 * cam.F))[:, None, None] * 0.35 * A
    bg = bg * (1 - hz * 0.4) + (HOR + GLOW * 0.2) * hz * 0.4
    glowsrc = lights + wl
    if coc_inf > 1.2:
        bg = conv_disc(bg, coc_inf)
        glowsrc = conv_disc(glowsrc, coc_inf)

    # --- drone lights beyond the blender layer (each with its own focus blur)
    dl_ = draw_points(*dfar[:4])
    bg = bg + dl_
    glowsrc = glowsrc + dl_

    # --- blender layer over it
    if use_bl:
        rgba = np.load(bl + "_rgba.npy").astype(np.float32)
        zb = np.load(bl + "_z.npy").astype(np.float32)
        if rgba.shape[0] != H:
            rgba = np.stack([np.asarray(Image.fromarray(rgba[..., k], "F").resize((W, H), Image.BICUBIC)) for k in range(4)], 2)
            zb = np.asarray(Image.fromarray(zb, "F").resize((W, H), Image.NEAREST))
        rgba[..., :3] = np.maximum(rgba[..., :3], 0)
        al = np.clip(rgba[..., 3:4], 0, 1)
        bg = bg * (1 - al) + rgba[..., :3] * BL_GAIN
        ex = np.maximum(rgba[..., :3] * BL_GAIN - 1.0, 0)
        glowsrc = glowsrc * (1 - al) + ex * np.minimum(1.0, 5.0 / np.maximum(ex.max(2, keepdims=True), 1e-3))

        def mask_fn(x, y, d):
            if x is None:
                return ndimage.gaussian_filter((zb > d - 0.3).astype(np.float32), 1.0 * SC)
            xi = np.clip(x.astype(int), 0, W - 1); yi = np.clip(y.astype(int), 0, H - 1)
            return ((zb[yi, xi] > d - 0.3) & (x >= 0) & (x < W) & (y >= 0) & (y < H)).astype(np.float32)
        add = np.zeros((H, W, 3), np.float32)
        # every lit drone beyond arm's reach gets its glint from here, behind whatever is nearer: one clean light each
        if dnear is not None:
            add += draw_points(dnear[0], dnear[1], dnear[2], dnear[3], mask_fn, dnear[5])
        add += draw_points(lamp[0], lamp[1], lamp[2], np.maximum(lamp[3], 0.6), mask_fn, lamp[4])
        # the small red 'armed' blink of the drones still waiting on the deck
        sb = standby & (z > 0.3) & (dist <= RB)
        if sb.any():
            sP = P[sb] + np.array([0, 0, 0.045])
            sx, sy_, sz = cam.project(sP)
            sfl = np.array([1.0, 0.10, 0.05]) * 0.0012 * (cam.F / sz[:, None]) ** 2
            add += draw_points(sx, sy_, sfl, np.maximum(cam.coc(sz), 0.8), mask_fn, np.linalg.norm(sP - cam.pos, axis=1))
        bg = bg + add
        glowsrc = glowsrc + add

    # --- glow, grade
    g = glowsrc
    q4 = g[::4, ::4]
    bloom = 0.30 * ndimage.gaussian_filter(g, (2.2 * SC, 2.2 * SC, 0)) + 0.34 * ndimage.gaussian_filter(g, (6.5 * SC, 6.5 * SC, 0))
    bl4 = 0.20 * ndimage.gaussian_filter(q4, (5 * SC, 5 * SC, 0)) + 0.16 * ndimage.gaussian_filter(q4, (16 * SC, 16 * SC, 0))
    bloom += ndimage.zoom(bl4, (H / q4.shape[0], W / q4.shape[1], 1), order=1) * 1.5
    out = (bg + bloom) * EXPO * breathe(t)
    yy, xx = np.mgrid[0:H, 0:W]
    vig = 1 - 0.28 * (((xx - W / 2) / (W * 0.75)) ** 2 + ((yy - H / 2) / (H * 0.75)) ** 2)
    out *= vig[..., None]
    out = np.maximum(out, 0)
    mx = np.maximum(out.max(2, keepdims=True), 1e-6)
    keep = out * ((1 - np.exp(-mx * 1.25)) / mx)                 # same hue, only the brightest channel rolls off
    out = 0.6 * keep + 0.4 * (1 - np.exp(-out * 1.25))                               # shoulder: lights burn to white at the core, keep colour in the halo
    out = np.clip(out, 0, 1) ** (1 / 2.2)
    out += grain(t, out)
    if not quiet:
        print("comp %.1fs  t=%.2f horizon row %.0f coc_inf %.1f" % (time.time() - t0, t, hr, coc_inf))
    return (np.clip(out, 0, 1) * 255 + 0.5).astype(np.uint8)


if __name__ == "__main__":
    t = float(sys.argv[1])
    bl = sys.argv[3] if len(sys.argv) > 3 else None
    Image.fromarray(render(t, bl)).save(sys.argv[2])
