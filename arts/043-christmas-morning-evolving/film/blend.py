# blend.py: the realistic stage. Builds the room of scene.py in Blender and renders it with Cycles.
#   blender -b -P blend.py -- out.png [percent] [samples] [pose] [options]
# options (comma separated): haze, lite, nodof, crop=x0:x1:y0:y1 (fractions, y from the top),
#   layers (write out.exr with one pass per light: sun, fire, bulbs, sky; they add up to the picture; see layers.py, comp.py),
#   turn=degrees (the cat's head), swish=-1..1 (its tail), ft=seconds (the flames)
import bpy, bmesh, sys, os, math, random, time
import numpy as np
from mathutils import Matrix, Vector
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import scene as S

argv = sys.argv[sys.argv.index("--") + 1:]
OUT = argv[0]
PCT = int(argv[1]) if len(argv) > 1 else 50
SAMPLES = int(argv[2]) if len(argv) > 2 else 64
POSE = argv[3] if len(argv) > 3 else "sit"
OPTS = argv[4] if len(argv) > 4 else ""
rnd = random.Random(3)

bpy.ops.wm.read_factory_settings(use_empty=True)
scn = bpy.context.scene
COL = scn.collection


def B(p):
    """world (x, y up, z depth) -> blender (x, y depth, z up)"""
    return Vector((p[0], p[2], p[1]))


# ---------------------------------------------------------------- materials
def mat(name, col=(0.8, 0.8, 0.8), rough=0.5, **kw):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    p = nt.nodes["Principled BSDF"]
    p.inputs["Base Color"].default_value = (*col, 1)
    p.inputs["Roughness"].default_value = rough
    for k, v in kw.items():
        p.inputs[k].default_value = v
    return m, nt, p


def N(nt, kind, **kw):
    n = nt.nodes.new(kind)
    for k, v in kw.items():
        if hasattr(n, k):
            setattr(n, k, v)
        else:
            n.inputs[k].default_value = v
    return n


def L(nt, a, b):
    nt.links.new(a, b)


def coords(nt, scale=(1, 1, 1), kind="Object"):
    tc = N(nt, "ShaderNodeTexCoord")
    mp = N(nt, "ShaderNodeMapping")
    mp.inputs["Scale"].default_value = scale
    L(nt, tc.outputs[kind], mp.inputs["Vector"])
    return mp.outputs["Vector"]


def bump(nt, p, height, strength=0.5, dist=0.01):
    b = N(nt, "ShaderNodeBump")
    b.inputs["Strength"].default_value = strength
    b.inputs["Distance"].default_value = dist
    L(nt, height, b.inputs["Height"])
    L(nt, b.outputs["Normal"], p.inputs["Normal"])
    return b


def noise(nt, vec, scale, detail=4.0, rough=0.55):
    n = N(nt, "ShaderNodeTexNoise")
    n.inputs["Scale"].default_value = scale
    n.inputs["Detail"].default_value = detail
    n.inputs["Roughness"].default_value = rough
    L(nt, vec, n.inputs["Vector"])
    return n


def ramp(nt, fac, stops):
    r = N(nt, "ShaderNodeValToRGB")
    el = r.color_ramp.elements
    while len(el) < len(stops):
        el.new(0.5)
    for e, (pos, c) in zip(el, stops):
        e.position = pos
        e.color = (*c, 1) if len(c) == 3 else c
    L(nt, fac, r.inputs["Fac"])
    return r


def m_plain(name, col, rough=0.6, bumpscale=0, bumpk=0.2, **kw):
    m, nt, p = mat(name, col, rough, **kw)
    if bumpscale:
        n = noise(nt, coords(nt), bumpscale)
        bump(nt, p, n.outputs["Fac"], bumpk, 0.004)
    return m


def m_wood(name, c1, c2, rough=0.45, planks=False):
    m, nt, p = mat(name, c1, rough)
    v = coords(nt, (1, 1, 1), "Object")
    if planks:
        # boards run towards the window (blender y); the brick texture lays rows along its x
        sep = N(nt, "ShaderNodeSeparateXYZ")
        L(nt, v, sep.inputs[0])
        comb = N(nt, "ShaderNodeCombineXYZ")
        L(nt, sep.outputs["Y"], comb.inputs["X"])
        L(nt, sep.outputs["X"], comb.inputs["Y"])
        br = N(nt, "ShaderNodeTexBrick")
        br.inputs["Scale"].default_value = 1.0
        br.inputs["Mortar Size"].default_value = 0.0025
        br.inputs["Mortar Smooth"].default_value = 0.3
        br.inputs["Brick Width"].default_value = 1.9
        br.inputs["Row Height"].default_value = 0.135
        br.inputs["Color1"].default_value = (0.25, 0.25, 0.25, 1)
        br.inputs["Color2"].default_value = (0.85, 0.85, 0.85, 1)
        br.inputs["Mortar"].default_value = (0, 0, 0, 1)
        L(nt, comb.outputs[0], br.inputs["Vector"])
        stretch = N(nt, "ShaderNodeMapping")
        stretch.inputs["Scale"].default_value = (22, 1.2, 22)
        L(nt, v, stretch.inputs["Vector"])
        off = N(nt, "ShaderNodeVectorMath", operation="ADD")
        L(nt, stretch.outputs[0], off.inputs[0])
        L(nt, br.outputs["Color"], off.inputs[1])
        g = noise(nt, off.outputs[0], 2.2, 6.0, 0.6)
        mixf = N(nt, "ShaderNodeMath", operation="MULTIPLY")
        mixf.inputs[1].default_value = 0.55
        L(nt, br.outputs["Color"], mixf.inputs[0])
        addf = N(nt, "ShaderNodeMath", operation="ADD")
        L(nt, mixf.outputs[0], addf.inputs[0])
        gm = N(nt, "ShaderNodeMath", operation="MULTIPLY")
        gm.inputs[1].default_value = 0.6
        L(nt, g.outputs["Fac"], gm.inputs[0])
        L(nt, gm.outputs[0], addf.inputs[1])
        r = ramp(nt, addf.outputs[0], [(0.15, c2), (0.75, c1)])
        dark = N(nt, "ShaderNodeMixRGB", blend_type="MULTIPLY")
        dark.inputs["Fac"].default_value = 1.0
        L(nt, r.outputs["Color"], dark.inputs[1])
        inv = N(nt, "ShaderNodeMath", operation="SUBTRACT")
        inv.inputs[0].default_value = 1.0
        L(nt, br.outputs["Fac"], inv.inputs[1])
        L(nt, inv.outputs[0], dark.inputs[2])
        L(nt, dark.outputs[0], p.inputs["Base Color"])
        rr = ramp(nt, g.outputs["Fac"], [(0.3, (0.24,) * 3), (0.8, (0.50,) * 3)])
        L(nt, rr.outputs["Color"], p.inputs["Roughness"])
        hh = N(nt, "ShaderNodeMath", operation="ADD")
        L(nt, inv.outputs[0], hh.inputs[0])
        hm = N(nt, "ShaderNodeMath", operation="MULTIPLY")
        hm.inputs[1].default_value = 0.12
        L(nt, g.outputs["Fac"], hm.inputs[0])
        L(nt, hm.outputs[0], hh.inputs[1])
        bump(nt, p, hh.outputs[0], 0.35, 0.003)
    else:
        stretch = N(nt, "ShaderNodeMapping")
        stretch.inputs["Scale"].default_value = (2.5, 30, 30)
        L(nt, v, stretch.inputs["Vector"])
        g = noise(nt, stretch.outputs[0], 2.0, 6.0, 0.6)
        r = ramp(nt, g.outputs["Fac"], [(0.25, c2), (0.75, c1)])
        L(nt, r.outputs["Color"], p.inputs["Base Color"])
        bump(nt, p, g.outputs["Fac"], 0.4, 0.004)
    return m


def m_stone(name, base, mortar=False):
    m, nt, p = mat(name, base, 0.85)
    v = coords(nt)
    big = noise(nt, v, 3.0, 5.0, 0.6)
    fine = noise(nt, v, 60.0, 4.0, 0.7)
    if not mortar:
        info = N(nt, "ShaderNodeObjectInfo")
        tint = ramp(nt, info.outputs["Random"], [(0.0, (0.13, 0.12, 0.12)), (0.3, (0.30, 0.27, 0.24)),
                                                 (0.6, (0.42, 0.34, 0.26)), (0.8, (0.22, 0.21, 0.22)), (1.0, (0.36, 0.33, 0.30))])
        mul = N(nt, "ShaderNodeMixRGB", blend_type="MULTIPLY")
        mul.inputs["Fac"].default_value = 1.0
        L(nt, tint.outputs["Color"], mul.inputs[1])
        r2 = ramp(nt, big.outputs["Fac"], [(0.3, (0.60,) * 3), (0.7, (1.15,) * 3)])
        L(nt, r2.outputs["Color"], mul.inputs[2])
        L(nt, mul.outputs[0], p.inputs["Base Color"])
    add = N(nt, "ShaderNodeMath", operation="ADD")
    L(nt, big.outputs["Fac"], add.inputs[0])
    fm = N(nt, "ShaderNodeMath", operation="MULTIPLY")
    fm.inputs[1].default_value = 0.35
    L(nt, fine.outputs["Fac"], fm.inputs[0])
    L(nt, fm.outputs[0], add.inputs[1])
    vor = N(nt, "ShaderNodeTexVoronoi", feature="F1")
    vor.inputs["Scale"].default_value = 22.0
    L(nt, v, vor.inputs["Vector"])
    add2 = N(nt, "ShaderNodeMath", operation="ADD")
    L(nt, add.outputs[0], add2.inputs[0])
    vm = N(nt, "ShaderNodeMath", operation="MULTIPLY")
    vm.inputs[1].default_value = 0.5
    L(nt, vor.outputs["Distance"], vm.inputs[0])
    L(nt, vm.outputs[0], add2.inputs[1])
    bump(nt, p, add2.outputs[0], 1.0, 0.03)
    return m


def m_fabric(name, col, sheen=0.6, tint=None, rough=0.9, weave=0, bumpk=0.3):
    m, nt, p = mat(name, col, rough)
    p.inputs["Sheen Weight"].default_value = sheen
    p.inputs["Sheen Roughness"].default_value = 0.45
    p.inputs["Sheen Tint"].default_value = (*(tint or [min(1, c * 1.8 + 0.08) for c in col]), 1)
    v = coords(nt)
    n = noise(nt, v, 9.0, 3.0)
    mul = N(nt, "ShaderNodeMixRGB", blend_type="MULTIPLY")
    mul.inputs["Fac"].default_value = 0.35
    mul.inputs[1].default_value = (*col, 1)
    L(nt, n.outputs["Color"], mul.inputs[2])
    L(nt, mul.outputs[0], p.inputs["Base Color"])
    if weave:
        w = N(nt, "ShaderNodeTexWave", wave_type="BANDS", bands_direction="Z")
        w.inputs["Scale"].default_value = weave
        w.inputs["Distortion"].default_value = 1.5
        w.inputs["Detail Scale"].default_value = 3.0
        L(nt, v, w.inputs["Vector"])
        w2 = N(nt, "ShaderNodeTexWave", wave_type="BANDS", bands_direction="DIAGONAL")
        w2.inputs["Scale"].default_value = weave * 2.3
        L(nt, v, w2.inputs["Vector"])
        a = N(nt, "ShaderNodeMath", operation="ADD")
        L(nt, w.outputs["Fac"], a.inputs[0])
        L(nt, w2.outputs["Fac"], a.inputs[1])
        bump(nt, p, a.outputs[0], bumpk, 0.004)
    else:
        f = noise(nt, v, 220.0, 2.0)
        bump(nt, p, f.outputs["Fac"], bumpk, 0.002)
    return m


def m_paper(name, col, col2, pat):
    m, nt, p = mat(name, col, 0.32)
    p.inputs["Coat Weight"].default_value = 0.35
    p.inputs["Coat Roughness"].default_value = 0.12
    v = coords(nt)
    if pat == "stripe":
        w = N(nt, "ShaderNodeTexWave", wave_type="BANDS", bands_direction="DIAGONAL")
        w.inputs["Scale"].default_value = 5.5
        L(nt, v, w.inputs["Vector"])
        r = ramp(nt, w.outputs["Fac"], [(0.62, col), (0.66, col2)])
        L(nt, r.outputs["Color"], p.inputs["Base Color"])
    elif pat == "dots":
        vo = N(nt, "ShaderNodeTexVoronoi", feature="F1")
        vo.inputs["Scale"].default_value = 16.0
        vo.inputs["Randomness"].default_value = 0.0
        L(nt, v, vo.inputs["Vector"])
        r = ramp(nt, vo.outputs["Distance"], [(0.26, col2), (0.30, col)])
        L(nt, r.outputs["Color"], p.inputs["Base Color"])
    n = noise(nt, v, 14.0, 3.0)
    bump(nt, p, n.outputs["Fac"], 0.10, 0.004)
    return m


def m_emit(name, col, strength):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    nt.nodes.remove(nt.nodes["Principled BSDF"])
    e = N(nt, "ShaderNodeEmission")
    e.inputs["Color"].default_value = (*col, 1)
    e.inputs["Strength"].default_value = strength
    L(nt, e.outputs[0], nt.nodes["Material Output"].inputs["Surface"])
    return m


# ---------------------------------------------------------------- geometry
class G:
    """a bag of geometry that becomes one object"""

    def __init__(self, name):
        self.name, self.bm = name, bmesh.new()

    def box(self, lo, hi, yaw=0.0, pivot=None, bevel=0.006, seg=2):
        lo, hi = Vector(lo), Vector(hi)
        c, s = (lo + hi) / 2, hi - lo
        pv = Vector((pivot[0], 0, pivot[1])) if pivot else Vector((c.x, 0, c.z))
        M = Matrix.Translation(B(pv)) @ Matrix.Rotation(-yaw, 4, "Z") @ Matrix.Translation(B(c) - B(pv)) @ Matrix.Diagonal((s.x, s.z, s.y, 1))
        vs = bmesh.ops.create_cube(self.bm, size=1.0)["verts"]
        bmesh.ops.transform(self.bm, matrix=M, verts=vs)
        if bevel:
            es = list({e for v in vs for e in v.link_edges})
            bevel = min(bevel, min(s) * 0.3)
            bmesh.ops.bevel(self.bm, geom=es, offset=bevel, segments=seg, profile=0.5, affect="EDGES")
        return self

    def ball(self, c, r, seg=24):
        if isinstance(r, (int, float)):
            r = (r, r, r)
        M = Matrix.Translation(B(c)) @ Matrix.Diagonal((r[0], r[2], r[1], 1))
        bmesh.ops.create_uvsphere(self.bm, u_segments=seg, v_segments=seg // 2, radius=1.0, matrix=M)
        return self

    def cyl(self, ax, c, r, hl, seg=32, r2=None):
        R = (Matrix.Rotation(math.pi / 2, 4, "Y"), Matrix.Identity(4), Matrix.Rotation(math.pi / 2, 4, "X"))[ax]
        bmesh.ops.create_cone(self.bm, cap_ends=True, segments=seg, radius1=r, radius2=r if r2 is None else r2, depth=2 * hl,
                              matrix=Matrix.Translation(B(c)) @ R)
        return self

    def cone(self, apex, r, h, seg=32):
        bmesh.ops.create_cone(self.bm, cap_ends=True, segments=seg, radius1=r, radius2=0.0001, depth=h,
                              matrix=Matrix.Translation(B((apex[0], apex[1] - h / 2, apex[2]))))
        return self

    def tube(self, pts, r0, r1=None, sides=5, closed=False):
        """pts in BLENDER coordinates"""
        r1 = r0 if r1 is None else r1
        rings = []
        n = len(pts)
        for i, p in enumerate(pts):
            t = (pts[min(i + 1, n - 1)] - pts[max(i - 1, 0)]).normalized()
            a = t.cross(Vector((0, 0, 1)))
            if a.length < 1e-3:
                a = Vector((1, 0, 0))
            a.normalize()
            b = t.cross(a)
            r = r0 + (r1 - r0) * i / max(n - 1, 1)
            rings.append([self.bm.verts.new(p + (a * math.cos(k * 2 * math.pi / sides) + b * math.sin(k * 2 * math.pi / sides)) * r)
                          for k in range(sides)])
        for i in range(n - 1):
            for k in range(sides):
                self.bm.faces.new((rings[i][k], rings[i][(k + 1) % sides], rings[i + 1][(k + 1) % sides], rings[i + 1][k]))
        self.bm.faces.new(rings[-1])
        if closed:
            self.bm.faces.new(rings[0][::-1])
        return self

    def prim(self, p, **kw):
        k = p["k"]
        if k == "box":
            self.box(p["lo"], p["hi"], p["yaw"], p.get("pivot"), **kw)
        elif k == "cyl":
            self.cyl(p["ax"], p["c"], p["r"], p["hl"])
        elif k == "cone":
            self.cone(p["apex"], p["r"], p["h"])
        else:
            self.ball(p["c"], p["r"])
        return self

    def done(self, material, smooth=True, remesh=0.0, smooth_it=0, weighted=True, subsurf=0):
        me = bpy.data.meshes.new(self.name)
        bmesh.ops.recalc_face_normals(self.bm, faces=self.bm.faces)
        self.bm.to_mesh(me)
        self.bm.free()
        ob = bpy.data.objects.new(self.name, me)
        COL.objects.link(ob)
        if smooth:
            me.polygons.foreach_set("use_smooth", [True] * len(me.polygons))
            if not remesh:
                me.set_sharp_from_angle(angle=math.radians(38))
        if remesh:
            md = ob.modifiers.new("remesh", "REMESH")
            md.mode, md.voxel_size, md.use_smooth_shade = "VOXEL", remesh, True
            if smooth_it:
                sm = ob.modifiers.new("smooth", "SMOOTH")
                sm.factor, sm.iterations = 0.8, smooth_it
        elif weighted and smooth:
            wn = ob.modifiers.new("wn", "WEIGHTED_NORMAL")
            wn.keep_sharp = True
        if subsurf:
            ss = ob.modifiers.new("ss", "SUBSURF")
            ss.levels = ss.render_levels = subsurf
        if material:
            me.materials.append(material)
        return ob


def outline(ha, hb, rc, n=72):
    """a rounded rectangle as n points (a, b)"""
    pts, per = [], n // 4
    for q, (sa, sb) in enumerate(((1, 1), (-1, 1), (-1, -1), (1, -1))):
        for i in range(per):
            t = math.pi / 2 * (q + i / per)
            pts.append((sa * (ha - rc) + rc * math.cos(t), sb * (hb - rc) + rc * math.sin(t)))
    return pts


def pillow(g, W, ha, hb, th, rc, puff, pipe=0.006, n=72, m=7):
    """a boxed cushion in its own axes (a, b across, h thick; W maps them to blender): crowned faces with a few
    creases, a seam round each edge with piping along it"""
    T = min(ha, hb) * 0.92
    seq = [(T * j / m, -0.3 * puff * (1 - (1 - j / m) ** 2)) for j in range(m, 0, -1)]
    seq += [(0.006, 0.001), (0.0, 0.010), (0.0, th - 0.010), (0.006, th - 0.001)]
    seq += [(T * j / m, th + puff * (1 - (1 - j / m) ** 2)) for j in range(1, m + 1)]
    rings = []
    for ins, h in seq:
        k = ins / T
        rings.append([g.bm.verts.new(W(a, b, h + (0.007 * math.sin(a * 23 + b * 7) * math.sin(b * 17 + 1.0) * k if h > th / 2 else 0)))
                      for a, b in outline(ha - ins, hb - ins, min(max(rc - ins * 0.8, 0.006), 0.9 * (min(ha, hb) - ins)), n)])
    for r0, r1 in zip(rings, rings[1:]):
        for i in range(n):
            g.bm.faces.new((r0[i], r0[(i + 1) % n], r1[(i + 1) % n], r1[i]))
    g.bm.faces.new(rings[0])
    g.bm.faces.new(rings[-1])
    if pipe:
        for h in (0.004, th - 0.004):
            ol = [W(a, b, h) for a, b in outline(ha + 0.002, hb + 0.002, rc, n)]
            g.tube(ol + ol[:2], pipe, sides=6)
    return g


def apply_mods(ob):
    """bake the modifiers into the mesh (needed before hair is grown on a remeshed thing)"""
    dg = bpy.context.evaluated_depsgraph_get()
    me = bpy.data.meshes.new_from_object(ob.evaluated_get(dg))
    old = ob.data
    ob.modifiers.clear()
    ob.data = me
    bpy.data.meshes.remove(old)
    me.polygons.foreach_set("use_smooth", [True] * len(me.polygons))
    return ob


def hair(ob, name, count, length, slot, normal=1.0, align=(0, 0, 0), rand=0.2, children=0, root=1.0, tip=0.2, scale=0.001,
         steps=2, clump=0.0, rough=0.0, endrough=0.0, seed=1, length_rand=0.3, kink=0.0):
    md = ob.modifiers.new(name, "PARTICLE_SYSTEM")
    ps = ob.particle_systems[-1]
    ps.seed = seed
    st = ps.settings
    st.type = "HAIR"
    st.count = count
    st.emit_from = "FACE"
    st.distribution = "RAND"
    st.use_emit_random = True
    st.use_advanced_hair = True
    k_ = length / 4.0                      # measured: a hair is 4 x its launch velocity long, whatever hair_length says
    st.normal_factor = normal * k_
    st.object_align_factor = tuple(a_ * k_ for a_ in align)
    st.factor_random = rand * k_
    st.hair_step = 4
    st.display_step = steps
    st.render_step = steps
    st.root_radius, st.tip_radius, st.radius_scale = root, tip, scale
    st.material = slot
    st.use_hair_bspline = False
    st.length_random = length_rand
    if children:
        st.child_type = "INTERPOLATED"
        st.child_percent = children
        st.rendered_child_count = children
        st.clump_factor = clump
        st.clump_shape = 0.2
        st.roughness_1 = rough
        st.roughness_1_size = 0.02
        st.roughness_endpoint = endrough
        st.roughness_2 = rough * 0.5
        st.roughness_2_size = 0.01
        st.child_length = 1.0
        st.child_radius = 0.012
        st.child_roundness = 0.5
    return ps


def opt(name, default=0.0):
    return float(([o[len(name) + 1:] for o in OPTS.split(",") if o.startswith(name + "=")] or [default])[0])


def strands(name, P, material, r0, r1, **attrs):
    """hairs we place ourselves, so that they stay put from frame to frame: P is (n, k, 3) points in BLENDER coordinates"""
    n, k = P.shape[:2]
    cu = bpy.data.hair_curves.new(name)
    cu.add_curves([k] * n)
    cu.points.foreach_set("position", np.ascontiguousarray(P, np.float32).reshape(-1))
    cu.points.foreach_set("radius", np.tile(np.linspace(r0, r1, k), n).astype(np.float32))
    for an, v in attrs.items():
        cu.attributes.new(an, "FLOAT", "CURVE").data.foreach_set("value", np.asarray(v, np.float32))
    cu.materials.append(material)
    ob = bpy.data.objects.new(name, cu)
    COL.objects.link(ob)
    return ob


def scatter(ob, n, seed):
    """n random points on a mesh: positions and normals (BLENDER coordinates), and the random source"""
    me = ob.data
    me.calc_loop_triangles()
    V = np.empty(len(me.vertices) * 3, np.float32)
    me.vertices.foreach_get("co", V)
    VN = np.empty(len(me.vertices) * 3, np.float32)
    me.vertices.foreach_get("normal", VN)
    T = np.empty(len(me.loop_triangles) * 3, np.int32)
    me.loop_triangles.foreach_get("vertices", T)
    V, VN, T = V.reshape(-1, 3), VN.reshape(-1, 3), T.reshape(-1, 3)
    a, b, c = V[T[:, 0]], V[T[:, 1]], V[T[:, 2]]
    area = np.linalg.norm(np.cross(b - a, c - a), axis=1).astype(np.float64)
    rs = np.random.RandomState(seed)
    f = rs.choice(len(T), n, p=area / area.sum())
    u, v = rs.rand(n), rs.rand(n)
    flip = u + v > 1
    u[flip], v[flip] = 1 - u[flip], 1 - v[flip]
    w = 1 - u - v
    pos = a[f] * w[:, None] + b[f] * u[:, None] + c[f] * v[:, None]
    nrm = VN[T[f, 0]] * w[:, None] + VN[T[f, 1]] * u[:, None] + VN[T[f, 2]] * v[:, None]
    return pos, nrm / (np.linalg.norm(nrm, axis=1, keepdims=True) + 1e-9), rs


def unit(v):
    return v / (np.linalg.norm(v, axis=-1, keepdims=True) + 1e-9)


def sstep(a, b, x):
    t = np.clip((x - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


def grow(pos, nrm, tang, length, lift0, lift1, k=5):
    """hairs from roots: they leave the skin at lift0 (radians) and lie down to lift1 along tang"""
    P = np.empty((len(pos), k, 3), np.float32)
    P[:, 0] = pos - nrm * 0.002
    for i in range(1, k):
        a = lift0 + (lift1 - lift0) * (i - 1) / max(k - 2, 1)
        P[:, i] = P[:, i - 1] + (tang * np.cos(a)[:, None] + nrm * np.sin(a)[:, None]) * (length / (k - 1))[:, None]
    return P


def group(ob, name):
    """which light layer this thing's own glow belongs to"""
    ob.lightgroup = name
    return ob


TURN, SWISH, FT = opt("turn"), opt("swish"), opt("ft")      # the head turned towards the window, the tail, the flames' clock
PR = S.build(POSE)
by_grp = {}
for p in PR:
    by_grp.setdefault(p["grp"], []).append(p)

# ---------------------------------------------------------------- the shell
M_FLOOR = m_wood("floor", (0.46, 0.25, 0.11), (0.25, 0.12, 0.05), planks=True)
M_WALL = m_plain("wall", (0.78, 0.70, 0.57), 0.9, 35.0, 0.15)
M_CEIL = m_plain("ceil", (0.70, 0.64, 0.54), 0.9, 30.0, 0.1)
M_BEAM = m_wood("beam", (0.22, 0.12, 0.06), (0.09, 0.05, 0.03), 0.6)
M_CASE = m_plain("case", (0.86, 0.83, 0.76), 0.35, 80.0, 0.03)
M_MANTEL = m_wood("mantel", (0.30, 0.16, 0.07), (0.12, 0.06, 0.03), 0.4)
M_STONE = m_stone("stone", (0.45, 0.41, 0.37))
M_MORTAR = m_stone("mortar", (0.20, 0.18, 0.16), True)
M_SOOT = m_plain("soot", (0.006, 0.005, 0.004), 0.95, 25.0, 0.5)
M_HEARTH = m_stone("hearth", (0.30, 0.28, 0.27), True)
M_BRASS = m_plain("brass", (0.80, 0.58, 0.24), 0.25, Metallic=1.0)

for tag, m, bev in (("floor", M_FLOOR, 0), ("wall", M_WALL, 0), ("ceil", M_CEIL, 0), ("beam", M_BEAM, 0.012),
                    ("frame", M_CASE, 0.006), ("skirting", M_CASE, 0.01), ("mantel", M_MANTEL, 0.012), ("soot", M_SOOT, 0),
                    ("hearth", M_HEARTH, 0.012)):
    g = G(tag)
    for p in PR:
        if p["tag"] == tag:
            g.box(p["lo"], p["hi"], bevel=bev)
    g.done(m)
# the soot box is only a back wall in scene.py: line the whole firebox
g = G("firebox")
g.box((0.0, 0, S.FZ0 - 0.005), (S.BX - 0.03, S.FTOP + 0.005, S.FZ0 + 0.004), bevel=0)
g.box((0.0, 0, S.FZ1 - 0.004), (S.BX - 0.03, S.FTOP + 0.005, S.FZ1 + 0.005), bevel=0)
g.box((0.0, S.FTOP - 0.004, S.FZ0), (S.BX - 0.03, S.FTOP + 0.005, S.FZ1), bevel=0)
g.box((0.0, 0.0, S.FZ0), (S.BX, 0.004, S.FZ1), bevel=0)
g.done(M_SOOT)
g = G("rod")
for p in PR:
    if p["tag"] == "rod":
        g.prim(p)
        for s in (-1, 1):
            g.ball((p["c"][0] + s * p["hl"], p["c"][1], p["c"][2]), 0.04)
g.done(M_BRASS)

STONE_TEX = bpy.data.textures.new("stonetex", "CLOUDS")
STONE_TEX.noise_scale, STONE_TEX.noise_depth = 0.09, 3
# stone: a dark core, and every block its own bevelled stone
g = G("core")
for p in PR:
    if p["tag"] == "stone":
        lo, hi = p["lo"], p["hi"]
        g.box((lo[0], lo[1], lo[2] + 0.012), (hi[0] - 0.012, hi[1], hi[2] - 0.0), bevel=0)
g.done(M_MORTAR)
for i, (face, a0, a1, y0, y1, sh) in enumerate(S.stones()):
    gp, out = 0.010, rnd.uniform(0.0, 0.03)
    g = G("stone%d" % i)
    if face == "x":
        g.box((S.BX - 0.10, y0 + gp, a0 + gp), (S.BX + out, y1 - gp, a1 - gp), bevel=0.018, seg=3)
    else:
        g.box((a0 + gp, y0 + gp, S.BZ0 - out), (a1 - gp, y1 - gp, S.BZ0 + 0.10), bevel=0.018, seg=3)
    ob = g.done(M_STONE, weighted=False)
    ss = ob.modifiers.new("ss", "SUBSURF")
    ss.subdivision_type, ss.levels, ss.render_levels = "SIMPLE", 2, 2
    dm = ob.modifiers.new("rough", "DISPLACE")
    dm.texture, dm.strength, dm.mid_level, dm.texture_coords = STONE_TEX, 0.030, 0.5, "GLOBAL"

# curtains: gathered cloth
M_CURT = m_fabric("curtain", (0.36, 0.05, 0.05), 0.5, rough=0.85)
for ci, p in enumerate([p for p in PR if p["tag"] == "curtain"]):
    g = G("curtain%d" % ci)
    (x0, y0, z0), (x1, y1, z1) = p["lo"], p["hi"]
    nx, ny = 60, 30
    grid = []
    for j in range(ny + 1):
        v = j / ny
        row = []
        for i in range(nx + 1):
            u = i / nx
            fold = math.sin(u * math.pi * 2 * 5.5 + 0.6 * math.sin(v * 5 + ci)) * (0.030 + 0.012 * math.sin(v * 3 + u * 9))
            row.append(g.bm.verts.new(B((x0 + (x1 - x0) * u, y0 + (y1 - y0) * v, (z0 + z1) / 2 - 0.01 + fold))))
        grid.append(row)
    for j in range(ny):
        for i in range(nx):
            g.bm.faces.new((grid[j][i], grid[j][i + 1], grid[j + 1][i + 1], grid[j + 1][i]))
    ob = g.done(M_CURT, weighted=False)
    ob.data.polygons.foreach_set("use_smooth", [True] * len(ob.data.polygons))
    sd = ob.modifiers.new("solid", "SOLIDIFY")
    sd.thickness = 0.006

# window glass: reflects a little, never shadows
m = bpy.data.materials.new("glass")
m.use_nodes = True
nt = m.node_tree
nt.nodes.remove(nt.nodes["Principled BSDF"])
tr, gl, mx, fr = N(nt, "ShaderNodeBsdfTransparent"), N(nt, "ShaderNodeBsdfGlossy"), N(nt, "ShaderNodeMixShader"), N(nt, "ShaderNodeFresnel")
gl.inputs["Roughness"].default_value = 0.02
fr.inputs["IOR"].default_value = 1.45
lp = N(nt, "ShaderNodeLightPath")
k = N(nt, "ShaderNodeMath", operation="MULTIPLY")
L(nt, fr.outputs[0], k.inputs[0])
L(nt, lp.outputs["Is Camera Ray"], k.inputs[1])
L(nt, k.outputs[0], mx.inputs["Fac"])
tint = N(nt, "ShaderNodeMixRGB")                               # the eye sees the bright morning outside a little darker; the light comes in untouched
L(nt, lp.outputs["Is Camera Ray"], tint.inputs["Fac"])
tint.inputs[1].default_value = (1, 1, 1, 1)
tint.inputs[2].default_value = (0.60, 0.60, 0.62, 1)
L(nt, tint.outputs[0], tr.inputs["Color"])
L(nt, tr.outputs[0], mx.inputs[1])
L(nt, gl.outputs[0], mx.inputs[2])
L(nt, mx.outputs[0], nt.nodes["Material Output"].inputs["Surface"])
g = G("glass")
g.box((S.WX0, S.WY0, S.RZ + 0.055), (S.WX1, S.WY1, S.RZ + 0.060), bevel=0)
glass = g.done(m, smooth=False)
if "noglass" in OPTS:
    glass.hide_render = True

# ---------------------------------------------------------------- fire
m, nt, p = mat("log", (0.05, 0.03, 0.02), 0.9)
v = coords(nt)
n1 = noise(nt, v, 26.0, 5.0, 0.7)
r = ramp(nt, n1.outputs["Fac"], [(0.56, (0, 0, 0)), (0.66, (1.0, 0.14, 0.02)), (0.80, (1.0, 0.50, 0.10))])
L(nt, r.outputs["Color"], p.inputs["Emission Color"])
p.inputs["Emission Strength"].default_value = 9.0
bump(nt, p, n1.outputs["Fac"], 1.0, 0.02)
g = G("logs")
for q in PR:
    if q["tag"] == "log":
        g.cyl(q["ax"], q["c"], q["r"], q["hl"], seg=20)
group(g.done(m), "fire")
g = G("ash")
g.ball((0.25, 0.03, S.FZ), (0.17, 0.05, 0.50))
group(g.done(m), "fire")

m = bpy.data.materials.new("flame")
m.use_nodes = True
nt = m.node_tree
nt.nodes.remove(nt.nodes["Principled BSDF"])
tc = N(nt, "ShaderNodeTexCoord")
sep = N(nt, "ShaderNodeSeparateXYZ")
L(nt, tc.outputs["Generated"], sep.inputs[0])
info = N(nt, "ShaderNodeObjectInfo")
mp = N(nt, "ShaderNodeMapping")
mp.inputs["Scale"].default_value = (3.0, 13.0, 3.2)
L(nt, tc.outputs["Object"], mp.inputs["Vector"])
off = N(nt, "ShaderNodeVectorMath", operation="ADD")
L(nt, mp.outputs[0], off.inputs[0])
rv = N(nt, "ShaderNodeCombineXYZ")
rm = N(nt, "ShaderNodeMath", operation="MULTIPLY")
rm.inputs[1].default_value = 37.0
L(nt, info.outputs["Random"], rm.inputs[0])
L(nt, rm.outputs[0], rv.inputs["X"])
L(nt, rm.outputs[0], rv.inputs["Y"])
L(nt, rv.outputs[0], off.inputs[1])
rise = N(nt, "ShaderNodeVectorMath", operation="ADD")        # the tongues climb as the clock runs
L(nt, off.outputs[0], rise.inputs[0])
rise.inputs[1].default_value = (0.35 * math.sin(FT * 2.1), 0.5 * FT, -2.6 * FT)
nz = noise(nt, rise.outputs[0], 1.0, 2.5, 0.5)
hm = N(nt, "ShaderNodeMath", operation="MULTIPLY")           # tongues: noise minus height
hm.inputs[1].default_value = 0.62
L(nt, sep.outputs["Z"], hm.inputs[0])
tg_ = N(nt, "ShaderNodeMath", operation="SUBTRACT")
L(nt, nz.outputs["Fac"], tg_.inputs[0])
L(nt, hm.outputs[0], tg_.inputs[1])
side = ramp(nt, sep.outputs["Y"], [(0.0, (0, 0, 0)), (0.18, (1, 1, 1)), (0.82, (1, 1, 1)), (1.0, (0, 0, 0))])
al = ramp(nt, tg_.outputs[0], [(0.20, (0, 0, 0)), (0.36, (1, 1, 1))])
am = N(nt, "ShaderNodeMath", operation="MULTIPLY")
L(nt, al.outputs["Color"], am.inputs[0])
L(nt, side.outputs["Color"], am.inputs[1])
cr = ramp(nt, tg_.outputs[0], [(0.20, (0.75, 0.10, 0.0)), (0.34, (1.0, 0.38, 0.04)), (0.50, (1.0, 0.72, 0.25)), (0.66, (1.0, 0.92, 0.65))])
e = N(nt, "ShaderNodeEmission")
L(nt, cr.outputs["Color"], e.inputs["Color"])
e.inputs["Strength"].default_value = 9.0
tr, mx = N(nt, "ShaderNodeBsdfTransparent"), N(nt, "ShaderNodeMixShader")
L(nt, am.outputs[0], mx.inputs["Fac"])
L(nt, tr.outputs[0], mx.inputs[1])
L(nt, e.outputs[0], mx.inputs[2])
L(nt, mx.outputs[0], nt.nodes["Material Output"].inputs["Surface"])
M_FLAME = m
for i in range(5):
    g = G("flame%d" % i)
    x0 = 0.13 + 0.045 * i
    nz_, ny_ = 30, 20
    grid = [[g.bm.verts.new(B((x0 + 0.02 * math.sin(a / nz_ * 9 + i * 2) + 0.03 * (b / ny_),
                                0.10 + (0.50 + 0.04 * (i % 2)) * b / ny_, S.FZ - 0.40 + 0.80 * a / nz_)))
             for a in range(nz_ + 1)] for b in range(ny_ + 1)]
    for b in range(ny_):
        for a in range(nz_):
            g.bm.faces.new((grid[b][a], grid[b][a + 1], grid[b + 1][a + 1], grid[b + 1][a]))
    ob = group(g.done(M_FLAME, weighted=False), "fire")
    ob.visible_shadow = False
    ob.visible_camera = "oldflames" in OPTS                  # these sheets only light the room now (as they did in the master picture) ...

# ... what is seen is fire as it is: glowing gas with no surface. A box over the logs is filled with light where noise,
# streaming upwards, is stronger than the height above the logs: tongues that thin out as they climb. The stream is two
# copies of the noise, one a whole loop behind the other, faded across: after FLOOP seconds it is where it began.
FLOOP = 1.6
FB = ((0.05, 0.07, S.FZ - 0.47), (0.43, 0.93, S.FZ + 0.47))
g = G("fire")
g.box(FB[0], FB[1], bevel=0)
m = bpy.data.materials.new("firevol")
m.use_nodes = True
nt = m.node_tree
nt.nodes.remove(nt.nodes["Principled BSDF"])
tc = N(nt, "ShaderNodeTexCoord")
sep = N(nt, "ShaderNodeSeparateXYZ")
L(nt, tc.outputs["Generated"], sep.inputs[0])                # x: into the firebox, y: along the hearth, z: up, all 0..1
mp = N(nt, "ShaderNodeMapping")
mp.inputs["Scale"].default_value = (2.2, 6.5, 2.0)
L(nt, tc.outputs["Generated"], mp.inputs["Vector"])
wob = noise(nt, mp.outputs[0], 1.7, 2.0, 0.5)                # the tongues lean and waver
wv = N(nt, "ShaderNodeVectorMath", operation="SCALE")
wv.inputs["Scale"].default_value = 0.55
ws = N(nt, "ShaderNodeVectorMath", operation="SUBTRACT")
ws.inputs[1].default_value = (0.5, 0.5, 0.5)
L(nt, wob.outputs["Color"], ws.inputs[0])
L(nt, ws.outputs[0], wv.inputs[0])
FNODES = []
streams = []
for j in range(2):
    off = N(nt, "ShaderNodeVectorMath", operation="ADD")
    L(nt, mp.outputs[0], off.inputs[0])
    o2 = N(nt, "ShaderNodeVectorMath", operation="ADD")
    L(nt, off.outputs[0], o2.inputs[0])
    L(nt, wv.outputs[0], o2.inputs[1])
    nz = noise(nt, o2.outputs[0], 1.0, 3.0, 0.55)
    ml = N(nt, "ShaderNodeMath", operation="MULTIPLY")
    L(nt, nz.outputs["Fac"], ml.inputs[0])
    FNODES.append((off, ml))
    streams.append(ml)
sm = N(nt, "ShaderNodeMath", operation="ADD")
L(nt, streams[0].outputs[0], sm.inputs[0])
L(nt, streams[1].outputs[0], sm.inputs[1])
sc = N(nt, "ShaderNodeMath", operation="ADD")                # + what keeps the middle at a half
L(nt, sm.outputs[0], sc.inputs[0])
FNODES.append(sc)
across = ramp(nt, sep.outputs["Y"], [(0.0, (0, 0, 0)), (0.16, (0.8, 0.8, 0.8)), (0.5, (1, 1, 1)), (0.84, (0.8, 0.8, 0.8)), (1.0, (0, 0, 0))])
deep = ramp(nt, sep.outputs["X"], [(0.0, (0, 0, 0)), (0.3, (1, 1, 1)), (0.7, (1, 1, 1)), (1.0, (0, 0, 0))])
env = N(nt, "ShaderNodeMath", operation="MULTIPLY")
L(nt, across.outputs["Color"], env.inputs[0])
L(nt, deep.outputs["Color"], env.inputs[1])
body = N(nt, "ShaderNodeMath", operation="MULTIPLY")         # noise, held in by the hearth's width and depth
L(nt, sc.outputs[0], body.inputs[0])
L(nt, env.outputs[0], body.inputs[1])
hp = N(nt, "ShaderNodeMath", operation="POWER")              # how hard it is to burn this high up
L(nt, sep.outputs["Z"], hp.inputs[0])
hp.inputs[1].default_value = 0.75
hk = N(nt, "ShaderNodeMath", operation="MULTIPLY_ADD")
L(nt, hp.outputs[0], hk.inputs[0])
hk.inputs[1].default_value, hk.inputs[2].default_value = 0.56, 0.20
FNODES.append(hk)
d = N(nt, "ShaderNodeMath", operation="SUBTRACT")
L(nt, body.outputs[0], d.inputs[0])
L(nt, hk.outputs[0], d.inputs[1])
heat = ramp(nt, d.outputs[0], [(0.0, (0, 0, 0)), (0.035, (0.55, 0.035, 0.0)), (0.09, (1.0, 0.22, 0.015)), (0.17, (1.0, 0.50, 0.07)), (0.28, (1.0, 0.80, 0.30)),
                               (0.42, (1.0, 0.95, 0.66))])
glow = ramp(nt, d.outputs[0], [(0.0, (0, 0, 0)), (0.06, (0.10, 0.10, 0.10)), (0.20, (0.55, 0.55, 0.55)), (0.40, (1, 1, 1))])
em = N(nt, "ShaderNodeEmission")
L(nt, heat.outputs["Color"], em.inputs["Color"])
gs_ = N(nt, "ShaderNodeMath", operation="MULTIPLY")
L(nt, glow.outputs["Color"], gs_.inputs[0])
gs_.inputs[1].default_value = 230.0
L(nt, gs_.outputs[0], em.inputs["Strength"])
L(nt, em.outputs[0], nt.nodes["Material Output"].inputs["Volume"])
fireob = group(g.done(m, smooth=False, weighted=False), "fire")
fireob.visible_diffuse = fireob.visible_glossy = fireob.visible_shadow = fireob.visible_volume_scatter = False


def set_flame(ft, high=0.0):
    """the fire at ft seconds into its loop; high: how much taller than usual it burns"""
    w = (ft % FLOOP) / FLOOP
    nrm_ = math.hypot(w, 1 - w)
    for j, (off, ml) in enumerate(FNODES[:2]):
        tt = ft % FLOOP - j * FLOOP
        off.inputs[1].default_value = (0.0, 0.0, -2.9 * tt)
        ml.inputs[1].default_value = ((1 - w) if j == 0 else w) / nrm_
    FNODES[2].inputs[1].default_value = 0.5 * (1 - 1 / nrm_)
    FNODES[3].inputs[1].default_value = 0.56 - 0.12 * high


set_flame(FT)

# ---------------------------------------------------------------- stockings, garland
def m_knit(name, col, rib=0.011):
    """knitted wool: ribs of stitches you can count, and no shine at all"""
    m, nt, p = mat(name, col, 1.0)
    p.inputs["Sheen Weight"].default_value = 0.7
    p.inputs["Sheen Roughness"].default_value = 0.6
    p.inputs["Sheen Tint"].default_value = (*[min(1, c * 1.6 + 0.10) for c in col], 1)
    p.inputs["Specular IOR Level"].default_value = 0.08
    v = coords(nt)
    ribs = N(nt, "ShaderNodeTexWave", wave_type="BANDS", bands_direction="Y")      # the socks hang flat against the mantel
    ribs.inputs["Scale"].default_value = 2 * math.pi / (20 * rib)
    ribs.inputs["Distortion"].default_value = 0.5
    ribs.inputs["Detail Scale"].default_value = 5.0
    L(nt, v, ribs.inputs["Vector"])
    rows = N(nt, "ShaderNodeTexWave", wave_type="BANDS", bands_direction="Z")
    rows.inputs["Scale"].default_value = 2 * math.pi / (20 * rib * 0.6)
    L(nt, v, rows.inputs["Vector"])
    a = N(nt, "ShaderNodeMath", operation="MULTIPLY_ADD")
    a.inputs[1].default_value = 0.35
    L(nt, rows.outputs["Fac"], a.inputs[0])
    L(nt, ribs.outputs["Fac"], a.inputs[2])
    shade = ramp(nt, a.outputs[0], [(0.10, tuple(c * 0.40 for c in col)), (1.0, tuple(min(1, c * 1.15) for c in col))])
    L(nt, shade.outputs["Color"], p.inputs["Base Color"])
    bump(nt, p, a.outputs[0], 1.0, 0.005)
    return m


WOOL = {S.RED: (0.52, 0.025, 0.03), S.GREEN: (0.03, 0.24, 0.07)}
M_FLEECE = m_fabric("fleece", (0.88, 0.86, 0.80), 1.0, (1, 1, 1), 1.0, 0, 0.9)
SOCKTEX = bpy.data.textures.new("sockfolds", "CLOUDS")
SOCKTEX.noise_scale = 0.06
for k in range(3):
    g = G("sock%d" % k)
    ps = [p for p in by_grp["sock%d" % k] if p["tag"] == "sock"]
    wool = WOOL[ps[0]["col"]]
    for p in ps:                                              # a worn sock hangs flat, it is not a balloon
        g.ball((p["c"][0] - 0.022, p["c"][1], p["c"][2]), (p["r"][0] * 0.62, p["r"][1], p["r"][2]), 32)
    ob = g.done(m_knit("wool%d" % k, wool), remesh=0.006, smooth_it=5)
    dm = ob.modifiers.new("folds", "DISPLACE")
    dm.texture, dm.strength, dm.mid_level, dm.texture_coords = SOCKTEX, 0.016, 0.5, "GLOBAL"
    apply_mods(ob)
    pos, nrm, rs = scatter(ob, 3000 if "lite" in OPTS else 22000, 20 + k)          # the fuzz of the wool
    tang = unit(nrm * 0.3 + rs.randn(len(pos), 3))
    P = grow(pos, nrm, tang, rs.uniform(0.004, 0.009, len(pos)), np.full(len(pos), 0.9), np.full(len(pos), 0.2), k=3)
    strands("sockfuzz%d" % k, P, m_plain("fuzz%d" % k, tuple(min(1, c * 1.5 + 0.02) for c in wool), 1.0), 0.00035, 0.0002)
    g = G("cuff%d" % k)
    for p in by_grp["sock%d" % k]:
        if p["tag"] == "cuff":
            g.box((p["lo"][0] + 0.012, p["lo"][1], p["lo"][2]), (p["hi"][0] - 0.03, p["hi"][1], p["hi"][2]), bevel=0.035, seg=5)
    ob = g.done(M_FLEECE, remesh=0.006, smooth_it=3)
    apply_mods(ob)
    hair(ob, "fleece", 9000, 0.014, 1, rand=0.6, root=1.0, tip=0.6, scale=0.0009, steps=2)

M_NEEDLE, nt, p = mat("needle", (0.02, 0.13, 0.04), 0.45)
info = N(nt, "ShaderNodeHairInfo")
r = ramp(nt, info.outputs["Random"], [(0.0, (0.008, 0.075, 0.022)), (0.6, (0.018, 0.15, 0.04)), (1.0, (0.05, 0.24, 0.06))])
L(nt, r.outputs["Color"], p.inputs["Base Color"])
p.inputs["Specular IOR Level"].default_value = 0.45
M_TWIG = m_plain("twig", (0.07, 0.05, 0.025), 0.8)


def needles(ob, total_len, per_m, length, seed):
    ob.data.materials.append(M_NEEDLE)
    n = int(total_len * per_m)
    hair(ob, "needles", n, length, 2, normal=1.0, rand=0.55, root=1.0, tip=0.35, scale=0.0011, steps=1, seed=seed, length_rand=0.35)
    return n


g = G("garland")
pts = [B(S.garland(i / 80)) + Vector((0, 0, 0.0)) for i in range(81)]
g.tube(pts, 0.012)
glen = sum((pts[i + 1] - pts[i]).length for i in range(80))
for i in range(0, 80, 2):                                   # side sprigs
    a = rnd.uniform(0, 6.28)
    d = Vector((math.cos(a) * 0.6, rnd.uniform(-0.3, 0.3), math.sin(a) * 0.6 - 0.1)).normalized() * rnd.uniform(0.05, 0.09)
    g.tube([pts[i], pts[i] + d * 0.5, pts[i] + d], 0.006)
    glen += d.length
ob = g.done(M_TWIG, weighted=False)
print("garland needles", needles(ob, glen, 2600, 0.045, 5))

# ---------------------------------------------------------------- the tree
g = G("tree")
tx, tz = S.TREE
g.cyl(1, (tx, 1.35, tz), 0.045, 1.33, seg=10, r2=0.012)
tlen = 0.0
y = 0.46
while y < 2.66:
    r_here = max(S.tree_r(y), 0.05)
    nb = max(4, int(4 + 8 * r_here / 0.84))
    a0 = rnd.uniform(0, 6.28)
    for bi in range(nb):
        a = a0 + bi * 2 * math.pi / nb + rnd.uniform(-0.25, 0.25)
        y0 = y + rnd.uniform(-0.03, 0.03)
        droop = rnd.uniform(0.10, 0.22)
        Lb = max(S.tree_r(max(y0 - droop * r_here * 0.6, 0.43)), 0.04) * rnd.uniform(0.86, 1.02) + 0.02
        d = Vector((math.cos(a), math.sin(a), 0))
        side = Vector((-d.y, d.x, 0))
        base = Vector((tx, tz, y0))

        def P(t, Lb=Lb, d=d, base=base, droop=droop):
            return base + d * (Lb * t) + Vector((0, 0, Lb * (0.25 * t - droop * 3.2 * t * t + 0.35 * t ** 3)))

        n = max(4, int(Lb / 0.05))
        mp = [P(i / n) for i in range(n + 1)]
        g.tube(mp, 0.010, 0.004)
        tlen += Lb
        t, sgn = 0.22, 1
        while t < 0.97:
            Ls = (0.50 * Lb * (1 - t) + 0.05) * rnd.uniform(0.8, 1.1)
            sd = (d * 0.62 + side * sgn * 0.78 + Vector((0, 0, rnd.uniform(-0.25, 0.0)))).normalized()
            o = P(t)
            g.tube([o, o + sd * Ls * 0.5 + Vector((0, 0, -0.01)), o + sd * Ls + Vector((0, 0, -0.03 * Ls / 0.2))], 0.006, 0.003, sides=4)
            tlen += Ls
            sgn = -sgn
            t += 0.085 / Lb * rnd.uniform(0.8, 1.2) / 2
    y += 0.062 + 0.03 * (1 - r_here / 0.84)
ob = g.done(M_TWIG, weighted=False)
NPM = 520 if "lite" in OPTS else 1500
print("tree twig metres %.1f, needles %d" % (tlen, needles(ob, tlen, NPM, 0.036, 9)))

# baubles: mirrored glass
g_caps = G("caps")
for i, p in enumerate(by_grp["bauble"]):
    m, nt, pb = mat("bauble%d" % i, p["col"], 0.07, Metallic=1.0)
    pb.inputs["Coat Weight"].default_value = 1.0
    pb.inputs["Coat Roughness"].default_value = 0.03
    G("bauble%d" % i).ball(p["c"], p["r"], 48).done(m, weighted=False)
    c = p["c"]
    g_caps.cyl(1, (c[0], c[1] + p["r"][1] + 0.008, c[2]), 0.016, 0.012, seg=16)
g_caps.done(m_plain("cap", (0.85, 0.65, 0.3), 0.3, Metallic=1.0))

# star
g = G("star")
sc = B(S.STAR)
f = Vector((S.EYE[0] - S.STAR[0], S.EYE[2] - S.STAR[2], 0)).normalized()
rt = Vector((-f.y, f.x, 0))
up = Vector((0, 0, 1))
ring = []
for i in range(10):
    a = math.pi / 2 + i * math.pi / 5
    rr = S.STAR_R * (1.0 if i % 2 == 0 else 0.42)
    ring.append(sc + rt * rr * math.cos(a) + up * rr * math.sin(a))
front, back = g.bm.verts.new(sc + f * 0.035), g.bm.verts.new(sc - f * 0.035)
rv = [g.bm.verts.new(q) for q in ring]
for i in range(10):
    g.bm.faces.new((front, rv[i], rv[(i + 1) % 10]))
    g.bm.faces.new((back, rv[(i + 1) % 10], rv[i]))
m, nt, p = mat("star", (1.0, 0.72, 0.25), 0.22, Metallic=1.0)
p.inputs["Emission Color"].default_value = (1.0, 0.62, 0.22, 1)
p.inputs["Emission Strength"].default_value = 1.2
group(g.done(m, smooth=False), "bulbs")

# fairy lights
M_BULB = m_emit("bulb", (1.0, 0.55, 0.20), 32.0)
g = G("bulbs")
for pos, col, kind in S.bulbs():
    g.ball(pos, 0.011, 10)
group(g.done(M_BULB, weighted=False), "bulbs")

# tree skirt
g = G("skirt")
sk = [p for p in PR if p["tag"] == "skirt"][0]
nseg = 96
ringsk = []
for j in range(9):
    t = j / 8
    ringsk.append([g.bm.verts.new(B((tx + sk["r"] * t * (1 + 0.035 * math.sin(a * 2 * math.pi / nseg * 9) * t) * math.cos(a * 2 * math.pi / nseg),
                                     sk["apex"][1] - sk["h"] * t ** 1.5 + 0.012 * t * math.sin(a * 2 * math.pi / nseg * 13 + 1) + 0.004,
                                     tz + sk["r"] * t * (1 + 0.035 * math.sin(a * 2 * math.pi / nseg * 9) * t) * math.sin(a * 2 * math.pi / nseg))))
                   for a in range(nseg)])
for j in range(8):
    for a in range(nseg):
        g.bm.faces.new((ringsk[j][a], ringsk[j + 1][a], ringsk[j + 1][(a + 1) % nseg], ringsk[j][(a + 1) % nseg]))
g.done(m_fabric("skirt", (0.50, 0.04, 0.04), 0.9, rough=0.95), weighted=False)

# ---------------------------------------------------------------- presents
PAPER = {S.RED: (0.58, 0.03, 0.03), S.GREEN: (0.025, 0.30, 0.07), S.BLUE: (0.04, 0.14, 0.52), S.GOLD: (0.86, 0.50, 0.06), S.WHITE: (0.90, 0.88, 0.82)}
SATIN = {S.RED: (0.66, 0.015, 0.03), S.WHITE: (0.93, 0.91, 0.86), S.GOLD: (0.92, 0.60, 0.12)}
M_RIB = {}
for c_, col in SATIN.items():
    mm, nt, pb = mat("satin%d" % len(M_RIB), col, 0.24)
    pb.inputs["Sheen Weight"].default_value = 0.3
    pb.inputs["Anisotropic"].default_value = 0.75
    pb.inputs["Coat Weight"].default_value = 0.15
    if c_ == S.GOLD:
        pb.inputs["Metallic"].default_value = 0.7
    th = N(nt, "ShaderNodeTexWave", wave_type="BANDS", bands_direction="DIAGONAL")   # the weave, just enough to break the highlight
    th.inputs["Scale"].default_value = 160.0
    L(nt, coords(nt), th.inputs["Vector"])
    bump(nt, pb, th.outputs["Fac"], 0.08, 0.001)
    M_RIB[c_] = mm
g_r = {c_: G("ribbons%d" % i) for i, c_ in enumerate(M_RIB)}
g_b = {c_: G("bows%d" % i) for i, c_ in enumerate(M_RIB)}
for gi, (cx, cz, sx, sz, h, y0, yaw, col, rib, pat) in enumerate(S.GIFTS):
    col2 = rib if pat != "plain" else col
    if pat == "dots":
        col2 = (0.70, 0.05, 0.05) if col == S.WHITE else (0.95, 0.93, 0.88)
    if pat == "stripe":
        col2 = tuple(min(1, c * 2.2 + 0.25) for c in PAPER[col])
    m = m_paper("paper%d" % gi, PAPER[col], col2, pat)
    cy_, sy_ = math.cos(yaw), math.sin(yaw)

    def W(a, y, b, cx=cx, cz=cz, cy_=cy_, sy_=sy_):           # the box's own axes (a, up, b) -> blender
        return B((cx + a * cy_ + b * sy_, y, cz - a * sy_ + b * cy_))

    g = G("gift%d" % gi).box((cx - sx / 2, y0, cz - sz / 2), (cx + sx / 2, y0 + h, cz + sz / 2), yaw, bevel=0.003, seg=1)
    for s in (-1, 1):                                         # the two ends, folded like an envelope: flaps you can see the edges of
        a0, hb = s * sx / 2, sz / 2 - 0.002
        for (ya, yb, lift) in ((y0 + h - 0.002, y0 + h * 0.42, 0.0070), (y0 + 0.002, y0 + h * 0.52, 0.0120)):
            v1, v2, v3 = (g.bm.verts.new(W(a0 + s * e, yy, bb)) for e, yy, bb in ((0.0006, ya, -hb), (0.0006, ya, hb), (lift, yb, 0.0)))
            g.bm.faces.new((v1, v2, v3))
        for sb in (-1, 1):                                    # and the side flaps under them
            v1, v2, v3 = (g.bm.verts.new(W(a0 + s * e, yy, bb)) for e, yy, bb in ((0.0004, y0 + 0.002, sb * hb), (0.0004, y0 + h - 0.002, sb * hb), (0.0040, y0 + h / 2, sb * hb * 0.30)))
            g.bm.faces.new((v1, v2, v3))
    g.done(m)
    # satin ribbon both ways round, a knot, two loops and two tails
    hw, e = 0.021, 0.0016
    gr, gb = g_r[rib], g_b[rib]
    gr.box((cx - hw, y0, cz - sz / 2 - e), (cx + hw, y0 + h + e, cz + sz / 2 + e), yaw, (cx, cz), bevel=0.0007, seg=1)
    gr.box((cx - sx / 2 - e, y0, cz - hw), (cx + sx / 2 + e, y0 + h + e, cz + hw), yaw, (cx, cz), bevel=0.0007, seg=1)
    top = y0 + h + e
    Lb, Hb = 0.088, 0.060
    for s in (-1, 1):
        rows = []
        for i in range(25):
            t = i / 24
            out, up = Lb * math.sin(math.pi * t), Hb * (0.55 * math.sin(math.pi * t) + 0.45 * math.sin(2 * math.pi * t)) + 0.006
            w = hw * (0.55 + 0.55 * math.sin(math.pi * t))
            tw = 0.012 * math.sin(math.pi * t) * s            # the loop opens a little towards us
            rows.append((gb.bm.verts.new(W(s * out + tw, top + up, -w)), gb.bm.verts.new(W(s * out - tw, top + up, w))))
        for i in range(24):
            gb.bm.faces.new((rows[i][0], rows[i][1], rows[i + 1][1], rows[i + 1][0]))
        ln = min(0.12, 0.40 * min(sx, sz) / 0.72)
        rows = []
        for i in range(9):                                    # a tail, lying on the paper, cut to a V
            t = i / 8
            d = (s * 0.55, -0.83)
            o = (d[0] * ln * t, d[1] * ln * t)
            pw = (-d[1] * hw * 0.8, d[0] * hw * 0.8)
            yy = top + 0.003 + 0.007 * math.sin(math.pi * t * 1.5) ** 2 * (1 - t)
            ex = 0.018 if i == 8 else 0.0
            rows.append((gb.bm.verts.new(W(o[0] + pw[0] + d[0] * ex, yy, o[1] + pw[1] + d[1] * ex)),
                         gb.bm.verts.new(W(o[0] - pw[0] + d[0] * ex, yy, o[1] - pw[1] + d[1] * ex))))
            if i == 8:
                mid = gb.bm.verts.new(W(o[0] - d[0] * 0.004, yy, o[1] - d[1] * 0.004))
        for i in range(7):
            gb.bm.faces.new((rows[i][0], rows[i][1], rows[i + 1][1], rows[i + 1][0]))
        gb.bm.faces.new((rows[7][0], mid, rows[8][0]))
        gb.bm.faces.new((rows[7][1], rows[8][1], mid))
        gb.bm.faces.new((rows[7][0], rows[7][1], mid))
    gr.ball((cx, top + 0.012, cz), (0.019, 0.014, 0.019), 16)
for c_ in M_RIB:
    g_r[c_].done(M_RIB[c_])
    ob = g_b[c_].done(M_RIB[c_], weighted=False)
    sd = ob.modifiers.new("solid", "SOLIDIFY")
    sd.thickness, sd.offset = 0.0012, 0.0

# ---------------------------------------------------------------- rug
m, nt, p = mat("rug", (0.36, 0.04, 0.04), 1.0)
p.inputs["Sheen Weight"].default_value = 0.8
p.inputs["Sheen Tint"].default_value = (1.0, 0.5, 0.4, 1)
tc = N(nt, "ShaderNodeTexCoord")
cx, cz, hx, hz = S.RUG
mp = N(nt, "ShaderNodeMapping")
mp.inputs["Location"].default_value = (-cx, -cz, 0)
L(nt, tc.outputs["Object"], mp.inputs["Vector"])
ab = N(nt, "ShaderNodeVectorMath", operation="ABSOLUTE")
L(nt, mp.outputs[0], ab.inputs[0])
sep = N(nt, "ShaderNodeSeparateXYZ")
L(nt, ab.outputs[0], sep.inputs[0])
ex = N(nt, "ShaderNodeMath", operation="SUBTRACT")
ex.inputs[0].default_value = hx
L(nt, sep.outputs["X"], ex.inputs[1])
ez = N(nt, "ShaderNodeMath", operation="SUBTRACT")
ez.inputs[0].default_value = hz
L(nt, sep.outputs["Y"], ez.inputs[1])
edge = N(nt, "ShaderNodeMath", operation="MINIMUM")
L(nt, ex.outputs[0], edge.inputs[0])
L(nt, ez.outputs[0], edge.inputs[1])
bands = ramp(nt, edge.outputs[0], [(0.0, (0.07, 0.07, 0.16)), (0.055, (0.07, 0.07, 0.16)), (0.06, (0.70, 0.60, 0.42)), (0.085, (0.70, 0.60, 0.42)),
                                   (0.09, (0.36, 0.035, 0.035)), (0.20, (0.36, 0.035, 0.035)), (0.205, (0.70, 0.60, 0.42)),
                                   (0.22, (0.70, 0.60, 0.42)), (0.225, (0.30, 0.03, 0.035))])
bands.color_ramp.interpolation = "CONSTANT"
vo = N(nt, "ShaderNodeTexVoronoi", feature="F1", distance="MANHATTAN")
vo.inputs["Scale"].default_value = 9.0
vo.inputs["Randomness"].default_value = 0.0
L(nt, mp.outputs[0], vo.inputs["Vector"])
motif = ramp(nt, vo.outputs["Distance"], [(0.0, (0.72, 0.60, 0.40)), (0.16, (0.72, 0.60, 0.40)), (0.17, (0.08, 0.08, 0.18)), (0.25, (0.08, 0.08, 0.18)),
                                          (0.26, (1, 1, 1))])
motif.color_ramp.interpolation = "CONSTANT"
inner = N(nt, "ShaderNodeMath", operation="GREATER_THAN")
inner.inputs[1].default_value = 0.09
L(nt, edge.outputs[0], inner.inputs[0])
isw = N(nt, "ShaderNodeMath", operation="GREATER_THAN")
isw.inputs[1].default_value = 0.255
L(nt, vo.outputs["Distance"], isw.inputs[0])
sel = N(nt, "ShaderNodeMath", operation="SUBTRACT")
L(nt, inner.outputs[0], sel.inputs[0])
L(nt, isw.outputs[0], sel.inputs[1])
selc = N(nt, "ShaderNodeMath", operation="MAXIMUM")
selc.inputs[1].default_value = 0.0
L(nt, sel.outputs[0], selc.inputs[0])
mixm = N(nt, "ShaderNodeMixRGB")
L(nt, selc.outputs[0], mixm.inputs["Fac"])
L(nt, bands.outputs["Color"], mixm.inputs[1])
L(nt, motif.outputs["Color"], mixm.inputs[2])
fz = noise(nt, tc.outputs["Object"], 500.0, 2.0)
dk = N(nt, "ShaderNodeMixRGB", blend_type="MULTIPLY")
dk.inputs["Fac"].default_value = 0.5
L(nt, mixm.outputs[0], dk.inputs[1])
L(nt, fz.outputs["Color"], dk.inputs[2])
L(nt, dk.outputs[0], p.inputs["Base Color"])
dk.name = "dk"
bump(nt, p, fz.outputs["Fac"], 1.0, 0.006)
g = G("rug")
for q in PR:
    if q["tag"] == "rug":
        g.box(q["lo"], (q["hi"][0], 0.017, q["hi"][2]), bevel=0.007, seg=3)
rug = g.done(m)
M_RUG = m
M_PILE = m.copy()                                             # the tufts: the same pattern, but wool that takes the sun (the slab under them stays dark)
nt = M_PILE.node_tree
lift = N(nt, "ShaderNodeMixRGB", blend_type="MULTIPLY")
lift.inputs["Fac"].default_value = 1.0
lift.inputs[2].default_value = (1.55, 1.5, 1.5, 1)
L(nt, nt.nodes["dk"].outputs[0], lift.inputs[1])
L(nt, lift.outputs[0], nt.nodes["Principled BSDF"].inputs["Base Color"])
nt.nodes["dk"].inputs["Fac"].default_value = 0.25
# the pile: every tuft a strand, brushed this way and that, so the sun rakes across it
NP = 50000 if "lite" in OPTS else 400000
rs = np.random.RandomState(8)
px, pz = rs.uniform(cx - hx + 0.008, cx + hx - 0.008, NP), rs.uniform(cz - hz + 0.008, cz + hz - 0.008, NP)
ang = 2.2 * np.sin(1.7 * px + 0.8 * pz) + 1.6 * np.sin(2.9 * pz - 1.3 * px + 1.0) + 0.9 * np.sin(7.1 * px + 5.3 * pz)
tang = unit(np.stack([np.cos(ang), np.sin(ang), np.zeros(NP)], 1) + rs.randn(NP, 3) * 0.55)
up_ = np.tile(np.array([0, 0, 1.0], np.float32), (NP, 1))
P = grow(np.stack([px, pz, np.full(NP, 0.017)], 1), up_, tang, rs.uniform(0.010, 0.016, NP), np.full(NP, 1.30), np.full(NP, 0.75), k=3)
strands("rugpile", P, M_PILE, 0.0014, 0.0009)
# bound edge, and a fringe at the two ends
g = G("rugedge")
ol = [B((cx + a_, 0.012, cz + b_)) for a_, b_ in outline(hx + 0.004, hz + 0.004, 0.012, 16)]
g.tube(ol + ol[:2], 0.012, sides=8)
g.done(m_fabric("binding", (0.045, 0.045, 0.12), 0.4, weave=160, bumpk=0.8), weighted=False)
g = G("rugfringe")
for zz, s in ((cz - hz, -1), (cz + hz, 1)):
    x = cx - hx + 0.01
    while x < cx + hx - 0.01:
        ln = rnd.uniform(0.05, 0.07)
        dx = rnd.uniform(-0.012, 0.012)
        g.tube([B((x, 0.010, zz)), B((x + dx * 0.5, 0.005, zz + s * ln * 0.5)), B((x + dx, 0.003, zz + s * ln))], 0.0028, 0.002, sides=4)
        x += 0.0085
g.done(m_fabric("fringe", (0.75, 0.68, 0.52), 0.5), weighted=False)

# ---------------------------------------------------------------- armchair and throw
def m_velvet(name, col):
    """velvet: dark across the pile, a sheen at the edges, patches where a hand brushed it the other way"""
    m, nt, p = mat(name, col, 0.85)
    p.inputs["Sheen Weight"].default_value = 0.55
    p.inputs["Sheen Roughness"].default_value = 0.4
    p.inputs["Sheen Tint"].default_value = (0.40, 0.95, 0.58, 1)
    v = coords(nt)
    nap = noise(nt, v, 2.6, 3.0, 0.5)
    r = ramp(nt, nap.outputs["Fac"], [(0.38, tuple(c * 0.50 for c in col)), (0.62, tuple(min(1, c * 1.45) for c in col))])
    L(nt, r.outputs["Color"], p.inputs["Base Color"])
    mp = N(nt, "ShaderNodeMapping")
    mp.inputs["Scale"].default_value = (7, 7, 20)
    L(nt, v, mp.inputs["Vector"])
    wr = noise(nt, mp.outputs[0], 1.0, 3.0, 0.6)             # creases, mostly running across
    fine = noise(nt, v, 260.0, 2.0)
    a = N(nt, "ShaderNodeMath", operation="MULTIPLY_ADD")
    a.inputs[1].default_value = 0.12
    L(nt, fine.outputs["Fac"], a.inputs[0])
    L(nt, wr.outputs["Fac"], a.inputs[2])
    bump(nt, p, a.outputs[0], 0.30, 0.012)
    return m


M_VELVET = m_velvet("velvet", (0.014, 0.115, 0.050))
a0, a1, z0, z1 = S.CHAIR
xm = (a0 + a1) / 2
g = G("chair")
g.box((a0 + 0.02, 0.10, z0 + 0.03), (a1 - 0.02, 0.36, z1 - 0.02), bevel=0.012)                 # the frame under the cushion
g.box((a0 + 0.04, 0.30, z1 - 0.20), (a1 - 0.04, 1.04, z1), bevel=0.015)                        # the back
g.cyl(0, (xm, 1.04, z1 - 0.10), 0.105, (a1 - a0) / 2 - 0.046, seg=40)             # (its ends just inside the back: no two faces in one plane)
gp = G("piping")
for x in (a0, a1 - 0.20):                                                                      # the arms: a panel and a roll
    g.box((x + 0.012, 0.10, z0 + 0.004), (x + 0.188, 0.62, z1 - 0.01), bevel=0.010)
    g.cyl(2, (x + 0.10, 0.62, (z0 + z1) / 2 - 0.005), 0.112, (z1 - z0) / 2 - 0.004, seg=40)
    path = [B((x + 0.012, 0.105 + 0.089 * i, z0 - 0.002)) for i in range(6)]                    # piping round the front of the arm
    path += [B((x + 0.10 + 0.112 * math.cos(math.radians(a)), 0.62 + 0.112 * math.sin(math.radians(a)), z0 - 0.002)) for a in range(218, -39, -8)]
    path += [B((x + 0.188, 0.551 - 0.089 * i, z0 - 0.002)) for i in range(6)]
    if x > a0:                                                # (the throw hangs over the other arm)
        gp.tube(path, 0.007, sides=6)
    top = [B((x + 0.10, 0.732, z0 + 0.01 + (z1 - z0 - 0.03) * i / 12)) for i in range(13)]       # and a seam along the top of the roll
    gp.tube(top, 0.004, sides=5)
pillow(g, lambda a, b, h: B((xm + a, 0.36 + h, (2 * z0 + z1 - 0.25) / 2 + b)), 0.245, (z1 - 0.25 - z0) / 2 - 0.004, 0.115, 0.05, 0.030)   # seat cushion
pillow(g, lambda a, b, h: B((xm + a, 0.735 + b, z1 - 0.20 - h)), 0.243, 0.255, 0.085, 0.06, 0.030)                                      # back cushion
for x in (xm - 0.11, xm + 0.11):                                                               # two buttons pull the back cushion in
    gp.ball((x, 0.80, z1 - 0.20 - 0.085 - 0.022), (0.016, 0.016, 0.008), 12)
chair = g.done(M_VELVET)
gp.done(m_velvet("velvetpipe", (0.012, 0.085, 0.040)), weighted=False)
g = G("legs")
for p in by_grp["chair"]:
    if p["tag"] == "leg":
        g.box(p["lo"], p["hi"], bevel=0.008)
g.done(M_BEAM)
M_KNIT = m_fabric("knit", (0.80, 0.72, 0.56), 0.7, (1, 0.95, 0.85), 0.95, weave=75, bumpk=1.0)
g = G("throw")
for p in by_grp["throw"]:
    if p["tag"] == "knit":
        if p["k"] == "box":
            g.box(p["lo"], p["hi"], bevel=0.018, seg=3)
        else:
            g.prim(p)
ob = g.done(M_KNIT, remesh=0.008, smooth_it=6)
tex = bpy.data.textures.new("folds", "CLOUDS")
tex.noise_scale = 0.16
dm = ob.modifiers.new("folds", "DISPLACE")
dm.texture, dm.strength, dm.mid_level, dm.texture_coords = tex, 0.035, 0.5, "GLOBAL"
g = G("tassels")
for p in by_grp["throw"]:
    if p["tag"] == "fringe":
        (x0, y0, z0), (x1, y1, z1) = p["lo"], p["hi"]
        alongx = (x1 - x0) > (z1 - z0)
        a0, a1 = (x0, x1) if alongx else (z0, z1)
        a = a0 + 0.01
        while a < a1 - 0.005:
            for rep in range(2):
                o = rnd.uniform(-0.012, 0.012)
                ln = rnd.uniform(0.75, 1.0) * (y1 - y0)
                top = (a, y1 + 0.01, (z0 + z1) / 2 + o) if alongx else ((x0 + x1) / 2 + o, y1 + 0.01, a)
                bot = (top[0] + rnd.uniform(-0.008, 0.008), y1 - ln, top[2] + rnd.uniform(-0.008, 0.008))
                mid = tuple((top[i] + bot[i]) / 2 + (rnd.uniform(-0.004, 0.004) if i != 1 else 0) for i in range(3))
                g.tube([B(top), B(mid), B(bot)], 0.0035, 0.003, sides=4)
            a += 0.011
g.done(M_KNIT, weighted=False)

# ---------------------------------------------------------------- the cat
# One skin from the rug to the tips of the ears: the body is a single lofted shape (scene.py's ellipsoids, melted into
# one outline), the tail one tapering tube. It is built once, at rest, and its coat is planted on it hair by hair; a
# pose (the head turned, an ear twitched, a breath, the tail flicked) then moves skin and hairs together, so nothing
# but the moving part changes from frame to frame.
_f = np.array([S.LOOK[0] - S.EYE[0], S.LOOK[2] - S.EYE[2]])
CF = _f / np.linalg.norm(_f)                                  # the way the cat faces, in (x, z)
CU = np.array([CF[1], -CF[0]])


def cat_local(Pb):
    """blender points -> the cat's own (across, up, forwards), in scene.py's units"""
    dx, dz = Pb[..., 0] - S.CATAT[0], Pb[..., 1] - S.CATAT[1]
    return np.stack([(dx * CU[0] + dz * CU[1]) / S.CK, (Pb[..., 2] - 0.012) / S.CK, (dx * CF[0] + dz * CF[1]) / S.CK], -1)


def cat_world(Q):
    u, f = Q[..., 0] * S.CK, Q[..., 2] * S.CK
    return np.stack([S.CATAT[0] + CU[0] * u + CF[0] * f, S.CATAT[1] + CU[1] * u + CF[1] * f, 0.012 + Q[..., 1] * S.CK], -1)


BODY0 = [(np.array(c), np.array(r)) for c, r in S.SIT["body"]] + [(np.array(S.SIT["head"][0]), np.array(S.SIT["head"][1]))] + \
        [(np.array(c), np.array(r)) for c, r in (((-0.058, 0.478, 0.058), (0.056, 0.050, 0.060)), ((0.058, 0.478, 0.058), (0.056, 0.050, 0.060)),
                                                   ((0.0, 0.468, 0.150), (0.052, 0.040, 0.050)))]   # cheeks, muzzle (seen only once the head turns)
SPINE_Y = [c[1] for c, r in BODY0[:4]] + [BODY0[6][0][1]]
SPINE_F = [c[2] for c, r in BODY0[:4]] + [BODY0[6][0][2]]
NTAIL = 49


def axis_f(y):
    """where the body's middle is at each height (it leans forwards a little as it rises)"""
    return np.interp(y, SPINE_Y, SPINE_F)


def gauss(a, sig, axis, wrap=False):
    n = int(3 * sig) + 1
    k = np.exp(-0.5 * (np.arange(-n, n + 1) / sig) ** 2)
    k /= k.sum()
    pad = [(0, 0)] * a.ndim
    pad[axis] = (n, n)
    ap = np.pad(a, pad, mode="wrap" if wrap else "edge")
    return np.apply_along_axis(lambda v: np.convolve(v, k, mode="valid"), axis, ap)


def body_loft(g, ny=150, nt=96):
    """the body and head as ONE surface: at every height, how far the skin is from the middle in every direction
    (the furthest of scene.py's ellipsoids), then smoothed so that no join is left between them"""
    ys = np.linspace(0.0, BODY0[6][0][1] + BODY0[6][1][1], ny)
    th = np.linspace(0, 2 * np.pi, nt, endpoint=False)
    R = np.zeros((ny, nt))
    for c, r in BODY0:
        k = np.sqrt(np.clip(1 - ((ys - c[1]) / r[1]) ** 2, 0, 1))[:, None]
        a, b = r[0] * k + 1e-9, r[2] * k + 1e-9
        cu, cf = c[0], (c[2] - axis_f(ys))[:, None]
        A = np.cos(th) ** 2 / a ** 2 + np.sin(th) ** 2 / b ** 2
        Bq = -2 * (cu * np.cos(th) / a ** 2 + cf * np.sin(th) / b ** 2)
        Cq = cu ** 2 / a ** 2 + cf ** 2 / b ** 2 - 1
        disc = Bq * Bq - 4 * A * Cq
        t = np.where((disc >= 0) & (k > 1e-4), (-Bq + np.sqrt(np.clip(disc, 0, None))) / (2 * A), 0.0)
        R = np.maximum(R, t)
    dy = ys[1] - ys[0]
    soft, firm = gauss(gauss(R, 0.021 / dy, 0), 2.5, 1, True), gauss(gauss(R, 0.011 / dy, 0), 2.0, 1, True)
    k = sstep(0.385, 0.445, ys)[:, None]                      # the back is one long slope; the neck and the head keep their shape
    R = soft * (1 - k) + firm * k
    R *= (1 - 0.72 * np.exp(-ys / 0.012) - 0.0)[:, None] ** 0.5 * np.clip((ys[-1] - ys) / 0.02, 0.02, 1)[:, None] ** 0.5    # tucked under at the rug, closed at the crown
    rings = []
    for j in range(ny):
        Q = np.stack([R[j] * np.cos(th), np.full(nt, ys[j]), axis_f(ys[j]) + R[j] * np.sin(th)], 1)
        rings.append([g.bm.verts.new(Vector(p)) for p in cat_world(Q)])
    for r0, r1 in zip(rings, rings[1:]):
        for i in range(nt):
            g.bm.faces.new((r0[i], r0[(i + 1) % nt], r1[(i + 1) % nt], r1[i]))
    g.bm.faces.new(rings[0])
    g.bm.faces.new(rings[-1])


def tail_frames(swish=0.0, whip=None):
    """the tail's middle line as NTAIL points (blender coordinates), and at each the way it runs, its up and its side"""
    C = cat_world(np.array(S.tail(swish, whip, NTAIL)))
    T = unit(np.gradient(C, axis=0))
    up = np.array([0, 0, 1.0])
    Nn = unit(up - T * (T @ up)[:, None])
    return C, T, Nn, np.cross(T, Nn)


TAIL_R0, TAIL_R1 = 0.045 * S.CK, 0.024 * S.CK
EAR_AT = [np.array((a[0], a[1] - h, a[2])) for a, r, h in S.SIT["ears"]]     # the middle of each ear's root


def cat_weights(Pb):
    """what each rest point belongs to: how much of the head turn it takes (0..1), its place along the tail (index,
    -1: not tail) with its offset in the tail's own axes, how much of a breath, how much of the right ear's twitch"""
    Q = cat_local(Pb)
    C, T, Nn, Bn = TAILF0
    i = np.empty(len(Pb), np.int32)
    d = np.empty(len(Pb))
    for a in range(0, len(Pb), 20000):                        # in pieces: the whole table at once would not fit in memory
        dd = np.linalg.norm(Pb[a:a + 20000, None, :] - C[None], axis=-1)
        i[a:a + 20000], d[a:a + 20000] = dd.argmin(-1), dd.min(-1)
    s = i / (NTAIL - 1.0)
    istail = (d < (TAIL_R0 + (TAIL_R1 - TAIL_R0) * s) * 1.25 + 0.004) & (Q[:, 1] < 0.11) & (i > 9)
    off = Pb - C[i]
    return dict(wh=sstep(0.395, 0.455, Q[:, 1]), tail=np.where(istail, i, -1), s=s, near=(1 - sstep(0.055, 0.115, d)) * ~istail,
                off=np.stack([(off * T[i]).sum(1), (off * Nn[i]).sum(1), (off * Bn[i]).sum(1)], 1),
                wb=sstep(0.07, 0.20, Q[:, 1]) * (1 - sstep(0.33, 0.41, Q[:, 1])) * ~istail,
                we=sstep(0.535, 0.585, Q[:, 1]) * sstep(0.0, 0.02, Q[:, 0]))


def cat_pose(Pb, W, turn=0.0, swish=0.0, whip=None, breath=0.0, ear=0.0):
    """rest -> a pose. W: cat_weights of the points' roots (a hair moves as its root does)"""
    Q = cat_local(Pb)
    u, y, f = Q[..., 0], Q[..., 1], Q[..., 2]
    fa = axis_f(y)                                            # a breath: the ribs widen round the body's middle
    k = 1 + 0.050 * breath * W["wb"]
    u, f = u * k, fa + (f - fa) * (1 + (k - 1) * 0.8)
    if ear:                                                   # the right ear folds outwards and back about its root, and springs up again
        ex, ey, ef = EAR_AT[1]
        a = math.radians(38.0) * ear * W["we"]
        du, dy = u - ex, y - ey
        u, y = ex + du * np.cos(a) + dy * np.sin(a), ey - du * np.sin(a) + dy * np.cos(a)
        b = math.radians(16.0) * ear * W["we"]
        dy, df = y - ey, f - ef
        y, f = ey + dy * np.cos(b) + df * np.sin(b), ef - dy * np.sin(b) + df * np.cos(b)
    a = math.radians(turn) * W["wh"]                          # the head swings round the top of the neck (as scene.py's cat())
    f = f - 0.035
    u, f = u * np.cos(a) + f * np.sin(a), 0.035 - u * np.sin(a) + f * np.cos(a)
    out = cat_world(np.stack([u, y, f], -1))
    if swish or (whip or 0.0):                                # the tail: every point keeps its place round the tail's middle line
        C, T, Nn, Bn = tail_frames(swish, whip)
        m = W["tail"] >= 0
        i, o = W["tail"][m], W["off"][m]
        out[m] = C[i] + o[:, :1] * T[i] + o[:, 1:2] * Nn[i] + o[:, 2:3] * Bn[i]
    return out


def vnoise3(p, seed=0.0):
    """smooth noise 0..1 at points (n, 3)"""
    i = np.floor(p)
    f = p - i
    f = f * f * (3 - 2 * f)
    out = 0.0
    for dx in (0, 1):
        for dy in (0, 1):
            for dz in (0, 1):
                h = np.sin((i[:, 0] + dx) * 127.1 + (i[:, 1] + dy) * 311.7 + (i[:, 2] + dz) * 74.7 + seed) * 43758.5453
                w = (f[:, 0] if dx else 1 - f[:, 0]) * (f[:, 1] if dy else 1 - f[:, 1]) * (f[:, 2] if dz else 1 - f[:, 2])
                out = out + w * (h - np.floor(h))
    return out


TAILF0 = tail_frames()
g = G("cat")
body_loft(g)
for p in S.cat("sit"):
    if p["k"] == "cone":                                      # ears: flattened towards the way it faces
        n0 = len(g.bm.verts)
        g.cone(p["apex"], p["r"], p["h"], seg=16)
        g.bm.verts.ensure_lookup_table()
        fd = Vector((CF[0], CF[1], 0))
        ap = B(p["apex"])
        for v_ in list(g.bm.verts)[n0:]:
            d_ = v_.co - ap
            v_.co = ap + d_ - fd * (d_.dot(fd) * 0.62)
g.tube([Vector(p) for p in TAILF0[0]], TAIL_R0, TAIL_R1, sides=20, closed=True)
tip = TAILF0[0][-1]
g.ball((tip[0], tip[2], tip[1]), TAIL_R1, 16)
m_skin = m_plain("catskin", (0.30, 0.15, 0.05), 0.9)
cat = g.done(m_skin, remesh=0.006, smooth_it=10)
apply_mods(cat)
CAT_CO = np.empty(len(cat.data.vertices) * 3, np.float32)
cat.data.vertices.foreach_get("co", CAT_CO)
CAT_CO = CAT_CO.reshape(-1, 3).astype(np.float64)
CAT_W = cat_weights(CAT_CO)
NFUR = 45000 if "lite" in OPTS else 320000
pos, nrm, rs = scatter(cat, NFUR, 4)
pos, nrm = pos.astype(np.float64), nrm.astype(np.float64)
Q = cat_local(pos)
FUR_W = cat_weights(pos)
wh, ti, ts = FUR_W["wh"], FUR_W["tail"], FUR_W["s"]
tl = ti >= 0
# which way the coat lies: down the back and backwards over the skull, up the backs of the ears, along the tail to its tip
ear = sstep(0.585, 0.615, Q[:, 1])
back = np.array([-CF[0], -CF[1], 0.0])
flow = (np.array([0, 0, -1.0]) + back * 0.35) * (1 - wh)[:, None] + (np.array([0, 0, -0.75]) + back) * wh[:, None]
flow = flow * (1 - ear)[:, None] + np.array([0, 0, 1.0]) * ear[:, None]
flow = np.where(tl[:, None], TAILF0[1][np.clip(ti, 0, None)], flow)
tang = flow - nrm * (flow * nrm).sum(1, keepdims=True)
tang = unit(np.where(np.linalg.norm(tang, axis=1, keepdims=True) < 0.15, tang + back * 0.3, tang))
tang = unit(tang + rs.randn(NFUR, 3) * 0.16)
length = S.CK * (0.027 * (1 - wh) + 0.013 * wh) * (1 - 0.62 * ear) * rs.uniform(0.7, 1.2, NFUR)
length = np.where(tl, S.CK * (0.030 - 0.008 * ts) * rs.uniform(0.7, 1.2, NFUR), length) * (0.55 + 0.45 * sstep(0.01, 0.06, Q[:, 1])) * np.where(tl, 0.55 + 0.45 * sstep(0.15, 0.38, ts), 1.0) * (1 - 0.65 * FUR_W["near"])     # short where body and tail meet: no tuft
lift0 = np.radians(rs.uniform(20, 36, NFUR)) + np.where(tl, 0.25, 0.0) * sstep(0.2, 0.4, ts)
P = grow(pos, nrm, tang, length, lift0, np.radians(rs.uniform(1, 8, NFUR)), k=5)
# tabby: a dark line down the spine and narrow stripes that leave it and run down the sides, wandering and breaking up as
# they go (they are drawn in the cat's own coordinates, so they lie on the body and know nothing of how it was built);
# fine lines over the skull; soft bands round the tail, closer together towards its dark tip
u_, y_, f_ = Q[:, 0], Q[:, 1], Q[:, 2]
warp = vnoise3(Q * 9.0, 1.0) - 0.5 + 0.5 * (vnoise3(Q * 21.0, 2.0) - 0.5)
band = np.sin(2 * np.pi * (0.62 * y_ + 1.05 * np.abs(u_) + 0.055 * warp) / 0.054)
thin = 0.12 + 0.30 * vnoise3(Q * 6.0, 3.0)                    # how wide a stripe is here
side = sstep(thin, thin + 0.30, band) * sstep(0.018, 0.045, np.abs(u_)) * (0.55 + 0.45 * sstep(0.30, 0.55, vnoise3(Q * 7.5, 4.0)))
side *= 1 - 0.6 * sstep(0.02, 0.10, f_ - axis_f(y_))          # fainter round the front, which nobody sees
spine = np.exp(-(u_ / 0.016) ** 2) * (f_ < axis_f(y_)) * sstep(0.05, 0.12, y_)
skull = sstep(0.25, 0.75, np.sin(2 * np.pi * (u_ + 0.012 * warp) / 0.036 + np.pi / 2)) * (0.6 + 0.4 * vnoise3(Q * 14.0, 5.0))
tab = np.maximum(side, 0.85 * spine) * (1 - wh) + 0.75 * skull * wh
ring = sstep(-0.15, 0.75, np.sin(2 * np.pi * (ts * (1 + 0.45 * ts)) / 0.20 + 0.6 + 2.0 * warp))
tab = np.where(tl, np.maximum(0.85 * ring, sstep(0.86, 0.99, ts)), tab)
tab = np.clip(tab * (1 - ear) + 0.50 * ear + rs.randn(NFUR) * 0.06, 0, 1)
tab = (0.2 + 0.8 * tab) * (1 - sstep(0.105, 0.135, f_ - axis_f(y_)) * sstep(0.42, 0.45, y_) * (1 - sstep(0.50, 0.53, y_)))      # the muzzle is cream
m = bpy.data.materials.new("fur")
m.use_nodes = True
nt = m.node_tree
nt.nodes.remove(nt.nodes["Principled BSDF"])
hb = N(nt, "ShaderNodeBsdfHairPrincipled")
hb.parametrization = "COLOR"
at = N(nt, "ShaderNodeAttribute", attribute_name="tab")
cr = ramp(nt, at.outputs["Fac"], [(0.0, (0.78, 0.56, 0.36)), (0.2, (0.53, 0.215, 0.052)), (0.6, (0.34, 0.118, 0.026)), (1.0, (0.12, 0.036, 0.010))])
L(nt, cr.outputs["Color"], hb.inputs["Color"])
for k_, v_ in (("Roughness", 0.32), ("Radial Roughness", 0.55), ("Random Color", 0.12), ("Random Roughness", 0.3), ("Coat", 0.15)):
    if k_ in hb.inputs:
        hb.inputs[k_].default_value = v_
L(nt, hb.outputs[0], nt.nodes["Material Output"].inputs["Surface"])
M_FUR = m
FUR_P = P.reshape(-1, 3).astype(np.float64)
FUR_PW = {k_: np.repeat(v_, P.shape[1], axis=0) for k_, v_ in FUR_W.items()}
_i = np.clip(FUR_PW["tail"], 0, None)                        # every point of a tail hair keeps its own place round the tail's middle line
_o = FUR_P - TAILF0[0][_i]
FUR_PW["off"] = np.stack([(_o * TAILF0[k_][_i]).sum(1) for k_ in (1, 2, 3)], 1)
fur = strands("catfur", P, M_FUR, 0.00085 * S.CK, 0.00012, tab=tab)


def set_cat(**pose):
    """put the cat, skin and coat, into a pose"""
    cat.data.vertices.foreach_set("co", np.ascontiguousarray(cat_pose(CAT_CO, CAT_W, **pose), np.float32).reshape(-1))
    cat.data.update()
    fur.data.points.foreach_set("position", np.ascontiguousarray(cat_pose(FUR_P, FUR_PW, **pose), np.float32).reshape(-1))
    fur.data.update_tag()


WHIP = opt("whip", SWISH)
set_cat(turn=TURN, swish=SWISH, whip=WHIP, breath=opt("breath"), ear=opt("ear"))

# ---------------------------------------------------------------- outdoors
# Seen through the window from where we stand: the first two houses, the gap between them, the firs behind.
# The sun is behind the village, so walls are in shade and roofs are rimmed with light.
M_SNOW, nt, p = mat("snow", (0.88, 0.90, 0.95), 0.55)
n = noise(nt, coords(nt), 1.2, 5.0)
bump(nt, p, n.outputs["Fac"], 0.6, 0.15)
SNOWTEX = bpy.data.textures.new("snowlumps", "CLOUDS")
SNOWTEX.noise_scale, SNOWTEX.noise_depth = 1.3, 2
GY = -0.15                                                    # the ground outside
g = G("snow")
for q in PR:
    if q["tag"] == "snow":
        g.box(q["lo"], q["hi"], bevel=0)
for i in range(46):                                           # drifts
    g.ball((rnd.uniform(-30, 6), GY - 0.12, rnd.uniform(S.RZ + 9, S.ZH + 5)), (rnd.uniform(2, 5), rnd.uniform(0.22, 0.5), rnd.uniform(1.5, 4)), 24)
g.ball((-10, -4.0, S.ZH + 75), (140, 12.5, 30), 48)           # a white hill far behind
g.done(M_SNOW)
g = G("sillsnow")
for q in PR:
    if q["tag"] == "snowcap":
        (x0, y0, z0), (x1, y1, z1) = q["lo"], q["hi"]
        g.box(q["lo"], q["hi"], bevel=0.04, seg=4)
        for i in range(12):
            g.ball((x0 + (x1 - x0) * (i + 0.5) / 12, y1 - 0.01, (z0 + z1) / 2), (0.11, rnd.uniform(0.03, 0.075), 0.085), 16)
g.done(M_SNOW, remesh=0.012, smooth_it=6)


def m_housewall(name, col, kind):
    """a wall you can read from across the street: courses of brick or boards, weather stains, a darker foot"""
    m, nt, p = mat(name, col, 0.9)
    v = coords(nt)
    sep = N(nt, "ShaderNodeSeparateXYZ")
    L(nt, v, sep.inputs[0])
    xz = N(nt, "ShaderNodeCombineXYZ")
    L(nt, sep.outputs["X"], xz.inputs["X"])
    L(nt, sep.outputs["Z"], xz.inputs["Y"])
    stain = noise(nt, v, 0.45, 4.0, 0.65)
    weather = ramp(nt, stain.outputs["Fac"], [(0.30, (0.62,) * 3), (0.72, (1.12,) * 3)])
    mul = N(nt, "ShaderNodeMixRGB", blend_type="MULTIPLY")
    mul.inputs["Fac"].default_value = 1.0
    L(nt, weather.outputs["Color"], mul.inputs[2])
    if kind == "timber":                                      # plaster between the beams
        mul.inputs[1].default_value = (*col, 1)
        bump(nt, p, stain.outputs["Fac"], 0.4, 0.05)
    else:
        br = N(nt, "ShaderNodeTexBrick")
        brick = kind == "brick"
        br.inputs["Scale"].default_value = 1.0
        br.inputs["Brick Width"].default_value = 0.62 if brick else 40.0
        br.inputs["Row Height"].default_value = 0.20 if brick else 0.24
        br.inputs["Mortar Size"].default_value = 0.022 if brick else 0.03
        br.inputs["Mortar Smooth"].default_value = 0.2
        br.inputs["Color1"].default_value = (*[c * 0.72 for c in col], 1)
        br.inputs["Color2"].default_value = (*[min(1, c * 1.22) for c in col], 1)
        br.inputs["Mortar"].default_value = (*([min(1, c * 0.9 + 0.22) for c in col] if brick else [c * 0.30 for c in col]), 1)
        L(nt, xz.outputs[0], br.inputs["Vector"])
        L(nt, br.outputs["Color"], mul.inputs[1])
        bump(nt, p, br.outputs["Fac"], -0.8, 0.04)
    L(nt, mul.outputs[0], p.inputs["Base Color"])
    return m


def slab(g, a, b, d0, d1, th, lift=0.0, bevel=0.0, seg=3):
    """a slab from a to b (each x, up) in the plane of the house front, from depth d0 to d1, th thick, lying on the line"""
    a, b = Vector(a), Vector(b)
    ln = (b - a).length
    phi = math.atan2(b.y - a.y, b.x - a.x)
    nr = Vector((-math.sin(phi), math.cos(phi)))
    if nr.y < 0:
        nr = -nr
    c = (a + b) / 2 + nr * (lift + th / 2)
    M = Matrix.Translation((c.x, (d0 + d1) / 2, c.y)) @ Matrix.Rotation(-phi, 4, "Y") @ Matrix.Diagonal((ln, d1 - d0, th, 1))
    vs = bmesh.ops.create_cube(g.bm, size=1.0)["verts"]
    bmesh.ops.transform(g.bm, matrix=M, verts=vs)
    if bevel:
        bmesh.ops.bevel(g.bm, geom=list({e for v in vs for e in v.link_edges}), offset=bevel, segments=seg, profile=0.5, affect="EDGES")


M_TRIMW = m_plain("trimwhite", (0.80, 0.80, 0.78), 0.6)
M_TRIMD = m_wood("trimdark", (0.10, 0.06, 0.035), (0.05, 0.03, 0.02), 0.7)
M_ROOF = m_plain("rooftile", (0.05, 0.045, 0.05), 0.8)
M_FOOT = m_stone("housefoot", (0.26, 0.25, 0.25), True)
M_LIT = [m_emit("hwin0", (1.0, 0.52, 0.16), 9.0), m_emit("hwin1", (1.0, 0.62, 0.30), 4.5), m_plain("hwindark", (0.03, 0.04, 0.07), 0.15)]
M_LAMP = m_emit("lamp", (1.0, 0.62, 0.26), 55.0)
SHUT = [(0.05, 0.16, 0.10), (0.30, 0.05, 0.04), (0.06, 0.10, 0.22)]
KIND = ("brick", "timber", "board", "brick", "board", "timber")
g_trim, g_dark, g_roof, g_rsnow, g_foot, g_lamp = G("trim"), G("timber"), G("roofs"), G("roofsnow"), G("foot"), G("lamps")
g_pane = [G("pane%d" % i) for i in range(3)]
g_shut = [G("shutters%d" % i) for i in range(3)]
ZF = S.ZH
for hi_, (hx_, hw, hh, hr, hc) in enumerate(S.HOUSES):
    kind = KIND[hi_]
    x0, x1 = hx_ - hw / 2, hx_ + hw / 2
    g = G("house%d" % hi_)
    g.box((x0, GY - 0.2, ZF), (x1, hh, ZF + 6.0), bevel=0)
    bm = g.bm                                                 # gable wall above the front
    v1, v2, v3 = (bm.verts.new(B(q)) for q in ((x0, hh, ZF), (x1, hh, ZF), (hx_, hh + hr, ZF)))
    bm.faces.new((v1, v2, v3))
    g.done(m_housewall("housewall%d" % hi_, tuple(c_ * 0.80 for c_ in hc), kind), smooth=False)
    g_foot.box((x0 - 0.06, GY - 0.2, ZF - 0.07), (x1 + 0.06, 0.42, ZF + 6.06), bevel=0.02)
    gb = g_dark if kind == "timber" else g_trim               # corner posts, the beam under the gable
    for x in (x0 + 0.09, x1 - 0.09):
        gb.box((x - 0.10, 0.42, ZF - 0.05), (x + 0.10, hh, ZF + 0.05), bevel=0)
    gb.box((x0, hh - 0.10, ZF - 0.06), (x1, hh + 0.12, ZF + 0.05), bevel=0)
    if kind == "timber":
        gb.box((x0, hh * 0.52 - 0.09, ZF - 0.05), (x1, hh * 0.52 + 0.09, ZF + 0.05), bevel=0)
        for x in (hx_ - hw * 0.14, hx_ + hw * 0.14):
            gb.box((x - 0.09, 0.42, ZF - 0.05), (x + 0.09, hh, ZF + 0.05), bevel=0)
        gb.box((hx_ - 0.09, hh, ZF - 0.05), (hx_ + 0.09, hh + hr - 0.3, ZF + 0.05), bevel=0)
        for s in (-1, 1):
            slab(gb, (hx_ + s * hw * 0.34, hh + 0.1), (hx_ + s * 0.1, hh + hr * 0.62), ZF - 0.05, ZF + 0.05, 0.17)
    ov = 0.40                                                 # roof: tiles, and a thick quilt of snow that hangs over the eaves
    for s in (-1, 1):
        eave, ridge = (hx_ + s * (hw / 2 + ov), hh - ov * hr / (hw / 2)), (hx_, hh + hr)
        slab(g_roof, eave, ridge, ZF - 0.45, ZF + 6.3, 0.14)
        slab(g_rsnow, (eave[0] + s * 0.10, eave[1] - 0.10 * hr / (hw / 2)), (ridge[0] - s * 0.12, ridge[1] + 0.12 * hr / (hw / 2)), ZF - 0.58, ZF + 6.4,
             rnd.uniform(0.30, 0.40), lift=0.13, bevel=0.15, seg=4)
        for i in range(int(math.hypot(hw / 2 + ov, hr) / 0.42)):                 # a string of lights under the verge
            t = (i + 0.5) / int(math.hypot(hw / 2 + ov, hr) / 0.42)
            g_lamp.ball((eave[0] + (ridge[0] - eave[0]) * t, eave[1] + (ridge[1] - eave[1]) * t - 0.16 - 0.05 * math.sin(i * 1.3) ** 2, ZF - 0.50), 0.033, 8)
    g_rsnow.ball((hx_, hh + hr + 0.22, ZF + 2.9), (0.42, 0.26, 3.5), 16)
    g_foot.box((hx_ + hw * 0.22, hh, ZF + 1.5), (hx_ + hw * 0.22 + 0.60, hh + hr * 0.98, ZF + 2.1), bevel=0.02)        # chimney
    g_rsnow.ball((hx_ + hw * 0.22 + 0.30, hh + hr * 0.98 + 0.03, ZF + 1.8), (0.40, 0.16, 0.40), 16)
    wins = [(hx_ - hw * 0.27, 0.95, 2.05, 0.80), (hx_ + hw * 0.27, 0.95, 2.05, 0.80), (hx_, hh + 0.30, hh + 1.05, 0.62)]
    for wi, (xc, y0, y1, w) in enumerate(wins):
        lit = (hi_ * 3 + wi * 2 + 1) % 5 % 3 if wi < 2 else (hi_ + 1) % 2
        g_trim.box((xc - w / 2 - 0.09, y0 - 0.09, ZF - 0.07), (xc + w / 2 + 0.09, y1 + 0.09, ZF + 0.02), bevel=0)
        g_pane[lit].box((xc - w / 2, y0, ZF - 0.085), (xc + w / 2, y1, ZF - 0.06), bevel=0)
        g_trim.box((xc - 0.028, y0, ZF - 0.10), (xc + 0.028, y1, ZF - 0.08), bevel=0)
        g_trim.box((xc - w / 2, (y0 + y1) / 2 - 0.028, ZF - 0.10), (xc + w / 2, (y0 + y1) / 2 + 0.028, ZF - 0.08), bevel=0)
        g_rsnow.ball((xc, y0 - 0.07, ZF - 0.17), (w / 2 + 0.15, 0.10, 0.16), 12)
        if wi < 2:
            for s in (-1, 1):
                g_shut[hi_ % 3].box((xc + s * (w / 2 + 0.26) - 0.15, y0 - 0.03, ZF - 0.10), (xc + s * (w / 2 + 0.26) + 0.15, y1 + 0.03, ZF - 0.05), bevel=0)
    g_trim.box((hx_ - 0.58, GY, ZF - 0.07), (hx_ + 0.58, 2.22, ZF + 0.02), bevel=0)                                    # the door, its porch and its lamp
    g_shut[(hi_ + 1) % 3].box((hx_ - 0.46, GY, ZF - 0.09), (hx_ + 0.46, 2.10, ZF - 0.05), bevel=0)
    for s in (-1, 1):
        slab(g_roof, (hx_ + s * 1.0, 2.38), (hx_, 2.80), ZF - 0.95, ZF, 0.08)
        slab(g_rsnow, (hx_ + s * 1.08, 2.36), (hx_ - s * 0.05, 2.84), ZF - 1.02, ZF, 0.20, lift=0.07, bevel=0.09, seg=3)
    g_foot.box((hx_ - 0.75, GY - 0.1, ZF - 0.9), (hx_ + 0.75, GY + 0.16, ZF), bevel=0.02)
    g_lamp.ball((hx_ + 0.80, 2.05, ZF - 0.22), 0.075, 10)
# a fence along the gardens, and one street lamp in the gap between the two houses
zf_ = S.ZH - 5.5
x = -24.0
while x < 2.0:
    g_dark.box((x - 0.07, GY - 0.1, zf_ - 0.07), (x + 0.07, GY + 1.05, zf_ + 0.07), bevel=0)
    g_rsnow.ball((x, GY + 1.07, zf_), (0.13, 0.09, 0.13), 10)
    x += 2.1
for y in (GY + 0.45, GY + 0.85):
    g_dark.box((-24.0, y - 0.05, zf_ - 0.03), (2.0, y + 0.05, zf_ + 0.03), bevel=0)
g_rsnow.box((-24.0, GY + 0.90, zf_ - 0.05), (2.0, GY + 0.96, zf_ + 0.05), bevel=0.02)
lx, lz = -5.3, S.RZ + 20.0
g_dark.cyl(1, (lx, GY + 1.65, lz), 0.065, 1.7, seg=10)
g_dark.box((lx - 0.20, GY + 3.30, lz - 0.20), (lx + 0.20, GY + 3.36, lz + 0.20), bevel=0)
g_dark.cone((lx, GY + 3.95, lz), 0.30, 0.22, seg=12)
g_lamp.ball((lx, GY + 3.55, lz), (0.15, 0.18, 0.15), 12)
g_rsnow.ball((lx, GY + 3.93, lz), (0.26, 0.10, 0.26), 12)
g_trim.done(M_TRIMW, smooth=False)
g_dark.done(M_TRIMD, smooth=False)
g_roof.done(M_ROOF, smooth=False)
g_foot.done(M_FOOT)
ob = g_rsnow.done(M_SNOW, weighted=False)
ss = ob.modifiers.new("ss", "SUBSURF")
ss.subdivision_type, ss.levels, ss.render_levels = "SIMPLE", 3, 3
dm = ob.modifiers.new("lumps", "DISPLACE")
dm.texture, dm.strength, dm.mid_level, dm.texture_coords = SNOWTEX, 0.30, 0.5, "GLOBAL"
group(g_lamp.done(M_LAMP, weighted=False), "sky")
for i in range(3):
    ob = g_pane[i].done(M_LIT[i], smooth=False)
    if i < 2:
        group(ob, "sky")
    g_shut[i].done(m_plain("shutter%d" % i, SHUT[i], 0.6), smooth=False)

# firs: whorls of drooping boughs, each carrying its snow
M_PINE, nt, p = mat("pine", (0.012, 0.05, 0.022), 0.85)
n = noise(nt, coords(nt), 2.5, 4.0)
r = ramp(nt, n.outputs["Fac"], [(0.3, (0.006, 0.028, 0.014)), (0.7, (0.020, 0.075, 0.030))])
L(nt, r.outputs["Color"], p.inputs["Base Color"])
g, gs = G("pines"), G("pinesnow")


def fir(x, z, h, seed):
    r_ = random.Random(seed)
    H = 0.3 + 1.02 * h
    g.cyl(1, (x, GY + H * 0.48, z), 0.20, H * 0.48, seg=8, r2=0.03)
    nw = int(h * 2.2)
    for wi in range(nw):
        t = wi / (nw - 1)
        y = GY + 0.9 + (H - 1.0) * t ** 0.9
        R = 0.30 * h * (1 - t) ** 0.8 + 0.22
        nb = r_.randint(6, 9)
        a0 = r_.uniform(0, 6.28)
        for bi in range(nb):
            a = a0 + bi * 6.283 / nb + r_.uniform(-0.25, 0.25)
            Lb, dr = R * r_.uniform(0.72, 1.12), R * r_.uniform(0.30, 0.60)
            d, sd = (math.cos(a), math.sin(a)), (-math.sin(a), math.cos(a))

            def pt(out, side, up, y=y, d=d, sd=sd):
                return B((x + d[0] * out + sd[0] * side, y + up, z + d[1] * out + sd[1] * side))

            for bag, k, up0 in ((g, 1.0, 0.0), (gs, 0.78, 0.07)):
                if bag is gs and r_.random() < 0.2:
                    continue
                w = 0.30 * Lb * k
                root, tip = bag.bm.verts.new(pt(0.03, 0, 0.05 + up0)), bag.bm.verts.new(pt(Lb * k, 0, -dr * k + up0))
                ml, mr, mc = (bag.bm.verts.new(pt(0.52 * Lb * k, s_ * w, -0.36 * dr * k + up0 + (0.0 if s_ else 0.05 * Lb))) for s_ in (-1, 1, 0))
                for f in ((root, ml, mc), (root, mc, mr), (ml, tip, mc), (mc, tip, mr)):
                    bag.bm.faces.new(f)


for i, (x, z, h) in enumerate(S.PINES):
    fir(x, z, h, 40 + i)
g.done(M_PINE, smooth=False)
gs.done(M_SNOW, smooth=False)

# ---------------------------------------------------------------- light
# Four layers of light (LG): each lamp and each glowing thing belongs to one, and blender hands back one picture per
# layer. Added up they are the whole picture, so the film can swell the sun or let the fire flicker without rendering again.
LG = ("sun", "fire", "bulbs", "sky")
sun_d = Vector(S.SUN).normalized()
sun = bpy.data.lights.new("sun", "SUN")
sun.energy = 85.0
sun.color = (1.0, 0.66, 0.38)
sun.angle = math.radians(1.6)
so = bpy.data.objects.new("sun", sun)
COL.objects.link(so)
so.rotation_euler = (-B(sun_d)).to_track_quat("Z", "Y").to_euler()
group(so, "sun")

fire = bpy.data.lights.new("fire", "POINT")
fire.energy, fire.color, fire.shadow_soft_size = 55.0, (1.0, 0.42, 0.12), 0.15
fo = bpy.data.objects.new("fire", fire)
fo.location = B((0.50, 0.32, S.FZ))
COL.objects.link(fo)
group(fo, "fire")

fill = bpy.data.lights.new("fill", "AREA")
fill.energy, fill.color, fill.size = 3.2, (1.0, 0.78, 0.60), 3.0
fa = bpy.data.objects.new("fill", fill)
fa.location = B((5.2, 2.3, -0.6))
fa.rotation_euler = (B((2.2, 0.6, 2.8)) - fa.location).to_track_quat("-Z", "Y").to_euler()
COL.objects.link(fa)
group(fa, "sky")

# outdoors the open sky lights the shaded fronts of the houses: a broad cool lamp that shines away from the room, so none of it comes in
skyl = bpy.data.lights.new("skyfill", "SUN")
skyl.energy, skyl.color, skyl.angle = 7.0, (0.62, 0.76, 1.0), math.radians(70)
sf = bpy.data.objects.new("skyfill", skyl)
COL.objects.link(sf)
sf.rotation_euler = (-B(Vector((0.12, -0.72, 0.68)))).to_track_quat("Z", "Y").to_euler()
group(sf, "sky")

if "sunonly" in OPTS:
    fill.energy = fire.energy = skyl.energy = 0
    sun.energy = 60.0
if "haze" in OPTS:                                            # dust in the air for the sunbeam; thin in the corner in front of the tree
    hazes = (((0.02, 0.02, -2.5), (S.RX + 0.9, S.RY - 0.02, 3.0), 1.0), ((2.0, 0.02, 3.0), (S.RX + 0.9, S.RY - 0.02, S.RZ - 0.02), 1.0),
             ((0.02, 0.02, 3.0), (2.0, S.RY - 0.02, S.RZ - 0.02), 0.2))
    for i, (lo, hi, k) in enumerate(hazes):
        g = G("haze%d" % i)
        g.box(lo, hi, bevel=0)
        hm = bpy.data.materials.new("haze%d" % i)
        hm.use_nodes = True
        hnt = hm.node_tree
        hnt.nodes.remove(hnt.nodes["Principled BSDF"])
        vs = N(hnt, "ShaderNodeVolumeScatter")
        vs.inputs["Density"].default_value = 0.0036 * k
        vs.inputs["Anisotropy"].default_value = 0.7
        vs.inputs["Color"].default_value = (1.0, 0.95, 0.88, 1)
        L(hnt, vs.outputs[0], hnt.nodes["Material Output"].inputs["Volume"])
        g.done(hm, smooth=False)
w = bpy.data.worlds.new("world")
scn.world = w
w.use_nodes = True
w.lightgroup = "sky"
nt = w.node_tree
sky = N(nt, "ShaderNodeTexSky")
sky.sky_type = "NISHITA"
sky.sun_disc = False
sky.sun_elevation = math.radians(7.0)
sky.sun_rotation = math.atan2(-sun_d.x, -sun_d.z)
sky.air_density, sky.dust_density, sky.ozone_density = 1.2, 3.0, 1.0
bg = nt.nodes["Background"]
bg.inputs["Strength"].default_value = 0.035
L(nt, sky.outputs[0], bg.inputs["Color"])
# what the eye sees of the sky is painted: peach at the horizon, rose above the roofs, blue higher up, a few lit clouds
tc = N(nt, "ShaderNodeTexCoord")
sep = N(nt, "ShaderNodeSeparateXYZ")
L(nt, tc.outputs["Generated"], sep.inputs[0])
grad = ramp(nt, sep.outputs["Z"], [(0.0, (1.0, 0.66, 0.36)), (0.07, (1.0, 0.62, 0.46)), (0.14, (0.90, 0.60, 0.66)), (0.22, (0.50, 0.58, 0.88)),
                                   (0.40, (0.22, 0.40, 0.85))])
mp = N(nt, "ShaderNodeMapping")
mp.inputs["Scale"].default_value = (3.0, 3.0, 16.0)
L(nt, tc.outputs["Generated"], mp.inputs["Vector"])
cl = noise(nt, mp.outputs[0], 2.2, 5.0, 0.6)
clf = ramp(nt, cl.outputs["Fac"], [(0.50, (0, 0, 0)), (0.68, (0.8, 0.8, 0.8))])
skyc = N(nt, "ShaderNodeMixRGB")
L(nt, clf.outputs["Color"], skyc.inputs["Fac"])
L(nt, grad.outputs["Color"], skyc.inputs[1])
skyc.inputs[2].default_value = (1.0, 0.80, 0.62, 1)
bg2 = N(nt, "ShaderNodeBackground")
bg2.inputs["Strength"].default_value = 4.2
L(nt, skyc.outputs[0], bg2.inputs["Color"])
lp = N(nt, "ShaderNodeLightPath")
mxw = N(nt, "ShaderNodeMixShader")
L(nt, lp.outputs["Is Camera Ray"], mxw.inputs["Fac"])
L(nt, bg.outputs[0], mxw.inputs[1])
L(nt, bg2.outputs[0], mxw.inputs[2])
L(nt, mxw.outputs[0], nt.nodes["World Output"].inputs["Surface"])
if "sunonly" in OPTS:
    bg.inputs["Strength"].default_value = 0.0

# ---------------------------------------------------------------- camera
cam = bpy.data.cameras.new("cam")
cam.sensor_fit = "HORIZONTAL"
cam.sensor_width = 36.0
cam.angle_x = math.radians(S.FOV)
co = bpy.data.objects.new("cam", cam)
co.location = B(S.EYE)
co.rotation_euler = (B(S.LOOK) - B(S.EYE)).to_track_quat("-Z", "Y").to_euler()
COL.objects.link(co)
scn.camera = co
fwd = (B(S.LOOK) - B(S.EYE)).normalized()
cam.dof.use_dof = "nodof" not in OPTS
cam.dof.focus_distance = 2.5
cam.dof.aperture_fstop = 2.0
cam.clip_start, cam.clip_end = 0.05, 500

# ---------------------------------------------------------------- render
scn.render.engine = "CYCLES"
cy = scn.cycles
cy.device = "CPU"
cy.samples = SAMPLES
cy.use_adaptive_sampling = True
cy.adaptive_threshold = 0.02
cy.use_denoising = True
cy.denoiser = "OPENIMAGEDENOISE"
cy.denoising_input_passes = "RGB_ALBEDO_NORMAL"
cy.max_bounces, cy.diffuse_bounces, cy.glossy_bounces, cy.transmission_bounces, cy.transparent_max_bounces = 6, 3, 4, 4, 12
cy.caustics_reflective = cy.caustics_refractive = False
cy.sample_clamp_indirect = 6.0
cy.sample_clamp_direct = 0.0
scn.render.threads_mode = "FIXED"
scn.render.threads = 2
scn.render.resolution_x, scn.render.resolution_y, scn.render.resolution_percentage = S.PW, S.PH, PCT
scn.render.image_settings.file_format = "PNG"
scn.render.filepath = OUT
scn.view_settings.view_transform = "Filmic"
scn.view_settings.look = "High Contrast"
scn.view_settings.exposure = 0.05
scn.render.use_persistent_data = False
cy.use_auto_tile = True
cy.tile_size = 640
def set_crop(c):
    """crop=x0:x1:y0:y1 (fractions, y from the top): render only that window"""
    x0, x1, y0, y1 = (float(v) for v in c.split(":"))
    scn.render.use_border = scn.render.use_crop_to_border = True
    scn.render.border_min_x, scn.render.border_max_x, scn.render.border_min_y, scn.render.border_max_y = x0, x1, 1 - y1, 1 - y0


for o in OPTS.split(","):
    if o.startswith("crop="):
        set_crop(o[5:])
vl = scn.view_layers[0]
for nm in LG:
    vl.lightgroups.add(name=nm)
if "layers" in OPTS:                                         # one float picture per light, undenoised, with what the denoiser needs (layers.py)
    vl.cycles.denoising_store_passes = True
    cy.use_denoising = False
    scn.render.image_settings.file_format = "OPEN_EXR_MULTILAYER"
    scn.render.image_settings.color_depth = "16"
    scn.render.image_settings.exr_codec = "ZIP"
    scn.render.filepath = OUT = os.path.splitext(OUT)[0] + ".exr"
if "save" in OPTS:
    bpy.ops.wm.save_as_mainfile(filepath=os.path.splitext(OUT)[0] + ".blend")
if "probe" in OPTS:
    dg = bpy.context.evaluated_depsgraph_get()
    for o in ((2.7, 0.02, 1.2), (2.2, 0.02, 2.6), (2.72, 0.6, 2.4)):
        org = B(o)
        for _ in range(4):
            hit_, loc, nrm, idx, ob_, mtx = scn.ray_cast(dg, org, -B(sun_d))
            print("PROBE", o, hit_, ob_.name if ob_ else None, tuple(round(c, 2) for c in loc))
            if not hit_:
                break
            org = loc - B(sun_d) * 0.01
    sys.exit()
LOG = os.path.join(os.path.dirname(os.path.abspath(__file__)), "render-times.log")
for o in OPTS.split(","):
    if o.startswith("jobs="):
        # many pictures from one build of the room: a file with a line for each,
        #   name crop key=value ...      (turn swish whip breath ear: the cat; ft high: the fire; samples)
        # written next to OUT as name.exr; a picture that is already there is not made again
        scn.render.use_persistent_data = "nopersist" not in OPTS
        dst = os.path.dirname(os.path.abspath(OUT))
        for line in open(o[5:]).read().splitlines():
            if not line.strip() or line.startswith("#"):
                continue
            name, crop, *kv = line.split()
            path = os.path.join(dst, name + ".exr")
            if os.path.exists(path):
                continue
            kv = {k: float(v) for k, v in (a.split("=") for a in kv)}
            set_cat(**{k: kv.get(k, 0.0) for k in ("turn", "swish", "breath", "ear")}, whip=kv.get("whip", kv.get("swish", 0.0)))
            set_flame(kv.get("ft", 0.0), kv.get("high", 0.0))
            set_crop(crop)
            cy.samples = int(kv.get("samples", SAMPLES))
            scn.render.filepath = os.path.join(dst, name + ".part.exr")
            t0 = time.time()
            bpy.ops.render.render(write_still=True)
            os.replace(scn.render.filepath, path)
            dt = time.time() - t0
            line = "%s  %s  %d%%  %d samples  %s  render %.1f s (%.2f min)" % (time.strftime("%H:%M:%S"), name + ".exr", PCT, cy.samples, crop, dt, dt / 60)
            print(line, flush=True)
            open(LOG, "a").write(line + "\n")
        sys.exit()
t0 = time.time()
bpy.ops.render.render(write_still=True)
dt = time.time() - t0
line = "%s  %s  %d%%  %d samples  opts=%s  render %.1f s (%.2f min)" % (time.strftime("%H:%M:%S"), os.path.basename(OUT), PCT, SAMPLES, OPTS, dt, dt / 60)
print(line)
open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "render-times.log"), "a").write(line + "\n")
