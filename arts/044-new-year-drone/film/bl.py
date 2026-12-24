"""The blender layer: the drones near the camera and the launch deck, on a transparent film.
blender -b -P bl.py -- state.npz out_prefix [scale=1.0] [samples=40]
Writes out_prefix_rgba.npy (linear, premultiplied) and out_prefix_z.npy."""
import bpy, bmesh, sys, os, math, time
import numpy as np
from mathutils import Matrix, Vector

argv = sys.argv[sys.argv.index("--") + 1:]
# one job: state.npz out_prefix [scale] [samples]; many jobs in one process: a .txt file with one such line per frame
if argv[0].endswith(".txt"):
    JOBS = [ln.split() for ln in open(argv[0]) if ln.strip()]
else:
    JOBS = [argv]
ST = dict(np.load(JOBS[0][0], allow_pickle=True))
OUT = JOBS[0][1]
TMPD = OUT + "_bltmp%d" % os.getpid()
os.makedirs(TMPD, exist_ok=True)
LED_E = float(ST["led_e"])
T0 = time.time()

bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene
TAU = 2 * math.pi

def np_image(name, arr, noncolor=True):
    """numpy (h,w,3|4) float, row 0 at the bottom -> a blender image that really holds the data (saved and reloaded)"""
    h, w, c = arr.shape
    if c == 3:
        arr = np.concatenate([arr, np.ones((h, w, 1), np.float32)], 2)
    img = bpy.data.images.new(name, w, h, alpha=True, float_buffer=True)
    img.pixels.foreach_set(arr.astype(np.float32).ravel())
    p = os.path.join(TMPD, name + ".exr")
    img.filepath_raw = p; img.file_format = "OPEN_EXR"; img.save()
    bpy.data.images.remove(img)
    img = bpy.data.images.load(p)
    img.colorspace_settings.name = "Non-Color" if noncolor else "Linear Rec.709"
    img.alpha_mode = "CHANNEL_PACKED"
    img.pack()
    os.remove(p)
    return img


TMPFILES = []

# ------------------------------------------------------------------ mesh builder
SHELL, BELLY, ARM, METAL, COPPER, RUBBER, LED, BAND, GLASS, INNER, NAVR, NAVG, DISC, GLOSS, DISC1, DISC2, STICKER = range(17)


def TR(loc=(0, 0, 0), rz=0.0, ry=0.0, rx=0.0):
    m = Matrix.Translation(loc) @ Matrix.Rotation(rz, 4, "Z") @ Matrix.Rotation(ry, 4, "Y") @ Matrix.Rotation(rx, 4, "X")
    return np.array(m)


class Bld:
    def __init__(s):
        s.V, s.F, s.M, s.UV, s.n = [], [], [], [], 0

    def add(s, verts, faces, mat, M=None, uv=None):
        v = np.asarray(verts, float)
        if M is not None:
            v = v @ M[:3, :3].T + M[:3, 3]
        s.V.append(v)
        s.F += [tuple(int(i) + s.n for i in f) for f in faces]
        s.M += list(mat) if isinstance(mat, (list, tuple)) else [mat] * len(faces)
        s.UV.append(uv if uv is not None else np.zeros((len(v), 2)))
        s.n += len(v)

    def loft(s, rings, mat, cap0=True, cap1=True, M=None, span_mats=None):
        rings = np.asarray(rings, float)
        k, n, _ = rings.shape
        faces, mats = [], []
        for i in range(k - 1):
            for j in range(n):
                faces.append((i * n + j, i * n + (j + 1) % n, (i + 1) * n + (j + 1) % n, (i + 1) * n + j))
                mats.append(span_mats[i] if span_mats else mat)
        if cap0:
            faces.append(tuple(range(n - 1, -1, -1))); mats.append(span_mats[0] if span_mats else mat)
        if cap1:
            faces.append(tuple((k - 1) * n + j for j in range(n))); mats.append(span_mats[-1] if span_mats else mat)
        s.add(rings.reshape(-1, 3), faces, mats, M)

    def revolve(s, prof, mat, n=24, M=None, cap0=True, cap1=True, span_mats=None):
        a = np.linspace(0, TAU, n, endpoint=False)
        rings = [np.stack([r * np.cos(a), r * np.sin(a), np.full(n, z)], 1) for r, z in prof]
        s.loft(rings, mat, cap0, cap1, M, span_mats)

    def tube(s, pts, radii, mat, n=8, cap=True):
        pts = np.asarray(pts, float)
        rings = []
        for i, p in enumerate(pts):
            d = pts[min(i + 1, len(pts) - 1)] - pts[max(i - 1, 0)]
            d /= np.linalg.norm(d)
            a = np.cross(d, [0.0, 0.31, 0.95]); a /= np.linalg.norm(a)
            b = np.cross(d, a)
            ang = np.linspace(0, TAU, n, endpoint=False)
            rings.append(p + radii[i] * (np.cos(ang)[:, None] * a + np.sin(ang)[:, None] * b))
        s.loft(rings, mat, cap, cap)

    def mesh(s, name):
        me = bpy.data.meshes.new(name)
        V = np.vstack(s.V)
        me.from_pydata(V.tolist(), [], s.F)
        me.polygons.foreach_set("material_index", s.M)
        me.polygons.foreach_set("use_smooth", [True] * len(s.F))
        uv = np.vstack(s.UV)
        lay = me.uv_layers.new(name="uv")
        li = np.zeros(len(me.loops), np.int32)
        me.loops.foreach_get("vertex_index", li)
        lay.data.foreach_set("uv", uv[li].ravel())
        bm = bmesh.new(); bm.from_mesh(me)
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
        bm.to_mesh(me); bm.free()
        me.set_sharp_from_angle(angle=math.radians(38))
        for m in MATS:
            me.materials.append(m)
        return me


def sring(a, b, z, n, e=2.7):
    t = np.linspace(0, TAU, n, endpoint=False)
    c, s_ = np.cos(t), np.sin(t)
    return np.stack([a * np.sign(c) * np.abs(c) ** (2 / e), b * np.sign(s_) * np.abs(s_) ** (2 / e), np.full(n, z)], 1)


STK_T, STK_P = (60.0, 88.5), (6.0, 56.0)       # where the label sits on the belly: round the body, and down it (degrees)
ARM_ANG = [math.radians(a) for a in (42, -42, 138, -138)]
ARM_R = 0.176


def build_drone(name, hi=True, spin=True, disc=DISC, ang=0.0, sticker=False):
    b = Bld()
    q = 1.0 if hi else 0.4
    N = lambda n: max(6, int(n * q))
    # ---- body: a soft rounded-box shell over a dark belly, a light strip in the seam between
    A, B = 0.104, 0.073
    rings, mats = [], []
    nb = N(56)
    for ph in np.radians(np.linspace(88, 0, 11 if hi else 5)):
        rings.append(sring(A * max(math.cos(ph) ** 0.62, 0.02), B * max(math.cos(ph) ** 0.62, 0.02), 0.011 + 0.031 * math.sin(ph) ** 0.9, nb)); mats.append(SHELL)
    for z, scl, m in ((0.0102, 0.972, BELLY), (0.0086, 0.972, BELLY), (0.0086, 0.992, BAND), (0.0034, 0.992, BELLY), (0.0034, 0.972, BELLY),
                      (0.0020, 0.972, BELLY), (0.0020, 1.0, BELLY)):
        rings.append(sring(A * scl, B * scl, z, nb)); mats.append(m)
    for ph in np.radians(np.linspace(10, 80, 8 if hi else 4)):
        rings.append(sring(A * math.cos(ph) ** 0.8, B * math.cos(ph) ** 0.8, 0.002 - 0.028 * math.sin(ph) ** 0.9, nb)); mats.append(BELLY)
    b.loft(rings, 0, span_mats=mats)
    # ---- arms, motors, propellers, legs
    for k, th in enumerate(ARM_ANG):
        d = np.array([math.cos(th), math.sin(th), 0.0]); side = np.array([-d[1], d[0], 0.0]); upv = np.array([0, 0, 1.0])
        rings = []
        for u in np.linspace(0, 1, 9 if hi else 4):
            r = 0.05 + (ARM_R - 0.05) * u
            w, h = 0.030 - 0.012 * u, 0.018 - 0.006 * u
            ce = d * r + upv * (0.003 + 0.011 * u * u)
            a = np.linspace(0, TAU, N(16), endpoint=False)
            ca, sa = np.cos(a), np.sin(a)
            rings.append(ce + side * (w / 2 * np.sign(ca) * np.abs(ca) ** 0.75)[:, None] + upv * (h / 2 * np.sign(sa) * np.abs(sa) ** 0.75)[:, None])
        b.loft(rings, ARM)
        Mc = TR((d[0] * ARM_R, d[1] * ARM_R, 0.014))
        b.revolve([(0.012, -0.010), (0.020, -0.008), (0.0215, -0.004), (0.0215, 0.0035), (0.019, 0.005)], ARM, N(28), Mc)
        if hi:
            b.revolve([(0.0165, 0.005), (0.0165, 0.0092)], COPPER, 28, Mc, False, False)
            # stator teeth showing in the gap under the bell
            for j in range(12):
                a = j * TAU / 12
                b.revolve([(0.0022, 0.0052), (0.0022, 0.009)], GLOSS, 6, Mc @ TR((0.0172 * math.cos(a), 0.0172 * math.sin(a), 0)), False, False)
        b.revolve([(0.0195, 0.0088), (0.0202, 0.0102), (0.0202, 0.0145), (0.0194, 0.0150), (0.0194, 0.0158), (0.0202, 0.0163),
                   (0.0202, 0.0220), (0.0186, 0.0246), (0.0140, 0.0262), (0.0060, 0.0266)] if hi else
                  [(0.0195, 0.0088), (0.0202, 0.022), (0.014, 0.0262)], METAL, N(36), Mc)
        b.revolve([(0.0078, 0.0262), (0.0078, 0.0335), (0.0062, 0.0348)], RUBBER, N(20), Mc)
        if hi:
            b.revolve([(0.0040, 0.0348), (0.0040, 0.0385), (0.0022, 0.0402)], METAL, 12, Mc)
        b.revolve([(0.0058 * math.cos(p), -0.0095 - 0.0058 * math.sin(p)) for p in np.radians([0, 30, 60, 85])], NAVR if k < 2 else NAVG, N(14), Mc)
        Mp = Mc @ TR((0, 0, 0.0312), rz=k * 1.3 + 0.4 + ang * (1 if k in (0, 3) else -1))
        if spin:
            n = N(48)
            a = np.linspace(0, TAU, n, endpoint=False)
            R = 0.106
            v = np.vstack([[0, 0, 0], np.stack([R * np.cos(a), R * np.sin(a), np.zeros(n)], 1)])
            uv = np.vstack([[0.5, 0.5], np.stack([0.5 + 0.5 * np.cos(a), 0.5 + 0.5 * np.sin(a)], 1)])
            b.add(v, [(0, 1 + j, 1 + (j + 1) % n) for j in range(n)], disc, Mp, uv)
        else:
            for s_ in (1, -1):
                rings = []
                for u in np.linspace(0.06, 1, 7 if hi else 3):
                    ch = 0.011 + 0.012 * math.sin(math.pi * min(u * 1.25, 1.0)) * (1 - 0.55 * u)
                    tw = math.radians(28 - 20 * u)
                    c = np.array([[-ch, -0.0009], [ch, -0.0009], [ch, 0.0009], [-ch, 0.0009]])
                    rings.append(np.stack([np.full(4, s_ * u * 0.105), s_ * c[:, 0] * math.cos(tw), c[:, 1] + c[:, 0] * math.sin(tw)], 1))
                b.loft(rings, RUBBER, M=Mp)
        # landing leg: a stout strut with a knuckle where it meets the arm and a wide rubber foot
        top = d * 0.104 + upv * 0.004
        foot = d * 0.140 + upv * -0.0880
        pts = [top + (foot - top) * u + d * 0.006 * math.sin(math.pi * u) for u in np.linspace(0, 1, 7 if hi else 3)]
        b.tube(pts, np.linspace(0.0082, 0.0056, len(pts)), ARM, N(14))
        b.revolve([(0.0075, -0.0075), (0.0108, -0.0055), (0.0108, 0.0045), (0.0075, 0.0065)], METAL, N(18), TR(tuple(top)))
        b.revolve([(0.0052, 0.006), (0.0082, 0.003), (0.0098, -0.004), (0.0092, -0.0086), (0.006, -0.009)], RUBBER, N(18), TR(tuple(foot)))
        if hi:
            mid = top + (foot - top) * 0.5 + d * 0.006
            b.revolve([(0.0072, -0.004), (0.0080, -0.003), (0.0080, 0.003), (0.0072, 0.004)], METAL, 14, TR(tuple(mid), ry=0.0))
            for sgn in (1, -1):                       # two screws on each arm, by the motor
                b.revolve([(0.0022, 0.0), (0.0022, 0.0010), (0.0010, 0.0014)], METAL, 8,
                          TR(tuple(d * 0.146 + side * sgn * 0.0075 + upv * (0.0196))))
    # ---- the light: a frosted dome hanging under the belly in a metal collar
    b.revolve([(0.024, -0.025), (0.0315, -0.027), (0.0315, -0.0335), (0.0285, -0.0345)], METAL, N(40))
    ph = np.radians(np.linspace(0, 88, 9 if hi else 4))
    b.revolve([(max(0.0275 * math.cos(p), 0.0005), -0.0345 - 0.0275 * math.sin(p)) for p in ph], LED, N(40))
    # a second, small light on the back so the drone also shows from above
    if hi:
        ph = np.radians(np.linspace(0, 88, 6))
        b.revolve([(max(0.0105 * math.cos(p), 0.0004), 0.0075 + 0.0085 * math.sin(p)) for p in ph], LED, N(20), TR((-0.024, 0, 0.0392)), False, True)
    # ---- the camera eye: a gimbal ball under the nose with a barrel and a glass front
    G = (0.100, 0.0, -0.017)
    ph = np.radians(np.linspace(-88, 88, 13 if hi else 6))
    b.revolve([(max(0.0225 * math.cos(p), 0.0005), 0.0225 * math.sin(p)) for p in ph], GLOSS, N(36), TR(G))
    Mg = TR(G, ry=math.radians(98))
    b.revolve([(0.0165, 0.010), (0.0165, 0.0255), (0.0182, 0.026), (0.0182, 0.0305), (0.0168, 0.0312), (0.0150, 0.0312)], GLOSS, N(40), Mg, True, False,
              span_mats=[GLOSS, GLOSS, METAL, METAL, GLOSS])
    if hi:
        b.revolve([(0.0150, 0.0312), (0.0138, 0.0275), (0.0108, 0.0275), (0.0104, 0.0235), (0.0080, 0.0235), (0.0077, 0.0195), (0.0052, 0.0195), (0.0050, 0.016)],
                  INNER, 40, Mg, False, True, span_mats=[INNER, INNER, INNER, GLOSS, INNER, GLOSS, INNER])
        b.revolve([(0.0149 * math.sin(p), 0.0300 + 0.0042 * math.cos(p)) if p > 0.01 else (0.0003, 0.0342) for p in np.radians(np.linspace(0, 90, 8))],
                  GLASS, 40, Mg, False, False)
        # two small sensor eyes on the brow, a GPS puck, an antenna, a status light
        for sy in (1, -1):
            ph2 = np.radians(np.linspace(-80, 88, 7))
            b.revolve([(max(0.0072 * math.cos(p), 0.0004), 0.0072 * math.sin(p)) for p in ph2], GLOSS, 16, TR((0.083, sy * 0.033, 0.0135), ry=math.radians(70)))
        b.revolve([(0.021, 0.0), (0.0228, 0.0018), (0.0228, 0.0058), (0.0210, 0.0076), (0.004, 0.0080)], GLOSS, 36, TR((-0.024, 0, 0.0392)))
        b.tube([(-0.086, 0, 0.020), (-0.094, 0, 0.042), (-0.105, 0, 0.068)], [0.0026, 0.0020, 0.0016], RUBBER, 8)
        ph2 = np.radians(np.linspace(-88, 88, 6))
        b.revolve([(max(0.0034 * math.cos(p), 0.0003), 0.0034 * math.sin(p)) for p in ph2], RUBBER, 10, TR((-0.105, 0, 0.069)))
        b.revolve([(0.0032 * math.cos(p), 0.0032 * math.sin(p)) for p in np.radians([0, 40, 80])], NAVG, 10, TR((0.038, 0, 0.0405)), False, True)
        # the underside is what the camera sees first: screws round the lamp collar, a seam, vent grilles on both flanks
        def belly(f, phi, lift=0.0):
            sp = math.sqrt(max(1 - f ** 2.5, 0.0))
            return np.array([A * f * math.cos(phi), B * f * math.sin(phi), 0.002 - 0.028 * sp ** 0.9 - lift])
        for j in range(10):
            b.revolve([(0.0032, 0.0016), (0.0032, 0.0), (0.0014, -0.0008)], METAL, 10, TR(tuple(belly(0.50, (j + 0.5) * TAU / 10, 0.0006))))
        b.tube([belly(0.80, p, 0.0002) for p in np.linspace(0, TAU, 73)], [0.00045] * 73, RUBBER, 5, cap=False)
        for p0 in (-math.pi / 2, -0.95) + (() if sticker else (math.pi / 2, 0.95)):
            for f in (0.955, 0.925, 0.89, 0.85):
                b.tube([belly(f, p, 0.0003) for p in np.linspace(p0 - 0.26, p0 + 0.26, 12)], [0.0011] * 12, GLOSS, 6)
        for p0 in (0.50, -0.50, math.pi - 0.45, math.pi + 0.45):      # short seams running down from the waist
            b.tube([belly(f, p0, 0.0002) for f in np.linspace(0.985, 0.80, 8)], [0.00045] * 8, RUBBER, 5, cap=False)
        for sy in (1, -1):                                             # two screws on the brow by the gimbal
            b.revolve([(0.0022, 0.0), (0.0022, 0.0010), (0.0010, 0.0014)], METAL, 8, TR(tuple(belly(0.93, sy * 0.30, 0.0)), ry=math.radians(80)))
        for sx, sy in ((0.055, 0.036), (0.055, -0.036), (-0.06, 0.034), (-0.06, -0.034), (0.0, 0.047), (0.0, -0.047)):       # screws
            b.revolve([(0.0026, 0.0), (0.0026, 0.0012), (0.0012, 0.0016)], METAL, 8, TR((sx, sy, 0.0305)))
    if sticker:
        # the fleet number: a paper label on the belly, front left, where the lamp lights it. Stuck on by hand, not quite straight.
        def surf(ph, tt):
            c = math.cos(ph) ** 0.8
            ct, st_ = math.cos(tt), math.sin(tt)
            return np.array([A * c * math.copysign(abs(ct) ** (2 / 2.7), ct), B * c * math.copysign(abs(st_) ** (2 / 2.7), st_), 0.002 - 0.028 * math.sin(ph) ** 0.9])
        nu, nv = 18, 12
        tts = np.radians(np.linspace(STK_T[0], STK_T[1], nu)); phs = np.radians(np.linspace(STK_P[0], STK_P[1], nv))
        V, UV = [], []
        for j, ph in enumerate(phs):
            for i, tt in enumerate(tts):
                p = surf(ph, tt)
                nrm = np.cross(surf(ph, tt + 1e-3) - p, surf(ph + 1e-3, tt) - p)
                nrm /= np.linalg.norm(nrm)
                if nrm[2] > 0:
                    nrm = -nrm
                V.append(p + nrm * 0.0005); UV.append((i / (nu - 1), 1 - j / (nv - 1)))
        F = [(j * nu + i, j * nu + i + 1, (j + 1) * nu + i + 1, (j + 1) * nu + i) for j in range(nv - 1) for i in range(nu - 1)]
        b.add(V, F, STICKER, None, np.array(UV))
    return b.mesh(name)


# ------------------------------------------------------------------ materials
def nt_new(name):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    nt.nodes.clear()
    return m, nt


def fake_light(nt, base):
    """a noise-free stand-in for the lamp in the dome: N.L over distance, in object space, switched per drone"""
    n = nt.nodes
    tc = n.new("ShaderNodeTexCoord"); geo = n.new("ShaderNodeNewGeometry"); oi = n.new("ShaderNodeObjectInfo")
    vt = n.new("ShaderNodeVectorTransform"); vt.vector_type = "NORMAL"; vt.convert_from = "WORLD"; vt.convert_to = "OBJECT"
    nt.links.new(geo.outputs["Normal"], vt.inputs[0])
    sub = n.new("ShaderNodeVectorMath"); sub.operation = "SUBTRACT"; sub.inputs[0].default_value = (0, 0, -0.05)
    nt.links.new(tc.outputs["Object"], sub.inputs[1])
    ln = n.new("ShaderNodeVectorMath"); ln.operation = "LENGTH"; nt.links.new(sub.outputs[0], ln.inputs[0])
    nm = n.new("ShaderNodeVectorMath"); nm.operation = "NORMALIZE"; nt.links.new(sub.outputs[0], nm.inputs[0])
    nm2 = n.new("ShaderNodeVectorMath"); nm2.operation = "NORMALIZE"; nt.links.new(vt.outputs[0], nm2.inputs[0])
    dt = n.new("ShaderNodeVectorMath"); dt.operation = "DOT_PRODUCT"; nt.links.new(nm.outputs[0], dt.inputs[0]); nt.links.new(nm2.outputs[0], dt.inputs[1])
    cl = n.new("ShaderNodeMath"); cl.operation = "MAXIMUM"; cl.inputs[1].default_value = 0.0; nt.links.new(dt.outputs["Value"], cl.inputs[0])
    den = n.new("ShaderNodeMath"); den.operation = "MULTIPLY_ADD"; den.inputs[1].default_value = FAKE_K[0]; den.inputs[2].default_value = FAKE_K[1]
    nt.links.new(ln.outputs["Value"], den.inputs[0])
    dv = n.new("ShaderNodeMath"); dv.operation = "DIVIDE"; nt.links.new(cl.outputs[0], dv.inputs[0]); nt.links.new(den.outputs[0], dv.inputs[1])
    m1 = n.new("ShaderNodeMath"); m1.operation = "MULTIPLY"; nt.links.new(dv.outputs[0], m1.inputs[0]); nt.links.new(oi.outputs["Alpha"], m1.inputs[1])
    m2 = n.new("ShaderNodeMath"); m2.operation = "MULTIPLY"; nt.links.new(m1.outputs[0], m2.inputs[0]); nt.links.new(oi.outputs["Object Index"], m2.inputs[1])
    cm = n.new("ShaderNodeMixRGB"); cm.blend_type = "MULTIPLY"; cm.inputs[0].default_value = 1.0
    nt.links.new(oi.outputs["Color"], cm.inputs[1]); cm.inputs[2].default_value = base
    em = n.new("ShaderNodeEmission"); nt.links.new(cm.outputs[0], em.inputs["Color"]); nt.links.new(m2.outputs[0], em.inputs["Strength"])
    return em


FAKE_K = (9.0, 0.35)


def detail_map():
    """the top of the shell seen from above: panel seams, a hatch, vent slots, screw recesses (1 = groove)"""
    w, h = 1100, 800
    y, x = np.mgrid[0:h, 0:w]
    X = (x + 0.5) / w * 0.22 - 0.11
    Y = (y + 0.5) / h * 0.16 - 0.08
    g = np.zeros((h, w), np.float32)

    def line(d, wd):
        return np.clip(1.5 - np.abs(d) / wd, 0, 1)

    def rrect(cx, cy, ax, ay, r):
        qx, qy = np.abs(X - cx) - (ax - r), np.abs(Y - cy) - (ay - r)
        return np.hypot(np.maximum(qx, 0), np.maximum(qy, 0)) + np.minimum(np.maximum(qx, qy), 0) - r
    g = np.maximum(g, line(rrect(-0.020, 0.0, 0.040, 0.030, 0.010), 0.00045))            # battery hatch
    g = np.maximum(g, line(rrect(0.0, 0.0, 0.094, 0.064, 0.030), 0.00040))              # the shell's two halves
    g = np.maximum(g, line(Y, 0.00035) * (X > 0.022) * (X < 0.094))                       # nose centre line
    g = np.maximum(g, line(X - 0.022, 0.00035) * (np.abs(Y) < 0.064))                     # cross seam ahead of the hatch
    g = np.maximum(g, line(np.hypot(X + 0.024, Y) - 0.0262, 0.0004))                      # ring round the GPS puck
    for sy in (1, -1):                                                                    # vent slots on both shoulders
        for k in range(6):
            cx = 0.036 + k * 0.0062
            g = np.maximum(g, np.clip(1.4 - np.abs(X - cx) / 0.0011, 0, 1) * (np.abs(Y - sy * 0.034) < 0.0085))
        g = np.maximum(g, np.clip(1.3 - np.hypot(X + 0.072, Y - sy * 0.020) / 0.0019, 0, 1))  # two recessed screws at the tail
        g = np.maximum(g, 0.8 * np.clip(1.3 - np.abs(np.hypot(X + 0.045, Y - sy * 0.022) - 0.0030) / 0.0005, 0, 1))  # latch
    return np.stack([g, g, g], 2)


def add_wear(nt, p, tc, scratch_col, scratch_k, dust_k, feet):
    """a machine that has flown many shows: fine scratches in several directions (shinier, another shade), dust and
    grime in patches (duller), and on the legs the paint rubbed off towards the feet"""
    N, L = nt.nodes, nt.links

    def src(inp):
        if inp.is_linked:
            return inp.links[0].from_socket
        if inp.type == "RGBA":
            n = N.new("ShaderNodeRGB"); n.outputs[0].default_value = tuple(inp.default_value); return n.outputs[0]
        n = N.new("ShaderNodeValue"); n.outputs[0].default_value = inp.default_value; return n.outputs[0]

    def noise(scale, detail, lo, hi, rot=None, scl=None):
        nz = N.new("ShaderNodeTexNoise"); nz.inputs["Scale"].default_value = scale; nz.inputs["Detail"].default_value = detail
        if rot is not None:
            mp = N.new("ShaderNodeMapping"); mp.inputs["Rotation"].default_value = rot; mp.inputs["Scale"].default_value = scl
            L.new(tc.outputs["Object"], mp.inputs["Vector"]); L.new(mp.outputs[0], nz.inputs["Vector"])
        else:
            L.new(tc.outputs["Object"], nz.inputs["Vector"])
        mr = N.new("ShaderNodeMapRange"); mr.inputs[1].default_value = lo; mr.inputs[2].default_value = hi
        L.new(nz.outputs["Fac"], mr.inputs[0])
        return mr.outputs[0]

    def math_(op, a, b):
        m = N.new("ShaderNodeMath"); m.operation = op
        for k, v in ((0, a), (1, b)):
            if isinstance(v, (int, float)):
                m.inputs[k].default_value = v
            else:
                L.new(v, m.inputs[k])
        return m.outputs[0]

    def mix(fac, a, b):
        m = N.new("ShaderNodeMixRGB")
        L.new(fac, m.inputs[0]); L.new(a, m.inputs[1])
        if isinstance(b, tuple):
            m.inputs[2].default_value = b
        else:
            L.new(b, m.inputs[2])
        return m.outputs[0]

    col, rough = src(p.inputs["Base Color"]), src(p.inputs["Roughness"])
    sc_ = None
    for rot, scl in (((0, 0, 0.3), (1100, 18, 300)), ((0, 0, 1.45), (900, 15, 340)), ((1.2, 0.4, 0.9), (1300, 24, 24)), ((0.3, 1.1, 2.3), (1000, 20, 500))):
        m = noise(1.0, 1.0, 0.655, 0.685, rot, scl)
        sc_ = m if sc_ is None else math_("MAXIMUM", sc_, m)
    sc_ = math_("MULTIPLY", sc_, noise(9.0, 2.0, 0.38, 0.6))             # scratched here, spared there
    sc_ = math_("MULTIPLY", sc_, scratch_k)
    dust = math_("MULTIPLY", noise(13.0, 6.0, 0.47, 0.78), dust_k)
    col = mix(sc_, col, (*scratch_col, 1))
    col = mix(dust, col, (0.30, 0.27, 0.23, 1))
    rough = math_("ADD", math_("MULTIPLY", sc_, -0.22), rough)
    rough = math_("ADD", math_("MULTIPLY", dust, 0.3), rough)
    if feet:
        sx = N.new("ShaderNodeSeparateXYZ"); L.new(tc.outputs["Object"], sx.inputs[0])
        zr = N.new("ShaderNodeMapRange"); zr.inputs[1].default_value = -0.035; zr.inputs[2].default_value = -0.085
        L.new(sx.outputs["Z"], zr.inputs[0])
        sf = math_("MULTIPLY", math_("MULTIPLY", zr.outputs[0], noise(170.0, 4.0, 0.36, 0.58)), feet)
        col = mix(sf, col, (0.32, 0.31, 0.29, 1))
        rough = math_("ADD", math_("MULTIPLY", sf, 0.25), rough)
    cl = N.new("ShaderNodeClamp"); cl.inputs["Min"].default_value = 0.08; cl.inputs["Max"].default_value = 0.95
    L.new(rough, cl.inputs["Value"])
    L.new(col, p.inputs["Base Color"]); L.new(cl.outputs[0], p.inputs["Roughness"])


def sticker_mat():
    """the label: off-white paper, black "27", a little crooked, edges worn, one corner lifting"""
    img = np_image("sticker", np.load(str(ST["sticker"])), noncolor=False)
    m, nt = nt_new("sticker")
    tex = nt.nodes.new("ShaderNodeTexImage"); tex.image = img; tex.extension = "CLIP"; tex.interpolation = "Cubic"
    p = nt.nodes.new("ShaderNodeBsdfPrincipled"); p.inputs["Roughness"].default_value = 0.6; p.inputs["Specular IOR Level"].default_value = 0.3
    nt.links.new(tex.outputs["Color"], p.inputs["Base Color"]); nt.links.new(tex.outputs["Alpha"], p.inputs["Alpha"])
    out = nt.nodes.new("ShaderNodeOutputMaterial"); nt.links.new(p.outputs[0], out.inputs[0])
    return m



def principled(name, col, rough, metal=0.0, coat=0.0, fake=True, spec=0.5, coat_rough=0.05, bump=0.0, rv=0.0, wear=None):
    m, nt = nt_new(name)
    p = nt.nodes.new("ShaderNodeBsdfPrincipled")
    p.inputs["Base Color"].default_value = (*col, 1)
    p.inputs["Roughness"].default_value = rough
    p.inputs["Metallic"].default_value = metal
    p.inputs["Coat Weight"].default_value = coat
    p.inputs["Coat Roughness"].default_value = coat_rough
    p.inputs["Specular IOR Level"].default_value = spec
    tc = nt.nodes.new("ShaderNodeTexCoord")
    if rv:                    # no surface is evenly smooth: patches a little glossier, a little duller
        nz = nt.nodes.new("ShaderNodeTexNoise"); nz.inputs["Scale"].default_value = 55.0; nz.inputs["Detail"].default_value = 4
        mr = nt.nodes.new("ShaderNodeMapRange"); mr.inputs[1].default_value = 0.3; mr.inputs[2].default_value = 0.7
        mr.inputs[3].default_value = rough - rv; mr.inputs[4].default_value = rough + rv
        nt.links.new(tc.outputs["Object"], nz.inputs["Vector"]); nt.links.new(nz.outputs["Fac"], mr.inputs[0]); nt.links.new(mr.outputs[0], p.inputs["Roughness"])
    if name == "shell":       # air: far shells sink into the night; and the seams, vents and screw recesses of the top
        cdn = nt.nodes.new("ShaderNodeCameraData")
        mr = nt.nodes.new("ShaderNodeMapRange"); mr.inputs[1].default_value = 6.0; mr.inputs[2].default_value = 40.0; mr.inputs[3].default_value = 1.0; mr.inputs[4].default_value = 0.3
        nt.links.new(cdn.outputs["View Distance"], mr.inputs[0])
        mp = nt.nodes.new("ShaderNodeMapping"); mp.inputs["Location"].default_value = (0.5, 0.5, 0); mp.inputs["Scale"].default_value = (1 / 0.22, 1 / 0.16, 1)
        nt.links.new(tc.outputs["Object"], mp.inputs["Vector"])
        tex = nt.nodes.new("ShaderNodeTexImage"); tex.image = np_image("detail", detail_map()); tex.extension = "EXTEND"; tex.interpolation = "Cubic"
        nt.links.new(mp.outputs[0], tex.inputs["Vector"])
        geo = nt.nodes.new("ShaderNodeNewGeometry"); vt = nt.nodes.new("ShaderNodeVectorTransform"); vt.vector_type = "NORMAL"; vt.convert_from = "WORLD"; vt.convert_to = "OBJECT"
        nt.links.new(geo.outputs["Normal"], vt.inputs[0])
        sx = nt.nodes.new("ShaderNodeSeparateXYZ"); nt.links.new(vt.outputs[0], sx.inputs[0])
        upm = nt.nodes.new("ShaderNodeMapRange"); upm.inputs[1].default_value = 0.25; upm.inputs[2].default_value = 0.6     # only where the shell faces up
        nt.links.new(sx.outputs["Z"], upm.inputs[0])
        gm = nt.nodes.new("ShaderNodeMath"); gm.operation = "MULTIPLY"; nt.links.new(tex.outputs["Color"], gm.inputs[0]); nt.links.new(upm.outputs[0], gm.inputs[1])
        dk = nt.nodes.new("ShaderNodeMapRange"); dk.inputs[3].default_value = 1.0; dk.inputs[4].default_value = 0.22
        nt.links.new(gm.outputs[0], dk.inputs[0])
        m2 = nt.nodes.new("ShaderNodeMath"); m2.operation = "MULTIPLY"; nt.links.new(mr.outputs[0], m2.inputs[0]); nt.links.new(dk.outputs[0], m2.inputs[1])
        mm = nt.nodes.new("ShaderNodeMixRGB"); mm.blend_type = "MULTIPLY"; mm.inputs[0].default_value = 1.0; mm.inputs[1].default_value = (*col, 1)
        nt.links.new(m2.outputs[0], mm.inputs[2]); nt.links.new(mm.outputs[0], p.inputs["Base Color"])
        nz = nt.nodes.new("ShaderNodeTexNoise"); nz.inputs["Scale"].default_value = bump; nz.inputs["Detail"].default_value = 3
        nt.links.new(tc.outputs["Object"], nz.inputs["Vector"])
        hh = nt.nodes.new("ShaderNodeMath"); hh.operation = "MULTIPLY_ADD"; hh.inputs[1].default_value = -14.0     # grooves cut in, the fine grain on top
        nt.links.new(gm.outputs[0], hh.inputs[0]); nt.links.new(nz.outputs["Fac"], hh.inputs[2])
        bp = nt.nodes.new("ShaderNodeBump"); bp.inputs["Strength"].default_value = 0.35; bp.inputs["Distance"].default_value = 0.00012
        nt.links.new(hh.outputs[0], bp.inputs["Height"]); nt.links.new(bp.outputs[0], p.inputs["Normal"])
    elif bump:
        nz = nt.nodes.new("ShaderNodeTexNoise"); nz.inputs["Scale"].default_value = bump
        nz.inputs["Detail"].default_value = 3
        bp = nt.nodes.new("ShaderNodeBump"); bp.inputs["Strength"].default_value = 0.08; bp.inputs["Distance"].default_value = 0.0006
        nt.links.new(tc.outputs["Object"], nz.inputs["Vector"]); nt.links.new(nz.outputs["Fac"], bp.inputs["Height"]); nt.links.new(bp.outputs[0], p.inputs["Normal"])
    if wear:
        add_wear(nt, p, tc, *wear)
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    if fake:
        em = fake_light(nt, (*col, 1) if not metal else (0.5, 0.5, 0.5, 1))
        add = nt.nodes.new("ShaderNodeAddShader")
        nt.links.new(p.outputs[0], add.inputs[0]); nt.links.new(em.outputs[0], add.inputs[1]); nt.links.new(add.outputs[0], out.inputs[0])
    else:
        nt.links.new(p.outputs[0], out.inputs[0])
    return m


def emit_obj(name, k, see_through=False):
    """glows in the drone's own colour (object colour), brightness from its alpha"""
    m, nt = nt_new(name)
    oi = nt.nodes.new("ShaderNodeObjectInfo")
    em = nt.nodes.new("ShaderNodeEmission")
    mu = nt.nodes.new("ShaderNodeMath"); mu.operation = "MULTIPLY"; mu.inputs[1].default_value = k
    # close to the lens a dome is a glowing surface; far away it is a point that must hold its brightness
    cdn = nt.nodes.new("ShaderNodeCameraData")
    mr = nt.nodes.new("ShaderNodeMapRange"); mr.inputs[1].default_value = 2.0; mr.inputs[2].default_value = 14.0; mr.inputs[3].default_value = 0.3; mr.inputs[4].default_value = 0.3
    nt.links.new(cdn.outputs["View Distance"], mr.inputs[0])
    m3 = nt.nodes.new("ShaderNodeMath"); m3.operation = "MULTIPLY"
    nt.links.new(oi.outputs["Alpha"], mu.inputs[0]); nt.links.new(mu.outputs[0], m3.inputs[0]); nt.links.new(mr.outputs[0], m3.inputs[1])
    nt.links.new(m3.outputs[0], em.inputs["Strength"])
    # unlit, the dome is milky plastic
    df = nt.nodes.new("ShaderNodeBsdfPrincipled"); df.inputs["Base Color"].default_value = (0.75, 0.72, 0.66, 1); df.inputs["Roughness"].default_value = 0.35
    ad = nt.nodes.new("ShaderNodeAddShader")
    # a whiter heart, a more coloured edge
    lw = nt.nodes.new("ShaderNodeLayerWeight"); lw.inputs["Blend"].default_value = 0.35
    mix = nt.nodes.new("ShaderNodeMixRGB"); mix.inputs[2].default_value = (1, 1, 1, 1)
    sc_ = nt.nodes.new("ShaderNodeMath"); sc_.operation = "MULTIPLY_ADD"; sc_.inputs[1].default_value = -0.25; sc_.inputs[2].default_value = 0.25
    nt.links.new(lw.outputs["Facing"], sc_.inputs[0]); nt.links.new(sc_.outputs[0], mix.inputs[0])
    nt.links.new(oi.outputs["Color"], mix.inputs[1]); nt.links.new(mix.outputs[0], em.inputs["Color"])
    nt.links.new(df.outputs[0], ad.inputs[0]); nt.links.new(em.outputs[0], ad.inputs[1])
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    if see_through:        # the lamp sits inside the dome: let its light (shadow rays) out
        lp = nt.nodes.new("ShaderNodeLightPath"); tr = nt.nodes.new("ShaderNodeBsdfTransparent"); mx = nt.nodes.new("ShaderNodeMixShader")
        nt.links.new(lp.outputs["Is Shadow Ray"], mx.inputs[0]); nt.links.new(ad.outputs[0], mx.inputs[1]); nt.links.new(tr.outputs[0], mx.inputs[2])
        nt.links.new(mx.outputs[0], out.inputs[0])
    else:
        nt.links.new(ad.outputs[0], out.inputs[0])
    return m


def emit_const(name, col, k):
    """navigation lights: they come on with the drone's main light"""
    m, nt = nt_new(name)
    em = nt.nodes.new("ShaderNodeEmission"); em.inputs["Color"].default_value = (*col, 1)
    oi = nt.nodes.new("ShaderNodeObjectInfo")
    mu = nt.nodes.new("ShaderNodeMath"); mu.operation = "MULTIPLY"; mu.inputs[1].default_value = 12.0; mu.use_clamp = True
    m2 = nt.nodes.new("ShaderNodeMath"); m2.operation = "MULTIPLY_ADD"; m2.inputs[1].default_value = k; m2.inputs[2].default_value = 0.004
    nt.links.new(oi.outputs["Alpha"], mu.inputs[0]); nt.links.new(mu.outputs[0], m2.inputs[0]); nt.links.new(m2.outputs[0], em.inputs["Strength"])
    out = nt.nodes.new("ShaderNodeOutputMaterial"); nt.links.new(em.outputs[0], out.inputs[0])
    return m


def glass_mat():
    """a thin coated front element: mostly clear, a mirror at glancing angles, with the violet of a lens coating"""
    m, nt = nt_new("glass")
    tr = nt.nodes.new("ShaderNodeBsdfTransparent")
    gl = nt.nodes.new("ShaderNodeBsdfGlossy"); gl.inputs["Roughness"].default_value = 0.015; gl.inputs["Color"].default_value = (0.86, 0.78, 1.0, 1)
    fr = nt.nodes.new("ShaderNodeFresnel"); fr.inputs["IOR"].default_value = 1.55
    k = nt.nodes.new("ShaderNodeMath"); k.operation = "MULTIPLY_ADD"; k.inputs[1].default_value = 1.6; k.inputs[2].default_value = 0.03
    nt.links.new(fr.outputs[0], k.inputs[0]); k.use_clamp = True
    mx = nt.nodes.new("ShaderNodeMixShader")
    nt.links.new(k.outputs[0], mx.inputs[0]); nt.links.new(tr.outputs[0], mx.inputs[1]); nt.links.new(gl.outputs[0], mx.inputs[2])
    out = nt.nodes.new("ShaderNodeOutputMaterial"); nt.links.new(mx.outputs[0], out.inputs[0])
    return m


def disc_mat(name="disc", sweep_deg=62.0, full_k=0.8):
    """a spinning propeller as a camera sees it: two smeared blades over a faint full disc, orange tips drawn into a ring.
    A slower propeller smears through a smaller angle."""
    n = 256
    y, x = np.mgrid[0:n, 0:n]
    u, v = (x + 0.5) / n * 2 - 1, (y + 0.5) / n * 2 - 1
    r = np.sqrt(u * u + v * v); th = np.arctan2(v, u)
    chord = (0.10 + 0.20 * np.sin(np.pi * np.clip(r * 1.25, 0, 1)) * (1 - 0.55 * r)) / np.maximum(r, 0.06)     # blade's angular width at r
    sweep = math.radians(sweep_deg)
    a = np.zeros_like(r)
    for ph in (0.0, math.pi):
        dth = np.abs((th - ph + math.pi) % TAU - math.pi)
        # a box (the blade) dragged along the sweep: a trapezoid in angle
        cov = np.clip((sweep / 2 + chord / 2 - dth) / np.maximum(chord, 1e-3), 0, 1) * np.minimum(chord / sweep, 1.0)
        a += cov * (0.55 + 0.45 * np.clip((sweep / 2 - dth) / sweep + 0.5, 0, 1))
    full = chord * 2 / TAU                                   # what a much longer exposure would leave
    alpha = np.clip(1.5 * a + full_k * full, 0, 0.93)
    edge = np.clip((1.0 - r) / 0.025, 0, 1) * np.clip((r - 0.06) / 0.02, 0, 1)
    alpha = alpha * edge
    tip = np.clip(1 - np.abs(r - 0.93) / 0.045, 0, 1)
    col = np.stack([0.07 + 0.8 * tip, 0.07 + 0.28 * tip, 0.075 - 0.03 * tip, alpha], 2).astype(np.float32)
    img = np_image(name, col)
    m, nt = nt_new(name)
    tex = nt.nodes.new("ShaderNodeTexImage"); tex.image = img; tex.extension = "CLIP"
    p = nt.nodes.new("ShaderNodeBsdfPrincipled"); p.inputs["Roughness"].default_value = 0.6; p.inputs["Specular IOR Level"].default_value = 0.2
    nt.links.new(tex.outputs["Color"], p.inputs["Base Color"]); nt.links.new(tex.outputs["Alpha"], p.inputs["Alpha"])
    out = nt.nodes.new("ShaderNodeOutputMaterial"); nt.links.new(p.outputs[0], out.inputs[0])
    return m


MATS = [
    principled("shell", (0.50, 0.50, 0.48), 0.52, fake=True, spec=0.4, bump=900.0, rv=0.12, wear=((0.20, 0.19, 0.18), 1.0, 0.6, 0.0)),
    principled("belly", (0.20, 0.205, 0.215), 0.47, bump=420.0, rv=0.10, wear=((0.55, 0.55, 0.55), 0.9, 0.55, 0.0)),
    principled("arm", (0.030, 0.031, 0.035), 0.5, coat=0.08, coat_rough=0.3, bump=520.0, rv=0.14, wear=((0.30, 0.30, 0.30), 0.7, 0.45, 0.85)),
    principled("metal", (0.42, 0.36, 0.33), 0.30, metal=1.0, rv=0.07, wear=((0.75, 0.72, 0.70), 0.5, 0.45, 0.0)),          # warm anodised aluminium
    principled("copper", (0.85, 0.42, 0.22), 0.3, metal=1.0, fake=False),
    principled("rubber", (0.018, 0.018, 0.02), 0.5, wear=((0.2, 0.2, 0.2), 0.3, 0.4, 0.9)),
    emit_obj("led", LED_E, see_through=True),
    emit_obj("band", LED_E * 0.3),
    glass_mat(),
    principled("inner", (0.004, 0.004, 0.008), 0.3, coat=1.0, fake=False, coat_rough=0.03),
    emit_const("navr", (1.0, 0.08, 0.04), 2.5),
    emit_const("navg", (0.1, 1.0, 0.25), 2.0),
    disc_mat(),
    principled("gloss", (0.012, 0.012, 0.015), 0.10, coat=1.0, fake=False),
    disc_mat("disc1", 14.0, 0.0),          # just starting: the blades still show
    disc_mat("disc2", 34.0, 0.35),
    sticker_mat(),
]

# ------------------------------------------------------------------ scene: what stays for every frame of a batch
MESH = dict(hi=build_drone("hi", True, True), lo=build_drone("lo", False, True), lo_static=build_drone("lo_static", False, False),
            hi_static=build_drone("hi_static", True, False), hero=build_drone("hero", True, True, sticker=True))
print("hi mesh: %d faces, lo: %d" % (len(MESH["hi"].polygons), len(MESH["lo"].polygons)))
bpy.context.preferences.edit.keyframe_new_interpolation_type = "LINEAR"
w = bpy.data.worlds.new("w"); sc.world = w; w.use_nodes = True
wn = w.node_tree
et = wn.nodes.new("ShaderNodeTexEnvironment"); et.image = np_image("env", np.load(str(ST["env"])))
wn.links.new(et.outputs["Color"], wn.nodes["Background"].inputs["Color"])

# deck material: paint, puddles, and the light of the drones standing on it (a light map, new every frame)
DM, dnt = nt_new("deck")
tex = dnt.nodes.new("ShaderNodeTexImage"); tex.image = bpy.data.images.load(str(ST["deck_png"]))
LT = dnt.nodes.new("ShaderNodeTexImage"); LT.interpolation = "Cubic"
p = dnt.nodes.new("ShaderNodeBsdfPrincipled")
dnt.links.new(tex.outputs["Color"], p.inputs["Base Color"])
tc = dnt.nodes.new("ShaderNodeTexCoord")
nz = dnt.nodes.new("ShaderNodeTexNoise"); nz.inputs["Scale"].default_value = 0.55; nz.inputs["Detail"].default_value = 4
dnt.links.new(tc.outputs["Object"], nz.inputs["Vector"])
ramp = dnt.nodes.new("ShaderNodeMapRange")
ramp.inputs[1].default_value = 0.60; ramp.inputs[2].default_value = 0.74; ramp.inputs[3].default_value = 0.72; ramp.inputs[4].default_value = 0.34          # dry anti-slip paint to shallow standing water
dnt.links.new(nz.outputs["Fac"], ramp.inputs[0]); dnt.links.new(ramp.outputs[0], p.inputs["Roughness"])
n2 = dnt.nodes.new("ShaderNodeTexNoise"); n2.inputs["Scale"].default_value = 260.0
dnt.links.new(tc.outputs["Object"], n2.inputs["Vector"])
bp = dnt.nodes.new("ShaderNodeBump"); bp.inputs["Distance"].default_value = 0.002
dnt.links.new(ramp.outputs[0], bp.inputs["Strength"]); dnt.links.new(n2.outputs["Fac"], bp.inputs["Height"]); dnt.links.new(bp.outputs[0], p.inputs["Normal"])
em = dnt.nodes.new("ShaderNodeEmission")
mu = dnt.nodes.new("ShaderNodeMixRGB"); mu.blend_type = "MULTIPLY"; mu.inputs[0].default_value = 1.0
dnt.links.new(LT.outputs["Color"], mu.inputs[1]); dnt.links.new(tex.outputs["Color"], mu.inputs[2])
dnt.links.new(mu.outputs[0], em.inputs["Color"]); em.inputs["Strength"].default_value = float(os.environ.get("LMK", 1.2))
ad = dnt.nodes.new("ShaderNodeAddShader"); out = dnt.nodes.new("ShaderNodeOutputMaterial")
dnt.links.new(p.outputs[0], ad.inputs[0]); dnt.links.new(em.outputs[0], ad.inputs[1]); dnt.links.new(ad.outputs[0], out.inputs[0])

r_ = sc.render
r_.engine = "CYCLES"
r_.film_transparent = True
r_.threads_mode = "FIXED"; r_.threads = 2
cy = sc.cycles
cy.device = "CPU"
cy.use_adaptive_sampling = True; cy.adaptive_threshold = float(os.environ.get("NOISE", 0.03)); cy.adaptive_min_samples = 8
cy.use_denoising = True; cy.denoiser = "OPENIMAGEDENOISE"; cy.denoising_input_passes = "RGB_ALBEDO_NORMAL"
try:
    cy.denoising_prefilter = "FAST"
except Exception:
    pass
cy.max_bounces = 4; cy.diffuse_bounces = 2; cy.glossy_bounces = 3; cy.transmission_bounces = 3; cy.volume_bounces = 0
cy.transparent_max_bounces = 8
cy.caustics_reflective = False; cy.caustics_refractive = False
cy.sample_clamp_indirect = 4.0; cy.sample_clamp_direct = 0.0
cy.use_light_tree = True
cy.use_auto_tile = True; cy.tile_size = 512
cy.filter_width = 1.5
r_.use_motion_blur = True; r_.motion_blur_shutter = 1.0; r_.motion_blur_position = "START"      # frame 1 -> frame 2 is the open shutter
sc.view_settings.view_transform = "Raw"
bpy.context.view_layer.use_pass_z = True
sc.use_nodes = True
cnt = sc.node_tree; cnt.nodes.clear()
rl = cnt.nodes.new("CompositorNodeRLayers")
FO = cnt.nodes.new("CompositorNodeOutputFile")
FO.format.file_format = "OPEN_EXR"; FO.format.color_mode = "RGBA"; FO.format.color_depth = "32"
FO.file_slots.clear(); FO.file_slots.new("rgba"); FO.file_slots.new("z")
cnt.links.new(rl.outputs["Image"], FO.inputs["rgba"]); cnt.links.new(rl.outputs["Depth"], FO.inputs["z"])
cm = cnt.nodes.new("CompositorNodeComposite"); cnt.links.new(rl.outputs["Image"], cm.inputs[0])


def light_tree(light, k):
    light.use_nodes = True
    nt = light.node_tree
    em = nt.nodes["Emission"]
    lf = nt.nodes.new("ShaderNodeLightFalloff"); lf.inputs["Strength"].default_value = k; lf.inputs["Smooth"].default_value = 0.004
    nt.links.new(lf.outputs["Linear"], em.inputs["Strength"])


def cam_matrix(pos, tgt, roll=0.0):
    pos, tgt = Vector(pos), Vector(tgt)
    f = (tgt - pos).normalized(); r = f.cross(Vector((0, 0, 1))).normalized(); u = r.cross(f)
    r, u = r * math.cos(roll) + u * math.sin(roll), u * math.cos(roll) - r * math.sin(roll)
    M = Matrix((r, u, -f)).transposed().to_4x4(); M.translation = pos
    return M


def key2(ob, a, b):
    """the object is at a when the shutter opens (frame 1) and at b when it closes (frame 2)"""
    ob.location = a; ob.keyframe_insert("location", frame=1)
    ob.location = b; ob.keyframe_insert("location", frame=2)


def do_job(ST, OUT, SCALE, SAMPLES):
    t1 = time.time()
    old = bpy.data.collections.get("show")
    if old:
        for o in list(old.objects):
            d = o.data
            bpy.data.objects.remove(o, do_unlink=True)
            if isinstance(d, (bpy.types.Light, bpy.types.Camera)):
                (bpy.data.lights if isinstance(d, bpy.types.Light) else bpy.data.cameras).remove(d)
        bpy.data.collections.remove(old)
    for a in list(bpy.data.actions):
        bpy.data.actions.remove(a)
    for m in list(bpy.data.meshes):
        if m.name.startswith("tmp_"):
            bpy.data.meshes.remove(m)
    col = bpy.data.collections.new("show"); sc.collection.children.link(col)
    A = float(ST["amb"])
    MB = bool(ST["mb"])
    r_.use_motion_blur = MB
    hero_mesh = None
    spin = float(ST["hero_spin"])
    if spin < 0.999:           # the hero's propellers running up: still blades, then a narrow smear, then the full disc
        if spin < 0.04:
            hero_mesh = build_drone("tmp_hero", True, False, ang=float(ST["hero_ang"]), sticker=True)
        else:
            hero_mesh = build_drone("tmp_hero", True, True, DISC1 if spin < 0.3 else (DISC2 if spin < 0.7 else DISC), float(ST["hero_ang"]), sticker=True)
    idx = ST["idx"]
    for i in range(len(ST["pos"])):
        sz = float(ST["size"][i])
        if sz < 0.02:
            continue
        lod = int(ST["lod"][i])
        me = MESH[("hi", "lo", "lo_static")[lod]]
        if int(idx[i]) == 0:
            me = hero_mesh if hero_mesh is not None else MESH["hero"]
        ob = bpy.data.objects.new("d%d" % i, me)
        up = Vector(ST["up"][i]).normalized()
        yaw = float(ST["yaw"][i])
        fx = Vector((math.cos(yaw), math.sin(yaw), 0.0))
        fx = (fx - up * fx.dot(up)).normalized()
        fy = up.cross(fx)
        M = Matrix((fx, fy, up)).transposed().to_4x4()
        M.translation = Vector(ST["pos"][i])
        ob.matrix_world = M
        if sz < 0.999:
            ob.scale = (sz, sz, sz)
        ob.color = tuple(float(v) for v in ST["col"][i])
        ob.pass_index = 1 if ST["fake"][i] else 0
        col.objects.link(ob)
        if MB and ST["keyed"][i]:
            key2(ob, Vector(ST["pos_a"][i]), Vector(ST["pos_b"][i]))

    LAMP = float(os.environ.get("LAMP", 45.0))
    for i in range(len(ST["l_pos"])):
        c = ST["l_col"][i]
        if c.max() <= 0:
            continue
        L = bpy.data.lights.new("lamp%d" % i, "POINT")
        L.color = tuple(float(v) for v in c / c.max()); L.energy = 1.0; L.shadow_soft_size = 0.02
        light_tree(L, LAMP * float(c.max()))
        o = bpy.data.objects.new("lamp%d" % i, L); o.location = Vector(ST["l_pos"][i]); col.objects.link(o)
        # the strip around the waist throws a little light on the arms and propellers
        upv = Vector(ST["l_up"][i])
        L2 = bpy.data.lights.new("waist%d" % i, "POINT")
        L2.color = L.color; L2.energy = 1.0; L2.shadow_soft_size = 0.05
        light_tree(L2, LAMP * 0.10 * float(c.max()))
        o2 = bpy.data.objects.new("waist%d" % i, L2); o2.location = Vector(ST["l_pos"][i]) + upv * 0.158; col.objects.link(o2)

    # cold rim light from behind the hero, high: the moon, or a tower lamp on the quay
    sun = bpy.data.lights.new("rim", "SUN")
    sun.energy = float(os.environ.get("RIM", 0.8)) * A; sun.color = (0.50, 0.68, 1.0); sun.angle = math.radians(2.5)
    so = bpy.data.objects.new("rim", sun)
    so.rotation_euler = Vector((0.42, -0.80, -0.36)).to_track_quat("-Z", "Y").to_euler()
    col.objects.link(so)
    # and a low teal kicker from behind the other shoulder, as if from the quay's floodlights
    k2 = bpy.data.lights.new("kick", "SUN"); k2.energy = float(os.environ.get("KICK", 0.25)) * A * (1 - 0.6 * A); k2.color = (0.35, 0.75, 0.9); k2.angle = math.radians(6)
    ko = bpy.data.objects.new("kick", k2)
    ko.rotation_euler = Vector((-0.62, -0.74, 0.10)).to_track_quat("-Z", "Y").to_euler()
    col.objects.link(ko)
    # the hero gets its own rim: a narrow cold spot from behind and above that travels with it. In the dark it is all there is.
    if float(ST["hero_dist"]) < 12:
        dvec = Vector((0.42, -0.80, -0.36)).normalized()
        sp = bpy.data.lights.new("herorim", "SPOT"); sp.energy = float(os.environ.get("SPOT", 700.0)) * (0.55 + 0.45 * A); sp.color = (0.55, 0.72, 1.0)
        sp.spot_size = math.radians(16); sp.spot_blend = 0.6; sp.shadow_soft_size = 0.14
        spo = bpy.data.objects.new("herorim", sp); spo.location = Vector(ST["hero"]) - dvec * 3.5
        spo.rotation_euler = dvec.to_track_quat("-Z", "Y").to_euler(); col.objects.link(spo)
        # a second thin rim from the other side, so the outline closes
        d2 = Vector((-0.75, -0.55, -0.30)).normalized()
        s2 = bpy.data.lights.new("herorim2", "SPOT"); s2.energy = float(os.environ.get("SPOT2", 260.0)) * (1 - 0.8 * A);      # once its own lamp is on, that side is left in shadow s2.color = (0.45, 0.62, 1.0)
        s2.spot_size = math.radians(16); s2.spot_blend = 0.6; s2.shadow_soft_size = 0.14
        s2o = bpy.data.objects.new("herorim2", s2); s2o.location = Vector(ST["hero"]) - d2 * 3.5
        s2o.rotation_euler = d2.to_track_quat("-Z", "Y").to_euler(); col.objects.link(s2o)
        # and a soft panel by the lens that only mirrors can see: the catchlight in the glass eye, the sheen on the bells
        ar = bpy.data.lights.new("eyelight", "AREA"); ar.energy = float(os.environ.get("EYE", 9.0)) * (1 - 0.7 * A) * (0.02 + 0.98 * float(ST["col"][list(idx).index(0)][3])) * A; ar.size = 0.32; ar.color = (0.8, 0.88, 1.0)
        aro = bpy.data.objects.new("eyelight", ar)
        apos = Vector(ST["cam_pos"]) + Vector(ST["cam_r"]) * 0.5 + Vector(ST["cam_u"]) * 0.35
        aro.location = apos; aro.rotation_euler = (Vector(ST["hero"]) - apos).to_track_quat("-Z", "Y").to_euler()
        aro.visible_diffuse = False; col.objects.link(aro)
    wn.nodes["Background"].inputs["Strength"].default_value = float(os.environ.get("ENV", 0.45)) * A

    if bool(ST["deck"]):
        x0, x1, y0, y1 = [float(v) for v in ST["deck_rect"]]
        z = float(ST["deck_z"])
        me = bpy.data.meshes.new("tmp_deck")
        me.from_pydata([(x0, y0, z), (x1, y0, z), (x1, y1, z), (x0, y1, z), (x0, y0, 0), (x1, y0, 0), (x1, y1, 0), (x0, y1, 0)], [],
                       [(0, 1, 2, 3), (4, 5, 1, 0), (5, 6, 2, 1), (6, 7, 3, 2), (7, 4, 0, 3)])
        lay = me.uv_layers.new(name="uv")
        uvs = [(0, 0), (1, 0), (1, 1), (0, 1)] + [(0, 0)] * 16
        lay.data.foreach_set("uv", np.array(uvs, np.float32).ravel())
        old_img = LT.image
        LT.image = np_image("lm", ST["lm"][::-1])
        if old_img is not None:
            bpy.data.images.remove(old_img)
        me.materials.append(DM)
        col.objects.link(bpy.data.objects.new("deck", me))

    cd = bpy.data.cameras.new("cam"); co = bpy.data.objects.new("cam", cd); col.objects.link(co); sc.camera = co
    co.rotation_mode = "QUATERNION"
    Ma, Mb, Mm = cam_matrix(ST["cam_pos_a"], ST["cam_tgt_a"], float(ST["roll_a"])), cam_matrix(ST["cam_pos_b"], ST["cam_tgt_b"], float(ST["roll_b"])), cam_matrix(ST["cam_pos"], ST["cam_tgt"], float(ST["roll"]))
    if MB:
        qa, qb = Ma.to_quaternion(), Mb.to_quaternion()
        if qa.dot(qb) < 0:
            qb = -qb
        co.location = Ma.translation; co.rotation_quaternion = qa
        co.keyframe_insert("location", frame=1); co.keyframe_insert("rotation_quaternion", frame=1)
        co.location = Mb.translation; co.rotation_quaternion = qb
        co.keyframe_insert("location", frame=2); co.keyframe_insert("rotation_quaternion", frame=2)
    else:
        co.location = Mm.translation; co.rotation_quaternion = Mm.to_quaternion()
    cd.sensor_fit = "VERTICAL"; cd.sensor_height = 36.0
    cd.lens = 18.0 / math.tan(math.radians(float(ST["vfov"]) / 2))
    cd.clip_start = 0.02; cd.clip_end = 2000
    cd.dof.use_dof = float(ST["fstop"]) < 16
    cd.dof.focus_distance = float(ST["focus"]); cd.dof.aperture_fstop = float(ST["fstop"]); cd.dof.aperture_blades = 0

    r_.resolution_x, r_.resolution_y = int(1080 * SCALE), int(1920 * SCALE); r_.resolution_percentage = 100
    cy.samples = SAMPLES
    cy.sample_clamp_direct = 6.0 if int(ST["seed"]) == 0 and float(ST["amb"]) < 0.5 else 0.0      # dark frames: no hot single samples on the metal
    cy.seed = int(ST["seed"])
    tmp = os.path.join(TMPD, "out")
    FO.base_path = tmp
    sc.frame_set(1)
    t2 = time.time()
    bpy.ops.render.render(write_still=False)
    t3 = time.time()
    for nm in ("rgba", "z"):
        p = os.path.join(tmp, nm + "0001.exr")
        im = bpy.data.images.load(p)
        wd, ht = im.size
        a = np.empty(wd * ht * 4, np.float32); im.pixels.foreach_get(a)
        a = a.reshape(ht, wd, 4)[::-1]
        bpy.data.images.remove(im)
        os.remove(p)
        np.save(OUT + "_" + nm + ".tmp.npy", a.astype(np.float16) if nm == "rgba" else np.minimum(a[..., 0], 60000).astype(np.float16 if False else np.float32))
    os.replace(OUT + "_z.tmp.npy", OUT + "_z.npy")
    os.replace(OUT + "_rgba.tmp.npy", OUT + "_rgba.npy")          # the rgba file appearing means the frame's layer is complete
    print("BLENDER %s build %.1fs render %.1fs total %.1fs  (%dx%d, %d samples, %d objects, mb %s)" % (
        os.path.basename(OUT), t2 - t1, t3 - t2, time.time() - t1, r_.resolution_x, r_.resolution_y, SAMPLES, len(col.objects), MB), flush=True)


for j, job in enumerate(JOBS):
    try:
        do_job(dict(np.load(job[0], allow_pickle=True)), job[1], float(job[2]) if len(job) > 2 else 1.0, int(job[3]) if len(job) > 3 else 40)
    except Exception as e:
        import traceback
        traceback.print_exc()
        print("BLFAIL %s %s" % (job[1], e), flush=True)
import shutil
shutil.rmtree(TMPD, ignore_errors=True)
