"""kit: the plain tools build.py is written with. Geometry: quads collected per object and material, walls with
openings cut in them, tubes, lofts, sheets. Shading: a small algebra so node graphs read like the maths they are."""
import bpy, math, os
import numpy as np

ENV = lambda k, d: float(os.environ.get(k, d))
PIX = 0.002                                   # the angle one pixel sees; render.setup() sets it
RUST = []                                     # (x, y, z, radius, run length, direction): where steel meets tile

# ================================================================================================= geometry
class Geo:
    """Collects quads (with tile coordinates in metres) per object and material; smooth parts share their corners."""
    def __init__(s):
        s.parts = {}; s.obj = "place"; s.M = None
    def quad(s, pts, uv, mat="tile", smooth=False):
        if s.M: pts = [s.M(p) for p in pts]
        d = s.parts.setdefault((s.obj, mat), {False: ([], []), True: ([], [])})[bool(smooth)]
        d[0].append(pts); d[1].append(uv)
    def objects(s, col, material):
        out = {}
        for (obj, mat), d in s.parts.items():
            vs, idxs, uvs, sm = [], [], [], []; base = 0
            for smooth in (False, True):
                pts, uv = d[smooth]
                if not pts: continue
                v = np.array(pts, np.float32).reshape(-1, 3)
                idx = np.arange(len(v), dtype=np.int32)
                if smooth:
                    key = np.round(v / 2e-4).astype(np.int64)
                    _, first, idx = np.unique(key, axis=0, return_index=True, return_inverse=True)
                    v = v[first]; idx = idx.astype(np.int32).ravel()
                vs.append(v); idxs.append(idx + base); base += len(v)
                uvs.append(np.array(uv, np.float32).reshape(-1, 2)); sm.append(np.full(len(pts), smooth, bool))
            v = np.concatenate(vs); idx = np.concatenate(idxs); uv = np.concatenate(uvs); sm = np.concatenate(sm)
            n = len(idx) // 4
            me = bpy.data.meshes.new(mat)
            me.vertices.add(len(v)); me.vertices.foreach_set("co", v.ravel())
            me.loops.add(n * 4); me.loops.foreach_set("vertex_index", idx)
            me.polygons.add(n)
            me.polygons.foreach_set("loop_start", np.arange(0, n * 4, 4, dtype=np.int32))
            me.polygons.foreach_set("loop_total", np.full(n, 4, np.int32))
            me.polygons.foreach_set("use_smooth", sm)
            lay = me.uv_layers.new(name="uv"); lay.data.foreach_set("uv", uv.ravel())
            me.update(calc_edges=True)
            me.materials.append(material(mat))
            ob = bpy.data.objects.new(obj + ":" + mat, me); col.objects.link(ob)
            out.setdefault(obj, []).append(ob)
        return out

G = Geo()

def part(name, M=None):
    """What follows belongs to this object (it can be moved later), built through the mapping M."""
    G.obj = name; G.M = M

def flat(a, b):
    """A straight wall from a to b (plan view). The room is on the left; depth goes into the wall, to the right."""
    a = np.array(a, float); b = np.array(b, float); L = float(np.linalg.norm(b - a)); d = (b - a) / L; n = np.array([d[1], -d[0]])
    def fn(u, z, dep=0.0):
        p = a + d * u + n * dep
        return (p[0], p[1], z)
    return fn, L, float(a @ d), False

def ring(cx, cy, R):
    """The inside of a round wall, walked counter-clockwise."""
    def fn(u, z, dep=0.0):
        return (cx + (R + dep) * math.cos(u / R), cy + (R + dep) * math.sin(u / R), z)
    return fn, 2 * math.pi * R, 0.0, True

def wall(W, z0, z1, ops=(), mat="tile"):
    """One face of a wall with openings cut in it: arches or rectangles, with jambs and soffit as deep as the wall
    (or a function of the place along the wall), or blind niches with a back."""
    fn, L, uo, curved = W
    def rect(ua, ub, za, zb, dep=None):
        if ub - ua < 1e-6 or zb - za < 1e-6: return
        n = max(1, int(math.ceil((ub - ua) / 0.2))) if curved else 1
        for i in range(n):
            p, q = ua + (ub - ua) * i / n, ua + (ub - ua) * (i + 1) / n
            dp, dq = (dep(p), dep(q)) if dep else (0.0, 0.0)
            G.quad([fn(p, za, dp), fn(q, za, dq), fn(q, zb, dq), fn(p, zb, dp)], [(uo + p, za), (uo + q, za), (uo + q, zb), (uo + p, zb)], mat, curved)
    cur = 0.0
    for o in sorted(ops, key=lambda o: o["c"]):
        c, w, top = o["c"], o["w"], o["top"]; sill = o.get("sill", z0); arch = o.get("arch", True)
        rise = o.get("rise", w / 2) if arch else 0.0
        dep = o.get("depth", 0.0); D = dep if callable(dep) else (lambda u, dep=dep: dep)
        ua, ub = c - w / 2, c + w / 2
        rect(cur, ua, z0, z1); cur = ub
        rect(ua, ub, z0, sill)
        if arch:
            th = np.linspace(math.pi, 0, o.get("n", 28) + 1)
            us = c + w / 2 * np.cos(th); hs = top + rise * np.sin(th)
        else:
            us = np.array([ua, ub]); hs = np.array([top, top])
        for i in range(len(us) - 1):                                      # the wall above the opening
            a, b = float(us[i]), float(us[i + 1]); ha, hb = float(hs[i]), float(hs[i + 1])
            if z1 - max(ha, hb) > 1e-6:
                G.quad([fn(a, ha), fn(b, hb), fn(b, z1), fn(a, z1)], [(uo + a, ha), (uo + b, hb), (uo + b, z1), (uo + a, z1)], mat, curved)
        if o.get("soffit", True) and D(c) > 1e-6:
            for u_ in (ua, ub):                                           # jambs
                d_ = D(u_)
                if top - sill > 1e-6:
                    G.quad([fn(u_, sill, 0), fn(u_, sill, d_), fn(u_, top, d_), fn(u_, top, 0)], [(0, sill), (d_, sill), (d_, top), (0, top)], mat)
            s_ = top
            for i in range(len(us) - 1):                                  # soffit: the tiles run on from the jamb
                a, b = float(us[i]), float(us[i + 1]); ha, hb = float(hs[i]), float(hs[i + 1])
                seg = math.hypot(b - a, hb - ha); da, db = D(a), D(b)
                G.quad([fn(a, ha, 0), fn(b, hb, 0), fn(b, hb, db), fn(a, ha, da)], [(0, s_), (0, s_ + seg), (db, s_ + seg), (da, s_)], mat, arch)
                s_ += seg
            if sill - z0 > 1e-6:
                G.quad([fn(ua, sill, 0), fn(ub, sill, 0), fn(ub, sill, D(ub)), fn(ua, sill, D(ua))], [(uo + ua, 0), (uo + ub, 0), (uo + ub, D(ub)), (uo + ua, D(ua))], mat)
        if o.get("back"):
            bm = o.get("backmat", mat)
            G.quad([fn(ua, sill, D(ua)), fn(ub, sill, D(ub)), fn(ub, top, D(ub)), fn(ua, top, D(ua))], [(uo + ua, sill), (uo + ub, sill), (uo + ub, top), (uo + ua, top)], bm)
            for i in range(len(us) - 1):
                a, b = float(us[i]), float(us[i + 1]); ha, hb = float(hs[i]), float(hs[i + 1])
                if max(ha, hb) - top > 1e-6:
                    G.quad([fn(a, top, D(a)), fn(b, top, D(b)), fn(b, hb, D(b)), fn(a, ha, D(a))], [(uo + a, top), (uo + b, top), (uo + b, hb), (uo + a, ha)], bm)
    rect(cur, L, z0, z1)

def slab(x0, x1, y0, y1, z, mat="tile"):
    G.quad([(x0, y0, z), (x1, y0, z), (x1, y1, z), (x0, y1, z)], [(x0, y0), (x1, y0), (x1, y1), (x0, y1)], mat)

def box(x0, x1, y0, y1, z0, z1, mat="tile", M=None, faces="xXyYzZ"):
    """A box; M maps its corners somewhere else (a door leaf on its hinge)."""
    M = M or (lambda p: p)
    F = {"x": ([(x0, y0), (x0, y1)], 0), "X": ([(x1, y0), (x1, y1)], 0), "y": ([(x0, y0), (x1, y0)], 1), "Y": ([(x0, y1), (x1, y1)], 1)}
    for f in faces:
        if f in F:
            (a, b), ax = F[f]
            ua, ub = (a[1], b[1]) if ax == 0 else (a[0], b[0])
            G.quad([M((a[0], a[1], z0)), M((b[0], b[1], z0)), M((b[0], b[1], z1)), M((a[0], a[1], z1))], [(ua, z0), (ub, z0), (ub, z1), (ua, z1)], mat)
        else:
            z = z0 if f == "z" else z1
            G.quad([M((x0, y0, z)), M((x1, y0, z)), M((x1, y1, z)), M((x0, y1, z))], [(x0, y0), (x1, y0), (x1, y1), (x0, y1)], mat)

def cyl(cx, cy, r, z0, z1, n=40, mat="tile"):
    for i in range(n):
        a, b = 2 * math.pi * i / n, 2 * math.pi * (i + 1) / n
        G.quad([(cx + r * math.cos(a), cy + r * math.sin(a), z0), (cx + r * math.cos(b), cy + r * math.sin(b), z0),
                (cx + r * math.cos(b), cy + r * math.sin(b), z1), (cx + r * math.cos(a), cy + r * math.sin(a), z1)],
               [(a * r, z0), (b * r, z0), (b * r, z1), (a * r, z1)], mat, True)

def annulus(cx, cy, r0, r1, z, n=96, mat="tile"):
    for i in range(n):
        a, b = 2 * math.pi * i / n, 2 * math.pi * (i + 1) / n
        pts = [(cx + r * math.cos(t), cy + r * math.sin(t), z) for r, t in ((r0, a), (r1, a), (r1, b), (r0, b))]
        G.quad(pts, [(p[0], p[1]) for p in pts], mat)

def spline(pts, n=12):
    """A smooth curve through points (Catmull-Rom)."""
    p = np.array(pts, float); p = np.concatenate([[2 * p[0] - p[1]], p, [2 * p[-1] - p[-2]]])
    out = []
    for i in range(1, len(p) - 2):
        for u in np.linspace(0, 1, n, endpoint=False):
            out.append(0.5 * ((2 * p[i]) + (-p[i - 1] + p[i + 1]) * u + (2 * p[i - 1] - 5 * p[i] + 4 * p[i + 1] - p[i + 2]) * u**2 + (-p[i - 1] + 3 * p[i] - 3 * p[i + 1] + p[i + 2]) * u**3))
    out.append(p[-2])
    return np.array(out)

def sweep(pts, prof, mat, closed=True):
    """Sweeps a profile (side, up) along a curve, keeping it upright: rails, the slide."""
    pts = np.array(pts, float)
    tan = np.gradient(pts, axis=0); tan /= np.linalg.norm(tan, axis=1)[:, None]
    rings = []
    for p, t in zip(pts, tan):
        side = np.cross(t, (0, 0, 1.0))
        if np.linalg.norm(side) < 1e-3: side = np.array([1.0, 0, 0])
        side /= np.linalg.norm(side); up = np.cross(side, t)
        rings.append([p + side * a + up * b for a, b in prof])
    m = len(prof); s_ = 0.0
    for i in range(len(rings) - 1):
        ds = float(np.linalg.norm(pts[i + 1] - pts[i]))
        for j in range(m if closed else m - 1):
            k = (j + 1) % m
            G.quad([rings[i][j], rings[i + 1][j], rings[i + 1][k], rings[i][k]], [(s_, j * 0.05), (s_ + ds, j * 0.05), (s_ + ds, k * 0.05), (s_, k * 0.05)], mat, True)
        s_ += ds

def tube(pts, r, mat="steel", n=10):
    sweep(pts, [(r * math.cos(2 * math.pi * i / n), r * math.sin(2 * math.pi * i / n)) for i in range(n)], mat)

def loft(pts, r1, r2, mat, hint=(1, 0, 0), n=12, power=2.6, sub=8):
    """A moulded limb: a rounded-square section (half widths r1 along the hint, r2 across it; numbers or one per
    point) carried along a smooth curve without twisting. Closed at both ends."""
    k = len(pts)
    pts = spline(pts, sub) if sub else np.array(pts, float)
    m = len(pts)
    rad = lambda r: np.interp(np.linspace(0, 1, m), np.linspace(0, 1, k), np.broadcast_to(np.array(r, float), (k,)))
    r1, r2 = rad(r1), rad(r2)
    tan = np.gradient(pts, axis=0); tan /= np.linalg.norm(tan, axis=1)[:, None]
    a = np.array(hint, float); rings = []
    th = 2 * math.pi * (np.arange(n) + 0.5) / n
    cs = np.sign(np.cos(th)) * np.abs(np.cos(th)) ** (2 / power); sn = np.sign(np.sin(th)) * np.abs(np.sin(th)) ** (2 / power)
    for i in range(m):
        a = a - (a @ tan[i]) * tan[i]; a /= np.linalg.norm(a); b = np.cross(tan[i], a)
        rings.append([pts[i] + a * r1[i] * cs[j] + b * r2[i] * sn[j] for j in range(n)])
    for i in range(m - 1):
        for j in range(n):
            q = (j + 1) % n
            G.quad([rings[i][j], rings[i + 1][j], rings[i + 1][q], rings[i][q]], [(i * 0.02, j * 0.02), (i * 0.02 + 0.02, j * 0.02), (i * 0.02 + 0.02, q * 0.02), (i * 0.02, q * 0.02)], mat, True)
    for R in (rings[0], rings[-1]):
        for j in range(n // 2 - 1):
            G.quad([R[j], R[j + 1], R[n - 2 - j], R[n - 1 - j]], [(0, 0), (0.02, 0), (0.02, 0.02), (0, 0.02)], mat, True)

def sheet(f, nu, nv, th, mat):
    """A moulded panel: the surface f(u, v) for u, v in -1..1, th thick, with soft rims. f may return None: a slot."""
    us, vs = np.linspace(-1, 1, nu + 1), np.linspace(-1, 1, nv + 1)
    top = [[f(u, v) for v in vs] for u in us]
    ok = lambda i, j: all(top[a][b] is not None for a, b in ((i, j), (i + 1, j), (i + 1, j + 1), (i, j + 1)))
    dn = lambda p: (p[0], p[1], p[2] - th)
    uv = [(0, 0), (0.02, 0), (0.02, 0.02), (0, 0.02)]
    for i in range(nu):
        for j in range(nv):
            if not ok(i, j): continue
            c = [top[i][j], top[i + 1][j], top[i + 1][j + 1], top[i][j + 1]]
            G.quad(c, uv, mat, True); G.quad([dn(p) for p in c[::-1]], uv, mat, True)
            for e, (di, dj) in enumerate(((0, -1), (1, 0), (0, 1), (-1, 0))):       # a rim wherever the panel stops
                ii, jj = i + di, j + dj
                if not (0 <= ii < nu and 0 <= jj < nv and ok(ii, jj)):
                    a, b = c[e], c[(e + 1) % 4]
                    G.quad([a, b, dn(b), dn(a)], uv, mat, True)

def lamp(x, y, sx, sy, z, group):
    """A flush light in the ceiling, with a thin steel rim."""
    G.quad([(x - sx / 2, y - sy / 2, z - 0.012), (x + sx / 2, y - sy / 2, z - 0.012), (x + sx / 2, y + sy / 2, z - 0.012), (x - sx / 2, y + sy / 2, z - 0.012)],
           [(0, 0), (1, 0), (1, 1), (0, 1)], "L:" + group)
    e = 0.025
    for (a, b, c, d) in ((x - sx / 2 - e, x + sx / 2 + e, y - sy / 2 - e, y - sy / 2), (x - sx / 2 - e, x + sx / 2 + e, y + sy / 2, y + sy / 2 + e),
                         (x - sx / 2 - e, x - sx / 2, y - sy / 2, y + sy / 2), (x + sx / 2, x + sx / 2 + e, y - sy / 2, y + sy / 2)):
        box(a, b, c, d, z - 0.02, z, "trim", faces="xXyYz")

def rust(x, y, z, r=0.08, run=0.5, way=-1):
    """Steel meets tile here: the tile shader stains the wall below (way -1) or above (+1, for the ceiling stairs)."""
    RUST.append((x, y, z, r, run, way))

# ================================================================================================= shading algebra
_T = None                                    # the node tree being written

def node(typ, **attrs):
    n = _T.nodes.new(typ)
    for k, v in attrs.items(): setattr(n, k, v)
    return n

def _put(sock, v):
    if v is None: return
    if isinstance(v, V): _T.links.new(v.o, sock)
    elif isinstance(v, (tuple, list)): sock.default_value = (*v, 1) if (sock.type == "RGBA" and len(v) == 3) else v
    elif sock.type == "RGBA": sock.default_value = (v, v, v, 1)
    else: sock.default_value = v

def _m(op, a, b=None, c=None, clamp=False):
    n = node("ShaderNodeMath", operation=op, use_clamp=clamp)
    for i, v in enumerate((a, b, c)): _put(n.inputs[i], v)
    return V(n.outputs[0])

def _c(blend, f, a, b):
    n = node("ShaderNodeMixRGB", blend_type=blend)
    _put(n.inputs[0], f); _put(n.inputs[1], a); _put(n.inputs[2], b)
    return V(n.outputs[0], True)

class V:
    """A number (or a colour) somewhere in the shader graph. Arithmetic on it adds nodes."""
    def __init__(s, sock, col=False): s.o = sock; s.col = col
    def _bin(s, op, o, swap=False):
        a, b = (o, s) if swap else (s, o)
        if s.col or (isinstance(o, V) and o.col) or isinstance(o, (tuple, list)):
            return _c({"MULTIPLY": "MULTIPLY", "ADD": "ADD", "SUBTRACT": "SUBTRACT"}[op], 1.0, a, b)
        return _m(op, a, b)
    def __add__(s, o): return s if _is(o, 0) else s._bin("ADD", o)
    def __radd__(s, o): return s if _is(o, 0) else s._bin("ADD", o, True)
    def __sub__(s, o): return s if _is(o, 0) else s._bin("SUBTRACT", o)
    def __rsub__(s, o): return s._bin("SUBTRACT", o, True)
    def __mul__(s, o): return s if _is(o, 1) else s._bin("MULTIPLY", o)
    def __rmul__(s, o): return s if _is(o, 1) else s._bin("MULTIPLY", o, True)
    def __truediv__(s, o): return _m("DIVIDE", s, o)
    def __rtruediv__(s, o): return _m("DIVIDE", o, s)
    def __pow__(s, o): return _m("POWER", s, o)
    def __neg__(s): return _m("MULTIPLY", s, -1.0)

def _is(o, v): return isinstance(o, (int, float)) and o == v
def _f1(op, py):
    return lambda a: _m(op, a) if isinstance(a, V) else py(a)
sin, cos, exp, sqrt, frac, floor = (_f1("SINE", math.sin), _f1("COSINE", math.cos), _f1("EXPONENT", math.exp), _f1("SQRT", math.sqrt),
                                    _f1("FRACT", lambda a: a % 1.0), _f1("FLOOR", math.floor))
fabs = _f1("ABSOLUTE", abs)
def lo(a, b): return _m("MINIMUM", a, b)
def hi(a, b): return _m("MAXIMUM", a, b)
def gt(a, b): return _m("GREATER_THAN", a, b)
def lt(a, b): return _m("LESS_THAN", a, b)
def clamp(a): return _m("ADD", a, 0.0, clamp=True)
def lerp(f, a, b): return a + f * (b - a)                       # numbers
def mix(f, a, b): return _c("MIX", f, a, b)                     # colours
def band(z, at, width): return clamp(1 - fabs(z - at) / width)  # 1 at a height, fading over a width

def xyz(v):
    n = node("ShaderNodeSeparateXYZ"); _T.links.new(v, n.inputs[0])
    return [V(o) for o in n.outputs]
def vec(x, y, z=0.0):
    n = node("ShaderNodeCombineXYZ")
    for i, v in enumerate((x, y, z)): _put(n.inputs[i], v)
    return n.outputs[0]
def _geo(): return node("ShaderNodeNewGeometry").outputs
def position(): return xyz(_geo()["Position"])
def uv():
    n = node("ShaderNodeUVMap"); n.uv_map = "uv"
    return xyz(n.outputs[0])[:2]
def island(): return V(_geo()["Random Per Island"])
def is_floor():                                                   # 1 on floors and ceilings, 0 on walls
    return gt(fabs(xyz(_geo()["Normal"])[2]), 0.5)
def looking_down(): return xyz(_geo()["Incoming"])[2]            # how steeply the lens looks at this point
def ray(kind): return V(node("ShaderNodeLightPath").outputs[kind])
def value(name, v=0.0):
    n = node("ShaderNodeValue"); n.name = name; n.outputs[0].default_value = v
    return V(n.outputs[0])
def pixel(flat_water=False):
    """How many metres one pixel covers on this surface."""
    g = _geo(); d = V(node("ShaderNodeCameraData").outputs["View Distance"])
    if flat_water: return d * PIX / hi(fabs(xyz(g["Incoming"])[2]), 0.03)
    n = node("ShaderNodeVectorMath", operation="DOT_PRODUCT"); _T.links.new(g["Normal"], n.inputs[0]); _T.links.new(g["Incoming"], n.inputs[1])
    return hi(d * PIX / hi(fabs(V(n.outputs[1])), ENV("GRAZE", 0.6)), 0.0005)
def joint(du, dv, px, g):
    """How much of this pixel is grout: joints stay thin lines far away and never shimmer."""
    def cover(d): return hi(lo(d + px * 0.5, g) - hi(d - px * 0.5, -g), 0.0) / px
    return clamp(1 - (1 - cover(du)) * (1 - cover(dv)))
def dice(a, b):
    """Four random numbers for the tile at column a, row b."""
    n = node("ShaderNodeTexWhiteNoise", noise_dimensions="2D"); n.inputs[0].default_value = (0, 0, 0)
    _T.links.new(vec(floor(a), floor(b)), n.inputs[0])
    return [V(n.outputs["Value"])] + xyz(n.outputs["Color"])
def noise(scale, at=None, detail=1.0, rough=0.5):
    n = node("ShaderNodeTexNoise")
    _T.links.new(vec(*at) if at else _geo()["Position"], n.inputs["Vector"])
    n.inputs["Scale"].default_value = scale; n.inputs["Detail"].default_value = detail; n.inputs["Roughness"].default_value = rough
    return V(n.outputs[0])
def picture(img, u, v):
    n = node("ShaderNodeTexImage"); n.image = img; n.interpolation = "Linear"; n.extension = "REPEAT"
    _T.links.new(vec(u, v), n.inputs[0])
    return V(n.outputs[0])
def facing(normal, blend=0.5):                                    # 0 looking straight at a surface, 1 along it
    n = node("ShaderNodeLayerWeight"); n.inputs["Blend"].default_value = blend
    if normal is not None: _T.links.new(normal, n.inputs["Normal"])
    return V(n.outputs["Facing"])
def relief(height, soft=0.0):
    """A surface normal from a height in metres; soft rounds every sharp edge by that radius."""
    n = node("ShaderNodeBump"); n.inputs["Strength"].default_value = 1.0; n.inputs["Distance"].default_value = 1.0
    _put(n.inputs["Height"], height)
    if soft > 0 and ENV("BEVEL_N", 2) > 0:
        b = node("ShaderNodeBevel", samples=int(ENV("BEVEL_N", 2))); b.inputs["Radius"].default_value = soft
        _T.links.new(b.outputs[0], n.inputs["Normal"])
    return n.outputs[0]

class Mat:
    """Starts a new material; the shader functions finish it."""
    def __init__(s, name):
        global _T
        s.mat = bpy.data.materials.new(name); s.mat.use_nodes = True; _T = s.mat.node_tree; _T.nodes.clear()
    def _done(s, shader):
        o = node("ShaderNodeOutputMaterial"); _T.links.new(shader, o.inputs[0])
        return s.mat
    def surface(s, col, rough, normal=None, **more):
        return s._done(surface(col, rough, normal, **more))
    def glow(s, col, strength):
        n = node("ShaderNodeEmission"); _put(n.inputs[0], col); _put(n.inputs[1], strength)
        return s._done(n.outputs[0])
    def blend(s, f, a, b):
        n = node("ShaderNodeMixShader"); _put(n.inputs[0], f); _T.links.new(a, n.inputs[1]); _T.links.new(b, n.inputs[2])
        return s._done(n.outputs[0])

def surface(col, rough, normal=None, **more):
    n = node("ShaderNodeBsdfPrincipled")
    _put(n.inputs["Base Color"], col); _put(n.inputs["Roughness"], rough)
    if normal is not None: _T.links.new(normal, n.inputs["Normal"])
    for k, v in more.items(): _put(n.inputs[k.replace("_", " ")], v)
    return n.outputs[0]
def mirror(rough, normal=None):
    n = node("ShaderNodeBsdfGlossy"); _put(n.inputs["Roughness"], rough)
    if normal is not None: _T.links.new(normal, n.inputs["Normal"])
    return n.outputs[0]
def clear(col):
    n = node("ShaderNodeBsdfTransparent"); _put(n.inputs[0], col)
    return n.outputs[0]
def blend(f, a, b):
    n = node("ShaderNodeMixShader"); _put(n.inputs[0], f); _T.links.new(a, n.inputs[1]); _T.links.new(b, n.inputs[2])
    return n.outputs[0]

def plain(name, col, rough, metal=0.0, coat=0.0, grain=0.0, dirt=None, dirt_at=0.55, dirt_scale=3.0, edge=6.0):
    """A simple painted, plastic or steel surface, with a little grain and (dirt) blotches of another colour."""
    m = Mat(name)
    c, r, nrm = col, rough, None
    if grain:
        g = noise(grain, detail=3.0)
        nrm = relief(g * 0.0005); r = g * 0.25 + (rough - 0.1)
    if dirt:
        d = clamp((noise(dirt_scale, detail=3.0, rough=0.7) - dirt_at) * edge)
        c = mix(d, col, dirt); r = lerp(d, r, 0.7)
        metal = (1 - d) * metal if metal else 0.0
    return m.surface(c, r, nrm, Metallic=metal, Coat_Weight=coat)
