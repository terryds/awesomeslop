# core.py: the tiny numpy raycaster of 034 (boxes, cylinders, ellipsoids, cones), driven by scene.py
import math
import numpy as np
import scene as S

INF = 1e9
EYE, LOOK = np.array(S.EYE), np.array(S.LOOK)


def camera():
    f = LOOK - EYE
    f = f / np.linalg.norm(f)
    r = np.cross([0, 1.0, 0], f)
    r /= np.linalg.norm(r)
    return f, r, np.cross(f, r)


CF, CR, CU = camera()
TANH = math.tan(math.radians(S.FOV / 2))


def fix(D):
    return np.where(np.abs(D) < 1e-7, 1e-7, D)


def rot(v, yaw):
    c, s = math.cos(yaw), math.sin(yaw)
    out = np.array(v, float, copy=True)
    out[..., 0], out[..., 2] = c * v[..., 0] + s * v[..., 2], -s * v[..., 0] + c * v[..., 2]
    return out


def pivot(p):
    if "pivot" in p:
        return np.array([p["pivot"][0], 0, p["pivot"][1]])
    return (np.array(p["lo"]) + np.array(p["hi"])) / 2 * np.array([1, 0, 1])


def hit(p, O, D):
    k = p["k"]
    if k == "box":
        a, b = np.array(p["lo"]), np.array(p["hi"])
        if p["yaw"]:
            c = pivot(p)
            O, D = rot(O - c, -p["yaw"]) + c, fix(rot(D, -p["yaw"]))
        inv = 1.0 / D
        t0, t1 = (a - O) * inv, (b - O) * inv
        tn, tf = np.minimum(t0, t1).max(-1), np.maximum(t0, t1).min(-1)
        return np.where((tf >= tn) & (tn > 1e-4), tn, INF)
    if k == "cyl":
        ax, c, r, hl = p["ax"], p["c"], p["r"], p["hl"]
        i, j = [q for q in range(3) if q != ax]
        oi, oj, di, dj = O[..., i] - c[i], O[..., j] - c[j], D[..., i], D[..., j]
        A, B, C = di * di + dj * dj + 1e-12, oi * di + oj * dj, oi * oi + oj * oj - r * r
        disc = B * B - A * C
        t = (-B - np.sqrt(np.maximum(disc, 0))) / A
        t = np.where((disc > 0) & (t > 1e-4) & (np.abs(O[..., ax] + t * D[..., ax] - c[ax]) <= hl), t, INF)
        for s in (-hl, hl):
            tc = (c[ax] + s - O[..., ax]) / D[..., ax]
            t = np.minimum(t, np.where((tc > 1e-4) & ((oi + tc * di) ** 2 + (oj + tc * dj) ** 2 <= r * r), tc, INF))
        return t
    if k == "cone":
        a, r, h = p["apex"], p["r"], p["h"]
        k2 = (r / h) ** 2
        ox, oy, oz = O[..., 0] - a[0], O[..., 1] - a[1], O[..., 2] - a[2]
        dx, dy, dz = D[..., 0], D[..., 1], D[..., 2]
        A, B, C = dx * dx + dz * dz - k2 * dy * dy, ox * dx + oz * dz - k2 * oy * dy, ox * ox + oz * oz - k2 * oy * oy
        A = np.where(np.abs(A) < 1e-9, 1e-9, A)
        disc = B * B - A * C
        sq = np.sqrt(np.maximum(disc, 0))
        t = np.full(np.shape(dx), INF)
        for s in (-1, 1):
            tt = (-B + s * sq) / A
            yy = oy + tt * dy
            t = np.minimum(t, np.where((disc > 0) & (tt > 1e-4) & (yy < 0) & (yy > -h), tt, INF))
        tc = (-h - oy) / dy
        return np.minimum(t, np.where((tc > 1e-4) & ((ox + tc * dx) ** 2 + (oz + tc * dz) ** 2 <= r * r), tc, INF))
    a, b = np.array(p["c"]), np.array(p["r"])
    o, d = (O - a) / b, D / b
    A, B, C = (d * d).sum(-1) + 0 * o[..., 0], (o * d).sum(-1), (o * o).sum(-1) - 1
    disc = B * B - A * C
    t = (-B - np.sqrt(np.maximum(disc, 0))) / A
    return np.where((disc > 0) & (t > 1e-4), t, INF)


def normal(p, P):
    k = p["k"]
    N = np.zeros_like(P)
    if k == "box":
        a, b = np.array(p["lo"]), np.array(p["hi"])
        if p["yaw"]:
            c = pivot(p)
            P = rot(P - c, -p["yaw"]) + c
        q = (P - (a + b) / 2) / ((b - a) / 2)
        i = np.abs(q).argmax(1)
        N[np.arange(len(P)), i] = np.sign(q[np.arange(len(P)), i])
        if p["yaw"]:
            N = rot(N, p["yaw"])
    elif k == "cyl":
        ax, c, hl = p["ax"], np.array(p["c"]), p["hl"]
        N = P - c
        cap = np.abs(N[:, ax]) > hl - 1e-4
        N[:, ax] = np.where(cap, np.sign(N[:, ax]), 0)
        for q in range(3):
            if q != ax:
                N[:, q] = np.where(cap, 0, N[:, q])
    elif k == "cone":
        v = P - np.array(p["apex"])
        rad = np.hypot(v[:, 0], v[:, 2]) + 1e-9
        cap = v[:, 1] < -p["h"] + 1e-4
        N = np.stack([v[:, 0] / rad, np.full(len(P), p["r"] / p["h"]), v[:, 2] / rad], 1)
        N[cap] = (0, -1, 0)
    else:
        N = (P - np.array(p["c"])) / (np.array(p["r"]) ** 2)
    return N / np.linalg.norm(N, axis=1, keepdims=True)


def rays(w, h):
    foc = (w / 2) / TANH
    ys, xs = np.mgrid[0:h, 0:w]
    D = CF + ((xs.ravel() + 0.5 - w / 2) / foc)[:, None] * CR - ((ys.ravel() + 0.5 - h / 2) / foc)[:, None] * CU
    return fix(D / np.linalg.norm(D, axis=1, keepdims=True))


def project(p, w, h):
    foc = (w / 2) / TANH
    v = np.atleast_2d(p) - EYE
    zc = np.maximum(v @ CF, 1e-3)
    return w / 2 + foc * (v @ CR) / zc, h / 2 - foc * (v @ CU) / zc, zc


def gbuffer(prims, w, h):
    D = rays(w, h)
    T, ID = np.full(len(D), INF), np.full(len(D), -1)
    for k, p in enumerate(prims):
        t = hit(p, EYE, D)
        ID = np.where(t < T, k, ID)
        T = np.minimum(T, t)
    P = EYE + D * np.minimum(T, 500.0)[:, None]
    N = np.zeros_like(P)
    for k in np.unique(ID[ID >= 0]):
        m = ID == k
        N[m] = normal(prims[k], P[m])
    return D, T, P, N, ID


def shadowed(O, D, far, prims):
    D = fix(np.broadcast_to(D, O.shape).copy())
    out = np.zeros(len(O), bool)
    for p in prims:
        out |= hit(p, O, D) < far
    return out
